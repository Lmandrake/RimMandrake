#!/usr/bin/env python3
"""T_HANDOFF_CENSUS_OFFLINE (Ignition 0.2.0, bar each_effect_once): each shared effect has one producer, Ignition.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

The census reads the shipped source and defs (no game). For each effect of design/specs/2026-12-05-ignition-handoffs/
doubled_effects.md (and the two removals of the 0.2.0 scope) it checks:
  - Ignition's producer is there (its marker is in the named Ignition file);
  - no second producer is left: the other mod's marker is in NONE of that mod's files (a producer that moved to another
    file of the same mod still counts; a producer counts as gone only when its marker is absent from the whole mod);
  - no second producer under a new name: the tenant's code uses none of the effect's producer APIs (PRODUCER_APIS), and
    Ignition's own producer is made in one place (OWN_ONCE; selftest_handoff_census_any_name.py plants one of each);
    each effect is looked for in both tenants the bar names, Explosive Knockback and Pyrelands, and in the mod that held it
    before (selftest_handoff_census_blind_spots.py plants a second producer in each tenant and a doubled or missing column);
  - blast smoke and soot are looked for in Pyrelands too (where its code reads a blast), and in a DamageDef whose
    explosion fleck or mote is smoke, in either tenant; and Ignition's own smoke throws, paint calls and lung or
    pawn-overlay hediffs each sit in one named site (IGN_SITES, IGN_DEFS), so a second one under another call is doubled
    (selftest_handoff_census_self_and_patches.py plants these);
  - a producer counts by what it does, not only by its API: smoke drawn from code with a smoke texture, a thing tinted
    with SetColor, a hediff added on a lung or where code reads smoke gas, and a fire started by flame damage or
    TryAttachFire (selftest_handoff_census_drawn_tinted_lung_flame.py plants these);
  - a producer behind a C# alias or static import ('using static Verse.FleckMaker;' and a bare ThrowSmoke) counts as the
    same producer; Ignition's code asks nowhere whether a tenant is loaded (a stand-down leaves the player no effect), and
    its lung condition is given by its code, not only defined (selftest_handoff_census_stand_down_and_alias.py plants these);
  - Ignition's blast smoke, blast soot and column are each called from one site, whatever the call passes, and a tenant
    filth that wears an ash texture, or that code reading fires lays, is ash on burned ground whatever it is named
    (selftest_handoff_census_call_sites_and_ash_filth.py plants these);
  - smoke thrown through an EffecterDef of the tenant's own counts as smoke; a blast that lights what it hits
    (chanceToStartFire) and vanilla's Spark start a fire; and a tenant's code is what its Source/*.csproj compiles (a
    source linked from _Shared, a compiled file in a folder named Scenario) as well as its folder
    (selftest_handoff_census_effecter_spark_compile_set.py plants these);
  - a tenant that compiles against Ignition and calls Ignition's own producers (its column draw, its incoming fire or fire
    jobs, its blast show or soot coat, its lung condition) makes that effect a second time; a hediff given where a tenant
    reads Ignition's smoke is a lung condition; a floor charred where a blast is read is blast soot; vanilla smoke found by
    comparing defNames is smoke; and a reference to one member of a class reaches a producer only when that member makes it
    (selftest_handoff_census_tenant_calls_ignition.py plants these);
  - each tenant's declaration to Ignition is there (the contract a tenant declares against, CLAUDE.md "A need that crosses
    two mods has one contract and one home").
Every open row names the version that closes it (contracts.md, the 0.2.0 scope card): Explosive Knockback 0.3.0,
Pyrelands 0.3.0, or this Ignition version's own pass (Mandrake Patches "Set fire to", Environmental Hazards' column).

It read red until those versions landed (VERSION.json: the tenants build after part one has green offline tests; the bar
itself needs their removals); it reads green now. Exit: 0 every effect has one producer and every declaration is made; 1 an
effect is doubled, missing or undeclared; 2 could not look (a mod folder this census reads is missing).

    python3 src/RimMandrake/Ignition/selftest_handoff_census.py            # the census
    python3 src/RimMandrake/Ignition/selftest_handoff_census.py --selftest # the census's own cases on a fake tree
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODS = HERE.parent          # src/RimMandrake
SCAN_SUFFIXES = (".cs", ".xml")
SKIP_PARTS = ("SelfTest", "SelfTestShow", "Scenario", "obj", "bin", "Assemblies")

# (effect, Ignition's producer (file under Ignition, marker), other producers [(mod, marker, closes in)])
EFFECTS = [
    ("blast smoke",
     ("Source/Game/Blast.cs", "ShowBlastSmoke(n);"),
     [("ExplosiveKnockback", "RM_KnockbackBlastSmoke", "Explosive Knockback 0.3.0")]),
    ("blast soot on walls, doors, furniture and floors",
     ("Source/Game/Soot.cs", "b.ChangePaint(cd);"),
     [("ExplosiveKnockback", "RM_MapComponent_Soot", "Explosive Knockback 0.3.0")]),
    ("blast soot on pawns",
     ("Defs/HediffDefs/RM_Ignition_Soot.xml", "<defName>RM_IgnitionSoot</defName>"),
     [("ExplosiveKnockback", "<defName>RM_KnockbackSoot</defName>", "Explosive Knockback 0.3.0")]),
    ("ash on burned ground",
     ("Source/Game/HeatAshSky.cs", "ash.Step(ashDepth"),
     [("Pyrelands", "class PyrelandsAsh", "Pyrelands 0.3.0")]),
    ("lung condition from smoke",
     ("Defs/HediffDefs/RM_Ignition_Hediffs.xml", "<defName>RM_SmokeInhalation</defName>"),
     [("Pyrelands", "<defName>RM_FE_SmokeChoke</defName>", "Pyrelands 0.3.0")]),
    ("order to light a fire",
     ("Source/Game/FireOrders.cs", "class FloatMenuOptionProvider_RM_FireOrders"),
     [("MandrakePatches", "static class LightOrder", "Ignition 0.2.0 (this pass: Mandrake Patches removes \"Set fire to\")")]),
    ("smoke column over a large fire",
     ("Source/Game/FireWeather.cs", "RM_IgnitionDraw.Column("),
     [("EnvironmentalHazards", "class RM_MapComponent_ThresholdSmokeColumn",
       "Ignition 0.2.0 (this pass: Environmental Hazards removes its decorative smoke column)")]),
]

# A second producer under ANY name (judge look LOOK-Ignition-blind_round-1, sealed refusal each_effect_once on 37c47ab373:
# Explosive Knockback throwing vanilla smoke on every blast, a second Pyrelands smoke-lung hediff under a new defName and
# Ignition showing one blast's smoke twice all read PASS, because a producer was known only by its old identifier).
# Judge look LOOK-Ignition-blind_round-1-04c381 (sealed refusal each_effect_once on 196ae03b64): a Pyrelands hediff cutting
# Breathing named 'ash cough', an Explosive Knockback pawn-overlay hediff named 'grimy' and Explosive Knockback fetching the
# vanilla Smoke fleck by DefDatabase<FleckDef>.GetNamed("Smoke") still read PASS, because a lung condition and pawn soot
# were known only by words in their names. So a hediff now counts by what it does: one that lowers Breathing is a lung
# condition, one that draws on the pawn (renderNodeProperties) is pawn soot; and the vanilla smoke fleck counts however it
# is fetched. selftest_handoff_census_any_name.py plants all three.
# Judge look LOOK-Ignition-blind_round-1-e3d722 (sealed refusal each_effect_once on 40cb12e7c4): a Pyrelands light-fire order,
# a Pyrelands smoke column over fires, Explosive Knockback blast smoke made as vanilla smoke gas, an Explosive Knockback
# Breathing hediff with no smoke word, and Ignition drawing its column twice or never all read PASS, because each effect was
# looked for in one tenant only and Ignition's column was known by a field name. So every effect is now looked for in both
# tenants the bar names (Explosive Knockback and Pyrelands) beside the mod that held it before, smoke counts as fleck, mote
# or gas, and Ignition's column is its draw call, made once. selftest_handoff_census_blind_spots.py plants all of these.
# Judge look LOOK-Ignition-blind_round-1-dcb47f (sealed refusal each_effect_once on 6bfc6c2a96): Pyrelands piling ash into
# vanilla's sand grid (in code, or by a weather's sandRate), Pyrelands raising vanilla ToxGasExposure on colonists in its
# smoke from code, and Explosive Knockback laying a 'blast soot' filth all read PASS, because ash was known only as vanilla
# Filth_Ash, a lung condition only as a tenant HediffDef, and blast soot only as paint. So the sand grid is an ash store
# (written in code, by sandRate in a def or a patch, or by vanilla's AddFallenSandAt; clearing it to 0 is no ash), a tenant
# filth of its own named ash is ash, a vanilla lung hediff (ToxGasExposure, LungRotExposure, LungRot) or toxic gas given by
# a tenant in code or XML is a lung condition, and an Explosive Knockback filth named soot is blast soot (its crater and
# scorch scars stay its own: doubled_effects.md "the blast scars are unchanged"). selftest_handoff_census_second_stores.py
# plants all of these.
# Judge look LOOK-Ignition-blind_round-1-f48f47 (sealed refusal each_effect_once on eb405bb9b2): Pyrelands giving vanilla
# ToxGasExposure by HediffDef.Named, a Pyrelands smoke throw over cells read by ContainsStaticFire, a Pyrelands column and an
# Explosive Knockback blast haze drawn with a FleckDef of their own that wears the smoke texture, a Pyrelands order whose
# fire start lies in another file (its JobDef's driver), a Pyrelands Designator spawning ThingDefOf.Fire, and Pyrelands
# turning the ground under fires to its ash terrain all read PASS, because a producer was known only by a list of API
# spellings and an order only by its hook and fire start in one file. So a def fetched by Def.Named counts as by GetNamed;
# ContainsStaticFire, ThingRequestGroup.Fire and a value of type Fire read fires; spawning ThingDefOf.Fire starts a fire;
# a tenant's own FleckDef or ThingDef that wears a smoke texture (or is named smoke, or inherits from one that does) is
# smoke wherever its code uses it; an order hook reaches a fire start one step away (a class of the mod whose body starts a
# fire, or a JobDef whose driverClass is one), and a fire read reaches a smoke throw or ash terrain one class away; and a
# class that reads fires and sets ash terrain lays ash on burned ground (map generation reads no fire, so the ruin scorch
# stays its own). selftest_handoff_census_what_it_does.py plants all of
# these, and a gizmo that starts no fire and a generation step that lays ash terrain, which stay green.
# Judge look LOOK-Ignition-blind_round-1-604b83 (sealed refusal each_effect_once on d9cfa99f46): a Pyrelands class that burns
# the cells under fires with TerrainGrid.Notify_TerrainBurned, a Pyrelands patch that gives vanilla Soil the burnedDef
# RM_FE_Ash_Deep, and a new ground whose burnedDef is ash terrain all read PASS, because ash terrain under a fire was known
# only as SetTerrain. Vanilla's own route (Fire.TryBurnFloor and Notify_TerrainBurned swap a cell to its TerrainDef's
# burnedDef) now counts: a burnedDef that is ash terrain, in a def or a patch, and code that calls Notify_TerrainBurned in a
# mod that has one. Pyrelands keeps its deep ash ground (Pyrelands scope 0.3.0, inv_ash_field: "Stays: deep ash ground ...
# Changed: loose ash that blows and banks is Ignition's ash"; the hand-off table keeps "Deep ash terrain" in Pyrelands). So
# the burnedDef of its four scorchable grounds and the furnace-beast bed's burn of its own cell are that kept ground
# (KEPT_ASH_GROUND), named one by one: any other ground, patch or call that burns to ash terrain is a second ash.
# selftest_handoff_census_burned_ground.py plants these, and a ground that burns to gravel, which stays green.
# Judge look LOOK-Ignition-blind_round-1-cfc007 (sealed refusal each_effect_once on 1b2e6bc03b): a Pyrelands order running
# vanilla's Ignite job fetched by DefDatabase<JobDef>.GetNamed("Ignite"), an Explosive Knockback patch giving the vanilla
# high-explosive shell <postExplosionGasType>BlindSmoke, and a Pyrelands smoke throw over fires found by ThingDef.Named("Fire")
# all read PASS, because the Ignite job and the Fire def were known only by DefOf and blast smoke in XML only as an
# explosion fleck or mote. So the Fire def and the Ignite job count however they are fetched (FIRE_DEF, IGNITE_JOB), an
# order that runs a JobDef of the tenant whose driverClass is vanilla's JobDriver_Ignite starts a fire ("order_jobdef"), and
# smoke gas or a smoke thing that a blast leaves, set in a def or a patch, is blast smoke (EXPLOSION_SMOKE_XML).
# selftest_handoff_census_by_name_and_def.py plants these, and an order by name that starts no fire, a fire count by name
# with no smoke and a blast gas that is not smoke, which stay green.
# Judge look LOOK-Ignition-blind_round-1-04c1b6 (sealed refusal each_effect_once on 3d7db7154d42): a Pyrelands column drawn
# over fires by Graphics.DrawMesh with MaterialPool.MatFrom("Things/Mote/Smoke"), a Pyrelands 'Light pyre' gizmo that sets
# off a DamageDefOf.Flame blast, a Pyrelands 'soot cough' given on the lung part to colonists in smoke gas, and Explosive
# Knockback tinting blast-hit buildings dark with SetColor all read PASS, because smoke was known only as a vanilla fleck,
# mote, gas or smoke def, a fire start only by five calls, a lung condition only by its def, and soot paint only as
# ChangePaint. So a smoke texture named in code is smoke (SMOKE_TEX: a path that names smoke, or vanilla's gas cloud), flame
# damage and TryAttachFire start a fire (FLAME_START), a hediff added on a lung or added by code that reads smoke gas is a
# lung condition (LUNG_GIVEN), and SetColor or the DrawColor setter is paint (PAINT). Ignition's own smoke textures sit in
# named sites too (IGN_SITES). selftest_handoff_census_drawn_tinted_lung_flame.py plants these, and a Bomb gizmo, sparks
# over fires, a numbing hediff on a leg and a dye gizmo, which stay green.
# Judge look LOOK-Ignition-blind_round-1-2c08e1 (sealed refusal each_effect_once on 17799c4d0a): Explosive Knockback throwing
# smoke by a bare ThrowSmoke under 'using static Verse.FleckMaker;', Ignition's light order and lung condition turned off
# when Pyrelands is loaded, all read PASS, because a pattern read only the qualified spelling and Ignition's producer counted
# as there when its marker text was. So aliases and static imports are written as their types before any pattern reads
# (_unalias), Ignition asking whether a tenant is loaded is STANDS DOWN (_stand_downs), and the lung condition must be given
# by Ignition's code (IGN_GIVEN, NOT GIVEN). selftest_handoff_census_stand_down_and_alias.py plants these, and a using static
# of System.Math, a DLC check in Breathing.cs and a dust puff through a FleckMaker alias, which stay green.
# effect -> [(tenant mod, kind, pattern(s))]: the game APIs that make that effect, looked for in the tenant's code with the
# comments removed. kind "cs": a regex in a .cs file; "cs_all": every regex of the tuple in the same .cs file (a smoke throw
# that reads fires is a column over a fire, a smoke throw alone is not); "def": a regex in one <HediffDef>/<FleckDef>/
# <ThingDef> block of a .xml file; "xml": a regex anywhere in a .xml file (defs and patches alike); "class_all": every regex
# of the tuple in one class of a .cs file; "own_smoke": a .cs file that uses a smoke def of the mod's own (OWN_SMOKE_DEF)
# and holds every regex of the tuple; "reach": (hook, body regexes, follow JobDefs): code that holds the hook and names a
# class of the mod, in another file or another class, whose body holds every body regex (an order whose fire start is in
# its job driver or a helper, a fire read whose smoke throw or ash terrain is in a helper); "burned_ash": a burnedDef that is
# ash terrain, or a Notify_TerrainBurned call in a mod that has one, outside the kept ground (KEPT_ASH_GROUND).
# "order_jobdef": (hook, driver regex): code that holds the hook and names a JobDef of the mod whose driverClass matches.
# Smoke a player sees: the vanilla smoke fleck or mote, or vanilla smoke gas (GasUtility.AddGas with GasType.BlindSmoke).
SMOKE_API = (r"FleckMaker\.ThrowSmoke|FleckDefOf\.Smoke\b|FleckDefOf\.SmokeGlow\b|ThingDefOf\.Mote_Smoke\b"
             r"|GasType\.BlindSmoke\b|ThingDefOf\.Gas_Smoke\b")
# the same vanilla smoke fetched by its defName, or found by comparing defNames (judge look LOOK-Ignition-blind_round-1-96c5c9:
# Explosive Knockback throwing the fleck that 'AllDefsListForReading.Find(d => d.defName == "Smoke")' found read PASS): a
# defName compared with a vanilla smoke def's name, or searched for a part of one (a defName that merely holds the word, such
# as the hediff RM_SmokeInhalation, is not smoke)
SMOKE_NAMES = r"(?:Smoke|SmokeGlow|Mote_Smoke|Gas_Smoke)"
SMOKE_BY_NAME = (r"(?:DefDatabase\s*<\s*(?:FleckDef|ThingDef)\s*>\s*\.\s*GetNamed\w*|\b(?:FleckDef|ThingDef)\s*\.\s*Named\w*)"
                 r"\s*\(\s*\"" + SMOKE_NAMES + r"\""
                 r"|\bdefName\s*(?:==|\.\s*Equals\s*\()\s*\"" + SMOKE_NAMES + r"\""
                 r"|\"" + SMOKE_NAMES + r"\"\s*(?:==\s*[\w.?]*\bdefName\b|\.\s*Equals\s*\(\s*[\w.?]*\bdefName\b)"
                 r"|\bdefName\s*(?:\.\s*ToLower\w*\s*\(\s*\)\s*)?\.\s*(?:StartsWith|EndsWith|Contains|IndexOf)\s*\(\s*"
                 r"\"(?i:smoke|smokeglow|mote_smoke|gas_smoke|mote_|gas_)\"")
# smoke drawn from code (judge look LOOK-Ignition-blind_round-1-04c1b6): a string in code that names a smoke texture, a path
# with "smoke" in it or vanilla's gas cloud (Things/Gas/), however the code draws it (a mesh, a graphic, a const field)
SMOKE_TEX = r"\"[^\"\n]*/[^\"\n]*(?i:smoke)[^\"\n]*\"|\"Things/Gas/[^\"\n]*\""
# any smoke a player sees: a vanilla smoke API, vanilla smoke by name, or a smoke texture drawn from code
SMOKE_ANY = "|".join((SMOKE_API, SMOKE_BY_NAME, SMOKE_TEX))
# vanilla's Fire def, by DefOf or fetched by its defName (judge look LOOK-Ignition-blind_round-1-cfc007)
FIRE_DEF = (r"(?:ThingDefOf\.Fire\b|(?:DefDatabase\s*<\s*ThingDef\s*>\s*\.\s*GetNamed\w*|\bThingDef\s*\.\s*Named\w*)"
            r"\s*\(\s*\"Fire\"\s*[,)]|\bdefName\s*==\s*\"Fire\")")
# a smoke throw that reads fires is a column over a fire; a smoke throw alone is not
FIRE_READ = (FIRE_DEF + r"|\bfireWatcher\b|\bFireWatcher\b|typeof\(Fire\)|\bis Fire\b|<Fire>"
             r"|\bContainsStaticFire\b|ThingRequestGroup\.Fire\b|[(,]\s*Fire\s+\w+\s*(?:[,)=]|in\b)")
# a player's order: a float-menu option, a designator or a gizmo command, in the same file as a fire start
ORDER_HOOK = r"\bFloatMenuOptionProvider\b|\bFloatMenuOption\b|\bDesignator\b|\bCommand_\w+|\bGetGizmos\w*\b"
# vanilla's Ignite job, by DefOf or fetched by its defName
IGNITE_JOB = (r"JobDefOf\.Ignite\b"
              r"|(?:DefDatabase\s*<\s*JobDef\s*>\s*\.\s*GetNamed\w*|\bJobDef\s*\.\s*Named\w*)\s*\(\s*\"Ignite\"\s*[,)]")
# flame damage (vanilla's Flame DamageDef, by DefOf or by name: a flame blast or a DamageInfo sets cells and things alight)
# and attaching fire to a thing (judge look LOOK-Ignition-blind_round-1-04c1b6)
FLAME_START = (r"\bTryAttachFire\s*\(|\bDamageDefOf\s*\.\s*Flame\b"
               r"|(?:DefDatabase\s*<\s*DamageDef\s*>\s*\.\s*GetNamed\w*|\bDamageDef\s*\.\s*Named\w*)\s*\(\s*\"Flame\"\s*[,)]")
# a blast told to light what it hits (chanceToStartFire set to anything but 0) and vanilla's Spark (a projectile that
# starts a fire where it lands), however it is fetched (judge look LOOK-Ignition-blind_round-1-b1fce9: a 'Light pyre' gizmo
# setting off a Bomb with chanceToStartFire: 1f, and one launching ThingDefOf.Spark, read PASS). A Bomb blast with no
# chanceToStartFire, or with 0, lights nothing and stays no fire start. (The positional form, the 20th argument of
# GenExplosion.DoExplosion, is not read.)
CHANCE_FIRE = r"\bchanceToStartFire\s*[:=](?!=)(?!\s*0*(?:\.0*)?[fFdDmM]?\s*[,)};\n])\s*[^,)};\s][^,)};\n]*"
SPARK = (r"\bThingDefOf\s*\.\s*Spark\b|\btypeof\s*\(\s*Spark\s*\)|\bnew\s+Spark\b"
         r"|(?:DefDatabase\s*<\s*ThingDef\s*>\s*\.\s*GetNamed\w*|\bThingDef\s*\.\s*Named\w*)\s*\(\s*\"Spark\"\s*[,)]")
# Ignition's own fire starts, called from a tenant (judge look LOOK-Ignition-blind_round-1-96c5c9: a Pyrelands 'Light pyre'
# gizmo calling RM_IgnitionIncomingFire.TryStart read PASS): its incoming-fire contract, and its light-fire and burning-rag
# jobs, by name or by RM_FireOrders
IGN_FIRE_START = (r"\bRM_IgnitionIncomingFire\s*\.\s*TryStart\b|\"(?:RM_IgnitionLightFire|RM_ThrowBurningRag)\""
                  r"|\bRM_FireOrders\s*\.\s*(?:LightFire|ThrowRag)\b")
FIRE_START = (r"\bTryStartFireIn\(|" + IGNITE_JOB + r"|\bTryIgnite\(|\bSubmitFireAttempt\(|" + FLAME_START +
              "|" + CHANCE_FIRE + "|" + SPARK + "|" + IGN_FIRE_START +
              r"|\b(?:GenSpawn\.Spawn|ThingMaker\.MakeThing)\s*\(\s*(?:ThingMaker\.MakeThing\s*\(\s*)?(?:" + FIRE_DEF + ")")
# a job of the tenant's own that vanilla's Ignite driver runs starts a fire (JobDef driverClass)
IGNITE_DRIVER = r"^(?:RimWorld\.)?JobDriver_Ignite$"
LUNG_DEFS = [
    ("def", r"(?i)<HediffDef\b[\s\S]*<(defName|label)>[^<]*(smoke|lung|inhal|chok|breath)"),
    # whatever its name: a hediff that lowers Breathing is a lung condition
    ("def", r"<HediffDef\b[\s\S]*<capacity>\s*Breathing\s*</capacity>"),
]
TENANTS = ("ExplosiveKnockback", "Pyrelands")
# Ash: vanilla ash filth, or vanilla's sand grid (the store Pyrelands laid its ash in before 0.3.0; Smoke.xml: "a second
# ash store beside Ignition's one ash"). A write of 0 clears the grid and lays nothing.
VANILLA_ASH = r"ThingDefOf\.Filth_Ash\b|\"Filth_Ash\""
SAND_WRITE = (r"\bsandGrid\s*\??\.\s*(?:AddDepth\s*\(|SetDepth\s*\(\s*[^,()]+,(?!\s*0(?:\.0*)?[fFdD]?\s*\)))"
              r"|\bAddFallenSandAt\s*\(")
SAND_RATE = r"<sandRate>\s*(?!0*(?:\.0*)?\s*<)[0-9.]+\s*</sandRate>"
# a filth of the tenant's own whose name or texture reads ash (judge look LOOK-Ignition-blind_round-1-55c785: a filth named
# 'cinders' that wears Pyrelands' own ash texture is ash; 'Splash' is no ash)
ASH_FILTH = r"(?is)^(?=.*(?:<filth>|\"BaseFilth\"))(?=.*<(?:defName|label|texPath)>[^<]*(?<![a-z])ash)"
# Filth that fires leave is ash on burned ground whatever it is named or wears (judge look LOOK-Ignition-blind_round-1-55c785):
# a filth def of the tenant's own (FILTH_DEF, or a def that inherits from one) that code reading fires lays, in the same
# file or one class away ("fire_filth"). A filth laid by code that reads no fire (tar, mud) stays its own.
FILTH_DEF = r"<filth>|\"BaseFilth\""
FILTH_MAKE = r"\bFilthMaker\s*\.\s*TryMakeFilth\w*\s*\(|\bGenSpawn\s*\.\s*Spawn\w*\s*\(|\bThingMaker\s*\.\s*MakeThing\s*\("
# Lung: a vanilla lung hediff, or toxic gas, given in code (by DefOf or by name) or in XML (a hediffGiver, a patch)
VANILLA_LUNG = r"ToxGasExposure|LungRotExposure|LungRot"
LUNG_CODE = (r"\bHediffDefOf\s*\.\s*(?:%s)\b|\b(?:GetNamed|Named)\w*\s*\(\s*\"(?:%s)\"|\bGasType\s*\.\s*ToxGas\b"
             % (VANILLA_LUNG, VANILLA_LUNG))
LUNG_XML = r">\s*(?:%s)\s*</" % VANILLA_LUNG
# Lung by what is given (judge look LOOK-Ignition-blind_round-1-04c1b6): code that adds a hediff on a lung, or adds a hediff
# where it reads smoke gas, gives a lung condition whatever the hediff's def says; so does a hediff giver aimed at a lung
HEDIFF_GIVE = r"\.AddHediff\s*\(|\bHediffMaker\s*\.\s*MakeHediff\s*\(|\bHealthUtility\s*\.\s*AdjustSeverity\s*\("
LUNG_PART = r"\bBodyPartDefOf\s*\.\s*Lung\b|\b(?:GetNamed|Named)\w*\s*\(\s*\"Lung\"|\bBodyPartTagDefOf\s*\.\s*BreathingSource\b"
# smoke read where a hediff is given: vanilla smoke gas, or Ignition's own smoke field read by a tenant that compiles
# against Ignition (judge look LOOK-Ignition-blind_round-1-96c5c9: a Pyrelands 'ash cough' given where SmokeHeadAt is high
# read PASS)
IGN_SMOKE_READ = (r"\bSmokeHeadAt\s*\(|\bSmokeWordAt\s*\("
                  r"|\bsmoke(?:Head|Overhead|UnderDeck|RoofLayer|Material)\b")
SMOKE_GAS_READ = r"\bGasType\s*\.\s*BlindSmoke\b|\bThingDefOf\s*\.\s*Gas_Smoke\b|" + IGN_SMOKE_READ
LUNG_PART_XML = r"<partsToAffect>(?:(?!</partsToAffect>)[\s\S])*<li>\s*Lung\s*</li>"
# Ignition's own lung condition given by a tenant's code is a second producer of it
IGN_LUNG_NAME = r"\"RM_SmokeInhalation\""
LUNG_GIVEN = [("cs_all", (HEDIFF_GIVE, LUNG_PART)), ("cs_all", (HEDIFF_GIVE, SMOKE_GAS_READ)), ("xml", LUNG_PART_XML),
              ("reach", (SMOKE_GAS_READ, (HEDIFF_GIVE,), False)), ("cs_all", (HEDIFF_GIVE, IGN_LUNG_NAME))]
# Blast soot laid as filth: a filth whose name reads soot (the crater and scorch scars do not)
SOOT_FILTH = r"(?is)^(?=.*(?:<filth>|\"BaseFilth\"))(?=.*<(?:defName|label)>[^<]*(?:soot|grime|grimy|blacken|smudge|charr))"
# A smoke def of the tenant's own: a FleckDef or ThingDef that wears a smoke texture or is named smoke (or inherits from one)
OWN_SMOKE_DEF = r"(?i)<texPath>[^<]*smoke[^<]*</texPath>|<(?:defName|label)>[^<]*smoke[^<]*</(?:defName|label)>"
# Ash laid on burned ground as terrain: a class that reads fires, sets terrain and names ash
SET_TERRAIN = r"\bSetTerrain\s*\("
ASH_WORD = r"\bash|Ash"
# Ash laid on burned ground by vanilla's own route: Fire.TryBurnFloor and TerrainGrid.Notify_TerrainBurned swap a cell to
# its TerrainDef's burnedDef. A burnedDef counts when it is ash terrain: its name reads ash, or the mod's TerrainDef of that
# name has a label or texture that reads ash. A call of Notify_TerrainBurned counts in a mod that has such a burnedDef.
BURNED_DEF = re.compile(r"<burnedDef>\s*([^<\s]+)\s*</burnedDef>")
TERRAIN_DEF_BLOCK = re.compile(r"<TerrainDef\b[^>]*>[\s\S]*?</TerrainDef>")
ASH_NAME = r"(?i)(?<![a-z])ash"
NOTIFY_BURNED = r"\bNotify_TerrainBurned\s*\("
# (tenant mod, file under that mod) -> the TerrainDefs of that file whose burnedDef to ash terrain is the deep ash ground the
# tenant keeps, or None for a file whose Notify_TerrainBurned calls burn into that kept ground. Why: Pyrelands scope 0.3.0
# (design/concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md, inv_ash_field and the hand-off table) keeps
# deep ash terrain and its watered fertility in Pyrelands and moves only loose ash to Ignition. A ground the scope does not
# name (another def, a patch on another mod's terrain, a new call) is not kept.
KEPT_ASH_GROUND = {
    ("Pyrelands", "Defs/TerrainDefs/ScorchableGround.xml"):
        {"RM_FE_Ground_Sand", "RM_FE_Ground_Gravel", "RM_FE_Ground_Soil", "RM_FE_Ground_SoilRich"},
    ("Pyrelands", "Source/CompFurnaceBedIgnition.cs"): None,
}

# Blast effects in both tenants (judge look LOOK-Ignition-blind_round-1-e126a4, sealed refusal each_effect_once on
# 700844a756): an Explosive Knockback patch giving vanilla Bomb a smoke explosionInteriorFleck, a Pyrelands Harmony postfix
# throwing smoke at ExplosionStart and a Pyrelands overlay hediff given at ExplosionAffectCell all read PASS, because blast
# smoke was looked for only in Explosive Knockback's code and defs, and blast soot only in Explosive Knockback.
# Explosive Knockback is a blast mod: any smoke, paint or pawn overlay it makes is a blast's. Pyrelands is a fire biome:
# its smoke, paint and overlays count for a blast when the same code reads a blast (EXPLOSION_READ), one class away
# ("reach"), or (a def) when code that reads a blast gives it ("def_used_with"). In both tenants, a DamageDef (in a def or
# a patch) whose explosion cell, interior or centre fleck or mote is smoke throws smoke on every blast of that damage
# ("explosion_smoke_xml"; vanilla Smoke/SmokeGlow/Mote_Smoke/Gas_Smoke, or a smoke def of the mod's own).
EXPLOSION_READ = (r"\bExplosion\b|\bGenExplosion\b|\bExplosion(?:Start|AffectCell|CellsToHit|DamageThing|DamageTerrain)\b"
                  r"|\bDoExplosion\b|\bCompExplosive\b|\bCompProperties_Explosive\b|\bDamageDefOf\s*\.\s*Bomb\b"
                  r"|\bexplosion(?:Cell|Interior|Center)(?:Fleck|Mote)\b")
# paint: a thing's paint or colour, or a terrain colour (SetColor and the DrawColor setter: judge look
# LOOK-Ignition-blind_round-1-04c1b6)
PAINT = r"\.ChangePaint\(|\bSetTerrainColor\(|\.SetColor\s*\(|\.DrawColor\s*=(?![=>])"
# a floor charred (judge look LOOK-Ignition-blind_round-1-96c5c9: an Explosive Knockback ExplosionAffectCell postfix calling
# terrainGrid.Notify_TerrainBurned read PASS; scenes.json sc_each_effect_once: "the pad wears Ignition's soot and no other
# charring"): vanilla's burn of a cell to its burnedDef, a terrain set to a burnedDef, or a burned TerrainDef fetched. A
# terrain set to anything else (staging Soil in a proof) is no charring.
FLOOR_BURN = (r"\bNotify_TerrainBurned\s*\(|\.\s*burnedDef\b|\bTerrainDefOf\s*\.\s*Burned\w*"
              r"|\b(?:GetNamed\w*|Named\w*)\s*\(\s*\"Burned\w*\"")
# Ignition's own producers, called from a tenant that compiles against Ignition (judge look LOOK-Ignition-blind_round-1-96c5c9:
# a Pyrelands map component calling RM_IgnitionDraw.Column over every fire read PASS): each draws or lays the effect again
IGN_BLAST_SHOW = r"\b(?:SubmitBlast|ReplayLastHotBlast|ShowBlastSmoke)\s*\("
IGN_SOOT_LAY = r"\bLaySoot\s*\("
IGN_COLUMN_DRAW = r"\bRM_IgnitionDraw\s*\.\s*Column\b"
EXPLOSION_SMOKE_XML = (r"<explosion(?:Cell|Interior|Center)(?:Fleck|Mote)>\s*(?:Smoke|SmokeGlow|Mote_Smoke|Gas_Smoke%s)\s*</"
                       # the smoke a blast leaves (judge look LOOK-Ignition-blind_round-1-cfc007): smoke gas, or a smoke
                       # thing spawned before or after it, set in a projectile, an explosive comp, a DamageDef or a patch
                       r"|<(?:post|pre)ExplosionGasType>\s*BlindSmoke\s*</"
                       r"|<(?:post|pre)ExplosionSpawnThingDef>\s*(?:Smoke|SmokeGlow|Mote_Smoke|Gas_Smoke%s)\s*</"
                       # an effecter of the mod's own that throws smoke, set on a blast (judge look
                       # LOOK-Ignition-blind_round-1-b1fce9); (?!) matches nothing when the mod has none
                       r"|<explosion(?:Cell|Interior|Center)Effecter>\s*(?:(?!)%s)\s*</")
OVERLAY_HEDIFF = r"<HediffDef\b[\s\S]*<renderNodeProperties>"
SOOT_HEDIFF = r"(?i)<HediffDef\b[\s\S]*<(defName|label)>[^<]*(soot|blacken|smudge|charred)"

PRODUCER_APIS = {
    "blast smoke": [
        ("ExplosiveKnockback", "cs", SMOKE_API),
        ("ExplosiveKnockback", "cs", SMOKE_BY_NAME),
        ("ExplosiveKnockback", "cs", SMOKE_TEX),
        ("ExplosiveKnockback", "def", r"(?i)<defName>[^<]*smoke[^<]*</defName>"),
        ("ExplosiveKnockback", "own_smoke", ()),
        ("Pyrelands", "cs_all", (SMOKE_ANY, EXPLOSION_READ)),
        ("Pyrelands", "own_smoke", (EXPLOSION_READ,)),
        ("Pyrelands", "reach", (EXPLOSION_READ, (SMOKE_ANY,), False)),
        ("Pyrelands", "reach", (EXPLOSION_READ, ("OWN_SMOKE",), False)),
    ] + [(m, "explosion_smoke_xml", ()) for m in TENANTS] + [(m, "cs", IGN_BLAST_SHOW) for m in TENANTS],
    "blast soot on walls, doors, furniture and floors": [
        ("ExplosiveKnockback", "cs", PAINT),
        ("ExplosiveKnockback", "cs", FLOOR_BURN),
        ("ExplosiveKnockback", "def", SOOT_FILTH),
        ("Pyrelands", "cs_all", (PAINT, EXPLOSION_READ)),
        ("Pyrelands", "cs_all", (FLOOR_BURN, EXPLOSION_READ)),
        ("Pyrelands", "reach", (EXPLOSION_READ, (PAINT,), False)),
        ("Pyrelands", "reach", (EXPLOSION_READ, (FLOOR_BURN,), False)),
        ("Pyrelands", "def_used_with", (SOOT_FILTH, (EXPLOSION_READ,))),
    ] + [(m, "cs", IGN_SOOT_LAY) for m in TENANTS],
    "blast soot on pawns": [
        ("ExplosiveKnockback", "def", SOOT_HEDIFF),
        # whatever its name: a hediff that draws on the pawn's body is a visible blackening
        ("ExplosiveKnockback", "def", OVERLAY_HEDIFF),
        ("Pyrelands", "def_used_with", (SOOT_HEDIFF, (EXPLOSION_READ,))),
        ("Pyrelands", "def_used_with", (OVERLAY_HEDIFF, (EXPLOSION_READ,))),
    ],
    "ash on burned ground": [
        (m, kind, pattern) for m in TENANTS
        for kind, pattern in (("cs", VANILLA_ASH), ("cs", SAND_WRITE), ("xml", SAND_RATE), ("def", ASH_FILTH),
                              ("class_all", (SET_TERRAIN, FIRE_READ, ASH_WORD)),
                              ("reach", (FIRE_READ, (SET_TERRAIN, ASH_WORD), False)),
                              ("burned_ash", ()), ("fire_filth", ()))
    ],
    "lung condition from smoke": [
        (m, kind, pattern) for m in TENANTS
        for kind, pattern in LUNG_DEFS + [("cs", LUNG_CODE), ("xml", LUNG_XML)] + LUNG_GIVEN
    ],
    "order to light a fire": [
        ("MandrakePatches", "cs", r"\bFloatMenuOptionProvider\b|\bTryStartFireIn\(|JobDefOf\.Ignite\b|\bTryIgnite\("),
    ] + [(m, "cs_all", (ORDER_HOOK, FIRE_START)) for m in TENANTS]
      + [(m, "cs", IGNITE_JOB + r"|\bTryIgnite\(") for m in TENANTS]
      + [(m, "reach", (ORDER_HOOK, (FIRE_START,), True)) for m in TENANTS]
      + [(m, "order_jobdef", (ORDER_HOOK, IGNITE_DRIVER)) for m in TENANTS],
    "smoke column over a large fire": [
        (m, kind, pattern) for m in ("EnvironmentalHazards",) + TENANTS
        for kind, pattern in (("cs_all", (SMOKE_ANY, FIRE_READ)), ("own_smoke", (FIRE_READ,)),
                              ("reach", (FIRE_READ, (SMOKE_ANY,), False)),
                              ("reach", (FIRE_READ, ("OWN_SMOKE",), False)), ("cs", IGN_COLUMN_DRAW))
    ],
}

# (tenant mod, file under that mod, effect) -> (why its use of that effect's producer API is not a second producer, the one
# pattern it is let off). The leave is for that one effect and that one API: the same file making any other effect, or this
# effect by any other API (a sand-grid write in the bridge), still counts.
PRODUCER_API_ALLOWED = {
    ("Pyrelands", "Source/PyrelandsIgnitionBridge.cs", "ash on burned ground"):
        ("DepositAsh writes into Ignition's one ash store and adds vanilla ash only where the cell has none", VANILLA_ASH),
}

# Ignition's own producer is made in one place: its marker appears exactly once in Ignition's code (one blast's smoke shown
# twice, or one fire's column drawn twice, is a doubled effect too).
OWN_ONCE = {"blast smoke", "blast soot on walls, doors, furniture and floors", "blast soot on pawns", "ash on burned ground",
            "lung condition from smoke", "order to light a fire", "smoke column over a large fire"}

DEF_BLOCK = re.compile(r"<(HediffDef|FleckDef|ThingDef)\b[\s\S]*?</\1>")

# Ignition's own second producer under another call (judge look LOOK-Ignition-blind_round-1-e126a4): a FleckMaker.ThrowSmoke
# after ShowBlastSmoke(n), a second hediff that lowers Breathing set beside RM_SmokeInhalation, and a ThrowSmoke beside
# RM_IgnitionDraw.Column all read PASS, because Ignition was counted only by its marker (OWN_ONCE). So every vanilla smoke
# throw and every paint call in Ignition's code sits in a named site (file, class, method) below; a call anywhere else is a
# second producer: of blast smoke when its method or file reads a blast, of the column when it reads fires, else a smoke
# at an unnamed site (named here, it is one producer or it is not). And each Ignition HediffDef that is a lung condition or
# draws on the pawn is the one named one.
IGN_SMOKE_API = (r"FleckMaker\.ThrowSmoke|FleckDefOf\.Smoke\b|FleckDefOf\.SmokeGlow\b|ThingDefOf\.Mote_Smoke\b"
                 r"|ThingDefOf\.Gas_Smoke\b|\bAddGas\s*\([^;]*GasType\.BlindSmoke\b|" + SMOKE_BY_NAME + "|" + SMOKE_TEX)
IGN_SITES = {
    # (API, file under Ignition, class, method) -> the effect it makes (None: none of the bar's effects), why
    ("smoke", "Source/Game/Blast.cs", "RM_IgnitionMapComponent", "ShowBlastSmoke"):
        ("blast smoke", "the blast smoke's one look (RM_BlastSmokeShow.Plan's puffs)"),
    ("smoke", "Source/Game/Comps.cs", "RM_IgnitionDraw", "Column"):
        ("smoke column over a large fire", "the fire-weather column's one look"),
    ("smoke", "Source/Game/Jobs.cs", "RM_Projectile_BurningRag", "Tick"):
        (None, "the trail of a thrown burning rag in flight (an order's fire start, not a blast and not a column)"),
    ("smoke", "Source/Game/SmokePaint.cs", "SectionLayer_RMSmoke", ""):
        (None, "the cloud texture of the air's one smoke field, painted where the smoke is (all smoke alike, no second "
               "smoke of its own)"),
    ("paint", "Source/Game/Soot.cs", "RM_IgnitionMapComponent", "LaySoot"):
        ("blast soot on walls, doors, furniture and floors", "the blast soot's one coat"),
    ("paint", "Source/Game/Soot.cs", "RM_IgnitionMapComponent", "TickSoot"):
        (None, "weathered soot gives the original paint back (RM_SootBook restore), no second coat"),
    ("paint", "Source/Game/FireKindDraw.cs", "RM_FireKindDraw", "Flame"):
        (None, "fades one flame frame into the next (a MaterialPropertyBlock on the flame's own mesh), no soot"),
    ("smoke", "Source/Game/FireKindDraw.cs", "RM_FireKindDraw", "Throw"):
        (None, "a flame's own puff in place of RimWorld's Fire.SpawnSmokeParticles, which its prefix suppresses"),
    ("smoke", "Source/Game/ViolentFire.cs", "RM_IgnitionMapComponent", "TickViolentLook"):
        (None, "the dark flecks rolling in a violent liquid flame's tongues, part of that flame's own smoke"),
}
# The 0.2.0 flame sites are let off only for the calls they had when they were named, and only while the code that makes
# them no second producer is in the file: site -> (most calls, text the file must hold)
IGN_SITE_LIMITS = {
    ("paint", "Source/Game/FireKindDraw.cs", "RM_FireKindDraw", "Flame"): (1, r"\bMaterialPropertyBlock\s+fade\b[\s\S]*\bfade\.SetColor\("),
    ("smoke", "Source/Game/FireKindDraw.cs", "RM_FireKindDraw", "Throw"):
        (1, r"typeof\(Fire\), \"SpawnSmokeParticles\"\)[\s\S]*=\s*RM_FireKindDraw\.Throw\([^;]*;\s*return false;"),
    # the null check and the throw
    ("smoke", "Source/Game/ViolentFire.cs", "RM_IgnitionMapComponent", "TickViolentLook"): (2, r"\bviolentCells\b"),
}
IGN_APIS = {"smoke": IGN_SMOKE_API, "paint": PAINT}
IGN_BLAST_READ = r"\bBlastNotice\b|\bSubmitBlast\b|\bBlastCell\b|" + EXPLOSION_READ
IGN_FIRE_READ = FIRE_READ + r"|\bfireEdge\b|\bFireWeather\w*|\bBurnRecord\b"
# (effect, def pattern, the one Ignition def allowed)
IGN_DEFS = [("lung condition from smoke", p, "RM_SmokeInhalation") for _, p in LUNG_DEFS] + [
    ("blast soot on pawns", SOOT_HEDIFF, "RM_IgnitionSoot"),
    ("blast soot on pawns", OVERLAY_HEDIFF, "RM_IgnitionSoot"),
]
IGN_LUNG_GIVEN = r"\bHediffDefOf\s*\.\s*(?:%s)\b|\b(?:GetNamed|Named)\w*\s*\(\s*\"(?:%s)\"" % (VANILLA_LUNG, VANILLA_LUNG)
CS_STRING = re.compile(r'''@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*\'''')
NOT_METHODS = {"if", "for", "foreach", "while", "switch", "using", "lock", "catch", "fixed", "return", "new", "when",
               "nameof", "typeof", "sizeof", "default", "checked", "unchecked", "delegate"}


def _blocks(code: str) -> list[tuple[int, int, str, str]]:
    """-> [(open, close, kind 'class' or 'method', name)] of the brace blocks of one .cs file's code (comments removed)
    that are a class body or a method body. A brace inside a string does not count."""
    blank = CS_STRING.sub(lambda m: '"' + " " * (len(m.group(0)) - 2) + '"', code)
    out, stack = [], []
    for i, ch in enumerate(blank):
        if ch == "{":
            stack.append(i)
        elif ch == "}" and stack:
            o = stack.pop()
            start = max(blank.rfind(";", 0, o), blank.rfind("{", 0, o), blank.rfind("}", 0, o)) + 1
            head = blank[start:o].strip()
            c = re.search(r"\b(?:class|struct|interface|record)\s+(\w+)", head)
            m = re.search(r"\b(\w+)\s*(?:<[^<>]*>)?\s*\((?:[^()]|\([^()]*\))*\)\s*(?:where\b[^{]*|:\s*(?:base|this)\b.*)?$",
                          head, re.S)
            if c:
                out.append((o, i, "class", c.group(1)))
            elif m and m.group(1) not in NOT_METHODS and not re.search(r"\bnew\s+[\w.]+(?:<[^<>]*>)?\s*\(", head):
                out.append((o, i, "method", m.group(1)))
    return out


def _site(blocks, pos: int) -> tuple[str, str, int, int]:
    """-> (class, method, method open, method close) of the innermost class and method around `pos` ('' when none)."""
    cls, meth, mo, mc = "", "", 0, 0
    for o, c, kind, name in blocks:
        if o < pos < c:
            if kind == "class" and (not cls or o > cls_o):
                cls, cls_o = name, o
            if kind == "method" and (not meth or o > mo):
                meth, mo, mc = name, o, c
    return cls, meth, mo, mc


def _ignition_extra(ign: Path) -> dict[str, list[str]]:
    """-> {effect: [what]} for Ignition's own second producers: a smoke throw or paint call outside IGN_SITES, a lung or
    pawn-overlay HediffDef other than the named one, and a vanilla lung hediff given in Ignition's code."""
    found: dict[str, list[str]] = {}
    for rel, code in sorted(_mod_code(ign, ".cs").items()):
        if re.search(IGN_LUNG_GIVEN, code):
            found.setdefault("lung condition from smoke", []).append(
                "%s gives %s" % (rel, re.search(IGN_LUNG_GIVEN, code).group(0)))
        blocks = None
        used: dict[tuple, int] = {}
        for api, pattern in IGN_APIS.items():
            for m in re.finditer(pattern, code):
                blocks = blocks if blocks is not None else _blocks(code)
                cls, meth, mo, mc = _site(blocks, m.start())
                site = (api, rel, cls, meth)
                used[site] = used.get(site, 0) + 1
                most, holds = IGN_SITE_LIMITS.get(site, (None, ""))
                if site in IGN_SITES and (most is None or used[site] <= most and re.search(holds, code)):
                    continue
                where = "%s %s.%s: %s" % (rel, cls or "?", meth or "?", m.group(0))
                if api == "paint":
                    effect = "blast soot on walls, doors, furniture and floors"
                else:
                    body = code[max(0, code.rfind("\n", 0, mo)):mc] if meth else code
                    effect = ("blast smoke" if re.search(IGN_BLAST_READ, body)
                              else "smoke column over a large fire" if re.search(IGN_FIRE_READ, body)
                              else "blast smoke" if re.search(IGN_BLAST_READ, code)
                              else "smoke column over a large fire" if re.search(IGN_FIRE_READ, code)
                              else "smoke at an unnamed site")
                found.setdefault(effect, []).append(where)
    for rel, code in sorted(_mod_code(ign, ".xml").items()):
        for block in DEF_BLOCK.finditer(code):
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", block.group(0))
            for effect, pattern, allowed in IGN_DEFS:
                if name and name.group(1) != allowed and re.search(pattern, block.group(0)):
                    what = "%s (%s)" % (rel, name.group(1))
                    if what not in found.get(effect, []):
                        found.setdefault(effect, []).append(what)
    return found

