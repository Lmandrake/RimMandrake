#!/usr/bin/env python3
"""Regression test for _artsrc/tusken/cut.py: things(w) gates Icon on gen/head_male.png,
not on tex/Head_MaleA_south.png (which pawn() writes concurrently in ProcessPoolExecutor).
"""
import argparse
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "_artsrc" / "tusken"))
import cut  # noqa: E402


def make_three_view_sheet(path: Path):
    im = Image.new("RGBA", (900, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(3):
        x0 = 60 + i * 280
        d.rectangle((x0, 50, x0 + 180, 240), fill=(209, 157, 104, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def t_icon_built_without_prior_head_tex():
    with tempfile.TemporaryDirectory(prefix="tusken_cut_fresh_") as td:
        w = Path(td)
        make_three_view_sheet(w / "gen" / "head_male.png")
        label, done = cut.things(w)
        assert label == "things", f"unexpected label {label!r}"
        assert "Icon" in done, f"Icon missing from done when gen/head_male.png exists without tex/Head_MaleA_south.png: {done}"
        icon = w / "tex" / "Icon.png"
        assert icon.exists(), "tex/Icon.png was not written on a fresh work dir"
        with Image.open(icon) as im:
            assert im.size == (256, 256), f"unexpected Icon size {im.size}"
            assert im.getchannel("A").getbbox() is not None, "Icon is completely transparent"


def t_stale_head_tex_without_gen_sheet_does_not_crash():
    with tempfile.TemporaryDirectory(prefix="tusken_cut_stale_") as td:
        w = Path(td)
        (w / "gen").mkdir(parents=True, exist_ok=True)
        (w / "tex").mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (512, 512), (209, 157, 104, 255)).save(w / "tex" / "Head_MaleA_south.png")
        label, done = cut.things(w)
        assert label == "things", f"unexpected label {label!r}"
        assert "Icon" not in done, f"Icon should not be built without gen/head_male.png: {done}"
        assert not (w / "tex" / "Icon.png").exists(), "tex/Icon.png should not exist without gen/head_male.png"


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    t_icon_built_without_prior_head_tex()
    t_stale_head_tex_without_gen_sheet_does_not_crash()
    print("PASS cut.things() gates Icon on gen/head_male.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
