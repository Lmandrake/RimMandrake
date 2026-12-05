#!/usr/bin/env python3
"""Part 2, the policy simulator of in-game acceptance (Stage 6): one mod version with N hidden faults, four detectors
(an offline kernel simulation, a scripted scene pass, a look by a judge agent, a look by the owner), fixes that void
checks by a keying share, and four policies. Standard library only. No game, no model.

  python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/sim.py [--trials 1000] [--seed 20261205] [--out FILE.json]

Every rate is in default_rates() with its source: MEASURED (read from a named Ignition record), or GUESS (no record
gives it; the sweep moves it over its range). Spend is weighted tokens (weighted_v2), never dollars.

Policies:
  present       the present order: a full pass, then the judge's look; one fix; the checks that the fix voids run
                again; when nothing is known open, the owner's look (his walk); repeat.
  batch         looks first (owner and judge, on the first build), every known fault fixed as one batch, then one pass
                of what is owed; a pass that finds faults gives one more batch and one more pass of what it voids;
                a batch that fixed an experience fault is looked at again.
  batch3        batch, with the passes spread over three games at once (game minutes include each game's restart;
                wall minutes are the longest game's).
  kernel_first  an offline kernel simulation of each scenario's claims first; the faults that a kernel decides are
                fixed offline as one batch; then batch.
"""
import argparse
import json
import math
import os
import random
import statistics
import sys

KINDS = ("physics", "integration", "experience")
POLICIES = ("present", "batch", "batch3", "kernel_first")
MAX_LOOPS = 200     # hang guard (danger: a loop that never ends when a rate makes every fix wrong); a trial that meets it
                    # is reported UNMEASURED by name; measured loops per trial are under 30, so 200 is above 10x


def default_rates():
    """The rates, each with its source (SOURCES)."""
    return {
        "scenarios": 10,
        "n_faults": 12,
        "mix": {"physics": 0.67, "integration": 0.17, "experience": 0.16},
        "detect": {
            "scene": {"physics": 0.78, "integration": 0.8, "experience": 0.0},
            "judge": {"physics": 0.2, "integration": 0.1, "experience": 0.5},
            "owner": {"physics": 0.3, "integration": 0.1, "experience": 1.0},
            "kernel": {"physics": 0.7, "integration": 0.0, "experience": 0.5},
        },
        "min_scenario": 5.9, "min_restart": 6.0, "min_judge_look": 5.0, "min_owner_look": 15.0,
        "tok_scenario": 0.24e6, "tok_sitting": 1.0e6, "tok_fix_single": 4.47e6, "tok_batch_base": 3.0e6,
        "tok_batch_per_fault": 1.0e6, "tok_judge_look": 0.5e6, "tok_kernel_per_scenario": 1.0e6,
        "p_spoil": 0.21, "p_wrong_fix": 0.1, "void_share": 1.0, "restart_per_pass": 1.0,
    }


SOURCES = {
    "scenarios": "MEASURED: live_plan.md, 10 dense scenarios decide the 17 stage-6 checks",
    "n_faults": "MEASURED count of mod faults found and fixed from live pass 1 to the walls fix (commit messages "
                "0187fe65, eb9f78f7, aa666b93, d762a805, 5a451250, 169c559a, b7f57b81, c98c4c4f, 7621b0cb, 5893d433): 12; "
                "the hidden count is a GUESS, swept 4 to 20",
    "mix": "MEASURED from those 12: physics a kernel decides 8 (room exchange, ember loft, black regrowth, seedling hide, "
           "breathable clear, black worker, ash eligibility, walls airflow), game integration 2 (FuelAt stuff, wander), "
           "experience 2 (red sky, plume glow)",
    "detect.scene": "MEASURED: scenes found 7 of the 9 physics+integration faults that stood in a pass (passes 1 to 3); "
                    "experience 0 of 2 across 4 passes (visit 1 two passes, visit 2, 17 of 17 PASS with both present)",
    "detect.owner": "MEASURED experience 2 of 2 in one 5-minute look (early look 2026-12-04); physics GUESS (the plume "
                    "that could not leave was a physics fault he saw as glow), swept",
    "detect.judge": "GUESS: no judge looked beside the live game (judge_beside could not reach it, visit 2); blind-round "
                    "looks found 3 mod faults in stages 4-5 (6c55f6e3, 38771ba1, aa666b93 shelter); swept 0.1 to 0.9",
    "detect.kernel": "GUESS: both experience faults were decided offline once named (SkyTests on the real PlumeKernel, "
                     "c98c4c4f; game_rules/fire_smoke_leaves_its_own_inflow, 7621b0cb), and 8 of 12 faults were fixed "
                     "with a kernel test; a kernel written before the fault is named sees fewer; swept 0.3 to 0.9",
    "min_scenario": "MEASURED: visit 2 ran the 10 scenarios 3:22 to 4:21 PM PST (59 min); scene_runs.jsonl gap median "
                    "4.7 min (p25 2.6, p75 8.3, 147 gaps under 20 min)",
    "min_restart": "MEASURED: visit 2 bridge taken 3:16, launched (99 s), first scenario 3:22 PM PST",
    "min_judge_look": "GUESS: captures of a staged scene, no live record",
    "min_owner_look": "MEASURED: his early look took 5 minutes (item note); the walk save build took 9 minutes (visit 2, "
                      "4:46 to 4:55 PM PST)",
    "tok_scenario": "MEASURED: visit 1 driver 4,568,930 weighted over about 22 scenario runs, visit 2 driver 3,562,693 "
                    "over about 15 (run_spend.jsonl, out.json)",
    "tok_sitting": "GUESS: a sitting's fixed part (deploy, rows, summary, save)",
    "tok_fix_single": "MEASURED median of the single-fault runs: route visit-one failures 1,711,455; tame red sky "
                      "4,468,615; show plume grey 2,070,025 + 447,526 + 7,198,772 (out.json)",
    "tok_batch_base": "MEASURED fit: builder repair-batch runs 5.6M to 10.0M weighted for 3 to 8 repairs each (out.json "
                      "of build-ignition-first-version, 12-03 to 12-04)",
    "tok_batch_per_fault": "the same fit",
    "tok_judge_look": "GUESS: a judge_beside packet and verdict",
    "tok_kernel_per_scenario": "GUESS: one kernel case set per scenario's claims (the red-sky SkyTests and the inflow "
                               "game rule were each one part of a 1.7M to 4.5M run)",
    "p_spoil": "MEASURED: scene_runs.jsonl, 34 of 165 unplanted runs APPARATUS FAULT or COULD NOT LOOK",
    "p_wrong_fix": "MEASURED: 1 of about 10 mod fixes was wrong (0187fe65, repaired by its fresh reader at b7f57b81)",
    "void_share": "MEASURED (Part 1): 40 of 40 Ignition commits that changed C# sent 15 to 18 of the checks back under the "
                  "present keying; swept 0.1 to 1.0 for a narrower keying",
    "restart_per_pass": "MEASURED: each pass of 12-04 ran in its own sitting with a restart",
}


