#!/usr/bin/env python3
"""skill-manager engine: one writer for skill and MCP state.

Library -> ~/.agents/library/skills (NOT a DSH global root; DSH scans
~/.agents/skills, so keeping the library elsewhere is what makes "off"
actually off).
All paths are injectable (home=...) so tests never touch the real ~.

JSON shapes (stable; the desktop parses these):
  scan --json: array with one object per skill. bytes is the SKILL.md size;
    bodyBytes is the total size of every regular file inside the skill folder,
    symlinks and files resolving outside it skipped, 0 when the folder cannot
    be read.
  attach|detach --json: one object {name, root, scope, actions}. root is the
    relative agent root that was changed, or null when every root of the scope
    was visited; scope is "global" when that root lives under the home and
    "project" when it lives in the repo, null on the all-root path; actions are
    the same lines the text output prints.
  import [--dry-run] --json: array with one object per agent folder, always
    {name, dir, scope, action, conflict, reason}.
    name: skill folder name, dir: the agent folder it came from,
    scope: "global" or "project", action: "import", "link", "ok", "skip" or
    "conflict" on a real run and "would-import" or "would-link" on a dry run,
    conflict: true when the library copy differs and was left untouched,
    reason: null, or a short cause of the outcome, or the backup folder
    holding the original.
  add [--dry-run] --json: one object
    {source, kind, found: [{name, path, action}], cloned}.
    source: the resolved local folder path or the git URL as given,
    kind: "folder" or "git", found: one row per skill folder with its source
    path and action "add", "would-add" or "skip", cloned: true when a git
    source was cloned into a temp dir instead of read from a local folder.
  adopt --json: one object {name, root, moved, linked}. moved is true when the
    real folder became the library copy, linked is true when the root entry is a
    symlink at the library afterwards.
  archive|unarchive --json: one object {name, path, links}. path is the archive
    folder on archive and the library folder on unarchive; links are the root
    entries that were removed or relinked. unarchive adds skipped: the recorded
    roots whose entry is now a real folder it left alone.
  delete --json: one object {name, removed, dryRun}. removed is every path the
    command removed or would remove; dryRun is true without --yes, where nothing
    is deleted and the CLI exits 1 after printing the plan.
  copy --json: one object {name, root, action}. action is "linked", "ok" for a
    link that already pointed at the library, or "copied" for a real folder.
  cleanup --json: one object {name, kept, changed: [{root, action}]}. kept is
    the root kept primary; changed lists that root first, then every other root
    with what happened to it, or "skip different" when its content differed.
  prune-links [--dry-run] --json: one object
    {root, removed: [{root, name, target}], dryRun, count}. removed lists one
    dangling link per row with the relative root it was in, its name and the
    link target; nothing else is touched.
  config --json: {path, global, project, problems}, plus a write object on
    config add|remove: {scope, entry, change, path}.
    scope: "global" or "project", entry: the path as written, change: "added",
    "removed" or "unchanged" for a duplicate add, path: the agents.json file.
  mcp list --json: array with one object per server, always
    {name, enabled, transport, tools, tokens, endpoint, toolNames, measuredAt,
     lastUsed, id, agent, agentName, writable, scope, configPath, configLabel}.
    Rows cover every agent user config found on the machine. DSH rows carry
    measured schema data; other agents are read-only and keep tools, tokens,
    toolNames, measuredAt and lastUsed null or empty. id is unique for selection,
    agent is the key from agents --json, writable is true only for DSH, and
    configPath / configLabel name the file the row was read from. scope is
    always "global" in this release.
    endpoint: the stdio command line with its args, or the URL for an http
    server, null when the store records neither, toolNames: up to the first five
    names, from the store when it records them and otherwise from the last
    measurement, lastUsed: the stored last used value, null when the store
    records none, measuredAt: epoch seconds of the session that supplied the
    cost, null when the server has never been measured.
  usage --json: one object, always
    {window, counts, perRepo, note, skippedFiles, skippedLines, totals, days,
     sessions, topSkills}, plus repo on a --repo read.
    totals: {sessions, calls, tokensIn, tokensOut, cacheHits, cacheRead}, where
    sessions counts transcript files, calls counts skill tool calls, cacheHits
    counts assistant responses that read a cache, cacheRead sums cache read
    tokens. days: newest first, at most 120, one {date, calls, tokens} per local
    date. sessions: newest first, one {id, when, calls, tokensIn, tokensOut,
    cacheHit, transcript} per transcript file, where when is epoch seconds from
    the transcript's session record (file mtime when it has none) and cacheHit
    is a 0..1 ratio or null. topSkills: the first 10 skills by calls, descending.
    A transcript without token fields contributes zeros, not an error.
"""
import argparse
import datetime
import filecmp
import json
import os
import shutil
import subprocess
import tempfile
import sys
import time
from pathlib import Path

LIBRARY = ".agents/library/skills"
PROFILES = ".agents/skill-profiles"
STATE = ".agents/skill-state.json"
POOL = ".dsh/skills-ondemand"
ARCHIVE = ".dsh/skill-archive"
# Version updates keep the replaced copy here. Import keeps its own layout under
# ~/.dsh/import-backup; both are documented and neither one moves.
BACKUPS = ".agents/skilldeck/backups"
MCP_STORE = ".dsh/storages/mcp_manager.json"
# Core roots skilldeck always writes: DSH, plus the shared project root that a
# dozen agents read. Everything else comes from agent_registry, and only for
# agents installed on this machine.
GLOBAL_TARGETS = [".dsh/skills", ".agents/skills"]
PROJECT_TARGETS = [".agents/skills", ".claude/skills", ".opencode/skills",
                   ".omp/skills", ".codex/skills", ".pi/skills", ".grok/skills"]

# Groups are the collection a skill came from: "addyosmani/agent-skills",
# "rewrite-rs/skills", and so on. Only sources whose repo name is opaque need a
# friendlier label, so the rest use owner/repo verbatim.
SOURCE_LABEL = {
    "tersio/pstack": "pstack (Lauren)",
    "obra/superpowers": "superpowers (obra)",
}
LOCAL_LABEL = "local (hand-written)"


def skill_sources(home: Path) -> dict[str, tuple[str, str]]:
    """name -> (source, owner label) from the skill lock, empty when unknown."""
    p = home / ".agents/.skill-lock.json"
    try:
        entries = (json.loads(p.read_text()) or {}).get("skills", {})
    except (OSError, ValueError):
        return {}
    out = {}
    for name, ent in entries.items():
        src = ent.get("source") or ""
        if not src:
            continue
        out[name] = (src, SOURCE_LABEL.get(src, src))
    return out


# Which agent reads a given root. The tree view groups skills by these names.
ROOT_OWNER = {
    ".dsh/skills": "DSH",
    ".agents/skills": "DSH",
    ".claude/skills": "Claude Code",
    ".config/opencode/skills": "OpenCode",
    ".opencode/skills": "OpenCode",
    ".omp/agent/skills": "OMP",
    ".omp/skills": "OMP",
    ".pi/agent/skills": "Pi",
    ".pi/skills": "Pi",
    ".codex/skills": "Codex",
    ".grok/skills": "Grok",
}


import re

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def validate_name(name: str, kind: str = "name") -> str:
    """Reject path traversal, separators, and hidden names before joining paths."""
    if not isinstance(name, str) or not SAFE_NAME_RE.match(name) or ".." in name:
        raise SystemExit(f"invalid {kind}: {name!r}")
    return name


def _atomic_write(path: Path, content: str, mode: int | None = None) -> None:
    """Write via a random temp file in the same dir and replace atomically."""
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        if mode is not None:
            os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf8") as f:
            f.write(content)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def library_root(home: Path) -> Path:
    return home / LIBRARY


def _skill_desc_bytes(path: Path) -> int:
    f = path / "SKILL.md"
    return f.stat().st_size if f.is_file() else 0


def _folder_bytes(path: Path) -> int:
    """Total size of the regular files under one skill folder.

    Symlinks are skipped because their content is not inside this folder, and a
    file whose real path leaves the folder is not part of this skill. A folder
    that cannot be read contributes 0 instead of failing the scan.
    """
    try:
        root = os.path.realpath(path)
        if not (path / "SKILL.md").is_file() or not os.path.isdir(root):
            return 0
        total = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames
                           if not os.path.islink(os.path.join(dirpath, d))]
            for name in filenames:
                full = os.path.join(dirpath, name)
                try:
                    if os.path.islink(full):
                        continue
                    real = os.path.realpath(full)
                    if not real.startswith(root + os.sep):
                        continue
                    total += os.stat(real).st_size
                except OSError:
                    continue
        return total
    except OSError:
        return 0


def _is_link_to(link: Path, target: Path) -> bool:
    return link.is_symlink() and os.path.realpath(link) == os.path.realpath(target)


def library_names(home: Path) -> list[str]:
    lib = library_root(home)
    if not lib.is_dir():
        return []
    return sorted(p.name for p in lib.iterdir()
                  if not p.name.startswith(".") and (p / "SKILL.md").is_file())


# ---------------------------------------------------------------- state

def load_state(home: Path) -> dict:
    p = home / STATE
    try:
        st = json.loads(p.read_text())
    except (OSError, ValueError):
        st = {}
    st.setdefault("version", 1)
    st.setdefault("profiles", {"active": None, "perRepo": {}})
    st.setdefault("global", [])
    st.setdefault("favorites", [])
    st.setdefault("tags", {})
    st.setdefault("whitelist", {"skills": [], "mcp": []})
    st["whitelist"].setdefault("skills", [])
    st["whitelist"].setdefault("mcp", [])
    st.setdefault("archived", {})
    st.setdefault("mcpCache", {})
    st.setdefault("usage", {"window": "30d", "files": {}, "counts": {}, "perRepo": {}})
    return st


def save_state(home: Path, st: dict) -> None:
    _atomic_write(home / STATE, json.dumps(st, indent=2, sort_keys=True), mode=0o600)


# ---------------------------------------------------------------- scan

def scan(home: Path, repo: Path | None = None) -> list[dict]:
    """One row per skill with explicit scope.

    scope answers the only question that matters: is this skill loaded right
    now, and where?

      global  linked into user-level agent roots, so every session pays it
      project linked into this repository only
      both    global and this repository
      off     in the library but linked nowhere: installed, not loaded
      orphan  linked into an agent root but no longer in the library
    """
    rows: dict[str, dict] = {}

    def row(name: str) -> dict:
        return rows.setdefault(name, {"name": name, "global": [], "project": [],
                                      "pool": False, "archived": False,
                                      "library": False, "bytes": 0,
                                      "bodyBytes": 0, "links": {}, "targets": [],
                                      "dangling": []})

    bodies: dict[str, int] = {}

    def body_bytes(p: Path) -> int:
        # A link and the library folder it points at are the same tree.
        key = os.path.realpath(p)
        if key not in bodies:
            bodies[key] = _folder_bytes(p)
        return bodies[key]

    lib = library_root(home)
    arch = archive_library(home)
    if lib.is_dir():
        for p in sorted(lib.iterdir()):
            # The archive folder holds archived copies, not a skill of its own.
            if p.name.startswith(".") or p == arch:
                continue
            r = row(p.name)
            r["library"] = (p / "SKILL.md").is_file()
            r["bytes"] = max(r["bytes"], _skill_desc_bytes(p))
            r["bodyBytes"] = max(r["bodyBytes"], body_bytes(p))

    for t in global_targets(home):
        d = home / t
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.name.startswith("."):
                continue
            r = row(p.name)
            if p.is_symlink() and not p.exists():
                r["dangling"].append(t)
                continue
            if p.is_dir():
                r["global"].append(t)
                r["links"][t] = "link" if p.is_symlink() else "dir"
                r["targets"].append({"root": t, "scope": "global",
                                     "kind": "link" if p.is_symlink() else "dir",
                                     "path": str(p)})
                r["bytes"] = max(r["bytes"], _skill_desc_bytes(p))
                r["bodyBytes"] = max(r["bodyBytes"], body_bytes(p))

    if repo:
        for t in project_targets(repo, home):
            d = repo / t
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir()):
                if p.name.startswith("."):
                    continue
                r = row(p.name)
                if p.is_symlink() and not p.exists():
                    if t not in r["dangling"]:
                        r["dangling"].append(t)
                    continue
                if p.is_dir() and t not in r["project"]:
                    r["project"].append(t)
                    r["links"][t] = "link" if p.is_symlink() else "dir"
                    r["targets"].append({"root": t, "scope": "project",
                                         "kind": "link" if p.is_symlink() else "dir",
                                         "path": str(p)})
                    r["bytes"] = max(r["bytes"], _skill_desc_bytes(p))
                    r["bodyBytes"] = max(r["bodyBytes"], body_bytes(p))

    for name in list(rows):
        if (home / POOL / name).is_dir():
            rows[name]["pool"] = True
        if (home / ARCHIVE / name).is_dir():
            rows[name]["archived"] = True

    lib_root = os.path.realpath(library_root(home))
    st = load_state(home)
    whitelist = st["whitelist"]["skills"]
    favorites = set(st.get("favorites") or [])
    tags = st.get("tags") or {}
    sources = skill_sources(home)
    out = []
    for name in sorted(rows):
        r = rows[name]
        has_global, has_project = bool(r["global"]), bool(r["project"])
        if has_global and has_project:
            scope = "both"
        elif has_global:
            scope = "global"
        elif has_project:
            scope = "project"
        elif r["archived"]:
            scope = "archived"
        elif r["pool"]:
            scope = "pool"
        elif r["dangling"]:
            scope = "broken"
        elif r["library"]:
            scope = "off"
        else:
            scope = "orphan"
        r["scope"] = scope
        r["loaded"] = scope in ("global", "project", "both")
        # Owners drive the tree view: one entry per agent that reads this skill.
        owners = {ROOT_OWNER.get(t, t) for t in r["global"] + r["project"]}
        r["owners"] = sorted(owners)
        # owner is the collection the skill was installed from: addyosmani,
        # rewrite-rs, pstack, or local for hand-written skills.
        source, label = sources.get(name, ("", LOCAL_LABEL))
        r["source"] = source
        r["owner"] = label
        r["whitelisted"] = name in whitelist
        r["favorite"] = name in favorites
        r["tags"] = sorted(tags.get(name) or [])
        owned_link = False
        # realpath both sides: on macOS /var resolves to /private/var, so a raw
        # string prefix comparison would miss a link that is still ours.
        agents_root = os.path.realpath(home / ".agents")
        for t in r["dangling"]:
            # A link can live under $HOME or under the repo; check both.
            for base in ((home / t), (repo / t) if repo else None):
                if base is None:
                    continue
                p = base / name
                if not p.is_symlink():
                    continue
                if os.path.realpath(p).startswith(agents_root + os.sep):
                    owned_link = True
                    break
            if owned_link:
                break
        r["managed"] = r["library"] or bool(r["global"]) or bool(r["project"]) or owned_link
        out.append(r)
    return out


