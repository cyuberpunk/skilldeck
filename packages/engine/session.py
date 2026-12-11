"""Session preview and skill version checks.

Imported by skill_manager.py. Everything here is read-only: it estimates what an
agent sends at session start and whether a library skill still matches its
upstream repository. No symlink or state mutation happens in this module.
"""
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

LIBRARY = ".agents/library/skills"
LOCK = ".agents/.skill-lock.json"

# Roots an agent scans at session start, split by scope so each resolves under
# the right base: ("user", path) under $HOME, ("repo", path) under the repo.
AGENT_ROOTS = {
    "dsh": [("user", ".dsh/skills"), ("user", ".agents/skills"),
            ("repo", ".dsh/skills"), ("repo", ".agents/skills")],
    "claude": [("user", ".claude/skills"), ("repo", ".claude/skills")],
    "opencode": [("user", ".config/opencode/skills"), ("repo", ".opencode/skills")],
    "omp": [("user", ".omp/agent/skills"), ("repo", ".omp/skills")],
    "pi": [("user", ".pi/agent/skills"), ("repo", ".pi/skills")],
    "codex": [("user", ".codex/skills"), ("repo", ".codex/skills")],
}

# Agents that read the DSH MCP server list; the others have their own config.
MCP_AGENTS = {"dsh"}


def describe(text: str) -> str:
    """Return the one-line description from SKILL.md frontmatter."""
    if text.startswith("---"):
        parts = text.split("---", 2)
        front = parts[1] if len(parts) > 1 else ""
    else:
        front = text
    m = re.search(r"^description:\s*(.*?)(?=^[A-Za-z_-]+:|\Z)", front, re.M | re.S)
    if not m:
        return ""
    desc = " ".join(m.group(1).strip().lstrip(">").split())
    return desc.strip().strip('"').strip("'")


def catalog_tokens(name: str, desc: str) -> int:
    """Tokens one skill costs in the catalog line an agent is sent up front."""
    return (len("- " + chr(96) + name + chr(96) + ": " + desc + "\n") + 3) // 4


def body_tokens(raw: bytes) -> int:
    """Tokens the full SKILL.md costs, loaded only when the skill is invoked."""
    return (len(raw) + 3) // 4


def skill_cost_at(path: Path, name: str):
    """(catalog, body, description) measured from one concrete SKILL.md."""
    raw = path.read_bytes()
    desc = describe(raw.decode("utf8", "ignore"))
    return catalog_tokens(name, desc), body_tokens(raw), desc


def skill_cost(home: Path, name: str):
    """(catalog tokens, body tokens, description) for one library skill."""
    p = home / LIBRARY / name / "SKILL.md"
    if not p.is_file():
        return 0, 0, ""
    return skill_cost_at(p, name)


def preview(home: Path, repo: Path) -> dict:
    """What each agent loads at session start, and what that costs.

    A session start sends the catalog line per enabled skill, never the body.
    Bodies cost tokens only when the skill is actually invoked.
    """
    lib = home / LIBRARY
    known = {}
    if lib.is_dir():
        for name in sorted(os.listdir(lib)):
            if (lib / name / "SKILL.md").is_file():
                known[name] = skill_cost(home, name)

    agents = {}
    for agent, roots in AGENT_ROOTS.items():
        loaded = {}
        for scope, root in roots:
            base = (repo if scope == "repo" and repo else home) / root
            if scope == "repo" and not repo:
                continue
            if not base.is_dir():
                continue
            for entry in sorted(base.iterdir()):
                name = entry.name
                if name.startswith(".") or not (entry / "SKILL.md").is_file():
                    continue
                loaded[name] = (f"{scope}:{root}", entry / "SKILL.md")
        rows = []
        total = 0
        bodies = 0
        for name in sorted(loaded):
            where, path = loaded[name]
            # Cost comes from the file the agent actually reads, not the library.
            cat, body, desc = skill_cost_at(path, name)
            total += cat
            bodies += body
            rows.append({"name": name, "root": where, "catalog": cat,
                         "body": body, "description": desc[:80]})
        entry = {"skills": rows, "catalogTokens": total, "bodyTokensIfAllLoaded": bodies}
        if agent in MCP_AGENTS:
            entry["mcp"] = _mcp_cost(home)
            entry["catalogTokens"] += entry["mcp"]["tokens"]
        agents[agent] = entry

    return {"agents": agents, "note": "session start sends catalog lines only; bodies load on invocation"}


