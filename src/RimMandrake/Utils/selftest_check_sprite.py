#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Utils/check_sprite.py.

Proves facing parity groups by (directory, stem) so recursive directory scans
never overwrite or cross-pair identically named sprites from sibling folders,
that extra_for_path reports REJECT (never empty []) when imports fail, and that
an unreadable --reference exits 2 cleanly.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_sprite as CS  # noqa: E402
import pnglib  # noqa: E402

TOOL = str(HERE / "check_sprite.py")


def make_sprite(path: Path, variant: int = 0) -> None:
    """Write a valid 32x32 muted RGBA PNG with clear margin and varied luminance."""
    w, h = 32, 32
    px = bytearray(w * h * 4)
    for y in range(6, 26):
        for x in range(6, 26):
            # Vary luminance across >8 distinct muted levels; variant changes pixels without changing bbox.
            base = 60 + ((x * 5 + y * 3 + variant * 17) % 120)
            i = (y * w + x) * 4
            px[i] = base
            px[i + 1] = max(0, base - 10)
            px[i + 2] = max(0, base - 20)
            px[i + 3] = 255
    path.parent.mkdir(parents=True, exist_ok=True)
    pnglib.write_rgba(path, w, h, bytes(px))


def run_cli(*args: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def main() -> int:
    fails: list[str] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        if cond:
            print(f"PASS  {name}")
        else:
            print(f"FAIL  {name}" + (f" -- {detail}" if detail else ""))
            fails.append(name)

    with tempfile.TemporaryDirectory(prefix="selftest_check_sprite_") as td:
        root = Path(td)

        # 1. Two sibling subdirs with the same stem "Foo": TierA has pixel-identical south/north (REJECT),
        #    TierB has healthy distinct south/north (PASS). Recursive scan must catch TierA and exit 1.
        tree = root / "same_stem"
        make_sprite(tree / "TierA" / "Foo_south.png", variant=0)
        make_sprite(tree / "TierA" / "Foo_north.png", variant=0)  # identical -> REJECT
        make_sprite(tree / "TierB" / "Foo_south.png", variant=1)
        make_sprite(tree / "TierB" / "Foo_north.png", variant=2)  # distinct -> PASS

        rc, out = run_cli(str(tree))
        check(
            "recursive scan checks facing parity in every subdir (TierB does not hide TierA REJECT)",
            rc == 1 and "pixel-identical" in out and out.count("facing parity:") == 2,
            f"rc={rc}, parity_lines={out.count('facing parity:')}, out={out[-400:]!r}",
        )

        # 2. Cross-subdir non-collision: TierA has only Foo_south, TierB has only Foo_north.
        #    Must NOT compare south from TierA against north from TierB.
        cross = root / "cross_dir"
        make_sprite(cross / "TierA" / "Foo_south.png", variant=0)
        make_sprite(cross / "TierB" / "Foo_north.png", variant=0)  # identical bytes, different folders!
        rc, out = run_cli(str(cross))
        check(
            "recursive scan does not cross-pair south and north from different subdirs",
            rc == 0 and "facing parity:" not in out,
            f"rc={rc}, out={out[-400:]!r}",
        )

        # 3. extra_for_path when HAVE_VS is False must report REJECT (could not look), never [].
        orig_have = CS.HAVE_VS
        orig_err = getattr(CS, "_IMPORT_ERROR", None)
        CS.HAVE_VS = False
        CS._IMPORT_ERROR = ImportError("simulated missing pnglib")
        try:
            got = CS.extra_for_path(tree / "TierB" / "Foo_south.png")
        finally:
            CS.HAVE_VS = orig_have
            if orig_err is None:
                if hasattr(CS, "_IMPORT_ERROR"):
                    delattr(CS, "_IMPORT_ERROR")
            else:
                CS._IMPORT_ERROR = orig_err
        check(
            "extra_for_path returns REJECT (never []) when validate_sprite import failed",
            bool(got) and got[0][0] == CS.REJECT,
            f"got={got!r}",
        )

        # 4. Unreadable --reference file exits 2 cleanly without a traceback.
        bad_ref = root / "not_a_png.png"
        bad_ref.write_bytes(b"definitely not a png")
        rc, out = run_cli(str(tree / "TierB" / "Foo_south.png"), "--reference", str(bad_ref))
        check(
            "unreadable --reference exits 2 cleanly (no traceback)",
            rc == 2 and "Traceback" not in out and "ERROR" in out,
            f"rc={rc}, out={out[-300:]!r}",
        )

    print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
