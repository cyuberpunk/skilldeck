import contextlib
import io
import json
import os
import shutil
import subprocess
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


def project_link(home: Path, repo: Path, root: str, name: str) -> Path:
    """A link to the library copy at repo/root/name."""
    d = repo / root
    d.mkdir(parents=True, exist_ok=True)
    dst = d / name
    if dst.is_symlink():
        dst.unlink()
    os.symlink(home / sm.LIBRARY / name, dst)
    return dst


def link(home: Path, root: str, name: str) -> Path:
    return project_link(home, home, root, name)


def dead_link(root: Path, name: str, target: Path) -> Path:
    """A symlink under root whose target does not exist."""
    root.mkdir(parents=True, exist_ok=True)
    dst = root / name
    os.symlink(target, dst)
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

        # Delete refuses an archived skill: uninstall is archive then purge, so
        # the two commands never remove the same copy.
        mk(home / sm.LIBRARY / "zeta")
        sm.archive_skill(home, "zeta")
        archived = sm.load_state(home)["archived"]["zeta"]["path"]
        refusal(lambda: sm.delete_skill(home, "zeta", True), "use purge")
        refusal(lambda: sm.delete_skill(home, "zeta"), "use purge")
        assert Path(archived).is_dir(), "delete must not touch the archived copy"
        assert "zeta" in sm.load_state(home)["archived"]

        # The dry run points at the two step flow instead of --yes.
        mk(home / sm.LIBRARY / "eta")
        code, out = cli(home, "delete", "eta")
        assert code == 1, out
        assert "archive eta, then purge eta --yes" in out, out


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


def run_purge_gate():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "eta")
        link(home, ".dsh/skills", "eta")
        sm.archive_skill(home, "eta")
        archived = sm.load_state(home)["archived"]["eta"]["path"]
        before = snap(home)

        # Without --yes purge only reports the plan and exits 1, like delete.
        code, out = cli(home, "purge", "eta", "--json")
        assert code == 1, "purge without --yes must refuse"
        data = json.loads(out)
        assert set(data) == {"name", "path", "dryRun", "purged"}, data
        assert data["dryRun"] is True and data["purged"] is False, data
        assert data["name"] == "eta" and data["path"] == archived, data
        assert snap(home) == before, "a dry run must not change anything"

        code, out = cli(home, "purge", "eta")
        assert code == 1 and archived in out and "rerun with --yes" in out, out
        assert snap(home) == before, "a dry run must not change anything"

        # Only an archived copy can be purged, and the refusal names the state.
        mk(home / sm.LIBRARY / "theta")
        refusal(lambda: sm.purge_skill(home, "theta", True),
                "not archived; it is in the library")
        refusal(lambda: sm.purge_skill(home, "ghost", True),
                "not archived; it is not installed")
        assert (home / sm.LIBRARY / "theta").is_dir(), "a live copy is never purged"

        # The whitelist protects the archived copy too, as it does for delete.
        mk(home / sm.LIBRARY / "omega")
        sm.wl_add(home, "skills", "omega")
        sm.archive_skill(home, "omega")
        refusal(lambda: sm.purge_skill(home, "omega", True), "whitelisted")
        assert Path(sm.load_state(home)["archived"]["omega"]["path"]).is_dir()


def run_purge_after_archive():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "zeta")
        link(home, ".dsh/skills", "zeta")
        link(home, ".claude/skills", "zeta")

        # Step one keeps a copy, step two removes it and its state record.
        sm.archive_skill(home, "zeta")
        archived = sm.load_state(home)["archived"]["zeta"]["path"]
        assert Path(archived).is_dir(), "the archive step keeps the copy"
        res = sm.purge_skill(home, "zeta", True)
        assert res == {"name": "zeta", "path": archived,
                       "dryRun": False, "purged": True}, res
        assert not Path(archived).exists(), "the purged copy is gone"
        assert "zeta" not in sm.load_state(home)["archived"], "the state entry is dropped"
        assert not (home / sm.LIBRARY / "zeta").exists()
        for root in (".dsh/skills", ".claude/skills"):
            assert not (home / root / "zeta").is_symlink(), root
        refusal(lambda: sm.purge_skill(home, "zeta", True), "not archived")

        # CLI success keeps the documented JSON shape.
        mk(home / sm.LIBRARY / "eta")
        sm.archive_skill(home, "eta")
        code, out = cli(home, "purge", "eta", "--yes", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "path", "dryRun", "purged"}, data
        assert data["dryRun"] is False and data["purged"] is True, data


