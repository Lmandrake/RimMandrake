"""Offline CLI regressions for rebuilding the intake and outlet art."""
import os
from pathlib import Path
import shutil
import site
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ART = Path(__file__).resolve().parent


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.home = self.root / "home"
        self.art = self.root / "art_source"
        for part in ("Intake", "Outlet"):
            copy = self.art / part
            copy.mkdir(parents=True)
            for path in (ART / part).glob("*.py"):
                shutil.copy(path, copy)
            shutil.copytree(ART / part / "Scrapper", copy / "Scrapper",
                            ignore=shutil.ignore_patterns("source"))
        for name in ("Textures", "Source"):
            (self.root / name).symlink_to(ART.parent / name, target_is_directory=True)
        (self.art / "PumpOblique").symlink_to(ART / "PumpOblique", target_is_directory=True)

    def script(self, path, *args, cwd=None):
        return subprocess.run([sys.executable, str(path), *map(str, args)], cwd=cwd,
                              env={**os.environ, "HOME": str(self.home), "PYTHONUSERBASE": site.USER_BASE, "PYTHONDONTWRITEBYTECODE": "1"},
                              text=True, capture_output=True)

    def protect(self, part, texture, raw):
        directory = self.art / part / "Scrapper"
        paths = sorted(directory.glob(texture))
        self.assertTrue(paths)
        approved = {path: path.read_bytes() for path in paths}
        for name in raw:
            shutil.copy(ART / part / "Industrial" / name, directory / name)
        result = self.script(directory.parent / "cutout.py", "Scrapper")
        for path, original in approved.items():
            self.assertTrue(path.read_bytes() == original, f"{path.name} was overwritten")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid choice", result.stderr)

    def test_intake_protects_scrapper(self):
        self.protect("Intake", "RM_PoolIntake.png", ("raw.png",))

    def test_outlet_protects_scrapper(self):
        self.protect("Outlet", "RM_Outlet_*.png", ("raw.png", "raw_north.png"))

    def test_north_draw_bootstraps_finished_references(self):
        directory = self.art / "Outlet" / "Industrial"
        directory.mkdir()
        for name in ("raw.png", "guide_north.png"):
            shutil.copy(ART / "Outlet" / "Industrial" / name, directory / name)
        helper = self.home / "dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py"
        helper.parent.mkdir(parents=True)
        helper.write_text(
            "import sys\nfrom PIL import Image\n"
            "args = sys.argv\nassert '--dry-run' in args\n"
            "assert Image.open(args[args.index('--image', args.index('--image') + 1) + 1]).size == (1536, 768)\n"
            "print('reference received')\n"
        )
        result = self.script(directory.parent / "draw.py", "--north", "Industrial",
                             directory / "raw_north.png", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("reference received", result.stdout)
        self.assertFalse((directory / "prompt_north.txt").exists(), "a dry run sends nothing, so it records no prompt")
        for facing in ("south", "east"):
            with Image.open(directory / f"RM_Outlet_{facing}.png") as image:
                self.assertEqual(image.size, (512, 512))
        self.assertFalse((directory / "raw_north.png").exists())
        self.assertFalse((directory / "RM_Outlet_west.png").exists())

        shutil.copy(ART / "Outlet" / "Industrial" / "raw_north.png", directory)
        result = self.script(directory.parent / "cutout.py", "Industrial")
        self.assertEqual(result.returncode, 0, result.stderr)
        for facing in ("south", "north", "east", "west"):
            with Image.open(directory / f"RM_Outlet_{facing}.png") as image:
                self.assertEqual(image.size, (512, 512))

    def test_judge_creates_destination(self):
        for look in ("Industrial", "Modern", "Futuristic"):
            for part in ("Intake", "Outlet"):
                shutil.copytree(ART / part / look, self.art / part / look)
        out = self.root / "new" / "judges"
        result = self.script(self.art / "Outlet" / "sheet.py", "--judge", out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(list(out.glob("*.png"))), 9)

    def test_archived_compose_accepts_local_soil_reference(self):
        work = self.root / "staging"
        work.mkdir()
        (work / "fw").symlink_to(ART.parent, target_is_directory=True)
        (work / "pieces").symlink_to(ART / "Outlet" / "Scrapper", target_is_directory=True)
        shutil.copy(work / "pieces" / "RM_Outlet_south.png", work / "old_outlet.png")
        Image.new("RGB", (160, 180), (23, 54, 87)).save(work / "soil.png")
        script = ART / "Outlet/Scrapper/source/compose.py"
        driver = work / "compose_fixture.py"
        driver.write_text(
            "import runpy, sys\nfrom PIL import Image\n"
            "original_open = Image.open\n"
            "def open_local(path, *args, **kwargs):\n"
            "    if str(path).startswith('/mnt/d/ClaudeWork/'):\n"
            "        raise FileNotFoundError(path)\n"
            "    return original_open(path, *args, **kwargs)\n"
            "Image.open = open_local\nscript = sys.argv.pop(1)\n"
            "runpy.run_path(script, run_name='__main__')\n"
        )
        result = self.script(driver, script, "soil.png", cwd=work)
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(work / "outlet.png") as sheet:
            self.assertEqual(sheet.getpixel((30, 84)), (23, 54, 87))


if __name__ == "__main__":
    unittest.main()
