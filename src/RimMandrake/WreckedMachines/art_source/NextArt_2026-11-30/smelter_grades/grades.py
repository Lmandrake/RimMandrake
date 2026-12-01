#!/usr/bin/env python3
"""The automated smelter of Wrecked Machines in the grades Wrecked, Kludged and Refurbished, drawn from his Pristine
pick C (Graphite and copper), in the four facings, as one machine.

Item RIMMANDRAKE_DRAW_SMELTER_THREE_GRADES_FROM_HIS_PRISTINE_PICK_C. The owner, about 9:53 PM PST 2026-11-30: "I pick C
Graphite & copper for Wrecked Machines smelter." The method is the tar refinery's
(skills/generating-rimworld-sprites/references/one_machine_grades_and_facings.md): the story sites first (offline); each
worn grade on the south facing alone, chained (Wrecked from Pristine, Kludged from Wrecked, Refurbished from Kludged);
then the other three facings of each grade in ONE edit of a 2 x 2 sheet of the four Pristine facings, with the accepted
south of the grade as the model of each wound; blind judges that drew nothing; one pick image.

Files and defs still say Repaired for the grade Refurbished; the pictures here say Refurbished. Nothing here writes the
mod's Textures tree, a def or C#: his look decides.

    grades.py story                          the story table (sites x facings) -> story_table.md
    grades.py prompt <name>                  print a prompt (<Grade>_south or <Grade>_sheet)
    grades.py draw <name>@<tag> ...          raw Codex edits, in parallel (skips one that exists)
    grades.py look <out.png> <raw>...        a contact sheet of raw candidates, for the maker's eye
    grades.py accept <name> <tag>            fit a south / cut a sheet -> pictures/Smelter_<Grade>_<view>.png
    grades.py judge-facing <view> <round>    blind: the four grades of one facing, shuffled (level, brief, clamps,
                                             wounds in one place across the grades)
    grades.py judge-turning <grade> <round>  blind: the four facings of one grade beside the story table
    grades.py pick <out.png>                 the owner's pick image
    grades.py selftest                       the pass rules, red and green
"""
from __future__ import annotations

import json
import random
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
PRI = HERE.parent / "smelter_pristine"
sys.path.insert(0, str(PRI))
import pristine as P  # noqa: E402  (codex_one, font, on_ground, at_ppc, last_json, the Utils paths)

REPO = P.REPO
STORE = Path("/mnt/d/ClaudeWork/rimmandrake/art/smelter_grades_2026-11-30")   # agent storage: raw outputs, sheets
RAW, INP = STORE / "raw", STORE / "inputs"
FIN, JUDGE, PROMPTS = HERE / "pictures", HERE / "judge", HERE / "prompts"
SCRATCH = Path("/mnt/d/ClaudeWork/rimmandrake/blind_smelter_grades")
VIEWS = P.VIEWS
GRADES = ["Wrecked", "Kludged", "Refurbished"]
ALL = GRADES + ["Pristine"]
PREV = {"Wrecked": "Pristine", "Kludged": "Wrecked", "Refurbished": "Kludged"}


def pic(grade: str, view: str) -> Path:
    if grade == "Pristine":
        return PRI / "pictures" / f"Smelter_PristineC_{view}.png"
    return FIN / f"Smelter_{grade}_{view}.png"


# ---------------------------------------------------------------------------------------------------------------------
# The story sites. A site is one place on the machine; each worn grade has one form of it. Places are named by the
# south picture. The camera looks almost straight down (the VFE camera, kept by set C), so every site shows in every
# facing; a facing only moves it. RimWorld turns the machine: east = front to the right, north = front to the top,
# west = front to the left. A place at the south picture's LEFT goes to the BOTTOM in east, to the RIGHT in north and to
# the TOP in west.

SITES = [
    {"site": "input_left", "part": "the input conveyor bay on the machine's front-left",
     "where": {"south": "the LEFT one of the three input bays along the bottom edge",
               "east": "the BOTTOM one of the three input bays stacked down the right edge",
               "north": "the RIGHT one of the three input bays along the top edge",
               "west": "the TOP one of the three input bays stacked down the left edge"},
     "Wrecked": "this input bay is smashed: its belt torn out, bare broken rollers in a dark empty trough, its lip bent "
                "up, its arrow lamp dark cracked glass",
     "Kludged": "a strip of patched rubber mat and old wooden planks lies in the empty trough as a belt, tied to the "
                "bay's two side rails with knotted rope at both ends; its arrow lamp is replaced by a hand-painted "
                "yellow arrow on a scrap plate bolted to the bent lip",
     "Refurbished": "a new belt of tan canvas (not the black rubber of the other bays) on new rollers; the bent lip is "
                    "cut away and replaced by a welded olive-green primer plate; a new plain amber arrow lamp in a "
                    "boxy steel housing, lit"},
    {"site": "output", "part": "the output conveyor bay at the machine's back",
     "where": {"south": "the output bay at the TOP edge, middle", "east": "the output bay on the LEFT edge, middle",
               "north": "the output bay at the BOTTOM edge, middle", "west": "the output bay on the RIGHT edge, middle"},
     "Wrecked": "the output bay's housing is ripped open and its belt hangs out, snapped; its green arrow lamp smashed "
                "dark",
     "Kludged": "a bent sheet of rusty corrugated tin lies over the bay as a roof, wired down to the bay's two side "
                "rails with twisted wire; the snapped belt is knotted back together; a small caged work lamp hangs "
                "from the tin, lit",
     "Refurbished": "a new boxy housing of bare galvanised sheet steel with lumpy weld seams over the bay; the belt "
                    "whole; a new green arrow lamp, lit"},
    {"site": "coils_back_right", "part": "the bank of three coil housings in the machine's back-right corner",
     "where": {"south": "the coil bank in the TOP-RIGHT corner", "east": "the coil bank in the TOP-LEFT corner",
               "north": "the coil bank in the BOTTOM-LEFT corner", "west": "the coil bank in the BOTTOM-RIGHT corner"},
     "Wrecked": "this coil bank is blown apart: one of its three housings is GONE (a dark empty socket in the deck), "
                "the other two are cracked open, their smoked glass shattered, copper windings torn out and hanging, "
                "everything scorched black",
     "Kludged": "the missing coil is replaced by a rusty old car alternator bolted into the socket; the two cracked "
                "housings are wrapped in grey cloth tied with knotted strips; an orange extension cable runs from "
                "the alternator across the deck to the dome",
     "Refurbished": "three new coil housings of mismatched brass and olive-green paint (not the graphite of the other "
                    "bank), held down by big hex bolts, the copper windings behind plain clear glass"},
    {"site": "dome_hole", "part": "the dome's shell on its side toward the blasted back-right coil bank",
     "where": {"south": "on the dome's shell, its UPPER-RIGHT side (toward the top-right coil bank)",
               "east": "on the dome's shell, its UPPER-LEFT side (toward the top-left coil bank)",
               "north": "on the dome's shell, its LOWER-LEFT side, on the dome's front face (toward the bottom-left "
                        "coil bank)",
               "west": "on the dome's shell, its LOWER-RIGHT side, on the dome's front face (toward the bottom-right "
                       "coil bank)"},
     "Wrecked": "a big jagged hole torn through the dome's shell, its edges peeled outward, dark inside, black scorch "
                "streaks spreading from it",
     "Kludged": "a dented rust-red steel plate bolted crookedly over that hole, its edges not following the dome's "
                "curve, the gaps round it stuffed with rags",
     "Refurbished": "a wrong-colour curved patch of olive-green primer steel welded over that place with a thick "
                    "lumpy weld bead and a ring of big hex bolts"},
    {"site": "cap", "part": "the triangular cap block on top of the dome",
     "where": {v: "on the dome's top, in the middle" for v in VIEWS},
     "Wrecked": "the cap block is torn off: a ragged dark socket with a bent stub",
     "Kludged": "an upturned rusty cooking pot sits over the socket in place of the cap, bolted on; a black rubber hose "
                "runs from the pot's spout down the dome, held on the spout by a hose-clamp band",
     "Refurbished": "a new cap block of bare bronze, ROUND instead of triangular, welded on"},
    {"site": "ring", "part": "the ring of heat segments round the dome's lower edge",
     "where": {v: "round the dome's lower edge" for v in VIEWS},
     "Wrecked": "every heat segment is dead and dark; several are smashed out, leaving empty sockets",
     "Kludged": "the ring glows only in part: a few segments lit dim orange, two segments replaced by mismatched bulbs "
                "(one white, one red), the rest dark",
     "Refurbished": "every heat segment glows amber again, a few of them in new frames of bare bronze"},
    {"site": "side_left", "part": "the side panel of the deck on the machine's left side",
     "where": {"south": "the deck's LEFT edge, midway between the top-left coil bank and the bottom-left input bay",
               "east": "the deck's BOTTOM edge, midway between the bottom-left coil bank and the bottom input bay",
               "north": "the deck's RIGHT edge, midway between the bottom-right coil bank and the top-right input bay",
               "west": "the deck's TOP edge, midway between the top-right coil bank and the top input bay"},
     "Wrecked": "the side panel is torn off: a dark cavity with cut cables spilling out; the readout screen smashed",
     "Kludged": "a yellow-and-black hazard-striped scrap plate is wired over the cavity through holes drilled in the "
                "plate and in the deck frame, cut cables still spilling past its edge; an old beige computer box with "
                "a small green screen is tied on beside it with cloth strips round the box and the deck rail",
     "Refurbished": "a flat welded plate of rust-orange primer over the cavity; a new boxy grey readout bolted on, "
                    "its small screen lit green"},
]

