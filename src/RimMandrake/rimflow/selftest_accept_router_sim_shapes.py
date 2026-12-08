#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES
(design/specs/2026-12-07-one-decider/tickets.md).

Runs the real work_router, list_dispatch, codex_lane, detached_helper,
handoff_record, left_open_continue and effort code through router_sim.py
against a fake clock, fake machines, fake meters and fake launchers.
Writes no live state.
"""
import atexit
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")

_TMP = tempfile.mkdtemp(prefix="selftest_accept_router_sim_shapes_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "work_bundles")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")

import router_sim as S  # noqa: E402

FIXTURES = Path(HERE) / "router_sim_cases.json"
ROUTER_SIM = Path(HERE) / "router_sim.py"


def _file_digest(path):
    p = Path(path)
    if not p.exists():
        return None
    if p.is_dir():
        h = hashlib.sha256()
        for child in sorted(p.rglob("*")):
            if child.is_file():
                h.update(str(child.relative_to(p)).encode("utf-8"))
                h.update(child.read_bytes())
        return h.hexdigest()
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _day_scenario():
    """A full simulated day that exercises bound vs unbound routing, holds, idle time, and climb."""
    return {
        "id": "accept-bound-vs-unbound-day",
        "epoch": S.EPOCH,
        "events": [
            [0, "host", {"host": S.ARCH, "gemini": True, "codex": True}],
            [0, "file", {"item": "sonnet-a", "model": "sonnet", "home": "pipeline:alpha"}],
            [0, "file", {"item": "gemini-checked", "provider": "gemini", "kind": "test", "home": "pipeline:beta"}],
            [0, "file", {"item": "codex-a", "provider": "codex", "kind": "test", "home": "pipeline:gamma"}],
            [0, "file", {"item": "held-take", "model": "opus", "home": "pipeline:delta", "desktop_take": True}],
            [0, "tick", {}],
            [1800, "sample", {"pool": "system"}],
            [1800, "sample", {"pool": "codex"}],
            [1800, "tick", {}],
            [3600, "sample", {"pool": "system"}],
            [3600, "sample", {"pool": "codex"}],
            [3600, "finish", {"item": "sonnet-a", "outcome": "landed"}],
            [3600, "finish", {"item": "codex-a", "outcome": "landed"}],
            [3600, "tick", {}],
            [7200, "finish", {"item": "gemini-checked", "outcome": "landed"}],
            [7200, "tick", {}],
        ],
    }


def all_present_cases_still_pass():
    """Every present case in router_sim_cases.json passes with router.binds off."""
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    assert len(cases) >= 56, f"expected at least 56 cases, got {len(cases)}"
    for case in cases:
        sim = S.replay(case["events"], case.get("epoch", S.EPOCH), settings={"router.binds": False})
        for expected in case["expect"]:
            assert expected in sim.trace, f"{case['id']}: missing {expected} in {sim.trace}"


def bound_day_has_no_duplicate_start():
    """A day with router.binds=true has 0 duplicate starts and 0 disagreement between plan and starts."""
    day = _day_scenario()
    sim = S.replay(day["events"], day["epoch"], settings={"router.binds": True})
    readings = S.day_readings(sim)
    assert readings["duplicate_starts"] == 0, readings
    assert readings["plan_disagreements"] == 0, readings
    assert readings["jobs_started"] >= 3, readings
    assert readings["landed_first_start"] >= 3, readings
    assert not sim.violations, sim.violations
    # The Work Desktop take is held by real list_dispatch.lane_hold and never started.
    assert "held-take" not in sim.attempts, sim.attempts


def stuck_gemini_job_climbs_in_the_sim():
    """A Gemini job with a failed check climbs via the real ladder, ends on another route, and records each route."""
    events = [
        [0, "host", {"host": S.ARCH, "gemini": True, "codex": True}],
        [0, "file", {"item": "stuck-gem", "provider": "gemini", "kind": "test", "home": "pipeline:climb_home"}],
        [0, "tick", {}],
        [600, "finish", {"item": "stuck-gem", "outcome": "failed_check"}],
        [601, "tick", {}],
        [1200, "sample", {"pool": "codex"}],
        [1200, "sample", {"pool": "system"}],
        [1200, "finish", {"item": "stuck-gem", "outcome": "failed_check"}],
        [1201, "tick", {}],
        [1800, "finish", {"item": "stuck-gem", "outcome": "landed"}],
    ]
    sim = S.replay(events, S.EPOCH, settings={"router.binds": True})
    tried = sim.tickets["stuck-gem"].get("routes_tried") or []
    assert len(tried) >= 3, f"expected climb to record each route tried, got {tried} (trace={sim.trace})"
    # First route was gemini-4-neon/high -> effort up to xhigh -> another provider on rung 1 (claude or codex).
    assert tried[0].startswith("gemini/"), tried
    assert any(not r.startswith("gemini/") for r in tried), f"expected climb to move to another provider: {tried}"
    readings = S.day_readings(sim)
    assert readings["landed_after_climb"] == 1, readings
    assert readings["duplicate_starts"] == 0, readings
    assert len(sim.attempt_history) >= 3, sim.attempt_history
    assert sim.attempts["stuck-gem"].provider != "Gemini", sim.attempts["stuck-gem"]


def finished_work_wakes_nobody():
    """A landed and closed job writes a real hand-off record routed to nobody and sends 0 records to Conductor."""
    events = [
        [0, "host", {"host": S.ARCH, "gemini": True}],
        [0, "file", {"item": "clean-job", "model": "opus", "home": "pipeline:quiet"}],
        [0, "tick", {}],
        [600, "finish", {"item": "clean-job", "outcome": "landed"}],
    ]
    sim = S.replay(events, S.EPOCH, settings={"router.binds": True})
    assert len(sim.handoff_records) == 1, sim.handoff_records
    rec = sim.handoff_records[0]
    assert rec["to"] == "nobody", rec
    assert rec["route_row"] == "closed-ticket", rec
    assert len(sim.conductor_records) == 0, sim.conductor_records
    readings = S.day_readings(sim)
    assert readings["conductor_records"] == 0, readings
    assert readings["landed_first_start"] == 1, readings

    # Also verify all six end-record outcomes produce real routed hand-off records.
    for idx, outcome in enumerate(("landed", "clone_unlanded", "failed_check", "left_open", "killed_system", "no_end_record")):
        iid = f"end-case-{idx}"
        s2 = S.replay([
            [0, "file", {"item": iid, "model": "opus", "home": f"pipeline:end_{idx}"}],
            [0, "tick", {}],
            [300, "finish", {"item": iid, "outcome": outcome}],
        ], S.EPOCH, settings={"router.binds": True})
        assert len(s2.handoff_records) == 1, (outcome, s2.handoff_records)
        assert s2.handoff_records[0]["to"], (outcome, s2.handoff_records[0])


def two_settings_compare():
    """The `day` command with --set router.binds=true vs false prints two distinct sets of readings."""
    day_path = Path(_TMP) / "compare_day.json"
    day_path.write_text(json.dumps(_day_scenario()), encoding="utf-8")

    env = dict(os.environ, RM_UNDER_SELFTEST="1")
    r_on = subprocess.run(
        [sys.executable, str(ROUTER_SIM), "day", str(day_path), "--set", "router.binds=true"],
        capture_output=True, text=True, env=env, timeout=30,
    )
    r_off = subprocess.run(
        [sys.executable, str(ROUTER_SIM), "day", str(day_path), "--set", "router.binds=false"],
        capture_output=True, text=True, env=env, timeout=30,
    )
    assert r_on.returncode == 0, r_on.stderr or r_on.stdout
    assert r_off.returncode == 0, r_off.stderr or r_off.stdout
    for label in ("jobs_started", "landed_first_start", "landed_after_climb", "failed",
                  "waiting", "idle_machine_hours", "idle_account_hours",
                  "conductor_records", "duplicate_starts"):
        assert label in r_on.stdout, f"missing {label} in day output:\n{r_on.stdout}"
        assert label in r_off.stdout, f"missing {label} in day output:\n{r_off.stdout}"
    assert r_on.stdout != r_off.stdout, f"expected different readings for binds=true vs false:\n{r_on.stdout}"

    j_on = json.loads(subprocess.check_output(
        [sys.executable, str(ROUTER_SIM), "day", str(day_path), "--set", "router.binds=true", "--json"],
        text=True, env=env, timeout=30,
    ))
    j_off = json.loads(subprocess.check_output(
        [sys.executable, str(ROUTER_SIM), "day", str(day_path), "--set", "router.binds=false", "--json"],
        text=True, env=env, timeout=30,
    ))
    assert j_on["duplicate_starts"] == 0, j_on
    assert j_on["plan_disagreements"] == 0, j_on
    assert (j_on["plan_disagreements"] != j_off["plan_disagreements"]
            or j_on["jobs_started"] != j_off["jobs_started"]
            or j_on["idle_machine_hours"] != j_off["idle_machine_hours"]
            or j_on["waiting"] != j_off["waiting"]), (j_on, j_off)


def sim_writes_no_live_state():
    """After a run, the live ledger, control store and Conductor log are unchanged."""
    ledger_dir = Path(REPO) / "infrastructure" / "state" / "ledger"
    cond_log = Path(os.environ["RM_CONDUCTOR_LOG"])
    handoff_journal = Path(os.environ["RM_HANDOFF_JOURNAL"])
    cond_log.write_text("sentinel conductor log\n", encoding="utf-8")
    handoff_journal.write_text("", encoding="utf-8")

    before_ledger = _file_digest(ledger_dir)
    before_cond = _file_digest(cond_log)
    before_journal = _file_digest(handoff_journal)

    import control as C
    import control_snapshot as SNAP
    import handoff_record as HR

    def forbid(*_a, **_kw):
        raise AssertionError("router_sim attempted a live write or live control store read")

    prev_cfg = S._BASE_CFG
    S._BASE_CFG = None
    try:
        with patch.object(HR, "write", side_effect=forbid), \
                patch.object(HR, "shadow_write", side_effect=forbid), \
                patch.object(C, "route_marks", side_effect=forbid), \
                patch.object(C, "route_marks_enabled", side_effect=forbid), \
                patch.object(C, "read", side_effect=forbid), \
                patch.object(C, "connect", side_effect=forbid), \
                patch.object(SNAP, "use_snapshot", side_effect=forbid), \
                patch.object(S.CL, "desktop_landed", side_effect=forbid):
            day = _day_scenario()
            S.replay(day["events"], day["epoch"], settings={"router.binds": True})
            S.replay(day["events"], day["epoch"], settings={"router.binds": False})
    finally:
        S._BASE_CFG = prev_cfg

    assert _file_digest(ledger_dir) == before_ledger, "live ledger changed"
    assert _file_digest(cond_log) == before_cond, "conductor log changed"
    assert _file_digest(handoff_journal) == before_journal, "handoff journal changed"


def copy_matches_live_reading():
    """Each named copy of logic in router_sim gives the result of the real code on one recorded case."""
    assert hasattr(S, "COPIED_LOGIC") and len(S.COPIED_LOGIC) >= 1, "router_sim must name each copy of logic"
    checks = S.verify_copied_logic()
    checked_names = {c["name"] for c in checks}
    declared_names = {c["name"] for c in S.COPIED_LOGIC}
    assert checked_names == declared_names, f"mismatch between declared copies {declared_names} and checked {checked_names}"
    for row in checks:
        assert row["ok"], f"copied logic {row['name']} diverged from real code: {row}"


def main():
    scenarios = (
        all_present_cases_still_pass,
        bound_day_has_no_duplicate_start,
        stuck_gemini_job_climbs_in_the_sim,
        finished_work_wakes_nobody,
        two_settings_compare,
        sim_writes_no_live_state,
        copy_matches_live_reading,
    )
    failed = 0
    try:
        for fn in scenarios:
            try:
                fn()
                print(f"PASS {fn.__name__}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}")
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
