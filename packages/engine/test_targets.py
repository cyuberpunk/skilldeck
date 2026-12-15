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


def run_root_scopes():
    """--root works for a global target in the home and a project target in the repo."""
    with tempfile.TemporaryDirectory() as tmp:
        home = (Path(tmp) / "home").resolve()
        repo = (Path(tmp) / "repo").resolve()
        repo.mkdir()
        mk(home / sm.LIBRARY / "alpha")
        library = home / sm.LIBRARY / "alpha" / "SKILL.md"
        global_roots = sm.global_targets(home)
        project_roots = sm.project_targets(repo, home)
        assert global_roots == [".dsh/skills", ".agents/skills"], global_roots
        assert project_roots == [".agents/skills", ".claude/skills"], project_roots

        # a global target links under the home and reports its scope
        res = engine(home, "attach", "alpha", str(repo), "--root", ".dsh/skills", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body == {"name": "alpha", "root": ".dsh/skills", "scope": "global",
                        "actions": [f"linked {home / '.dsh/skills/alpha'}"]}, body
        assert (home / ".dsh/skills/alpha").is_symlink()
        assert not (repo / ".dsh/skills/alpha").exists()

        # the second global write is idempotent, like the project path
        again = engine(home, "attach", "alpha", str(repo), "--root", ".dsh/skills", "--json")
        assert json.loads(again.stdout)["actions"] == [
            f"ok {home / '.dsh/skills/alpha'}"], again.stdout

        # a project target keeps today's repo behaviour and reports its scope
        res = engine(home, "attach", "alpha", str(repo), "--root", ".claude/skills", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["scope"] == "project", body
        assert body["actions"] == [f"linked {repo / '.claude/skills/alpha'}"], body
        assert (repo / ".claude/skills/alpha").is_symlink()

        # detach on the global root removes the home link only
        res = engine(home, "detach", "alpha", str(repo), "--root", ".dsh/skills", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["scope"] == "global", body
        assert body["actions"] == [f"removed {home / '.dsh/skills/alpha'}"], body
        assert not (home / ".dsh/skills/alpha").exists()
        assert (repo / ".claude/skills/alpha").is_symlink(), "detach must leave the project link"
        assert library.is_file(), "detach must not touch the library copy"

        # a root in both sets resolves to global: the home folder, not the repo
        res = engine(home, "attach", "alpha", str(repo), "--root", ".agents/skills", "--json")
        body = json.loads(res.stdout)
        assert body["scope"] == "global", body
        assert (home / ".agents/skills/alpha").is_symlink()
        assert not (repo / ".agents/skills/alpha").exists()
        res = engine(home, "detach", "alpha", str(repo), "--root", ".agents/skills", "--json")
        assert not (home / ".agents/skills/alpha").exists()

        # no flag stays as it was: every project root, root and scope null
        res = engine(home, "attach", "alpha", str(repo), "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["root"] is None and body["scope"] is None, body
        assert body["actions"] == [f"linked {repo / '.agents/skills/alpha'}",
                                   f"ok {repo / '.claude/skills/alpha'}"], body

        # an unknown root names both sets and says which is which
        res = engine(home, "attach", "alpha", str(repo), "--root", ".nope/skills", "--json")
        assert res.returncode != 0
        msg = res.stderr + res.stdout
        assert "unknown root: .nope/skills" in msg, msg
        assert "global roots: " + ", ".join(global_roots) in msg, msg
        assert "project roots: " + ", ".join(project_roots) in msg, msg
        assert not (home / ".nope").exists() and not (repo / ".nope").exists()

        # a real folder in a global root is refused, never replaced
        real = home / ".dsh/skills/alpha"
        real.mkdir(parents=True)
        (real / "SKILL.md").write_text("keep\n")
        res = engine(home, "attach", "alpha", str(repo), "--root", ".dsh/skills", "--json")
        assert res.returncode != 0
        assert "refuse: real file/dir exists" in (res.stderr + res.stdout)
        assert real.is_dir() and not real.is_symlink()
        assert (real / "SKILL.md").read_text() == "keep\n"

        # the whitelist rule of the global command also holds for detach --root
        assert engine(home, "attach", "alpha", str(repo), "--root", ".agents/skills").returncode == 0
        st = sm.load_state(home)
        st["whitelist"]["skills"] = ["alpha"]
        sm.save_state(home, st)
        res = engine(home, "detach", "alpha", str(repo), "--root", ".agents/skills", "--json")
        assert res.returncode != 0
        assert "whitelisted" in (res.stderr + res.stdout)
        assert (home / ".agents/skills/alpha").is_symlink(), "a refused detach leaves the link"


def run_explicit_scope():
    """A shared root writes only the scope the caller named."""
    with tempfile.TemporaryDirectory() as tmp:
        home = (Path(tmp) / "home").resolve()
        repo = (Path(tmp) / "repo").resolve()
        repo.mkdir()
        mk(home / sm.LIBRARY / "alpha")
        (home / ".agents/skills").mkdir(parents=True)
        (repo / ".agents/skills").mkdir(parents=True)

        # .agents/skills exists in both sets. Project scope writes the repo only.
        res = engine(home, "attach", "alpha", str(repo), "--root", ".agents/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["scope"] == "project", body
        assert body["actions"] == [f"linked {repo / '.agents/skills/alpha'}"], body
        assert (repo / ".agents/skills/alpha").is_symlink()
        assert not (home / ".agents/skills/alpha").exists()

        # Global scope writes the home only and leaves the project twin alone.
        res = engine(home, "attach", "alpha", str(repo), "--root", ".agents/skills",
                     "--scope", "global", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["scope"] == "global", body
        assert body["actions"] == [f"linked {home / '.agents/skills/alpha'}"], body
        assert (home / ".agents/skills/alpha").is_symlink()
        assert (repo / ".agents/skills/alpha").is_symlink()

        # Scan keeps both entries instead of collapsing the shared root string.
        rows = {row["name"]: row for row in sm.scan(home, repo)}
        targets = rows["alpha"]["targets"]
        shared = [t for t in targets if t["root"] == ".agents/skills"]
        assert {(t["scope"], t["kind"]) for t in shared} == {
            ("global", "link"), ("project", "link")}, targets
        assert {Path(t["path"]) for t in shared} == {
            home / ".agents/skills/alpha", repo / ".agents/skills/alpha"}, targets

        # Detach project removes the repo link and leaves the home twin.
        res = engine(home, "detach", "alpha", str(repo), "--root", ".agents/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["scope"] == "project", body
        assert not (repo / ".agents/skills/alpha").exists()
        assert (home / ".agents/skills/alpha").is_symlink()

        # Detach global removes the home link and leaves the repo link alone.
        res = engine(home, "attach", "alpha", str(repo), "--root", ".agents/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        res = engine(home, "detach", "alpha", str(repo), "--root", ".agents/skills",
                     "--scope", "global", "--json")
        assert res.returncode == 0, res.stderr
        assert not (home / ".agents/skills/alpha").exists()
        assert (repo / ".agents/skills/alpha").is_symlink()

        # A project link can point outside the library. Off removes the link
        # itself and leaves the real source folder untouched.
        source = repo / ".claude/skills/beta"
        mk(source)
        link = repo / ".agents/skills/beta"
        link.symlink_to(source)
        res = engine(home, "detach", "beta", str(repo), "--root", ".agents/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        body = json.loads(res.stdout)
        assert body["actions"] == [f"removed {link}"], body
        assert not link.exists() and not link.is_symlink(), "the link is gone"
        assert (source / "SKILL.md").is_file(), "the source folder is untouched"
        assert not (home / sm.LIBRARY / "beta").exists(), "no library copy was made"

        # A known agent project root works when named explicitly even before the repo has it.
        res = engine(home, "attach", "alpha", str(repo), "--root", ".dsh/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        assert (repo / ".dsh/skills/alpha").is_symlink()
        assert not (home / ".dsh/skills/alpha").exists()
        res = engine(home, "detach", "alpha", str(repo), "--root", ".dsh/skills",
                     "--scope", "project", "--json")
        assert res.returncode == 0, res.stderr
        assert not (repo / ".dsh/skills/alpha").exists()

        # A root outside the named scope is refused and nothing is written.
        res = engine(home, "attach", "alpha", str(repo), "--root", ".config/opencode/skills",
                     "--scope", "project", "--json")
        assert res.returncode != 0
        assert "unknown project root" in (res.stderr + res.stdout)
        assert not (repo / ".config/opencode/skills/alpha").exists()

        res = engine(home, "attach", "alpha", str(repo), "--root", ".nope/skills",
                     "--scope", "global", "--json")
        assert res.returncode != 0
        assert "unknown global root" in (res.stderr + res.stdout)
        assert not (home / ".nope").exists()


def run_import_external_skillmd():
    """Import skips a real folder whose SKILL.md is owned by another tool."""
    with tempfile.TemporaryDirectory() as tmp:
        home = (Path(tmp) / "home").resolve()
        repo = (Path(tmp) / "repo").resolve()
        repo.mkdir()
        rule = repo / "rule.md"
        rule.write_text("tool rule")
        ext = repo / ".claude/skills/ext"
        ext.mkdir(parents=True)
        (ext / "SKILL.md").symlink_to(rule)
        mk(repo / ".claude/skills/ok")

        items, lines = sm._import_run(home, repo, dry_run=True)
        rows = {item["name"]: item for item in items}
        assert rows["ext"]["action"] == "skip", rows["ext"]
        assert rows["ext"]["reason"] == "external SKILL.md", rows["ext"]
        assert rows["ok"]["action"] == "would-import", rows["ok"]
        assert (ext / "SKILL.md").is_symlink(), "the external folder is untouched"
        assert any("managed outside the library" in line for line in lines), lines


def run_import_project_only():
    """A project import walks the repository roots only."""
    with tempfile.TemporaryDirectory() as tmp:
        home = (Path(tmp) / "home").resolve()
        repo = (Path(tmp) / "repo").resolve()
        repo.mkdir()
        mk(home / ".claude/skills/global")
        mk(repo / ".claude/skills/project")

        items, _lines = sm._import_run(home, repo, dry_run=True, project_only=True)
        names = {item["name"] for item in items}
        assert names == {"project"}, names
        assert (home / ".claude/skills/global").is_dir(), "global stays untouched"


def run_relink():
    """Project links move to the library only when the content matches."""
    with tempfile.TemporaryDirectory() as tmp:
        home = (Path(tmp) / "home").resolve()
        repo = (Path(tmp) / "repo").resolve()
        repo.mkdir()
        source = repo / ".claude/skills/alpha"
        mk(source)
        link = repo / ".agents/skills/alpha"
        link.parent.mkdir(parents=True)
        link.symlink_to(source)

        # No library copy: leave the link for import.
        res = sm.relink(home, repo, dry_run=True)
        assert res["count"] == 0, res
        assert res["skipped"][0]["reason"] == "no library copy", res
        assert os.path.realpath(link) == os.path.realpath(source)

        # The library has the same bytes: repoint, but not in a dry run.
        mk(home / sm.LIBRARY / "alpha")
        res = sm.relink(home, repo, dry_run=True)
        assert res["count"] == 1, res
        assert os.path.realpath(link) == os.path.realpath(source), "dry run writes nothing"
        res = sm.relink(home, repo)
        assert res["count"] == 1, res
        assert os.path.realpath(link) == os.path.realpath(home / sm.LIBRARY / "alpha")

        # A second run reports the link as already in the library.
        res = sm.relink(home, repo)
        assert res["count"] == 0, res
        assert res["skipped"][0]["reason"] == "already in library", res

        # Differing content is a conflict, not an overwrite.
        beta_src = repo / ".claude/skills/beta"
        mk(beta_src)
        (beta_src / "SKILL.md").write_text("project version\n")
        beta_link = repo / ".agents/skills/beta"
        beta_link.symlink_to(beta_src)
        mk(home / sm.LIBRARY / "beta")
        res = sm.relink(home, repo)
        assert res["count"] == 0, res
        assert any(item["name"] == "beta" and item["reason"] == "content differs"
                   for item in res["skipped"]), res
        assert os.path.realpath(beta_link) == os.path.realpath(beta_src), "conflict left alone"


if __name__ == "__main__":
    run_targets()
    run_roots()
    run_root_scopes()
    run_explicit_scope()
    run_import_external_skillmd()
    run_import_project_only()
    run_relink()
    print("ok: all target tests passed")
