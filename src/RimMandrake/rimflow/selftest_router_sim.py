#!/usr/bin/env python3
"""Offline promises for the Work Router simulator."""
from collections import Counter
import inspect
import itertools
import json
from pathlib import Path
import random
import unittest
from unittest.mock import patch

import router_sim as S

FIXTURES = Path(__file__).with_name("router_sim_cases.json")
CATALOGUE = Path(__file__).resolve().parents[3] / "design/specs/2026-12-01-work-router/tripped_us.md"
check = unittest.TestCase()


def cases():
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


def t_history_checkpoints_use_real_decisions():
    recorded = cases()
    ids = {c["id"] for c in recorded}
    catalogue_ids = {line.split("|")[1].strip() for line in CATALOGUE.read_text().splitlines()
                     if line.startswith("| ") and not line.startswith(("| Scenario ", "| --- "))}
    check.assertTrue(catalogue_ids <= ids, catalogue_ids - ids)
    check.assertEqual(len(ids), len(recorded))
    for case in recorded:
        with check.subTest(case=case["id"]):
            check.assertTrue(case["source"])
            sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
            for expected in case["expect"]:
                check.assertIn(expected, sim.trace, sim.trace)
            if case["id"] == "load-reset":
                measured = case["observed"]
                check.assertEqual(Counter(row[2] for row in sim.trace if row[1] == "lane"),
                                  {key: measured[key] for key in ("codex_built", "codex_waits")})
            if case["id"] == "wrong-meter":
                check.assertEqual(sim.overspent["system"], 1)
                check.assertEqual(sim.violations, ["a started at or below the true system line"])


def t_event_arrival_and_pickup_are_distinct():
    sim = S.replay([
        [0, "file", {"item": "a"}], [0, "plan", {"item": "a"}],
        [1, "pickup", {"item": "a", "lose_ack": True}],
        [2, "host", {"host": S.STEVE, "up": False}],
        [3, "plan", {"item": "a"}], [4, "host", {"host": S.STEVE, "up": True}],
        [5, "finish", {"item": "a", "outcome": "left_open"}],
        [6, "check_passed", {"item": "a"}], [7, "plan", {"item": "a"}],
    ])
    check.assertEqual([row[2] for row in sim.trace if row[1] == "plan"], ["Claude", "claimed", "closed"])
    check.assertEqual(sim.starts, 1)


    pickup = {"item": "a", "host": S.ARCH, "provider": "Claude", "lose_ack": True}
    no_start = {"item": "a", "attempt": 1, "started": False}
    sim = S.replay([
        [0, "file", {"item": "a"}],
        [1, "pickup", pickup],
        [2, "reconciliation", no_start],
        [3, "pickup", pickup],
        [4, "reconciliation", no_start],
        [5, "pickup", pickup],
    ])
    check.assertEqual(sim.starts, 2, sim.trace)
    check.assertEqual(sim.attempts["a"].id, 2)
    check.assertEqual(sim.attempts["a"].state, "unknown")
    check.assertIn([5, "pickup", "claimed", "a"], sim.trace)


def t_quota_truth_and_observations_are_distinct():
    sim = S.replay([
        [0, "meter", {"pool": "codex", "weekly": 8, "reset": 5}],
        [0, "sample", {"pool": "codex"}], [0, "file", {"item": "a", "kind": "test"}],
        [1, "plan", {"item": "a"}], [5, "plan", {"item": "a"}],
        [6, "sample", {"pool": "codex"}], [6, "plan", {"item": "a"}],
    ])
    check.assertEqual(sim.erased["codex"], 8)
    check.assertEqual([row[2] for row in sim.trace if row[1] == "plan"], ["Codex", "Claude", "Codex"])


def t_stop_checks_each_machine():
    case = next(c for c in cases() if c["id"] == "stop-remote")
    sim = S.replay(case["events"])
    check.assertIn([2, "stop", "COULD NOT LOOK", "a"], sim.trace)
    check.assertIn([4, "stop", "stopped", "a"], sim.trace)
    check.assertEqual(sim.attempts["a"].state, "void")


