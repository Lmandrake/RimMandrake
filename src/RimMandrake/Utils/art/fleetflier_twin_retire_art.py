#!/usr/bin/env python3
"""RIMMANDRAKE_DELETE_LEFTOVER_FLEETFLIER_TWIN_CARRY_NO_ART: retire the textures of the deleted RUT_FleetFlier def.

RUT_FleetFlier was the copy left behind when the creature moved to RM_FleetFlier (TheForge). Its def is deleted, so
nothing draws Things/Pawn/Animal/RUT_FleetFlier. Each retire archives the bytes in the art store first
(artledger.retire). The north picture is owner-kept: artledger refuses to retire it without his words, so this script
does not touch it. Dry run by default; --apply retires.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import artledger as L  # noqa: E402

REASON = "script:src/RimMandrake/Utils/art/fleetflier_twin_retire_art.py"
FOLDER = "src/RimUtinni/UtinniPatches/Textures/Things/Pawn/Animal/RUT_FleetFlier"
FILES = [f"{FOLDER}/RUT_FleetFlier_east.png", f"{FOLDER}/RUT_FleetFlier_south.png"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    for rel in FILES:
        f = REPO / rel
        if not a.apply:
            print("would retire" if f.is_file() else "absent", rel)
            continue
        print(L.retire(f, reason=REASON + " def deleted, no reader"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
