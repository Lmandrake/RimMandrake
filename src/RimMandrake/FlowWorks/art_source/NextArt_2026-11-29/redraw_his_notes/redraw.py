#!/usr/bin/env python3
"""Four FlowWorks redraws by the owner's notes on his picks (item RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS).

His words, about 11:00 PM PST 2026-11-29 (the parts this file answers):
  "Steel bridge: fence should not "lean away" from the bridge in both directions, but "lean away" to the north and "lean
  over" to the south, like other game perspectives, and should be over walking pawns on the bridge (from the south only
  of course). Scrapper: A welded scrap pipe fence; Industrial: B gunmetal posts. Steel bridge Futuristic: B the same thin
  cables plus stays fanned." / "Sign over a body option A, though it should likely be more generic so we can use it for
  animals too." / "wrt the hose+reel combo, NO the modern hose should be the tan of modern firehoses, and the reel should
  be changed accordingly." / "Modern option A should be closely examined where its gate sits wrt the bridge itself...
  something isn't right there. I think it's missing a vertical support pole?"

  steel     his three picked railings with the south railing turned upright (leans over, towards the viewer) and drawn
            as its own layer over the pawn; the north railing as picked (leans away). Same scene as g1_bridges.py.
  sign      the tar hump made generic (no human length or outline): Codex edits of his pick A's raw drawing.
  reel      the shipped Modern reel recoloured: tan hose on the drum and laid out, red flanges, bright metal. All six reel
            pictures and both laid strands, so every facing agrees.
  gate      the Modern drawbridge: RM_DrawbridgeGate_Open_Modern_east replaced by the look's own single post
            (RM_DrawbridgeGate_Closed_Modern_east), the drawing the other three looks use (A), or by the side-view post the
            art pipeline drew for it (rd1a), recoloured to the Modern blue-grey (B); same scene as g2_drawbridge.py.

    redraw.py gen      draw the sign raws (Codex)
    redraw.py build    make every picture and scene -> this folder
    redraw.py judge    the art judge (judge.py: GPT, a model that drew none of these)
    redraw.py sheet    flowworks_redraw_his_notes.question.json / .references.json, pick_labels.json, the pick images
"""
from __future__ import annotations

import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
NA = HERE.parent
sys.path.insert(0, str(NA))
import common as C  # noqa: E402

RAW = HERE / "raw"
OUT = HERE
HOSE = C.TEX / "RimMandrake/FlowWorks/Hose/Styles/Modern"
DB = C.TEX / "Things/Building/FlowWorks/Drawbridge"
RD1A = HERE / "raw/RM_DrawbridgeGate_Open_Modern_rd1a_east.png"   # copied from the artpipe (_artsrc), drawn 2026-10-21
C.ITEM = "RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS"

OWNER = {
    "steel": ("Steel bridge: fence should not \"lean away\" from the bridge in both directions, but \"lean away\" to the "
              "north and \"lean over\" to the south, like other game perspectives, and should be over walking pawns on "
              "the bridge (from the south only of course). Scrapper: A welded scrap pipe fence; Industrial: B gunmetal "
              "posts. Steel bridge Futuristic: B the same thin cables plus stays fanned."),
    "sign": "Sign over a body option A, though it should likely be more generic so we can use it for animals too.",
    "reel": ("wrt the hose+reel combo, NO the modern hose should be the tan of modern firehoses, and the reel should be "
             "changed accordingly. Here's an actual image from a fire truck: [Image #1]."),
    "gate": ("Drawbridge: All option A's shown for each 4 styles approved and preferred, though Modern option A should be "
             "closely examined where its gate sits wrt the bridge itself... something isn't right there. I think it's "
             "missing a vertical support pole?"),
}
PHOTO = NA / "owner_reference/firetruck_hose_reel_owner_2026-11-29.png"


# ============================================================================================== 1. steel bridge railings
STEEL = {   # look -> (picked option, its railing strip, cable, cable texture, geometry) as g1_bridges.build drew it
    "Scrapper": ("A", "rail_Scrapper_A_edge.png", "wire_scrapper", {"cable_w": 0.034, "land_hangers": True}),
    "Industrial": ("B", "rail_Industrial_B_edge.png", "wire_industrial", {"cable_w": 0.04, "land_hangers": True}),
    "Futuristic": ("B", "rail_Futuristic_B_edge.png", "wire_futuristic",
                   {"cable_w": 0.014, "hanger_w": 0.55, "post_w": 0.07, "web": True}),
}


