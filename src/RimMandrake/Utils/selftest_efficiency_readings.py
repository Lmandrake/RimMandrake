#!/usr/bin/env python3
"""Selftest for efficiency_readings.py (design/specs/2026-12-01-efficiency-readings/boundary.md)."""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import time_budget  # noqa: E402

SCRIPT = HERE / "efficiency_readings.py"
EXPECTED_READING_KEYS = (
    "ticket_lead_mean_h",
    "ticket_wait_share_pct",
    "fresh_read_tickets_filed",
    "pipeline_commit_to_main_median_min",
    "minor_mod_active_lock_to_walk_median_h",
    "pass_refusals",
    "failure_tickets_filed",
)


def _iso(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run_git(repo: Path, args: list[str], env: dict[str, str] | None = None) -> None:
    full_env = dict(os.environ)
    full_env.update(
        {
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    if env:
        full_env.update(env)
    subprocess.run(
        ["git", "-C", str(repo)] + args,
        check=True,
        capture_output=True,
        text=True,
        env=full_env,
        timeout=time_budget.CALL_S,
    )


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def _build_fixture(root: Path, now_ts: float) -> tuple[Path, Path]:
    """Build a complete synthetic repo + data_root with known expected readings."""
    repo = root / "repo"
    data = root / "data"
    repo.mkdir()
    data.mkdir()

    # 1. Git repo with 3 pipeline commits inside 7d and 1 outside 7d
    _run_git(repo, ["init", "-q"])
    pipe_file = repo / "src" / "RimMandrake" / "Utils" / "demo_pipe.py"
    pipe_file.parent.mkdir(parents=True, exist_ok=True)
    mod_file = repo / "src" / "RimMandrake" / "DemoMod" / "Demo.cs"
    mod_file.parent.mkdir(parents=True, exist_ok=True)

    commits = [
        # (rel_file, content, author_offset_s, commit_offset_s) relative to now_ts
        (pipe_file, "x = 0\n", -10 * 86400 - 3000, -10 * 86400),  # outside 7d: 50 min
        (pipe_file, "x = 1\n", -3 * 86400 - 120, -3 * 86400),     # inside 7d: 2 min
        (pipe_file, "x = 2\n", -2 * 86400 - 360, -2 * 86400),     # inside 7d: 6 min
        (pipe_file, "x = 3\n", -1 * 86400 - 600, -1 * 86400),     # inside 7d: 10 min
        (mod_file, "// mod\n", -1 * 86400 - 3600, -1 * 86400),    # mod file (ignored by pipeline reading)
    ]
    for path, content, a_off, c_off in commits:
        path.write_text(content, encoding="utf-8")
        _run_git(repo, ["add", str(path.relative_to(repo))])
        _run_git(
            repo,
            ["commit", "-q", "-m", f"commit {path.name}"],
            env={"GIT_AUTHOR_DATE": _iso(now_ts + a_off), "GIT_COMMITTER_DATE": _iso(now_ts + c_off)},
        )

    # 2. Ledger shards:
    # - T_OLD_BUG: filed -10d, claimed +30m, closed +1h (outside 7d; inside 14d -> wait 0.5h, lead 1.0h)
    # - T_OLD_FR: fresh-read filed -10d (outside 7d; inside 14d -> fresh_read becomes 2)
    # - T1: non-review bug filed -4d, claimed +3h, closed +4h -> lead=4h, wait=3h (failure: F2 kind=bug)
    # - T2: non-review task filed -2d, started +1h, closed +2h -> lead=2h, wait=1h (non-failure feature)
    # - T_UNTOUCHED: non-review task filed -2d, closed +3h UNTOUCHED, then claimed AFTER window (+1d after now_ts):
    #     must count in lead (4+2+3)/3 = 3.0h, must NOT count as claimed in wait share (stays (3+1)/(4+2) = 66.7%)
    # - T_FR: fresh-read ticket filed -1d, closed +1h (fresh_read=1 in 7d)
    # - T_READ_OWED: non-fresh-read RIMMANDRAKE_READ_* owed ticket filed -1d
    # - T_FIX_VERB: fix-verb task filed -1d (failure: F3)
    # - T_OBS_FAIL: observed failure title task filed -1d (failure: F4)
    # - T_KIND_FIX: kind=fix filed -1d (failure: F2 kind=fix)
    # - T_KIND_ALARM: kind=alarm filed -1d (failure: F2 kind=alarm)
    # - T_OWNER_BUG: ownerSaid + kind=bug filed -1d (failure: F2 precedes owner_order_non_bug!)
    # - T_OWNER_FEAT: ownerSaid + kind=task filed -1d (non-failure: owner_order_non_bug)
    # - T_DESIGN / T_NOTICE / T_REVIEW: kind exclusions (non-failure)
    # - T_NEW_MACH: new_machinery_review (non-failure)
    # - T_OPS: OPS_ alarm spawned -1d (failure: F1)
    # - T_AUTOBUILD: routine stage autobuild spawned -1d (non-failure)
    # Total in 7d: 7 failures (T1, T_FIX_VERB, T_OBS_FAIL, T_KIND_FIX, T_KIND_ALARM, T_OWNER_BUG, T_OPS)
    #              10 non-failures (T2, T_UNTOUCHED, T_FR, T_READ_OWED, T_OWNER_FEAT, T_DESIGN, T_NOTICE,
    #                               T_REVIEW, T_NEW_MACH, T_AUTOBUILD)
    ledger_dir = repo / "infrastructure" / "state" / "ledger" / "events"
    t_t1 = now_ts - 4 * 86400
    t_t2 = now_ts - 2 * 86400
    t_d1 = now_ts - 1 * 86400
    t_old = now_ts - 10 * 86400

    bench_events = [
        {"ts": _iso(t_old), "tsn": int(t_old * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_OLD_BUG_OUTSIDE_WINDOW", "kind": "bug", "title": "Old crash"},
        {"ts": _iso(t_old + 1800), "tsn": int((t_old + 1800) * 1e9), "seat": "BENCH", "event": "claim", "id": "RIMMANDRAKE_FIX_OLD_BUG_OUTSIDE_WINDOW"},
        {"ts": _iso(t_old + 3600), "tsn": int((t_old + 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_FIX_OLD_BUG_OUTSIDE_WINDOW"},
        {"ts": _iso(t_old + 10), "tsn": int((t_old + 10) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_READ_FIX_0011223344_WITH_FRESH_EYES", "kind": "task", "title": "Fresh read of a fix: old.py at 0011223344"},
        {"ts": _iso(t_t1), "tsn": int(t_t1 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH", "kind": "bug", "title": "Pipe crashes on null"},
        {"ts": _iso(t_t1 + 3 * 3600), "tsn": int((t_t1 + 3 * 3600) * 1e9), "seat": "BENCH", "event": "claim", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH"},
        {"ts": _iso(t_t1 + 4 * 3600), "tsn": int((t_t1 + 4 * 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH"},
        {"ts": _iso(t_t2), "tsn": int(t_t2 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET", "kind": "task", "title": "Add a nice dashboard widget"},
        {"ts": _iso(t_t2 + 1 * 3600), "tsn": int((t_t2 + 1 * 3600) * 1e9), "seat": "BENCH", "event": "start", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET"},
        {"ts": _iso(t_t2 + 2 * 3600), "tsn": int((t_t2 + 2 * 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET"},
        {"ts": _iso(t_t2 + 100), "tsn": int((t_t2 + 100) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_CLEAN_UNUSED_NOTE_UNTOUCHED", "kind": "task", "title": "Tidy an unused note"},
        {"ts": _iso(t_t2 + 100 + 3 * 3600), "tsn": int((t_t2 + 100 + 3 * 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_CLEAN_UNUSED_NOTE_UNTOUCHED"},
        # Claim AFTER close and AFTER window end: must NOT leak into Reading 2 wait share!
        {"ts": _iso(now_ts + 86400), "tsn": int((now_ts + 86400) * 1e9), "seat": "BENCH", "event": "claim", "id": "RIMMANDRAKE_CLEAN_UNUSED_NOTE_UNTOUCHED"},
        {"ts": _iso(t_d1), "tsn": int(t_d1 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES", "kind": "task", "title": "Fresh read of a fix: foo.py at aabbccddee", "effect": "cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds aabbccddee foo.py"},
        {"ts": _iso(t_d1 + 3600), "tsn": int((t_d1 + 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES"},
        {"ts": _iso(t_d1 + 10), "tsn": int((t_d1 + 10) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_READ_ACCOUNT_PLAN_AFTER_RESET", "kind": "owed", "title": "Read account plan after reset"},
        {"ts": _iso(t_d1 + 20), "tsn": int((t_d1 + 20) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_STALE_CACHE_ENTRY", "kind": "task", "title": "Cache entry never refreshes"},
        {"ts": _iso(t_d1 + 30), "tsn": int((t_d1 + 30) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_CHECK_BRIDGE_PIPE_STATE", "kind": "task", "title": "Bridge throws InvalidCastException on load"},
        {"ts": _iso(t_d1 + 32), "tsn": int((t_d1 + 32) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_ADJUST_JETTY_CABLE_DRAW", "kind": "fix", "title": "Jetty draws old thick rope"},
        {"ts": _iso(t_d1 + 34), "tsn": int((t_d1 + 34) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_WATCH_MEMORY_THRESHOLD_ALERT", "kind": "alarm", "title": "Memory threshold crossed"},
        {"ts": _iso(t_d1 + 36), "tsn": int((t_d1 + 36) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_DESIGN_NEW_WEATHER_PROPOSAL", "kind": "design", "title": "Design proposal for dust storms"},
        {"ts": _iso(t_d1 + 37), "tsn": int((t_d1 + 37) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_NOTE_WEEKLY_RESET_TIME", "kind": "notice", "title": "Weekly reset reminder"},
        {"ts": _iso(t_d1 + 38), "tsn": int((t_d1 + 38) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_REVIEW_STYLE_GUIDE_TEXT", "kind": "review", "title": "Review style guide wording"},
        {"ts": _iso(t_d1 + 40), "tsn": int((t_d1 + 40) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_1122334455_BLIND", "kind": "task", "title": "Blind review of new machinery: foo.py"},
    ]
    owner_events = [
        {"ts": _iso(t_d1 + 50), "tsn": int((t_d1 + 50) * 1e9), "seat": "OWNER", "event": "file", "id": "RIMMANDRAKE_ADD_LADDER_WEIGHT_LIMIT", "kind": "task", "ownerSaid": "Add a ladder weight limit that crashes heavy pawns", "title": "By his order: ladder breaks under heavy pawn"},
        {"ts": _iso(t_d1 + 55), "tsn": int((t_d1 + 55) * 1e9), "seat": "OWNER", "event": "file", "id": "RIMMANDRAKE_SLOW_TAR_FIRE_FROM_WALK", "kind": "bug", "ownerSaid": "Tar burns way too fast in my walk", "title": "Tar burns too fast in walk"},
    ]
    runner_events = [
        {"ts": _iso(t_d1 + 60), "tsn": int((t_d1 + 60) * 1e9), "seat": "RUNNER", "event": "spawn", "name": "OPS_DISK_FULL_ALARM_ABCD", "kind": "task", "title": "Ops alarm DISK_FULL: disk over line"},
        {"ts": _iso(t_d1 + 70), "tsn": int((t_d1 + 70) * 1e9), "seat": "RUNNER", "event": "spawn", "name": "RIMMANDRAKE_AUTOBUILD_DEMOMOD_FIVE_BARS", "kind": "task", "title": "DemoMod Stage 3: build 5 bars"},
    ]
    _write_jsonl(ledger_dir / "BENCH.jsonl", bench_events)
    _write_jsonl(ledger_dir / "OWNER.jsonl", owner_events)
    _write_jsonl(ledger_dir / "RUNNER.jsonl", runner_events)

    # 3. Mod version stage records + maturation ticks
    # - AlphaMod 0.1.0: first version (excluded)
    # - AlphaMod 0.2.0: locked at -3d, reached his_walk at -2d (clock=24h), 4h owner_hold -> active=20.0h
    # - BetaMod 0.2.0: locked at -2d, fast-forwarded straight to passed at -1d (clock=24h), 10h owner_hold -> active=14.0h
    #   => 7d median active time = (20.0 + 14.0) / 2 = 17.0h
    # - OldMod 0.2.0: locked at -12d, reached his_walk at -10d (clock=48h), 0h owner_hold -> active=48.0h (inside 14d -> median 20.0h)
    for mod, fname, ver, t_lock, t_end, end_stage in [
        ("AlphaMod", "stage_record_0.1.0.json", "0.1.0", now_ts - 5 * 86400, now_ts - 3 * 86400, "his_walk"),
        ("AlphaMod", "stage_record.json", "0.2.0", now_ts - 3 * 86400, now_ts - 2 * 86400, "his_walk"),
        ("BetaMod", "stage_record.json", "0.2.0", now_ts - 2 * 86400, now_ts - 1 * 86400, "passed"),
        ("OldMod", "stage_record.json", "0.2.0", now_ts - 12 * 86400, now_ts - 10 * 86400, "his_walk"),
    ]:
        p = repo / "design" / "concepts" / mod / "version" / fname
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(
                {
                    "mod": mod,
                    "version": ver,
                    "stage": end_stage,
                    "moves": [
                        {"at": _iso(t_lock), "from": "intake", "to": "preflight"},
                        {"at": _iso(t_end), "from": "pre_human", "to": end_stage},
                    ],
                }
            ),
            encoding="utf-8",
        )

    # Generate ticks covering OldMod [-12d, -10d] and Alpha/Beta [-3d, -1d]
    ticks = []
    cur_t = now_ts - 12 * 86400
    while cur_t <= now_ts - 10 * 86400:
        ticks.append({"at": cur_t, "decisions": {"OldMod": ["live", 0]}})
        cur_t += 300.0
    t_tick_start = now_ts - 3 * 86400
    t_tick_end = now_ts - 1 * 86400
    cur_t = t_tick_start
    while cur_t <= t_tick_end:
        alpha_st = "owner_hold" if (t_tick_start <= cur_t < t_tick_start + 4 * 3600) else "live"
        beta_st = "owner_hold" if (now_ts - 2 * 86400 <= cur_t < now_ts - 2 * 86400 + 10 * 3600) else "live"
        ticks.append({"at": cur_t, "decisions": {"AlphaMod": [alpha_st, 0], "BetaMod": [beta_st, 0]}})
        cur_t += 60.0
    _write_jsonl(data / "dispatcher" / "maturation" / "ticks.jsonl", ticks)

    # 4. Refusals log: 2 pass refusals inside 7d, 1 non-pass refusal inside 7d, 1 pass refusal outside 7d
    refusals = [
        {
            "at": _iso(now_ts - 10 * 86400),
            "family": "maturation_advance",
            "item": "OldMod@0.2.0",
            "kind": "refusal",
            "record": {"clause": "owner_said", "observed": "owner_said missing", "would_pass": "--owner-said"},
        },
        {
            "at": _iso(now_ts - 2 * 86400),
            "family": "maturation_advance",
            "item": "AlphaMod@0.2.0",
            "kind": "refusal",
            "record": {"clause": "walk_build", "observed": "walk build missing", "would_pass": "walk reading"},
        },
        {
            "at": _iso(now_ts - 1 * 86400),
            "family": "maturation_advance",
            "item": "BetaMod@0.2.0",
            "kind": "refusal",
            "record": {"clause": "order", "observed": "asked offline_build to passed; the record stands at offline_build", "would_pass": "advance"},
        },
        {
            "at": _iso(now_ts - 1 * 86400 + 60),
            "family": "maturation_advance",
            "item": "BetaMod@0.2.0",
            "kind": "refusal",
            "record": {"clause": "order", "observed": "asked offline_build to in_game; the record stands at offline_build", "would_pass": "advance"},
        },
        {
            "at": _iso(now_ts - 1 * 86400 + 120),
            "family": "maturation_advance",
            "item": "BetaMod@0.2.0",
            "kind": "pass",
            "record": {"clause": "order", "observed": "ok"},
        },
    ]
    _write_jsonl(data / "refusal_contract" / "refusals.jsonl", refusals)
    return repo, data


def _run_cli(args: list[str]) -> subprocess.CompletedProcess:
    assert SCRIPT.is_file(), f"efficiency_readings.py missing at {SCRIPT}"
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + args,
        capture_output=True,
        text=True,
        timeout=time_budget.CALL_S,
    )


def _parse_table_rows(stdout: str) -> list[list[str]]:
    rows = []
    for ln in stdout.splitlines():
        if ln.startswith("| ") and not ln.startswith("| reading ") and not ln.startswith("|---"):
            cols = [c.strip() for c in ln.strip("|").split("|")]
            if len(cols) == 4:
                rows.append(cols)
    return rows


def t_all_seven_readings_present() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_out = Path(td) / "all7.json"
        r = _run_cli(
            ["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(json_out)]
        )
        assert r.returncode == 0, f"cli failed: {r.stderr}\n{r.stdout}"
        out = r.stdout
        expected_labels = [
            "a ticket, filing to close, mean",
            "the wait before a run touches a ticket, share of the lead",
            "fresh-read tickets filed in a week",
            "pipeline code, commit to main, median",
            "a minor mod version, lock to his walk, active time",
            "refusals of his pass",
            "tickets filed from a failure that happened, in a week",
        ]
        table = _parse_table_rows(out)
        assert len(table) == 7, f"expected 7 rows in main table:\n{out}"
        assert [row[0] for row in table] == expected_labels, f"order/labels mismatch: {table}"
        for row in table:
            assert row[2].startswith("MEASURED (n="), f"expected MEASURED with n=: {row}"

        by_key = {x["key"]: x for x in json.loads(json_out.read_text())["readings"]}
        assert abs(by_key["ticket_lead_mean_h"]["value"] - 3.0) < 0.05, by_key["ticket_lead_mean_h"]
        # Post-close/out-of-window claim on T_UNTOUCHED must NOT pollute wait share (stays 4h/6h = 66.7%, n=2)
        assert by_key["ticket_wait_share_pct"]["n"] == 2, by_key["ticket_wait_share_pct"]
        assert abs(by_key["ticket_wait_share_pct"]["value"] - 66.7) < 0.2, by_key["ticket_wait_share_pct"]
        assert by_key["fresh_read_tickets_filed"]["value"] == 1, by_key["fresh_read_tickets_filed"]
        assert abs(by_key["pipeline_commit_to_main_median_min"]["value"] - 6.0) < 0.05, by_key["pipeline_commit_to_main_median_min"]
        assert abs(by_key["minor_mod_active_lock_to_walk_median_h"]["value"] - 17.0) < 0.2, by_key["minor_mod_active_lock_to_walk_median_h"]
        assert by_key["pass_refusals"]["value"] == 2, by_key["pass_refusals"]
        assert by_key["failure_tickets_filed"]["value"] == 7, by_key["failure_tickets_filed"]


def t_missing_source_reports_could_not_look_never_zero() -> None:
    now_ts = 1796176800.0
    # Case A: completely absent sources
    with tempfile.TemporaryDirectory() as td:
        empty_repo = Path(td) / "no_repo"
        empty_data = Path(td) / "no_data"
        empty_repo.mkdir()
        empty_data.mkdir()
        json_out = Path(td) / "out.json"
        r = _run_cli(
            [
                "--repo", str(empty_repo), "--data-root", str(empty_data),
                "--days", "7", "--until", _iso(now_ts), "--json", str(json_out),
            ]
        )
        assert r.returncode == 0, f"cli should still print table on missing sources: {r.stderr}"
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        rows = {row["key"]: row for row in payload["readings"]}
        for key in EXPECTED_READING_KEYS:
            assert rows[key]["status"] == "could not look", f"{key} should be could not look, got {rows[key]}"
            assert rows[key]["value"] is None, f"{key} must never report 0 when could not look: {rows[key]}"
            assert rows[key]["reason"], f"{key} must explain why it could not look"
        table = _parse_table_rows(r.stdout)
        assert len(table) == 7
        for cols in table:
            assert cols[1] == "could not look", f"value column must say 'could not look', never 0: {cols}"
            assert cols[2].startswith("could not look:"), f"status column must state reason: {cols}"

    # Case B: malformed ledger shard (LedgerError), malformed refusals.jsonl (non-dict + bad ts + torn line),
    # empty ticks.jsonl, and corrupt stage_record*.json must NEVER crash or collapse to 0!
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        # Torn JSON line in ledger shard -> triggers rimflow_model.LedgerError
        with open(repo / "infrastructure" / "state" / "ledger" / "events" / "BENCH.jsonl", "a", encoding="utf-8") as fh:
            fh.write("{torn json line\n")
        # Valid unrelated refusal line + malformed maturation_advance refusal line + non-dict JSON
        ref_path = data / "refusal_contract" / "refusals.jsonl"
        ref_path.write_text(
            json.dumps({"at": _iso(now_ts - 3600), "family": "coverage_judge", "kind": "pass"}) + "\n"
            + json.dumps({"at": "not-a-timestamp", "family": "maturation_advance", "kind": "refusal", "record": {"clause": "order"}}) + "\n"
            + "null\n",
            encoding="utf-8",
        )
        # Empty 0-byte ticks.jsonl
        (data / "dispatcher" / "maturation" / "ticks.jsonl").write_text("", encoding="utf-8")

        json_bad = Path(td) / "bad.json"
        r = _run_cli(
            [
                "--repo", str(repo), "--data-root", str(data),
                "--days", "7", "--until", _iso(now_ts), "--json", str(json_bad),
            ]
        )
        assert r.returncode == 0, f"malformed files must not crash CLI: {r.stderr}"
        rows = {row["key"]: row for row in json.loads(json_bad.read_text())["readings"]}
        for k in ("ticket_lead_mean_h", "ticket_wait_share_pct", "fresh_read_tickets_filed", "failure_tickets_filed"):
            assert rows[k]["status"] == "could not look", f"torn ledger must yield could not look for {k}: {rows[k]}"
            assert rows[k]["value"] is None
        assert rows["pass_refusals"]["status"] == "could not look", f"malformed refusals.jsonl must not collapse to 0: {rows['pass_refusals']}"
        assert rows["pass_refusals"]["value"] is None
        assert rows["minor_mod_active_lock_to_walk_median_h"]["status"] == "could not look", f"empty ticks.jsonl must not collapse owner_hold to 0: {rows['minor_mod_active_lock_to_walk_median_h']}"
        assert rows["minor_mod_active_lock_to_walk_median_h"]["value"] is None

    # Case C: corrupt stage_record*.json alongside a valid mod must yield could not look (never silently drop a mod)
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        corrupt_p = repo / "design" / "concepts" / "BrokenMod" / "version" / "stage_record.json"
        corrupt_p.parent.mkdir(parents=True, exist_ok=True)
        corrupt_p.write_text("{not valid json", encoding="utf-8")
        json_c = Path(td) / "corrupt_mod.json"
        r = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(json_c)])
        assert r.returncode == 0, r.stderr
        row_m = {x["key"]: x for x in json.loads(json_c.read_text())["readings"]}["minor_mod_active_lock_to_walk_median_h"]
        assert row_m["status"] == "could not look", f"corrupt stage_record must yield could not look: {row_m}"
        assert row_m["value"] is None


def t_window_flags_days_and_since_filter_records() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        j7 = Path(td) / "w7.json"
        j14 = Path(td) / "w14.json"
        jsince = Path(td) / "wsince.json"
        jdate = Path(td) / "wdate.json"

        assert _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(j7)]).returncode == 0
        assert _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "14", "--until", _iso(now_ts), "--json", str(j14)]).returncode == 0
        since_3d = _iso(now_ts - 3 * 86400 + 3600)
        assert _run_cli(["--repo", str(repo), "--data-root", str(data), "--since", since_3d, "--until", _iso(now_ts), "--json", str(jsince)]).returncode == 0
        # Also test date-only --since YYYY-MM-DD
        since_date = datetime.datetime.fromtimestamp(now_ts - 2 * 86400, datetime.timezone.utc).strftime("%Y-%m-%d")
        assert _run_cli(["--repo", str(repo), "--data-root", str(data), "--since", since_date, "--until", _iso(now_ts), "--json", str(jdate)]).returncode == 0

        d7 = {x["key"]: x for x in json.loads(j7.read_text())["readings"]}
        d14 = {x["key"]: x for x in json.loads(j14.read_text())["readings"]}
        ds = {x["key"]: x for x in json.loads(jsince.read_text())["readings"]}
        dd = {x["key"]: x for x in json.loads(jdate.read_text())["readings"]}

        # Verify ALL 7 readings respond to window bounds:
        # R1: --since (~3d) drops T1 (filed -4d), leaving T2 (2h) + T_UNTOUCHED (3h) -> mean 2.5h, n=2
        assert d7["ticket_lead_mean_h"]["n"] == 3 and abs(d7["ticket_lead_mean_h"]["value"] - 3.0) < 0.05
        assert ds["ticket_lead_mean_h"]["n"] == 2 and abs(ds["ticket_lead_mean_h"]["value"] - 2.5) < 0.05
        # R2: --since (~3d) drops T1 (wait 3h/4h), leaving T2 (wait 1h/2h = 50.0%, n=1); 14d adds T_OLD_BUG (n=3, 4.5/7 = 64.3%)
        assert ds["ticket_wait_share_pct"]["n"] == 1 and abs(ds["ticket_wait_share_pct"]["value"] - 50.0) < 0.2
        assert d14["ticket_wait_share_pct"]["n"] == 3 and abs(d14["ticket_wait_share_pct"]["value"] - 64.3) < 0.2
        # R3: 7d has 1 fresh-read, 14d adds T_OLD_FR -> 2
        assert d7["fresh_read_tickets_filed"]["value"] == 1
        assert d14["fresh_read_tickets_filed"]["value"] == 2
        # R4: 7d has 3 pipe commits (2, 6, 10 -> med 6.0m); 14d adds -10d 50m commit (2, 6, 10, 50 -> med 8.0m); --since 3d drops 2m -> med 8.0m (n=2)
        assert d7["pipeline_commit_to_main_median_min"]["n"] == 3 and abs(d7["pipeline_commit_to_main_median_min"]["value"] - 6.0) < 0.05
        assert d14["pipeline_commit_to_main_median_min"]["n"] == 4 and abs(d14["pipeline_commit_to_main_median_min"]["value"] - 8.0) < 0.05
        assert ds["pipeline_commit_to_main_median_min"]["n"] == 2 and abs(ds["pipeline_commit_to_main_median_min"]["value"] - 8.0) < 0.05
        # R5: 7d has 2 minor mods (14, 20 -> med 17.0h); 14d adds OldMod (14, 20, 48 -> med 20.0h)
        assert d7["minor_mod_active_lock_to_walk_median_h"]["n"] == 2 and abs(d7["minor_mod_active_lock_to_walk_median_h"]["value"] - 17.0) < 0.2
        assert d14["minor_mod_active_lock_to_walk_median_h"]["n"] == 3 and abs(d14["minor_mod_active_lock_to_walk_median_h"]["value"] - 20.0) < 0.2
        # R6: 7d has 2 pass refusals, 14d adds -10d -> 3
        assert d7["pass_refusals"]["value"] == 2
        assert d14["pass_refusals"]["value"] == 3
        # R7: 7d has 7 failure tickets, 14d adds -10d -> 8
        assert d7["failure_tickets_filed"]["value"] == 7
        assert d14["failure_tickets_filed"]["value"] == 8
        # Date-only --since YYYY-MM-DD parsed cleanly and produced MEASURED readings
        assert dd["fresh_read_tickets_filed"]["status"] == "MEASURED"
        assert dd["fresh_read_tickets_filed"]["value"] == 1


def t_json_output_matches_table_readings() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_out = Path(td) / "readings.json"
        r = _run_cli(
            [
                "--repo", str(repo), "--data-root", str(data),
                "--days", "7", "--until", _iso(now_ts), "--json", str(json_out),
            ]
        )
        assert r.returncode == 0, r.stderr
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        table = _parse_table_rows(r.stdout)
        assert len(payload["readings"]) == 7 and len(table) == 7
        for row, cols in zip(payload["readings"], table):
            assert cols[0] == row["label"], f"row label mismatch: {cols} vs {row}"
            assert cols[1] == row["display"], f"row value mismatch: {cols} vs {row}"
            expected_status = f"MEASURED (n={row['n']})" if row["status"] == "MEASURED" else f"could not look: {row['reason']}"
            assert cols[2] == expected_status, f"row status/count mismatch: {cols[2]!r} vs {expected_status!r}"
            assert cols[3] == row["target"], f"row target mismatch: {cols} vs {row}"


def t_failure_ticket_classifier_separates_failures_and_samples() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_all = Path(td) / "samples_all.json"
        r = _run_cli(
            [
                "--repo", str(repo), "--data-root", str(data),
                "--days", "7", "--until", _iso(now_ts), "--samples", "20", "--json", str(json_all),
            ]
        )
        assert r.returncode == 0, r.stderr
        row = {x["key"]: x for x in json.loads(json_all.read_text())["readings"]}["failure_tickets_filed"]
        assert row["status"] == "MEASURED"
        assert row["value"] == 7, f"expected 7 failure tickets, got {row}"
        fail_ids = {s["id"] for s in row["details"]["failure_samples"]}
        non_fail_ids = {s["id"] for s in row["details"]["non_failure_samples"]}
        assert fail_ids == {
            "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH",
            "OPS_DISK_FULL_ALARM_ABCD",
            "RIMMANDRAKE_FIX_STALE_CACHE_ENTRY",
            "RIMMANDRAKE_CHECK_BRIDGE_PIPE_STATE",
            "RIMMANDRAKE_ADJUST_JETTY_CABLE_DRAW",
            "RIMMANDRAKE_WATCH_MEMORY_THRESHOLD_ALERT",
            "RIMMANDRAKE_SLOW_TAR_FIRE_FROM_WALK",
        }, f"unexpected failure set: {fail_ids}"
        for expected_excl in (
            "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES",
            "RIMMANDRAKE_ADD_LADDER_WEIGHT_LIMIT",
            "RIMMANDRAKE_AUTOBUILD_DEMOMOD_FIVE_BARS",
            "RIMMANDRAKE_READ_ACCOUNT_PLAN_AFTER_RESET",
            "RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_1122334455_BLIND",
            "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET",
            "RIMMANDRAKE_DESIGN_NEW_WEATHER_PROPOSAL",
            "RIMMANDRAKE_NOTE_WEEKLY_RESET_TIME",
            "RIMMANDRAKE_REVIEW_STYLE_GUIDE_TEXT",
        ):
            assert expected_excl in non_fail_ids, f"missing non-failure {expected_excl} in {non_fail_ids}"
        assert "Sample tickets: failure that happened" in r.stdout
        assert "Sample tickets: not a failure" in r.stdout

        # Also exercise sample truncation (--samples 3 on 7 failures / 10 non-failures)
        json_trunc = Path(td) / "samples_3.json"
        r3 = _run_cli(
            [
                "--repo", str(repo), "--data-root", str(data),
                "--days", "7", "--until", _iso(now_ts), "--samples", "3", "--json", str(json_trunc),
            ]
        )
        assert r3.returncode == 0, r3.stderr
        row3 = {x["key"]: x for x in json.loads(json_trunc.read_text())["readings"]}["failure_tickets_filed"]
        assert len(row3["details"]["failure_samples"]) == 3
        assert len(row3["details"]["non_failure_samples"]) == 3


def t_minor_mod_active_time_subtracts_owner_hold() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_out = Path(td) / "mod.json"
        r = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(json_out)])
        assert r.returncode == 0, r.stderr
        row = {x["key"]: x for x in json.loads(json_out.read_text())["readings"]}["minor_mod_active_lock_to_walk_median_h"]
        assert row["status"] == "MEASURED"
        assert row["n"] == 2, f"0.1.0 and old 0.2.0 must be excluded, leaving 2 minor versions: {row}"
        assert abs(row["value"] - 17.0) < 0.2, f"expected ~17.0h median active time, got {row}"
        versions = {v["mod"] + "@" + v["version"]: v for v in row["details"]["versions"]}
        assert "AlphaMod@0.1.0" not in versions
        assert "OldMod@0.2.0" not in versions
        assert abs(versions["AlphaMod@0.2.0"]["owner_hold_h"] - 4.0) < 0.1
        assert abs(versions["BetaMod@0.2.0"]["owner_hold_h"] - 10.0) < 0.1

        # Non-overlapping ticks.jsonl (only ticks from 30 days ago) must yield could not look, never silent owner_hold=0
        _write_jsonl(
            data / "dispatcher" / "maturation" / "ticks.jsonl",
            [{"at": now_ts - 30 * 86400, "decisions": {"AlphaMod": ["live", 0]}}],
        )
        json_no_overlap = Path(td) / "mod_no_overlap.json"
        r_no = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(json_no_overlap)])
        assert r_no.returncode == 0, r_no.stderr
        row_no = {x["key"]: x for x in json.loads(json_no_overlap.read_text())["readings"]}["minor_mod_active_lock_to_walk_median_h"]
        assert row_no["status"] == "could not look", f"non-overlapping ticks must report could not look: {row_no}"
        assert row_no["value"] is None

        # Remove ticks.jsonl -> must report could not look
        (data / "dispatcher" / "maturation" / "ticks.jsonl").unlink()
        json_out2 = Path(td) / "mod_noticks.json"
        r2 = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(json_out2)])
        assert r2.returncode == 0, r2.stderr
        row2 = {x["key"]: x for x in json.loads(json_out2.read_text())["readings"]}["minor_mod_active_lock_to_walk_median_h"]
        assert row2["status"] == "could not look", f"missing ticks.jsonl must report could not look: {row2}"
        assert row2["value"] is None


def t_read_only_leaves_records_untouched() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)

        def snapshot(base: Path) -> dict[str, tuple[int, int]]:
            snap = {}
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    st = p.stat()
                    snap[str(p.relative_to(base))] = (st.st_size, st.st_mtime_ns)
            return snap

        before_repo = snapshot(repo)
        before_data = snapshot(data)
        r = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts)])
        assert r.returncode == 0, r.stderr
        assert snapshot(repo) == before_repo, "efficiency_readings.py modified files inside repo"
        assert snapshot(data) == before_data, "efficiency_readings.py modified files inside data_root"


def main() -> int:
    tests = [
        t_all_seven_readings_present,
        t_missing_source_reports_could_not_look_never_zero,
        t_window_flags_days_and_since_filter_records,
        t_json_output_matches_table_readings,
        t_failure_ticket_classifier_separates_failures_and_samples,
        t_minor_mod_active_time_subtracts_owner_hold,
        t_read_only_leaves_records_untouched,
    ]
    for fn in tests:
        fn()
        print(f"ok   {fn.__name__}")
    print(f"PASS: {len(tests)} of {len(tests)} efficiency_readings tests green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
