#!/usr/bin/env python3
"""Group 2 sheet: the east-west drawbridge's shores, and its four looks."""
import sys

import common as C
import g2_drawbridge as G

SZ = (9, 10)
SRC = ("offline scene, two 9 x 5 cell scenes: leaf LOWERED (top) over leaf RAISED (bottom); drawn by "
       "Drawbridge/frame_geometry.py, the C# frame math's copy; flat stand-in ground")
O = G.OPT
OPTS = [["A", "use the new picture(s) on this row"], ["ship", "keep what ships now"],
        ["redraw", "none of these: redraw it (say what in the note)"]]


def refs(*names):
    return [(O / f"{n}.png", SZ, SRC) for n in names]


def main():
    lead = ("<p>Your walk 5, station 31: <i>\"E/W drawbridge looks great, but it cannot change look yet.\"</i> / <i>\"the "
            "thin wooden planks are just flooring (so just let the player make flooring) and the larger planks don't seem "
            "to have any meaning at all, nor are they connected.\"</i> / <i>\"On the distant shore, the ground is shown as "
            "bare grey with photo-realistic pegs. Just the pegs should be shown\"</i>.</p><p>The thin planks were the "
            "threshold pad under the hinge square. The larger planks were the gate leaves, seen edge-on. The grey was the "
            "footing under the mooring pegs. With <b>clean shores</b>, all three are gone: the hinge frame, the winch, the "
            "leaf, the lines and the two pegs stand on your own ground. The leaf and its lowering are unchanged. Each "
            "picture shows the leaf lowered (top) and raised (bottom), with a vanilla human on the hinge bank. A judge that "
            "did not make them (GPT) kept every picture. Nothing is installed until you pick.</p>")
    rows = {
        "RM_DrawbridgeWinch_Timber": dict(
            refs=refs("drawbridge_Timber_now", "drawbridge_Timber_A_clean_shores"), prefill="A",
            why="judge pick: it answers your shore notes and keeps the drawbridge and winch you praised",
            context="The timber drawbridge you walked. _now: as it ships (pad, gate leaves, grey footing). A: clean shores "
                    "(the gate still closes the passage while the leaf is up; only its picture is gone)."),
        "RM_DrawbridgeWinch_Steel": dict(
            refs=refs("drawbridge_Scrapper_clean", "drawbridge_Industrial_clean", "drawbridge_Modern_clean",
                      "drawbridge_Futuristic_clean"), prefill="A",
            why="guess: these pictures are already installed, and only their wiring is owed; A accepts all four",
            context="The drawbridge in the four looks, with clean shores: the leaf, winch, frame and pegs of each look "
                    "(pictures installed since 2026-10-22, never drawn, because the material's picture outranks the "
                    "look). The steel looks haul with steel cable; Scrapper hauls with rope. You ruled that wooden "
                    "bridges need no looks, so these looks are for the steel drawbridge. A accepts all four looks "
                    "together; write in the note any look to redraw."),
    }
    return C.make_sheet("flowworks_drawbridge_shores_looks", "FlowWorks drawbridge: clean shores and four looks", lead,
                        rows, "A is the new picture(s) on the row; 'keep what ships now' is the _now picture.", OPTS)


if __name__ == "__main__":
    sys.exit(main())