def t_adversarial_events_are_reproducible():
    orders = [
        ("order", {"item": "a", "provider": "codex"}),
        ("hold", {"scope": "item:a", "on": True}),
        ("pause", {"kind": "plain", "on": True}),
        ("line", {"pool": "system", "leave": 80}),
        ("host", {"host": S.STEVE, "up": False}),
        ("sample", {"pool": "system", "age": 3600, "frame_age": 3600}),
        ("priority", {"item": "a", "priority": -1}),
        ("stop", {"item": "a", "mode": "at_easy_spot", "end": True}),
        ("burn", {"pool": "codex", "rate": 0.6}),
        ("hold", {"scope": "pipe", "on": True}),
        ("host", {"host": S.STEVE, "account": "lukas"}),
    ]
    pairs = [(f"pair-{i}-{pickup}", pair, pickup)
             for i, pair in enumerate(itertools.permutations(orders, 2)) for pickup in range(3)]
    generated = []
    for seed in range(512):
        rng = random.Random(seed)
        batch = rng.sample(orders, rng.randint(2, len(orders)))
        generated.append((seed, batch, rng.randint(0, len(batch))))
    for seed, batch, arrival in pairs + generated:
        events = [[0, "file", {"item": "a"}], [0, "plan", {"item": "a"}]]
        actions = list(batch)
        actions.insert(arrival, ("pickup", {"item": "a", "host": S.STEVE}))
        events.extend([1, action, data] for action, data in actions)
        with check.subTest(seed=seed, events=events):
            sim = S.replay(events)
            check.assertFalse(sim.violations, sim.trace)
            earlier = batch[:arrival]
            always_blocks = any(action in ("order", "hold", "pause", "stop")
                                or (action == "host" and data.get("up") is False)
                                for action, data in earlier)
            changed_login = any(action == "host" and data.get("account") == "lukas" for action, data in earlier)
            weekly_blocks = any(action in ("line", "sample") for action, _ in earlier) and not changed_login
            check.assertEqual(sim.starts, int(not (always_blocks or weekly_blocks)), sim.trace)
            check.assertEqual(sim.trace, S.replay(events).trace)


def t_planted_faults_turn_checks_red():
    by_id = {c["id"]: c for c in cases()}
    mutants = [
        ("provider-pickup", S.SC, "ordered_park",
         "if not want or want == who:", "if True:"),
        ("codex-line", S.R, "codex_block",
         'if meter["left"] <= meter["line"]:', "if False:"),
        ("codex-stale", S.R, "codex_reading",
         '    if stale or not reading.get("ok") or (number(reset) and reset <= now):',
         '    stale = False\n    if not reading.get("ok") or (number(reset) and reset <= now):'),
        ("stop-remote", S.C, "host_stops",
         "if env.get(run_host.STOP_HERE):", "if True:"),
    ]
    for case_id, module, name, original, replacement in mutants:
        function = getattr(module, name)
        source = inspect.getsource(function)
        check.assertEqual(source.count(original), 1, f"mutation seam moved: {case_id}")
        functions = {}
        exec(compile(source.replace(original, replacement, 1), f"<router mutant {case_id}>", "exec"), vars(module), functions)
        case = by_id[case_id]
        with check.subTest(mutant=case_id), patch.object(module, name, functions[name]):
            sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
            check.assertTrue(any(row not in sim.trace for row in case["expect"]), sim.trace)


def t_recorded_account_passes_calibrate():
    packet = json.loads(FIXTURES.with_name("router_sim_dec1.json").read_text(encoding="utf-8"))
    outcomes = Counter()
    for row, actual in S.account_replay(packet):
        with check.subTest(at=row["at"], rev=row["rev"]):
            expected = row["recorded"]
            if "tested_correction" in row:
                check.assertEqual(actual, dict(expected, **row["tested_correction"]))
                outcomes["corrected"] += 1
            elif actual == expected:
                outcomes["matched"] += 1
            else:
                check.assertTrue(row.get("context_gap"), (expected, actual))
                check.assertEqual(actual, dict(expected, do="soft"))
                outcomes["unreconstructed"] += 1
    check.assertEqual(sum(outcomes.values()), 152)
    check.assertEqual(outcomes["corrected"], 8)


