#!/usr/bin/env python3
"""Offline frames of three looks for the fountain's moving water (walk of FlowWorks 0.2.0, 2026-12-12).

Nothing here ships. Each frame is a pure function of (design, option, supply, time), drawn with textured quads and
ribbons that the game can draw: the dry stone, the pool, the falls along the same paths that RM_FountainJetMath uses, and
the same height law for the jet (so it never rises above its maximum head).

    python3 fountain_options.py OUT_DIR      stills (full, half, trickle) and one looping GIF for each option

renders/ (not committed) holds the Codex drawings: the art jobs fwlook_* of the art pipeline, one <job id>.png each.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1]
TEX = MOD / "Textures" / "RimMandrake" / "FlowWorks" / "Fountain"
sys.path.insert(0, str(MOD / "art_source" / "Fountain"))
import jet  # noqa: E402

S = 3                     # canvas pixels are drawn at 3x
W, H = 256, 384
G = jet.G
LOOP = 4.0                # seconds; every motion repeats in it
GROUND = (122, 98, 72)
MAX_HEAD = 1.5


def strands(seed, rows=256, cols=64):
    """A tile of smooth noise that repeats down the fall: it opens the gaps and ragged edges that move with the water."""
    f = np.fft.rfft2(np.random.default_rng(seed).random((rows, cols)))
    ky = np.abs(np.fft.fftfreq(rows) * rows)[:, None]
    kx = (np.fft.rfftfreq(cols) * cols)[None, :]
    f *= (ky <= 5) & (kx <= 6) & ((ky + kx) > 0)
    n = np.fft.irfft2(f, s=(rows, cols))
    return (n.ravel().argsort().argsort() / n.size).reshape(n.shape)     # 0..1, evenly spread


BREAK = strands(7)


def load(name):
    return Image.open(HERE / "renders" / name).convert("RGBA")


def crop(im, box):
    c = im.crop(box)                                        # the renders carry faint alpha dust: cut it off first
    a = c.getchannel("A").point(lambda v: 0 if v < 40 else v)
    c.putalpha(a)
    return c.crop(a.getbbox())


def elements(kind):
    sheet = load("fwlook_fountain_water_%s.png" % kind)
    w, h = sheet.size
    q = [crop(sheet, (x, y, x + w // 2, y + h // 2)) for y in (0, h // 2) for x in (0, w // 2)]
    fall, column, spill, splash = q
    if kind == "graphic":                                   # its column was drawn with a splash at the foot
        column = column.crop((0, 0, column.width, int(column.height * 0.80)))
        column = column.crop(column.getbbox())
    return dict(fall=fall, column=column, spill=spill, splash=splash)


def arr(im):
    return np.asarray(im, float) / 255.0


def over(dst, src_rgb, src_a):
    a = src_a[..., None]
    dst[..., :3] = src_rgb * a + dst[..., :3] * (1 - a)


def stamp(dst, im, cx, cy, w, h, alpha=1.0):
    """Draw an element centred at canvas point (cx, cy), w x h canvas pixels."""
    W2, H2 = max(1, int(round(w * S))), max(1, int(round(h * S)))
    s = arr(im.resize((W2, H2), Image.LANCZOS))
    x0, y0 = int(round(cx * S - W2 / 2)), int(round(cy * S - H2 / 2))
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(dst.shape[1], x0 + W2), min(dst.shape[0], y0 + H2)
    if xb <= xa or yb <= ya:
        return
    p = s[ya - y0:yb - y0, xa - x0:xb - x0]
    over(dst[ya:yb, xa:xb], p[..., :3], p[..., 3] * alpha)


def ribbon(dst, tex, pts, width, phase, alpha=1.0, fade_top=5.0, tile_aspect=None, broken=False):
    """A textured ribbon along a path that runs down the screen: pts [(x, y)], width(y01) in canvas px, the texture
    scrolled by `phase` tiles."""
    t = arr(tex)
    cut = max(1, int(t.shape[0] * 0.04))
    t = np.concatenate([t[cut:-cut], t[cut:-cut][::-1]], axis=0)        # mirrored: the tile repeats with no seam
    th, tw = t.shape[:2]
    pts = np.asarray(pts, float)
    y0, y1 = pts[0, 1], pts[:, 1].max()
    if y1 - y0 < 1:
        return
    order = np.argsort(pts[:, 1])
    ys, xs = pts[order, 1], pts[order, 0]
    base_w = width(0.0)
    tile = base_w * th / tw if tile_aspect is None else tile_aspect * 2    # canvas px per texture tile
    for Y in range(int(y0 * S), int(math.ceil(y1 * S))):
        y = (Y + 0.5) / S
        if not (0 <= Y < dst.shape[0]) or y < y0 or y > y1:
            continue
        cx = np.interp(y, ys, xs)
        w = width((y - y0) / (y1 - y0))
        X0, X1 = int((cx - w / 2) * S), int(math.ceil((cx + w / 2) * S))
        xa, xb = max(0, X0), min(dst.shape[1], X1)
        if xb <= xa:
            continue
        X = np.arange(xa, xb)
        u = ((X + 0.5) / S - (cx - w / 2)) / w
        v = ((y - y0) / tile - phase) % 1.0
        lo = hi = 0.0
        if broken:                                          # both edges wander, and the wander travels down
            row = BREAK[int(v * (BREAK.shape[0] - 1))]
            lo, hi = 0.20 * row[3], 0.20 * row[40]
        inside = (u >= lo) & (u <= 1 - hi)
        px = t[int(v * (th - 1)), np.clip((u * (tw - 1)).astype(int), 0, tw - 1)]
        a = px[:, 3] * alpha * inside * min(1.0, 0.35 + (y - y0) / max(fade_top, 1e-3))
        a *= np.clip(np.minimum(u - lo, 1 - hi - u) * w / 1.2, 0, 1)      # a 1.2 px soft edge
        if broken:                                          # gaps in the sheet show the stone, and they fall
            gap = BREAK[int(v * (BREAK.shape[0] - 1)), np.clip((u * (BREAK.shape[1] - 1)).astype(int), 0, BREAK.shape[1] - 1)]
            a *= np.clip((gap - 0.20) / 0.24, 0.08, 1)
        over(dst[Y:Y + 1, xa:xb], px[:, :3][None], a[None])       # a slice is a view; an index list is a copy


def path_of(design, st, supply):
    """The stream's screen path and landing point, from the same numbers the game uses."""
    if st.kind == "path":
        p = list(st.path)
        return p
    sp = math.sqrt(max(supply, 0))
    vx, vy, vz = st.v[0] * sp, st.v[1] * sp, st.v[2] * sp
    level = st.z_land
    T = (vz + math.sqrt(max(vz * vz - 2 * G * level, 0))) / G
    K = design.K
    out = []
    for i in range(33):
        tau = T * i / 32
        z = vz * tau - 0.5 * G * tau * tau
        out.append((st.origin[0] + vx * tau, st.origin[1] + vy * tau * K - z))
    return out


