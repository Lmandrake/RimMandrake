#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES.

Runs router_day.py (the real lane, router, climb, journal and hand-off code against a fake clock, machines and
accounts) through the scenarios of the ticket, with router.binds on and off. Never touches live state.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import router_day as RD  # noqa: E402  (it points every state path at a temporary folder first)


_CACHE = {}


def run_case(name, binds):
    """One run of a scenario, kept: a later scenario of this file reads the same run (a day costs minutes)."""
    if (name, binds) not in _CACHE:
        RD.DEFAULT_BINDS[0] = binds
        d = RD.SCENARIOS[name]()
        _CACHE[(name, binds)] = (d, d.readings())
    return _CACHE[(name, binds)]


def t_all_present_cases_still_pass():
    """Every scenario of the day simulation ends with its tickets handled and no duplicate start."""
    for name, binds in (("ordinary", True), ("gemini_down", True), ("account_line", False),
                        ("climb_once", False), ("climb_once", True), ("bundle_member_fails", False),
                        ("bundle_member_fails", True), ("bundle_lead_fails", True)):
        d, r = run_case(name, binds)
        assert r["duplicate_starts"] == 0, (name, binds, r["duplicate_starts"])
        assert r["jobs_started"] >= 1, (name, binds)


def t_bound_day_has_no_duplicate_start():
    d, r = run_case("ordinary", True)
    assert r["duplicate_starts"] == 0 and r["jobs_started"] > 5, r


def t_stuck_gemini_job_climbs_in_the_sim():
    d, r = run_case("climb_once", True)
    assert r["failed"] == 1 and r["landed_after_a_climb"] == 1, r
    d, r = run_case("climb_top", True)
    routes = [(run["provider"], run["model"], run["effort"]) for run in d.all_runs]
    assert len(routes) == len(set(routes)) == 3, routes
    first, retry, final = routes
    assert first[0] == retry[0] == "gemini" and final[0] == "claude", routes
    assert RD.EF.LEVELS.index(retry[2]) > RD.EF.LEVELS.index(first[2]), routes


def t_finished_work_wakes_nobody():
    """A day in which every run lands writes no record that goes to the Conductor or the user."""
    d, r = run_case("account_line", False)
    assert r["conductor_bound_records"] == 0 and r["conductor_lines"] == 0, r


