#!/usr/bin/env python3
"""The refine round of the tar refinery's four levels, and the first step on the rotations.

Item RIMMANDRAKE_REFINE_TAR_REFINERY_CLAMPS_GRIP_PRISTINE_GLOWS. The owner, about 8:05 AM PST 2026-11-30: "MUCH closer
artwork. You're using clamps really wrong ... The tied-together cloth fasteners are excellent ... I would also like the
final Pristine version to have some semblance of scifi nature to it ... Try again, but you're now refining rather than
fixing the art." Then: "generate all the rotations of the Pristine building first, then attempt to degrade all of them
at the same time".

The method of the run before (../tar_refinery_four_levels: story.py, draw4.py) with four changes:
  - Pristine is redrawn first, as a spacer machine (LED strips, status lights), from the pristine picture of 2026-11-29:
    the same parts in the same places at the same size (PARTS in ../../NextArt_2026-11-29/tar_refinery_three_states/).
  - each level of the south facing is drawn from the NEW picture of the level before it, and also sees the picture of
    the same level that he judged on 2026-11-30 ("before"), so that what he accepted carries over;
  - the pictures hold no smoke, no flame and no moving light (EMITTERS lists where those belong, for a later layer);
  - every clamp grips: its two jaws close on two parts, a seam, or a patch and the wall under it.
The Wrecked trial of the rotations (his method): the four new Pristine facings, cropped and laid out as ONE 2 x 2 sheet,
degraded in ONE Codex edit that sees all four; the sheet is cut back into the four facings.

    refine.py prompt <name>             print the prompt of a picture (Pristine_south, Wrecked_south, ..., Pristine_east,
                                        Wrecked_sheet)
    refine.py draw <name> [--tag T]...  draw raw/<name>[_T].png (one Codex $imagegen edit; skips one that exists)
    refine.py accept <name> [--tag T]   fit onto the input's silhouette and keep pictures/TarRefinery_<Level>_<view>.png
                                        (Wrecked_sheet: cut the sheet into the four Wrecked trial facings)
    refine.py judge <round> <key>...    the blind check: each picture alone at the game's size, plus its clamps
                                        (key = <Level>_<view> or Trial_<view>) -> judge/blind_<key>_r<round>.json
    refine.py turning <set> <round>     the turning check of four facings (set = Pristine or Trial)
    refine.py pick <out.png>            the owner's pick image
"""
from __future__ import annotations

import json
import random
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OLD4 = HERE.parent / "tar_refinery_four_levels"
sys.path.insert(0, str(OLD4))
import draw4 as D  # noqa: E402  (media, fit, stats, to_canvas, FACING, CAM, OLD_PICS, Codex call through D.C)
import story as S  # noqa: E402  (the story sites and the table of where each site shows)
import blind as B  # noqa: E402  (last_json, GROUND, GAME, the level definitions)

REPO = D.C.REPO
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art_eval"))
import runner  # noqa: E402

RAW, FIN, JUDGE = HERE / "raw", HERE / "pictures", HERE / "judge"
VIEWS = ["south", "east", "north", "west"]
BEFORE = OLD4 / "pictures"            # the pictures that he judged on 2026-11-30 (Pristine: D.OLD_PICS)
SCRATCH = Path("/mnt/d/ClaudeWork/rimmandrake/blind_tar_refinery_refine")


def before(level: str, view: str) -> Path:
    if level == "Pristine":
        return D.media(D.OLD_PICS / f"TarRefinery_Pristine_{view}.png")
    return D.media(BEFORE.relative_to(REPO) / f"TarRefinery_{level}_{view}.png")


def new(level: str, view: str) -> Path:
    return FIN / f"TarRefinery_{level}_{view}.png"


def trial(view: str) -> Path:
    return FIN / f"TarRefinery_WreckedTrial_{view}.png"


# ---------------------------------------------------------------------------------------------------------------------
# The prompts. The words of story.py stay; the forms that held smoke, flame, a moving light, a clamp lying flat, or the
# timber of the old industrial machine are replaced here.

def _despace(t: str) -> str:
    return t.replace("timber tank frame", "tank frame").replace("low timber skid", "low skid").replace(
        "in its timber frame", "in its frame").replace("the timber frame of", "the frame of").replace("timber ", "")


SPACER = ("a spacer machine of science fiction: seamless white and pale-grey ceramic composite shells with fine panel "
          "lines, dark graphite trim and frames, brushed titanium pipes with neat chrome couplings, thin glowing cyan LED "
          "light strips set into the shells (rings round the column and the receiver, a line along the skid), small "
          "green and amber status lights, a dark glass control panel with a steady glowing cyan readout")

SURFACE = {
    "Wrecked": ("The WHOLE machine is an ancient, scavenged, abused wreck of a spacer machine that has survived a "
                "devastating attack: the white composite shells are cracked, scorched and filthy, and where the shell "
                "is gone the steel under it is deep orange-brown rust; black soot and old tar stains run down every "
                "part; every shell is dented; every LED strip, status light and screen is DEAD: dark, cracked glass, no "
                "light at all. Parts are missing, so the outline of the machine is broken and gappy. It is utterly "
                "dead, a broken memory of a fine machine, holding only enough of its shape to show what it was."),
    "Kludged": ("The SAME wreck forced back to work by scavengers with the WRONG things: plain old-world steel, bolts, "
                "rubber hoses, a car radiator, a gas bottle, plastic drums, rope and knotted cloth strips. Rust and dead "
                "cracked composite stay everywhere that no fix covers. Every fix is plainly the wrong part, of the wrong "
                "colour, size and age, bolted, strapped, wired, or tied on with knotted rope and cloth strips that tie "
                "parts together. Loose cables and hoses run between the parts. It works, badly: a few caged "
                "incandescent work lamps are lit, a couple of the old cyan LED strips glow again in short broken "
                "lengths, and black tar leaks from joints and has dried in pools on the skid. NO smoke, NO steam, NO "
                "flame and NO glow inside the open holes: the open holes are dark."),
    "Repaired": ("The SAME machine, whole and closed again, but plainly mended by people who did not understand it: "
                 "the old spacer machine's white composite shells and cyan LED strips survive in pieces between big "
                 "patches of crude baseline technology: plates in mismatched colours and finishes (olive-green primer, "
                 "rust-orange primer, bare galvanised steel, faded blue), thick lumpy weld beads, rows of big hex bolts; "
                 "clumsy boxy bulges stand out where messy repairs are boxed in. The surviving LED strips and status "
                 "lights glow steady cyan and green beside the crude patches, so the fine old technology and the crude "
                 "new mends clash. No leaks, no smoke, no straps, no rope or open holes: the insides are inside again. "
                 "It is clean and working, and still reads at a glance as wrong, nothing like the factory-new machine."),
}

