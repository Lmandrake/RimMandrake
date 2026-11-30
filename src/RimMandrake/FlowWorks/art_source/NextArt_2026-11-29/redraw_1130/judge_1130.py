"""The art judge of RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS: judge.py (GPT through gpt_consult.py, a
model that drew none of these pictures), against his words of about 5:22-5:35 AM PST 2026-11-30 and
design/RimMandrake/art_judge_brief.md. Verdicts: infrastructure/state/delegated/2026-11-30/flowworks_next_art_<group>.json.

    python3 redraw_1130/judge_1130.py steel | reels | reel_modern_redraw     (run from the folder above)
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NA = HERE.parent
sys.path.insert(0, str(NA))
import common as C  # noqa: E402

C.ITEM = "RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS"
import judge as J  # noqa: E402

J.OUTDIR = C.REPO / "infrastructure/state/delegated/2026-11-30"
OLD = NA / "redraw_his_notes"
FACTS = " Facts: art for the next FlowWorks version; nothing of this is installed; the owner looks at each offered picture."
STEEL_WORDS = ("Steel bridge: The chosen art is excellent. The railing is still not right. The southern railing on E/W "
               "bridges is now correctly shown to be over a crossing pawn, but the base of the railing should rest ON "
               "the bridge. Currently, it starts OFF the bridge and then extends upwards until it meets the bridge. It "
               "should start soundly on the southern edge of the bridge and then continue upwards/over the bridge to "
               "overlap it. So should the draw location of the Pawn. I cannot tell if this is an artifact of the art "
               "pre-render of whether this is impactful in the game itself. The futuristic bridge railings still do not "
               "show the correct depth relationship with the pawn. And the modern bridge is not shown and may need the "
               "same fix.")
REEL_WORDS = ("And we likely should re-examine the art of what the Reel looks like in full deployment: typically a Pipe "
              "will be installed into the Reel (draws beneath it's central base, so connection is invisible), allowing "
              "the hose to extend outwards from the reel to the deployed location. We should re-investigate the art for "
              "the other Reel styles to ensure it matches")
STEEL = [("Scrapper", "steel_Scrapper_A"), ("Industrial", "steel_Industrial_B"), ("Modern", "steel_Modern"),
         ("Futuristic", "steel_Futuristic_B")]


def steel():
    cands = [(t, f"{lk} steel bridge, the south railing's foot on the deck's south edge, the pawn's foot on the same row",
              [HERE / f"{t}_foot_on_deck.png", HERE / f"{t}_closeup.png"]) for lk, t in STEEL]
    refs = [(f"{lk} before this redraw (railings off above, on below): the south railing's foot below the deck",
             OLD / f"steel_{lk}_B_lean_over.png" if lk in ("Industrial", "Futuristic") else
             (OLD / "steel_Scrapper_A_lean_over.png" if lk == "Scrapper" else NA / "g1_options/steel_Modern_now.png"))
            for lk, _t in STEEL]
    refs.append(("the game today, Part 1 capture, railings on, a colonist on a Futuristic steel bridge (60 px a cell); "
                 "cyan line = the deck picture's south edge, red = the pawn's lowest row",
                 Path("/mnt/d/ClaudeWork/rimmandrake/showings/flowworks_art_sheets_20261130/part1_ingame/"
                      "Futuristic_rails_on_marked.png")))
    return J.judge("redraw_1130_steel", "the FlowWorks steel suspension bridge, east-west, each of the four looks: the "
                   "south railing's foot on the deck's south edge, rising over the deck and drawn over the pawn",
                   STEEL_WORDS, cands, refs,
                   "Each candidate: one E-W bridge scene, 6 x 5 cells at 128 px a cell, TOP railings off, BOTTOM railings "
                   "on, then a 2x close-up of the deck round the pawn (before this redraw above, this redraw below). "
                   "Changed from before: (1) the south railing band's lowest row is on the deck picture's south edge row "
                   "(measured from alpha: 0 px apart in every look; before, 26 to 29 px below at 256 px a cell), and the "
                   "band rises from there over the deck; it is drawn after the pawn and the cables; (2) the pawn is "
                   "raised so its lowest row is on the same row, as the game will draw it after a planned draw offset "
                   "(today's game draws it 0.15-0.2 cell lower, see the last reference). North railing, cables, towers "
                   "and deck are his picks unchanged; Modern keeps what ships. Judge per look: does the south railing "
                   "start ON the deck and overlap it, does it read as in front of the pawn (depth), and for Futuristic in "
                   "particular is the depth relationship with the pawn now visible." + FACTS, 128)


def reels(extra_cands=()):
    looks = ("Scrapper", "Industrial", "Modern", "Futuristic")
    cands = [(f"reel_{lk}_deployed", f"the {lk} hose reel fully deployed, composed from the art as it ships"
              + (" (Modern: his pick C, installed 2026-11-30)" if lk == "Modern" else ""),
              [HERE / f"reel_{lk}_deployed.png"]) for lk in looks] + list(extra_cands)
    return J.judge("redraw_1130_reels" if not extra_cands else "redraw_1130_reel_modern_redraw",
                   "the FlowWorks hose reel in full deployment, each look: a pipe installed into the reel, drawn beneath "
                   "its central base so the connection is invisible, and the hose paid out from the reel to the deployed "
                   "location", REEL_WORDS, cands, [],
                   "Each candidate: 8 x 3 cells at 128 px a cell on stand-in ground. The reel (its deployed picture, "
                   "drawSize 2.15 cells, facing west as drawn) stands on its cell; a pipe of the same look runs in from "
                   "the east edge to the reel's cell centre and is drawn FIRST (beneath the reel), as the game draws a "
                   "pipe under a building; the charged hose strand is laid from the reel's outlet coupling west for four "
                   "cells to a nozzle. KEEP means this look MATCHES his description: the pipe's end is hidden beneath the "
                   "reel's base (no pipe end or pipe seen passing through the reel's open frame), and the hose clearly "
                   "leaves the reel at its outlet. REDO means it does not match: say what shows. A mismatch that only a "
                   "different pipe draw position (code) could fix, say so in notes." + FACTS, 128)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "steel":
        steel()
    elif what == "reels":
        reels()
    elif what == "reel_modern_redraw":
        # the one check of the repair: try 1 (wide_base) was looked at by its maker and still showed the pipe under the
        # drum, so it is not offered; try 2 (back_panel) is judged here
        J.judge("redraw_1130_reel_modern_redraw", "REPAIR CHECK: the FlowWorks Modern hose reel (his pick C) in full "
                "deployment, redrawn so the pipe installed into the reel is hidden", REEL_WORDS,
                [("reel_Modern_deployed_back_panel", "the Modern deployed reel, an image edit of his pick C: a wide plinth "
                  "under the frame and a solid back panel between the flanges behind the drum; composed the same way",
                  [HERE / "reel_Modern_deployed_back_panel.png", HERE / "Reel_Deployed_Modern_back_panel.png"])],
                [("round 1 REDO: the Modern reel as installed (his pick C), composed the same way; the blue pipe shows "
                  "through the open frame beneath the drum", HERE / "reel_Modern_deployed.png"),
                 ("his pick C as installed, the deployed picture alone",
                  C.TEX / "RimMandrake/FlowWorks/Hose/Styles/Modern/Reel_Deployed.png")],
                "The candidate: 8 x 3 cells at 128 px a cell on stand-in ground; the reel's deployed picture (drawSize "
                "2.15 cells, west as drawn) on its cell; a Modern pipe from the east, drawn FIRST, ending at the reel's "
                "cell centre (as the game draws a pipe under a building); the charged tan hose from the outlet coupling "
                "west to a nozzle. KEEP when the pipe's end is hidden beneath the reel and the hose clearly leaves the "
                "outlet, AND the reel is still his pick C (tan hose, red flanges, bright metal, valve wheel, outlet) and "
                "reads as a hose reel with no flaw from the brief. REDO otherwise, with what shows." + FACTS, 128)
    else:
        print(__doc__)