UNHURT = {
    "Wrecked": "The other coil bank (the one that is not blasted) is dirty, its glass cracked and its coils dark, but "
               "all three housings are there. The other two input bays and their belts are rusty and jammed with "
               "grit, their arrow lamps dark but their arrow shapes still visible.",
    "Kludged": "The other coil bank is dirty and dark. The other two input bays run, rusty, their amber arrow lamps lit "
               "dim.",
    "Refurbished": "The other coil bank is cleaned, its graphite scuffed. The other two input bays are cleaned, their "
                   "amber arrow lamps lit.",
}

OTHER_BANK = {"south": "TOP-LEFT", "east": "BOTTOM-LEFT", "north": "BOTTOM-RIGHT", "west": "TOP-RIGHT"}

SURFACE = {
    "Wrecked": ("The WHOLE machine is an ancient, scavenged, abused wreck that survived a devastating blast at its "
                "back-right corner: the graphite armour is dented, cracked and scorched; where paint is gone the steel "
                "is deep orange-brown rust; black soot and grime streak every part; the titanium dome is dull, dented "
                "and soot-blackened; every cyan LED line, lamp and screen is DEAD: dark, cracked glass, no light at "
                "all. Parts are missing, so the outline is broken and gappy. It is utterly dead, a broken memory of "
                "a fine machine that keeps only enough of its shape to show what it was."),
    "Kludged": ("The SAME wreck forced back to work by scavengers with the WRONG things: plain old-world rusty steel, "
                "bolts, rubber hoses, a car part, cooking pots, scrap tin, rope, wire and knotted cloth strips. Rust, "
                "soot and cracked dark graphite stay everywhere that no fix covers. Every fix is plainly the wrong "
                "part, of the wrong colour, size and age. Loose cables and hoses run between the parts. It works, "
                "badly: a caged work lamp and a few short broken lengths of the old cyan LED lines are lit; the open "
                "holes are dark."),
    "Refurbished": ("The SAME machine, whole and closed again, plainly mended by people who did not understand it: "
                    "the old dark graphite armour, copper coils and cyan LED lines survive in pieces between big, "
                    "clean patches of crude baseline technology in mismatched colours and finishes (olive-green "
                    "primer, rust-orange primer, bare galvanised steel, bronze), thick lumpy weld beads, rows of big "
                    "hex bolts. The surviving cyan LED lines glow steady; broken lengths are replaced by plain amber "
                    "strips. No rope, no cloth, no wire ties, no hoses, no leaks and no open holes. It is clean and "
                    "working, and still reads at a glance as wrong, nothing like the factory-new machine."),
}

TIES = {
    "Wrecked": "",
    "Kludged": ("Every rope, cloth strip, wire or band holds TWO named things together or holds one thing shut: a rope "
                "tied from the plank belt to the bay's rail, wire from the scrap plate to the deck frame, a hose-clamp "
                "band round the hose where it meets the pot's spout. Draw NO other clamp. A tie or clamp stuck on the "
                "side of a box like an ornament is wrong. "),
    "Refurbished": "Draw NO clamp, strap or tie: every mend is welded or bolted. ",
}

STEADY = ("Draw no smoke, no steam, no flame, no sparks and no glow from inside a hole; a steady lamp, LED, bulb or "
          "screen may be lit (a later animated layer adds smoke and flame).")

CAM = ("Keep the canvas, the framing and the camera exactly as in image 1: the RimWorld building camera of image 1, "
       "looking down from the front and above, so the deck and conveyors are seen from above and the dome shows its "
       "top and its front face; the dome and its ring are drawn the same way in every facing, lit from the top front. "
       "Painterly-realistic RimWorld mod art, a few bold readable shapes, strong value and colour contrast, NO drawn "
       "black outline. Real transparent background (alpha channel), no ground, no cast shadow, no text, no frame. The "
       "grade must read LOUDLY at a glance even when the picture is shown small: make the changes big and bold, not "
       "fine detail.")

