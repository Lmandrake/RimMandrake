#!/usr/bin/env python3
"""selftest_scale_style_defs.py — the promises of design/specs/2026-11-28-scale-panel-style-defs/boundary.md.

art_sheet --subjects <ThingStyleDef> drew a 2x2 tank 1 cell wide beside the human (2026-11-22,
RIMMANDRAKE_SIZE_STYLE_DEF_ROWS_TANKS_SHRANK_TO_ONE_CELL): scale_panel.Resolver.size found no ThingDef for a
ThingStyleDef and fell back to 1 cell. Each test here builds a small def dump (the defs.sqlite tables the Resolver
reads) and the deployed mod XML in a temp dir, so it runs on any machine with no live dump."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scale_panel as SP  # noqa: E402

FAILS = []
PID = "mandrake.rm.flowworks"


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def _gd(tex, x, y, off=None):
    g = {"$type": "GraphicData", "texPath": tex, "graphicClass": "Verse.Graphic_Single",
         "drawSize": {"$type": "Vector2", "x": x, "y": y}}
    if off:
        g["drawOffset"] = {"$type": "Vector3", "x": off[0], "y": 0, "z": off[1]}
    return g


def _thing(name, fp, gd, fn):
    return {"defName": name, "category": "Building", "size": {"$type": "IntVec2", "x": fp[0], "z": fp[1]},
            "graphicData": gd, "modContentPack": {"packageId": PID}, "fileName": fn}


def _style(name, gd, fn):
    return {"defName": name, "graphicData": gd, "modContentPack": {"packageId": PID}, "fileName": fn}


DEFS = [
    ("RM_LiquidTank", "ThingDef", _thing("RM_LiquidTank", [2, 2], _gd("T/Scrapper/RM_LiquidTank", 2, 2), "Tank.xml")),
    ("RM_LiquidTank_Industrial", "ThingStyleDef", _style("RM_LiquidTank_Industrial",
                                                         _gd("T/Industrial/RM_LiquidTank", 2, 2), "TankStyles.xml")),
    ("RM_SprinklerHead", "ThingDef", _thing("RM_SprinklerHead", [1, 1], _gd("S/RM_SprinklerHead", 1, 1), "Spr.xml")),
    ("RM_SprinklerHead_Modern", "ThingStyleDef", _style("RM_SprinklerHead_Modern",
                                                        _gd("S/Modern/RM_SprinklerHead", 1, 1), "Spr.xml")),
    # a style a StyleCategoryDef links to a 3x1 bench, though its name starts with the 2x2 tank's
    ("RM_Bench", "ThingDef", _thing("RM_Bench", [3, 1], _gd("B/RM_Bench", 3, 1.5), "Bench.xml")),
    ("RM_LiquidTank_Fancy", "ThingStyleDef", _style("RM_LiquidTank_Fancy", _gd("B/Fancy", 3, 1.5, (0, 0.25)),
                                                    "TankStyles.xml")),
    ("ST_Category", "StyleCategoryDef", {"defName": "ST_Category", "thingDefStyles": [
        {"$type": "ThingDefStyle", "thingDef": "RM_Bench", "styleDef": "RM_LiquidTank_Fancy"}]}),
    # a style with no graphic of its own: the engine draws the thing's graphic
    ("RM_LiquidTank_Plain", "ThingStyleDef", {"defName": "RM_LiquidTank_Plain", "graphicData": None,
                                              "modContentPack": {"packageId": PID}, "fileName": "TankStyles.xml"}),
    # a style of no thing
    ("ZZ_Orphan_Look", "ThingStyleDef", _style("ZZ_Orphan_Look", _gd("Z/Orphan", 2, 3), "Orphan.xml")),
]

XML = {
    "Tank.xml": '<Defs><ThingDef><defName>RM_LiquidTank</defName><graphicData><drawSize>(2,2)</drawSize>'
                '</graphicData><size>(2,2)</size></ThingDef></Defs>',
    "TankStyles.xml": '<Defs><ThingStyleDef><defName>RM_LiquidTank_Industrial</defName><graphicData>'
                      '<drawSize>(2,2)</drawSize></graphicData></ThingStyleDef>'
                      '<ThingStyleDef><defName>RM_LiquidTank_Fancy</defName><graphicData>'
                      '<drawSize>(3,1.5)</drawSize></graphicData></ThingStyleDef>'
                      '<ThingStyleDef><defName>RM_LiquidTank_Plain</defName></ThingStyleDef></Defs>',
    "Spr.xml": '<Defs><ThingDef><defName>RM_SprinklerHead</defName><graphicData><drawSize>(1,1)</drawSize>'
               '</graphicData></ThingDef><ThingStyleDef><defName>RM_SprinklerHead_Modern</defName><graphicData>'
               '<drawSize>(1,1)</drawSize></graphicData></ThingStyleDef></Defs>',
    "Bench.xml": '<Defs><ThingDef><defName>RM_Bench</defName><graphicData><drawSize>(3,1.5)</drawSize>'
                 '</graphicData></ThingDef></Defs>',
}


def _resolver(td: Path):
    mod = td / "Mods" / "FlowWorks"
    (mod / "Defs").mkdir(parents=True)
    for fn, txt in XML.items():
        (mod / "Defs" / fn).write_text(txt)
    db = sqlite3.connect(str(td / "defs.sqlite"))
    db.execute("create table provenance (key text, value text)")
    db.execute("create table mods (load_order int, name text, package_id text, root_dir text)")
    db.execute("create table defs (def_name text, def_type text, json text)")
    db.executemany("insert into provenance values (?, ?)",
                   [("captured_utc", "2026-11-27T16:32:44Z"), ("modlist_fingerprint", "fixture")])
    db.execute("insert into mods values (0, 'RimMandrake: FlowWorks', ?, ?)", (PID, str(mod)))
    db.executemany("insert into defs values (?, ?, ?)",
                   [(n, t, json.dumps({"defName": n, "fields": f})) for n, t, f in DEFS])
    db.commit()
    db.close()
    r = SP.Resolver(td / "defs.sqlite")
    r.SRC_ROOT = td / "no_src"
    return r


def _size(r, name):
    return r.size({"key": name, "defNames": [name], "kind": "building"})


def t_a_style_def_is_sized_on_the_footprint_of_its_thing(r):
    z = _size(r, "RM_LiquidTank_Industrial")
    check(z.get("status") == "measured" and z.get("drawSize") == [2, 2] and z.get("footprint") == [2, 2]
          and "FALLBACK" not in str(z.get("source")),
          f"the industrial tank style is a measured 2x2 quad on the 2x2 footprint: {z.get('drawSize')} "
          f"{z.get('footprint')} {z.get('status')} · {str(z.get('source'))[:160]}")
    check(z.get("kind") == "thing" and z.get("thingDef") == "RM_LiquidTank" and z.get("cells") == 2.0,
          f"it is drawn as a thing of RM_LiquidTank, 2 cells: {z.get('kind')} {z.get('thingDef')} {z.get('cells')}")
    check("XML agrees" in z["source"] and "ThingStyleDef RM_LiquidTank_Industrial" in z["source"],
          "its drawSize is cross-checked against the style's own XML, and the source names the style")
    s = _size(r, "RM_SprinklerHead_Modern")
    check(s.get("drawSize") == [1, 1] and s.get("footprint") == [1, 1] and "FALLBACK" not in str(s.get("source")),
          f"the modern sprinkler head style is a measured 1x1: {s.get('drawSize')} {s.get('footprint')}")


def t_a_style_category_link_beats_the_name(r):
    z = _size(r, "RM_LiquidTank_Fancy")
    check(z.get("thingDef") == "RM_Bench" and z.get("footprint") == [3, 1] and z.get("drawSize") == [3, 1.5]
          and z.get("offset") == [0.0, 0.25] and "StyleCategoryDef ST_Category" in z["source"],
          f"a StyleCategoryDef link wins over the name prefix: {z.get('thingDef')} {z.get('footprint')} "
          f"{z.get('drawSize')} {z.get('offset')}")

    z = r.size({"key": "RM_LiquidTank_Fancy", "defNames": ["RM_LiquidTank"], "kind": "building"})
    check(z.get("thingDef") == "RM_Bench" and z.get("footprint") == [3, 1] and z.get("drawSize") == [3, 1.5]
          and z.get("offset") == [0.0, 0.25],
          f"the style key wins over a ThingDef alias: {z.get('thingDef')} {z.get('footprint')} "
          f"{z.get('drawSize')} {z.get('offset')}")


def t_a_style_with_no_graphic_draws_its_things_graphic(r):
    z = _size(r, "RM_LiquidTank_Plain")
    check(z.get("status") == "measured" and z.get("drawSize") == [2, 2] and z.get("footprint") == [2, 2]
          and "no graphic" in z["source"],
          f"a style with no graphic is sized from its thing's graphic: {z.get('drawSize')} · {z['source'][:90]}")


def t_a_style_of_no_thing_keeps_a_fallback_footprint(r):
    z = _size(r, "ZZ_Orphan_Look")
    check(z.get("status") == "fallback" and z.get("drawSize") == [2, 3] and z.get("footprint") == [1, 1]
          and "FALLBACK" in z["source"],
          f"a style of no thing found keeps its own drawSize on a FALLBACK 1x1 footprint: {z.get('drawSize')} "
          f"{z.get('footprint')} {z.get('status')}")


def t_a_thing_def_row_is_sized_as_before(r):
    z = _size(r, "RM_LiquidTank")
    check(z.get("status") == "measured" and z.get("drawSize") == [2, 2] and z.get("footprint") == [2, 2]
          and "ThingStyleDef" not in z["source"] and z.get("def") == "RM_LiquidTank",
          f"a ThingDef row is sized from its own def, as before: {z.get('drawSize')} {z.get('footprint')}")


def t_a_def_in_no_table_keeps_the_one_cell_fallback(r):
    z = _size(r, "ZZ_Absent")
    check(z.get("status") == "fallback" and z.get("cells") == 1.0 and "1 cell" in z["source"],
          f"a name in no table keeps the 1-cell FALLBACK: {z}")


def main():
    with tempfile.TemporaryDirectory() as td:
        r = _resolver(Path(td))
        for t in (t_a_style_def_is_sized_on_the_footprint_of_its_thing, t_a_style_category_link_beats_the_name,
                  t_a_style_with_no_graphic_draws_its_things_graphic, t_a_style_of_no_thing_keeps_a_fallback_footprint,
                  t_a_thing_def_row_is_sized_as_before, t_a_def_in_no_table_keeps_the_one_cell_fallback):
            try:
                t(r)
            except Exception as e:                       # noqa: BLE001  a crash is a FAIL that names the test
                check(False, f"{t.__name__} raised {type(e).__name__}: {e}")
        r.db.close()
    print(f"{len(FAILS)} failed" if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
