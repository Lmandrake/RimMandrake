#!/usr/bin/env python3
"""Tests of the policy simulator (Part 2), written before it. Standard library only.

  python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_sim.py

Each case fixes the rates so that the answer can be counted by hand.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sim as S  # noqa: E402

FAILS = []


def case(name, got, want):
    ok = got == want
    print("%s %s: got %r, want %r" % ("PASS" if ok else "FAIL", name, got, want))
    if not ok:
        FAILS.append(name)


def certain(**kw):
    """Every detector sees every fault it can see; nothing spoils; every fix holds; no new fault."""
    r = S.default_rates()
    r.update(p_spoil=0.0, p_wrong_fix=0.0, restart_per_pass=0.0)
    for k in r["detect"]:
        r["detect"][k] = {kind: (1.0 if v > 0 else 0.0) for kind, v in r["detect"][k].items()}
    r.update(kw)
    return r


def main():
    import random
    # no fault: one full pass decides every bar, under every policy; the look policies also look once
    r = certain(n_faults=0)
    for pol in S.POLICIES:
        out = S.trial(pol, r, random.Random(1))
        case("no fault, %s: scenario runs" % pol, out["scenario_runs"], r["scenarios"])
        case("no fault, %s: every bar decided" % pol, out["decided"], True)

    # two scene-visible faults, present order, a fix voids every scenario: 1 pass + 2 fixes x 1 pass = 3 passes
    r = certain(n_faults=2, mix={"physics": 1.0, "integration": 0.0, "experience": 0.0}, void_share=1.0)
    out = S.trial("present", r, random.Random(1))
    case("present, two faults, full void: scenario runs", out["scenario_runs"], 3 * r["scenarios"])
    case("present, two faults: fix runs", out["fix_runs"], 2)
    # the same faults, batch policy, looks blind to physics: 1 pass finds both, one batch, 1 pass: 2 passes
    r["detect"]["owner"]["physics"] = r["detect"]["judge"]["physics"] = 0.0
    out = S.trial("batch", r, random.Random(1))
    case("batch, two faults: scenario runs", out["scenario_runs"], 2 * r["scenarios"])
    case("batch, two faults: fix runs", out["fix_runs"], 1)
    # three games: the same scenario runs, the wall time of a pass a third (rounded up by scenario)
    o3 = S.trial("batch3", r, random.Random(1))
    case("three games: same scenario runs", o3["scenario_runs"], out["scenario_runs"])
    case("three games: wall time below one game's", o3["wall_minutes"] < out["wall_minutes"], True)

    # an experience fault: no scene sees it; the present order finds it only at the owner's look after a clean pass
    r = certain(n_faults=1, mix={"physics": 0.0, "integration": 0.0, "experience": 1.0}, void_share=1.0)
    out = S.trial("present", r, random.Random(1))
    case("present, one experience fault: scenario runs (pass, look, fix, pass)", out["scenario_runs"], 2 * r["scenarios"])
    out = S.trial("batch", r, random.Random(1))
    case("batch, one experience fault: scenario runs (look, fix, one pass)", out["scenario_runs"], r["scenarios"])

    # kernel first: a physics fault a kernel decides is fixed before any live run
    r = certain(n_faults=3, mix={"physics": 1.0, "integration": 0.0, "experience": 0.0}, void_share=1.0)
    out = S.trial("kernel_first", r, random.Random(1))
    case("kernel first, three physics faults: one live pass", out["scenario_runs"], r["scenarios"])
    case("kernel first: no fault escapes", out["escaped"], 0)

    # a narrow keying: a fix voids one scenario of ten, so the rerun after each fix is one scenario
    r = certain(n_faults=2, mix={"physics": 1.0, "integration": 0.0, "experience": 0.0}, void_share=0.1)
    out = S.trial("present", r, random.Random(1))
    case("present, narrow keying: scenario runs", out["scenario_runs"], r["scenarios"] + 2)

    # determinism: the same seed gives the same spread
    a = S.run("present", S.default_rates(), 50, seed=7)
    b = S.run("present", S.default_rates(), 50, seed=7)
    case("seeded: same result", a == b, True)
    print("test_sim: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