def south_edge(north: Image.Image) -> Image.Image:
    """The south railing that leans over: the north strip upright (not turned), its foot on the south deck edge, the
    rows that the turned strip filled (256 - band). One 256 px cell, like the edge texture."""
    a = np.array(north)[..., 3]
    rows = np.where((a > 0).sum(1) > 0)[0]
    top, bot = int(rows.min()), int(rows.max())
    band = north.crop((0, top, north.width, bot + 1))
    out = Image.new("RGBA", north.size, (0, 0, 0, 0))
    out.alpha_composite(band, (0, north.height - 1 - bot))   # the mirror rows of the north band (foot at the south edge)
    return out


def render_steel(look: str, rails: bool, ppc: int = 128) -> Image.Image:
    """One E-W scene of the picked option; with rails, the north edge drawn into the deck as the game draws it and the
    south edge composited after the human and the cables (the layer above a walking pawn)."""
    import g1_bridges as G1
    opt, strip, cable, geom = STEEL[look]
    north_png = NA / "g1_options" / strip
    G, R = G1.scenes()
    saved = dict(R.HOOKS)
    saved_spec, saved_result, saved_paste = G.spec_for, R.Scene.result, R.Scene.paste
    geom = dict(geom)
    web = geom.pop("web", False)
    land = geom.pop("land_hangers", False)
    decks = {}
    base_deck = R.HOOKS["deck"]

    def deck(n, lk, spec, seed, ends, P):
        im = base_deck(n, lk, spec, seed, ends, P)
        if not rails:
            return im
        tex = Image.open(north_png).convert("RGBA").resize((P, P), Image.LANCZOS)
        out = im.copy()
        for i in range(n):
            out.alpha_composite(tex, (i * P, 0))
        layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
        st = south_edge(Image.open(north_png).convert("RGBA")).resize((P, P), Image.LANCZOS)
        for i in range(n):
            layer.alpha_composite(st, (i * P, 0))
        decks[id(out)] = layer
        return out

    def paste(sc, im, xy):
        if id(im) in decks:
            sc._south = (decks[id(im)], (int(xy[0]), int(xy[1])))
        return saved_paste(sc, im, xy)

    def result(sc):
        s = getattr(sc, "_south", None)
        if s:
            sc.img.alpha_composite(s[0], s[1])
        return saved_result(sc)

    try:
        R.HOOKS["deck"] = deck
        R.Scene.paste = paste
        R.Scene.result = result
        if land:
            G1._install_landing(R)
        if web:
            G1._install_web(G, R, result)
        G._cache[str(Path(G.GT.CABLES) / f"{cable}.png")] = Image.open(NA / "g1_cables" / f"{cable}.png").convert("RGBA")
        G.CABLE_THICK[cable] = 1.0

        def spec_for(k):
            name, text, spec = saved_spec(k)
            spec["gen_cable"] = cable
            spec.update(geom)
            return name, text, spec
        G.spec_for = spec_for
        return G.bridge(G1.STEEL_KEY[look], False, ppc, human=True)
    finally:
        R.HOOKS.clear()
        R.HOOKS.update(saved)
        G.spec_for, R.Scene.result, R.Scene.paste = saved_spec, saved_result, saved_paste


def build_steel(made: dict):
    import g1_bridges as G1
    for look, (opt, strip, _, _) in STEEL.items():
        north = Image.open(NA / "g1_options" / strip).convert("RGBA")
        north.save(OUT / f"steel_{look}_{opt}_rail_north.png")
        south_edge(north).save(OUT / f"steel_{look}_{opt}_rail_south_over.png")
        im = G1.stack(render_steel(look, False), render_steel(look, True))
        name = f"steel_{look}_{opt}_lean_over"
        im.save(OUT / f"{name}.png")
        made[name] = (f"your pick {look} {opt}; the north railing leans away (as picked), the south railing stands "
                      f"upright on the south deck edge and leans over the deck, drawn over the pawn")
        print(name, im.size, flush=True)


