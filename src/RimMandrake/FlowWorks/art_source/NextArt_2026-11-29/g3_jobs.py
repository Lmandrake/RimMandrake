"""Group 3 (the concealed pit lid) and group 4 (the tossed flame): the Codex drawing jobs.

Group 3, his words at station 44: "Concealed pits should literally look like their surrounding ground cover (i.e.
concealed) with only minor "tells" to show how it's different (such as tarp-like ragged edges all around the edge of the
region). You shouldn't see all of this infrastructure at all." The lid's face is the ground's own terrain (the game draws
it); the art is the TELL at the region's edge: one straight edge strip per option, laid along every border cell edge.

Group 4, his words at station 84: "We need to add an animation of "tossing a flame" as a small burning object trailing
cinders/smoke rather than just having fire simply appear at the indicated spot."
"""
import sys

import common as C

EDGE = ("A seamless straight horizontal border strip for a RimWorld top-down game, seen from directly above: it lies flat "
        "on the ground along the edge of a hidden covered pit. The strip fills the full image width edge to edge and only "
        "the middle quarter of the image height, and tiles left to right. Fully transparent background (real alpha "
        "channel) everywhere outside the strip; no ground, no text. Wide 4:1 image. Subtle and low-contrast: a minor tell "
        "that a careful eye notices. ")
G3 = {
    "tell_A_tarp_fringe": EDGE + C.STYLE + "The ragged, frayed edge of a dusty sand-coloured canvas tarp: torn fringe "
                          "threads and small tatters along one long side, a few folds, dust on top.",
    "tell_B_sunken_seam": EDGE + C.STYLE + "A thin slightly sunken seam in the ground: a narrow crumbly crack line with "
                          "small loose clods, a faint darker shadow line, two or three tiny twigs.",
    "tell_C_brush_tufts": EDGE + C.STYLE + "A loose line of dry camouflage brush laid along the edge: tufts of dry straw, "
                          "small twigs and a few dead leaves, irregular and sparse, earthy colours.",
    "tell_D_stake_cord": EDGE + C.STYLE + "Small dark wooden tent stakes at even intervals with a thin taut cord running "
                         "between them, a narrow strip of dusty tarp edge tucked under the cord.",
}

OBJ = ("A single small game sprite for a RimWorld top-down game, seen from above at the RimWorld camera angle, centred, "
       "filling the middle half of a square image. Fully transparent background (real alpha channel), no ground, no "
       "shadow, no text. Square 1024x1024 image. ")
TRAIL = ("A horizontal trail effect sprite for a RimWorld top-down game: it fills the full image width and the middle "
         "third of the height, bright and dense at the RIGHT end and fading to nothing at the LEFT end. Fully transparent "
         "background (real alpha channel), no object, no ground, no text. Wide 4:1 image. ")
G4 = {
    "flame_A_rag_bundle": OBJ + C.STYLE + "A burning bundle of oil-soaked rags tied with wire, small bright orange-yellow "
                          "flames licking up from it, glowing embers in the folds.",
    "flame_B_pitch_pot": OBJ + C.STYLE + "A small clay pot of burning pitch with a rope handle, flames and dark sooty smoke "
                         "rising from its mouth, orange glow on the rim.",
    "flame_C_brand": OBJ + C.STYLE + "A short burning stick brand, its tip wrapped in cloth and blazing with orange-yellow "
                     "flame, the far end bare charred wood.",
    "trail_A_cinders_smoke": TRAIL + C.STYLE + "A trail of small glowing orange cinders and sparks scattered along a thin "
                             "wisp of grey smoke.",
    "trail_B_smoke_ribbon": TRAIL + C.STYLE + "A soft ribbon of dark grey smoke with a few bright embers in it, curling "
                            "slightly.",
}

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    jobs = {}
    if which in ("g3", "both"):
        jobs.update(G3)
    if which in ("g4", "both"):
        jobs.update(G4)
    C.codex_many(jobs, C.HERE / "g34_raw", workers=9)
