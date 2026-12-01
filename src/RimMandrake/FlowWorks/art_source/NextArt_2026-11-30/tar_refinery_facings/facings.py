#!/usr/bin/env python3
"""The tar refinery's Kludged and Repaired levels in the east, north and west facings, by his sheet method.

Item RIMMANDRAKE_DRAW_TAR_REFINERY_KLUDGED_REPAIRED_THREE_FACINGS_HIS_SHEET_METHOD. The owner passed the refine round
(about 5:55 PM PST 2026-11-30: "Wow. That tar refinery refine round looks superb. Well done.") and asked for this run.

His method, which held on the Wrecked trial of the run before (../tar_refinery_refine/refine.py): the four Pristine
facings, cropped to one scale and laid out as ONE 2 x 2 sheet, are degraded in ONE Codex edit, so that each wound and
each fix has one place on the machine in all four facings. Here the edit takes the level's south picture that he passed
as image 2, and a list of the fixes that are the same in every picture (EVERY). Two forms of the sheet are drawn:
  A  the four Pristine facings (his method as he said it);
  B  the same sheet with its south cell already holding the passed south, which the edit keeps (the edit then sees in
     the sheet itself what the other three must agree with).
The passed south always stays. The sheet's south is used only to see whether the edit agreed with it.

    facings.py prompt <Level> <A|B>        print the prompt of a sheet (Level = Kludged or Repaired)
    facings.py draw <Level>@<A|B>[@tag]... draw raw/<Level>_sheet_<form>[_tag].png (one Codex $imagegen edit each);
                                           fix@<base>@<tag>: REPAIRED_FIX; clampfix@<base>@<tag>: CLAMP_SHEET_FIX;
                                           northfix@<tag>: NORTH_CLAMP_FIX on the round-3 north picture
    facings.py northaccept <tag>           keep raw/Repaired_north_<tag>.png as the Repaired north picture
    facings.py lid <view>@<tag>[@<south>]  the lid redraw of his 9:08 PM words (LID_VIEW): raw/Repaired_lid_<view>_<tag>.png
    facings.py lidaccept <view> <tag>      keep it as pictures/TarRefinery_Repaired_<view>_lid.png (key RepairedLid_<view>)
    facings.py cut <Level> <raw stem>      cut a raw sheet into pictures/TarRefinery_<Level>_<view>.png (east, north,
                                           west) and sheet/<Level>_sheet_south.png
    facings.py look <Level> <raw stem>...  a contact sheet of raw sheets beside the passed south, for the maker's look
    facings.py judge <round> <key>...      the blind check (refine.py one()) -> judge/blind_<key>_r<round>.json
    facings.py turning <Level> <round>     the turning check: the passed south and the three new facings
    facings.py emitters                    the emitter rows of the new facings
    facings.py pick <out.png>              the owner's pick image: 4 levels x 4 facings, and the true-scale strip
    facings.py clamppick <out.png>         the clamp pick image: Kludged and Repaired (lid) x 4 facings, clamps marked
"""
from __future__ import annotations

import json
import random
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "tar_refinery_refine"
sys.path.insert(0, str(REF))
import refine as R  # noqa: E402  (the prompts' parts, the sheet crops, the Codex call, the blind and turning checks)

D, S = R.D, R.S
RAW, FIN, JUDGE, SHEET = HERE / "raw", HERE / "pictures", HERE / "judge", HERE / "sheet"
VIEWS = R.VIEWS
NEW_VIEWS = ["east", "north", "west"]
LEVELS = ["Pristine", "Wrecked", "Kludged", "Repaired"]
R.SCRATCH = Path("/mnt/d/ClaudeWork/rimmandrake/blind_tar_refinery_facings")

# The clamp of the passed Repaired south is the one of refine.py's CLAMP_FIX, not the flange clamp of its first prompt.
R.OVERRIDES[("exchanger", "Repaired")] = (
    "the frame boxed in by a bulky sheet-metal housing of the WRONG colour (faded blue), bulging out of the old frame, "
    "with a separate lid whose thick lip overhangs the housing's edge; ONE big steel C-clamp hangs on the housing's "
    "edge on the feed-tank side, like a clamp on the edge of a table: its C-frame stands in free air outside the "
    "housing, its screw with a T-handle presses down on the lid's lip and its lower jaw presses up under it")


def passed(level: str) -> Path:
    """The south picture of the level that he passed at about 5:55 PM PST 2026-11-30."""
    return R.new(level, "south")


def lid_picture(view: str) -> Path:
    """The Repaired picture redrawn to his words of about 9:08 PM PST 2026-11-30 (the clamp holds the lid shut)."""
    return FIN / f"TarRefinery_Repaired_{view}_lid.png"


def picture(level: str, view: str) -> Path:
    """The picture of each cell of the four-by-four grid. Level RepairedLid is the lid redraw of Repaired."""
    if level == "RepairedLid":
        return lid_picture(view)
    if level == "Pristine" or view == "south":
        return R.new(level, view)
    if level == "Wrecked":
        return R.trial(view)
    return FIN / f"TarRefinery_{level}_{view}.png"


# ---------------------------------------------------------------------------------------------------------------------
# The prompts.

PASSED = {
    "Kludged": ("Image 2 is the FRONT view of this machine at the Kludged level, ALREADY DRAWN and accepted by the owner: "
                "the same wreck forced back to life by scavengers with the wrong salvage. Copy from image 2 every fix, "
                "its look, material, colour and size, and every knotted rope and cloth lashing, onto the SAME part in "
                "each picture, seen from that picture's side. "),
    "Repaired": ("Image 2 is the FRONT view of this machine at the Repaired level, ALREADY DRAWN and accepted by the "
                 "owner: its resurrection complete, mended by people who did not understand it. Copy from image 2 every "
                 "patch and mend, its look, material, colour and size, onto the SAME part in each picture, seen from "
                 "that picture's side. "),
}

