#!/usr/bin/env python3
"""Group 3 (the concealed pit lid) and group 4 (the tossed flame): the scenes the sheets show.

Group 3: a covered region of 3 x 4 cells in a 5 x 6 cell patch of ground, over Soil, Sand and grass (vanilla grass plants
on Soil). The lid's face is the ground's own terrain, continuous with its surroundings (the concealment he asked for); the
only art is the TELL, one edge strip per option laid along every border edge with its outer side outward. Vanilla terrain
pictures (observed/inventory/bundle_textures, read-only) at 128 px per cell (the vanilla texture's 1024 px drawn over 16 cells).

Group 4: a 7 x 3 cell scene: a vanilla human on the left tosses the burning object toward a target cell on the right; the
object is shown in flight at the top of its arc with its trail behind it, along the arc's tangent.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

from PIL import Image

import common as C

HERE = Path(__file__).resolve().parent
RAW = HERE / "g34_raw"
O3, O4 = HERE / "g3_options", HERE / "g4_options"
VAN = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core")
PPC = 128


def ground(kind: str, w: int, h: int, seed=7) -> Image.Image:
    src = Image.open(VAN / ("Sand.png" if kind == "sand" else "Soil.png")).convert("RGBA")
    src = src.resize((16 * PPC, 16 * PPC), Image.LANCZOS)
    out = Image.new("RGBA", (w * PPC, h * PPC))
    for x in range(0, out.width, src.width):
        for y in range(0, out.height, src.height):
            out.paste(src, (x, y))
    if kind == "grass":
        rnd = random.Random(seed)
        g = Image.open(VAN / "GrassA.png").convert("RGBA")
        for _ in range(int(w * h * 0.9)):
            s = int(PPC * rnd.uniform(0.7, 1.1))
            gi = g.resize((s, s), Image.LANCZOS)
            if rnd.random() < 0.5:
                gi = gi.transpose(Image.FLIP_LEFT_RIGHT)
            out.alpha_composite(gi, (int(rnd.uniform(-0.3, w - 0.5) * PPC), int(rnd.uniform(-0.5, h - 0.7) * PPC)))
    return out


def strip(name: str, thick=0.32) -> Image.Image:
    """The raw edge strip cut to its alpha rows, scaled so its height is `thick` cells (its long side keeps its aspect)."""
    im = Image.open(RAW / f"{name}.png").convert("RGBA")
    box = im.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    im = im.crop((0, box[1], im.width, box[3]))
    h = max(2, round(thick * PPC))
    return im.resize((max(2, round(im.width * h / im.height)), h), Image.LANCZOS)


def lay_edge(img: Image.Image, st: Image.Image, x0, y0, length_cells, side):
    """Lay the strip along one border edge starting at cell corner (x0, y0), outward side `side` (N, S, E, W); the
    strip's bottom row is its outer side. It is tiled along the edge and centred on the edge line."""
    L = round(length_cells * PPC + st.height)        # past each corner by half a strip, so corners close
    row = Image.new("RGBA", (L, st.height))
    for x in range(0, L, st.width):
        row.paste(st, (x, 0))
    rot = {"S": 0, "N": 180, "E": 90, "W": -90}[side]
    r = row.rotate(rot, expand=True)
    hw = st.height / 2
    if side in ("N", "S"):
        img.alpha_composite(r, (int(x0 * PPC - hw), int(y0 * PPC - hw)))
    else:
        img.alpha_composite(r, (int(x0 * PPC - hw), int(y0 * PPC - hw)))


def pit_panel(kind: str, tell: str | None, cover: Path | None = None) -> Image.Image:
    """One 5x6 ground patch; the compared covered region is 3x4 cells.

    A kept one-cell cover is repeated at its own cell size, never stretched to
    the region. This gives the existing art and proposed edge tells the same
    footprint and human comparison. The default scene remains uncovered.
    """
    img = ground(kind, 5, 6)
    if cover is not None:
        tile = Image.open(cover).convert("RGBA").resize((PPC, PPC), Image.LANCZOS)
        for x in range(1, 4):
            for y in range(1, 5):
                img.alpha_composite(tile, (x * PPC, y * PPC))
    if tell:
        st = strip(tell)
        x0, y0, x1, y1 = 1, 1, 4, 5                 # the covered region, cells [1,4) x [1,5)
        lay_edge(img, st, x0, y0, x1 - x0, "N")
        lay_edge(img, st, x0, y1, x1 - x0, "S")
        lay_edge(img, st, x0, y0, y1 - y0, "W")
        lay_edge(img, st, x1, y0, y1 - y0, "E")
    hum, m, off = human()
    img.alpha_composite(hum, (int(4.5 * PPC - m / 2), int(5.4 * PPC - m / 2 - off)))   # beside the region, for scale
    return img


