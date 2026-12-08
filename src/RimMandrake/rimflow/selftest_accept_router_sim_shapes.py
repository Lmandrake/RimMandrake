#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES.

Runs router_day.py (the real lane, router, climb, journal and hand-off code against a fake clock, machines and
accounts) through the scenarios of the ticket, with router.binds on and off. Never touches live state.
"""
import os
import subprocess
import sys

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


def all_present_cases_still_pass():
    """Every scenario of the day simulation ends with its tickets handled and no duplicate start."""
    for name, binds in (("ordinary", True), ("gemini_down", True), ("account_line", False),
                        ("climb_once", False), ("climb_once", True), ("bundle_member_fails", False),
                        ("bundle_member_fails", True), ("bundle_lead_fails", True)):
        d, r = run_case(name, binds)
        assert r["duplicate_starts"] == 0, (name, binds, r["duplicate_starts"])
        assert r["jobs_started"] >= 1, (name, binds)


def bound_day_has_no_duplicate_start():
    d, r = run_case("ordinary", True)
    assert r["duplicate_starts"] == 0 and r["jobs_started"] > 5, r


def stuck_gemini_job_climbs_in_the_sim():
    d, r = run_case("climb_once", True)
    assert r["failed"] == 1 and r["landed_after_a_climb"] == 1, r
    d, r = run_case("climb_top", True)
    routes = sorted({"%s/%s" % (x["provider"], x["model"]) for x in d.all_runs})
    assert len(d.all_runs) == 3 and any(x.startswith("claude") for x in routes), routes


def finished_work_wakes_nobody():
    """A day in which every run lands writes no record that goes to the Conductor or the user."""
    d, r = run_case("account_line", False)
    assert r["conductor_bound_records"] == 0 and r["conductor_lines"] == 0, r


def two_settings_compare():
    _, a = run_case("climb_once", False)
    _, b = run_case("climb_once", True)
    assert a["jobs_started"] == b["jobs_started"] == 2
    assert b["landed_after_a_climb"] == 1 and a["landed_after_a_climb"] == 0, (a, b)


def bound_burst_respects_gemini_slots():
    """Twelve waiting Gemini tickets, router.binds on: no more Gemini jobs run at once than the lane's own cap
    (codex_lane.GEMINI_MAX_LIVE: its memory limit). The old path stops at the cap; the bound path must too."""
    for binds in (False, True):
        d, r = run_case("burst", binds)
        assert r["max_live_gemini"] <= RD.CL.GEMINI_MAX_LIVE, (binds, r["max_live_gemini"])
        assert r["duplicate_starts"] == 0


def sim_writes_no_live_state():
    tmp = os.path.realpath(RD._TMP)
    for k in ("RM_LIST_DISPATCH_DIR", "RM_DISPATCHER_STATE", "RM_HANDOFF_JOURNAL", "RM_ROUTE_JOURNAL", "RM_CONTROL_DB",
              "RM_CONDUCTOR_LOG"):
        assert os.path.realpath(os.environ[k]).startswith(tmp), (k, os.environ[k])


def copy_matches_live_reading():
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


SCENARIOS = [all_present_cases_still_pass, bound_day_has_no_duplicate_start, stuck_gemini_job_climbs_in_the_sim,
             finished_work_wakes_nobody, two_settings_compare, bound_burst_respects_gemini_slots,
             sim_writes_no_live_state, copy_matches_live_reading]


def main():
    failed = 0
    for fn in SCENARIOS:
        try:
            fn()
            print("ok   %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001 - report every scenario
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, str(exc)[:500]))
    print("%d of %d router-simulation scenarios passed" % (len(SCENARIOS) - failed, len(SCENARIOS)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
