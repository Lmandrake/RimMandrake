#!/usr/bin/env python3
"""Mutation proof for the GravshipLanding fuzz: plants each defect in the production kernel, runs the fuzz wrapper, demands a FAIL,
restores the file byte-identical (engine: mutate_explosivegrowth_fuzz.run_mutations).

    python3 src/RimMandrake/Utils/mutate_gravshiplanding_fuzz.py [name-substring]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutate_explosivegrowth_fuzz import run_mutations  # noqa: E402

MUTATIONS = [
    ("gate: Odyssey not required", "return odysseyActive && arrivalMap && settingOn;", "return arrivalMap && settingOn;"),
    ("gate: any map, not only arrivals", "return odysseyActive && arrivalMap && settingOn;", "return odysseyActive && settingOn;"),
    ("gate: setting ignored", "return odysseyActive && arrivalMap && settingOn;", "return odysseyActive && arrivalMap;"),
    ("root: roofed cells seed floods", "return inBounds && fogged && !roofed && !blocksFog;", "return inBounds && fogged && !blocksFog;"),
    ("root: unfogged cells re-flooded", "return inBounds && fogged && !roofed && !blocksFog;", "return inBounds && !roofed && !blocksFog;"),
    ("root: fog-making edifice seeds a flood", "return inBounds && fogged && !roofed && !blocksFog;", "return inBounds && fogged && !roofed;"),
    ("root: bounds ignored", "return inBounds && fogged && !roofed && !blocksFog;", "return fogged && !roofed && !blocksFog;"),
    ("walk skips the last row", "z < minZ + height;", "z < minZ + height - 1;"),
    ("walk skips the last column", "x < minX + width;", "x < minX + width - 1;"),
    ("walk starts one cell late", "for (int x = minX; x < minX + width; x++)", "for (int x = minX + 1; x < minX + width; x++)"),
    ("bounds check dropped", "if (!inb) continue;", ""),
    ("roots not counted", "w.FloodUnfog(x, z);\n                    roots++;", "w.FloodUnfog(x, z);"),
    ("roots counted twice", "w.FloodUnfog(x, z);\n                    roots++;", "w.FloodUnfog(x, z);\n                    roots += 2;"),
]

CRUSH = [
    ("crush: a trunk at the limit is crushed", "f.drawnSize >= trunkLimit", "f.drawnSize > trunkLimit"),
    ("crush: size alone refuses, no trunk asked", "f.hasTrunk && f.drawnSize", "f.drawnSize"),
    ("crush: a boulder refuses", "f.naturalRock && !f.rockIsBoulder", "f.naturalRock"),
    ("crush: people are crushed", "return f.protectedPawn ? ThingVerdict.Person : ThingVerdict.Crush;", "return ThingVerdict.Crush;"),
    ("crush: an occupied casket is crushed", "if (f.holdsPeople) return ThingVerdict.Occupied;", ""),
    ("crush: the heart of a great thing is crushed", "if (f.heartOfGreatThing) return ThingVerdict.GreatHeart;", ""),
    ("ground: shallow lava lands", "if (f.dangerous) return GroundVerdict.Lava;", ""),
    ("ground: wading water counts as deep", "return f.walkable || f.baseGameAccepts ? GroundVerdict.Ground : GroundVerdict.DeepWater;", "return GroundVerdict.DeepWater;"),
    ("rock: a mountain roof is ignored", "if (w.UnderMountain(cx, cz)) return false;", ""),
    ("rock: the limit is one cell too generous", "if (seen.Count > limit) return false;", "if (seen.Count > limit + 1) return false;"),
    ("size: growth ignored", "return defDrawSize * (minSize + (maxSize - minSize) * t);", "return defDrawSize * maxSize;"),
]

if __name__ == "__main__":
    only = sys.argv[1] if len(sys.argv) > 1 else None
    kernel = "src/RimMandrake/GravshipLanding/Source/Kernel/"
    rcs = [run_mutations(kernel + f, "selftest_gravshiplanding_fuzz.py", ms, only)
           for f, ms in (("RM_LandingKernel.cs", MUTATIONS), ("RM_CrushKernel.cs", CRUSH)) if only is None or any(only in m[0] for m in ms)]
    sys.exit(max(rcs) if rcs else 2)
