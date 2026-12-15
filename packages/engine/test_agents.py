import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agents as ag
import agent_registry as registry


def mk(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text("---\nname: x\ndescription: d\n---\nbody\n")


def run_agents():
    """The registry drives everything: detection, paths, and counts."""
    # The spec table is the source of truth, not a hand-written list.
    assert len(registry.AGENTS) >= 66, len(registry.AGENTS)
    names = {row[0] for row in registry.AGENTS}
    for required in ("Claude Code", "Codex", "Cursor", "OpenCode", "Amp", "Cline",
                     "Gemini CLI", "GitHub Copilot", "Kilo Code", "Kiro CLI",
                     "Goose", "Windsurf", "Devin for Terminal", "Grok Build"):
        assert required in names, required

    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "repo"
        repo.mkdir()

        # No binary, no config: nothing is installed.
        with_open = ag.detect(home, repo, which=lambda _: None)
        assert with_open["total"] == 0, with_open["agents"]

        # A config directory alone is enough: the agent is installed.
        mk(home / ".claude/skills/alpha")
        mk(home / ".claude/skills/beta")
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert "claude" in rows, rows.keys()
        assert rows["claude"]["skills"] == 2, rows["claude"]
        assert rows["claude"]["binary"] == ""
        assert rows["claude"]["globalPath"] == ".claude/skills"

        # A project root shared by a dozen agents proves nothing on its own.
        mk(repo / ".agents/skills/gamma")
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert set(rows) == {"claude"}, rows.keys()
        assert rows["claude"]["skills"] == 2, rows["claude"]

        # The repo root this agent actually reads does count.
        mk(repo / ".claude/skills/gamma")
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert rows["claude"]["skills"] == 3, rows["claude"]
        assert any(r.endswith("/repo/.claude/skills") for r in rows["claude"]["skillRoots"]), rows["claude"]["skillRoots"]

        # A binary alone is enough, even without a config directory.
        only_bin = {r["key"]: r for r in ag.detect(
            home, repo, which=lambda cmd: "/usr/bin/" + cmd if cmd == "goose" else None)["agents"]}
        assert "goose" in only_bin, only_bin.keys()

        # Enabled MCP servers are counted for DSH only: other agents keep their own.
        store = home / ".dsh/storages/mcp_manager.json"
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text('{"tables": {"servers": {"on": {"enabled": true}, "off": {"enabled": false}}}}')
        mk(home / ".dsh/skills/alpha")
        rows = {r["key"]: r for r in ag.detect(home, repo, which=lambda _: None)["agents"]}
        assert rows["dsh"]["mcp"] == 1, rows["dsh"]
        assert rows["claude"]["mcp"] == 0, rows["claude"]

        # Manager is read from the binary path shape.
        assert ag.manager_of("/Users/x/.local/share/mise/installs/pi/latest/pi/pi") == "mise"
        assert ag.manager_of("/opt/homebrew/bin/zed") == "brew"
        assert ag.manager_of("") == ""
        home_bin = str(Path.home() / ".opencode/bin/opencode")
        assert ag.manager_of(home_bin) == "local", ag.manager_of(home_bin)

        # Default PATH probe finds binaries in user install dirs even under launchd PATH.
        local_bin = home / ".local/bin"
        local_bin.mkdir(parents=True, exist_ok=True)
        fake_claude = local_bin / "claude"
        fake_claude.write_text("#!/bin/sh\necho '2.0.0'\n")
        fake_claude.chmod(0o755)
        old_path = os.environ.get("PATH", "")
        os.environ["PATH"] = "/usr/bin:/bin"
        try:
            found = ag._default_which(home)("claude")
            assert found == str(fake_claude), found
        finally:
            os.environ["PATH"] = old_path

    # Every supported agent is listed even when not installed.
    assert len(ag.supported()) >= 66


if __name__ == "__main__":
    run_agents()
    print("ok: all agent detection tests passed")