# ---------------------------------------------------------------- custom paths

SKILLDECK_CONFIG = ".config/skilldeck/agents.json"


def _clean_root(value: str) -> str | None:
    """A custom root must be relative and stay inside the home or the repo."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw or raw.startswith("~") or Path(raw).is_absolute():
        return None
    if ".." in Path(raw).parts:
        return None
    root = raw.strip("/")
    return root or None


def custom_targets(home: Path) -> dict:
    """Extra skill roots from ~/.config/skilldeck/agents.json.

    {"global": [".myskills/skills"], "project": [".myskills/skills"]}
    Bad entries are dropped rather than raising, so one typo cannot break the
    whole scan; config_problems() reports them for the CLI.
    """
    p = home / SKILLDECK_CONFIG
    try:
        data = json.loads(p.read_text())
    except (OSError, ValueError):
        return {"global": [], "project": []}
    out = {"global": [], "project": []}
    for key in ("global", "project"):
        values = data.get(key) or []
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list):
            continue
        for value in values:
            root = _clean_root(value)
            if root and root not in out[key]:
                out[key].append(root)
    return out


def config_problems(home: Path) -> list[str]:
    """Entries in agents.json that were ignored, so the CLI can say why."""
    p = home / SKILLDECK_CONFIG
    try:
        data = json.loads(p.read_text())
    except (OSError, ValueError):
        return []
    bad = []
    for key in ("global", "project"):
        values = data.get(key) or []
        if not isinstance(values, list):
            bad.append(f"{key}: not a list")
            continue
        for value in values:
            if _clean_root(value) is None:
                bad.append(f"{key}: ignored {value!r}")
    return bad


CONFIG_SCOPES = ("global", "project")


def _config_for_edit(home: Path) -> dict:
    """Read agents.json for editing. Unreadable content is refused, never replaced."""
    p = home / SKILLDECK_CONFIG
    try:
        text = p.read_text(encoding="utf8")
    except FileNotFoundError:
        text = "{}"
    except OSError as exc:
        raise SystemExit(f"cannot read config {p}: {exc}") from exc
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise SystemExit(f"config {p} is not valid JSON; fix it before editing: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"config {p} is not a JSON object; fix it before editing")
    for key in CONFIG_SCOPES:
        values = data.get(key)
        if values is None:
            data[key] = []
        elif isinstance(values, str):
            data[key] = [values]
        elif not isinstance(values, list):
            raise SystemExit(f"config {p} has {key}: not a list; fix it before editing")
    ordered = {key: data[key] for key in CONFIG_SCOPES}
    ordered.update({k: v for k, v in data.items() if k not in CONFIG_SCOPES})
    return ordered


def config_edit(home: Path, action: str, scope: str, entry: str) -> dict:
    """Add or remove one custom skill root.

    Validation is _clean_root, the rule the reader applies, so every written
    entry is one the scan will use. Adding a path already listed is a no-op;
    removing one that is not listed is an error.
    """
    if action not in ("add", "remove"):
        raise SystemExit(f"config action must be add or remove, not {action!r}")
    if scope not in CONFIG_SCOPES:
        raise SystemExit(f"config scope must be global or project, not {scope!r}")
    root = _clean_root(entry)
    if root is None:
        raise SystemExit(
            f"refuse: {entry!r} must be a relative path inside the home or the repo, "
            "with no leading ~ and no ..")
    p = home / SKILLDECK_CONFIG
    data = _config_for_edit(home)
    values = data[scope]
    same = [i for i, value in enumerate(values) if _clean_root(value) == root]
    if action == "add":
        change = "unchanged"
        if not same:
            values.append(root)
            change = "added"
    else:
        if not same:
            listed = ", ".join(sorted(custom_targets(home)[scope])) or "none"
            raise SystemExit(f"{root} is not a {scope} path in {p} (have: {listed})")
        for i in reversed(same):
            del values[i]
        change = "removed"
    if change != "unchanged":
        _atomic_write(p, json.dumps(data, indent=2) + "\n", mode=0o600)
    return {"scope": scope, "entry": root, "change": change, "path": str(p)}

# ---------------------------------------------------------------- targets

def _registry():
    """Import the agent table without a package."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import agent_registry
    return agent_registry


def global_targets(home: Path) -> list[str]:
    """Every user-level skill root to write, for installed agents only.

    Writing sixty-five roots for one global skill would be noise: most do not
    exist, and a repository root is shared by a dozen agents. Start from the core
    pair, then add the roots of agents detected on this machine.
    """
    reg = _registry()
    out = list(GLOBAL_TARGETS)
    for row in reg.AGENTS:
        glob = row[3]
        if not glob or glob in out:
            continue
        d = reg.home_of(row, home)
        if d is not None and d.is_dir():
            out.append(glob)
    for root in custom_targets(home)["global"]:
        if root not in out:
            out.append(root)
    return out


def project_targets(repo: Path, home: Path | None = None) -> list[str]:
    """Project skill roots to write: the defaults, plus ones the repo already has."""
    reg = _registry()
    extra = []
    for row in reg.AGENTS:
        p = row[2]
        if p and p not in PROJECT_TARGETS and p not in extra:
            extra.append(p)
    # Write the two defaults always; the rest only when the repo already has the
    # directory, so a repository never grows six dot-dirs it did not have.
    out = [t for t in PROJECT_TARGETS
           if t in DEFAULT_PROJECT_TARGETS or (repo / t).is_dir()]
    for p in extra:
        if (repo / p).is_dir() and p not in out:
            out.append(p)
    for root in custom_targets(home or Path.home())["project"]:
        if root not in out:
            out.append(root)
    return out

# ---------------------------------------------------------------- links

# Writing six dot-dirs into every repo is noise. A project target is written
# only when it already exists, or when it is one of the two agent homes in use.
DEFAULT_PROJECT_TARGETS = [".agents/skills", ".claude/skills"]





def _refuse_whitelisted(home: Path, name: str) -> None:
    if name in load_state(home)["whitelist"]["skills"]:
        raise SystemExit(f"refuse: {name} is whitelisted; remove it from the whitelist first")


def _root_scope(home: Path, repo: Path, root: str,
                scope: str | None = None) -> tuple[str, str]:
    """Scope and cleaned path for one named --root.

    A root can be valid in both sets: .claude/skills is a home folder for a
    global skill and a repository folder for a project one. Without an explicit
    scope the old rule still applies, global first, because the TUI and the
    all-root commands depend on it. The desktop sends --scope for a named root,
    so its project toggle never writes the home twin.
    """
    clean = _clean_root(root)
    if clean is None:
        raise SystemExit(f"invalid root: {root}")
    globals_ = global_targets(home)
    projects = project_targets(repo, home)
    reg = _registry()
    all_globals = list(dict.fromkeys(globals_ + [row[3] for row in reg.AGENTS if row[3]]))
    all_projects = list(dict.fromkeys(projects + PROJECT_TARGETS + [row[2] for row in reg.AGENTS if row[2]]))
    if scope == "global":
        if clean not in all_globals:
            raise SystemExit(
                f"unknown global root: {clean}; global roots: {', '.join(globals_)}")
        return clean, "global"
    if scope == "project":
        if clean not in all_projects:
            raise SystemExit(
                f"unknown project root: {clean}; project roots: {', '.join(projects)}")
        return clean, "project"
    if clean in globals_:
        return clean, "global"
    if clean in projects:
        return clean, "project"
    raise SystemExit(
        f"unknown root: {clean}; global roots: {', '.join(globals_)}; "
        f"project roots: {', '.join(projects)}")


