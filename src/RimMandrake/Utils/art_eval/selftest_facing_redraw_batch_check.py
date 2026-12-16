#!/usr/bin/env python3
"""A west mirror check rejects changed visible colour even when alpha is unchanged."""
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import facing_redraw_batch_check as F


def mirror_compares_visible_colour():
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        east = Image.new("RGBA", (64, 64))
        ImageDraw.Draw(east).polygon([(8, 12), (35, 17), (43, 42), (8, 46)], fill=(120, 90, 60, 255))
        right = east.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        east.save(folder / "east.png")
        right.save(folder / "west.png")
        assert F.mirror_equal(folder / "east.png", folder / "west.png"), "the exact mirror must pass"
        wrong = right.copy()
        for y in range(wrong.height):
            for x in range(wrong.width):
                if wrong.getpixel((x, y))[3]:
                    wrong.putpixel((x, y), (20, 80, 220, 255))
        wrong.save(folder / "wrong.png")
        assert not F.mirror_equal(folder / "east.png", folder / "wrong.png"), "a blue west is not the mirror of a brown east"
        empty = right.copy()
        empty.putalpha(0)
        empty.save(folder / "empty.png")
        assert not F.mirror_equal(folder / "east.png", folder / "empty.png"), "changed alpha must still fail"
    print("PASS mirror_compares_visible_colour: exact mirror passes, changed colour and alpha fail")


if __name__ == "__main__":
    mirror_compares_visible_colour()
