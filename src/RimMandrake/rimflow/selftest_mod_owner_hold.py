#!/usr/bin/env python3
"""Selftest of the owner's hold (mod_owner_hold.py; item RIMMANDRAKE_HOLD_SIX_BIOME_MODS_ONLY_PYRELANDS_STAYS). The owner,
2026-11-16: "And stop the new biome mods work. Only Pyrelands as a biome mod right now." A held mod: the Dispatch tick
launches nothing on it (decide, the steward layer and the pilot holders never see it), the Designer chain sweep, the
harvest chain and a pending run-now skip it, the Designer stall reader and the idle reading leave it out, and status
prints HELD BY OWNER with his words, date and the lift command. Unheld mods are untouched. Pure: temp files, fakes."""
import atexit
import json
import os
import shutil
import stat
import sys
import tempfile
import time

import re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
FAILS = []
_TEMP_DIRS = []
SIX = ("Contagion", "Cauldron", "FeverWood", "GelatinousSlime", "LeaningScrub", "Stillsand")
# the 2026-11-16 ruling names only Pyrelands as never held; any other mod he may hold later (Graffiti, 2026-11-18)
UNTOUCHED = ("Pyrelands", "PyrelandsMechanics")
WORDS = "And stop the new biome mods work. Only Pyrelands as a biome mod right now."


def _mkdtemp(prefix):
    d = tempfile.mkdtemp(prefix=prefix)
    _TEMP_DIRS.append(d)
    return d


def _cleanup_temps():
    while _TEMP_DIRS:
        shutil.rmtree(_TEMP_DIRS.pop(), ignore_errors=True)


atexit.register(_cleanup_temps)


def check(ok, msg):
    print("%s %s" % ("ok  " if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def temp_holds(mods):
    p = os.path.join(_mkdtemp("owner_hold_"), "mod_owner_hold.json")
    with open(p, "w") as f:
        json.dump({"holds": [{"mod": m, "date": "2026-11-16", "said": WORDS} for m in mods]}, f)
    os.environ["RM_OWNER_HOLD_FILE"] = p
    # each fixture its own control store (control.py): a lift recorded there is part of the fixture it lifted
    os.environ["RM_CONTROL_DB"] = os.path.join(os.path.dirname(p), "control.db")
    import control
    control.init(os.environ["RM_CONTROL_DB"])
    return p


def test_the_shipped_list():
    import mod_owner_hold as OH
    os.environ.pop("RM_OWNER_HOLD_FILE", None)
    hs = OH.load(OH.PATH)    # the shipped file alone: pipe's live switches (pipeline_control) are not shipped
    check(set(SIX) <= set(hs), "owner_hold.json holds the six biome mods: %s" % sorted(hs))
    check(not OH.held("Pyrelands", hs), "Pyrelands: not held")
    pm = OH.held("PyrelandsMechanics", hs) or {}
    check(pm.get("date") == "2026-11-26" and "faction work" in (pm.get("said") or "") and not pm.get("design_allowed"),
          "PyrelandsMechanics (the Deep Desert Tribes): held with his words of 2026-11-26, no design pass: %r" % pm)
    check(all("Only Pyrelands" in hs[m]["said"] and hs[m]["date"] == "2026-11-16" for m in SIX if m in hs),
          "each of the six carries his words and the date 2026-11-16")
    check(all(h.get("said") and re.fullmatch(r"\d{4}-\d\d-\d\d", h.get("date") or "") for h in hs.values()),
          "every hold carries his words and a date")
    check(OH.held("/home/x/design/concepts/Cauldron/", hs) and OH.held("RimMandrake/Stillsand", hs),
          "a concept path or a RimMandrake/ name matches by its last part")
    s = OH.status(hs["Cauldron"])
    check(s.startswith("HELD BY OWNER 2026-11-16") and "owner_hold.py lift Cauldron" in s, "status line: %s" % s)


def test_unreadable_raises():
    import mod_owner_hold as OH
    p = temp_holds([])
    with open(p, "w") as f:
        f.write("{not json")
    try:
        OH.load()
        check(False, "an unparsable hold file raises Unreadable")
    except OH.Unreadable:
        check(True, "an unparsable hold file raises Unreadable (never a calm 'no holds')")
    with open(p, "w") as f:
        json.dump({"holds": [{"mod": "X", "date": "2026-11-16"}]}, f)
    try:
        OH.load()
        check(False, "a hold without his words raises")
    except OH.Unreadable:
        check(True, "a hold without his words raises Unreadable")


def test_lift():
    import mod_owner_hold as OH
    p = temp_holds(["ModOne", "ModTwo"])
    OH.lift("ModOne", "lift it")
    hs = OH.load()
    check(sorted(hs) == ["ModTwo"] and json.load(open(p))["lifted"][0]["lifted_said"] == "lift it",
          "lift removes one mod and keeps the record of his lifting words")


def main():
    for t in (test_the_shipped_list, test_unreadable_raises, test_lift):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    os.environ.pop("RM_OWNER_HOLD_FILE", None)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