# (tenant mod, file under that mod, marker, what it declares, closes in)
DECLARATIONS = [
    ("Pyrelands", "Defs/WeatherDefs/AshFall.xml", "RimMandrake.Ignition.RM_IgnitionWeatherAsh",
     "its Ash fall weather declares its ash to Ignition (the ash storm's real source)", "Pyrelands 0.3.0"),
]


# What ships is what the mod's own project compiles (judge look LOOK-Ignition-blind_round-1-b1fce9, sealed refusal
# each_effect_once on dd5629f28e): an Explosive Knockback csproj line compiling '..\..\_Shared\BlastHaze\BlastHaze.cs', or
# 'Scenario\RM_KnockbackHaze.cs', threw smoke at every blast and read PASS, because the census read only the mod folder and
# skipped every folder named Scenario or SelfTest by its name. So each shipping project (a .csproj directly in the mod's
# Source/) adds its compile set: every <Compile Include> (wildcards expanded, a link outside the mod folder included), or,
# with default compile items on, every .cs under the project folder (less bin, obj and <Compile Remove>). A file in a
# skipped folder is read when a shipping project compiles it; a test project's own sources (another .csproj) stay unread.
COMPILE_ITEM = re.compile(r"<Compile\s+(Include|Remove)\s*=\s*\"([^\"]+)\"")


