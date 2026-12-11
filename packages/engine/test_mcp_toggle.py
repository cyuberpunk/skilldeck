import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm

ENGINE = Path(sm.__file__).resolve()
KEYS = {"name", "enabled", "changed", "note"}


def write_servers(home: Path, servers: dict) -> Path:
    store = home / sm.MCP_STORE
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps({"tables": {"servers": servers}}))
    return store


def write_store(home: Path, enabled: bool) -> Path:
    return write_servers(home, {"srv": {"enabled": enabled, "transport": "stdio"}})


def cli(home: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ENGINE), "--home", str(home), "mcp", *args],
                          capture_output=True, text=True)


def run_toggle_result():
    """The result reports the state after the call, whether it moved, and the warning."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        store = write_store(home, False)

        first = cli(home, "on", "srv", "--json")
        assert first.returncode == 0, first.stderr
        on = json.loads(first.stdout)
        assert set(on) == KEYS, on
        assert on["name"] == "srv", on
        assert on["enabled"] is True, on
        assert on["changed"] is True, on

        second = cli(home, "on", "srv", "--json")
        assert second.returncode == 0, second.stderr
        again = json.loads(second.stdout)
        assert set(again) == KEYS, again
        assert again["enabled"] is True and again["changed"] is False, again

        off = json.loads(cli(home, "off", "srv", "--json").stdout)
        assert off["enabled"] is False and off["changed"] is True, off
        twice = json.loads(cli(home, "off", "srv", "--json").stdout)
        assert twice["enabled"] is False and twice["changed"] is False, twice
        assert {on["note"], again["note"], off["note"], twice["note"]} == {on["note"]}, on

        saved = json.loads(store.read_text())
        assert saved["tables"]["servers"]["srv"]["enabled"] is False, saved
        assert isinstance(saved["tables"]["servers"]["srv"]["updatedAt"], int), saved
        assert store.read_text().startswith('{\n "tables"'), "store keeps indent 1"
        assert store.stat().st_mode & 0o777 == 0o600, oct(store.stat().st_mode)


def run_note_text():
    """The note names the rewrite risk without a vendor name or an em dash."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_store(home, False)
        res = sm.mcp_toggle(home, "srv", True)
        note = res["note"]
        assert note == sm.MCP_TOGGLE_NOTE, note
        assert "running agent" in note, note
        assert "rewrite" in note and "configuration" in note, note
        assert "revert" in note, note
        assert "DSH" not in note and "DeepSeek" not in note, note
        assert "\u2014" not in note and "\u2013" not in note, note
        assert "\n" not in note, note


def run_human_output():
    """One line for the toggle, plus the warning exactly when the call moved the server."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_store(home, False)

        moved = cli(home, "on", "srv")
        assert moved.returncode == 0, moved.stderr
        lines = moved.stdout.splitlines()
        assert lines[0] == "mcp srv enabled: restart DSH to apply", lines
        assert lines[1] == sm.MCP_TOGGLE_NOTE, lines

        idle = cli(home, "on", "srv")
        assert idle.stdout.splitlines() == ["mcp srv enabled: restart DSH to apply"], idle.stdout

        stopped = cli(home, "off", "srv")
        assert stopped.stdout.splitlines() == ["mcp srv disabled: restart DSH to apply",
                                               sm.MCP_TOGGLE_NOTE], stopped.stdout


def run_list_shape():
    """mcp list --json keeps the row shape it had before the toggle changed."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_store(home, True)
        res = cli(home, "list", "--json")
        assert res.returncode == 0, res.stderr
        rows = json.loads(res.stdout)
        assert rows == [{"name": "srv", "enabled": True, "transport": "stdio",
                         "tools": None, "tokens": None, "endpoint": None,
                         "toolNames": [], "lastUsed": None}], rows

        missing = cli(home, "on", "nope", "--json")
        assert missing.returncode != 0, missing.stdout
        assert "no MCP server named nope" in missing.stderr, missing.stderr


def run_list_details():
    """mcp list --json adds endpoint, toolNames and lastUsed, read from the store only."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_servers(home, {
            "stdio": {"enabled": True, "transport": "stdio",
                      "command": "/usr/bin/mcp", "args": ["serve", "--port", "1"]},
            "http": {"enabled": False, "transport": "streamable-http",
                     "url": "https://example.test/mcp"},
            "bare": {"enabled": True, "transport": "stdio"},
            "used": {"enabled": True, "transport": "stdio", "command": "node",
                     "args": ["server.js"], "lastUsed": 1796916733313,
                     "toolNames": ["a", "b", "c", "d", "e", "f", "g"]},
            "objects": {"enabled": True, "transport": "stdio", "command": "x",
                        "toolNames": [{"name": "one"}, {"name": "two"}]},
        })
        res = cli(home, "list", "--json")
        assert res.returncode == 0, res.stderr
        rows = {r["name"]: r for r in json.loads(res.stdout)}
        assert list(rows) == ["bare", "http", "objects", "stdio", "used"], list(rows)

        assert set(rows["stdio"]) == {"name", "enabled", "transport", "tools", "tokens",
                                      "endpoint", "toolNames", "lastUsed"}, rows["stdio"]
        assert rows["stdio"]["endpoint"] == "/usr/bin/mcp serve --port 1", rows["stdio"]
        assert rows["http"]["endpoint"] == "https://example.test/mcp", rows["http"]
        assert rows["bare"]["endpoint"] is None, rows["bare"]
        assert rows["bare"]["toolNames"] == [] and rows["bare"]["lastUsed"] is None, rows["bare"]
        assert rows["used"]["endpoint"] == "node server.js", rows["used"]
        assert rows["used"]["toolNames"] == ["a", "b", "c", "d", "e"], rows["used"]
        assert rows["used"]["lastUsed"] == 1796916733313, rows["used"]
        assert rows["objects"]["toolNames"] == ["one", "two"], rows["objects"]

        # the five keys the desktop already reads keep their meaning
        assert rows["stdio"]["enabled"] is True and rows["http"]["enabled"] is False, rows
        assert rows["http"]["transport"] == "streamable-http", rows["http"]
        assert rows["stdio"]["tools"] is None and rows["stdio"]["tokens"] is None, rows["stdio"]


if __name__ == "__main__":
    run_toggle_result()
    run_note_text()
    run_human_output()
    run_list_shape()
    run_list_details()
    print("ok: all mcp toggle tests passed")
