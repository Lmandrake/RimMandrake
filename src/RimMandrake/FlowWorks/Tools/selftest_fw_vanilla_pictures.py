#!/usr/bin/env python3
"""selftest_fw_vanilla_pictures.py — the FlowWorks scene tools find vanilla pictures in the 1.7 picture cache.

With RM_VANILLA_TEX unset and its default flat folder absent, fw_gate_lift (ground, human) and fw_scenes_weir read
Soil, Gravel and the human body from the cache that art/vanilla_art.py bundle_root() names (item
RIMMANDRAKE_DECODE_ONE_SEVEN_BASE_GAME_ART_ARCHIVE). Before, both stopped with "not extracted".
"""
import csv
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else ": " + detail))
    if not ok:
        FAILS.append(name)


def fake_cache(root: Path) -> None:
    rows = []
    for tp, rgb in (("Terrain/Surfaces/Soil", (120, 90, 60)), ("Terrain/Surfaces/Gravel", (91, 73, 57)),
                    ("Things/Pawn/Humanlike/Bodies/Naked_Male_south", (250, 250, 250))):
        f = f"ludeon.rimworld.core/textures/{tp}.png"
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (8, 8), rgb + (255,)).save(root / f)
        rows.append({"sourceKey": "ludeon.rimworld.core", "m_Name": tp.rsplit("/", 1)[-1],
                     "container": f"assets/data/ludeon.rimworld.core/textures/{tp.lower()}.png", "file": f,
                     "width": 8, "height": 8})
    with open(root / "index.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    with tempfile.TemporaryDirectory() as td:
        os.environ.pop("RM_VANILLA_TEX", None)
        os.environ["RM_BUNDLE_TEXTURES"] = str(Path(td) / "cache")
        fake_cache(Path(td) / "cache")
        import fw_gate_lift as GL
        import fw_scenes_weir as W
        GL.VANILLA_TEX_DEFAULT = W.VANILLA_TEX_DEFAULT = str(Path(td) / "no_flat_folder")
        g = GL._tex("Gravel.png", 4)
        check("fw_gate_lift reads Gravel from the picture cache", g is not None and abs(float(g[..., 0].mean()) - 91) < 2,
              f"{None if g is None else g[..., 0].mean()}")
        f = GL._vanilla_file("Naked_Male_south.png")
        check("fw_gate_lift finds the human body in the cache", f.is_file() and "Bodies" in str(f), str(f))
        try:
            im = W._vanilla("Soil.png")
            check("fw_scenes_weir reads Soil from the picture cache", im.getpixel((0, 0)) == (120, 90, 60), f"{im.getpixel((0, 0))}")
        except SystemExit as ex:
            check("fw_scenes_weir reads Soil from the picture cache", False, str(ex))
        os.environ["RM_VANILLA_TEX"] = str(Path(td) / "flat")
        check("RM_VANILLA_TEX still wins when set", GL._tex("Gravel.png", 4) is None)
    print(f"{'FAIL' if FAILS else 'PASS'}: selftest_fw_vanilla_pictures ({len(FAILS)} failed)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