def t_review_counterexamples():
    by_id = {c["id"]: c for c in cases()}
    single = by_id["old-receipt"]
    sim = S.replay(single["events"])
    check.assertEqual(sim.starts, 2)
    check.assertEqual(sim.attempts["a"].id, 2)
    single = by_id["control-stop-lost-reply"]
    sim = S.replay(single["events"])
    check.assertEqual(sim.starts, 1)
    check.assertIn("COULD NOT LOOK", sim.stop_evidence[-1]["remote"][0])
    check.assertFalse(sim.violations)

    # Recreate the pre-sync provider view, then let the real guard see the updated view.
    late = by_id["late-ledger"]
    events = [event for event in late["events"] if event[1] not in ("sync", "pickup")]
    events.append([1, "pickup", {"item": "a", "host": S.STEVE, "provider": "Claude", "synced": False}])
    sim = S.replay(events)
    check.assertEqual(sim.violations, ["a ordered to codex, started Claude"])
    delayed_hold = S.replay([
        [0, "file", {"item": "a"}],
        [1, "hold", {"scope": "item:a", "on": True, "hosts": [S.ARCH]}],
        [2, "pickup", {"item": "a", "host": S.STEVE, "provider": "Claude"}],
    ])
    check.assertEqual(delayed_hold.violations, ["a started under an unsynced hold"])

    bad = by_id["premature-dependent"]
    with patch.object(S.SC, "check_facts", return_value=None):
        sim = S.replay(bad["events"])
    check.assertNotIn([0, "pickup", "dependency", "a"], sim.trace)
    check.assertEqual(sim.starts, 1)


def t_simulation_isolates_live_host_state():
    import gemini_lane
    import test_process
    import whole_jobs

    case = next(c for c in cases() if c["id"] == "gemini-sonnet-portfolio")
    full_arch_lane = {"items": {f"LIVE_{i}": {"state": "sent", "kind": "gemini"} for i in range(6)}}

    def fail_live_read(*_args, **_kwargs):
        raise AssertionError("router_sim read live host state")

    # Live list_dispatch state.json with full Archmagi Gemini slots must not block simulated Gemini routing.
    with patch.object(S.CL, "saved_status", return_value=full_arch_lane):
        sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
    for expected in case["expect"]:
        check.assertIn(expected, sim.trace, sim.trace)

    # Live repo whole_job_room.json, Augur snapshot, and SteveDesktop SSH room must never be read.
    with patch.object(S.CL, "saved_status", side_effect=fail_live_read), \
            patch.object(gemini_lane, "desktop_room", side_effect=fail_live_read), \
            patch.object(S.R, "antigravity_reading", side_effect=fail_live_read), \
            patch.object(S.R.AS, "read_codex", side_effect=fail_live_read), \
            patch.object(test_process, "under_test", return_value=False), \
            patch.object(whole_jobs, "read_room", side_effect=fail_live_read):
        sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
    for expected in case["expect"]:
        check.assertIn(expected, sim.trace, sim.trace)


