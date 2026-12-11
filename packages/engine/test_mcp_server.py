import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def call(home: Path, method: str, params=None, req_id=1):
    req = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        req["params"] = params
    return sm.mcp_response(home, req)


def write_skill(home: Path, name: str) -> None:
    d = sm.library_root(home) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text("# skill\n", encoding="utf8")


def test_initialize_and_tools_list():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        init = call(home, "initialize", {"protocolVersion": "2025-06-18"})
        assert init["result"]["protocolVersion"] == "2025-06-18", init
        assert init["result"]["serverInfo"]["name"] == "skilldeck"

        tools = call(home, "tools/list")
        names = [t["name"] for t in tools["result"]["tools"]]
        assert names == ["scan_skills", "attach_skill", "detach_skill", "set_favorite", "check_versions"], names


def test_scan_tool_returns_json():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "ui-taste")
        resp = call(home, "tools/call", {"name": "scan_skills", "arguments": {}})
        text = resp["result"]["content"][0]["text"]
        rows = json.loads(text)
        assert [r["name"] for r in rows] == ["ui-taste"], rows
        assert rows[0]["scope"] == "off"


def test_favorite_tool_writes_state():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "ui-taste")
        resp = call(home, "tools/call",
                    {"name": "set_favorite", "arguments": {"name": "ui-taste", "on": True}})
        assert "favorite ui-taste: on" in resp["result"]["content"][0]["text"], resp
        assert sm.load_state(home)["favorites"] == ["ui-taste"]


def test_unknown_tool_is_an_error():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        resp = call(home, "tools/call", {"name": "nope", "arguments": {}})
        assert resp["error"]["code"] == -32602, resp


def test_unknown_method_is_an_error():
    with tempfile.TemporaryDirectory() as tmp:
        resp = call(Path(tmp), "resources/list")
        assert resp["error"]["code"] == -32601, resp


def test_notifications_get_no_response():
    with tempfile.TemporaryDirectory() as tmp:
        req = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        assert sm.mcp_response(Path(tmp), req) is None


def test_stdio_loop_answers_one_line_per_request():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        stdin = io.StringIO("\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            "not a json line",
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        ]) + "\n")
        stdout = io.StringIO()
        sm.serve_mcp(home, stdin=stdin, stdout=stdout)
        lines = [ln for ln in stdout.getvalue().splitlines() if ln.strip()]
        assert len(lines) == 3, lines
        ids = [json.loads(ln)["id"] for ln in lines]
        assert ids == [1, None, 2], ids


if __name__ == "__main__":
    test_initialize_and_tools_list()
    test_scan_tool_returns_json()
    test_favorite_tool_writes_state()
    test_unknown_tool_is_an_error()
    test_unknown_method_is_an_error()
    test_notifications_get_no_response()
    test_stdio_loop_answers_one_line_per_request()
    print("ok: all mcp server tests passed")