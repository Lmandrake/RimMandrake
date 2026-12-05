#!/usr/bin/env python3
"""deeps_eye_repaint.py — the eye repaints of two Lantern Deeps creatures, painted by program on the shipped pictures
(item RIMMANDRAKE_INSTALL_GEMBUG_MEGAPLEURA_EYES_AFTER_HIS_PICK, 2026-12-04). Installs nothing.

Why by program: the image model's edits of these sprites kept dark pupils in yellow rings (render
deeps_gembug_eyes_v1, which the owner refused on 2026-12-04: "Gem bug cannot look like carbon based life. No normal
eyes even if strangely arranged. Visual crystals please.") or redrew the body at another size (deeps_megapleura_eyes_v2
south). Painting at measured eye sites cannot leave a pupil, and it keeps every other pixel and the alpha of the
shipped picture, so size, shape and canvas position are exactly as shipped.

  RM_Gembug blue coat (Gembug/Blue/Jewelbug): each eye site (an ellipse over the pupil and its yellow ring) becomes a
  faceted pale-blue crystal with an inner glow, drawn 4x supersampled and softened. Treatments:
    brilliant  octagonal table with crown facets in a navy bezel           (judge round 1: KEEP)
    rough2     nine irregular facets in two rings round an off-centre crown (judge round 2: KEEP)
    rough      few flat facets in a navy ring                               (refused round 1, B1: read as hex nuts)
    shards     flat disc with a shard cluster                               (refused round 1, E4 and B1)
    shards2    star of two-tone shards in a glowing well                    (refused round 2, B1 and E4: a star sticker)
  The north facing has no eyes and is returned unchanged.
  RM_Megapleura (Megapleura/Megapleura): each eye (glow disc and socket ring) is filled by an exemplar patch fill (p=2)
  of the picture's own brushwork blended with a harmonic fill; on south the light face plate is masked out of the
  hole, sources come from the dark tissue only, and the fill is shaded as a navy joint knob. North has no eyes.
  Tried and dropped: a pure harmonic fill (a blur), keeping the socket rim (read as a covered eye), stretching the
  head lobe row by row (streaks), a pure patch fill (blocky).

    python3 src/RimMandrake/Utils/art/deeps_eye_repaint.py render --out DIR   writes the candidate PNGs
    python3 src/RimMandrake/Utils/art/deeps_eye_repaint.py phone --out DIR    renders, then the phone pick images: one
        labelled head multi-up per creature (A ships now, then each candidate) and chat_review.py's set (full size,
        true scale, facings) for each candidate, through chat_review's own build path with the candidate files in
        place of artpipe renders (the art queue's eligibility gate files no job over these kept slots)
"""
import argparse
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parents[4]
TEX = REPO / "src/RimMandrake/LanternDeeps/Textures/RM_LanternDeeps/Fauna/BMT_Caverns/Things/Animal"
GEMBUG = TEX / "Gembug/Blue/Jewelbug"
MEGAPLEURA = TEX / "Megapleura/Megapleura"
FACINGS = ("south", "east", "north")