def _ensure_link(dst: Path, src: Path, tolerate_real: bool = False) -> str:
    """Point dst at src and return the action word.

    Shared by `global on` and `attach` so a real folder is refused the same way
    and an existing correct link is an ok, not a relink.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink():
        if _is_link_to(dst, src):
            return "ok"
        dst.unlink()
    elif dst.exists():
        if tolerate_real:
            return "skip real dir"
        raise SystemExit(f"refuse: real file/dir exists at {dst}")
    os.symlink(src, dst)
    return "linked"


def _remove_link(dst: Path) -> str:
    """Remove a symlink, leave a real file or folder in place."""
    if dst.is_symlink():
        dst.unlink()
        return "removed"
    if dst.exists():
        return "skip real dir"
    return ""


def attach(home: Path, name: str, repo: Path, tolerate_real: bool = False,
           root: str | None = None, scope: str | None = None) -> list[str]:
    validate_name(name, "skill")
    src = library_root(home) / name
    if not src.is_dir():
        raise SystemExit(f"not in library: {src}")
    known = project_targets(repo, home)
    if root is not None:
        clean, found = _root_scope(home, repo, root, scope)
        if found == "global":
            dst = home / clean / name
            return [f"{_ensure_link(dst, src, tolerate_real)} {dst}"]
        known = [clean]
    done = []
    for t in known:
        dst = repo / t / name
        done.append(f"{_ensure_link(dst, src, tolerate_real)} {dst}")
    return done


def detach(home: Path, name: str, repo: Path, root: str | None = None,
           scope: str | None = None) -> list[str]:
    validate_name(name, "skill")
    src = library_root(home) / name
    done = []
    # Without a root this keeps the old target list exactly; a named root may be
    # a global target in the home or a project target in this repo.
    if root is not None:
        clean, found = _root_scope(home, repo, root, scope)
        if found == "global":
            _refuse_whitelisted(home, name)
            dst = home / clean / name
            action = _remove_link(dst)
            return [f"{action} {dst}"] if action else []
        known = [clean]
    else:
        known = project_targets(repo)
    for t in known:
        dst = repo / t / name
        # A symlink is the link itself, so off removes it even when it points
        # outside the library. A real folder is the skill and is never deleted.
        if dst.is_symlink():
            dst.unlink()
            done.append(f"removed {dst}")
        elif dst.exists():
            done.append(f"skip real dir {dst}")
    return done


def set_global(home: Path, name: str, on: bool, tolerate_real: bool = False) -> list[str]:
    validate_name(name, "skill")
    src = library_root(home) / name
    if not on:
        _refuse_whitelisted(home, name)
    done = []
    for t in global_targets(home):
        dst = home / t / name
        if on:
            if not src.is_dir():
                raise SystemExit(f"not in library: {src}")
            action = _ensure_link(dst, src, tolerate_real)
            done.append(f"{action} {dst}" if action == "skip real dir"
                        else f"global on {dst}")
        else:
            action = _remove_link(dst)
            if action == "removed":
                done.append(f"global off {dst}")
            elif action == "skip real dir":
                done.append(f"skip real dir {dst}")
    return done


def archive(home: Path, name: str) -> str:
    """Legacy single-copy archive under .dsh/skill-archive.

    The CLI archive command is archive_skill(), which records roots in state so
    unarchive can relink them; this stays for callers already on the old layout.
    """
    validate_name(name, "skill")
    src = library_root(home) / name
    dst = home / ARCHIVE / name
    if not src.is_dir():
        raise SystemExit(f"not in library: {src}")
    if dst.exists():
        raise SystemExit(f"archive already has {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return f"archived {dst}"


def restore(home: Path, name: str) -> str:
    validate_name(name, "skill")
    src = home / ARCHIVE / name
    dst = library_root(home) / name
    if not src.is_dir():
        raise SystemExit(f"not archived: {src}")
    if dst.exists():
        raise SystemExit(f"library already has {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    return f"restored {dst}"


def repair(home: Path) -> list[str]:
    """Repoint dangling links at the moved library, or report what cannot be fixed.

    The library used to live at ~/.agents/skills, which was also a DSH load root.
    Links created before the move still point there. When the same skill exists
    under ~/.agents/library/skills, relink; otherwise leave it alone and say so.
    """
    lib = library_root(home)
    old_lib = home / ".agents/skills"
    done = []
    # .agents/skills appears in both lists; report each root once.
    for t in dict.fromkeys(global_targets(home) + PROJECT_TARGETS):
        d = home / t
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not (p.is_symlink() and not p.exists()):
                continue
            target = os.path.realpath(p) if p.exists() else os.path.join(os.path.dirname(p), os.readlink(p))
            name = p.name
            if (lib / name / "SKILL.md").is_file():
                p.unlink()
                os.symlink(lib / name, p)
                done.append(f"relinked {p}")
            else:
                done.append(f"left {p} (no {name} in {lib.name}/{old_lib.name})")
    return done

def audit(home: Path) -> list[str]:
    """.agents/skills is both a global and a project root, so dedupe the paths."""
    bad = []
    for root in [home / t for t in dict.fromkeys(global_targets(home) + PROJECT_TARGETS)]:
        if root.is_dir():
            for p in root.iterdir():
                if p.is_symlink() and not p.exists():
                    bad.append(str(p))
    return bad


def _prune_roots(home: Path, repo: Path | None = None) -> list[tuple[Path, str]]:
    """(directory, relative root) for every root prune-links may clean."""
    out = []
    seen = set()
    candidates = [(home, t) for t in global_targets(home)]
    if repo is not None:
        candidates += [(repo, t) for t in project_targets(repo, home)]
    for base, rel in candidates:
        key = str(base / rel)
        if key not in seen:
            seen.add(key)
            out.append((base / rel, rel))
    return out


def prune_links(home: Path, repo: Path | None = None, root: str | None = None,
                dry_run: bool = False) -> dict:
    """Remove skill links whose target is gone, and nothing else.

    scan() reports those rows as scope "broken" at zero bytes; removing the link
    is the whole repair. A real folder and a link that resolves are never
    touched, and the library, the archive and the pool are never walked.
    """
    roots = _prune_roots(home, repo)
    clean = _clean_root(root) if root is not None else None
    if root is not None:
        if clean is None:
            raise SystemExit(f"invalid root: {root}")
        roots = [(d, rel) for d, rel in roots if rel == clean]
        if not roots:
            known = ", ".join(sorted({rel for _d, rel in _prune_roots(home, repo)}))
            raise SystemExit(f"unknown root: {clean}; known roots: {known}")
    removed = []
    for d, rel in roots:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not (p.is_symlink() and not p.exists()):
                continue
            removed.append({"root": rel, "name": p.name,
                            "target": os.readlink(p)})
            if not dry_run:
                p.unlink()
    return {"root": clean, "removed": removed, "dryRun": dry_run,
            "count": len(removed)}


def relink(home: Path, repo: Path, root: str | None = None,
           dry_run: bool = False) -> dict:
    """Repoint project links at the library when the content already matches.

    Only symlinks are candidates. A real folder is left for import, a missing
    target is left for prune-links, and a differing library copy stays a
    conflict instead of being overwritten.
    """
    lib = library_root(home)
    roots = [(repo / t, t) for t in project_targets(repo, home)]
    clean = _clean_root(root) if root is not None else None
    if root is not None:
        if clean is None:
            raise SystemExit(f"invalid root: {root}")
        roots = [(d, rel) for d, rel in roots if rel == clean]
    relinked, skipped = [], []
    for d, rel in roots:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if not p.is_symlink():
                continue
            name = p.name
            target = Path(os.path.realpath(p))
            if not p.exists():
                skipped.append({"root": rel, "name": name, "reason": "missing target"})
                continue
            src = lib / name
            if _is_link_to(p, src):
                skipped.append({"root": rel, "name": name, "reason": "already in library"})
                continue
            if not (src / "SKILL.md").is_file():
                skipped.append({"root": rel, "name": name, "reason": "no library copy"})
                continue
            if not _same_skill(target, src):
                skipped.append({"root": rel, "name": name, "reason": "content differs"})
                continue
            relinked.append({"root": rel, "name": name, "from": str(target),
                             "to": str(src)})
            if not dry_run:
                p.unlink()
                os.symlink(src, p)
    return {"root": clean, "relinked": relinked, "skipped": skipped,
            "dryRun": dry_run, "count": len(relinked)}


# ---------------------------------------------------------------- manage

ARCHIVE_LIB = ".agents/library/archive"


def archive_library(home: Path) -> Path:
    return home / ARCHIVE_LIB


def _entry_root(home: Path, repo: Path, root: str,
                scope: str | None = None) -> tuple[Path, str]:
    """(agent root directory, cleaned relative root) for one named --root."""
    clean, found = _root_scope(home, repo, root, scope)
    return (home if found == "global" else repo) / clean, clean


def _global_root(home: Path, root: str) -> tuple[Path, str]:
    """(directory, cleaned root) for a user-level root, refusing anything else."""
    clean = _clean_root(root)
    if clean is None:
        raise SystemExit(f"invalid root: {root}")
    known = global_targets(home)
    if clean not in known:
        raise SystemExit(f"unknown root: {clean}; global roots: {', '.join(known)}")
    return home / clean, clean


def _agent_roots(home: Path, repo: Path | None = None) -> list[tuple[Path, str, str]]:
    """(base, relative root, scope) for every agent root this home/repo writes."""
    roots = [(home, t, "global") for t in global_targets(home)]
    if repo is not None:
        roots += [(repo, t, "project") for t in project_targets(repo, home)]
    return roots


def _link_roots(home: Path, repo: Path | None = None) -> list[Path]:
    """Every directory that can hold an entry for a skill: library first."""
    out = [library_root(home)]
    for base, rel, _scope in _agent_roots(home, repo):
        d = base / rel
        if d not in out:
            out.append(d)
    return out


def _links_to(home: Path, target: Path, repo: Path | None = None) -> list[Path]:
    """Entries in the library and every agent root that point at target."""
    want = os.path.realpath(target)
    out: list[Path] = []
    for d in _link_roots(home, repo):
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p not in out and p.is_symlink() and os.path.realpath(p) == want:
                out.append(p)
    return out


def _skill_state(home: Path, name: str) -> str:
    """Plain words for where one skill is, so a refusal can name its state."""
    if (load_state(home).get("archived") or {}).get(name):
        return "archived"
    lib = library_root(home) / name
    if lib.exists() or lib.is_symlink():
        return "in the library"
    if _links_to(home, lib):
        return "linked from an agent root"
    return "not installed"


def _under(path: str, base: str) -> bool:
    """True when path is base or below it, after resolving symlinks."""
    real = os.path.realpath(path)
    return real == base or real.startswith(base + os.sep)


def _same_tree(a: Path, b: Path) -> bool:
    """Same regular files with the same bytes, wherever the folders came from."""
    if not (a.is_dir() and b.is_dir()):
        return False
    stack = [filecmp.dircmp(Path(os.path.realpath(a)), Path(os.path.realpath(b)))]
    while stack:
        cmp = stack.pop()
        if cmp.left_only or cmp.right_only or cmp.funny_files:
            return False
        _match, mismatch, errors = filecmp.cmpfiles(
            cmp.left, cmp.right, cmp.common_files, shallow=False)
        if mismatch or errors:
            return False
        stack.extend(cmp.subdirs.values())
    return True


def _refuse_not_skill(path: Path) -> None:
    """A skill folder is SKILL.md with frontmatter; anything else is refused."""
    skill_md = path / "SKILL.md"
    if not skill_md.is_file():
        raise SystemExit(f"refuse: {path} has no SKILL.md")
    try:
        text = skill_md.read_text(encoding="utf8", errors="replace")
    except OSError as exc:
        raise SystemExit(f"refuse: cannot read {skill_md}: {exc}") from exc
    lines = [line.strip() for line in text.splitlines()]
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise SystemExit(f"refuse: {skill_md} has no frontmatter")


def adopt(home: Path, name: str, repo: Path, root: str,
          scope: str | None = None) -> dict:
    """Move a real skill folder from an agent root into the library, then link it.

    The library keeps the name: an existing library copy is never overwritten. A
    real folder with the same content is replaced by the link, and one that
    differs is left alone with a refusal. Nothing leaves the machine: the folder
    either becomes the library copy or stays where it is.
    """
    validate_name(name, "skill")
    d, rel = _entry_root(home, repo, root, scope)
    dst = d / name
    if dst.is_symlink():
        raise SystemExit(f"refuse: {dst} is already a symlink")
    if not dst.exists():
        raise SystemExit(f"refuse: no skill folder at {dst}")
    if not dst.is_dir():
        raise SystemExit(f"refuse: {dst} is not a folder")
    _refuse_not_skill(dst)
    lib = library_root(home) / name
    if lib.is_symlink():
        raise SystemExit(f"refuse: library path {lib} is a symlink")
    if lib.exists():
        if not lib.is_dir():
            raise SystemExit(f"refuse: library path {lib} is not a folder")
        if not _same_tree(dst, lib):
            raise SystemExit(
                f"refuse: library {lib} holds a different folder; it is kept and "
                f"{dst} is left alone")
        shutil.rmtree(dst)
        moved = False
    else:
        lib.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dst), str(lib))
        moved = True
    os.symlink(lib, dst)
    return {"name": name, "root": rel, "moved": moved, "linked": True}


def archived_list(home: Path) -> list[dict]:
    """Skills that were disabled, read from state for the archived group."""
    st = load_state(home)
    rows = []
    for name, entry in sorted((st.get("archived") or {}).items()):
        path = Path(entry.get("path", ""))
        rows.append({
            "name": name,
            "path": str(path),
            "roots": entry.get("roots") or [],
            "when": entry.get("when"),
            "exists": path.exists(),
        })
    return rows

def archive_skill(home: Path, name: str, root: str | None = None,
                  force: bool = False, repo: Path | None = None) -> dict:
    """Move a library copy into the archive and unlink every root pointing at it.

    A link named after another skill points at the same folder; removing it would
    break that skill's entry, so it is refused unless force is set. Only the
    roots that actually had a link are recorded, so unarchive relinks exactly
    what was there and not a root that never loaded the skill. A repo narrows the
    link work to that repository: only its project links are detached and
    recorded, global links stay, and a repo with no link is not an error because
    the library copy is the thing being archived.
    """
    validate_name(name, "skill")
    lib = library_root(home) / name
    if not lib.is_dir():
        raise SystemExit(f"not in library: {lib}")
    st = load_state(home)
    if name in (st.get("archived") or {}):
        raise SystemExit(f"refuse: {name} is already archived")
    if repo is not None:
        visited = [(repo / t, t) for t in project_targets(repo, home)]
    elif root is not None:
        d, rel = _global_root(home, root)
        visited = [(d, rel)]
    else:
        visited = [(home / t, t) for t in global_targets(home)]
    all_links = _links_to(home, lib, repo)
    others = [p for p in all_links if p.name != name]
    if others and not force:
        raise SystemExit(
            f"refuse: {lib} is linked by another skill: "
            + ", ".join(str(p) for p in others) + "; rerun with --force to take them")
    dirs = [d for d, _rel in visited]
    links = [p for p in all_links if p.parent in dirs]
    if root is not None and not links:
        raise SystemExit(f"refuse: no link to {name} in {rel}")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = archive_library(home) / f"{name}-{stamp}"
    n = 1
    while dest.exists():
        dest = archive_library(home) / f"{name}-{stamp}-{n}"
        n += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(lib), str(dest))
    removed = []
    for p in links:
        p.unlink()
        removed.append(str(p))
    # Absolute: unarchive resolves these without knowing the current directory.
    roots = [str(d) for d, _rel in visited if any(p.parent == d for p in links)]
    st["archived"][name] = {
        "name": name,
        "path": str(dest),
        "roots": roots,
        "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    save_state(home, st)
    return {"name": name, "path": str(dest), "links": removed}


def unarchive_skill(home: Path, name: str, root: str | None = None,
                    repo: Path | None = None) -> dict:
    """Put an archived library copy back and relink the roots archive recorded.

    A repo relinks only the recorded roots inside that repository. Roots outside
    it are left alone: the library copy returns to the same path, so a link that
    archive --repo kept starts working again without being touched.
    """
    validate_name(name, "skill")
    st = load_state(home)
    ent = (st.get("archived") or {}).get(name)
    if not ent:
        raise SystemExit(f"not archived: {name}")
    if not ent.get("path"):
        raise SystemExit(f"refuse: {name} is archived without a recorded path")
    src = Path(ent["path"])
    if not src.is_dir():
        raise SystemExit(f"refuse: archived folder is gone: {src}")
    lib = library_root(home) / name
    if lib.exists() or lib.is_symlink():
        raise SystemExit(f"refuse: library already has {lib}")
    lib.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(lib))
    if root is not None:
        roots = [str(_global_root(home, root)[0])]
    elif repo is not None:
        base = os.path.realpath(repo)
        roots = [r for r in (ent.get("roots") or []) if _under(r, base)]
    else:
        roots = list(ent.get("roots") or [])
    links, skipped = [], []
    for value in roots:
        d = Path(value)
        dst = d / name
        if dst.is_symlink():
            dst.unlink()
        elif dst.exists():
            skipped.append(str(dst))
            continue
        d.mkdir(parents=True, exist_ok=True)
        os.symlink(lib, dst)
        links.append(str(dst))
    st["archived"].pop(name, None)
    if not st["archived"]:
        st.pop("archived")
    save_state(home, st)
    return {"name": name, "path": str(lib), "links": links, "skipped": skipped}


def delete_skill(home: Path, name: str, yes: bool = False) -> dict:
    """Remove a live skill for good: library copy and every link to it.

    Without yes this only reports the plan, because the library copy is the one
    the skill was installed from. An archived skill is refused, because uninstall
    is two steps: archive, then purge. So this never removes an archived copy and
    purge never removes a live one. Links are removed, real folders in agent
    roots are not touched, and the name is dropped from state so nothing points
    at a skill that is gone. A whitelisted skill is refused; unwhitelist first.
    """
    validate_name(name, "skill")
    _refuse_whitelisted(home, name)
    lib = library_root(home) / name
    st = load_state(home)
    if (st.get("archived") or {}).get(name):
        raise SystemExit(
            f"refuse: {name} is archived; use purge to remove the archived copy")
    targets: list[Path] = []
    if lib.exists() or lib.is_symlink():
        targets.append(lib)
        targets += [p for p in _links_to(home, lib) if p != lib]
    removed = [str(p) for p in targets]
    if not removed:
        raise SystemExit(f"refuse: {name} is not in the library or linked")
    if not yes:
        return {"name": name, "removed": removed, "dryRun": True}
    for p in targets:
        if p.is_symlink() or p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
    st["favorites"] = [f for f in st.get("favorites") or [] if f != name]
    tags = st.get("tags") or {}
    tags.pop(name, None)
    st["tags"] = tags
    save_state(home, st)
    return {"name": name, "removed": removed, "dryRun": False}


def purge_skill(home: Path, name: str, yes: bool = False) -> dict:
    """Remove the archived copy for good, the second step of uninstall.

    Without yes this only reports the plan, like delete. A skill that is not
    archived is refused with the state it is in, so purge cannot stand in for
    delete and the two commands never remove the same copy.
    """
    validate_name(name, "skill")
    _refuse_whitelisted(home, name)
    st = load_state(home)
    ent = (st.get("archived") or {}).get(name)
    if not ent:
        raise SystemExit(f"refuse: {name} is not archived; it is {_skill_state(home, name)}")
    if not ent.get("path"):
        raise SystemExit(f"refuse: {name} is archived without a recorded path")
    dest = Path(ent["path"])
    if not yes:
        return {"name": name, "path": str(dest), "dryRun": True, "purged": False}
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        shutil.rmtree(dest)
    st["favorites"] = [f for f in st.get("favorites") or [] if f != name]
    tags = st.get("tags") or {}
    tags.pop(name, None)
    st["tags"] = tags
    st["archived"].pop(name, None)
    if not st["archived"]:
        st.pop("archived")
    save_state(home, st)
    return {"name": name, "path": str(dest), "dryRun": False, "purged": True}


def copy_skill(home: Path, name: str, repo: Path, to: str,
               as_copy: bool = False, scope: str | None = None) -> dict:
    """Link a library skill into another agent root, or copy it as a real folder.

    A copy never overwrites: an existing entry is a refusal, and a link refuses a
    real folder the engine did not create.
    """
    validate_name(name, "skill")
    src = library_root(home) / name
    if not src.is_dir():
        raise SystemExit(f"not in library: {src}")
    d, rel = _entry_root(home, repo, to, scope)
    dst = d / name
    if as_copy:
        if dst.exists() or dst.is_symlink():
            raise SystemExit(f"refuse: {dst} already exists; a copy never overwrites")
        d.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst, symlinks=False)
        return {"name": name, "root": rel, "action": "copied"}
    return {"name": name, "root": rel, "action": _ensure_link(dst, src)}


def cleanup_skill(home: Path, name: str, repo: Path, keep: str,
                  dry_run: bool = False, force: bool = False) -> dict:
    """Keep one root primary and collapse the roots that hold the same skill.

    The kept root is adopted into the library when it holds a real folder, so the
    library owns the single copy. A duplicate symlink is removed; a duplicate
    real folder is moved to the backup root first and replaced with a symlink, so
    its content stays recoverable. A root whose content differs is left alone
    unless force is set.
    """
    validate_name(name, "skill")
    kept_dir, keep_rel = _entry_root(home, repo, keep)
    keep_dst = kept_dir / name
    lib = library_root(home) / name
    if keep_dst.is_symlink():
        if not keep_dst.exists():
            raise SystemExit(f"refuse: {keep_dst} is a broken symlink")
        if not lib.is_dir():
            raise SystemExit(f"refuse: library has no {name}; keep a real folder to adopt")
        kept_action = "kept"
    elif keep_dst.is_dir():
        if lib.is_dir() and not _same_tree(keep_dst, lib):
            raise SystemExit(
                f"refuse: library {lib} holds a different folder; it is kept and "
                f"{keep_dst} is left alone")
        kept_action = "would-adopt" if dry_run else "adopted"
        if not dry_run:
            adopt(home, name, repo, keep)
    elif keep_dst.exists():
        raise SystemExit(f"refuse: {keep_dst} is not a folder")
    else:
        raise SystemExit(f"refuse: no entry for {name} at {keep_dst}")
    ref = lib if lib.is_dir() else keep_dst
    changed = [{"root": keep_rel, "action": kept_action}]
    for base, rel, _scope in _agent_roots(home, repo):
        p = base / rel / name
        if p.parent == kept_dir:
            continue
        if not p.is_symlink() and not p.exists():
            continue
        same = p.exists() and _same_tree(p, ref)
        if not same and not force:
            changed.append({"root": rel, "action": "skip different"})
            continue
        if p.is_symlink():
            if not dry_run:
                p.unlink()
            changed.append({"root": rel,
                            "action": "would-remove" if dry_run else "removed"})
            continue
        if not dry_run:
            backup = _backup_dir(home, name)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(backup))
            os.symlink(lib, p)
        changed.append({"root": rel,
                        "action": "would-replace" if dry_run else "replaced"})
    return {"name": name, "kept": keep_rel, "changed": changed}


# ---------------------------------------------------------------- profiles

def profiles_dir(home: Path) -> Path:
    return home / PROFILES


def list_profiles(home: Path) -> list[str]:
    d = profiles_dir(home)
    return sorted(p.stem for p in d.glob("*.json")) if d.is_dir() else []


def load_profile(home: Path, name: str) -> dict:
    validate_name(name, "profile")
    p = profiles_dir(home) / f"{name}.json"
    if not p.is_file():
        raise SystemExit(f"no profile: {name} (have: {', '.join(list_profiles(home)) or 'none'})")
    try:
        prof = json.loads(p.read_text())
    except ValueError as e:
        raise SystemExit(f"profile {name} is not valid JSON: {e}")
    prof.setdefault("global", [])
    prof.setdefault("project", [])
    prof.setdefault("mcp", [])
    prof["name"] = prof.get("name", name)
    return prof


def profile_summary(home: Path, name: str) -> dict:
    """A profile as a listing wants it: its stored keys plus file mtime and skill count."""
    prof = load_profile(home, name)
    try:
        prof["updatedAt"] = int((profiles_dir(home) / f"{name}.json").stat().st_mtime)
    except OSError:
        prof["updatedAt"] = 0
    # a skill listed in both scopes still loads once
    prof["skills"] = len(set(prof["global"]) | set(prof["project"]))
    return prof


def validate_profile(home: Path, prof: dict) -> None:
    lib = library_root(home)
    names = prof["global"] + prof["project"]
    for n in names:
        validate_name(n, "skill")
    missing = [n for n in names if not (lib / n / "SKILL.md").is_file()]
    if missing:
        raise SystemExit(f"profile {prof['name']} names skills missing from the library: "
                         + ", ".join(sorted(set(missing))))
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise SystemExit(f"profile {prof['name']} repeats: " + ", ".join(sorted(dupes)))


def profile_save(home: Path, name: str, description: str = "",
                 global_: list[str] | None = None,
                 project: list[str] | None = None,
                 mcp: list[str] | None = None) -> dict:
    """Create or overwrite one profile file, atomically with mode 0600."""
    validate_name(name, "profile")
    prof = {"name": name, "description": description,
            "global": list(global_ or []), "project": list(project or []),
            "mcp": sorted(set(mcp or []))}
    validate_profile(home, prof)
    for server in prof["mcp"]:
        validate_name(server, "mcp")
    p = profiles_dir(home) / f"{name}.json"
    created = not p.is_file()
    _atomic_write(p, json.dumps(prof, indent=2) + "\n", mode=0o600)
    return {"profile": name, "path": str(p), "created": created}


def profile_duplicate(home: Path, name: str, new_name: str) -> dict:
    """Copy a profile under a new name; the source stays untouched."""
    prof = load_profile(home, name)
    validate_name(new_name, "profile")
    p = profiles_dir(home) / f"{new_name}.json"
    if p.exists():
        raise SystemExit(f"profile already exists: {new_name}")
    prof["name"] = new_name
    _atomic_write(p, json.dumps(prof, indent=2) + "\n", mode=0o600)
    return {"profile": new_name, "from": name, "path": str(p), "created": True}


def wl_add(home: Path, kind: str, name: str) -> list[str]:
    """Whitelist entries always load, whatever profile is active."""
    validate_name(name, kind)
    st = load_state(home)
    wl = st["whitelist"]
    if kind == "skills":
        if not (library_root(home) / name / "SKILL.md").is_file():
            raise SystemExit(f"not in library: {library_root(home) / name}")
        if name not in wl["skills"]:
            wl["skills"].append(name)
            wl["skills"].sort()
        save_state(home, st)
        set_global(home, name, True, tolerate_real=True)
        return [f"whitelisted skill {name}"]
    if name not in wl["mcp"]:
        wl["mcp"].append(name)
        wl["mcp"].sort()
    save_state(home, st)
    return [f"whitelisted mcp {name}"] + mcp_toggle_lines(mcp_toggle(home, name, True))


def wl_remove(home: Path, kind: str, name: str) -> list[str]:
    st = load_state(home)
    wl = st["whitelist"]
    if name not in wl[kind]:
        raise SystemExit(f"{name} is not whitelisted")
    wl[kind].remove(name)
    save_state(home, st)
    return [f"removed {name} from the {kind} whitelist; it keeps its current state"]


def profile_apply(home: Path, name: str, repo: Path | None, include_global: bool) -> list[str]:
    prof = load_profile(home, name)
    validate_profile(home, prof)
    st = load_state(home)
    wl = st["whitelist"]
    done = []
    if include_global:
        # Switching profiles replaces the global set, except for whitelisted
        # skills: those survive every switch by design.
        keep = set(prof["global"]) | set(wl["skills"])
        for row in scan(home, repo):
            if row["global"] and row["name"] not in keep:
                done += set_global(home, row["name"], False)
        for n in sorted(set(prof["global"]) | set(wl["skills"])):
            if (library_root(home) / n / "SKILL.md").is_file():
                done += set_global(home, n, True, tolerate_real=True)
    if repo:
        for n in prof["project"]:
            done += attach(home, n, repo, tolerate_real=True)
    st["profiles"]["active"] = name
    if repo:
        st["profiles"]["perRepo"][str(repo)] = name
    if include_global:
        st["global"] = sorted(set(prof["global"]) | set(wl["skills"]))
    # whitelisted MCP servers stay on across profile switches
    wanted_mcp = set(prof.get("mcp", [])) | set(wl["mcp"])
    st["mcp"] = sorted(wanted_mcp)
    for server in sorted(wanted_mcp):
        try:
            done += mcp_toggle_lines(mcp_toggle(home, server, True))
        except SystemExit as e:
            done.append(str(e))
    save_state(home, st)
    return done or [f"profile {name}: nothing to do"]


# ---------------------------------------------------------------- mcp

MCP_TOGGLE_NOTE = ("a running agent can rewrite its own MCP configuration and may revert this "
                   "toggle; tell the owner and do not retry silently")


def mcp_store(home: Path) -> Path:
    return home / MCP_STORE


def mcp_rows(home: Path) -> list[dict]:
    rows: list[dict] = []
    p = mcp_store(home)
    if p.is_file():
        try:
            d = json.loads(p.read_text())
        except ValueError:
            d = {}
        servers = d.get("tables", {}).get("servers", {})
        cache = load_state(home).get("mcpCache", {}).get("servers", {})
        try:
            label = "~/" + str(p.relative_to(home))
        except ValueError:
            label = str(p)
        for name in sorted(servers):
            s = servers[name]
            c = cache.get(name, {})
            cmd = s.get("command")
            endpoint = (" ".join([str(cmd)] + [str(a) for a in s.get("args") or []]) if cmd
                        else s.get("url") or None)
            stored = s.get("toolNames") or []
            names = [str(t.get("name") if isinstance(t, dict) else t) for t in stored]
            if not names:
                names = [str(n) for n in c.get("toolNames") or []]
            rows.append({"name": name, "enabled": bool(s.get("enabled")),
                         "transport": s.get("transport"), "tools": c.get("tools"),
                         "tokens": c.get("tokens"), "endpoint": endpoint,
                         "toolNames": [n for n in names if n][:5],
                         "measuredAt": c.get("at") or c.get("measuredAt"),
                         "lastUsed": s.get("lastUsed") or c.get("lastUsed"),
                         "id": name, "agent": "dsh", "agentName": "DSH",
                         "writable": True, "scope": "global",
                         "configPath": str(p), "configLabel": label})
    import mcp_inventory
    rows.extend(mcp_inventory.rows(home))
    return rows


def _system_prompt(lines: list[str]) -> str | None:
    """Newest system message text in one transcript, or None."""
    for line in reversed(lines):
        if '"system/message"' not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        content = (record.get("data") or {}).get("message", {}).get("content") or []
        parts = [block["text"] for block in content
                 if isinstance(block, dict) and isinstance(block.get("text"), str) and block["text"]]
        if parts:
            return "\n".join(parts)
    return None


def _mcp_last_used(lines: list[str], fallback_mtime: int) -> dict[str, int]:
    """Latest call timestamp (unix seconds) per MCP server in one transcript."""
    used: dict[str, int] = {}
    for line in lines:
        if "mcp__" not in line:
            continue
        if '"tool/ptc-dispatch"' not in line and '"tool/call"' not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if record.get("type") not in ("tool/ptc-dispatch", "tool/call"):
            continue
        name = (record.get("data") or {}).get("name") or ""
        if not isinstance(name, str) or not name.startswith("mcp__"):
            continue
        parts = name.split("__")
        if len(parts) < 2 or not parts[1]:
            continue
        stamp = record.get("time")
        if isinstance(stamp, (int, float)) and stamp > 0:
            ts = int(stamp // 1000) if stamp > 10**11 else int(stamp)
        else:
            ts = fallback_mtime
        server = parts[1]
        if ts > used.get(server, 0):
            used[server] = ts
    return used


def _mcp_schema_costs(text: str) -> dict[str, dict]:
    """Per-server tool count and schema chars from one system message.

    One tool appears twice: once in ToolArgsMap, once in ToolOutputMap. Both
    segments are real prompt cost, but the count is per distinct name.
    """
    import re
    args_start = text.find("interface ToolArgsMap")
    out_start = text.find("interface ToolOutputMap")
    segments = []
    if args_start >= 0 and out_start > args_start:
        segments.append(text[args_start:out_start])
        segments.append(text[out_start:])
    elif out_start >= 0:
        segments.append(text[out_start:])
    else:
        return {}

    pattern = re.compile(r'^  "?([A-Za-z0-9_-]+)"?\s*:\s*', re.M)
    chars: dict[str, int] = {}
    names: dict[str, set] = {}
    for seg in segments:
        entries = [(m.group(1), m.start()) for m in pattern.finditer(seg)]
        entries.append(("__END__", len(seg)))
        for i in range(len(entries) - 1):
            name, start = entries[i]
            end = entries[i + 1][1]
            if not name.startswith("mcp__"):
                continue
            parts = name.split("__")
            if len(parts) < 2:
                continue
            server = parts[1]
            chars[server] = chars.get(server, 0) + (end - start)
            names.setdefault(server, set()).add(name)
    return {server: {"tools": len(names[server]), "chars": total,
                     "tokens": (total + 3) // 4,
                     "toolNames": sorted(names[server])[:5]}
            for server, total in chars.items()}


def mcp_measure(home: Path) -> dict:
    """Measure every configured server from any DSH session that loaded it.

    The harness writes the exact tool schemas into its system message, so the
    engine reads those instead of calling MCP tools itself. History matters:
    a server disabled now can still be priced from the last session that had
    it on, and a server missing from the newest session keeps its older cost.
    """
    dsh = home / ".dsh/sessions"
    if not dsh.is_dir():
        raise SystemExit(f"no DSH sessions under {dsh}")
    sessions = sorted(dsh.glob("*/*/session.v4.jsonl.zstd"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    if not sessions:
        raise SystemExit(f"no DSH sessions under {dsh}")

    st = load_state(home)
    cache = st.get("mcpCache") or {}
    servers = dict(cache.get("servers") or {})
    # Bump cacheVersion when the parser widens what it reads, so one rescan
    # backfills sessions already stamped by an older parser.
    cache_version = 2
    scanned_at = int(cache.get("scannedAt") or 0) if cache.get("cacheVersion") == cache_version else 0
    # The first run has no scannedAt, so it reads all history once. Later runs
    # read only files touched since the last scan.
    todo = [p for p in sessions if not scanned_at or p.stat().st_mtime >= scanned_at - 1]
    newest = scanned_at
    for path in todo:
        mtime = int(path.stat().st_mtime)
        newest = max(newest, mtime)
        lines = _transcript_lines(path)
        if not lines:
            continue
        text = _system_prompt(lines)
        if text:
            for server, cost in _mcp_schema_costs(text).items():
                previous = servers.get(server) or {}
                if int(previous.get("at") or 0) < mtime:
                    entry = {**cost, "at": mtime, "source": "session"}
                    if previous.get("lastUsed"):
                        entry["lastUsed"] = previous["lastUsed"]
                    servers[server] = entry
        for server, ts in _mcp_last_used(lines, mtime).items():
            previous = servers.get(server) or {}
            if ts > int(previous.get("lastUsed") or 0):
                servers[server] = {**previous, "lastUsed": ts}

    st["mcpCache"] = {"cacheVersion": cache_version,
                      "measuredAt": int(time.time()), "scannedAt": newest,
                      "servers": servers}
    save_state(home, st)
    return {"measuredAt": st["mcpCache"]["measuredAt"], "servers": servers}


def mcp_toggle(home: Path, name: str, on: bool) -> dict:
    p = mcp_store(home)
    if not p.is_file():
        raise SystemExit(f"no MCP storage at {p}")
    d = json.loads(p.read_text())
    servers = d.get("tables", {}).get("servers", {})
    if name not in servers:
        raise SystemExit(f"no MCP server named {name} (have: {', '.join(sorted(servers))})")
    if not on and name in load_state(home)["whitelist"]["mcp"]:
        raise SystemExit(f"refuse: mcp {name} is whitelisted; remove it from the whitelist first")
    changed = bool(servers[name].get("enabled")) != on
    servers[name]["enabled"] = on
    servers[name]["updatedAt"] = int(time.time() * 1000)
    _atomic_write(p, json.dumps(d, indent=1), mode=0o600)
    return {"name": name, "enabled": on, "changed": changed, "note": MCP_TOGGLE_NOTE}


def mcp_toggle_lines(res: dict) -> list[str]:
    lines = [f"mcp {res['name']} {'enabled' if res['enabled'] else 'disabled'}: restart DSH to apply"]
    if res["changed"]:
        lines.append(res["note"])
    return lines

# ---------------------------------------------------------------- usage

# Cache entries written before token totals existed carry counts only. The
# version field makes usage_scan rescan them once instead of reporting zeros.
USAGE_CACHE_V = 3


def _transcript_lines(path: Path):
    """DSH writes zstd-compressed jsonl; Claude and OMP write plain jsonl."""
    try:
        if path.suffix != ".zstd":
            return path.read_text(encoding="utf8", errors="ignore").splitlines()
        out = subprocess.run(["zstd", "-dc", str(path)], capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.decode("utf8", "ignore").splitlines()


def _tokens(*values) -> int:
    """First numeric token count among the candidate keys, else 0."""
    for v in values:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(v)
    return 0


def _epoch_of(value) -> int | None:
    """Epoch seconds from a transcript timestamp: ISO 8601 string or epoch number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value > 0:
        # DSH session records write epoch milliseconds
        return int(value // 1000) if value > 10 ** 11 else int(value)
    if isinstance(value, str) and value:
        try:
            return int(datetime.datetime.fromisoformat(
                value.replace("Z", "+00:00")).timestamp())
        except ValueError:
            return None
    return None


def _record_usage(r: dict) -> dict | None:
    """Token counts of one assistant response, whichever agent wrote the transcript.

    DSH puts usage on data, Claude and OMP on message. OMP also writes
    model_usage records that repeat another record's usage, so only assistant
    responses count and token totals are never double counted.
    """
    data = r.get("data") if isinstance(r.get("data"), dict) else {}
    msg = r.get("message") if isinstance(r.get("message"), dict) else {}
    usage = data.get("usage") if r.get("type") == "assistant/message" else None
    if not isinstance(usage, dict):
        usage = msg.get("usage") if msg.get("role") == "assistant" else None
    if not isinstance(usage, dict):
        return None
    return {
        "in": _tokens(usage.get("inputTokens"), usage.get("input_tokens"), usage.get("input")),
        "out": _tokens(usage.get("outputTokens"), usage.get("output_tokens"), usage.get("output")),
        "cacheRead": _tokens(usage.get("cacheReadTokens"),
                             usage.get("cache_read_input_tokens"),
                             usage.get("cacheRead")),
    }


def _transcript_facts(lines: list[str], dsh: bool) -> dict:
    """Facts usage_scan caches for one transcript file.

    calls, cwd and skipped keep the old scan's meaning. Tokens and the session
    start come from the same records; a transcript with no usage fields yields
    zeros, never an error.
    """
    counts: dict[str, int] = {}
    cwd = None
    skipped = 0
    tokens_in = tokens_out = cache_read = cache_hits = responses = 0
    when = None
    sid = None
    # Read the session record before the loop: the per-line prefilter below must
    # stay cheap, and only the first record can name the session.
    first = next((ln for ln in lines if ln.strip()), None)
    if first is not None:
        try:
            head = json.loads(first)
        except ValueError:
            head = None
        if isinstance(head, dict) and head.get("type") == "session":
            when = _epoch_of(head.get("createdAt")) or _epoch_of(head.get("timestamp"))
            if isinstance(head.get("id"), str):
                sid = head["id"]
    for line in lines:
        if ('"skill"' not in line and '"Skill"' not in line and '"cwd"' not in line
                and '"usage"' not in line):
            continue
        try:
            r = json.loads(line)
        except ValueError:
            skipped += 1
            continue
        if not isinstance(r, dict):
            continue
        data = r.get("data") if isinstance(r.get("data"), dict) else {}
        if dsh and r.get("type") == "session":
            # DSH writes cwd on the record itself; older transcripts nested it
            # under data, so read both instead of losing every repo attribution.
            recorded_cwd = r.get("cwd") if isinstance(r.get("cwd"), str) else data.get("cwd")
            if isinstance(recorded_cwd, str):
                cwd = recorded_cwd
        if r.get("type") == "session":
            when = when or _epoch_of(r.get("createdAt")) or _epoch_of(r.get("timestamp"))
            if sid is None and isinstance(r.get("id"), str):
                sid = r["id"]
        name = data.get("name")
        if name in ("skill", "Skill"):
            args = data.get("arguments") or data.get("input") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            if isinstance(args, dict):
                sk = args.get("name") or args.get("skill") or args.get("command")
                if isinstance(sk, str) and sk:
                    counts[sk] = counts.get(sk, 0) + 1
        u = _record_usage(r)
        if u:
            tokens_in += u["in"]
            tokens_out += u["out"]
            cache_read += u["cacheRead"]
            if u["cacheRead"]:
                cache_hits += 1
            responses += 1
    return {"v": USAGE_CACHE_V, "cwd": cwd, "counts": counts, "when": when, "id": sid,
            "usageIn": tokens_in, "usageOut": tokens_out,
            "usageCacheRead": cache_read, "usageHits": cache_hits,
            "usageResponses": responses, "skipped": skipped}


def _session_files(home: Path) -> list[tuple[Path, bool]]:
    files: list[tuple[Path, bool]] = []
    dsh = home / ".dsh/sessions"
    if dsh.is_dir():
        files += [(p, True) for p in dsh.glob("*/*/session.v4.jsonl.zstd")]
    claude = home / ".claude/projects"
    if claude.is_dir():
        files += [(p, False) for p in claude.glob("*/*.jsonl")]
    omp = home / ".omp/agent/sessions"
    if omp.is_dir():
        files += [(p, False) for p in omp.glob("*/*.jsonl")]
    return files


def _session_stem(path: Path) -> str:
    """Transcript file stem without the jsonl suffix, for sessions with no record id."""
    for suffix in (".jsonl.zstd", ".jsonl"):
        if path.name.endswith(suffix):
            return path.name[:-len(suffix)]
    return path.stem


def usage_scan(home: Path, since_days: int, repo: Path | None) -> dict:
    st = load_state(home)
    cache = st["usage"].setdefault("files", {})
    cutoff = time.time() - since_days * 86400
    counts: dict[str, int] = {}
    per_repo: dict[str, dict[str, int]] = {}
    skipped_files = 0
    skipped_lines = 0
    totals = {"sessions": 0, "calls": 0, "tokensIn": 0, "tokensOut": 0,
              "cacheHits": 0, "cacheRead": 0}
    sessions: list[dict] = []
    days: dict[str, dict] = {}
    want = str(repo) if repo else None
    for path, dsh in _session_files(home):
        try:
            stat = path.stat()
        except OSError:
            continue
        if stat.st_mtime < cutoff:
            continue
        key = str(path)
        entry = cache.get(key)
        # v keeps old cache entries, which carry counts but no tokens, out of
        # the totals: they are rescanned once and then stay cheap.
        if (entry and entry.get("v") == USAGE_CACHE_V
                and entry.get("size") == stat.st_size
                and entry.get("mtime") == int(stat.st_mtime)):
            facts = entry
        else:
            lines = _transcript_lines(path)
            if lines is None:
                skipped_files += 1
                continue
            facts = _transcript_facts(lines, dsh)
            skipped_lines += facts.pop("skipped")
            facts["size"] = stat.st_size
            facts["mtime"] = int(stat.st_mtime)
            cache[key] = facts
        c = facts.get("counts", {})
        cwd = facts.get("cwd")
        for k, v in c.items():
            counts[k] = counts.get(k, 0) + v
            if cwd:
                per_repo.setdefault(cwd, {})
                per_repo[cwd][k] = per_repo[cwd].get(k, 0) + v
        if want and cwd != want:
            continue
        when = facts.get("when") or int(stat.st_mtime)
        tokens_in = facts.get("usageIn", 0)
        tokens_out = facts.get("usageOut", 0)
        calls = sum(c.values())
        totals["sessions"] += 1
        totals["calls"] += calls
        totals["tokensIn"] += tokens_in
        totals["tokensOut"] += tokens_out
        totals["cacheHits"] += facts.get("usageHits", 0)
        totals["cacheRead"] += facts.get("usageCacheRead", 0)
        responses = facts.get("usageResponses", 0)
        try:
            transcript = str(path.resolve())
        except OSError:
            transcript = str(path)
        sessions.append({
            "id": facts.get("id") or _session_stem(path),
            "when": int(when),
            "calls": calls,
            "tokensIn": tokens_in,
            "tokensOut": tokens_out,
            "cacheHit": round(facts.get("usageHits", 0) / responses, 4) if responses else None,
            "transcript": transcript,
        })
        date = time.strftime("%Y-%m-%d", time.localtime(when))
        day = days.setdefault(date, {"date": date, "calls": 0, "tokens": 0})
        day["calls"] += calls
        day["tokens"] += tokens_in + tokens_out
    # Drop cache entries outside the window so the state file stays small.
    cache = {k: v for k, v in cache.items() if v.get("mtime", 0) >= cutoff}
    st["usage"]["files"] = cache
    usage = st["usage"]
    fresh = (usage.get("files") != cache or usage.get("counts") != counts
             or usage.get("perRepo") != per_repo)
    # A repeated read with an unchanged cache must not write, so a read only
    # home still works.
    if fresh:
        usage.update({"window": f"{since_days}d", "counts": counts, "perRepo": per_repo,
                      "scannedAt": int(time.time())})
        save_state(home, st)
    sessions.sort(key=lambda s: (-s["when"], s["id"]))
    cutoff_date = time.strftime("%Y-%m-%d", time.localtime(cutoff))
    day_rows = sorted((d for d in days.values() if d["date"] >= cutoff_date),
                      key=lambda d: d["date"], reverse=True)[:120]
    result = {"window": f"{since_days}d", "counts": counts, "perRepo": per_repo,
              "note": "counts only skills invoked through the skill tool, not skills loaded from the catalog",
              "skippedFiles": skipped_files, "skippedLines": skipped_lines,
              "totals": totals, "days": day_rows, "sessions": sessions,
              "topSkills": []}
    if repo:
        result["repo"] = str(repo)
        result["counts"] = per_repo.get(str(repo), {})
    top = sorted(result["counts"].items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    result["topSkills"] = [{"name": k, "calls": v} for k, v in top]
    return result


# ---------------------------------------------------------------- repos

def repos_add(home: Path, path: str) -> dict:
    """Register a repository for the switcher. The folder must exist."""
    target = Path(path).expanduser()
    if not target.is_dir():
        raise SystemExit(f"not a folder: {path}")
    resolved = str(target.resolve())
    st = load_state(home)
    repos = list(st.get("repos") or [])
    if resolved not in repos:
        repos.append(resolved)
        st["repos"] = sorted(repos)
        save_state(home, st)
    return {"path": resolved, "name": Path(resolved).name, "added": resolved in repos}


def repos_list(home: Path) -> list[dict]:
    """Known repositories for the switcher. Read only.

    A path is known when state records a profile or skill usage for it. A
    directory that has since been deleted stays listed, with zero skills.
    skills is the scan's project count for that repo, so the switcher shows
    the same number as scan --repo.
    """
    st = load_state(home)
    profiles = st["profiles"]
    per_profile = profiles.get("perRepo") or {}
    per_usage = (st.get("usage") or {}).get("perRepo") or {}
    added = set(st.get("repos") or [])
    active_profile = profiles.get("active")
    out = []
    for path in sorted(set(per_profile) | set(per_usage) | added):
        repo = Path(path)
        out.append({
            "path": path,
            "name": repo.name,
            "skills": sum(1 for r in scan(home, repo) if r["project"]),
            "lastUsed": per_usage.get(path),
            "active": bool(active_profile) and per_profile.get(path) == active_profile,
        })
    return out


# ---------------------------------------------------------------- tui

# ---------------------------------------------------------------- session

def _session_module():
    """Import session.py from this directory without a package.

    Homebrew and old local installs shipped only skill_manager.py, so give a
    precise error instead of a bare ImportError.
    """
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    try:
        import session as sess
    except ImportError as e:
        raise SystemExit(
            f"session.py is missing next to {Path(__file__).name} in {here}. "
            "Reinstall (make install or brew reinstall skilldeck)."
        ) from e
    return sess


def preview_cmd(home: Path, repo: Path) -> dict:
    return _session_module().preview(home, repo)


def agents_cmd(home: Path, repo: Path) -> dict:
    """Detect installed agents and what they load."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import agents as ag
    return ag.detect(home, repo)


def versions_cmd(home: Path, refresh: bool) -> dict:
    """Version list. Writes state only when the check actually refreshed it."""
    st = load_state(home)
    before = st.get("versions")
    res = _session_module().versions(home, st, refresh=refresh)
    if st.get("versions") != before:
        save_state(home, st)
    return res


def _lock_entry(home: Path, name: str) -> dict:
    """Lock entry for a source-backed skill, or exit saying why it has none."""
    try:
        raw = json.loads((home / _session_module().LOCK).read_text()) or {}
        lock = raw.get("skills", {})
    except (OSError, ValueError):
        lock = {}
    ent = lock.get(name) or {}
    if not ent.get("source"):
        raise SystemExit(f"{name}: no source; it was not installed from a repository")
    return ent


def _synced_sha(st: dict, ent: dict, name: str) -> str:
    """Sha the local copy was synced from: this engine first, then the lock."""
    sha = (st.get("versionSync") or {}).get(name) or ent.get("commit")
    if not sha:
        # shortcut: a lock entry without a commit leaves no baseline, so refuse
        # instead of guessing which local edits came from upstream
        raise SystemExit(f"{name}: no synced sha to compare against; install it from the source again")
    return sha


def _backup_dir(home: Path, name: str) -> Path:
    """Free path under the version backup root so two runs never collide."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = home / BACKUPS / stamp / name
    n = 1
    while backup.exists():
        backup = home / BACKUPS / f"{stamp}-{n}" / name
        n += 1
    return backup


def versions_update(home: Path, name: str, dry_run: bool = False) -> dict:
    """Replace a library skill with its upstream tree at head.

    Refuses when the local copy no longer matches the synced sha, and keeps the
    replaced copy under the backup root so the change is reversible.
    """
    validate_name(name, "skill")
    sess = _session_module()
    st = load_state(home)
    ent = _lock_entry(home, name)
    if not ent.get("skillPath") or ent["skillPath"].startswith("."):
        raise SystemExit(f"{name}: the lock has no repo path for it")
    lib = library_root(home) / name
    if not lib.is_dir():
        raise SystemExit(f"{name}: not in the library at {lib}")
    from_sha = _synced_sha(st, ent, name)

    with tempfile.TemporaryDirectory() as tmp:
        to_sha, checkout = sess.upstream_checkout(ent["source"], "HEAD", Path(tmp) / "head")
        if not to_sha:
            raise SystemExit(f"{name}: upstream not reachable from {ent['source']}")
        upstream = sess.skill_files(checkout, ent["skillPath"])
        if upstream is None:
            raise SystemExit(f"{name}: {ent['skillPath']} is not in the upstream tree")
        if from_sha == to_sha:
            base = upstream
        else:
            base_sha, base_root = sess.upstream_checkout(ent["source"], from_sha, Path(tmp) / "base")
            base = sess.skill_files(base_root, ent["skillPath"]) if base_sha else None
            if base is None:
                raise SystemExit(f"{name}: cannot read upstream at {from_sha[:8]}; refusing to overwrite")
        local = sess.skill_files(lib)
        if local != base:
            raise SystemExit(f"refuse: {name} has local changes since {from_sha[:8]}")

        changed = sorted(p for p in set(local) | set(upstream) if local.get(p) != upstream.get(p))
        res = {"name": name, "source": ent["source"], "dryRun": dry_run,
               "fromSha": from_sha, "toSha": to_sha, "changed": changed,
               "backup": None, "updated": False}
        if dry_run or (not changed and from_sha == to_sha):
            return res
        if changed:
            backup = _backup_dir(home, name)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(lib, backup, symlinks=False)
            folder = sess.skill_folder(checkout, ent["skillPath"])
            for rel in changed:
                target = lib / rel
                if rel in upstream:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes((folder / rel).read_bytes())
                elif target.exists():
                    target.unlink()
            res["backup"] = str(backup)
            res["updated"] = True
        st.setdefault("versionSync", {})[name] = to_sha
        st.pop("versions", None)
        save_state(home, st)
        return res


def versions_pin(home: Path, name: str, dry_run: bool = False) -> dict:
    """Record the current upstream sha as the version this skill holds."""
    validate_name(name, "skill")
    sess = _session_module()
    st = load_state(home)
    ent = _lock_entry(home, name)
    with tempfile.TemporaryDirectory() as tmp:
        sha, _ = sess.upstream_checkout(ent["source"], "HEAD", Path(tmp))
    if not sha:
        raise SystemExit(f"{name}: upstream not reachable from {ent['source']}")
    previous = (st.get("versionPins") or {}).get(name)
    changed = previous != sha
    res = {"name": name, "source": ent["source"], "dryRun": dry_run, "sha": sha,
           "previous": previous, "changed": changed, "recorded": False}
    if dry_run or not changed:
        return res
    st.setdefault("versionPins", {})[name] = sha
    st.pop("versions", None)
    save_state(home, st)
    res["recorded"] = True
    return res


def _version_update_lines(res: dict) -> list[str]:
    if not res["changed"]:
        return [f"{res['name']} is current at {res['toSha'][:8]}"]
    verb = "would update" if res["dryRun"] else "updated"
    lines = [f"{verb} {res['name']} {res['fromSha'][:8]} -> {res['toSha'][:8]} "
             f"({len(res['changed'])} changed)"]
    lines += [f"  changed {p}" for p in res["changed"]]
    if res["backup"]:
        lines.append(f"  backup {res['backup']}")
    return lines


def _version_pin_lines(res: dict) -> list[str]:
    sha = res["sha"][:8]
    if res["dryRun"]:
        tail = "" if res["changed"] else " (already pinned)"
        return [f"would pin {res['name']} at {sha}{tail}"]
    if res["recorded"]:
        return [f"pinned {res['name']} at {sha}"]
    return [f"{res['name']} already pinned at {sha}"]


def tui(home: Path, repo: Path, profile: str | None) -> None:
    binary = Path(os.environ.get("SKILLDECK_BIN") or os.environ.get("SKILL_MGR_BIN") or (Path.home() / ".local/bin/skilldeck"))
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise SystemExit(f"skilldeck binary not found at {binary}; build it first")
    env = {"SKILL_MANAGER_ENGINE": str(Path(__file__).resolve()), "HOME": str(home)}
    args = [str(binary), "--repo", str(repo)]
    if profile:
        args += ["--profile", profile]
    os.execve(str(binary), args, {**os.environ, **env})



# ---------------------------------------------------------------- favorites

TAG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")


def set_favorite(home: Path, name: str, on: bool) -> list[str]:
    """Mark a skill as favorite. Favorites survive restarts; they change no links."""
    validate_name(name, "skill")
    st = load_state(home)
    favorites = set(st.get("favorites") or [])
    if on:
        favorites.add(name)
    else:
        favorites.discard(name)
    st["favorites"] = sorted(favorites)
    save_state(home, st)
    return [f"favorite {name}: {'on' if on else 'off'}"]


def set_tag(home: Path, name: str, tag: str, on: bool) -> list[str]:
    """Add or remove one personal tag on a skill. Tags are local, nothing else reads them."""
    validate_name(name, "skill")
    if not TAG_RE.match(tag):
        raise SystemExit(f"refuse: bad tag {tag!r}; use lowercase letters, digits and dashes")
    st = load_state(home)
    tags = st.get("tags") or {}
    current = set(tags.get(name) or [])
    if on:
        current.add(tag)
    else:
        current.discard(tag)
    if current:
        tags[name] = sorted(current)
    else:
        tags.pop(name, None)
    st["tags"] = tags
    save_state(home, st)
    return [f"tag {tag} on {name}: {'added' if on else 'removed'}"]

# ---------------------------------------------------------------- add

def _git_source(source: str, workdir: Path) -> Path:
    """Shallow clone a git URL into workdir and return the checkout path."""
    dest = workdir / "repo"
    try:
        out = subprocess.run(["git", "clone", "--depth", "1", "--quiet", source, str(dest)],
                             capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"git clone failed: {exc}") from exc
    if out.returncode != 0:
        raise SystemExit(f"git clone failed: {out.stderr.strip() or out.returncode}")
    return dest


def _find_skills(root: Path) -> list[Path]:
    """Skill folders under root: a directory holding SKILL.md, at most four deep."""
    found: list[Path] = []
    root = root.resolve()
    if (root / "SKILL.md").is_file():
        return [root]
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if ".git" in dirnames:
            dirnames.remove(".git")
        if "node_modules" in dirnames:
            dirnames.remove("node_modules")
        if len(rel.parts) >= 4:
            dirnames[:] = []
            continue
        if "SKILL.md" in filenames:
            found.append(Path(dirpath))
            dirnames[:] = []
    return found


def _add_run(home: Path, source: str, dry_run: bool = False,
             only: set[str] | None = None) -> tuple[dict, list[str]]:
    """Copy skills from a git URL or a local folder into the library.

    Nothing is linked here: the skill lands in the library and the list shows it as
    off until it is attached. A name that already exists in the library is skipped.
    Returns the JSON shape and the human lines.
    """
    lib = library_root(home)
    found: list[dict] = []
    lines: list[str] = []
    kind = "git" if (source.startswith(("http://", "https://", "git@", "ssh://"))
                    or source.endswith(".git")) else "folder"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        if kind == "git":
            root = _git_source(source, tmp_dir)
            label = source
        else:
            root = Path(source).expanduser().resolve()
            label = str(root)
            if not root.is_dir():
                raise SystemExit(f"no such folder: {root}")
        res = {"source": label, "kind": kind, "found": found, "cloned": kind == "git"}
        skills = _find_skills(root)
        if not skills:
            return res, [f"no SKILL.md found in {label}"]
        for src in skills:
            name = src.name
            # Without --only every skill folder in the source is offered.
            if only is not None and name not in only:
                continue
            if not SAFE_NAME_RE.match(name):
                found.append({"name": name, "path": str(src), "action": "skip"})
                lines.append(f"skip {name}: unsafe name")
                continue
            dest = lib / name
            if dest.exists():
                found.append({"name": name, "path": str(src), "action": "skip"})
                lines.append(f"skip {name}: already in library")
                continue
            if dry_run:
                found.append({"name": name, "path": str(src), "action": "would-add"})
                lines.append(f"would add {name} -> {dest}")
                continue
            lib.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dest, symlinks=False)
            found.append({"name": name, "path": str(src), "action": "add"})
            lines.append(f"added {name} -> {dest}")
    return {"source": label, "kind": kind, "found": found, "cloned": kind == "git"}, lines


def add_source(home: Path, source: str, dry_run: bool = False,
               only: set[str] | None = None) -> list[str]:
    """Human output for add: one line per skill folder, in the same order."""
    return _add_run(home, source, dry_run, only)[1]

# ---------------------------------------------------------------- import

import_backup_root = lambda home: home / ".dsh" / "import-backup"


def _skill_md_bytes(path: Path) -> bytes:
    try:
        return (path / "SKILL.md").read_bytes()
    except OSError:
        return b""


def _same_skill(a: Path, b: Path) -> bool:
    """Same name and same SKILL.md bytes is close enough to call it a duplicate."""
    return _skill_md_bytes(a) == _skill_md_bytes(b) != b""


def _backup_path(home: Path, stamp: str, index: int, name: str) -> Path:
    return import_backup_root(home) / stamp / f"{index:03d}-{name}"


def _import_run(home: Path, repo: Path | None = None,
                dry_run: bool = False,
                only: set[str] | None = None,
                project_only: bool = False) -> tuple[list[dict], list[str]]:
    """Adopt skills that already sit in agent folders but not in the library.

    A skill lives in one place (the library) and every agent folder points at it,
    so this moves the folder into the library, keeps a copy of the original under
    ~/.dsh/import-backup, then links the agent folder at the library entry.
    Nothing is deleted; a library skill with the same name but different content
    is left alone and reported as a conflict. Returns the JSON items and the
    human lines.
    """
    lib = library_root(home)
    if not lib.is_dir():
        lib.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    roots: list[tuple[Path, str, str]] = []
    if not project_only:
        roots += [(home, t, "global") for t in global_targets(home)]
    if repo:
        roots += [(repo, t, "project") for t in project_targets(repo, home)]

    items: list[dict] = []
    lines: list[str] = []
    seen: set[str] = set()
    for base, t, scope in roots:
        d = base / t
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.name.startswith("."):
                continue
            name = p.name
            # The desktop can import a picked subset; no flag means every folder.
            if only is not None and name not in only:
                continue
            label = f"{p}"

            def note(action: str, line: str, conflict: bool = False,
                     reason: str | None = None) -> None:
                items.append({"name": name, "dir": label, "scope": scope,
                              "action": action, "conflict": conflict,
                              "reason": reason})
                lines.append(line)

            if not SAFE_NAME_RE.match(name):
                note("skip", f"skip {label}: unsafe name", reason="unsafe name")
                continue
            # A tool can own a real folder and point SKILL.md at its own rule
            # file (Tersio pstack). Moving the folder would break that tool.
            if p.is_dir() and (p / "SKILL.md").is_symlink():
                note("skip", f"skip {label}: SKILL.md is a symlink, managed outside the library",
                     reason="external SKILL.md")
                continue
            if p.is_symlink():
                if not p.exists():
                    note("skip", f"skip {label}: broken link", reason="broken link")
                    continue
                if _is_link_to(p, lib / name):
                    note("ok", f"ok {label}", reason="already linked")
                    continue
                if not (p.is_dir() and (p / "SKILL.md").is_file()):
                    note("skip", f"skip {label}: not a skill folder", reason="not a skill folder")
                    continue
            elif not (p.is_dir() and (p / "SKILL.md").is_file()):
                note("skip", f"skip {label}: no SKILL.md", reason="no SKILL.md")
                continue

            dest = lib / name
            if dest.exists():
                if _same_skill(p, dest):
                    if dry_run:
                        note("would-link", f"would link {label}", reason="already in library")
                        continue
                    backup = _backup_path(home, stamp, len(seen), name)
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(p), str(backup))
                    os.symlink(dest, p)
                    seen.add(name)
                    note("link", f"linked {label} (already in library)",
                         reason=f"original in {backup}")
                else:
                    note("conflict", f"conflict {label}: library {name} differs, left untouched",
                         conflict=True, reason="library copy differs")
                continue

            if dry_run:
                note("would-import", f"would import {label} -> {dest}")
                continue
            shutil.copytree(p, dest, symlinks=False)
            backup = _backup_path(home, stamp, len(seen), name)
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(backup))
            os.symlink(dest, p)
            seen.add(name)
            note("import", f"imported {name} -> {dest} (original in {backup})",
                 reason=f"original in {backup}")
    return items, lines


