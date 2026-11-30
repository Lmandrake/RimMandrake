#!/usr/bin/env python3
"""Group 5: the four placeholder arts of RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO.

  gravel   RM_Gravel draws vanilla Things/Filth/RubbleRock: its own broken-rock pile (Codex, two options).
  bubble   RM_Fleck_LiquidBubble (the sunk-geyser plume) draws Biotech's Things/Mote/VatBubble: its own bubble (Codex, two).
  reeltail the Modern hose reel's drum is a red firehose (Styles/Modern/Reel_*), but the paid-out hose it lays
           (Styles/Modern/Strand_Flat, Strand_Plump) is beige: the strand recoloured to the drum's red (two shades),
           keeping the strand's own weave and shading.
  icons    every four-looks menu shows each look's thing as its icon: one icon per look, shared by every menu (Codex,
           two sets of four).

    g5_placeholders.py gen | build | judge
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import common as C

HERE = Path(__file__).resolve().parent
RAW, OPT = HERE / "g5_raw", HERE / "g5_options"
HOSE = C.TEX / "RimMandrake/FlowWorks/Hose/Styles/Modern"

OBJ = ("A single game sprite for RimWorld, seen from above at the RimWorld camera angle, centred, filling the middle "
       "two thirds of a square image. Fully transparent background (real alpha channel), no ground, no shadow, no text. "
       "Square 1024x1024 image. ")
ICON = ("A single square game UI icon for RimWorld's build menu: one bold readable emblem centred, filling most of the "
        "square, painted with soft shading, readable at 64 px. Fully transparent background (real alpha channel), no "
        "text, no letters, no frame. Square 1024x1024 image. ")
JOBS = {
    "gravel_A": OBJ + C.STYLE + "A small heap of crushed grey gravel: angular broken rock chips of mixed sizes, grey and "
                "pale brown stone, a few larger shards on top.",
    "gravel_B": OBJ + C.STYLE + "A low rounded pile of broken stone and gravel: sharp-edged grey rock fragments, dust "
                "between them, some darker wet-looking stones.",
    "bubble_A": OBJ + C.STYLE + "One round bubble of hot water rising to the surface: a clear, mostly transparent sphere "
                "with a bright white highlight, a thin pale rim and a faint blue tint.",
    "bubble_B": OBJ + C.STYLE + "One bursting bubble of boiling water: a thin translucent dome popping open with a few "
                "tiny droplets and a wisp of white steam, pale blue-white.",
    "icon_A_Scrapper": ICON + C.STYLE + "Emblem for the SCRAPPER look: a rusty salvaged steel plate patched with bolts and a "
                       "welded seam, orange rust on grey.",
    "icon_A_Industrial": ICON + C.STYLE + "Emblem for the INDUSTRIAL look: a heavy dark-grey steel gear with a "
                         "yellow-and-black hazard band.",
    "icon_A_Modern": ICON + C.STYLE + "Emblem for the MODERN look: a clean pale-blue painted pipe elbow with a polished "
                     "chrome coupling.",
    "icon_A_Futuristic": ICON + C.STYLE + "Emblem for the FUTURISTIC look: a sleek white hexagonal composite panel with a "
                         "glowing cyan line.",
    "icon_B_Scrapper": ICON + C.STYLE + "A round badge for the SCRAPPER look: a disc of mismatched riveted scrap metal, "
                       "rust and bare steel, a crude welded cross.",
    "icon_B_Industrial": ICON + C.STYLE + "A round badge for the INDUSTRIAL look: a disc of dark painted steel with a "
                         "yellow-and-black hazard ring and four bolts.",
    "icon_B_Modern": ICON + C.STYLE + "A round badge for the MODERN look: a disc of clean brushed aluminium with a pale "
                     "blue enamel centre.",
    "icon_B_Futuristic": ICON + C.STYLE + "A round badge for the FUTURISTIC look: a white ceramic disc with a thin glowing "
                         "cyan ring inlaid.",
}
LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]


def conform(raw: Path, size: int, fill: float) -> Image.Image:
    """The drawing cut to its alpha box and fitted, centred, into size x size at `fill` of the canvas."""
    im = Image.open(raw).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())
    s = fill * size / max(im.size)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", (size, size))
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def red_strand(src: Path, dark, light) -> Image.Image:
    im = Image.open(src).convert("RGBA")
    a = np.array(im).astype(float)
    lum = (a[:, :, :3] @ [0.3, 0.59, 0.11]) / 255.0
    m = a[:, :, 3] > 100
    lo, hi = np.percentile(lum[m], [3, 97])
    t = np.clip((lum - lo) / max(1e-3, hi - lo), 0, 1)[..., None]
    a[:, :, :3] = np.array(dark, float) * (1 - t) + np.array(light, float) * t
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def drum_red() -> tuple:
    """The drum's red, measured on Reel_Deployed.png: the median of its strongly red pixels."""
    a = np.array(Image.open(HOSE / "Reel_Deployed.png").convert("RGBA")).astype(int)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    m = (al > 200) & (r > 120) & (r > g * 2) & (r > b * 2)
    return tuple(int(x) for x in np.median(a[m][:, :3], axis=0))


