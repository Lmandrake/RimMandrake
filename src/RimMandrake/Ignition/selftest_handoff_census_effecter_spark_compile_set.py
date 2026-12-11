#!/usr/bin/env python3
"""selftest_handoff_census_effecter_spark_compile_set.py -- T_HANDOFF_CENSUS_OFFLINE sees three more kinds of doubled
effect: smoke thrown through an EffecterDef, a fire lit by a blast's chanceToStartFire or by vanilla's Spark, and a
producer in shipped code that the census did not read (a source linked by the csproj from outside the mod folder, or a
compiled file in a folder named Scenario or SelfTest).

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees a doubled effect.
Evidence: judge look LOOK-Ignition-blind_round-1-b1fce9 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit dd5629f28e). These plants read "HANDOFF_CENSUS: PASS" there:
  - R1 Explosive Knockback's blast show spawns an EffecterDef of its own (RM_KnockbackBlastHaze) whose sub-effecter throws
    vanilla Smoke. The census read smoke only in FleckDefs and ThingDefs, never in an EffecterDef;
  - R3 a Pyrelands map component spawns an EffecterDef that throws Smoke over every fire (a second smoke column);
  - R4 a Pyrelands 'Light pyre' gizmo sets off a Bomb blast with chanceToStartFire: 1f (every cell it hits catches fire);
  - R5 a Pyrelands 'Light pyre' gizmo launches vanilla's Spark, which starts a fire where it lands;
  - R6 Explosive Knockback's csproj compiles a file from ..\\..\\_Shared that throws smoke at every blast. The census read
    only the mod folder;
  - R7 Explosive Knockback's csproj compiles Source/Scenario/RM_KnockbackHaze.cs, which throws smoke at every blast. The
    census skipped every folder named Scenario, shipped or not.
More plants of the same blind spots:
  - R2 an Explosive Knockback patch gives vanilla Bomb <explosionCellEffecter> of its own smoke EffecterDef (no code).

What must stay green:
  - the unplanted copy (with each tenant's csproj and the _Shared sources it links);
  - G1 a Pyrelands Bomb gizmo with chanceToStartFire: 0f (a blast that lights nothing is no fire order);
  - G2 an Explosive Knockback EffecterDef that throws dust (DustPuffThick), spawned at a blast;
  - G3 a _Shared file that throws smoke at a blast but that no tenant csproj compiles (it does not ship);
  - G4 a smoke-throwing file in Explosive Knockback's Source/Scenario/ that its csproj does not compile.

The test copies the .cs and .xml files of the five mods, each tenant's Source/*.csproj and the _Shared sources they link
to a scratch folder (the tree is never edited), plants one change per copy, and runs the census on the copy (--mods).
Green: the unplanted copy and each G plant read PASS (exit 0), and each R plant reads FAIL (exit 1) with a DOUBLED line
for its effect. Red: an R plant reads PASS or a G plant reads FAIL. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_effecter_spark_compile_set.py
"""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import COPIED, MODS, copy_mods, run_census  # noqa: E402
from selftest_handoff_census_call_sites_and_ash_filth import plant  # noqa: E402

SMOKE = "blast smoke"
COLUMN = "smoke column over a large fire"
ORDER = "order to light a fire"
EK_SHOW = "ExplosiveKnockback/Source/RM_KnockbackShow.cs"
EK_CSPROJ = "ExplosiveKnockback/Source/RimMandrake_ExplosiveKnockback.csproj"
FLASH = "FleckMaker.Static(pos, map, RM_KnockbackShowDefOf.RM_KnockbackBlastFlash, p.flashScale);"
CSPROJ_ANCHOR = '<Compile Include="RM_KnockbackShow.cs" />'
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
EFFECTER = ("  <EffecterDef>\n    <defName>%s</defName>\n    <children>\n      <li>\n"
            "        <subEffecterClass>SubEffecter_SprayerTriggered</subEffecterClass>\n"
            "        <fleckDef>%s</fleckDef>\n        <burstCount>6~9</burstCount>\n        <scale>2~3</scale>\n"
            "      </li>\n    </children>\n  </EffecterDef>\n")