def _compiled(mod_dir: Path) -> list[Path]:
    """-> the .cs files that the mod's shipping projects (Source/*.csproj) compile, resolved."""
    out: list[Path] = []
    for proj in sorted((mod_dir / "Source").glob("*.csproj")):
        try:
            text = re.sub(r"<!--.*?-->", " ", proj.read_text(encoding="utf-8", errors="replace"), flags=re.DOTALL)
        except OSError:
            continue
        base = proj.parent
        items = [(kind, pat.replace("\\", "/")) for kind, pat in COMPILE_ITEM.findall(text)]
        files: list[Path] = []
        if not re.search(r"<EnableDefaultCompileItems>\s*false\s*</EnableDefaultCompileItems>", text, re.I):
            files += [f for f in base.rglob("*.cs") if not {"bin", "obj"} & set(f.relative_to(base).parts)]
        for kind, pat in items:
            if kind == "Include":
                files += [Path(g) for g in sorted(glob.glob(str(base / pat), recursive=True))]
        removed = set()
        for kind, pat in items:
            if kind == "Remove":
                removed |= {Path(g).resolve() for g in glob.glob(str(base / pat), recursive=True)}
        for f in files:
            r = Path(os.path.normpath(f))
            if r.suffix == ".cs" and r.is_file() and r.resolve() not in removed and r not in out:
                out.append(r)
    return out


