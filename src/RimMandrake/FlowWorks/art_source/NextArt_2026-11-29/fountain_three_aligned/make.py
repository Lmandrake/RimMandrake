#!/usr/bin/env python3
"""The three fountain designs as alternatives, their basins at one place on the canvas
(item RIMMANDRAKE_ALIGN_THREE_FOUNTAIN_DESIGNS_BASINS_IN_ONE_PLACE).

The owner, about 11:25 PM PST 2026-11-29: "Accept all three options as alternatives for fountains, but make their basins
at the same location in the graphic so they're aligned nicely."

The design (FOUNTAIN_LOOP_BUILD_PUMPS_ITS_OWN_RAIN, FOUNTAIN_ART_FINISH_WAITS_FOR_A_FAVOURITE): a 1x1 building drawn
1 x 1.5 cells (256 x 384 px), the static picture with its basin water painted; while Playing, 3 overlay frames of the
moving water only cycle over it (Graphic_Flicker style); Dry draws the dry picture only.

    make.py align    wet masters: g7_raw/RM_Fountain_<X>_r2.png -> work/<X>_wet_1024.png, scaled and shifted so the
                     basin has the target centre, outer width and base line (basin_measure.py, read from alpha)
    make.py dry      Codex $imagegen edit of each aligned wet master: the same stone, no water -> raw/<X>_dry_raw.png
    make.py dryalign the dry raws, scaled and shifted onto the same basin target -> work/<X>_dry_1024.png
    make.py frames   3 overlay frames of the moving water per design, cut from the aligned wet master inside a
                     per-design stream region and scrolled along the flow (registered by construction)
    make.py ship     every master -> 256 x 384 (Fountain/ship.py), into this folder
    make.py measure  the alignment table of the shipped pictures

work/ is derived scratch, not committed: align, dryalign and frames rebuild it from g7_raw/ and raw/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
from basin_measure import basin  # noqa: E402

RAW_IN = HERE.parent / "g7_raw"
WORK, RAW = HERE / "work", HERE / "raw"
SHIP = C.FW / "art_source/Fountain/ship.py"
KEYS = "ABC"
NAME = {"A": "tiered bowl", "B": "spout pillar with two arcs", "C": "cairn spring"}
# the basin target on the 1024 x 1536 master (x 4 = the 256 x 384 ship canvas): the median width of the three, the
# canvas centre, and a base line high enough that C's ground spill (145 px below its basin) stays on the canvas
T_W, T_CX, T_BASE = 950, 512.0, 1352.0


def fit(im: Image.Image, src: dict) -> Image.Image:
    """Scale about the origin by T_W/width and shift, premultiplied (no dark fringe), so the basin lands on target."""
    s = T_W / src["width"]
    dx = T_CX - s * src["cx"]
    dy = T_BASE - s * src["base"]
    pm = im.convert("RGBa")
    # PIL affine maps OUTPUT -> INPUT: x_in = (x_out - dx) / s
    out = pm.transform(im.size, Image.AFFINE, (1 / s, 0, -dx / s, 0, 1 / s, -dy / s), resample=Image.BICUBIC)
    return out.convert("RGBA")


def align_to_target(im: Image.Image, rounds: int = 3) -> Image.Image:
    """Fit, then re-measure and correct the residual (the ellipse fit is not exactly linear under resampling)."""
    cur = im
    for _ in range(rounds):
        r = basin_of(cur)
        if abs(r["width"] - T_W) <= 1 and abs(r["cx"] - T_CX) <= 1 and abs(r["base"] - T_BASE) <= 1:
            break
        cur = fit(cur, r)
    return cur


def basin_of(im: Image.Image) -> dict:
    tmp = WORK / "_m.png"
    im.save(tmp)
    return basin(str(tmp))


def cmd_align():
    WORK.mkdir(exist_ok=True)
    for k in KEYS:
        im = Image.open(RAW_IN / f"RM_Fountain_{k}_r2.png").convert("RGBA")
        out = align_to_target(im)
        out.save(WORK / f"{k}_wet_1024.png")
        print(k, "before", fmt(basin(str(RAW_IN / f"RM_Fountain_{k}_r2.png"))), "after", fmt(basin_of(out)),
              "bbox", out.getchannel("A").point(lambda v: 255 if v >= 32 else 0).getbbox())


DRY = ("Use $imagegen to edit image 1. Keep this exact fountain: the same design, the same stone, the same camera, size, "
       "position and framing on the canvas, every stone block and bowl exactly where it is. Change only this: the "
       "fountain is switched off and dry. Remove ALL water: no jet, no falling streams or arcs, no water in any bowl or "
       "basin, no spill on the ground, no splash or spray. Where water was, show the dry stone floor of each bowl and "
       "basin, slightly darker and a little stained where water stood. The spout openings stay, empty. Painterly-"
       "realistic RimWorld mod art, no drawn outline or keyline; value and colour contrast carry the silhouette. Real "
       "transparent background (alpha channel), no ground, no shadow, no text. Tall 2:3 image, 1024 x 1536.")


def cmd_dry(only=None):
    jobs = {f"{k}_dry_raw": (DRY, [WORK / f"{k}_wet_1024.png"]) for k in KEYS}
    print(C.codex_many(jobs, RAW, only=only))


def to_23(im: Image.Image) -> Image.Image:
    """A Codex output that is not 2:3 1024 x 1536: fit to 2:3 on a transparent canvas, then to 1024 x 1536."""
    if im.width * 3 != im.height * 2:
        W = max(im.width, round(im.height * 2 / 3)); H = round(W * 3 / 2)
        c = Image.new("RGBA", (W, H)); c.alpha_composite(im, ((W - im.width) // 2, H - im.height)); im = c
    if im.size != (1024, 1536):
        im = im.convert("RGBa").resize((1024, 1536), Image.LANCZOS).convert("RGBA")
    return im


def cmd_dryalign():
    for k in KEYS:
        p = RAW / f"{k}_dry_raw.png"
        if not p.exists():
            print(k, "no dry raw"); continue
        im = to_23(Image.open(p).convert("RGBA"))
        out = align_to_target(im)
        out.save(WORK / f"{k}_dry_1024.png")
        print(k, "raw", fmt(basin_of(im)), "after", fmt(basin_of(out)))


# --- the moving-water overlay frames -------------------------------------------------------------------------------
# Each stream region is a box on the ALIGNED 1024 x 1536 master, read off the aligned wet pictures (work/*_wet_1024.png),
# with the direction its water moves: "down" (falls, curtains, spillway) or "up" (a rising jet). Inside a region only
# water-coloured pixels (blue, or white foam next to blue) move; the stone never moves.
STREAMS = json.loads((HERE / "streams.json").read_text()) if (HERE / "streams.json").exists() else {}
PERIOD, NFRAMES = 48, 3          # one streak period on the master (12 px in game), cut in 3 phases


def water_mask(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    blue = (b > r + 25) & (b >= g) & (alpha >= 32)
    foam = (r > 200) & (g > 200) & (b > 200) & (alpha >= 32)
    # foam counts only within 6 px of blue water
    return blue | (foam & dilate(blue, 6))


def dilate(m: np.ndarray, n: int) -> np.ndarray:
    """Binary dilation by a (2n+1) square, numpy only (no scipy on this machine)."""
    out = m.copy()
    for _ in range(n):
        o = out.copy()
        o[1:] |= out[:-1]; o[:-1] |= out[1:]; o[:, 1:] |= out[:, :-1]; o[:, :-1] |= out[:, 1:]
        out = o
    return out


def close(m: np.ndarray, n: int) -> np.ndarray:
    return ~dilate(~dilate(m, n), n)


def cmd_frames():
    for k in KEYS:
        im = np.array(Image.open(WORK / f"{k}_wet_1024.png").convert("RGBA"))
        rgb, a = im[..., :3], im[..., 3]
        wm = water_mask(rgb, a)
        mask = np.zeros(a.shape, bool); direction = np.zeros(a.shape, np.int8); feather = np.zeros(a.shape)
        yy_all = np.arange(a.shape[0])[:, None]; xx_all = np.arange(a.shape[1])[None, :]
        for box in STREAMS[k]:
            x0, y0, x1, y1 = box["box"]
            sub = np.zeros(a.shape, bool); sub[y0:y1, x0:x1] = True
            if "band" in box:
                # an arc: fit its centre line x(y) where it is clean, then keep a band of its half-width along it
                f0, f1 = box["band"]["fit"]
                cs, ws, ys_ = [], [], []
                for y in range(f0, f1):
                    xs = np.flatnonzero(wm[y, x0:x1]) + x0
                    if xs.size > 3:
                        ys_.append(y); cs.append((xs[0] + xs[-1]) / 2); ws.append((xs[-1] - xs[0]) / 2)
                cf = np.polyfit(ys_, cs, 2); hw = float(np.median(ws)) + box["band"].get("pad", 4)
                xc = np.polyval(cf, yy_all)
                sub &= np.abs(xx_all - xc) <= hw
            m = close(wm & sub, 2) & sub & (a >= 32)
            mask |= m
            direction[m] = 1 if box["dir"] == "down" else -1
            # feather both ends of the stream along its flow, so the moving part melts into the still picture under it
            F = box.get("feather", 16)
            ramp = np.clip(np.minimum(yy_all - y0, y1 - 1 - yy_all) / F, 0, 1) * np.ones((1, a.shape[1]))
            feather[m] = np.maximum(feather[m], ramp[m])
        for f in range(NFRAMES):
            p = round(f * PERIOD / NFRAMES)
            out = np.zeros_like(im)
            ys, xs = np.nonzero(mask)
            for sgn in (1, -1):
                sel = direction[ys, xs] == sgn
                yy, xx = ys[sel], xs[sel]
                # the pixel shown at y is the stream's own pixel from p above (down) or below (up), wrapped by PERIOD
                src = yy - sgn * p
                ok = (src >= 0) & (src < a.shape[0])
                ok[ok] &= mask[src[ok], xx[ok]]
                src2 = np.where(ok, src, yy - sgn * (p - PERIOD))
                ok2 = (src2 >= 0) & (src2 < a.shape[0])
                ok2[ok2] &= mask[src2[ok2], xx[ok2]]
                s = np.where(ok2, src2, yy)
                out[yy, xx] = im[s, xx]
                out[yy, xx, 3] = (im[yy, xx, 3] * feather[yy, xx]).astype(np.uint8)
            Image.fromarray(out, "RGBA").save(WORK / f"{k}_water_f{f + 1}_1024.png")
            # the playing picture of this frame: the static wet picture with the frame over it (for the judge)
            base = Image.open(WORK / f"{k}_wet_1024.png").convert("RGBA")
            base.alpha_composite(Image.fromarray(out, "RGBA"))
            base.save(WORK / f"{k}_playing_f{f + 1}_1024.png")
        print(k, "stream pixels", int(mask.sum()), "frames", NFRAMES)


SHIPPED = {"wet": "RM_Fountain_{k}_wet", "dry": "RM_Fountain_{k}_dry", "water_f1": "RM_Fountain_{k}_water_f1",
           "water_f2": "RM_Fountain_{k}_water_f2", "water_f3": "RM_Fountain_{k}_water_f3"}


def cmd_ship():
    for k in KEYS:
        for part, name in SHIPPED.items():
            src = WORK / f"{k}_{part}_1024.png"
            if src.exists():
                subprocess.run([sys.executable, str(SHIP), str(src), str(HERE / f"{name.format(k=k)}.png")],
                               check=True, stdout=subprocess.DEVNULL)
        for f in range(1, NFRAMES + 1):  # judge-only composites (not offered for install)
            src = WORK / f"{k}_playing_f{f}_1024.png"
            if src.exists():
                subprocess.run([sys.executable, str(SHIP), str(src), str(WORK / f"{k}_playing_f{f}.png")], check=True,
                               stdout=subprocess.DEVNULL)


def fmt(r):
    return f"cx {r['cx']:.1f} width {r['width']} base {r['base']:.1f}"


def cmd_measure():
    rows = []
    for k in KEYS:
        for part in ("wet", "dry"):
            p = HERE / f"RM_Fountain_{k}_{part}.png"
            if p.exists():
                r = basin(str(p))
                rows.append((k, part, round(r["cx"], 1), r["width"], round(r["base"], 1)))
    print("| design | picture | basin centre x | outer width | base line y |")
    print("|---|---|---|---|---|")
    for row in rows:
        print("| %s | %s | %s | %s | %s |" % row)
    for i, name in ((2, "centre x"), (3, "width"), (4, "base y")):
        v = [r[i] for r in rows]
        print(f"spread of {name}: {max(v) - min(v):.1f} px")


if __name__ == "__main__":
    c = sys.argv[1:2]
    {"align": cmd_align, "dry": lambda: cmd_dry(sys.argv[2:] or None), "dryalign": cmd_dryalign,
     "frames": cmd_frames, "ship": cmd_ship, "measure": cmd_measure}.get(c[0] if c else "", lambda: print(__doc__))()
