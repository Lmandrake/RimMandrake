#!/usr/bin/env python3
"""Selftest: the art-eval pipeline can judge worn clothing, armour and headgear (template `apparel`): the template parses,
every code it speaks is in the severity policy, the checklist differs by module, and a card without the worn panel is
held. Exit 0 all pass, 1 any fail."""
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
    print(f"selftest_apparel_template: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