def _rel(f: Path, mod_dir: Path) -> str:
    """The name of a scanned file under its mod folder ('../_Shared/...' for a source linked from outside it)."""
    return os.path.relpath(f, mod_dir).replace(os.sep, "/")


def _files(mod_dir: Path):
    seen = set()
    for root, dirs, files in os.walk(mod_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_PARTS]
        for f in files:
            if f.endswith(SCAN_SUFFIXES):
                p = Path(os.path.normpath(Path(root) / f))
                seen.add(p)
                yield p
    for p in _compiled(mod_dir):
        if p not in seen:
            seen.add(p)
            yield p


# Match quoted literals first so comment delimiters in C# strings are preserved.
CS_TOKEN = re.compile(
    r'''@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\r\n]*|/\*.*?\*/''',
    re.DOTALL,
)


# A producer behind a C# import (judge look LOOK-Ignition-blind_round-1-2c08e1): 'using static Verse.FleckMaker;' with a bare
# 'ThrowSmoke(...)', or 'using FM = Verse.FleckMaker;' with 'FM.ThrowSmoke(...)', is the same smoke throw. So before any
# pattern reads a .cs file, an alias is written as its type (namespaces dropped, 'Verse.DefDatabase<Verse.FleckDef>' reads
# 'DefDatabase<FleckDef>'), and a bare member of a statically imported type that a pattern of this census names is written
# with its type (STATIC_MEMBERS). Only the members named here are rewritten: a bare 'Max' under 'using static System.Math'
# stays as it is.
USING_ALIAS = re.compile(r"^[ \t]*using[ \t]+(\w+)\s*=\s*(?:global::)?([\w.]+(?:\s*<[^;]*>)?)\s*;", re.M)
USING_STATIC = re.compile(r"^[ \t]*using[ \t]+static[ \t]+(?:global::)?([\w.]+(?:\s*<[^;]*>)?)\s*;", re.M)
STATIC_MEMBERS = {
    "FleckMaker": ("ThrowSmoke",),
    "FleckDefOf": ("Smoke", "SmokeGlow"),
    "ThingDefOf": ("Mote_Smoke", "Gas_Smoke", "Fire", "Filth_Ash", "Spark"),
    "HediffDefOf": ("ToxGasExposure", "LungRotExposure", "LungRot"),
    "JobDefOf": ("Ignite",),
    "DamageDefOf": ("Flame", "Bomb"),
    "BodyPartDefOf": ("Lung",),
    "BodyPartTagDefOf": ("BreathingSource",),
    "GasType": ("BlindSmoke", "ToxGas"),
    "DefDatabase": ("GetNamed", "GetNamedSilentFail"),
    "ThingDef": ("Named",), "FleckDef": ("Named",), "HediffDef": ("Named",), "DamageDef": ("Named",), "JobDef": ("Named",),
    "GenSpawn": ("Spawn",), "ThingMaker": ("MakeThing",), "HediffMaker": ("MakeHediff",),
    "HealthUtility": ("AdjustSeverity",), "GenExplosion": ("DoExplosion",),
    # Ignition's own column draw (judge look LOOK-Ignition-blind_round-1-55c785: a bare Column(...) under
    # 'using static RimMandrake.Ignition.RM_IgnitionDraw;' drew one fire's column a second time)
    "RM_IgnitionDraw": ("Column",),
}


