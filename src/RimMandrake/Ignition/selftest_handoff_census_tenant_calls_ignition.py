#!/usr/bin/env python3
"""selftest_handoff_census_tenant_calls_ignition.py -- T_HANDOFF_CENSUS_OFFLINE sees a second producer that a tenant
makes through Ignition's own code, a floor that a blast chars a second time, and vanilla smoke found by comparing defNames.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees a doubled effect.
Evidence: judge look LOOK-Ignition-blind_round-1-96c5c9 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit 6b37a3c359). Pyrelands compiles against Ignition (FireEcologyHook.csproj references RimMandrakeIgnition), so
a tenant can call Ignition's own producers. These plants read "HANDOFF_CENSUS: PASS" there:
  - R1 a Pyrelands map component calls RM_IgnitionDraw.Column over every fire (a second column over the same fire);
  - R2 a Pyrelands 'Light pyre' gizmo calls RM_IgnitionIncomingFire.TryStart (a second order to light a fire);
  - R4 an Explosive Knockback postfix on ExplosionAffectCell calls terrainGrid.Notify_TerrainBurned (every blast chars the
    floor a second time; scenes.json sc_each_effect_once: "the pad wears Ignition's soot and no other charring");
  - R6 an Explosive Knockback postfix throws the vanilla Smoke fleck found by `d.defName == "Smoke"`;
  - R8 a Pyrelands 'ash cough' hediff is given to colonists where Ignition's SmokeHeadAt is high (a second lung condition).
More plants of the same blind spots:
  - R3 a Pyrelands gizmo gives Ignition's own light-fire job (RM_IgnitionLightFire) fetched by name;
  - R5 a Pyrelands blast postfix chars the floor through a helper class in another file (one class away);
  - R7 an Explosive Knockback postfix throws Mote_Smoke found by `defName.Contains("Smoke")`;
  - R9 a Pyrelands map component gives Ignition's own RM_SmokeInhalation (a second producer of the one lung condition);
  - R10 a Pyrelands blast postfix asks Ignition to show its last blast again (ReplayLastHotBlast: one blast's smoke twice).

What must stay green:
  - the unplanted copy (Pyrelands' declared bridge: DepositAsh, SubmitAnimalFireAttempt, WeatherWind, AshDepthAt, the burn
    record, and RM_IgnitionIncomingFire.TryStart in PyrelandsFireFront's clock front, which is no player order);
  - G1 a Pyrelands map component that reads SmokeHeadAt to calm animals (reads smoke, gives no hediff);
  - G2 an Explosive Knockback postfix that throws DustPuffThick found by `d.defName == "DustPuffThick"`;
  - G3 a Pyrelands 'windburn' hediff given where Ignition's wind is read (not smoke);
  - G4 an Explosive Knockback blast proof that lays Soil with SetTerrain (staging ground, no charring);
  - G5 a Pyrelands gizmo that shows Ignition's burn record for a cell (an order that starts no fire).

The test copies the .cs and .xml files of the five mods, each tenant's Source/*.csproj and the _Shared sources they link
to a scratch folder (the tree is never edited), plants one change per copy, and runs the census on the copy (--mods).
Green: the unplanted copy and each G plant read PASS (exit 0), and each R plant reads FAIL (exit 1) with a DOUBLED line
for its effect. Red: an R plant reads PASS or a G plant reads FAIL. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_tenant_calls_ignition.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import run_census  # noqa: E402
from selftest_handoff_census_call_sites_and_ash_filth import plant  # noqa: E402
from selftest_handoff_census_effecter_spark_compile_set import copy_tree  # noqa: E402

SMOKE = "blast smoke"
SOOT = "blast soot on walls, doors, furniture and floors"
LUNG = "lung condition from smoke"
ORDER = "order to light a fire"
COLUMN = "smoke column over a large fire"

HEAD = "using System.Collections.Generic;\nusing System.Linq;\nusing HarmonyLib;\nusing RimWorld;\nusing Verse;\n"
PYRE = HEAD + "using RimMandrake.Ignition;\n\nnamespace RimMandrake.Pyrelands\n{\n%s}\n"
EK = HEAD + "\nnamespace RimMandrake.ExplosiveKnockback\n{\n%s}\n"
MAPCOMP = ("    public class %s : MapComponent\n    {\n        public %s(Map map) : base(map) { }\n"
           "        public override void MapComponentTick()\n        {\n            if (Find.TickManager.TicksGame %% 250 != 0) return;\n"
           "%s        }\n    }\n")
GIZMO = ("    public class CompPyreLighter : ThingComp\n    {\n"
         "        public override IEnumerable<Gizmo> CompGetGizmosExtra()\n        {\n"
         "            yield return new Command_Action\n            {\n                defaultLabel = \"Light pyre\",\n"
         "                action = () => { %s }\n            };\n        }\n    }\n")
AFFECT_CELL = ("    [HarmonyPatch(typeof(DamageWorker), \"ExplosionAffectCell\")]\n    public static class %s\n    {\n"
               "        public static void Postfix(Explosion explosion, IntVec3 c)\n        {\n            %s\n        }\n    }\n")
START = ("    [HarmonyPatch(typeof(Explosion), nameof(Explosion.StartExplosion))]\n    public static class %s\n    {\n"
         "        public static void Postfix(Explosion __instance)\n        {\n%s        }\n    }\n")
FIRES = "            foreach (Thing f in map.listerThings.ThingsInGroup(ThingRequestGroup.Fire))\n"
COLONISTS = "            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)\n"
HEDIFF_XML = ("<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffDef>\n    <defName>%s</defName>\n"
              "    <label>%s</label>\n    <hediffClass>HediffWithComps</hediffClass>\n"
              "    <stages>\n      <li><painOffset>0.05</painOffset></li>\n    </stages>\n  </HediffDef>\n</Defs>\n")

# (id, effect it must read DOUBLED for, or None when it must stay green,
#  {file under the copied src/RimMandrake: new text, or (anchor text that must be in the file, its replacement)})
PLANTS = [
    ("R1_PYRE_DRAWS_IGNITION_COLUMN", COLUMN, {
        "Pyrelands/Source/PyrelandsPyreColumn.cs": PYRE % (MAPCOMP % (
            "MapComponent_PyreColumn", "MapComponent_PyreColumn",
            FIRES + "                RM_IgnitionDraw.Column(map, f.Position.x, f.Position.z, 1.0);\n"))}),
    ("R2_PYRE_GIZMO_IGNITION_INCOMING_FIRE", ORDER, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": PYRE % (GIZMO % (
            "RM_IgnitionIncomingFire.TryStart(parent.Map, new List<IntVec3> { parent.Position }, parent.Position,"
            " \"pyre\", \"Pyre\", out IntVec3 lit, out var status);"))}),
    ("R3_PYRE_GIZMO_IGNITION_LIGHT_JOB", ORDER, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": PYRE % (GIZMO % (
            "Pawn pawn = parent.Map.mapPawns.FreeColonistsSpawned.First();"
            " pawn.jobs.TryTakeOrderedJob(JobMaker.MakeJob(DefDatabase<JobDef>.GetNamed(\"RM_IgnitionLightFire\"),"
            " parent.Position));"))}),
    ("R4_EK_BURNS_BLAST_FLOOR", SOOT, {
        "ExplosiveKnockback/Source/RM_Patch_BlastCharFloor.cs": EK % (AFFECT_CELL % (
            "RM_Patch_BlastCharFloor", "explosion.Map.terrainGrid.Notify_TerrainBurned(c);"))}),
    ("R5_PYRE_BURNS_BLAST_FLOOR_VIA_HELPER", SOOT, {
        "Pyrelands/Source/PyrelandsBlastScorch.cs": PYRE % (AFFECT_CELL % (
            "Patch_PyreBlastScorch", "PyreFloorScorch.Char(explosion.Map, c);")),
        "Pyrelands/Source/PyrelandsFloorScorch.cs": PYRE % (
            "    public static class PyreFloorScorch\n    {\n"
            "        public static void Char(Map map, IntVec3 c) { map.terrainGrid.Notify_TerrainBurned(c); }\n    }\n")}),
    ("R6_EK_SMOKE_BY_DEFNAME_COMPARE", SMOKE, {
        "ExplosiveKnockback/Source/RM_Patch_BlastPuff.cs": EK % (START % (
            "RM_Patch_BlastPuff",
            "            FleckDef puff = DefDatabase<FleckDef>.AllDefsListForReading.Find(d => d.defName == \"Smoke\");\n"
            "            FleckMaker.Static(__instance.Position, __instance.Map, puff, 3f);\n"))}),
    ("R7_EK_SMOKE_BY_DEFNAME_CONTAINS", SMOKE, {
        "ExplosiveKnockback/Source/RM_Patch_BlastPuff.cs": EK % (START % (
            "RM_Patch_BlastPuff",
            "            ThingDef mote = DefDatabase<ThingDef>.AllDefs.First(d => d.defName.Contains(\"Smoke\"));\n"
            "            MoteMaker.MakeStaticMote(__instance.Position, __instance.Map, mote, 3f);\n"))}),
    ("R8_PYRE_ASH_COUGH_IN_IGNITION_SMOKE", LUNG, {
        "Pyrelands/Defs/HediffDefs/RM_FE_AshCough.xml": HEDIFF_XML % ("RM_FE_AshCough", "ash cough"),
        "Pyrelands/Source/PyrelandsAshCough.cs": PYRE % (MAPCOMP % (
            "MapComponent_AshCough", "MapComponent_AshCough",
            "            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);\n" + COLONISTS +
            "                if (ign.SmokeHeadAt(p.Position) > 0.3f) p.health.AddHediff(HediffDef.Named(\"RM_FE_AshCough\"));\n"))}),
    ("R9_PYRE_GIVES_IGNITION_LUNG_CONDITION", LUNG, {
        "Pyrelands/Source/PyrelandsPyreFumes.cs": PYRE % (MAPCOMP % (
            "MapComponent_PyreFumes", "MapComponent_PyreFumes",
            COLONISTS + "                if (!p.Position.Roofed(map))"
            " HealthUtility.AdjustSeverity(p, HediffDef.Named(\"RM_SmokeInhalation\"), 0.05f);\n"))}),
    ("R10_PYRE_REPLAYS_IGNITION_BLAST", SMOKE, {
        "Pyrelands/Source/PyrelandsBlastEcho.cs": PYRE % (START % (
            "Patch_PyreBlastEcho", "            RM_IgnitionMapComponent.Of(__instance.Map)?.ReplayLastHotBlast();\n"))}),
    ("G1_PYRE_SMOKE_READ_CALMS_ANIMALS", None, {
        "Pyrelands/Source/PyrelandsSmokeCalm.cs": PYRE % (MAPCOMP % (
            "MapComponent_SmokeCalm", "MapComponent_SmokeCalm",
            "            RM_IgnitionMapComponent ign = RM_IgnitionMapComponent.Of(map);\n"
            "            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)\n"
            "                if (p.RaceProps.Animal && ign.SmokeHeadAt(p.Position) > 0.3f) p.mindState.mentalStateHandler.Reset();\n"))}),
    ("G2_EK_DUST_BY_DEFNAME_COMPARE", None, {
        "ExplosiveKnockback/Source/RM_Patch_BlastDust.cs": EK % (START % (
            "RM_Patch_BlastDust",
            "            FleckDef dust = DefDatabase<FleckDef>.AllDefsListForReading.Find(d => d.defName == \"DustPuffThick\");\n"
            "            FleckMaker.Static(__instance.Position, __instance.Map, dust, 3f);\n"))}),
    ("G3_PYRE_WINDBURN_ON_IGNITION_WIND", None, {
        "Pyrelands/Defs/HediffDefs/RM_FE_Windburn.xml": HEDIFF_XML % ("RM_FE_Windburn", "windburn"),
        "Pyrelands/Source/PyrelandsWindburn.cs": PYRE % (MAPCOMP % (
            "MapComponent_Windburn", "MapComponent_Windburn",
            "            WindSample w = PyrelandsIgnitionBridge.WeatherWind(map);\n" + COLONISTS +
            "                if (w.Speed > 8f) p.health.AddHediff(HediffDef.Named(\"RM_FE_Windburn\"));\n"))}),
    ("G4_EK_BLAST_PROOF_LAYS_SOIL", None, {
        "ExplosiveKnockback/Source/RM_KnockbackProof_SoilPad.cs": EK % (
            "    public static class RM_KnockbackProof_SoilPad\n    {\n"
            "        public static void Stage(Map map, IntVec3 c)\n        {\n"
            "            map.terrainGrid.SetTerrain(c, TerrainDefOf.Soil);\n"
            "            GenExplosion.DoExplosion(c, map, 1.9f, DamageDefOf.Bomb, null);\n        }\n    }\n")}),
    ("G5_PYRE_GIZMO_SHOWS_BURN_RECORD", None, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": PYRE % (GIZMO % (
            "Messages.Message(\"Last burned: \" + PyrelandsIgnitionBridge.BurnTickFromIgnition(parent.Map, parent.Position),"
            " MessageTypeDefOf.NeutralEvent);"))}),
]


def main() -> int:
    name = "selftest_handoff_census_tenant_calls_ignition"
    with tempfile.TemporaryDirectory(prefix="handoff-tenant-calls-") as tmp:
        base = Path(tmp) / "base"
        copy_tree(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("%s: UNMEASURED (the census on the unplanted copy reads rc %d)" % (name, rc))
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            why = plant(mods, pid, files)
            if why:
                print("%s: UNMEASURED (%s)" % (name, why))
                return 2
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
        print("%s: %s (%d of %d plants read as they must)"
              % (name, "PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
