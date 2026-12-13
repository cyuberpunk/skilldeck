import datetime
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import skill_manager as sm


def mk(home: Path, rel: str, body: str = "---\nname: x\ndescription: d\n---\n"):
    p = home / rel
    p.mkdir(parents=True, exist_ok=True)
    (p / "SKILL.md").write_text(body)
    return p


def write_profile(home: Path, name: str, **kw):
    """Trailing underscore keys map to the JSON key (global_ -> global)."""
    body = {k.rstrip("_"): v for k, v in kw.items()}
    d = home / sm.PROFILES
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"name": name, **body}))


def usage_tests(tmp: Path):
    """Usage aggregates on synthetic transcripts under a temp home."""
    home = tmp / "usage-home"
    proj = home / ".claude/projects/p1"
    proj.mkdir(parents=True)

    def transcript(name, records):
        p = proj / name
        p.write_text("".join(json.dumps(r) + "\n" for r in records))
        return p

    a = transcript("aaaa.jsonl", [
        {"type": "session", "timestamp": "2026-12-10T10:00:00Z"},
        {"type": "tool/call", "data": {"name": "skill", "arguments": {"name": "alpha"}}},
        {"type": "assistant",
         "message": {"role": "assistant",
                     "usage": {"input_tokens": 100, "output_tokens": 20,
                               "cache_read_input_tokens": 40}}},
        {"type": "tool/call", "data": {"name": "Skill", "arguments": {"name": "beta"}}},
        {"type": "tool/call", "data": {"name": "skill", "arguments": {"name": "alpha"}}},
        {"type": "assistant",
         "message": {"role": "assistant",
                     "usage": {"input_tokens": 50, "output_tokens": 10,
                               "cache_read_input_tokens": 0}}},
    ])
    transcript("bbbb.jsonl", [
        {"type": "session", "timestamp": "2026-12-11T09:00:00Z"},
        {"type": "tool/call", "data": {"name": "skill", "arguments": {"name": "gamma"}}},
        {"type": "assistant", "message": {"role": "assistant", "content": []}},
    ])

    res = sm.usage_scan(home, 30, None)
    # the old keys and the old note wording must not change
    assert res["window"] == "30d"
    assert res["counts"] == {"alpha": 2, "beta": 1, "gamma": 1}, res["counts"]
    assert res["perRepo"] == {}, res["perRepo"]
    assert res["note"] == ("counts only skills invoked through the skill tool, "
                           "not skills loaded from the catalog")
    assert res["skippedFiles"] == 0 and res["skippedLines"] == 0
    # token totals come from assistant records only
    assert res["totals"] == {"sessions": 2, "calls": 4, "tokensIn": 150,
                             "tokensOut": 30, "cacheHits": 1,
                             "cacheRead": 40}, res["totals"]
    by_id = {s["id"]: s for s in res["sessions"]}
    assert set(by_id) == {"aaaa", "bbbb"}, by_id
    assert [s["id"] for s in res["sessions"]] == ["bbbb", "aaaa"], res["sessions"]
    a_row = by_id["aaaa"]
    assert a_row["calls"] == 3 and a_row["tokensIn"] == 150 and a_row["tokensOut"] == 30
    assert a_row["cacheHit"] == 0.5, a_row
    assert a_row["when"] == int(datetime.datetime(
        2026, 12, 10, 10, tzinfo=datetime.timezone.utc).timestamp())
    assert a_row["transcript"] == str(a.resolve())
    # a transcript with no usage fields reports zeros and a null ratio
    b_row = by_id["bbbb"]
    assert b_row["tokensIn"] == 0 and b_row["tokensOut"] == 0, b_row
    assert b_row["cacheHit"] is None, b_row
    # days group by local date from the same timestamp, newest first
    dates = [d["date"] for d in res["days"]]
    assert dates == sorted({time.strftime("%Y-%m-%d", time.localtime(s["when"]))
                            for s in res["sessions"]}, reverse=True), dates
    assert sum(d["calls"] for d in res["days"]) == 4
    assert sum(d["tokens"] for d in res["days"]) == 180
    assert res["topSkills"] == [{"name": "alpha", "calls": 2},
                                {"name": "beta", "calls": 1},
                                {"name": "gamma", "calls": 1}], res["topSkills"]

    # a repeated read with an unchanged cache writes no state
    state = home / sm.STATE
    before = state.read_bytes()
    sm.usage_scan(home, 30, None)
    assert state.read_bytes() == before, "usage wrote state with an unchanged cache"

    # topSkills keeps the first 10, descending
    transcript("cccc.jsonl", [{"type": "session", "timestamp": "2026-12-12T00:00:00Z"}] + [
        {"type": "tool/call",
         "data": {"name": "skill", "arguments": {"name": f"k{i:02d}"}}}
        for i in range(1, 13) for _ in range(i)])
    res2 = sm.usage_scan(home, 30, None)
    top = res2["topSkills"]
    assert len(top) == 10, top
    assert [t["name"] for t in top] == [f"k{i:02d}" for i in range(12, 2, -1)], top
    assert top[0] == {"name": "k12", "calls": 12}, top[0]

    # the empty home returns the same keys with zero and empty values
    empty = tmp / "usage-empty"
    res0 = sm.usage_scan(empty, 30, None)
    for key in ("window", "counts", "perRepo", "note", "skippedFiles",
                "skippedLines", "totals", "days", "sessions", "topSkills"):
        assert key in res0, key
    assert res0["counts"] == {} and res0["perRepo"] == {}
    assert res0["totals"] == {"sessions": 0, "calls": 0, "tokensIn": 0,
                              "tokensOut": 0, "cacheHits": 0, "cacheRead": 0}
    assert res0["days"] == [] and res0["sessions"] == [] and res0["topSkills"] == []

    # days stop at 120 entries, newest first
    cap_home = tmp / "usage-cap"
    cap = cap_home / ".claude/projects/p1"
    cap.mkdir(parents=True)
    now = int(time.time())
    for i in range(130):
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - i * 86400))
        (cap / f"s{i:03d}.jsonl").write_text(json.dumps(
            {"type": "session", "timestamp": stamp}) + "\n" + json.dumps(
            {"type": "tool/call",
             "data": {"name": "skill", "arguments": {"name": "x"}}}) + "\n")
    capres = sm.usage_scan(cap_home, 500, None)
    assert len(capres["days"]) == 120, len(capres["days"])
    cap_dates = [d["date"] for d in capres["days"]]
    assert cap_dates == sorted(cap_dates, reverse=True), cap_dates

    # DSH and OMP records carry different usage key names and timestamps
    dsh_lines = [
        json.dumps({"type": "session", "id": "session-x",
                    "createdAt": 1796723570959, "cwd": "/r"}),
        json.dumps({"type": "tool/call",
                    "data": {"name": "skill", "arguments": {"name": "delta"}}}),
        json.dumps({"type": "assistant/message",
                    "data": {"usage": {"inputTokens": 7, "outputTokens": 3,
                                       "cacheReadTokens": 2}}}),
    ]
    facts = sm._transcript_facts(dsh_lines, True)
    assert facts["counts"] == {"delta": 1}, facts
    # DSH writes cwd on the record itself; the nested data.cwd form still works
    assert facts["cwd"] == "/r" and facts["id"] == "session-x", facts
    nested = sm._transcript_facts(
        [json.dumps({"type": "session", "id": "s2", "data": {"cwd": "/nested"}})], True)
    assert nested["cwd"] == "/nested", nested
    assert facts["when"] == 1796723570, facts
    assert (facts["usageIn"], facts["usageOut"], facts["usageCacheRead"],
            facts["usageHits"]) == (7, 3, 2, 1), facts
    omp_lines = [
        json.dumps({"type": "session", "id": "omp-1",
                    "timestamp": "2026-11-09T12:29:12.596Z", "cwd": "/o"}),
        json.dumps({"type": "message",
                    "message": {"role": "assistant",
                                "usage": {"input": 400, "output": 38,
                                          "cacheRead": 0}}}),
        json.dumps({"type": "model_usage",
                    "usage": {"input": 999, "output": 999, "cacheRead": 999}}),
    ]
    ofacts = sm._transcript_facts(omp_lines, False)
    assert (ofacts["usageIn"], ofacts["usageOut"]) == (400, 38), ofacts
    assert ofacts["usageHits"] == 0, ofacts