CLAMP = ("Every clamp in the picture GRIPS something, and both of its jaws show: a C-clamp's frame wraps round an EDGE or "
         "a CORNER, one jaw on each side, squeezing two parts together, or a seam, or a patch plate and the wall under "
         "it; a hose clamp is a band that goes all the way round the hose. Draw NO clamp lying flat on a face with "
         "nothing between its jaws, and NO half clamp. Where a clamp cannot show both jaws, use bolts instead.")

STEADY = ("Draw no smoke, no steam, no flame, no sparks and no glow from inside a hole; a steady lamp, LED or screen may "
          "be lit (a later animated layer adds the smoke, flame and moving lights).")

OVERRIDES = {
    ("column_wound", "Kludged"): "a crooked rust-red steel plate bolted over half of that hole and held by a yellow "
                                 "ratchet strap round the column; the uncovered rest of the hole still gapes, dark "
                                 "inside, with a black tar drip dried down the shell below it",
    ("column_top", "Kludged"): "the missing half of the platform replaced by rough wooden planks tied on with knotted "
                               "rope and cloth strips; the cap replaced by an upturned rusty oil drum",
    ("overhead_pipe", "Kludged"): "a sagging black rubber hose replaces the overhead pipe and its drop, its leaking "
                                  "joint in the middle wrapped in rags tied with knotted cloth strips, hose-clamp bands "
                                  "round each end where it meets the stubs",
    ("pump_box", "Kludged"): "a salvaged old beige computer box with a small steady green screen and two lit lamps tied "
                             "on top with cloth strips, a tangle of mismatched cables running into the still-open casing",
    ("chimney", "Kludged"): "the stump extended with a crooked length of bent stovepipe of another metal, tied to the "
                            "stump with wire",
    ("exchanger", "Repaired"): "the frame boxed in by a bulky sheet-metal housing of the WRONG colour (faded blue), "
                               "bulging out of the old frame. The housing is a box with a separate lid: lid and box "
                               "each have a thick FLANGE, a lip that sticks straight out toward you, and the two "
                               "flanges meet in a seam that runs across the front of the housing at two thirds of its "
                               "height. ONE big steel C-clamp holds the lid on: it grips that flange pair at the middle "
                               "of the seam. The clamp stands OUT from the housing toward you, not flat on it: its "
                               "C-frame curves round the front edge of the two flanges, its fixed lower jaw hooks under "
                               "the lower flange, and its screw comes down through the upper arm with a round pad "
                               "pressing on the top of the upper flange, a T-handle on top of the screw. The two "
                               "flanges are plainly squeezed together between the jaws",
    ("pump_box", "Repaired"): "the casing closed again, its lid a different colour and bulging, bolted down along its "
                              "edge with a row of oversized hex bolts",
    ("column_wound", "Repaired"): "a large plate of the WRONG colour (dull olive-green primer) welded over the old hole "
                                  "with a thick lumpy weld bead; the plate bulges outward as a clumsy boxy blister, "
                                  "bigger than the hole was, cutting through the column's cyan LED ring",
}


def form(site: dict, level: str) -> str:
    return _despace(OVERRIDES.get((site["site"], level), site[level]))


def site_items(level: str, view: str) -> str:
    items = []
    for s, r in S.visible(view):
        part = "" if r["visible"] == "full" else " (only partly in view from this side)"
        where = f"in the picture {r['words']}"
        if r.get("side"):
            where += ", " + r["side"]
        if r.get("end"):
            where += "; " + r["end"]
        items.append(f"{len(items) + 1}) {_despace(s['where'])}{part}, {where}: {form(s, level)}.")
    hid = S.hidden(view)
    if hid:
        items.append("Out of sight from this side, so draw no wound, fix or patch of them here: "
                     + "; ".join(_despace(h["where"]) for h in hid) + ".")
    return " ".join(items)


PRISTINE_SOUTH = (
    "Use $imagegen to edit. Image 1 is a newly built tar refinery for a RimWorld game, seen from its front. Redraw this "
    "SAME machine, every part in exactly its place and at exactly its size, as " + SPACER + ". Keep every part and its "
    "shape: the tall distillation column with its ladder, ring platform and cap; the overhead pipe from the column top "
    "over to the receiver and its drop into it; the pale receiver vessel; the black feed tank lying on its side at the "
    "left end (now glossy black composite with a glowing cyan level gauge); the finned heat exchanger (now sleek "
    "graphite fins with a thin glowing seam); the small red vessel with its valve wheel (it stays red, now a glossy "
    "red pressure sphere-cylinder); the low pump box (now with a dark glass panel and a steady green readout); the "
    "frame of two small stacked tanks at the right end (graphite frame, white tanks); the thin chimney stack; the low "
    "skid under everything (now a graphite base plate with a recessed cyan LED line). Nothing is timber any more. It "
    "still reads at a glance as a tar refinery, only built by a far more advanced civilisation: clean, precise, "
    "factory-new, every light steady. " + STEADY + " " + D.CAM)

PRISTINE_TURN = (
    "Use $imagegen to edit. Image 1 is a tar refinery for a RimWorld game, {facing}. Image 2 is the SAME machine, seen "
    "from its front, already redrawn as " + SPACER + ". Redraw image 1 as that same spacer machine: copy from image 2 "
    "the look, the materials, the colours and the place of every LED strip, light and panel, each on the same part; take "
    "the camera, the view and the place and size of each part from image 1 only. {keep}Nothing is timber any more. Every "
    "part keeps exactly its width, height and place from image 1; add no part, leave out no part. " + STEADY + " "
    + D.CAM)

