"""Agent detection: which coding agents are installed, and what they load.

Detection and the supported list both come from agent_registry, which is
generated from the Agent Skills specification. Only agents present on this
machine are reported.
"""
import os
import shutil
import subprocess
from pathlib import Path

import agent_registry as registry
import mcp_inventory

# Zed reads the shared ~/.agents/skills global root, not its config directory.
# Its installation proof is the config directory or the binary.
DETECT_HOME = {"Zed": ".config/zed"}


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
    lines = (out.stdout or out.stderr).strip().splitlines()
    return lines[0][:40] if lines else ""


def count_skills(root: Path) -> int:
    if not root.is_dir():
        return 0
    return sum(1 for e in root.iterdir()
               if not e.name.startswith(".") and (e / "SKILL.md").is_file())


def existing_roots(home: Path, repo, row) -> list[str]:
    """Skill roots this agent actually reads, user level first."""
    roots = []
    if row[3] and (home / row[3]).is_dir():
        roots.append(str(home / row[3]))
    if repo and (repo / row[2]).is_dir():
        roots.append(str(repo / row[2]))
    return roots


def _extra_bin_dirs(home: Path) -> list[Path]:
    """Common user and package-manager bin dirs missing from launchd's PATH."""
    dirs = [
        home / ".local/bin",
        home / ".opencode/bin",
        home / ".grok/bin",
        home / ".cargo/bin",
        home / ".bun/bin",
        home / "Library/pnpm/bin",
        home / ".local/share/mise/shims",
        home / ".asdf/shims",
        home / ".pyenv/shims",
        Path("/opt/homebrew/bin"),
        Path("/opt/homebrew/sbin"),
        Path("/usr/local/bin"),
    ]
    return [d for d in dirs if d.is_dir()]


def _default_which(home: Path):
    """shutil.which widened with standard user install dirs for GUI launches."""
    current = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    seen = set(current)
    for d in _extra_bin_dirs(home):
        s = str(d)
        if s not in seen:
            seen.add(s)
            current.append(s)
    search_path = os.pathsep.join(current)
    return lambda cmd: shutil.which(cmd, path=search_path)


def detect(home: Path, repo, which=None) -> dict:
    """One row per installed agent.

    which is injectable so tests never depend on the host PATH.
    """
    which = which or _default_which(home)
    mcp_counts = mcp_inventory.counts(home)
    rows = []
    for row in registry.AGENTS:
        binary = registry.binary_of(row, which)
        home_dir = (home / DETECT_HOME[row[0]] if row[0] in DETECT_HOME
                    else registry.home_of(row, home))
        # A repository skill root is shared by a dozen agents, so it proves nothing
        # about this one being installed. Judge by the binary or the user config.
        user_root = home / row[3] if row[3] else None
        # Zed's global skill root is the shared ~/.agents/skills; that directory
        # alone does not prove Zed is installed. Its config directory does.
        shared_global = row[0] in DETECT_HOME
        installed = (bool(binary)
                     or (home_dir is not None and home_dir.is_dir())
                     or (not shared_global and user_root is not None and user_root.is_dir()))
        if not installed:
            continue
        roots = existing_roots(home, repo, row)
        count = sum(count_skills(Path(r)) for r in roots)
        ids = [i for i in row[1] if which(i)]
        rows.append({
            "key": row[1][0],
            "name": row[0],
            "installed": True,
            "binary": binary,
            "manager": manager_of(binary),
            "version": version_of(binary),
            "home": str(home_dir) if home_dir and home_dir.is_dir() else "",
            "skillRoots": roots,
            "skills": count,
            "mcp": mcp_counts.get(row[1][0], 0),
            "ids": ids,
            "globalPath": row[3],
            "projectPath": row[2],
        })
    rows.sort(key=lambda r: r["name"].lower())
    return {"agents": rows, "total": len(rows)}


def supported() -> list[dict]:
    """Every agent the specification supports, installed or not."""
    return [{"name": row[0], "ids": list(row[1]), "project": row[2], "global": row[3]}
            for row in registry.AGENTS]