def reel_scene(strand: Image.Image | None, ppc=128) -> Image.Image:
    """The Modern reel (1 cell) with 4 cells of its paid-out hose laid east from its outlet, on stand-in ground."""
    img = Image.new("RGBA", (6 * ppc, 2 * ppc), (128, 104, 74, 255))
    st = strand or Image.open(HOSE / "Strand_Flat.png").convert("RGBA")
    h = round(ppc * 0.22)
    st = st.resize((round(st.width * h / st.height), h), Image.LANCZOS)
    y = round(1.0 * ppc - h / 2)
    for x in range(round(0.95 * ppc), 6 * ppc, st.width):   # from under the drum (judge 2026-11-29: a gap read as a break)
        img.alpha_composite(st, (x, y))
    reel = Image.open(HOSE / "Reel_Deployed.png").convert("RGBA").resize((ppc, ppc), Image.LANCZOS)
    img.alpha_composite(reel, (round(0.5 * ppc), round(0.5 * ppc)))
    return img


def bubble_scene(raw: Path, ppc=128) -> Image.Image:
    """Bubbles at drawSize 0.18 (the fleck's size) rising in a 3 x 2 cell pool of hot water (flat stand-in colour)."""
    img = Image.new("RGBA", (3 * ppc, 2 * ppc), (40, 92, 120, 255))
    b = conform(raw, 256, 0.95).resize((round(0.18 * ppc),) * 2, Image.LANCZOS)
    rnd = np.random.default_rng(4)
    for _ in range(14):
        x, y = rnd.uniform(0.3, 2.6) * ppc, rnd.uniform(0.3, 1.6) * ppc
        img.alpha_composite(b, (int(x), int(y)))
    return img


def build():
    OPT.mkdir(exist_ok=True)
    made = {}
    for k in ("A", "B"):
        if (RAW / f"gravel_{k}.png").exists():
            conform(RAW / f"gravel_{k}.png", 256, 0.86).save(OPT / f"gravel_{k}.png")
            made[f"gravel_{k}"] = "the gravel pile, 256 px canvas, one cell"
        if (RAW / f"bubble_{k}.png").exists():
            conform(RAW / f"bubble_{k}.png", 128, 0.95).save(OPT / f"bubble_{k}.png")
            bubble_scene(RAW / f"bubble_{k}.png").save(OPT / f"bubble_{k}_in_pool.png")
            made[f"bubble_{k}_in_pool"] = "the plume bubble at its fleck size (0.18 cell), 14 of them in a 3 x 2 pool"
    red = drum_red()
    dark = tuple(int(c * 0.42) for c in red)
    light = tuple(min(255, int(c * 1.25)) for c in red)
    faded = tuple(int(c * 0.8 + 40) for c in red)
    reel_scene(None).save(OPT / "reeltail_now.png")
    made["reeltail_now"] = "what ships: red drum, beige paid-out hose"
    for k, (d, l) in {"A": (dark, light), "B": (tuple(int(c * 0.5) for c in faded), faded)}.items():
        for n in ("Strand_Flat", "Strand_Plump"):
            red_strand(HOSE / f"{n}.png", d, l).save(OPT / f"reeltail_{k}_{n}.png")
        reel_scene(Image.open(OPT / f"reeltail_{k}_Strand_Flat.png")).save(OPT / f"reeltail_{k}.png")
        made[f"reeltail_{k}"] = f"paid-out hose recoloured to the drum's red {red}" + (" (matched)" if k == "A" else " (sun-faded)")
    for k in ("A", "B"):
        icons = [conform(RAW / f"icon_{k}_{lk}.png", 128, 0.92) for lk in LOOKS if (RAW / f"icon_{k}_{lk}.png").exists()]
        if len(icons) == 4:
            row = Image.new("RGBA", (4 * 128 + 3 * 16, 128))
            for i, ic in enumerate(icons):
                ic.save(OPT / f"icon_{k}_{LOOKS[i]}.png")
                row.alpha_composite(ic, (i * 144, 0))
            row.save(OPT / f"icons_{k}_set.png")
            made[f"icons_{k}_set"] = f"icon set {k}, left to right Scrapper, Industrial, Modern, Futuristic (128 px each)"
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(json.dumps(made, indent=1))


