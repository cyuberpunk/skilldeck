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


def run_cli(home: Path, *argv: str) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), *argv])
    return json.loads(buf.getvalue())


def profile_json(home: Path, name: str) -> dict:
    return json.loads((home / sm.PROFILES / f"{name}.json").read_text())


def test_save_creates_0600_profile_with_both_scopes():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for name in ("alpha", "beta", "gamma"):
            write_skill(home, name)

        res = run_cli(home, "profile", "save", "coding", "--json",
                      "--description", "day to day",
                      "--global", "alpha", "--global", "gamma",
                      "--project", "beta", "--mcp", "context7")

        path = home / sm.PROFILES / "coding.json"
        assert res == {"profile": "coding", "path": str(path), "created": True}, res
        assert (path.stat().st_mode & 0o777) == 0o600, oct(path.stat().st_mode)
        prof = profile_json(home, "coding")
        assert prof["name"] == "coding", prof
        assert prof["description"] == "day to day", prof
        assert prof["global"] == ["alpha", "gamma"], prof
        assert prof["project"] == ["beta"], prof
        assert prof["mcp"] == ["context7"], prof
        assert sm.list_profiles(home) == ["coding"], sm.list_profiles(home)


def test_save_overwrites_an_existing_profile():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for name in ("alpha", "beta"):
            write_skill(home, name)

        first = run_cli(home, "profile", "save", "coding", "--json",
                        "--description", "one", "--global", "alpha")
        second = run_cli(home, "profile", "save", "coding", "--json",
                         "--description", "two", "--project", "beta")

        assert first["created"] is True, first
        assert second["created"] is False, second
        prof = profile_json(home, "coding")
        assert prof["description"] == "two", prof
        assert prof["global"] == [], prof
        assert prof["project"] == ["beta"], prof


def test_save_rejects_invalid_profile_name():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for bad in ("../escape", "a/b", ".hidden", ""):
            try:
                run_cli(home, "profile", "save", bad, "--json")
                raise AssertionError(f"should reject profile name {bad!r}")
            except SystemExit as e:
                assert "invalid profile" in str(e), (bad, e)
        assert not (home / sm.PROFILES).exists(), "no file for a rejected name"


def test_save_rejects_skill_missing_from_library():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "alpha")
        try:
            run_cli(home, "profile", "save", "coding", "--json",
                    "--global", "alpha", "--project", "nope")
            raise AssertionError("should reject unknown skill")
        except SystemExit as e:
            assert "missing from the library" in str(e), e
        assert not (home / sm.PROFILES / "coding.json").exists()


def test_save_rejects_duplicate_skill_names():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "alpha")
        try:
            run_cli(home, "profile", "save", "coding", "--json",
                    "--global", "alpha", "--global", "alpha")
            raise AssertionError("should reject duplicate skill names")
        except SystemExit as e:
            assert "repeats" in str(e), e


def test_duplicate_copies_under_a_new_name():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for name in ("alpha", "beta"):
            write_skill(home, name)
        sm.profile_save(home, "coding", "day to day", ["alpha"], ["beta"], ["context7"])

        res = run_cli(home, "profile", "duplicate", "coding", "design", "--json")

        path = home / sm.PROFILES / "design.json"
        assert res == {"profile": "design", "from": "coding",
                       "path": str(path), "created": True}, res
        assert (path.stat().st_mode & 0o777) == 0o600, oct(path.stat().st_mode)
        src = profile_json(home, "coding")
        dst = profile_json(home, "design")
        assert dst["name"] == "design", dst
        assert dst["description"] == src["description"], dst
        assert dst["global"] == src["global"] == ["alpha"], dst
        assert dst["project"] == src["project"] == ["beta"], dst
        assert dst["mcp"] == src["mcp"] == ["context7"], dst
        assert src["name"] == "coding", "the source profile must not be renamed"


def test_duplicate_refuses_an_existing_name():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "alpha")
        sm.profile_save(home, "coding", "", ["alpha"], [], [])
        sm.profile_save(home, "design", "", ["alpha"], [], [])

        try:
            run_cli(home, "profile", "duplicate", "coding", "design", "--json")
            raise AssertionError("should refuse an existing name")
        except SystemExit as e:
            assert "already exists" in str(e), e
        assert profile_json(home, "design")["name"] == "design"


def test_apply_links_both_scopes_and_records_the_repo():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        for name in ("alpha", "beta"):
            write_skill(home, name)
        sm.profile_save(home, "coding", "", ["alpha"], ["beta"], [])

        res = run_cli(home, "profile", "apply", "coding",
                      "--repo", str(repo), "--json")

        assert res["profile"] == "coding", res
        # macOS /var resolves to /private/var, so compare the resolved path
        assert res["repo"] == str(repo.resolve()), res
        assert res["active"] == "coding", res
        assert res["warning"] and "global" in res["warning"], res
        assert any("global on" in line for line in res["actions"]), res
        for t in sm.global_targets(home):
            assert (home / t / "alpha").is_symlink(), t
        for t in sm.DEFAULT_PROJECT_TARGETS:
            assert (repo / t / "beta").is_symlink(), t
        st = sm.load_state(home)
        assert st["profiles"]["active"] == "coding", st["profiles"]
        assert st["profiles"]["perRepo"][str(repo.resolve())] == "coding", st["profiles"]


