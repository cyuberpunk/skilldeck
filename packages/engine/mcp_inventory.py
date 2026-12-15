"""Read every installed agent's user-level MCP server configuration.

This module never writes MCP config. DSH is the only writable format for now;
every other row is reported read-only. Rows use the same field names as the DSH
rows in skill_manager plus the source fields the desktop groups by.
"""
import json
import re
from pathlib import Path


AGENT_NAMES = {
    "claude": "Claude Code",
    "cursor": "Cursor",
    "opencode": "OpenCode",
    "grok": "Grok Build",
    "omp": "OMP",
    "command-code": "Command Code",
    "devin": "Devin for Terminal",
    "windsurf": "Windsurf",
    "kiro-cli": "Kiro CLI",
    "pi": "Pi",
    "hermes-agent": "Hermes Agent",
    "qoder-cn": "Qoder CN",
    "zed": "Zed",
    "fx": "fx",
}


def _strip_jsonc(text):
    """Drop // and /* */ comments without touching strings or URLs."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            out.append(text[i:j])
            i = j
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end < 0:
                return None
            out.append("\n" * text.count("\n", i, end + 2))
            i = end + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _drop_trailing_commas(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            out.append(text[i:j])
            i = j
        elif c == ",":
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j] in "}]":
                i += 1
            else:
                out.append(c)
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _load(path):
    try:
        text = Path(path).read_text()
    except (OSError, ValueError):
        return None
    clean = _strip_jsonc(text)
    if clean is None:
        return None
    for candidate in (clean, _drop_trailing_commas(clean)):
        try:
            return json.loads(candidate)
        except ValueError:
            pass
    return None


def _toml(path):
    try:
        import tomllib
    except ImportError:
        # Python 3.10 has no tomllib. Grok's file is still optional on those hosts.
        return _toml_subset(Path(path).read_text())
    try:
        return tomllib.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _toml_subset(text):
    """Enough TOML for the Grok mcp_servers table on Python 3.10."""
    root = {}
    cur = root
    pending = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if pending:
            pending.append(line)
            line = " ".join(pending)
            pending = []
        if line.startswith("[") and line.endswith("]"):
            names = [p.strip().strip("\"'") for p in line[1:-1].split(".")]
            cur = root
            for part in names:
                cur = cur.setdefault(part, {})
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip().strip("\"'"), value.strip()
        if value.startswith("[") and "]" not in value:
            pending.append(raw)
            cur.pop(key, None)
            continue
        if value in ("true", "false"):
            val = value == "true"
        elif value.startswith("["):
            try:
                val = json.loads(value.replace("'", '"'))
            except ValueError:
                val = []
        elif value.startswith('"') or value.startswith("'"):
            val = value[1:value.rfind(value[0])] if value[0] in value[1:] else value
        else:
            try:
                val = int(value)
            except ValueError:
                val = value
        cur[key] = val
    return root


def _yaml_scalar(value):
    value = value.strip()
    if not value:
        return None
    if value.lower() in ("true", "yes", "on"):
        return True
    if value.lower() in ("false", "no", "off"):
        return False
    if value.lower() in ("null", "~"):
        return None
    if value[0] == value[-1] and value[0] in '\"\'':
        return value[1:-1]
    if value.startswith("["):
        inner = value[1:-1]
        return [p.strip().strip('\"\'') for p in inner.split(",") if p.strip()]
    return value


def _yaml_servers(path):
    """Minimal block reader for Hermes' top-level mcp_servers map."""
    try:
        return _yaml_servers_text(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _yaml_servers_text(text):
    lines = text.splitlines()
    servers = {}
    current = None
    child_indent = None
    in_block = False
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if not in_block:
            if indent == 0 and re.match(r"mcp_servers\s*:\s*$", line):
                in_block = True
            continue
        if indent == 0:
            break
        if child_indent is None:
            child_indent = indent
        if indent <= child_indent:
            if current is None or indent < child_indent:
                child_indent = indent
            if line.endswith(":"):
                name = line[:-1].strip().strip('\"\'')
                current = name
                servers[name] = {}
            continue
        if current is None or ":" not in line:
            continue
        key, value = line.split(":", 1)
        servers[current][key.strip()] = _yaml_scalar(value.split(" #", 1)[0])
    return servers


def _tilde(path, home):
    try:
        return "~/" + str(Path(path).relative_to(home))
    except ValueError:
        return str(path)


def _endpoint(entry):
    command = entry.get("command")
    args = entry.get("args")
    if isinstance(command, list):
        parts = [str(x) for x in command]
        if isinstance(args, list):
            parts.extend(str(x) for x in args)
        return " ".join(parts) or None
    if isinstance(command, str) and command:
        parts = [command]
        if isinstance(args, list):
            parts.extend(str(x) for x in args)
        return " ".join(parts)
    url = entry.get("url") or entry.get("serverUrl")
    return str(url) if url else None


def _transport(entry):
    raw = str(entry.get("transport") or entry.get("type") or "").strip().lower()
    if raw in ("http", "https", "streamable-http", "streamable_http", "remote"):
        return "http"
    if raw in ("sse", "http-sse"):
        return "sse"
    if raw in ("stdio", "local", "command"):
        return "stdio"
    if entry.get("url") or entry.get("serverUrl"):
        return "http"
    return "stdio" if entry.get("command") is not None else None


_DISABLED_FLAG = {"opencode", "devin", "kiro-cli", "qoder-cn"}
_ENABLED_FLAG = {"omp", "grok", "pi", "hermes-agent"}


def _enabled(entry, agent):
    """Only trust enable flags that each agent documents.

    Claude Code, Cursor, Command Code, Windsurf, Zed and fx expose no documented
    per-entry flag. Local Claude and Command Code files can still carry stale
    fields; claude mcp list treats inisiasi as connected despite disabled: true.
    """
    if agent in _DISABLED_FLAG:
        return entry.get("disabled") is not True
    if agent in _ENABLED_FLAG:
        return entry.get("enabled") is not False
    return True


def _row(home, agent, name, entry, path, enabled=None):
    if not isinstance(entry, dict):
        return None
    agent_name = AGENT_NAMES.get(agent, agent)
    return {
        "name": name,
        "enabled": _enabled(entry) if enabled is None else bool(enabled),
        "transport": _transport(entry),
        "tools": None,
        "tokens": None,
        "endpoint": _endpoint(entry),
        "toolNames": [],
        "measuredAt": None,
        "lastUsed": None,
        "id": f"{agent}:{name}",
        "agent": agent,
        "agentName": agent_name,
        "writable": False,
        "scope": "global",
        "configPath": str(path),
        "configLabel": _tilde(path, home),
    }


def _map_rows(home, agent, path, servers, disabled=None, disabled_names=None):
    if not isinstance(servers, dict):
        return []
    rows = []
    for name in sorted(servers, key=lambda n: str(n).lower()):
        entry = servers[name]
        if not isinstance(entry, dict):
            continue
        enabled = _enabled(entry, agent)
        if isinstance(disabled_names, (list, tuple, set)) and name in disabled_names:
            enabled = False
        if isinstance(disabled, (list, tuple, set)) and name in disabled:
            enabled = False
        row = _row(home, agent, str(name), entry, path, enabled)
        if row:
            rows.append(row)
    return rows


def _unique(rows):
    seen = set()
    out = []
    for row in rows:
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        out.append(row)
    return out


def _open_code_servers(mcp):
    if not isinstance(mcp, dict):
        return {}
    out = {}
    nested = mcp.get("servers")
    if isinstance(nested, dict):
        out.update(nested)
    for name, entry in mcp.items():
        if name == "servers" or not isinstance(entry, dict):
            continue
        out.setdefault(name, entry)
    return out


def rows(home):
    """Every non-DSH MCP server found in the installed user configs."""
    home = Path(home)
    out = []
    add = out.extend

    # Claude Code keeps user servers in ~/.claude.json before the project map.
    claude = _load(home / ".claude.json") or {}
    add(_map_rows(home, "claude", home / ".claude.json", claude.get("mcpServers")))

    cursor = _load(home / ".cursor/mcp.json") or {}
    add(_map_rows(home, "cursor", home / ".cursor/mcp.json", cursor.get("mcpServers")))

    # OpenCode's V2 file uses mcp.servers.<name>; 2.5+ still accepts legacy
    # mcp.<name> in the same file. Prefer the valid JSON file over a malformed .jsonc.
    oc = None
    for name in ("opencode.json", "opencode.jsonc"):
        p = home / ".config/opencode" / name
        data = _load(p)
        if data is not None:
            oc = (p, _open_code_servers(data.get("mcp")))
            break
    if oc:
        add(_map_rows(home, "opencode", oc[0], oc[1]))

    # Grok Build uses TOML. disabled_mcp_servers wins over enabled=true.
    grok_p = home / ".grok/config.toml"
    grok = _toml(grok_p) if grok_p.is_file() else {}
    add(_map_rows(home, "grok", grok_p, grok.get("mcp_servers"),
                  disabled_names=grok.get("disabled_mcp_servers")))

    # OMP: disabledServers wins; enabledServers can lift enabled:false.
    omp_p = home / ".omp/agent/mcp.json"
    omp = _load(omp_p) or {}
    servers = omp.get("mcpServers") or {}
    disabled_omp = omp.get("disabledServers") or []
    enabled_omp = omp.get("enabledServers")
    rows_omp = []
    for name, entry in servers.items() if isinstance(servers, dict) else []:
        if not isinstance(entry, dict):
            continue
        if name in disabled_omp:
            enabled = False
        elif isinstance(enabled_omp, list) and name in enabled_omp:
            enabled = True
        else:
            enabled = _enabled(entry, "omp")
        r = _row(home, "omp", str(name), entry, omp_p, enabled)
        if r:
            rows_omp.append(r)
    rows_omp.sort(key=lambda r: r["name"].lower())
    add(rows_omp)

    cc_p = home / ".commandcode/mcp.json"
    cc = _load(cc_p) or {}
    add(_map_rows(home, "command-code", cc_p, cc.get("mcpServers")))

    # Devin and current Windsurf Cascade share ~/.config/devin/mcp_config.json.
    devin_p = home / ".config/devin/mcp_config.json"
    devin = _load(devin_p) or {}
    add(_map_rows(home, "devin", devin_p, devin.get("mcpServers")))

    windsurf_paths = [home / ".codeium/windsurf/mcp_config.json",
                      home / ".codeium/windsurf-next/mcp_config.json", devin_p]
    for wp in windsurf_paths:
        if not wp.is_file():
            continue
        data = devin if wp == devin_p else (_load(wp) or {})
        add(_unique(_map_rows(home, "windsurf", wp, data.get("mcpServers"))))
        break

    kiro_p = home / ".kiro/settings/mcp.json"
    kiro = _load(kiro_p) or {}
    add(_map_rows(home, "kiro-cli", kiro_p, kiro.get("mcpServers")))

    pi_p = home / ".pi/agent/mcp.json"
    pi = _load(pi_p) or {}
    add(_map_rows(home, "pi", pi_p, pi.get("mcpServers")))

    hermes_p = home / ".hermes/config.yaml"
    add(_map_rows(home, "hermes-agent", hermes_p, _yaml_servers(hermes_p)))

    # Qoder CN CLI settings and the IDE mcp.json both use mcpServers.
    for qp in (home / ".qoder-cn/settings.json", home / ".qoder-cn/mcp.json"):
        if qp.is_file():
            q = _load(qp) or {}
            add(_map_rows(home, "qoder-cn", qp, q.get("mcpServers")))

    zed_p = home / ".config/zed/settings.json"
    zed = _load(zed_p) or {}
    add(_map_rows(home, "zed", zed_p, zed.get("context_servers")))

    fx_p = home / ".fx/mcp.json"
    fx = _load(fx_p) or {}
    add(_map_rows(home, "fx", fx_p, fx.get("mcpServers")))

    return _unique(out)


def _dsh_count(home):
    data = _load(Path(home) / ".dsh/storages/mcp_manager.json") or {}
    servers = (data.get("tables") or {}).get("servers") or {}
    return sum(1 for s in servers.values() if isinstance(s, dict) and s.get("enabled"))


def counts(home):
    """agent key -> enabled server count, for every agent with readable config."""
    out = {"dsh": _dsh_count(home)}
    for row in rows(home):
        key = row["agent"]
        out.setdefault(key, 0)
        if row["enabled"]:
            out[key] += 1
    return out