SPAWN_EFFECTER = (' { Effecter haze = DefDatabase<EffecterDef>.GetNamed("%s").Spawn();'
                  ' haze.Trigger(new TargetInfo(e.Position, map), TargetInfo.Invalid); haze.Cleanup(); }')
HAZE_POSTFIX = ("using HarmonyLib;\nusing RimWorld;\nusing Verse;\n\nnamespace %s\n{\n"
                "    [HarmonyPatch(typeof(Explosion), nameof(Explosion.StartExplosion))]\n"
                "    public static class %s\n    {\n        public static void Postfix(Explosion __instance)\n        {\n"
                "            FleckMaker.ThrowSmoke(__instance.Position.ToVector3Shifted(), __instance.Map, __instance.radius);\n"
                "        }\n    }\n}\n")
GIZMO = ("using System.Collections.Generic;\nusing RimWorld;\nusing Verse;\n\nnamespace RimMandrake.Pyrelands\n{\n"
         "    public class CompPyreLighter : ThingComp\n    {\n"
         "        public override IEnumerable<Gizmo> CompGetGizmosExtra()\n        {\n"
         "            yield return new Command_Action\n            {\n                defaultLabel = \"Light pyre\",\n"
         "                action = () => %s\n            };\n        }\n    }\n}\n")
PLUME = ("using RimWorld;\nusing Verse;\n\nnamespace RimMandrake.Pyrelands\n{\n"
         "    public class MapComponent_FirePlume : MapComponent\n    {\n"
         "        public MapComponent_FirePlume(Map map) : base(map) { }\n"
         "        public override void MapComponentTick()\n        {\n"
         "            if (Find.TickManager.TicksGame % 120 != 0) return;\n"
         "            foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire))\n            {\n"
         "                Effecter eff = DefDatabase<EffecterDef>.GetNamed(\"RM_FE_FirePlume\").Spawn();\n"
         "                eff.Trigger(new TargetInfo(f.Position, map), TargetInfo.Invalid);\n"
         "                eff.Cleanup();\n            }\n        }\n    }\n}\n")
BOMB_PATCH = ("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<Patch>\n  <Operation Class=\"PatchOperationAdd\">\n"
              "    <xpath>Defs/DamageDef[defName=\"Bomb\"]</xpath>\n    <value>\n"
              "      <explosionCellEffecter>RM_KnockbackBlastHaze</explosionCellEffecter>\n"
              "      <explosionCellEffecterChance>0.5</explosionCellEffecterChance>\n"
              "    </value>\n  </Operation>\n</Patch>\n")

