"""Codex $imagegen edit of the Modern deployed reel (his pick C, installed 2026-11-30): a wide base plate under the reel,
so a pipe that ends at the reel's cell centre is hidden under it (Part 4 of
RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS). Run from the folder above: python3 redraw_1130/gen_reel_modern.py"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common as C  # noqa: E402
C.ITEM = "RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS"
SRC = C.TEX / "RimMandrake/FlowWorks/Hose/Styles/Modern/Reel_Deployed.png"
PROMPT = ("Edit this RimWorld game sprite of a fire-hose reel, seen from the front and a little above, outlet on the left. "
          "Keep everything above the stand exactly as drawn, at the same size and the same place in the image: the drum "
          "with its few turns of tan fabric hose, the two red flanges, the bright metal frame, the valve wheel on the "
          "right and the bent outlet pipe with its coupling on the left. Change only the stand: replace the single thin "
          "pedestal post and its small foot plate with one low, wide, solid base plinth of bright brushed metal under the "
          "whole reel, as wide as the frame between the two flanges plus a little, its top edge just under the bottom "
          "rail of the frame, filling the space under the drum down to where the old foot plate ended, with four small "
          "bolts and a faint red stripe along its front. The outlet pipe and coupling on the left stay in front of the "
          "plinth. Same painterly-realistic style, soft overhead light, no outline. Fully transparent background (real "
          "alpha), no ground, no shadow outside the object, no text.")
# Try 1 (reel_Modern_wide_base.png) put a plinth under the frame, but the pipe meets the reel at the cell centre, the open
# space between the drum and the frame's bottom rail, and still showed there. Try 2 closes that space from behind.
PROMPT2 = ("Edit this RimWorld game sprite of a fire-hose reel, seen from the front and a little above, outlet on the "
           "left. Keep everything exactly as drawn, at the same size and the same place: the drum with its tan fabric "
           "hose, the two red flanges, the bright metal frame and bottom rail, the valve wheel on the right, the bent "
           "outlet pipe with its coupling on the left, and the wide metal plinth at the bottom. Change only this: close "
           "the open gaps of the frame BEHIND the drum with one solid back panel of brushed bright metal that fills the "
           "whole space between the two red flanges from the top of the drum down to the plinth, so that nothing behind "
           "the reel can be seen through the frame anywhere between the flanges, including the gap under the drum and "
           "above the bottom rail. The drum and its hose stay in front of the panel. Same painterly-realistic style, soft "
           "overhead light, no outline. Fully transparent background (real alpha), no ground, no shadow outside the "
           "object, no text.")
if __name__ == "__main__":
    if sys.argv[1:] == ["2"]:
        print(C.codex_one(HERE / "raw" / "reel_Modern_back_panel.png", PROMPT2, [HERE / "raw" / "reel_Modern_wide_base.png"]))
    else:
        print(C.codex_one(HERE / "raw" / "reel_Modern_wide_base.png", PROMPT, [SRC]))
