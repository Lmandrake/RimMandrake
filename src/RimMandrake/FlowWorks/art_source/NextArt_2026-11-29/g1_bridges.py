#!/usr/bin/env python3
"""Group 1: the steel bridge and the heavy bridge in the four looks, railings off and on.

His words at station 52 (walk 5, 2026-11-29): "Steel bridge railings on looks stupid: they are like wooden railroad ties
on a steel bridge, they should be a steel fence, save for heavy bridge. The chains in the air for the steel bridge are
ridiculously large (each link is huge), should just be steel cabling. Industrial cabling also is ridiculously large.
Modern look seems reasonable. Futuristic should have even thinner lines and seem sleek, elegant, almost
spider-web-like. We need another art pass with sheets for steel and heavy in the 4 styles to review these issues, rather
than just typed comments here."

What is new here: steel-fence railing strips (Codex), thin steel cable textures (recoloured from the shipped galvanised
wire rope, so the twist reads as steel), and the Futuristic geometry thinned into a web. Everything else is the shipped
picture: the scenes are drawn by JettyBridgeRedesign/gen_render.py (the renderer his 2026-11-22 picks were made on), with
the railing drawn the way Building_SuspensionRailing.Print draws it (the edge texture on each open deck edge, turned).

    g1_bridges.py gen            draw the missing railing strips (Codex)
    g1_bridges.py build          cut strips, make cables, render every option -> options/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import common as C

HERE = Path(__file__).resolve().parent
RAW = HERE / "g1_raw"
OPT = HERE / "g1_options"
JB = C.FW / "art_source/JettyBridgeRedesign"
SB = C.TEX / "RimMandrake/FlowWorks/SuspensionBridge"
LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]

FENCE = ("A seamless straight section of steel fence railing in SIDE VIEW (elevation), as a long horizontal game sprite "
         "strip: the fence fills the full image width edge to edge and only the middle fifth of the image height; "
         "exactly four evenly spaced posts, the first and last post cut in half by the left and right image edges so "
         "the strip tiles left to right. Fully transparent background (real alpha channel), no ground, no shadow, no "
         "text. Wide 3:1 image. ")
RAILS = {
    "rail_Scrapper_A": FENCE + C.STYLE + "LOOK: scrapper, salvaged and welded. Posts cut from old grey steel pipe with "
                       "weld beads at each joint, two thin round steel pipe rails, mismatched lengths of bare grey steel "
                       "with patches of orange rust and a few bolted repair clamps. Grey and steel-blue metal with rust "
                       "accents, cold metal colours throughout.",
    "rail_Scrapper_B": FENCE + C.STYLE + "LOOK: scrapper, salvaged. Angle-iron posts, a flat steel top rail and between "
                       "the posts panels of coarse diamond expanded-metal mesh, bare grey steel with rust streaks and "
                       "one patched panel of a different grey. Cold grey metal with orange rust accents.",
    "rail_Industrial_A": FENCE + C.STYLE + "LOOK: industrial, maintained heavy plant. Square steel posts with cap "
                         "plates, a round steel handrail, a mid rail and a low steel kick plate, painted dark slate grey, "
                         "a short yellow-and-black hazard band on each post, bolted base flanges, honest scuffs.",
    "rail_Industrial_B": FENCE + C.STYLE + "LOOK: industrial, maintained heavy plant. Square steel posts and welded "
                         "steel bar-grid mesh panels in dark gunmetal paint, a safety-yellow painted top rail, bolted "
                         "joints, light grime.",
    "rail_Futuristic_A": FENCE + C.STYLE + "LOOK: futuristic, sleek and elegant. Very slim tapered white-titanium posts "
                         "and hair-thin polished rods as rails, a thin glowing cyan light line along the top rail, "
                         "minimal and airy, mostly empty space between the thin lines.",
    "rail_Futuristic_B": FENCE + C.STYLE + "LOOK: futuristic, sleek and elegant. Slim graphite posts with small cyan "
                         "light tips, between them many hair-thin tensioned steel cables strung in a fine criss-cross "
                         "web like a spider web, airy, mostly empty space between the lines.",
}

# --------------------------------------------------------------------------------------------- the strip and the cables
BAND = (2, 44)          # the shipped railings draw rows 2..44 of the 256 px edge texture (measured on all four looks)


def cut_strip(raw: Path) -> Image.Image:
    """One post-to-post span of the generated fence (its four posts stand at 0, 1/3, 2/3 and 1 of the width, the end
    posts cut in half, so the first third tiles), cut to its alpha rows and fitted into the shipped edge texture's
    band: 256 px = one cell, one span per cell."""
    im = Image.open(raw).convert("RGBA")
    rows = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    span = im.crop((0, rows[1], round(im.width / 3), rows[3]))
    strip = span.resize((256, BAND[1] - BAND[0]), Image.LANCZOS)
    out = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    out.alpha_composite(strip, (0, BAND[0]))
    return out


def recolour(src: Path, dark, light, rust=None, seed=3) -> Image.Image:
    """The shipped galvanised wire rope's twist and shading, remapped from its own grey ramp onto dark..light."""
    im = Image.open(src).convert("RGBA")
    a = np.array(im).astype(float)
    lum = (a[:, :, :3] @ [0.3, 0.59, 0.11]) / 255.0
    lo, hi = np.percentile(lum[a[:, :, 3] > 128], [3, 97])
    t = np.clip((lum - lo) / max(1e-3, hi - lo), 0, 1)[..., None]
    rgb = np.array(dark, float) * (1 - t) + np.array(light, float) * t
    if rust:
        rng = np.random.default_rng(seed)
        n = rng.random((a.shape[0] // 4 + 1, a.shape[1] // 16 + 1))
        n = np.kron(n, np.ones((4, 16)))[:a.shape[0], :a.shape[1]]
        m = np.clip((n - 0.72) * 4, 0, 1)[..., None] * 0.8
        rgb = rgb * (1 - m) + np.array(rust, float) * m * (0.6 + 0.4 * t)
    a[:, :, :3] = rgb
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


CABLES = {   # name -> (dark, light, rust)
    "wire_scrapper": ((38, 36, 34), (150, 146, 138), (122, 70, 38)),
    "wire_industrial": ((18, 19, 21), (96, 100, 106), None),
    "wire_futuristic": ((112, 126, 140), (214, 230, 240), None),
}


# --------------------------------------------------------------------------------------------- the scenes
def scenes():
    sys.path.insert(0, str(JB))
    import os
    cwd = os.getcwd()
    os.chdir(JB)
    import gen_render as G
    import render as R
    os.chdir(cwd)
    return G, R


def _railing_deck(G, R, rail_png: Path | None):
    """Wrap the deck hook so each deck cell carries the railing edge texture on its two open edges, as
    Building_SuspensionRailing.Print draws it (a 1x1 plane per open edge, turned by Rot4.AsAngle)."""
    base = R.HOOKS["deck"]

    def deck(n, look, spec, seed, ends, P):
        im = base(n, look, spec, seed, ends, P)
        if rail_png is None:
            return im
        tex = Image.open(rail_png).convert("RGBA").resize((P, P), Image.LANCZOS)
        north, south = tex, tex.rotate(180)
        out = im.copy()
        for i in range(n):
            out.alpha_composite(north, (i * P, 0))
            out.alpha_composite(south, (i * P, 0))
        return out
    return deck


def _install_landing(R):
    """Judge round 1 (2026-11-29): with thin cables the north hangers visibly stop short of the deck's north rail. Each
    hanger's foot (drawn at height 0.06, on the deck edge) now lands at height 0 a twentieth of a cell inside the edge, on
    the deck rail. The deck of the E-W scene is row 2, centre y = 2.5 cells."""
    base = R.HOOKS["cable"]

    def cable(sc, d, p0, h0, p1, h1, w, look, spec, style=None):
        if abs(h1 - 0.06) < 1e-6:
            cy = 2.5 * sc.P
            p1 = (p1[0], p1[1] + (0.05 * sc.P if p1[1] < cy else -0.05 * sc.P))
            h1 = 0.0
        return base(sc, d, p0, h0, p1, h1, w, look, spec, style)
    R.HOOKS["cable"] = cable


def _install_web(G, R, saved_result):
    """Futuristic web: hair-thin cable stays fanned from each tower top to the deck-edge feet of the hangers on its half
    of the span, crossing the vertical hangers (a cable-stayed fan over the suspension). Drawn with the same cable hook,
    in the same scene, before the scene is scaled down."""
    calls = []
    base = R.HOOKS["cable"]

    def cable(sc, d, p0, h0, p1, h1, w, look, spec, style=None):
        calls.append((sc, d, p0, h0, p1, h1, w, look, spec))
        return base(sc, d, p0, h0, p1, h1, w, look, spec, style)
    R.HOOKS["cable"] = cable

    def result(sc):
        mine = [c for c in calls if c[0] is sc]
        if mine:
            hangers = [c for c in mine if abs(c[5] - 0.06) < 1e-6]
            mains = [c for c in mine if c[6] == max(m[6] for m in mine) and c[5] > 0.06]
            hw = min(c[6] for c in hangers) if hangers else 1
            for side in {round(c[4][1]) for c in hangers}:
                feet = sorted([c for c in hangers if round(c[4][1]) == side], key=lambda c: c[4][0])
                tops = sorted([c for c in mains if abs(c[2][1] - feet[0][2][1]) < sc.P * 0.6], key=lambda c: c[2][0])
                if not tops:
                    continue
                left, right = (tops[0][2], tops[0][3]), (tops[-1][4], tops[-1][5])
                mid = (feet[0][4][0] + feet[-1][4][0]) / 2
                for f in feet:
                    top = left if f[4][0] < mid else right
                    base(sc, f[1], top[0], top[1], f[4], 0.06, hw * 0.8, f[7], f[8])
        return saved_result(sc)
    R.Scene.result = result


def render_option(key: str, rail: Path | None, cable: str | None, cable_png: Path | None, geom: dict, ppc=128):
    """One E-W scene (8 x 5 cells) of the generated key with the given railing, cable texture and geometry overrides."""
    G, R = scenes()
    saved = dict(R.HOOKS)
    saved_spec = G.spec_for
    saved_result = R.Scene.result
    geom = dict(geom)
    web = geom.pop("web", False)
    land = geom.pop("land_hangers", False)
    try:
        R.HOOKS["deck"] = _railing_deck(G, R, rail)
        if land:
            _install_landing(R)
        if web:
            _install_web(G, R, saved_result)
        if cable_png is not None:
            G._cache[str(Path(G.GT.CABLES) / f"{cable}.png")] = Image.open(cable_png).convert("RGBA")
            G.CABLE_THICK[cable] = 1.0

        def spec_for(k):
            name, text, spec = saved_spec(k)
            if cable:
                spec["gen_cable"] = cable
            spec.update(geom)
            return name, text, spec
        G.spec_for = spec_for
        return G.bridge(key, False, ppc, human=True)
    finally:
        R.HOOKS.clear()
        R.HOOKS.update(saved)
        G.spec_for = saved_spec
        R.Scene.result = saved_result


def stack(a: Image.Image, b: Image.Image, ppc=128) -> Image.Image:
    """Railings off (top) over railings on (bottom), each scene cropped to cells 1..7 across (the anchors, towers and
    backstays; the outer ground column on each side is empty): 6 x 10 cells."""
    a, b = a.crop((ppc, 0, 7 * ppc, a.height)), b.crop((ppc, 0, 7 * ppc, b.height))
    out = Image.new("RGBA", (a.width, a.height * 2))
    out.paste(a, (0, 0))
    out.paste(b, (0, a.height))
    return out


def pair(key, rail, cable, cable_png, geom):
    """Railings off (top) and railings on (bottom): 6 x 10 cells."""
    return stack(render_option(key, None, cable, cable_png, geom), render_option(key, rail, cable, cable_png, geom))


STEEL_KEY = {"Scrapper": "bridge_Scrapper_C", "Industrial": "bridge_Industrial_A", "Modern": "bridge_Modern_A",
             "Futuristic": "bridge_Futuristic_A"}
HEAVY_KEY = {"Scrapper": "heavy_bridge_Scrapper_B", "Industrial": "heavy_bridge_B"}
# the installed cableThick per look (RM_SuspensionStyles.xml), the thickness the game draws today
THICK_NOW = {"Scrapper": 0.114, "Industrial": 0.1013, "Modern": 0.036, "Futuristic": 0.042}


def atlas_scene(look: str, rail: Path | None, ppc=128):
    """A heavy bridge that ships as a plain linked deck (no towers, no cables): the look's installed anchors (Graphic_Multi,
    east picture; the east-end anchor is its mirror) and its deck atlas cut the game's way (build_deck_atlas.bridge_image),
    4 cells E-W, over the same pit, with the railing edges drawn as in render_option."""
    G, R = scenes()
    sys.path.insert(0, str(C.FW / "art_source/SuspensionLooks"))
    import build_deck_atlas as BDA
    import backdrop
    P = ppc * R.SS
    img = backdrop.scene(8, 5, (2, 1), False, P)
    east = Image.open(SB / look / "RM_SuspensionAnchor_Heavy_east.png").convert("RGBA").resize((P, P), Image.LANCZOS)
    img.alpha_composite(east, (1 * P, 2 * P))
    img.alpha_composite(east.transpose(Image.FLIP_LEFT_RIGHT), (6 * P, 2 * P))
    deck = BDA.bridge_image(Image.open(SB / look / "RM_SuspensionDeck_Heavy_Atlas.png").convert("RGBA"), 4, 1, True, P)
    if rail is not None:
        tex = Image.open(rail).convert("RGBA").resize((P, P), Image.LANCZOS)
        for i in range(4):
            deck.alpha_composite(tex, (i * P, 0))
            deck.alpha_composite(tex.rotate(180), (i * P, 0))
    img.alpha_composite(deck, (2 * P, 2 * P))
    hum, m, off = R.HUMAN(P)
    img.alpha_composite(hum, (int(4.5 * P - m / 2), int(2.5 * P - m / 2 - off)))
    return img.resize((img.width // R.SS, img.height // R.SS), Image.LANCZOS)


def build():
    OPT.mkdir(exist_ok=True)
    cab = HERE / "g1_cables"
    cab.mkdir(exist_ok=True)
    galv = SB / "Cables/RM_Cable_Galv.png"
    for n, (dk, lt, ru) in CABLES.items():
        recolour(galv, dk, lt, ru).save(cab / f"{n}.png")
    strips = {}
    for n in RAILS:
        if (RAW / f"{n}.png").exists():
            cut_strip(RAW / f"{n}.png").save(OPT / f"{n}_edge.png")
            strips[n] = OPT / f"{n}_edge.png"
    now_rail = {lk: SB / lk / "RM_SuspensionRailing_Edge.png" for lk in LOOKS}
    made = {}

    def save(name, im, what):
        p = OPT / f"{name}.png"
        im.save(p)
        made[name] = what
        print(name, im.size, flush=True)

    # ---- steel bridge
    for lk in LOOKS:
        key = STEEL_KEY[lk]
        save(f"steel_{lk}_now", pair(key, now_rail[lk], None, None, {}), f"what ships: {lk} railing, {lk} cable")
    thin = {"Scrapper": 0.034, "Industrial": 0.04}
    for lk in ("Scrapper", "Industrial"):
        wire = f"wire_{lk.lower()}"
        for opt in ("A", "B"):
            r = strips.get(f"rail_{lk}_{opt}")
            if r:
                save(f"steel_{lk}_{opt}", pair(STEEL_KEY[lk], r, wire, cab / f"{wire}.png",
                                                 {"cable_w": thin[lk], "land_hangers": True}),
                     f"new steel-fence railing {opt}, thin steel cable ({thin[lk]} cell)")
    fut = {"A": ({"cable_w": 0.016, "hanger_w": 0.55, "post_w": 0.07},
                 "new hair-thin railing A (slim white posts, a cyan light line); every cable about a third as thick"),
           "B": ({"cable_w": 0.014, "hanger_w": 0.55, "post_w": 0.07, "web": True},
                 "new web railing B (fine criss-cross cables); hair-thin cables plus stays fanned from each tower top, "
                 "a web over the span")}
    for opt, (geom, what) in fut.items():
        r = strips.get(f"rail_Futuristic_{opt}")
        if r:
            save(f"steel_Futuristic_{opt}", pair(STEEL_KEY["Futuristic"], r, "wire_futuristic",
                                                 cab / "wire_futuristic.png", geom), what)
    # ---- heavy bridge: keeps its railings; the cables of Scrapper and Industrial thin like the steel bridge's
    for lk in ("Scrapper", "Industrial"):
        key = HEAVY_KEY[lk]
        save(f"heavy_{lk}_now", pair(key, now_rail[lk], None, None, {}), f"what ships: heavy {lk}")
        wire = f"wire_{lk.lower()}"
        save(f"heavy_{lk}_A", pair(key, now_rail[lk], wire, cab / f"{wire}.png", {"cable_w": thin[lk] * 1.25}),
             "its own railing kept; thin steel cable")
    for lk in ("Modern", "Futuristic"):
        out = stack(atlas_scene(lk, None), atlas_scene(lk, now_rail[lk]))
        save(f"heavy_{lk}_now", out, f"what ships: heavy {lk}, a plain deck with no towers or cables")
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")


WALK = Path("/mnt/d/ClaudeWork/rimmandrake/walks/flowworks_arrival_5")
OWNER = ("Steel bridge railings on looks stupid: they are like wooden railroad ties on a steel bridge, they should be a "
         "steel fence, save for heavy bridge. The chains in the air for the steel bridge are ridiculously large (each "
         "link is huge), should just be steel cabling. Industrial cabling also is ridiculously large. Modern look seems "
         "reasonable. Futuristic should have even thinner lines and seem sleek, elegant, almost spider-web-like. We need "
         "another art pass with sheets for steel and heavy in the 4 styles to review these issues, rather than just typed "
         "comments here.")
EXTRA = ("Each picture is one E-W bridge scene over a pit, 8 x 5 cells, at 128 px per cell (a vanilla human stands on "
         "the deck for scale): TOP half railings off, BOTTOM half railings on. The scenes are drawn offline by the same "
         "renderer his earlier bridge picks were made on; towers, deck and anchors are the shipped art. New in a "
         "candidate: the railing (a steel fence strip, drawn on each open deck edge as the game draws a railing) and "
         "the cables (thinner, a steel wire texture). A _play picture is the same scene at 32 px per cell, play zoom.")


def play(p: Path) -> Path:
    out = HERE / "judge_panels" / (p.stem + "_play.png")
    out.parent.mkdir(exist_ok=True)
    im = Image.open(p)
    im.resize((im.width // 4, im.height // 4), Image.LANCZOS).save(out)
    return out


def judge_all():
    import judge as J
    made = json.loads((OPT / "made.json").read_text())
    refs = [("his walk picture at station 52: the shipped Scrapper steel bridge, railings on", WALK / "pasted_image_9.png")]
    steel = [n for n in made if n.startswith("steel_") and not n.endswith("_now")]
    refs_s = refs + [(f"what ships today: {n}", OPT / f"{n}.png") for n in made if n.startswith("steel_") and n.endswith("_now")]
    J.judge("g1_steel", "the FlowWorks steel suspension bridge in its four looks (Scrapper, Industrial, Modern, "
            "Futuristic): new railings and cables", OWNER,
            [(n, made[n], [OPT / f"{n}.png", play(OPT / f"{n}.png")]) for n in steel], refs_s, EXTRA)
    heavy = [n for n in made if n.startswith("heavy_") and not n.endswith("_now")]
    refs_h = refs + [(f"what ships today: {n}", OPT / f"{n}.png") for n in made if n.startswith("heavy_") and n.endswith("_now")]
    J.judge("g1_heavy", "the FlowWorks heavy bridge in its four looks: its own railings kept, thinner cables in Scrapper "
            "and Industrial", OWNER, [(n, made[n], [OPT / f"{n}.png", play(OPT / f"{n}.png")]) for n in heavy], refs_h, EXTRA)


if __name__ == "__main__":
    if sys.argv[1:2] == ["judge"]:
        judge_all()
        sys.exit(0)
    if sys.argv[1:2] == ["gen"]:
        C.codex_many(RAILS, RAW, sys.argv[2:] or None)
    elif sys.argv[1:2] == ["build"]:
        build()
    else:
        print(__doc__)
