import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session as sess
import skill_manager as sm

GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                         text=True, env=GIT_ENV, check=True)
    return out.stdout.strip()


def make_upstream(root: Path, name: str = "ui-taste") -> tuple[Path, str]:
    """Git repo holding one skill folder, committed once."""
    repo = root / "upstream"
    repo.mkdir()
    git(repo, "init", "-q")
    folder = repo / "skills" / name
    (folder / "references").mkdir(parents=True)
    (folder / "SKILL.md").write_text("# ui taste\n", encoding="utf8")
    (folder / "references" / "checklist.md").write_text("- one\n", encoding="utf8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "one")
    return repo, git(repo, "rev-parse", "HEAD")


def advance(repo: Path, body: str = "# ui taste v2\n", name: str = "ui-taste") -> str:
    """Commit a new SKILL.md upstream and return the new commit sha."""
    (repo / "skills" / name / "SKILL.md").write_text(body, encoding="utf8")
    git(repo, "commit", "-qam", "two")
    return git(repo, "rev-parse", "HEAD")


def make_home(root: Path, repo: Path, sha: str | None, name: str = "ui-taste") -> Path:
    """Temp home whose library copy is the upstream tree at sha."""
    home = root / "home"
    lib = sm.library_root(home) / name
    lib.mkdir(parents=True)
    for rel in ("SKILL.md", "references/checklist.md"):
        (lib / rel).parent.mkdir(parents=True, exist_ok=True)
        (lib / rel).write_bytes((repo / "skills" / name / rel).read_bytes())
    entry = {"source": str(repo), "skillPath": f"skills/{name}/SKILL.md"}
    if sha:
        entry["commit"] = sha
    (home / ".agents" / ".skill-lock.json").write_text(
        json.dumps({"skills": {name: entry}}), encoding="utf8")
    return home


def write_local_skill(home: Path, name: str, body: str = "# hand written\n") -> Path:
    folder = sm.library_root(home) / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(body, encoding="utf8")
    return folder


def run_cli(home: Path, *argv: str):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), *argv])
    return json.loads(buf.getvalue())


def run_lines(home: Path, *argv: str) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sm.main(["--home", str(home), *argv])
    return buf.getvalue()


@contextlib.contextmanager
def upstream_at(sha: str):
    """Point the version check at the fixture so a test never reaches the network."""
    original = sess._remote_head
    sess._remote_head = lambda source: sha
    try:
        yield
    finally:
        sess._remote_head = original


def test_update_dry_run_reports_the_plan_only():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)

        res = run_cli(home, "versions", "update", "ui-taste", "--dry-run", "--json")

        assert res["dryRun"] is True and res["updated"] is False, res
        assert res["fromSha"] == base and res["toSha"] == head, res
        assert res["changed"] == ["SKILL.md"], res
        assert res["backup"] is None, res
        lib = sm.library_root(home) / "ui-taste"
        assert (lib / "SKILL.md").read_text() == "# ui taste\n", "dry run changed the copy"
        assert not (home / sm.STATE).exists(), "dry run wrote state"
        assert not (home / sm.BACKUPS).exists(), "dry run wrote a backup"


def test_update_writes_files_backup_and_synced_sha():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)

        res = run_cli(home, "versions", "update", "ui-taste", "--json")

        assert res["updated"] is True and res["changed"] == ["SKILL.md"], res
        assert res["fromSha"] == base and res["toSha"] == head, res
        backup = Path(res["backup"])
        assert str(backup).startswith(str(home / sm.BACKUPS)), backup
        assert (backup / "SKILL.md").read_text() == "# ui taste\n", "backup is not the old copy"
        lib = sm.library_root(home) / "ui-taste"
        assert (lib / "SKILL.md").read_text() == "# ui taste v2\n"
        assert (lib / "references" / "checklist.md").read_text() == "- one\n", \
            "a file upstream did not change must stay as it is"
        st = json.loads((home / sm.STATE).read_text())
        assert st["versionSync"]["ui-taste"] == head, st

        with upstream_at(head):
            data = run_cli(home, "versions", "--json")
        assert data["items"]["ui-taste"]["status"] == "current", data["items"]


def test_update_refuses_a_dirty_local_copy():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        advance(repo)
        lib = sm.library_root(home) / "ui-taste"
        (lib / "SKILL.md").write_text("my edit\n", encoding="utf8")

        for argv in (("versions", "update", "ui-taste", "--json"),
                     ("versions", "update", "ui-taste", "--dry-run", "--json")):
            try:
                run_cli(home, *argv)
                raise AssertionError(f"should refuse a dirty copy: {argv}")
            except SystemExit as e:
                assert "local changes" in str(e), (argv, e)
        assert (lib / "SKILL.md").read_text() == "my edit\n"
        assert not (home / sm.BACKUPS).exists(), "a refused update wrote a backup"
        assert not (home / sm.STATE).exists(), "a refused update wrote state"


def test_update_errors_without_a_source():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        write_local_skill(home, "local-only")

        for argv in (("versions", "update", "local-only", "--json"),
                     ("versions", "pin", "local-only", "--json")):
            try:
                run_cli(home, *argv)
                raise AssertionError(f"should error without a source: {argv}")
            except SystemExit as e:
                assert "no source" in str(e), (argv, e)


def test_update_errors_without_a_synced_sha():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, _ = make_upstream(root)
        home = make_home(root, repo, None)
        advance(repo)

        try:
            run_cli(home, "versions", "update", "ui-taste", "--json")
            raise AssertionError("should refuse without a synced sha")
        except SystemExit as e:
            assert "no synced sha" in str(e), e
        assert not (home / sm.BACKUPS).exists()