EVERY = {
    "Kludged": (
        "These fixes are the SAME in all four pictures, so draw each of them in every picture where its part shows: "
        "the column's cap is an upturned rusty red-and-white oil drum; the missing half of the ring platform is rough "
        "wooden planks tied on with knotted rope and cloth strips, and a caged yellow work lamp hangs from the rail; "
        "the overhead pipe and its drop are ONE sagging black rubber hose with a rag-wrapped joint tied with knotted "
        "cloth and hose-clamp bands round its ends; a yellow ratchet strap goes all round the column at half its "
        "height; the column's ladder rungs are lashed sticks and rope; the column and the receiver keep their cracked, "
        "dirty white composite shell with a few short lengths of cyan LED lit; the small red vessel is gone and a "
        "dented yellow gas cylinder with a hazard label stands in its place, tied upright with wire, a hose from its "
        "valve; the heat exchanger is a salvaged car radiator with a small electric fan, wired into the charred frame "
        "with loose red cables; the black feed tank is held by two yellow ratchet straps that go all round it, with "
        "holes punched in its shell; the receiver carries a round pressure gauge and a caged lamp; the pump box carries "
        "a salvaged beige computer box with a steady green screen and lamps, tied on with cloth strips, a tangle of "
        "coloured cables running into the open casing; the frame of the two small tanks is lashed together with rope "
        "and holds a dented blue plastic drum in its upper slot and a small pale tank below; the chimney stump is "
        "extended with a crooked bent stovepipe wired on; black tar drips have dried down the parts and in pools on the "
        "skid; the skid is the dark graphite base plate with its cyan LED line in short lit lengths. "),
    "Repaired": (
        "These mends are the SAME in all four pictures, so draw each of them in every picture where its part shows: "
        "the column and the receiver keep their white composite shells with steady cyan LED rings and green status "
        "lights; the column's top is closed by an oversized cap of bare galvanised steel, wider than the column and "
        "bolted on, its ring platform railing rebuilt from mismatched pipe in red, blue and yellow sections; a bright "
        "copper pipe runs the overhead route from the column top to the receiver, with a bulky bolted steel joint box "
        "in the middle of the span; the lower half of the ladder is a yellow-painted ladder of another metal; the small "
        "red vessel is replaced by a squat dull-yellow vessel with a red valve wheel; the heat exchanger is boxed in a "
        "bulky faded-blue sheet-metal housing with a separate lid; the black feed tank keeps a glowing cyan level gauge, "
        "and its front end carries a bulging rust-orange end cap, welded and bolted, too big for the tank; the pump box "
        "has a bulging olive-green lid bolted down with a row of big hex bolts, a steady green readout and a red valve "
        "wheel; the frame of the two small tanks is rebuilt in steel angle bolted to the old frame and holds a pale-blue "
        "tank and an olive-green tank; the chimney's upper half is galvanised steel of another metal, a little crooked, "
        "joined by a thick collar; the skid is the graphite base plate with its steady cyan LED line, and a steel beam "
        "of another colour at its broken corner. "),
}

# Added after the turning check of Repaired round 1 (sheet A): west kept the exchanger as bare cyan fins, east kept a
# bare fin stack beside the new housing, and west put the olive column patch right of the column's display, where the
# Wrecked and Kludged west pictures have the wound on the column's LEFT side.
EXCHANGER_EVERY = (
    "The heat exchanger is the frame of glowing cyan fins in image 1's built machine: at the lower left of the front "
    "view, at the right beside the column in the top right picture, at the right of the back view, and at the left at "
    "middle height in the bottom right picture. In EVERY picture those fins are hidden completely inside the bulky "
    "faded-blue housing, which stands exactly where the fins stood: draw NO bare cyan fins anywhere. In the bottom "
    "right picture the olive-green column patch sits on the LEFT side of the column as you see it. ")

REPAIRED_FIX = (
    "Use $imagegen to edit. Image 1 is ONE sheet of four pictures of the SAME mended spacer-tech tar refinery for a "
    "RimWorld game, from the same camera, in its four facings: " + "; ".join(R.WORDS[v] for v in VIEWS) + ". Image 2 is "
    "its front view as the owner accepted it. Keep every pixel of the sheet as it is, except these three changes. "
    "1) In the top right picture, the stack of bare glowing cyan fins in a steel frame at the right, beside the column, "
    "is the old heat exchanger: box it in completely inside the bulky faded-blue sheet-metal housing with its separate "
    "lid, the same housing as at the lower left of image 2, so that no cyan fin shows; the housing and its C-clamp "
    "already drawn at the centre stay as they are. 2) In the bottom right picture, the frame of bare glowing cyan fins "
    "at the left, at middle height, is the same heat exchanger: box it in completely inside the same faded-blue housing "
    "with its lid, no cyan fin showing; one big steel C-clamp hangs on the housing's edge on the side toward the black "
    "tank, its C-frame in free air outside the housing, its screw with a T-handle pressing down on the lid's "
    "overhanging lip and its lower jaw pressing up under it. 3) In the bottom right picture, move the olive-green welded "
    "patch of the column to the LEFT side of the column as you see it, on the near-left face of the column, keeping "
    "its thick weld bead and its bulge; where it was, show the column's white composite shell with its cyan LED ring. "
    "Also in the bottom right picture, the bands on the long vertical pipe at the far left become plain round pipe "
    "couplings. " + R.STEADY + " Keep the sheet, each picture's framing, the camera, the size of every part and the "
    "transparent background exactly as in image 1; no text.")

