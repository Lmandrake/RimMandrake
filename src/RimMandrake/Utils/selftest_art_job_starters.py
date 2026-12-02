#!/usr/bin/env python3
"""Selftest proving every RimMandrake art starter names its Codex job via art_job_name and writes item.txt."""
from __future__ import annotations

import importlib.util
import json
import os
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
UTILS = REPO / "src/RimMandrake/Utils"
ARTPIPE = UTILS / "artpipe"
ART = UTILS / "art"
for p in (str(UTILS), str(ARTPIPE), str(ART)):
    if p not in sys.path:
        sys.path.insert(0, p)

import art_job_name as AJN  # noqa: E402
import artpiped  # noqa: E402
import imagecall  # noqa: E402
import facing_regen  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class TestArtJobStarters(unittest.TestCase):
    def test_artpiped_and_imagecall_write_item_txt_and_pass_job_name(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_png = root / "_artsrc" / "front_back_20261201_RM_Heemin_r3_north" / "out.png"
            out_png.parent.mkdir(parents=True)
            active = root / "active"
            active.mkdir()
            schema = root / "schema.json"
            schema.write_text("{}\n")
            (root / "gem.py").write_text("# stub\n")
            worker = root / "fake_worker.py"
            seen_json = root / "seen.json"
            worker.write_text(
                "import json, os, sys\n"
                f"open({str(seen_json)!r}, 'w').write(json.dumps({{'argv': sys.argv[1:], 'env': os.environ.get('RM_ART_JOB_NAME')}}))\n"
                "sys.stderr.write('[image] VERDICT=ANSWERED KIND=answered exit=0\\n')\n"
            )
            job = {
                "id": "front_back_20261201_RM_Heemin_r3_north",
                "target_def": "RM_Heemin",
                "canvas": {"width": 1024, "height": 1024},
                "rimflow_item_id": "RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK",
                "prompt": "Draw a new NORTH sprite of Heemin",
            }
            expected = AJN.from_artpipe_job(job)
            slots: queue.Queue = queue.Queue()
            slots.put(0)
            ctx = artpiped.RunCtx(
                active_dir=active,
                done_dir=root / "done",
                failed_dir=root / "failed",
                artsrc_dir=root / "_artsrc",
                worker_script=worker,
                validator_script=root / "val.py",
                manifest_schema=schema,
                timeout_generate=30,
                timeout_edit=30,
                reasoning_effort="low",
                verbose=False,
                slots=slots,
                gemini_worker_script=root / "gem.py",
                gemini_timeout=30,
                throughput_log=root / "t.jsonl",
                codex_home=root,
                workers_count=1,
            )
            with mock.patch.object(artpiped.codex_grumpiness, "read_meters", return_value={"ok": False}), \
                 mock.patch.object(ctx, "meter_home", return_value=root):
                artpiped.process_codex_job(job, job["id"], None, out_png, ctx)
            item_txt = out_png.parent / "item.txt"
            self.assertTrue(item_txt.is_file(), "artpiped must write item.txt in the job folder")
            self.assertEqual(item_txt.read_text(encoding="utf-8").strip(), expected)
            seen = json.loads(seen_json.read_text(encoding="utf-8"))
            self.assertEqual(seen["env"], expected)
            self.assertIn("--job-name", seen["argv"])
            self.assertEqual(seen["argv"][seen["argv"].index("--job-name") + 1], expected)

    def test_facing_regen_writes_item_txt_and_passes_job_name(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            east = root / "RM_Heemin_east.png"
            south = root / "RM_Heemin_south.png"
            east.write_bytes(b"png")
            south.write_bytes(b"png")
            row = {
                "texPath": "Things/Pawn/Animal/RM_Heemin/RM_Heemin",
                "files": {"east": str(east), "south": str(south), "north": str(root / "RM_Heemin_north.png")},
            }
            captured = {}

            def fake_run(cmd, **kw):
                captured["cmd"] = cmd
                captured["env"] = kw.get("env")
                return mock.Mock(returncode=0, stdout="", stderr="")

            with mock.patch.object(facing_regen.subprocess, "run", side_effect=fake_run):
                facing_regen.gen(row, "north", root / "job", "", "standing", 120)

            item_txt = root / "job" / "item.txt"
            self.assertTrue(item_txt.is_file(), "facing_regen must write item.txt")
            text = item_txt.read_text(encoding="utf-8").strip()
            self.assertEqual(text, "Art: Heemin (north)")
            self.assertIn("--job-name", captured["cmd"])
            self.assertEqual(captured["cmd"][captured["cmd"].index("--job-name") + 1], text)

    def test_flowworks_nextart_common_writes_item_txt_and_passes_job_name(self):
        mod = _load_module("fw_nextart_common", REPO / "src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/common.py")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "tar_refinery_south.png"
            captured = {}

            def fake_call(cmd, **kw):
                captured["cmd"] = cmd
                captured["env"] = kw.get("env")
                return 0

            with mock.patch.object(mod.subprocess, "call", side_effect=fake_call):
                mod.codex_one(out, "Draw a tar refinery")

            item_txt = out.parent / "item.txt"
            self.assertTrue(item_txt.is_file(), "FlowWorks common.codex_one must write item.txt")
            text = item_txt.read_text(encoding="utf-8").strip()
            self.assertTrue(text.startswith("Art: tar refinery (south)"), text)
            self.assertIn(mod.ITEM, text)
            self.assertIn("--job-name", captured["cmd"])
            self.assertEqual(captured["cmd"][captured["cmd"].index("--job-name") + 1], text)

    def test_smelter_pristine_codex_one_writes_item_txt_and_passes_job_name(self):
        mod = _load_module(
            "wm_smelter_pristine",
            REPO / "src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_pristine/pristine.py",
        )
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "A_south.png"
            captured = {}

            def fake_call(cmd, **kw):
                captured["cmd"] = cmd
                captured["env"] = kw.get("env")
                return 0

            with mock.patch.object(mod.subprocess, "call", side_effect=fake_call):
                mod.codex_one(out, "Draw smelter", [], job_name=AJN.art_job_name("smelter, pristine", size_or_view="south"))

            item_txt = out.parent / "item.txt"
            self.assertTrue(item_txt.is_file(), "smelter pristine.codex_one must write item.txt")
            text = item_txt.read_text(encoding="utf-8").strip()
            self.assertEqual(text, "Art: smelter, pristine (south)")
            self.assertIn("--job-name", captured["cmd"])
            self.assertEqual(captured["cmd"][captured["cmd"].index("--job-name") + 1], text)

            # Default call (without explicit job_name, e.g. from grades.py/lights.py) still names via art_job_name
            out2 = Path(td) / "Kludged_north.png"
            with mock.patch.object(mod.subprocess, "call", side_effect=fake_call):
                mod.codex_one(out2, "Draw smelter kludged", [])
            text2 = item_txt.read_text(encoding="utf-8").strip()
            self.assertTrue(text2.startswith("Art: "), text2)
            self.assertIn("north", text2)
            self.assertIn("--job-name", captured["cmd"])

    def test_other_hand_art_starters_reference_art_job_name_and_write_item_txt(self):
        starters = [
            REPO / "src/RimMandrake/WreckedMachines/Source/briefs.py",
            REPO / "src/RimMandrake/Graffiti/art_source/manifest.py",
            REPO / "src/RimMandrake/FlowWorks/art_source/BridgeRedraw/bridge_redraw.py",
            REPO / "src/RimMandrake/FlowWorks/art_source/PumpOblique/v2/render.py",
            REPO / "src/RimMandrake/FlowWorks/art_source/LookOptions_2026-11-22/generated/gen_tanks.py",
            REPO / "src/RimMandrake/FlowWorks/art_source/TankTall/v4/gen_picked.py",
            REPO / "src/RimMandrake/Utils/mockups/messy_conduit/round5_art_jobs.py",
            REPO / "src/RimMandrake/Utils/mockups/messy_conduit/round6_art_jobs.py",
        ]
        for path in starters:
            src = path.read_text(encoding="utf-8")
            self.assertIn("art_job_name", src, f"{path} must call art_job_name")
            self.assertIn("--job-name", src, f"{path} must pass --job-name to codex_image.py")
            if path.name != "briefs.py":
                self.assertIn("write_item_txt", src, f"{path} must write item.txt via art_job_name.write_item_txt")


if __name__ == "__main__":
    unittest.main()