# ============================================================================================== 2. the sign over a body
SIGN_RAW_PICK = NA / "g9_11_raw/corpse_A_hump.png"
SIGN_BASE = ("Redraw this overlay sprite in the SAME style, material, lighting and transparent background: a still hump "
             "of glossy black tar raised over something buried just under the surface, seen from straight above. "
             "No bubbles, no froth, no splashes, no text. It must NOT read as a human body: no head, no limbs, no "
             "shoulders, no human length or outline; it could be any dead creature, large or small. ")
SIGN = {
    "sign_A1_low_mound": SIGN_BASE + "Make it a short, rounded, slightly lopsided mound, about as long as it is wide "
                         "(an oval of about 4:3), one soft glossy highlight along its crown, a faint dull ring where the "
                         "tar settled around it.",
    "sign_A2_lumpy": SIGN_BASE + "Make it an irregular low hump with two or three soft lumps of different sizes under "
                     "one skin of tar (an uneven bean shape about 3:2), soft glossy highlights on each lump, a faint dull "
                     "ring where the tar settled.",
    "sign_A3_ridge": SIGN_BASE + "Keep the gentle raised ridge of this picture, but shorter and broader (about 2:1), its "
                     "outline uneven and blobby with no taper that reads as a head or feet, a soft glossy highlight "
                     "along the ridge and a faint dull ring where it settled.",
}


def build_sign(made: dict):
    import g9_11 as G9
    sys_raw = G9.RAW
    for n in SIGN:
        p = RAW / f"{n}.png"
        if not p.exists():
            print(f"{n}: no raw drawing (gen failed or not run)", flush=True)
            continue
        G9.conform(p, 256, 0.95).save(OUT / f"{n}_sprite.png")
        G9.RAW = RAW
        try:
            im = G9.corpse_scene(n)
        finally:
            G9.RAW = sys_raw
        im.save(OUT / f"{n}.png")
        made[n] = "left: the living sign as it ships (froth ring, bubbles); right: this generic sign, on a 4 x 3 tar pool"
    G9.corpse_scene("corpse_A_hump").save(OUT / "sign_pick_A_before.png")


# ============================================================================================== 3. the Modern hose reel
REEL_FILES = ["Reel_Deployed", "Reel_Deployed_north", "Reel_Deployed_south",
              "Reel_PumpHookup", "Reel_PumpHookup_north", "Reel_PumpHookup_south"]
# tan ramps (dark, light): the photo's hose (lights near (235, 230, 218), shadows grey-brown) and a warmer tan
TAN_PHOTO = ((112, 104, 90), (240, 234, 218))
TAN_WARM = ((104, 80, 50), (232, 204, 156))
RED = ((84, 14, 12), (236, 70, 56))          # the photo's flanges: fire-engine red, lit
METAL = ((84, 88, 94), (242, 244, 246))       # bright brushed aluminium / polished steel
REEL = {   # version -> (hose ramp, flange ramp, frame ramp)
    "A": (TAN_PHOTO, RED, METAL),
    "B": (TAN_PHOTO, RED, RED),
    "C": (TAN_WARM, RED, METAL),
}
REEL_WHAT = {
    "A": "tan hose as in your photo (on the drum and laid out); red flanges; the frame, stand and pipes bright metal",
    "B": "the same tan hose; the whole reel painted fire-engine red (flanges and frame); chrome fittings kept",
    "C": "a warmer, browner tan hose; red flanges; the frame bright metal",
}


def _hsv(a):
    rgb = a[..., :3] / 255.0
    mx, mn = rgb.max(-1), rgb.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, s, mx


def flange_mask(name: str, shape) -> np.ndarray:
    """Where the flanges are on each reel picture (256 px): the two side plates in the side views, the two discs in the
    end views (measured on the shipped pictures)."""
    H, W = shape
    yy, xx = np.mgrid[0:H, 0:W]
    if name in ("Reel_Deployed", "Reel_PumpHookup"):
        return (((xx >= 72) & (xx <= 83)) | ((xx >= 165) & (xx <= 179))) & (yy >= 44) & (yy <= 152)
    if name.endswith("_north"):
        m = (((xx - 128) / 51.0) ** 2 + ((yy - 64) / 37.0) ** 2 <= 1) | (((xx - 128) / 51.0) ** 2 + ((yy - 135) / 44.0) ** 2 <= 1)
        return m
    m = (((xx - 128) / 51.0) ** 2 + ((yy - 60) / 36.0) ** 2 <= 1) | (((xx - 128) / 51.0) ** 2 + ((yy - 124) / 46.0) ** 2 <= 1)
    return m & ~(((xx >= 119) & (xx <= 137)) & (yy >= 112))      # the outlet pipe crosses the near disc


