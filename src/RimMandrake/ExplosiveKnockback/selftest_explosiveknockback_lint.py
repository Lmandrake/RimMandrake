#!/usr/bin/env python3
"""Planted-defect selftest for lint_explosiveknockback_defs.py: clean on the real mod, then one planted defect at a time is caught.

    python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_lint.py
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modpack_lint_harness as H  # noqa: E402

P = "Patches/RM_Knockback_DamageDefs.xml"
F = "Defs/ThingDefs/RM_PawnFlyer_Knockback.xml"
M = "Source/RM_KnockbackMod.cs"
PLANTS = [
    ("extension field typo", P, "<force>1.0</force>", "<forse>1.0</forse>", "ek-ext"),
    ("negative force", P, "<force>1.0</force>", "<force>-1</force>", "ek-ext"),
    ("force far too large", P, "<force>1.0</force>", "<force>50</force>", "ek-ext"),
    ("patch targets a damage def nobody defines", P, 'DamageDef[defName="Smoke"]', 'DamageDef[defName="Smok"]', "ek-ext"),
    # bar every_harmful_blast_throws: bombs throw at full strength, and another mod's damaging explosion throws by default
    # (the first <force>1.0</force> in the patch is Bomb's)
    ("Bomb force below full strength", P, "<force>1.0</force>", "<force>0.5</force>", "ek-pins: DamageDef Bomb"),
    ("Flame force above half strength", P, "<force>0.5</force>", "<force>1.0</force>", "ek-pins: DamageDef Flame"),
    ("duplicate Bomb extension in one operation", P,
     '<li Class="RimMandrake.ExplosiveKnockback.RM_KnockbackExtension"><force>1.0</force></li>',
     '<li Class="RimMandrake.ExplosiveKnockback.RM_KnockbackExtension"><force>1.0</force></li>\n'
     '      <li Class="RimMandrake.ExplosiveKnockback.RM_KnockbackExtension"><force>0.5</force></li>',
     "ek-pins: DamageDef Bomb has 2"),
    # the pin reads the declaration; settings-scribed and ek-reset hold the Scribe default and Reset() to it, so a default
    # moved in all three places is caught here too
    ("other mods' explosions default below 100 percent", M, "public static float unpatchedHarmfulPercent = 100f;",
     "public static float unpatchedHarmfulPercent = 0f;", "ek-pins: unpatchedHarmfulPercent"),
    ("flyer thingClass changed", F, "<thingClass>PawnFlyer</thingClass>", "<thingClass>RimWorld.PawnFlyerX</thingClass>", "ek-flyer"),
    ("flyer parent changed", F, 'ParentName="PawnFlyerBase"', 'ParentName="PawnFlyerBasX"', "ek-flyer"),
    ("flyer speed zero", F, "<flightSpeed>12</flightSpeed>", "<flightSpeed>0</flightSpeed>", "ek-flyer"),
    ("flyer curve falls", F, "<li>(0.1, 0.2)</li>", "<li>(0.1, 1.5)</li>", "ek-flyer"),
    ("flyer stun inverted", F, "<stunDurationTicksRange>60~120</stunDurationTicksRange>", "<stunDurationTicksRange>120~60</stunDurationTicksRange>", "ek-flyer"),
    ("reset writes another default", M, "RimMandrakeExplosiveKnockbackSettings.strength = 1f;\n            RimMandrakeExplosiveKnockbackSettings.maxThrowCells = 6;", "RimMandrakeExplosiveKnockbackSettings.strength = 2f;\n            RimMandrakeExplosiveKnockbackSettings.maxThrowCells = 6;", "ek-reset"),
    # the last line of ResetToDefaults (the blast show's 0.2.0 settings now end it)
    ("reset forgets a setting", M, "            RimMandrakeExplosiveKnockbackSettings.whooshKnockdownTicks = 90;\n        }\n    }", "        }\n    }", "ek-reset"),
    ("slider excludes the default", M, "creatureMassLimit = Mathf.Round(list.Slider(creatureMassLimit, 20f, 500f))", "creatureMassLimit = Mathf.Round(list.Slider(creatureMassLimit, 200f, 500f))", "ek-reset"),
    ("kernel imports Verse", "Source/RM_KnockbackMath.cs", "using System;", "using System;\nusing Verse;", "ek-kernel"),
    ("harmony id differs", M, 'new Harmony("mandrake.rm.explosiveknockback")', 'new Harmony("mandrake.rm.explosiveknockbac")', "ek-kernel"),
    ("settings key differs", M, 'Scribe_Values.Look(ref strength, "strength", 1f)', 'Scribe_Values.Look(ref strength, "power", 1f)', "settings-scribed"),
    ("settings default differs", M, 'Scribe_Values.Look(ref maxThrowCells, "maxThrowCells", 6)', 'Scribe_Values.Look(ref maxThrowCells, "maxThrowCells", 7)', "settings-scribed"),
    ("source file missing from the csproj", "Source/RimMandrake_ExplosiveKnockback.csproj", '<Compile Include="RM_KnockbackCompat.cs" />', "", "compile-listed"),
]

if __name__ == "__main__":
    sys.exit(H.run("ExplosiveKnockback", "lint_explosiveknockback_defs.py", PLANTS, keep=("About",)))
