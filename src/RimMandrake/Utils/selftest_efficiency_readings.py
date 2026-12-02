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
        (pipe_file, "x = 0\n", -10 * 86400 - 3000, -10 * 86400),  # outside 7d (50 min)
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
    # - T1: non-review bug filed -4d, claimed +3h, closed +4h -> lead=4h, wait=3h (failure: kind=bug)
    # - T2: non-review task filed -2d, claimed +1h, closed +2h -> lead=2h, wait=1h (non-failure feature)
    #   => non-FR lead mean = (4+2)/2 = 3.0h; wait share = (3+1)/(4+2) = 66.7%
    # - T3: OPS_ alarm spawned -1d, still open (failure: F1 prefix)
    # - T4: fresh-read ticket filed -1d, closed +1h (excluded from lead/wait, counted in fresh_read=1)
    # - T5: non-fresh-read RIMMANDRAKE_READ_* owed ticket filed -1d (excluded from fresh_read & failure)
    # - T6: owner-ordered feature filed -1d with ownerSaid (excluded from failure)
    # - T7: old ticket filed -10d, closed -9d (outside 7d window)
    # - T8: fix-verb task filed -1d (failure: F3 fix_verb_id)
    # - T9: observed failure title task filed -1d (failure: F4 observed_failure_text)
    # - T10: routine stage autobuild spawned -1d (excluded from failure)
    ledger_dir = repo / "infrastructure" / "state" / "ledger" / "events"
    t_t1 = now_ts - 4 * 86400
    t_t2 = now_ts - 2 * 86400
    t_d1 = now_ts - 1 * 86400
    t_old = now_ts - 10 * 86400

    bench_events = [
        {"ts": _iso(t_old), "tsn": int(t_old * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_OLD_BUG_OUTSIDE_WINDOW", "kind": "bug", "title": "Old crash"},
        {"ts": _iso(t_old + 3600), "tsn": int((t_old + 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_FIX_OLD_BUG_OUTSIDE_WINDOW"},
        {"ts": _iso(t_t1), "tsn": int(t_t1 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH", "kind": "bug", "title": "Pipe crashes on null"},
        {"ts": _iso(t_t1 + 3 * 3600), "tsn": int((t_t1 + 3 * 3600) * 1e9), "seat": "BENCH", "event": "claim", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH"},
        {"ts": _iso(t_t1 + 4 * 3600), "tsn": int((t_t1 + 4 * 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH"},
        {"ts": _iso(t_t2), "tsn": int(t_t2 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET", "kind": "task", "title": "Add a nice dashboard widget"},
        {"ts": _iso(t_t2 + 1 * 3600), "tsn": int((t_t2 + 1 * 3600) * 1e9), "seat": "BENCH", "event": "start", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET"},
        {"ts": _iso(t_t2 + 2 * 3600), "tsn": int((t_t2 + 2 * 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET"},
        {"ts": _iso(t_d1), "tsn": int(t_d1 * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES", "kind": "task", "title": "Fresh read of a fix: foo.py at aabbccddee", "effect": "cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds aabbccddee foo.py"},
        {"ts": _iso(t_d1 + 3600), "tsn": int((t_d1 + 3600) * 1e9), "seat": "BENCH", "event": "close", "id": "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES"},
        {"ts": _iso(t_d1 + 10), "tsn": int((t_d1 + 10) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_READ_ACCOUNT_PLAN_AFTER_RESET", "kind": "owed", "title": "Read account plan after reset"},
        {"ts": _iso(t_d1 + 20), "tsn": int((t_d1 + 20) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FIX_STALE_CACHE_ENTRY", "kind": "task", "title": "Cache entry never refreshes"},
        {"ts": _iso(t_d1 + 30), "tsn": int((t_d1 + 30) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_CHECK_BRIDGE_PIPE_STATE", "kind": "task", "title": "Bridge throws InvalidCastException on load"},
        {"ts": _iso(t_d1 + 40), "tsn": int((t_d1 + 40) * 1e9), "seat": "BENCH", "event": "file", "id": "RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_1122334455_BLIND", "kind": "task", "title": "Blind review of new machinery: foo.py"},
    ]
    owner_events = [
        {"ts": _iso(t_d1 + 50), "tsn": int((t_d1 + 50) * 1e9), "seat": "OWNER", "event": "file", "id": "RIMMANDRAKE_ADD_LADDER_WEIGHT_LIMIT", "kind": "task", "ownerSaid": "Add a ladder weight limit that crashes heavy pawns", "title": "By his order: ladder breaks under heavy pawn"},
    ]
    runner_events = [
        {"ts": _iso(t_d1 + 60), "tsn": int((t_d1 + 60) * 1e9), "seat": "RUNNER", "event": "spawn", "name": "OPS_DISK_FULL_ALARM_ABCD", "kind": "task", "title": "Ops alarm DISK_FULL: disk over line"},
        {"ts": _iso(t_d1 + 70), "tsn": int((t_d1 + 70) * 1e9), "seat": "RUNNER", "event": "spawn", "name": "RIMMANDRAKE_AUTOBUILD_DEMOMOD_FIVE_BARS", "kind": "task", "title": "DemoMod Stage 3: build 5 bars"},
    ]
    _write_jsonl(ledger_dir / "BENCH.jsonl", bench_events)
    _write_jsonl(ledger_dir / "OWNER.jsonl", owner_events)
    _write_jsonl(ledger_dir / "RUNNER.jsonl", runner_events)

    # 3. Mod version stage records + maturation ticks
    # - AlphaMod 0.1.0: first version (excluded from minor versions)
    # - AlphaMod 0.2.0: locked at -3d, reached his_walk at -2d (clock=24h), 4h owner_hold -> active=20.0h
    # - BetaMod 0.2.0: locked at -2d, fast-forwarded straight to passed at -1d (clock=24h), 10h owner_hold -> active=14.0h
    #   => median active time = (20.0 + 14.0) / 2 = 17.0h
    # - OldMod 0.2.0: reached his_walk at -10d (outside 7d)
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

    # Generate 60s ticks over [-3d, -1d] with 4h owner_hold on AlphaMod and 10h owner_hold on BetaMod
    ticks = []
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


def t_all_seven_readings_present() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        r = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts)])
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
        positions = []
        for label in expected_labels:
            pos = out.find(label)
            assert pos != -1, f"missing reading label {label!r} in output:\n{out}"
            positions.append(pos)
        assert positions == sorted(positions), f"readings out of order: {positions}"
        assert out.count("MEASURED") >= 7, f"expected 7 MEASURED rows:\n{out}"
        assert "3.00 h" in out or "3.0 h" in out, f"expected 3.0 h ticket lead mean:\n{out}"
        assert "66.7%" in out or "67%" in out, f"expected ~66.7% wait share:\n{out}"
        assert "6.0 min" in out or "6.00 min" in out, f"expected 6.0 min pipeline commit median:\n{out}"
        assert "17.0 h" in out or "17.00 h" in out, f"expected 17.0 h minor mod active time:\n{out}"


def t_missing_source_reports_could_not_look_never_zero() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        empty_repo = Path(td) / "no_repo"
        empty_data = Path(td) / "no_data"
        empty_repo.mkdir()
        empty_data.mkdir()
        json_out = Path(td) / "out.json"
        r = _run_cli(
            [
                "--repo",
                str(empty_repo),
                "--data-root",
                str(empty_data),
                "--days",
                "7",
                "--until",
                _iso(now_ts),
                "--json",
                str(json_out),
            ]
        )
        assert r.returncode == 0, f"cli should still print table on missing sources: {r.stderr}"
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        rows = {row["key"]: row for row in payload["readings"]}
        for key in EXPECTED_READING_KEYS:
            assert key in rows, f"missing key {key}"
            assert rows[key]["status"] == "could not look", f"{key} should be could not look, got {rows[key]}"
            assert rows[key]["value"] is None, f"{key} must never report 0 when could not look: {rows[key]}"
            assert rows[key]["reason"], f"{key} must explain why it could not look"
        assert "could not look" in r.stdout
        data_rows = [ln for ln in r.stdout.splitlines() if ln.startswith("| ") and not ln.startswith("| reading ") and not ln.startswith("|---")]
        assert len(data_rows) == 7, f"expected 7 data rows:\n{r.stdout}"
        for ln in data_rows:
            cols = [c.strip() for c in ln.strip("|").split("|")]
            assert cols[1] == "could not look", f"value column must say 'could not look', never 0: {ln}"
            assert cols[2].startswith("could not look:"), f"status column must state reason: {ln}"


def t_window_flags_days_and_since_filter_records() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        j7 = Path(td) / "w7.json"
        j14 = Path(td) / "w14.json"
        jsince = Path(td) / "wsince.json"

        r7 = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "7", "--until", _iso(now_ts), "--json", str(j7)])
        assert r7.returncode == 0, r7.stderr
        r14 = _run_cli(["--repo", str(repo), "--data-root", str(data), "--days", "14", "--until", _iso(now_ts), "--json", str(j14)])
        assert r14.returncode == 0, r14.stderr
        since_3d = _iso(now_ts - 3 * 86400 + 3600)
        rs = _run_cli(["--repo", str(repo), "--data-root", str(data), "--since", since_3d, "--until", _iso(now_ts), "--json", str(jsince)])
        assert rs.returncode == 0, rs.stderr

        d7 = {x["key"]: x for x in json.loads(j7.read_text())["readings"]}
        d14 = {x["key"]: x for x in json.loads(j14.read_text())["readings"]}
        ds = {x["key"]: x for x in json.loads(jsince.read_text())["readings"]}

        # 14d includes the -10d pass refusal (2 -> 3) and -10d failure bug (4 -> 5)
        assert d7["pass_refusals"]["value"] == 2, d7["pass_refusals"]
        assert d14["pass_refusals"]["value"] == 3, d14["pass_refusals"]
        assert d7["failure_tickets_filed"]["value"] == 4, d7["failure_tickets_filed"]
        assert d14["failure_tickets_filed"]["value"] == 5, d14["failure_tickets_filed"]
        # --since (~3d ago) drops T1 (filed -4d), leaving only T2 (lead 2.0h)
        assert abs(ds["ticket_lead_mean_h"]["value"] - 2.0) < 0.05, ds["ticket_lead_mean_h"]
        assert ds["ticket_lead_mean_h"]["n"] == 1, ds["ticket_lead_mean_h"]


def t_json_output_matches_table_readings() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_out = Path(td) / "readings.json"
        r = _run_cli(
            [
                "--repo",
                str(repo),
                "--data-root",
                str(data),
                "--days",
                "7",
                "--until",
                _iso(now_ts),
                "--json",
                str(json_out),
            ]
        )
        assert r.returncode == 0, r.stderr
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        assert len(payload["readings"]) == 7
        for row in payload["readings"]:
            assert row["label"] in r.stdout, f"label missing in table: {row}"
            assert row["display"] in r.stdout, f"display value {row['display']!r} missing in table:\n{r.stdout}"
            assert row["status"] in r.stdout, f"status missing in table: {row}"


def t_failure_ticket_classifier_separates_failures_and_samples() -> None:
    now_ts = 1796176800.0
    with tempfile.TemporaryDirectory() as td:
        repo, data = _build_fixture(Path(td), now_ts)
        json_out = Path(td) / "samples.json"
        r = _run_cli(
            [
                "--repo",
                str(repo),
                "--data-root",
                str(data),
                "--days",
                "7",
                "--until",
                _iso(now_ts),
                "--samples",
                "20",
                "--json",
                str(json_out),
            ]
        )
        assert r.returncode == 0, r.stderr
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        row = {x["key"]: x for x in payload["readings"]}["failure_tickets_filed"]
        assert row["status"] == "MEASURED"
        assert row["value"] == 4, f"expected 4 failure tickets, got {row}"
        fail_ids = {s["id"] for s in row["details"]["failure_samples"]}
        non_fail_ids = {s["id"] for s in row["details"]["non_failure_samples"]}
        assert fail_ids == {
            "RIMMANDRAKE_TRACE_NULL_PIPE_CRASH",
            "OPS_DISK_FULL_ALARM_ABCD",
            "RIMMANDRAKE_FIX_STALE_CACHE_ENTRY",
            "RIMMANDRAKE_CHECK_BRIDGE_PIPE_STATE",
        }, f"unexpected failure set: {fail_ids}"
        assert "RIMMANDRAKE_READ_FIX_AABBCCDDEE_WITH_FRESH_EYES" in non_fail_ids
        assert "RIMMANDRAKE_ADD_LADDER_WEIGHT_LIMIT" in non_fail_ids
        assert "RIMMANDRAKE_AUTOBUILD_DEMOMOD_FIVE_BARS" in non_fail_ids
        assert "RIMMANDRAKE_READ_ACCOUNT_PLAN_AFTER_RESET" in non_fail_ids
        assert "RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_1122334455_BLIND" in non_fail_ids
        assert "RIMMANDRAKE_BUILD_NICE_DASHBOARD_WIDGET" in non_fail_ids
        assert "Sample tickets: failure that happened" in r.stdout
        assert "Sample tickets: not a failure" in r.stdout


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

        # Remove ticks.jsonl -> must report could not look, never silently treat owner_hold as 0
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
