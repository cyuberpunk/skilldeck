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


def _git(args: list[str], cwd: Path):
    """Run git and return stdout, or None when git is missing or the command fails."""
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                             timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def repo_url(source: str) -> str:
    """Git URL for a lock source: a local folder, a URL, or an owner/repo slug."""
    local = Path(source).expanduser()
    if local.is_dir():
        return str(local)
    if "://" in source or source.startswith("git@") or source.endswith(".git"):
        return source
    return f"https://github.com/{source}.git"


def upstream_checkout(source: str, ref: str, dest: Path):
    """Check out source at ref under dest. Returns (commit sha, checkout) or (None, None).

    A local folder and a remote URL take the same path, so tests read a fixture
    without the network. The caller owns dest, usually a TemporaryDirectory.
    """
    repo = dest / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    if _git(["init", "-q"], cwd=repo) is None:
        return None, None
    # shortcut: a server that refuses a shallow fetch by sha needs full history,
    # upgrade when a real source is pinned to an unreachable commit
    if _git(["fetch", "-q", "--depth", "1", repo_url(source), ref], cwd=repo) is None:
        return None, None
    sha = _git(["rev-parse", "FETCH_HEAD"], cwd=repo)
    if not sha:
        return None, None
    if _git(["checkout", "-q", "--force", "FETCH_HEAD"], cwd=repo) is None:
        return None, None
    return sha.strip(), repo


def skill_folder(root: Path, skill_path: str) -> Path | None:
    """Folder holding one skill inside a checkout, from the lock's repo path."""
    rel = Path(skill_path).parent
    if not skill_path or ".." in rel.parts:
        return None
    return root / rel


def skill_files(root: Path, skill_path: str = "") -> dict[str, str] | None:
    """rel path -> git blob sha for every file in a skill folder, or None.

    An empty skill_path reads root itself, which is how a library folder is read.
    """
    folder = root if not skill_path else skill_folder(root, skill_path)
    if folder is None or not folder.is_dir():
        return None
    out = {}
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if ".git" in rel.parts or p.is_symlink() or not p.is_file():
            continue
        out[str(rel)] = _git_blob_sha(p)
    return out


def versions(home: Path, state: dict, refresh: bool = False, ttl_hours: int = 6) -> dict:
    """Compare each library skill with the repository it was installed from.

    States: current, outdated, pinned (held at a sha), unpinned (no content hash
    available), untracked (no lock entry), local-only (file exists, lock has no
    source).

    Pins and engine-synced shas live in this state file, not in the lock, so the
    installer that owns the lock never has to know about them.
    """
    cache = state.setdefault("versions", {})
    fresh = cache.get("checkedAt", 0) + ttl_hours * 3600 > time.time()
    if cache and fresh and not refresh:
        return cache
    pins = state.get("versionPins") or {}
    synced = state.get("versionSync") or {}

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
        # This engine's own sync record wins over the lock's install commit.
        pinned = synced.get(name) or ent.get("commit")
        held = pins.get(name)
        if source not in heads:
            heads[source] = _remote_head(source)
        head = heads[source]
        if held:
            note = f"held at {held[:8]}"
            if head and head != held:
                note = f"held at {held[:8]}, head {head[:8]}"
            items[name] = {"status": "pinned", "source": source,
                           "pinned": held[:8], "head": (head or "")[:8], "note": note}
            continue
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