def g3_build():
    O3.mkdir(exist_ok=True)
    made = {}
    for tell, what in [("tell_A_tarp_fringe", "a ragged, frayed tarp edge"),
                       ("tell_B_sunken_seam", "a thin sunken seam with loose clods"),
                       ("tell_C_brush_tufts", "a sparse line of dry camouflage brush"),
                       ("tell_D_stake_cord", "small stakes and a cord over a tucked tarp edge")]:
        panels = [pit_panel(k, tell) for k in ("soil", "sand", "grass")]
        out = Image.new("RGBA", (sum(p.width for p in panels), panels[0].height))
        x = 0
        for p in panels:
            out.paste(p, (x, 0)); x += p.width
        name = "pitlid_" + tell.split("_", 1)[1]
        out.save(O3 / f"{name}.png")
        made[name] = f"{what}, around a covered 3 x 4 region; left to right over soil, sand and grass"
        print(name, out.size)
    (O3 / "made.json").write_text(json.dumps(made, indent=1) + "\n")


# ------------------------------------------------------------------------------------------------------- group 4
def human():
    sys.path.insert(0, str(C.REPO / "src/RimMandrake/Utils/art"))
    import scale_panel
    return scale_panel.human_sprite(PPC)


def flame_scene(obj: str, trail: str) -> Image.Image:
    # 5 x 3 cells, the colonist on the RIGHT tossing leftward, so the object in flight sits in the left two cells that a
    # sheet's max-zoom panel shows (the first staging, 7 cells tossing rightward, left the object outside that crop)
    img = ground("soil", 5, 3)
    hum, m, off = human()
    img.alpha_composite(hum, (int(4.2 * PPC - m / 2), int(2.0 * PPC - m / 2 - off)))
    # the arc: from the hand (3.9, 1.8) to the target (0.7, 1.8), apex 1.0 cell up the screen; the object at t = 0.7
    a, b, H, t = (3.9, 1.8), (0.7, 1.8), 1.0, 0.7
    px = lambda s: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s - 4 * H * s * (1 - s))
    p = px(t)
    q = px(t - 0.01)
    ang = math.degrees(math.atan2(-(p[1] - q[1]), p[0] - q[0]))
    # target mark: a faint ring where it will land
    tr = Image.new("RGBA", (PPC, PPC // 2))
    from PIL import ImageDraw
    ImageDraw.Draw(tr).ellipse((4, 4, PPC - 4, PPC // 2 - 4), outline=(255, 140, 40, 150), width=3)
    img.alpha_composite(tr, (int(b[0] * PPC - PPC / 2), int(b[1] * PPC)))
    # trail: 1.7 cells long, 0.34 cells thick, its bright (right) end at the object, along the tangent
    ti = Image.open(RAW / f"{trail}.png").convert("RGBA")
    bb = ti.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox()
    ti = ti.crop(bb).resize((int(1.7 * PPC), int(0.34 * PPC)), Image.LANCZOS)
    pad = Image.new("RGBA", (ti.width * 2, ti.height))
    pad.paste(ti, (0, 0))                     # the trail's bright end at the pad's centre = the object
    r = pad.rotate(ang, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(r, (int(p[0] * PPC - r.width / 2), int(p[1] * PPC - r.height / 2)))
    oi = Image.open(RAW / f"{obj}.png").convert("RGBA")
    oi = oi.crop(oi.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox())
    s = 0.5 * PPC / max(oi.size)
    oi = oi.resize((max(2, int(oi.width * s)), max(2, int(oi.height * s))), Image.LANCZOS)
    img.alpha_composite(oi, (int(p[0] * PPC - oi.width / 2), int(p[1] * PPC - oi.height / 2)))
    return img


def g4_build():
    O4.mkdir(exist_ok=True)
    made = {}
    for obj, what in [("flame_A_rag_bundle", "a burning bundle of oil-soaked rags tied with wire"),
                      ("flame_B_pitch_pot", "a small clay pot of burning pitch"),
                      ("flame_C_brand", "a short burning brand, its cloth-wrapped tip blazing")]:
        n = "toss_" + obj.split("_", 1)[1]
        flame_scene(obj, "trail_B_smoke_ribbon").save(O4 / f"{n}.png")
        made[n] = f"the object: {what}; in flight with trail B (smoke ribbon with embers)"
    for trail, what in [("trail_A_cinders_smoke", "a thin wisp of smoke with glowing cinders"),
                        ("trail_B_smoke_ribbon", "a ribbon of dark smoke with embers")]:
        n = "trail_" + trail.split("_", 1)[1]
        flame_scene("flame_A_rag_bundle", trail).save(O4 / f"{n}.png")
        made[n] = f"the trail: {what}; behind object A (rag bundle)"
    (O4 / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(made)


if __name__ == "__main__":
    g3_build()
    g4_build()
