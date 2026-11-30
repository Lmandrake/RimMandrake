#!/usr/bin/env python3
"""The last group: other art FlowWorks needs, found by a scan of every FlowWorks def's texPath and uiIconPath against the
mod's own Textures (2026-11-29). 14 borrowed: tinted vanilla smoke (5 steam flecks), spatter, fire (2), the power cord
(Gimme Some Slack's, not FlowWorks), the gravel and the plume bubble (group 5), and the drawbridge gate, whose build-menu
icon is vanilla's plain door (Things/Building/Door/DoorSimple_MenuIcon) although the gate draws its own pictures
(Drawbridge/RM_DrawbridgeGate_*). This group draws the gate's menu icon from its own shipped gate picture.

    g12_extra.py gen | build | judge | sheet
"""
import json
import sys
from pathlib import Path

from PIL import Image

import common as C
import g9_11 as G

HERE = Path(__file__).resolve().parent
RAW, OPT = HERE / "g12_raw", HERE / "g12_options"
DB = C.TEX / "Things/Building/FlowWorks/Drawbridge"
ICON = ("Use $imagegen to edit. Image 1 is a closed drawbridge gate from a RimWorld mod. Draw a RimWorld build-menu icon of "
        "this same gate: the same design, materials and colours, seen from the RimWorld building camera (about 35 degrees "
        "above the ground), centred, filling most of a square image, readable at 64 px. Fully transparent background "
        "(real alpha channel), no text, no frame, no drawn outline. Square 1024x1024 image. ")
JOBS = {"gateicon_A_closed": (ICON + C.STYLE + "The two gate leaves closed in their timber frame.", [DB / "RM_DrawbridgeGate_Timber_Closed_south.png"]),
        "gateicon_B_ajar": (ICON + C.STYLE + "The two gate leaves standing half open in their timber frame.", [DB / "RM_DrawbridgeGate_Timber_Closed_south.png"])}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        C.codex_many(JOBS, RAW)
    elif cmd == "build":
        OPT.mkdir(exist_ok=True)
        for n in JOBS:
            G.conform(RAW / f"{n}.png", 256, 0.92).save(OPT / f"{n}.png")
        V = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core/DoorSimple_MenuIcon.png")
        if V.exists():
            Image.open(V).convert("RGBA").save(OPT / "gateicon_now_vanilla_door.png")
    elif cmd == "judge":
        import judge as J
        refs = [("the shipped gate picture the icon is drawn from", DB / "RM_DrawbridgeGate_Timber_Closed_south.png")]
        if (OPT / "gateicon_now_vanilla_door.png").exists():
            refs.append(("the icon today: vanilla's plain door", OPT / "gateicon_now_vanilla_door.png"))
        J.judge("g12_gateicon", "the build-menu icon of the FlowWorks drawbridge gate (RM_DrawbridgeGate)",
                "(no words of his on the icon; the gate's own pictures were judged in game 2026-10-22; today its icon is "
                "vanilla's plain door)",
                [(n, "a new 256 px menu icon", [OPT / f"{n}.png"]) for n in JOBS], refs,
                "A menu draws the icon at about 64 px. Facts: new art for the next FlowWorks version; nothing installed.",
                ppc=256)
    elif cmd == "sheet":
        keep = [n for n in JOBS if n not in sys.argv[2:]]
        sys.exit(C.make_sheet(
            "flowworks_gate_menu_icon", "FlowWorks: the drawbridge gate menu icon",
            "<p>Found while reading the FlowWorks defs for this art pass: the drawbridge gate's build-menu icon is "
            "vanilla's plain door, although the gate draws its own pictures. New icons drawn from the gate's own picture. "
            "A judge that did not draw them (GPT) checked each one. Nothing is installed until you pick; the installed "
            "column is vanilla's door.</p>",
            {"RM_DrawbridgeGate": dict(refs=[(OPT / f"{n}.png", (1, 1), "a 256 px menu icon (UI: no world size)")
                                             for n in keep], prefill="A", why="judge pick",
                                       context="The gate's menu icon. A: the gate closed in its frame. B: the gate "
                                               "half open.")},
            "A or B is a new icon; 'keep what ships now' keeps vanilla's door icon.",
            [["A", "use option A"], ["B", "use option B"], ["ship", "keep what ships now"],
             ["redraw", "none of these: redraw it (say what in the note)"]]))
    else:
        print(__doc__)