KEEP_END = ("Keep image 1's view: the narrow END view of the machine, its long body running away up the picture; never "
            "turn it into the long front view of image 2. ")

LEVEL_SOUTH = {
    "Wrecked": "Image 1 is a newly built spacer-tech tar refinery for a RimWorld game, seen from its front. Redraw it as "
               "the WRECK of this same machine. Repaint the WHOLE machine: no surface stays clean or as it is in image "
               "1. Image 2 is the same machine's wreck as drawn before, when the machine was plain industrial steel: "
               "the owner accepted its wounds, so take from image 2 how far the ruin goes and the look and place of "
               "each wound, but keep image 1's spacer parts under the ruin (cracked white composite, dead LED strips). ",
    "Kludged": "Image 1 is the wreck of a spacer-tech tar refinery for a RimWorld game, seen from its front. Redraw this "
               "same wreck forced back to life by desperate scavengers with the wrong salvage. Repaint the WHOLE "
               "machine. Image 2 is the same level as drawn before, when the machine was plain industrial steel: the "
               "owner accepted it, and called its tied cloth and rope fasteners excellent, so keep its fixes, their "
               "places and its knotted lashings; but follow the rules below where they differ from image 2 (no smoke, "
               "no glow in the holes, clamps that grip). ",
    "Repaired": "Image 1 is a spacer-tech tar refinery for a RimWorld game, seen from its front, that scavengers forced "
                "back to work with salvage. Redraw this same machine after its resurrection is complete: the leaks, "
                "straps, rope, cloth and open holes are gone, and each wrong fix is now a permanent mend that is still "
                "plainly wrong. Repaint the WHOLE machine. Image 2 is the same level as drawn before, when the machine "
                "was plain industrial steel: the owner accepted it, so keep its patches and their places and colours; "
                "but follow the rules below where they differ from image 2 (the clamp that grips, the surviving cyan "
                "LEDs). ",
}
HOLD = ("Image 3 is this machine as it was built, from the same camera, shown ONLY for the size, shape and place of "
        "each part: every part of your picture keeps exactly the width, height and place it has in image 3; no part "
        "grows, the column and the vessels stay as slim as there. Take none of its clean finish. ")
PREV = {"Wrecked": "Pristine", "Kludged": "Wrecked", "Repaired": "Kludged"}


def level_south(level: str) -> str:
    return ("Use $imagegen to edit. " + LEVEL_SOUTH[level] + (HOLD if level != "Wrecked" else "") + SURFACE[level]
            + " Each of these places carries its own big change, in this place on the machine: "
            + site_items(level, "south") + " " + D.OUTLINE[level].replace("smoke and steam may rise above it, thin and "
                                                                          "translucent.", "nothing rises above it.")
            + " " + (CLAMP + " " if level != "Wrecked" else "") + STEADY + " " + D.CAM)


# The Wrecked trial: one 2 x 2 sheet of the four Pristine facings, one edit.
CELL = 512
SHEET_ORDER = {"south": (0, 0), "east": (1, 0), "north": (0, 1), "west": (1, 1)}
WORDS = {"south": "top left: its FRONT", "east": "top right: its LEFT END (the feed tank's end), its long body running "
         "away up the picture", "north": "bottom left: its BACK, left and right ends swapped against the front",
         "west": "bottom right: its RIGHT END (the tank frame and chimney end), its long body running away up the "
                 "picture"}


# Added after the sheet's first draw (round 2): its north picture kept the tank frame whole with both tanks, while
# the south picture had it collapsed. A short list of what is true in EVERY picture comes before the per-picture list.
EVERY = ("These wounds are the SAME in all four pictures, so draw each of them in every picture where its part shows: "
         "the overhead pipe and its drop are gone (only torn stubs); the small red vessel is gone; the column's cap is "
         "gone and its top rim torn open; the ring platform is torn half away; the chimney is snapped off at half its "
         "height; the frame of the two small tanks at the right end is broken and half collapsed, with ONE small tank "
         "gone and the other fallen askew, in every picture, the back view too; the exchanger's fins are torn out of "
         "its empty frame.")


def sheet_prompt() -> str:
    per = []
    for v in VIEWS:
        items = site_items("Wrecked", v)
        per.append(f"In the {WORDS[v].split(':')[0]} picture ({WORDS[v].split(': ', 1)[1]}): {items}")
    return ("Use $imagegen to edit. Image 1 is ONE sheet of four pictures of the SAME newly built spacer-tech tar "
            "refinery for a RimWorld game, from the same camera, in its four facings: " + "; ".join(
                WORDS[v] for v in VIEWS) + ". Redraw ALL FOUR pictures as the WRECK of this one machine, at once, so "
            "that every wound is the same wound on the same part in all four pictures, seen from each side. Keep the "
            "sheet: four pictures in the same four places, each at the same size and in the same view as in image 1, "
            "with transparent space between them. Repaint the WHOLE machine in each picture. Image 2 is the wreck of "
            "the front view already drawn: copy its look and the look of each wound, and draw each wound in each "
            "picture where that side of the machine shows it. " + SURFACE["Wrecked"] + " " + EVERY + " The wounds, per "
            "picture: "
            + " ".join(per) + " Every part that remains sits in its place, at its size. Where a part is gone, the "
            "outline has a gap. Every fallen piece lies ON the skid, inside its picture, never between the pictures. "
            + STEADY + " " + D.CAM.replace("Keep the canvas, the framing", "Keep the sheet, each picture's framing"))


def prompt(name: str) -> str:
    level, view = name.split("_")
    if name == "Pristine_south":
        return PRISTINE_SOUTH
    if level == "Pristine":
        return PRISTINE_TURN.format(facing=D.FACING[view], keep=KEEP_END if view in ("east", "west") else "")
    if name == "Wrecked_sheet":
        return sheet_prompt()
    return level_south(level)


