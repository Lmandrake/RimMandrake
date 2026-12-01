#!/usr/bin/env python3
"""The automated smelter of Wrecked Machines without lit lights in its art: a cold base and a fire layer for each
grade and facing, the layer made by program and checked.

Item RIMMANDRAKE_SPLIT_SMELTER_LIGHTS_FROM_ART_POWER_LIGHTS_THEM. The owner, about 10:36 PM PST 2026-11-30: "For the
smelter art, you should not encode glowing lights into an object. Lights should turn on when power is connected not as
part of permanent art. But it's ok to keep them as suggestions. I think it would be very cool if the light flickered and
erratically shone in the kludged and held solid in the refurbished with occasional pulses of power from within."

His correction, about 10:48 PM PST 2026-11-30: "The smelter's lights don't come from bulbs. It is a smelter. It's the
presence of (or malfunctioning levels of) flame and smoke within." So the smelter's light is its fire.

The method:
- The lit picture of each grade and facing (smelter_grades/pictures, smelter_pristine/pictures C) is the suggestion. It
  stays on disk, unchanged.
- One Codex $imagegen edit draws the COLD smelter: no flame, glow or smoke; every lamp, LED and screen a dark fixture
  (`draw`). For Kludged, a second edit draws the WORKING smelter: where the lit picture had a white and a red bulb in
  the heat ring, malfunctioning flame and smoke within (`draw <Grade>_<view>_work@<tag>`). Refurbished and Pristine use
  their lit picture as the working picture (flame in every opening, one colour).
- Each edit is laid onto its source canvas (`fine_fit`), and only the zone that it changed on purpose is taken: outside
  that zone the result IS the source picture to the pixel (`compose`).
- The fire layer is the exact alpha-over difference (`unblend`): cold, then the layer with a plain alpha blend, gives
  the working picture. Its alpha times a strength is what the game would drive (flicker, pulse).
- `check` decides each pair: it rebuilds, nothing outside the zone changed, the zone is small. `selftest` plants a
  moved part, a missing flame and a redrawn base, and shows each one red. Whether every light reads as off is the blind
  judge's question (bright paint and a lit lamp have the same pixels).

Files and defs still say Repaired for the grade Refurbished. Nothing here writes the mod's Textures tree, a def or C#.

    lights.py prompt <Grade> <view>             print the cold prompt
    lights.py draw <Grade>_<view>[_work]@<tag>  raw Codex edits, in parallel (skips one that exists)
    lights.py repair <name>@<tag> ...           the two focused Kludged tie repairs (grades.py FIXES), in parallel
    lights.py accept <Grade>_<view> [<tag>]     fit + compose -> bases/*_cold.png, working/*_working.png (Kludged),
                                                layers/*_fire.png, zones/*_zone.png
    lights.py douse <Grade>_<view>              darken cyan LED strips that a cold edit left lit, by program
    lights.py check [<Grade>_<view> ...]        the check of each pair -> check.json
    lights.py selftest                          the check red on planted faults, green on a real pair
    lights.py judge <round>                     blind: the tie repairs, each cold picture, each new working picture
    lights.py judge-repair <round> <names>...   blind: the one check of a repaired cold picture
    lights.py animate <out.webp>                Kludged, Refurbished, Pristine south side by side, 10 s
    lights.py pick <out.png>                    the owner's pick image: cold and working, then true scale
"""
from __future__ import annotations

import json
import math
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
GR = HERE.parent / "smelter_grades"
sys.path.insert(0, str(GR))
import grades as G  # noqa: E402  (pic, fit_to, judge plumbing; pristine helpers as G.P)

P = G.P
REPO = G.REPO
STORE = Path("/mnt/d/ClaudeWork/rimmandrake/art/smelter_lights_2026-11-30")   # agent storage: raw outputs
RAW = STORE / "raw"
BASES, LAYERS, PROMPTS, JUDGE = HERE / "bases", HERE / "layers", HERE / "prompts", HERE / "judge"
SCRATCH = Path("/mnt/d/ClaudeWork/rimmandrake/blind_smelter_lights")
VIEWS = G.VIEWS
LIT_GRADES = ["Kludged", "Refurbished", "Pristine"]
ALL = G.ALL


def lit(grade: str, view: str) -> Path:
    return G.pic(grade, view)


def base_path(grade: str, view: str) -> Path:
    return BASES / f"Smelter_{grade}_{view}_unlit.png"


def layer_path(grade: str, view: str) -> Path:
    return LAYERS / f"Smelter_{grade}_{view}_light.png"


# ---------------------------------------------------------------------------------------------------------------------
# The two red Kludged pictures: one focused edit each (the repair that art_smelter_grades_2026-11-30.md names)

KEEP_REST = ("Keep every other pixel of the machine exactly as it is: the same canvas, framing, camera, parts, wounds, "
             "fixes, colours and lights. Real transparent background, no text.")
REPAIRS = {
    "Kludged_east_ties2": (
        "Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its east "
        "facing, kludged back to life by scavengers. Change ONLY these two things: (1) at the output bay on the LEFT "
        "edge, on the bay's RIGHT side, where the arrow-lamp post meets the top rail and where it meets the bottom "
        "rail, there are two small twists of wire that tie nothing: remove both twists, and paint plain post and rail "
        "there. The wire loops that hold the corrugated tin to the bay's rails and the wire that the caged lamp hangs "
        "from stay. (2) at the deck's BOTTOM edge, the old beige computer box with the small green screen: the twine "
        "wound round its base now plainly ties the box down: each loop of twine runs round the box AND round the "
        "deck's edge rail right beside it, knotted, so the box is tied to the rail. " + KEEP_REST,
        lambda: [lit("Kludged", "east")]),
    "Kludged_north_ties2": (
        "Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its north "
        "facing, kludged back to life by scavengers. Change ONLY this one thing: at the deck's RIGHT edge, the old "
        "beige computer box with the small green screen: the cloth strip round its base now plainly ties the box "
        "down: the strip wraps round the box AND round the deck's edge rail right beside it, knotted, so the box is "
        "tied to the rail. " + KEEP_REST,
        lambda: [lit("Kludged", "north")]),
}
G.FIXES.update(REPAIRS)


# ---------------------------------------------------------------------------------------------------------------------
# The unlit base: one Codex edit with every light off

