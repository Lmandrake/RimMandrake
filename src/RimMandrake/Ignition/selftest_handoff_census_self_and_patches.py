#!/usr/bin/env python3
"""selftest_handoff_census_self_and_patches.py -- T_HANDOFF_CENSUS_OFFLINE sees a second blast smoke that a tenant gives by
a DamageDef patch, a blast smoke or soot that Pyrelands makes, and a second producer that Ignition itself makes by another
call.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees an effect twice.
Evidence: judge look LOOK-Ignition-blind_round-1-e126a4 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit 700844a756). These plants read "HANDOFF_CENSUS: PASS" there:
  - P1 an Explosive Knockback patch that gives vanilla Bomb the explosionInteriorFleck Smoke (smoke on every blast);
  - P2 Ignition throwing a second vanilla smoke (FleckMaker.ThrowSmoke) after ShowBlastSmoke(n) in Blast.cs;
  - P3 a second Ignition hediff that lowers Breathing (RM_AshLung), set beside RM_SmokeInhalation in Breathing.cs;
  - P4 a Pyrelands Harmony postfix on DamageWorker.ExplosionStart that throws vanilla smoke;
  - P5 a Pyrelands hediff that draws on the pawn (renderNodeProperties), given to pawns a blast reaches;
  - P6 Ignition throwing a second smoke beside RM_IgnitionDraw.Column(...) in FireWeather.cs.
The same blind spots, by the next spelling:
  - P7 a Pyrelands DamageDef patch whose explosionCellFleck is a smoke fleck of Pyrelands' own;
  - P8 a Pyrelands Harmony postfix on DamageWorker.ExplosionAffectCell that paints the building in the cell;
  - P9 Ignition colouring the blast's floor a second time (SetTerrainColor) in SubmitBlast, outside LaySoot;
  - P10 a second Ignition hediff that draws on the pawn (RM_IgnitionGrime).

What must stay green:
  - the unplanted copy: Ignition's named producers (ShowBlastSmoke, RM_IgnitionDraw.Column, the burning rag's trail,
    LaySoot and its paint restore in TickSoot, RM_SmokeInhalation, RM_IgnitionSoot), and Pyrelands' charred ruins at map
    generation (no blast);
  - G1 an Explosive Knockback patch that gives Bomb the dust fleck BlastDry (dust, not smoke);
  - G2 a Pyrelands comp that throws smoke from a furnace beast's back (no blast, no fire read);
  - G3 a second puff layer inside ShowBlastSmoke (the one blast smoke producer draws more puffs).

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
P plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: a P plant reads PASS or a G plant reads FAIL. Exit 2:
could not measure (a plant's anchor text is missing, or the unplanted copy is not green).

    python3 src/RimMandrake/Ignition/selftest_handoff_census_self_and_patches.py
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
WALLS = "blast soot on walls, doors, furniture and floors"
PAWNS = "blast soot on pawns"
LUNG = "lung condition from smoke"
COLUMN = "smoke column over a large fire"

NS_P = "using System.Linq; using HarmonyLib; using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
PATCH = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Patch>\n%s</Patch>\n"
BOMB_ADD = ("  <Operation Class=\"PatchOperationAdd\">\n    <xpath>Defs/DamageDef[defName=\"Bomb\"]</xpath>\n"
            "    <value>\n      <%s>%s</%s>\n    </value>\n  </Operation>\n</Patch>")
EK_PATCH = "ExplosiveKnockback/Patches/RM_Knockback_DamageDefs.xml"
BLAST_CS = "Ignition/Source/Game/Blast.cs"
SHOW_CALL = "            ShowBlastSmoke(n);\n            return true;"
SHOW_GUARD = "            if (Find.CurrentMap != map || FleckDefOf.Smoke == null) return;\n"
RENDER_HEDIFF = ("  <HediffDef>\n    <defName>%s</defName>\n    <label>%s</label>\n    <hediffClass>HediffWithComps</hediffClass>\n"
                 "    <renderNodeProperties>\n      <li><nodeClass>PawnRenderNode</nodeClass>"
                 "<texPath>Things/Pawn/Overlays/Grime</texPath></li>\n    </renderNodeProperties>\n  </HediffDef>\n")

# (id, effect it must read DOUBLED for, or None when it must stay green,
#  {file under src/RimMandrake: new text, or (anchor text that must be in the file, its replacement)})
PLANTS = [
    ("P1_EK_PATCH_BOMB_INTERIOR_SMOKE", SMOKE, {
        EK_PATCH: ("</Patch>", BOMB_ADD % ("explosionInteriorFleck", "Smoke", "explosionInteriorFleck"))}),
    ("P2_IGN_BLAST_SECOND_THROW", SMOKE, {
        BLAST_CS: (SHOW_CALL, "            ShowBlastSmoke(n);\n"
                   "            FleckMaker.ThrowSmoke(n.Center.ToVector3Shifted(), map, (float)n.Radius);\n"
                   "            return true;")}),
    ("P3_IGN_SECOND_LUNG_HEDIFF", LUNG, {
        "Ignition/Defs/HediffDefs/RM_Ignition_AshLung.xml": XML % (
            "  <HediffDef>\n    <defName>RM_AshLung</defName>\n    <label>ash lung</label>\n"
            "    <hediffClass>HediffWithComps</hediffClass>\n    <stages><li><capMods><li><capacity>Breathing</capacity>"
            "<offset>-0.2</offset></li></capMods></li></stages>\n  </HediffDef>\n"),
        "Ignition/Source/Game/Breathing.cs": (
            "            SetHediff(p, \"RM_EyeSting\", eyeIrritant);\n",
            "            SetHediff(p, \"RM_EyeSting\", eyeIrritant);\n"
            "            SetHediff(p, \"RM_AshLung\", (float)Math.Min(1.0, RM_BreathingRule.HarmDose(s)));\n")}),
    ("P4_PYRE_BLAST_PUFF_POSTFIX", SMOKE, {
        "Pyrelands/Source/PyreBlastPuff.cs": NS_P +
        "  [HarmonyPatch(typeof(DamageWorker), nameof(DamageWorker.ExplosionStart))]\n"
        "  public static class PyreBlastPuff {\n"
        "    public static void Postfix(Explosion explosion) {\n"
        "      FleckMaker.ThrowSmoke(explosion.Position.ToVector3Shifted(), explosion.Map, explosion.radius);\n"
        "    }\n  }\n}\n"}),
    ("P5_PYRE_BLAST_GRIME_HEDIFF", PAWNS, {
        "Pyrelands/Defs/HediffDefs/RM_FE_BlastGrime.xml": XML % (RENDER_HEDIFF % ("RM_FE_BlastGrime", "blast grime")),
        "Pyrelands/Source/PyreBlastGrime.cs": NS_P +
        "  [HarmonyPatch(typeof(DamageWorker), nameof(DamageWorker.ExplosionAffectCell))]\n"
        "  public static class PyreBlastGrime {\n"
        "    public static void Postfix(Explosion explosion, IntVec3 c) {\n"
        "      foreach (Pawn p in c.GetThingList(explosion.Map).OfType<Pawn>().ToList())\n"
        "        p.health.AddHediff(HediffDef.Named(\"RM_FE_BlastGrime\"));\n"
        "    }\n  }\n}\n"}),
    ("P6_IGN_COLUMN_SECOND_THROW", COLUMN, {
        "Ignition/Source/Game/FireWeather.cs": (
            "                        RM_IgnitionDraw.Column(map, col.CentreX, col.CentreY, col.Strength);\n",
            "                        RM_IgnitionDraw.Column(map, col.CentreX, col.CentreY, col.Strength);\n"
            "                    FleckMaker.ThrowSmoke(new Vector3((float)col.CentreX, 0f, (float)col.CentreY), map, 4f);\n")}),
    ("P7_PYRE_PATCH_BOMB_OWN_SMOKE_FLECK", SMOKE, {
        "Pyrelands/Defs/FleckDefs/RM_FE_Puffs.xml": XML % (
            "  <FleckDef ParentName=\"FleckBase\">\n    <defName>RM_FE_Puff</defName>\n    <graphicData>\n"
            "      <texPath>Things/Mote/Smoke</texPath>\n    </graphicData>\n  </FleckDef>\n"),
        "Pyrelands/Patches/RM_Pyrelands_BombPuff.xml": PATCH % (
            "  <Operation Class=\"PatchOperationAdd\">\n    <xpath>Defs/DamageDef[defName=\"Bomb\"]</xpath>\n"
            "    <value><explosionCellFleck>RM_FE_Puff</explosionCellFleck></value>\n  </Operation>\n")}),
    ("P8_PYRE_BLAST_PAINT_POSTFIX", WALLS, {
        "Pyrelands/Source/PyreBlastChar.cs": NS_P +
        "  [HarmonyPatch(typeof(DamageWorker), nameof(DamageWorker.ExplosionAffectCell))]\n"
        "  public static class PyreBlastChar {\n"
        "    public static void Postfix(Explosion explosion, IntVec3 c) {\n"
        "      Building b = c.GetEdifice(explosion.Map);\n"
        "      if (b != null) b.ChangePaint(DefDatabase<ColorDef>.GetNamed(\"RM_FE_Charred\"));\n"
        "    }\n  }\n}\n"}),
    ("P9_IGN_SECOND_FLOOR_COLOUR", WALLS, {
        BLAST_CS: (SHOW_CALL, "            ShowBlastSmoke(n);\n"
                   "            map.terrainGrid.SetTerrainColor(n.Center, DefDatabase<ColorDef>.GetNamed(\"RM_IgnitionSoot_Charred\"));\n"
                   "            return true;")}),
    ("P10_IGN_SECOND_PAWN_OVERLAY", PAWNS, {
        "Ignition/Defs/HediffDefs/RM_Ignition_Grime.xml": XML % (RENDER_HEDIFF % ("RM_IgnitionGrime", "grime"))}),
    ("G1_EK_PATCH_BOMB_DUST_FLECK", None, {
        EK_PATCH: ("</Patch>", BOMB_ADD % ("explosionCellFleck", "BlastDry", "explosionCellFleck"))}),
    ("G2_PYRE_FURNACE_BACK_SMOKE", None, {
        "Pyrelands/Source/CompFurnaceBackSmoke.cs": NS_P +
        "  public class CompFurnaceBackSmoke : ThingComp {\n"
        "    public override void CompTick() {\n"
        "      if (parent.IsHashIntervalTick(250)) FleckMaker.ThrowSmoke(parent.DrawPos, parent.Map, 0.6f);\n"
        "    }\n  }\n}\n"}),
    ("G3_IGN_SECOND_PUFF_LAYER_IN_SHOW", None, {
        BLAST_CS: (SHOW_GUARD, SHOW_GUARD + "            if (FleckDefOf.SmokeGlow == null) return;\n")}),
]


def plant(mods: Path, pid: str, files: dict) -> str | None:
    """Write the plant into the copy; -> an UNMEASURED reason, or None."""
    for rel, change in files.items():
        f = mods / rel
        if isinstance(change, tuple):
            anchor, new = change
            text = f.read_text(encoding="utf-8") if f.is_file() else ""
            if text.count(anchor) != 1:
                return "%s: anchor text found %d times in %s" % (pid, text.count(anchor), rel)
            f.write_text(text.replace(anchor, new), encoding="utf-8")
        else:
            if f.exists():
                return "%s: %s already exists" % (pid, rel)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(change, encoding="utf-8")
    return None


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-self-and-patches-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_self_and_patches: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS (Ignition's named producers and Pyrelands' ruin char are one each)")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            why = plant(mods, pid, files)
            if why:
                print("selftest_handoff_census_self_and_patches: UNMEASURED (%s)" % why)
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
        print("selftest_handoff_census_self_and_patches: %s (%d of %d plants read as they must)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