def inputs(name: str) -> list[Path]:
    level, view = name.split("_")
    if name == "Pristine_south":
        return [before("Pristine", "south")]
    if level == "Pristine":
        return [before("Pristine", view), new("Pristine", "south")]
    if name == "Wrecked_sheet":
        return [HERE / "sheet" / "pristine_sheet.png", new("Wrecked", "south")]
    imgs = [new(PREV[level], "south"), before(level, "south")]
    if level != "Wrecked":
        imgs.append(new("Pristine", "south"))
    return imgs


# ---------------------------------------------------------------------------------------------------------------------
# The sheet: crop each facing to its machine, lay the four in a 2 x 2 sheet, and cut the edited sheet back.

def boxes() -> dict:
    """One square crop box per facing round the solid machine of the new Pristine facing, all of ONE size, so that the
    four pictures of the sheet share one scale (a part is as big in each picture)."""
    ext = {}
    for v in VIEWS:
        a = np.asarray(Image.open(new("Pristine", v)).convert("RGBA"))[..., 3]
        ys, xs = np.nonzero(a > 24)
        ext[v] = ((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2,
                  max(xs.max() - xs.min(), ys.max() - ys.min()) / 2)
    half = max(e[2] for e in ext.values()) + 28
    return {v: [int(round(cx - half)), int(round(cy - half)), int(round(cx + half)), int(round(cy + half))]
            for v, (cx, cy, _) in ext.items()}


def make_sheet() -> Path:
    (HERE / "sheet").mkdir(exist_ok=True)
    bx = boxes()
    sheet = Image.new("RGBA", (2 * CELL, 2 * CELL))
    for v, (cx, cy) in SHEET_ORDER.items():
        im = Image.open(new("Pristine", v)).convert("RGBA")
        b = bx[v]
        big = Image.new("RGBA", (1024 + 512, 1024 + 512))
        big.paste(im, (256, 256))
        tile = big.crop((b[0] + 256, b[1] + 256, b[2] + 256, b[3] + 256)).resize((CELL - 16, CELL - 16), Image.LANCZOS)
        sheet.paste(tile, (cx * CELL + 8, cy * CELL + 8))
    p = HERE / "sheet" / "pristine_sheet.png"
    sheet.save(p)
    (HERE / "sheet" / "boxes.json").write_text(json.dumps(bx, indent=1) + "\n")
    return p


def cut_sheet(raw: Path) -> dict:
    bx = json.loads((HERE / "sheet" / "boxes.json").read_text())
    sh = Image.open(raw).convert("RGBA").resize((2 * CELL, 2 * CELL), Image.LANCZOS)
    rec = {}
    for v, (cx, cy) in SHEET_ORDER.items():
        tile = sh.crop((cx * CELL + 8, cy * CELL + 8, cx * CELL + CELL - 8, cy * CELL + CELL - 8))
        b = bx[v]
        tile = tile.resize((b[2] - b[0], b[3] - b[1]), Image.LANCZOS)
        canvas = Image.new("RGBA", (1024 + 512, 1024 + 512))
        canvas.paste(tile, (b[0] + 256, b[1] + 256))
        canvas = canvas.crop((256, 256, 256 + 1024, 256 + 1024))
        src = Image.open(new("Pristine", v)).convert("RGBA")
        im, k, shift = D.fit(src, canvas)
        im.save(trial(v))
        rec[v] = {"scale": k, "shift": shift, "against_pristine": D.stats(src, im)}
    return rec


# ---------------------------------------------------------------------------------------------------------------------

def draw(name: str, tag: str = "") -> int:
    RAW.mkdir(exist_ok=True)
    out = RAW / f"{name}{'_' + tag if tag else ''}.png"
    if out.exists():
        return 0
    if name == "Wrecked_sheet" and not (HERE / "sheet" / "pristine_sheet.png").exists():
        make_sheet()
    imgs = inputs(name)
    for i in imgs:
        if not i.is_file():
            raise SystemExit(f"{name}: input missing: {i}")
    p = prompt(name)
    out.with_suffix(".prompt.txt").write_text(p + "\n\nimages: " + ", ".join(str(i) for i in imgs) + "\n")
    return D.C.codex_one(out, p, imgs)[1]


def accept(name: str, tag: str = "") -> dict:
    FIN.mkdir(exist_ok=True)
    raw = RAW / f"{name}{'_' + tag if tag else ''}.png"
    p = HERE / "accepted.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    if name == "Wrecked_sheet":
        rec = {"raw": raw.stem, "cut": cut_sheet(raw)}
    else:
        level, view = name.split("_")
        src = Image.open(inputs(name)[0]).convert("RGBA")
        im, k, sh = D.fit(src, D.to_canvas(raw))
        im.save(new(level, view))
        rec = {"raw": raw.stem, "scale": k, "shift": sh, "against_its_input": D.stats(src, im)}
    d[name] = rec
    p.write_text(json.dumps(d, indent=1) + "\n")
    return rec


CLAMP_FIX = (
    "Use $imagegen to edit. Image 1 is a mended tar refinery for a RimWorld game, seen from its front. Change ONLY the "
    "big steel C-clamp on the faded-blue housing at the lower left (beside the black tank); keep every other pixel of "
    "the machine as it is. The clamp is wrong now: it lies flat on the front of the housing with nothing between its "
    "jaws. Redraw it so that it plainly GRIPS, like a clamp on the edge of a table: give the housing's lid a thick "
    "overhanging lip at the housing's LEFT edge; the clamp hangs on that LEFT edge; the back of its C-frame stands "
    "OUTSIDE the housing, in front of the black tank, to the left of the housing's edge; its upper arm reaches over "
    "the lid lip and its screw, with a T-handle on top, presses DOWN on the lid; its lower jaw reaches under the lid "
    "lip and presses UP against the housing's wall just below it. The lid lip and the housing's edge are plainly "
    "between the two jaws, squeezed together. The clamp is as big as before. Keep the canvas, the framing, the camera "
    "and the transparent background exactly as in image 1; no text.")


# Added after the blind check of round 1: the judge read Kludged south's own body as "industrial", with only "hints"
# of spacer technology, so the crude repairs did not stand out against a spacer machine under them.
SPACER_SHOW = (
    "Use $imagegen to edit. Image 1 is a spacer-tech tar refinery for a RimWorld game, seen from its front, wrecked and "
    "then forced back to work by scavengers with crude old-world salvage. Image 2 is the same machine as it was built. "
    "Keep EVERY fix of image 1 exactly as it is, in its place: the rust-red plate and yellow ratchet strap on the "
    "column, the oil drum cap, the wooden planks, the black rubber hose with its rag wrap, the yellow gas cylinder, the "
    "car radiator and fan, the riveted dish on the tank, the corrugated sheet, the beige computer box, the blue drum, "
    "every knotted rope and cloth tie, the lamps, the tar. Change only the old machine UNDER the fixes, so that it "
    "plainly reads as a fine SPACER machine of science fiction under the crude repairs: where no fix covers it, show "
    "large areas of the original cracked, scorched white ceramic composite shell of image 2 with its fine panel lines "
    "(rust only in streaks and at the cracks, no longer all over), broken dark LED strips set into the shells, a few "
    "short lengths of those strips glowing cyan again, the dark glass panels cracked, the graphite base plate and "
    "frames scorched. The contrast is the point: crude rusty salvage on a sleek white high-tech machine. Keep the holes "
    "that are still open dark; draw no smoke, steam, flame or glow from a hole. Keep the canvas, the framing, the "
    "camera, the size of every part and the transparent background exactly as in image 1; no text.")


def spacershow(tag: str, base: Path) -> int:
    out = RAW / f"Kludged_south_{tag}.png"
    if out.exists():
        return 0
    imgs = [base, new("Pristine", "south")]
    out.with_suffix(".prompt.txt").write_text(SPACER_SHOW + "\n\nimages: " + ", ".join(map(str, imgs)) + "\n")
    return D.C.codex_one(out, SPACER_SHOW, imgs)[1]


def clampfix(tag: str, base: str = "C") -> int:
    out = RAW / f"Repaired_south_{tag}.png"
    if out.exists():
        return 0
    src = RAW / f"Repaired_south_{base}.png"
    out.with_suffix(".prompt.txt").write_text(CLAMP_FIX + "\n\nimages: " + str(src) + "\n")
    return D.C.codex_one(out, CLAMP_FIX, [src])[1]


# ---------------------------------------------------------------------------------------------------------------------
# The blind check (a judge that drew no picture: Opus through the art evaluation pipeline's own call).

def pic(key: str) -> Path:
    level, view = key.split("_")
    return trial(view) if level == "Trial" else new(level, view)


def truth(key: str) -> str:
    return "Wrecked" if key.startswith("Trial") else key.split("_")[0]


def on_ground(im: Image.Image) -> Image.Image:
    bg = Image.new("RGBA", im.size, B.GROUND + (255,))
    bg.alpha_composite(im)
    return bg


def game_size(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGBA").resize((B.GAME, B.GAME), Image.LANCZOS)
    ys, xs = np.nonzero(np.asarray(im)[..., 3] > 24)
    m = 12
    return on_ground(im).crop((max(0, xs.min() - m), max(0, ys.min() - m), min(B.GAME, xs.max() + m),
                               min(B.GAME, ys.max() + m))).convert("RGB")


def ask(q: str, cwd: Path) -> dict:
    text, meta = runner.call_claude(q, cwd, "opus", timeout=2400)
    (cwd / "reply.txt").write_text(text + "\n\n" + json.dumps(meta, indent=1, default=str) + "\n")
    v = B.last_json(text)
    if v is None:
        return {"error": "NOT JSON", "reply": text[:1500]}
    v["_seconds"] = meta.get("seconds")
    return v


# The clamp question. The owner, about 9:08 PM PST 2026-11-30: "Just please make sure the Clamps are actually applying
# useful pressure to clamp two things together: clamp something shut, clamp two objects together. That's what they're
# for. They are not adhered on the side of a box like an ornament." The question before ("does it grip an edge?")
# passed a clamp hung on a box's side. Now the judge must NAME the two things between the jaws, or the clamp fails.
CLAMP_QUESTION = """List EVERY clamp you can find (C-clamp, G-clamp, hose clamp, pipe clamp, band clamp). A strap, rope
   or cloth tie that goes round parts is NOT a clamp: list it under "cloth_ties". A clamp's job is to press two things
   together, or to hold one thing shut on another. For each clamp, look at what lies BETWEEN its two jaws (for a band
   clamp: what its band squeezes together) and name the TWO separate things that it presses together, each a part you
   can see as its own part (for example "the lid" and "the box's rim", "the patch plate" and "the cracked wall", "the
   hose" and "the pipe stub"). If you cannot name two separate things between its jaws, write "cannot": a clamp stuck
   on the side of a box like an ornament, a jaw in free air, or both jaws on one plain surface. Say whether BOTH jaw pads
   visibly touch the work, and whether the screw is turned tight on the work. Verdict: "holds" (two named things, both
   jaws on the work), "ornament" (you cannot name two things, or it reads as stuck on for decoration), or "loose" (two
   things named, but a jaw is in free air or the screw does not reach the work). An empty list is an answer."""


def clamp_holds(c: dict) -> bool:
    """One clamp of a blind answer passes only when the judge named two separate things between its jaws, both jaws
    touch the work and the screw (if any) is tight. An answer in the old form ("grips") is not a pass of this check."""
    things = [str(c.get(k, "")).strip().lower() for k in ("thing_1", "thing_2")]
    named = all(x and x not in ("cannot", "none", "nothing", "-", "n/a") and not x.startswith("cannot") for x in things)
    return (c.get("verdict") == "holds" and named and things[0] != things[1]
            and str(c.get("both_jaws_touch", "")).lower() == "yes"
            and str(c.get("screw_tight", "")).lower() in ("yes", "no screw"))


def selftest_clamp() -> None:
    """The scoring of the clamp question, red and green: python3 refine.py selftest-clamp."""
    good = {"where": "lid", "thing_1": "the lid", "thing_2": "the box's rim", "both_jaws_touch": "yes",
            "screw_tight": "yes", "verdict": "holds"}
    band = dict(good, thing_1="the hose", thing_2="the pipe stub", screw_tight="no screw")
    assert clamp_holds(good) and clamp_holds(band)
    bad = [dict(good, thing_2="cannot"), dict(good, thing_1=""), dict(good, verdict="ornament"),
           dict(good, both_jaws_touch="no"), dict(good, screw_tight="no"), dict(good, thing_2="the lid"),
           dict(good, thing_2="cannot name a second part"), {"where": "x", "jaws_close_on": "lid lip", "verdict": "grips"}]
    for b in bad:
        assert not clamp_holds(b), b
    print("selftest-clamp: PASS (2 holds, %d refused)" % len(bad))


def one(key: str, rnd: str) -> dict:
    token = secrets.token_hex(4)
    cwd = SCRATCH / f"r{rnd}_{token}"
    cwd.mkdir(parents=True)
    small, large = cwd / f"machine_{token}.png", cwd / f"machine_{token}_large.png"
    game_size(pic(key)).save(small)
    full = Image.open(pic(key)).convert("RGBA")
    ys, xs = np.nonzero(np.asarray(full)[..., 3] > 24)
    on_ground(full).crop((xs.min() - 10, ys.min() - 10, xs.max() + 10, ys.max() + 10)).convert("RGB").save(large)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read {small} with the Read
tool FIRST and answer questions 1 to 4 from it alone. It is a tar refinery building (2 x 4 cells), drawn at the game's own
size (64 px a cell) from the game's building camera, on plain ground. You see it alone: nothing to compare it with.

{B.DEFS}

1. Which of the four levels is it? Name one.
2. Could this picture pass for the Pristine machine? yes or no.
3. What technology does the machine's own original body show: primitive, industrial, or spacer (science fiction: sleek
   composite, LED light strips, status lights)? And does it still read as a refinery of tar or oil?
4. Does it have a flaw that would stop it in a game: a broken or unreadable picture, a wrong camera, a part floating or
   disconnected, text or a frame in the picture, smoke, flame or sparks drawn in the picture? Polish is not a flaw.

Then read {large}, the same picture at full size, and answer question 5 from it.
5. {CLAMP_QUESTION}

Answer with ONE JSON object and nothing else:
{{"level": "Wrecked|Kludged|Repaired|Pristine", "could_pass_for_pristine": "yes|no", "confidence": "high|medium|low",
"technology": "primitive|industrial|spacer", "reads_as_refinery": "yes|no", "seen": "what decided the level, in one or
two sentences", "flaws": ["..."], "polish": ["..."],
"clamps": [{{"where": "", "thing_1": "", "thing_2": "", "both_jaws_touch": "yes|no",
"screw_tight": "yes|no|no screw", "verdict": "holds|ornament|loose"}}], "cloth_ties": ["..."]}}"""
    v = ask(q, cwd)
    lv = truth(key)
    return {"key": key, "token": token, "truth": lv, **v, "named_right": v.get("level") == lv,
            "pass_ok": lv == "Pristine" or str(v.get("could_pass_for_pristine", "")).lower() == "no",
            "clamps_ok": all(clamp_holds(c) for c in v.get("clamps", []))}


def judge(rnd: str, keys: list[str]) -> None:
    random.shuffle(keys)
    JUDGE.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda k: one(k, rnd), keys))
    for r in res:
        (JUDGE / f"blind_{r['key']}_r{rnd}.json").write_text(json.dumps(r, indent=1) + "\n")
        print(f"{r['key']:16s} -> {r.get('level')!s:9s} pass-for-pristine {r.get('could_pass_for_pristine')} tech "
              f"{r.get('technology')} refinery {r.get('reads_as_refinery')} named_right={r['named_right']} "
              f"pass_ok={r['pass_ok']} clamps_ok={r['clamps_ok']} clamps={[c.get('verdict') for c in r.get('clamps', [])]}"
              f" flaws={r.get('flaws')}", flush=True)


def turning(which: str, rnd: str) -> None:
    """The turning check of the run before (blind.py rotation): the four facings of one set beside the story table."""
    level = "Wrecked" if which == "Trial" else which
    cwd = SCRATCH / f"turning_{which}_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    paths = []
    for v in VIEWS:
        p = cwd / f"{level}_{v}.png"
        on_ground(Image.open(pic(f"{which}_{v}")).convert("RGBA")).convert("RGB").save(p)
        paths.append(p)
    table = (OLD4 / "story_table.md").read_text()
    if level == "Pristine":
        forms = ("- every place is whole and factory-new: the same spacer finish, the same LED strips, lights and "
                 "panels on the same parts in every facing")
    else:
        forms = "\n".join(f"- {s['site']} ({_despace(s['where'])}): {form(s, level)}" for s in S.SITES)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read these four pictures with
the Read tool: {', '.join(str(p) for p in paths)}. They are meant to be ONE tar refinery building (footprint 2 x 4 cells)
at the {level} level, in its four facings, from the game's building camera (orthographic, about 35 degrees above the
horizon).

Facings follow RimWorld rotation: south = its front; east = turned to face east, so the camera sees the machine's LEFT end
(the end on the left of the south picture: the black feed tank); north = its back, left and right ends swapped;
west = turned to face west, the camera sees its RIGHT end (the tank frame and the chimney).

The places on the machine, and what each place carries at this level:
{forms}

Where each place shows in each facing (full, partial at an edge, or hidden), from the machine's 3D part map:
{table}

Answer:
1. Is each large wound, fix, patch or feature in the place that the table gives it, in each facing that shows that place,
   and on the right side of the machine for that facing? Name every disagreement.
2. Are the four pictures one machine (same parts, same places, same look and finish)? YES, NO or PARTLY.
3. Any flaw that would stop a picture in a game? Polish is not a flaw.

Answer with ONE JSON object and nothing else:
{{"rotation": "SENSIBLE|MOSTLY|NOT_SENSIBLE", "disagreements": [{{"site": "", "facing": "", "seen": "",
"severity": "flaw|polish"}}], "one_machine": "YES|NO|PARTLY", "seen": "...", "flaws": ["..."], "polish": ["..."]}}"""
    v = ask(q, cwd)
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"turning_{which}_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    print(json.dumps(v, indent=1))


def machine(rnd: str) -> None:
    """The four new levels of the south facing, unlabelled and shuffled: is this one machine in four states?"""
    order = ["Wrecked", "Kludged", "Repaired", "Pristine"]
    random.shuffle(order)
    cwd = SCRATCH / f"machine_south_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    tiles = [game_size(new(lv, "south")) for lv in order]
    h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + 20 * 5, h + 40), B.GROUND)
    x = 20
    for t in tiles:
        sheet.paste(t, (x, 20 + h - t.height))
        x += t.width + 20
    p = cwd / "four.png"
    sheet.save(p)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read the picture {p} with the
