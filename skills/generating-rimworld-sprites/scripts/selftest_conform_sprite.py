#!/usr/bin/env python3
"""Offline selftest for conform_sprite.py: overlap tie-breaking, asymmetric registration, fringe & exit codes."""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "RimMandrake" / "Utils"))
import image_skills  # noqa: E402
image_skills.add_to_path()
import pnglib  # noqa: E402

CONFORM = HERE / "conform_sprite.py"
VALIDATOR = HERE / "validate_sprite.py"

FAILS: list[str] = []
PASSED = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASSED
    if cond:
        PASSED += 1
        print(f"  ok   {name}")
    else:
        FAILS.append(name)
        print(f"  FAIL {name}" + (f": {detail}" if detail else ""))


def run_conform(ref: Path, inp: Path, out: Path, extra: list[str] | None = None) -> tuple[int, str]:
    cmd = [sys.executable, str(CONFORM), "--reference", str(ref), "--input", str(inp), "--out", str(out)]
    if extra:
        cmd += extra
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def rect_rgba(w: int, h: int, x0: int, y0: int, x1: int, y1: int, rgba=(130, 120, 110, 255)) -> bytearray:
    buf = bytearray(w * h * 4)
    px = bytes(rgba)
    for y in range(y0, y1):
        row = y * w
        for x in range(x0, x1):
            i = (row + x) * 4
            buf[i:i + 4] = px
    return buf


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        w, h = 256, 256
        ref_sq = tmp / "ref_sq.png"
        pnglib.write_rgba(str(ref_sq), w, h, rect_rgba(w, h, 28, 28, 228, 228, (120, 120, 120, 255)))

        # 1. Tied overlap on symmetrically shorter subject stays centered at (28, 43), never shoved to (-span)
        cand_170 = tmp / "cand_170.png"
        out_170 = tmp / "out_170.png"
        pnglib.write_rgba(str(cand_170), w, h, rect_rgba(w, h, 28, 43, 228, 213, (140, 110, 100, 255)))
        rc, out = run_conform(ref_sq, cand_170, out_170)
        check("symmetric-tie-170px stays centered at (28, 43)",
              rc == 0 and "placed at (28, 43)" in out, f"rc={rc} out={out.strip()}")

        # 2. Symmetrically 5%-shorter subject stays centered at (28, 33) and passes validate_sprite.py
        cand_190 = tmp / "cand_190.png"
        out_190 = tmp / "out_190.png"
        pnglib.write_rgba(str(cand_190), w, h, rect_rgba(w, h, 28, 33, 228, 223, (140, 110, 100, 255)))
        rc, out = run_conform(ref_sq, cand_190, out_190)
        v = subprocess.run([sys.executable, str(VALIDATOR), "--reference", str(ref_sq), "--candidate", str(out_190)],
                           capture_output=True, text=True, timeout=120)
        check("symmetric-tie-190px stays centered at (28, 33) and passes validator",
              rc == 0 and "placed at (28, 33)" in out and v.returncode == 0,
              f"rc={rc} vrc={v.returncode} out={out.strip()}")

        # 3. Asymmetric damaged L-shape still registers by maximum overlap (aligns bottom bar at y=170..220)
        ref_l_buf = bytearray(w * h * 4)
        cand_l_buf = bytearray(w * h * 4)
        for y in range(30, 220):
            for x in range(40, 210):
                if x < 100 or y >= 170:
                    i = (y * w + x) * 4
                    ref_l_buf[i:i + 4] = bytes((120, 120, 120, 255))
                    if y >= 48:  # top 18px broken off the vertical stem
                        cand_l_buf[i:i + 4] = bytes((140, 110, 100, 255))
        ref_l = tmp / "ref_l.png"
        cand_l = tmp / "cand_l.png"
        out_l = tmp / "out_l.png"
        pnglib.write_rgba(str(ref_l), w, h, ref_l_buf)
        pnglib.write_rgba(str(cand_l), w, h, cand_l_buf)
        rc, out = run_conform(ref_l, cand_l, out_l)
        check("asymmetric-damaged L-shape registers onto reference at (40, 48)",
              rc == 0 and "placed at (40, 48)" in out, f"rc={rc} out={out.strip()}")

        # 4. Faint alpha<32 fringe near corners does not inflate crop bbox or undersize output
        fringe_buf = rect_rgba(w, h, 28, 28, 228, 228, (140, 110, 100, 255))
        for y in (2, 253):
            for x in (2, 253):
                i = (y * w + x) * 4
                fringe_buf[i:i + 4] = bytes((80, 80, 80, 20))
        cand_f = tmp / "cand_fringe.png"
        out_f = tmp / "out_fringe.png"
        pnglib.write_rgba(str(cand_f), w, h, fringe_buf)
        rc, out = run_conform(ref_sq, cand_f, out_f)
        check("faint alpha=20 fringe ignored in bbox measurement (scaled 200x200)",
              rc == 0 and "scaled 200x200" in out and "placed at (28, 28)" in out,
              f"rc={rc} out={out.strip()}")

        # 5. --no-register places at reference bbox center without searching
        out_nr = tmp / "out_nr.png"
        rc, out = run_conform(ref_l, cand_l, out_nr, extra=["--no-register"])
        check("--no-register centers on reference bbox at (40, 39)",
              rc == 0 and "placed at (40, 39)" in out, f"rc={rc} out={out.strip()}")

        # 6. Documented exit codes: 1 on empty input, 2 on missing file
        empty = tmp / "empty.png"
        pnglib.write_rgba(str(empty), w, h, bytearray(w * h * 4))
        rc1, _ = run_conform(ref_sq, empty, tmp / "out_empty.png")
        rc2, _ = run_conform(ref_sq, tmp / "missing.png", tmp / "out_missing.png")
        check("exit codes: 1 on empty input, 2 on missing file",
              rc1 == 1 and rc2 == 2, f"rc1={rc1} rc2={rc2}")

    print(f"\n{'FAIL' if FAILS else 'PASS'}: {PASSED} passed, {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