# ── exemplar (patch) inpainting, Criminisi order ──────────────────────────────────────────────────────────────────
def inpaint(rgb, alpha, hole, p=4, win=48, seed=0, src_ok=None):
    img = rgb.astype(float).copy()
    H, W = hole.shape
    known = ~hole.copy()
    conf = known.astype(float)
    solid = alpha > 200
    gy, gx = np.gradient(img.mean(2))
    while not known.all():
        # fill front: unknown pixels with a known 4-neighbour
        k = known
        front = ~k & (np.roll(k, 1, 0) | np.roll(k, -1, 0) | np.roll(k, 1, 1) | np.roll(k, -1, 1))
        ys, xs = np.nonzero(front)
        if len(ys) == 0:
            break
        # priority: confidence x data term (isophote strength across the front)
        best, by, bx = -1, 0, 0
        m = known.astype(float)
        ny, nx = np.gradient(m)
        for y, x in zip(ys, xs):
            y0, y1, x0, x1 = max(y - p, 0), min(y + p + 1, H), max(x - p, 0), min(x + p + 1, W)
            c = conf[y0:y1, x0:x1].sum() / ((2 * p + 1) ** 2)
            kn = known[y0:y1, x0:x1]
            if kn.any():
                iy, ix = gy[y0:y1, x0:x1][kn], gx[y0:y1, x0:x1][kn]
                j = np.argmax(iy ** 2 + ix ** 2)
                iso = np.array([-iy[j], ix[j]])
            else:
                iso = np.zeros(2)
            n = np.array([ny[y, x], nx[y, x]]); n = n / (np.linalg.norm(n) + 1e-6)
            d = abs(iso @ n) / 255 + 0.001
            pr = c * d
            if pr > best:
                best, by, bx = pr, y, x
        y, x = by, bx
        y0, y1, x0, x1 = y - p, y + p + 1, x - p, x + p + 1
        tgt = img[y0:y1, x0:x1]; tk = known[y0:y1, x0:x1]
        # candidate sources: fully known, fully solid patches within the window
        bestd, src = np.inf, None
        for sy in range(max(p, y - win), min(H - p, y + win)):
            for sx in range(max(p, x - win), min(W - p, x + win)):
                if src_ok is not None and not src_ok[sy, sx]:
                    continue
                if not known[sy - p:sy + p + 1, sx - p:sx + p + 1].all() or not solid[sy - p:sy + p + 1, sx - p:sx + p + 1].all():
                    continue
                cand = img[sy - p:sy + p + 1, sx - p:sx + p + 1]
                dd = ((cand - tgt) ** 2)[tk].sum() + 0.5 * ((sy - y) ** 2 + (sx - x) ** 2)
                if dd < bestd:
                    bestd, src = dd, (sy, sx)
        sy, sx = src
        cand = img[sy - p:sy + p + 1, sx - p:sx + p + 1]
        img[y0:y1, x0:x1][~tk] = cand[~tk]
        conf[y0:y1, x0:x1][~tk] = conf[y, x] if conf[y, x] else (conf[y0:y1, x0:x1].sum() / tk.size)
        known[y0:y1, x0:x1] = True
    return img


# ── Gembug: crystal eyes ──────────────────────────────────────────────────────────────────────────────────────
GEM_SITES = {  # (cx, cy, rx, ry, angle_deg)  ellipse of the eye incl. its yellow ring
 'south': [(257.5,67,15,9.5,0),(144,113,16,14,-20),(368,113,16,14,20),(111,196,12.5,16,0),(401,196,12.5,16,0),
           (170,249,14.5,16,0),(344,249,14.5,16,0),(229,269,10,13,-10),(283,269,10.5,13,10)],
 'east':  [(328,110,13.5,11,25),(360,157,14,16,0),(347,214,15,16,0),(444,226,15.5,22,0),(360,264,15,14,0),(386,287,10,8.5,0)],
 'north': [],
}
SS = 4
LIGHT = np.array([-0.55, -0.83])
DEEP = np.array([38, 88, 168]); MID = np.array([140, 196, 236]); PALE = np.array([214, 240, 255])

def shade(t):  # t in [-1,1] -> colour
    t = (t + 1) / 2
    if t < 0.5: c = DEEP + (MID - DEEP) * (t / 0.5)
    else: c = MID + (PALE - MID) * ((t - 0.5) / 0.5)
    return tuple(int(v) for v in c) + (255,)

def ell(cx, cy, rx, ry, ang, k, th):
    a = math.radians(ang)
    x, y = rx * k * math.cos(th), ry * k * math.sin(th)
    return (cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))