Read tool. It shows four pictures side by side (A, B, C, D from left to right), at the game's own size, from the same
camera. They are meant to be ONE tar refinery building (2 x 4 cells) in four states of ruin and repair.

{B.DEFS}

1. Is this one machine in four states (same parts in the same places, same camera, same footprint)? YES, NO or PARTLY.
2. Map A, B, C, D to Wrecked, Kludged, Repaired, Pristine.
3. Any flaw that would stop a picture in a game? Polish is not a flaw.

Answer with ONE JSON object and nothing else:
{{"one_machine": "YES|NO|PARTLY", "seen": "...", "map": {{"A": "", "B": "", "C": "", "D": ""}}, "flaws": ["..."],
"polish": ["..."]}}"""
    v = ask(q, cwd)
    v["_truth"] = dict(zip("ABCD", order))
    v["_map_right"] = v.get("map") == v["_truth"]
    (JUDGE / f"machine_south_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    print(json.dumps(v, indent=1))


# ---------------------------------------------------------------------------------------------------------------------
# What a later animated layer draws on top of each picture: by part name of PARTS, per level, per facing.

EMITTERS = {
    "Pristine": [("column", "a slow pulse along the cyan LED rings (moving light)"),
                 ("pump_box", "status lights that blink (moving light)"),
                 ("chimney", "a faint heat shimmer at its top while the machine works")],
    "Wrecked": [],
    "Kludged": [("column", "smoke and a flickering orange glow from the open part of the column wound"),
                ("column_cap", "smoke curling from under the oil drum that replaces the cap"),
                ("chimney", "black smoke from the stovepipe top"),
                ("drop_pipe", "a tar drip from the hose's rag-wrapped joint (the hose replaces overhead_pipe and "
                              "drop_pipe)"),
                ("pump_box", "the salvaged computer's lamps blinking (moving light)"),
                ("feed_tank", "tar weeping from the seams of the riveted end dish")],
    "Repaired": [("chimney", "thin grey smoke from its top while the machine works"),
                 ("column", "the surviving cyan LED ring pulsing, broken where the olive patch cuts it (moving light)"),
                 ("pump_box", "status lights that blink (moving light)")],
}


def emitter_table() -> str:
    rows = json.loads((OLD4 / "story_table.json").read_text())
    part_site = {}
    for s in S.SITES:
        for p in s["parts"]:
            part_site.setdefault(p, s["site"])
    lines = ["| level | part (PARTS) | what moves | south | east | north | west |", "|---|---|---|---|---|---|---|"]
    for level, items in EMITTERS.items():
        if not items:
            lines.append(f"| {level} | none | the wreck is dead: nothing moves | | | | |")
        for part, what in items:
            site = part_site.get(part)
            if part == "column":       # the wound shows where the wound is; an LED ring round the column shows always
                site = "column_wound" if level == "Kludged" else "column_top"
            vis = []
            for v in VIEWS:
                r = next((r for r in rows if r["site"] == site and r["view"] == v), None)
                vis.append(r["visible"] if r else "full")
            lines.append(f"| {level} | {part} | {what} | " + " | ".join(vis) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------------
# The pick image.

BG, PANEL, TXT, DIM, BAD, GOOD = (42, 30, 22), (62, 46, 34), (240, 228, 204), (232, 178, 96), (226, 84, 64), (150, 200, 120)


def font(sz, bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
                              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", sz)


def last_blind(key: str) -> dict | None:
    for rnd in ("2", "1"):
        p = JUDGE / f"blind_{key}_r{rnd}.json"
        if p.exists():
            return json.loads(p.read_text())
    return None


def turning_flaws(which: str, view: str) -> list[str]:
    for rnd in ("2", "1"):
        p = JUDGE / f"turning_{which}_r{rnd}.json"
        if p.exists():
            d = json.loads(p.read_text())
            return [x["seen"] for x in d.get("disagreements", []) if x.get("severity") == "flaw" and x.get("facing") == view]
    return []


def crop_machine(path: Path, pad: int = 14) -> Image.Image:
    im = Image.open(path).convert("RGBA")
    ys, xs = np.nonzero(np.asarray(im)[..., 3] > 40)
    return im.crop((xs.min() - pad, ys.min() - pad, xs.max() + pad, ys.max() + pad))


def pick(out: Path) -> None:
    sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art"))
    import scale_panel as SP
    big, small = 0.62, 0.30            # 1024-canvas px -> pick px for the large picture and for "before" (rows 2, 3)
    big1, small1 = 0.50, 0.25          # row 1 holds four levels and four "before" pictures in one line
    W = 2480
    rows_h = []
    im = Image.new("RGBA", (W, 4200), BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Tar refinery, refine round: clamps that grip, a spacer-tech Pristine, no smoke or flame drawn",
           font=font(38, True), fill=TXT)
    d.multiline_text((30, 74), "Rows 1 to 3 are large pictures for looking. The strip at the bottom is every picture at "
                     "true scale beside a vanilla human (100 px a cell).\nUnder each picture: what a blind judge named it "
                     "(seeing it alone at the game's size) and what it said of every clamp.", font=font(22), fill=DIM,
                     spacing=4)
    y = 150

    def caption(key: str, x: int, yy: int, level: str) -> None:
        a = last_blind(key)
        if not a:
            d.text((x + 4, yy), "blind check: not run", font=font(18), fill=BAD)
            return
        ok = a.get("named_right") and a.get("pass_ok")
        t = f"blind: \"{a.get('level')}\"" + ("" if level == "Pristine" else
                                                f", passes for pristine: {a.get('could_pass_for_pristine')}")
        t += f"\ntechnology: {a.get('technology')}"
        cl = a.get("clamps", [])
        t += "\nclamps: " + (", ".join(c.get("verdict", "?") for c in cl) if cl else "none")
        for c in cl:                     # name where each clamp that does not grip is, so he can find it
            if c.get("verdict") != "grips":
                t += f"\n  {c.get('verdict')}: {c.get('where', '')[:44]}"
        d.multiline_text((x + 4, yy), t, font=font(18), fill=GOOD if ok and a.get("clamps_ok") else BAD, spacing=2)

    # Row 1: the four levels, south, large, each with its "before"
    d.text((30, y), "Row 1. The four levels, south facing (large), each beside the picture you judged this morning "
           "(small, \"before\")", font=font(28, True), fill=TXT)
    y += 48
    x = 30
    tallest = 0
    for level in ("Wrecked", "Kludged", "Repaired", "Pristine"):
        a = crop_machine(new(level, "south"))
        a = a.resize((round(a.width * big1), round(a.height * big1)), Image.LANCZOS)
        b = crop_machine(before(level, "south"))
        b = b.resize((round(b.width * small1), round(b.height * small1)), Image.LANCZOS)
        d.text((x, y), level, font=font(30, True), fill=TXT)
        d.rectangle((x, y + 40, x + a.width - 1, y + 40 + a.height - 1), fill=PANEL + (255,))
        im.alpha_composite(a, (x, y + 40))
        bx = x + a.width + 6
        d.rectangle((bx, y + 40 + a.height - b.height, bx + b.width - 1, y + 40 + a.height - 1), fill=(52, 40, 30, 255))
        im.alpha_composite(b, (bx, y + 40 + a.height - b.height))
        d.text((bx + 4, y + 40 + a.height - b.height - 24), "before", font=font(18, True), fill=DIM)
        caption(f"{level}_south", x, y + 40 + a.height + 6, level)
        tallest = max(tallest, a.height)
        x = bx + b.width + 26
    y += 40 + tallest + 100

    def row(title: str, keys: list[tuple[str, Path, str]], which: str) -> None:
        nonlocal y
        d.text((30, y), title, font=font(28, True), fill=TXT)
        y += 48
        x = 30
        th = 0
        for key, path, view in keys:
            a = crop_machine(path)
            a = a.resize((round(a.width * big), round(a.height * big)), Image.LANCZOS)
            d.text((x, y), view, font=font(26, True), fill=TXT)
            d.rectangle((x, y + 36, x + a.width - 1, y + 36 + a.height - 1), fill=PANEL + (255,))
            im.alpha_composite(a, (x, y + 36))
            fl = turning_flaws(which, view)
            if fl:
                d.rectangle((x, y + 36, x + a.width - 1, y + 36 + a.height - 1), outline=BAD + (255,), width=5)
                d.text((x + 8, y + 44), "turning flaw", font=font(20, True), fill=BAD)
            caption(key, x, y + 36 + a.height + 6, truth(key) if not key.startswith("Pristine") else "Pristine")
            th = max(th, a.height)
            x += max(a.width, 330) + 30      # a narrow end view still leaves its caption the room it needs
        y += 36 + th + 96

    row("Row 2. The new Pristine in four facings (south, east, north, west)",
        [(f"Pristine_{v}", new("Pristine", v), v) for v in VIEWS], "Pristine")
    row("Row 3. The Wrecked trial: the four Pristine facings degraded together, in ONE edit of one 2 x 2 sheet",
        [(f"Trial_{v}", trial(v), v) for v in VIEWS], "Trial")

    # The true-scale strip: 100 px a cell, the refinery canvas at 170 px a cell.
    d.text((30, y), "True scale: every picture beside a vanilla human, 100 px a cell", font=font(28, True), fill=TXT)
    y += 48
    K = 100 / 170
    hum, m, hoff = SP.human_sprite(100)
    x = 30
    strip = [new(lv, "south") for lv in ("Wrecked", "Kludged", "Repaired", "Pristine")] + \
            [new("Pristine", v) for v in VIEWS[1:]] + [trial(v) for v in VIEWS]
    hmax = 0
    pics = []
    for p in strip:
        c = crop_machine(p, 4)
        pics.append(c.resize((round(c.width * K), round(c.height * K)), Image.LANCZOS))
        hmax = max(hmax, pics[-1].height)
    base = y + max(hmax, hum.height) + 10

    def human(at: int) -> None:          # the human starts every line of the strip, feet on the line's base
        im.alpha_composite(hum, (30, at - hum.height + (hum.height - m - hoff) // 3))

    human(base)
    x += m + 30
    for c in pics:
        if x + c.width > W - 20:
            x = 30 + m + 30
            base += hmax + 30
            human(base)
        im.alpha_composite(c, (x, base - c.height))
        x += c.width + 14
    y = base + 40
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


def main(argv):
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else ""
    args = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--tag")]
    cmd = args[0] if args else ""
    if cmd == "prompt":
        print(prompt(args[1]))
    elif cmd == "draw":
        names = args[1:]
        with ThreadPoolExecutor(6) as ex:
            for n, rc in zip(names, ex.map(lambda n: draw(n.split("@")[0], n.split("@")[1] if "@" in n else tag),
                                           names)):
                print(n, "rc", rc, flush=True)
    elif cmd == "accept":
        print(json.dumps(accept(args[1], tag), indent=1))
    elif cmd == "clampfix":
        with ThreadPoolExecutor(4) as ex:
            print(list(ex.map(lambda t: (t, clampfix(t)), args[1:])))
    elif cmd == "spacershow":
        base = new("Kludged", "south")
        with ThreadPoolExecutor(4) as ex:
            print(list(ex.map(lambda t: (t, spacershow(t, base)), args[1:])))
    elif cmd == "sheet":
        print(make_sheet())
    elif cmd == "judge":
        judge(args[1], args[2:])
    elif cmd == "turning":
        turning(args[1], args[2])
    elif cmd == "machine":
        machine(args[1])
    elif cmd == "emitters":
        print(emitter_table())
    elif cmd == "pick":
        pick(Path(args[1]))
    elif cmd == "selftest-clamp":
        selftest_clamp()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
