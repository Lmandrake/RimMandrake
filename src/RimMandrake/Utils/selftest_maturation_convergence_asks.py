#!/usr/bin/env python3
"""selftest_maturation_convergence_asks.py: the promises of maturation_convergence.py's Needs Conductor asks.

Page design/specs/2026-11-27-maturation-convergence-asks/boundary.md: one test per promise, of its name. Every fixture
lives in a temp tree; nothing in design/ or src/ is read or written.
"""

import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation_convergence as MC  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  -> %s" % str(detail)[:600]))
    if not ok:
        FAILS.append(name)


def w(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def rnd(judge, gaps, tags):
    return {"judge": judge, "at": "2026-11-15T00:00:00Z", "verdict": "not_covered", "gaps": gaps, "tags": tags}


RISING = {"coverage_rounds": [rnd("j1", 3, {"first": 3}), rnd("j2", 5, {"unfixed": 2, "late": 3}),
                              rnd("j3", 8, {"unfixed": 4, "changed": 4})]}
FALLING = {"coverage_rounds": [rnd("j1", 6, {"first": 6}), rnd("j2", 2, {"unfixed": 2})]}
LEVEL = {"coverage_rounds": [rnd("j1", 4, {"first": 4}), rnd("j2", 4, {"unfixed": 4})]}
HOLD = os.path.join("src", "RimMandrake", "rimflow", "mod_owner_hold.json")


def tree(mods=("Free", "Held", "Passed"), hold=None, record=None):
    """A temp root: each named mod diverges at Stage 3; Calm converges; Still is FLAT. hold / record: the hold file's and Passed's
    stage_record.json text or data (None: not written)."""
    root = tempfile.mkdtemp(prefix="maturation_convergence_asks_")
    for m in mods:
        w(root, os.path.join(MC.CONCEPTS, m, "stage.json"), RISING)
    w(root, os.path.join(MC.CONCEPTS, "Calm", "stage.json"), FALLING)
    w(root, os.path.join(MC.CONCEPTS, "Still", "stage.json"), LEVEL)
    if hold is not None:
        w(root, HOLD, hold)
    if record is not None:
        w(root, os.path.join(MC.CONCEPTS, "Passed", "version", "stage_record.json"), record)
    return root


def lines_by_mod(root):
    return sorted(x.split(" ", 1)[0] for x in MC.needs_lines(MC.read_all(root)))


def t_a_diverging_stage_asks_the_conductor():
    root = tree(mods=("Free",))
    try:
        d = MC.read_all(root)
        lines = MC.needs_lines(d)
        check("a-diverging-stage-asks-the-conductor: the fixture holds a CONVERGING, a FLAT and an UNMEASURED stage",
              d["mods"]["Calm"]["3"]["verdict"] == MC.CONV and d["mods"]["Still"]["3"]["verdict"] == MC.FLAT
              and d["mods"]["Free"]["6"]["verdict"] == MC.UNM, {m: d["mods"][m]["3"]["verdict"] for m in d["mods"]})
        check("a-diverging-stage-asks-the-conductor: one line, for Free's Stage 3 only",
              len(lines) == 1 and lines[0].startswith("Free Stage 3 (Offline build) DIVERGING"), lines)
        check("a-diverging-stage-asks-the-conductor: the line carries open and new by round",
              lines and "open 3 -> 5 -> 8, new 3 -> 3 -> 4" in lines[0], lines)
        check("a-diverging-stage-asks-the-conductor: it pauses nothing and changes no bar",
              lines and "pauses nothing and changes no bar" in lines[0], lines)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_passed_or_held_mod_asks_nothing():
    root = tree(hold={"holds": [{"mod": "Held", "date": "2026-11-16", "said": "hold it"}]},
                record={"mod": "Passed", "version": "0.2.0", "stage": "passed"})
    prev = os.environ.get("RM_OWNER_HOLD_FILE")
    os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(root, HOLD)
    try:
        d = MC.read_all(root)
        check("a-passed-or-held-mod-asks-nothing: only Free asks", lines_by_mod(root) == ["Free"], MC.needs_lines(d))
        check("a-passed-or-held-mod-asks-nothing: quiet names each with its reason",
              d["quiet"] == {"Held": "held by the owner", "Passed": "version 0.2.0 passed"}, d["quiet"])
        check("a-passed-or-held-mod-asks-nothing: their reading is still there",
              all(d["mods"][m]["3"]["verdict"] == MC.DIV for m in ("Held", "Passed"))
              and {r[0] for r in MC.table_rows(d)} >= {"Held", "Passed"}, d["mods"].get("Held"))
        w(root, os.path.join(MC.CONCEPTS, "Passed", "version", "stage_record.json"),
          {"mod": "Passed", "version": "0.3.0", "stage": "offline_build"})
        check("a-passed-or-held-mod-asks-nothing: a next version that runs asks again",
              lines_by_mod(root) == ["Free", "Passed"], MC.needs_lines(MC.read_all(root)))
    finally:
        if prev is None:
            os.environ.pop("RM_OWNER_HOLD_FILE", None)
        else:
            os.environ["RM_OWNER_HOLD_FILE"] = prev
        shutil.rmtree(root, ignore_errors=True)


def t_an_unreadable_record_quiets_nothing():
    everyone = ["Free", "Held", "Passed"]
    for label, hold, record in (("missing", None, None), ("empty", "", ""), ("not JSON", "{holds", "{stage"),
                                ("wrong shape", [{"mod": "Held"}], ["passed"]),
                                ("holds not a list", {"holds": {"mod": "Held"}}, {"stage": ["passed"]})):
        root = tree(hold=hold, record=record)
        prev = os.environ.get("RM_OWNER_HOLD_FILE")
        os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(root, HOLD)
        try:
            got = lines_by_mod(root)
            check("an-unreadable-record-quiets-nothing: %s hold file and stage record" % label, got == everyone, got)
        finally:
            if prev is None:
                os.environ.pop("RM_OWNER_HOLD_FILE", None)
            else:
                os.environ["RM_OWNER_HOLD_FILE"] = prev
            shutil.rmtree(root, ignore_errors=True)


def t_the_tick_reading_carries_the_asks():
    root = tree(mods=("Free",))
    try:
        rd = MC.annotate_reading(root, {"needs_conductor": ["earlier line"], "other": 1})
        nc = rd.get("needs_conductor") or []
        check("the-tick-reading-carries-the-asks: the line follows the lines already there",
              len(nc) == 2 and nc[0] == "earlier line" and nc[1].startswith("Free Stage 3"), nc)
        check("the-tick-reading-carries-the-asks: convergence per mod and stage",
              rd.get("convergence", {}).get("Free", {}).get("3", {}).get("verdict") == MC.DIV
              and rd["convergence"]["Calm"]["3"]["verdict"] == MC.CONV, rd.get("convergence"))
        real = MC.read_all

        def broken(_root=None):
            raise RuntimeError("planted")
        MC.read_all = broken
        try:
            rd2 = MC.annotate_reading(root, {"needs_conductor": ["kept"], "other": 1})
        finally:
            MC.read_all = real
        check("the-tick-reading-carries-the-asks: a failed reading names itself and keeps the rest",
              rd2.get("convergence_error") == "RuntimeError: planted" and rd2.get("needs_conductor") == ["kept"]
              and rd2.get("other") == 1 and "convergence" not in rd2, rd2)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_past_version_asks_nothing():
    root = tempfile.mkdtemp(prefix="maturation_convergence_past_")
    try:
        # Past-version rounds and legacy charges (2026-11-12..13) on a mod now at Preflight of 0.3.0 (opened 2026-12-06)
        w(root, os.path.join(MC.CONCEPTS, "Ek", "stage.json"), {
            "budget": {"charges": [{"ref": "rm-coverage-judge-0", "at": "2026-11-12T08:18:58Z", "tokens": 5}]},
            "coverage_rounds": [
                {"judge": "j1", "at": "2026-11-13T08:34:14Z", "verdict": "not_covered", "gaps": 6, "tags": {"first": 6}},
                {"judge": "j2", "at": "2026-11-13T18:17:04Z", "verdict": "not_covered", "gaps": 5, "tags": {"unfixed": 1, "changed": 4}},
                {"judge": "j3", "at": "2026-11-13T19:59:20Z", "verdict": "not_covered", "gaps": 6, "tags": {"unfixed": 5, "changed": 1}},
            ],
        })
        w(root, os.path.join(MC.CONCEPTS, "Ek", "version", "stage_record.json"), {
            "mod": "Ek", "version": "0.3.0", "stage": "preflight", "since": "2026-12-06T00:55:16-08:00",
            "seeded": {"at": "2026-12-06T00:55:16-08:00", "by": "maturation.py next-version", "from_version": "0.2.0"},
        })
        # Also a mod whose stage_record uses moves (no seeded.from_version) and explicit round version tag
        w(root, os.path.join(MC.CONCEPTS, "Moved", "stage.json"), RISING)
        w(root, os.path.join(MC.CONCEPTS, "Moved", "version", "stage_record.json"), {
            "mod": "Moved", "version": "0.2.0", "stage": "offline_build",
            "moves": [{"from": "0.1.0 at passed", "to": "preflight", "at": "2026-12-01T00:00:00Z",
                       "version_from": "0.1.0", "version_to": "0.2.0"}],
        })
        # Explicit round version tag from an earlier version is also ignored even without seeded/moves.
        w(root, os.path.join(MC.CONCEPTS, "Tagged", "stage.json"), {
            "coverage_rounds": [
                {"judge": "t1", "at": "2026-12-06T09:10:00Z", "version": "0.1.0", "verdict": "not_covered",
                 "gaps": 3, "tags": {"first": 3}},
                {"judge": "t2", "at": "2026-12-06T09:20:00Z", "version": "0.1.0", "verdict": "not_covered",
                 "gaps": 5, "tags": {"unfixed": 3, "late": 2}},
            ],
        })
        w(root, os.path.join(MC.CONCEPTS, "Tagged", "version", "stage_record.json"), {
            "mod": "Tagged", "version": "0.2.0", "stage": "offline_build",
        })
        # First version (from_version UNMEASURED): rounds stay counted
        w(root, os.path.join(MC.CONCEPTS, "First", "stage.json"), RISING)
        w(root, os.path.join(MC.CONCEPTS, "First", "version", "stage_record.json"), {
            "mod": "First", "version": "0.1.0", "stage": "offline_build",
            "seeded": {"at": "2026-11-16T09:00:54-08:00", "by": "maturation.py next-version", "from_version": "UNMEASURED"},
        })
        d = MC.read_all(root)
        check("a-past-version-asks-nothing: past-version Ek, Moved and Tagged read UNMEASURED and ask nothing",
              d["mods"]["Ek"]["3"]["verdict"] == MC.UNM and d["mods"]["Moved"]["3"]["verdict"] == MC.UNM
              and d["mods"]["Tagged"]["3"]["verdict"] == MC.UNM
              and lines_by_mod(root) == ["First"],
              (d["mods"]["Ek"]["3"], d["mods"]["Moved"]["3"], d["mods"]["Tagged"]["3"], MC.needs_lines(d)))
        # Once Ek runs diverging rounds AFTER 0.3.0 opened, those rounds count and raise an ask.
        w(root, os.path.join(MC.CONCEPTS, "Ek", "stage.json"), {
            "coverage_rounds": [
                {"judge": "old1", "at": "2026-11-13T08:34:14Z", "verdict": "not_covered", "gaps": 6, "tags": {"first": 6}},
                {"judge": "new1", "at": "2026-12-06T09:10:00Z", "verdict": "not_covered", "gaps": 3, "tags": {"first": 3}},
                {"judge": "new2", "at": "2026-12-06T09:20:00Z", "verdict": "not_covered", "gaps": 5, "tags": {"unfixed": 3, "late": 2}},
            ],
        })
        d2 = MC.read_all(root)
        check("a-past-version-asks-nothing: current-version rounds after opening ask again (only new rounds counted)",
              d2["mods"]["Ek"]["3"]["verdict"] == MC.DIV and len(d2["mods"]["Ek"]["3"]["rounds"]) == 2
              and lines_by_mod(root) == ["Ek", "First"], (d2["mods"]["Ek"]["3"], MC.needs_lines(d2)))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    t_a_diverging_stage_asks_the_conductor()
    t_a_passed_or_held_mod_asks_nothing()
    t_an_unreadable_record_quiets_nothing()
    t_the_tick_reading_carries_the_asks()
    t_a_past_version_asks_nothing()
    print("ALL PASS" if not FAILS else "FAILED: %s" % ", ".join(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
