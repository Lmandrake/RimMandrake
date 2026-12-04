#!/usr/bin/env python3
"""Test-first regression suite for Ignition 0.1.0 start blockers (Order 9).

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


def t_blocker1_preflight_record_and_tick_autoexit():
    pf_path = os.path.join(REPO, "design", "concepts", "Ignition", "version", "preflight.json")
    assert os.path.isfile(pf_path), f"missing {pf_path}"
    pf = json.load(open(pf_path, encoding="utf-8"))
    assert pf.get("mod") == "Ignition" and pf.get("version") == "0.1.0", pf

    ok, why = M.read_preflight_exit(REPO, "Ignition", "0.1.0")
    assert ok is True, f"read_preflight_exit failed: {why!r}"

    # the preflight exit, read on a scratch copy standing at preflight: the live record moves on (Ignition stood at
    # blind_challenge on 2026-12-02, and the move it asked became out of order)
    pre = tempfile.mkdtemp(prefix="ign_pre_")
    try:
        shutil.copytree(os.path.join(REPO, "design", "concepts", "Ignition"),
                        os.path.join(pre, "design", "concepts", "Ignition"))
        rp = os.path.join(pre, "design", "concepts", "Ignition", M.RECORD)
        rec = json.load(open(rp, encoding="utf-8"))
        rec.update(stage="preflight", cycles={})
        with open(rp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        ev = M.evaluate(pre, "Ignition", "offline_build")
    finally:
        shutil.rmtree(pre, ignore_errors=True)
    assert ev["ok"] is True, f"evaluate(offline_build) refused: {ev}"

    # Verify autonomy._route auto-exits preflight -> offline_build instead of blocking
    row = {"mod": "Ignition", "stage": "preflight", "version": "0.1.0", "decision": "not_offline", "why": ""}
    f = {"mod": "Ignition", "stage": "preflight", "version": "0.1.0", "live_units": [], "arrived": {"preflight": 1000}}
    AUT._route(REPO, {}, {}, f, row, "0.1.0", lambda _m: None, lambda _m: None, lambda _m: [])
    assert row.get("decision") == "autoexit" and row.get("exit_to") == "offline_build", row

    # Verify preflight_ignition.py script catches planted spec fault (RED) and passes real files (GREEN)
    script = os.path.join(REPO, "design", "concepts", "Ignition", "version", "preflight_ignition.py")
    assert os.path.isfile(script), f"missing {script}"
    tmp = tempfile.mkdtemp(prefix="ign_pf_")
    try:
        planted_out = os.path.join(tmp, "preflight_planted.json")
        r_plant = subprocess.run(
            [sys.executable, script, "--plant", "--out", planted_out],
            cwd=REPO, capture_output=True, text=True, timeout=60,
        )
        assert r_plant.returncode != 0, f"--plant should exit non-zero, got 0: {r_plant.stdout}"
        pf_bad = json.load(open(planted_out, encoding="utf-8"))
        assert pf_bad.get("verdict") == "refuse", pf_bad
        # Verify read_preflight_exit refuses the planted spec fault (routes to Stage 1, not Stage 3)
        fake_root = os.path.join(tmp, "fake_root")
        vdir = os.path.join(fake_root, "design", "concepts", "Ignition", "version")
        os.makedirs(vdir, exist_ok=True)
        shutil.copy2(planted_out, os.path.join(vdir, "preflight.json"))
        ok_bad, why_bad = M.read_preflight_exit(fake_root, "Ignition", "0.1.0")
        assert ok_bad is False, f"planted spec fault should be refused by read_preflight_exit: {why_bad!r}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS  t_blocker1_preflight_record_and_tick_autoexit")


def t_blocker2_movingdunes_folded_into_biomes_tier_and_list():
    sl_path = os.path.join(REPO, "design", "concepts", "Ignition", "version", "small_list.json")
    tt_path = os.path.join(REPO, "design", "concepts", "Ignition", "version", "test_table.json")
    sl = json.load(open(sl_path, encoding="utf-8"))
    tt = json.load(open(tt_path, encoding="utf-8"))

    assert "mandrake_rm_movingdunes" not in sl["tier"], sl["tier"]
    assert "mandrake_rm_biomes" in sl["tier"], sl["tier"]
    assert "mandrake.rm.movingdunes" not in (sl.get("also") or {}), sl.get("also")
    assert "mandrake.rm.biomes" in (sl.get("also") or {}), sl.get("also")
    assert "mandrake.rm.movingdunes" not in (sl.get("packages") or []), sl.get("packages")
    assert "mandrake.rm.biomes" in (sl.get("packages") or []), sl.get("packages")

    live_tests = [t for t in tt["tests"].values() if t.get("tier")]
    assert len(live_tests) == 19, len(live_tests)
    for t in live_tests:
        assert "mandrake_rm_movingdunes" not in t["tier"], (t["id"], t["tier"])
        assert "mandrake_rm_biomes" in t["tier"], (t["id"], t["tier"])

    # Simulate Archmagi's composed-Biomes install (MovingDunes folded, NOT standalone)
    def rec(pid, name, deps=()):
        return {"packageId": pid, "name": name, "deps": list(deps), "after": [], "before": [], "incompat": []}

    installed = {
        "ludeon.rimworld": rec("ludeon.rimworld", "Core"),
        "ludeon.rimworld.royalty": rec("ludeon.rimworld.royalty", "Royalty"),
        "ludeon.rimworld.ideology": rec("ludeon.rimworld.ideology", "Ideology"),
        "ludeon.rimworld.biotech": rec("ludeon.rimworld.biotech", "Biotech"),
        "ludeon.rimworld.anomaly": rec("ludeon.rimworld.anomaly", "Anomaly"),
        "ludeon.rimworld.odyssey": rec("ludeon.rimworld.odyssey", "Odyssey"),
        "brrainz.harmony": rec("brrainz.harmony", "Harmony"),
        "oskarpotocki.vanillafactionsexpanded.core": rec("oskarpotocki.vanillafactionsexpanded.core", "VEF"),
        "brrainz.rimbridgeserver": rec("brrainz.rimbridgeserver", "RimBridge"),
        "mandrake.rm.gimmesomeslack": rec("mandrake.rm.gimmesomeslack", "GimmeSomeSlack"),
        "mandrake.rm.biomes": rec("mandrake.rm.biomes", "Baroque Biomes",
                                    deps=["oskarpotocki.vanillafactionsexpanded.core"]),
        "mandrake.rm.ignition": rec("mandrake.rm.ignition", "Ignition",
                                      deps=["mandrake.rm.biomes"]),
        "ray1203.simplecamerasetting": rec("ray1203.simplecamerasetting", "SimpleCameraSetting"),
        "void.charactereditor": rec("void.charactereditor", "Character Editor"),
        "owlchemist.cherrypicker": rec("owlchemist.cherrypicker", "Cherry Picker"),   # every list loads it (2026-12-03)
    }
    ordered, missing, refusals = MB.resolve_tier(sl["tier"], installed)
    assert missing == [], f"resolve_tier missing: {missing}"
    assert refusals == [], f"resolve_tier refusals: {refusals}"
    assert "mandrake.rm.biomes" in ordered, ordered
    assert "mandrake.rm.ignition" in ordered, ordered

    want, faults = WS.list_verdict(sl, ordered, missing, refusals)
    assert faults == [], f"walk_stage.list_verdict faults: {faults}"
    assert "mandrake.rm.biomes" in want, want

    fold = {SL.norm(x) for x in BC.folded_ids(os.path.join(REPO, "src"))}
    sl_faults, _ = SL.judge({}, sl.get("also"), ordered, installed, set(installed), fold)
    assert sl_faults == [], f"small_list.judge faults: {sl_faults}"

    # Verify ALL 9 locked bars.md pins are untouched
    bars_md = open(os.path.join(REPO, "design", "concepts", "Ignition", "version", "bars.md"), encoding="utf-8").read()
    pins = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{40})`", bars_md)
    assert len(pins) == 9, len(pins)
    for rel_path, expected_blob in pins:
        cur_blob = subprocess.check_output(
            ["git", "-C", REPO, "hash-object", rel_path], text=True
        ).strip()
        assert cur_blob == expected_blob, f"locked pin moved: {rel_path} {expected_blob} -> {cur_blob}"
    print("PASS  t_blocker2_movingdunes_folded_into_biomes_tier_and_list")


def t_blocker3a_judge_look_scenes_valid_contract():
    jls_path = os.path.join(REPO, "design", "concepts", "Ignition", "version", "judge_look_scenes.json")
    assert os.path.isfile(jls_path), f"missing {jls_path}"
    data = json.load(open(jls_path, encoding="utf-8"))
    scenes = data.get("scenes")
    assert isinstance(scenes, dict) and scenes, data

    locked = set(json.load(open(os.path.join(REPO, "design", "concepts", "Ignition", "version", "locked_bars.json"),
                                encoding="utf-8"))["ids"])
    src_scenes = json.load(open(os.path.join(REPO, "design", "concepts", "Ignition", "scenes.json"),
                                encoding="utf-8"))["scenes"]
    expected_ids = {s["id"] for s in src_scenes}
    assert expected_ids <= set(scenes.keys()), f"missing scenes: {sorted(expected_ids - set(scenes.keys()))}"

    covered_bars = set()
    for sc_name, contract in scenes.items():
        # Exact schema checks from judge_beside.live_look (L2582-2589)
        assert isinstance(contract, dict), sc_name
        bars = contract.get("bars")
        captures = contract.get("captures")
        assert isinstance(bars, list) and bars, f"{sc_name}: empty bars"
        assert all(b in locked for b in bars), f"{sc_name}: unknown bar(s) {set(bars) - locked}"
        covered_bars.update(bars)
        assert isinstance(captures, dict) and captures, f"{sc_name}: empty captures"
        for cname, rect in captures.items():
            assert re.fullmatch(r"[A-Za-z0-9_-]+", cname), f"{sc_name}: bad capture name {cname!r}"
            assert isinstance(rect, list) and len(rect) == 4, f"{sc_name}.{cname}: bad rect {rect!r}"
            assert all(type(n) is int for n in rect), f"{sc_name}.{cname}: non-int rect {rect!r}"
            assert min(rect[:2]) >= 0 and min(rect[2:]) >= 1, f"{sc_name}.{cname}: invalid bounds {rect!r}"
        for sr in contract.get("state_reads") or ():
            assert sr == "map" or sr in captures, f"{sc_name}: state_read {sr!r} not in captures"
    assert covered_bars == locked, f"bars uncovered by judge_look_scenes: {sorted(locked - covered_bars)}"
    print("PASS  t_blocker3a_judge_look_scenes_valid_contract")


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


def t_blocker4_modledger_pilot_ignition_and_no_dup_key():
    cfg_path = os.path.join(REPO, "src", "RimMandrake", "rimflow", "modledger.json")
    cfg, dups = _strict_json_load(cfg_path)
    assert dups == [], f"duplicate JSON keys in modledger.json: {dups}"
    assert "Ignition" in (cfg.get("pilot_mods") or []), cfg.get("pilot_mods")

    evs = ML.read(REPO, "Ignition")
    assert len(evs) > 0, "Ignition mod ledger has no events"

    ok_ready, line = MD.ledger_ready(REPO, "Ignition")
    assert ok_ready is True, f"ledger_ready(Ignition) failed: {line}"
    assert MD.pilot_ledger(REPO, "Ignition") is True, MD.pilot_refusal(REPO, "Ignition")

    # Verify holder_cap gives Ignition stage_ceiling_tokens (250M), not 37.5M
    import control as C
    tmp = tempfile.mkdtemp(prefix="ign_ctrl_")
    old_db = os.environ.get("RM_CONTROL_DB")
    try:
        os.environ["RM_CONTROL_DB"] = os.path.join(tmp, "control.db")
        C.init()
        dcfg = MD.load_cfg()
        row = {"mod": "Ignition", "stage": "offline_build", "decision": "launch",
               "cap": dcfg["cap_tokens"], "stage_tokens": 0}
        kind = MD.launch_kind(dcfg, row, root=REPO)
        assert kind["cap_tokens"] == dcfg["stage_ceiling_tokens"] == 250_000_000, kind
        row2 = dict(row)
        hcap, _hkw = MD.holder_launch(REPO, dcfg, {}, row2, dcfg["cap_tokens"])
        assert hcap == dcfg["stage_ceiling_tokens"] == 250_000_000, (hcap, row2)
        assert row2.get("holder", {}).get("action") == "packet", row2
    finally:
        if old_db is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = old_db
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS  t_blocker4_modledger_pilot_ignition_and_no_dup_key")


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
        t_blocker1_preflight_record_and_tick_autoexit,
        t_blocker2_movingdunes_folded_into_biomes_tier_and_list,
        t_blocker3a_judge_look_scenes_valid_contract,
        t_blocker3b_zero_offline_bars_planted_results_gate,
        t_blocker4_modledger_pilot_ignition_and_no_dup_key,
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
