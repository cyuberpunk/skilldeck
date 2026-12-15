import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agents as ag
import mcp_inventory as inv
import skill_manager as sm


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def rows_by(agent: str, home: Path):
    return {r["name"]: r for r in inv.rows(home) if r["agent"] == agent}


def run_standard_configs():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write(home / ".claude.json", json.dumps({"mcpServers": {
            "alpha": {"command": "node", "args": ["a.js"]},
            "beta": {"url": "https://example.test/mcp", "disabled": True},
        }}))
        write(home / ".cursor/mcp.json", json.dumps({"mcpServers": {
            "cua": {"command": "/usr/bin/cua", "args": ["mcp"], "type": "stdio"}}}))
        write(home / ".config/opencode/opencode.json", json.dumps({"mcp": {
            "tersio": {"type": "local", "command": ["tersio", "mcp"], "enabled": True},
            "servers": {"browse": {"type": "local", "command": ["browse", "mcp"]}},
        }}))
        write(home / ".grok/config.toml", """
disabled_mcp_servers = ["beta"]
[mcp_servers.alpha]
command = "/usr/bin/alpha"
args = ["mcp"]
[mcp_servers.beta]
url = "https://beta.test/mcp"
enabled = true
[mcp_servers.gamma]
command = "/usr/bin/gamma"
enabled = false
""")
        write(home / ".omp/agent/mcp.json", json.dumps({
            "mcpServers": {
                "on": {"command": "on", "args": []},
                "listed": {"command": "listed"},
                "off": {"command": "off", "enabled": False},
            },
            "disabledServers": ["listed"],
        }))
        write(home / ".commandcode/mcp.json", json.dumps({"mcpServers": {
            "rea": {"transport": "stdio", "enabled": True, "command": "rea", "args": ["mcp"]},
            "stale": {"transport": "stdio", "enabled": False, "command": "stale"}}}))
        assert rows_by("command-code", home)["stale"]["enabled"] is True
        devin = """{
  // one shared file for Devin and current Windsurf Cascade
  "mcpServers": {
    "doop": {"url": "https://doop.test/mcp"},
    "ini": {"command": "npx", "args": ["-y", "ini"], "disabled": true},
  },
}
"""
        write(home / ".config/devin/mcp_config.json", devin)
        write(home / ".kiro/settings/mcp.json", json.dumps({"mcpServers": {
            "pencil": {"command": "pencil", "disabled": True}}}))
        write(home / ".pi/agent/mcp.json", json.dumps({"mcpServers": {
            "rea": {"command": "rea", "enabled": False},
            "tersio": {"command": "tersio", "enabled": True}}}))
        write(home / ".hermes/config.yaml", """
plugins: {}
mcp_servers:
  hermes:
    command: /usr/bin/hermes-mcp
    args: ["serve"]
    enabled: false
terminal: {}
""")
        write(home / ".qoder-cn/settings.json", json.dumps({"mcpServers": {
            "qoder": {"command": "qoder-mcp", "disabled": True}}}))
        write(home / ".config/zed/settings.json", """{
  // comments stay out of the way, and a URL may contain //
  "context_servers": {
    "zeta": {"command": "zed-mcp", "args": ["--x"],},
  },
}
""")
        write(home / ".fx/mcp.json", json.dumps({"mcpServers": {
            "fx": {"command": ["fx-mcp"], "enabled": False}}}))

        claude = rows_by("claude", home)
        assert claude["alpha"]["enabled"] is True and claude["alpha"]["writable"] is False
        # No documented per-entry enable flag in Claude Code; the stale disabled: true
        # is ignored because claude mcp list still shows that entry connected.
        assert claude["beta"]["enabled"] is True, claude["beta"]
        assert claude["alpha"]["id"] == "claude:alpha", claude["alpha"]
        assert claude["alpha"]["configLabel"] == "~/.claude.json", claude["alpha"]
        assert rows_by("cursor", home)["cua"]["transport"] == "stdio"

        opencode = rows_by("opencode", home)
        assert set(opencode) == {"browse", "tersio"}, opencode
        assert opencode["browse"]["endpoint"] == "browse mcp", opencode["browse"]

        grok = rows_by("grok", home)
        assert grok["alpha"]["enabled"] is True, grok["alpha"]
        assert grok["beta"]["enabled"] is False, grok["beta"]
        assert grok["gamma"]["enabled"] is False, grok["gamma"]
        assert grok["beta"]["transport"] == "http" and grok["beta"]["endpoint"] == "https://beta.test/mcp"

        omp = rows_by("omp", home)
        assert omp["on"]["enabled"] is True and omp["off"]["enabled"] is False
        assert omp["listed"]["enabled"] is False, omp["listed"]

        devin_rows = rows_by("devin", home)
        assert devin_rows["doop"]["enabled"] is True, devin_rows
        assert devin_rows["ini"]["enabled"] is False, devin_rows["ini"]
        windsurf = rows_by("windsurf", home)
        assert set(windsurf) == {"doop", "ini"}, windsurf
        assert windsurf["doop"]["configLabel"] == "~/.config/devin/mcp_config.json"

        assert rows_by("kiro-cli", home)["pencil"]["enabled"] is False
        pi = rows_by("pi", home)
        assert pi["rea"]["enabled"] is False and pi["tersio"]["enabled"] is True
        hermes = rows_by("hermes-agent", home)["hermes"]
        assert hermes["enabled"] is False and hermes["endpoint"] == "/usr/bin/hermes-mcp serve", hermes
        assert rows_by("qoder-cn", home)["qoder"]["enabled"] is False
        zed = rows_by("zed", home)["zeta"]
        assert zed["enabled"] is True and zed["endpoint"] == "zed-mcp --x", zed
        assert rows_by("fx", home)["fx"]["enabled"] is True