def ramp(lum, m, dark, light, gamma=1.0):
    lo, hi = np.percentile(lum[m], [3, 97]) if m.any() else (0, 1)
    t = np.clip((lum - lo) / max(1e-3, hi - lo), 0, 1) ** gamma
    return np.array(dark, float) * (1 - t[..., None]) + np.array(light, float) * t[..., None]


def recolour_reel(name: str, hose, flange, frame) -> Image.Image:
    a = np.array(Image.open(HOSE / f"{name}.png").convert("RGBA")).astype(float)
    h, s, v = _hsv(a)
    al = a[..., 3] > 8
    lum = (a[..., :3] @ [0.3, 0.59, 0.11]) / 255.0
    red = al & ((h < 22) | (h > 335)) & (s > 0.35)
    blue = al & (h > 165) & (h < 235) & (s > 0.18)
    fl = blue & flange_mask(name, lum.shape)
    fr = blue & ~fl
    rgb = a[..., :3].copy()
    # the red hose's own value is its red channel (its lum is dark); the ramp keeps the weave
    rlum = a[..., 0] / 255.0
    rgb[red] = ramp(rlum, red, *hose, gamma=0.8)[red]
    rgb[fl] = ramp(lum, fl, *flange)[fl]
    rgb[fr] = ramp(lum, fr, *frame)[fr]
    a[..., :3] = rgb
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def close_bore(im: Image.Image) -> Image.Image:
    """Judge round 2 (2026-11-29, brief rule C6): the outlet pipe of the south views lies along the ground towards the
    viewer, but its coupling was drawn end-on, its dark open bore showing ("bent up"). The coupling's end ring (from just
    above the bore down) is squashed to a third of its height and the bore filled with the coupling's metal: a closed
    coupling seen from above, ending in a thin rim."""
    a = np.array(im).astype(float)
    lum = a[..., :3] @ [0.3, 0.59, 0.11]
    m = (a[..., 3] > 200) & (lum < 40)
    m[:180] = False
    ys, xs = np.where(m)
    if not len(ys):
        return im
    y0, x0, x1 = ys.min() - 6, xs.min() - 14, xs.max() + 15
    yb = np.where(a[:, x0:x1, 3].max(1) > 8)[0].max() + 1
    reg = Image.fromarray(a[y0:yb, x0:x1].clip(0, 255).astype(np.uint8))
    h = max(3, round(reg.height * 0.35))
    sq = np.array(reg.resize((reg.width, h), Image.LANCZOS)).astype(float)
    metal = a[y0 - 12:y0, x0:x1][a[y0 - 12:y0, x0:x1, 3] > 200][:, :3]
    dark = (sq[..., 3] > 100) & ((sq[..., :3] @ [0.3, 0.59, 0.11]) < 90)
    sq[..., :3][dark] = np.median(metal, 0) * 0.85
    a[y0:yb, x0:x1] = 0
    a[y0:y0 + h, x0:x1] = sq
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def recolour_strand(name: str, hose) -> Image.Image:
    a = np.array(Image.open(HOSE / f"{name}.png").convert("RGBA")).astype(float)
    m = a[..., 3] > 100
    lum = (a[..., :3] @ [0.3, 0.59, 0.11]) / 255.0
    a[..., :3] = ramp(lum, m, *hose)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def reel_scene(reel: Image.Image, strand: Image.Image, ppc=128) -> Image.Image:
    """g5_placeholders.reel_scene with the given reel and strand: the reel (1 cell) and 4 cells of its laid hose."""
    img = Image.new("RGBA", (6 * ppc, 2 * ppc), (128, 104, 74, 255))
    h = round(ppc * 0.22)
    st = strand.resize((round(strand.width * h / strand.height), h), Image.LANCZOS)
    y = round(1.0 * ppc - h / 2)
    for x in range(round(0.95 * ppc), 6 * ppc, st.width):
        img.alpha_composite(st, (x, y))
    img.alpha_composite(reel.resize((ppc, ppc), Image.LANCZOS), (round(0.5 * ppc), round(0.5 * ppc)))
    return img