def gem_layer(size, sites, treatment, seed=7):
    W, H = size
    lay = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    glow = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    lines = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); ln = ImageDraw.Draw(lines)
    rnd = random.Random(seed)
    for (cx, cy, rx, ry, ang) in sites:
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS * 1.08, ry * SS * 1.08
        # setting: a thin cool-dark bezel under the gem
        bez = (70, 110, 160, 255) if treatment in ('brilliant', 'shards', 'rough') else (150, 200, 238, 255)
        d.polygon([ell(cx, cy, rx * 1.06, ry * 1.06, ang, 1, t * 2 * math.pi / 48) for t in range(48)], fill=bez)
        if treatment == 'brilliant':
            n = 8; off = math.pi / 8
            outer = [ell(cx, cy, rx, ry, ang, 1.0, off + i * 2 * math.pi / n) for i in range(n)]
            table = [ell(cx - rx * 0.12, cy - ry * 0.12, rx, ry, ang, 0.48, off + i * 2 * math.pi / n) for i in range(n)]
            for i in range(n):
                j = (i + 1) % n
                mid = np.array([(outer[i][0] + outer[j][0]) / 2 - cx, (outer[i][1] + outer[j][1]) / 2 - cy])
                nrm = mid / (np.linalg.norm(mid) + 1e-6)
                d.polygon([table[i], outer[i], outer[j], table[j]], fill=shade(float(-nrm @ LIGHT) * 1.0))
                # split each crown facet into two by a star line for more sparkle
                m = ((outer[i][0] + outer[j][0]) / 2, (outer[i][1] + outer[j][1]) / 2)
                ln.line([table[i], m, table[j]], fill=(235, 250, 255, 110), width=SS)
                ln.line([table[i], outer[i]], fill=(240, 252, 255, 150), width=SS)
            d.polygon(table, fill=shade(0.55))
            ln.line(table + [table[0]], fill=(250, 255, 255, 190), width=SS)
        elif treatment == 'shards':
            d.polygon([ell(cx, cy, rx, ry, ang, 1, t * 2 * math.pi / 48) for t in range(48)], fill=(96, 150, 206, 255))
            k = 3 if rx > 9 * SS else 2
            base_th = -math.pi / 2 + math.radians(ang)
            for s in range(k):
                th = base_th + (s - (k - 1) / 2) * 0.95 + rnd.uniform(-0.15, 0.15)
                L = 1.05 + rnd.uniform(-0.05, 0.1); wdt = 0.36
                tip = (cx + rx * L * math.cos(th) * 1.0, cy + ry * L * math.sin(th) * 1.0)
                basec = (cx - rx * 0.55 * math.cos(th), cy - ry * 0.55 * math.sin(th))
                px, py = -math.sin(th), math.cos(th)
                sh1 = (basec[0] + px * rx * wdt, basec[1] + py * ry * wdt)
                sh2 = (basec[0] - px * rx * wdt, basec[1] - py * ry * wdt)
                shoulder = 0.55
                s1 = (sh1[0] + (tip[0] - basec[0]) * shoulder, sh1[1] + (tip[1] - basec[1]) * shoulder)
                s2 = (sh2[0] + (tip[0] - basec[0]) * shoulder, sh2[1] + (tip[1] - basec[1]) * shoulder)
                axis_b = basec; axis_s = ((s1[0] + s2[0]) / 2, (s1[1] + s2[1]) / 2)
                lit_left = (px * LIGHT[0] + py * LIGHT[1]) > 0
                d.polygon([sh1, s1, tip, axis_s, axis_b], fill=shade(0.75 if lit_left else -0.1))
                d.polygon([sh2, s2, tip, axis_s, axis_b], fill=shade(-0.1 if lit_left else 0.75))
                ln.line([axis_b, axis_s, tip], fill=(245, 253, 255, 170), width=SS)
                ln.line([s1, tip, s2], fill=(240, 252, 255, 120), width=SS)
        elif treatment == 'rough2':  # many irregular facets in two rings round an off-centre crown
            n = 9
            ths = [i * 2 * math.pi / n + rnd.uniform(-0.18, 0.18) for i in range(n)]
            outer = [ell(cx, cy, rx, ry, ang, rnd.uniform(0.93, 1.0), t) for t in ths]
            apex = (cx - rx * 0.15, cy - ry * 0.18)
            mid = [((apex[0] * 0.35 + o[0] * 0.65), (apex[1] * 0.35 + o[1] * 0.65)) for o in outer]
            crown = [((apex[0] * 0.7 + o[0] * 0.3), (apex[1] * 0.7 + o[1] * 0.3)) for o in outer]
            for i in range(n):
                j = (i + 1) % n
                v = np.array([(outer[i][0] + outer[j][0]) / 2 - apex[0], (outer[i][1] + outer[j][1]) / 2 - apex[1]])
                nrm = v / (np.linalg.norm(v) + 1e-6); t = float(-nrm @ LIGHT)
                # pavilion facet split in two triangles of different tone: more sparkle, no flat plane
                d.polygon([mid[i], outer[i], outer[j]], fill=shade(t * 0.95 - 0.15))
                d.polygon([mid[i], outer[j], mid[j]], fill=shade(t * 0.7 + 0.05))
                d.polygon([crown[i], mid[i], mid[j], crown[j]], fill=shade(t * 0.6 + 0.3))
                ln.line([crown[i], mid[i], outer[i]], fill=(240, 252, 255, 160), width=SS)
                ln.line([mid[i], outer[j]], fill=(225, 245, 255, 90), width=SS)
            d.polygon(crown, fill=shade(0.8))
            ln.line(crown + [crown[0]], fill=(250, 255, 255, 170), width=SS)
        elif treatment == 'shards2':  # a glowing well with long two-tone shards filling it
            for k in range(12, 0, -1):    # the well: pale glowing centre to mid-blue edge, never a flat disc
                f = k / 12
                c = MID + (PALE - MID) * (1 - f) ** 0.8
                d.polygon([ell(cx, cy, rx, ry, ang, f, t * 2 * math.pi / 40) for t in range(40)], fill=tuple(int(v) for v in c) + (255,))
            k = 5 if rx > 9 * SS else 4
            base_th = -math.pi / 2 + math.radians(ang)
            for s_ in range(k):
                th = base_th + s_ * (2 * math.pi / k) + rnd.uniform(-0.15, 0.15)
                L = 1.0 + rnd.uniform(-0.04, 0.04); wdt = 0.40
                tip = (cx + rx * L * math.cos(th), cy + ry * L * math.sin(th))
                basec = (cx, cy)
                px, py = -math.sin(th), math.cos(th)
                sh1 = (basec[0] + px * rx * wdt, basec[1] + py * ry * wdt)
                sh2 = (basec[0] - px * rx * wdt, basec[1] - py * ry * wdt)
                s1 = (sh1[0] + (tip[0] - basec[0]) * 0.6, sh1[1] + (tip[1] - basec[1]) * 0.6)
                s2 = (sh2[0] + (tip[0] - basec[0]) * 0.6, sh2[1] + (tip[1] - basec[1]) * 0.6)
                axis_s = ((s1[0] + s2[0]) / 2, (s1[1] + s2[1]) / 2)
                lit_left = (px * LIGHT[0] + py * LIGHT[1]) > 0
                d.polygon([sh1, s1, tip, axis_s, basec], fill=shade(0.9 if lit_left else -0.75))
                d.polygon([sh2, s2, tip, axis_s, basec], fill=shade(-0.75 if lit_left else 0.9))
                ln.line([basec, axis_s, tip], fill=(248, 254, 255, 190), width=SS)
                ln.line([s1, tip, s2], fill=(240, 252, 255, 140), width=SS)
        else:  # rough: an off-centre apex and jittered outer facets
            n = rnd.choice([6, 7])
            ths = sorted(rnd.uniform(0, 2 * math.pi) for _ in range(n))
            ths = [i * 2 * math.pi / n + rnd.uniform(-0.25, 0.25) for i in range(n)]
            outer = [ell(cx, cy, rx, ry, ang, rnd.uniform(0.9, 1.0), t) for t in ths]
            apex = (cx - rx * 0.22 + rnd.uniform(-1, 1) * rx * 0.1, cy - ry * 0.25 + rnd.uniform(-1, 1) * ry * 0.1)
            inner = [((apex[0] * 0.45 + o[0] * 0.55), (apex[1] * 0.45 + o[1] * 0.55)) for o in outer]
            for i in range(n):
                j = (i + 1) % n
                mid = np.array([(outer[i][0] + outer[j][0]) / 2 - apex[0], (outer[i][1] + outer[j][1]) / 2 - apex[1]])
                nrm = mid / (np.linalg.norm(mid) + 1e-6)
                t = float(-nrm @ LIGHT)
                d.polygon([inner[i], outer[i], outer[j], inner[j]], fill=shade(t * 0.85 - 0.1))
                d.polygon([apex, inner[i], inner[j]], fill=shade(t * 0.6 + 0.35))
                ln.line([apex, inner[i], outer[i]], fill=(240, 252, 255, 150), width=SS)
        # inner glow: cold light from inside the stone
        gr = max(rx, ry) * 0.75
        for k in range(10, 0, -1):
            r = gr * k / 10; a = int(18 + (10 - k) * (14 if treatment == 'rough2' else 9))
            g.ellipse([cx - rx * 0.1 - r * rx / max(rx, ry), cy - r * ry / max(rx, ry), cx - rx * 0.1 + r * rx / max(rx, ry), cy + r * ry / max(rx, ry)], fill=(200, 245, 255, a))
        # glint: a small four-point star on the lit upper-left
        gx, gy = cx - rx * 0.35, cy - ry * 0.4; s = max(rx, ry) * 0.33
        ln.polygon([(gx, gy - s), (gx + s * 0.18, gy - s * 0.18), (gx + s, gy), (gx + s * 0.18, gy + s * 0.18), (gx, gy + s), (gx - s * 0.18, gy + s * 0.18), (gx - s, gy), (gx - s * 0.18, gy - s * 0.18)], fill=(255, 255, 255, 235))
    glow = glow.filter(ImageFilter.GaussianBlur(SS * 1.5))
    halo = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); hd = ImageDraw.Draw(halo)
    for (cx, cy, rx, ry, ang) in sites:
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        hd.ellipse([cx - rx * 1.5, cy - ry * 1.5, cx + rx * 1.5, cy + ry * 1.5], fill=(190, 240, 255, 60))
    halo = halo.filter(ImageFilter.GaussianBlur(SS * 3))
    # glow and lines lie only on the gem
    galpha = np.minimum(np.array(glow)[..., 3], np.array(lay)[..., 3])
    gl = np.array(glow); gl[..., 3] = galpha; glow = Image.fromarray(gl)
    la = np.array(lines); la[..., 3] = np.minimum(la[..., 3], np.array(lay)[..., 3]); lines = Image.fromarray(la)
    lay = Image.alpha_composite(Image.alpha_composite(lay, glow), lines)
    lay = Image.alpha_composite(halo, lay)
    lay = lay.filter(ImageFilter.GaussianBlur(SS * 0.35))  # painterly softening, kills hard vector edges
    return lay.resize((W, H), Image.BOX)

