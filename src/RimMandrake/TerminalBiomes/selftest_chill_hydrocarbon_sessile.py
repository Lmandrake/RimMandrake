#!/usr/bin/env python3
"""Offline: validation.hydrocarbon_life_checks() and validation.sessile_checks() are green on the shipped defs and go
red, for the planted reason, on each fault the owner's order of 2026-12-05 rules out:

  "hydrocarbon-based life is inedible to us, it would be like drinking propane" -> no Chill catch, flesh or corpse
  is food; every Chill race butchers to an inedible product; no text has a person eat it; the design text states the
  rule once; the campaign twin's beach catch is no food either.
  "a bivalve that never moves ... ONE image that's open and ONE that's closed ... No facings ... No snake body" ->
  the Oddu has its own body, never moves, pins one facing, and shows Graphic_Single open and closed pictures, two
  different pictures for each of its three variants ("Make three such renderings as variants").

    python3 src/RimMandrake/TerminalBiomes/selftest_chill_hydrocarbon_sessile.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import validation as V  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def run(kind, rel, old, new):
    """Copy Defs, the design doc and the twin catch file, plant one fault, return the check's findings."""
    tmp = tempfile.mkdtemp(prefix="chillhc_")
    try:
        dst = os.path.join(tmp, "Defs")
        shutil.copytree(os.path.join(HERE, "Defs"), dst)
        doc = os.path.join(tmp, "TheChill_design.md")
        shutil.copy(V.DOC, doc)
        rut = os.path.join(tmp, "RUT_PropaneLakeCatch_Items.xml")
        shutil.copy(V.RUT_CATCH, rut)
        p = {"doc": doc, "rut": rut}.get(rel) or os.path.join(dst, rel)
        s = open(p, encoding="utf-8").read()
        assert old in s, (rel, old)
        open(p, "w", encoding="utf-8").write(s.replace(old, new, 1))
        if kind == "hc":
            return V.hydrocarbon_life_checks(dst, doc=doc, rut_catch=rut)
        return V.sessile_checks(dst)
    finally:
        shutil.rmtree(tmp)


st = {}
shipped = V.hydrocarbon_life_checks(stats=st)
check("shipped: no Chill life is food for us", not shipped, "%d findings, read %s" % (len(shipped), st))
st2 = {}
sess = V.sessile_checks(stats=st2)
check("shipped: the Oddu and the Tarnn never move and show one picture", not sess, "%d findings, read %s" % (len(sess), st2))

