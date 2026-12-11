import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def write_config(home: Path, data) -> None:
    p = home / sm.SKILLDECK_CONFIG
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data), encoding="utf8")


def write_skill(home: Path, name: str) -> None:
    d = sm.library_root(home) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text("# skill\n", encoding="utf8")


def test_custom_global_root_is_used():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "ui-taste")
        write_config(home, {"global": [".myskills/skills"]})

        assert ".myskills/skills" in sm.global_targets(home)
        sm.set_global(home, "ui-taste", True)
        target = home / ".myskills/skills/ui-taste"
        assert target.is_symlink(), "custom global root should get the link"


def test_custom_project_root_is_used():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = Path(tmp) / "repo"
        repo.mkdir()
        write_skill(home, "ui-taste")
        write_config(home, {"project": [".myskills/skills"]})

        assert ".myskills/skills" in sm.project_targets(repo, home)
        sm.attach(home, "ui-taste", repo)
        assert (repo / ".myskills/skills/ui-taste").is_symlink()


def test_bad_entries_are_dropped_and_reported():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_config(home, {"global": ["/abs/path", "../escape", "~/tilde", ".ok/skills"]})

        cfg = sm.custom_targets(home)
        assert cfg["global"] == [".ok/skills"], cfg
        problems = sm.config_problems(home)
        assert len(problems) == 3, problems


def test_missing_config_is_empty():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        assert sm.custom_targets(home) == {"global": [], "project": []}
        assert sm.config_problems(home) == []


def test_broken_json_is_ignored():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        p = home / sm.SKILLDECK_CONFIG
        p.parent.mkdir(parents=True)
        p.write_text("{not json", encoding="utf8")

        assert sm.custom_targets(home) == {"global": [], "project": []}


def test_scan_accepts_custom_root():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_config(home, {"global": [".myskills/skills"]})
        d = home / ".myskills/skills/diagnose"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("# d\n", encoding="utf8")

        rows = {r["name"]: r for r in sm.scan(home)}
        assert rows["diagnose"]["scope"] == "global", rows["diagnose"]


def expect_exit(fn, needle: str) -> None:
    try:
        fn()
    except SystemExit as exc:
        assert needle in str(exc), f"expected {needle!r} in {exc!r}"
    else:
        raise AssertionError(f"expected SystemExit containing {needle!r}")


def config_json(home: Path, *argv: str) -> dict:
    buf = io.StringIO()
    with redirect_stdout(buf):
        sm.main(["--home", str(home), "config", *argv, "--json"])
    return json.loads(buf.getvalue())


def test_add_writes_entry_and_file_appears():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)

        res = sm.config_edit(home, "add", "global", ".myskills/skills")
        assert res["change"] == "added", res
        assert res["scope"] == "global" and res["entry"] == ".myskills/skills"
        p = home / sm.SKILLDECK_CONFIG
        assert json.loads(p.read_text())["global"] == [".myskills/skills"]
        assert sm.custom_targets(home)["global"] == [".myskills/skills"]
        assert ".myskills/skills" in sm.global_targets(home)


def test_remove_drops_one_entry():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_config(home, {"global": [".a/skills", ".b/skills"]})

        res = sm.config_edit(home, "remove", "global", ".a/skills")
        assert res["change"] == "removed", res
        assert sm.custom_targets(home)["global"] == [".b/skills"]


def test_duplicate_add_is_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        sm.config_edit(home, "add", "global", ".myskills/skills")

        res = sm.config_edit(home, "add", "global", ".myskills/skills/")
        assert res["change"] == "unchanged", res
        assert sm.custom_targets(home)["global"] == [".myskills/skills"]


def test_absolute_path_is_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for bad in ("/abs/skills", "~/skills"):
            expect_exit(lambda b=bad: sm.config_edit(home, "add", "global", b), "relative path")
        assert not (home / sm.SKILLDECK_CONFIG).exists()


def test_parent_path_is_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for bad in ("../escape", "a/../../b"):
            expect_exit(lambda b=bad: sm.config_edit(home, "add", "project", b), "no ..")
        assert not (home / sm.SKILLDECK_CONFIG).exists()


def test_add_creates_file_with_0600():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        p = home / sm.SKILLDECK_CONFIG
        assert not p.parent.exists()

        sm.config_edit(home, "add", "project", ".myskills/skills")
        assert p.is_file()
        assert (p.stat().st_mode & 0o777) == 0o600


def test_remove_missing_entry_is_an_error():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_config(home, {"global": [".a/skills"]})
        p = home / sm.SKILLDECK_CONFIG
        before = p.read_text()

        expect_exit(lambda: sm.config_edit(home, "remove", "global", ".nope/skills"),
                    "not a global path")
        expect_exit(lambda: sm.config_edit(home, "remove", "project", ".a/skills"),
                    "not a project path")
        assert p.read_text() == before


def test_broken_config_is_not_overwritten():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        p = home / sm.SKILLDECK_CONFIG
        p.parent.mkdir(parents=True)
        p.write_text("{not json", encoding="utf8")

        expect_exit(lambda: sm.config_edit(home, "add", "global", ".x/skills"), "not valid JSON")
        assert p.read_text() == "{not json"


def test_json_keeps_read_shape_and_adds_write_result():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)

        read = config_json(home)
        assert set(read) == {"path", "global", "project", "problems"}, read

        added = config_json(home, "add", "global", ".myskills/skills")
        assert set(added) == {"path", "global", "project", "problems", "write"}, added
        assert added["path"] == str(home / sm.SKILLDECK_CONFIG)
        assert added["global"] == [".myskills/skills"]
        assert added["project"] == []
        assert added["problems"] == []
        assert added["write"] == {"scope": "global", "entry": ".myskills/skills",
                                  "change": "added",
                                  "path": str(home / sm.SKILLDECK_CONFIG)}


if __name__ == "__main__":
    test_custom_global_root_is_used()
    test_custom_project_root_is_used()
    test_bad_entries_are_dropped_and_reported()
    test_missing_config_is_empty()
    test_broken_json_is_ignored()
    test_scan_accepts_custom_root()
    test_add_writes_entry_and_file_appears()
    test_remove_drops_one_entry()
    test_duplicate_add_is_unchanged()
    test_absolute_path_is_rejected()
    test_parent_path_is_rejected()
    test_add_creates_file_with_0600()
    test_remove_missing_entry_is_an_error()
    test_broken_config_is_not_overwritten()
    test_json_keeps_read_shape_and_adds_write_result()
    print("ok: all custom path tests passed")