def facings_row(pics: list[Image.Image], ppc=128) -> Image.Image:
    out = Image.new("RGBA", (len(pics) * ppc, ppc), (128, 104, 74, 255))
    for i, p in enumerate(pics):
        out.alpha_composite(p.resize((ppc, ppc), Image.LANCZOS), (i * ppc, 0))
    return out


def build_reel(made: dict):
    now = {n: Image.open(HOSE / f"{n}.png").convert("RGBA") for n in REEL_FILES}
    flat = Image.open(HOSE / "Strand_Flat.png").convert("RGBA")
    reel_scene(now["Reel_Deployed"], flat).save(OUT / "reel_now.png")
    for k, (hose, flange, frame) in REEL.items():
        d = OUT / f"reel_{k}_textures"
        d.mkdir(exist_ok=True)
        pics = {}
        for n in REEL_FILES:
            pics[n] = recolour_reel(n, hose, flange, frame)
            if n.endswith("_south"):
                pics[n] = close_bore(pics[n])
            pics[n].save(d / f"{n}.png")
        for n in ("Strand_Flat", "Strand_Plump"):
            recolour_strand(n, hose).save(d / f"{n}.png")
        sc = reel_scene(pics["Reel_Deployed"], Image.open(d / "Strand_Flat.png"))
        row = facings_row([pics[n] for n in REEL_FILES])
        both = Image.new("RGBA", (sc.width, sc.height + row.height), (128, 104, 74, 255))
        both.alpha_composite(sc, (0, 0))
        both.alpha_composite(row, (0, sc.height))
        both.save(OUT / f"reel_{k}.png")
        made[f"reel_{k}"] = (REEL_WHAT[k] + ". Top: the reel (1 cell) and 4 cells of its laid hose; bottom: all six reel "
                             "pictures (side, north, south; deployed, then hooked to a pump)")


# ============================================================================================== 4. the Modern drawbridge
def build_gate(made: dict):
    import g2_drawbridge as G2
    G2.option("Modern", "clean").save(OUT / "gate_Modern_A_before.png")
    key = "Things/Building/FlowWorks/Drawbridge/RM_DrawbridgeGate_Open_Modern_east"
    post = Image.open(DB / "RM_DrawbridgeGate_Closed_Modern_east.png").convert("RGBA")
    post.save(OUT / "RM_DrawbridgeGate_Open_Modern_east.png")
    G2._c[key] = post
    try:
        im = G2.option("Modern", "clean")
    finally:
        G2._c.pop(key, None)
    im.save(OUT / "gate_Modern_A_after.png")
    made["gate_Modern_A_after"] = ("Modern look, clean shores: the open-gate east picture replaced by the Modern look's own "
                                   "single post (its closed-gate east picture), so the hinge frame has its two upright "
                                   "posts and crossbar like the other three looks")
    # B: the side-view post the art pipeline drew for the open Modern gate (rd1a, 2026-10-21, in the Modern look's
    # earlier red), its pulley cap matching the open frame's pulley heads, recoloured to the shipped blue-grey steel
    rd1a = Image.open(RD1A).convert("RGBA")
    south = np.array(Image.open(DB / "RM_DrawbridgeGate_Open_Modern_south.png").convert("RGBA")).astype(float)
    sm = (south[..., 3] > 200)
    sh, ss, _ = _hsv(south)
    steel = sm & (ss > 0.12) & (sh > 180) & (sh < 240)
    slum = (south[..., :3] @ [0.3, 0.59, 0.11])
    lo_c = south[..., :3][steel & (slum <= np.percentile(slum[steel], 8))].mean(0)
    hi_c = south[..., :3][steel & (slum >= np.percentile(slum[steel], 92))].mean(0)
    a = np.array(rd1a).astype(float)
    h, s, _ = _hsv(a)
    red = (a[..., 3] > 8) & ((h < 25) | (h > 330)) & (s > 0.3)
    lum = (a[..., :3] @ [0.3, 0.59, 0.11]) / 255.0
    a[..., :3][red] = ramp(lum, red, tuple(lo_c), tuple(hi_c))[red]
    post_b = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    post_b.save(OUT / "RM_DrawbridgeGate_Open_Modern_east_B.png")
    G2._c[key] = post_b
    try:
        im = G2.option("Modern", "clean")
    finally:
        G2._c.pop(key, None)
    im.save(OUT / "gate_Modern_B_after.png")
    made["gate_Modern_B_after"] = ("Modern look, clean shores: the open-gate east picture replaced by the side-view post that "
                                   "the art pipeline drew for the open Modern gate (a pulley cap like the open frame's), "
                                   "recoloured from the look's earlier red to the shipped blue-grey steel")
    # the comparison panel: the four looks' east gate pictures, Modern before and after
    pics = [Image.open(DB / f"RM_DrawbridgeGate_Open_{lk}_east.png").convert("RGBA")
            for lk in ("Scrapper", "Industrial", "Modern", "Futuristic")] + [post, post_b]
    row = Image.new("RGBA", (len(pics) * 266, 384), (128, 104, 74, 255))
    for i, p in enumerate(pics):
        row.alpha_composite(p, (i * 266, 0))
    row.save(OUT / "gate_east_pictures_compared.png")