def test_apply_no_global_skips_global_and_has_no_warning():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        for name in ("alpha", "beta"):
            write_skill(home, name)
        sm.profile_save(home, "coding", "", ["alpha"], ["beta"], [])

        res = run_cli(home, "profile", "apply", "coding", "--repo", str(repo),
                      "--no-global", "--json")

        assert res["warning"] is None, res
        assert not (home / ".dsh/skills/alpha").exists()
        assert (repo / ".agents/skills/beta").is_symlink()


def test_apply_never_deletes_library_skills():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        for name in ("alpha", "beta"):
            write_skill(home, name)
        sm.profile_save(home, "one", "", ["alpha"], ["beta"], [])
        run_cli(home, "profile", "apply", "one", "--repo", str(repo), "--json")

        sm.profile_save(home, "two", "", ["beta"], [], [])
        run_cli(home, "profile", "apply", "two", "--repo", str(repo), "--json")

        lib = sm.library_root(home)
        assert (lib / "alpha" / "SKILL.md").is_file(), "alpha left the library"
        assert (lib / "beta" / "SKILL.md").is_file(), "beta left the library"
        assert sm.library_names(home) == ["alpha", "beta"], sm.library_names(home)
        # alpha no longer loads globally, but its library copy is untouched
        assert not (home / ".dsh/skills/alpha").exists()
        assert (lib / "alpha").is_dir()


def test_save_and_duplicate_human_output():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "alpha")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sm.main(["--home", str(home), "profile", "save", "coding",
                     "--global", "alpha"])
            sm.main(["--home", str(home), "profile", "duplicate", "coding", "copy"])
        out = buf.getvalue()
        assert "saved profile coding ->" in out, out
        assert "duplicated profile coding -> copy" in out, out


def test_profiles_json_reports_updated_at_from_the_file_mtime():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        write_skill(home, "alpha")
        sm.profile_save(home, "coding", "", ["alpha"], [], [])
        path = home / sm.PROFILES / "coding.json"
        os.utime(path, (1700000000, 1700000000))

        prof = run_cli(home, "profiles", "--json")["coding"]

        assert "updatedAt" in prof, prof
        assert prof["updatedAt"] == 1700000000, prof
        assert prof["updatedAt"] == int(path.stat().st_mtime), prof


def test_profiles_json_counts_distinct_skills_across_both_scopes():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        (home / sm.PROFILES).mkdir(parents=True)
        (home / sm.PROFILES / "coding.json").write_text(json.dumps({
            "name": "coding", "description": "hand written",
            "global": ["alpha", "beta"], "project": ["alpha"], "mcp": []}))

        prof = run_cli(home, "profiles", "--json")["coding"]

        assert prof["skills"] == 2, prof


def test_profiles_json_empty_profile_stays_and_reports_zero_skills():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        sm.profile_save(home, "blank", "", [], [], [])

        rows = run_cli(home, "profiles", "--json")

        assert "blank" in rows, rows
        assert rows["blank"]["skills"] == 0, rows["blank"]
        assert rows["blank"]["global"] == [], rows["blank"]
        assert rows["blank"]["project"] == [], rows["blank"]


def test_profiles_json_keeps_the_five_stored_keys():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for name in ("alpha", "beta"):
            write_skill(home, name)
        sm.profile_save(home, "coding", "day to day", ["alpha"], ["beta"],
                        ["context7"])

        prof = run_cli(home, "profiles", "--json")["coding"]

        assert prof["name"] == "coding", prof
        assert prof["description"] == "day to day", prof
        assert prof["global"] == ["alpha"], prof
        assert prof["project"] == ["beta"], prof
        assert prof["mcp"] == ["context7"], prof
        assert set(prof) == {"name", "description", "global", "project", "mcp",
                             "updatedAt", "skills"}, sorted(prof)


if __name__ == "__main__":
    test_save_creates_0600_profile_with_both_scopes()
    test_save_overwrites_an_existing_profile()
    test_save_rejects_invalid_profile_name()
    test_save_rejects_skill_missing_from_library()
    test_save_rejects_duplicate_skill_names()
    test_duplicate_copies_under_a_new_name()
    test_duplicate_refuses_an_existing_name()
    test_apply_links_both_scopes_and_records_the_repo()
    test_apply_no_global_skips_global_and_has_no_warning()
    test_apply_never_deletes_library_skills()
    test_save_and_duplicate_human_output()
    test_profiles_json_reports_updated_at_from_the_file_mtime()
    test_profiles_json_counts_distinct_skills_across_both_scopes()
    test_profiles_json_empty_profile_stays_and_reports_zero_skills()
    test_profiles_json_keeps_the_five_stored_keys()
    print("ok: all profile write tests passed")
