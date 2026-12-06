#!/usr/bin/env python3
"""install_cold.py: install the smelter's approved cold pictures (4 grades x 4 facings) through `art.py install`.

    python3 src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_lights/install_cold.py [--dry-run]

Item RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT. Dev tooling, not shipped. Run from the clone root.
Each master (256 px a cell) is reduced to half size, the VFE canvas, and written to Transient/smelter_cold/ (art.py takes
a PNG inside the clone). Then `art.py install --file` puts it in its slot with the owner's words, which records his keep.
The fire layers (layers/) and the working pictures stay in art_source for the Wrecked Machines 0.2.0 light code: no lit
picture is installed. The check is ../../../selftest_wm_smelter_cold_art.py.

The slots: the three level defs draw WreckedMachines/Factories/AutomatedSmelter/<Wrecked|Kludged|Repaired>/; the
Pristine grade is the factory mod's own smelter, which Patches/WreckedMachines_PristineSmelterArt.xml points at
WreckedMachines/Factories/AutomatedSmelter/Pristine/. The grade Refurbished is named Repaired in files and defs.
Exit 0 every slot installed or already there; 1 an install refused (its line says why).
"""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "..", ".."))
ART = os.path.dirname(HERE)
SAID = "I approve the redone smelter art. Fantastic. (animations)"   # owner, 2026-12-01 (ledger note on the item)
FOLDER = {"Wrecked": "Wrecked", "Kludged": "Kludged", "Refurbished": "Repaired", "Pristine": "Pristine"}


def source(grade, facing):
    if grade == "Wrecked":
        return os.path.join(ART, "smelter_grades", "pictures", "Smelter_Wrecked_%s.png" % facing)
    return os.path.join(HERE, "bases", "Smelter_%s_%s_cold.png" % (grade, facing))


def main():
    dry = "--dry-run" in sys.argv[1:]
    stage = os.path.join(REPO, "Transient", "smelter_cold")
    os.makedirs(stage, exist_ok=True)
    rc = 0
    for grade, folder in FOLDER.items():
        for facing in ("south", "east", "north", "west"):
            im = Image.open(source(grade, facing)).convert("RGBA")
            small = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)   # Pillow premultiplies RGBA here
            png = os.path.join(stage, "%s_%s.png" % (folder, facing))
            small.save(png, optimize=True)
            rel = "WreckedMachines/Factories/AutomatedSmelter/%s/AutomatedSmelter_%s.png" % (folder, facing)
            cmd = [sys.executable, os.path.join(REPO, "src", "RimMandrake", "Utils", "art", "art.py"), "install",
                   "WreckedMachines", rel, "--file", os.path.relpath(png, REPO), "--owner-said", SAID,
                   "--why", "RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT: the cold picture of %s %s "
                   "(%s), half size; the fire layer waits for the 0.2.0 light code" % (grade, facing,
                                                                                   os.path.relpath(source(grade, facing), REPO))]
            if dry:
                cmd.append("--dry-run")
            r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            out = (r.stdout.strip().splitlines() or [r.stderr.strip()])[-1]
            print("%-11s %-5s rc=%d %s" % (grade, facing, r.returncode, out[:160]))
            if r.returncode != 0:
                rc = 1
                print(r.stderr.strip()[-600:])
    return rc


if __name__ == "__main__":
    sys.exit(main())