def body_bytes_tests(tmp: Path):
    """bodyBytes sums the whole skill folder; bytes stays the SKILL.md size."""
    home = tmp / "bytes-home"
    alpha = home / sm.LIBRARY / "alpha"
    (alpha / "assets/nested").mkdir(parents=True)
    (alpha / "SKILL.md").write_text("---\nname: alpha\ndescription: d\n---\nbody\n")
    (alpha / "assets/nested/notes.md").write_text("n" * 11)
    (alpha / "run.sh").write_text("r" * 7)
    # a linked file and a linked folder both point outside the skill, so neither
    # is part of its size, and the folder's own directory entry is not a file
    outside = tmp / "outside.bin"
    outside.write_text("o" * 40)
    os.symlink(outside, alpha / "linked.bin")
    os.symlink(tmp, alpha / "linked-dir")

    skill_md = (alpha / "SKILL.md").stat().st_size
    expected = skill_md + 11 + 7
    row = {r["name"]: r for r in sm.scan(home)}["alpha"]
    assert row["bytes"] == skill_md, row
    assert row["bodyBytes"] == expected, row
    assert row["bodyBytes"] > row["bytes"], row
    assert sm._folder_bytes(alpha) == expected

    # a missing folder is 0, and the scan still returns every row it found
    assert sm._folder_bytes(home / "not-a-skill") == 0
    (home / ".dsh/skills").mkdir(parents=True)
    os.symlink(home / "gone", home / ".dsh/skills/ghost")
    rows = {r["name"]: r for r in sm.scan(home)}
    assert rows["ghost"]["bodyBytes"] == 0, rows["ghost"]
    assert rows["alpha"]["bodyBytes"] == expected, rows["alpha"]


