#!/usr/bin/env python3
"""selftest_handoff_census_stand_down_and_alias.py -- T_HANDOFF_CENSUS_OFFLINE sees a producer behind a C# alias, Ignition
standing down beside a tenant, and a lung condition that is defined but never given.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Judge look LOOK-Ignition-blind_round-1-2c08e1 (sealed refusal each_effect_once on 17799c4d0a): three planted faults read
"HANDOFF_CENSUS: PASS":
  - Explosive Knockback throwing vanilla smoke on every blast through 'using static Verse.FleckMaker;' and a bare
    'ThrowSmoke(...)' (the census knew the smoke throw only as 'FleckMaker.ThrowSmoke');
  - Ignition dropping its light-fire order when Pyrelands is loaded ('if (ModsConfig.IsActive("mandrake.rm.pyrelands"))
    yield break;' in FloatMenuOptionProvider_RM_FireOrders.GetOptions): zero orders, census "ONE";
  - Ignition never giving RM_SmokeInhalation when Pyrelands is loaded (the same gate at the top of Breathing.SetHediff):
    zero lung conditions, census "ONE", because a def marker counted as a producer that runs.
The danger: the player sees an effect twice (a tenant's smoke under an alias) or not at all (Ignition standing down instead
of the tenant, scenes.json sc_each_effect_once rules_out), and for the ash, lung condition, light order and smoke column
the census is the only check (the live scene stages one blast only).

This test copies the .cs and .xml files of the five mods the census reads to a scratch folder (the tree is never edited),
plants each fault below, and runs the census on the copy (--mods). Green: the unplanted copy reads PASS (exit 0); each
fault plant reads FAIL (exit 1) with a DOUBLED, MISSING, STANDS DOWN or NOT GIVEN line for its effect; each plant marked
"green" (a using static of System.Math, a DLC check in a producer file, a dust puff through a FleckMaker alias) still reads
PASS. Red: a fault plant reads PASS, or a green plant reads FAIL.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_stand_down_and_alias.py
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
FAULT_WORDS = ("DOUBLED", "MISSING", "STANDS DOWN", "NOT GIVEN")


def _new_cs(ns: str, usings: str, cls: str, body: str) -> str:
    return ("using RimWorld; using Verse;\n%s\nnamespace %s {\n  public static class %s {\n%s\n  }\n}\n"
            % (usings, ns, cls, body))


# (id, effect the census must name in a fault line, or None for a plant that must stay green, file under the mods folder,
#  old text (None: a new file), new text)
PLANTS = [
    # the judge's plant (1): a smoke throw behind 'using static'
    ("A1_EK_USING_STATIC_THROWSMOKE", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackHaze.cs", None,
     _new_cs("RimMandrake.ExplosiveKnockback", "using static Verse.FleckMaker;", "RM_KnockbackHaze",
             "    public static void AfterExplosion(Explosion e) {\n"
             "      for (int i = 0; i < 6; i++) ThrowSmoke(e.Position.ToVector3Shifted(), e.Map, 2.5f);\n    }")),
    ("A2_EK_ALIAS_FLECKMAKER", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackHaze.cs", None,
     _new_cs("RimMandrake.ExplosiveKnockback", "using FM = Verse.FleckMaker;", "RM_KnockbackHaze",
             "    public static void AfterExplosion(Explosion e) {\n"
             "      FM.ThrowSmoke(e.Position.ToVector3Shifted(), e.Map, 2.5f);\n    }")),
    ("A3_PYRE_USING_STATIC_HEDIFFDEFOF", "lung condition from smoke", "Pyrelands/Source/PyrelandsSmokeChest.cs", None,
     _new_cs("RimMandrake.Pyrelands", "using static RimWorld.HediffDefOf;", "PyrelandsSmokeChest",
             "    public static void Breathe(Pawn p) { p.health.AddHediff(ToxGasExposure); }")),
    ("A4_EK_ALIAS_DEFDATABASE_SMOKE", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackHaze.cs", None,
     _new_cs("RimMandrake.ExplosiveKnockback", "using Flecks = Verse.DefDatabase<Verse.FleckDef>;", "RM_KnockbackHaze",
             "    public static void AfterExplosion(Explosion e) {\n"
             "      FleckDef puff = Flecks.GetNamed(\"Smoke\");\n"
             "      e.Map.flecks.CreateFleck(FleckMaker.GetDataStatic(e.Position.ToVector3Shifted(), e.Map, puff, 2.5f));\n"
             "    }")),
    # the judge's plant (2): Ignition's order stands down beside Pyrelands
    ("S1_IGN_ORDER_STANDS_DOWN_FOR_PYRELANDS", "order to light a fire", "Ignition/Source/Game/FireOrders.cs",
     "            if (pawn == null || m == null || !cell.InBounds(context.map)) yield break;\n",
     "            if (pawn == null || m == null || !cell.InBounds(context.map)) yield break;\n"
     "            if (ModsConfig.IsActive(\"mandrake.rm.pyrelands\")) yield break;\n"),
    # the judge's plant (3): Ignition's lung condition stands down beside Pyrelands
    ("S2_IGN_LUNG_STANDS_DOWN_IN_SETHEDIFF", "lung condition from smoke", "Ignition/Source/Game/Breathing.cs",
     "            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(defName);\n",
     "            if (defName == \"RM_SmokeInhalation\" && ModsConfig.IsActive(\"mandrake.rm.pyrelands\")) return null;\n"
     "            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(defName);\n"),
    ("S3_IGN_BLAST_SMOKE_STANDS_DOWN_FOR_KNOCKBACK", "blast smoke", "Ignition/Source/Game/Blast.cs",
     "            if (Find.CurrentMap != map || FleckDefOf.Smoke == null) return;\n",
     "            if (Find.CurrentMap != map || FleckDefOf.Smoke == null) return;\n"
     "            if (ModLister.GetActiveModWithIdentifier(\"mandrake.rm.explosiveknockback\") != null) return;\n"),
    # the tenant's id held in another file, the gate in the ash producer
    ("S4_IGN_ASH_STANDS_DOWN_BY_ID_CONST", "ash on burned ground", "Ignition/Source/Game/HeatAshSky.cs",
     "            if (ash == null) InitAsh();\n            bool on = S.AshEnabled;\n",
     "            if (ash == null) InitAsh();\n            bool on = S.AshEnabled;\n"
     "            if (ModsConfig.IsActive(RM_TenantIds.Pyre)) return;\n"),
    ("N1_IGN_LUNG_NEVER_GIVEN", "lung condition from smoke", "Ignition/Source/Game/Breathing.cs",
     "            Hediff lung = SetHediff(p, \"RM_SmokeInhalation\", (float)Math.Min(1.0, RM_BreathingRule.HarmDose(s)));\n",
     "            Hediff lung = null;\n"),
    # must stay green
    ("G1_EK_USING_STATIC_MATH", None, "ExplosiveKnockback/Source/RM_KnockbackClamp.cs", None,
     _new_cs("RimMandrake.ExplosiveKnockback", "using static System.Math;", "RM_KnockbackClamp",
             "    public static double Clamp01(double v) { return Max(0.0, Min(1.0, v)); }")),
    ("G2_IGN_DLC_CHECK_IN_BREATHING", None, "Ignition/Source/Game/Breathing.cs",
     "            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(defName);\n",
     "            bool biotech = ModsConfig.IsActive(\"ludeon.rimworld.biotech\") || ModsConfig.BiotechActive;\n"
     "            HediffDef def = DefDatabase<HediffDef>.GetNamedSilentFail(defName);\n"),
    ("G3_EK_ALIAS_FLECKMAKER_DUST", None, "ExplosiveKnockback/Source/RM_KnockbackDust.cs", None,
     _new_cs("RimMandrake.ExplosiveKnockback", "using FM = Verse.FleckMaker;", "RM_KnockbackDust",
             "    public static void Kick(IntVec3 c, Map map) { FM.ThrowDustPuff(c, map, 1.5f); }")),
]
# S4's tenant id lives in a new Ignition file of its own
EXTRA_FILES = {
    "S4_IGN_ASH_STANDS_DOWN_BY_ID_CONST": [
        ("Ignition/Source/Game/RM_TenantIds.cs",
         "namespace RimMandrake.Ignition {\n  public static class RM_TenantIds {\n"
         "    public const string Pyre = \"mandrake.rm.pyrelands\";\n  }\n}\n"),
    ],
}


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


def _write_new(f: Path, text: str) -> bool:
    if f.exists():
        return False
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    return True


def main() -> int:
    name = "selftest_handoff_census_stand_down_and_alias"
    with tempfile.TemporaryDirectory(prefix="handoff-stand-down-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("%s: UNMEASURED (the census on the unplanted copy reads rc %d)" % (name, rc))
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, rel, old, new) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            f = mods / rel
            if old is None:
                if not _write_new(f, new):
                    print("%s: UNMEASURED (%s: %s already exists)" % (name, pid, rel))
                    return 2
            else:
                text = f.read_text(encoding="utf-8")
                if text.count(old) != 1:
                    print("%s: UNMEASURED (%s: the planted text is in %s %d times)" % (name, pid, rel, text.count(old)))
                    return 2
                f.write_text(text.replace(old, new), encoding="utf-8")
            for xrel, xtext in EXTRA_FILES.get(pid, []):
                if not _write_new(mods / xrel, xtext):
                    print("%s: UNMEASURED (%s: %s already exists)" % (name, pid, xrel))
                    return 2
            rc, out = run_census(mods)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            if effect is None:
                ok = rc == 0
                print("%s  %s (must stay green): %s" % ("ok  " if ok else "FAIL", pid, last))
                if not ok:
                    print("\n".join("      " + ln for ln in out.splitlines() if not ln.startswith(("ONE", "DECLARED"))))
            else:
                hit = [ln for ln in out.splitlines()
                       if ln.startswith(FAULT_WORDS) and (" %s:" % effect) in ln]
                ok = rc == 1 and bool(hit)
                print("%s  %s (%s): %s" % ("ok  " if ok else "FAIL", pid, effect, hit[0] if hit else last))
            if not ok:
                fails.append(pid)
        print("%s: %s (%d of %d plants read as they must)"
              % (name, "PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
