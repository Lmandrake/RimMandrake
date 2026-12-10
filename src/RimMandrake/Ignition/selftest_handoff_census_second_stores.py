#!/usr/bin/env python3
"""selftest_handoff_census_second_stores.py -- T_HANDOFF_CENSUS_OFFLINE sees a second ash store, a lung condition added
from code and blast soot laid as filth.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees ash, a lung condition or blast
soot twice. Evidence: judge look LOOK-Ignition-blind_round-1-dcb47f (sealed refusal each_effect_once, criterion
c42c84d5a45b861c, judged commit 6bfc6c2a96). These plants all read "HANDOFF_CENSUS: PASS" there:
  - Pyrelands piles ash into vanilla's sand grid (map.sandGrid.SetDepth) on burning cells, or its Ash fall weather gets a
    sandRate above 0: the census knew ash only as vanilla Filth_Ash, although the repo names the sand grid "a second ash
    store beside Ignition's one ash" (Pyrelands Defs/WeatherDefs/Smoke.xml);
  - Pyrelands raises vanilla ToxGasExposure on colonists in its smoke weather from code: the census knew a lung condition
    only as a HediffDef block in a tenant's .xml;
  - Explosive Knockback lays a "blast soot" filth over the blast: the census knew blast soot on things and floors only as
    paint (ChangePaint, SetTerrainColor).
This test adds variants of the same faults: a sand-grid write in PyrelandsIgnitionBridge.cs (that file is let off only for
the vanilla ash its DepositAsh adds), a sandRate set by a patch, a vanilla lung hediff given by a hediffGiver in XML, and a
Pyrelands ash filth of its own.

What must stay green (the unplanted copy holds both): Pyrelands' one-time migration that CLEARS the sand grid
(SetDepth(c, 0f)), and Explosive Knockback's blast crater and scorch scars (doubled_effects.md: "the blast scars are
unchanged"; they are not soot).

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one fault
per copy, and runs the census on the copy (--mods). Green: the unplanted copy reads PASS (exit 0), and each plant reads FAIL
(exit 1) with a DOUBLED line for its effect. Red: a plant reads PASS. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_second_stores.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

BRIDGE_END = "        /// <summary>Marks charred ruin soot in Ignition's soot depth array beside the charred floor paint.</summary>\n"
ASHFALL_SAND = "<sandRate>0</sandRate>"

# (id, effect the census must call DOUBLED, file under the mods folder, old text or None for a new file, new text)
PLANTS = [
    ("PYRE_ASH_SANDGRID", "ash on burned ground", "Pyrelands/Source/PyrelandsBurnSand.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
     "  public class MapComponent_PyrelandsBurnSand : MapComponent {\n"
     "    public MapComponent_PyrelandsBurnSand(Map map) : base(map) { }\n"
     "    public override void MapComponentTick() {\n"
     "      if (Find.TickManager.TicksGame % 250 != 0 || map.sandGrid == null) return;\n"
     "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire)) {\n"
     "        IntVec3 c = f.Position;\n"
     "        map.sandGrid.SetDepth(c, map.sandGrid.GetDepth(c) + 0.1f);\n"
     "      }\n    }\n  }\n}\n"),
    ("PYRE_ASHFALL_SANDRATE", "ash on burned ground", "Pyrelands/Defs/WeatherDefs/AshFall.xml", ASHFALL_SAND,
     "<sandRate>0.4</sandRate>"),
    ("PYRE_SANDRATE_PATCH", "ash on burned ground", "Pyrelands/Patches/RM_Pyrelands_AshSand.xml", None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Patch>\n  <Operation Class=\"PatchOperationReplace\">\n"
     "    <xpath>Defs/WeatherDef[defName=\"RM_FE_Weather_Cinderfall\"]/sandRate</xpath>\n"
     "    <value><sandRate>0.25</sandRate></value>\n  </Operation>\n</Patch>\n"),
    ("PYRE_BRIDGE_SANDGRID", "ash on burned ground", "Pyrelands/Source/PyrelandsIgnitionBridge.cs", BRIDGE_END,
     "        public static void AlsoSand(Map map, IntVec3 c, float d) { map.sandGrid?.AddDepth(c, d); }\n\n" + BRIDGE_END),
    ("PYRE_ASH_FILTH_DEF", "ash on burned ground", "Pyrelands/Defs/ThingDefs_Ash/RM_FE_AshFilth.xml", None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <ThingDef ParentName=\"BaseFilth\">\n"
     "    <defName>RM_FE_AshDrift</defName>\n    <label>ash drift</label>\n"
     "    <graphicData><texPath>Things/Filth/RM_FE_AshCover</texPath><graphicClass>Graphic_Single</graphicClass></graphicData>\n"
     "  </ThingDef>\n</Defs>\n"),
    ("PYRE_SMOKE_TOXGAS", "lung condition from smoke", "Pyrelands/Source/PyrelandsSmokeCough.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
     "  public class MapComponent_PyrelandsSmokeCough : MapComponent {\n"
     "    public MapComponent_PyrelandsSmokeCough(Map map) : base(map) { }\n"
     "    public override void MapComponentTick() {\n"
     "      if (Find.TickManager.TicksGame % 250 != 0) return;\n"
     "      if (map.weatherManager.curWeather.defName != \"RM_FE_Weather_Smoke\") return;\n"
     "      foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)\n"
     "        if (!p.Position.Roofed(map)) HealthUtility.AdjustSeverity(p, HediffDefOf.ToxGasExposure, 0.02f);\n"
     "    }\n  }\n}\n"),
    ("EK_LUNGROT_BY_NAME", "lung condition from smoke", "ExplosiveKnockback/Source/RM_KnockbackDust.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.ExplosiveKnockback {\n  public static class RM_KnockbackDust {\n"
     "    public static void Breathe(Pawn p) {\n"
     "      p.health.AddHediff(DefDatabase<HediffDef>.GetNamed(\"LungRotExposure\"));\n    }\n  }\n}\n"),
    ("PYRE_HEDIFFGIVER_XML", "lung condition from smoke", "Pyrelands/Defs/HediffDefs/RM_PyrelandsSmokeGivers.xml", None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffGiverSetDef>\n"
     "    <defName>RM_FE_SmokeGivers</defName>\n    <hediffGivers>\n"
     "      <li Class=\"HediffGiver_Random\">\n        <hediff>ToxGasExposure</hediff>\n        <mtbDays>2</mtbDays>\n"
     "      </li>\n    </hediffGivers>\n  </HediffGiverSetDef>\n</Defs>\n"),
    ("EK_SOOT_FILTH", "blast soot on walls, doors, furniture and floors",
     "ExplosiveKnockback/Defs/ThingDefs/RM_KnockbackSootFilm.xml", None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <ThingDef ParentName=\"BaseFilth\">\n"
     "    <defName>RM_KnockbackSootFilm</defName>\n    <label>blast soot</label>\n"
     "    <description>A black film of soot left by a blast on floors and walls.</description>\n"
     "    <graphicData><texPath>Things/Filth/RM_KnockbackBlast/Scorch</texPath><graphicClass>Graphic_Random</graphicClass></graphicData>\n"
     "  </ThingDef>\n</Defs>\n"),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-second-stores-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_second_stores: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS (sand-grid clearing and blast scars are no second producer)")
        fails = []
        for i, (pid, effect, rel, old, new) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            f = mods / rel
            if old is None:
                if f.exists():
                    print("selftest_handoff_census_second_stores: UNMEASURED (%s: %s already exists)" % (pid, rel))
                    return 2
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(new, encoding="utf-8")
            else:
                text = f.read_text(encoding="utf-8")
                if text.count(old) != 1:
                    print("selftest_handoff_census_second_stores: UNMEASURED (%s: the planted text is in %s %d times)"
                          % (pid, rel, text.count(old)))
                    return 2
                f.write_text(text.replace(old, new), encoding="utf-8")
            rc, out = run_census(mods)
            seen = [ln for ln in out.splitlines() if ln.startswith("DOUBLED") and (" %s:" % effect) in ln]
            caught = rc == 1 and bool(seen)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, effect, seen[0] if seen else last))
            if not caught:
                fails.append(pid)
        print("selftest_handoff_census_second_stores: %s (%d of %d planted faults caught)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