def import_existing(home: Path, repo: Path | None = None, dry_run: bool = False,
                    only: set[str] | None = None) -> list[str]:
    """Human output for import: one line per agent folder, in the same order."""
    return _import_run(home, repo, dry_run, only)[1]


# ---------------------------------------------------------------- mcp server

MCP_PROTOCOL = "2024-11-05"

MCP_TOOLS = [
    {
        "name": "scan_skills",
        "description": "List skills with their scope, favourite flag and roots.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Repository path to include project links for."},
                "scope": {"type": "string", "description": "Only return this scope."},
            },
        },
    },
    {
        "name": "attach_skill",
        "description": "Link a library skill into the agent folders of a repository.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "repo": {"type": "string"}},
            "required": ["name", "repo"],
        },
    },
    {
        "name": "detach_skill",
        "description": "Remove a skill from the agent folders of a repository. The library copy stays.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "repo": {"type": "string"}},
            "required": ["name", "repo"],
        },
    },
    {
        "name": "set_favorite",
        "description": "Star or unstar a skill.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "on": {"type": "boolean"}},
            "required": ["name"],
        },
    },
    {
        "name": "check_versions",
        "description": "Report which skills have an upstream update available.",
        "inputSchema": {"type": "object", "properties": {"refresh": {"type": "boolean"}}},
    },
]


