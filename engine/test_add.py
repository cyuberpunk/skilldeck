import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def write_skill(root: Path, name: str, body: str = "# skill\n") -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(body, encoding="utf8")
    return d


def test_add_from_local_folder():
    """A folder holding two skill folders lands both in the library."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        src = Path(tmp) / "repo"
        write_skill(src / "skills", "ui-taste")
        write_skill(src / "skills", "hallmark")

        done = sm.add_source(home, str(src))
        assert sum(d.startswith("added ") for d in done) == 2, done
        lib = sm.library_root(home)
        assert (lib / "ui-taste" / "SKILL.md").is_file()
        assert (lib / "hallmark" / "SKILL.md").is_file()


def test_add_single_skill_folder():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        src = write_skill(Path(tmp) / "source", "diagnose")

        done = sm.add_source(home, str(src))
        assert done == [f"added diagnose -> {sm.library_root(home) / 'diagnose'}"], done


def test_add_skips_existing_name():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        write_skill(sm.library_root(home), "diagnose", "# library\n")
        src = write_skill(Path(tmp) / "source", "diagnose", "# other\n")

        done = sm.add_source(home, str(src))
        assert any("already in library" in d for d in done), done
        body = (sm.library_root(home) / "diagnose" / "SKILL.md").read_text()
        assert body == "# library\n", "library copy must not be overwritten"


def test_add_dry_run_changes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        src = write_skill(Path(tmp) / "source", "diagnose")

        done = sm.add_source(home, str(src), dry_run=True)
        assert any(d.startswith("would add diagnose") for d in done), done
        assert not (sm.library_root(home) / "diagnose").exists()


def test_add_reports_empty_source():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        src = Path(tmp) / "empty"
        src.mkdir()

        done = sm.add_source(home, str(src))
        assert done and "no SKILL.md" in done[0], done


def test_add_from_git_repository():
    """A local git repo is cloned, so the URL path is covered offline."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        write_skill(repo / "skills", "async-rust")
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", "seed"], check=True, env=env)

        done = sm.add_source(home, str(repo))
        assert any(d.startswith("added async-rust") for d in done), done
        assert (sm.library_root(home) / "async-rust" / "SKILL.md").is_file()


if __name__ == "__main__":
    test_add_from_local_folder()
    test_add_single_skill_folder()
    test_add_skips_existing_name()
    test_add_dry_run_changes_nothing()
    test_add_reports_empty_source()
    test_add_from_git_repository()
    print("ok: all add tests passed")