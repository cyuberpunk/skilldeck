import json
import os
import sys
import tempfile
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


if __name__ == "__main__":
    test_custom_global_root_is_used()
    test_custom_project_root_is_used()
    test_bad_entries_are_dropped_and_reported()
    test_missing_config_is_empty()
    test_broken_json_is_ignored()
    test_scan_accepts_custom_root()
    print("ok: all custom path tests passed")