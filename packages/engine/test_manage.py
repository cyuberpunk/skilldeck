import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm

BODY = "---\nname: {name}\ndescription: d\n---\nbody\n"
OTHER = "---\nname: {name}\ndescription: other\n---\nbody\n"


def mk(path: Path, body: str | None = None, extra: dict | None = None) -> Path:
    """A skill folder: SKILL.md with frontmatter, plus optional extra files."""
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text(body or BODY)
    for rel, text in (extra or {}).items():
        f = path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return path


def link(home: Path, root: str, name: str) -> Path:
    d = home / root
    d.mkdir(parents=True, exist_ok=True)
    dst = d / name
    if dst.is_symlink():
        dst.unlink()
    os.symlink(home / sm.LIBRARY / name, dst)
    return dst


def snap(home: Path) -> list[str]:
    """Every path under home, with a marker for symlinks: a dry run must not move it."""
    out = []
    for p in home.rglob("*"):
        out.append(str(p.relative_to(home)) + ("@" if p.is_symlink() else ""))
    return sorted(out)


def refusal(fn, needle: str) -> None:
    try:
        fn()
    except SystemExit as exc:
        assert needle in str(exc), (needle, str(exc))
    else:
        raise AssertionError("expected a refusal containing " + needle)


def cli(home: Path, *args) -> tuple[int, str]:
    """Run the CLI against a temp home and return (exit code, stdout)."""
    buf = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(buf):
        try:
            code = sm.main(["--home", str(home), *args])
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
    return code, buf.getvalue()


def run_adopt():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        real = mk(home / ".claude/skills/alpha")
        body = (real / "SKILL.md").read_text()

        res = sm.adopt(home, "alpha", repo, ".claude/skills")
        assert res == {"name": "alpha", "root": ".claude/skills",
                       "moved": True, "linked": True}, res
        entry = home / ".claude/skills/alpha"
        lib = home / sm.LIBRARY / "alpha"
        assert entry.is_symlink(), "root entry should be a symlink"
        assert lib.is_dir() and not lib.is_symlink(), "library copy should be real"
        assert (lib / "SKILL.md").read_text() == body
        assert os.path.realpath(entry) == os.path.realpath(lib)

        # An existing library copy wins the name; the same folder becomes a link.
        libs = home / sm.LIBRARY
        mk(libs / "beta")
        mk(home / ".agents/skills/beta")
        res = sm.adopt(home, "beta", repo, ".agents/skills")
        assert res["moved"] is False and res["linked"] is True, res
        assert (home / ".agents/skills/beta").is_symlink()

        # The CLI keeps the documented shape.
        mk(home / ".dsh/skills/gamma")
        code, out = cli(home, "adopt", "gamma", str(repo), "--root", ".dsh/skills", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "root", "moved", "linked"}, data

        # Refusals.
        refusal(lambda: sm.adopt(home, "gamma", repo, ".dsh/skills"), "already a symlink")
        refusal(lambda: sm.adopt(home, "nope", repo, ".dsh/skills"), "no skill folder")
        refusal(lambda: sm.adopt(home, "gamma", repo, ".elsewhere"), "unknown root")
        refusal(lambda: sm.adopt(home, "../evil", repo, ".dsh/skills"), "invalid skill")

        plain = home / ".agents/skills/plain"
        plain.mkdir(parents=True)
        (plain / "note.txt").write_text("x")
        refusal(lambda: sm.adopt(home, "plain", repo, ".agents/skills"), "no SKILL.md")
        (plain / "SKILL.md").write_text("no frontmatter here\n")
        refusal(lambda: sm.adopt(home, "plain", repo, ".agents/skills"), "no frontmatter")

        mk(libs / "diff", body=OTHER)
        kept = (libs / "diff" / "SKILL.md").read_text()
        mk(home / ".agents/skills/diff")
        refusal(lambda: sm.adopt(home, "diff", repo, ".agents/skills"), "different folder")
        assert (libs / "diff" / "SKILL.md").read_text() == kept, "library copy was overwritten"
        assert (home / ".agents/skills/diff").is_dir()
        assert not (home / ".agents/skills/diff").is_symlink()


