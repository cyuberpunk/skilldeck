import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def write_skill(home: Path, name: str) -> None:
    d = sm.library_root(home) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text("# skill\n", encoding="utf8")


def row(home: Path, name: str) -> dict:
    return next(r for r in sm.scan(home) if r["name"] == name)


def test_favorite_round_trip():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "ui-taste")

        sm.set_favorite(home, "ui-taste", True)
        assert row(home, "ui-taste")["favorite"] is True
        assert sm.load_state(home)["favorites"] == ["ui-taste"]

        sm.set_favorite(home, "ui-taste", False)
        assert row(home, "ui-taste")["favorite"] is False


def test_favorite_filter():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "a")
        write_skill(home, "b")
        sm.set_favorite(home, "a", True)

        rows = sm.scan(home)
        assert [r["name"] for r in rows if r["favorite"]] == ["a"]


def test_tags_add_and_remove():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "a")

        sm.set_tag(home, "a", "review", True)
        sm.set_tag(home, "a", "rust", True)
        assert row(home, "a")["tags"] == ["review", "rust"]

        sm.set_tag(home, "a", "review", False)
        assert row(home, "a")["tags"] == ["rust"]

        sm.set_tag(home, "a", "rust", False)
        assert row(home, "a")["tags"] == []
        assert sm.load_state(home)["tags"] == {}


def test_tag_filter():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "a")
        write_skill(home, "b")
        sm.set_tag(home, "a", "review", True)

        rows = sm.scan(home)
        assert [r["name"] for r in rows if "review" in r["tags"]] == ["a"]


def test_bad_tag_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for bad in ("Review", "has space", "-leading", ""):
            try:
                sm.set_tag(home, "a", bad, True)
            except SystemExit:
                continue
            raise AssertionError(f"tag {bad!r} should be refused")


def test_favorites_survive_other_state_writes():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "a")
        sm.set_favorite(home, "a", True)
        sm.whitelist(home, "add", "skill", "a") if hasattr(sm, "whitelist") else None
        assert row(home, "a")["favorite"] is True


if __name__ == "__main__":
    test_favorite_round_trip()
    test_favorite_filter()
    test_tags_add_and_remove()
    test_tag_filter()
    test_bad_tag_is_refused()
    test_favorites_survive_other_state_writes()
    print("ok: all favorite and tag tests passed")