def gem_paint(src, facing, treatment):
    im = Image.open(src).convert('RGBA')
    sites = GEM_SITES[facing]
    if not sites: return im
    lay = gem_layer(im.size, sites, treatment)
    out = im.copy()
    out.alpha_composite(lay)
    # keep the shipped silhouette exactly: alpha unchanged
    o = np.array(out); o[..., 3] = np.array(im)[..., 3]
    return Image.fromarray(o)


# ── Megapleura: eyes painted out ──────────────────────────────────────────────────────────────────────────────
MEGA_SITES = {'east': [(444.5, 256.5, 11.5)], 'south': [(227.5, 281, 7.5), (285, 281, 7.5)], 'north': []}

def harmonic(rgb, mask, iters=2500):
    out = rgb.copy()
    ring = ~mask & (np.roll(mask, 2, 0) | np.roll(mask, -2, 0) | np.roll(mask, 2, 1) | np.roll(mask, -2, 1))
    for c in range(3):
        out[..., c][mask] = rgb[..., c][ring].mean()
    for _ in range(iters):
        avg = (np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 4
        out[mask] = avg[mask]
    return out

def mega_paint(src, facing):
    im = np.array(Image.open(src).convert('RGBA')).astype(float)
    if not MEGA_SITES[facing]:
        return Image.fromarray(im.astype(np.uint8))
    yy, xx = np.mgrid[0:im.shape[0], 0:im.shape[1]]
    out = im.copy()
    for cx, cy, r in MEGA_SITES[facing]:
        m = np.hypot(xx - cx, yy - cy) <= r + 0.5
        base = out[..., :3]
        src_ok = None
        if facing == 'south':   # leave the light-blue face plate alone; fill only from the dark tissue
            R, G, B = base[..., 0], base[..., 1], base[..., 2]
            lum = 0.3 * R + 0.59 * G + 0.11 * B
            plate = (B > R + 25) & (lum > 140)
            m &= ~plate
            src_ok = (lum < 120) & ~(np.hypot(xx - cx, yy - cy) <= r + 3)
        pf = inpaint(base, im[..., 3], m, p=2, win=30, src_ok=src_ok)
        mix = (0.8 * pf + 0.2 * harmonic(base, m)) if facing == 'south' else (0.55 * pf + 0.45 * harmonic(base, m))
        b = np.array(Image.fromarray(mix.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8 if facing != 'south' else 0.5))).astype(float)
        if facing == 'south':   # a rounded navy joint knob, lit from the upper left like its neighbours
            sm = np.array(Image.fromarray(b.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))).astype(float)
            b[m] = 0.45 * b[m] + 0.55 * sm[m]
            d = np.hypot(xx - (cx - 2.2), yy - (cy - 2.6))
            hl = np.clip(1 - d / 4.2, 0, 1) ** 1.5 * 0.42
            hl = np.where(m, hl, 0)
            b = b * (1 - hl[..., None]) + np.array([150, 190, 228]) * hl[..., None]
        soft = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))).astype(float) / 255
        out[..., :3] = soft[..., None] * b + (1 - soft[..., None]) * base
    out[..., 3] = im[..., 3]
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def render(out: Path, gem=("brilliant", "rough2"), mega=True) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for t in gem:
        for f in FACINGS:
            p = out / f"gembug_{t}_{f}.png"
            gem_paint(f"{GEMBUG}_{f}.png", f, t).save(p)
            paths.append(p)
    if mega:
        for f in FACINGS:
            p = out / f"megapleura_eyeless_{f}.png"
            mega_paint(f"{MEGAPLEURA}_{f}.png", f).save(p)
            paths.append(p)
    return paths