def test_pin_records_head_and_writes_state():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)

        res = run_cli(home, "versions", "pin", "ui-taste", "--json")

        assert res == {"name": "ui-taste", "source": str(repo), "dryRun": False,
                       "sha": head, "previous": None, "changed": True,
                       "recorded": True}, res
        st = json.loads((home / sm.STATE).read_text())
        assert st["versionPins"] == {"ui-taste": head}, st


def test_pin_survives_a_refresh():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)
        run_cli(home, "versions", "pin", "ui-taste", "--json")

        with upstream_at(head):
            data = run_cli(home, "versions", "--json")
        assert data["items"]["ui-taste"]["status"] == "pinned", data["items"]

        moved = advance(repo, body="# ui taste v3\n")
        with upstream_at(moved):
            data = run_cli(home, "versions", "--refresh", "--json")
        item = data["items"]["ui-taste"]
        assert item["status"] == "pinned", item
        assert item["pinned"] == head[:8], item
        st = json.loads((home / sm.STATE).read_text())
        assert st["versionPins"]["ui-taste"] == head, "a refresh moved the pin"


def test_pin_dry_run_does_not_record():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)

        res = run_cli(home, "versions", "pin", "ui-taste", "--dry-run", "--json")

        assert res["dryRun"] is True and res["recorded"] is False, res
        assert res["changed"] is True and res["sha"] == head, res
        assert not (home / sm.STATE).exists(), "a dry run pin wrote state"


def test_pin_twice_reports_unchanged_and_does_not_rewrite():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)
        run_cli(home, "versions", "pin", "ui-taste", "--json")
        before = (home / sm.STATE).read_bytes()

        res = run_cli(home, "versions", "pin", "ui-taste", "--json")

        assert res["changed"] is False and res["recorded"] is False, res
        assert res["previous"] == head and res["sha"] == head, res
        assert (home / sm.STATE).read_bytes() == before, "an unchanged pin rewrote state"


def test_versions_without_a_name_still_lists():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        write_local_skill(home, "local-only")

        with upstream_at(base):
            data = run_cli(home, "versions", "--json")

        assert set(data) == {"checkedAt", "ttlHours", "counts", "items"}, data
        assert data["items"]["ui-taste"] == {"status": "current", "source": str(repo),
                                             "pinned": base[:8], "head": base[:8],
                                             "note": ""}, data["items"]
        assert data["items"]["local-only"]["status"] == "local-only", data["items"]


def test_versions_read_does_not_rewrite_a_fresh_cache():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        st = sm.load_state(home)
        st["versions"] = {"checkedAt": int(time.time()), "ttlHours": 6,
                          "counts": {}, "items": {}}
        sm.save_state(home, st)
        state = home / sm.STATE
        before = (state.stat().st_ino, state.stat().st_mtime_ns, state.read_bytes())

        data = run_cli(home, "versions", "--json")

        after = (state.stat().st_ino, state.stat().st_mtime_ns, state.read_bytes())
        assert before == after, "a plain versions read rewrote state"
        assert data["items"] == {}, data


def test_human_output():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        head = advance(repo)

        out = run_lines(home, "versions", "update", "ui-taste", "--dry-run")
        assert "would update ui-taste" in out and "changed SKILL.md" in out, out

        out = run_lines(home, "versions", "pin", "ui-taste")
        assert f"pinned ui-taste at {head[:8]}" in out, out

        out = run_lines(home, "versions", "pin", "ui-taste")
        assert f"ui-taste already pinned at {head[:8]}" in out, out


def test_update_removes_files_that_left_upstream():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        git(repo, "rm", "-q", "skills/ui-taste/references/checklist.md")
        git(repo, "commit", "-qm", "drop checklist")
        head = git(repo, "rev-parse", "HEAD")

        res = run_cli(home, "versions", "update", "ui-taste", "--json")

        assert res["changed"] == ["references/checklist.md"], res
        assert res["toSha"] == head, res
        lib = sm.library_root(home) / "ui-taste"
        assert not (lib / "references" / "checklist.md").exists(), "stale file stayed"
        assert (Path(res["backup"]) / "references" / "checklist.md").is_file(), res


def test_update_twice_writes_nothing_the_second_time():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo, base = make_upstream(root)
        home = make_home(root, repo, base)
        advance(repo)
        run_cli(home, "versions", "update", "ui-taste", "--json")
        before = (home / sm.STATE).read_bytes()

        res = run_cli(home, "versions", "update", "ui-taste", "--json")

        assert res["changed"] == [] and res["updated"] is False, res
        assert res["backup"] is None, res
        assert (home / sm.STATE).read_bytes() == before, "an up to date skill rewrote state"


if __name__ == "__main__":
    test_update_dry_run_reports_the_plan_only()
    test_update_writes_files_backup_and_synced_sha()
    test_update_refuses_a_dirty_local_copy()
    test_update_errors_without_a_source()
    test_update_errors_without_a_synced_sha()
    test_update_removes_files_that_left_upstream()
    test_update_twice_writes_nothing_the_second_time()
    test_pin_records_head_and_writes_state()
    test_pin_survives_a_refresh()
    test_pin_dry_run_does_not_record()
    test_pin_twice_reports_unchanged_and_does_not_rewrite()
    test_versions_without_a_name_still_lists()
    test_versions_read_does_not_rewrite_a_fresh_cache()
    test_human_output()
    print("ok: all version write tests passed")
