"""Regression for source renames leaving extra Graphic_Random variants."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

import ash_dusted_look_gen as gen


class AshDustedOutputs(unittest.TestCase):
    def test_source_rename_retires_old_variant(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            source = root / "Grass"
            source.mkdir()
            image = Image.new("RGBA", (32, 32), (255, 128, 0, 255))
            image.save(source / "Old.png")
            retire_calls = []

            def retire(path, *, reason):
                retire_calls.append((Path(path).name, reason))
                Path(path).unlink()

            ledger = SimpleNamespace(install_image=lambda path, img, **kw: img.save(path), retire=retire)
            with patch.object(gen, "TEX", tmp), patch.object(gen, "SOURCES", ("Grass",)), patch.dict(sys.modules, artledger=ledger):
                self.assertEqual(gen.main([]), 0)
                (source / "Old.png").rename(source / "New.png")
                destination = root / "Grass_AshDusted"
                (destination / "Old_AshDusted.png").replace(destination / "New_AshDusted.png")
                image.save(destination / "Old_AshDusted.png")
                self.assertEqual(gen.main(["--check"]), 1, "an extra texture changes the random variant roster")
                self.assertEqual(gen.main([]), 0)
                self.assertEqual(retire_calls, [("Old_AshDusted.png", gen.REASON)])
                self.assertEqual(gen.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
