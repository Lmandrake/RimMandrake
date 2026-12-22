#!/usr/bin/env python3
"""Mutation proof for the Webwork fuzz: plants each defect in the kernel (RM_WebworkKernel.cs), demands the fuzz FAILS, restores the
file byte-identical. Exit 0 only if every mutation was caught.

    python3 src/RimMandrake/Utils/mutate_webwork_fuzz.py [name-substring]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mutate_explosivegrowth_fuzz import run_mutations  # noqa: E402

KERNEL = "src/RimMandrake/Webwork/Source/Kernel/RM_WebworkKernel.cs"
MUTATIONS = [
    ("site margin edge off by one", "maxX >= mapX - edgeMargin", "maxX > mapX - edgeMargin"),
    ("chance of one can fail", "if (p >= 1f) return true;", "if (p > 1f) return true;"),
    ("site roll ignores the toggle", "return enabled && Chance(chance, u);", "return Chance(chance, u);"),
    ("relay fires before it is due", "if (now < nextRelayTick) return RelayPlan.NotDue;", "if (now + 250 < nextRelayTick) return RelayPlan.NotDue;"),
    ("dying nest still lays", "if (!motherAlive) return RelayPlan.DyingNest;", "if (!motherAlive) return RelayPlan.Place;"),
    ("lays on top of standing clutches", "if (!clutchDefKnown || clutchNearby) return RelayPlan.Reschedule;", "if (!clutchDefKnown) return RelayPlan.Reschedule;"),
    ("relay interval ignores the multiplier", "return Math.Max(1, (int)Math.Round(days * TicksPerDay * mult));", "return Math.Max(1, (int)Math.Round(days * TicksPerDay));"),
    ("relay multiplier floor gone", "float mult = Math.Max(MinMultiplier, multiplier);", "float mult = multiplier;"),
    ("clutch nearby radius not doubled", "float radius = searchRadius * 2f;", "float radius = searchRadius;"),
    ("nest margin edge", "x < mapX - edgeMargin && z < mapZ - edgeMargin", "x <= mapX - edgeMargin && z < mapZ - edgeMargin"),
    ("emergent fires with the setting off", "if (!enabled) return false;", ""),
    ("emergent fires on Kill", "if (!hadMap || !isVanish) return false;", "if (!hadMap) return false;"),
    ("emergent ignores the multiplier", "return RM_UrravethKernel.Chance(baseChance * multiplier, u);", "return RM_UrravethKernel.Chance(baseChance, u);"),
    ("biome scores water", "if (noTile || water) return -100f;", "if (noTile) return -100f;"),
    ("biome ignores mountains", "if (mountainous) return 0f;", ""),
    ("biome wet floor exclusive", "if (rainfall < RainMin) return 0f;", "if (rainfall <= RainMin) return 0f;"),
    ("biome heat weight", "(temperature - TempMin) * DegreeWeight", "(temperature - TempMin) * DegreeWeight * 0.5f"),
    ("biome scores while disabled", "if (!enabled) return 0f;\n            if (noTile", "if (noTile"),
    ("front interval truncation", "return (int)(baseTicks * multiplier);", "return (int)Math.Round(baseTicks * multiplier + 0.5f);"),
]

if __name__ == "__main__":
    sys.exit(run_mutations(KERNEL, "selftest_webwork_fuzz.py", MUTATIONS, sys.argv[1] if len(sys.argv) > 1 else None))
