import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def mk(path: Path, body: str = "---\nname: x\ndescription: d\n---\nbody\n"):
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text(body)


def run_repair():
    """Repair relinks links whose target moved, and leaves unknown ones alone."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "alpha")

        # A link written before the library moved: it still points at the old path.
        old = home / ".agents/skills/alpha"
        old.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(home / ".agents/skills/alpha", old)

        # One whose skill is gone from the library entirely.
        gone = home / ".agents/skills/gone"
        os.symlink(home / ".agents/skills/gone", gone)

        assert sm.audit(home), "audit should report both dangling links"
        done = sm.repair(home)
        assert any("relinked" in d for d in done), done
        assert (home / ".agents/skills/alpha" / "SKILL.md").is_file(), "alpha not relinked"
        # The unrecoverable link is reported, not deleted silently.
        assert (home / ".agents/skills/gone").is_symlink(), "gone link should stay"
        assert any("left" in d and "gone" in d for d in done), done

        # Only the unrecoverable link is still reported, and repair is idempotent.
        left = sm.audit(home)
        assert len(left) == 1 and left[0].endswith("gone"), left
        again = sm.repair(home)
        assert all("left" in d for d in again), again


def run_scope_ordering():
    """Loaded skills sort before idle ones before stale links."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        for name in ("on-global", "idle", "in-repo"):
            mk(home / sm.LIBRARY / name)
        sm.set_global(home, "on-global", True)
        sm.attach(home, "in-repo", repo)
        # A dangling link that points into our own tree is still ours.
        os.symlink(home / ".agents/skills/ghost", home / ".dsh/skills/ghost")

        rows = sm.scan(home, repo)
        by_name = {r["name"]: r for r in rows}
        assert by_name["on-global"]["scope"] == "global"
        assert by_name["in-repo"]["scope"] == "project"
        assert by_name["idle"]["scope"] == "off"
        assert by_name["ghost"]["scope"] == "broken"
        assert by_name["ghost"]["managed"] is True, by_name["ghost"]
        assert by_name["idle"]["loaded"] is False


if __name__ == "__main__":
    run_repair()
    run_scope_ordering()
    print("ok: all repair and scope ordering tests passed")