def _short_type(target: str) -> str:
    """'Verse.DefDatabase<Verse.FleckDef>' -> 'DefDatabase<FleckDef>'."""
    return re.sub(r"\s+", "", re.sub(r"\b(?:\w+\.)+(?=\w)", "", target))


def _unalias(code: str) -> str:
    """Write the aliases and static imports of one .cs file's code (comments removed) as the types they stand for. String
    literals are left as they are ('Named("Fire")' stays a fetch by name)."""
    subs = [(r"(?<![\w.])%s(?=\s*[.<])" % re.escape(alias), _short_type(target))
            for alias, target in USING_ALIAS.findall(code)]
    for target in USING_STATIC.findall(code):
        short = _short_type(target)
        subs += [(r"(?<![\w.])(%s)\b(?!\s*=[^=>])" % re.escape(member), short + r".\1")
                 for member in STATIC_MEMBERS.get(short.split("<")[0], ())]
    if not subs:
        return code
    out, last = [], 0
    for m in CS_STRING.finditer(code):
        seg = code[last:m.start()]
        for pat, rep in subs:
            seg = re.sub(pat, rep, seg)
        out += [seg, m.group(0)]
        last = m.end()
    seg = code[last:]
    for pat, rep in subs:
        seg = re.sub(pat, rep, seg)
    return "".join(out + [seg])


