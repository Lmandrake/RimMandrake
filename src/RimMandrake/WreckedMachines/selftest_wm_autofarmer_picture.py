#!/usr/bin/env python3
"""T_AUTOFARMER_PICTURE (bar levels_told_apart): a Kludged autofarmer draws its own Kludged picture.

The danger: the factory mod's Building_Autofarmer.DrawAt draws its two static graphics and never def.graphic, so the
Kludged autofarmer showed the donor's whole machine and its "plated over" text disagreed with the picture
(LOOK-WreckedMachines-live_game-1-1d9f8b, capture rows_02_05, 2026-12-13).

Runs the fuzz family "picture" (Source/SelfTest/AutofarmerPictureFixture.cs): the production DrawAt transpiler is run over
IL of the donor's DrawAt shape. PASS: the Kludged machine draws its own graphic, the Refurbished level, the Original and a
def with no graphic draw the donor's static graphic, and the base layer is untouched. FAIL: no DrawAt patch, or any of
those draws the wrong graphic. Exit 0 on PASS, non-zero on FAIL.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_autofarmer_picture.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_wreckedmachines_fuzz as fuzz  # noqa: E402


def main():
    rc = fuzz.main(["--fuzz-only", "picture"])
    print("T_AUTOFARMER_PICTURE:", "PASS" if rc == 0 else "FAIL")
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
