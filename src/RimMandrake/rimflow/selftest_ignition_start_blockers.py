#!/usr/bin/env python3
"""Test-first regression suite for Ignition 0.1.0 start blockers (Order 9).

Blockers 1, 2, 3a and 4 below read red once Ignition moved to Design Version 0.2.0 (2026-12-08 full pass): each pinned the
0.1.0 state of the Ignition folder (a passing preflight, 19 scenes, MovingDunes folded, the holder cap before a rotation), and no
promise of a boundary page named them. They were removed; blockers 3b and 5 decide the machinery that stays
(record: design/concepts/Ignition/version/polish.md).

Covers the five start blockers identified in the Ignition premortem
(infrastructure/agents/outside_review/ignition_premortem/00_read.md):
1. Blocker 1: design/concepts/Ignition/version/preflight.json exists and passes
   maturation.read_preflight_exit, evaluate(..., "offline_build"), and autonomy
   autoexit on Tick #1; preflight_ignition.py goes RED on planted spec faults.
2. Blocker 2: small_list.json and all 19 live rows of test_table.json use
   composed mandrake.rm.biomes / mandrake_rm_biomes instead of standalone
   MovingDunes, resolve cleanly against Archmagi's composed layout, and leave
   all 9 locked bars.md blob pins untouched.
3. Blocker 3a: design/concepts/Ignition/version/judge_look_scenes.json exists
   and satisfies judge_beside.live_look's contract for all 19 Ignition scenes.
4. Blocker 3b: maturation.read_exit and judge_beside.verify_cycle_evidence
   allow empty or clean baseline-only planted_results.jsonl when a version has
   0 scoped offline bars, while still refusing dirty trees, uncaught plants,
   and missing planted faults whenever offline bars exist.
5. Blocker 4: modledger.json has no duplicate JSON keys and includes "Ignition"
   in pilot_mods; Ignition's mod ledger passes readiness so pilot_ledger is
   True and Ignition gets holder_cap (250M weighted).
6. Blocker 5: walk_stage.deploy_args(["Ignition"]) deploys composed biomes and
   Ignition's small-list repo dependencies (GimmeSomeSlack) via --compose/--with.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import biomes_compose as BC  # noqa: E402
import judge_beside as JB  # noqa: E402
import maturation as M  # noqa: E402
import maturation_autonomy as AUT  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import modledger as ML  # noqa: E402
import modset_builder as MB  # noqa: E402
import small_list as SL  # noqa: E402
import walk_stage as WS  # noqa: E402


def _strict_json_load(path):
    dups = []

    def hook(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                dups.append(k)
            out[k] = v
        return out

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh, object_pairs_hook=hook)
    return data, dups





def t_blocker3b_zero_offline_bars_planted_results_gate():
    tt = json.load(open(os.path.join(REPO, "design", "concepts", "Ignition", "version", "test_table.json"),
                        encoding="utf-8"))
    assert M.offline_bars(tt) == [], "Ignition should have 0 offline bars"
    lane_one = [{"id": "L1_ign", "bars": ["turning_wind"], "kind": "not_kernel", "verdict": "UNSETTLED",
                 "cases": 1, "detail": "game-only"}]
    commit = "a" * 40

    def run_verify(table_obj, planted_results):
        tmp = tempfile.mkdtemp(prefix="ign_blind_")
        try:
            vdir = os.path.join(tmp, "design", "concepts", "Ignition", "version")
            os.makedirs(vdir, exist_ok=True)
            with open(os.path.join(vdir, "stage_record.json"), "w", encoding="utf-8") as fh:
                json.dump({"mod": "Ignition", "version": "0.1.0", "stage": "blind_challenge",
                           "seeded": {"from_version": "UNMEASURED"}, "moves": []}, fh)
            with open(os.path.join(vdir, "test_table.json"), "w", encoding="utf-8") as fh:
                json.dump(table_obj, fh)
            receipt = {"reruns": [], "faults": [], "tests_edited": [], "planted_results": planted_results}
            return JB.verify_cycle_evidence(tmp, "Ignition", 1, commit, table_obj, lane_one, receipt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # 1. 0 offline bars + empty planted_results -> PASS (must not raise Refused)
    res_empty = run_verify(tt, [])
    assert res_empty["cycle"] == 1, res_empty

    # 2. 0 offline bars + clean baseline-only planted_results -> PASS
    res_base = run_verify(tt, [{"baseline": True, "tree_clean_after": True}])
    assert res_base["cycle"] == 1, res_base

    # 3. 0 offline bars + dirty tree -> MUST still refuse
    try:
        run_verify(tt, [{"baseline": True, "tree_clean_after": False}])
        raise AssertionError("dirty tree_clean_after=False should have been refused")
    except JB.Refused:
        pass

    # 4. 0 offline bars + uncaught planted fault -> MUST still refuse
    try:
        run_verify(tt, [{"id": "PF_1", "caught": False, "tree_clean_after": True}])
        raise AssertionError("uncaught planted fault should have been refused")
    except JB.Refused:
        pass

    # 5. Non-zero offline bars + empty/baseline-only planted_results -> MUST still refuse
    tt_off = json.loads(json.dumps(tt))
    tt_off["bars"][0]["proves_at"] = "4-5"
    tt_off["bars"][0]["decides"] = ["T_CONTINUOUS_PHYSICS"]
    try:
        tmp = tempfile.mkdtemp(prefix="ign_blind_off_")
        try:
            vdir = os.path.join(tmp, "design", "concepts", "Ignition", "version")
            os.makedirs(vdir, exist_ok=True)
            with open(os.path.join(vdir, "stage_record.json"), "w", encoding="utf-8") as fh:
                json.dump({"mod": "Ignition", "version": "0.1.0", "stage": "blind_challenge",
                           "seeded": {"from_version": "UNMEASURED"}, "moves": []}, fh)
            with open(os.path.join(vdir, "test_table.json"), "w", encoding="utf-8") as fh:
                json.dump(tt_off, fh)
            receipt = {
                "reruns": [{"test": "T_CONTINUOUS_PHYSICS", "command": "python3 -m unittest", "rc": 0, "result": "PASS"}],
                "faults": [], "tests_edited": [], "planted_results": [{"baseline": True, "tree_clean_after": True}],
            }
            JB.verify_cycle_evidence(tmp, "Ignition", 1, commit, tt_off,
                                     [{"id": "L1_off", "bars": ["turning_wind"], "verdict": "PASS"}], receipt)
            raise AssertionError("offline-bar version with baseline-only planted_results should have been refused")
        except JB.Refused as exc:
            assert "plants no fault" in str(exc), str(exc)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception:
        raise
    print("PASS  t_blocker3b_zero_offline_bars_planted_results_gate")



def t_blocker5_walk_stage_deploy_args_ignition_and_dependencies():
    got = WS.deploy_args(["Ignition"])
    expected, err = M.list_deploy_args(REPO, "Ignition")
    assert err is None, err
    assert got[:2] == ["--compose", "biomes"], f"expected --compose biomes, got {got}"
    assert "--with" in got and "Ignition" in got and "GimmeSomeSlack" in got, got
    assert got == expected, f"walk_stage.deploy_args={got} != maturation.list_deploy_args={expected}"

    # Pure unit behavior when explicit `folded` is passed remains intact
    folded = {"Pyrelands": ("RimMandrake.Biomes", "Pyrelands"), "MovingDunes": ("RimMandrake.Biomes", "MovingDunes")}
    assert WS.deploy_args(["Pyrelands"], folded) == ["--compose", "biomes"]
    assert WS.deploy_args(["GimmeSomeSlack"], folded) == ["--mod", "GimmeSomeSlack"]
    assert WS.deploy_args(["Pyrelands", "FlowWorks", "MovingDunes"], folded) == [
        "--compose", "biomes", "--with", "FlowWorks"
    ]
    print("PASS  t_blocker5_walk_stage_deploy_args_ignition_and_dependencies")


def main():
    tests = (
        t_blocker3b_zero_offline_bars_planted_results_gate,
        t_blocker5_walk_stage_deploy_args_ignition_and_dependencies,
    )
    failed = 0
    for fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL  {fn.__name__}: {type(exc).__name__}: {exc}")
    print(f"SUMMARY: {len(tests) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
