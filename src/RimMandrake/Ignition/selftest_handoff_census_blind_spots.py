#!/usr/bin/env python3
"""selftest_handoff_census_blind_spots.py -- T_HANDOFF_CENSUS_OFFLINE sees a second producer in every tenant the bar names.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees an effect twice or not at all.
Evidence: judge look LOOK-Ignition-blind_round-1-e3d722 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit 40cb12e7c4). These plants all read "HANDOFF_CENSUS: PASS" there:
  - Pyrelands gives a light-fire order (a FloatMenuOptionProvider or a Designator that starts a fire): the census looked
    for a second order only in Mandrake Patches;
  - the same order in PyrelandsIgnitionBridge.cs: that file was let off every effect, not only the ash it is let off for;
  - Pyrelands throws smoke over every fire: the census looked for a second column only in Environmental Hazards;
  - Explosive Knockback makes its blast smoke as vanilla smoke gas (GasUtility.AddGas, GasType.BlindSmoke): the census
    knew blast smoke only as flecks and motes;
  - Ignition draws one fire's column twice, or never: the census knew Ignition's column only by a field name;
  - Explosive Knockback adds a hediff that lowers Breathing under a name with no smoke word, or lays vanilla ash: the
    census never read Explosive Knockback for a lung condition or for ash.

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one fault
per copy, and runs the census on the copy (--mods). Green: the unplanted copy reads PASS (exit 0), and each plant reads FAIL
(exit 1) with a DOUBLED or MISSING line for its effect. Red: a plant reads PASS. Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_blind_spots.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

COLUMN_CALL = "                        RM_IgnitionDraw.Column(map, col.CentreX, col.CentreY, col.Strength);\n"
BRIDGE_END = "        /// <summary>Marks charred ruin soot in Ignition's soot depth array beside the charred floor paint.</summary>\n"

# (id, effect the census must call DOUBLED or MISSING, file under the mods folder, old text or None for a new file, new text)
PLANTS = [
    ("PYRE_LIGHT_FIRE_ORDER", "order to light a fire", "Pyrelands/Source/PyrelandsLightFireOrder.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
     "  public class FloatMenuOptionProvider_PyreLightFire : FloatMenuOptionProvider {\n"
     "    static void Light(IntVec3 c, Map map) { FireUtility.TryStartFireIn(c, map, 0.5f, null); }\n  }\n}\n"),
    ("PYRE_BURN_DESIGNATOR", "order to light a fire", "Pyrelands/Source/PyrelandsBurnDesignator.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
     "  public class Designator_PyreBurn : Designator {\n"
     "    public override AcceptanceReport CanDesignateCell(IntVec3 c) => true;\n"
     "    public override void DesignateSingleCell(IntVec3 c) { FireUtility.TryStartFireIn(c, Map, 0.5f, null); }\n  }\n}\n"),
    ("PYRE_BRIDGE_LIGHT_FIRE_ORDER", "order to light a fire", "Pyrelands/Source/PyrelandsIgnitionBridge.cs", BRIDGE_END,
     "        public class FloatMenuOptionProvider_BridgeLightFire : FloatMenuOptionProvider\n        {\n"
     "            static void Light(IntVec3 c, Map map) { FireUtility.TryStartFireIn(c, map, 0.5f, null); }\n        }\n\n"
     + BRIDGE_END),
    ("PYRE_FIRE_COLUMN", "smoke column over a large fire", "Pyrelands/Source/MapComponent_PyreFireColumn.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
     "  public class MapComponent_PyreFireColumn : MapComponent {\n    public MapComponent_PyreFireColumn(Map map) : base(map) { }\n"
     "    public override void MapComponentTick() {\n"
     "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire)) FleckMaker.ThrowSmoke(f.DrawPos, map, 3f);\n"
     "    }\n  }\n}\n"),
    ("EK_SMOKE_GAS", "blast smoke", "ExplosiveKnockback/Source/RM_KnockbackHaze.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.ExplosiveKnockback {\n  public static class RM_KnockbackHaze {\n"
     "    public static void OnBlast(IntVec3 c, Map map) { GasUtility.AddGas(c, map, GasType.BlindSmoke, 255); }\n  }\n}\n"),
    ("IGN_COLUMN_TWICE", "smoke column over a large fire", "Ignition/Source/Game/FireWeather.cs", COLUMN_CALL,
     COLUMN_CALL + COLUMN_CALL),
    ("IGN_COLUMN_NEVER_DRAWN", "smoke column over a large fire", "Ignition/Source/Game/FireWeather.cs", COLUMN_CALL,
     "                        { }\n"),
    ("EK_WHEEZE", "lung condition from smoke", "ExplosiveKnockback/Defs/HediffDefs/RM_Knockback_Wheeze.xml", None,
     "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n  <HediffDef>\n    <defName>RM_KnockbackWheeze</defName>\n"
     "    <label>wheeze</label>\n    <hediffClass>HediffWithComps</hediffClass>\n    <stages>\n      <li>\n"
     "        <capMods>\n          <li><capacity>Breathing</capacity><offset>-0.2</offset></li>\n        </capMods>\n"
     "      </li>\n    </stages>\n  </HediffDef>\n</Defs>\n"),
    ("EK_LAYS_ASH", "ash on burned ground", "ExplosiveKnockback/Source/RM_KnockbackAsh.cs", None,
     "using RimWorld; using Verse;\nnamespace RimMandrake.ExplosiveKnockback {\n  public static class RM_KnockbackAsh {\n"
     "    public static void Lay(IntVec3 c, Map map) { FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash); }\n  }\n}\n"),
]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="handoff-blind-spots-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("selftest_handoff_census_blind_spots: UNMEASURED (the census on the unplanted copy reads rc %d)" % rc)
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, rel, old, new) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            f = mods / rel
            if old is None:
                if f.exists():
                    print("selftest_handoff_census_blind_spots: UNMEASURED (%s: %s already exists)" % (pid, rel))
                    return 2
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(new, encoding="utf-8")
            else:
                text = f.read_text(encoding="utf-8")
                if text.count(old) != 1:
                    print("selftest_handoff_census_blind_spots: UNMEASURED (%s: the planted text is in %s %d times)"
                          % (pid, rel, text.count(old)))
                    return 2
                f.write_text(text.replace(old, new), encoding="utf-8")
            rc, out = run_census(mods)
            seen = [ln for ln in out.splitlines()
                    if ln.startswith(("DOUBLED", "MISSING")) and (" %s:" % effect) in ln]
            caught = rc == 1 and bool(seen)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            print("%s  %s (%s): %s" % ("ok  " if caught else "FAIL", pid, effect, seen[0] if seen else last))
            if not caught:
                fails.append(pid)
        print("selftest_handoff_census_blind_spots: %s (%d of %d planted faults caught)"
              % ("PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
