#!/usr/bin/env python3
"""Set the runnable flags of FlowWorks 0.2.0 bars in version/test_table.json from measured facts, never from a builder's
word (RIMMANDRAKE_AUTOBUILD_FLOWWORKS_TWENTYFIVE_BARS_LEFT, 2026-12-05).

For each named bar, per decider:
- offline: runnable when its `runs_today` stamp reads ran, rc 0, and a build (`maturation.py certificate FlowWorks --run`
  writes that stamp; run it first). A stamp with rc 0 that ran zero cases is not a run ("0 case(s)" in its last line).
- live_*: runnable when its `entry` is a function, or a name bound to a call, at the top level of its `file` (the scene exists and can be
  run on a held game). It writes runs_today {ran: false, entry_exists: true, why} as the other written-not-run scenes do.
Then the bar's offline_green_today, any_test_runnable_today, any_decider_runnable_today and every_decider_runnable_today.
A bar whose deciders do not all hold keeps false and the script says which decider and why.

    python3 design/concepts/FlowWorks/version/advance_scripts/mark_runnable_0_2_0.py <bar> [<bar>...] [--write]
Without --write it prints what it would set and changes nothing.
"""
import ast
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 5))
TABLE = os.path.join(ROOT, "design/concepts/FlowWorks/version/test_table.json")


def top_functions(path):
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for n in tree.body:            # concept_scenes.py binds each scene at module level: scene_x = _run('scene_x', _x)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return names


def offline_ok(t):
    r = t.get("runs_today") or {}
    if not (r.get("ran") and r.get("rc") == 0 and r.get("build")):
        return False, "no stamped green run (runs_today %s)" % json.dumps(r)[:120]
    if re.search(r"(?<!\d)0 case\(s\)", str(r.get("last") or "")):
        return False, "the stamped run ran 0 cases"
    return True, "stamped green on build %s" % r["build"]


def main(argv):
    write = "--write" in argv
    bars = [a for a in argv if not a.startswith("--")]
    with open(TABLE, encoding="utf-8") as fh:
        tt = json.load(fh)
    tests = tt["tests"]
    by_id = {b["id"]: b for b in tt["bars"]}
    funcs = {}
    bad = 0
    for bid in bars:
        b = by_id.get(bid)
        if b is None:
            print("NO SUCH BAR %s" % bid)
            bad += 1
            continue
        verdicts = {}
        for d in b.get("decides") or []:
            t = tests.get(d)
            if not isinstance(t, dict):
                verdicts[d] = (False, "no tests entry")
                continue
            if str(t.get("kind", "")).startswith("live"):
                f = os.path.join(ROOT, t.get("file") or "")
                if f not in funcs:
                    funcs[f] = top_functions(f) if os.path.isfile(f) else set()
                ok = bool(t.get("entry")) and t["entry"] in funcs[f]
                verdicts[d] = (ok, "entry %s %s in %s" % (t.get("entry"), "defined" if ok else "NOT defined", t.get("file")))
                if ok and write:
                    t["entry_exists"] = True
                    t["runs_today"] = {"ran": False, "entry_exists": True,
                                       "why": "UNRUN: written in Stage 3 (0.2.0, 2026-12-05) with its offline fake-bridge "
                                              "selftest; never the game in this run"}
            else:
                verdicts[d] = offline_ok(t)
        offl = [d for d in b.get("offline_decides") or []]
        all_ok = bool(verdicts) and all(v[0] for v in verdicts.values())
        flags = {"offline_green_today": bool(offl) and all(verdicts.get(d, (False,))[0] for d in offl),
                 "any_test_runnable_today": any(v[0] for v in verdicts.values()),
                 "any_decider_runnable_today": any(v[0] for v in verdicts.values()),
                 "every_decider_runnable_today": all_ok}
        print("%s %s" % (bid, "RUNNABLE" if all_ok else "NOT RUNNABLE"))
        for d, (ok, why) in verdicts.items():
            print("   %-4s %s: %s" % ("ok" if ok else "NO", d, why))
        if not all_ok:
            bad += 1
        if write:
            b.update(flags)
    if write:
        with open(TABLE, "w", encoding="utf-8") as fh:
            json.dump(tt, fh, indent=1)
            fh.write("\n")
        print("wrote %s" % os.path.relpath(TABLE, ROOT))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
