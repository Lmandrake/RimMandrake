#!/usr/bin/env python3
"""selftest_handoff_census_drawn_tinted_lung_flame.py -- T_HANDOFF_CENSUS_OFFLINE sees a second producer that draws smoke
with a texture from code, tints blast-hit things with SetColor, gives a lung condition through the lung part or any
condition from code that reads smoke gas, or starts fire from a player order with flame damage or TryAttachFire.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while a tenant (or Ignition itself) makes a second
smoke column, blast smoke, blast soot, lung condition or order to light a fire. Evidence: judge look
LOOK-Ignition-blind_round-1-04c1b6 (sealed refusal each_effect_once, criterion c42c84d5a45b861c, judged commit
3d7db7154d42). These four plants read "HANDOFF_CENSUS: PASS (8 of 8 rows hold; 7 effects, 1 declarations)" there:
  - a Pyrelands MapComponent over ThingDefOf.Fire drawing Graphics.DrawMesh with MaterialPool.MatFrom("Things/Mote/Smoke")
    (here D1);
  - a Pyrelands Command_Action 'Light pyre' running GenExplosion.DoExplosion(..., DamageDefOf.Flame, ...) (F1);
  - a Pyrelands 'soot cough' HediffDef with <partEfficiencyOffset> given on BodyPartDefOf.Lung to colonists where
    gasGrid.DensityAt(.., GasType.BlindSmoke) is above 0 (L1);
  - an Explosive Knockback b.SetColor(dark) on CompColorable edifices in the blast radius (P1).
The rest are the same holes by another spelling: a vanilla gas-cloud texture or a const path (D2, D3), Ignition's own
second column drawn by mesh (D4), flame damage by name and TryAttachFire (F2, F3), a smoke-gas condition with no lung word
(L2), the DrawColor setter and a Pyrelands tint at a blast (P2, P3).

What must stay green:
  - the unplanted copy;
  - G1 a Pyrelands gizmo that sets off a Bomb blast (no fire start);
  - G2 a Pyrelands class over fires that draws ember sparks (a texture that is not smoke);
  - G3 a Pyrelands venom hediff with <partEfficiencyOffset> given on a leg, in code that reads no smoke;
  - G4 a Pyrelands dye gizmo that calls SetColor on a building, in code that reads no blast.

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
other plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: a plant that must be seen reads PASS, or a G plant
reads FAIL. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_drawn_tinted_lung_flame.py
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
SOOT = "blast soot on walls, doors, furniture and floors"
LUNG = "lung condition from smoke"
ORDER = "order to light a fire"
COLUMN = "smoke column over a large fire"
USING = "using System.Collections.Generic; using System.Linq; using RimWorld; using UnityEngine; using Verse; using Verse.AI;\n"
NS_P = USING + "namespace RimMandrake.Pyrelands {\n"
NS_EK = USING + "namespace RimMandrake.ExplosiveKnockback {\n"
NS_IGN = USING + "namespace RimMandrake.Ignition {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"


def plume(ns: str, cls: str, tex: str) -> str:
    """A map component that, over 40 or more fires, draws stacked quads of texture `tex` (a C# expression) above them."""
    return (ns + "  public class %s : MapComponent {\n    public %s(Map map) : base(map) { }\n" % (cls, cls) +
            "    public override void MapComponentUpdate() {\n"
            "      List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);\n"
            "      if (fires.Count < 40) return;\n"
            "      Material mat = MaterialPool.MatFrom(%s, ShaderDatabase.Transparent);\n"
            "      Vector3 c = Vector3.zero; foreach (Thing f in fires) c += f.DrawPos; c /= fires.Count;\n"
            "      for (int k = 0; k < 8; k++)\n"
            "        Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(c + new Vector3(0f, 9f, k * 1.5f), Quaternion.identity,"
            " new Vector3(6f + k, 1f, 6f + k)), mat, 0);\n"
            "    }\n  }\n}\n" % tex)


def gizmo(cls: str, action: str) -> str:
    """A Pyrelands ThingComp whose one player gizmo runs `action` (a C# statement)."""
    return (NS_P +
            "  public class %s : ThingComp {\n"
            "    public override IEnumerable<Gizmo> CompGetGizmosExtra() {\n"
            "      yield return new Command_Action { defaultLabel = \"Light pyre\", action = () => { %s } };\n"
            "    }\n  }\n}\n" % (cls, action))


def hediff_def(name: str, label: str, stage: str) -> str:
    return XML % ("  <HediffDef>\n    <defName>%s</defName>\n    <label>%s</label>\n"
                  "    <hediffClass>HediffWithComps</hediffClass>\n    <stages>\n      <li>%s</li>\n    </stages>\n"
                  "  </HediffDef>\n" % (name, label, stage))


def giver(cls: str, hediff: str, where: str, part: str) -> str:
    """A Pyrelands map component that gives hediff `hediff` (on the part `part`) to colonists where `where` holds."""
    return (NS_P +
            "  public class %s : MapComponent {\n    public %s(Map map) : base(map) { }\n"
            "    public override void MapComponentTick() {\n"
            "      if (Find.TickManager.TicksGame %% 250 != 0) return;\n"
            "      HediffDef h = DefDatabase<HediffDef>.GetNamed(\"%s\");\n"
            "      foreach (Pawn p in map.mapPawns.FreeColonistsSpawned) {\n"
            "        if (!(%s) || p.health.hediffSet.HasHediff(h)) continue;\n"
            "        p.health.AddHediff(h, %s);\n"
            "      }\n    }\n  }\n}\n" % (cls, cls, hediff, where, part))


def ek_tint(cls: str, paint: str) -> str:
    """An Explosive Knockback helper that runs `paint` on each colourable edifice b in a blast's radius."""
    return (NS_EK +
            "  public static class %s {\n"
            "    public static void Darken(Map map, IntVec3 center, float radius) {\n"
            "      foreach (IntVec3 c in GenRadial.RadialCellsAround(center, radius, true)) {\n"
            "        if (!c.InBounds(map)) continue;\n"
            "        Building b = c.GetEdifice(map);\n"
            "        if (b != null && b.TryGetComp<CompColorable>() != null) %s\n"
            "      }\n    }\n  }\n}\n" % (cls, paint))


LUNG_PART = "p.RaceProps.body.GetPartsWithDef(BodyPartDefOf.Lung).FirstOrDefault()"
IN_SMOKE = "map.gasGrid.DensityAt(p.Position, GasType.BlindSmoke) > 0"
DARK = "new Color(0.18f, 0.17f, 0.16f)"

# (id, effect it must read DOUBLED for, or None when it must stay green, {file under src/RimMandrake: text})
PLANTS = [
    ("D1_PYRE_COLUMN_SMOKE_TEXTURE_BY_MESH", COLUMN, {
        "Pyrelands/Source/MapComponent_PyrelandsHeatPlume.cs":
            plume(NS_P, "MapComponent_PyrelandsHeatPlume", "\"Things/Mote/Smoke\"")}),
    ("D2_PYRE_COLUMN_GAS_CLOUD_TEXTURE_BY_MESH", COLUMN, {
        "Pyrelands/Source/MapComponent_PyrelandsCloudPlume.cs":
            plume(NS_P, "MapComponent_PyrelandsCloudPlume", "\"Things/Gas/GasCloudThickA\"")}),
    ("D3_EK_BLAST_HAZE_SMOKE_TEXTURE_CONST", SMOKE, {
        "ExplosiveKnockback/Source/RM_KnockbackHaze.cs": NS_EK +
            "  public static class RM_KnockbackHaze {\n    private const string HazeTex = \"Things/Mote/Smoke\";\n"
            "    public static void Draw(Vector3 at, float radius) {\n"
            "      Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(at, Quaternion.identity, new Vector3(radius, 1f, radius)),"
            " MaterialPool.MatFrom(HazeTex, ShaderDatabase.Transparent), 0);\n    }\n  }\n}\n"}),
    ("D4_IGNITION_SECOND_COLUMN_BY_MESH", COLUMN, {
        "Ignition/Source/Game/RM_IgnitionPlumeB.cs":
            plume(NS_IGN, "RM_IgnitionPlumeB", "\"Things/Mote/Smoke\"")}),
    ("F1_PYRE_GIZMO_FLAME_BLAST", ORDER, {
        "Pyrelands/Source/CompPyrelandsLightPyre.cs":
            gizmo("CompPyrelandsLightPyre", "GenExplosion.DoExplosion(parent.Position, parent.Map, 1.9f, DamageDefOf.Flame, null);")}),
    ("F2_PYRE_GIZMO_FLAME_DAMAGE_BY_NAME", ORDER, {
        "Pyrelands/Source/CompPyrelandsSingePyre.cs":
            gizmo("CompPyrelandsSingePyre",
                  "parent.TakeDamage(new DamageInfo(DefDatabase<DamageDef>.GetNamed(\"Flame\"), 5f));")}),
    ("F3_PYRE_ORDER_TRY_ATTACH_FIRE", ORDER, {
        "Pyrelands/Source/CompPyrelandsKindle.cs":
            gizmo("CompPyrelandsKindle", "parent.TryAttachFire(0.6f, null);")}),
    ("L1_PYRE_LUNG_PART_HEDIFF_IN_SMOKE", LUNG, {
        "Pyrelands/Defs/HediffDefs/RM_FE_SootCough.xml":
            hediff_def("RM_FE_SootCough", "soot cough", "<partEfficiencyOffset>-0.4</partEfficiencyOffset>"),
        "Pyrelands/Source/MapComponent_PyrelandsSootCough.cs":
            giver("MapComponent_PyrelandsSootCough", "RM_FE_SootCough", IN_SMOKE, LUNG_PART)}),
    ("L2_PYRE_ANY_HEDIFF_GIVEN_IN_SMOKE_GAS", LUNG, {
        "Pyrelands/Defs/HediffDefs/RM_FE_Grit.xml":
            hediff_def("RM_FE_Grit", "grit", "<painOffset>0.1</painOffset>"),
        "Pyrelands/Source/MapComponent_PyrelandsGrit.cs":
            giver("MapComponent_PyrelandsGrit", "RM_FE_Grit", IN_SMOKE, "null")}),
    ("P1_EK_BLAST_SETCOLOR", SOOT, {
        "ExplosiveKnockback/Source/RM_JudgePlantBlastTint.cs": ek_tint("RM_JudgePlantBlastTint", "b.SetColor(%s);" % DARK)}),
    ("P2_EK_BLAST_DRAWCOLOR_SETTER", SOOT, {
        "ExplosiveKnockback/Source/RM_KnockbackGrime.cs": ek_tint("RM_KnockbackGrime", "b.DrawColor = %s;" % DARK)}),
    ("P3_PYRE_TINT_AT_EXPLOSION_CELL", SOOT, {
        "Pyrelands/Source/Patch_PyreBlastTint.cs": NS_P +
            "  [HarmonyLib.HarmonyPatch(typeof(DamageWorker), \"ExplosionAffectCell\")]\n"
            "  public static class Patch_PyreBlastTint {\n"
            "    public static void Postfix(Explosion explosion, IntVec3 c) {\n"
            "      Building b = c.GetEdifice(explosion.Map);\n"
            "      if (b != null) b.SetColor(%s);\n    }\n  }\n}\n" % DARK}),
    ("G1_PYRE_GIZMO_BOMB_BLAST_NO_FIRE", None, {
        "Pyrelands/Source/CompPyrelandsBlastPod.cs":
            gizmo("CompPyrelandsBlastPod", "GenExplosion.DoExplosion(parent.Position, parent.Map, 1.9f, DamageDefOf.Bomb, null);")}),
    ("G2_PYRE_SPARKS_OVER_FIRES", None, {
        "Pyrelands/Source/MapComponent_PyrelandsSparks.cs":
            plume(NS_P, "MapComponent_PyrelandsSparks", "\"Things/Mote/MicroSparks\"")}),
    ("G3_PYRE_VENOM_ON_A_LEG_NO_SMOKE", None, {
        "Pyrelands/Defs/HediffDefs/RM_FE_StingNumb.xml":
            hediff_def("RM_FE_StingNumb", "numb leg", "<partEfficiencyOffset>-0.3</partEfficiencyOffset>"),
        "Pyrelands/Source/MapComponent_PyrelandsSting.cs":
            giver("MapComponent_PyrelandsSting", "RM_FE_StingNumb", "p.Position.GetEdifice(map) != null",
                  "p.RaceProps.body.GetPartsWithDef(BodyPartDefOf.Leg).FirstOrDefault()")}),
    ("G4_PYRE_DYE_GIZMO_NO_BLAST", None, {
        "Pyrelands/Source/CompPyrelandsDye.cs":
            gizmo("CompPyrelandsDye", "parent.SetColor(new Color(0.5f, 0.3f, 0.2f));")}),
]


def main() -> int:
    name = "selftest_handoff_census_drawn_tinted_lung_flame"
    with tempfile.TemporaryDirectory(prefix="handoff-drawn-tinted-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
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
            for rel, text in files.items():
                f = mods / rel
                if f.exists():
                    print("%s: UNMEASURED (%s: %s already exists)" % (name, pid, rel))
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
        print("%s: %s (%d of %d plants read as they must)"
              % (name, "PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