LIGHTS = {
    "Kludged": ("the caged work lamp under the tin roof over the output bay; the few lit segments of the heat ring round "
                "the dome's lower edge, and the white bulb and the red bulb among them; the small green screen of the "
                "old beige computer box; the amber arrow lamps of the input bays; every short lit length of cyan LED "
                "line on the deck's edges"),
    "Refurbished": ("every segment of the heat ring round the dome's lower edge; the amber arrow lamps of the three "
                    "input bays; the green arrow lamp and the green light strips of the output bay; the small green "
                    "screen of the grey readout box; every cyan LED line and every amber strip on the deck's edges and "
                    "on the bays; the warm light under the belts of the input bays"),
    "Pristine": ("every segment of the heat ring round the dome's lower edge; the amber arrow lamps of the three input "
                 "bays; the green arrow lamp and the green light strips of the output bay; the small readout screen on "
                 "the deck; every cyan LED line on the deck's edges and on the bays; the warm light under the belts of "
                 "the input bays"),
}


def unlit_prompt(grade: str, view: str) -> str:
    return ("Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its "
            f"{view} facing. Draw this SAME picture with the machine COLD and its power OFF: the furnace holds no fire, so no "
            "flame, no glow and no smoke shows in the heat ring's openings or anywhere, and no light is lit. Turn off "
            f"ONLY these lights: {LIGHTS[grade]}. Each of them stays in its place, at its size, in its frame, as a "
            "dark, cold, unlit fixture: a lamp lens, bulb, LED strip, ring segment or screen of dark glass or dark dead "
            "panel, so that a player can still see where each light is and what shape it has. Remove all of their "
            "glow: no light, no coloured glow, no halo and no bright coloured reflection on the metal round each "
            "light; the metal there shows its own plain colour, lit only by the scene's soft daylight from the top "
            "front. The copper coils behind glass are metal, not lights: keep them exactly as they are. Paint is not a "
            "light: keep every painted arrow and hazard stripe. Keep every other pixel exactly as it is: the same "
            "canvas, framing, camera, outline, parts, rust, paint and colours. Real transparent background, no text.")


# The owner, about 10:48 PM PST 2026-11-30: "The smelter's lights don't come from bulbs. It is a smelter. It's the
# presence of (or malfunctioning levels of) flame and smoke within." So the light of the heat ring is the furnace's fire
# seen through its openings. Where the Kludged lit picture shows a white bulb and a red bulb in the heat ring, its
# `working` picture shows malfunctioning flame and smoke instead (one edit of the lit picture).
WORK = {
    "Kludged": (
        "Use $imagegen to edit. Image 1 is one picture of an automated smelter for a RimWorld game, in its {view} "
        "facing, kludged back to life by scavengers, while it WORKS. The heat ring round the lower edge of the furnace "
        "dome is a row of small openings (windows) into the furnace. Change ONLY the heat ring and the dome round it: "
        "there are no bulbs. Remove the white bulb, the red bulb and every lamp-like lit segment of the ring, and show "
        "instead the furnace's own FIRE seen from outside through the openings: a MALFUNCTIONING fire. Flame shows in "
        "some openings and is missing in others, which stay dark and sooty; where flame shows, its colour is uneven "
        "and dirty (a smoky red in one, a dull sooty orange in another, a sickly yellow tongue in a third), as if it "
        "flares and gutters. The glow of the flame falls only a little on the metal right round each lit opening. "
        "Thin wisps of grey-black smoke leak where they must not: from one or two of the openings and from one seam "
        "or crack of the dome, small and semi-transparent, so that every part of the machine stays readable under "
        "them. Keep every other pixel exactly as it is: the same canvas, framing, camera, outline, parts, ties, rust, "
        "paint, colours, the dome's cap and hose, and every other lamp, screen and LED as Image 1 shows it. Real "
        "transparent background, no text."),
}


def work_prompt(grade: str, view: str) -> str:
    return WORK[grade].format(view=view)


def draw(key: str) -> int:
    """key = <Grade>_<view>@<tag> (a cold edit) or <Grade>_<view>_work@<tag> (a working edit, flame and smoke)"""
    name, tag = key.split("@")
    grade, view, *kind = name.split("_")
    kind = kind[0] if kind else "unlit"
    out = RAW / f"{grade}_{view}_{kind}_{tag}.png"
    if out.exists():
        return 0
    src = lit(grade, view)
    text = work_prompt(grade, view) if kind == "work" else unlit_prompt(grade, view)
    PROMPTS.mkdir(exist_ok=True)
    (PROMPTS / f"{grade}_{view}_{kind}_{tag}.prompt.txt").write_text(text + f"\n\nimages: {src}\n")
    return P.codex_one(out, text, [src])


def _draw_any(key: str) -> int:
    name = key.split("@")[0]
    return G.draw(key) if name in G.FIXES else draw(key)


# ---------------------------------------------------------------------------------------------------------------------
# Fit, compose, the fire layer, the check

WORKING, ZONES = HERE / "working", HERE / "zones"
FIRE_GRADES = {"Kludged": "work", "Refurbished": "lit", "Pristine": "lit"}   # Kludged: a new working picture (flame)
ZONE_SHARE_MAX = 0.35      # danger: an edit that redrew the machine, not its fire and lights, shows as a large zone.
#                            Measured: the real zones hold 0.04 to 0.24 of the machine (Refurbished and Pristine carry
#                            many LED strips; check.json, zone_share); a redrawn machine is near 1.
REBUILD_TOL = 6            # 8-bit levels; danger: a layer that does not give the working picture back. The unblend
#                            rounds to 8 bits, so a real pair rebuilds within a few levels (check.json, rebuild_max).
REBUILD_SPECK = 16         # pixels over REBUILD_TOL that still rebuild: fewer than a 4 x 4 speck, which no eye sees.
#                            Measured: a smoke pixel on the soft rim can need more colour than its alpha carries (1 px
#                            at 7 levels, Kludged south); a missing flame is hundreds of pixels.
GLOW_V, GLOW_S = 0.93, 0.45   # a pixel that glows: very bright and coloured (paint and copper stay under it: check)


def cold_path(grade: str, view: str) -> Path:
    return BASES / f"Smelter_{grade}_{view}_cold.png"


def working_path(grade: str, view: str) -> Path:
    """The picture of the smelter at work: Kludged has its own (flame and smoke); the other grades use the lit one."""
    return WORKING / f"Smelter_{grade}_{view}_working.png" if FIRE_GRADES[grade] == "work" else lit(grade, view)