def closeups():
    """2x close-ups for the pick image (the change is a strip of a cell, unseen at sheet scale): per steel look, the
    railings-on deck around the pawn, his pick above and the redraw below; for the Modern drawbridge, the hinge frame,
    before | A | B, lowered above and raised below. Views of the options, not options."""
    from PIL import ImageDraw
    for look, (opt, *_r) in STEEL.items():
        b, a = Image.open(NA / f"g1_options/steel_{look}_{opt}.png"), Image.open(OUT / f"steel_{look}_{opt}_lean_over.png")
        h = b.height // 2
        box = (150, h + 200, 618, h + 400)
        cb, ca = b.crop(box), a.crop(box)
        out = Image.new("RGBA", (cb.width, cb.height * 2 + 6), (42, 30, 22, 255))
        out.paste(cb, (0, 0))
        out.paste(ca, (0, cb.height + 6))
        out.resize((out.width * 2, out.height * 2), Image.LANCZOS).save(OUT / f"steel_{look}_{opt}_closeup.png")
    ims = [Image.open(OUT / n) for n in ("gate_Modern_A_before.png", "gate_Modern_A_after.png", "gate_Modern_B_after.png")]
    crops = []
    for im in ims:
        hh = im.height // 2
        crops.append([im.crop((195, 40, 425, 480)), im.crop((195, hh + 40, 425, hh + 480))])
    w, hgt = crops[0][0].size
    out = Image.new("RGBA", (3 * w + 12, 2 * hgt + 6), (42, 30, 22, 255))
    for i, (lo, up) in enumerate(crops):
        out.paste(lo, (i * (w + 6), 0))
        out.paste(up, (i * (w + 6), hgt + 6))
    out.resize((out.width * 2, out.height * 2), Image.LANCZOS).save(OUT / "gate_Modern_closeup.png")


# ============================================================================================== the sheet and pick images
SHEET = "flowworks_redraw_his_notes"
PICK_DIR = Path("/mnt/d/ClaudeWork/rimmandrake/showings/flowworks_art_sheets_20261129/pick_redraw")
REL = "src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/"
STEEL_SRC = ("offline scene, two 6 x 5 cell scenes: railings OFF (top) over railings ON (bottom); drawn by "
             "JettyBridgeRedesign/gen_render.py through redraw_his_notes/redraw.py")
CLOSE_STEEL = ("close-up at 2x, not an option: the deck round the pawn, railings on; your pick above, the redraw "
               "below")