def t_two_settings_compare():
    off, a = run_case("climb_once", False)
    on, b = run_case("climb_once", True)
    assert a["jobs_started"] == b["jobs_started"] == 2
    assert b["landed_after_a_climb"] == 1 and a["landed_after_a_climb"] == 0, (a, b)
    # Day.readings can consult shared simulation journals. Use the snapshots
    # captured when each day finished and exercise the real CLI formatter.
    with patch.object(off, "readings", return_value=a), patch.object(on, "readings", return_value=b), \
            patch.dict(RD.SCENARIOS, {"climb_once": lambda: on if RD.DEFAULT_BINDS[0] else off}):
        for binds, count in (("off", 0), ("on", 1)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                assert RD.main(["day", "climb_once", "--binds", binds, "--quiet"]) == 0
            lines = out.getvalue().splitlines()
            assert lines[0] == "== climb_once (router.binds %s)" % binds, lines
            climb = [line for line in lines if line.startswith("landed after a climb")]
            assert len(climb) == 1 and climb[0].endswith(": %d" % count), lines


def t_bound_burst_respects_gemini_slots():
    """Twelve waiting Gemini tickets, router.binds on: no more Gemini jobs run at once than the lane's own cap
    (ticket_lane.gemini_max_live: its stored capacity). The old path stops at the cap; the bound path must too."""
    for binds in (False, True):
        d, r = run_case("burst", binds)
        assert r["max_live_gemini"] <= RD.CL.CS.setting("ticket_lane.gemini_max_live"), (binds, r["max_live_gemini"])
        assert r["duplicate_starts"] == 0


def t_a_day_leaves_no_record_to_a_receiver_that_reads_none():
    """Every record that a simulated day writes goes to a program that reads it, to nobody or to the Conductor
    by design. A record to a program that reads no inbox sits unsettled, and a day later the Conductor's inbox
    carries "receiver-late" for it (handoff_record.inbox). Read live on 2026-12-08: 9 whole-job ends addressed to
    list_effect, which has no inbox reader."""
    import datetime as dt
    d, r = run_case("climb_once", True)
    readers = {"list_dispatch", "work_router", "Operations", "detached_helper", "Conductor", "owner", "nobody"}
    recs = RD.HR.state(RD.HR.read_events())
    unread = sorted({x["to"] for x in recs.values() if not x["settled"] and x["to"] not in readers
                     and x.get("writer") != "handoff_assess"})
    assert not unread, "records wait for a receiver that reads none: %s" % unread
    later = dt.datetime.fromtimestamp(d.now + 25 * 3600, dt.timezone.utc)
    late = [x for x in RD.HR.inbox("Conductor", now=later) if str(x.get("key", "")).startswith("receiver-late:")]
    assert not late, late


def t_sim_writes_no_live_state():
    tmp = os.path.realpath(RD._TMP)
    for k in ("RM_LIST_DISPATCH_DIR", "RM_DISPATCHER_STATE", "RM_HANDOFF_JOURNAL", "RM_ROUTE_JOURNAL", "RM_CONTROL_DB",
              "RM_CONDUCTOR_LOG"):
        assert os.path.realpath(os.environ[k]).startswith(tmp), (k, os.environ[k])


def t_copy_matches_live_reading():
    """The copies the sim holds, each against a reading of the real code or a fixed live reading."""
    import json
    # 1. the result of a list-first Gemini job: real GL.run returns outcome holds|fails; a routed job's is "done"
    import gemini_lane as GL
    rec = GL.run.__doc__ or ""
    src = open(os.path.join(HERE, "gemini_lane.py"), encoding="utf-8").read()
    assert 'state="whole_returned", outcome=outcome' in src
    wj = open(os.path.join(HERE, "whole_jobs.py"), encoding="utf-8").read()
    assert 'outcome = "done"' in wj      # whole_jobs.run: the routed job's outcome when its runner says ok
    # 2. the route journal line classes of the old path: classify_lane_end agrees with the sim's reading
    oc, _, _ = RD.RJ.classify_lane_end({}, "whole_returned", "x", more={"outcome": "fails"}, result_fields={})
    assert oc == RD.RJ.OUTCOME_FAILED
    oc, _, _ = RD.RJ.classify_lane_end({}, "whole_returned", "x", more={"outcome": "holds"}, result_fields={})
    assert oc == RD.RJ.OUTCOME_LANDED_FIRST
    # 3. the fixed live reading of 2026-12-07 22:55 PST: the five whole-job ends on Archmagi read "ended by: done ... check: holds"
    sample = "run:rm-whole-1;ended by: done; route: gemini/gemini-4-neon/high; check: holds".replace(";ended", "; ended")
    facts = RD.LOC.end_facts(sample)
    assert facts["ended_by"] == "done" and facts["check"] == "holds" and facts["route"] == "gemini/gemini-4-neon/high"


def t_duplicate_starts_counts_finished_overlaps():
    for starts, ends, expected in (
        ((0, 0), (20, 25), 1),
        ((0, 10), (20, 25), 1),
        ((0, 20), (20, 25), 0),
    ):
        d = RD.Day("duplicate_starts")
        first, second = [
            dict(item="TICKET", unit="unit-%d" % n, provider="claude", started=RD.T0 + start * 60)
            for n, start in enumerate(starts)
        ]
        d.all_runs.append(first)
        d.live[first["unit"]] = first
        with patch.object(d, "end_claude"):
            if starts[1] < ends[0]:
                d.all_runs.append(second)
                d.live[second["unit"]] = second
            d.now = RD.T0 + ends[0] * 60
            d.end_run(first, "lands")
            if starts[1] >= ends[0]:
                d.all_runs.append(second)
                d.live[second["unit"]] = second
            d.now = RD.T0 + ends[1] * 60
            d.end_run(second, "lands")
        assert d.readings()["duplicate_starts"] == expected, (starts, ends, expected)


def t_ordinary_honors_binds_off():
    seen = set()

    def tick(d):
        seen.add(d.fx()["router_binds"]())

    with patch.object(RD, "DEFAULT_BINDS", [True]), patch.object(RD.Day, "tick", tick):
        with contextlib.redirect_stdout(io.StringIO()):
            assert RD.main(["day", "ordinary", "--binds", "off"]) == 0
    assert seen == {False}, seen


def t_day_prints_json():
    out = io.StringIO()
    with patch.object(RD.Day, "tick"), contextlib.redirect_stdout(out):
        assert RD.main(["day", "burst", "account_line", "--json"]) == 0
    rows = json.loads(out.getvalue())
    assert [row["scenario"] for row in rows] == ["burst", "account_line"], rows
    assert all(row["jobs_started"] == 0 and row["copies"] == RD.COPIES for row in rows), rows


def t_day_applies_climb_before_first_tick():
    seen = set()

    def tick(d):
        seen.add((d.cfg["codex_lane"]["climb"], d.fx()["enabled"]()))

    with patch.object(RD.Day, "tick", tick), contextlib.redirect_stdout(io.StringIO()):
        assert RD.main(["day", "climb_once", "--set", "climb=off"]) == 0
    assert seen == {(False, False)}, seen


def main():
    failed = 0
    tests = (
        t_all_present_cases_still_pass, t_bound_day_has_no_duplicate_start, t_stuck_gemini_job_climbs_in_the_sim,
        t_finished_work_wakes_nobody, t_two_settings_compare, t_bound_burst_respects_gemini_slots,
        t_a_day_leaves_no_record_to_a_receiver_that_reads_none, t_sim_writes_no_live_state, t_copy_matches_live_reading,
        t_duplicate_starts_counts_finished_overlaps, t_ordinary_honors_binds_off, t_day_prints_json,
        t_day_applies_climb_before_first_tick,
    )
    for fn in tests:
        try:
            fn()
            print("ok   %s" % fn.__name__)
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - report every scenario
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, str(exc)[:500]))
    print("%d of %d router-simulation scenarios passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