def run_counts_and_dsh_rows():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        store = home / sm.MCP_STORE
        write(store, json.dumps({"tables": {"servers": {
            "on": {"enabled": True, "transport": "stdio"},
            "off": {"enabled": False, "transport": "stdio"},
        }}}))
        write(home / ".claude.json", json.dumps({"mcpServers": {
            "alpha": {"command": "a"}, "beta": {"command": "b", "enabled": False}}}))
        assert inv.counts(home) == {"dsh": 1, "claude": 2}, inv.counts(home)

        rows = {r["id"]: r for r in sm.mcp_rows(home)}
        assert set(rows) == {"on", "off", "claude:alpha", "claude:beta"}, rows
        assert rows["on"]["writable"] is True and rows["claude:alpha"]["writable"] is False
        assert rows["claude:alpha"]["tokens"] is None and rows["claude:alpha"]["toolNames"] == []


def run_agent_counts_and_zed_detection():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "repo"
        repo.mkdir()
        (home / ".dsh/skills").mkdir(parents=True)
        write(home / ".dsh/storages/mcp_manager.json", json.dumps({"tables": {"servers": {
            "on": {"enabled": True}, "off": {"enabled": False}}}}))
        (home / ".claude/skills").mkdir(parents=True)
        write(home / ".claude.json", json.dumps({"mcpServers": {
            "alpha": {"command": "a"}}}))

        found = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert found["claude"]["mcp"] == 1, found["claude"]
        assert found["dsh"]["mcp"] == 1, found["dsh"]

        (home / ".agents/skills").mkdir(parents=True)
        found = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert "zed" not in found, found.keys()

        write(home / ".config/zed/settings.json", json.dumps({"context_servers": {
            "zeta": {"command": "zed-mcp"}}}))
        found = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        zed = found["zed"]
        assert zed["mcp"] == 1, zed
        assert zed["globalPath"] == ".agents/skills", zed
        assert zed["home"].endswith("/.config/zed"), zed


def run_parse_fallbacks():
    toml = inv._toml_subset(
        'disabled_mcp_servers = ["b"]\n[mcp_servers.a]\ncommand = "a"\nargs = ["mcp"]\n'
        '[mcp_servers.b]\nenabled = false\nurl = "https://b.test/mcp"\n')
    assert toml["disabled_mcp_servers"] == ["b"], toml
    assert toml["mcp_servers"]["b"]["url"] == "https://b.test/mcp", toml
    yaml = inv._yaml_servers_text(
        'mcp_servers:\n  one:\n    command: run-one\n    enabled: false\n')
    assert yaml["one"]["enabled"] is False and yaml["one"]["command"] == "run-one", yaml


if __name__ == "__main__":
    run_standard_configs()
    run_counts_and_dsh_rows()
    run_agent_counts_and_zed_detection()
    run_parse_fallbacks()
    print("ok: all MCP inventory tests passed")