def run():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        repo = Path(tmp) / "repo"
        repo.mkdir()
        mk(home, sm.LIBRARY + "/alpha")
        mk(home, sm.LIBRARY + "/beta")
        mk(home, sm.LIBRARY + "/gamma")

        # attach writes the default agent homes, and is idempotent
        sm.attach(home, "alpha", repo)
        sm.attach(home, "alpha", repo)
        for t in sm.DEFAULT_PROJECT_TARGETS:
            assert (repo / t / "alpha").is_symlink()
            assert (repo / t / "alpha" / "SKILL.md").exists()
        # an agent root the repo already has is linked too; the rest stay untouched
        (repo / ".opencode/skills").mkdir(parents=True)
        sm.attach(home, "gamma", repo)
        assert (repo / ".opencode/skills/gamma").is_symlink()
        assert not (repo / ".pi").exists()

        # detach removes only links
        sm.detach(home, "alpha", repo)
        assert not (repo / ".agents/skills/alpha").exists()

        # refuse to overwrite real directory
        mk(repo, ".agents/skills/beta")
        try:
            sm.attach(home, "beta", repo)
            raise AssertionError("should refuse real dir")
        except SystemExit:
            pass
        assert (repo / ".agents/skills/beta" / "SKILL.md").is_file()

        # scope tells apart "loads right now" from "installed but idle"
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        # alpha was detached above, so it is in the library and loads nowhere
        assert rows["alpha"]["scope"] == "off", rows["alpha"]
        assert rows["alpha"]["loaded"] is False
        # beta is a real directory in the repo, never a managed library link
        assert rows["beta"]["scope"] == "project", rows["beta"]
        # gamma is attached to the repo, so it started project scoped
        assert rows["gamma"]["scope"] == "project", rows["gamma"]

        sm.set_global(home, "gamma", True)
        assert (home / ".dsh/skills/gamma").is_symlink()
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        # global plus this repo is what "both" means
        assert rows["gamma"]["scope"] == "both", rows["gamma"]
        assert rows["gamma"]["loaded"] is True

        sm.set_global(home, "gamma", False)
        assert not (home / ".dsh/skills/gamma").exists()
        rows = {r["name"]: r for r in sm.scan(home, repo)}
        assert rows["gamma"]["scope"] == "project", rows["gamma"]

        # global off clears every target, not just the first
        for t in sm.GLOBAL_TARGETS:
            (home / t).mkdir(parents=True, exist_ok=True)
            os.symlink(home / sm.LIBRARY / "gamma", home / t / "gamma")
        sm.set_global(home, "gamma", False)
        for t in sm.GLOBAL_TARGETS:
            assert not (home / t / "gamma").exists(), t

        # archive / restore round trip
        sm.archive(home, "gamma")
        assert (home / sm.ARCHIVE / "gamma").is_dir()
        assert not (home / sm.LIBRARY / "gamma").exists()
        sm.restore(home, "gamma")
        assert (home / sm.LIBRARY / "gamma").is_dir()

        # library is NOT a global target any more (that was the bug)
        assert sm.LIBRARY not in sm.GLOBAL_TARGETS

        # the refused real dir from the previous case would block the profile too
        import shutil
        shutil.rmtree(repo / ".agents/skills/beta")

        # profile apply: idempotent, writes state, links project skills
        write_profile(home, "coding", global_=["alpha"], project=["beta"])
        sm.profile_apply(home, "coding", repo, True)
        sm.profile_apply(home, "coding", repo, True)
        st = sm.load_state(home)
        assert st["profiles"]["active"] == "coding"
        assert st["profiles"]["perRepo"][str(repo)] == "coding"
        assert (home / ".dsh/skills/alpha").is_symlink()
        assert (repo / ".agents/skills/beta").is_symlink()

        # profile naming a missing skill fails before writing anything
        write_profile(home, "broken", global_=["alpha", "nope"])
        before = sm.load_state(home)["profiles"]["active"]
        try:
            sm.profile_apply(home, "broken", repo, True)
            raise AssertionError("should refuse unknown skill")
        except SystemExit as e:
            assert "missing from the library" in str(e)
        assert sm.load_state(home)["profiles"]["active"] == before

        # duplicate entries are rejected
        write_profile(home, "dupe", global_=["alpha", "alpha"])
        try:
            sm.profile_apply(home, "dupe", repo, False)
            raise AssertionError("should refuse duplicates")
        except SystemExit as e:
            assert "repeats" in str(e)

        # mcp rows and toggle write through to the store
        store = home / sm.MCP_STORE
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps({"tables": {"servers": {
            "alpha": {"enabled": True, "transport": "stdio"},
            "beta": {"enabled": False, "transport": "streamable-http"}}}}))
        rows = {r["name"]: r for r in sm.mcp_rows(home)}
        assert rows["alpha"]["enabled"] and not rows["beta"]["enabled"]
        sm.mcp_toggle(home, "beta", True)
        again = {r["name"]: r for r in sm.mcp_rows(home)}
        assert again["beta"]["enabled"]
        try:
            sm.mcp_toggle(home, "nope", True)
            raise AssertionError("should refuse unknown server")
        except SystemExit:
            pass

        # whitelist: always on, survives profile switches, refuses to be turned off
        sm.wl_add(home, "skills", "gamma")
        assert (home / ".dsh/skills/gamma").is_symlink()
        assert "gamma" in sm.load_state(home)["whitelist"]["skills"]
        write_profile(home, "design2", global_=["alpha"], project=[])
        sm.profile_apply(home, "design2", repo, True)
        assert (home / ".dsh/skills/gamma").is_symlink(), "whitelisted skill must survive"
        assert (home / ".dsh/skills/alpha").is_symlink()
        try:
            sm.set_global(home, "gamma", False)
            raise AssertionError("should refuse to turn off a whitelisted skill")
        except SystemExit as e:
            assert "whitelisted" in str(e)
        sm.wl_remove(home, "skills", "gamma")
        sm.set_global(home, "gamma", False)
        assert not (home / ".dsh/skills/gamma").exists()
        try:
            sm.wl_add(home, "skills", "nope")
            raise AssertionError("should refuse unknown skill")
        except SystemExit as e:
            assert "not in library" in str(e)

        # whitelisted MCP servers stay on and refuse to be disabled
        sm.wl_add(home, "mcp", "beta")
        assert {r["name"]: r for r in sm.mcp_rows(home)}["beta"]["enabled"]
        try:
            sm.mcp_toggle(home, "beta", False)
            raise AssertionError("should refuse to disable a whitelisted server")
        except SystemExit as e:
            assert "whitelisted" in str(e)

        # security: path traversal and sneaky names are rejected before path join
        for bad in ("../etc", "a/b", ".hidden", "", ".."):
            for fn in (
                lambda b=bad: sm.attach(home, b, repo),
                lambda b=bad: sm.detach(home, b, repo),
                lambda b=bad: sm.set_global(home, b, True),
                lambda b=bad: sm.archive(home, b),
                lambda b=bad: sm.restore(home, b),
                lambda b=bad: sm.load_profile(home, b),
                lambda b=bad: sm.wl_add(home, "skills", b),
            ):
                try:
                    fn()
                    raise AssertionError(f"should reject unsafe name {bad!r}")
                except SystemExit as e:
                    assert "invalid" in str(e), str(e)

        # state and mcp storage files keep owner-only 0600 permissions
        assert (os.stat(home / sm.STATE).st_mode & 0o777) == 0o600
        assert (os.stat(home / sm.MCP_STORE).st_mode & 0o777) == 0o600

        # a copy of the engine without session.py must fail with a clear message
        import subprocess, shutil
        cell = Path(tmp) / "cell"
        cell.mkdir()
        shutil.copy(sm.__file__, cell / "skill_manager.py")
        # preview imports session.py lazily, so exercise it rather than --help
        out = subprocess.run(
            [sys.executable, str(cell / "skill_manager.py"), "preview"],
            capture_output=True, text=True)
        assert out.returncode != 0, "engine should fail without session.py"
        assert "session.py is missing" in (out.stderr + out.stdout), out.stderr

        # dangling link is reported
        os.symlink(home / "nowhere", home / ".dsh/skills/ghost")
        assert any("ghost" in p for p in sm.audit(home))

        body_bytes_tests(Path(tmp))
        usage_tests(Path(tmp))
    print("ok: all skill_manager tests passed")


if __name__ == "__main__":
    run()