def jet_height(st, supply):
    vz = st.v[2] * math.sqrt(max(supply - st.starts_above, 0))
    vz = min(vz, math.sqrt(2 * G * 256 * MAX_HEAD))
    return vz * vz / (2 * G)


class Look:
    def __init__(self, key):
        self.key = key
        self.el = elements("graphic" if key == "C" else "painted")
        surf = load("fwlook_fountain_pool_surface.png")       # the opaque square alone, mirrored so it repeats seamlessly
        box = surf.getchannel("A").point(lambda v: 255 if v > 250 else 0).getbbox()
        surf = surf.crop((box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6)).resize((95 * S, 95 * S), Image.LANCZOS)
        q = arr(surf)[..., :3]
        half = np.concatenate([q, q[:, ::-1]], axis=1)
        self.pool_surface = np.concatenate([half, half[::-1]], axis=0)

    # the basin surface, masked by the design's pool mask
    def pool(self, dst, design_key, t):
        mask = arr(Image.open(TEX / ("RM_Fountain_%s_pool.png" % design_key)).convert("RGBA").resize((W * S, H * S), Image.LANCZOS))
        a = mask[..., 3]
        if self.key == "B":                                 # today's surface, without its flat panels: tinted ripples
            rgb = mask[..., :3] * np.array([140, 200, 240]) / 255.0
            over(dst, rgb, a * 0.72)
            return
        dx = int(round(8 * S * math.sin(2 * math.pi * t / LOOP)))
        dy = int(round(4 * S * math.sin(4 * math.pi * t / LOOP)))
        side = self.pool_surface.shape[0]
        yy, xx = np.mgrid[0:H * S, 0:W * S]
        rgb = self.pool_surface[(yy + dy) % side, (xx + dx) % side]
        if self.key == "C":
            rgb = rgb * 0.35 + np.array([52, 140, 204]) / 255.0 * 0.65
            over(dst, rgb, a * 0.97)
        else:
            rgb = np.clip(rgb * 1.12 + (mask[..., :1] - 0.55) * 0.18, 0, 1)
            over(dst, rgb, a * 0.92)

    def impact(self, dst, x, y, K, t, offset, size, strength):
        """A splash patch that stays, and two rings that grow from it and fade."""
        sp = self.el["splash"]
        for i in range(2):
            ph = (t + offset + i * 0.5) % 1.0
            w = size * (0.55 + 0.75 * ph)
            stamp(dst, sp, x, y, w, w * K, alpha=strength * (1 - ph) ** 1.2 * (0.55 if self.key == "B" else 0.9))
        if self.key != "B":
            stamp(dst, sp, x, y, size * 0.52, size * 0.52 * K, alpha=0.9 * strength)

    def frame(self, design_key, supply, t):
        d = jet.DESIGNS[design_key]
        dry = Image.open(TEX / ("RM_Fountain_%s_dry.png" % design_key)).convert("RGBA")
        bg = Image.new("RGBA", (W, H), GROUND + (255,))
        bg.alpha_composite(dry)
        if supply <= 0:
            return to_image(arr(bg.resize((W * S, H * S), Image.LANCZOS)))
        jets = [st for st in d.streams if st.kind == "jet"]
        # Leave room for the crest's bob and filtering at every phase of the loop.
        pad_top = max([0] + [math.ceil(jet_height(st, supply) - (st.origin[1] + 2) + 4) for st in jets])
        canvas = Image.new("RGBA", (W, H + pad_top), GROUND + (255,))
        canvas.paste(bg, (0, pad_top))
        frame = arr(canvas.resize((W * S, (H + pad_top) * S), Image.LANCZOS)).copy()
        dst = frame[pad_top * S:]
        self.pool(dst, design_key, t)
        el, K = self.el, d.K
        fw = jet.flow_width(np.float64(supply))
        body = 0.72 if self.key == "B" else 0.96
        falls = [s for s in d.streams if s.kind in ("curtain", "arc", "path")]
        lands = []
        for i, st in enumerate(falls):
            pts = path_of(d, st, supply)
            width = {"curtain": 1.5, "arc": 1.7, "path": 1.15}[st.kind] * st.width * float(fw)
            if self.key == "C":
                width *= 1.18
            if self.key == "B":
                width *= 0.82
            lands.append((pts[-1], width, i))
        for (x, y), width, i in lands:                       # rings under the falls
            self.impact(dst, x, y + 1, K, t, i * 0.31, max(14.0, width * 2.3), min(1.0, 0.4 + supply))
        for i, st in enumerate(falls):
            pts = path_of(d, st, supply)
            width = lands[i][1]
            length = pts[-1][1] - pts[0][1]
            tile = 62.0
            speed_tiles = 3 / LOOP                           # 3 mirrored tiles (124 px each) a loop: about 93 px a second
            ribbon(dst, el["fall"], pts, lambda u, w=width: w * (1.0 - 0.14 * u), t * speed_tiles + i * 0.37, alpha=body, tile_aspect=tile, broken=self.key != "B")
        if self.key != "B":
            for (x, y), width, i in lands:                   # the foot of each fall, in front of it
                wob = 1.0 + 0.10 * math.sin(2 * math.pi * (t * 3 + i * 0.3))
                sp = el["spill"]
                foot = sp.crop((0, int(sp.height * 0.74), sp.width, sp.height))
                fw2 = width * 1.75 * wob
                stamp(dst, foot, x, y - 0.5, fw2, fw2 * foot.height / foot.width, alpha=0.95)
        for i, st in enumerate(falls):                       # a cascade breaks into foam on each stone step
            if st.kind == "path" and self.key != "B":
                for j, (sx, sy) in enumerate(st.path[1:-1]):
                    if j % 2 == 0:
                        continue
                    sp = el["spill"]
                    foot = sp.crop((0, int(sp.height * 0.74), sp.width, sp.height))
                    fw2 = lands[i][1] * 1.55 * (1.0 + 0.10 * math.sin(2 * math.pi * (t * 3 + j * 0.37)))
                    stamp(dst, foot, sx, sy, fw2, fw2 * foot.height / foot.width, alpha=0.92)
        # the spill over the front notch: a broad curtain, as wide at its foot as at its lip
        for st in d.streams:
            if st.kind != "spill":
                continue
            sp = el["spill"]
            width = st.width * (1.45 if design_key == "A" else 1.15) * (0.66 + 0.34 * min(supply, 1.0))
            top, bottom = st.origin[1] - 1, st.origin[1] - st.z_land + 6
            lip_h = int(sp.height * 0.10)
            foot_y = int(sp.height * 0.72)
            curtain = sp.crop((int(sp.width * 0.14), lip_h, int(sp.width * 0.86), foot_y))
            ribbon(dst, curtain, [(st.origin[0], top), (st.origin[0], bottom - 6)], lambda u, w=width: w * (1.0 + 0.06 * u),
                   t * (2 / LOOP), alpha=body, fade_top=2.0, tile_aspect=40.0, broken=self.key != "B")
            stamp(dst, sp.crop((0, 0, sp.width, lip_h)), st.origin[0], top + 1.5, width * 1.08, 5.0, alpha=0.9)
            foot = sp.crop((0, int(sp.height * 0.70), sp.width, sp.height))
            wob = 1.0 + 0.07 * math.sin(2 * math.pi * t * 3)
            stamp(dst, foot, st.origin[0], bottom - 4, width * 1.5 * wob, 13.0, alpha=0.75 if self.key == "B" else 0.96)
        # the jet, or the spring's dome
        for st in jets:
            h = jet_height(st, supply)
            x, y = st.origin[0], st.origin[1] + 2 + pad_top
            self.impact(frame, x, y, K, t, 0.6, 26.0, min(1.0, 0.3 + supply))
            w = max(7.0, st.width * 1.9 * float(fw))
            if self.key == "C":
                w *= 1.2
            col = el["column"]
            cap_h = int(col.width * 0.9)
            cap, shaft = col.crop((0, 0, col.width, cap_h)), col.crop((0, cap_h, col.width, col.height))
            bob = 1.0 * math.sin(2 * math.pi * t * 2.0 / 1.0)
            top = y - h - (bob if h > 6 else 0)
            cap_len = w * cap_h / col.width
            if h > cap_len:
                ribbon(frame, shaft.transpose(Image.FLIP_TOP_BOTTOM), [(x, top + cap_len - 1), (x, y)], lambda u, w=w: w * (0.82 + 0.18 * u),
                       -t * (2 / LOOP), alpha=body, fade_top=0.1, tile_aspect=48.0)
                stamp(frame, cap, x, top + cap_len / 2, w * 0.98, cap_len, alpha=body)
            else:                                           # a trickle: a short bubbling spout
                stamp(frame, cap, x, y - max(h, 4) / 2, w * 1.2, max(h, 4) + 2, alpha=body)
            if self.key != "B" and h > 20:                   # a few drops falling back from the crest
                for i in range(3):
                    ph = (t * 2 + i / 3) % 1.0
                    side = -1 if i % 2 else 1
                    dxp = side * (w * 0.45 + 9 * ph)
                    dyp = top + 3 + h * ph * ph
                    stamp(frame, el["splash"], x + dxp, dyp, 3.2, 4.6, alpha=0.85 * (1 - ph))
        if d.spring:
            cx, cy, rr = d.spring
            hgt = 10 * min(supply, 1.6)
            self.impact(dst, cx, cy + 3, K, t, 0.2, rr * 2.4, min(1.0, 0.4 + supply))
            stamp(dst, el["column"].crop((0, 0, el["column"].width, int(el["column"].width * 0.9))), cx, cy - hgt / 2 + 2 + math.sin(2 * math.pi * t * 2),
                  rr * 1.3, hgt + 4, alpha=body)
        return to_image(frame)


def to_image(dst):
    return Image.fromarray((np.clip(dst[..., :3], 0, 1) * 255).astype(np.uint8), "RGB")


def main(argv):
    out = Path(argv[0]) if argv else Path(".")
    out.mkdir(parents=True, exist_ok=True)
    for key in ("A", "B", "C"):
        look = Look(key)
        for design in "ABC":
            look.frame(design, 1.0, 0.35).save(out / ("fountain_%s_design%s_full.png" % (key, design)))
        for label, supply in (("half", 0.45), ("trickle", 0.10)):
            look.frame("A", supply, 0.35).save(out / ("fountain_%s_designA_%s.png" % (key, label)))
        frames = [look.frame("A", 1.0, i / 12.0).resize((512, 768), Image.LANCZOS) for i in range(48)]
        frames[0].save(out / ("fountain_%s_moving.gif" % key), save_all=True, append_images=frames[1:], duration=83, loop=0)
        print("option", key, "done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
