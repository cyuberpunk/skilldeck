import contextlib
import io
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


def run_json(home: Path, *argv: str):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), *argv])
    return json.loads(buf.getvalue())


ITEM_KEYS = {"name", "dir", "scope", "action", "conflict", "reason"}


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


def test_import_json_dry_run_shape():
    """The dry run reports every candidate with the six desktop keys and writes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")
        write_skill(sm.library_root(home), "hallmark", "# library\n")
        write_skill(root, "hallmark", "# different\n")

        items = run_json(home, "import", "--dry-run", "--json")
        assert isinstance(items, list) and len(items) == 2, items
        for item in items:
            assert set(item) == ITEM_KEYS, item
            assert item["dir"].endswith("/.claude/skills/" + item["name"]), item
        by_name = {item["name"]: item for item in items}
        assert by_name["ui-taste"] == {
            "name": "ui-taste", "dir": str(root / "ui-taste"), "scope": "global",
            "action": "would-import", "conflict": False, "reason": None}, by_name["ui-taste"]
        assert by_name["hallmark"]["action"] == "conflict", by_name["hallmark"]
        assert by_name["hallmark"]["conflict"] is True, by_name["hallmark"]
        assert by_name["hallmark"]["reason"], by_name["hallmark"]
        assert not (sm.library_root(home) / "ui-taste").exists()
        assert not (root / "ui-taste").is_symlink()


def test_import_json_run_shape():
    """A real run reports the import and where the original folder was kept."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        write_skill(root, "ui-taste")

        items = run_json(home, "import", "--json")
        assert [item["action"] for item in items] == ["import"], items
        item = items[0]
        assert set(item) == ITEM_KEYS, item
        assert item["name"] == "ui-taste"
        assert item["scope"] == "global"
        assert item["conflict"] is False
        assert item["reason"].startswith("original in "), item
        backup = Path(item["reason"].split("original in ", 1)[1])
        assert (backup / "SKILL.md").is_file(), item
        assert (root / "ui-taste").is_symlink()


def test_import_json_project_scope_and_idempotent():
    """Project entries report project scope, and a second run reports them as already linked."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = Path(tmp) / "repo"
        write_skill(repo / ".claude" / "skills", "ui-taste")

        first = run_json(home, "import", "--repo", str(repo), "--json")
        assert [item["action"] for item in first] == ["import"], first
        assert first[0]["scope"] == "project", first

        again = run_json(home, "import", "--repo", str(repo), "--json")
        assert [item["action"] for item in again] == ["ok"], again
        assert again[0]["reason"] == "already linked", again
        assert again[0]["conflict"] is False, again


def test_import_json_reports_skips():
    """Unusable entries are skipped with the reason carried in the shape."""
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        root = home / ".claude" / "skills"
        root.mkdir(parents=True)
        os.symlink(home / "gone", root / "dead")
        (root / "notes.txt").write_text("not a skill", encoding="utf8")

        items = run_json(home, "import", "--json")
        by_name = {item["name"]: item for item in items}
        assert by_name["dead"]["action"] == "skip", items
        assert by_name["dead"]["reason"] == "broken link", items
        assert by_name["notes.txt"]["action"] == "skip", items
        assert by_name["notes.txt"]["reason"] == "no SKILL.md", items


def test_import_only_flag_limits_the_work():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        globals_dir = home / ".agents/skills"
        write_skill(globals_dir, "keep-me")
        write_skill(globals_dir, "leave-me")

        picked = run_json(home, "import", "--only", "keep-me", "--dry-run", "--json")
        assert {row["name"] for row in picked} == {"keep-me"}, picked

        run_json(home, "import", "--only", "keep-me", "--json")
        lib = home / sm.LIBRARY
        assert (lib / "keep-me").is_dir(), sorted(p.name for p in lib.iterdir())
        assert not (lib / "leave-me").exists(), "the unpicked folder must stay put"
        assert not (globals_dir / "leave-me").is_symlink(), "the unpicked folder stays a real dir"


if __name__ == "__main__":
    test_import_adopts_and_links()
    test_import_is_idempotent()
    test_import_links_when_library_already_has_it()
    test_import_leaves_conflict_untouched()
    test_import_skips_broken_links_and_plain_files()
    test_import_dry_run_changes_nothing()
    test_import_project_roots()
    test_import_json_dry_run_shape()
    test_import_json_run_shape()
    test_import_json_project_scope_and_idempotent()
    test_import_json_reports_skips()
    test_import_only_flag_limits_the_work()
    print("ok: all import tests passed")