CLOSE_SRC = "a 2x crop of the two pictures beside it (redraw.py closeups)"
ROWS = {
    # row -> (heading, context, prefill, why, [(file, mark, label, (w, h), source)])
    "RM_SuspensionDeck_Steel_Scrapper": (
        "Steel bridge, Scrapper look (your pick A)",
        "Scrapper steel bridge, his pick A (welded scrap-pipe railing). A: the north railing leans away as picked; the "
        "south railing stands upright on the south deck edge, leans over the deck and draws over a pawn.",
        "A", "judge KEEP: the picked railing kept, the south railing rises from the near edge and covers the pawn's legs",
        [("g1_options/steel_Scrapper_A.png", "now", "your pick, before", (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Scrapper_A_lean_over.png", "A", None, (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Scrapper_A_closeup.png", "now", CLOSE_STEEL, (3.66, 3.17), CLOSE_SRC)]),
    "RM_SuspensionDeck_Steel_Industrial": (
        "Steel bridge, Industrial look (your pick B)",
        "Industrial steel bridge, his pick B (gunmetal posts, bar mesh, yellow top rail). A: the same railing, the south "
        "side upright and over the pawn.",
        "A", "judge KEEP (and the judge's pick of the three steel redraws: the perspective reads most clearly)",
        [("g1_options/steel_Industrial_B.png", "now", "your pick, before", (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Industrial_B_lean_over.png", "A", None, (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Industrial_B_closeup.png", "now", CLOSE_STEEL, (3.66, 3.17), CLOSE_SRC)]),
    "RM_SuspensionDeck_Steel_Futuristic": (
        "Steel bridge, Futuristic look (your pick B)",
        "Futuristic steel bridge, his pick B (thin cables plus stays fanned, a fine criss-cross cable railing). A: the "
        "same, the south railing upright and over the pawn.",
        "A", "judge KEEP: thin cables and fanned stays kept; the south railing crosses the pawn's lower body",
        [("g1_options/steel_Futuristic_B.png", "now", "your pick, before", (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Futuristic_B_lean_over.png", "A", None, (6, 10), STEEL_SRC),
         ("redraw_his_notes/steel_Futuristic_B_closeup.png", "now", CLOSE_STEEL, (3.66, 3.17), CLOSE_SRC)]),
    "RM_Filth_Tar": (
        "The sign over a body under tar (your pick A), made generic for animals too",
        "A body fully under tar: his pick A (the hump) made generic. A: a short rounded mound; B: an irregular lumpy hump; "
        "C: a shorter, broader ridge. Each must serve a dead animal as well as a dead human.",
        "A", "judge KEEP on all three; the judge's pick is A, a compact single hump",
        [("redraw_his_notes/sign_pick_A_before.png", "now", "your pick, before", (4, 3),
          "a 4 x 3 cell tar pool, flat stand-in; left the living sign as it ships"),
         ("redraw_his_notes/sign_A1_low_mound.png", "A", "a short, rounded, slightly lopsided mound", (4, 3),
          "Codex $imagegen edit of his pick A's drawing; a 4 x 3 cell tar pool, flat stand-in"),
         ("redraw_his_notes/sign_A2_lumpy.png", "B", "an irregular hump of two or three soft lumps", (4, 3),
          "Codex $imagegen edit of his pick A's drawing; a 4 x 3 cell tar pool, flat stand-in"),
         ("redraw_his_notes/sign_A3_ridge.png", "C", "a shorter, broader uneven ridge", (4, 3),
          "Codex $imagegen edit of his pick A's drawing; a 4 x 3 cell tar pool, flat stand-in")]),
    "RM_HoseReel_Modern": (
        "The Modern hose reel: tan hose, the reel to suit (your fire truck photo)",
        "Modern hose reel, its drum hose and its laid hose. A: the tan of the photo's hose, red flanges, bright metal "
        "frame; C: a warmer tan, red flanges, bright metal frame. (B, the whole reel red, was removed by the judge.)",
        "C", "judge KEEP on A and C; the judge's pick is C, whose hose reads more clearly as tan at play zoom",
        [("redraw_his_notes/reel_now.png", "now", "now: as it ships (you refused both red hoses)", (6, 2),
          "the Modern reel (1 cell) and 4 cells of its laid hose, stand-in ground"),
         ("redraw_his_notes/reel_A.png", "A", REEL_WHAT["A"], (6, 3),
          "the shipped reel pictures recoloured; top the reel and 4 cells of laid hose, bottom all six reel pictures"),
         ("redraw_his_notes/reel_C.png", "C", REEL_WHAT["C"], (6, 3),
          "the shipped reel pictures recoloured; top the reel and 4 cells of laid hose, bottom all six reel pictures")]),
    "RM_DrawbridgeWinch_Steel": (
        "Steel drawbridge, Modern look (your pick A): the gate's posts",
        "Steel drawbridge, Modern look only (his pick A; the other three looks stand as he approved them). A: the open "
        "gate's side picture becomes the Modern look's own single post; B: the side-view post drawn for it earlier, "
        "recoloured to the Modern blue-grey (a pulley cap like the open frame's).",
        "A", "judge KEEP on A and B; the judge's pick is A, its broader near post shows the repaired support most clearly",
        [("redraw_his_notes/gate_Modern_A_before.png", "now", "your pick, before", (9, 10),
          "Drawbridge/frame_geometry.py scene: leaf lowered above, raised below"),
         ("redraw_his_notes/gate_Modern_A_after.png", "A", "the Modern look's own single post (two solid posts, like the "
          "other three looks)", (9, 10), "Drawbridge/frame_geometry.py scene: leaf lowered above, raised below"),
         ("redraw_his_notes/gate_Modern_B_after.png", "B", "the earlier side-view post with a pulley cap, in the "
          "Modern blue-grey", (9, 10), "Drawbridge/frame_geometry.py scene: leaf lowered above, raised below"),
         ("redraw_his_notes/gate_Modern_closeup.png", "now", "close-up at 2x, not an option: the hinge frame, left to "
          "right your pick before, A, B; lowered above, raised below", (5.5, 6.9), CLOSE_SRC)]),
}


def sheet():
    import subprocess
    closeups()
    refs, rows, labels = {}, {}, {"title": "Your four redraws of 2026-11-29: what you picked, then each redraw",
                                  "rows": {}}
    for key, (heading, context, prefill, why, pics) in ROWS.items():
        refs[key] = [{"path": REL + f, "size": {"drawSize": list(sz), "footprint": list(sz), "source": src}}
                     for f, _m, _l, sz, src in pics]
        rows[key] = {"prefill": prefill, "why": why, "context": context}
        labels["rows"][key] = {"heading": heading, "per_line": 3 if len(pics) == 3 and key.startswith("RM_Susp") else 2,
                               "pictures": {Path(f).name: ({"mark": m, "label": lab} if lab else {"mark": m})
                                            for f, m, lab, _s, _src in pics},
                               "marks": {m: (lab or "the same railing; the south side upright, leaning over the deck "
                                              "and drawn over a pawn") for _f, m, lab, _s, _src in pics if m != "now"}}
    q = {"key": "pick", "label": "Which picture should this use?",
         "explain": "Each row: your pick as it was drawn (or what ships), then each redraw by your notes.",
         "options": [["A", "use option A"], ["B", "use option B"], ["C", "use option C"],
                     ["ship", "keep the picture before (your pick as drawn, or what ships)"],
                     ["redraw", "none of these: redraw it"]],
         "rows": rows}
    (HERE / f"{SHEET}.question.json").write_text(json.dumps(q, indent=1) + "\n")
    (HERE / f"{SHEET}.references.json").write_text(json.dumps(refs, indent=1) + "\n")
    (HERE / "pick_labels.json").write_text(json.dumps({SHEET: labels}, indent=1) + "\n")
    PICK_DIR.mkdir(parents=True, exist_ok=True)
    return subprocess.call([sys.executable, str(C.REPO / "src/RimMandrake/Utils/art/pick_image.py"), "--dir", str(HERE),
                            "--labels", str(HERE / "pick_labels.json"), "--out", str(PICK_DIR), "--root", str(C.REPO),
                            SHEET])


# ============================================================================================== main
def build():
    made = {}
    for part in sys.argv[2:] or ["steel", "sign", "reel", "gate"]:
        {"steel": build_steel, "sign": build_sign, "reel": build_reel, "gate": build_gate}[part](made)
    p = OUT / "made.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(made)
    p.write_text(json.dumps(old, indent=1) + "\n")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        C.codex_many({n: (p, [SIGN_RAW_PICK]) for n, p in SIGN.items()}, RAW, sys.argv[2:] or None)
    elif cmd == "build":
        build()
    elif cmd == "sheet":
        sys.exit(sheet())
    elif cmd == "judge":
        import judge_redraw
        judge_redraw.main(sys.argv[2:])
    else:
        print(__doc__)