def judge_all(only=None):
    import judge as J
    if only:
        _j = J.judge
        J = type("J", (), {"play_copy": staticmethod(J.play_copy),
                           "judge": staticmethod(lambda g, *a, **k: _j(g, *a, **k) if g in only else None)})
    made = json.loads((OPT / "made.json").read_text())
    V = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core")
    facts = (" Facts: new art for the next FlowWorks version; nothing is installed; the raw drawing is attached over a "
             "checkerboard for alpha. Each placeholder art today is borrowed from vanilla or Biotech, or mismatched.")
    J.judge("g5_gravel", "RM_Gravel, the FlowWorks gravel item (a stack of crushed rock dug from pits); one cell",
            "(none recorded; the ticket: RM_Gravel uses the placeholder texture Things/Filth/RubbleRock; it needs its own "
            "broken-rock pile sprite)",
            [(n, made[n], [OPT / f"{n}.png", J.play_copy(OPT / f"{n}.png", 256)], (1, 1)) for n in made if n.startswith("gravel")],
            [], "Each candidate is a 256 px picture of one cell." + facts, ppc=256)
    J.judge("g5_bubble", "RM_Fleck_LiquidBubble, the bubbles of a sunk geyser's plume (fleck drawSize 0.18 cell)",
            "(none recorded; the ticket: real art for the sunk-geyser bubble plume; today it reuses Biotech's vat bubble)",
            [(n, made[n], [OPT / f"{n}.png", OPT / f"{n.replace('_in_pool', '')}.png"], (3, 2)) for n in made
             if n.startswith("bubble")], [],
            "Each candidate: bubbles at their true fleck size in a 3 x 2 cell pool of hot water (flat stand-in blue, "
            "128 px per cell), and the single bubble at 128 px." + facts)
    J.judge("g5_reeltail", "the Modern hose reel's paid-out hose (Strand_Flat / Strand_Plump), drawn by C# from the reel",
            "(the ticket: a judge saw a red drum and a beige tail on the Modern hose reel; match it or rule it fine)",
            [(n, made[n], [OPT / f"{n}.png", OPT / f"{n}_Strand_Flat.png"], (6, 2)) for n in made
             if n.startswith("reeltail_") and not n.endswith("now")],
            [("what ships: the Modern reel and its beige paid-out hose", OPT / "reeltail_now.png")],
            "Each scene: the Modern reel (1 cell) and 4 cells of its paid-out hose, 128 px per cell, stand-in ground." + facts)
    J.judge("g5_icons", "the look icons of every four-looks menu (FlowWorks and Gimme Some Slack): one icon per look",
            "(the ticket: every four-looks menu shows one proper icon per look, from one shared piece)",
            [(n, made[n], [OPT / f"{n}.png"]) for n in made if n.startswith("icons_")], [],
            "Each candidate is one set of four 128 px icons, left to right Scrapper, Industrial, Modern, Futuristic. A "
            "menu draws them at about 64 px. A set is judged as a set: each icon must read as its look and the four must "
            "be told apart." + facts, ppc=128)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        C.codex_many(JOBS, RAW, workers=12)
    elif cmd == "build":
        build()
    elif cmd == "judge":
        judge_all(sys.argv[2:] or None)
    else:
        print(__doc__)