def _code(text: str, suffix: str) -> str:
    """Remove comments so that a commented producer does not count; write C# aliases and static imports as their types."""
    if suffix == ".cs":
        return _unalias(CS_TOKEN.sub(lambda match: " " if match[0].startswith("/") else match[0], text))
    return re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)


def _holders(mod_dir: Path, marker: str) -> list[str]:
    hits = []
    for f in _files(mod_dir):
        try:
            if marker in _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix):
                hits.append(_rel(f, mod_dir))
        except OSError:
            continue
    return hits


CLASS_DECL = re.compile(r"\b(?:class|struct)\s+(\w+)")
SMOKE_DEF_BLOCK = re.compile(r"<(FleckDef|ThingDef|EffecterDef)\b([^>]*)>([\s\S]*?)</\1>")
# An EffecterDef throws smoke when a sub-effecter of it throws a smoke fleck or mote, vanilla's or a smoke def of the mod's
# own (judge look LOOK-Ignition-blind_round-1-b1fce9: Explosive Knockback spawning its own RM_KnockbackBlastHaze, whose
# sub-effecter throws vanilla Smoke, at every blast, and a Pyrelands effecter throwing Smoke over every fire, read PASS,
# because smoke defs were read only in FleckDefs and ThingDefs). '%s' is the mod's own smoke FleckDefs and ThingDefs.
EFFECTER_SMOKE = r"<(?:fleckDef|moteDef)>\s*(?:Smoke|SmokeGlow|Mote_Smoke|Gas_Smoke%s)\s*</(?:fleckDef|moteDef)>"


def _class_slices(code: str) -> list[tuple[str, str]]:
    """-> [(class name, its text up to the next class declaration)] of one .cs file's code."""
    ms = list(CLASS_DECL.finditer(code))
    return [(m.group(1), code[m.start():ms[i + 1].start() if i + 1 < len(ms) else len(code)]) for i, m in enumerate(ms)]


def _mod_code(mod_dir: Path, suffix: str) -> dict[str, str]:
    out = {}
    for f in _files(mod_dir):
        if f.suffix != suffix:
            continue
        try:
            out[_rel(f, mod_dir)] = _code(f.read_text(encoding="utf-8", errors="replace"), suffix)
        except OSError:
            continue
    return out


def _own_smoke_defs(mod_dir: Path) -> set[str]:
    """The defNames of the mod's own FleckDefs, ThingDefs and EffecterDefs that wear a smoke texture or are named smoke,
    of its own EffecterDefs that throw a smoke fleck or mote (EFFECTER_SMOKE), and of the defs that inherit from one
    (ParentName)."""
    raw = []
    for code in _mod_code(mod_dir, ".xml").values():
        for b in SMOKE_DEF_BLOCK.finditer(code):
            kind, attrs, body = b.group(1), b.group(2), b.group(3)
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", body)
            abstract = re.search(r'\bName\s*=\s*"([^"]+)"', attrs)
            parent = re.search(r'\bParentName\s*=\s*"([^"]+)"', attrs)
            raw.append((kind, body, name.group(1) if name else None, abstract.group(1) if abstract else None,
                        parent.group(1) if parent else None))
    smoke_things = {n for kind, body, n, _, _ in raw if n and kind != "EffecterDef" and re.search(OWN_SMOKE_DEF, body)}
    effecter = EFFECTER_SMOKE % "".join("|" + re.escape(n) for n in sorted(smoke_things))
    blocks = [(n, a, parent, bool(re.search(OWN_SMOKE_DEF, body))
               or (kind == "EffecterDef" and bool(re.search(effecter, body))))
              for kind, body, n, a, parent in raw]
    smoky_parents = {a for _, a, _, smoky in blocks if a and smoky}
    grew = True
    while grew:
        grew = False
        for _, a, parent, _ in blocks:
            if a and parent in smoky_parents and a not in smoky_parents:
                smoky_parents.add(a)
                grew = True
    return {n for n, _, parent, smoky in blocks if n and (smoky or parent in smoky_parents)}


def _own_filth_defs(mod_dir: Path) -> set[str]:
    """The defNames of the mod's own filth ThingDefs (FILTH_DEF), and of the defs that inherit from an abstract one."""
    blocks = []
    for code in _mod_code(mod_dir, ".xml").values():
        for b in re.finditer(r"<ThingDef\b([^>]*)>([\s\S]*?)</ThingDef>", code):
            attrs, body = b.group(1), b.group(2)
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", body)
            abstract = re.search(r'\bName\s*=\s*"([^"]+)"', attrs)
            parent = re.search(r'\bParentName\s*=\s*"([^"]+)"', attrs)
            blocks.append((name.group(1) if name else None, abstract.group(1) if abstract else None,
                           parent.group(1) if parent else None, bool(re.search(FILTH_DEF, b.group(0)))))
    filth_parents = {a for _, a, _, filth in blocks if a and filth}
    grew = True
    while grew:
        grew = False
        for _, a, parent, _ in blocks:
            if a and parent in filth_parents and a not in filth_parents:
                filth_parents.add(a)
                grew = True
    return {n for n, _, parent, filth in blocks if n and (filth or parent in filth_parents)}


def _fire_filth(mod_dir: Path) -> list[tuple[str, str]]:
    """-> [(file, what)]: a filth def of the mod's own laid by code that reads fires, in the same file or one class away."""
    filth = _own_filth_defs(mod_dir)
    if not filth:
        return []
    names = r"\b(?:%s)\b" % "|".join(re.escape(n) for n in sorted(filth))
    hits = []
    for rel, code in sorted(_mod_code(mod_dir, ".cs").items()):
        ms = [re.search(p, code) for p in (FIRE_READ, FILTH_MAKE, names)]
        if all(ms):
            hits.append((rel, "lays filth %s where it reads %s" % (ms[2].group(0), ms[0].group(0))))
    seen = {rel for rel, _ in hits}
    for rel, hit in _reach(mod_dir, FIRE_READ, (FILTH_MAKE, "OWN_FILTH"), False):
        if rel not in seen:
            hits.append((rel, hit + " (lays filth)"))
    return hits


def _reach(mod_dir: Path, hook: str, body_all: tuple, jobs: bool) -> list[tuple[str, str]]:
    """-> [(file, hook -> name)]: code of the mod that holds `hook` and names a class of the mod (declared anywhere else,
    the same file included) whose body holds every regex of `body_all`, or (jobs) a JobDef of the mod whose driverClass is
    such a class. The word OWN_SMOKE in `body_all` stands for a use of a smoke def of the mod's own."""
    cs = _mod_code(mod_dir, ".cs")
    own = {"OWN_SMOKE": _own_smoke_defs(mod_dir) if "OWN_SMOKE" in body_all else set(),
           "OWN_FILTH": _own_filth_defs(mod_dir) if "OWN_FILTH" in body_all else set()}
    pats = []
    for p in body_all:
        if p not in own:
            pats.append(p)
        elif own[p]:
            pats.append(r"\b(?:%s)\b" % "|".join(re.escape(n) for n in sorted(own[p])))
        else:
            return []
    homes = {}
    for rel, code in cs.items():
        for name, body in _class_slices(code):
            if all(re.search(p, body) for p in pats):
                homes.setdefault(name, (rel, body))
    # A reference 'Class.Member' to a method of the class counts only when that method, or a method of the same class it
    # calls, holds every body regex (judge look LOOK-Ignition-blind_round-1-96c5c9: a gizmo showing
    # PyrelandsIgnitionBridge.BurnTickFromIgnition read as an order to light a fire, because the bridge's
    # SubmitAnimalFireAttempt starts one). Any other reference to the class (a type, a new, a field or property) counts.
    members = {}
    for cls, (_, body) in homes.items():
        meths = {}
        for o, c, kind, name in _blocks(body):
            if kind == "method":
                meths[name] = meths.get(name, "") + body[o:c]
        live = {n for n, b in meths.items() if all(re.search(p, b) for p in pats)}
        grew = True
        while grew:
            grew = False
            for n, b in meths.items():
                if n not in live and any(re.search(r"\b%s\s*\(" % re.escape(m), b) for m in live):
                    live.add(n)
                    grew = True
        members[cls] = (set(meths), live)

    def reaches(cls: str, word: str, text: str) -> bool:
        if word != cls:
            return bool(re.search(r"\b%s\b" % re.escape(word), text))
        meths, live = members[cls]
        for m in re.finditer(r"\b%s\b(\s*\.\s*(\w+))?" % re.escape(cls), text):
            if not m.group(2) or m.group(2) not in meths or m.group(2) in live:
                return True
        return False
    named = {name: [name] for name in homes}
    if jobs:
        for code in _mod_code(mod_dir, ".xml").values():
            for block in re.finditer(r"<JobDef\b[\s\S]*?</JobDef>", code):
                name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", block.group(0))
                driver = re.search(r"<driverClass>\s*([^<\s]+)\s*</driverClass>", block.group(0))
                if name and driver and driver.group(1).split(".")[-1] in homes:
                    named[driver.group(1).split(".")[-1]].append(name.group(1))
    hits = []
    for rel, code in sorted(cs.items()):
        for cls, (home, body) in sorted(homes.items()):
            outside = code.replace(body, " ") if home == rel else code
            h = re.search(hook, outside)
            if not h:
                continue
            for word in named[cls]:
                if reaches(cls, word, outside):
                    via = word if word == cls else "JobDef %s (driver %s)" % (word, cls)
                    hits.append((rel, "%s -> %s in %s" % (h.group(0), via, home)))
                    break
    return hits


