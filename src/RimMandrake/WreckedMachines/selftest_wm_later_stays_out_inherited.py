#!/usr/bin/env python3
"""Regression for T_LATER_STAYS_OUT, row no_wealth_exclusion (bar inv_wealth_exclusion): a building grade that gets its
building or size from a parent def is still read for a zero market value.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_later_stays_out_inherited.py

The danger it guards: the bar says the cell and emanator grades keep market values that count like any building's. Those
grades (RM_WM_PowerCell_*, RM_WM_PsychicEmanator_*) get <building> and <size> from the abstract RM_WM_PowerCellBase and
RM_WM_EmanatorBase. A no_wealth_exclusion row that reads only the def's own fields lets a zero value on them pass
unseen. Blind judge evidence: planted RM_WM_PowerCell_Kludged MarketValue 0 left T_LATER_STAYS_OUT at PASS, rc 0.

CASES (each calls wealth_hits of selftest_wm_later_stays_out.py)
  shipped_clean            a copy of the mod as shipped gives no wealth hit (the fix flags nothing that ships today)
  shipped_cell_kludged     the copy with RM_WM_PowerCell_Kludged at MarketValue 0 gives a hit naming that def
  shipped_emanator_kludged the copy with RM_WM_PsychicEmanator_Kludged at MarketValue 0 gives a hit naming that def
  made_inherits_size       a made mod: an abstract parent holds <size>, its child holds MarketValue 0: a hit on the child
  made_value_from_parent   a made mod: an abstract building parent holds MarketValue 0, its child names none: a hit on the child
  made_item_zero           a made mod: an item (no building, no size, parent outside the mod not a building) at 0: no hit

Exit 0 every case right; 1 a case wrong; 2 COULD NOT LOOK (the mod's Defs could not be copied or parsed).
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_wm_later_stays_out as L  # noqa: E402

MOBILE = os.path.join("Defs", "ThingDefs_Buildings", "Buildings_WreckedMachines_Mobile.xml")


def _copy_mod(d):
    for sub in ("Defs", "Patches", "Source"):
        src = os.path.join(HERE, sub)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(d, sub), ignore=shutil.ignore_patterns("obj", "bin"))


def _zero(d, def_name):
    """Set the MarketValue of `def_name` in the copied Mobile file to 0; the edit must land on that def."""
    p = os.path.join(d, MOBILE)
    s = open(p, encoding="utf-8").read()
    at = s.index("<defName>%s</defName>" % def_name)
    end = s.index("</ThingDef>", at)
    block = s[at:end]
    if block.count("<MarketValue>") != 1:
        raise AssertionError("%s: want one MarketValue in its def, found %d" % (def_name, block.count("<MarketValue>")))
    head, tail = block.split("<MarketValue>", 1)
    block = head + "<MarketValue>0</MarketValue>" + tail.split("</MarketValue>", 1)[1]
    open(p, "w", encoding="utf-8").write(s[:at] + block + s[end:])


def _made(d, xml):
    for sub in ("Defs", "Patches", "Source"):
        os.makedirs(os.path.join(d, sub))
    open(os.path.join(d, "Source", "Clean.cs"), "w").write("class Clean { int value; }\n")
    open(os.path.join(d, "Defs", "M.xml"), "w").write("<Defs>%s</Defs>" % xml)


MADE = {
    "made_inherits_size": ('<ThingDef Name="RM_WM_MadeBase" ParentName="BuildingBase" Abstract="True"><size>(1,2)</size>'
                           '<building /></ThingDef><ThingDef ParentName="RM_WM_MadeBase"><defName>RM_WM_Made_Kludged</defName>'
                           '<statBases><MarketValue>0</MarketValue></statBases></ThingDef>', "RM_WM_Made_Kludged"),
    "made_value_from_parent": ('<ThingDef Name="RM_WM_MadeBase" Abstract="True"><size>(1,1)</size><statBases><MarketValue>0'
                               '</MarketValue></statBases></ThingDef><ThingDef ParentName="RM_WM_MadeBase"><defName>'
                               'RM_WM_Made_Refurbished</defName></ThingDef>', "RM_WM_Made_Refurbished"),
    "made_item_zero": ('<ThingDef ParentName="ResourceBase"><defName>RM_WM_MadeItem</defName><statBases><MarketValue>0'
                       '</MarketValue></statBases></ThingDef>', None),
}


def run_case(name):
    """-> (ok, detail)."""
    d = tempfile.mkdtemp(prefix="wm_later_inh_")
    try:
        want = None
        if name.startswith("shipped"):
            _copy_mod(d)
            want = {"shipped_cell_kludged": "RM_WM_PowerCell_Kludged",
                    "shipped_emanator_kludged": "RM_WM_PsychicEmanator_Kludged"}.get(name)
            if want:
                _zero(d, want)
        else:
            xml, want = MADE[name]
            _made(d, xml)
        hits, _, _ = L.wealth_hits(d)
        if want is None:
            return not hits, "%d hits%s" % (len(hits), ", first %s" % hits[0] if hits else "")
        named = [h for h in hits if want in h]
        return bool(named) and len(hits) == len(named), "%d hits, %d name %s%s" % (len(hits), len(named), want,
                                                                                  ": %s" % hits[:3] if hits else "")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    names = ("shipped_clean", "shipped_cell_kludged", "shipped_emanator_kludged") + tuple(MADE)
    bad = 0
    for n in names:
        try:
            ok, detail = run_case(n)
        except (OSError, ValueError) as e:
            print("T_LATER_STAYS_OUT_INHERITED: COULD NOT LOOK: %s: %s" % (n, e))
            return 2
        bad += not ok
        print("%-25s %s %s" % (n, "PASS" if ok else "FAIL", detail))
    print("T_LATER_STAYS_OUT_INHERITED: %s (%d cases, %d wrong)" % ("FAIL" if bad else "PASS", len(names), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
