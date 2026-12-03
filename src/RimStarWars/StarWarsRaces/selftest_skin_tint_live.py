#!/usr/bin/env python3
"""Offline half of skin_tint_live.py (SPECIES_HEADS_REDRAW_GREY_FOR_TINT): the verdict rules on planted readings, a
planted old-def fault among them. The live half needs the running game
(infrastructure/state/live_proofs/SPECIES_HEADS_REDRAW_GREY_FOR_TINT.txt)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skin_tint_live  # noqa: E402

if __name__ == "__main__":
    sys.exit(skin_tint_live.selftest())