def t_sim_runs_the_real_plan_and_lane_code():
    import os
    called = []
    orig_plan = S.R.plan
    orig_lane_hold = S.LD.lane_hold
    orig_ready_bundles = S.LD.ready_bundles
    orig_router_binds = S.LD.router_binds_on
    orig_router_reading = S.LD.router_reading
    orig_decide = S.LD.decide
    orig_codex_plan = S.CL.plan

    def wrap(name, fn):
        def inner(*a, **kw):
            called.append(name)
            return fn(*a, **kw)
        return inner

    events = [
        [0, "host", {"host": S.ARCH, "gemini": True, "codex": True}],
        [0, "file", {"item": "b1", "home": "pipeline:real_lane", "model": "opus"}],
        [0, "file", {"item": "b2", "home": "pipeline:real_lane", "model": "opus"}],
        [0, "file", {"item": "held1", "home": "pipeline:real_lane", "desktop_take": True}],
        [0, "tick", {}],
    ]
    with patch.object(S.R, "plan", side_effect=wrap("plan", orig_plan)), \
            patch.object(S.LD, "lane_hold", side_effect=wrap("lane_hold", orig_lane_hold)), \
            patch.object(S.LD, "ready_bundles", side_effect=wrap("ready_bundles", orig_ready_bundles)), \
            patch.object(S.LD, "router_binds_on", side_effect=wrap("router_binds_on", orig_router_binds)), \
            patch.object(S.LD, "router_reading", side_effect=wrap("router_reading", orig_router_reading)), \
            patch.object(S.LD, "decide", side_effect=wrap("decide", orig_decide)):
        sim = S.replay(events, S.EPOCH, settings={"router.binds": True})

    for name in ("plan", "lane_hold", "ready_bundles", "router_binds_on", "router_reading", "decide"):
        check.assertIn(name, called, f"real production function {name} was not called")
    check.assertEqual(sim.duplicate_starts, 0)
    check.assertEqual(sim.plan_disagreements, 0)
    check.assertNotIn("held1", sim.attempts)
    check.assertIn("b1", sim.attempts)
    check.assertIn("b2", sim.attempts["b1"].members)

    # Unbound mode (router.binds=False) runs the real work_router.plan, codex_lane.plan and list_dispatch.decide.
    unbound_called = []
    with patch.object(S.R, "plan", side_effect=wrap("unbound_plan", orig_plan)), \
            patch.object(S.CL, "plan", side_effect=wrap("codex_plan", orig_codex_plan)), \
            patch.object(S.LD, "decide", side_effect=wrap("unbound_decide", orig_decide)):
        called_len = len(called)
        sim_u = S.replay(events, S.EPOCH, settings={"router.binds": False})
        unbound_called = called[called_len:]
    for name in ("unbound_plan", "codex_plan", "unbound_decide"):
        check.assertIn(name, unbound_called, f"unbound tick did not call {name}")
    check.assertEqual(sim_u.duplicate_starts, 0)

    # Multi-host Claude placement in bound mode: 1 slot on SteveDesktop + 1 slot on Archmagi starts both tickets.
    sim_multi = S.replay([
        [0, "host", {"host": S.ARCH, "slots": 1, "gemini": False, "codex": False}],
        [0, "host", {"host": S.STEVE, "slots": 1, "gemini": False, "codex": False}],
        [0, "file", {"item": "c1", "model": "opus", "home": "pipeline:mh_a"}],
        [0, "file", {"item": "c2", "model": "opus", "home": "pipeline:mh_b"}],
        [0, "tick", {}],
    ], S.EPOCH, settings={"router.binds": True})
    check.assertEqual(sim_multi.starts, 2, sim_multi.trace)
    check.assertEqual({a.host for a in sim_multi.attempts.values()}, {S.ARCH, S.STEVE}, sim_multi.attempts)
    check.assertEqual(sim_multi.plan_disagreements, 0)
    check.assertEqual(sim_multi.duplicate_starts, 0)

    # Simulated SteveDesktop Gemini works even under RM_UNDER_SELFTEST=1.
    with patch.dict(os.environ, {"RM_UNDER_SELFTEST": "1"}):
        sim_sg = S.replay([
            [0, "host", {"host": S.ARCH, "gemini": False, "codex": False, "slots": 0}],
            [0, "host", {"host": S.STEVE, "gemini": True, "codex": False, "slots": 0}],
            [0, "file", {"item": "g_steve", "provider": "gemini", "kind": "test", "home": "pipeline:sg"}],
            [0, "tick", {}],
        ], S.EPOCH, settings={"router.binds": True})
    check.assertEqual(sim_sg.starts, 1, sim_sg.trace)
    check.assertEqual(sim_sg.attempts["g_steve"].host, S.STEVE)
    check.assertEqual(sim_sg.attempts["g_steve"].provider, "Gemini")