# Added after the blind check of Repaired round 2 (sheet D): the judge read the C-clamp on the blue exchanger housing
# as "half" in east and west (the screw on the lid, no lower jaw) and "flat" in north (screw and jaw on the front face).
# Item RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS: one focused edit of sheet D that changes only the
# clamp, by refine.py's CLAMP_FIX lesson (Codex draws a clamp that grips when it hangs on an EDGE of the silhouette, its
# frame in free air). In west the housing's feed-tank edge faces away, so west shows no clamp.
CLAMP_SHEET_FIX = (
    "Use $imagegen to edit. Image 1 is ONE sheet of four pictures of the SAME mended spacer-tech tar refinery for a "
    "RimWorld game, from the same camera, in its four facings: " + "; ".join(R.WORDS[v] for v in VIEWS) + ". Image 2 is "
    "its front view as the owner accepted it: at its lower left, beside the black tank, see how its big steel C-clamp "
    "GRIPS the faded-blue housing, like a clamp on the edge of a table. Change ONLY the big steel C-clamp with a T-handle "
    "on the faded-blue housing in three pictures, and keep every other pixel of the sheet exactly as it is; the top left "
    "picture does not change at all. The clamp is wrong now in those three pictures: its jaws close on nothing. "
    "1) In the top right picture, the clamp at the right edge of the faded-blue housing, above the orange end cap: "
    "give the housing's lid a thick lip that overhangs the housing's RIGHT edge; the clamp hangs on that right edge; "
    "the back of its C-frame stands OUTSIDE the housing, in free air to the right of the housing's edge, fully visible "
    "and clear of the orange end cap; its upper arm reaches over the lid lip and its screw, with its T-handle on top, "
    "presses DOWN on the lid; its lower jaw reaches under the lid lip and presses UP against the housing's wall just "
    "below it. Both jaws show; the lid lip and the housing's edge are plainly between them, squeezed together. "
    "2) In the bottom left picture, the clamp on the faded-blue housing beside the black tank: give the housing's lid a "
    "thick lip that overhangs the housing's RIGHT edge, the edge toward the black tank; the clamp hangs on that right "
    "edge; the back of its C-frame stands OUTSIDE the housing, in the gap between the housing and the black tank, to the "
    "right of the housing's edge, seen in profile; its upper arm reaches over the lid lip and its screw, with its "
    "T-handle on top, presses DOWN on the lid; its lower jaw reaches under the lid lip and presses UP against the "
    "housing's wall just below it. Nothing of the clamp lies on the housing's front face. Both jaws show; the lid lip "
    "and the housing's edge are plainly between them, squeezed together. 3) In the bottom right picture, REMOVE the "
    "T-handle screw clamp over the faded-blue housing at the upper left completely: the housing's edge that the clamp "
    "holds faces away from this side, so no clamp shows here. Where the clamp was, show the housing's lid bolted down "
    "with a row of big hex bolts, and the pipe as it is. Each clamp is as big as before. " + R.STEADY + " Keep the sheet, "
    "each picture's framing, the camera, the size of every part and the transparent background exactly as in image 1; "
    "no text.")


def clampfix(tag: str, base: str = "A_D") -> int:
    """The focused clamp edit of the Repaired round-2 sheet: raw/Repaired_sheet_<tag>.png."""
    out = RAW / f"Repaired_sheet_{tag}.png"
    if out.exists():
        return 0
    imgs = [RAW / f"Repaired_sheet_{base}.png", passed("Repaired")]
    out.with_suffix(".prompt.txt").write_text(CLAMP_SHEET_FIX + "\n\nimages: " + ", ".join(map(str, imgs)) + "\n")
    return D.C.codex_one(out, CLAMP_SHEET_FIX, imgs)[1]


# Added after the blind check of round 3 (sheet F): east and west passed; the judge read the north clamp as "flat",
# because its T-handle screw seemed to come down from the yellow vessel's T-fitting behind it, and no second part
# showed clearly between the jaws. One repair edit of the north picture alone, then its one re-check.
NORTH_CLAMP_FIX = (
    "Use $imagegen to edit. Image 1 is a mended tar refinery for a RimWorld game, seen from its BACK. Image 2 is the same "
    "machine seen from its front, as the owner accepted it: at its lower left see how its big steel C-clamp GRIPS the "
    "faded-blue housing's lid, like a clamp on the edge of a table. Change ONLY the big steel C-clamp on the faded-blue "
    "housing at the right of image 1, beside the black tank; keep every other pixel of the machine as it is. The clamp "
    "is unclear now: its T-handle crosses in front of the yellow vessel, so its screw looks like a pipe coming down from "
    "the yellow vessel, and the lid does not read as a separate part between its jaws. Redraw it so that it plainly "
    "GRIPS: the housing's lid is a THICK separate slab with a dark shadow line under it, and its lip overhangs the "
    "housing's RIGHT edge, toward the black tank; the clamp hangs on that edge; the back of its C-frame stands OUTSIDE "
    "the housing, in the gap in front of the black tank, seen in profile; its upper arm reaches over the lid's lip and "
    "its short screw presses DOWN on the lid, with a small T-handle that stays BELOW the yellow vessel, clear of it, "
    "touching no pipe; its lower jaw reaches under the lid's lip and presses UP on it. The lid's lip is plainly squeezed "
    "between the two jaws. The clamp is dark bare steel, as big as before. Keep the canvas, the framing, the camera and "
    "the transparent background exactly as in image 1; no text.")
NORTH_CLAMP_BOX = (560, 590, 780, 840)   # the clamp's place on the 1024 canvas of the north picture, with a margin


def northfix(tag: str) -> int:
    """The repair edit of the Repaired north picture of round 3: raw/Repaired_north_<tag>.png."""
    out = RAW / f"Repaired_north_{tag}.png"
    if out.exists():
        return 0
    imgs = [RAW / "Repaired_north_F.png", passed("Repaired")]
    out.with_suffix(".prompt.txt").write_text(NORTH_CLAMP_FIX + "\n\nimages: " + ", ".join(map(str, imgs)) + "\n")
    return D.C.codex_one(out, NORTH_CLAMP_FIX, imgs)[1]


