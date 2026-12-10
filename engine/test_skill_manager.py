import json
import os
import sys
import tempfile
from pathlib import Path

import skill_manager as sm


def mk(home: Path, rel: str, body: str = "---\nname: x\ndescription: d\n---\n"):
    p = home / rel
    p.mkdir(parents=True, exist_ok=True)
    (p / "SKILL.md").write_text(body)
    return p


def write_profile(home: Path, name: str, **kw):
    """Trailing underscore keys map to the JSON key (global_ -> global)."""
    body = {k.rstrip("_"): v for k, v in kw.items()}
    d = home / sm.PROFILES
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"name": name, **body}))


def run():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home, sm.LIBRARY + "/alpha")
        mk(home, sm.LIBRARY + "/beta")
        mk(home, sm.LIBRARY + "/gamma")

        # attach writes the default agent homes, and is idempotent
        sm.attach(home, "alpha", repo)
        sm.attach(home, "alpha", repo)
        for t in sm.DEFAULT_PROJECT_TARGETS:
            assert (repo / t / "alpha").is_symlink()
            assert (repo / t / "alpha" / "SKILL.md").exists()
        # an agent root the repo already has is linked too; the rest stay untouched
        (repo / ".opencode/skills").mkdir(parents=True)
        sm.attach(home, "gamma", repo)
        assert (repo / ".opencode/skills/gamma").is_symlink()
        assert not (repo / ".pi").exists()

        # detach removes only links
        sm.detach(home, "alpha", repo)
        assert not (repo / ".agents/skills/alpha").exists()

        # refuse to overwrite real directory
        mk(repo, ".agents/skills/beta")
        try:
            sm.attach(home, "beta", repo)
            raise AssertionError("should refuse real dir")
        except SystemExit:
            pass
        assert (repo / ".agents/skills/beta" / "SKILL.md").is_file()

        # scope tells apart "loads right now" from "installed but idle"
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        # alpha was detached above, so it is in the library and loads nowhere
        assert rows["alpha"]["scope"] == "off", rows["alpha"]
        assert rows["alpha"]["loaded"] is False
        # beta is a real directory in the repo, never a managed library link
        assert rows["beta"]["scope"] == "project", rows["beta"]
        # gamma is attached to the repo, so it started project scoped
        assert rows["gamma"]["scope"] == "project", rows["gamma"]

        sm.set_global(home, "gamma", True)
        assert (home / ".dsh/skills/gamma").is_symlink()
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        # global plus this repo is what "both" means
        assert rows["gamma"]["scope"] == "both", rows["gamma"]
        assert rows["gamma"]["loaded"] is True

        sm.set_global(home, "gamma", False)
        assert not (home / ".dsh/skills/gamma").exists()
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        assert rows["gamma"]["scope"] == "project", rows["gamma"]

        # global off clears every target, not just the first
        for t in sm.GLOBAL_TARGETS:
            (home / t).mkdir(parents=True, exist_ok=True)
            os.symlink(home / sm.LIBRARY / "gamma", home / t / "gamma")
        sm.set_global(home, "gamma", False)
        for t in sm.GLOBAL_TARGETS:
            assert not (home / t / "gamma").exists(), t

        # archive / restore round trip
        sm.archive(home, "gamma")
        assert (home / sm.ARCHIVE / "gamma").is_dir()
        assert not (home / sm.LIBRARY / "gamma").exists()
        sm.restore(home, "gamma")
        assert (home / sm.LIBRARY / "gamma").is_dir()

        # library is NOT a global target any more (that was the bug)
        assert sm.LIBRARY not in sm.GLOBAL_TARGETS

        # the refused real dir from the previous case would block the profile too
        import shutil
        shutil.rmtree(repo / ".agents/skills/beta")

        # profile apply: idempotent, writes state, links project skills
        write_profile(home, "coding", global_=["alpha"], project=["beta"])
        sm.profile_apply(home, "coding", repo, True)
        sm.profile_apply(home, "coding", repo, True)
        st = sm.load_state(home)
        assert st["profiles"]["active"] == "coding"
        assert st["profiles"]["perRepo"][str(repo)] == "coding"
        assert (home / ".dsh/skills/alpha").is_symlink()
        assert (repo / ".agents/skills/beta").is_symlink()

        # profile naming a missing skill fails before writing anything
        write_profile(home, "broken", global_=["alpha", "nope"])
        before = sm.load_state(home)["profiles"]["active"]
        try:
            sm.profile_apply(home, "broken", repo, True)
            raise AssertionError("should refuse unknown skill")
        except SystemExit as e:
            assert "missing from the library" in str(e)
        assert sm.load_state(home)["profiles"]["active"] == before

        # duplicate entries are rejected
        write_profile(home, "dupe", global_=["alpha", "alpha"])
        try:
            sm.profile_apply(home, "dupe", repo, False)
            raise AssertionError("should refuse duplicates")
        except SystemExit as e:
            assert "repeats" in str(e)

        # mcp rows and toggle write through to the store
        store = home / sm.MCP_STORE
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps({"tables": {"servers": {
            "alpha": {"enabled": True, "transport": "stdio"},
            "beta": {"enabled": False, "transport": "streamable-http"}}}}))
        rows = {r["name"]: r for r in sm.mcp_rows(home)}
        assert rows["alpha"]["enabled"] and not rows["beta"]["enabled"]
        sm.mcp_toggle(home, "beta", True)
        again = {r["name"]: r for r in sm.mcp_rows(home)}
        assert again["beta"]["enabled"]
        try:
            sm.mcp_toggle(home, "nope", True)
            raise AssertionError("should refuse unknown server")
        except SystemExit:
            pass

        # whitelist: always on, survives profile switches, refuses to be turned off
        sm.wl_add(home, "skills", "gamma")
        assert (home / ".dsh/skills/gamma").is_symlink()
        assert "gamma" in sm.load_state(home)["whitelist"]["skills"]
        write_profile(home, "design2", global_=["alpha"], project=[])
        sm.profile_apply(home, "design2", repo, True)
        assert (home / ".dsh/skills/gamma").is_symlink(), "whitelisted skill must survive"
        assert (home / ".dsh/skills/alpha").is_symlink()
        try:
            sm.set_global(home, "gamma", False)
            raise AssertionError("should refuse to turn off a whitelisted skill")
        except SystemExit as e:
            assert "whitelisted" in str(e)
        sm.wl_remove(home, "skills", "gamma")
        sm.set_global(home, "gamma", False)
        assert not (home / ".dsh/skills/gamma").exists()
        try:
            sm.wl_add(home, "skills", "nope")
            raise AssertionError("should refuse unknown skill")
        except SystemExit as e:
            assert "not in library" in str(e)

        # whitelisted MCP servers stay on and refuse to be disabled
        sm.wl_add(home, "mcp", "beta")
        assert {r["name"]: r for r in sm.mcp_rows(home)}["beta"]["enabled"]
        try:
            sm.mcp_toggle(home, "beta", False)
            raise AssertionError("should refuse to disable a whitelisted server")
        except SystemExit as e:
            assert "whitelisted" in str(e)

        # security: path traversal and sneaky names are rejected before path join
        for bad in ("../etc", "a/b", ".hidden", "", ".."):
            for fn in (
                lambda b=bad: sm.attach(home, b, repo),
                lambda b=bad: sm.detach(home, b, repo),
                lambda b=bad: sm.set_global(home, b, True),
                lambda b=bad: sm.archive(home, b),
                lambda b=bad: sm.restore(home, b),
                lambda b=bad: sm.load_profile(home, b),
                lambda b=bad: sm.wl_add(home, "skills", b),
            ):
                try:
                    fn()
                    raise AssertionError(f"should reject unsafe name {bad!r}")
                except SystemExit as e:
                    assert "invalid" in str(e), str(e)

        # state and mcp storage files keep owner-only 0600 permissions
        assert (os.stat(home / sm.STATE).st_mode & 0o777) == 0o600
        assert (os.stat(home / sm.MCP_STORE).st_mode & 0o777) == 0o600

        # a copy of the engine without session.py must fail with a clear message
        import subprocess, shutil
        cell = Path(tmp) / "cell"
        cell.mkdir()
        shutil.copy(sm.__file__, cell / "skill_manager.py")
        # preview imports session.py lazily, so exercise it rather than --help
        out = subprocess.run(
            [sys.executable, str(cell / "skill_manager.py"), "preview"],
            capture_output=True, text=True)
        assert out.returncode != 0, "engine should fail without session.py"
        assert "session.py is missing" in (out.stderr + out.stdout), out.stderr

        # dangling link is reported
        os.symlink(home / "nowhere", home / ".dsh/skills/ghost")
        assert any("ghost" in p for p in sm.audit(home))
    print("ok: all skill_manager tests passed")


if __name__ == "__main__":
    run()