def t_sim_end_is_a_real_handoff_record():
    import detached_helper as DH
    import handoff_record as HR

    called = []
    orig_end_raw = DH.end_raw
    orig_route = HR.route

    def wrap_end_raw(*a, **kw):
        called.append("end_raw")
        return orig_end_raw(*a, **kw)

    def wrap_route(*a, **kw):
        called.append("route")
        return orig_route(*a, **kw)

    expected_routes = {
        "landed": ("nobody", "closed-ticket"),
        "clone_unlanded": ("list_effect", "done-open-ticket"),
        "failed_check": ("list_effect", "done-open-ticket"),
        "left_open": ("nobody", "left-open-continues"),
        "killed_system": ("list_dispatch", "killed-system"),
        "no_end_record": ("run_end_class", "no-result"),
    }
    with patch.object(DH, "end_raw", side_effect=wrap_end_raw), \
            patch.object(HR, "route", side_effect=wrap_route):
        for outcome, (exp_to, exp_row) in expected_routes.items():
            sim = S.replay([
                [0, "file", {"item": "x", "model": "opus"}],
                [0, "tick", {}],
                [60, "finish", {"item": "x", "outcome": outcome}],
            ], S.EPOCH, settings={"router.binds": True})
            check.assertEqual(len(sim.handoff_records), 1, (outcome, sim.handoff_records))
            rec = sim.handoff_records[0]
            check.assertEqual(rec["to"], exp_to, (outcome, rec))
            check.assertEqual(rec["route_row"], exp_row, (outcome, rec))
            if outcome == "landed":
                check.assertEqual(len(sim.conductor_records), 0)
            if outcome == "no_end_record":
                check.assertEqual(sim.attempts["x"].state, "unknown")
        # A filing refusal routes to Conductor through the real table and increments conductor_records.
        sim_ref = S.replay([
            [0, "file", {"item": "y", "model": "opus"}],
            [0, "tick", {}],
            [60, "finish", {"item": "y", "outcome": "failed_check", "refused": ["REF_1"]}],
        ], S.EPOCH, settings={"router.binds": True})
        check.assertEqual(sim_ref.handoff_records[0]["to"], "Conductor")
        check.assertEqual(len(sim_ref.conductor_records), 1)
    check.assertIn("end_raw", called)
    check.assertIn("route", called)


def t_sim_climb_is_the_real_ladder():
    import codex_lane as CL
    import left_open_continue as LOC

    called = []
    orig_climb_routed = CL.climb_routed
    orig_climb_for_end = LOC.climb_for_end

    def wrap(name, fn):
        def inner(*a, **kw):
            called.append(name)
            return fn(*a, **kw)
        return inner

    with patch.object(CL, "climb_routed", side_effect=wrap("climb_routed", orig_climb_routed)), \
            patch.object(LOC, "climb_for_end", side_effect=wrap("climb_for_end", orig_climb_for_end)):
        sim = S.replay([
            [0, "host", {"host": S.ARCH, "gemini": True, "codex": True}],
            [0, "file", {"item": "climb-it", "provider": "gemini", "kind": "test"}],
            [0, "tick", {}],
            [60, "finish", {"item": "climb-it", "outcome": "failed_check"}],
            [61, "tick", {}],
            [120, "finish", {"item": "climb-it", "outcome": "failed_check"}],
            [121, "tick", {}],
            [180, "finish", {"item": "climb-it", "outcome": "landed"}],
        ], S.EPOCH, settings={"router.binds": True})
    check.assertIn("climb_routed", called)
    check.assertIn("climb_for_end", called)
    tried = sim.tickets["climb-it"].get("routes_tried") or []
    check.assertGreaterEqual(len(tried), 3, tried)
    check.assertEqual(len(set(tried)), len(tried), f"duplicate route in tried: {tried}")
    check.assertEqual(S.day_readings(sim)["landed_after_climb"], 1)

    # A system kill must NOT climb (stays on the same route with no routes_tried).
    sim_kill = S.replay([
        [0, "host", {"host": S.ARCH, "gemini": True}],
        [0, "file", {"item": "kill-it", "provider": "gemini", "kind": "test"}],
        [0, "tick", {}],
        [60, "finish", {"item": "kill-it", "outcome": "killed_system"}],
    ], S.EPOCH, settings={"router.binds": True})
    check.assertFalse(sim_kill.tickets["kill-it"].get("routes_tried"), sim_kill.tickets["kill-it"])

    # Exhausting the ladder escalates to the simulated Conductor and stops starting the ticket.
    sim_end = S.Simulation(S.EPOCH, settings={"router.binds": True})
    sim_end.host(S.ARCH, gemini=True, codex=True)
    sim_end.file("climb-end", provider="gemini", kind="test", home="pipeline:climb_end")
    escalated = False
    for step in range(20):
        t = step * 100
        sim_end.advance(S.EPOCH + t)
        sim_end.sample("system")
        sim_end.sample("codex")
        sim_end.tick()
        a = sim_end.attempts.get("climb-end")
        if a and a.state in S.LIVE:
            sim_end.advance(S.EPOCH + t + 50)
            sim_end.finish("climb-end", "failed_check")
            if (a.climb_decision or {}).get("act") == "conductor":
                escalated = True
                break
    check.assertTrue(escalated, f"ladder never escalated to Conductor: {sim_end.climb_history}")
    check.assertEqual(len(sim_end.conductor_records), 1, sim_end.conductor_records)
    check.assertEqual(sim_end.conductor_records[0]["to"], "Conductor")
    check.assertTrue(any(row[1] == "climb" and row[2] == "conductor" and row[3] == "climb-end" for row in sim_end.trace))
    starts_at_escalation = sim_end.starts
    sim_end.advance(sim_end.now + 100)
    sim_end.sample("system")
    sim_end.sample("codex")
    sim_end.tick()
    check.assertEqual(sim_end.starts, starts_at_escalation, "escalated ticket must not start again")