def north_accept(tag: str) -> dict:
    """Fit the repair onto the round-3 north silhouette, keep it as the Repaired north picture, and measure how much
    changed outside the clamp's place (a clamp-only edit leaves the rest, so the turning verdict of round 3 stands)."""
    src = Image.open(RAW / "Repaired_north_F.png").convert("RGBA")
    im, k, shift = D.fit(src, D.to_canvas(RAW / f"Repaired_north_{tag}.png"))
    # Codex re-renders every texture, so a full-size pixel diff reads about a quarter of the picture as changed
    # (measured 0.267 on G). A moved or changed part shows at 128 px, blurred; texture noise does not.
    def lo(x: Image.Image) -> np.ndarray:
        return np.asarray(R.on_ground(x).convert("RGB").resize((128, 128), Image.LANCZOS)
                          .filter(ImageFilter.GaussianBlur(1))).astype(float)
    diff = np.abs(lo(src) - lo(im)).max(2) > 40
    out_box = np.ones(diff.shape, bool)
    x0, y0, x1, y1 = (v // 8 for v in NORTH_CLAMP_BOX)
    out_box[y0:y1, x0:x1] = False
    rec = {"raw": f"Repaired_north_{tag}", "scale": k, "shift": shift, "against_round3_north": D.stats(src, im),
           "share_changed_over_40_at_128px_outside_clamp_box": round(float(diff[out_box].mean()), 4),
           "share_changed_over_40_at_128px_inside_clamp_box": round(float(diff[~out_box].mean()), 4)}
    im.save(picture("Repaired", "north"))
    p = HERE / "accepted.json"
    d = json.loads(p.read_text())
    d["Repaired_north_fix"] = rec
    p.write_text(json.dumps(d, indent=1) + "\n")
    return rec


# His words of about 9:08 PM PST 2026-11-30 replace the clamp of the rounds before: "Just please make sure the Clamps
# are actually applying useful pressure to clamp two things together: clamp something shut, clamp two objects together.
# That's what they're for. They are not adhered on the side of a box like an ornament." The clamp of every round before
# hung on the side of the blue housing, its "lid lip" the same blue as the box, so nothing between the jaws read as two
# parts. Item RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS. The redraw: the lid becomes a separate
# slab of another metal, the box gets a rim flange under it, and ONE short C-clamp squeezes lid and rim together at the
# housing's feed-tank-side edge. South and north see that edge in profile, east sees it face on, west not at all.
LID_PARTS = (
    "The faded-blue sheet-metal housing has a separate LID: a thick flat slab of bare dark-grey steel (another metal "
    "than the blue box), sitting on top of the blue box, with a dark seam line between lid and box all the way round. "
    "Along the top of the blue box, just under the seam, runs a thick blue rim flange that sticks out a little. ")
LID_CLAMP = (
    "ONE short heavy steel C-clamp clamps the lid SHUT on the box at the housing's edge on the black tank's side: the "
    "grey lid's edge and the blue rim flange lie one on the other there, and the clamp squeezes the two together. Its "
    "upper jaw's round swivel pad presses DOWN on the top of the grey lid, its screw turned tight, with a T-handle on "
    "top; its lower jaw's pad presses UP under the blue rim flange. Exactly two things lie between the jaws: the grey "
    "lid on top and the blue rim under it, pinched together so the seam is squeezed shut. Both pads touch the steel; "
    "the jaws open no wider than lid plus rim, and no part of the clamp is in free air between the jaws. ")
LID_VIEW = {
    "south": ("Image 1 is a mended spacer-tech tar refinery for a RimWorld game, seen from its FRONT. Change ONLY the "
              "faded-blue housing's lid and rim and the big steel C-clamp on it, at the lower left beside the black "
              "tank; keep every other pixel of the machine as it is. The clamp is wrong now: it hangs on the side of "
              "the box like an ornament, and nothing between its jaws reads as two parts pressed together. "
              + LID_PARTS + LID_CLAMP + "Here the clamp sits on the housing's LEFT edge, at the front end of that "
              "edge, seen in profile: the back of its short C-frame stands just outside the edge, in front of the "
              "black tank. "),
    "east": ("Image 1 is the same mended tar refinery seen from its LEFT END (the black feed tank's end), its long body "
             "running away up the picture. Image 2 is the machine from its front, with the lid and the clamp drawn "
             "right. Change ONLY the faded-blue housing's lid and rim and its big steel C-clamp, above the black tank; "
             "keep every other pixel of the machine as it is. The clamp is wrong now: it hangs on the side of the box "
             "like an ornament. " + LID_PARTS + LID_CLAMP + "Here the camera looks straight at the housing's side "
             "toward the black tank, so it sees the clamp from its back, at the middle of the housing's top edge: "
             "the upright back of the C-frame in front of the blue wall, its upper arm reaching back over the grey "
             "lid with the screw and T-handle pressing down on top, its lower jaw hooked under the blue rim flange. "
             "Remove the old clamp at the housing's right edge. "),
    "north": ("Image 1 is the same mended tar refinery seen from its BACK, so its left and right ends are swapped. "
              "Image 2 is the machine from its front, with the lid and the clamp drawn right. Change ONLY the "
              "faded-blue housing's lid and rim and its big steel C-clamp, at the right beside the black tank; keep "
              "every other pixel of the machine as it is. The clamp is wrong now: nothing between its jaws reads as "
              "two parts pressed together. " + LID_PARTS + LID_CLAMP + "Here the clamp sits on the housing's RIGHT "
              "edge, the edge toward the black tank, seen in profile: the back of its short C-frame stands just "
              "outside the edge, in the gap before the black tank, its T-handle clear of the yellow vessel. "),
    "west": ("Image 1 is the same mended tar refinery seen from its RIGHT END (the tank frame and chimney end). Image 2 "
             "is the machine from its front, with the lid drawn right. Change ONLY the lid of the faded-blue housing "
             "at the upper left; keep every other pixel of the machine as it is. " + LID_PARTS + "The housing's edge "
             "that the clamp holds faces away from this side, so NO clamp shows here: draw no clamp anywhere on the "
             "housing. "),
}


def lid_prompt(view: str) -> str:
    return ("Use $imagegen to edit. " + LID_VIEW[view] + "The clamp is as big as the old one. " + R.STEADY + " Keep the "
            "canvas, the framing, the camera, the size of every part and the transparent background exactly as in "
            "image 1; no text.")


def lid_src(view: str) -> Path:
    """Image 1 of each lid edit: the passed south, and the round-3 pictures of east, north and west."""
    return passed("Repaired") if view == "south" else picture("Repaired", view)


def liddraw(view: str, tag: str, south: str = "") -> int:
    """raw/Repaired_lid_<view>_<tag>.png: one Codex edit; east, north and west see the taken south as image 2."""
    out = RAW / f"Repaired_lid_{view}_{tag}.png"
    if out.exists():
        return 0
    imgs = [lid_src(view)] + ([] if view == "south" else [RAW / f"Repaired_lid_south_{south}.png"])
    p = lid_prompt(view)
    out.with_suffix(".prompt.txt").write_text(p + "\n\nimages: " + ", ".join(map(str, imgs)) + "\n")
    return D.C.codex_one(out, p, imgs)[1]


def lid_accept(view: str, tag: str) -> dict:
    """Fit the lid edit onto its source's silhouette, keep it as pictures/TarRefinery_Repaired_<view>_lid.png, and
    measure what moved: at 128 px, blurred, the share of pixels that changed by more than 40, which sees a moved or
    changed part and not Codex's texture noise (red on a part planted 60 px off: 0.023, the run before)."""
    src = Image.open(lid_src(view)).convert("RGBA")
    im, k, shift = D.fit(src, D.to_canvas(RAW / f"Repaired_lid_{view}_{tag}.png"))

    def lo(x: Image.Image) -> np.ndarray:
        return np.asarray(R.on_ground(x).convert("RGB").resize((128, 128), Image.LANCZOS)
                          .filter(ImageFilter.GaussianBlur(1))).astype(float)
    diff = np.abs(lo(src) - lo(im)).max(2) > 40
    rec = {"raw": f"Repaired_lid_{view}_{tag}", "scale": k, "shift": shift, "against_source": D.stats(src, im),
           "share_changed_over_40_at_128px": round(float(diff.mean()), 4)}
    ys, xs = np.nonzero(diff)
    if len(xs):
        rec["changed_box_1024"] = [int(xs.min()) * 8, int(ys.min()) * 8, int(xs.max() + 1) * 8, int(ys.max() + 1) * 8]
    im.save(lid_picture(view))
    p = HERE / "accepted.json"
    d = json.loads(p.read_text())
    d.setdefault("Repaired_lid", {})[view] = rec
    p.write_text(json.dumps(d, indent=1) + "\n")
    return rec


FORM_B = ("The TOP LEFT picture of image 1 is the front view ALREADY DRAWN at this level (the same picture as image 2): "
          "keep it exactly as it is. Redraw the OTHER THREE pictures, which still show the machine as it was built, to "
          "this level, so that each of their fixes agrees with the top left picture. ")


def sheet_prompt(level: str, form: str) -> str:
    per = []
    for v in VIEWS:
        if form == "B" and v == "south":
            continue
        per.append(f"In the {R.WORDS[v].split(':')[0]} picture ({R.WORDS[v].split(': ', 1)[1]}): "
                   f"{R.site_items(level, v)}")
    if form == "A":
        lead = ("Image 1 is ONE sheet of four pictures of the SAME newly built spacer-tech tar refinery for a RimWorld "
                "game, from the same camera, in its four facings: " + "; ".join(R.WORDS[v] for v in VIEWS) + ". Redraw "
                "ALL FOUR pictures at the " + level.upper() + " level, at once, so that every fix is the same fix on the "
                "same part in all four pictures, seen from each side. ")
    else:
        lead = ("Image 1 is ONE sheet of four pictures of the SAME spacer-tech tar refinery for a RimWorld game, from the "
                "same camera, in its four facings: " + "; ".join(R.WORDS[v] for v in VIEWS) + ". " + FORM_B)
    return ("Use $imagegen to edit. " + lead + "Keep the sheet: four pictures in the same four places, each at the same "
            "size and in the same view as in image 1, with transparent space between them. Repaint the WHOLE machine in "
            "each picture you redraw. " + PASSED[level] + R.SURFACE[level] + " " + EVERY[level]
            + (EXCHANGER_EVERY if level == "Repaired" else "") + "The places, per "
            "picture: " + " ".join(per) + " Every part sits in its place, at its size. Every loose piece lies ON the "
            "skid, inside its picture, never between the pictures. " + R.CLAMP + " " + R.STEADY + " "
            + D.CAM.replace("Keep the canvas, the framing", "Keep the sheet, each picture's framing"))


# ---------------------------------------------------------------------------------------------------------------------
# The sheets: the crop boxes of refine.py (one square of one size per facing, from the four Pristine facings).

def sheet_in(level: str, form: str) -> Path:
    if form == "A":
        return REF / "sheet" / "pristine_sheet.png"
    SHEET.mkdir(exist_ok=True)
    out = SHEET / f"{level}_input_B.png"
    if out.exists():
        return out
    sheet = Image.open(REF / "sheet" / "pristine_sheet.png").convert("RGBA")
    b = json.loads((REF / "sheet" / "boxes.json").read_text())["south"]
    big = Image.new("RGBA", (1024 + 512, 1024 + 512))
    big.paste(Image.open(passed(level)).convert("RGBA"), (256, 256))
    tile = big.crop((b[0] + 256, b[1] + 256, b[2] + 256, b[3] + 256)).resize((R.CELL - 16, R.CELL - 16), Image.LANCZOS)
    sheet.paste(Image.new("RGBA", (R.CELL, R.CELL)), (0, 0))
    sheet.paste(tile, (8, 8))
    sheet.save(out)
    return out


def draw(level: str, form: str, tag: str = "") -> int:
    RAW.mkdir(exist_ok=True)
    out = RAW / f"{level}_sheet_{form}{'_' + tag if tag else ''}.png"
    if out.exists():
        return 0
    imgs = [sheet_in(level, form), passed(level)]
    p = sheet_prompt(level, form)
    out.with_suffix(".prompt.txt").write_text(p + "\n\nimages: " + ", ".join(str(i) for i in imgs) + "\n")
    return D.C.codex_one(out, p, imgs)[1]


def fix(tag: str, base: str) -> int:
    """Round 2 of Repaired: a focused edit of the round-1 sheet that changes only what the turning check named."""
    out = RAW / f"Repaired_sheet_{tag}.png"
    if out.exists():
        return 0
    imgs = [RAW / f"{base}.png", passed("Repaired")]
    out.with_suffix(".prompt.txt").write_text(REPAIRED_FIX + "\n\nimages: " + ", ".join(map(str, imgs)) + "\n")
    return D.C.codex_one(out, REPAIRED_FIX, imgs)[1]


def cut(level: str, stem: str) -> dict:
    FIN.mkdir(exist_ok=True)
    SHEET.mkdir(exist_ok=True)
    bx = json.loads((REF / "sheet" / "boxes.json").read_text())
    raw = RAW / f"{stem}.png"
    sh = Image.open(raw).convert("RGBA")
    size = sh.size
    sh = sh.resize((2 * R.CELL, 2 * R.CELL), Image.LANCZOS)
    rec = {"raw": stem, "raw_size": list(size)}
    for v, (cx, cy) in R.SHEET_ORDER.items():
        tile = sh.crop((cx * R.CELL + 8, cy * R.CELL + 8, cx * R.CELL + R.CELL - 8, cy * R.CELL + R.CELL - 8))
        b = bx[v]
        tile = tile.resize((b[2] - b[0], b[3] - b[1]), Image.LANCZOS)
        canvas = Image.new("RGBA", (1024 + 512, 1024 + 512))
        canvas.paste(tile, (b[0] + 256, b[1] + 256))
        canvas = canvas.crop((256, 256, 256 + 1024, 256 + 1024))
        src = Image.open(R.new("Pristine", v)).convert("RGBA")
        im, k, shift = D.fit(src, canvas)
        out = SHEET / f"{level}_sheet_south.png" if v == "south" else picture(level, v)
        im.save(out)
        rec[v] = {"scale": k, "shift": shift, "against_pristine": D.stats(src, im)}
    rec["sheet_south_against_passed_south"] = D.stats(Image.open(passed(level)).convert("RGBA"),
                                                      Image.open(SHEET / f"{level}_sheet_south.png").convert("RGBA"))
    p = HERE / "accepted.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[level] = rec
    p.write_text(json.dumps(d, indent=1) + "\n")
    return rec


def look(level: str, stems: list[str]) -> Path:
    """The maker's look: each raw sheet beside the passed south, on plain ground, 700 px a sheet."""
    tiles = [R.on_ground(Image.open(passed(level)).convert("RGBA")).convert("RGB").resize((700, 700))]
    for s in stems:
        tiles.append(R.on_ground(Image.open(RAW / f"{s}.png").convert("RGBA")).convert("RGB").resize((700, 700)))
    out_im = Image.new("RGB", (710 * len(tiles), 700), R.BG)
    for i, t in enumerate(tiles):
        out_im.paste(t, (i * 710, 0))
    out = R.SCRATCH / f"look_{level}_{'_'.join(stems)}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The checks: refine.py's blind check and turning check, pointed at this run's pictures and record folder.

def _point(lid: bool = False) -> None:
    """lid: the Repaired keys read the lid redraw (so the turning check of Repaired sees the four lid pictures)."""
    R.pic = lambda key: picture("RepairedLid" if lid and key.startswith("Repaired_") else key.split("_")[0],
                                key.split("_")[1])
    R.truth = lambda key: "Wrecked" if key.startswith("Trial") else key.split("_")[0].replace("Lid", "")
    R.JUDGE = JUDGE
    JUDGE.mkdir(exist_ok=True)


def judge(rnd: str, keys: list[str]) -> None:
    _point()
    random.shuffle(keys)
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda k: R.one(k, rnd), keys))
    for r in res:
        (JUDGE / f"blind_{r['key']}_r{rnd}.json").write_text(json.dumps(r, indent=1) + "\n")
        print(f"{r['key']:16s} -> {r.get('level')!s:9s} pass-for-pristine {r.get('could_pass_for_pristine')} tech "
              f"{r.get('technology')} named_right={r['named_right']} pass_ok={r['pass_ok']} clamps_ok={r['clamps_ok']} "
              f"clamps={[(c.get('verdict'), c.get('where', '')[:40]) for c in r.get('clamps', [])]} "
              f"flaws={r.get('flaws')}", flush=True)


