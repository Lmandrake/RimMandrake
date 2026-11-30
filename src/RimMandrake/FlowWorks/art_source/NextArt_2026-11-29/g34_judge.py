"""Judge groups 3 and 4 (GPT, judge.py), in parallel threads."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import subprocess

import g3_render as R
import judge as J

PREV = Path.home() / "dev/MandrakeWorkflows/skills/generating-images/scripts/preview_alpha.py"
FACTS = (" Facts: this is NEW art for the next FlowWorks version; no def draws it yet, so there are no def facts, no "
         "sibling keeps, no donor and no past art. The raw sprite of each new piece is attached over a checkerboard "
         "(its real alpha channel). Scenes are at 128 px per cell with a vanilla human for true scale.")


def alpha(raw):
    out = J.C.HERE / "judge_panels" / (Path(raw).stem + "_alpha.png")
    out.parent.mkdir(exist_ok=True)
    if not out.exists():
        subprocess.run([sys.executable, str(PREV), "--input", str(raw), "--out", str(out)], check=True,
                       stdout=subprocess.DEVNULL)
    return out


RAWOF = {"pitlid_A_tarp_fringe": "tell_A_tarp_fringe", "pitlid_B_sunken_seam": "tell_B_sunken_seam",
         "pitlid_C_brush_tufts": "tell_C_brush_tufts", "pitlid_D_stake_cord": "tell_D_stake_cord",
         "toss_A_rag_bundle": "flame_A_rag_bundle", "toss_B_pitch_pot": "flame_B_pitch_pot", "toss_C_brand": "flame_C_brand",
         "trail_A_cinders_smoke": "trail_A_cinders_smoke", "trail_B_smoke_ribbon": "trail_B_smoke_ribbon"}

WALK = Path("/mnt/d/ClaudeWork/rimmandrake/walks/flowworks_arrival_5")
OWN3 = ("Concealed pits should literally look like their surrounding ground cover (i.e. concealed) with only minor "
        "\"tells\" to show how it's different (such as tarp-like ragged edges all around the edge of the region). You "
        "shouldn't see all of this infrastructure at all.")
OWN4 = ("We need to add an animation of \"tossing a flame\" as a small burning object trailing cinders/smoke rather than "
        "just having fire simply appear at the indicated spot.")


def g3(names=None):
    made = json.loads((R.O3 / "made.json").read_text())
    names = names or list(made)
    return J.judge("g3_pitlid", "the FlowWorks concealed pit lid: the tell at the edge of a covered region", OWN3,
                   [(n, made[n], [R.O3 / f"{n}.png", alpha(R.RAW / f"{RAWOF[n]}.png")]) for n in names],
                   [("his walk picture at station 44: the shipped plank lid, seen from above", WALK / "pasted_image_7.png")],
                   "Each candidate shows a covered region of 3 x 4 cells (the concealed pit) in a 5 x 6 cell patch, three "
                   "times: over vanilla Soil, Sand and grass on Soil, a vanilla human beside it. The lid's face IS the ground's own "
                   "terrain (the game draws it); the only new art is the edge tell, one strip laid along every border "
                   "edge. The owner asked for options: judge each as a way to draw the tell (minor, yet noticeable)." + FACTS,
                   ppc=128)


def g4(names=None):
    made = json.loads((R.O4 / "made.json").read_text())
    names = names or list(made)
    return J.judge("g4_flame", "the FlowWorks tossed flame: the small burning object in flight and its trail", OWN4,
                   [(n, made[n], [R.O4 / f"{n}.png", alpha(R.RAW / f"{RAWOF[n]}.png")]) for n in names], [],
                   "Each candidate is a 5 x 3 cell scene: a vanilla human (right) has tossed the "
                   "burning object toward a target cell (the orange ring, left); one frame of the flight, the object at "
                   "the top of its arc with its trail behind it. toss_* candidates compare the OBJECT (same trail); "
                   "trail_* candidates compare the TRAIL (same object). It is one still of an animation." + FACTS, ppc=128)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        a, b = ex.submit(g3), ex.submit(g4)
        a.result(), b.result()