def t_day_command_prints_idle_and_waiting():
    import os
    import subprocess
    import sys
    import tempfile

    scenario = {
        "id": "unit-day-idle-wait",
        "epoch": S.EPOCH,
        "events": [
            [0, "host", {"host": S.ARCH, "gemini": True}],
            [0, "file", {"item": "w1", "model": "opus", "home": "pipeline:one"}],
            [0, "file", {"item": "w2", "model": "opus", "home": "pipeline:two", "desktop_take": True}],
            # Wait 3600s before tick so Archmagi + SteveDesktop sit idle for 1.0h while w1 waits.
            [3600, "sample", {"pool": "system"}],
            [3600, "tick", {}],
            [7200, "finish", {"item": "w1", "outcome": "landed"}],
        ],
    }
    with tempfile.TemporaryDirectory(prefix="sim_day_unit_") as td:
        p = Path(td) / "day.json"
        p.write_text(json.dumps(scenario), encoding="utf-8")
        env = dict(os.environ, RM_UNDER_SELFTEST="1")
        out = subprocess.check_output(
            [sys.executable, str(Path(__file__).with_name("router_sim.py")),
             "day", str(p), "--set", "router.binds=true", "--json"],
            text=True, env=env, timeout=30,
        )
        data = json.loads(out)
        check.assertEqual(data["jobs_started"], 1, data)
        check.assertEqual(data["landed_first_start"], 1, data)
        check.assertEqual(data["landed_after_climb"], 0, data)
        check.assertEqual(data["failed"], 0, data)
        check.assertEqual(data["duplicate_starts"], 0, data)
        check.assertEqual(data["conductor_records"], 0, data)
        check.assertGreaterEqual(data["idle_machine_hours"][S.ARCH], 1.0, data)
        check.assertGreaterEqual(data["idle_account_hours"]["system"], 1.0, data)
        check.assertTrue(data["waiting"], data)
        check.assertTrue(data["copied_logic"], data)

        # Text output prints all required fields, and `day all` runs under router.binds=true without crashing.
        text_out = subprocess.check_output(
            [sys.executable, str(Path(__file__).with_name("router_sim.py")),
             "day", str(p), "--set", "router.binds=true"],
            text=True, env=env, timeout=30,
        )
        for label in ("jobs_started:", "landed_first_start:", "landed_after_climb:", "failed:",
                      "waiting:", "idle_machine_hours:", "idle_account_hours:",
                      "conductor_records:", "duplicate_starts:", "copied_logic:"):
            check.assertIn(label, text_out)
        all_bound = S.simulate_day("all", settings={"router.binds": True})
        check.assertEqual(all_bound["duplicate_starts"], 0, all_bound)
        check.assertGreater(all_bound["jobs_started"], 0, all_bound)