def _burned_ash(mod: str, mod_dir: Path) -> list[tuple[str, str]]:
    """-> [(file, what)]: the burnedDefs of the mod that are ash terrain (in a TerrainDef or a patch), and its calls of
    Notify_TerrainBurned when it has one, less the kept deep ash ground (KEPT_ASH_GROUND)."""
    xml = _mod_code(mod_dir, ".xml")
    ash_terrains = set()
    for code in xml.values():
        for block in TERRAIN_DEF_BLOCK.finditer(code):
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", block.group(0))
            looks = re.findall(r"<(?:defName|label|texturePath)>([^<]*)</", block.group(0))
            if name and any(re.search(ASH_NAME, v) for v in looks):
                ash_terrains.add(name.group(1))

    def is_ash(target: str) -> bool:
        return target in ash_terrains or bool(re.search(ASH_NAME, target))

    hits, burns_to_ash = [], False
    for rel, code in sorted(xml.items()):
        blocks = [(b.start(), b.end(), re.search(r"<defName>\s*([^<\s]+)\s*</defName>", b.group(0)))
                  for b in TERRAIN_DEF_BLOCK.finditer(code)]
        kept = KEPT_ASH_GROUND.get((mod, rel)) or set()
        for m in BURNED_DEF.finditer(code):
            if not is_ash(m.group(1)):
                continue
            burns_to_ash = True
            owner = next((n.group(1) if n else "a TerrainDef" for s, e, n in blocks if s <= m.start() < e), None)
            if owner is not None and owner in kept:
                continue
            hits.append((rel, "%s burns to %s" % (owner or "a patch", m.group(1))))
    if burns_to_ash:
        for rel, code in sorted(_mod_code(mod_dir, ".cs").items()):
            if (mod, rel) in KEPT_ASH_GROUND and KEPT_ASH_GROUND[(mod, rel)] is None:
                continue
            m = re.search(NOTIFY_BURNED, code)
            if m:
                hits.append((rel, "%s into a burnedDef of ash terrain" % m.group(0)))
    return hits


def _order_jobdef(mod_dir: Path, hook: str, driver: str) -> list[tuple[str, str]]:
    """-> [(file, what)]: code of the mod that holds an order hook and names a JobDef of the mod whose driverClass matches
    `driver` (vanilla's JobDriver_Ignite: an order that runs the mod's own job on vanilla's fire-start driver)."""
    jobs = set()
    for code in _mod_code(mod_dir, ".xml").values():
        for block in re.finditer(r"<JobDef\b[\s\S]*?</JobDef>", code):
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", block.group(0))
            drv = re.search(r"<driverClass>\s*([^<\s]+)\s*</driverClass>", block.group(0))
            if name and drv and re.search(driver, drv.group(1)):
                jobs.add(name.group(1))
    hits = []
    for rel, code in sorted(_mod_code(mod_dir, ".cs").items()):
        h = re.search(hook, code)
        used = sorted(j for j in jobs if re.search(r"\b%s\b" % re.escape(j), code))
        if h and used:
            hits.append((rel, "%s -> JobDef %s (driver JobDriver_Ignite)" % (h.group(0), used[0])))
    return hits


def _def_used_with(mod_dir: Path, def_pattern: str, code_all: tuple) -> list[tuple[str, str]]:
    """-> [(def file, what)]: the mod's defs (one <HediffDef>/<FleckDef>/<ThingDef> block) that match `def_pattern` and
    whose defName a .cs file of the mod names beside every regex of `code_all` (a hediff given by code that reads a blast)."""
    cs = _mod_code(mod_dir, ".cs")
    hits = []
    for rel, code in sorted(_mod_code(mod_dir, ".xml").items()):
        for block in DEF_BLOCK.finditer(code):
            name = re.search(r"<defName>\s*([^<\s]+)\s*</defName>", block.group(0))
            if not name or not re.search(def_pattern, block.group(0)):
                continue
            for crel, ccode in sorted(cs.items()):
                ms = [re.search(p, ccode) for p in code_all]
                if re.search(r"\b%s\b" % re.escape(name.group(1)), ccode) and all(ms):
                    hits.append((rel, "%s, given in %s beside %s" % (name.group(1), crel, " + ".join(m.group(0) for m in ms))))
                    break
    return hits


def _api_holders(mods: Path, effect: str) -> dict[str, list[str]]:
    """-> {tenant mod: [file (the API it uses), ...]} for the producer APIs of `effect` (PRODUCER_APIS)."""
    found: dict[str, list[str]] = {}
    for mod, kind, pattern in PRODUCER_APIS.get(effect, []):
        mod_dir = mods / mod
        if not mod_dir.is_dir():
            continue
        if kind == "burned_ash":
            for rel, hit in _burned_ash(mod, mod_dir):
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
            continue
        if kind == "fire_filth":
            for rel, hit in _fire_filth(mod_dir):
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
            continue
        if kind == "reach":
            for rel, hit in _reach(mod_dir, *pattern):
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
            continue
        if kind == "order_jobdef":
            for rel, hit in _order_jobdef(mod_dir, *pattern):
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
            continue
        if kind == "def_used_with":
            for rel, hit in _def_used_with(mod_dir, *pattern):
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
            continue
        if kind == "explosion_smoke_xml":
            own = "".join("|" + re.escape(n) for n in sorted(_own_smoke_defs(mod_dir)))
            kind, pattern = "xml", EXPLOSION_SMOKE_XML % (own, own, own)
        smoke_defs = _own_smoke_defs(mod_dir) if kind == "own_smoke" else set()
        if kind == "own_smoke" and not smoke_defs:
            continue
        for f in _files(mod_dir):
            rel = _rel(f, mod_dir)
            leave = PRODUCER_API_ALLOWED.get((mod, rel, effect))
            if leave is not None and leave[1] == pattern:
                continue
            want = ".xml" if kind in ("def", "xml") else ".cs"
            if f.suffix != want:
                continue
            try:
                code = _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix)
            except OSError:
                continue
            hit = None
            if kind in ("cs", "xml"):
                m = re.search(pattern, code)
                hit = m.group(0) if m else None
            elif kind == "cs_all":
                ms = [re.search(p, code) for p in pattern]
                hit = " + ".join(m.group(0) for m in ms) if all(ms) else None
            elif kind == "class_all":
                for name, body in _class_slices(code):
                    ms = [re.search(p, body) for p in pattern]
                    if all(ms):
                        hit = "class %s: %s" % (name, " + ".join(m.group(0) for m in ms))
                        break
            elif kind == "own_smoke":
                used = sorted(n for n in smoke_defs if re.search(r"\b%s\b" % re.escape(n), code))
                ms = [re.search(p, code) for p in pattern]
                if used and all(ms):
                    hit = " + ".join(["own smoke def " + used[0]] + [m.group(0) for m in ms])
            elif kind == "def":
                for block in DEF_BLOCK.finditer(code):
                    m = re.search(pattern, block.group(0))
                    if m:
                        name = re.search(r"<defName>([^<]*)</defName>", block.group(0))
                        hit = name.group(1) if name else m.group(0)
                        break
            if hit:
                found.setdefault(mod, []).append("%s (%s)" % (rel, hit))
    return found


# Ignition's own producer is shown from one call site (judge look LOOK-Ignition-blind_round-1-55c785: TickBlast calling
# 'ShowBlastSmoke(lastHotBlast);' showed one blast's smoke again on every air step and read PASS, because OWN_ONCE counted
# the marker text with its argument). effect -> (the producer method's name, a regex of a reference to it): every reference
# in Ignition's code (comments and strings removed, its own tests skipped) outside the method's own declaration counts, a
# call or a method group alike, whatever it passes; more than one is a doubled effect.
OWN_CALLS = {
    "blast smoke": ("ShowBlastSmoke", r"\bShowBlastSmoke\b"),
    "blast soot on walls, doors, furniture and floors": ("LaySoot", r"\bLaySoot\b"),
    "smoke column over a large fire": ("Column", r"\bRM_IgnitionDraw\s*\.\s*Column\b"),
}


def _own_call_sites(ign: Path, effect: str) -> list[str]:
    """-> ['file:line'] of each reference to the effect's producer method (OWN_CALLS) outside its declaration."""
    name, pattern = OWN_CALLS[effect]
    sites = []
    for f in _files(ign):
        if f.name.startswith("selftest_") or f.suffix != ".cs":
            continue
        try:
            code = _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix)
        except OSError:
            continue
        blank = CS_STRING.sub(lambda m: '"' + " " * (len(m.group(0)) - 2) + '"', code)
        for m in re.finditer(pattern, blank):
            rest = blank[m.end():]
            depth, j = 0, 0
            if re.match(r"\s*\(", rest):
                for j, ch in enumerate(rest):
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            break
                if re.match(r"\s*(?:\{|=>|where\b)", rest[j + 1:]) and re.search(
                        r"\b(?:void|bool|int|float|double|string|[A-Z]\w*(?:<[^<>]*>)?)\s+%s\s*$" % re.escape(name),
                        blank[max(0, m.start() - 200):m.end()]):
                    continue   # the method's own declaration
            sites.append("%s:%d" % (_rel(f, ign), blank.count("\n", 0, m.start()) + 1))
    return sites


def _own_count(ign: Path, marker: str) -> int:
    """How many times Ignition's code (comments removed, its own tests skipped) holds `marker`."""
    n = 0
    for f in _files(ign):
        if f.name.startswith("selftest_") or f.suffix not in SCAN_SUFFIXES:
            continue
        try:
            n += _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix).count(marker)
        except OSError:
            continue
    return n


# Ignition standing down beside a tenant (judge look LOOK-Ignition-blind_round-1-2c08e1, sealed refusal each_effect_once on
# 17799c4d0a): 'if (ModsConfig.IsActive("mandrake.rm.pyrelands")) yield break;' in Ignition's light order, and the same gate
# at the top of Breathing.SetHediff, read "ONE", because Ignition's producer counted as there when its marker text was there.
# The player then sees no order and no lung condition beside Pyrelands (scenes.json sc_each_effect_once rules_out "Ignition
# standing down instead of the tenant"). So Ignition's code may not ask whether a tenant is loaded:
#   - a string literal anywhere in Ignition's code that names a tenant (its packageId, its About name, or a type or
#     namespace RimMandrake.<tenant folder>) is a stand-down; and
#   - a mod query (MOD_QUERY) in a file where an effect of the bar is made (IGN_PRODUCER_FILES) is a stand-down unless its
#     line names only a DLC ("ludeon.") or a mod that is not a tenant (a query whose id is held elsewhere counts).
# A file of IGN_PRODUCER_FILES names each effect a gate in it can turn off; a tenant literal in any other Ignition file is a
# stand-down of no one effect, and reads red as well.
MOD_QUERY = (r"\bModsConfig\s*\.\s*(?:IsActive|ActiveModsInLoadOrder)\b|\bModLister\s*\.\s*\w+"
             r"|\bLoadedModManager\s*\.\s*(?:RunningMods\w*|GetMod\b)|\bGenTypes\s*\.\s*GetTypeInAnyAssembly\b"
             r"|\bAccessTools\s*\.\s*TypeByName\b|\bType\s*\.\s*GetType\s*\(")
