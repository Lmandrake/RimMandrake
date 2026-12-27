"""Offline regressions for the pit-pipe art tools, in the four looks."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LOOKS = {"Scrapper": HERE / "pieces", **{k: HERE / "pieces" / k for k in ("Industrial", "Modern", "Futuristic")}}


class PitPipesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.enterClassContext(patch.dict(os.environ, {"PITPIPES_WORK": scratch}))

    def run_script(self, script, *args, **env):
        result = subprocess.run(
            [sys.executable, str(HERE / script), *map(str, args)],
            env={**os.environ, **env}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_flat_bank_keeps_shipped_pixels(self):
        import pipe3d as p

        a, *_ = p.assembly("W", 4, fit="none", box=(-.5, -23.75 / p.PX, -.25, 24.25 / p.PX))
        rendered = np.asarray(p.img(p.down(a)))
        np.testing.assert_array_equal(rendered[7:41, 20, :3], p.TILE[1:35, p.PX - 112])

    def test_dive_ends_at_requested_depth(self):
        from shape_sheet import ground_path

        points, _, _, depth = ground_path("W", D=.30)
        self.assertAlmostEqual(depth[-1], .30)
        self.assertAlmostEqual(points[-1, 1], -.18)

    def test_build_writes_inside_pieces_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            pieces = Path(tmp) / "pieces"
            self.run_script("build_pieces.py", PIECES=str(pieces), PITPIPES_WORK=tmp)
            for name in ("rim_side.png", "ground_E.png", "sizes.json"):
                self.assertTrue((pieces / name).is_file(), name)
            self.assertTrue((Path(tmp) / "pieces.png").is_file())

    def test_build_makes_the_committed_pieces_of_every_look(self):
        """No look's pieces drift from their paint and tools. One level of 255 is allowed: the approved copper ground pieces differ by that."""
        with tempfile.TemporaryDirectory() as tmp:
            runs = {look: subprocess.Popen(
                [sys.executable, str(HERE / "build_pieces.py")], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                env={**os.environ, "PITPIPES_LOOK": look, "PIECES": f"{tmp}/{look}/", "PITPIPES_WORK": f"{tmp}/w_{look}"})
                for look in LOOKS}
            for look, run in runs.items():
                _, said = run.communicate()
                self.assertEqual((run.returncode, said), (0, ""), look)
                built_files = sorted(path for path in Path(tmp, look).iterdir()
                                     if path.is_file() and path.suffix in {".png", ".json"})
                kept_names = {path.name for path in LOOKS[look].iterdir()
                              if path.is_file() and path.suffix in {".png", ".json"}}
                self.assertEqual({path.name for path in built_files}, kept_names, look)
                for built in built_files:
                    kept = LOOKS[look] / built.name
                    if built.suffix == ".json":
                        self.assertEqual(json.loads(built.read_text()), json.loads(kept.read_text()), look)
                        continue
                    with Image.open(built) as new, Image.open(kept) as old:
                        far = np.abs(np.asarray(new).astype(int) - np.asarray(old).astype(int)).max()
                    self.assertLessEqual(far, 1, f"{look} {built.name}")

    def test_every_look_has_the_copper_names_canvases_and_anchors(self):
        def facts(folder):
            canvas = {}
            for path in folder.glob("*.png"):
                with Image.open(path) as image:
                    canvas[path.name] = image.size
            return canvas, json.loads((folder / "sizes.json").read_text())

        copper = facts(LOOKS["Scrapper"])
        self.assertEqual(len(copper[0]), 20)
        for look, folder in LOOKS.items():
            self.assertEqual(facts(folder), copper, look)

    def test_wall_run_has_the_shipped_girth_and_colour(self):
        """The run is as thick as the shipped pipe, and a level piece has the shipped colour at each place across it."""
        for look, folder in LOOKS.items():
            if look == "Scrapper":
                continue
            run = np.asarray(Image.open(folder / "run_side.png").convert("RGBA")).astype(float)
            self.assertAlmostEqual(run[:, 40, 3].sum() / 255, 36, delta=1.0, msg=look)
            code = "import json,pipe3d; print(json.dumps(pipe3d.PROF.tolist()))"
            out = subprocess.run([sys.executable, "-c", code], cwd=HERE, check=True, capture_output=True, text=True,
                                 env={**os.environ, "PITPIPES_LOOK": look}).stdout
            shipped = np.array(json.loads(out))
            level = np.asarray(Image.open(folder / "ground_W.png").convert("RGB")).astype(float)[114:150, 45:80].mean(1)
            self.assertLess(np.abs(level[2:34] - shipped[2:34]).mean(), 8, look)

    def test_an_unknown_look_is_refused_by_name(self):
        run = subprocess.run([sys.executable, "-c", "import pipe3d"], cwd=HERE, capture_output=True, text=True,
                             env={**os.environ, "PITPIPES_LOOK": "Brass"})
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Brass", run.stderr)

    def test_north_cli_uses_copper_even_with_a_different_look_selected(self):
        with tempfile.TemporaryDirectory() as tmp:
            copper = Path(tmp) / "copper.png"
            modern = Path(tmp) / "modern-env.png"
            for args in (("plain", 4, "Soil"), ("sheet",)):
                with self.subTest(args=args):
                    self.run_script("north.py", *args, copper, PITPIPES_LOOK="Scrapper")
                    self.run_script("north.py", *args, modern, PITPIPES_LOOK="Modern")
                    with Image.open(copper) as expected, Image.open(modern) as actual:
                        self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_today_scene_needs_no_new_pieces(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "today.png"
            self.run_script("scene.py", 4, "Soil", "today", out,
                            PIECES=str(Path(tmp) / "unbuilt"), PITPIPES_WORK=tmp)
            with Image.open(out) as image:
                self.assertEqual(image.size, (1320, 1320))

    def test_today_joins_has_a_pit_floor_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "today.png"
            # The old collar and outlet are outside the current asset set and
            # outside the floor-run sample. Supply fixtures for the comparison.
            image_open = Image.open

            def open_with_legacy_assets(path, *args, **kwargs):
                if Path(path).name in {"BuriedPipe_Collar.png", "RM_Outlet.png"} and not Path(path).exists():
                    return Image.new("RGBA", (264, 264))
                return image_open(path, *args, **kwargs)

            with patch.object(Image, "open", open_with_legacy_assets), patch.object(
                sys, "argv", ["joins.py", "today", str(out)]
            ):
                runpy.run_path(str(HERE / "joins.py"))
            import scene

            z = 2.5 - .36
            y = round((9 - z) * scene.PX) - 18
            x = 3 * scene.PX
            with Image.open(out) as image:
                run = np.asarray(image)[y:y + 36, x:x + scene.PX]
            straight = scene.tile(10)[114:150]
            opaque = straight[..., 3] == 255
            self.assertTrue(opaque.any())
            expected = np.floor(straight[..., :3][opaque] * scene.tone(4) + .5)
            np.testing.assert_array_equal(run[opaque], expected)

    def test_sheet_depths_and_labels_agree(self):
        colors = {4: (190, 60, 10), 20: (10, 80, 190)}
        labels = {}
        from PIL import ImageDraw

        draw_text = ImageDraw.ImageDraw.text

        def text(draw, xy, label, *args, **kwargs):
            if "deep" in label:
                labels[label] = xy
            return draw_text(draw, xy, label, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sheet.png"
            for ground in ("Soil", "PavedTile"):
                for mode in ("today", "new"):
                    for depth, color in colors.items():
                        Image.new("RGB", (1320, 1320), color).save(
                            Path(tmp) / f"s_{mode}_{depth}_{ground}.png")
            with patch("pipe3d.WORK", tmp + "/"), patch.object(
                ImageDraw.ImageDraw, "text", text
            ), patch.object(sys, "argv", ["sheet.py", str(out)]):
                runpy.run_path(os.environ.get("PITPIPES_SHEET_TEST_SCRIPT", str(HERE / "sheet.py")))
            with Image.open(out) as image:
                for label, depth in (("2 m\ndeep", 4), ("10 m\ndeep", 20)):
                    _, y = labels[label]
                    for x in (300, 1316, 2356, 3372):
                        self.assertEqual(image.getpixel((x, int(y))), colors[depth])


if __name__ == "__main__":
    unittest.main()