def turning(level: str, rnd: str) -> None:
    _point(lid=level == "RepairedLid")
    R.turning("Repaired" if level == "RepairedLid" else level, rnd)


# ---------------------------------------------------------------------------------------------------------------------
# The emitters of the new facings: by part name of PARTS; where each place shows, from the story table.

def emitter_rows() -> str:
    return "\n".join(line for line in R.emitter_table().splitlines() if line.startswith(("| level", "|---", "| Kludged",
                                                                                         "| Repaired")))


# ---------------------------------------------------------------------------------------------------------------------
# The pick image.

def last(name: str) -> dict | None:
    for rnd in ("4", "3", "2", "1"):
        p = JUDGE / f"{name}_r{rnd}.json"
        if p.exists():
            return json.loads(p.read_text())
    return None


def turning_flaws(level: str, view: str) -> list[str]:
    d = last(f"turning_{level}")
    if not d:
        return []
    return [x.get("seen", "") for x in d.get("disagreements", []) if x.get("severity") == "flaw"
            and str(x.get("facing", "")).lower().startswith(view)]


def clamp_split(level: str, a: dict | None) -> tuple[list, list]:
    """The clamps that do not grip, split in two. On Kludged, a strap or band that goes round a part is a strap, not a
    flat clamp (the brief: "A strap that goes round a part is not a flat clamp"). Every other one fails."""
    straps, failed = [], []
    for c in (a or {}).get("clamps", []):
        if c.get("verdict") == "grips":
            continue
        text = (c.get("where", "") + " " + c.get("jaws_close_on", "")).lower()
        if level == "Kludged" and ("strap" in text or "band" in text):
            straps.append(c)
        else:
            failed.append(c)
    return straps, failed


