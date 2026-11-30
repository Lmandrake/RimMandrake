#!/usr/bin/env python3
"""Group 3 sheet (the concealed pit lid's tell) and group 4 sheet (the tossed flame)."""
import sys

import common as C
import g3_render as R

OPTS3 = [["A", "use option A"], ["B", "use option B"], ["C", "use option C"], ["D", "use option D"],
         ["redraw", "none of these: redraw it (say what in the note)"]]
OPTS4 = [["A", "use option A"], ["B", "use option B"], ["C", "use option C"],
         ["redraw", "none of these: redraw it (say what in the note)"]]


def g3():
    src = ("offline scene, three 5 x 6 cell patches side by side (vanilla Soil, Sand, grass on Soil), a covered 3 x 4 "
           "region in each, a vanilla human beside it; art_source/NextArt_2026-11-29/g3_render.py")
    lead = ("<p>Your walk 5, station 44: <i>\"Concealed pits should literally look like their surrounding ground cover "
            "(i.e. concealed) with only minor \"tells\" to show how it's different (such as tarp-like ragged edges all "
            "around the edge of the region). You shouldn't see all of this infrastructure at all.\"</i></p><p>The concealed "
            "lid is a new design, so this sheet offers options, not one answer. In every picture the covered region (3 x 4 "
            "cells) shows the ground's own terrain, the same as around it. The only art is the tell along its edge. Each "
            "option is shown over soil, sand and grass (left to right), with a vanilla human for scale. A judge that did "
            "not draw them (GPT) kept all four. Nothing is installed until you pick; the next FlowWorks version builds "
            "the lid.</p>")
    rows = {"RM_PitCover_PlankLattice": dict(
        refs=[(R.O3 / f"{n}.png", (15, 6), src) for n in
              ("pitlid_A_tarp_fringe", "pitlid_B_sunken_seam", "pitlid_C_brush_tufts", "pitlid_D_stake_cord")],
        prefill="B", why="judge pick: the best balance of concealment and a perimeter still seen at play zoom",
        context="The concealed pit's edge tell, four ways. A: a ragged, frayed tarp edge (your example; the boldest). "
                "B: a thin sunken seam with loose clods. C: a sparse line of dry camouflage brush. D: small stakes and a "
                "cord over a tucked tarp edge. The installed columns are today's plank lattice lid, which the new lid "
                "replaces.")}
    return C.make_sheet("flowworks_concealed_pit_tell", "FlowWorks concealed pit lid: the edge tell", lead, rows,
                        "A to D are the four ways to draw the tell, named by the letter in the file names.", OPTS3)


def g4():
    src = ("offline scene, 5 x 3 cells: a vanilla human (right) has tossed the burning object at the target ring (left); "
           "one frame of the flight, the object at the top of its arc; art_source/NextArt_2026-11-29/g3_render.py")
    lead = ("<p>Your walk 5, station 84: <i>\"We need to add an animation of \"tossing a flame\" as a small burning "
            "object trailing cinders/smoke rather than just having fire simply appear at the indicated spot.\"</i></p>"
            "<p>Two choices, one per row: the burning OBJECT (A, B or C, each shown with the same trail), and its TRAIL "
            "(A or B, each shown behind the same object). Each picture is one frame of the flight at true scale, with a "
            "vanilla human. A judge that did not draw them (GPT) kept all five. Nothing is installed until you pick.</p>")
    rows = {
        "Spark": dict(
            refs=[(R.O4 / f"{n}.png", (5, 3), src) for n in ("toss_A_rag_bundle", "toss_B_pitch_pot", "toss_C_brand")],
            prefill="A", why="judge pick: its compact burning mass reads most directly as a small tossed flame",
            context="The OBJECT a colonist tosses (the Toss a flame job, RM_TossFlame). The installed columns are vanilla's "
                    "Spark, the flying projectile that starts fires, shown for comparison; today the toss draws nothing "
                    "in flight. A: a bundle of oil-soaked rags tied with wire. "
                    "B: a small clay pot of burning pitch. C: a short burning brand with a cloth-wrapped tip. All three "
                    "are shown with trail B."),
        "Fire": dict(
            refs=[(R.O4 / f"{n}.png", (5, 3), src) for n in ("trail_A_cinders_smoke", "trail_B_smoke_ribbon")],
            prefill="B", why="judge pick (with object A): the dark smoke ribbon with embers",
            context="The TRAIL behind the tossed object, until it lands and lights the fire (the installed columns: "
                    "vanilla Fire, what appears at the spot today). A: a thin pale wisp with glowing cinders. B: a ribbon of dark smoke with "
                    "embers. Both are shown behind object A."),
    }
    return C.make_sheet("flowworks_tossed_flame", "FlowWorks tossed flame: the object and its trail", lead, rows,
                        "Pick one letter per row: the object row and the trail row are separate choices.", OPTS4)


if __name__ == "__main__":
    which = sys.argv[1:] or ["g3", "g4"]
    rc = 0
    for w in which:
        rc = rc or {"g3": g3, "g4": g4}[w]()
    sys.exit(rc)