def run_archive():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "zeta")
        link(home, ".dsh/skills", "zeta")
        link(home, ".claude/skills", "zeta")

        res = sm.archive_skill(home, "zeta")
        src = Path(res["path"])
        assert src.parent == sm.archive_library(home), res
        assert src.name.startswith("zeta-"), res
        assert len(res["links"]) == 2, res
        assert not (home / sm.LIBRARY / "zeta").exists(), "library copy should be gone"
        for root in (".dsh/skills", ".claude/skills"):
            assert not (home / root / "zeta").is_symlink(), root
        st = sm.load_state(home)
        ent = st["archived"]["zeta"]
        assert ent["path"] == res["path"], ent
        assert sorted(ent["roots"]) == sorted([
            str(home / ".claude/skills"), str(home / ".dsh/skills")]), ent
        assert ent["when"], "archive should record when"

        # The archive container is not a skill of its own in scan.
        names = {r["name"] for r in sm.scan(home, repo)}
        assert "archive" not in names, names

        back = sm.unarchive_skill(home, "zeta")
        assert back["path"] == str(home / sm.LIBRARY / "zeta"), back
        assert (home / sm.LIBRARY / "zeta").is_dir()
        assert not (home / sm.LIBRARY / "zeta").is_symlink()
        assert len(back["links"]) == 2 and back["skipped"] == [], back
        assert (home / ".dsh/skills/zeta").is_symlink()
        assert (home / ".claude/skills/zeta").is_symlink()
        assert "zeta" not in sm.load_state(home)["archived"]
        refusal(lambda: sm.unarchive_skill(home, "zeta"), "not archived")

        # A skill that loads nowhere archives with no links, and a fresh library
        # copy under a name state already archived is refused.
        mk(home / sm.LIBRARY / "eta")
        assert sm.archive_skill(home, "eta")["links"] == []
        mk(home / sm.LIBRARY / "eta")
        refusal(lambda: sm.archive_skill(home, "eta"), "already archived")

        # Another skill's name pointing at the same library folder guards --force.
        mk(home / sm.LIBRARY / "theta")
        os.symlink(home / sm.LIBRARY / "theta", home / ".dsh/skills/other")
        refusal(lambda: sm.archive_skill(home, "theta"), "another skill")
        forced = sm.archive_skill(home, "theta", force=True)
        assert any(p.endswith("other") for p in forced["links"]), forced
        assert not (home / ".dsh/skills/other").is_symlink()

        # --root narrows what is unlinked and what unarchive relinks.
        mk(home / sm.LIBRARY / "iota")
        link(home, ".dsh/skills", "iota")
        link(home, ".claude/skills", "iota")
        refusal(lambda: sm.archive_skill(home, "iota", root=".agents/skills"),
                "no link to iota")
        one = sm.archive_skill(home, "iota", root=".dsh/skills")
        assert len(one["links"]) == 1, one
        assert (home / ".claude/skills/iota").is_symlink(), "a root outside --root must stay"
        back = sm.unarchive_skill(home, "iota", root=".dsh/skills")
        assert len(back["links"]) == 1, back

        # Refusals for unarchive.
        refusal(lambda: sm.archive_skill(home, "missing"), "not in library")
        mk(home / sm.LIBRARY / "kappa")
        sm.archive_skill(home, "kappa")
        mk(home / sm.LIBRARY / "kappa")
        refusal(lambda: sm.unarchive_skill(home, "kappa"), "library already has")
        shutil.rmtree(home / sm.LIBRARY / "kappa")
        shutil.rmtree(sm.load_state(home)["archived"]["kappa"]["path"])
        refusal(lambda: sm.unarchive_skill(home, "kappa"), "archived folder is gone")

        # A real folder where a recorded root used to be is left alone, not clobbered.
        mk(home / sm.LIBRARY / "mu")
        link(home, ".dsh/skills", "mu")
        sm.archive_skill(home, "mu")
        mk(home / ".dsh/skills/mu")
        res = sm.unarchive_skill(home, "mu")
        assert res["skipped"] == [str(home / ".dsh/skills/mu")], res
        assert not (home / ".dsh/skills/mu").is_symlink(), "real folder must stay"

        # CLI shapes.
        mk(home / sm.LIBRARY / "omega")
        link(home, ".dsh/skills", "omega")
        code, out = cli(home, "archive", "omega", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "path", "links"}, data
        code, out = cli(home, "unarchive", "omega", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "path", "links", "skipped"}, data