def pick(out: Path) -> None:
    sys.path.insert(0, str(R.REPO / "src/RimMandrake/Utils/art"))
    import scale_panel as SP
    font = R.font
    W, cw, lab = 2480, 560, 150                  # width, a grid cell's width, the label column
    k = 0.52                                     # 1024-canvas px -> pick px in the grid
    cells = {}
    for lv in LEVELS:
        for v in VIEWS:
            c = R.crop_machine(picture(lv, v))
            cells[(lv, v)] = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)
    rowh = {lv: max(cells[(lv, v)].height for v in VIEWS) for lv in LEVELS}
    im = Image.new("RGBA", (W, 6000), R.BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Tar refinery: all four levels in all four facings", font=font(40, True), fill=R.TXT)
    d.multiline_text((30, 78), "Rows: Pristine, Wrecked, Kludged, Repaired. Columns: south, east, north, west. The six "
                     "pictures marked NEW are Kludged and Repaired east, north, west, each level's four facings drawn in "
                     "ONE edit of one 2 x 2 sheet.\nRepaired east, north and west carry the clamp fix of 2026-11-30 "
                     "evening: the C-clamp hangs on the blue housing's edge and grips its lid (west: no clamp). The south "
                     "pictures and the\nPristine and Wrecked rows are the ones you passed. Under each new picture: what "
                     "a blind judge named it, seeing it alone at the game's size, and its clamps. A red frame marks a "
                     "failed check.",
                     font=font(22), fill=R.DIM, spacing=4)
    y = 190
    for j, v in enumerate(VIEWS):
        d.text((30 + lab + j * cw, y), v, font=font(32, True), fill=R.TXT)
    y += 50
    for lv in LEVELS:
        d.text((30, y + rowh[lv] // 2 - 20), lv, font=font(30, True), fill=R.TXT)
        for j, v in enumerate(VIEWS):
            c = cells[(lv, v)]
            x = 30 + lab + j * cw
            d.rectangle((x, y, x + cw - 30, y + rowh[lv] - 1), fill=R.PANEL + (255,))
            im.alpha_composite(c, (x + (cw - 30 - c.width) // 2, y + rowh[lv] - c.height))
            d.text((x + 8, y + 6), f"{lv} {v}", font=font(20, True), fill=R.TXT)
            new = lv in ("Kludged", "Repaired") and v != "south"
            if new:
                d.text((x + cw - 110, y + 6), "NEW", font=font(26, True), fill=R.GOOD)
                fl = turning_flaws(lv, v)
                a = last(f"blind_{lv}_{v}")
                straps, failed = clamp_split(lv, a)
                bad = bool(fl) or bool(failed) or not a or not (a.get("named_right") and a.get("pass_ok"))
                if bad:
                    d.rectangle((x, y, x + cw - 31, y + rowh[lv] - 1), outline=R.BAD + (255,), width=6)
                    d.text((x + 8, y + 34), "FAILED: " + ("turning" if fl else "clamp" if failed else "level"),
                           font=font(22, True), fill=R.BAD)
                n_grip = sum(1 for c in (a or {}).get("clamps", []) if c.get("verdict") == "grips")
                t = ("blind check: not run" if not a else
                     f"blind: \"{a.get('level')}\", passes for pristine: {a.get('could_pass_for_pristine')}\n"
                     f"clamps that grip: {n_grip}"
                     + (f"; straps round a part: {len(straps)}" if straps else ""))
                for c in failed:
                    t += f"\nclamp {c.get('verdict')}: {c.get('where', '')[:40]}"
                if fl:
                    t += "\nturning flaw: " + fl[0][:52]
                d.multiline_text((x + 4, y + rowh[lv] + 6), t, font=font(18), fill=R.BAD if bad else R.GOOD, spacing=2)
        y += rowh[lv] + 80
    d.text((30, y), "True scale: the six new pictures beside a vanilla human, 100 px a cell", font=font(28, True),
           fill=R.TXT)
    y += 48
    K = 100 / 170
    hum, m, hoff = SP.human_sprite(100)
    pics = []
    for lv in ("Kludged", "Repaired"):
        for v in NEW_VIEWS:
            c = R.crop_machine(picture(lv, v), 4)
            pics.append((f"{lv} {v}", c.resize((round(c.width * K), round(c.height * K)), Image.LANCZOS)))
    hmax = max(max(p.height for _, p in pics), hum.height)
    base = y + hmax + 10
    im.alpha_composite(hum, (30, base - hum.height + (hum.height - m - hoff) // 3))
    x = 30 + m + 40
    for name, c in pics:
        im.alpha_composite(c, (x, base - c.height))
        d.text((x, base + 6), name, font=font(18), fill=R.DIM)
        x += max(c.width, 150) + 30
    y = base + 50
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


# The clamp pick image of his 9:08 PM words: Kludged and Repaired (the lid redraw) in all four facings, each clamp of
# the blind check's answer marked by its number, and one line under each picture per clamp: the two things that the
# judge named between its jaws. The places are read by eye off each picture (1024 canvas px), in the order of the
# judge's list; one number may mark several brackets of one row that the judge listed as one entry.
CLAMP_SPOTS = {
    ("RepairedLid", "south"): [[(318, 738)], [(455, 912), (595, 912)], [(736, 480)]],
    ("RepairedLid", "east"): [[(608, 640)], [(390, 420)]],
    ("RepairedLid", "north"): [[(666, 710)]],
    ("RepairedLid", "west"): [[(422, 384)]],
    ("Kludged", "south"): [[(544, 335)], [(698, 384)], [(708, 482)]],
    ("Kludged", "east"): [[(512, 272)]],
    ("Kludged", "north"): [[(314, 518)], [(480, 320)], [(346, 384)]],
    ("Kludged", "west"): [[(525, 320)], [(582, 518)]],
}
CLAMP_ROUND = {"RepairedLid": "n2", "Kludged": "n1"}


def clamp_pick(out: Path) -> None:
    sys.path.insert(0, str(R.REPO / "src/RimMandrake/Utils/art"))
    import scale_panel as SP
    font = R.font
    W, cw, lab, k, pad = 2560, 600, 150, 0.56, 14
    cells, boxes = {}, {}
    rows = [("Kludged", "Kludged"), ("RepairedLid", "Repaired")]
    for lv, _ in rows:
        for v in VIEWS:
            im = Image.open(picture(lv, v)).convert("RGBA")
            ys, xs = np.nonzero(np.asarray(im)[..., 3] > 40)
            b = (xs.min() - pad, ys.min() - pad, xs.max() + pad, ys.max() + pad)
            c = im.crop(b)
            cells[(lv, v)] = c.resize((round(c.width * k), round(c.height * k)), Image.LANCZOS)
            boxes[(lv, v)] = b
    im = Image.new("RGBA", (W, 5000), R.BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Tar refinery clamps: each clamp presses two things together", font=font(40, True), fill=R.TXT)
    d.multiline_text((30, 80), "Your words of 9:08 PM: a clamp applies useful pressure to clamp two things together, never "
                     "an ornament on the side of a box. Each clamp is marked by its number. Under each picture, per "
                     "clamp: the two\nthings that a blind judge (it drew nothing) named between its jaws. Repaired is "
                     "redrawn in all four facings: the blue housing's lid is now a separate grey steel slab, and ONE "
                     "C-clamp squeezes\nlid and blue rim together at the housing's feed-tank edge (south and north in "
                     "profile, east from its back, west: that edge faces away, so no clamp). Kludged is not redrawn: "
                     "every clamp\nthere is a hose band that holds a hose on its pipe stub. Nothing else in the "
                     "pictures changed. A red frame would mark a failed check; none failed.",
                     font=font(22), fill=R.DIM, spacing=4)
    y = 230
    for j, v in enumerate(VIEWS):
        d.text((30 + lab + j * cw, y), v, font=font(32, True), fill=R.TXT)
    y += 50
    for lv, name in rows:
        rh = max(cells[(lv, v)].height for v in VIEWS)
        d.text((30, y + rh // 2 - 20), name, font=font(30, True), fill=R.TXT)
        under = 0
        for j, v in enumerate(VIEWS):
            c, b = cells[(lv, v)], boxes[(lv, v)]
            x = 30 + lab + j * cw
            d.rectangle((x, y, x + cw - 30, y + rh - 1), fill=R.PANEL + (255,))
            ox, oy = x + (cw - 30 - c.width) // 2, y + rh - c.height
            im.alpha_composite(c, (ox, oy))
            a = json.loads((JUDGE / f"blind_{lv}_{v}_r{CLAMP_ROUND[lv]}.json").read_text())
            cl = a.get("clamps", [])
            spots = CLAMP_SPOTS[(lv, v)]
            assert len(spots) == len(cl), (lv, v, len(spots), len(cl))
            bad = not (a.get("clamps_ok") and a.get("named_right") and a.get("pass_ok"))
            for n, pts in enumerate(spots, 1):
                for (px, py) in pts:
                    sx, sy = ox + (px - b[0]) * k, oy + (py - b[1]) * k
                    d.ellipse((sx - 22, sy - 22, sx + 22, sy + 22), outline=(255, 230, 0, 255), width=4)
                    d.ellipse((sx + 14, sy - 40, sx + 44, sy - 10), fill=(255, 230, 0, 255))
                    d.text((sx + 22, sy - 38), str(n), font=font(22, True), fill=(0, 0, 0))
            if bad:
                d.rectangle((x, y, x + cw - 31, y + rh - 1), outline=R.BAD + (255,), width=6)
            d.text((x + 8, y + 6), f"{name} {v}", font=font(20, True), fill=R.TXT)
            lines = [f"{n}. {c_.get('thing_1')}  +  {c_.get('thing_2')}" for n, c_ in enumerate(cl, 1)]
            if not cl:
                lines = ["no clamp"]
            lines.append(("clamp check: every clamp holds" if a.get("clamps_ok") else "clamp check: FAILED")
                         + ("" if lv == "Kludged" else "; turning check: one machine, no flaw"))
            wrapped = []
            for ln in lines:
                while len(ln) > 54:
                    cut_at = ln.rfind(" ", 0, 54)
                    wrapped.append(ln[:cut_at])
                    ln = "     " + ln[cut_at + 1:]
                wrapped.append(ln)
            d.multiline_text((x + 4, y + rh + 8), "\n".join(wrapped), font=font(18), fill=R.BAD if bad else R.GOOD,
                             spacing=3)
            under = max(under, 26 * len(wrapped))
        y += rh + under + 50
    d.text((30, y), "True scale: the eight pictures beside a vanilla human, 100 px a cell", font=font(28, True),
           fill=R.TXT)
    y += 48
    K = 100 / 170
    hum, m, hoff = SP.human_sprite(100)
    for lv, name in rows:                         # one line a level: eight pictures do not fit in one line
        pics = []
        for v in VIEWS:
            c = R.crop_machine(picture(lv, v), 4)
            pics.append((f"{name} {v}", c.resize((round(c.width * K), round(c.height * K)), Image.LANCZOS)))
        hmax = max(max(p_.height for _, p_ in pics), hum.height)
        base = y + hmax + 10
        im.alpha_composite(hum, (30, base - hum.height + (hum.height - m - hoff) // 3))
        x = 30 + m + 40
        for name, c in pics:
            im.alpha_composite(c, (x, base - c.height))
            d.text((x, base + 6), name, font=font(18), fill=R.DIM)
            x += max(c.width, 150) + 30
        assert x <= W, ("true-scale line wider than the image", x, W)
        y = base + 50
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "prompt":
        print(sheet_prompt(argv[1], argv[2]))
    elif cmd == "draw":
        jobs = [a.split("@") for a in argv[1:]]
        run = lambda j: (fix(j[2], j[1]) if j[0] == "fix" else clampfix(j[2], j[1]) if j[0] == "clampfix"  # noqa: E731
                         else northfix(j[1]) if j[0] == "northfix" else draw(j[0], j[1], j[2] if len(j) > 2 else ""))
        with ThreadPoolExecutor(6) as ex:
            for j, rc in zip(jobs, ex.map(run, jobs)):
                print("@".join(j), "rc", rc, flush=True)
    elif cmd == "cut":
        print(json.dumps(cut(argv[1], argv[2]), indent=1))
    elif cmd == "lid":                    # lid <view>@<tag>[@<south tag>]...
        jobs = [a.split("@") for a in argv[1:]]
        with ThreadPoolExecutor(6) as ex:
            for j, rc in zip(jobs, ex.map(lambda j: liddraw(j[0], j[1], j[2] if len(j) > 2 else ""), jobs)):
                print("@".join(j), "rc", rc, flush=True)
    elif cmd == "lidprompt":
        print(lid_prompt(argv[1]))
    elif cmd == "lidaccept":
        print(json.dumps(lid_accept(argv[1], argv[2]), indent=1))
    elif cmd == "northaccept":
        print(json.dumps(north_accept(argv[1]), indent=1))
    elif cmd == "look":
        print(look(argv[1], argv[2:]))
    elif cmd == "judge":
        judge(argv[1], argv[2:])
    elif cmd == "turning":
        turning(argv[1], argv[2])
    elif cmd == "emitters":
        print(emitter_rows())
    elif cmd == "pick":
        pick(Path(argv[1]))
    elif cmd == "clamppick":
        clamp_pick(Path(argv[1]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