def _void(r, fault, rng):
    n = r["scenarios"]
    k = max(1, int(math.ceil(r["void_share"] * n - 1e-9)))
    if k >= n:
        return set(range(n))
    others = [s for s in range(n) if s != fault["home"]]
    return {fault["home"]} | set(rng.sample(others, k - 1))


def _new_fault(r, rng, kind=None):
    if kind is None:
        x, acc = rng.random(), 0.0
        kind = KINDS[-1]
        for k in KINDS:
            acc += r["mix"][k]
            if x < acc:
                kind = k
                break
    return {"kind": kind, "home": rng.randrange(r["scenarios"]), "found": False, "fixed": False}


def trial(policy, r, rng):
    """One mod version under one policy -> counts. The end: every found fault fixed and every scenario decided once since
    the last fix that voided it."""
    faults = [_new_fault(r, rng) for _ in range(r["n_faults"])]
    games = 3 if policy == "batch3" else 1
    c = {"game_minutes": 0.0, "wall_minutes": 0.0, "tokens": 0.0, "scenario_runs": 0, "agent_runs": 0,
         "fix_runs": 0, "passes": 0, "looks_owner": 0, "looks_judge": 0}

    def open_known():
        return [f for f in faults if f["found"] and not f["fixed"]]

    def run_pass(owed):
        if not owed:
            return
        c["passes"] += 1
        c["agent_runs"] += 1
        c["tokens"] += r["tok_sitting"]
        bins = [0.0] * games
        used = min(games, len(owed))
        for i, s in enumerate(sorted(owed)):
            while True:
                c["scenario_runs"] += 1
                c["tokens"] += r["tok_scenario"]
                bins[i % used] += r["min_scenario"]
                if rng.random() >= r["p_spoil"]:
                    break
            for f in faults:
                if not f["fixed"] and not f["found"] and f["home"] == s and rng.random() < r["detect"]["scene"][f["kind"]]:
                    f["found"] = True
        restart = r["min_restart"] * r["restart_per_pass"]
        c["game_minutes"] += sum(bins) + restart * used
        c["wall_minutes"] += max(bins) + restart

    def look(who):
        c["looks_" + who] += 1
        m = r["min_owner_look"] if who == "owner" else r["min_judge_look"]
        c["game_minutes"] += m
        c["wall_minutes"] += m
        if who == "judge":
            c["tokens"] += r["tok_judge_look"]
            c["agent_runs"] += 1
        for f in faults:
            if not f["fixed"] and not f["found"] and rng.random() < r["detect"][who][f["kind"]]:
                f["found"] = True

    def fix(fs, batch):
        c["fix_runs"] += 1
        c["agent_runs"] += 1
        c["tokens"] += (r["tok_batch_base"] + r["tok_batch_per_fault"] * len(fs)) if batch else r["tok_fix_single"]
        voided = set()
        for f in fs:
            f["fixed"] = True
            voided |= _void(r, f, rng)
            if rng.random() < r["p_wrong_fix"]:
                faults.append(_new_fault(r, rng, "physics"))
        return voided

    owed = set(range(r["scenarios"]))
    loops = 0
    if policy == "present":
        owner_done = False
        while True:
            loops += 1
            if loops > MAX_LOOPS:
                return dict(c, decided=False, escaped=None, unmeasured="MAX_LOOPS")
            run_pass(owed)
            owed = set()
            look("judge")
            known = open_known()
            if known:
                owed |= fix([known[0]], batch=False)
                owner_done = False
                continue
            if not owner_done:
                look("owner")
                owner_done = True
                if open_known():
                    continue
            break
    else:
        if policy == "kernel_first":
            c["tokens"] += r["tok_kernel_per_scenario"] * r["scenarios"]
            c["agent_runs"] += 1
            for f in faults:
                if rng.random() < r["detect"]["kernel"][f["kind"]]:
                    f["found"] = True
            known = open_known()
            if known:
                fix(known, batch=True)       # offline: every scenario is still owed, nothing more is voided
        look("owner")
        look("judge")
        while True:
            loops += 1
            if loops > MAX_LOOPS:
                return dict(c, decided=False, escaped=None, unmeasured="MAX_LOOPS")
            known = open_known()
            relook = False
            if known:
                relook = any(f["kind"] == "experience" for f in known)
                owed |= fix(known, batch=True)
            run_pass(owed)
            owed = set()
            if relook:
                look("owner")
                look("judge")
            if open_known():
                continue
            break
    return dict(c, decided=True, escaped=sum(1 for f in faults if not f["fixed"]), unmeasured=None)


