"""Agent detection: which coding agents are installed, and what they load.

Read-only. Detection combines PATH binaries, config directories, and the package
manager that owns the binary, so the Agents page shows only real installs.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

AGENTS = [
    {"key": "dsh", "name": "DSH", "binary": "dsh", "home": ".dsh",
     "skills": [".dsh/skills", ".agents/skills"], "projects": [".dsh/skills", ".agents/skills"],
     "mcp": ".dsh/storages/mcp_manager.json", "mcp_kind": "harness"},
    {"key": "claude", "name": "Claude Code", "binary": "claude", "home": ".claude",
     "skills": [".claude/skills"], "projects": [".claude/skills"],
     "mcp": ".claude/settings.json", "mcp_kind": "mcpServers"},
    {"key": "codex", "name": "Codex", "binary": "codex", "home": ".codex",
     "skills": [".codex/skills"], "projects": [".codex/skills"],
     "mcp": ".codex/config.toml", "mcp_kind": "toml"},
    {"key": "opencode", "name": "OpenCode", "binary": "opencode", "home": ".config/opencode",
     "skills": [".config/opencode/skills"], "projects": [".opencode/skills"],
     "mcp": ".config/opencode/opencode.json", "mcp_kind": "mcp"},
    {"key": "omp", "name": "OMP", "binary": "omp", "home": ".omp",
     "skills": [".omp/agent/skills"], "projects": [".omp/skills"],
     "mcp": None, "mcp_kind": None},
    {"key": "pi", "name": "Pi", "binary": "pi", "home": ".pi",
     "skills": [".pi/agent/skills"], "projects": [".pi/skills"],
     "mcp": None, "mcp_kind": None},
    {"key": "grok", "name": "Grok", "binary": "grok", "home": ".grok",
     "skills": [".grok/skills"], "projects": [".grok/skills"],
     "mcp": ".grok/mcp.json", "mcp_kind": "mcpServers"},
    {"key": "devin", "name": "Devin", "binary": "devin", "home": ".devin",
     "skills": [".devin/skills"], "projects": [".devin/skills"],
     "mcp": None, "mcp_kind": None},
    {"key": "cursor", "name": "Cursor", "binary": "cursor", "home": ".cursor",
     "skills": [".cursor/skills"], "projects": [".cursor/skills"],
     "mcp": ".cursor/mcp.json", "mcp_kind": "mcpServers"},
    {"key": "gemini", "name": "Gemini CLI", "binary": "gemini", "home": ".gemini",
     "skills": [".gemini/skills"], "projects": [".gemini/skills"],
     "mcp": ".gemini/settings.json", "mcp_kind": "mcpServers"},
]

PKG_MANAGERS = ("mise", "npm", "pnpm", "yarn", "bun", "brew", "local")


def manager_of(path: str) -> str:
    """Which installer owns this binary, judged from its path."""
    if not path:
        return ""
    home = os.path.expanduser("~")
    if "/mise/" in path or "/installs/" in path:
        return "mise"
    for m in ("npm", "pnpm", "yarn", "bun"):
        if f"/{m}/" in path:
            return m
    if path.startswith("/opt/homebrew") or path.startswith("/usr/local"):
        return "brew"
    # Anything under the home directory that a tool dropped in its own bin dir.
    if path.startswith(home + "/"):
        return "local"
    return "path"


def version_of(binary: str) -> str:
    if not binary:
        return ""
    try:
        out = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    text = (out.stdout or out.stderr).strip().splitlines()
    return text[0][:40] if text else ""


def count_mcp(home: Path, rel, kind):
    if not rel or not kind:
        return 0, ""
    p = home / rel
    if not p.is_file():
        return 0, str(p)
    try:
        raw = p.read_text(encoding="utf8", errors="ignore")
    except OSError:
        return 0, str(p)
    if kind == "harness":
        try:
            servers = (json.loads(raw).get("tables") or {}).get("servers") or {}
        except ValueError:
            return 0, str(p)
        return sum(1 for s in servers.values() if s.get("enabled")), str(p)
    if kind == "toml":
        return len(re.findall(r"^\[mcp_servers\.", raw, re.M)), str(p)
    try:
        data = json.loads(raw)
    except ValueError:
        return 0, str(p)
    section = data.get(kind) or {}
    if isinstance(section, dict):
        entries = section.get("servers", section)
        return (len(entries) if isinstance(entries, dict) else len(entries)), str(p)
    return 0, str(p)


def skills_in(home: Path, roots, repo):
    seen = {}
    for scope in ("user", "repo"):
        base_root = home if scope == "user" else repo
        if scope == "repo" and not repo:
            continue
        for rel in roots:
            base = base_root / rel
            if not base.is_dir():
                continue
            for entry in base.iterdir():
                if entry.name.startswith("."):
                    continue
                if (entry / "SKILL.md").is_file():
                    seen.setdefault(entry.name, scope)
    return len(seen), sorted(seen)


def detect(home: Path, repo, which=None) -> dict:
    """Installed agents with their skill and MCP counts.

    which is injectable so tests never depend on the host PATH.
    """
    which = which or shutil.which
    rows = []
    for spec in AGENTS:
        binary = which(spec["binary"]) or ""
        home_dir = home / spec["home"]
        if not binary and not home_dir.is_dir():
            continue
        count, names = skills_in(home, spec["skills"], repo)
        mcp_count, mcp_path = count_mcp(home, spec["mcp"], spec["mcp_kind"])
        # Only roots that exist, so the UI never offers to open a missing path.
        roots = [str(home / rel) for rel in spec["skills"] if (home / rel).is_dir()]
        if repo:
            roots += [str(repo / rel) for rel in spec.get("projects", [])
                      if (repo / rel).is_dir() and str(repo / rel) not in roots]
        rows.append({
            "key": spec["key"], "name": spec["name"], "installed": True,
            "binary": binary, "manager": manager_of(binary),
            "version": version_of(binary),
            "home": str(home_dir) if home_dir.is_dir() else "",
            "skillRoots": roots,
            "skills": count, "skillNames": names,
            "mcp": mcp_count, "mcpConfig": mcp_path,
        })
    rows.sort(key=lambda r: r["name"].lower())
    return {"agents": rows, "total": len(rows)}
