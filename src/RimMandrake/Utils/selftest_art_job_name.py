#!/usr/bin/env python3
"""Selftest for art_job_name.py — the single helper that names every Codex art job."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art_job_name as AJN  # noqa: E402


class TestArtJobName(unittest.TestCase):
    def test_creature_with_size_and_optional_ticket(self):
        self.assertEqual(
            AJN.art_job_name("Heemin, front and back", size_or_view="128 px"),
            "Art: Heemin, front and back (128 px)",
        )
        self.assertEqual(
            AJN.art_job_name(
                "Heemin, front and back",
                size_or_view="128 px",
                ticket="RIMMANDRAKE_RESEAT_HEEMIN_FACINGS_DROPS_WHEN_IT_TURNS",
            ),
            "Art: Heemin, front and back (128 px) · RIMMANDRAKE_RESEAT_HEEMIN_FACINGS_DROPS_WHEN_IT_TURNS",
        )

    def test_building_with_facings(self):
        self.assertEqual(
            AJN.art_job_name("smelter, pristine", size_or_view="4 facings"),
            "Art: smelter, pristine (4 facings)",
        )

    def test_unknown_thing_never_hash_or_prompt(self):
        self.assertEqual(
            AJN.art_job_name(None, job_id="job-42"),
            "Art: unknown thing (job-42)",
        )
        self.assertEqual(
            AJN.art_job_name("64afff17e55d4fd39426d52b7bc914ae", job_id="64afff17e55d4fd39426d52b7bc914ae"),
            "Art: unknown thing (64afff17e55d4fd39426d52b7bc914ae)",
        )
        self.assertEqual(
            AJN.art_job_name("Use $imagegen to draw a weird fish on transparent", job_id="fish-9"),
            "Art: unknown thing (fish-9)",
        )
        self.assertEqual(
            AJN.art_job_name("$imagegen edit something", job_id="e-1"),
            "Art: unknown thing (e-1)",
        )

    def test_from_artpipe_job_creature(self):
        job = {
            "id": "front_back_20261201_RM_Heemin_r3_north",
            "target_def": "RM_Heemin",
            "facing": None,
            "canvas": {"width": 1024, "height": 1024},
            "rimflow_item_id": "RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK",
            "prompt": "Draw a new NORTH / REAR game sprite...",
        }
        self.assertEqual(
            AJN.from_artpipe_job(job),
            "Art: Heemin (north, 1024 px) · RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK",
        )

    def test_from_artpipe_job_building_with_facings(self):
        job = {
            "id": "smelter_pristine_20261201",
            "target_def": "RM_AutomatedSmelter",
            "facings": ["north", "south", "east", "west"],
            "canvas": {"width": 512, "height": 640},
            "prompt": "Draw a building sprite...",
        }
        self.assertEqual(
            AJN.from_artpipe_job(job),
            "Art: Automated Smelter (4 facings, 512x640 px)",
        )

    def test_from_artpipe_job_unknown_hash_id(self):
        job = {
            "id": "925c035585fb4a9eae91dc2c2ddab4f8",
            "prompt": "Use $imagegen to draw something secret",
        }
        self.assertEqual(
            AJN.from_artpipe_job(job),
            "Art: unknown thing (925c035585fb4a9eae91dc2c2ddab4f8)",
        )

    def test_from_out_path_inferred_and_hash_guard(self):
        self.assertEqual(
            AJN.from_out_path(Path("/tmp/raw/RM_Heemin_north_raw_1796190000.png")),
            "Art: Heemin (north)",
        )
        self.assertEqual(
            AJN.from_out_path(
                Path("/tmp/raw/A_south.png"),
                thing="smelter, pristine",
                size_or_view="south",
                ticket="RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE",
            ),
            "Art: smelter, pristine (south) · RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE",
        )
        self.assertEqual(
            AJN.from_out_path(Path("/tmp/raw/a1b2c3d4e5f60718293a4b5c6d7e8f90.png")),
            "Art: unknown thing (a1b2c3d4e5f60718293a4b5c6d7e8f90)",
        )

    def test_write_item_txt_and_unit_description(self):
        name = AJN.art_job_name("Heemin, front and back", size_or_view="128 px")
        with tempfile.TemporaryDirectory() as td:
            p = AJN.write_item_txt(Path(td), name)
            self.assertEqual(p, Path(td) / "item.txt")
            self.assertEqual(p.read_text(encoding="utf-8"), name + "\n")
        self.assertEqual(AJN.unit_description(name), name)


if __name__ == "__main__":
    unittest.main()
