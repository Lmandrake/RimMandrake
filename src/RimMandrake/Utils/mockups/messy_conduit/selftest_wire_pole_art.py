"""Offline regression for rejecting an unusable replacement pole before wiring it."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from PIL import Image, ImageDraw

import wire_pole_art as art


class RewireTests(TestCase):
    def test_missing_right_insulator_preserves_wired_art(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            mast = root / "Industrial" / "AerialMast.png"
            mast.parent.mkdir()
            top = mast.with_name("AerialMastTop.png")
            table = root / "PoleGeometryTable.cs"
            render = root / "render.png"

            pole = Image.new("RGBA", (256, 512))
            draw = ImageDraw.Draw(pole)
            draw.rectangle((120, 10, 135, 511), fill="white")
            draw.rectangle((40, 30, 55, 58), fill="white")
            draw.rectangle((200, 30, 215, 58), fill="white")
            pole.save(mast)
            pole.crop((0, 0, 256, 128)).save(top)
            before = [p.read_bytes() for p in (mast, top)]
            draw.rectangle((200, 30, 215, 58), fill=(0, 0, 0, 0))
            pole.save(render)

            with patch.multiple(art, STY=str(root), TABLE=str(table),
                                LOOKS={"industrial": "Industrial"},
                                KINDS={"mast": art.KINDS["mast"]}), patch.object(
                                    art, "find_render", return_value=str(render)):
                self.assertEqual(art.main([]), 0)
                original_table = table.read_bytes()
                try:
                    art.main(["--rewire"])
                finally:
                    for path, expected in zip((mast, top), before):
                        self.assertTrue(path.read_bytes() == expected, f"{path.name} was overwritten")
                    self.assertEqual(table.read_bytes(), original_table)
                self.assertEqual(art.main(["--check"]), 0)


if __name__ == "__main__":
    main()