def mcp_call(home: Path, name: str, args: dict) -> list[str]:
    """Run one tool call and return its report lines."""
    if name == "scan_skills":
        repo = Path(args["repo"]).expanduser() if args.get("repo") else None
        rows = scan(home, repo)
        if args.get("scope"):
            rows = [r for r in rows if r["scope"] == args["scope"]]
        keys = ("name", "scope", "favorite", "tags", "project", "global")
        return [json.dumps([{k: r[k] for k in keys} for r in rows], indent=2)]
    if name == "attach_skill":
        return attach(home, str(args["name"]), Path(str(args["repo"])).expanduser())
    if name == "detach_skill":
        return detach(home, str(args["name"]), Path(str(args["repo"])).expanduser())
    if name == "set_favorite":
        return set_favorite(home, str(args["name"]), bool(args.get("on", True)))
    if name == "check_versions":
        return [json.dumps(mcp_versions(home, bool(args.get("refresh"))), indent=2)]
    raise KeyError(name)


def mcp_versions(home: Path, refresh: bool) -> list[dict]:
    """Versions through the session helper, which caches results in state.json."""
    from session import versions as session_versions  # type: ignore
    return session_versions(home, load_state(home), refresh)


def mcp_response(home: Path, req: dict) -> dict | None:
    """Handle one JSON-RPC message. Returns a response, or None for notifications."""
    method = req.get("method", "")
    req_id = req.get("id")
    if req_id is None:
        return None
    if method == "initialize":
        params = req.get("params") or {}
        result = {
            "protocolVersion": params.get("protocolVersion") or MCP_PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "skilldeck", "version": "1"},
        }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            lines = mcp_call(home, name, args)
        except KeyError:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": "unknown tool: " + str(name)}}
        except SystemExit as exc:
            return {"jsonrpc": "2.0", "id": req_id,
                    "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True}}
        text = "\n".join(lines) if lines else "ok"
        return {"jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text", "text": text}]}}
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": -32601, "message": "method not found: " + str(method)}}