CANDS = (  # (def, texPath, letter, family name, files stem)
    ("RM_Gembug", "RM_LanternDeeps/Fauna/BMT_Caverns/Things/Animal/Gembug/Blue/Jewelbug", "B",
     "B_crystal_eyes_brilliant_cut", "gembug_brilliant"),
    ("RM_Gembug", "RM_LanternDeeps/Fauna/BMT_Caverns/Things/Animal/Gembug/Blue/Jewelbug", "C",
     "C_crystal_eyes_rough_cut", "gembug_rough2"),
    ("RM_Megapleura", "RM_LanternDeeps/Fauna/BMT_Caverns/Things/Animal/Megapleura/Megapleura", "B",
     "B_eyeless", "megapleura_eyeless"),
)
HEADS = {"RM_Gembug": (GEMBUG, {"south": (90, 40, 420, 300), "east": (300, 80, 485, 310)}, 2),
         "RM_Megapleura": (MEGAPLEURA, {"south": (165, 175, 350, 340), "east": (330, 180, 512, 340)}, 3)}
LABELS = {"A": "A  ships now", "gembug_brilliant": "B  crystal: brilliant cut", "gembug_rough2": "C  crystal: rough cut",
          "megapleura_eyeless": "B  eyes removed"}


def _font(n):
    from PIL import ImageFont
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", n)
    except OSError:
        return ImageFont.load_default()


