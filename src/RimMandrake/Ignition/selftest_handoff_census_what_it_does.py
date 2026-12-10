#!/usr/bin/env python3
"""selftest_handoff_census_what_it_does.py -- T_HANDOFF_CENSUS_OFFLINE sees a second producer by what it does: an order
whose fire start lies in another file, a smoke fleck or column of a tenant's own def, a lung hediff fetched by
HediffDef.Named, a column over cells read by ContainsStaticFire, and burning ground turned to ash terrain.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees a blast's smoke, ash, a lung
condition, an order to light a fire or a smoke column twice. Evidence: judge look LOOK-Ignition-blind_round-1-f48f47
(sealed refusal each_effect_once, criterion c42c84d5a45b861c, judged commit eb405bb9b2). These plants all read
"HANDOFF_CENSUS: PASS" there:
  - J1 Pyrelands raises vanilla ToxGasExposure with HediffDef.Named("ToxGasExposure") (the census knew GetNamed only);
  - J2 Pyrelands throws smoke over cells it finds burning with ContainsStaticFire (an API Pyrelands already uses);
  - J3 Pyrelands draws a column over fires with a FleckDef of its own that wears the smoke texture;
  - J4 a Pyrelands float-menu order makes a job whose JobDef's driver (another file) calls TryStartFireIn: the census
    needed the order hook and the fire start in one file;
  - J5 a Pyrelands Designator spawns ThingDefOf.Fire (no fire-start API the census knew);
  - J6 Explosive Knockback throws a blast haze FleckDef of its own that wears the smoke texture;
  - J7 Pyrelands turns the ground under each fire to its deep ash terrain.
This test adds variants one call away: J4B the order calls a helper class in another file that starts the fire, J8 a
Pyrelands fire read calls a helper class that throws the smoke, J9 a Pyrelands fire read calls a helper that sets ash
terrain.

What must stay green: the unplanted copy (Pyrelands' map-generation ruin scorch lays deep ash with no fire read; it is
map dressing, not ash on burned ground), G1 a Pyrelands gizmo that starts no fire, and G2 a Pyrelands generation step that
lays ash terrain and reads no fire.

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
J plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: a J plant reads PASS or a G plant reads FAIL. Exit 2:
could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_what_it_does.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

NS_P = "using System.Linq; using RimWorld; using Verse; using Verse.AI;\nnamespace RimMandrake.Pyrelands {\n"
NS_E = "using RimWorld; using Verse;\nnamespace RimMandrake.ExplosiveKnockback {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
SMOKE_FLECK = ("  <FleckDef ParentName=\"FleckBase\">\n    <defName>%s</defName>\n"
               "    <graphicData><texPath>Things/Mote/Smoke</texPath><shaderType>Transparent</shaderType></graphicData>\n"
               "    <altitudeLayer>MoteOverhead</altitudeLayer>\n  </FleckDef>\n")
PROVIDER = (NS_P +
            "  public class FloatMenuOptionProvider_PyreBurn : FloatMenuOptionProvider {\n"
            "    protected override bool Drafted => true;\n    protected override bool Undrafted => true;\n"
            "    protected override bool Multiselect => false;\n"
            "    protected override FloatMenuOption GetSingleOption(FloatMenuContext context) {\n"
            "      IntVec3 c = context.ClickedCell; Pawn p = context.FirstSelectedPawn;\n"
            "      return new FloatMenuOption(\"Burn here\", () => %s);\n    }\n  }\n}\n")

# (id, effect the census must call DOUBLED or None when the plant must stay PASS, {file under the mods folder: text})
PLANTS = [
    ("J1_PYRE_LUNG_HEDIFFDEF_NAMED", "lung condition from smoke", {
        "Pyrelands/Source/PyrelandsSmokeRasp.cs": NS_P +
        "  public class MapComponent_PyrelandsSmokeRasp : MapComponent {\n"
        "    public MapComponent_PyrelandsSmokeRasp(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 250 != 0) return;\n"
        "      if (map.weatherManager.curWeather.defName != \"RM_FE_Weather_Smoke\") return;\n"
        "      foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)\n"
        "        if (!p.Position.Roofed(map)) HealthUtility.AdjustSeverity(p, HediffDef.Named(\"ToxGasExposure\"), 0.02f);\n"
        "    }\n  }\n}\n"}),
    ("J2_PYRE_COLUMN_CONTAINSSTATICFIRE", "smoke column over a large fire", {
        "Pyrelands/Source/MapComponent_PyreSmokeRise.cs": NS_P +
        "  public class MapComponent_PyreSmokeRise : MapComponent {\n"
        "    public MapComponent_PyreSmokeRise(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 60 != 0) return;\n"
        "      foreach (IntVec3 c in map.AllCells.Where(x => x.ContainsStaticFire(map)).Take(40))\n"
        "        FleckMaker.ThrowSmoke(c.ToVector3Shifted(), map, 3f);\n"
        "    }\n  }\n}\n"}),
    ("J3_PYRE_COLUMN_OWN_FLECK", "smoke column over a large fire", {
        "Pyrelands/Defs/FleckDefs/RM_FE_FireSmokeColumn.xml": XML % (SMOKE_FLECK % "RM_FE_FireColumnPuff"),
        "Pyrelands/Source/MapComponent_PyreColumn2.cs": NS_P +
        "  public class MapComponent_PyreColumn2 : MapComponent {\n"
        "    public MapComponent_PyreColumn2(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 60 != 0) return;\n"
        "      FleckDef col = DefDatabase<FleckDef>.GetNamed(\"RM_FE_FireColumnPuff\");\n"
        "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire).Take(20))\n"
        "        FleckMaker.Static(f.Position, map, col, 4f);\n"
        "    }\n  }\n}\n"}),
    ("J4_PYRE_ORDER_JOBDEF_IN_ANOTHER_FILE", "order to light a fire", {
        "Pyrelands/Defs/JobDefs/RM_FE_LightBurn.xml": XML % (
            "  <JobDef>\n    <defName>RM_FE_LightBurn</defName>\n"
            "    <driverClass>RimMandrake.Pyrelands.JobDriver_PyreLightBurn</driverClass>\n"
            "    <reportString>lighting a burn.</reportString>\n  </JobDef>\n"),
        "Pyrelands/Source/FloatMenuOptionProvider_PyreBurn.cs": PROVIDER %
        "p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(DefDatabase<JobDef>.GetNamed(\"RM_FE_LightBurn\"), c))",
        "Pyrelands/Source/JobDriver_PyreLightBurn.cs": NS_P +
        "  public class JobDriver_PyreLightBurn : JobDriver {\n"
        "    public override bool TryMakePreToilReservations(bool errorOnFailed) => true;\n"
        "    protected override System.Collections.Generic.IEnumerable<Toil> MakeNewToils() {\n"
        "      yield return Toils_Goto.GotoCell(TargetIndex.A, PathEndMode.Touch);\n"
        "      yield return Toils_General.Do(() => FireUtility.TryStartFireIn(job.targetA.Cell, pawn.Map, 0.5f, pawn));\n"
        "    }\n  }\n}\n"}),
    ("J4B_PYRE_ORDER_HELPER_IN_ANOTHER_FILE", "order to light a fire", {
        "Pyrelands/Source/FloatMenuOptionProvider_PyreBurn.cs": PROVIDER % "PyreKindling.Light(c, p.Map, p)",
        "Pyrelands/Source/PyreKindling.cs": NS_P +
        "  public static class PyreKindling {\n"
        "    public static void Light(IntVec3 c, Map map, Pawn by) { FireUtility.TryStartFireIn(c, map, 0.5f, by); }\n"
        "  }\n}\n"}),
    ("J5_PYRE_DESIGNATOR_SPAWNS_FIRE", "order to light a fire", {
        "Pyrelands/Source/Designator_PyreKindle.cs": NS_P +
        "  public class Designator_PyreKindle : Designator {\n"
        "    public override AcceptanceReport CanDesignateCell(IntVec3 c) => c.InBounds(Map);\n"
        "    public override void DesignateSingleCell(IntVec3 c) { GenSpawn.Spawn(ThingDefOf.Fire, c, Map); }\n"
        "  }\n}\n"}),
    ("J6_EK_BLAST_SMOKE_OWN_FLECK", "blast smoke", {
        "ExplosiveKnockback/Defs/FleckDefs/RM_KnockbackBlastHaze.xml": XML % (SMOKE_FLECK % "RM_KnockbackBlastHaze"),
        "ExplosiveKnockback/Source/RM_KnockbackHazeShow.cs": NS_E +
        "  public static class RM_KnockbackHazeShow {\n"
        "    public static void Show(IntVec3 c, Map map, float r) {\n"
        "      FleckDef haze = DefDatabase<FleckDef>.GetNamed(\"RM_KnockbackBlastHaze\");\n"
        "      for (int i = 0; i < 6; i++) FleckMaker.Static(c, map, haze, r * 2f);\n"
        "    }\n  }\n}\n"}),
    ("J7_PYRE_ASH_TERRAIN_ON_BURN", "ash on burned ground", {
        "Pyrelands/Source/MapComponent_PyreBurnToAsh.cs": NS_P +
        "  public class MapComponent_PyreBurnToAsh : MapComponent {\n"
        "    public MapComponent_PyreBurnToAsh(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 250 != 0) return;\n"
        "      TerrainDef ash = DefDatabase<TerrainDef>.GetNamed(\"RM_FE_Ash_Deep\");\n"
        "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire).ToList())\n"
        "        map.terrainGrid.SetTerrain(f.Position, ash);\n"
        "    }\n  }\n}\n"}),
    ("J8_PYRE_COLUMN_HELPER_IN_ANOTHER_FILE", "smoke column over a large fire", {
        "Pyrelands/Source/MapComponent_PyreFireWatch.cs": NS_P +
        "  public class MapComponent_PyreFireWatch : MapComponent {\n"
        "    public MapComponent_PyreFireWatch(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 60 != 0) return;\n"
        "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire).Take(20)) PyreSmokePuff.Rise(f.Position, map);\n"
        "    }\n  }\n}\n",
        "Pyrelands/Source/PyreSmokePuff.cs": NS_P +
        "  public static class PyreSmokePuff {\n"
        "    public static void Rise(IntVec3 c, Map map) { FleckMaker.ThrowSmoke(c.ToVector3Shifted(), map, 3f); }\n"
        "  }\n}\n"}),
    ("J9_PYRE_ASH_TERRAIN_HELPER_IN_ANOTHER_FILE", "ash on burned ground", {
        "Pyrelands/Source/MapComponent_PyreScorchWatch.cs": NS_P +
        "  public class MapComponent_PyreScorchWatch : MapComponent {\n"
        "    public MapComponent_PyreScorchWatch(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      if (Find.TickManager.TicksGame % 250 != 0) return;\n"
        "      foreach (IntVec3 c in map.AllCells.Where(x => x.ContainsStaticFire(map)).ToList()) PyreGround.Scorch(c, map);\n"
        "    }\n  }\n}\n",
        "Pyrelands/Source/PyreGround.cs": NS_P +
        "  public static class PyreGround {\n"
        "    public static void Scorch(IntVec3 c, Map map) {\n"
        "      map.terrainGrid.SetTerrain(c, DefDatabase<TerrainDef>.GetNamed(\"RM_FE_Ash_Heavy\"));\n    }\n  }\n}\n"}),
    ("G1_PYRE_GIZMO_STARTS_NO_FIRE", None, {
        "Pyrelands/Source/CompAshFieldToggle.cs": NS_P +
        "  public class CompAshFieldToggle : ThingComp {\n    public bool shown = true;\n"
        "    public override System.Collections.Generic.IEnumerable<Gizmo> CompGetGizmosExtra() {\n"
        "      yield return new Command_Toggle { defaultLabel = \"Ash field\", isActive = () => shown,"
        " toggleAction = () => shown = !shown };\n    }\n  }\n}\n"}),
    ("G2_PYRE_GENSTEP_ASH_TERRAIN_NO_FIRE", None, {
        "Pyrelands/Source/GenStep_PyreAshPatches.cs": NS_P +
        "  public class GenStep_PyreAshPatches : GenStep {\n    public override int SeedPart => 77120931;\n"
        "    public override void Generate(Map map, GenStepParams parms) {\n"
        "      TerrainDef ash = DefDatabase<TerrainDef>.GetNamedSilentFail(\"RM_FE_Ash_Deep\");\n"
        "      if (ash == null) return;\n"
        "      foreach (IntVec3 c in map.AllCells) if (Rand.Chance(0.02f)) map.terrainGrid.SetTerrain(c, ash);\n"
        "    }\n  }\n}\n"}),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-what-it-does-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_what_it_does: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS (the map-generation ruin scorch is no second producer)")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            for rel, text in files.items():
                f = mods / rel
                if f.exists():
                    print("selftest_handoff_census_what_it_does: UNMEASURED (%s: %s already exists)" % (pid, rel))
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
        print("selftest_handoff_census_what_it_does: %s (%d of %d plants read as they must)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
