"""The art judge for the four redraws: judge.py (GPT through gpt_consult.py, a model that drew none of these pictures),
against his words of about 11:00 PM PST 2026-11-29, his pick (before) and design/RimMandrake/art_judge_brief.md. One verdict
file per redraw: infrastructure/state/delegated/2026-11-29/flowworks_next_art_redraw_<part>.json.

    redraw.py judge [steel sign reel gate]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
NA = HERE.parent
sys.path.insert(0, str(NA))
import common as C  # noqa: E402

C.ITEM = "RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS"
import judge as J  # noqa: E402
import redraw as RD  # noqa: E402

VAN = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core")
FACTS = " Facts: new art for the next FlowWorks version; nothing is installed; the owner looks at each offered picture."


def jobs(made: dict):
    out = {}
    steel = [n for n in made if n.startswith("steel_")]
    out["steel"] = (
        "redraw_steel", "the FlowWorks steel suspension bridge railings, his three picked looks, redrawn so the north "
        "railing leans away and the south railing leans over (towards the viewer) and draws over a pawn on the deck",
        RD.OWNER["steel"],
        [(n, made[n], [HERE / f"{n}.png", J.play_copy(HERE / f"{n}.png")]) for n in steel],
        [(f"his pick before the redraw: {lk} {o} (railings off above, railings on below; the south railing is the north "
          f"strip turned 180 degrees, so both lean away)", NA / f"g1_options/steel_{lk}_{o}.png")
         for lk, (o, *_r) in RD.STEEL.items()]
        + [("vanilla RimWorld metal fence atlas: an east-west run is drawn upright in elevation whatever side of the "
            "cell it is on", VAN / "Fence_Atlas_Metal.png")],
        "Each picture is one E-W bridge scene over a pit, 6 x 5 cells at 128 px per cell, a vanilla human standing on "
        "the deck: TOP half railings off, BOTTOM half railings on. Only the south railing changed from his pick: it is "
        "now upright (posts rising from the south deck edge towards the north, the side nearest the viewer) and drawn "
        "after the human, so it covers the human's lower body; the north railing, cables and towers are his pick "
        "unchanged. Judge the perspective of the two railings against his words, and that each picked design is "
        "kept." + FACTS, 128)
    sign = [n for n in made if n.startswith("sign_A")]
    out["sign"] = (
        "redraw_sign", "the sign over a dead body fully under tar (FlowWorks): his pick A, the hump under the tar, made "
        "generic so it serves a dead animal as well as a dead human",
        RD.OWNER["sign"],
        [(n, made[n], [HERE / f"{n}.png", HERE / f"{n}_sprite.png"], (4, 3)) for n in sign],
        [("his pick A before the redraw: a long body-shaped hump (left of each scene, the living sign as it ships: a "
          "froth ring and bubbles)", HERE / "sign_pick_A_before.png")],
        "Each scene: a 4 x 3 cell tar pool (flat stand-in, not the game's shader); left, the LIVING sign as it ships; "
        "right, the candidate sign, about 1.2 cells. A candidate FAILS if it still reads as a human body (a head, "
        "limbs, a human length) or if it reads as froth or bubbles (the living sign)." + FACTS, 128)
    # round 1 (2026-11-29): reel_B REDO (the whole reel red; his photo shows red flanges on bright metal); its redo brief
    # is reel_A, so B is removed, not redrawn. A and C were UNSURE only for the missing true-scale panel: (6, 3) cells now.
    reel = [n for n in made if n in ("reel_A", "reel_C")]
    out["reel"] = (
        "redraw_reel", "the FlowWorks Modern hose reel and the hose it lays out: tan hose, and the reel changed to suit "
        "(his fire truck photo)",
        RD.OWNER["reel"],
        [(n, made[n], [HERE / f"{n}.png"], (6, 3)) for n in reel],
        [("[Image #1], his photo from a fire truck: flat tan hose wound on reels with red flanges, on bright "
          "diamond-plate metal", RD.PHOTO),
         ("what ships today: the Modern reel (pale blue frame, red hose on the drum) and its beige laid hose",
          HERE / "reel_now.png")],
        "Each candidate: top, the reel (1 cell) and 4 cells of its laid hose at 128 px per cell on stand-in ground; "
        "bottom, all six reel pictures (side, north, south; deployed, then hooked to a pump). The candidates are the "
        "shipped pictures recoloured (same shapes). A candidate FAILS if the hose is not a fire-hose tan, if the hose "
        "on the drum and the laid hose differ in colour, or if the reel does not follow his photo (red flanges, bright "
        "metal)." + FACTS, 128)
    gate = [n for n in made if n.startswith("gate_Modern_") and n.endswith("_after")]
    out["gate"] = (
        "redraw_gate", "the FlowWorks steel drawbridge, Modern look: where its gate sits relative to the bridge, and a "
        "missing vertical support pole",
        RD.OWNER["gate"],
        [(n, made[n], [HERE / f"{n}.png"]) for n in gate],
        [("his pick, Modern look option A, before the redraw (leaf lowered above, raised below)",
          HERE / "gate_Modern_A_before.png")]
        + [(f"the {lk} look option A, which he approved (leaf lowered above, raised below)",
            NA / f"g2_options/drawbridge_{lk}_clean.png") for lk in ("Scrapper", "Industrial", "Futuristic")]
        + [("the open-gate east pictures, left to right: Scrapper, Industrial, Modern as it ships, Futuristic, then the "
            "two Modern replacements (A, B)", HERE / "gate_east_pictures_compared.png")],
        "Each picture is one east-west drawbridge over a moat (blue), 9 x 5 cells at 128 px per cell, a vanilla human on "
        "the hinge bank: TOP the leaf lowered, BOTTOM raised. The hinge frame's two upright posts are cut from the "
        "look's open-gate east picture. The shipped Modern east picture is a two-legged arch seen from the front, so "
        "the posts cut from it are hollow and the south post is missing; the three other looks use a single post. A "
        "candidate FAILS if its hinge frame does not agree with the other three looks (two solid upright posts, the "
        "leaf hinged between them)." + FACTS, 128)
    return out


def main(only):
    made = json.loads((HERE / "made.json").read_text())
    js = jobs(made)

    def one(k):
        g, subj, owner, cands, refs, extra, ppc = js[k]
        return k, J.judge(g, subj, owner, cands, refs, extra, ppc)

    with ThreadPoolExecutor(max_workers=4) as ex:
        for k, rec in ex.map(one, [k for k in js if not only or k in only]):
            print(f"== {k}: {'verdict written' if rec else 'NO VERDICT'}", flush=True)