ODDU_STATS = "      <MarketValue>9</MarketValue>\n      <Mass>0.7</Mass>"
HC = '      <li Class="RimMandrake.TerminalBiomes.RM_HydrocarbonLife" />'
MUTANTS = [
    # (label, check, file, old, new, a substring the finding must carry)
    ("oddu catch is food again", "hc", "ThingDefs_Items/RM_TheChillCatch.xml", ODDU_STATS,
     ODDU_STATS.replace("<Mass>", "<Nutrition>0.15</Nutrition>\n      <Mass>"), "RM_OdduCatch"),
    ("oddu catch on FishBase", "hc", "ThingDefs_Items/RM_TheChillCatch.xml",
     '<ThingDef ParentName="RM_ChillCatchBase" MayRequire="Ludeon.RimWorld.Odyssey">\n    <defName>RM_OdduCatch',
     '<ThingDef ParentName="FishBase" MayRequire="Ludeon.RimWorld.Odyssey">\n    <defName>RM_OdduCatch', "FishBase"),
    ("a race loses specificMeatDef", "hc", "ThingDefs_Races/RM_TheChillFauna.xml",
     "<specificMeatDef>RM_HydrocarbonFlesh</specificMeatDef>", "", "edible Meat_"),
    ("hesuun back on meatDef", "hc", "ThingDefs_Races/RM_ChillWaxProcession.xml",
     "<specificMeatDef>RM_HydrocarbonFlesh</specificMeatDef>", "<meatDef>RM_HydrocarbonFlesh</meatDef>", "RM_Hesuun"),
    ("hesuun loses the marker", "hc", "ThingDefs_Races/RM_ChillWaxProcession.xml", HC, "", "RM_Hesuun lacks"),
    ("mittens text back", "hc", "ThingDefs_Items/RM_TheChillCatch.xml", "Nobody eats it: it lives on propane",
     "The scrapers carry them home in mittens to eat by the tap-wire. It lives on propane", "mittens"),
    ("doc rule removed", "hc", "doc", "drinking propane", "propane", "want exactly 1"),
    ("doc eating line back", "hc", "doc", "fish the lake for the oddu,",
     "fish the lake for the oddu and carry them home in mittens to eat by the tap-wire,", "carry them home"),
    ("twin beach catch is food", "hc", "rut", 'ParentName="RUT_PropaneCatchBase" MayRequire="Ludeon.RimWorld.Odyssey">\n    <defName>RUT_Oddu',
     'ParentName="FishBase" MayRequire="Ludeon.RimWorld.Odyssey">\n    <defName>RUT_Oddu', "RUT_Oddu"),
    ("oddu snake body", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml", "<body>RM_Bivalve</body>",
     "<body>Snake</body>", "snake"),
    ("oddu moves", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml", "<MoveSpeed>0</MoveSpeed>",
     "<MoveSpeed>0.3</MoveSpeed>", "MoveSpeed 0.3"),
    ("oddu open picture facings", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_OpenA</texPath>\n          <graphicClass>Graphic_Single",
     "<texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_OpenA</texPath>\n          <graphicClass>Graphic_Multi",
     "RM_Oddu stage 0 open graphic is Graphic_Multi"),
    ("oddu closed picture facings", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "</bodyGraphicData>\n        <stationaryGraphicData>\n          <texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedA</texPath>\n          <graphicClass>Graphic_Single",
     "</bodyGraphicData>\n        <stationaryGraphicData>\n          <texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedA</texPath>\n          <graphicClass>Graphic_Multi",
     "Graphic_Multi"),
    ("oddu facing not pinned", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<useFixedRotation>true</useFixedRotation>", "", "pin its facing"),
    ("tarnn snake body", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml", "<body>RM_SessileLattice</body>",
     "<body>Snake</body>", "RM_Tarnn body Snake"),
    ("tarnn moves", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "as a colony\"; it never moves as a whole. -->\n      <MoveSpeed>0</MoveSpeed>",
     "as a colony\"; it never moves as a whole. -->\n      <MoveSpeed>0.3</MoveSpeed>", "RM_Tarnn MoveSpeed 0.3"),
    ("tarnn walks with traders", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<!-- No tradeTags: a pawn that never moves cannot walk with a trader's caravan. -->\n    <modExtensions>\n      <li Class=\"RimMandrake.TerminalBiomes.RM_HydrocarbonLife\" />\n      <li Class=\"RimMandrake.TerminalBiomes.RM_Sessile\" />\n    </modExtensions>\n  </ThingDef>\n\n  <PawnKindDef ParentName=\"AnimalKindBase\">\n    <defName>RM_Tarnn",
     "<tradeTags><li>AnimalUncommon</li></tradeTags>\n    <modExtensions>\n      <li Class=\"RimMandrake.TerminalBiomes.RM_HydrocarbonLife\" />\n      <li Class=\"RimMandrake.TerminalBiomes.RM_Sessile\" />\n    </modExtensions>\n  </ThingDef>\n\n  <PawnKindDef ParentName=\"AnimalKindBase\">\n    <defName>RM_Tarnn",
     "RM_Tarnn has tradeTags"),
    ("tarnn loses the lichen colony", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "the way a lichen is two lives in one", "the way a fungus is", "lichen"),
    ("oddu variant picture missing", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedC</stationaryTexPath>",
     "<stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedD</stationaryTexPath>", "ClosedD.png missing"),
    ("tarnn variant picture missing", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<texPath>Things/Pawn/Animal/RM_Tarnn/RM_TarnnC</texPath>", "<texPath>Things/Pawn/Animal/RM_Tarnn/RM_TarnnD</texPath>",
     "RM_TarnnD.png missing"),
    ("oddu lying marker gone", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     '<li Class="RimMandrake.TerminalBiomes.RM_Sessile" />', "", "RM_Sessile"),
    ("oddu closed shows the open picture", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedB</stationaryTexPath>",
     "<stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_OpenB</stationaryTexPath>", "two different pictures"),
    ("bivalve loses its frostbite part", "sess", "Bodies/RM_ChillSessileBodies.xml",
     "<frostbiteVulnerability>1</frostbiteVulnerability>", "", "RM_Bivalve has no part vulnerable to frostbite"),
    ("lattice loses its frostbite part", "sess", "Bodies/RM_ChillSessileBodies.xml",
     "<def>RM_SessileFringe</def>\n          <customLabel>growth tips</customLabel>",
     "<def>Heart</def>\n          <customLabel>growth tips</customLabel>", "RM_SessileLattice has no part vulnerable"),
    ("oddu down to two variants", "sess", "ThingDefs_Races/RM_TheChillFloorLife.xml",
     "<texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_OpenC</texPath>\n        <stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedC</stationaryTexPath>",
     "<texPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_OpenB</texPath>\n        <stationaryTexPath>Things/Pawn/Animal/RM_Oddu/RM_Oddu_ClosedB</stationaryTexPath>",
     "want 3"),
]
for label, kind, rel, old, new, why in MUTANTS:
    bad = run(kind, rel, old, new)
    hit = [b for b in bad if why.lower() in b.lower()]
    check("mutant %-30s goes red for its reason" % label, bool(hit), "(%d findings; first: %s)" % (len(bad), (hit or bad or ["-"])[0][:110]))
print("\n%d mutants read; %s" % (len(MUTANTS), "ALL OK" if not FAILS else "FAILED: %s" % FAILS))
sys.exit(1 if FAILS else 0)