def fire_path(grade: str, view: str) -> Path:
    return LAYERS / f"Smelter_{grade}_{view}_fire.png"


def zone_path(grade: str, view: str, kind: str) -> Path:
    return ZONES / f"Smelter_{grade}_{view}_{kind}_zone.png"


def f32(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0


def on_grey(a: np.ndarray) -> np.ndarray:
    """premultiplied onto mid grey, luminance"""
    rgb = a[..., :3] * a[..., 3:4] + 0.45 * (1 - a[..., 3:4])
    return rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


def _place(raw: Image.Image, W: int, H: int, k: float, dx: float, dy: float) -> Image.Image:
    """the raw edit resized to the canvas, then scaled by k about the centre and shifted by (dx, dy)"""
    im = raw.resize((W, H), Image.LANCZOS)
    cx, cy = W / 2, H / 2
    a = 1 / k       # inverse map: out(x, y) <- in((x - cx - dx) / k + cx, (y - cy - dy) / k + cy)
    return im.transform((W, H), Image.AFFINE, (a, 0, cx - (cx + dx) * a, 0, a, cy - (cy + dy) * a), Image.BICUBIC)


def fine_fit(raw_path: Path, ref_path: Path) -> tuple[Image.Image, dict]:
    """Lay a raw Codex edit onto its source picture: the scale and shift that make the two most alike (a robust mean
    of the luminance difference: the worst 15 % is left out, since the lights changed on purpose)."""
    ref = Image.open(ref_path).convert("RGBA")
    W, H = ref.size
    raw = Image.open(raw_path).convert("RGBA")
    refs = {q: on_grey(f32(ref.resize((W // q, H // q), Image.LANCZOS))) for q in (4, 2)}

    def score(k, dx, dy, q):
        im = _place(raw, W, H, k, dx, dy).resize((W // q, H // q), Image.LANCZOS)
        d = np.abs(on_grey(f32(im)) - refs[q]).ravel()
        d.sort()
        return float(d[: int(len(d) * 0.85)].mean())
    best = (9.0, 1.0, 0.0, 0.0)
    for k in np.arange(0.97, 1.0301, 0.01):
        for dx in range(-12, 13, 4):
            for dy in range(-12, 13, 4):
                sc = score(k, dx, dy, 4)
                if sc < best[0]:
                    best = (sc, float(k), float(dx), float(dy))
    _, k0, x0, y0 = best
    best = (9.0, k0, x0, y0)
    for k in np.arange(k0 - 0.006, k0 + 0.0061, 0.002):
        for dx in np.arange(x0 - 3, x0 + 3.01, 1.0):
            for dy in np.arange(y0 - 3, y0 + 3.01, 1.0):
                sc = score(k, dx, dy, 2)
                if sc < best[0]:
                    best = (sc, float(k), float(dx), float(dy))
    sc, k, dx, dy = best
    return _place(raw, W, H, k, dx, dy), {"scale": round(k, 4), "shift": [dx, dy], "residual": round(sc * 255, 2),
                                          "raw": raw_path.name}


def _grow(m: np.ndarray, px: int) -> np.ndarray:
    im = Image.fromarray((m * 255).astype(np.uint8))
    for _ in range(max(1, px // 4)):
        im = im.filter(ImageFilter.MaxFilter(9))
    return np.asarray(im) > 127


def _shrink(m: np.ndarray, px: int) -> np.ndarray:
    return ~_grow(~m, px)


def compose(src: Path, fitted: Image.Image, kind: str) -> tuple[Image.Image, np.ndarray, dict]:
    """Take only what the edit changed on purpose: the zone where the fitted edit differs clearly from its source
    (blurred, specks removed, grown and feathered). Everywhere else the result IS the source picture."""
    a, b = f32(Image.open(src)), f32(fitted)
    pa = a[..., :3] * a[..., 3:4]
    pb = b[..., :3] * b[..., 3:4]
    d = np.abs(pa - pb).max(axis=2)
    d = np.asarray(Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
    core = d > 26
    core = _grow(_shrink(core, 4), 4)            # specks of re-rendered texture go; a light stays
    zone = _grow(core, 10)
    # feathered inward, so that outside the zone the result is the source to the pixel; the silhouette's soft edge
    # stays the source's (a light is never on the anti-aliased rim, and alpha-over cannot change a colour there)
    m = np.asarray(Image.fromarray((_shrink(zone, 8) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)),
                   dtype=np.float32) / 255.0 * zone * (a[..., 3] >= 0.98)
    m = m[..., None]
    out = a.copy()
    out[..., :3] = a[..., :3] * (1 - m) + b[..., :3] * m
    if kind == "work":     # smoke may leave the silhouette: its alpha comes in, inside the zone only
        mz = np.asarray(Image.fromarray((_shrink(zone, 8) * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255.0 * zone
        out[..., 3] = np.maximum(a[..., 3], b[..., 3] * mz)
        under = (a[..., 3] < 0.5) & (out[..., 3] > a[..., 3])
        out[under, :3] = b[under, :3]
    opaque = a[..., 3] > 0.5
    info = {"zone_share": round(float((zone & opaque).sum() / max(1, opaque.sum())), 4)}
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)), zone, info


def unblend(base: Image.Image, top: Image.Image) -> Image.Image:
    """The layer L of least alpha such that base, then L drawn over it with a plain alpha blend, gives top."""
    B, T = f32(base), f32(top)
    cb, ct = B[..., :3], T[..., :3]
    ab, at = B[..., 3], T[..., 3]
    up = np.where(ct > cb, (ct - cb) / np.maximum(1e-6, 1 - cb), 0)
    dn = np.where(ct < cb, (cb - ct) / np.maximum(1e-6, cb), 0)
    al = np.clip(np.maximum(up, dn).max(axis=2), 0, 1)
    al = np.where(np.abs(ct - cb).max(axis=2) * 255 < 3, 0, al)            # 8-bit noise is no light
    grow = at > ab + 2 / 255                                                # smoke outside the machine
    al = np.where((ab < 0.98) & ~grow, 0, al)                               # the soft rim carries no light
    al = np.where(grow, (at - ab) / np.maximum(1e-6, 1 - ab), al)          # there the alpha alone decides it
    al = np.ceil(al * 255) / 255                                            # 8-bit alpha, never short of the need
    with np.errstate(divide="ignore", invalid="ignore"):
        c_opaque = cb + (ct - cb) / al[..., None]
        c_grow = (ct * at[..., None] - cb * (ab * (1 - al))[..., None]) / al[..., None]
    c = np.where(grow[..., None], c_grow, c_opaque)
    c = np.where(al[..., None] > 0, c, 0)
    out = np.dstack([np.clip(np.nan_to_num(c), 0, 1), al])
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8))


def over(base: Image.Image, layer: Image.Image, strength=1.0) -> np.ndarray:
    """base, then the layer at `strength` (a number or one per pixel) drawn over it: straight RGBA float"""
    B, L = f32(base), f32(layer)
    al = L[..., 3] * np.asarray(strength, dtype=np.float32)
    ao = al + B[..., 3] * (1 - al)
    with np.errstate(divide="ignore", invalid="ignore"):
        co = (L[..., :3] * al[..., None] + B[..., :3] * (B[..., 3] * (1 - al))[..., None]) / ao[..., None]
    return np.nan_to_num(np.dstack([co, ao]))


def glow(a: np.ndarray) -> np.ndarray:
    """pixels that glow: very bright and coloured, opaque"""
    mx, mn = a[..., :3].max(axis=2), a[..., :3].min(axis=2)
    sat = (mx - mn) / np.maximum(1e-6, mx)
    return (mx >= GLOW_V) & (sat >= GLOW_S) & (a[..., 3] > 0.5)


def blobs(m: np.ndarray, min_px: int = 12) -> list[np.ndarray]:
    """connected regions (8-way) of a mask, each of at least min_px pixels (a flood fill over the mask's pixels)"""
    H, W = m.shape
    seen = np.zeros_like(m, dtype=bool)
    out = []
    for y0, x0 in zip(*np.nonzero(m)):
        if seen[y0, x0]:
            continue
        stack, pts = [(y0, x0)], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for yy in (y - 1, y, y + 1):
                for xx in (x - 1, x, x + 1):
                    if 0 <= yy < H and 0 <= xx < W and m[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
        if len(pts) >= min_px:
            r = np.zeros_like(m, dtype=bool)
            ys, xs = zip(*pts)
            r[list(ys), list(xs)] = True
            out.append(r)
    return out


def accept(grade: str, view: str, tag: str = "A") -> dict:
    """fit + compose the cold edit (and the working edit of a grade that has one), then the fire layer"""
    for d in (BASES, LAYERS, ZONES, WORKING):
        d.mkdir(exist_ok=True)
    rec = {}
    src = lit(grade, view)
    fitted, r = fine_fit(RAW / f"{grade}_{view}_unlit_{tag}.png", src)
    cold, zone, info = compose(src, fitted, "cold")
    cold.save(cold_path(grade, view))
    Image.fromarray((zone * 255).astype(np.uint8)).save(zone_path(grade, view, "cold"))
    rec["cold"] = {**r, **info}
    if FIRE_GRADES[grade] == "work":
        fw, r2 = fine_fit(RAW / f"{grade}_{view}_work_{tag}.png", src)
        work, zw, info2 = compose(src, fw, "work")
        work.save(working_path(grade, view))
        Image.fromarray((zw * 255).astype(np.uint8)).save(zone_path(grade, view, "work"))
        rec["working"] = {**r2, **info2}
    unblend(cold, Image.open(working_path(grade, view))).save(fire_path(grade, view))
    import fcntl
    p = HERE / "accepted.json"
    with open(HERE / ".accepted.lock", "w") as lk:      # several accepts run at once
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = json.loads(p.read_text()) if p.exists() else {}
        d[f"{grade}_{view}"] = rec
        p.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    return rec


def douse_cyan(grade: str, view: str) -> dict:
    """The repair of a cold picture whose short cyan LED strips the edit left lit (the judge's REDO of round 1, Kludged
    east and north): each cyan glowing pixel, and its halo, turns to the dark glass of an unlit strip. By program, so
    nothing else moves; the zone grows by what it changed, and the fire layer is made again."""
    c = f32(Image.open(cold_path(grade, view)))
    w = f32(Image.open(working_path(grade, view)))     # where the strips are: lit cyan in the working picture
    rw, gw, bw = w[..., 0], w[..., 1], w[..., 2]
    cyan = np.clip((np.minimum(gw, bw) - rw - 0.12) / 0.3, 0, 1) * np.clip((np.maximum(gw, bw) - 0.45) / 0.3, 0, 1)
    core = (cyan > 0.25) & (c[..., 3] > 0.5)
    halo = _grow(core, 4) & (c[..., 3] > 0.5)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    k = np.where(core, 1.0, 0.6 * halo * (np.minimum(g, b) - r > 0.02))[..., None]
    lum = (c[..., :3] @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    glass = np.concatenate([lum * 0.35 + 0.06, lum * 0.42 + 0.07, lum * 0.45 + 0.08], axis=2)
    c[..., :3] = c[..., :3] * (1 - k) + np.minimum(glass, 0.28) * k
    Image.fromarray((np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8)).save(cold_path(grade, view))
    zp = zone_path(grade, view, "cold")
    z = (np.asarray(Image.open(zp)) > 127) | _grow(halo, 2)
    Image.fromarray((z * 255).astype(np.uint8)).save(zp)
    unblend(Image.open(cold_path(grade, view)), Image.open(working_path(grade, view))).save(fire_path(grade, view))
    return {"cyan_px": int(core.sum()), "halo_px": int(halo.sum())}


def zone_of(grade: str, view: str) -> np.ndarray:
    z = np.asarray(Image.open(zone_path(grade, view, "cold"))) > 127
    if FIRE_GRADES[grade] == "work":
        z = z | (np.asarray(Image.open(zone_path(grade, view, "work"))) > 127)
    return z


def check_pair(work: Image.Image, cold: Image.Image, fire: Image.Image, zone: np.ndarray, src: Image.Image) -> dict:
    """The verdict of one pair. rebuilds: cold + fire gives the working picture. in_place: outside the zone the cold
    picture IS the source picture (no part moved or redrawn). small_zone: the edits touched the fire and lights, not
    the machine. glow_left_in_cold is a READING, not a gate: measured on the real pairs, the blobs it names are
    hazard-stripe paint, the orange cable and rust that the edit re-rendered (Kludged east, by eye); bright paint and a
    lamp left lit have the same pixels, so whether each light reads as off is the blind judge's question."""
    W, C, S = f32(work), f32(cold), f32(src)
    R = over(cold, fire)
    err = np.abs(R[..., :3] * R[..., 3:4] - W[..., :3] * W[..., 3:4]).max(axis=2) * 255
    err = np.maximum(err, np.abs(R[..., 3] - W[..., 3]) * 255)
    out_z = ~_grow(zone, 2)
    dz = (np.abs(C - S).max(axis=2) * 255)[out_z]
    opaque = S[..., 3] > 0.5
    share = float((zone & opaque).sum() / max(1, opaque.sum()))
    gw, gc = glow(W), glow(C)
    carried = f32(fire)[..., 3] > 0.2        # a glowing blob that the layer carries is a light (paint is never carried)
    bw = [b for b in blobs(gw) if (b & carried).sum() >= 0.3 * b.sum()]
    lit_left = []
    for b in bw:
        if (b & gc).sum() > 0.25 * b.sum():
            ys, xs = np.nonzero(b)
            lit_left.append([int(xs.mean()), int(ys.mean()), int(b.sum())])
    v = {"rebuild_max": round(float(err.max()), 1), "rebuild_px_over": int((err > REBUILD_TOL).sum()), "rebuild_p999": round(float(np.percentile(err, 99.9)), 1),
         "outside_zone_max": round(float(dz.max()) if dz.size else 0.0, 1), "zone_share": round(share, 4),
         "glow_blobs_working": len(bw), "glow_left_in_cold": lit_left, "glow_px_cold": int(gc.sum())}
    v["rebuilds"] = v["rebuild_px_over"] <= REBUILD_SPECK
    v["in_place"] = v["outside_zone_max"] <= 2
    v["small_zone"] = share <= ZONE_SHARE_MAX
    v["passes"] = bool(v["rebuilds"] and v["in_place"] and v["small_zone"])
    return v


def load_pair(grade: str, view: str):
    return (Image.open(working_path(grade, view)).convert("RGBA"), Image.open(cold_path(grade, view)).convert("RGBA"),
            Image.open(fire_path(grade, view)).convert("RGBA"), zone_of(grade, view),
            Image.open(lit(grade, view)).convert("RGBA"))


def check(names: list[str] | None = None) -> dict:
    res = {}
    for g in LIT_GRADES:
        for v in VIEWS:
            if names and f"{g}_{v}" not in names:
                continue
            res[f"{g}_{v}"] = check_pair(*load_pair(g, v))
            print(f"{g}_{v}", json.dumps(res[f"{g}_{v}"]), flush=True)
    wr = {}
    for v in VIEWS:          # Wrecked has no lit light by its design: measured, not assumed
        gm = glow(f32(Image.open(lit("Wrecked", v))))
        wr[v] = {"glow_px": int(gm.sum()), "glow_blobs": len(blobs(gm))}
    res["Wrecked_measured"] = wr
    print("Wrecked", json.dumps(wr))
    if not names:
        (HERE / "check.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def selftest() -> None:
    """The check is red on each planted fault and green on the real pair (Kludged south: it has a working picture)."""
    work, cold, fire, zone, src = load_pair("Kludged", "south")
    real = check_pair(work, cold, fire, zone, src)
    assert real["passes"], ("real pair not green", real)
    # 1. a base with a moved part: a block of the machine, away from the fire and lights, shifted 6 px
    C = np.asarray(cold).copy()
    ys, xs = np.nonzero(~_grow(zone, 30) & (np.asarray(src)[..., 3] > 200))
    y0, x0 = int(np.percentile(ys, 80)), int(np.percentile(xs, 20))
    C[y0:y0 + 60, x0 + 6:x0 + 66] = np.asarray(cold)[y0:y0 + 60, x0:x0 + 60]
    moved = check_pair(work, Image.fromarray(C), fire, zone, src)
    assert not moved["in_place"] and not moved["passes"], ("moved part not red", moved)
    # 2. a layer with a missing flame: the largest blob of the fire layer cut out
    F = np.asarray(fire).copy()
    big = max(blobs(F[..., 3] > 40), key=lambda b: b.sum())
    F[_grow(big, 4), 3] = 0
    missing = check_pair(work, cold, Image.fromarray(F), zone, src)
    assert not missing["rebuilds"] and not missing["passes"], ("missing flame not red", missing)
    # 4. a base redrawn whole: the zone covers the machine
    whole = check_pair(work, cold, fire, np.ones_like(zone), src)
    assert not whole["small_zone"] and not whole["passes"], ("redrawn base not red", whole)
    print("selftest: PASS (real pair green; moved part, missing flame, redrawn base: each red)")
    print(" real", json.dumps(real))
    print(" moved: outside_zone_max", moved["outside_zone_max"], "| missing: rebuild_max", missing["rebuild_max"],
          "| redrawn: zone_share", whole["zone_share"])



# ---------------------------------------------------------------------------------------------------------------------
# The one blind judge: the two tie repairs, each cold picture, each new working picture (delta only)

def _on(im: Image.Image, scale: float) -> Image.Image:
    b = Image.new("RGBA", im.size, P.GROUND + (255,))
    b.alpha_composite(im.convert("RGBA"))
    return b.convert("RGB").resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)


def judge(rnd: str) -> dict:
    cwd = SCRATCH / f"r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    lines = []
    for v in ("east", "north"):            # the tie repairs: before and after, side by side
        a, b = _on(Image.open(GR / "pictures" / f"Smelter_Kludged_{v}_before_ties2.png"), 0.6), \
            _on(Image.open(lit("Kludged", v)), 0.6)
        sh = Image.new("RGB", (a.width + b.width + 30, a.height), (30, 26, 21))
        sh.paste(a, (0, 0)); sh.paste(b, (a.width + 30, 0))
        f = cwd / f"ties_kludged_{v}.png"
        sh.save(f)
        full = cwd / f"ties_kludged_{v}_after_full.png"
        _on(Image.open(lit("Kludged", v)), 1.0).save(full)
        lines.append(f"- T_{v}: {f} (LEFT: before the repair; RIGHT: after) and {full} (after, full size)")
    for g in LIT_GRADES:
        for v in VIEWS:
            w, c = _on(Image.open(working_path(g, v)), 0.55), _on(Image.open(cold_path(g, v)), 0.55)
            sh = Image.new("RGB", (w.width + c.width + 30, w.height), (30, 26, 21))
            sh.paste(w, (0, 0)); sh.paste(c, (w.width + 30, 0))
            f = cwd / f"pair_{g.lower()}_{v}.png"
            sh.save(f)
            new = " (the WORKING picture is new: judge it too)" if FIRE_GRADES[g] == "work" else ""
            lines.append(f"- P_{g}_{v}: {f} (LEFT: working; RIGHT: cold){new}")
    brief = (REPO / "design/RimMandrake/art_judge_brief.md").read_text()
    q = f"""You are a fresh art judge for a RimWorld mod. You drew none of these pictures. Your written constraints are the
art judge brief, quoted in full at the end. The subject is a building, the "automated smelter" of the Wrecked Machines
mod (footprint 3 x 4 cells, Graphic_Multi), in the grades Kludged (forced back to life by scavengers with the wrong parts),
Refurbished (properly repaired) and Pristine (as built). It has no canon entry.

The owner's rule for object art: the permanent picture shows no lit light; the light is a layer that the game draws only
while the machine works. For THIS machine, his words: "The smelter's lights don't come from bulbs. It is a smelter. It's
the presence of (or malfunctioning levels of) flame and smoke within." So the glow in the heat ring round the furnace dome
is the furnace's fire seen through its openings. The permanent picture is the COLD smelter: no flame, no glow, no smoke;
small indicator lamps, LED strips and screens are also off (dark fixtures that stay in place), but they are not the
subject. The WORKING picture is the cold picture plus the fire layer. The grades tell a story: Kludged = malfunctioning
fire (flame in some openings and not others, uneven dirty colour, smoke leaking where it must not); Refurbished = flame in
every opening, one clean colour; Pristine = steady and clean.

Read every file below with the Read tool. Look once.
{chr(10).join(lines)}

Answer these, and nothing else (do not judge anything not asked):
1. T_east and T_north (one small repair each, of the Kludged picture): {G.CLAMP_QUESTION}
   Then: is the repaired picture (RIGHT) still a correct Kludged picture by the brief (KEEP, REDO or UNSURE)? Every REDO
   quotes the violated brief line and says what you SAW.
2. For EACH P_ pair: is the RIGHT picture the same machine as the LEFT one, with no part moved, added or lost (YES or
   NO)? Does it read as COLD: no flame, glow or smoke in the heat ring's openings, and every other light a dark fixture
   that is still there (YES, NO, PARTLY)? Name any light that still reads as lit, and any light fixture that vanished.
   Verdict KEEP, REDO or UNSURE.
3. For each P_Kludged_ pair: does the LEFT (working) picture read as the furnace's FIRE seen through the openings, and
   as malfunctioning (flame in some openings and not others, uneven dirty colour, smoke that leaks) rather than as bulbs
   or lamps (YES, PARTLY, NO)? Is it the same machine as the cold picture? Verdict KEEP, REDO or UNSURE.
A REDO is a flaw a player would see, with the brief line or the rule above it breaks. A polish thought is one line under
"polish", never a REDO.

Answer with ONE JSON object in a ```json block and nothing after it:
{{"ties": {{"east": {{"ties": [{{"where": "", "kind": "", "thing_1": "", "thing_2": "", "verdict": "holds|ornament|loose"}}],
"verdict": "KEEP|REDO|UNSURE", "quote": "", "seen": ""}}, "north": {{}}}},
"pairs": {{"<Grade>_<view>": {{"same_machine": "YES|NO", "reads_cold": "YES|NO|PARTLY", "still_lit": [""],
"vanished": [""], "verdict": "KEEP|REDO|UNSURE", "seen": ""}}}},
"working": {{"<view>": {{"reads_as_fire": "YES|PARTLY|NO", "malfunctioning": "YES|PARTLY|NO", "same_machine": "YES|NO",
"verdict": "KEEP|REDO|UNSURE", "seen": ""}}}}, "polish": [""]}}

THE ART JUDGE BRIEF (design/RimMandrake/art_judge_brief.md):
{brief}"""
    v = G.ask(q, cwd)
    v["_round"] = rnd
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"lights_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    return v


def judge_repair(rnd: str, names: list[str]) -> dict:
    """The one check of a repaired cold picture (never a third look): the same machine, and every light reads off."""
    cwd = SCRATCH / f"repair_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    lines = []
    for n in names:
        g, v = n.split("_")
        w, c = _on(Image.open(working_path(g, v)), 0.55), _on(Image.open(cold_path(g, v)), 0.55)
        sh = Image.new("RGB", (w.width + c.width + 30, w.height), (30, 26, 21))
        sh.paste(w, (0, 0)); sh.paste(c, (w.width + 30, 0))
        f, full = cwd / f"pair_{n.lower()}.png", cwd / f"cold_{n.lower()}_full.png"
        sh.save(f)
        _on(Image.open(cold_path(g, v)), 1.0).save(full)
        lines.append(f"- P_{n}: {f} (LEFT: working; RIGHT: cold) and {full} (the cold picture, full size)")
    q = f"""You are a fresh art judge for a RimWorld mod. You drew none of these pictures. The subject is a building, the
automated smelter of the Wrecked Machines mod, at its Kludged grade (forced back to life by scavengers). The owner's rule:
the permanent picture shows no lit light; the light is a layer that the game draws only while the machine works. The
COLD picture must show no flame, glow or smoke in the heat ring's openings, and every other light (lamp, screen, arrow
lamp, LED strip) as a dark fixture that is still in its place. Read every file with the Read tool. Look once.
{chr(10).join(lines)}

For EACH pair: is the RIGHT picture the same machine as the LEFT one, with no part moved, added or lost (YES or NO)?
Does it read as COLD (YES, NO, PARTLY)? Name any light that still reads as lit, and any light fixture that vanished.
Verdict KEEP, REDO or UNSURE. A REDO is a flaw a player would see; a polish thought is one line under "polish".

Answer with ONE JSON object in a ```json block and nothing after it:
{{"pairs": {{"<name>": {{"same_machine": "YES|NO", "reads_cold": "YES|NO|PARTLY", "still_lit": [""], "vanished": [""],
"verdict": "KEEP|REDO|UNSURE", "seen": ""}}}}, "polish": [""]}}"""
    v = G.ask(q, cwd)
    v["_round"] = rnd
    v["_names"] = names
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"lights_repair_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    return v


# ---------------------------------------------------------------------------------------------------------------------
# His idea, offline: the animation, and the pick image. The numbers below are suggestions for the later code, not bars.

FPS, SECONDS = 15, 10
CHARACTERS = {
    # Kludged: each region of fire (an opening, a wisp of smoke) has its own erratic strength; a powered lamp browns out.
    "sputter": {"kind": "flicker", "level": (0.35, 1.0), "drift_s": 0.6, "noise_hz": 11, "noise_amp": 0.25,
                "drop_per_s": 0.8, "drop_s": (0.05, 0.4), "flare_per_s": 0.3, "flare_s": (0.1, 0.3),
                "lamp_drop_per_s": 0.15},
    "gutter": {"kind": "flicker", "level": (0.1, 1.0), "drift_s": 2.2, "noise_hz": 5, "noise_amp": 0.15,
               "drop_per_s": 0.25, "drop_s": (0.5, 1.5), "flare_per_s": 0.12, "flare_s": (0.2, 0.5),
               "lamp_drop_per_s": 0.08},
    # Refurbished: held solid, with an occasional pulse of power from within (strength over 1 = a soft bloom).
    "heartbeat": {"kind": "pulse", "hold": 0.8, "every_s": (2.6, 3.4), "shape": "double", "bump_s": 0.18,
                  "gap_s": 0.28, "bloom": 1.0},
    "surge": {"kind": "pulse", "hold": 0.8, "every_s": (4.0, 6.0), "shape": "swell", "rise_s": 0.5, "fall_s": 0.8,
              "bloom": 1.0},
    "steady": {"kind": "steady", "hold": 1.0},
}


def regions(grade: str, view: str, size: tuple[int, int]) -> list[tuple[np.ndarray, bool]]:
    """the fire layer cut into regions (each opening, wisp or lamp), at `size`; True = fire (inside the working edit's
    zone), False = a powered lamp"""
    a = np.asarray(Image.open(fire_path(grade, view)))[..., 3] > 30
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(size, Image.BILINEAR)) > 60
    a = _grow(a, 4)
    fz = None
    if FIRE_GRADES[grade] == "work":
        fz = np.asarray(Image.open(zone_path(grade, view, "work")).resize(size, Image.NEAREST)) > 127
    out = []
    for b in blobs(a, 4):
        out.append((b, bool(fz is not None and (b & fz).sum() > 0.5 * b.sum())))
    return out


def track(ch: dict, rng: np.random.Generator, fire: bool) -> np.ndarray:
    """one strength per frame, about 1 = the working picture"""
    n = FPS * SECONDS
    t = np.arange(n) / FPS
    if ch["kind"] == "steady":
        return np.full(n, ch["hold"])
    if ch["kind"] == "pulse":
        s = np.full(n, ch["hold"])
        at = rng.uniform(0.3, 1.5)
        while at < SECONDS:
            if ch["shape"] == "double":
                for k in (0, 1):
                    c = at + k * ch["gap_s"]
                    s += (1 + ch["bloom"] - ch["hold"]) * np.exp(-0.5 * ((t - c) / (ch["bump_s"] / 2.5)) ** 2)
            else:
                up = (t >= at) & (t < at + ch["rise_s"])
                dn = (t >= at + ch["rise_s"]) & (t < at + ch["rise_s"] + ch["fall_s"])
                amp = 1 + ch["bloom"] - ch["hold"]
                s[up] += amp * np.sin(0.5 * np.pi * (t[up] - at) / ch["rise_s"]) ** 2
                s[dn] += amp * np.cos(0.5 * np.pi * (t[dn] - at - ch["rise_s"]) / ch["fall_s"]) ** 2
            at += rng.uniform(*ch["every_s"])
        return s
    if not fire:      # a powered lamp on a kludged machine: on, with rare brown-outs
        s = np.ones(n)
        k = 0.0
        while True:
            k += rng.exponential(1 / ch["lamp_drop_per_s"])
            if k >= SECONDS:
                break
            m = (t >= k) & (t < k + rng.uniform(0.05, 0.25))
            s[m] = rng.uniform(0.0, 0.4)
        return s
    lo, hi = ch["level"]
    knots = np.arange(0, SECONDS + ch["drift_s"], ch["drift_s"])
    lev = np.interp(t, knots, rng.uniform(lo, hi, len(knots)))
    ph = rng.uniform(0, 2 * np.pi, 3)
    f = ch["noise_hz"]
    noise = (np.sin(2 * np.pi * f * t + ph[0]) + 0.6 * np.sin(2 * np.pi * f * 1.73 * t + ph[1]) +
             0.4 * np.sin(2 * np.pi * f * 0.47 * t + ph[2])) / 2.0
    s = lev + ch["noise_amp"] * noise
    for rate, span, val in ((ch["drop_per_s"], ch["drop_s"], (0.0, 0.12)), (ch["flare_per_s"], ch["flare_s"], (1.0, 1.3))):
        k = 0.0
        while True:
            k += rng.exponential(1 / rate)
            if k >= SECONDS:
                break
            m = (t >= k) & (t < k + rng.uniform(*span))
            s[m] = rng.uniform(*val)
    return np.clip(s, 0, 1.4)


def frames(grade: str, view: str, ch: dict, size: tuple[int, int], seed: int) -> list[Image.Image]:
    cold = Image.open(cold_path(grade, view)).convert("RGBA").resize(size, Image.LANCZOS)
    fire = Image.open(fire_path(grade, view)).convert("RGBA").resize(size, Image.LANCZOS)
    bl = np.asarray(fire.filter(ImageFilter.GaussianBlur(5)), dtype=np.float32)     # the pulse: a hotter, whiter
    bl[..., :3] = bl[..., :3] * 0.55 + 255 * 0.45                                    # glow of the same openings
    bl[..., 3] = np.minimum(255, bl[..., 3] * 1.6)
    bloom = Image.fromarray(bl.astype(np.uint8))
    rng = np.random.default_rng(seed)
    regs = regions(grade, view, size)
    if ch["kind"] == "flicker":      # each opening and wisp on its own: a malfunction is not in step
        tr = [track(ch, rng, isfire) for _, isfire in regs]
        rest = np.ones(FPS * SECONDS)
    else:                            # one power source: the whole machine holds and pulses together
        rest = track(ch, rng, True)
        tr = [rest for _ in regs]
    out = []
    for i in range(FPS * SECONDS):
        s = np.full(size[::-1], rest[i], dtype=np.float32)
        for (m, _), x in zip(regs, tr):
            s[m] = x[i]
        a = over(cold, fire, np.minimum(s, 1.0))
        extra = np.clip(s - 1.0, 0, None)
        if extra.max() > 0:
            a = over(Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)), bloom, extra)
        out.append(Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)))
    return out


def animate(out: Path, ppc: int = 120) -> dict:
    """Kludged, Refurbished, Pristine (south) side by side; two rows, the two characters of flicker and of pulse"""
    rows = [("sputter", "heartbeat"), ("gutter", "surge")]
    size = (4 * ppc, 5 * ppc)
    lab, gap = 54, 24
    W = 3 * size[0] + 4 * gap
    H = 70 + len(rows) * (size[1] + lab + gap)
    cells = []
    for r, (fl, pu) in enumerate(rows):
        for c, (g, ch) in enumerate((("Kludged", fl), ("Refurbished", pu), ("Pristine", "steady"))):
            cells.append(((gap + c * (size[0] + gap), 70 + r * (size[1] + lab + gap)), g, ch,
                          frames(g, "south", CHARACTERS[ch], size, 7 + 13 * r + c)))
    fr = []
    for i in range(FPS * SECONDS):
        im = Image.new("RGBA", (W, H), P.BG + (255,))
        d = ImageDraw.Draw(im)
        d.text((gap, 16), "The smelter at work: its light is the fire within (offline sketch; numbers are suggestions)",
               font=P.font(22, True), fill=P.TXT)
        for (x, y), g, ch, fs in cells:
            d.text((x, y), f"{g}: {ch}", font=P.font(22, True), fill=P.TXT)
            tile = Image.new("RGBA", size, P.GROUND + (255,))
            tile.alpha_composite(fs[i])
            im.alpha_composite(tile, (x, y + lab - 20))
        fr.append(im.convert("RGB"))
    out.parent.mkdir(parents=True, exist_ok=True)
    fr[0].save(out, save_all=True, append_images=fr[1:], duration=round(1000 / FPS), loop=0, quality=82, method=4)
    return {"path": str(out), "frames": len(fr), "fps": FPS, "seconds": SECONDS, "size": [W, H],
            "bytes": out.stat().st_size}


def pick(out: Path) -> None:
    import scale_panel as SP
    ck = json.loads((HERE / "check.json").read_text())
    W = 3000
    im = Image.new("RGBA", (W, 9000), P.BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Wrecked Machines: the automated smelter, cold and working. Its light is the fire within.",
           font=P.font(40, True), fill=P.TXT)
    d.multiline_text((30, 80), "Rows: the grades. For each facing, two pictures: cold (the permanent art: no flame, glow or "
                     "smoke; every lamp a dark fixture) and working (cold + the fire layer that the game would draw "
                     "while it works).\nKludged: malfunctioning fire and smoke. Refurbished: flame in every opening, "
                     "one colour. Pristine: steady and clean. Wrecked: cold and dark (no layer). Refurbished: files "
                     "say Repaired. A red frame: the pair failed its check. Nothing is installed.",
                     font=P.font(23), fill=P.DIM, spacing=6)
    y = 190
    ppc = 68
    for g in ALL:
        d.text((30, y), g + ("   (cold only: no fire by design; measured, no glowing pixel blob)" if g == "Wrecked" else ""),
               font=P.font(34, True), fill=P.TXT)
        y += 48
        x = 30
        hmax = 0
        for v in VIEWS:
            if g == "Wrecked":
                pair = [("cold", lit(g, v))]
            else:
                pair = [("cold", cold_path(g, v)), ("working", working_path(g, v))]
            for lb, pth in pair:
                t = G.game_tile(pth, v, ppc).convert("RGBA")
                im.alpha_composite(t, (x, y + 30))
                d.text((x, y), f"{v}: {lb}", font=P.font(21, True), fill=P.DIM)
                ok = g == "Wrecked" or ck.get(f"{g}_{v}", {}).get("passes")
                if not ok:
                    for k in range(6):
                        d.rectangle((x - 3 - k, y + 27 - k, x + t.width + 2 + k, y + 32 + t.height + k), outline=P.BAD)
                x += t.width + 14
                hmax = max(hmax, t.height)
            x += 26
        y += 30 + hmax + 40
    d.text((30, y), "True scale beside a vanilla human (100 px a cell): south, cold and working; then each facing "
           "working at play zoom (32 px a cell)", font=P.font(28, True), fill=P.TXT)
    y += 50
    hum, m, _ = SP.human_sprite(100)
    for g in ALL:
        base = y + 5 * 100 + 10
        d.text((30, y), g, font=P.font(24, True), fill=P.DIM)
        im.alpha_composite(hum, (30, base - hum.height))
        x = 30 + m + 30
        for pth in ([lit(g, "south")] if g == "Wrecked" else [cold_path(g, "south"), working_path(g, "south")]):
            t = P.at_ppc(Image.open(pth).convert("RGBA"), "south", 100)
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 18
        x += 40
        for v in VIEWS:
            t = G.game_tile(lit(g, v) if g == "Wrecked" else working_path(g, v), v, 32).convert("RGBA")
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 10
        y = base + 40
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else ""
    if cmd == "prompt":
        print(unlit_prompt(argv[1], argv[2]))
    elif cmd in ("draw", "repair"):
        with ThreadPoolExecutor(7) as ex:
            for k, rc in zip(argv[1:], ex.map(_draw_any, argv[1:])):
                print(k, "rc", rc, flush=True)
    elif cmd == "accept":
        g, v = argv[1].split("_")
        print(json.dumps(accept(g, v, argv[2] if len(argv) > 2 else "A")), flush=True)
    elif cmd == "douse":
        g, v = argv[1].split("_")
        print(json.dumps(douse_cyan(g, v)))
    elif cmd == "check":
        r = check(argv[1:] or None)
        bad = [k for k, x in r.items() if "passes" in x and not x["passes"]]
        print("check:", "PASS" if not bad else "FAIL " + " ".join(bad))
    elif cmd == "selftest":
        selftest()
    elif cmd == "judge-repair":
        print(json.dumps(judge_repair(argv[1], argv[2:]), indent=1))
    elif cmd == "animate":
        print(json.dumps(animate(Path(argv[1]))))
    elif cmd == "pick":
        pick(Path(argv[1]))
    elif cmd == "judge":
        print(json.dumps(judge(argv[1]), indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
