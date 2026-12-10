#!/usr/bin/env python3
"""Building art sheets describe placed buildings; ordinary item and fauna metadata remain correct.
Page: design/specs/2026-12-10-building-art-sheet/boundary.md.
"""
import json
import os
import re
import sys
import traceback
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art_sheet as A
import sheet_slots as S
import scale_panel

ASSERT = unittest.TestCase()


def t_buildings_are_placed_buildings():
    slots = S.derive("Cooler", {"category": "Building", "graphicData": {"texPath": "Own/Cooler"}}, {}, [])
    ASSERT.assertEqual(("building", "BUILDING"), (slots[0]["kind"], slots[0]["label"]))
    ASSERT.assertIn("footprint", A.SLOT_DESC[slots[0]["kind"]])


def t_ordinary_items_keep_item_slots():
    slot = S.derive("Meal", {"category": "Item", "graphicData": {"texPath": "Own/Meal"}}, {}, [])[0]
    ASSERT.assertEqual(("item", "ITEM"), (slot["kind"], slot["label"]))
    ASSERT.assertIn("ground", A.SLOT_DESC[slot["kind"]])


def t_effects_omit_unknown_spawn_data():
    effect = A.row_effect({"kind": "building", "commonality_max": None}, 1, 1)
    ASSERT.assertEqual(["building", "1 picture set(s)"], effect.split(" · "))
    fauna = A.row_effect({"kind": "fauna", "layer": "wild", "commonality_max": 0}, 2, 1)
    ASSERT.assertIn("commonality 0", fauna)


def t_subject_brief_describes_subjects():
    brief = A.subject_brief("Coolers", 5)
    ASSERT.assertIn("Coolers", brief)
    ASSERT.assertIn("5 rows", brief)
    ASSERT.assertNotIn("desert sitting 1", brief)
    ASSERT.assertNotIn("ADULT · MALE", brief)


def t_non_roster_building_states_no_canon_entry():
    biome = "SUBJECTS_coolers"
    texture = "Own/Cooler"
    slots = S.derive("Cooler", {"category": "Building", "graphicData": {"texPath": texture}}, {}, [])
    sha = "a" * 64
    index = A.L.Index(events=[
        {"type": "variant", "kind": "repo", "res": texture, "sha": sha},
        {"type": "live", "mod": "Fixture", "rel": f"{texture}.png", "sha": sha},
    ])
    row = {"key": "Cooler", "kind": "building", "label": "Cooler",
           "defNames": ["Cooler"], "canon": {"entry": None}, "art": {"resources": [{"res": texture, "role": "body"}]}}
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        census = directory / "census.json"
        census.write_text(json.dumps({"biomes": {biome: {"subjects": True, "rows": [row]}}}))
        with (
            patch.dict(os.environ, {"ARTPIPE_STATE_DIR": str(directory)}),
            patch.object(A, "BIOME_OUT", directory),
            patch.object(A.L, "ledger_dir", return_value=directory),
            patch.object(A.L, "Index", return_value=index),
            patch.object(A.L, "ensure_stored", return_value=False),
            patch.object(A, "_def_slots", side_effect=lambda name: slots if name == "Cooler" else []),
            patch.object(A.L, "scan_def_slots", return_value={}),
            patch.object(A, "game_extra_texpaths", return_value={}),
            patch.object(A, "canon_base", return_value=({}, "")),
            patch.object(A.SG, "artpipe_dir", return_value=directory),
            patch.object(scale_panel, "Resolver", return_value=None),
            patch.object(A.SG, "enforce", return_value=[]) as gate,
            patch.object(A.SG, "commit"),
        ):
            A.generate_biome(biome, census, directory / "coolers.html", sheet_only=True)
        html = gate.call_args.args[0]
        items = json.loads(re.search(r'<script id="ITEMS" type="application/json">(.*?)</script>', html, re.S).group(1))
        cooler = next(item for item in items if item["id"] == "Cooler")
        graphic = next(graphic for graphic in cooler["graphics"] if graphic["res"] == texture)
        slot = graphic["slot"]
        ASSERT.assertEqual(("building", "BUILDING"), (slot["kind"], slot["label"]))
        ASSERT.assertIn("footprint", slot["desc"])
        ASSERT.assertIn("no canon-library entry", cooler.get("canonTag") or "")
        ASSERT.assertNotIn("not yet checked", cooler["canonTag"])
        ASSERT.assertTrue(A.SG.check_canon({"census_rows": [row], "html": html}, items).ok)


def main():
    tests = (
        t_buildings_are_placed_buildings,
        t_ordinary_items_keep_item_slots,
        t_effects_omit_unknown_spawn_data,
        t_subject_brief_describes_subjects,
        t_non_roster_building_states_no_canon_entry,
    )
    bad = 0
    for test in tests:
        try:
            test()
            print("PASS " + test.__name__)
        except Exception:
            bad += 1
            print("FAIL " + test.__name__)
            traceback.print_exc()
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
