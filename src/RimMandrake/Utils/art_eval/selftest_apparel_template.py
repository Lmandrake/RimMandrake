#!/usr/bin/env python3
"""Selftest: the art-eval pipeline can judge worn clothing, armour and headgear (template `apparel`), carried weapons
(template `weapon`) and
items (template `item`) and droids (template `droid`): the template parses, every code it speaks is in the severity policy, the checklist differs by
module, and a card without the panel that shows it on a person is held. Exit 0 all pass, 1 any fail."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import policy as P  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  {detail}"))
    if not cond:
        FAILS.append(name)


def main() -> int:
    check("apparel is a template", "apparel" in P.TEMPLATES, P.TEMPLATES)
    check("shadow settings cover it", "apparel" in P.DEFAULT_SETTINGS["shadow"])
    tpl, pol = P.load_template("apparel"), P.load_policy()
    check("every checklist code is in the severity policy", all(c["code"] in pol["codes"] for c in tpl["checklist"]),
          [c["code"] for c in tpl["checklist"] if c["code"] not in pol["codes"]])
    check("drift too small to see never blocks, a different garment does",
          pol["codes"]["GARMENT_DRIFT"]["default"] == "polish" and pol["codes"]["F_INCONSISTENT"]["default"] == "blocking")
    ids = {m: {c["id"] for c in P.checklist_for(tpl, m, set())} for m in ("garment", "partial", "headgear")}
    check("only headgear is asked for its face opening", "FACE_OPEN" in ids["headgear"] and "FACE_OPEN" not in ids["garment"], ids)
    check("partial cover is not asked to cover the body", "COVERS" in ids["garment"] and "COVERS" not in ids["partial"], ids)
    full = {k: 1 for k in ("south", "east", "north", "facings", "assembled")}
    check("a card with every panel proceeds", P.pre_route({"module": "garment", "panels": full}, tpl, None) is None)
    bare = {k: 1 for k in full if k != "assembled"}
    check("a card without the worn panel is held", P.pre_route({"module": "garment", "panels": bare}, tpl, None) == "HOLD_INPUT")
    check("weapon is a template", "weapon" in P.TEMPLATES)
    wpn = P.load_template("weapon")
    check("every weapon code is in the severity policy", all(c["code"] in pol["codes"] for c in wpn["checklist"]),
          [c["code"] for c in wpn["checklist"] if c["code"] not in pol["codes"]])
    check("a weapon that points wrong in the hand blocks", pol["codes"]["WEAPON_AIM"]["default"] == "blocking")
    check("a weapon with both pictures proceeds", P.pre_route({"module": "ranged", "panels": {"single": 1, "scale": 1}}, wpn, None) is None)
    check("a weapon without its held picture is held", P.pre_route({"module": "ranged", "panels": {"single": 1}}, wpn, None) == "HOLD_INPUT")
    check("droid is a template", "droid" in P.TEMPLATES)
    dr = P.load_template("droid")
    check("every droid code is in the severity policy", all(c["code"] in pol["codes"] for c in dr["checklist"]),
          [c["code"] for c in dr["checklist"] if c["code"] not in pol["codes"]])
    check("a droid without the in-game panel is held", P.pre_route({"module": "droid", "panels": bare}, dr, None) == "HOLD_INPUT"
          and P.pre_route({"module": "droid", "panels": full}, dr, None) is None)
    itm = P.load_template("item")
    check("every item code is in the severity policy", all(c["code"] in pol["codes"] for c in itm["checklist"]),
          [c["code"] for c in itm["checklist"] if c["code"] not in pol["codes"]])
    check("an item without its picture beside a person is held", P.pre_route({"module": "pile", "panels": {"single": 1}}, itm, None) == "HOLD_INPUT"
          and P.pre_route({"module": "pile", "panels": {"single": 1, "scale": 1}}, itm, None) is None)
    import runner as RN
    new = {"WEARER_PAINTED", "WEARER_UNCOVERED", "GARMENT_DRIFT", "HEAD_DRIFT", "WEAPON_AIM", "DROID_DRIFT"}
    seen = {t: {c for c in new if f"`{c}`" in RN.codes_table(pol, P.load_template(t)["checklist"], t)} for t in P.TEMPLATES}
    check("a creature reviewer never reads a head, clothing or weapon code; each of those reviewers reads its own",
          seen == dict(creature=set(), plant=set(), machine=set(), item=set(), droid={"DROID_DRIFT"}, head={"HEAD_DRIFT"}, weapon={"WEARER_PAINTED", "WEAPON_AIM"},
                       apparel={"WEARER_PAINTED", "WEARER_UNCOVERED", "GARMENT_DRIFT"}), seen)
    print(f"selftest_apparel_template: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