OUTLINE = {
    "Wrecked": "Every part that remains sits in its place from image 1, at the same size. Where a part is gone, the "
               "outline of the machine has a gap; the broken outline is wanted. Every fallen piece lies ON the deck, "
               "inside the outline, never beside the machine.",
    "Kludged": "Every part keeps its place, at the same size. The added salvage may stick out a little past the "
               "outline. Every loose piece lies ON the deck.",
    "Refurbished": "Every part keeps its place, at the same size. Clumsy boxy bulges may stick out a little past the "
                   "outline.",
}

HOLD = ("Image {n} is this machine as it was built, from the same camera, shown ONLY for the size, shape and place of "
        "each part: every part of your picture keeps exactly the width, height and place it has in image {n}; no part "
        "grows. Take none of its clean finish. ")

LEAD_SOUTH = {
    "Wrecked": ("Image 1 is a factory-new automated smelter for a RimWorld game (dark graphite and gunmetal armour, "
                "polished copper magnet coils behind smoked glass, a dark titanium furnace dome with a glowing amber "
                "heat ring, thin cyan LED status lines), in its south facing. Redraw it as the WRECK of this same "
                "machine. Repaint the WHOLE machine: no surface stays clean or as it is in image 1. "),
    "Kludged": ("Image 1 is the wreck of an automated smelter for a RimWorld game, in its south facing. Redraw this "
                "same wreck forced back to life by desperate scavengers with the wrong salvage. Each fix sits ON the "
                "wound that it fixes, in image 1's place. Repaint the WHOLE machine. "),
    "Refurbished": ("Image 1 is an automated smelter for a RimWorld game, in its south facing, that scavengers forced "
                    "back to work with salvage. Redraw this same machine after its resurrection is complete: the rope, "
                    "cloth, wire, hoses and open holes are gone, and each wrong fix is now a permanent mend that is "
                    "still plainly wrong, in the same place. Repaint the WHOLE machine. "),
}


def site_items(grade: str, view: str) -> str:
    return " ".join(f"At {s['where'][view]} ({s['part']}): {s[grade]}." for s in SITES)


def south_prompt(grade: str) -> str:
    hold = HOLD.format(n=2) if grade != "Wrecked" else ""
    return ("Use $imagegen to edit. " + LEAD_SOUTH[grade] + hold + SURFACE[grade] + " Each of these places carries its "
            "own big change, in this place on the machine: " + site_items(grade, "south") + " " + UNHURT[grade]
            + f" The other coil bank is in the {OTHER_BANK['south']} corner. " + OUTLINE[grade] + " " + TIES[grade]
            + STEADY + " " + CAM)


# ---------------------------------------------------------------------------------------------------------------------
# The sheet: the four Pristine facings, each cropped to its machine, at ONE scale, in a 2 x 2 sheet.

CELL = 640
SHEET_ORDER = {"south": (0, 0), "east": (1, 0), "north": (0, 1), "west": (1, 1)}
WORDS = {"south": "top left: its SOUTH facing, its front (the three input bays) toward the bottom",
         "east": "top right: its EAST facing, turned so its front (the three input bays) faces right",
         "north": "bottom left: its NORTH facing, turned so its front (the three input bays) faces up",
         "west": "bottom right: its WEST facing, turned so its front (the three input bays) faces left"}

EVERY = {
    "Wrecked": ("These wounds are the SAME in all four pictures, so draw each of them in every picture, turned with the "
                "machine: the coil bank at the machine's back-right corner is blown apart with ONE of its three housings "
                "gone; the dome has a big jagged dark hole on its side toward that blasted coil bank; the dome's cap "
                "block is torn off; the heat ring is dead and dark with segments smashed out; the input bay at the "
                "machine's front-left has its belt torn out; the output bay is ripped open, its belt snapped; the "
                "deck's side panel on the machine's left side is torn off; every light is dead. "),
    "Kludged": ("These fixes are the SAME in all four pictures, so draw each of them in every picture, turned with the "
                "machine: the rusty car alternator in the blasted coil bank at the machine's back-right corner; the "
                "crooked rust-red plate over the dome's hole on its side toward that coil bank; the upturned rusty "
                "pot on the dome's top with its black hose; the plank-and-mat belt tied into the front-left input bay "
                "and its hand-painted yellow arrow; the corrugated tin roof wired over the output bay with its lit work "
                "lamp; the hazard-striped plate and the beige computer box on the machine's left side; the ring lit "
                "only in part with a white and a red bulb. "),
    "Refurbished": ("These mends are the SAME in all four pictures, so draw each of them in every picture, turned with "
                    "the machine: the brass and olive-green coil housings at the machine's back-right corner; the "
                    "olive-green welded patch on the dome's side toward that coil bank; the round bronze cap on the "
                    "dome's top; the tan canvas belt and olive-green lip plate of the front-left input bay; the "
                    "galvanised boxy housing over the output bay; the rust-orange plate and grey readout on the "
                    "machine's left side; the whole ring lit amber. "),
}

PASSED = ("Image 2 is the SOUTH facing of this machine at this grade, ALREADY DRAWN and accepted: copy from image 2 "
          "every wound, fix and mend, its look, material, colour and size, onto the SAME part in each picture of the "
          "sheet, turned with the machine. ")

FORM_B = ("The TOP LEFT picture of image 1 is the south facing ALREADY DRAWN at this grade (the same picture as image "
          "2): keep it exactly as it is. Redraw the OTHER THREE pictures, which still show the machine as it was built, "
          "to this grade, so that each of their wounds, fixes and mends agrees with the top left picture. ")

GRADE_WORD = {"Wrecked": "the WRECK of this one machine", "Kludged": "this one machine KLUDGED back to life by "
              "scavengers with the wrong salvage", "Refurbished": "this one machine REFURBISHED: its resurrection "
              "complete, mended by people who did not understand it"}


def sheet_prompt(grade: str) -> str:
    per = [f"In the {WORDS[v].split(':')[0]} picture ({WORDS[v].split(': ', 1)[1]}): {site_items(grade, v)} "
           f"(the other coil bank is in its {OTHER_BANK[v]} corner)." for v in VIEWS if v != "south"]
    return ("Use $imagegen to edit. Image 1 is ONE sheet of four pictures of the SAME automated smelter for a RimWorld "
            "game, from the same camera, in its four facings: " + "; ".join(WORDS[v] for v in VIEWS) + ". "
            + FORM_B + "Draw the three other pictures as " + GRADE_WORD[grade] + ", so that every wound, fix and "
            "mend is the same one on the same part in all four pictures, turned with the machine. Keep the sheet: four "
            "pictures in the same four places, each at the same size and in the same view as in image 1, with "
            "transparent space between them. Repaint the WHOLE machine in each picture you redraw. " + PASSED
            + SURFACE[grade] + " " + EVERY[grade] + "The places, per picture: " + " ".join(per) + " " + UNHURT[grade]
            + " Every part sits in its place, at its size. Every loose piece lies ON the deck, inside its picture, "
            "never between the pictures. " + TIES[grade] + STEADY + " "
            + CAM.replace("Keep the canvas, the framing", "Keep the sheet, each picture's framing"))