IGN_PRODUCER_FILES = {
    "Source/Game/Blast.cs": ("blast smoke", "blast soot on walls, doors, furniture and floors", "blast soot on pawns",
                             "ash on burned ground"),
    "Source/Game/Soot.cs": ("blast soot on walls, doors, furniture and floors", "blast soot on pawns"),
    "Source/Game/HeatAshSky.cs": ("ash on burned ground",),
    "Source/Game/Fire.cs": ("ash on burned ground",),
    "Source/Game/Breathing.cs": ("lung condition from smoke",),
    "Source/Game/FireOrders.cs": ("order to light a fire",),
    "Source/Game/Jobs.cs": ("order to light a fire",),
    "Source/Game/FireWeather.cs": ("smoke column over a large fire",),
    "Source/Game/Comps.cs": ("smoke column over a large fire",),
}
# The tenants: every mod that held an effect of the bar before, and the two the bar names
STAND_DOWN_TENANTS = ("ExplosiveKnockback", "Pyrelands", "MandrakePatches", "EnvironmentalHazards")
# A def marker is a producer only when Ignition's code gives it (judge look LOOK-Ignition-blind_round-1-2c08e1: a lung
# condition defined and never given read "ONE"): a call that names the def and does not set it to 0 (a removal).
IGN_GIVEN = {
    "lung condition from smoke":
        ("RM_SmokeInhalation",
         r"\b(?:\w*Hediff\w*|Named|GetNamed\w*)\s*\([^;]*?\"RM_SmokeInhalation\"(?!\s*,\s*0(?:\.0*)?[fFdD]?\s*\))"),
}


def _tenant_names(mods: Path, ign: Path) -> list[str]:
    """Lower-case words that name a tenant: its packageId, its About name, 'rimmandrake.<folder>.', and each namespace its
    code declares (with the dot a type name follows it by) that Ignition's code does not declare too."""
    own_ns = {n.lower() for c in _mod_code(ign, ".cs").values() for n in re.findall(r"\bnamespace\s+([\w.]+)", c)}
    out = []
    for m in STAND_DOWN_TENANTS:
        out.append("rimmandrake.%s." % m.lower())
        if (mods / m).is_dir():
            for c in _mod_code(mods / m, ".cs").values():
                for n in re.findall(r"\bnamespace\s+([\w.]+)", c):
                    if "." in n and n.lower() not in own_ns and n.lower() + "." not in out:
                        out.append(n.lower() + ".")
        about = mods / m / "About" / "About.xml"
        try:
            text = about.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for tag in ("packageId", "name"):
            v = re.search(r"<%s>\s*([^<]+?)\s*</%s>" % (tag, tag), text)
            if v:
                out.append(v.group(1).replace("&amp;", "&").lower())
    return out


def _stand_downs(mods: Path, ign: Path) -> dict:
    """-> {effect or None: [what]}: Ignition code that asks whether a tenant is loaded (effect None: not in a producer file)."""
    names = _tenant_names(mods, ign)

    def names_tenant(lit: str) -> bool:
        low = lit.lower()
        return any(n in low for n in names)

    found: dict = {}
    for rel, code in sorted(_mod_code(ign, ".cs").items()):
        effects = IGN_PRODUCER_FILES.get(rel, (None,))
        hits = ["%s names a tenant: %s" % (rel, lit.group(0)) for lit in CS_STRING.finditer(code)
                if names_tenant(lit.group(0)[1:-1])]
        if rel in IGN_PRODUCER_FILES:
            for q in re.finditer(MOD_QUERY, code):
                line = code[code.rfind("\n", 0, q.start()) + 1:(code.find("\n", q.end()) + 1 or len(code))]
                lits = [s.group(0)[1:-1].lower() for s in CS_STRING.finditer(line)]
                if lits and not any(names_tenant(s) for s in lits):
                    continue   # a DLC ("ludeon.") or a mod that is no tenant
                hits.append("%s asks whether a mod is loaded: %s" % (rel, line.strip()[:120]))
        for e in effects:
            for h in hits:
                if h not in found.get(e, []):
                    found.setdefault(e, []).append(h)
    return found


def census(mods: Path = MODS) -> tuple[int, list[str]]:
    lines: list[str] = []
    bad = 0
    ign = mods / "Ignition"
    needed = {"Ignition"} | {m for _, _, others in EFFECTS for m, _, _ in others} | {d[0] for d in DECLARATIONS}
    missing = sorted(m for m in needed if not (mods / m).is_dir())
    if missing:
        return 2, ["COULD NOT LOOK: mod folder(s) missing under %s: %s" % (mods, ", ".join(missing))]
    extra = _ignition_extra(ign)
    stands = _stand_downs(mods, ign)
    ign_cs = _mod_code(ign, ".cs")
    for effect, (rel, marker), others in EFFECTS:
        f = ign / rel
        own = f.is_file() and marker in _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix)
        gone = stands.get(effect, [])
        given = IGN_GIVEN.get(effect)
        not_given = bool(own and given and not any(re.search(given[1], c) for c in ign_cs.values()))
        seconds = [(m, closes, _holders(mods / m, mk)) for m, mk, closes in others]
        doubled = [(m, closes, h) for m, closes, h in seconds if h]
        closes_of = {m: closes for m, _, closes in others}
        for m, h in sorted(_api_holders(mods, effect).items()):
            doubled.append((m, closes_of.get(m, "no version (a new producer)"), h))
        n_own = _own_count(ign, marker) if (own and effect in OWN_ONCE) else 1
        if n_own > 1:
            doubled.append(("Ignition", "this Ignition version", ["%s holds %r %d times" % (rel, marker, n_own)]))
        if own and effect in OWN_CALLS:
            sites = _own_call_sites(ign, effect)
            if len(sites) > 1:
                doubled.append(("Ignition", "this Ignition version",
                                ["%s is called from %d sites: %s" % (OWN_CALLS[effect][0], len(sites), ", ".join(sites))]))
        if extra.get(effect):
            doubled.append(("Ignition", "this Ignition version", extra[effect]))
        if own and not doubled and not gone and not not_given:
            lines.append("ONE      %s: Ignition (%s)" % (effect, rel))
            continue
        bad += 1
        if not own:
            lines.append("MISSING  %s: Ignition's producer is not in %s (marker %r)" % (effect, rel, marker))
        for m, closes, h in doubled:
            lines.append("DOUBLED  %s: a second producer in %s (%s); closes in %s" % (effect, m, ", ".join(h[:3]), closes))
        if gone:
            lines.append("STANDS DOWN %s: Ignition's code asks whether a tenant is loaded (%s)" % (effect, "; ".join(gone[:3])))
        if not_given:
            lines.append("NOT GIVEN %s: no Ignition code gives %s (a call naming it with a severity other than 0)"
                         % (effect, given[0]))
    if stands.get(None):
        bad += 1
        lines.append("STANDS DOWN Ignition's code names a tenant outside its producer files: %s" % "; ".join(stands[None][:3]))
    if extra.get("smoke at an unnamed site"):
        bad += 1
        lines.append("DOUBLED  smoke at an unnamed Ignition site (name it in IGN_SITES, or remove it): %s"
                     % ", ".join(extra["smoke at an unnamed site"][:3]))
    for m, rel, marker, what, closes in DECLARATIONS:
        f = mods / m / rel
        ok = f.is_file() and marker in _code(f.read_text(encoding="utf-8", errors="replace"), f.suffix)
        if ok:
            lines.append("DECLARED %s: %s" % (m, what))
        else:
            bad += 1
            lines.append("OWED     %s: %s (%s lacks %s); closes in %s" % (m, what, rel, marker, closes))
    total = len(EFFECTS) + len(DECLARATIONS)
    lines.append("HANDOFF_CENSUS: %s (%d of %d rows hold; %d effects, %d declarations)" % (
        "PASS" if bad == 0 else "FAIL", total - bad, total, len(EFFECTS), len(DECLARATIONS)))
    return (0 if bad == 0 else 1), lines


def _selftest() -> int:
    """The census on a fake tree: green when every producer is Ignition's alone and every declaration is made; red for a
    second producer moved to another file, a missing Ignition producer, a missing declaration; a marker in a comment is no
    producer; a missing mod folder is COULD NOT LOOK."""
    fails = []

    def build(root: Path, second: dict | None = None, drop_own: str | None = None, declare: bool = True) -> None:
        for effect, (rel, marker), others in EFFECTS:
            p = root / "Ignition" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            # a marker that is a paint or smoke call stands in its named site (IGN_SITES), as in the shipped code
            site = next(((cls, meth) for (api, srel, cls, meth), (eff, _) in IGN_SITES.items()
                         if srel == rel and eff == effect and re.search(IGN_APIS[api], marker)), None)
            text = ("public partial class %s { void %s() { %s } }" % (site[0], site[1], marker)) if site else marker
            p.write_text(text if rel != drop_own else "")
            if effect in IGN_GIVEN:
                # the def is given in Ignition's code, as in the shipped Breathing.cs
                g = root / "Ignition" / "Source" / "Game" / "Breathing.cs"
                g.parent.mkdir(parents=True, exist_ok=True)
                g.write_text("class B { void G(object p) { SetHediff(p, \"%s\", 1f); } }" % IGN_GIVEN[effect][0])
            for m, mk, _ in others:
                (root / m / "Source").mkdir(parents=True, exist_ok=True)
                (root / m / "Source" / "Other.cs").write_text("// %s gone\nclass Kept {}\n" % mk)
        for m, rel, marker, _, _ in DECLARATIONS:
            p = root / m / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("<Defs><li Class=\"%s\" /></Defs>" % marker if declare else "<Defs/>")
        for m, text in (second or {}).items():
            (root / m / "Source" / "Moved").mkdir(parents=True, exist_ok=True)
            (root / m / "Source" / "Moved" / "Elsewhere.cs").write_text(text)

    def run(name, want, **kw):
        with tempfile.TemporaryDirectory(prefix="handoff-census-") as tmp:
            root = Path(tmp)
            build(root, **kw)
            rc, lines = census(root)
            ok = rc == want
            print("%s  %s (rc %d, want %d)" % ("ok  " if ok else "FAIL", name, rc, want))
            if not ok:
                fails.append(name)
                print("\n".join("      " + x for x in lines))

    run("one producer each, every declaration made: green", 0)
    run("a second producer moved to another file of its mod: red", 1,
        second={"ExplosiveKnockback": "public static FleckDef RM_KnockbackBlastSmoke;"})
    run("a removed producer left in a C# block comment: green", 0,
        second={"ExplosiveKnockback": "/*\npublic static FleckDef RM_KnockbackBlastSmoke;\n*/"})
    run("Ignition's own producer missing: red", 1, drop_own="Source/Game/Soot.cs")
    run("a tenant's declaration missing: red", 1, declare=False)
    with tempfile.TemporaryDirectory(prefix="handoff-census-") as tmp:
        rc, _ = census(Path(tmp))
        ok = rc == 2
        print("%s  a missing mod folder is could-not-look (rc %d)" % ("ok  " if ok else "FAIL", rc))
        if not ok:
            fails.append("could not look")
    print("%d failure(s)" % len(fails))
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true", help="run the census's own cases on a fake tree")
    ap.add_argument("--mods", default=str(MODS), help="the src/RimMandrake folder to read (default: this clone)")
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    rc, lines = census(Path(args.mods))
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
