#!/usr/bin/env python3
"""selftest_ordered_fix_reaches_looks.py - the Conductor's ordered fix reaches the run's fresh read and its looks.

The run RIMMANDRAKE_CENSUS_LEANINGSCRUB_WALK_FIXES_THEN_RERUN_TWO (2026-12-15) was launched with --ordered-fix on
LeaningScrub, which `pipe off` holds. Its brief named the mod only in its commands (`range_live.py rehearse
LeaningScrub`), never by a file path. The launcher reads a mod's name since 11:45 PST that day (c31c42905c), but an
order launched before carries no `mods` and still covered nothing; and a look's judge start through
judge_beside.card_launch_runner (the saved-family look's path) read no order at all.
  GATE     control.gate_order of a run whose order carries no `mods` reads the launcher's brief (RM_BRIEF) as the
           launch reads it (paths, and the gated mod's name); no brief, or a mod it does not name, no cover.
  LOOK     card_launch_runner's admission passes the control off of the mod by the run's order and records one
           ordered_fix act; with no order, and under his owner hold, the look still stops.
No game, no bridge: a throwaway control store. Exit 0 all PASS, 1 a FAIL.
"""
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for d in (HERE, UTILS):
    if d not in sys.path:
        sys.path.insert(0, d)

import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import judge_beside as JB  # noqa: E402

RESULTS = []
UNIT = "rm-detached-bench-ordered-look-probe-1"
ORDER = {"why": "Conductor: evidence for ending the stop on the mod", "by": "conductor"}


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-66s %s" % ("PASS" if ok else "FAIL", name, "" if ok else detail))


def t_gate(tmp):
    with patch.dict(os.environ, {"RM_ROLE_UNIT": ""}):
        a = C.admit({"unit": UNIT, "family": "detached", "mod": None, "ordered_fix": dict(ORDER)})
    case("the direct-line run naming no mod is admitted", a.get("ok"), a)
    brief = os.path.join(tmp, "brief.md")
    with open(brief, "w") as f:
        f.write("Run `range_live.py rehearse ModA --game Steve1` to the judge.\n")
    c = C.read()
    try:
        got = C.gate_order(c, ["ModA"], env={"RM_ROLE_UNIT": UNIT, "RM_BRIEF": brief})
        case("an order with no mods covers the mod its brief's commands name", bool(got) and "ModA" in got["mods"], got)
        got = C.gate_order(c, ["ModA"], env={"RM_ROLE_UNIT": UNIT})
        case("planted: no brief, no cover", got is None, got)
        got = C.gate_order(c, ["ModB"], env={"RM_ROLE_UNIT": UNIT, "RM_BRIEF": brief})
        case("planted: a mod the brief does not name stays uncovered", got is None, got)
    finally:
        c.close()
    return brief


def _bounded(env):
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        raise RuntimeError("probe: the judge process would start here")
    with patch.dict(os.environ, env, clear=False), \
            patch.object(JB, "_write_unit_spend", return_value=None), \
            patch("maturation_dispatch.stage_spend", return_value=(0, 10 ** 9)), \
            patch("maturation_dispatch.load_cfg", return_value={}), \
            patch("maturation_dispatch.account_gate", return_value=(True, "")):
        bounded = JB.card_launch_runner("ModA", "live_game", "opus", 10 ** 9, runner, game=None)
        try:
            bounded(["claude", "-p", "x"])
            return "ran", calls
        except JB.LoopStop as e:
            return "stopped: %s" % (e.args[1] if len(e.args) > 1 else e), calls
        except RuntimeError as e:
            return ("ran" if "probe" in str(e) else "raised %s" % e), calls


def t_look(brief):
    C.switch("mod:ModA", True, "pipe off ModA")
    got, calls = _bounded({"RM_ROLE_UNIT": "", "RM_DETACHED_UNIT": ""})
    case("a look with no order stops at the mod's off", got.startswith("stopped") and not calls, got)
    got, calls = _bounded({"RM_DETACHED_UNIT": UNIT, "RM_BRIEF": brief})
    case("the run's ordered fix passes the mod's off at the judge start", got == "ran" and len(calls) == 1, got)

    def look_acts():
        return [a["id"] for a in C._q("SELECT id, after FROM acts WHERE kind='ordered_fix'")
                if json.loads(a["after"]).get("gate") == "card_look"]

    acts = look_acts()
    case("the pass is one ordered_fix act of the gate card_look", len(acts) == 1, acts)
    C.switch("mod:ModA", True, "his hold", layer="owner", owner_said="hold ModA")
    got, calls = _bounded({"RM_DETACHED_UNIT": UNIT, "RM_BRIEF": brief})
    case("his owner hold still stops the look", got.startswith("stopped") and not calls, got)
    after = look_acts()
    case("the owner-held look records no ordered_fix pass", after == acts, after)


def main():
    tmp = tempfile.mkdtemp(prefix="st_ordered_look_")
    old = os.environ.get("RM_CONTROL_DB")
    db = os.path.join(tmp, "control.db")
    concepts = os.path.join(tmp, "concepts")
    os.makedirs(os.path.join(concepts, "ModA", "version"))
    os.makedirs(os.path.join(concepts, "ModB", "version"))
    os.environ["RM_CONTROL_DB"] = db
    try:
        C.init(db)
        CS.seed_fixture_store(db, steps=("mod-pipeline-steering", "role-models"))
        with patch.dict(os.environ, {"RM_CONTROL_CONCEPTS": concepts}):
            brief = None
            try:
                brief = t_gate(tmp)
                t_look(brief)
            except Exception as e:  # noqa: BLE001 - a case that raises is a red case
                case("gate and look", False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        if old is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = old
        shutil.rmtree(tmp, True)
    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_ordered_fix_reaches_looks: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad),
                                                                  len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
