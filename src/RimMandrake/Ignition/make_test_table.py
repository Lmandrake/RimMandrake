#!/usr/bin/env python3
"""make_test_table.py -- remake design/concepts/Ignition/version/test_table.json's run state from the tree (its `made_by`).

The table's tests, bars, observations and wording come from the design lock and are never changed here. This maker writes
only what the tree shows today:
- each live scene test (kind live_*): `entry` (its validation.py entry point), the scene module in `reads` (never the
  whole Source/ folder: the C# it exercises is in version/exercises.json), and
  `runs_today`: runnable when its module exists in src/RimMandrake/Ignition/scenes/ and selftest_ignition_scenes.py
  proves its decision (green on a good game, red on the absent runtime and each plant, nothing decided blind). A live
  scene has not RUN until a game runs it: `ran` stays false and the command is kept (UNRUN, Stage 3 accepts it).
- the offline test T_SCENE_DECISIONS (selftest_ignition_scenes.py), a support of every bar, with its measured result.
- each bar's every_decider_runnable_today / any_decider_runnable_today / any_test_runnable_today from its tests.

    python3 src/RimMandrake/Ignition/make_test_table.py [--check]   (--check: exit 1 when the table would change)
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TABLE = os.path.join(REPO, "design", "concepts", "Ignition", "version", "test_table.json")
REL = "src/RimMandrake/Ignition/"
SELFTEST = REL + "selftest_ignition_scenes.py"
SCENE_TEST = "T_SCENE_DECISIONS"
SOURCE = REL + "Source"         # a live scene's C# is in version/exercises.json, never this whole folder
MADE_BY = REL + "make_test_table.py (no model); the tests and bars come from the design lock"


def scene_proofs():
    """-> ({scene id: [problem, ...]}, [global problem, ...], rc, last line) from one run of the scene selftest."""
    r = subprocess.run([sys.executable, os.path.join(REPO, SELFTEST)], cwd=REPO, capture_output=True, text=True, timeout=600)
    per, glob_ = {}, []
    for ln in r.stdout.splitlines():
        m = re.match(r"FAIL  (sc_\w+): (.*)", ln)
        if m:
            per.setdefault(m.group(1), []).append(m.group(2))
        elif ln.startswith("FAIL  "):
            glob_.append(ln[6:])
    last = (r.stdout.strip().splitlines() or [""])[-1]
    if r.returncode and not (per or glob_):
        detail = (r.stderr.strip().splitlines() or [last])[-1]
        problem = "scene selftest exited %d without a failure report" % r.returncode
        glob_.append("%s: %s" % (problem, detail) if detail else problem)
    return per, glob_, r.returncode, last


def scenarios():
    """scene id -> its dense scenario module name (scenes/dn_*.py, live_plan.md); a scene in none runs alone."""
    import ast
    out = {}
    for name in sorted(os.listdir(os.path.join(REPO, REL, "scenes"))):
        if not (name.startswith("dn_") and name.endswith(".py")):
            continue
        tree = ast.parse(open(os.path.join(REPO, REL, "scenes", name), encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(x, "id", "") == "MEMBERS" for x in node.targets):
                for m in ast.literal_eval(node.value):
                    out[m] = name[:-3]
    return out


def make(tt, per, glob_, rc, last):
    tests = tt["tests"]
    runnable = {}
    dense_of = scenarios()
    for tid, t in tests.items():
        if not str(t.get("kind", "")).startswith("live"):
            continue
        mod = REL + "scenes/%s.py" % tid
        exists = os.path.isfile(os.path.join(REPO, mod))
        probs = per.get(tid, []) + glob_
        ok = exists and not probs
        t["entry"] = tid
        t["file"] = REL + "validation.py"
        extra = ()
        if tid in dense_of:
            # the live plan runs this scene as a member of a dense scenario: one map, one clock, its own rows
            t["scenario"] = dense_of[tid]
            t["command"] = "python.exe src/RimMandrake/Utils/scene.py accept %sscenes/%s.py --game <free game>" % (REL, dense_of[tid])
            extra = (REL + "scenes/dense.py", REL + "scenes/%s.py" % dense_of[tid])
        # the C# a live scene exercises is declared beside the table (version/exercises.json, by file and by part): a
        # whole Source/ in its reads would relate every C# change, a comment's included, to every live check
        t["reads"] = [r for r in t.setdefault("reads", []) if r.rstrip("/") != SOURCE]
        for r in (mod, REL + "scenes/common.py", REL + "scenes/surface.py") + extra:
            if r not in t["reads"]:
                t["reads"].append(r)
        t["runs_today"] = {"command": t.get("command"), "ran": False, "entry_exists": exists,
                           "offline_decision": "PASS" if ok else "FAIL",
                           "why": ("UNRUN: the scene module is built and its decision is proven offline by %s; no game has "
                                   "run it yet" % SELFTEST) if ok else
                                  ("not runnable: %s" % ("; ".join(probs[:3]) if exists else "no scene module %s" % mod))}
        runnable[tid] = ok
    tests[SCENE_TEST] = {
        "id": SCENE_TEST, "kind": "offline", "stage": "3", "item": "RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR",
        "file": SELFTEST, "command": "python3 " + SELFTEST,
        "observes": "Each live scene's decision, offline: green on readings of a game with the behaviour, FAIL when the mod "
                    "is loaded without the runtime surface, no PASS or FAIL on unread values, FAIL on each named wrong game; "
                    "the scene reads only names on runtime_surface.md and stages only verified or promised defs.",
        "reads": [SELFTEST, REL + "scenes/", "design/concepts/Ignition/version/runtime_surface.md",
                  "design/concepts/Ignition/scenes.json"],
        "runs_today": {"ran": True, "rc": rc, "result": "PASS" if rc == 0 else "FAIL", "last": last}}
    for b in tt["bars"]:
        if SCENE_TEST not in b.setdefault("supports", []):
            b["supports"].append(SCENE_TEST)
        dec = b.get("decides") or []
        b["every_decider_runnable_today"] = bool(dec) and all(runnable.get(d, _offline_ran(tests.get(d))) for d in dec)
        b["any_decider_runnable_today"] = any(runnable.get(d, _offline_ran(tests.get(d))) for d in dec)
        b["any_test_runnable_today"] = b["any_decider_runnable_today"] or any(
            runnable.get(d, _offline_ran(tests.get(d))) for d in b["supports"])
    tt["made_by"] = MADE_BY
    return tt


def _offline_ran(t):
    rt = (t or {}).get("runs_today") or {}
    return bool(rt.get("ran")) and rt.get("rc", 0) == 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    with open(TABLE, encoding="utf-8") as f:
        before = f.read()
    tt = make(json.loads(before), *scene_proofs())
    after = json.dumps(tt, indent=2, ensure_ascii=False) + "\n"
    n = sum(1 for b in tt["bars"] if not b["every_decider_runnable_today"])
    if "--check" in argv:
        print("test_table.json: %s; %d of %d bars not runnable" % ("current" if after == before else "STALE", n, len(tt["bars"])))
        return 0 if after == before else 1
    with open(TABLE, "w", encoding="utf-8") as f:
        f.write(after)
    print("wrote %s; %d of %d bars not runnable: %s" % (os.path.relpath(TABLE, REPO), n, len(tt["bars"]),
                                                     ", ".join(b["id"] for b in tt["bars"] if not b["every_decider_runnable_today"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