def solid_box(a: np.ndarray, thr: int = 24) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(a > thr)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def sheet_layout() -> dict:
    """One scale for the four Pristine facings (a part is as big in each picture), each centred in its cell."""
    box = {v: solid_box(np.asarray(Image.open(pic("Pristine", v)).convert("RGBA"))[..., 3]) for v in VIEWS}
    m = 20
    big = max(max(b[2] - b[0], b[3] - b[1]) + 2 * m for b in box.values())
    s = (CELL - 24) / big
    lay = {}
    for v, (x0, y0, x1, y1) in box.items():
        cx, cy = SHEET_ORDER[v]
        w, h = round((x1 - x0 + 2 * m) * s), round((y1 - y0 + 2 * m) * s)
        lay[v] = {"crop": [x0 - m, y0 - m, x1 + m, y1 + m], "size": [w, h],
                  "at": [cx * CELL + (CELL - w) // 2, cy * CELL + (CELL - h) // 2]}
    return {"scale": s, "cells": lay}


def make_sheet(grade: str) -> Path:
    INP.mkdir(parents=True, exist_ok=True)
    lay = sheet_layout()
    sheet = Image.new("RGBA", (2 * CELL, 2 * CELL))
    for v, c in lay["cells"].items():
        src = pic(grade, "south") if v == "south" else pic("Pristine", v)
        im = Image.open(src).convert("RGBA")
        if v == "south":                         # the accepted grade south, fitted onto the Pristine canvas already
            pass
        tile = im.crop(tuple(c["crop"])).resize(tuple(c["size"]), Image.LANCZOS)
        sheet.alpha_composite(tile, tuple(c["at"]))
    p = INP / f"sheet_{grade}_formB.png"
    sheet.save(p)
    (INP / "sheet_layout.json").write_text(json.dumps(lay, indent=1) + "\n")
    return p


# ---------------------------------------------------------------------------------------------------------------------
# The draw, the fit, the cut

def prompt(name: str) -> str:
    if name in FIXES:
        return FIXES[name][0]
    grade, kind = name.split("_")
    return sheet_prompt(grade) if kind == "sheet" else south_prompt(grade)


def inputs(name: str) -> list[Path]:
    if name in FIXES:
        return FIXES[name][1]()
    grade, kind = name.split("_")
    if kind == "sheet":
        return [make_sheet(grade), pic(grade, "south")]
    imgs = [pic(PREV[grade], "south")]
    if grade != "Wrecked":
        imgs.append(pic("Pristine", "south"))
    return imgs


# Focused repairs: one flaw, one picture, every other pixel kept.
ARROW_FIX = ("Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its north "
             "facing: its three input conveyor bays are along the TOP edge and feed DOWN into the machine. Change ONLY "
             "the hand-painted yellow arrow on the scrap plate of the input bay at the TOP-RIGHT: it now points UP, out "
             "of the machine, which is wrong. Repaint that one yellow arrow so it points straight DOWN, into the "
             "machine, like the amber arrow lamps of the other two input bays beside it; same yellow paint, same size, "
             "same scrap plate. Keep every other pixel of the machine exactly as it is: the same canvas, framing, "
             "camera, parts, colours and light. Real transparent background, no text.")
FIXES = {"Kludged_north_arrow": (ARROW_FIX, lambda: [pic("Kludged", "north")])}

# Round 1 of the facing check called several Kludged ropes ornaments (they tie nothing to anything): the owner's clamp
# rule. One focused edit per facing; the south first, then the south's repair is image 2 of each other facing.
COILS = {"south": "TOP-RIGHT", "east": "TOP-LEFT", "north": "BOTTOM-LEFT", "west": "BOTTOM-RIGHT"}
OUT = {"south": "TOP edge, middle", "east": "LEFT edge, middle", "north": "BOTTOM edge, middle",
       "west": "RIGHT edge, middle"}
INL = {v: SITES[0]["where"][v] for v in VIEWS}


def tie_fix(view: str) -> str:
    lead = ("Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its "
            f"{view} facing, kludged back to life by scavengers. ")
    if view != "south":
        lead += ("Image 2 is the same machine's south facing, where these same ties are ALREADY repaired: make each "
                 "tie here read the way it does in image 2, on the same part, turned with the machine. ")
    return (lead + "Change ONLY the rope, wire and cloth ties, so that every tie visibly holds TWO named things "
            "together and none is an ornament: "
            f"(1) at the output bay ({OUT[view]}): remove every rope knot and rope tangle inside the bay and on its "
            "belt and posts; the corrugated tin roof stays, held down ONLY by a few short loops of twisted wire, each "
            "loop wrapped round the tin's edge AND round the bay's side rail beside it; the caged lamp stays, hanging "
            "from the tin on a short wire. "
            f"(2) at the coil bank in the {COILS[view]} corner: the two cloth-wrapped coil housings show their round "
            "metal end caps sticking out of the cloth at both ends, so the cloth plainly wraps a housing, and each "
            "knotted strip is cinched tight round the cloth and the housing under it; nothing else. "
            f"(3) at {INL[view]}: each knotted rope loops round the end of a wooden plank AND round the bay's side "
            "rail. "
            "(4) remove any loose rope end or rope tail that hangs free or ties nothing. "
            "Keep every other pixel of the machine exactly as it is: the same canvas, framing, camera, parts, wounds, "
            "fixes, colours and lights. Real transparent background, no text.")


for _v in VIEWS:
    FIXES[f"Kludged_{_v}_ties"] = (tie_fix(_v), (lambda v=_v: [pic("Kludged", v)] + (
        [pic("Kludged", "south")] if v != "south" else [])))


def draw(key: str) -> int:
    """key = <Grade>_<south|sheet>@<tag>"""
    name, tag = key.split("@")
    out = RAW / f"{name}_{tag}.png"
    if out.exists():
        return 0
    imgs = inputs(name)
    for i in imgs:
        if not i.is_file():
            raise SystemExit(f"{key}: input missing: {i}")
    text = prompt(name)
    PROMPTS.mkdir(exist_ok=True)
    (PROMPTS / f"{name}_{tag}.prompt.txt").write_text(text + "\n\nimages: " + ", ".join(str(i) for i in imgs) + "\n")
    return P.codex_one(out, text, imgs)


def fit_to(im: Image.Image, ref_path: Path, lo: float = 0.85, hi: float = 1.15) -> tuple[Image.Image, dict]:
    """Lay the machine of `im` onto the silhouette of `ref_path` (its canvas): one uniform scale and a shift, chosen by
    alpha IoU on a quarter-size mask, then refined. A worn grade has gaps, so the scale range is wide."""
    ref_im = Image.open(ref_path).convert("RGBA")
    W, H = ref_im.size
    q = 4
    ref = np.asarray(ref_im.resize((W // q, H // q)))[..., 3] > 128
    a = np.asarray(im)[..., 3]
    if (a < 250).mean() < 0.02:
        raise SystemExit("no transparent background (alpha is solid)")
    x0, y0, x1, y1 = solid_box(a, 24)
    sub = im.crop((x0, y0, x1, y1))
    rx0, ry0, rx1, ry1 = solid_box(np.asarray(ref_im)[..., 3], 128)
    k0 = ((rx1 - rx0) / sub.width + (ry1 - ry0) / sub.height) / 2
    best = None
    for k in np.arange(k0 * lo, k0 * hi + 1e-9, k0 * 0.01):
        w, h = max(1, round(sub.width * k / q)), max(1, round(sub.height * k / q))
        sm = np.asarray(sub.resize((w, h)))[..., 3] > 128
        cx, cy = (rx0 + rx1) / 2 / q - w / 2, (ry0 + ry1) / 2 / q - h / 2
        for dx in range(-8, 9, 2):
            for dy in range(-8, 9, 2):
                m = np.zeros_like(ref)
                ox, oy = round(cx + dx), round(cy + dy)
                xa, ya = max(0, ox), max(0, oy)
                xb, yb = min(ref.shape[1], ox + w), min(ref.shape[0], oy + h)
                if xb <= xa or yb <= ya:
                    continue
                m[ya:yb, xa:xb] = sm[ya - oy:yb - oy, xa - ox:xb - ox]
                iou = float((m & ref).sum() / max(1, (m | ref).sum()))
                if best is None or iou > best[0]:
                    best = (iou, float(k), (ox * q, oy * q))
    iou, k, off = best
    w, h = round(sub.width * k), round(sub.height * k)
    tmp = Image.new("RGBA", (W + 2 * w, H + 2 * h))
    tmp.alpha_composite(sub.resize((w, h), Image.LANCZOS), (off[0] + w, off[1] + h))
    c = tmp.crop((w, h, w + W, h + H))
    arr = np.asarray(c).copy()
    haze = int(((arr[..., 3] > 0) & (arr[..., 3] < 16)).sum())
    arr[arr[..., 3] < 16] = 0
    return Image.fromarray(arr), {"scale": round(k, 4), "offset": list(off), "iou_vs_pristine": round(iou, 3),
                                  "haze_px_trimmed": haze, "canvas": [W, H]}


def record(key: str, rec: dict) -> None:
    p = HERE / "accepted.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[key] = rec
    p.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")


def accept(name: str, tag: str) -> dict:
    raw = RAW / f"{name}_{tag}.png"
    if name in FIXES:                                   # a focused repair of one picture: <Grade>_<view>_<what>
        grade, view = name.split("_")[:2]
        base = Image.open(pic(grade, view)).convert("RGBA")
        im, rec = fit_to(Image.open(raw).convert("RGBA"), pic("Pristine", view), 0.9, 1.1)
        a = np.asarray(base.convert("L").resize((128, 160 if view in ("south", "north") else 102)).filter(
            __import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1)), dtype=float)
        b = np.asarray(im.convert("L").resize(a.shape[::-1]).filter(
            __import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1)), dtype=float)
        rec["share_changed_over_40_at_128px"] = round(float((np.abs(a - b) > 40).mean()), 4)
        keep = FIN / f"Smelter_{grade}_{view}_before_{name.split('_', 2)[2]}.png"
        base.save(keep)                                 # generated pictures are never deleted
        im.save(pic(grade, view))
        rec["raw"] = raw.name
        rec["before"] = keep.name
        record(f"{grade}_{view}", rec)
        return {view: rec}
    grade, kind = name.split("_")
    FIN.mkdir(exist_ok=True)
    out = {}
    if kind == "south":
        im, rec = fit_to(Image.open(raw).convert("RGBA"), pic("Pristine", "south"))
        im.save(pic(grade, "south"))
        rec["raw"] = raw.name
        record(f"{grade}_south", rec)
        return {"south": rec}
    lay = json.loads((INP / "sheet_layout.json").read_text())
    sh = Image.open(raw).convert("RGBA").resize((2 * CELL, 2 * CELL), Image.LANCZOS)
    for v in VIEWS:
        if v == "south":
            continue
        c = lay["cells"][v]
        cx, cy = SHEET_ORDER[v]
        tile = sh.crop((cx * CELL, cy * CELL, (cx + 1) * CELL, (cy + 1) * CELL))
        k = 1 / lay["scale"]
        tile = tile.resize((round(CELL * k), round(CELL * k)), Image.LANCZOS)
        # put the tile back where its crop came from on the Pristine canvas, then fit finely
        W, H = Image.open(pic("Pristine", v)).size
        ox = c["crop"][0] - round((c["at"][0] - cx * CELL) * k)
        oy = c["crop"][1] - round((c["at"][1] - cy * CELL) * k)
        canvas = Image.new("RGBA", (W + 2 * tile.width, H + 2 * tile.height))
        canvas.alpha_composite(tile, (ox + tile.width, oy + tile.height))
        canvas = canvas.crop((tile.width, tile.height, tile.width + W, tile.height + H))
        im, rec = fit_to(canvas, pic("Pristine", v), 0.9, 1.1)
        im.save(pic(grade, v))
        rec["raw"] = raw.name
        record(f"{grade}_{v}", rec)
        out[v] = rec
    return out


def look(out: Path, raws: list[str]) -> None:
    tiles = []
    for r in raws:
        im = Image.open(RAW / f"{r}.png").convert("RGBA")
        im.thumbnail((900, 900))
        tiles.append((r, P.on_ground(im)))
    W = sum(t.width for _, t in tiles) + 20 * (len(tiles) + 1)
    H = max(t.height for _, t in tiles) + 60
    c = Image.new("RGBA", (W, H), (30, 26, 21, 255))
    d = ImageDraw.Draw(c)
    x = 20
    for r, t in tiles:
        d.text((x, 8), r, font=P.font(22), fill=(235, 225, 205))
        c.alpha_composite(t, (x, 40))
        x += t.width + 20
    c.convert("RGB").save(out)


# ---------------------------------------------------------------------------------------------------------------------
# The blind checks: Opus through the art evaluation pipeline's own call. The judge drew nothing.

DEFS = """The four grades of this machine (the owner's words for three of them):
- Pristine: newly built, as it left the factory: clean, every part present and whole (its lights are dark fixtures:
  the light is a layer, never permanent art).
- Wrecked: "The device is ancient, scavenged, abused, and has clearly survived a devastating attack. Rusted, corroded,
  missing key parts, and utterly non-operational. It is a broken memory of what it once was, holding only enough of its
  original shape to inspire visions of what it could once have been."
- Kludged: "The wrong hoses, pipes, plates, cables, computers, and other technology have been brought to bear to force the
  old machine back to life. It's wrong... very much wrong... Hoses leak, conveyor belts remain half-jammed and
  nonfunctional. But some functionality has returned enough to value the machine." (Smoke and flame are drawn by a later
  animated layer, not in these pictures.)
- Refurbished: "It's not what it was, but it's resurrection is complete. Wrong-colored metal patches seal over the old
  damage more-or-less competently. Insides are again inside, though clumsy extensions of once elegant shapes bulge out to
  contain the messy repairs that remain within. It reads immediately wrong still: 'This is a device that was mended by
  those who do not understand it fully.'\""""

CLAMP_QUESTION = """List EVERY clamp, band, strap, rope, wire or cloth tie you can find. A clamp, band or tie's job is to
   hold two things together, or to hold one thing shut on another. For each one, name the TWO separate things that it
   holds together, each a part you can see as its own part (for example "the plank belt" and "the bay's side rail", "the
   hose" and "the pot's spout", "the scrap plate" and "the deck frame"). If you cannot name two separate things, write
   "cannot": a clamp or tie stuck on the side of a box like an ornament, a jaw in free air, both jaws on one plain
   surface. Verdict: "holds" (two named things, and it touches both), "ornament" (you cannot name two things, or it reads
   as stuck on for decoration), or "loose" (two things named, but it does not touch one of them). A torn cable, a hanging
   wire or a piece of debris that is not fastening anything is wreckage, not a tie: list it under "debris", not here. An
   empty list is an answer."""


def tie_holds(c: dict) -> bool:
    things = [str(c.get(k, "")).strip().lower() for k in ("thing_1", "thing_2")]
    named = all(x and x not in ("cannot", "none", "nothing", "-", "n/a") and not x.startswith("cannot") for x in things)
    return c.get("verdict") == "holds" and named and things[0] != things[1]


def picture_passes(r: dict, truth: str) -> bool:
    """One picture's level check: KEEP under the brief, its grade named right, no worn grade that passes for Pristine,
    every clamp or tie holds two named things."""
    return (r.get("verdict") == "KEEP" and r.get("grade") == truth
            and (truth == "Pristine" or str(r.get("could_pass_for_pristine", "")).lower() == "no")
            and all(tie_holds(c) for c in r.get("ties", [])))


def turning_passes(v: dict) -> bool:
    flaw = any(d.get("severity") == "flaw" for d in v.get("disagreements", []))
    return v.get("rotation") in ("SENSIBLE", "MOSTLY") and not flaw and v.get("one_machine") == "YES"


def selftest() -> None:
    good = {"verdict": "KEEP", "grade": "Kludged", "could_pass_for_pristine": "no",
            "ties": [{"thing_1": "the hose", "thing_2": "the pot's spout", "verdict": "holds"}]}
    assert picture_passes(good, "Kludged")
    bad = [dict(good, verdict="REDO"), dict(good, grade="Wrecked"), dict(good, could_pass_for_pristine="yes"),
           dict(good, ties=[{"thing_1": "the box", "thing_2": "cannot", "verdict": "ornament"}]),
           dict(good, ties=[{"thing_1": "the box", "thing_2": "the box", "verdict": "holds"}]),
           dict(good, ties=[{"thing_1": "the plate", "thing_2": "cannot name", "verdict": "holds"}])]
    for b in bad:
        assert not picture_passes(b, "Kludged"), b
    t = {"rotation": "MOSTLY", "one_machine": "YES", "disagreements": [{"severity": "polish"}]}
    assert turning_passes(t)
    for b in [dict(t, rotation="NOT_SENSIBLE"), dict(t, one_machine="PARTLY"), dict(t, disagreements=[{"severity":
                                                                                                         "flaw"}])]:
        assert not turning_passes(b), b
    print(f"selftest: PASS (picture: 1 passes, {len(bad)} refused; turning: 1 passes, 3 refused)")


def ask(q: str, cwd: Path) -> dict:
    import runner
    (cwd / "question.txt").write_text(q)
    text, meta = runner.call_claude(q, cwd, "opus", timeout=2400)
    (cwd / "reply.txt").write_text(text + "\n\n" + json.dumps(meta, indent=1, default=str) + "\n")
    s = text.rfind("```json")
    v = None
    if s >= 0:
        try:
            v = json.loads(text[s + 7:text.find("```", s + 7)])
        except Exception:
            v = None
    if v is None:
        i, j = text.find("{"), text.rfind("}")
        try:
            v = json.loads(text[i:j + 1])
        except Exception:
            v = {"error": "NOT JSON", "reply": text[:2000]}
    v["_seconds"] = meta.get("seconds")
    v["_cwd"] = str(cwd)
    return v


def game_tile(path: Path, view: str, ppc: int) -> Image.Image:
    return P.on_ground(P.at_ppc(Image.open(path).convert("RGBA"), view, ppc)).convert("RGB")


def story_text(view: str | None = None) -> str:
    rows = []
    for s in SITES:
        where = "; ".join(f"{v}: {s['where'][v]}" for v in VIEWS) if view is None else s["where"][view]
        rows.append(f"- {s['site']} ({s['part']}): {where}")
    return "\n".join(rows)


def judge_facing(view: str, rnd: str) -> dict:
    """The four grades of one facing, unlabelled and shuffled: the brief's checklist and the level check of each
    picture, the clamp and tie question, one machine, and each wound and its mend in one place across the grades."""
    order = ALL[:]
    random.shuffle(order)
    cwd = SCRATCH / f"facing_{view}_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    letters = "ABCD"
    files = []
    import scale_panel as SP
    hum, hm, _ = SP.human_sprite(100)
    for L, g in zip(letters, order):
        big, small = cwd / f"pic_{L}_large.png", cwd / f"pic_{L}_play32.png"
        tex, scale, sett = cwd / f"pic_{L}_texture.png", cwd / f"pic_{L}_true_scale.png", cwd / f"pic_{L}_set.png"
        game_tile(pic(g, view), view, 160).save(big)
        game_tile(pic(g, view), view, 32).save(small)
        Image.open(pic(g, view)).convert("RGBA").save(tex)            # the texture itself, real alpha
        t = P.at_ppc(Image.open(pic(g, view)).convert("RGBA"), view, 100)
        panel = Image.new("RGBA", (hm + t.width + 90, max(hum.height, t.height) + 40), P.GROUND + (255,))
        base = panel.height - 20
        panel.alpha_composite(hum, (20, base - hum.height))
        panel.alpha_composite(t, (hm + 60, base - t.height))
        panel.convert("RGB").save(scale)
        row = [game_tile(pic(g, w), w, 64) for w in VIEWS]
        st = Image.new("RGB", (sum(r.width for r in row) + 20 * 5, max(r.height for r in row) + 40), P.GROUND)
        x = 20
        for r in row:
            st.paste(r, (x, 20))
            x += r.width + 20
        st.save(sett)
        files.append(f"- Picture {L}: {big} (160 px a cell, on plain ground); {small} (32 px a cell, the game's normal "
                     f"play zoom); {tex} (the texture itself, {Image.open(tex).size[0]} x {Image.open(tex).size[1]}, "
                     f"real alpha: 4 cells wide); {scale} (true scale, 100 px a cell, beside a vanilla human); {sett} "
                     f"(its whole set at this grade: south, east, north, west, left to right)")
    # one strip at 64 px a cell, the four side by side, for the one-machine question
    tiles = [game_tile(pic(g, view), view, 64) for g in order]
    strip = Image.new("RGB", (sum(t.width for t in tiles) + 20 * 5, max(t.height for t in tiles) + 40), P.GROUND)
    x = 20
    for t in tiles:
        strip.paste(t, (x, 20))
        x += t.width + 20
    strip.save(cwd / "four_side_by_side.png")
    brief = (REPO / "design/RimMandrake/art_judge_brief.md").read_text()
    q = f"""You are a fresh art judge for a RimWorld mod. You drew none of these pictures. Your written constraints are the
art judge brief, quoted in full at the end. This subject is a building; it has no canon entry (it is not a Star Wars
subject). Its sibling keeps: the owner picked one Pristine set of this machine tonight (one of these four pictures is from
that set); he has kept no picture of the worn grades. The def facts: footprint 3 x 4 cells, drawSize 4 x 5 (5 x 4 in east
and west), kind building, Graphic_Multi. Every input that the brief lists is given below for each picture.

The subject: the "automated smelter" of the Wrecked Machines mod, footprint 3 x 4 cells, drawSize 4 x 5 (5 x 4 in east
and west), Graphic_Multi. Its parts: three input conveyor bays along the machine's FRONT edge (amber arrow lamps), one output
conveyor bay at its BACK edge in the middle (green arrow lamp), a bank of three magnet-coil housings in each back corner, the
furnace dome in the middle with a ring of heat segments and a cap block on top, a deck and frame. These four pictures show
its {view.upper()} facing, in four grades, in a shuffled order:
{chr(10).join(files)}
- All four side by side at 64 px a cell: {cwd / 'four_side_by_side.png'}

{DEFS}

The places where this machine was hurt, and where each place shows in this facing:
{story_text(view)}

Read every picture with the Read tool before you answer. Look once.

For EACH picture A, B, C, D:
1. Which grade is it? Name one. Could it pass for the Pristine machine? yes or no.
2. Apply the brief's checklist (B style, C facings, D size and alpha): KEEP, REDO or UNSURE. Every REDO quotes the violated
   brief line and says what you SAW. Polish is not a REDO. A wish no line states goes in "proposals".
3. {CLAMP_QUESTION}
Then, for the four together:
4. Are they ONE machine in four states (the same parts in the same places, the same footprint and camera)? YES, NO or PARTLY.
5. The wound check: for each place in the list above, is the wound of the Wrecked picture, the fix of the Kludged picture
   and the mend of the Refurbished picture on the SAME place? Name every place where one of them sits elsewhere, or is
   missing. Severity "flaw" only when a player would see that the story does not hold; else "polish".

Answer with ONE JSON object in a ```json block and nothing after it:
{{"pictures": {{"A": {{"grade": "Wrecked|Kludged|Refurbished|Pristine", "could_pass_for_pristine": "yes|no",
"verdict": "KEEP|REDO|UNSURE", "violated": "", "quote": "", "seen": "", "redo_brief": "",
"ties": [{{"where": "", "kind": "clamp|band|rope|wire|cloth", "thing_1": "", "thing_2": "", "verdict": "holds|ornament|loose"}}],
"debris": [""], "polish": [""]}}, "B": {{}}, "C": {{}}, "D": {{}}}}, "one_machine": "YES|NO|PARTLY", "one_machine_seen": "",
"wounds": [{{"site": "", "grade": "", "seen": "", "severity": "flaw|polish"}}], "proposals": [""]}}

THE ART JUDGE BRIEF (design/RimMandrake/art_judge_brief.md):
{brief}"""
    v = ask(q, cwd)
    v["_truth"] = dict(zip(letters, order))
    v["_view"] = view
    v["_round"] = rnd
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"facing_{view}_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    return v


def judge_turning(grade: str, rnd: str) -> dict:
    cwd = SCRATCH / f"turning_{grade}_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    paths = []
    for v in VIEWS:
        p = cwd / f"{grade.lower()}_{v}.png"
        game_tile(pic(grade, v), v, 140).save(p)
        paths.append(p)
    forms = "\n".join(f"- {s['site']} ({s['part']}): {s[grade]}" for s in SITES)
    q = f"""You are a fresh art judge for a RimWorld mod. You drew none of these pictures. Read these four pictures with
the Read tool: {', '.join(str(p) for p in paths)}. They are meant to be ONE automated smelter building (footprint 3 x 4
cells) at the {grade} grade, in its four facings (south, east, north, west), from the game's building camera, which looks
down from the front and above and does not turn with the machine.

The machine: three input conveyor bays along its FRONT edge, one output bay at its BACK edge in the middle, a bank of
three coil housings in each back corner, the furnace dome in the middle with its heat ring and cap, a deck and frame.
Facings follow RimWorld rotation: south = front toward the bottom of the picture; east = front toward the RIGHT; north =
front toward the TOP; west = front toward the LEFT. So a place on the machine's left side (as south shows it) is at the
bottom in east, at the right in north and at the top in west.

{DEFS}

The places on the machine, and what each carries at the {grade} grade:
{forms}

Where each place shows in each facing:
{story_text()}

Answer:
1. Is each wound, fix or mend in the place that the table gives it, in each facing, turned with the machine? Name every
   disagreement (a missing one, one in the wrong place, one on the wrong side).
2. Are the four pictures one machine (same parts, same places, same look and grade)? YES, NO or PARTLY.
3. Any flaw that would stop a picture in a game? Polish is not a flaw.

Answer with ONE JSON object in a ```json block and nothing after it:
{{"rotation": "SENSIBLE|MOSTLY|NOT_SENSIBLE", "disagreements": [{{"site": "", "facing": "", "seen": "",
"severity": "flaw|polish"}}], "one_machine": "YES|NO|PARTLY", "seen": "", "flaws": [""], "polish": [""]}}"""
    v = ask(q, cwd)
    v["_grade"] = grade
    v["_round"] = rnd
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"turning_{grade}_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    return v


# ---------------------------------------------------------------------------------------------------------------------
# The verdict of each picture, from the newest round of each check, and the pick image

def verdicts() -> dict:
    """{(grade, view): {"level": rec, "turning": rec, "passes": bool, "checks": n}}; newest round wins."""
    out = {}
    for p in sorted(JUDGE.glob("facing_*_r*.json")):
        v = json.loads(p.read_text())
        view = v.get("_view")
        for L, g in v.get("_truth", {}).items():
            if g == "Pristine":
                continue
            r = v.get("pictures", {}).get(L, {})
            wflaw = [w for w in v.get("wounds", []) if w.get("severity") == "flaw" and w.get("grade") == g]
            e = out.setdefault((g, view), {"rounds": []})
            e["level"] = r
            e["level_ok"] = picture_passes(r, g) and not wflaw and v.get("one_machine") in ("YES",)
            e["wound_flaws"] = wflaw
            e["rounds"].append(p.name)
    for p in sorted(JUDGE.glob("turning_*_r*.json")):
        v = json.loads(p.read_text())
        g = v.get("_grade")
        for view in VIEWS:
            e = out.setdefault((g, view), {"rounds": []})
            flaws = [d for d in v.get("disagreements", []) if d.get("severity") == "flaw"
                     and (d.get("facing", "").lower() in (view, "", "all"))]
            e["turning"] = v.get("rotation")
            e["turning_ok"] = turning_passes(v) or (v.get("rotation") in ("SENSIBLE", "MOSTLY") and not flaws
                                                   and v.get("one_machine") == "YES")
            e["rounds"].append(p.name)
    for e in out.values():
        e["passes"] = bool(e.get("level_ok")) and bool(e.get("turning_ok"))
    return out


def pick(out: Path) -> None:
    import scale_panel as SP
    vd = verdicts()
    W = 3000
    im = Image.new("RGBA", (W, 12000), P.BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Wrecked Machines: the automated smelter in four grades, from your Pristine pick C",
           font=P.font(40, True), fill=P.TXT)
    d.multiline_text((30, 80), "Rows: Wrecked, Kludged, Refurbished (files say Repaired), Pristine C. Columns: south, "
                     "east, north, west. Large at 120 px a cell. Under it, each row at true scale beside a vanilla "
                     "human (100 px a cell) and at play zoom (32 px a cell).\nUnder each picture: the blind judge's "
                     "grade for it and its verdict. A red frame and FAILED: the picture failed a check. Nothing is "
                     "installed.", font=P.font(24), fill=P.DIM, spacing=6)
    y = 190
    ppc = 120
    for g in ALL:
        d.text((30, y), g + (" (C, your pick)" if g == "Pristine" else ""), font=P.font(36, True), fill=P.TXT)
        y += 50
        x = 30
        hmax = 0
        for v in VIEWS:
            t = game_tile(pic(g, v), v, ppc).convert("RGBA")
            im.alpha_composite(t, (x, y + 30))
            d.text((x, y), v, font=P.font(24, True), fill=P.DIM)
            if g != "Pristine":
                e = vd.get((g, v), {})
                ok = e.get("passes")
                lev = e.get("level", {})
                line = (f"judge: {lev.get('grade', '?')}, {lev.get('verdict', 'UNCHECKED')}; turning "
                        f"{e.get('turning', '?')}")
                if not ok:
                    why = [f"{c.get('kind', 'tie')} at {c.get('where', '?')[:44]}: {c.get('verdict')}"
                           for c in lev.get("ties", []) if not tie_holds(c)]
                    why += [f"wound: {w.get('site')}" for w in e.get("wound_flaws", [])]
                    if lev.get("verdict") != "KEEP":
                        why.append(f"brief: {lev.get('verdict')}")
                    if not e.get("turning_ok"):
                        why.append("turning")
                    for i, wl in enumerate(why[:3]):
                        d.text((x, y + 62 + t.height + 22 * i), wl, font=P.font(17), fill=P.BAD)
                    for k in range(6):
                        d.rectangle((x - 3 - k, y + 27 - k, x + t.width + 2 + k, y + 32 + t.height + k),
                                    outline=P.BAD)
                    line = "FAILED  " + line
                d.text((x, y + 36 + t.height), line, font=P.font(19), fill=P.GOOD if ok else P.BAD)
            x += t.width + 40
            hmax = max(hmax, t.height)
        y += 30 + hmax + 120
    # true scale beside a human, and the play zoom
    d.text((30, y), "True scale beside a vanilla human (100 px a cell), then play zoom (32 px a cell)",
           font=P.font(30, True), fill=P.TXT)
    y += 50
    hum, m, _ = SP.human_sprite(100)
    for g in ALL:
        base = y + 5 * 100 + 10
        d.text((30, y), g, font=P.font(24, True), fill=P.DIM)
        im.alpha_composite(hum, (30, base - hum.height))
        x = 30 + m + 30
        for v in VIEWS:
            t = P.at_ppc(Image.open(pic(g, v)).convert("RGBA"), v, 100)
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 18
        x += 40
        for v in VIEWS:
            t = game_tile(pic(g, v), v, 32).convert("RGBA")
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 10
        y = base + 40
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


def story() -> None:
    lines = ["# The automated smelter: story sites by facing", "",
             "Made by `grades.py story`. Each site is one place on the machine; the worn grades put their wound, fix "
             "and mend on it. Every site shows in every facing (the camera looks almost straight down).", "",
             "| site | part | south | east | north | west |", "|---|---|---|---|---|---|"]
    for s in SITES:
        lines.append(f"| {s['site']} | {s['part']} | " + " | ".join(s["where"][v] for v in VIEWS) + " |")
    lines += ["", "| site | Wrecked | Kludged | Refurbished |", "|---|---|---|---|"]
    for s in SITES:
        lines.append(f"| {s['site']} | " + " | ".join(s[g] for g in GRADES) + " |")
    (HERE / "story_table.md").write_text("\n".join(lines) + "\n")
    print(HERE / "story_table.md")


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else ""
    if cmd == "story":
        story()
    elif cmd == "prompt":
        print(prompt(argv[1]))
    elif cmd == "draw":
        with ThreadPoolExecutor(6) as ex:
            for k, rc in zip(argv[1:], ex.map(draw, argv[1:])):
                print(k, "rc", rc, flush=True)
    elif cmd == "look":
        look(Path(argv[1]), argv[2:])
    elif cmd == "accept":
        print(json.dumps(accept(argv[1], argv[2]), indent=1))
    elif cmd == "judge-facing":
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(lambda v: judge_facing(v, argv[-1]), argv[1:-1]))
        for r in res:
            print(json.dumps(r, indent=1)[:4000])
    elif cmd == "judge-turning":
        with ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda g: judge_turning(g, argv[-1]), argv[1:-1]))
        for r in res:
            print(json.dumps(r, indent=1)[:3000])
    elif cmd == "verdicts":
        for k, e in sorted(verdicts().items()):
            print(k, "passes" if e.get("passes") else "FAILS", e.get("level", {}).get("grade"),
                  e.get("level", {}).get("verdict"), e.get("turning"), [w.get("seen") for w in e.get("wound_flaws", [])])
    elif cmd == "pick":
        pick(Path(argv[1]))
    elif cmd == "selftest":
        selftest()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
