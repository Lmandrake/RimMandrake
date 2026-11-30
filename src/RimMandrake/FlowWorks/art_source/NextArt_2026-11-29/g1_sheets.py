#!/usr/bin/env python3
"""Group 1 sheets: the steel bridge in the four looks, and the heavy bridge in the four looks (one sheet each)."""
import sys

import common as C
import g1_bridges as B

SZ = (6, 10)
SRC = ("offline scene, two 6 x 5 cell scenes: railings OFF (top) over railings ON (bottom); drawn by "
       "JettyBridgeRedesign/gen_render.py, the renderer of his 2026-11-22 bridge picks")
O = B.OPT


def refs(*names):
    return [(O / f"{n}.png", SZ, SRC) for n in names]


def steel():
    lead = ("<p>Your walk 5, station 52: <i>\"Steel bridge railings on looks stupid: they are like wooden railroad ties "
            "on a steel bridge, they should be a steel fence, save for heavy bridge. The chains in the air for the steel "
            "bridge are ridiculously large (each link is huge), should just be steel cabling. Industrial cabling also is "
            "ridiculously large. Modern look seems reasonable. Futuristic should have even thinner lines and seem sleek, "
            "elegant, almost spider-web-like.\"</i></p><p>One row per look. Each picture is one bridge over a pit, railings "
            "off above and on below, a vanilla human on the deck. The <b>_now</b> picture is what ships. "
            "A and B are new: a steel-fence railing and thin steel cable. Towers, deck and anchors are the shipped art. "
            "A judge that did not draw them (GPT) kept every option shown. In round 1 it sent the four Scrapper and "
            "Industrial options back, because the rear hangers stopped short of the deck. Now they land on the deck "
            "rail. Each row is prefilled with a guess only. Nothing is installed until you pick; the next FlowWorks "
            "version takes the pick.</p>")
    rows = {
        "RM_SuspensionDeck_Steel_Scrapper": dict(
            refs=refs("steel_Scrapper_now", "steel_Scrapper_A", "steel_Scrapper_B"), prefill="B",
            why="guess: the mesh panels read as a fence most clearly at play zoom (judge: B 'fits the patched, weathered bridge')",
            context="Scrapper steel bridge. A: a railing of welded scrap pipe (grey steel, rust patches, bolted repair "
                    "clamps). B: a railing of angle-iron posts and expanded-metal mesh panels. Both: the chain links "
                    "become a thin, rust-flecked steel wire rope (about a third as thick)."),
        "RM_SuspensionDeck_Steel_Industrial": dict(
            refs=refs("steel_Industrial_now", "steel_Industrial_A", "steel_Industrial_B"), prefill="B",
            why="judge pick: its steel fence reads most clearly at play zoom",
            context="Industrial steel bridge. A: square slate-grey posts with hazard bands, a handrail, a mid rail and a "
                    "kick plate. B: gunmetal posts with welded bar-mesh panels and a safety-yellow top rail. Both: the "
                    "thick black rope becomes a thin black steel cable (about 40 percent as thick)."),
        "RM_SuspensionDeck_Steel_Modern": dict(
            refs=refs("steel_Modern_now"), prefill="ship",
            why="you said the Modern look seems reasonable; nothing new is offered",
            context="Modern steel bridge, as it ships: shown so all four looks sit on one sheet. No new option."),
        "RM_SuspensionDeck_Steel_Futuristic": dict(
            refs=refs("steel_Futuristic_now", "steel_Futuristic_A", "steel_Futuristic_B"), prefill="A",
            why="judge pick: delicate cables and a restrained railing, clear at play zoom; B is the literal spider web",
            context="Futuristic steel bridge. A: every cable about a third as thick, slim posts, a railing of hair-thin "
                    "white rods with a cyan light line. B: the same hair-thin cables plus stays fanned from each tower "
                    "top across the span, a web; a railing of fine criss-cross cables between slim graphite posts."),
    }
    return C.make_sheet("flowworks_steel_bridge_four_looks", "FlowWorks steel bridge, four looks: railings and cables",
                        lead, rows, "A and B are the new pictures on this row; 'keep what ships now' is the _now picture.")


def heavy():
    lead = ("<p>Your walk 5, station 52, on the heavy bridge: the railings should be a steel fence <i>\"save for heavy "
            "bridge\"</i>, so the heavy bridge keeps its railings. The chain and the thick Industrial cable are the same "
            "as on the steel bridge, so they thin here too.</p><p>One row per look. Each picture is one bridge over a "
            "pit, railings off above and on below, a vanilla human on the deck. The <b>_now</b> picture "
            "is what ships. Option A changes only the cable. Heavy Modern and heavy Futuristic ship as a plain deck "
            "with no towers and no cables. They are shown for review, and no new picture is offered for them. Pick "
            "'redraw' to have them drawn with towers like the Scrapper and Industrial heavy bridges. A judge that did "
            "not draw the options (GPT) kept each option. Nothing is installed until you pick.</p>")
    rows = {
        "RM_SuspensionDeck_Heavy_Scrapper": dict(
            refs=refs("heavy_Scrapper_now", "heavy_Scrapper_A"), prefill="A",
            why="the chain links are what you called ridiculously large; A keeps everything else",
            context="Scrapper heavy bridge. A: its own railing kept; the chain becomes a thin steel wire rope."),
        "RM_SuspensionDeck_Heavy_Industrial": dict(
            refs=refs("heavy_Industrial_now", "heavy_Industrial_A"), prefill="A",
            why="judge pick: the thinner cables stay clear at play zoom and the heavy structure is kept",
            context="Industrial heavy bridge. A: its own railing kept; the thick black rope becomes a thinner black "
                    "steel cable (half as thick)."),
        "RM_SuspensionDeck_Heavy_Modern": dict(
            refs=refs("heavy_Modern_now"), prefill="ship",
            why="no fault named; shown for review",
            context="Modern heavy bridge, as it ships: a plain truss deck, no towers, no cables."),
        "RM_SuspensionDeck_Heavy_Futuristic": dict(
            refs=refs("heavy_Futuristic_now"), prefill="ship",
            why="no fault named; shown for review",
            context="Futuristic heavy bridge, as it ships: a plain truss deck, no towers, no cables."),
    }
    return C.make_sheet("flowworks_heavy_bridge_four_looks", "FlowWorks heavy bridge, four looks: cables, railings kept",
                        lead, rows, "A is the new picture on this row; 'keep what ships now' is the _now picture.")


if __name__ == "__main__":
    which = sys.argv[1:] or ["steel", "heavy"]
    rc = 0
    for w in which:
        rc = rc or {"steel": steel, "heavy": heavy}[w]()
    sys.exit(rc)
