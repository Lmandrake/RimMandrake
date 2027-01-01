#!/usr/bin/env python3
"""selftest_flier_coat_frames.py - the program that paints a second coat's flight frames, on small made-up pictures.

  SIZES    two coats drawn on canvases of different sizes are fitted, and the frame takes the second coat's colour
  NAMES    a female's frames take the name that the kind's own female prefix asks for
flier_coat_frames.py needs scipy, which the system Python has not (PEP 668), so this test starts itself again in the first
Python of ~/.venvs that holds it. With none the test says UNMEASURED: a missing library is no fault of the code.
    python3 src/RimMandrake/Utils/art/selftest_flier_coat_frames.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import unmeasured_exit as UE  # noqa: E402

AGAIN = "RM_COAT_FRAMES_SELFTEST_AGAIN"
NEEDS = "import numpy, PIL, scipy.ndimage, scipy.spatial"


def python_with_scipy() -> str | None:
    """The graphics Python first, then any other environment of this machine."""
    found = sorted((Path.home() / ".venvs").glob("*/bin/python3"), key=lambda p: (p.parts[-3] != "rwgfx", str(p)))
    return next((str(p) for p in found
                 if subprocess.run([str(p), "-c", NEEDS], capture_output=True, timeout=600).returncode == 0), None)     # hang guard


try:
    exec(NEEDS)
except ImportError as e:
    other = None if os.environ.get(AGAIN) else python_with_scipy()
    if other:
        os.execve(other, [other, *sys.argv], {**os.environ, AGAIN: "1"})
    print(f"{UE.UNMEASURED_PHRASE}: no Python of this machine holds numpy, Pillow and scipy ({e})")
    sys.exit(UE.UNMEASURED_RC)

import flier_coat_frames as FCF  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

fails = []


def ok(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name, extra if not cond else "")
    if not cond:
        fails.append(name)


def _rgba(size, color):
    a = np.zeros((size, size, 4), dtype=np.float32)
    m = size // 6
    a[m:size - m, m:size - m] = color
    return a


def main() -> int:
    first = _rgba(24, (180, 90, 40, 255))
    second_big = _rgba(48, (40, 120, 200, 255))
    try:
        coat_map = FCF.Coat(first, second_big)
        painted = coat_map.paint(first)
        ok("flier_coat_frames fits coats of different canvas sizes",
           painted.shape == first.shape and painted[12, 12, 2] > painted[12, 12, 0], painted[12, 12])
    except Exception as e:
        ok("flier_coat_frames fits coats of different canvas sizes", False, f"{type(e).__name__}: {e}")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        tex = root / "Textures/A"
        tex.mkdir(parents=True)
        out = root / "out"
        out.mkdir()
        Image.fromarray(first.astype(np.uint8)).save(tex / "T_east.png")
        Image.fromarray(first.astype(np.uint8)).save(tex / "T_Flying_1_east.png")
        Image.fromarray(_rgba(24, (40, 120, 200, 255)).astype(np.uint8)).save(tex / "F_east.png")
        c = FCF.FC.Coat("RM_Test", "A/T", "A/F", "A/T_Flying_", 1, root, "A/F_f_Flying_", "k.xml")
        FCF.make((c, "east", out))
        ok("flier_coat_frames names female output frames from coat.own",
           (out / "F_f_Flying_1_east.png").is_file() and not (out / "F_Flying_1_east.png").exists(),
           sorted(p.name for p in out.iterdir()))
    print(f"{'FAIL' if fails else 'PASS'} flier coat frames: {len(fails)} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
