#!/usr/bin/env python3
# selftest-tier: default
"""The play-zoom comparison uses each level's declared draw size."""

from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from selftest_wm_levels_at_glance import readings


def main():
    with TemporaryDirectory() as directory:
        mod = Path(directory)
        (mod / "Defs").mkdir()
        (mod / "Textures").mkdir()
        (mod / "Defs" / "machine.xml").write_text(
            """<Defs>
              <RM_MachineLineDef><key>fixture</key><wrecked>W</wrecked><kludged>K</kludged></RM_MachineLineDef>
              <ThingDef><defName>W</defName><graphicData><texPath>w</texPath><drawSize>(1,1)</drawSize></graphicData></ThingDef>
              <ThingDef><defName>K</defName><graphicData><texPath>k</texPath><drawSize>(2,2)</drawSize></graphicData></ThingDef>
            </Defs>""",
            encoding="utf-8",
        )
        blue = Image.new("RGBA", (16, 16), (0, 0, 255, 255))
        blue.save(mod / "Textures" / "w.png")
        padded = Image.new("RGBA", (32, 32))
        padded.paste(blue, (8, 8))
        padded.save(mod / "Textures" / "k.png")
        actual = readings(mod)["fixture"][0]
        assert actual == 0, f"Identical one-cell squares read {actual:.3f} cells apart"

        blue.save(mod / "Textures" / "k.png")
        actual = readings(mod)["fixture"][0]
        assert actual == 3, f"Enlarging the Kludged square should add 3 cells, got {actual:.3f}"
        for plant in ("same", "lighter"):
            actual = readings(mod, plant=plant)["fixture"][0]
            assert actual == 0, f"Planted {plant} reads {actual:.3f} cells apart"
    print("PASS 4 draw-size comparisons")


if __name__ == "__main__":
    main()