def heads_image(defname: str, stems: list, cand_dir: Path, out: Path) -> Path:
    """One labelled multi-up of the head: a row per facing, a column per picture (A ships now first)."""
    base, boxes, k = HEADS[defname]
    cols = [("A", lambda f: f"{base}_{f}.png")] + [(s, lambda f, s=s: str(cand_dir / f"{s}_{f}.png")) for s in stems]
    tiles = {}
    for f, box in boxes.items():
        for key, path in cols:
            im = Image.open(path(f)).convert("RGBA")
            bg = Image.new("RGBA", im.size, (92, 74, 62, 255))
            bg.alpha_composite(im)
            c = bg.crop(box)
            tiles[(f, key)] = c.resize((c.width * k, c.height * k), Image.LANCZOS).convert("RGB")
    tw = max(t.width for t in tiles.values()); th = {f: tiles[(f, "A")].height for f in boxes}
    scale = min(1.0, (1990 - 10 * len(cols)) / (tw * len(cols)))
    head, gap = 64, 10
    W = int(tw * scale) * len(cols) + gap * (len(cols) - 1)
    H = head + sum(int(h * scale) + gap for h in th.values())
    sheet = Image.new("RGB", (W, H), (22, 17, 13))
    d = ImageDraw.Draw(sheet)
    for i, (key, _) in enumerate(cols):
        d.text((i * (int(tw * scale) + gap) + 12, 14), LABELS[key], fill=(242, 200, 130), font=_font(34))
    y = head
    for f in boxes:
        for i, (key, _) in enumerate(cols):
            t = tiles[(f, key)]
            sheet.paste(t.resize((int(t.width * scale), int(t.height * scale)), Image.LANCZOS),
                        (i * (int(tw * scale) + gap), y))
        y += int(th[f] * scale) + gap
    sheet.save(out)
    return out