def run_delete():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "delta")
        link(home, ".dsh/skills", "delta")
        sm.set_favorite(home, "delta", True)
        before = snap(home)

        code, out = cli(home, "delete", "delta", "--json")
        assert code == 1, "delete without --yes must refuse"
        data = json.loads(out)
        assert data["dryRun"] is True, data
        assert set(data) == {"name", "removed", "dryRun"}, data
        assert str(home / sm.LIBRARY / "delta") in data["removed"], data
        assert str(home / ".dsh/skills/delta") in data["removed"], data
        assert snap(home) == before, "a dry run must not change anything"

        code, out = cli(home, "delete", "delta")
        assert code == 1 and str(home / sm.LIBRARY / "delta") in out, out

        # A whitelisted skill is protected.
        sm.wl_add(home, "skills", "delta")
        refusal(lambda: sm.delete_skill(home, "delta", True), "whitelisted")
        sm.wl_remove(home, "skills", "delta")

        # Whitelisting linked it into every user root; whitelist removal keeps those.
        res = sm.delete_skill(home, "delta", True)
        assert res["dryRun"] is False and len(res["removed"]) == 3, res
        assert not (home / sm.LIBRARY / "delta").exists()
        assert not (home / ".dsh/skills/delta").is_symlink()
        assert not (home / ".agents/skills/delta").is_symlink()
        assert "delta" not in sm.load_state(home)["favorites"]
        refusal(lambda: sm.delete_skill(home, "delta", True), "not in the library")

        # An archived copy is removed too, and dropped from state.
        mk(home / sm.LIBRARY / "zeta")
        sm.archive_skill(home, "zeta")
        archived = sm.load_state(home)["archived"]["zeta"]["path"]
        res = sm.delete_skill(home, "zeta", True)
        assert archived in res["removed"], res
        assert not Path(archived).exists()
        assert "zeta" not in sm.load_state(home).get("archived", {})


def run_copy():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "eps")
        (home / ".claude").mkdir(parents=True)

        res = sm.copy_skill(home, "eps", repo, ".claude/skills")
        assert res["action"] == "linked", res
        assert (home / ".claude/skills/eps").is_symlink()
        assert sm.copy_skill(home, "eps", repo, ".claude/skills")["action"] == "ok"

        res = sm.copy_skill(home, "eps", repo, ".agents/skills", as_copy=True)
        assert res["action"] == "copied", res
        copied = home / ".agents/skills/eps"
        assert copied.is_dir() and not copied.is_symlink()
        assert (copied / "SKILL.md").is_file()
        refusal(lambda: sm.copy_skill(home, "eps", repo, ".agents/skills", as_copy=True),
                "already exists")
        refusal(lambda: sm.copy_skill(home, "eps", repo, ".agents/skills"), "real file/dir")
        refusal(lambda: sm.copy_skill(home, "eps", repo, ".elsewhere"), "unknown root")
        refusal(lambda: sm.copy_skill(home, "nope", repo, ".claude/skills"), "not in library")

        code, out = cli(home, "copy", "eps", str(repo), "--to", ".dsh/skills", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "root", "action"}, data
        assert data["action"] == "linked", data


