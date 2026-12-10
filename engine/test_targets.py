import os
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


if __name__ == "__main__":
    run_targets()
    print("ok: all target tests passed")
