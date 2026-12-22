#!/usr/bin/env python3
"""cut.py things() reads gen/head_male.png for tex/Icon.png without racing pawn() on tex/Head_MaleA_south.png.
The harm: on a clean work dir where things() runs alongside pawn() in ProcessPoolExecutor, checking tex/Head_MaleA_south.png
skips tex/Icon.png and breaks place.py; conversely, a stale tex/Head_MaleA_south.png without gen/head_male.png crashes."""
import argparse
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cut  # noqa: E402


def _make_three_view_sheet(path):
    im = Image.new("RGBA", (600, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x0 in (40, 240, 440):
        d.rectangle((x0, 40, x0 + 100, 160), fill=(180, 140, 100, 255))
    im.save(path)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    fails = []
    with tempfile.TemporaryDirectory(prefix="selftest_tusken_cut_") as td:
        w = Path(td) / "clean"
        (w / "gen").mkdir(parents=True)
        _make_three_view_sheet(w / "gen" / "head_male.png")
        _, done = cut.things(w)
        icon = w / "tex" / "Icon.png"
        if "Icon" not in done or not icon.exists():
            fails.append("clean work dir with gen/head_male.png did not write tex/Icon.png")
        elif Image.open(icon).size != (256, 256):
            fails.append(f"tex/Icon.png size {Image.open(icon).size}, expected (256, 256)")

        stale = Path(td) / "stale"
        (stale / "gen").mkdir(parents=True)
        (stale / "tex").mkdir(parents=True)
        Image.new("RGBA", (16, 16), (0, 0, 0, 0)).save(stale / "tex" / "Head_MaleA_south.png")
        try:
            _, stale_done = cut.things(stale)
            if "Icon" in stale_done or (stale / "tex" / "Icon.png").exists():
                fails.append("stale tex/Head_MaleA_south.png without gen/head_male.png should not write Icon")
        except FileNotFoundError as exc:
            fails.append(f"stale tex/Head_MaleA_south.png without gen/head_male.png crashed: {exc}")

    print("\n".join("FAIL " + f for f in fails) or "PASS cut.things() gates Icon.png on gen/head_male.png")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
