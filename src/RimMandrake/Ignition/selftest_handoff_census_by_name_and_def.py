#!/usr/bin/env python3
"""selftest_handoff_census_by_name_and_def.py -- T_HANDOFF_CENSUS_OFFLINE sees a second producer that fetches a vanilla def
by its name, or that a def or patch makes without code: vanilla's Ignite job fetched by name or run by a tenant JobDef,
smoke gas or a smoke thing left by a blast that a def or patch sets up, and fires found through the Fire def fetched by
name.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while a tenant makes a second order to light a fire,
a second blast smoke or a second smoke column over a fire. Evidence: judge look LOOK-Ignition-blind_round-1-cfc007
(sealed refusal each_effect_once, criterion c42c84d5a45b861c, judged commit 1b2e6bc03b). These plants read
"HANDOFF_CENSUS: PASS" there:
  - N1 a Pyrelands float-menu order that runs vanilla's Ignite job fetched by DefDatabase<JobDef>.GetNamed("Ignite");
  - N2 a Pyrelands float-menu order that runs a Pyrelands JobDef whose driverClass is vanilla's JobDriver_Ignite;
  - N3 an Explosive Knockback patch that gives the vanilla high-explosive shell <postExplosionGasType>BlindSmoke;
  - N4 a Pyrelands explosive comp that spawns a smoke def of its own after the blast (postExplosionSpawnThingDef);
  - N5 a Pyrelands smoke throw over fires found through ThingDef.Named("Fire");
  - N6 a Pyrelands smoke throw over fires found through DefDatabase<ThingDef>.GetNamed("Fire").

What must stay green:
  - the unplanted copy;
  - G1 a Pyrelands float-menu order that runs a job fetched by name that starts no fire (vanilla Ingest);
  - G2 a Pyrelands class that counts fires through ThingDef.Named("Fire") and throws no smoke;
  - G3 an Explosive Knockback patch whose blast leaves a gas that is not smoke (<postExplosionGasType>RotStink).

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
N plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: an N plant reads PASS or a G plant reads FAIL. Exit 2:
could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_by_name_and_def.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # a check run leaves no __pycache__ in the mod folder
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

SMOKE = "blast smoke"
ORDER = "order to light a fire"
COLUMN = "smoke column over a large fire"
NS_P = "using System.Linq; using RimWorld; using Verse; using Verse.AI;\nnamespace RimMandrake.Pyrelands {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
PATCH = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Patch>\n%s</Patch>\n"


def order(cls: str, job: str) -> str:
    """A Pyrelands float-menu order on a clicked thing that runs the job `job` (a C# expression)."""
    return (NS_P +
            "  public class %s : FloatMenuOptionProvider {\n"
            "    protected override bool Drafted => true;\n    protected override bool Undrafted => true;\n"
            "    protected override bool Multiselect => false;\n"
            "    protected override FloatMenuOption GetSingleOptionFor(Thing clickedThing, FloatMenuContext context) {\n"
            "      Pawn p = context.FirstSelectedPawn;\n"
            "      return new FloatMenuOption(\"Set alight\", () => p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(%s, clickedThing)));\n"
            "    }\n  }\n}\n" % (cls, job))


def over_fires(cls: str, fires: str, body: str) -> str:
    """A Pyrelands map component that walks the fires found through `fires` and runs `body` on each (t)."""
    return (NS_P +
            "  public class %s : MapComponent {\n    public %s(Map map) : base(map) { }\n"
            "    public int seen;\n"
            "    public override void MapComponentTick() {\n"
            "      if (Find.TickManager.TicksGame %% 60 != 0) return;\n"
            "      foreach (Thing t in map.listerThings.ThingsOfDef(%s).ToList()) { %s }\n"
            "    }\n  }\n}\n" % (cls, cls, fires, body))


def shell_gas(gas: str) -> str:
    return PATCH % ("  <Operation Class=\"PatchOperationAdd\">\n"
                    "    <xpath>Defs/ThingDef[defName=\"Bullet_Shell_HighExplosive\"]/projectile</xpath>\n"
                    "    <value><postExplosionGasType>%s</postExplosionGasType></value>\n  </Operation>\n" % gas)


# (id, effect it must read DOUBLED for, or None when it must stay green, {file under src/RimMandrake: text})
PLANTS = [
    ("N1_PYRE_ORDER_IGNITE_JOB_BY_NAME", ORDER, {
        "Pyrelands/Source/FloatMenuOptionProvider_PyreTorch.cs":
            order("FloatMenuOptionProvider_PyreTorch", "DefDatabase<JobDef>.GetNamed(\"Ignite\")")}),
    ("N2_PYRE_ORDER_OWN_JOBDEF_VANILLA_IGNITE_DRIVER", ORDER, {
        "Pyrelands/Defs/JobDefs/RM_FE_TorchJobs.xml": XML % (
            "  <JobDef>\n    <defName>RM_FE_TorchGrass</defName>\n    <driverClass>JobDriver_Ignite</driverClass>\n"
            "    <reportString>setting TargetA alight.</reportString>\n  </JobDef>\n"),
        "Pyrelands/Source/FloatMenuOptionProvider_PyreTorchGrass.cs":
            order("FloatMenuOptionProvider_PyreTorchGrass", "DefDatabase<JobDef>.GetNamed(\"RM_FE_TorchGrass\")")}),
    ("N3_EK_PATCH_SHELL_LEAVES_BLIND_SMOKE", SMOKE, {
        "ExplosiveKnockback/Patches/RM_Knockback_ShellHaze.xml": shell_gas("BlindSmoke")}),
    ("N4_PYRE_EXPLOSIVE_SPAWNS_OWN_SMOKE_THING", SMOKE, {
        "Pyrelands/Defs/ThingDefs_Items/RM_FE_PodBurst.xml": XML % (
            "  <ThingDef ParentName=\"MoteBase\">\n    <defName>RM_FE_PodHaze</defName>\n"
            "    <graphicData><texPath>Things/Mote/Smoke</texPath></graphicData>\n  </ThingDef>\n"
            "  <ThingDef ParentName=\"ResourceBase\">\n    <defName>RM_FE_BurstPod</defName>\n    <label>burst pod</label>\n"
            "    <comps>\n      <li Class=\"CompProperties_Explosive\">\n        <explosiveRadius>2.9</explosiveRadius>\n"
            "        <explosiveDamageType>Bomb</explosiveDamageType>\n"
            "        <postExplosionSpawnThingDef>RM_FE_PodHaze</postExplosionSpawnThingDef>\n      </li>\n    </comps>\n"
            "  </ThingDef>\n")}),
    ("N5_PYRE_COLUMN_FIRES_BY_THINGDEF_NAMED", COLUMN, {
        "Pyrelands/Source/MapComponent_PyreColumn.cs": over_fires(
            "MapComponent_PyreColumn", "ThingDef.Named(\"Fire\")", "FleckMaker.ThrowSmoke(t.DrawPos, map, 3f);")}),
    ("N6_PYRE_COLUMN_FIRES_BY_GETNAMED", COLUMN, {
        "Pyrelands/Source/MapComponent_PyreColumnB.cs": over_fires(
            "MapComponent_PyreColumnB", "DefDatabase<ThingDef>.GetNamed(\"Fire\")",
            "FleckMaker.ThrowSmoke(t.DrawPos, map, 3f);")}),
    ("G1_PYRE_ORDER_JOB_BY_NAME_STARTS_NO_FIRE", None, {
        "Pyrelands/Source/FloatMenuOptionProvider_PyreGraze.cs":
            order("FloatMenuOptionProvider_PyreGraze", "DefDatabase<JobDef>.GetNamed(\"Ingest\")")}),
    ("G2_PYRE_COUNTS_FIRES_BY_NAME_NO_SMOKE", None, {
        "Pyrelands/Source/MapComponent_PyreFireCount.cs": over_fires(
            "MapComponent_PyreFireCount", "ThingDef.Named(\"Fire\")", "seen++;")}),
    ("G3_EK_PATCH_SHELL_LEAVES_ROT_STINK", None, {
        "ExplosiveKnockback/Patches/RM_Knockback_ShellStink.xml": shell_gas("RotStink")}),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-by-name-and-def-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_by_name_and_def: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            for rel, text in files.items():
                f = mods / rel
                if f.exists():
                    print("selftest_handoff_census_by_name_and_def: UNMEASURED (%s: %s already exists)" % (pid, rel))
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
        print("selftest_handoff_census_by_name_and_def: %s (%d of %d plants read as they must)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
