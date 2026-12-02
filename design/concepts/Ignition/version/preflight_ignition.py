#!/usr/bin/env python3
"""Stage 2 preflight program for Ignition 0.1.0 (zero model calls).

Checks Ignition's locked build specification (VERSION.json, locked_bars.json,
bars.md pins, test_table.json, scenes.json, small_list.json, walk_stage.json,
judge_look_scenes.json, built offline simulator tests, and ledger item IDs) and
writes design/concepts/Ignition/version/preflight.json.

Every refusal carries evidence, smallest_fix, and its route (Stage 1 for spec
faults; Stage 3 for unbuilt mod code and test harnesses).

Usage:
    python3 design/concepts/Ignition/version/preflight_ignition.py
    python3 design/concepts/Ignition/version/preflight_ignition.py --plant --out /tmp/pf.json
"""
import argparse
import datetime
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (UTILS, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import biomes_compose as BC  # noqa: E402
import maturation as M  # noqa: E402
import modset_builder as MB  # noqa: E402
import walk_stage as WS  # noqa: E402

CONCEPT = os.path.join(REPO, "design", "concepts", "Ignition")
VERSION_DIR = os.path.join(CONCEPT, "version")
VALID_STAGES = ("2", "4-5", "6", "8")
STAGE_ORDER = {s: i for i, s in enumerate(VALID_STAGES)}


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run_preflight(plant=False):
    t0 = time.time()
    ver = _load(os.path.join(VERSION_DIR, "VERSION.json"))
    locked = _load(os.path.join(VERSION_DIR, "locked_bars.json"))
    table = _load(os.path.join(VERSION_DIR, "test_table.json"))
    scenes = _load(os.path.join(CONCEPT, "scenes.json"))
    small_list = _load(os.path.join(VERSION_DIR, "small_list.json"))
    jls_path = os.path.join(VERSION_DIR, "judge_look_scenes.json")
    jls = _load(jls_path) if os.path.isfile(jls_path) else None

    if plant:
        # Plant concrete Stage 1 spec faults to verify preflight catches them and routes to Stage 1
        table["bars"][0]["decides"] = list(table["bars"][0]["decides"]) + ["T_PLANTED_MISSING_TEST"]
        small_list["tier"] = "mods__mandrake_rm_ignition__mandrake_rm_movingdunes"

    checks = []

    def record(cid, what, refusals, evidence="", smallest_fix=None, route=None, elapsed=0.0):
        checks.append({
            "id": cid,
            "what": what,
            "verdict": "pass" if not refusals else "refuse",
            "refusals": refusals,
            "evidence": evidence,
            "smallest_fix": smallest_fix if refusals else None,
            "route": route if refusals else None,
            "seconds": round(elapsed, 3),
        })

    # C0: Design Version locked and table agrees
    ts = time.time()
    r0 = []
    if ver.get("state") != "locked":
        r0.append(f"VERSION.json state is {ver.get('state')!r}, not 'locked'")
    if str(table.get("version")) != str(ver.get("version")):
        r0.append(f"test_table.json version {table.get('version')!r} != VERSION.json {ver.get('version')!r}")
    record("C0_version_locked",
           "the Design Version is locked, and the test table is for it",
           r0, f"VERSION.json {ver.get('version')}, state {ver.get('state')}",
           "lock VERSION.json and match test_table.json version", "Stage 1", time.time() - ts)

    # C1: Bars complete against locked_bars.json
    ts = time.time()
    lk_ids = list(locked.get("ids") or [])
    tb_ids = [b["id"] for b in table.get("bars") or []]
    r1 = []
    if len(tb_ids) != len(set(tb_ids)):
        r1.append("duplicate bar ids in test_table.json")
    if set(tb_ids) != set(lk_ids):
        r1.append(f"missing={sorted(set(lk_ids) - set(tb_ids))}, extra={sorted(set(tb_ids) - set(lk_ids))}")
    record("C1_bars_complete",
           "the table holds exactly the locked bars (version/locked_bars.json), each once",
           r1, f"{len(lk_ids)} locked, {len(tb_ids)} in table",
           "sync test_table.json bars to locked_bars.json", "Stage 1", time.time() - ts)

    # C2: Every bar has >=1 decider and every cited test is defined
    ts = time.time()
    tests = table.get("tests") or {}
    r2 = []
    for b in table.get("bars") or []:
        if not b.get("decides"):
            r2.append(f"bar {b['id']} has no deciding test")
        for tid in list(b.get("decides") or []) + list(b.get("supports") or []):
            if tid not in tests:
                r2.append(f"bar {b['id']} cites undefined test {tid}")
    record("C2_every_bar_has_a_test",
           "every bar names at least one deciding test, and every named test is defined",
           r2, f"{len(table.get('bars') or [])} bars, {len(tests)} tests",
           "define every cited test in test_table.json", "Stage 1", time.time() - ts)

    # C3: Every test names a valid stage and proves_at matches highest decider
    ts = time.time()
    r3 = []
    for tid, t in tests.items():
        if str(t.get("stage")) not in VALID_STAGES:
            r3.append(f"test {tid} has invalid stage {t.get('stage')!r}")
    for b in table.get("bars") or []:
        dec_stages = [str(tests[t].get("stage")) for t in b.get("decides") or [] if t in tests]
        if dec_stages and all(s in STAGE_ORDER for s in dec_stages):
            highest = max(dec_stages, key=lambda s: STAGE_ORDER[s])
            if str(b.get("proves_at")) != highest:
                r3.append(f"bar {b['id']} proves_at={b.get('proves_at')!r} != highest decider stage {highest!r}")
    record("C3_every_test_has_a_stage",
           "every test names a stage of 2, 4-5, 6 or 8 and each bar proves_at its highest decider",
           r3, f"{len(tests)} tests",
           "fix stage or proves_at in test_table.json", "Stage 1", time.time() - ts)

    # C4: Built test files & non-Stage-3 read paths exist
    ts = time.time()
    r4 = []
    stage3_owed_paths = []
    for tid, t in tests.items():
        ran = bool((t.get("runs_today") or {}).get("ran"))
        for p in ([t.get("file")] if t.get("file") else []) + list(t.get("reads") or []):
            full = os.path.join(REPO, p)
            if os.path.exists(full):
                continue
            if not ran and p.startswith("src/RimMandrake/Ignition/"):
                stage3_owed_paths.append(f"{tid}: {p}")
            else:
                r4.append(f"{tid}: missing path {p}")
    record("C4_read_and_built_files_real",
           "every built test file and every non-Ignition read path exists on disk",
           r4, f"{len(stage3_owed_paths)} unbuilt Ignition path(s) owed to Stage 3",
           "fix missing paths in test_table.json", "Stage 1", time.time() - ts)

    # C5: Built offline tests run green today
    ts = time.time()
    r5 = []
    ran_count = 0
    for tid, t in tests.items():
        if t.get("kind") == "offline" and (t.get("runs_today") or {}).get("ran"):
            cmd = t.get("command")
            if not cmd:
                r5.append(f"{tid}: runs_today is true but command is empty")
                continue
            ran_count += 1
            argv = shlex.split(cmd)
            if argv and argv[0] in ("python", "python3"):
                argv[0] = sys.executable
            proc = subprocess.run(argv, cwd=REPO, capture_output=True, text=True, timeout=120)
            if proc.returncode != 0:
                r5.append(f"{tid}: exited {proc.returncode}: {(proc.stderr or proc.stdout).strip()[:200]}")
    record("C5_built_offline_tests_green",
           "every built offline test runs green today",
           r5, f"{ran_count} built offline test(s) run",
           "fix the failing built offline test", "Stage 3 (the bar is sound; the build is owed)", time.time() - ts)

    # C6: Unbuilt Stage 3 mod & test harnesses (explicit Stage 3 route)
    ts = time.time()
    owed_tests = sorted(tid for tid, t in tests.items() if not (t.get("runs_today") or {}).get("ran"))
    r6 = []
    if owed_tests:
        r6.append(
            f"{len(owed_tests)} specified test(s) not yet built ({', '.join(owed_tests[:6])}"
            + (f", +{len(owed_tests) - 6} more)" if len(owed_tests) > 6 else ")")
        )
    record("C6_stage3_build_owed",
           "Stage 3 build work owed for Ignition 0.1.0 (mod C#/XML, selftest_ignition.py, validation.py)",
           r6, f"{len(owed_tests)} test(s) specified for Stage 3",
           "Stage 3 builds src/RimMandrake/Ignition/ and its checks, then updates test_table.json",
           "Stage 3 (the bar is sound; the build is owed)", time.time() - ts)

    # C7: Game-stage tests carry cheaper_why/why_game and tier_reason
    ts = time.time()
    r7 = []
    live = {tid: t for tid, t in tests.items() if str(t.get("stage")) in ("6", "8")}
    for tid, t in live.items():
        if not str(t.get("cheaper_why") or t.get("why_game") or "").strip():
            r7.append(f"{tid}: missing cheaper_why/why_game")
        if not str(t.get("tier_reason") or "").strip():
            r7.append(f"{tid}: missing tier_reason")
    record("C7_game_reason_written",
           "every in-game test says why an offline test cannot decide it and why it uses its tier",
           r7, f"{len(live)} live tests",
           "fill cheaper_why and tier_reason in test_table.json", "Stage 1", time.time() - ts)

    # C8: Small list, composed Biomes IDs, tier syntax, walk_stage config, deploy_args
    ts = time.time()
    r8 = []
    folded = {x.lower() for x in BC.folded_ids(os.path.join(REPO, "src"))}
    sl_tier = small_list.get("tier") or ""
    if MB.tier_def(sl_tier) is None:
        r8.append(f"small_list.json tier {sl_tier!r} is not recognized by modset_builder.tier_def")
    for fid in folded:
        tok = MB.mods_token(fid)
        if tok in sl_tier:
            r8.append(f"small_list.json tier names folded member {tok} instead of mandrake_rm_biomes")
        if fid in {k.lower() for k in (small_list.get("also") or {})}:
            r8.append(f"small_list.json also names folded member {fid} instead of mandrake.rm.biomes")
        if fid in {p.lower() for p in (small_list.get("packages") or [])}:
            r8.append(f"small_list.json packages names folded member {fid} instead of mandrake.rm.biomes")
    for tid, t in live.items():
        tier = t.get("tier") or ""
        if MB.tier_def(tier) is None:
            r8.append(f"{tid}: invalid tier {tier!r}")
        for fid in folded:
            tok = MB.mods_token(fid)
            if tok in tier:
                r8.append(f"{tid}: tier names folded member {tok} instead of mandrake_rm_biomes")
    try:
        WS.load_config("Ignition", root=REPO)
    except WS.Stop as exc:
        r8.append(f"walk_stage.json invalid: {exc}")
    w_args = WS.deploy_args(["Ignition"])
    m_args, m_err = M.list_deploy_args(REPO, "Ignition")
    if m_err or w_args != m_args:
        r8.append(f"walk_stage.deploy_args={w_args!r} disagrees with maturation.list_deploy_args={m_args!r} ({m_err})")
    record("C8_small_list_tiers_and_walk_stage",
           "small_list.json, live tiers, walk_stage.json, and deploy_args use composed mandrake.rm.biomes cleanly",
           r8, f"tier {sl_tier}; deploy_args={w_args}",
           "fix composed packageId/tier or walk_stage.json", "Stage 1", time.time() - ts)

    # C9: Locked bar files match bars.md git blob pins
    ts = time.time()
    r9 = []
    bars_md = open(os.path.join(VERSION_DIR, "bars.md"), encoding="utf-8").read()
    pins = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{40})`", bars_md)
    for rel_path, expected in pins:
        cur = subprocess.check_output(["git", "-C", REPO, "hash-object", rel_path], text=True).strip()
        if cur != expected:
            r9.append(f"{rel_path}: blob {cur[:10]} != pinned {expected[:10]}")
    record("C9_locked_files_unchanged",
           "all locked bar files match the git blob pins in version/bars.md",
           r9, f"{len(pins)} pins checked",
           "restore locked file or re-pin with a journal line", "Stage 1", time.time() - ts)

    # C10: Scenes wired to test_table
    ts = time.time()
    r10 = []
    sc_list = scenes.get("scenes") or []
    for s in sc_list:
        sid = s.get("id")
        if sid not in tests:
            r10.append(f"scene {sid} is not in test_table.json")
        for req in s.get("requirement") or []:
            bar = next((b for b in table.get("bars") or [] if b["id"] == req), None)
            if not bar or sid not in (bar.get("decides") or []):
                r10.append(f"scene {sid} does not decide its required bar {req}")
    record("C10_scenes_wired",
           "every scene in scenes.json is in test_table.json and decides its required bars",
           r10, f"{len(sc_list)} scenes",
           "wire scenes in test_table.json", "Stage 1", time.time() - ts)

    # C11: judge_look_scenes.json matches judge_beside.live_look schema
    ts = time.time()
    r11 = []
    if not isinstance(jls, dict) or not isinstance(jls.get("scenes"), dict):
        r11.append("version/judge_look_scenes.json is missing or has no scenes map")
    else:
        lk_set = set(lk_ids)
        jscenes = jls["scenes"]
        for s in sc_list:
            sid = s.get("id")
            if sid not in jscenes:
                r11.append(f"judge_look_scenes.json omits scene {sid}")
        for sid, contract in jscenes.items():
            if not isinstance(contract, dict) or not contract.get("bars") or not contract.get("captures"):
                r11.append(f"judge_look_scenes.json {sid}: missing bars or captures")
                continue
            bad_bars = [b for b in contract["bars"] if b not in lk_set]
            if bad_bars:
                r11.append(f"judge_look_scenes.json {sid}: unknown bars {bad_bars}")
            for cname, rect in contract["captures"].items():
                if (not re.fullmatch(r"[A-Za-z0-9_-]+", cname) or not isinstance(rect, list) or len(rect) != 4
                        or not all(type(n) is int for n in rect) or min(rect[:2]) < 0 or min(rect[2:]) < 1):
                    r11.append(f"judge_look_scenes.json {sid}.{cname}: malformed capture rect {rect!r}")
            for sr in contract.get("state_reads") or ():
                if sr != "map" and sr not in contract["captures"]:
                    r11.append(f"judge_look_scenes.json {sid}: state_read {sr!r} not in captures")
    record("C11_judge_look_scenes_valid",
           "version/judge_look_scenes.json satisfies judge_beside.live_look for every Ignition scene",
           r11, f"{len((jls or {}).get('scenes') or {})} scenes",
           "fix version/judge_look_scenes.json", "Stage 1", time.time() - ts)

    # C12: Ledger items named in test_table.json exist
    ts = time.time()
    r12 = []
    ledger_ids = set()
    for f in glob.glob(os.path.join(REPO, "infrastructure", "state", "ledger", "events", "*.jsonl")):
        ledger_ids.update(re.findall(r'"id":"([^"]+)"', open(f, encoding="utf-8").read()))
    named_items = sorted({t["item"] for t in tests.values() if t.get("item")})
    for iid in named_items:
        if iid not in ledger_ids:
            r12.append(f"item {iid} not found in infrastructure/state/ledger/events")
    record("C12_items_real",
           "every ledger item named by test_table.json exists in the ledger",
           r12, f"{len(named_items)} items: {', '.join(named_items)}",
           "file the missing item or fix its id in test_table.json", "Stage 1", time.time() - ts)

    refusing_checks = [c for c in checks if c["verdict"] == "refuse"]
    total_refusals = sum(len(c["refusals"]) for c in refusing_checks)
    by_route = {}
    for c in refusing_checks:
        rt = c["route"] or "unrouted"
        by_route[rt] = by_route.get(rt, 0) + len(c["refusals"])

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "mod": "Ignition",
        "version": str(ver.get("version")),
        "program": "design/concepts/Ignition/version/preflight_ignition.py (zero-model)",
        "table": "design/concepts/Ignition/version/test_table.json",
        "at": now_iso,
        "seconds": round(time.time() - t0, 3),
        "verdict": "refuse" if refusing_checks else "pass",
        "refusals": total_refusals,
        "refusals_by_route": by_route,
        "stage3_owed": owed_tests,
        "checks": checks,
    }
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage 2 preflight for Ignition 0.1.0")
    ap.add_argument("--out", default=os.path.join(VERSION_DIR, "preflight.json"))
    ap.add_argument("--plant", action="store_true", help="plant Stage 1 spec faults to verify preflight catches them")
    args = ap.parse_args(argv)

    result = run_preflight(plant=args.plant)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")

    non_stage3 = [
        c for c in result["checks"]
        if c["verdict"] == "refuse" and not re.match(r"^(stage +)?3(?:\s|$)", str(c.get("route") or "").strip().lower())
    ]
    print(f"preflight Ignition {result['version']}: verdict={result['verdict']} "
          f"refusals={result['refusals']} non_stage3={len(non_stage3)} ({result['seconds']}s)")
    return 1 if non_stage3 else 0


if __name__ == "__main__":
    sys.exit(main())
