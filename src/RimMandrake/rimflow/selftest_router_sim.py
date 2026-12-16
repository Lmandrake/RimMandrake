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


def adversarial_scenarios():
    """Each distinct (batch, pickup position) once: named pairs first, then seeded draws; a repeat adds no coverage."""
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
    seen, unique = set(), []
    for seed, batch, arrival in pairs + generated:
        events = [[0, "file", {"item": "a"}], [0, "plan", {"item": "a"}]]
        actions = list(batch)
        actions.insert(arrival, ("pickup", {"item": "a", "host": S.STEVE}))
        events.extend([1, action, data] for action, data in actions)
        key = json.dumps(events, sort_keys=True)
        if key not in seen:
            seen.add(key)
            unique.append((seed, batch, arrival, events))
    return unique


def t_adversarial_scenarios_are_distinct():
    scenarios = adversarial_scenarios()
    keys = [json.dumps(events, sort_keys=True) for *_, events in scenarios]
    check.assertEqual(len(keys), len(set(keys)))
    check.assertEqual(len(keys), 792)  # 330 pairs x 3 pickups + 512 seeds = 842 drawn, 50 repeats


def t_adversarial_events_are_reproducible():
    for seed, batch, arrival, events in adversarial_scenarios():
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

    # Live repo whole_job_room.json, Augur snapshot, and SteveDesktop SSH room/load must never be read.
    with patch.object(S.CL, "saved_status", side_effect=fail_live_read), \
            patch.object(S.LD, "host_load", side_effect=fail_live_read), \
            patch.object(gemini_lane, "desktop_room", side_effect=fail_live_read), \
            patch.object(S.R, "antigravity_reading", side_effect=fail_live_read), \
            patch.object(S.R.AS, "read_codex", side_effect=fail_live_read), \
            patch.object(test_process, "under_test", return_value=False), \
            patch.object(whole_jobs, "read_room", side_effect=fail_live_read):
        sim = S.replay(case["events"], case.get("epoch", S.EPOCH))
    for expected in case["expect"]:
        check.assertIn(expected, sim.trace, sim.trace)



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
        t_adversarial_scenarios_are_distinct, t_adversarial_events_are_reproducible, t_planted_faults_turn_checks_red, t_review_counterexamples, t_recorded_account_passes_calibrate,
        t_simulation_isolates_live_host_state,
    ))
    return not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful()


if __name__ == "__main__":
    raise SystemExit(main())