def t_sim_never_touches_live_state():
    import control as C
    import control_snapshot as SNAP
    import handoff_record as HR
    import test_process

    def forbid(*_a, **_kw):
        raise AssertionError("simulation touched live state")

    prev_cfg = S._BASE_CFG
    S._BASE_CFG = None
    try:
        with patch.object(HR, "write", side_effect=forbid), \
                patch.object(HR, "shadow_write", side_effect=forbid), \
                patch.object(HR, "ledger_state", side_effect=forbid), \
                patch.object(C, "route_marks", side_effect=forbid), \
                patch.object(C, "route_marks_enabled", side_effect=forbid), \
                patch.object(C, "read", side_effect=forbid), \
                patch.object(C, "connect", side_effect=forbid), \
                patch.object(SNAP, "use_snapshot", side_effect=forbid), \
                patch.object(S.CL, "climb_order", side_effect=forbid), \
                patch.object(S.CL, "desktop_landed", side_effect=forbid), \
                patch.object(test_process, "under_test", return_value=False):
            for binds in (True, False):
                sim = S.replay([
                    [0, "host", {"host": S.ARCH, "gemini": True, "codex": True}],
                    [0, "file", {"item": "live-iso", "provider": "gemini", "kind": "test"}],
                    [0, "tick", {}],
                    [60, "finish", {"item": "live-iso", "outcome": "failed_check"}],
                    [61, "tick", {}],
                    [120, "finish", {"item": "live-iso", "outcome": "landed"}],
                ], S.EPOCH, settings={"router.binds": binds})
                check.assertEqual(sim.duplicate_starts, 0)
    finally:
        S._BASE_CFG = prev_cfg


def t_each_copy_of_logic_is_named_and_checked():
    check.assertTrue(hasattr(S, "COPIED_LOGIC") and S.COPIED_LOGIC, "COPIED_LOGIC must be non-empty")
    results = S.verify_copied_logic()
    check.assertEqual({r["name"] for r in results}, {c["name"] for c in S.COPIED_LOGIC})
    for r in results:
        check.assertTrue(r["ok"], f"copied logic check failed: {r}")
    # Plant a divergence in one copy and verify verify_copied_logic catches it (goes red).
    orig_cap = S.Simulation.capacity
    with patch.object(S.Simulation, "capacity", return_value=999):
        bad = S.verify_copied_logic()
    check.assertTrue(any(not r["ok"] for r in bad), f"planted fault in copied logic was not caught: {bad}")
    check.assertIs(S.Simulation.capacity, orig_cap)




class RouterSimCase(unittest.TestCase):
    def __init__(self, fn):
        self._fn = fn
        super().__init__(methodName="runTest")

    def id(self):
        return f"{type(self).__module__}.{type(self).__name__}.{self._fn.__name__}"

    def __str__(self):
        return f"{self._fn.__name__} ({type(self).__name__})"

    def runTest(self):
        global check
        prev = check
        check = self
        try:
            self._fn()
        finally:
            check = prev


def main():
    tests = unittest.TestSuite(RouterSimCase(fn) for fn in (
        t_history_checkpoints_use_real_decisions, t_event_arrival_and_pickup_are_distinct,
        t_quota_truth_and_observations_are_distinct, t_stop_checks_each_machine,
        t_adversarial_events_are_reproducible, t_planted_faults_turn_checks_red, t_review_counterexamples, t_recorded_account_passes_calibrate,
        t_simulation_isolates_live_host_state,
        t_sim_runs_the_real_plan_and_lane_code, t_sim_end_is_a_real_handoff_record,
        t_sim_climb_is_the_real_ladder, t_day_command_prints_idle_and_waiting,
        t_sim_never_touches_live_state, t_each_copy_of_logic_is_named_and_checked,
    ))
    return not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful()


if __name__ == "__main__":
    raise SystemExit(main())
