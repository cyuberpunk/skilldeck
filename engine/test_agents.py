import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agents as ag


def mk(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text("---\nname: x\ndescription: d\n---\nbody\n")


def run_agents():
    """Detection lists only installs, and counts the roots each agent reads."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "repo"
        repo.mkdir()

        # An agent with a config dir but no binary is still installed.
        mk(home / ".claude/skills/alpha")
        mk(home / ".claude/skills/beta")
        # No binary anywhere: detection must come from config dirs only.
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert "claude" in rows, rows.keys()
        assert rows["claude"]["skills"] == 2, rows["claude"]
        assert rows["claude"]["binary"] == ""
        assert rows["claude"]["manager"] == ""

        # An agent with neither binary nor config dir is not listed.
        assert "warp-not-installed" not in rows
        assert "pi" not in rows, rows.keys()

        # Repo-scoped skills are counted for the same agent.
        mk(repo / ".claude/skills/gamma")
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert rows["claude"]["skills"] == 3, rows["claude"]
        assert "gamma" in rows["claude"]["skillNames"]

        # Enabled MCP servers are counted; disabled ones are not.
        store = home / ".dsh/storages/mcp_manager.json"
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps({"tables": {"servers": {
            "on": {"enabled": True}, "off": {"enabled": False}}}}))
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert rows["dsh"]["mcp"] == 1, rows["dsh"]

        # Manager is read from the binary path shape.
        assert ag.manager_of("/Users/x/.local/share/mise/installs/pi/latest/pi/pi") == "mise"
        assert ag.manager_of("/opt/homebrew/bin/zed") == "brew"
        assert ag.manager_of("") == ""
        home_bin = str(Path.home() / ".opencode/bin/opencode")
        assert ag.manager_of(home_bin) == "local", ag.manager_of(home_bin)


if __name__ == "__main__":
    run_agents()
    print("ok: all agent detection tests passed")