# (id, effect it must read DOUBLED for, or None when it must stay green,
#  {file under the copied src/RimMandrake: new text, or (anchor text that must be in the file, its replacement)})
PLANTS = [
    ("R1_EK_BLAST_HAZE_EFFECTER", SMOKE, {
        EK_SHOW: (FLASH, FLASH + SPAWN_EFFECTER % "RM_KnockbackBlastHaze"),
        "ExplosiveKnockback/Defs/EffecterDefs/RM_KnockbackBlastHaze.xml": XML % (EFFECTER % ("RM_KnockbackBlastHaze", "Smoke"))}),
    ("R2_EK_BOMB_CELL_EFFECTER_PATCH", SMOKE, {
        "ExplosiveKnockback/Defs/EffecterDefs/RM_KnockbackBlastHaze.xml": XML % (EFFECTER % ("RM_KnockbackBlastHaze", "Smoke")),
        "ExplosiveKnockback/Patches/RM_Knockback_BombHaze.xml": BOMB_PATCH}),
    ("R3_PYRE_FIRE_PLUME_EFFECTER", COLUMN, {
        "Pyrelands/Source/PyrelandsFirePlume.cs": PLUME,
        "Pyrelands/Defs/EffecterDefs/RM_FE_FirePlume.xml": XML % (EFFECTER % ("RM_FE_FirePlume", "Smoke"))}),
    ("R4_PYRE_BOMB_GIZMO_STARTS_FIRE", ORDER, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": GIZMO % (
            "GenExplosion.DoExplosion(parent.Position, parent.Map, 1.9f, DamageDefOf.Bomb, null, chanceToStartFire: 1f)")}),
    ("R5_PYRE_SPARK_GIZMO", ORDER, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": GIZMO % (
            "{ Projectile p = (Projectile)GenSpawn.Spawn(ThingDefOf.Spark, parent.Position, parent.Map);"
            " p.Launch(parent, parent.Position + IntVec3.North, parent.Position + IntVec3.North, ProjectileHitFlags.All); }")}),
    ("R6_EK_SHARED_LINKED_SMOKE", SMOKE, {
        EK_CSPROJ: (CSPROJ_ANCHOR, CSPROJ_ANCHOR +
                    '\n    <Compile Include="..\\..\\_Shared\\BlastHaze\\BlastHaze.cs" Link="Shared\\BlastHaze.cs" />'),
        "_Shared/BlastHaze/BlastHaze.cs": HAZE_POSTFIX % ("RimMandrake.Shared", "BlastHaze")}),
    ("R7_EK_SCENARIO_FOLDER_COMPILED", SMOKE, {
        EK_CSPROJ: (CSPROJ_ANCHOR, CSPROJ_ANCHOR + '\n    <Compile Include="Scenario\\RM_KnockbackHaze.cs" />'),
        "ExplosiveKnockback/Source/Scenario/RM_KnockbackHaze.cs": HAZE_POSTFIX % (
            "RimMandrake.ExplosiveKnockback", "RM_KnockbackHaze")}),
    ("G1_PYRE_BOMB_GIZMO_NO_FIRE", None, {
        "Pyrelands/Source/PyrelandsPyreLighter.cs": GIZMO % (
            "GenExplosion.DoExplosion(parent.Position, parent.Map, 1.9f, DamageDefOf.Bomb, null, chanceToStartFire: 0f)")}),
    ("G2_EK_DUST_EFFECTER", None, {
        EK_SHOW: (FLASH, FLASH + SPAWN_EFFECTER % "RM_KnockbackBlastDustBurst"),
        "ExplosiveKnockback/Defs/EffecterDefs/RM_KnockbackBlastDustBurst.xml": XML % (
            EFFECTER % ("RM_KnockbackBlastDustBurst", "DustPuffThick"))}),
    ("G3_SHARED_SMOKE_NOT_LINKED", None, {
        "_Shared/BlastHaze/BlastHaze.cs": HAZE_POSTFIX % ("RimMandrake.Shared", "BlastHaze")}),
    ("G4_EK_SCENARIO_FOLDER_NOT_COMPILED", None, {
        "ExplosiveKnockback/Source/Scenario/RM_KnockbackHaze.cs": HAZE_POSTFIX % (
            "RimMandrake.ExplosiveKnockback", "RM_KnockbackHaze")}),
]


def copy_tree(dest: Path) -> None:
    """The five mods' .cs and .xml (copy_mods), each mod's Source/*.csproj, and the _Shared sources those link."""
    copy_mods(dest)
    for mod in COPIED:
        for proj in sorted((MODS / mod / "Source").glob("*.csproj")):
            out = dest / proj.relative_to(MODS)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(proj, out)
            for inc in re.findall(r'<Compile\s+Include="([^"]+)"', proj.read_text(encoding="utf-8", errors="replace")):
                src = (proj.parent / inc.replace("\\", "/")).resolve()
                try:
                    rel = src.relative_to(MODS.resolve())
                except ValueError:
                    continue
                if src.is_file() and not (dest / rel).exists():
                    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest / rel)


def main() -> int:
    name = "selftest_handoff_census_effecter_spark_compile_set"
    with tempfile.TemporaryDirectory(prefix="handoff-effecter-spark-") as tmp:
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
