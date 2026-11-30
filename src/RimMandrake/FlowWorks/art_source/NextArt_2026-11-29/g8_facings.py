#!/usr/bin/env python3
"""Group 8: the four works a turned gravship turns (GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY): the Desal Plant, the
Detox Works, the Pumping Station and the Tar Refinery, each Kludged and Repaired, need a picture for each facing. Today
each has one picture (Graphic_Single, drawSize 3x3 on a 3x2 footprint), the south one; the design is taken from it.

Each east and north picture is ONE Codex edit of today's south picture (facings derived from one master; west mirrors
east). In RimWorld a turned building's front faces the new direction: facing EAST, the end that is on the LEFT of the
south picture faces the camera and the body runs away up the screen (footprint 2 wide x 3 deep); facing NORTH, the camera
sees the machine's BACK (footprint 3 wide x 2 deep).

    g8_facings.py gen | build | judge
"""
import json
import sys
from pathlib import Path

from PIL import Image

import common as C

HERE = Path(__file__).resolve().parent
RAW, OPT = HERE / "g8_raw", HERE / "g8_options"
M = C.TEX / "Things/Building/FlowWorks/Machinery"
WORKS = {"DesalPlant": "desalination plant", "DetoxWorks": "detox works (settling tanks and filter beds)",
         "PumpingStation": "pumping station", "TarRefinery": "tar refinery"}
STATES = ["Kludged", "Repaired"]
CAM = ("Same RimWorld building camera as image 1: orthographic, about 35 degrees above the horizon, light from "
       "overhead-front; the camera never looks straight down. Same materials, colours, wear and state of repair, same "
       "painterly-realistic style and scale, no drawn outline. Real transparent background (alpha channel), no ground, no "
       "shadow, no text. Square image. ")
EAST = ("Use $imagegen to edit. Image 1 is a machine for a RimWorld game seen from its front. Draw the SAME machine turned "
        "a quarter turn on the ground: its front now faces RIGHT, and the camera looks at the end that is on the LEFT of "
        "image 1, face-on, with the machine's long body running away from the viewer up the picture. Its footprint is now "
        "2 cells wide and 3 cells deep, so it is narrower and taller in the picture than image 1. Every part of image 1 "
        "is kept, seen from this new side. " + CAM)
NORTH = ("Use $imagegen to edit. Image 1 is a machine for a RimWorld game seen from its front. Draw the SAME machine seen "
         "from BEHIND: a rear view, the back of the machine toward the viewer, its front details hidden behind its body, "
         "the left and right ends swapped. Same 3 cells wide and 2 cells deep footprint as image 1. " + CAM)
JOBS = {}
for w in WORKS:
    for s in STATES:
        src = M / f"RM_{w}_{s}.png"
        JOBS[f"{w}_{s}_east"] = (EAST, [src])
        JOBS[f"{w}_{s}_north"] = (NORTH, [src])


REDO = {   # judge round 1 (2026-11-29), one redraw each: the reason goes into the prompt
    "DetoxWorks_Kludged_east": EAST + "Keep both complete settling-tank assemblies: each round tank has its walkway AND the "
                               "opposite solid radial arm meeting at the centre hub, exactly as in image 1.",
    "TarRefinery_Kludged_east": EAST + "The tall furnace tower with its glowing windows is on the LEFT of image 1, so in this "
                                "view the tower stands at the NEAR end, closest to the viewer and lowest in the picture, "
                                "and the twin vessels with their support cage stand behind it, farther up the picture.",
    "PumpingStation_Kludged_north": NORTH + "This is the true back: the motor and pump casing are now the far side, the long "
                                    "transverse pipe and its flanges sit BEHIND the pump body, partly hidden by it; show the "
                                    "plain back of the pump casing, the motor's rear fan cover and the base frame's back rail.",
    "PumpingStation_Repaired_north": NORTH + "This is the true back: the long white transverse pipe and red valve wheels sit "
                                     "BEHIND the red pump body, partly hidden by it; show the plain back of the red pump "
                                     "casing, the motor's rear fan cover and the wooden skid's back beam.",
}


def conform(p: Path, size=768) -> Image.Image:
    """The drawing cut to its alpha box and fitted, bottom-centred, into the 768 canvas at the south picture's fill."""
    im = Image.open(p).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())
    s = 0.94 * size / max(im.size)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    out = Image.new("RGBA", (size, size))
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def set_picture(w: str) -> Image.Image:
    """One picture per work: rows Kludged, Repaired; columns south, east, north, west (= east mirrored), 256 px each."""
    out = Image.new("RGBA", (4 * 256, 2 * 256))
    for r, s in enumerate(STATES):
        south = Image.open(M / f"RM_{w}_{s}.png").convert("RGBA")
        east = Image.open(OPT / f"{w}_{s}_east.png").convert("RGBA")
        north = Image.open(OPT / f"{w}_{s}_north.png").convert("RGBA")
        for c, im in enumerate((south, east, north, east.transpose(Image.FLIP_LEFT_RIGHT))):
            out.alpha_composite(im.resize((256, 256), Image.LANCZOS), (c * 256, r * 256))
    return out