def phone(out: Path) -> list[Path]:
    """The pick images for his phone (each under 2000 px on its long side)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import chat_review as C
    cand_dir = out / "candidates"
    render(cand_dir)
    paths = [heads_image("RM_Gembug", ["gembug_brilliant", "gembug_rough2"], cand_dir, out / "10_gembug_heads_A_B_C.png"),
             heads_image("RM_Megapleura", ["megapleura_eyeless"], cand_dir, out / "20_megapleura_heads_A_B.png")]
    fams = {fam: (d, tex, stem) for d, tex, _l, fam, stem in CANDS}
    orig_job, orig_fam = C._job_or_none, C.job_family

    def job(jid):
        fam = C.FAM_RE.sub("", jid)
        if fam in fams:
            return {"id": jid, "target_def": fams[fam][0], "target_texpath": fams[fam][1]}
        return orig_job(jid)

    def family(jid):
        fam = C.FAM_RE.sub("", jid)
        if fam in fams:
            return fam, {f: (cand_dir / f"{fams[fam][2]}_{f}.png").read_bytes() for f in FACINGS}
        return orig_fam(jid)
    C._job_or_none, C.job_family = job, family
    try:
        for fam in fams:
            sub = out / f"chat_review_{fam}_{fams[fam][0]}"
            paths += C.build([fam + "_south"], sub)
    finally:
        C._job_or_none, C.job_family = orig_job, orig_fam
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="write the candidate PNGs")
    r.add_argument("--out", required=True)
    r.add_argument("--gem", nargs="*", default=["brilliant", "rough2"],
                   help="Gembug treatments (brilliant rough2 rough shards shards2)")
    r.add_argument("--no-mega", action="store_true")
    ph = sub.add_parser("phone", help="render, then the phone pick images")
    ph.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    paths = phone(Path(a.out)) if a.cmd == "phone" else render(Path(a.out), tuple(a.gem), not a.no_mega)
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
