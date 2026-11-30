#!/usr/bin/env python3
"""Group 5 sheet (the four placeholder arts) and group 6 sheet (the tank fill gauge)."""
import sys

import common as C
import g5_placeholders as P5
import g6_tank_gauge as P6

OPTS = [["A", "use option A"], ["B", "use option B"], ["ship", "keep what ships now"],
        ["redraw", "none of these: redraw it (say what in the note)"]]


def g5():
    O = P5.OPT
    lead = ("<p>The four placeholder or borrowed arts of the FlowWorks 0.2.0 ticket "
            "RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO: the gravel pile (today vanilla rubble), the "
            "sunk geyser's plume bubble (today Biotech's vat bubble), the Modern hose reel's paid-out hose (beige behind "
            "a red drum), and the icons of every four-looks menu. One row per art. A judge that did not draw them (GPT) "
            "kept every option shown; plume bubble B was refused (it read as splashes, not bubbles) and is not offered. "
            "Nothing is installed until you pick.</p>")
    rows = {
        "RM_Gravel": dict(refs=[(O / "gravel_A.png", (1, 1), "the gravel stack picture, one cell"),
                                (O / "gravel_B.png", (1, 1), "the gravel stack picture, one cell")],
                          prefill="A", why="judge pick: its spread of angular fragments reads most clearly as crushed rock",
                          context="The gravel item dug from pits. Today it borrows vanilla's rubble picture. A: a heap of "
                                  "angular grey chips with larger shards. B: a low pile of broken stone and darker rock."),
        "RM_Fleck_LiquidBubble": dict(refs=[(O / "bubble_A_in_pool.png", (3, 2), "bubbles at their fleck size (0.18 cell) "
                                             "in a 3 x 2 cell pool, flat stand-in water")],
                                      prefill="A", why="judge KEEP; the only option left (B refused)",
                                      context="The bubbles a sunk geyser sends up. Today they borrow Biotech's vat bubble. "
                                              "A: a clear hot-water bubble with a bright highlight and a pale rim. "
                                              "(B, a bursting bubble, was refused by the judge: it read as splashes.)"),
        "RM_HoseReel_Modern": dict(refs=[(O / f"reeltail_{k}.png", (6, 2), "the Modern reel and 4 cells of its paid-out "
                                          "hose, stand-in ground") for k in ("now", "A", "B")],
                                   prefill="A", why="judge pick: matches the drum and reads at play zoom",
                                   context="The Modern hose reel: its drum is a red firehose; the hose it lays out is "
                                           "beige (reeltail_now). A: the laid hose in the drum's red. B: a sun-faded red."),
        "RM_UniversalPipe": dict(refs=[(O / f"icons_{k}_set.png", (4.5, 1), "four 128 px menu icons, left to right "
                                        "Scrapper, Industrial, Modern, Futuristic (UI: no world size)") for k in ("A", "B")],
                                 prefill="B", why="judge pick: one round format makes a unified set; each look still differs",
                                 context="The look icons of every four-looks menu (FlowWorks and Gimme Some Slack): today "
                                         "each menu shows each look's own thing. A: emblems (scrap plate, hazard gear, "
                                         "blue pipe elbow, white hexagon with a cyan line). B: round badges (riveted "
                                         "scrap disc, hazard ring, brushed aluminium with blue enamel, white disc with "
                                         "a cyan ring). The installed columns above are the pipe's own pictures."),
    }
    return C.make_sheet("flowworks_placeholder_arts", "FlowWorks: four placeholder arts redrawn", lead, rows,
                        "A and B are the new pictures on each row, named by the letter in their file names.", OPTS)


def g6():
    O = P6.OPT
    lead = ("<p>His words, 2026-11-23: <i>\"Tanks SHOULD have a clear indicator on the side showing how full they are and "
            "what color the liquid is. ... it is also a must.\"</i> and <i>\"No, the indicator would be vertical actually, "
            "so you feel like you're peeking in to see actual liquid inside.\"</i></p><p>One row per tank look; each "
            "picture shows the tank you picked twice: water at 70 percent (left) and fuel at 30 percent (right). A: an inset "
            "vertical window in the shell. B: an external sight-glass tube on two valve blocks. The game would draw the "
            "liquid at its real level and colour. The churn while filling and the live graph on the Futuristic tank are "
            "design ideas, not pictures, so they are not on this sheet. A judge that did not draw them (GPT) kept all "
            "eight. Nothing is installed until you pick.</p>")
    rows = {}
    for look in P6.LOOKS:
        rows[f"RM_LiquidTank_{look}"] = dict(
            refs=[(O / f"tank_{look}_{k}.png", (4, 2), "two 2x2 tanks side by side: water 70 percent, fuel 30 percent")
                  for k in ("now", "A", "B")],
            prefill="A", why="judge pick: the wider window reads level and colour most clearly at play zoom",
            context=f"The {look} liquid tank. _now: as it ships, no gauge. A: an inset window. B: a sight-glass tube.")
    return C.make_sheet("flowworks_tank_fill_gauge", "FlowWorks tanks: the fill gauge on the side", lead, rows,
                        "A and B are the two gauge forms; 'keep what ships now' is the tank with no gauge.", OPTS)


if __name__ == "__main__":
    which = sys.argv[1:] or ["g5", "g6"]
    rc = 0
    for w in which:
        rc = rc or {"g5": g5, "g6": g6}[w]()
    sys.exit(rc)
