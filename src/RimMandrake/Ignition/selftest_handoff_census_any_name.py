#!/usr/bin/env python3
"""selftest_handoff_census_any_name.py -- T_HANDOFF_CENSUS_OFFLINE finds a second producer under any name.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire." Judge look LOOK-Ignition-blind_round-1 (sealed refusal each_effect_once, 37c47ab373): the census
(selftest_handoff_census.py) knew a second producer only by its old identifier, so Explosive Knockback throwing vanilla
smoke on every blast, a second Pyrelands smoke-lung hediff under a new defName, and Ignition showing one blast's smoke
twice all read "HANDOFF_CENSUS: PASS". Judge look LOOK-Ignition-blind_round-1-04c381 (sealed refusal each_effect_once,
196ae03b64): the census still matched those producers by name, so three more read PASS: a Pyrelands hediff that cuts
Breathing under a name with no smoke word ('ash cough'), an Explosive Knockback hediff that draws a pawn overlay under a
name with no soot word ('grimy'), and Explosive Knockback fetching the vanilla Smoke fleck by name
(DefDatabase<FleckDef>.GetNamed("Smoke")). The last three plants (PYRE_ASH_COUGH, EK_GRIME_OVERLAY, EK_SMOKE_BY_NAME) are
those three.

This test copies the .cs and .xml files of the five mods the census reads to a scratch folder (the tree is never edited),
plants one second producer per effect under a new name, and runs the census on the copy (--mods). Green: the unplanted
copy reads PASS (exit 0), and each plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: a plant reads PASS.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_any_name.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODS = HERE.parent
CENSUS = HERE / "selftest_handoff_census.py"
COPIED = ("Ignition", "ExplosiveKnockback", "Pyrelands", "MandrakePatches", "EnvironmentalHazards")
SKIP = {"bin", "obj"}

# (id, effect the census must call DOUBLED, file under the mods folder, old text or None for a new file, new text)
PLANTS = [
    ("EK_THROWS_SMOKE", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackShow.cs",
     "            bool current = map == Find.CurrentMap;\n",
     "            bool current = map == Find.CurrentMap;\n"
     "            for (int i = 0; i < 6; i++) FleckMaker.ThrowSmoke(pos, map, 2.5f);\n"),
    ("EK_PAINTS_SOOT", "blast soot on walls, doors, furniture and floors", "ExplosiveKnockback/Source/RM_KnockbackBlackenWalls.cs",
     None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.ExplosiveKnockback {\n  public static class RM_KnockbackBlackenWalls {\n"
     "    public static void Blacken(Building b, ColorDef black) { b.ChangePaint(black); }\n  }\n}\n"),
    ("EK_SOOTS_PAWNS", "blast soot on pawns", "ExplosiveKnockback/Defs/HediffDefs/RM_Knockback_Blackened.xml",
     None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffDef>\n    <defName>RM_KnockbackBlackened</defName>\n"
     "    <label>sooted</label>\n    <hediffClass>HediffWithComps</hediffClass>\n  </HediffDef>\n</Defs>\n"),
    ("PYRE_LAYS_ASH", "ash on burned ground", "Pyrelands/Source/PyrelandsBurnAsh.cs",
     None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n  public static class PyrelandsBurnAsh {\n"
     "    public static void Lay(IntVec3 c, Map map) { FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash); }\n  }\n}\n"),
    ("PYRE_SMOKE_LUNGS", "lung condition from smoke", "Pyrelands/Defs/HediffDefs/RM_PyrelandsHediffs.xml",
     "</Defs>",
     "  <HediffDef ParentName=\"DiseaseBase\">\n    <defName>RM_FE_SmokeLungs</defName>\n    <label>smoke lungs</label>\n"
     "  </HediffDef>\n</Defs>"),
    ("MP_SET_FIRE", "order to light a fire", "MandrakePatches/Source/SetFireOrder/SetFireOrder.cs",
     None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Patches {\n"
     "  public class FloatMenuOptionProvider_SetFire : FloatMenuOptionProvider {\n"
     "    static void Light(IntVec3 c, Map map) { FireUtility.TryStartFireIn(c, map, 0.5f, null); }\n  }\n}\n"),
    ("EH_FIRE_PLUME", "smoke column over a large fire", "EnvironmentalHazards/Source/RM_MapComponent_FirePlume.cs",
     None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.EnvironmentalHazards {\n"
     "  public class RM_MapComponent_FirePlume : MapComponent {\n    public RM_MapComponent_FirePlume(Map map) : base(map) { }\n"
     "    public override void MapComponentTick() {\n"
     "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire))\n"
     "        FleckMaker.ThrowSmoke(f.DrawPos, map, 3f);\n    }\n  }\n}\n"),
    ("IGN_SMOKE_TWICE", "blast smoke", "Ignition/Source/Game/Blast.cs",
     "            ShowBlastSmoke(n);\n            return true;",
     "            ShowBlastSmoke(n);\n            ShowBlastSmoke(n);\n            return true;"),
    ("PYRE_ASH_COUGH", "lung condition from smoke", "Pyrelands/Defs/HediffDefs/RM_PyrelandsAshCough.xml",
     None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffDef>\n    <defName>RM_FE_AshCough</defName>\n"
     "    <label>ash cough</label>\n    <hediffClass>HediffWithComps</hediffClass>\n    <stages>\n      <li>\n"
     "        <capMods>\n          <li><capacity>Breathing</capacity><offset>-0.15</offset></li>\n        </capMods>\n"
     "      </li>\n    </stages>\n  </HediffDef>\n</Defs>\n"),
    ("EK_GRIME_OVERLAY", "blast soot on pawns", "ExplosiveKnockback/Defs/HediffDefs/RM_Knockback_Grime.xml",
     None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffDef>\n    <defName>RM_KnockbackGrime</defName>\n"
     "    <label>grimy</label>\n    <hediffClass>HediffWithComps</hediffClass>\n    <isBad>false</isBad>\n"
     "    <renderNodeProperties>\n      <li Class=\"PawnRenderNodeProperties_Overlay\">\n"
     "        <overlayLayer>Body</overlayLayer>\n      </li>\n    </renderNodeProperties>\n  </HediffDef>\n</Defs>\n"),
    ("EK_SMOKE_BY_NAME", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackShow.cs",
     "            bool current = map == Find.CurrentMap;\n",
     "            bool current = map == Find.CurrentMap;\n"
     "            FleckDef puff = DefDatabase<FleckDef>.GetNamed(\"Smoke\");\n"
     "            for (int i = 0; i < 6; i++) map.flecks.CreateFleck(FleckMaker.GetDataStatic(pos, map, puff, 2.5f));\n"),
]


def copy_mods(dest: Path) -> None:
    for mod in COPIED:
        for root, dirs, files in os.walk(MODS / mod):
            dirs[:] = [d for d in dirs if d not in SKIP]
            for f in files:
                if f.endswith((".cs", ".xml")):
                    src = Path(root) / f
                    out = dest / src.relative_to(MODS)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, out)


def run_census(mods: Path) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(CENSUS), "--mods", str(mods)], capture_output=True, text=True, timeout=600)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-any-name-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_any_name: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, rel, old, new) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            f = mods / rel
            if old is None:
                if f.exists():
                    print("selftest_handoff_census_any_name: UNMEASURED (%s: %s already exists)" % (pid, rel))
                    return 2
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(new, encoding="utf-8")
            else:
                text = f.read_text(encoding="utf-8")
                if text.count(old) != 1:
                    print("selftest_handoff_census_any_name: UNMEASURED (%s: the planted text is in %s %d times)"
                          % (pid, rel, text.count(old)))
                    return 2
                f.write_text(text.replace(old, new), encoding="utf-8")
            rc, out = run_census(mods)
            doubled = [ln for ln in out.splitlines() if ln.startswith("DOUBLED") and (" %s:" % effect) in ln]
            caught = rc == 1 and bool(doubled)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, effect, doubled[0] if doubled else last))
            if not caught:
                fails.append(pid)
        print("selftest_handoff_census_any_name: %s (%d of %d planted second producers caught)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