def build():
    OPT.mkdir(exist_ok=True)
    for n in JOBS:
        src = RAW / f"{n}_r2.png" if (RAW / f"{n}_r2.png").exists() else RAW / f"{n}.png"
        if src.exists():
            conform(src).save(OPT / f"{n}.png")
    made = {}
    for w in WORKS:
        if all((OPT / f"{w}_{s}_{f}.png").exists() for s in STATES for f in ("east", "north")):
            set_picture(w).save(OPT / f"{w}_set.png")
            made[f"{w}_set"] = (f"the {WORKS[w]}: top row Kludged, bottom row Repaired; columns south (today's picture), "
                                "east (new), north (new), west (east mirrored)")
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(json.dumps(made, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        C.codex_many(JOBS, RAW, sys.argv[2:] or None, workers=8)
    elif cmd == "redo":
        C.codex_many({f"{n}_r2": (p, JOBS[n][1]) for n, p in REDO.items()}, RAW, workers=4)
    elif cmd == "build":
        build()
    else:
        print(__doc__)


def judge_all(only=None):
    from concurrent.futures import ThreadPoolExecutor
    import judge as J
    made = json.loads((OPT / "made.json").read_text())
    rule = ("The owner's ruling on facings (2026-09-15): north is the thing's back ('looking away from the player camera'), "
            "south its front; a top-down view rotated is NOT another facing. For a building, in RimWorld a turned building's "
            "front faces the new direction: facing EAST, the end on the LEFT of the south picture faces the camera and the "
            "body runs away up the screen (footprint 2 x 3); facing NORTH, the camera sees its back (footprint 3 x 2). The "
            "ticket: a turned gravship turns these 3x2 buildings, so art lands in a facing the def never drew.")

    def one(w):
        return J.judge(f"g8_{w}", f"RM_{w}_Kludged and RM_{w}_Repaired (FlowWorks), the {WORKS[w]}: 3x2 footprint, "
                       "drawSize 3x3: new east and north pictures", rule,
                       [(f"{w}_set", made[f"{w}_set"], [OPT / f"{w}_set.png"] +
                         [OPT / f"{w}_{s}_{f}.png" for s in STATES for f in ("east", "north")], (12, 6))],
                       [(f"today's south picture, {s} (the design source)", M / f"RM_{w}_{s}.png") for s in STATES],
                       "The set picture is 4 facings x 2 states at 256 px per facing (3 cells each); the separate "
                       "pictures are each new facing at 768 px (3 x 3 cells). South is today's picture, kept. Judge the "
                       "new east and north pictures: same machine, same state, right side shown, right camera. Facts: "
                       "new art for the next FlowWorks version; nothing installed.", ppc=256 // 3)
    names = only or list(WORKS)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, names))


if __name__ == "__main__" and sys.argv[1:2] == ["judge"]:
    judge_all(sys.argv[2:] or None)


def sheet():
    lead = ("<p>The four works a turned gravship turns (ticket GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY): each is a 3x2 "
            "building with one picture today, so a turned ship shows it in a facing nobody drew. Each row is one work as a "
            "SET: top row Kludged, bottom row Repaired; columns south (today's picture, kept), east and north (new, each "
            "drawn from today's picture), west (east mirrored). A judge that did not draw them (GPT) kept every set; in "
            "round 1 it sent back four pictures (Detox Kludged east lost a tank arm, both Pumping Station norths were a "
            "mirrored front, Tar Refinery Kludged east had the wrong end forward), each redrawn once and kept. Nothing is "
            "installed until you pick.</p>")
    rows = {}
    for w, what in WORKS.items():
        rows[f"RM_{w}_Repaired"] = dict(
            refs=[(OPT / f"{w}_set.png", (12, 6), "4 facings x 2 states, 3 x 3 cells per facing")], prefill="A",
            why="judge KEEP on the whole set",
            context=f"The {what}, both states (Kludged above, Repaired below) in all four facings. A accepts the set; "
                    "write in the note any facing to redraw. The installed columns are the Repaired south picture.")
    return C.make_sheet("flowworks_gravship_turned_works", "FlowWorks: four works in every facing", lead, rows,
                        "A accepts the set on the row (both states, all facings).",
                        [["A", "use this set"], ["redraw", "redraw a facing (say which in the note)"]])


if __name__ == "__main__" and sys.argv[1:2] == ["sheet"]:
    sys.exit(sheet())
