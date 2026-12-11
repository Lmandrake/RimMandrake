#!/usr/bin/env python3
"""selftest_retired_classes_load.py -- an older save loads with no error after an Ignition handoff removed a saved class.

Danger: Ignition's handoffs remove producers from other mods (selftest_handoff_census.py's STANDS_DOWN). A removed map
component is still written in every save made before the removal: the dev-start world saves and the stage maps carry
RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn (removed at dbb3ca19ed5). Loading one logged
"SaveableFromNode exception: Can't load abstract class Verse.MapComponent" (Ignition visit 1, 2026-12-11, ArchBig: the
walk rebuild's load of IGNITION_0.1.0_WALK; the walk stager read NOT READY on that first exception).

Game/RM_IgnitionSave.cs RM_RetiredClasses maps each retired class name to an inert RM_RetiredMapComponent through a
BackCompatibility.GetBackCompatibleType postfix. This test reads the census for every removed class of a map component
and requires its fully named entry in that table, mapped to the stand-in. Exit 0 green, 1 red, 2 could not read.

    python3 src/RimMandrake/Ignition/selftest_retired_classes_load.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CENSUS = HERE / "selftest_handoff_census.py"
SHIM = HERE / "Source" / "Game" / "RM_IgnitionSave.cs"
MODS = HERE.parent
# map components that a handoff to Ignition removed outside the census's "class" entries, each with the removing commit
# (Ignition visit 1: after the census entry was mapped, the walk save still failed to load on these two)
RETIRED_ELSEWHERE = [("Pyrelands", "MapComponent_RM_FoamPath"),       # 74758fafc05 Pyrelands 0.3.0 Ignition handoff
                     ("Pyrelands", "MapComponent_RM_SmokeWeather")]   # 74758fafc05


def retired_map_components(census_text: str) -> list[tuple[str, str]]:
    """(mod folder, class) for each census stand-down written as `("<Mod>", "class <Name>"` whose name names a map
    component (every removed one is named RM_MapComponent_*)."""
    return [(m, c) for m, c in re.findall(r'\(\s*"(\w+)",\s*"class (\w+)"', census_text) if "MapComponent" in c]


def namespace_of(mod: str) -> str:
    return "RimMandrake." + mod


def table(shim_text: str) -> dict[str, str]:
    return dict(re.findall(r'\{\s*"([\w.]+)",\s*typeof\((\w+)\)\s*\}', shim_text))


def main() -> int:
    try:
        census, shim = CENSUS.read_text(encoding="utf-8"), SHIM.read_text(encoding="utf-8")
    except OSError as e:
        print("UNMEASURED retired_classes: could not read %s" % e)
        return 2
    census_components = retired_map_components(census)
    if not census_components:
        print("UNMEASURED retired_classes: the census names no removed map component (its form changed?)")
        return 2
    wanted = census_components + RETIRED_ELSEWHERE
    have = table(shim)
    stub_ok = re.search(r"class RM_RetiredMapComponent\s*:\s*MapComponent", shim) is not None
    patch_ok = "[HarmonyPatch(typeof(BackCompatibility), nameof(BackCompatibility.GetBackCompatibleType))]" in shim
    bad = []
    for mod, cls in wanted:
        full = "%s.%s" % (namespace_of(mod), cls)
        if have.get(full) != "RM_RetiredMapComponent":
            bad.append(full)
    ok = not bad and stub_ok and patch_ok
    print("%s retired_classes: %d removed map component(s) %s; stand-in %s; postfix %s%s" % (
        "PASS" if ok else "FAIL", len(wanted), [c for _, c in wanted], "present" if stub_ok else "MISSING",
        "armed" if patch_ok else "MISSING", ("; unmapped: %s" % bad) if bad else ""))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
