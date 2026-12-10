#!/usr/bin/env python3
"""Selftest: judge_beside.repaired_look_rows finds a builder-repaired check in a published visit's rows.jsonl.

Danger guarded: the Stage 6 exit reader (maturation.py) owes a sealed `repaired_check` look for every visit row marked
`builder_repaired`, but judge_beside read those rows only from version/in_game/early_rows.jsonl, and crashed when that
file was absent. GimmeSomeSlack 0.4.0 visit 1 (2026-12-10) held seven such rows, and no look could start for any of them,
so the visit's exit could never be met. The visit brief's repair form ({"planted": {command, verdict FAIL}} plus the
row's own PASS) is a red and a green reading. Still refused: a planted run that did not FAIL, a row with no repair
reading, and a commit that names no repaired row.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_beside as JB  # noqa: E402

FAILS = []
MOD = "FakeMod"
SHA = "1b379d570381"


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def repo(files):
    d = tempfile.mkdtemp(prefix="rl-")
    run = lambda *a: subprocess.run(["git", "-C", d] + list(a), check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.invalid")
    run("config", "user.name", "t")
    for rel, rows in files.items():
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
    run("add", "-A")
    run("commit", "-q", "-m", "x")
    run("update-ref", "refs/remotes/origin/main", "HEAD")
    return d


def visit_row(test="sc_a", planted_verdict="FAIL", verdict="PASS", repair=True):
    r = {"test": test, "verdict": verdict, "builder_repaired": True, "repair_commit": SHA, "mod_sha": "b6b05a36b71",
         "command": "python.exe scene.py --%s" % test}
    if repair:
        r["repair"] = {"class": "SITE", "commit": SHA, "planted": {"plant": "X=off", "command": "X=off python.exe scene.py",
                                                                    "verdict": planted_verdict, "evidence": "e.log"}}
    return r


def call(d, commit=SHA + "abcdef"):
    try:
        return JB.repaired_look_rows(d, MOD, commit), None
    except (JB.CouldNotLook, JB.Refused) as e:
        return None, "%s: %s" % (type(e).__name__, e)


def main():
    V = "design/concepts/%s/version/in_game/visit_1/rows.jsonl" % MOD
    row = visit_row()
    sel, err = call(repo({V: [row]}))
    ok(sel is not None and "sc_a" in sel, "a builder-repaired visit row with no early_rows.jsonl is found (%s)" % err)
    if sel:
        ok(sel["sc_a"]["red"].get("verdict") == "FAIL" and
           sel["sc_a"]["red"].get("command") == row["repair"]["planted"]["command"],
           "its red reading is the planted run's FAIL and command")
        ok(sel["sc_a"]["green"].get("verdict") == "PASS" and
           sel["sc_a"]["green"].get("command") == row["command"],
           "its green reading is the row's own PASS and command")
    E = "design/concepts/%s/version/in_game/early_rows.jsonl" % MOD
    early = {"test": "sc_e", "builder_repaired": True, "repair_commit": SHA,
             "repair": {"red": {"cmd": "a", "rc": 1}, "green": {"cmd": "a", "rc": 0}}}
    sel, err = call(repo({E: [early], V: [visit_row()]}))
    ok(sel is not None and set(sel) == {"sc_a", "sc_e"}, "early rows and visit rows are both read (%s, %s)" % (
        sorted(sel or {}), err))
    # must stay refused
    sel, err = call(repo({V: [visit_row(planted_verdict="PASS")]}))
    ok(sel is None and err and "CouldNotLook" in err, "a planted run that did not FAIL: refused (%s)" % err)
    sel, err = call(repo({V: [visit_row(repair=False)]}))
    ok(sel is None and err and "CouldNotLook" in err, "a repaired row with no repair reading: refused (%s)" % err)
    sel, err = call(repo({V: [visit_row(verdict="UNMEASURED")]}))
    ok(sel is None and err and "CouldNotLook" in err, "a repaired row whose own run did not PASS: refused (%s)" % err)
    sel, err = call(repo({V: [visit_row()]}), commit="0be66767aff0")
    ok(sel is None and err and "Refused" in err, "a commit no repaired row names: refused (%s)" % err)
    sel, err = call(repo({"README": []}))
    ok(sel is None and err and "Refused" in err, "no early rows and no visit rows: refused, not a crash (%s)" % err)

    # the readings' evidence files go into the room under unique names (a judge may not read outside its room:
    # GSS 0.4.0 visit 1's looks on be46e21b96 and 55676d8252 read COULD NOT LOOK and VOID on /mnt/d/... logs)
    src = tempfile.mkdtemp(prefix="ev-")
    for sub in ("p", "j"):
        os.makedirs(os.path.join(src, sub))
        open(os.path.join(src, sub, "floor.log"), "w").write(sub)
    readings = {"sc_a": {"red": {"command": "x", "verdict": "FAIL",
                                 "evidence": os.path.join(src, "p", "floor.log") + "; cycle_1/missing.json"},
                         "green": {"command": "y", "verdict": "PASS", "evidence": [os.path.join(src, "j", "floor.log")]}}}
    stage = tempfile.mkdtemp(prefix="stage-")
    files = JB.stage_repair_evidence(readings, stage, root=src)
    names = sorted(os.path.basename(f) for f in files)
    ok(len(files) == 2 and len(set(names)) == 2 and all(os.path.isfile(f) for f in files),
       "two logs with one basename are staged under two names (%s)" % names)
    ok(sorted(open(f).read() for f in files) == ["j", "p"], "each staged file holds its own log")
    red, green = readings["sc_a"]["red"], readings["sc_a"]["green"]
    ok(red.get("evidence_in_room") and all(r.startswith("evidence/") for r in red["evidence_in_room"] + green["evidence_in_room"]),
       "each reading names its room copies under evidence/ (%s, %s)" % (red.get("evidence_in_room"), green.get("evidence_in_room")))
    ok(red.get("evidence") == red.get("evidence_in_room") and green.get("evidence") == green.get("evidence_in_room"),
       "each reading's evidence names only room copies, so the judge reads nothing outside its room")
    ok(red.get("evidence_not_found") == ["cycle_1/missing.json"], "a named file not on disk is said, not copied (%s)" % red.get(
        "evidence_not_found"))
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
