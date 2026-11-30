"""RIMMANDRAKE_INSTALL_FLOWWORKS_ART_PICKS_HE_GAVE_PLAIN_SWAPS: the owner's FlowWorks art picks of 2026-11-29 that an
existing def path draws, installed, and only the picked thing changed.

His words (about 11:00 PM PST 2026-11-29): "Heavy bridge Scrapper: option A. Industrial: option A." "Option B Drawbridge
gate menu icon." "Gravel type A is better".

1. The heavy bridge, Scrapper and Industrial looks: the style's RM_DeckArtExtension draws its cable from the picked thin
   wire (art_source/NextArt_2026-11-29/g1_cables/wire_<look>.png, byte for byte), at the thickness of the picked render
   (g1_bridges.py: cable_w = thin * 1.25, Scrapper 0.0425, Industrial 0.05).
2. The steel bridge and the steel jetty of the same looks still draw the cable they drew (the chain, the black rope):
   their railings and cables are another run's (RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS).
3. The drawbridge gate's menu icon (uiIconPath) is his pick B (g12_options/gateicon_B_ajar.png); its world stand-in
   (graphicData texPath) stays vanilla's door mover.
4. RM_Gravel draws its own picture, his pick A (g5_options/gravel_A.png), untinted, and no longer vanilla's rubble.

Can-fail: --canfail plants four faults in memory (the heavy cable left on the chain; the steel cable moved to the wire;
the gate icon left the vanilla door; gravel left on vanilla rubble) and each must FAIL.
    python3 src/RimMandrake/FlowWorks/selftest_flowworks_art_picks_1129.py [--canfail]
"""
from __future__ import annotations

import copy
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "Textures")
PICKS = os.path.join(HERE, "art_source", "NextArt_2026-11-29")
STYLES = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_SuspensionStyles.xml")
DRAWBRIDGE = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_Drawbridge.xml")
GRAVEL = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_Gravel.xml")

HEAVY = {  # style defName -> (picked wire, picked thickness)
    "RM_SuspensionDeck_Heavy_Scrapper": ("g1_cables/wire_scrapper.png", 0.0425),
    "RM_SuspensionDeck_Heavy_Industrial": ("g1_cables/wire_industrial.png", 0.05),
}
UNTOUCHED = {  # style defName -> the cable it drew before this run
    "RM_SuspensionDeck_Steel_Scrapper": "RimMandrake/FlowWorks/SuspensionBridge/Cables/RM_Cable_Chain",
    "RM_SuspensionDeck_Steel_Industrial": "RimMandrake/FlowWorks/SuspensionBridge/Cables/RM_Cable_Black",
    "RM_SuspensionJetty_Steel_Scrapper": "RimMandrake/FlowWorks/SuspensionBridge/Cables/RM_Cable_Chain",
}
GATE_PICK = "g12_options/gateicon_B_ajar.png"
GATE_STANDIN = "Things/Building/Door/DoorSimple_Mover"
GRAVEL_PICK = "g5_options/gravel_A.png"


def _defs(path, tag):
    return {d.findtext("defName"): d for d in ET.parse(path).getroot().iter(tag)}


def _same(tex_path, pick):
    p = os.path.join(TEX, tex_path + ".png")
    if not os.path.isfile(p):
        return False
    with open(p, "rb") as a, open(os.path.join(PICKS, pick), "rb") as b:
        return a.read() == b.read()


