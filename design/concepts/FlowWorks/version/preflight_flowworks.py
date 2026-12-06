#!/usr/bin/env python3
"""Stage 2 preflight program for FlowWorks 0.2.0 (zero model calls).

Checks FlowWorks' locked build specification (VERSION.json, locked_bars.json, the bars.md pins, test_table.json,
scenes.json, exercises.json, small_list.json) and writes design/concepts/FlowWorks/version/preflight.json, which
maturation.read_preflight_exit reads at the preflight exit. Form of design/concepts/Ignition/version/preflight_ignition.py;
written by RIMMANDRAKE_PREPARE_FLOWWORKS_BY_HAND_BEFORE_IT_ADVANCES (the 0.1.0 program, advance_scripts/preflight_fw.py,
read a def dump under /tmp and the 0.1.0 table).

Every refusal carries evidence, its smallest fix and its route: "Stage 1" for a fault of the spec (the Designer or the
Conductor repairs it before the build), "Stage 3" for build work (unbuilt code, unbuilt checks, offline deciders to run
again on the new build). The preflight exit passes when every refusal routes to Stage 3.

Usage:
    python3 design/concepts/FlowWorks/version/preflight_flowworks.py               writes version/preflight.json
    python3 design/concepts/FlowWorks/version/preflight_flowworks.py --plant --out <file>
        plants two spec faults (an undefined decider, a bar left out of the table) and must refuse them on Stage 1
Exit: 0 every refusal routes to Stage 3 (or none); 1 a refusal routes elsewhere.
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
for _p in (os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake", "rimflow")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import judge_certificate as JC  # noqa: E402
import maturation as M  # noqa: E402
import modset_builder as MB  # noqa: E402

MOD = "FlowWorks"
CONCEPT = os.path.join(REPO, "design", "concepts", MOD)
VERSION_DIR = os.path.join(CONCEPT, "version")
MOD_SRC = "src/RimMandrake/FlowWorks/"
VALID_STAGES = ("2", "4-5", "6", "8")
STAGE_ORDER = {s: i for i, s in enumerate(VALID_STAGES)}
STAGE1, STAGE3 = "Stage 1", "Stage 3 (the bar is sound; the build is owed)"


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _built(t):
    """An offline check is built when it has run; an in-game check when its entry exists (a live row never runs
    offline, so its runs_today says nothing); his walk (stage 8) is never built by the pipeline."""
    if str(t.get("kind", "")).startswith("live"):
        return t.get("entry_exists") is not False
    if str(t.get("stage")) == "8":
        return True
    return bool((t.get("runs_today") or {}).get("ran"))


def _marker(p):
    """A `file` written as a note in brackets ("(his walk)", "(specified, Stage 3)") names no path."""
    return str(p).startswith("(")


def run_preflight(plant=False):
    t0 = time.time()
    ver = _load(os.path.join(VERSION_DIR, "VERSION.json"))
    locked = _load(os.path.join(VERSION_DIR, "locked_bars.json"))
    table = _load(os.path.join(VERSION_DIR, "test_table.json"))
    scenes = _load(os.path.join(CONCEPT, "scenes.json"))
    small = _load(os.path.join(VERSION_DIR, "small_list.json"))
    if plant:
        table["bars"][0]["decides"] = list(table["bars"][0]["decides"]) + ["T_PLANTED_MISSING_TEST"]
        table["bars"] = table["bars"][:-1]
    tests = table.get("tests") or {}
    bars = table.get("bars") or []
    new_bars = set(ver.get("bars_new") or [])
    checks = []

    def record(cid, what, refusals, evidence, fix, route, ts):
        checks.append({"id": cid, "what": what, "verdict": "refuse" if refusals else "pass", "refusals": refusals,
                       "evidence": evidence, "smallest_fix": fix if refusals else None,
                       "route": route if refusals else None, "seconds": round(time.time() - ts, 3)})

    # C0 the version is locked and the table is for it
    ts = time.time()
    r = []
    if not str(ver.get("state", "")).startswith("locked"):
        r.append("VERSION.json state is %r, not locked" % ver.get("state"))
    for name, v in (("test_table.json", table.get("version")), ("locked_bars.json", locked.get("version"))):
        if str(v) != str(ver.get("version")):
            r.append("%s version %r != VERSION.json %r" % (name, v, ver.get("version")))
    record("C0_version_locked", "the Design Version is locked, and the table and the locked bars are for it", r,
           "VERSION.json %s, state %s" % (ver.get("version"), ver.get("state")),
           "lock VERSION.json; match the version of test_table.json and locked_bars.json", STAGE1, ts)

    # C1 the table holds exactly the locked bars, each once
    ts = time.time()
    lk, tb = list(locked.get("ids") or []), [b.get("id") for b in bars]
    r = []
    if len(tb) != len(set(tb)):
        r.append("duplicate bar ids in test_table.json")
    if set(tb) != set(lk):
        r.append("missing=%s extra=%s" % (sorted(set(lk) - set(tb)), sorted(set(tb) - set(lk))))
    if len(lk) != int(ver.get("bars_total") or -1):
        r.append("locked_bars.json holds %d ids, VERSION.json bars_total %s" % (len(lk), ver.get("bars_total")))
    record("C1_bars_complete", "the table holds exactly the locked bars (version/locked_bars.json), each once", r,
           "%d locked, %d in table, bars_total %s" % (len(lk), len(tb), ver.get("bars_total")),
           "sync test_table.json bars to locked_bars.json", STAGE1, ts)

    # C2 every bar names a decider; every cited test is defined; offline_decides is a subset of decides
    ts = time.time()
    r = []
    for b in bars:
        if not b.get("decides"):
            r.append("bar %s has no deciding test" % b.get("id"))
        for tid in list(b.get("decides") or []) + list(b.get("supports") or []) + list(b.get("offline_decides") or []):
            if tid not in tests:
                r.append("bar %s cites undefined test %s" % (b.get("id"), tid))
        for tid in b.get("offline_decides") or []:
            if tid not in (b.get("decides") or []):
                r.append("bar %s names %s in offline_decides but not in decides" % (b.get("id"), tid))
    record("C2_every_bar_has_a_test", "every bar names at least one deciding test, and every named test is defined", r,
           "%d bars, %d tests" % (len(bars), len(tests)), "define every cited test in test_table.json", STAGE1, ts)

    # C3 every test names a stage; each bar proves at its highest decider
    ts = time.time()
    r = []
    for tid, t in tests.items():
        if str(t.get("stage")) not in VALID_STAGES:
            r.append("test %s has stage %r" % (tid, t.get("stage")))
    for b in bars:
        st = [str(tests[d].get("stage")) for d in b.get("decides") or [] if d in tests]
        st = [s for s in st if s in STAGE_ORDER]
        if st and str(b.get("proves_at")) != max(st, key=STAGE_ORDER.get):
            r.append("bar %s proves_at %r != its highest decider's stage %r" % (b.get("id"), b.get("proves_at"),
                                                                             max(st, key=STAGE_ORDER.get)))
    record("C3_every_test_has_a_stage", "every test names a stage of 2, 4-5, 6 or 8 and each bar proves at its "
           "highest decider", r, "%d tests" % len(tests), "fix stage or proves_at in test_table.json", STAGE1, ts)

    # C4 every built test's file and every path it reads exists; an absent path of an unbuilt check is Stage 3 work
    ts = time.time()
    r, owed_paths = [], []
    for tid, t in tests.items():
        for p in ([t.get("file")] if t.get("file") else []) + list(t.get("reads") or []):
            if not p or _marker(p) or os.path.exists(os.path.join(REPO, p)):
                continue
            if not _built(t) and (p.startswith(MOD_SRC) or p.startswith("src/RimMandrake/Utils/")):
                owed_paths.append("%s: %s" % (tid, p))
            else:
                r.append("%s: missing path %s" % (tid, p))
    record("C4_read_and_built_files_real", "every built test's file and every path a test reads exists (an unbuilt "
           "check's own FlowWorks path is Stage 3 work)", r,
           "%d absent path(s) of unbuilt checks owed to Stage 3" % len(owed_paths),
           "fix the path in test_table.json", STAGE1, ts)

    # C5 the kept bars' offline deciders are green on this build (the judge certificate, read only, no run)
    ts = time.time()
    cert = JC.certify(REPO, MOD)
    kept_rows = [x for x in cert.get("rows") or [] if x.get("status") == "REFUSED" and x.get("bar") not in new_bars]
    by_test = {}
    for x in kept_rows:
        by_test.setdefault((x.get("test"), x.get("clause")), []).append(x.get("bar"))
    r = ["%s %s (bars %s): %s" % (tid, cl, ", ".join(sorted(set(bs))),
                                  next(x["observed"] for x in kept_rows if x.get("test") == tid and x.get("clause") == cl)[:200])
         for (tid, cl), bs in sorted(by_test.items(), key=lambda kv: str(kv[0]))]
    record("C5_kept_offline_deciders_certified", "every offline decider of a bar kept from 0.1.0 ran green on this "
           "build and was seen red (judge_certificate.certify, read only)", r,
           "%d refused certificate rows on %d kept bars; did_not_run %s" % (
               len(kept_rows), len({x.get("bar") for x in kept_rows}), cert.get("did_not_run")),
           "`python3 src/RimMandrake/rimflow/maturation.py certificate FlowWorks --run` for ran_on_this_build; "
           "`maturation.py red-seen FlowWorks <test> --patch <fault>` for red_seen", STAGE3, ts)

    # C6 the build owed: every check not built yet, and each new bar's checks
    ts = time.time()
    owed = sorted(tid for tid, t in tests.items() if not _built(t))
    r = []
    if owed:
        r.append("%d specified check(s) not built yet: %s" % (len(owed), ", ".join(owed)))
    loose = [b.get("id") for b in bars if b.get("id") in new_bars
             and not any(tid in owed or tests.get(tid, {}).get("new") for tid in b.get("decides") or [])]
    record("C6_stage3_build_owed", "Stage 3 build work owed for FlowWorks 0.2.0: the 24 new bars' code and their "
           "checks", r, "%d check(s) specified for Stage 3; new bars with no new decider: %s" % (len(owed), loose or "none"),
           "Stage 3 builds src/RimMandrake/FlowWorks/ and the checks, red first (maturation.py red-seen), then "
           "updates test_table.json", STAGE3, ts)

    # C7 every in-game check says why an offline test cannot decide it
    ts = time.time()
    live = {tid: t for tid, t in tests.items() if str(t.get("stage")) in ("6", "8")}
    r = ["%s: no cheaper_why or why_game" % tid for tid, t in sorted(live.items())
         if str(t.get("stage")) == "6" and not str(t.get("cheaper_why") or t.get("why_game") or "").strip()]
    record("C7_game_reason_written", "every in-game check (stage 6) says why an offline test cannot decide its bar; his walk (stage 8) is his", r,
           "%d in-game checks" % len(live), "write cheaper_why on the row", STAGE1, ts)

    # C8 the small list's tier and each in-game check's tier are known tiers
    ts = time.time()
    r = []
    if MB.tier_def(small.get("tier") or "") is None:
        r.append("small_list.json tier %r is not a modset_builder tier" % small.get("tier"))
    for tid, t in sorted(live.items()):
        if t.get("tier") and MB.tier_def(t["tier"]) is None:
            r.append("%s: tier %r is not a modset_builder tier" % (tid, t["tier"]))
    record("C8_tiers_known", "the small list's tier and every in-game check's tier are modset_builder tiers "
           "(whether this machine has the mods installed is read by small_list.py check, not here)", r,
           "small list tier %s" % small.get("tier"), "name a tier that modset_builder defines", STAGE1, ts)

    # C9 the locked files match their bars.md pins
    ts = time.time()
    r = []
    pins = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{40})`",
                      open(os.path.join(VERSION_DIR, "bars.md"), encoding="utf-8").read())
    for rel, want in pins:
        cur = subprocess.run(["git", "-C", REPO, "hash-object", rel], capture_output=True, text=True).stdout.strip()
        if cur != want:
            r.append("%s: blob %s != pinned %s" % (rel, cur[:10] or "unreadable", want[:10]))
    record("C9_locked_files_unchanged", "every locked file matches its git blob pin in version/bars.md", r,
           "%d pins" % len(pins), "restore the locked file, or re-pin it with a journal line (re-pin rule)", STAGE1, ts)

    # C10 every scene of scenes.json is in the table (or split into rows that name it) and its bar names it
    ts = time.time()
    r = []
    split = {t.get("split_from") for t in tests.values() if t.get("split_from")}
    bmap = {b.get("id"): b for b in bars}
    for s in scenes.get("scenes") or []:
        sid = s.get("id")
        if sid not in tests and sid not in split:
            r.append("scene %s is neither a table row nor split into rows" % sid)
        for req in s.get("requirement") or []:
            b = bmap.get(req)
            if not b or sid not in (b.get("decides") or []) + (b.get("supports") or []):
                r.append("scene %s does not stand for its bar %s" % (sid, req))
    record("C10_scenes_wired", "every scene of scenes.json is in the table, or split into rows, and stands for its bar",
           r, "%d scenes, %d split" % (len(scenes.get("scenes") or []), len(split)),
           "wire the scene in test_table.json", STAGE1, ts)

    # C11 the raid bar stays UNRUN while raid tests are paused, and no other bar reads it
    ts = time.time()
    r = []
    raid = (ver.get("raid_bar") or {}).get("id")
    rb = bmap.get(raid) if raid else None
    if raid and rb is None:
        r.append("raid bar %s is not in the table" % raid)
    if rb is not None:
        for tid in rb.get("decides") or []:
            t = tests.get(tid) or {}
            if str(t.get("stage")) == "6" and not t.get("stages_raid"):
                r.append("%s decides the raid bar and does not carry stages_raid" % tid)
        raid_checks = {tid for tid in rb.get("decides") or [] if (tests.get(tid) or {}).get("stages_raid")}
        for b in bars:
            if b.get("id") != raid and raid_checks & set(b.get("decides") or []):
                r.append("bar %s is decided by a raid check %s" % (b.get("id"), sorted(raid_checks & set(b["decides"]))))
    record("C11_raid_bar_stands_alone", "the raid bar's in-game check carries stages_raid (UNRUN while raids are "
           "paused) and decides no other bar", r, "raid bar %s" % raid, "mark the check stages_raid; take it off other "
           "bars", STAGE1, ts)

    refusing = [c for c in checks if c["verdict"] == "refuse"]
    by_route = {}
    for c in refusing:
        by_route[c["route"]] = by_route.get(c["route"], 0) + len(c["refusals"])
    return {
        "mod": MOD,
        "version": str(ver.get("version")),
        "program": "design/concepts/FlowWorks/version/preflight_flowworks.py (zero-model)",
        "table": "design/concepts/FlowWorks/version/test_table.json",
        "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "seconds": round(time.time() - t0, 3),
        "verdict": "refuse" if refusing else "pass",
        "refusals": sum(len(c["refusals"]) for c in refusing),
        "refusals_by_route": by_route,
        "stage3_owed": owed,
        "checks": checks,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage 2 preflight for FlowWorks 0.2.0")
    ap.add_argument("--out", default=os.path.join(VERSION_DIR, "preflight.json"))
    ap.add_argument("--plant", action="store_true", help="plant two spec faults; they must refuse on Stage 1")
    a = ap.parse_args(argv)
    res = run_preflight(plant=a.plant)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    other = [c for c in res["checks"] if c["verdict"] == "refuse"
             and not re.match(r"^(stage +)?3(?:\s|$)", str(c.get("route") or "").strip().lower())]
    print("preflight FlowWorks %s: verdict=%s refusals=%d by route %s; not Stage 3: %s (%ss)" % (
        res["version"], res["verdict"], res["refusals"], res["refusals_by_route"],
        ", ".join(c["id"] for c in other) or "none", res["seconds"]))
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(main())