def run_repo_scope():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "sigma")
        link(home, ".dsh/skills", "sigma")
        project_link(home, repo, ".agents/skills", "sigma")
        project_link(home, repo, ".claude/skills", "sigma")

        res = sm.archive_skill(home, "sigma", repo=repo)
        assert sorted(res["links"]) == sorted([
            str(repo / ".agents/skills/sigma"),
            str(repo / ".claude/skills/sigma")]), res
        assert not (repo / ".agents/skills/sigma").is_symlink()
        assert not (repo / ".claude/skills/sigma").is_symlink()
        assert (home / ".dsh/skills/sigma").is_symlink(), "global links must stay"
        ent = sm.load_state(home)["archived"]["sigma"]
        assert sorted(ent["roots"]) == sorted([
            str(repo / ".agents/skills"), str(repo / ".claude/skills")]), ent

        back = sm.unarchive_skill(home, "sigma", repo=repo)
        assert sorted(back["links"]) == sorted([
            str(repo / ".agents/skills/sigma"),
            str(repo / ".claude/skills/sigma")]), back
        assert back["skipped"] == [], back
        assert (repo / ".agents/skills/sigma").is_symlink()
        assert (repo / ".claude/skills/sigma").is_symlink()
        assert (home / ".dsh/skills/sigma").is_symlink()
        assert "sigma" not in sm.load_state(home)["archived"]

        # unarchive --repo leaves the recorded roots of another repo alone.
        other = Path(tmp) / "other"
        other.mkdir()
        sm.archive_skill(home, "sigma", repo=repo)
        back = sm.unarchive_skill(home, "sigma", repo=other)
        assert back["links"] == [], back
        assert (home / ".dsh/skills/sigma").is_symlink()
        assert not (repo / ".agents/skills/sigma").is_symlink()

        # A repo with no project link still archives the library copy.
        mk(home / sm.LIBRARY / "tau")
        res = sm.archive_skill(home, "tau", repo=repo)
        assert res["links"] == [], res
        assert not (home / sm.LIBRARY / "tau").exists()

        # CLI shapes for the two repo scoped commands.
        mk(home / sm.LIBRARY / "upsilon")
        project_link(home, repo, ".agents/skills", "upsilon")
        code, out = cli(home, "archive", "upsilon", "--repo", str(repo), "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "path", "links"}, data
        code, out = cli(home, "unarchive", "upsilon", "--repo", str(repo), "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "path", "links", "skipped"}, data
        # The CLI resolves --repo, so the recorded roots carry the real path.
        assert data["links"] == [
            str(Path(os.path.realpath(repo)) / ".agents/skills/upsilon")], data


def run_attach_root():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        (repo / ".opencode/skills").mkdir(parents=True)
        mk(home / sm.LIBRARY / "alpha")
        lib = home / sm.LIBRARY / "alpha"

        # Link to root is what the inspector calls: one root, one link.
        dst = home / ".dsh/skills/alpha"
        assert sm.attach(home, "alpha", repo, root=".dsh/skills") == [f"linked {dst}"]
        assert dst.is_symlink() and os.path.realpath(dst) == os.path.realpath(lib)

        # The same call is an ok, not a relink or a second copy.
        assert sm.attach(home, "alpha", repo, root=".dsh/skills") == [f"ok {dst}"]

        # A project root links into that repo only.
        pj = repo / ".opencode/skills/alpha"
        assert sm.attach(home, "alpha", repo, root=".opencode/skills") == [f"linked {pj}"]
        assert pj.is_symlink() and os.path.realpath(pj) == os.path.realpath(lib)

        # The CLI shape the app reads.
        code, out = cli(home, "attach", "alpha", str(repo), "--root",
                        ".opencode/skills", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"name", "root", "scope", "actions"}, data
        assert data["root"] == ".opencode/skills" and data["scope"] == "project", data
        code, out = cli(home, "attach", "alpha", str(repo), "--root",
                        ".dsh/skills", "--json")
        assert code == 0, out
        assert json.loads(out)["scope"] == "global", out

        # A real folder already in the root is refused, never replaced.
        real = mk(home / ".dsh/skills/beta")
        mk(home / sm.LIBRARY / "beta")
        refusal(lambda: sm.attach(home, "beta", repo, root=".dsh/skills"),
                "refuse: real file/dir exists at")
        assert not real.is_symlink() and (real / "SKILL.md").is_file()

        refusal(lambda: sm.attach(home, "alpha", repo, root=".elsewhere"), "unknown root")
        refusal(lambda: sm.attach(home, "nope", repo, root=".dsh/skills"), "not in library")


def run_scan_bytes():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        body = "---\nname: local\ndescription: d\n---\n" + "x" * 24 + "\n"
        size = len(body.encode())

        # A project-only real folder is still a skill: bytes is its SKILL.md size.
        mk(repo / ".agents/skills/local", body=body)
        row = {r["name"]: r for r in sm.scan(home, repo)}["local"]
        assert row["scope"] == "project", row
        assert row["bytes"] == size, row
        assert row["bodyBytes"] >= size, row

        # A global link keeps reporting the same bytes.
        mk(home / sm.LIBRARY / "shared", body=body)
        link(home, ".dsh/skills", "shared")
        grow = {r["name"]: r for r in sm.scan(home)}["shared"]
        assert grow["scope"] == "global", grow
        assert grow["bytes"] == size, grow
        assert grow["bodyBytes"] >= size, grow


def run_prune_links():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home / sm.LIBRARY / "alpha")
        healthy = link(home, ".dsh/skills", "alpha")
        real = mk(home / ".dsh/skills/beta")
        ghost = dead_link(home / ".dsh/skills", "ghost", home / sm.LIBRARY / "ghost")
        second = dead_link(home / ".claude/skills", "second", home / sm.LIBRARY / "second")
        # The library and the pool are never walked, even when they hold a link.
        dead_library = dead_link(home / sm.LIBRARY, "deadlib", home / "gone")
        dead_pool = dead_link(home / sm.POOL, "deadpool", home / "gone")

        before = snap(home)
        res = sm.prune_links(home, dry_run=True)
        assert snap(home) == before, "a dry run must not change anything"
        assert res["dryRun"] is True and res["root"] is None, res
        assert res["count"] == 2 and len(res["removed"]) == 2, res
        assert {e["name"] for e in res["removed"]} == {"ghost", "second"}, res

        code, out = cli(home, "prune-links", "--dry-run", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert set(data) == {"root", "removed", "dryRun", "count"}, data
        assert data["count"] == len(data["removed"]) == 2, data
        assert data["dryRun"] is True, data
        assert snap(home) == before, "the CLI dry run must not change anything"

        # A real run removes the dangling links and leaves everything else.
        res = sm.prune_links(home)
        assert res["dryRun"] is False and res["count"] == 2, res
        assert not ghost.is_symlink() and not second.is_symlink()
        assert healthy.is_symlink() and (healthy / "SKILL.md").is_file(), \
            "a link that resolves is kept"
        assert real.is_dir() and not real.is_symlink(), "a real folder is kept"
        assert dead_library.is_symlink(), "the library is never touched"
        assert dead_pool.is_symlink(), "the pool is never touched"
        for entry in res["removed"]:
            assert set(entry) == {"root", "name", "target"}, entry
        by_name = {entry["name"]: entry for entry in res["removed"]}
        assert by_name["ghost"]["root"] == ".dsh/skills", by_name
        assert by_name["ghost"]["target"] == str(home / sm.LIBRARY / "ghost"), by_name

        # --root limits the walk, and the other root keeps its dangling link.
        third = dead_link(home / ".dsh/skills", "third", home / "gone")
        fourth = dead_link(home / ".claude/skills", "fourth", home / "gone")
        res = sm.prune_links(home, root=".dsh/skills")
        assert res["root"] == ".dsh/skills", res
        assert [e["name"] for e in res["removed"]] == ["third"], res
        assert not third.is_symlink() and fourth.is_symlink(), res
        code, out = cli(home, "prune-links", "--root", ".claude/skills", "--json")
        assert code == 0, out
        data = json.loads(out)
        assert data["root"] == ".claude/skills", data
        assert [e["root"] for e in data["removed"]] == [".claude/skills"], data
        assert not fourth.is_symlink()

        # A known repo adds its project roots to the walk.
        project_dead = dead_link(repo / ".agents/skills", "project-ghost",
                                 home / "gone")
        res = sm.prune_links(home, repo=repo, root=".agents/skills")
        assert [e["name"] for e in res["removed"]] == ["project-ghost"], res
        assert not project_dead.is_symlink()

        # An unknown --root is refused with exit 1 and names the root.
        before = snap(home)
        refusal(lambda: sm.prune_links(home, root=".elsewhere"),
                "unknown root: .elsewhere")
        code, out = cli(home, "prune-links", "--root", ".elsewhere", "--json")
        assert code == 1, "an unknown --root must be refused"
        proc = subprocess.run(
            [sys.executable, str(Path(sm.__file__)), "--home", str(home),
             "prune-links", "--root", ".elsewhere"],
            capture_output=True, text=True)
        assert proc.returncode == 1, proc
        assert "unknown root: .elsewhere" in proc.stderr, proc.stderr
        assert snap(home) == before, "a refusal must not change anything"


def run():
    run_adopt()
    run_archive()
    run_delete()
    run_purge_gate()
    run_purge_after_archive()
    run_repo_scope()
    run_attach_root()
    run_scan_bytes()
    run_prune_links()
    run_copy()
    run_cleanup()
    print("ok: all manage command tests passed")


if __name__ == "__main__":
    run()
