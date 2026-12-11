import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def mk(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text("---\nname: x\ndescription: d\n---\nbody\n")


def run_targets():
    """Global writes follow detected agents, not a fixed list of six."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "alpha")

        # Nothing installed: only the core roots are offered.
        assert sm.global_targets(home) == [".dsh/skills", ".agents/skills"], sm.global_targets(home)

        # A config directory for an agent in the registry adds its root.
        (home / ".kiro").mkdir()
        targets = sm.global_targets(home)
        assert ".kiro/skills" in targets, targets
        # And the write lands there.
        II = sm.set_global(home, "alpha", True)
        assert (home / ".kiro/skills/alpha").is_symlink(), II
        assert (home / ".dsh/skills/alpha").is_symlink()

        # A directory for an agent outside the registry is ignored.
        (home / ".madeup-agent").mkdir()
        assert ".madeup-agent/skills" not in sm.global_targets(home)

        # Turning it off clears every root that was written.
        sm.set_global(home, "alpha", False)
        for t in targets:
            assert not (home / t / "alpha").exists(), t

        # Project targets stay minimal: defaults, plus roots the repo already has.
        assert sm.project_targets(repo) == [".agents/skills", ".claude/skills"], sm.project_targets(repo)
        (repo / ".kiro/skills").mkdir(parents=True)
        assert ".kiro/skills" in sm.project_targets(repo)


def engine(home: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(Path(sm.__file__).resolve()),
         "--home", str(home), *args],
        capture_output=True, text=True)


def run_roots():
    """attach and detach can change one named agent root only."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        # the engine resolves the repo, and on macOS /var is /private/var
        repo = repo.resolve()
        mk(home / sm.LIBRARY / "alpha")
        (repo / ".opencode/skills").mkdir(parents=True)
        roots = sm.project_targets(repo, home)
        assert roots == [".agents/skills", ".claude/skills", ".opencode/skills"], roots
        library = home / sm.LIBRARY / "alpha" / "SKILL.md"

        # one named root only
        res = engine(home, "attach", "alpha", str(repo),
                     "--root", ".claude/skills", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["name"] == "alpha", body
        assert body["root"] == ".claude/skills", body
        assert body["actions"] == [f"linked {repo / '.claude/skills/alpha'}"], body
        assert (repo / ".claude/skills/alpha").is_symlink()
        for other in (".agents/skills", ".opencode/skills"):
            assert not (repo / other / "alpha").exists(), other

        # no flag keeps the old behaviour: every root, a null root in JSON
        res = engine(home, "attach", "alpha", str(repo), "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["root"] is None, body
        for t in roots:
            assert (repo / t / "alpha").is_symlink(), t

        # detach on one root removes that link and leaves the others alone
        res = engine(home, "detach", "alpha", str(repo),
                     "--root", ".claude/skills", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["root"] == ".claude/skills", body
        assert not (repo / ".claude/skills/alpha").exists()
        for t in (".agents/skills", ".opencode/skills"):
            assert (repo / t / "alpha").is_symlink(), t
        assert library.is_file(), "detach must not touch the library copy"

        # an unknown root fails and names the roots the scope knows
        res = engine(home, "attach", "alpha", str(repo),
                     "--root", ".nope/skills", "--json")
        assert res.returncode != 0
        msg = res.stderr + res.stdout
        assert "unknown root: .nope/skills" in msg, msg
        for t in roots:
            assert t in msg, msg
        assert not (repo / ".nope").exists()

        # the all-root remove still works, and the text path is unchanged
        res = engine(home, "detach", "alpha", str(repo), "--json")
        assert res.returncode == 0, res.stderr
        assert json.loads(res.stdout)["root"] is None
        for t in roots:
            assert not (repo / t / "alpha").exists(), t
        text = engine(home, "attach", "alpha", str(repo))
        assert text.returncode == 0, text.stderr
        assert text.stdout.splitlines() == [
            f"linked {repo / t / 'alpha'}" for t in roots], text.stdout
        again = engine(home, "attach", "alpha", str(repo))
        assert again.stdout.splitlines() == [
            f"ok {repo / t / 'alpha'}" for t in roots], again.stdout
        assert library.is_file()


if __name__ == "__main__":
    run_targets()
    run_roots()
    print("ok: all target tests passed")