def run(policy, r, trials, seed=20261205):
    rng = random.Random("%s:%s" % (seed, policy))
    return [trial(policy, r, random.Random(rng.random())) for _ in range(trials)]


def spread(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]     # noqa: E731
    return {"p10": q(0.10), "median": statistics.median(xs), "p90": q(0.90), "mean": sum(xs) / len(xs)}


KEYS = ("game_minutes", "wall_minutes", "tokens", "scenario_runs", "agent_runs", "fix_runs", "escaped")


def summarise(results):
    return {k: spread([x[k] for x in results]) for k in KEYS} | {
        "unmeasured": sum(1 for x in results if x.get("unmeasured"))}


def _set(r, path, v):
    r = json.loads(json.dumps(r))
    d = r
    parts = path.split(".")
    for p in parts[:-1]:
        d = d[p]
    d[parts[-1]] = v
    return r


SWEEPS = [
    ("detect.judge.experience", [0.1, 0.3, 0.5, 0.7, 0.9]),
    ("detect.kernel.physics", [0.3, 0.5, 0.7, 0.9]),
    ("detect.kernel.experience", [0.0, 0.25, 0.5, 0.75]),
    ("detect.owner.experience", [0.5, 0.75, 1.0]),
    ("detect.owner.physics", [0.1, 0.3, 0.6]),
    ("p_spoil", [0.05, 0.1, 0.21, 0.3]),
    ("n_faults", [4, 8, 12, 20]),
    ("void_share", [0.1, 0.3, 0.6, 1.0]),
    ("tok_kernel_per_scenario", [0.5e6, 1.0e6, 2.0e6, 4.0e6]),
    ("min_judge_look", [2.0, 5.0, 15.0]),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trials", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261205)
    ap.add_argument("--out")
    ap.add_argument("--sweep-trials", type=int, default=1000)
    a = ap.parse_args(argv)
    r = default_rates()
    base = {p: summarise(run(p, r, a.trials, a.seed)) for p in POLICIES}
    sweeps = []
    for path, values in SWEEPS:
        for v in values:
            rr = _set(r, path, v)
            res = {p: summarise(run(p, rr, a.sweep_trials, a.seed)) for p in POLICIES}
            rank_min = sorted(POLICIES, key=lambda p: res[p]["game_minutes"]["median"])
            rank_tok = sorted(POLICIES, key=lambda p: res[p]["tokens"]["median"])
            sweeps.append({"param": path, "value": v, "rank_game_minutes": rank_min, "rank_tokens": rank_tok,
                           "median": {p: {k: res[p][k]["median"] for k in ("game_minutes", "tokens", "escaped")}
                                      for p in POLICIES}})
    out = {"trials": a.trials, "seed": a.seed, "rates": r, "sources": SOURCES, "base": base, "sweeps": sweeps}
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    for p in POLICIES:
        b = base[p]
        print("%-12s game min %6.0f [%4.0f-%4.0f]  wall %6.0f  tokens %5.1fM [%4.1f-%4.1f]  scenario runs %4.0f  agent runs "
              "%3.0f  escaped %.1f" % (p, b["game_minutes"]["median"], b["game_minutes"]["p10"], b["game_minutes"]["p90"],
                                      b["wall_minutes"]["median"], b["tokens"]["median"] / 1e6, b["tokens"]["p10"] / 1e6,
                                      b["tokens"]["p90"] / 1e6, b["scenario_runs"]["median"], b["agent_runs"]["median"],
                                      b["escaped"]["mean"]))
    for s in sweeps:
        print("sweep %s=%s: minutes %s | tokens %s" % (s["param"], s["value"], " < ".join(s["rank_game_minutes"]),
                                                        " < ".join(s["rank_tokens"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
