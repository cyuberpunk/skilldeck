import json
import os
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


def run_import(home: Path, repo=None, dry=False):
    return sm.import_existing(home, repo, dry_run=dry)


def test_import_adopts_and_links():
    """A skill sitting in an agent folder moves into the library and is linked back."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")

        done = run_import(home)
        assert any(d.startswith("imported ui-taste") for d in done), done

        lib = sm.library_root(home) / "ui-taste"
        assert (lib / "SKILL.md").is_file(), "library copy missing"
        entry = root / "ui-taste"
        assert entry.is_symlink(), "agent folder should be a link"
        assert os.path.realpath(entry) == os.path.realpath(lib)

        backups = list((home / ".dsh" / "import-backup").rglob("*-ui-taste"))
        assert backups, "original should be kept as a backup"
        assert (backups[0] / "SKILL.md").is_file()


def test_import_is_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")

        run_import(home)
        again = run_import(home)
        assert all(d.startswith("ok ") for d in again), again


def test_import_links_when_library_already_has_it():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(sm.library_root(home), "ui-taste")
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")

        done = run_import(home)
        assert any("already in library" in d for d in done), done
        assert (root / "ui-taste").is_symlink()


def test_import_leaves_conflict_untouched():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(sm.library_root(home), "ui-taste", "# library version\n")
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste", "# different content\n")

        done = run_import(home)
        assert any(d.startswith("conflict ") for d in done), done
        assert not (root / "ui-taste").is_symlink(), "conflict must not be replaced"
        lib_body = (sm.library_root(home) / "ui-taste" / "SKILL.md").read_text()
        assert lib_body == "# library version\n"


def test_import_skips_broken_links_and_plain_files():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        root.mkdir(parents=True)
        os.symlink(home / "gone", root / "dead")
        (root / "notes.txt").write_text("not a skill", encoding="utf8")

        done = run_import(home)
        assert any("broken link" in d for d in done), done
        assert any("no SKILL.md" in d for d in done), done


def test_import_dry_run_changes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")

        done = run_import(home, dry=True)
        assert any(d.startswith("would import") for d in done), done
        assert not (sm.library_root(home) / "ui-taste").exists()
        assert not (root / "ui-taste").is_symlink()


def test_import_project_roots():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = Path(tmp) / "repo"
        write_skill(repo / ".claude" / "skills", "ui-taste")

        done = run_import(home, repo)
        assert any(d.startswith("imported ui-taste") for d in done), done
        assert (repo / ".claude" / "skills" / "ui-taste").is_symlink()


if __name__ == "__main__":
    test_import_adopts_and_links()
    test_import_is_idempotent()
    test_import_links_when_library_already_has_it()
    test_import_leaves_conflict_untouched()
    test_import_skips_broken_links_and_plain_files()
    test_import_dry_run_changes_nothing()
    test_import_project_roots()
    print("ok: all import tests passed")
