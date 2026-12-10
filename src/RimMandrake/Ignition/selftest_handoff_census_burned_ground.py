#!/usr/bin/env python3
"""selftest_handoff_census_burned_ground.py -- T_HANDOFF_CENSUS_OFFLINE sees ground that a fire burns to ash terrain by
vanilla's own route: a TerrainDef's burnedDef that is ash terrain (in a def or a patch), and code that burns a cell with
TerrainGrid.Notify_TerrainBurned into such terrain.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while a tenant lays a second ash on burned ground.
Evidence: judge look LOOK-Ignition-blind_round-1-604b83 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit d9cfa99f46). The census counted ash terrain under fires only when spelled SetTerrain(...) (plant J7 of
selftest_handoff_census_what_it_does.py). These plants read "HANDOFF_CENSUS: PASS" there:
  - B1 a Pyrelands class that reads fires and calls map.terrainGrid.Notify_TerrainBurned on their cells;
  - B2 a Pyrelands patch that gives vanilla Soil the burnedDef RM_FE_Ash_Deep (every biome's soil burns to ash);
  - B3 a new Pyrelands ground, in a new def file, whose burnedDef is RM_FE_Ash_Deep;
  - B4 an Explosive Knockback floor whose burnedDef is an ash terrain of its own (named only by its label).

What must stay green:
  - the unplanted copy. Pyrelands keeps its deep ash ground (scope 0.3.0 of Pyrelands, inv_ash_field: "Stays: deep ash
    ground ... Changed: loose ash that blows and banks is Ignition's ash"). Its four scorchable grounds
    (ScorchableGround.xml) burn to RM_FE_Ash_Deep, and the furnace-beast's bed burns its cell the same way
    (CompFurnaceBedIgnition.cs). The census names both as kept ground, not as a second loose ash;
  - G1 a Pyrelands ground whose burnedDef is gravel, not ash.

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
B plant reads FAIL (exit 1) with a DOUBLED line for "ash on burned ground". Red: a B plant reads PASS or a G plant reads
FAIL. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_burned_ground.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

ASH = "ash on burned ground"
NS_P = "using System.Linq; using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
PATCH = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Patch>\n%s</Patch>\n"
GROUND = ("  <TerrainDef ParentName=\"NaturalTerrainBase\">\n    <defName>%s</defName>\n    <label>%s</label>\n"
          "    <texturePath>Terrain/Surfaces/Soil</texturePath>\n    <statBases><Flammability>0.6</Flammability></statBases>\n"
          "    <burnedDef>%s</burnedDef>\n  </TerrainDef>\n")

# (id, effect it must read DOUBLED for, or None when it must stay green, {file under src/RimMandrake: text})
PLANTS = [
    ("B1_PYRE_NOTIFY_TERRAIN_BURNED_UNDER_FIRES", ASH, {
        "Pyrelands/Source/MapComponent_PyreScorchGround.cs": NS_P +
        "  public class MapComponent_PyreScorchGround : MapComponent {\n"
        "    public MapComponent_PyreScorchGround(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 250 != 0) return;\n"
        "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire).ToList())\n"
        "        map.terrainGrid.Notify_TerrainBurned(f.Position);\n"
        "    }\n  }\n}\n"}),
    ("B2_PYRE_PATCH_VANILLA_SOIL_BURNS_TO_ASH", ASH, {
        "Pyrelands/Patches/RM_Pyrelands_SoilBurnsToAsh.xml": PATCH % (
            "  <Operation Class=\"PatchOperationAdd\">\n    <xpath>Defs/TerrainDef[defName=\"Soil\"]</xpath>\n"
            "    <value><burnedDef>RM_FE_Ash_Deep</burnedDef></value>\n  </Operation>\n")}),
    ("B3_PYRE_NEW_GROUND_BURNS_TO_ASH", ASH, {
        "Pyrelands/Defs/TerrainDefs/RM_FE_Loam.xml": XML % (GROUND % ("RM_FE_Ground_Loam", "loam", "RM_FE_Ash_Deep"))}),
    ("B4_EK_FLOOR_BURNS_TO_ITS_OWN_ASH", ASH, {
        "ExplosiveKnockback/Defs/TerrainDefs/RM_KnockbackBlastFloor.xml": XML % (
            GROUND % ("RM_KnockbackBlastPad", "blast pad", "RM_KnockbackBlastCinders") +
            "  <TerrainDef ParentName=\"NaturalTerrainBase\">\n    <defName>RM_KnockbackBlastCinders</defName>\n"
            "    <label>blast ash</label>\n    <texturePath>Terrain/Surfaces/Gravel</texturePath>\n  </TerrainDef>\n")}),
    ("G1_PYRE_GROUND_BURNS_TO_GRAVEL", None, {
        "Pyrelands/Defs/TerrainDefs/RM_FE_Brush.xml": XML % (GROUND % ("RM_FE_Ground_Brush", "brush", "Gravel"))}),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-burned-ground-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_burned_ground: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS (Pyrelands' kept deep ash ground is no second ash)")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            for rel, text in files.items():
                f = mods / rel
                if f.exists():
                    print("selftest_handoff_census_burned_ground: UNMEASURED (%s: %s already exists)" % (pid, rel))
                    return 2
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, encoding="utf-8")
            rc, out = run_census(mods)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            if effect is None:
                ok = rc == 0
                print("%s  %s (must stay green): %s" % ("ok  " if ok else "FAIL", pid,
                      last if ok else next((ln for ln in out.splitlines() if ln.startswith("DOUBLED")), last)))
            else:
                seen = [ln for ln in out.splitlines() if ln.startswith("DOUBLED") and (" %s:" % effect) in ln]
                ok = rc == 1 and bool(seen)
                print("%s  %s (%s): %s" % ("ok  " if ok else "FAIL", pid, effect, seen[0] if seen else last))
            if not ok:
                fails.append(pid)
        print("selftest_handoff_census_burned_ground: %s (%d of %d plants read as they must)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