def check(styles=None, gate=None, gravel=None):
    """styles / gate / gravel: planted defs (the can-fail run); None reads the real def files."""
    fails = []
    styles = styles if styles is not None else _defs(STYLES, "ThingStyleDef")
    for name, (pick, thick) in HEAVY.items():
        x = styles.get(name)
        ext = x.find("modExtensions/li") if x is not None else None
        if ext is None:
            fails.append("%s: no RM_DeckArtExtension" % name)
            continue
        cable = ext.findtext("cable")
        if not cable or not _same(cable, pick):
            fails.append("%s: cable %s is not his pick A (%s)" % (name, cable, pick))
        try:
            got = float(ext.findtext("cableThick"))
        except (TypeError, ValueError):
            got = None
        if got is None or abs(got - thick) > 1e-6:
            fails.append("%s: cableThick %s, the picked render drew %s" % (name, got, thick))
    for name, was in UNTOUCHED.items():
        x = styles.get(name)
        cable = x.findtext("modExtensions/li/cable") if x is not None else None
        if cable != was:
            fails.append("%s: cable %s changed (was %s); only the heavy bridge was picked" % (name, cable, was))
    gate = gate if gate is not None else _defs(DRAWBRIDGE, "ThingDef").get("RM_DrawbridgeGate")
    if gate is None:
        fails.append("RM_DrawbridgeGate: no such ThingDef")
    else:
        icon = gate.findtext("uiIconPath")
        if not icon or not _same(icon, GATE_PICK):
            fails.append("RM_DrawbridgeGate: menu icon %s is not his pick B (%s)" % (icon, GATE_PICK))
        if gate.findtext("graphicData/texPath") != GATE_STANDIN:
            fails.append("RM_DrawbridgeGate: world stand-in changed from %s" % GATE_STANDIN)
    gravel = gravel if gravel is not None else _defs(GRAVEL, "ThingDef").get("RM_Gravel")
    if gravel is None:
        fails.append("RM_Gravel: no such ThingDef")
    else:
        tex = gravel.findtext("graphicData/texPath")
        if not tex or not _same(tex, GRAVEL_PICK):
            fails.append("RM_Gravel: picture %s is not his pick A (%s)" % (tex, GRAVEL_PICK))
        if gravel.findtext("graphicData/graphicClass") != "Graphic_Single":
            fails.append("RM_Gravel: graphicClass %s; one picture is Graphic_Single" % gravel.findtext("graphicData/graphicClass"))
        if gravel.find("graphicData/color") is not None:
            fails.append("RM_Gravel: a colour tint over his picked picture")
    return fails


def canfail():
    styles = _defs(STYLES, "ThingStyleDef")
    gate = _defs(DRAWBRIDGE, "ThingDef")["RM_DrawbridgeGate"]
    gravel = _defs(GRAVEL, "ThingDef")["RM_Gravel"]
    plants = []
    s = copy.deepcopy(styles)
    s["RM_SuspensionDeck_Heavy_Scrapper"].find("modExtensions/li/cable").text = UNTOUCHED["RM_SuspensionDeck_Steel_Scrapper"]
    plants.append(("heavy cable left on the chain", dict(styles=s)))
    s = copy.deepcopy(styles)
    s["RM_SuspensionDeck_Steel_Industrial"].find("modExtensions/li/cable").text = \
        styles["RM_SuspensionDeck_Heavy_Industrial"].findtext("modExtensions/li/cable")
    plants.append(("steel cable moved to the wire", dict(styles=s)))
    g = copy.deepcopy(gate)
    g.find("uiIconPath").text = "Things/Building/Door/DoorSimple_MenuIcon"
    plants.append(("gate icon left the vanilla door", dict(gate=g)))
    v = copy.deepcopy(gravel)
    v.find("graphicData/texPath").text = "Things/Filth/RubbleRock"
    plants.append(("gravel left on vanilla rubble", dict(gravel=v)))
    ok = True
    for what, kw in plants:
        got = check(**kw)
        print("%s  planted: %s -> %s" % ("FAIL (good)" if got else "PASS (BAD)", what, got[:1]))
        ok = ok and bool(got)
    return ok


def main():
    if "--canfail" in sys.argv:
        ok = canfail()
        print("can-fail OK" if ok else "can-fail BROKEN: a planted fault passed")
        return 0 if ok else 1
    fails = check()
    for f in fails:
        print("FAIL", f)
    print("PASS selftest_flowworks_art_picks_1129" if not fails else "FAIL selftest_flowworks_art_picks_1129 (%d)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