def _mcp_cost(home: Path) -> dict:
    store = home / ".dsh/storages/mcp_manager.json"
    state = home / ".agents/skill-state.json"
    cache = {}
    try:
        cache = (json.loads(state.read_text()).get("mcpCache") or {}).get("servers") or {}
    except (OSError, ValueError):
        pass
    rows, total, enabled = [], 0, 0
    try:
        servers = json.loads(store.read_text()).get("tables", {}).get("servers", {})
    except (OSError, ValueError):
        servers = {}
    for name in sorted(servers):
        if not servers[name].get("enabled"):
            continue
        enabled += 1
        tok = int((cache.get(name) or {}).get("tokens") or 0)
        total += tok
        rows.append({"name": name, "tokens": tok, "tools": (cache.get(name) or {}).get("tools")})
    return {"servers": rows, "enabled": enabled, "tokens": total,
            "measured": bool(cache), "note": "" if cache else "run: skilldeck --print mcp (engine mcp measure)"}


# ---------------------------------------------------------------- versions

def _git_blob_sha(path: Path) -> str:
    data = path.read_bytes()
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(data))
    h.update(data)
    return h.hexdigest()


def _gh(args: list[str], timeout: int = 15):
    try:
        out = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip()


def _remote_head(source: str):
    return _gh(["api", f"repos/{source}/commits/HEAD", "--jq", ".sha"])


def _remote_blob(source: str, path: str, ref: str):
    return _gh(["api", f"repos/{source}/contents/{path}?ref={ref}", "--jq", ".sha"])


def versions(home: Path, state: dict, refresh: bool = False, ttl_hours: int = 6) -> dict:
    """Compare each library skill with the repository it was installed from.

    States: current, outdated, unpinned (no content hash available), untracked
    (no lock entry), local-only (file exists, lock has no source).
    """
    cache = state.setdefault("versions", {})
    fresh = cache.get("checkedAt", 0) + ttl_hours * 3600 > time.time()
    if cache and fresh and not refresh:
        return cache

    lock = {}
    try:
        lock = (json.loads((home / LOCK).read_text()) or {}).get("skills", {})
    except (OSError, ValueError):
        lock = {}

    lib = home / LIBRARY
    names = []
    if lib.is_dir():
        names = [n for n in sorted(os.listdir(lib)) if (lib / n / "SKILL.md").is_file()]

    items = {}
    heads: dict[str, str | None] = {}
    for name in names:
        ent = lock.get(name)
        if not ent or not ent.get("source"):
            items[name] = {"status": "local-only", "source": None, "note": "not installed from a repo"}
            continue
        source = ent["source"]
        pinned = ent.get("commit")
        if source not in heads:
            heads[source] = _remote_head(source)
        head = heads[source]
        state_name = "unknown"
        note = ""
        if head is None:
            state_name = "unknown"
            note = "upstream not reachable"
        elif pinned and head == pinned:
            state_name = "current"
        elif pinned and head != pinned:
            state_name = "outdated"
            note = f"pinned {pinned[:8]} vs head {head[:8]}"
        else:
            rel = ent.get("skillPath") or ""
            if rel.startswith("."):
                state_name = "unpinned"
                note = "lock stores an install path, not a repo path"
            else:
                local = _git_blob_sha(lib / name / "SKILL.md")
                remote = _remote_blob(source, rel, head)
                if remote is None:
                    state_name = "unknown"
                    note = "path not found upstream"
                elif remote == local:
                    state_name = "current"
                else:
                    state_name = "outdated"
                    note = f"blob {local[:8]} vs {remote[:8]}"
        items[name] = {"status": state_name, "source": source,
                       "pinned": (pinned or "")[:8], "head": (head or "")[:8], "note": note}

    counts = {}
    for it in items.values():
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    result = {"checkedAt": int(time.time()), "ttlHours": ttl_hours,
              "counts": counts, "items": items}
    state["versions"] = result
    return result


def version_badge(status: str) -> str:
    return {"current": "current", "outdated": "outdated", "unpinned": "unpinned",
            "untracked": "untracked", "local-only": "local", "unknown": "unknown"}.get(status, status)
