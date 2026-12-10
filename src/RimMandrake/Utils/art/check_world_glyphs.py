#!/usr/bin/env python3
"""Outcome checks of world look 4b (WORLD_GLYPHS_SKETCH_EVERY_BIOME_FIRST_STAB): every land biome of
biome_worldfaces.py's table has its look C face and its glyph atlas installed.

    python3 src/RimMandrake/Utils/art/check_world_glyphs.py faces     # look C faces: bounds, drift from the row, neighbours
    python3 src/RimMandrake/Utils/art/check_world_glyphs.py atlases   # one contract-clean atlas per land biome

faces   = biome_worldfaces.py check --src: every installed face meets its bounds (look C for the land biomes with a row,
          the owner's overrides for Abyss, Rot and Rust Cathedral), every look C face equals what the generator draws
          from its row, every land biome has a row, twins are byte-identical and neighbours on the dev world differ.
atlases = world_decal_atlas.py coverage.
Exit 0 holds, 1 fails, 2 could not look (a slim clone without its media: scratch_clone.py shape . --full).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE)


def faces():
    import biome_worldfaces as BW
    missing = []
    for k, v in BW.F.items():
        for mod, name in v[6]:
            rel = os.path.join("src", mod, "Textures/World/Biomes", name + ".png")
            if not os.path.exists(os.path.join(REPO, rel)):
                missing.append(rel)
    if missing:
        try:
            result = subprocess.run(["git", "-C", REPO, "--literal-pathspecs", "ls-files", "-z", "--", *missing],
                                    capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            result = None
        if result is None or result.returncode:
            for path in missing:
                print("COULD NOT LOOK (git tracking status unavailable) " + path)
            return 2
        listed = set(os.fsdecode(result.stdout).split("\0"))
        failed = False
        for path in missing:
            if path in listed:
                print("COULD NOT LOOK (listed by git, not on disk) " + path)
            else:
                print("FAIL not installed " + path)
                failed = True
        return 1 if failed else 2
    res, nb, fails = BW.check_dir(None, from_src=True)
    BW.report(res, nb, fails)
    return 1 if fails else 0


def atlases():
    import world_decal_atlas as W
    return W.coverage()


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("faces", "atlases"):
        print(__doc__); sys.exit(2)
    sys.exit(faces() if sys.argv[1] == "faces" else atlases())