def serve_mcp(home: Path, stdin=None, stdout=None) -> int:
    """Speak MCP over stdio: one JSON message per line, flushed as it is written."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None,
                                     "error": {"code": -32700, "message": "parse error"}}) + "\n")
            stdout.flush()
            continue
        resp = mcp_response(home, req)
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
    return 0


# ---------------------------------------------------------------- cli

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="skill_manager")
    ap.add_argument("--home", default=str(Path.home()))
    sub = ap.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("scan")
    sc.add_argument("--json", action="store_true")
    sc.add_argument("--managed", action="store_true")
    sc.add_argument("--repo", default=None, help="also report project links in this repo")
    sc.add_argument("--favorite", action="store_true")
    sc.add_argument("--tag", default=None)
    sc.add_argument("--scope", default=None,
                    choices=["global", "project", "both", "off", "pool", "archived", "broken", "orphan"])
    for c in ("attach", "detach"):
        p = sub.add_parser(c)
        p.add_argument("name")
        p.add_argument("repo", nargs="?", default=".")
        p.add_argument("--root", default=None,
                       help="change only this known relative agent root")
        p.add_argument("--scope", choices=["global", "project"], default=None,
                       help="resolve a root shared by home and repo explicitly")
        p.add_argument("--json", action="store_true", dest="json")
    g = sub.add_parser("global")
    g.add_argument("name")
    g.add_argument("state", choices=["on", "off"])
    sub.add_parser("restore").add_argument("name")
    ar = sub.add_parser("archive")
    ar.add_argument("name")
    where = ar.add_mutually_exclusive_group()
    where.add_argument("--root", default=None,
                       help="only this known user-level root")
    where.add_argument("--repo", default=None,
                       help="only the project links in this repository")
    ar.add_argument("--force", action="store_true",
                    help="also remove links another skill's name points at")
    ar.add_argument("--json", action="store_true", dest="json")
    ua = sub.add_parser("unarchive")
    ua.add_argument("name")
    where = ua.add_mutually_exclusive_group()
    where.add_argument("--root", default=None, help="only this root")
    where.add_argument("--repo", default=None,
                       help="only the project links in this repository")
    ua.add_argument("--json", action="store_true", dest="json")
    op = sub.add_parser("adopt")
    op.add_argument("name")
    op.add_argument("repo", nargs="?", default=".")
    op.add_argument("--root", required=True,
                    help="agent root that holds the real folder")
    op.add_argument("--scope", choices=["global", "project"], default=None,
                    help="resolve a root shared by home and repo explicitly")
    op.add_argument("--json", action="store_true", dest="json")
    dl = sub.add_parser("delete")
    dl.add_argument("name")
    dl.add_argument("--yes", action="store_true", help="delete; without it, only report")
    dl.add_argument("--json", action="store_true", dest="json")
    pg = sub.add_parser("purge")
    pg.add_argument("name")
    pg.add_argument("--yes", action="store_true", help="purge; without it, only report")
    pg.add_argument("--json", action="store_true", dest="json")
    cp = sub.add_parser("copy")
    cp.add_argument("name")
    cp.add_argument("repo", nargs="?", default=".")
    cp.add_argument("--to", required=True, metavar="ROOT",
                    help="agent root to write the link or copy into")
    cp.add_argument("--scope", choices=["global", "project"], default=None,
                    help="resolve the destination root explicitly")
    mode = cp.add_mutually_exclusive_group()
    mode.add_argument("--link", action="store_true", dest="link")
    mode.add_argument("--copy", action="store_true", dest="copy")
    cp.add_argument("--json", action="store_true", dest="json")
    cl = sub.add_parser("cleanup")
    cl.add_argument("name")
    cl.add_argument("repo", nargs="?", default=".")
    cl.add_argument("--keep", required=True, metavar="ROOT",
                    help="agent root kept as the primary")
    cl.add_argument("--dry-run", action="store_true", dest="dry_run")
    cl.add_argument("--force", action="store_true",
                    help="also collapse a root whose content differs")
    cl.add_argument("--json", action="store_true", dest="json")
    rp = sub.add_parser("repair")
    rp.add_argument("--yes", action="store_true", help="apply; without it, only report")
    sub.add_parser("audit")
    pl = sub.add_parser("prune-links")
    pl.add_argument("--root", default=None,
                    help="limit the walk to this known relative root")
    pl.add_argument("--dry-run", action="store_true", dest="dry_run")
    pl.add_argument("--json", action="store_true", dest="json")
    pl.add_argument("--repo", default=None,
                    help="also walk the project roots of this repository")
    rl = sub.add_parser("relink")
    rl.add_argument("--repo", default=".")
    rl.add_argument("--root", default=None,
                    help="limit the walk to this known project root")
    rl.add_argument("--dry-run", action="store_true", dest="dry_run")
    rl.add_argument("--json", action="store_true", dest="json")

    sub.add_parser("serve-mcp")

    cf = sub.add_parser("config")
    cf.add_argument("action", nargs="?", choices=["add", "remove"],
                    help="add or remove one custom skill root; omit to list")
    cf.add_argument("scope", nargs="?", choices=["global", "project"])
    cf.add_argument("path", nargs="?")
    cf.add_argument("--json", action="store_true", dest="json")

    fv = sub.add_parser("favorite")
    fv.add_argument("name")
    fv.add_argument("state", choices=["on", "off"])

    tg = sub.add_parser("tag")
    tg.add_argument("action", choices=["add", "remove"])
    tg.add_argument("name")
    tg.add_argument("tag")

    ad = sub.add_parser("add")
    ad.add_argument("source")
    ad.add_argument("--only", action="append", default=[], metavar="NAME",
                    help="add only this skill folder from the source; repeatable")
    ad.add_argument("--dry-run", action="store_true", dest="dry_run")
    ad.add_argument("--json", action="store_true", dest="json")

    im = sub.add_parser("import")
    im.add_argument("--repo", default=None)
    im.add_argument("--project-only", action="store_true", dest="project_only",
                    help="walk only the repository roots, not the global roots")
    im.add_argument("--only", action="append", default=[], metavar="NAME",
                    help="import only this skill folder; repeatable")
    im.add_argument("--dry-run", action="store_true", dest="dry_run")
    im.add_argument("--json", action="store_true", dest="json")

    pv = sub.add_parser("preview")
    pv.add_argument("--repo", default=".")
    pv.add_argument("--json", action="store_true", dest="json")

    ag = sub.add_parser("agents")
    ag.add_argument("--repo", default=".")
    ag.add_argument("--json", action="store_true", dest="json")

    vs = sub.add_parser("versions")
    vs.add_argument("action", nargs="?", choices=["update", "pin"],
                    help="update or pin one skill; omit to list every skill")
    vs.add_argument("name", nargs="?")
    vs.add_argument("--dry-run", action="store_true", dest="dry_run")
    vs.add_argument("--refresh", action="store_true")
    vs.add_argument("--json", action="store_true", dest="json")
    sub.add_parser("state").add_argument("--json", action="store_true", dest="json")

    w = sub.add_parser("whitelist")
    w.add_argument("action", choices=["list", "add", "remove"])
    w.add_argument("kind", nargs="?", choices=["skill", "mcp"])
    w.add_argument("name", nargs="?")
    w.add_argument("--json", action="store_true", dest="json")

    p = sub.add_parser("profiles")
    p.add_argument("--json", action="store_true", dest="json")
    p = sub.add_parser("profile")
    p.add_argument("args", nargs="*", metavar="name",
                   help="name to apply, or save|apply|duplicate followed by names")
    p.add_argument("--repo", default=None)
    p.add_argument("--no-global", action="store_true")
    p.add_argument("--description", default="")
    p.add_argument("--global", action="append", default=[], dest="globals")
    p.add_argument("--project", action="append", default=[], dest="projects")
    p.add_argument("--mcp", action="append", default=[], dest="mcps")
    p.add_argument("--json", action="store_true", dest="json")

    u = sub.add_parser("usage")
    u.add_argument("--since", type=int, default=30)
    u.add_argument("--repo", default=None)
    u.add_argument("--json", action="store_true", dest="json")

    rq = sub.add_parser("repos")
    rq.add_argument("action", nargs="?", default="list", choices=["list", "add"])
    rq.add_argument("path", nargs="?", default=None)
    rq.add_argument("--json", action="store_true", dest="json")

    ar = sub.add_parser("archived")
    ar.add_argument("--json", action="store_true", dest="json")

    m = sub.add_parser("mcp")
    m.add_argument("action", choices=["list", "on", "off", "measure"])
    m.add_argument("name", nargs="?")
    m.add_argument("--json", action="store_true", dest="json")

    t = sub.add_parser("tui")
    t.add_argument("--repo", default=".")
    t.add_argument("--profile", default=None)

    a = ap.parse_args(argv)
    home = Path(a.home)

    if a.cmd == "scan":
        rows = scan(home, Path(a.repo).resolve() if a.repo else None)
        if a.managed:
            rows = [r for r in rows if r["managed"]]
        if a.favorite:
            rows = [r for r in rows if r.get("favorite")]
        if a.tag:
            rows = [r for r in rows if a.tag in (r.get("tags") or [])]
        if a.scope:
            rows = [r for r in rows if r["scope"] == a.scope]
        if a.json:
            print(json.dumps(rows, indent=2))
        else:
            for r in rows:
                print(f"{r['scope']:<9} {r['name']:<32} {r['bytes']:>7}B  "
                      f"global={len(r['global'])} project={len(r['project'])}")
    elif a.cmd in ("attach", "detach"):
        repo = Path(a.repo).resolve()
        fn = attach if a.cmd == "attach" else detach
        done = fn(home, a.name, repo, root=a.root, scope=a.scope)
        if a.json:
            # root and scope are null for the all-root mode, so the app can tell
            # which change it asked for without parsing the action lines.
            root = _clean_root(a.root) if a.root is not None else None
            scope = _root_scope(home, repo, a.root, a.scope)[1] if root is not None else None
            print(json.dumps({"name": a.name, "root": root, "scope": scope,
                              "actions": done}, indent=2))
        else:
            print("\n".join(done))
    elif a.cmd == "global":
        print("\n".join(set_global(home, a.name, a.state == "on")))
    elif a.cmd == "archive":
        repo = Path(a.repo).resolve() if a.repo else None
        res = archive_skill(home, a.name, a.root, a.force, repo)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"archived {a.name} -> {res['path']}")
            for p in res["links"]:
                print(f"unlinked {p}")
    elif a.cmd == "unarchive":
        repo = Path(a.repo).resolve() if a.repo else None
        res = unarchive_skill(home, a.name, a.root, repo)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"restored {a.name} -> {res['path']}")
            for p in res["links"]:
                print(f"linked {p}")
            for p in res["skipped"]:
                print(f"skip real dir {p}")
    elif a.cmd == "adopt":
        res = adopt(home, a.name, Path(a.repo).resolve(), a.root, a.scope)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            where = "moved into library" if res["moved"] else "library copy kept"
            print(f"adopted {a.name}: {where}; linked {res['root']}/{a.name}")
    elif a.cmd == "delete":
        res = delete_skill(home, a.name, a.yes)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            verb = "would remove" if res["dryRun"] else "removed"
            for p in res["removed"]:
                print(f"{verb} {p}")
            if res["dryRun"]:
                print(f"refuse: nothing deleted; uninstall is two steps: "
                      f"archive {a.name}, then purge {a.name} --yes")
        if res["dryRun"]:
            raise SystemExit(1)
    elif a.cmd == "purge":
        res = purge_skill(home, a.name, a.yes)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"{'would purge' if res['dryRun'] else 'purged'} {res['path']}")
            if res["dryRun"]:
                print("refuse: nothing purged; rerun with --yes")
        if res["dryRun"]:
            raise SystemExit(1)
    elif a.cmd == "copy":
        res = copy_skill(home, a.name, Path(a.repo).resolve(), a.to, a.copy,
                         a.scope)
        print(json.dumps(res, indent=2) if a.json
              else f"{res['action']} {res['root']}/{a.name}")
    elif a.cmd == "cleanup":
        res = cleanup_skill(home, a.name, Path(a.repo).resolve(), a.keep,
                            a.dry_run, a.force)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            for item in res["changed"]:
                print(f"{item['action']:14} {item['root']}")
    elif a.cmd == "restore":
        print(restore(home, a.name))
    elif a.cmd == "audit":
        bad = audit(home)
        print("\n".join(bad) if bad else "no dangling links")
    elif a.cmd == "prune-links":
        repo = Path(a.repo).resolve() if a.repo else None
        res = prune_links(home, repo, a.root, a.dry_run)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            for item in res["removed"]:
                print(f"{item['root']}/{item['name']} -> {item['target']}")
            print(f"{'would remove' if res['dryRun'] else 'removed'} "
                  f"{res['count']} dangling link(s)")
    elif a.cmd == "relink":
        repo = Path(a.repo).resolve()
        res = relink(home, repo, a.root, a.dry_run)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            for item in res["relinked"]:
                print(f"{item['root']}/{item['name']} -> {item['to']}")
            for item in res["skipped"]:
                print(f"skip {item['root']}/{item['name']}: {item['reason']}")
            print(f"{'would relink' if res['dryRun'] else 'relinked'} "
                  f"{res['count']} link(s)")
    elif a.cmd == "serve-mcp":
        return serve_mcp(home)
    elif a.cmd == "config":
        if a.action is None and (a.scope or a.path):
            raise SystemExit("config takes add|remove global|project <path>, or no arguments")
        if a.action and not a.scope:
            raise SystemExit(f"config {a.action} needs global or project")
        if a.action and not a.path:
            raise SystemExit(f"config {a.action} needs a path")
        write = config_edit(home, a.action, a.scope, a.path) if a.action else None
        cfg = custom_targets(home)
        problems = config_problems(home)
        res = {"path": str(home / SKILLDECK_CONFIG), **cfg, "problems": problems}
        if write is not None:
            res["write"] = write
        if a.json:
            print(json.dumps(res, indent=2))
        elif write is not None:
            print(f"config {write['scope']}: {write['change']} {write['entry']}")
        else:
            print(f"config {home / SKILLDECK_CONFIG}")
            for key in ("global", "project"):
                values = ", ".join(cfg[key]) or "none"
                print(f"  {key}: {values}")
            for problem in problems:
                print(f"  ignored: {problem}")
    elif a.cmd == "favorite":
        print("\n".join(set_favorite(home, a.name, a.state == "on")))
    elif a.cmd == "tag":
        print("\n".join(set_tag(home, a.name, a.tag, a.action == "add")))
    elif a.cmd == "add":
        only = set(a.only) if a.only else None
        res, lines = _add_run(home, a.source, dry_run=a.dry_run, only=only)
        print(json.dumps(res, indent=2) if a.json else
              ("\n".join(lines) if lines else "nothing to add"))
    elif a.cmd == "import":
        only = set(a.only) if a.only else None
        items, lines = _import_run(home, Path(a.repo).resolve() if a.repo else None,
                                   dry_run=a.dry_run, only=only,
                                   project_only=a.project_only)
        print(json.dumps(items, indent=2) if a.json else
              ("\n".join(lines) if lines else "nothing to import"))
    elif a.cmd == "repair":
        if a.yes:
            print("\n".join(repair(home)))
        else:
            bad = audit(home)
            if not bad:
                print("no dangling links")
            else:
                print(f"{len(bad)} dangling links; rerun with --yes to relink those present in the library")
                for p in bad[:10]:
                    print("  " + p)
    elif a.cmd == "preview":
        res = preview_cmd(home, Path(a.repo).resolve())
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"{'agent':10} {'skills':>6} {'catalog':>8} {'mcp':>7} {'total':>7} {'bodies':>7}")
            for agent, d in res["agents"].items():
                mcp = (d.get("mcp") or {}).get("tokens", 0)
                print(f"{agent:10} {len(d['skills']):6} {d['catalogTokens']-mcp:8} {mcp:7} "
                      f"{d['catalogTokens']:7} {d['bodyTokensIfAllLoaded']:7}")
            print("\n" + res["note"])
    elif a.cmd == "agents":
        res = agents_cmd(home, Path(a.repo).resolve())
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"{'agent':16} {'manager':8} {'skills':>6} {'mcp':>4} version")
            for r in res["agents"]:
                print(f"{r['name']:16} {r['manager']:8} {r['skills']:6} {r['mcp']:4} {r['version'][:32]}")
            print(f"\n{res['total']} agents installed")
    elif a.cmd == "versions":
        if a.action:
            if not a.name:
                raise SystemExit(f"versions {a.action} needs a skill name")
            if a.action == "update":
                one = versions_update(home, a.name, a.dry_run)
                print(json.dumps(one, indent=2) if a.json else "\n".join(_version_update_lines(one)))
            else:
                one = versions_pin(home, a.name, a.dry_run)
                print(json.dumps(one, indent=2) if a.json else "\n".join(_version_pin_lines(one)))
        else:
            res = versions_cmd(home, a.refresh)
            if a.json:
                print(json.dumps(res, indent=2))
            else:
                counts = ", ".join(f"{k}={v}" for k, v in sorted(res["counts"].items()))
                print(f"checked {len(res['items'])} · {counts}")
                for name, it in sorted(res["items"].items()):
                    if it["status"] == "current":
                        continue
                    print(f"  {it['status']:10} {name:28} {it.get('source') or '-':32} {it.get('note','')}")
    elif a.cmd == "state":
        st = load_state(home)
        print(json.dumps(st, indent=2) if a.json else
              f"active profile: {st['profiles'].get('active')}\n"
              f"repos: {len(st['profiles'].get('perRepo', {}))}\n"
              f"global: {', '.join(st.get('global', [])) or '-'}\n"
              f"whitelist skills: {', '.join(st['whitelist']['skills']) or '-'}\n"
              f"whitelist mcp: {', '.join(st['whitelist']['mcp']) or '-'}")
    elif a.cmd == "whitelist":
        if a.action == "list":
            wl = load_state(home)["whitelist"]
            if a.json:
                print(json.dumps(wl, indent=2))
            else:
                print("skills: " + (", ".join(wl["skills"]) or "-"))
                print("mcp:    " + (", ".join(wl["mcp"]) or "-"))
        else:
            if not a.kind or not a.name:
                raise SystemExit("whitelist add|remove needs a kind (skill|mcp) and a name")
            kind = "skills" if a.kind == "skill" else "mcp"
            fn = wl_add if a.action == "add" else wl_remove
            print("\n".join(fn(home, kind, a.name)))
    elif a.cmd == "profiles":
        names = list_profiles(home)
        if a.json:
            print(json.dumps({n: profile_summary(home, n) for n in names}, indent=2))
        else:
            st = load_state(home)
            for n in names:
                prof = load_profile(home, n)
                mark = "*" if st["profiles"].get("active") == n else " "
                print(f"{mark} {n:<12} global={len(prof['global']):>2} project={len(prof['project']):>2} mcp={len(prof['mcp'])}  {prof.get('description', '')}")
    elif a.cmd == "profile":
        rest = list(a.args)
        verb = rest[0] if rest and rest[0] in ("save", "apply", "duplicate") else "apply"
        explicit = verb == "apply" and rest[:1] == ["apply"]
        if verb != "apply" or explicit:
            rest = rest[1:]
        if verb == "save":
            if len(rest) != 1:
                raise SystemExit("profile save needs a name")
            saved = profile_save(home, rest[0], a.description, a.globals,
                                 a.projects, a.mcps)
            print(json.dumps(saved, indent=2) if a.json else
                  f"{'saved' if saved['created'] else 'updated'} profile "
                  f"{saved['profile']} -> {saved['path']}")
        elif verb == "duplicate":
            if len(rest) != 2:
                raise SystemExit("profile duplicate needs a source name and a new name")
            dup = profile_duplicate(home, rest[0], rest[1])
            print(json.dumps(dup, indent=2) if a.json else
                  f"duplicated profile {dup['from']} -> {dup['profile']} ({dup['path']})")
        else:
            if len(rest) != 1:
                raise SystemExit("profile needs a name")
            # "profile apply" means this repo; bare "profile <name>" keeps no repo
            # so existing callers do not start writing project links by surprise.
            repo = Path(a.repo).resolve() if a.repo else (
                Path.cwd().resolve() if explicit else None)
            done = profile_apply(home, rest[0], repo, not a.no_global)
            warning = None
            if not a.no_global:
                warning = ("global links changed: every repo now loads this "
                           "profile's global skills")
            if a.json:
                print(json.dumps({"profile": rest[0],
                                  "repo": str(repo) if repo else None,
                                  "active": load_state(home)["profiles"]["active"],
                                  "actions": done, "warning": warning}, indent=2))
            else:
                print("\n".join(done + ([warning] if warning else [])))
    elif a.cmd == "usage":
        repo = Path(a.repo).resolve() if a.repo else None
        res = usage_scan(home, a.since, repo)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"window {res['window']} | {res['note']}")
            for k, v in sorted(res["counts"].items(), key=lambda x: -x[1]):
                print(f"  {v:>4} {k}")
            if not res["counts"]:
                print("  (no skill calls found)")
    elif a.cmd == "repos" and a.action == "add":
        if not a.path:
            raise SystemExit("usage: repos add <path>")
        res = repos_add(home, a.path)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"repo {res['name']}: {res['path']}")
    elif a.cmd == "repos":
        rows = repos_list(home)
        if a.json:
            print(json.dumps(rows, indent=2))
        else:
            for r in rows:
                calls = sum((r["lastUsed"] or {}).values())
                print(f"{'*' if r['active'] else ' '} {r['name']:<24} {r['skills']:>4} skills "
                      f"{calls:>5} calls  {r['path']}")
    elif a.cmd == "archived":
        rows = archived_list(home)
        if a.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['name']:<24} {row['when'] or ''}  {row['path']}")
    elif a.cmd == "mcp":
        if a.action == "measure":
            res = mcp_measure(home)
            print(json.dumps(res, indent=2) if a.json else
                  "\n".join(f"  {n:<28} tools={v['tools']:<3} {v['tokens']:,} tok"
                             for n, v in sorted(res["servers"].items(), key=lambda kv: -kv[1]["tokens"])))
            return 0
        if a.action == "list":
            rows = mcp_rows(home)
            if a.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    tok = f"{r['tokens']:,} tok" if r.get("tokens") else "-"
                    tools = r.get("tools") if r.get("tools") is not None else "?"
                    agent = r.get("agentName") or "DSH"
                    mode = "" if r.get("writable", True) else " read-only"
                    print(f"  {'on ' if r['enabled'] else 'off'} {agent:<18} {r['name']:<28} tools={tools:<3} {tok}{mode}")
        else:
            if not a.name:
                raise SystemExit("mcp on|off needs a server name")
            res = mcp_toggle(home, a.name, a.action == "on")
            print(json.dumps(res, indent=2) if a.json else "\n".join(mcp_toggle_lines(res)))
    elif a.cmd == "tui":
        tui(home, Path(a.repo).resolve(), a.profile)
    return 0


if __name__ == "__main__":
    sys.exit(main())