def run_cleanup():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "zeta")
        link(home, ".dsh/skills", "zeta")
        link(home, ".claude/skills", "zeta")

        before = snap(home)
        res = sm.cleanup_skill(home, "zeta", repo, ".dsh/skills", dry_run=True)
        assert res["kept"] == ".dsh/skills", res
        assert res["changed"][0] == {"root": ".dsh/skills", "action": "kept"}, res
        assert {"root": ".claude/skills", "action": "would-remove"} in res["changed"], res
        assert snap(home) == before, "a dry run must not change anything"

        res = sm.cleanup_skill(home, "zeta", repo, ".dsh/skills")
        assert {"root": ".claude/skills", "action": "removed"} in res["changed"], res
        assert not (home / ".claude/skills/zeta").is_symlink()
        assert not (home / ".claude/skills/zeta").exists()
        assert (home / ".dsh/skills/zeta").is_symlink()

        # A duplicate real folder is moved to the backup root, then replaced with
        # a link to the single library copy.
        mk(home / sm.LIBRARY / "eta")
        link(home, ".dsh/skills", "eta")
        mk(home / ".claude/skills/eta")
        res = sm.cleanup_skill(home, "eta", repo, ".dsh/skills")
        assert {"root": ".claude/skills", "action": "replaced"} in res["changed"], res
        replaced = home / ".claude/skills/eta"
        assert replaced.is_symlink(), "duplicate real folder should become a link"
        assert os.path.realpath(replaced) == os.path.realpath(home / sm.LIBRARY / "eta")
        assert list((home / sm.BACKUPS).rglob("eta")), "duplicate should be backed up first"

        # Differing content is left alone unless --force.
        mk(home / sm.LIBRARY / "theta")
        link(home, ".dsh/skills", "theta")
        mk(home / ".claude/skills/theta", body=OTHER)
        res = sm.cleanup_skill(home, "theta", repo, ".dsh/skills")
        assert {"root": ".claude/skills", "action": "skip different"} in res["changed"], res
        assert (home / ".claude/skills/theta").is_dir()
        assert not (home / ".claude/skills/theta").is_symlink()
        res = sm.cleanup_skill(home, "theta", repo, ".dsh/skills", force=True)
        assert {"root": ".claude/skills", "action": "replaced"} in res["changed"], res
        assert (home / ".claude/skills/theta").is_symlink()

        # A kept real folder is adopted into the library.
        mk(home / ".claude/skills/iota")
        res = sm.cleanup_skill(home, "iota", repo, ".claude/skills")
        assert res["changed"][0] == {"root": ".claude/skills", "action": "adopted"}, res
        assert (home / sm.LIBRARY / "iota").is_dir()
        assert (home / ".claude/skills/iota").is_symlink()

        # Refusals.
        refusal(lambda: sm.cleanup_skill(home, "nope", repo, ".dsh/skills"), "no entry")
        refusal(lambda: sm.cleanup_skill(home, "zeta", repo, ".elsewhere"), "unknown root")
        os.symlink(home / "gone", home / ".dsh/skills/lambda")
        refusal(lambda: sm.cleanup_skill(home, "lambda", repo, ".dsh/skills"), "broken symlink")
        os.symlink(home / "elsewhere", home / ".dsh/skills/xi")
        refusal(lambda: sm.cleanup_skill(home, "xi", repo, ".dsh/skills"), "broken symlink")

        code, out = cli(home, "cleanup", "zeta", str(repo), "--keep", ".dsh/skills",
                        "--dry-run", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "kept", "changed"}, data
        assert set(data["changed"][0]) == {"root", "action"}, data


def run():
    run_adopt()
    run_archive()
    run_delete()
    run_copy()
    run_cleanup()
    print("ok: all manage command tests passed")


if __name__ == "__main__":
    run()
