import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import skill_manager as sm


def write_skill(home: Path, name: str) -> None:
    d = sm.library_root(home) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text("# skill\n", encoding="utf8")


def link_skill(home: Path, repo: Path, name: str, root: str = ".agents/skills") -> None:
    d = repo / root
    d.mkdir(parents=True, exist_ok=True)
    os.symlink(sm.library_root(home) / name, d / name)


def write_state(home: Path, state: dict) -> None:
    p = home / sm.STATE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state), encoding="utf8")


def state_for(repo: str, profile: str = "coding") -> dict:
    return {"profiles": {"active": profile, "perRepo": {repo: profile}},
            "usage": {"perRepo": {repo: {"alpha": 3, "beta": 1}}}}


def run_args(home: Path, *argv: str):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), *argv])
    text = buf.getvalue()
    return json.loads(text) if text.strip() else None


def run_cli(home: Path) -> list:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), "repos", "--json"])
    return json.loads(buf.getvalue())


def test_repos_add_and_list_round_trip():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        home.mkdir()
        repo = Path(tmp) / "added-repo"
        repo.mkdir()

        res = run_args(home, "repos", "add", str(repo), "--json")
        assert res["path"] == str(repo.resolve()), res
        assert res["added"] is True, res

        rows = run_cli(home)
        assert [r["name"] for r in rows] == ["added-repo"], rows

        again = run_args(home, "repos", "add", str(repo), "--json")
        assert again["added"] is True, again
        assert len(run_cli(home)) == 1, "adding twice must not duplicate"


def test_empty_state_lists_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        assert sm.repos_list(home) == []
        assert run_cli(home) == []


def test_one_repo_reports_path_name_skills_last_used_and_active():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "work" / "shop"
        repo.mkdir(parents=True)
        for name in ("alpha", "beta"):
            write_skill(home, name)
            link_skill(home, repo, name)
        write_state(home, state_for(str(repo)))

        rows = run_cli(home)
        assert len(rows) == 1, rows
        row = rows[0]
        assert row["path"] == str(repo), row
        assert row["name"] == "shop", row
        assert row["skills"] == 2, row
        assert row["lastUsed"] == {"alpha": 3, "beta": 1}, row
        assert row["active"] is True, row


def test_repo_without_profile_is_not_active_and_missing_usage_is_null():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "shop"
        repo.mkdir()
        write_state(home, {"profiles": {"active": "coding",
                                        "perRepo": {str(repo): "other"}},
                           "usage": {"perRepo": {}}})

        row = sm.repos_list(home)[0]
        assert row["active"] is False, row
        assert row["lastUsed"] is None, row
        assert row["skills"] == 0, row


def test_usage_only_repo_is_listed():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "shop"
        repo.mkdir()
        write_state(home, {"profiles": {"active": None, "perRepo": {}},
                           "usage": {"perRepo": {str(repo): {"alpha": 2}}}})

        row = sm.repos_list(home)[0]
        assert row["path"] == str(repo), row
        assert row["lastUsed"] == {"alpha": 2}, row
        assert row["active"] is False, row


def test_missing_directory_is_still_listed():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        gone = str(Path(tmp) / "deleted" / "shop")
        write_state(home, state_for(gone))

        row = sm.repos_list(home)[0]
        assert row["path"] == gone, row
        assert row["name"] == "shop", row
        assert row["skills"] == 0, row
        assert not Path(gone).exists()


def test_real_folder_counts_like_scan_repo():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "shop"
        real = repo / ".agents/skills/hand-written"
        real.mkdir(parents=True)
        (real / "SKILL.md").write_text("# skill\n", encoding="utf8")
        write_state(home, {"profiles": {"active": None, "perRepo": {}},
                           "usage": {"perRepo": {str(repo): {}}}})

        row = sm.repos_list(home)[0]
        assert row["skills"] == 1, row
        assert row["skills"] == sum(1 for r in sm.scan(home, repo) if r["project"])


def test_duplicate_repo_names_are_both_listed():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        first = home / "a" / "shop"
        second = home / "b" / "shop"
        first.mkdir(parents=True)
        second.mkdir(parents=True)
        write_skill(home, "alpha")
        link_skill(home, first, "alpha")
        write_state(home, {"profiles": {"active": "coding", "perRepo": {}},
                           "usage": {"perRepo": {str(first): {"alpha": 1},
                                                 str(second): {}}}})

        rows = sm.repos_list(home)
        assert [r["path"] for r in rows] == [str(first), str(second)], rows
        assert [r["name"] for r in rows] == ["shop", "shop"], rows
        assert [r["skills"] for r in rows] == [1, 0], rows


def test_repos_writes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        repo = home / "shop"
        repo.mkdir()
        write_skill(home, "alpha")
        link_skill(home, repo, "alpha")
        write_state(home, state_for(str(repo)))
        state_path = home / sm.STATE
        before_state = state_path.read_bytes()
        before = sorted(str(p) for p in home.rglob("*"))

        sm.repos_list(home)
        run_cli(home)

        assert state_path.read_bytes() == before_state, "repos must not rewrite state"
        assert sorted(str(p) for p in home.rglob("*")) == before, "repos must not create files"


if __name__ == "__main__":
    test_repos_add_and_list_round_trip()
    test_empty_state_lists_nothing()
    test_one_repo_reports_path_name_skills_last_used_and_active()
    test_repo_without_profile_is_not_active_and_missing_usage_is_null()
    test_usage_only_repo_is_listed()
    test_missing_directory_is_still_listed()
    test_real_folder_counts_like_scan_repo()
    test_duplicate_repo_names_are_both_listed()
    test_repos_writes_nothing()
    print("ok: all repos tests passed")
