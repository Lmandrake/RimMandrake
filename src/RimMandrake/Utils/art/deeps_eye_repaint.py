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
  He picked the brilliant cut for Blue on 2026-12-04 ("Brilliant cut is awesome"). The Green (stone), Red (rock shell)
  and Yellow (glossy grub) coats are other drawings, so each has its own sites (GEM_SITES[coat]) and a pale tint of
  its coat (TINTS[coat]). Every coat is painted on a fixed source picture (GEM_SOURCE[coat], by art-store sha), so a
  render never paints over an installed crystal. selftest_deeps_eye_repaint.py checks the sites against each picture.
  RM_Megapleura (Megapleura/Megapleura): each eye (glow disc and socket ring) is filled by an exemplar patch fill (p=2)
  of the picture's own brushwork blended with a harmonic fill; on south the light face plate is masked out of the
  hole, sources come from the dark tissue only, and the fill is shaded as a navy joint knob. North has no eyes.
  Tried and dropped: a pure harmonic fill (a blur), keeping the socket rim (read as a covered eye), stretching the
  head lobe row by row (streaks), a pure patch fill (blocky).

    python3 src/RimMandrake/Utils/art/deeps_eye_repaint.py render --out DIR   writes the candidate PNGs
    python3 src/RimMandrake/Utils/art/deeps_eye_repaint.py coats --out DIR    his Blue pick's brilliant cut on the Green,
        Red and Yellow coats (each coat its own eye sites, a pale crystal tint of the coat), and one labelled
        shipped-beside-new head image per coat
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
COATS = ("Blue", "Green", "Red", "Yellow")
GEM_SITES = {  # coat -> facing -> [(cx, cy, rx, ry, angle_deg)]: the ellipse of each eye incl. its ring or socket,
               # in canvas pixels of that coat's source picture (Blue, Yellow 512 px; Green, Red 256 px)
 'Blue': {
  'south': [(257.5,67,15,9.5,0),(144,113,16,14,-20),(368,113,16,14,20),(111,196,12.5,16,0),(401,196,12.5,16,0),
            (170,249,14.5,16,0),(344,249,14.5,16,0),(229,269,10,13,-10),(283,269,10.5,13,10)],
  'east':  [(328,110,13.5,11,25),(360,157,14,16,0),(347,214,15,16,0),(444,226,15.5,22,0),(360,264,15,14,0),(386,287,10,8.5,0)],
  'north': []},
 'Green': {   # stone body: one socketed eye under each brow, a catch-light in a dark ring
  'south': [(110,144.5,5.5,4.5,0),(145.5,145,5.5,4.5,0)],
  'east':  [(229.5,147,7,5,0)],
  'north': []},
 'Red': {     # rock shell: two small red glints in the dark under the shell's lip, on both facings
  'south': [(116.5,163,5,4.6,0),(139.8,163,5,4.6,0)],   # larger than the 2 px glint: a smaller stone
                # (Red: a light rose bezel of a set width and no glow; judge round 1 refused a glowing pale disc)
  'east':  [(205.6,164.3,3.4,3.3,0),(215.3,164.2,3.2,3.1,0)],   # shows no facet, only a pale dot
  'north': []},
 'Yellow': {  # glossy grub: black pupils in a dark-gold ring
  'south': [(232.7,300,7,8,0),(277.2,300,7,8,0)],   # a stone wider than the pupil ring, so its facets show
  'east':  [(396.6,291.4,7,8.2,0)],
  'north': []},
}
# the pictures each coat is painted on, by art-store sha: the pictures before any crystal eyes (Blue's are the ones
# his pick replaced), so a render never paints over its own earlier crystals
GEM_SOURCE = {
 'Blue':   {'south': 'b0aa5261295e3fcbd7b61395b7521502927b6ca32cd5d9961a11d980242af58c',
            'east':  '09ea2845f712e69ccf7f38057b46b860fe35823657fb576fa5b7577df1cdaf4f',
            'north': '3c7321a5331cef1a509327b1c1c8d0fbe82f64005f15192566d0843df660a334'},
 'Green':  {'south': '9c3b1c50b68d5bddd9c3447a54eb2d20838102ba5410d13f39f1352fb969f3c1',
            'east':  'e042bd7e2e244bed045c6735637365f111950a73afb6c24ac353d63def096d5e',
            'north': '09212e5595c82431a2f2c82ea6a65a2d0375ddc7939a52eebe2b5571baeb2a98'},
 'Red':    {'south': '01a1f1812d5d6832d2a91777d89a448c5cc60d8861a216fa62b4bc205bdd9a93',
            'east':  'c49d8ab958ad33770b02ac17c6d03796fc1f04fd5e8af151a208e98e8b63b19f',
            'north': '32ad3b9cd333f7e2f5a4bb1be9feef0b3e11827cd7258c60fd5c7d463bf554c9'},
 'Yellow': {'south': 'c231a0721516b7cf1016df8f9bbb192fb62612d19a33943cc02804a427d407a9',
            'east':  '775277ddc032928c0f30978f2b3f18b0a94851b682b4fc5e2f0f243c7a5142d9',
            'north': '4df690cf66b4e20227b757c8d8bd827e6711814beecb6190502a7e2c4191f7a2'},
}
SS = 4
LIGHT = np.array([-0.55, -0.83])
# each coat's crystal: a pale tint of the coat. Blue holds the exact colours of his pick (do not change them: the
# selftest renders his pick byte for byte). star = the three facet-line colours, light to bright. glow_gain (default 1)
# scales the inner glow and halo, line_gain (default 1) the facet lines: on a small stone a full glow and full lines
# wash the facets out to a plain pale disc. bezel_px (default: 6% of the radius) sets the bezel's width in pixels.
TINTS = {
 'Blue':   dict(deep=(38, 88, 168), mid=(140, 196, 236), pale=(214, 240, 255), bezel=(70, 110, 160),
                bezel_light=(150, 200, 238), glow=(200, 245, 255), halo=(190, 240, 255),
                star=((235, 250, 255), (240, 252, 255), (250, 255, 255))),
 'Green':  dict(deep=(44, 112, 74), mid=(150, 214, 166), pale=(224, 252, 230), bezel=(62, 100, 66),
                bezel_light=(160, 214, 170), glow=(208, 250, 218), halo=(200, 245, 208),
                star=((236, 252, 240), (242, 254, 245), (250, 255, 252))),
 'Red':    dict(deep=(110, 16, 40), mid=(220, 100, 128), pale=(255, 228, 236), bezel=(196, 64, 88), bezel_px=1.1,
                bezel_light=(236, 170, 180), glow=(255, 218, 226), halo=(255, 204, 214), glow_gain=0.0, line_gain=0.15,
                star=((255, 238, 242), (255, 244, 247), (255, 252, 253))),
 'Yellow': dict(deep=(196, 132, 20), mid=(250, 214, 96), pale=(255, 246, 200), bezel=(120, 78, 18),
                bezel_light=(240, 210, 130), glow=(255, 246, 204), halo=(255, 240, 192), glow_gain=0.5,
                star=((255, 250, 232), (255, 252, 240), (255, 255, 250))),
}
DEEP = np.array(TINTS['Blue']['deep']); MID = np.array(TINTS['Blue']['mid']); PALE = np.array(TINTS['Blue']['pale'])

def shade(t, tint=None):  # t in [-1,1] -> colour
    deep, mid, pale = ((DEEP, MID, PALE) if tint is None else
                       (np.array(tint['deep']), np.array(tint['mid']), np.array(tint['pale'])))
    t = (t + 1) / 2
    if t < 0.5: c = deep + (mid - deep) * (t / 0.5)
    else: c = mid + (pale - mid) * ((t - 0.5) / 0.5)
    return tuple(int(v) for v in c) + (255,)


def gem_source(coat, facing):
    """The picture that coat and facing are painted on: the art store copy of its GEM_SOURCE sha, else the live
    Textures file when its bytes have that sha. Raises when neither holds it."""
    import hashlib, io
    want = GEM_SOURCE[coat][facing]
    live = TEX / f"Gembug/{coat}/Jewelbug_{facing}.png"
    if live.is_file():
        b = live.read_bytes()
        if hashlib.sha256(b).hexdigest().startswith(want):
            return Image.open(io.BytesIO(b))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import artledger
    if len(want) == 64 and artledger.store_has(want):
        return Image.open(io.BytesIO(artledger.store_get(want)))
    raise FileNotFoundError(f"Gembug {coat} {facing}: source {want[:12]} is neither the live file nor in the art store")

def ell(cx, cy, rx, ry, ang, k, th):
    a = math.radians(ang)
    x, y = rx * k * math.cos(th), ry * k * math.sin(th)
    return (cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))

def gem_layer(size, sites, treatment, seed=7, tint=None):
    tint = tint or TINTS['Blue']
    sh = lambda t: shade(t, tint)
    st0, st1, st2 = tint['star']
    lg = tint.get('line_gain', 1)
    la_ = lambda v: (int(v * lg),)
    W, H = size
    lay = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    glow = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    lines = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); ln = ImageDraw.Draw(lines)
    rnd = random.Random(seed)
    for (cx, cy, rx, ry, ang) in sites:
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS * 1.08, ry * SS * 1.08
        # setting: a thin cool-dark bezel under the gem
        bez = tuple(tint['bezel'] if treatment in ('brilliant', 'shards', 'rough') else tint['bezel_light']) + (255,)
        bx, by = ((rx * 1.06, ry * 1.06) if tint.get('bezel_px') is None else
                  (rx + tint['bezel_px'] * SS, ry + tint['bezel_px'] * SS))  # a set width: a small stone's 6% is no rim
        d.polygon([ell(cx, cy, bx, by, ang, 1, t * 2 * math.pi / 48) for t in range(48)], fill=bez)
        if treatment == 'brilliant':
            n = 8; off = math.pi / 8
            outer = [ell(cx, cy, rx, ry, ang, 1.0, off + i * 2 * math.pi / n) for i in range(n)]
            table = [ell(cx - rx * 0.12, cy - ry * 0.12, rx, ry, ang, 0.48, off + i * 2 * math.pi / n) for i in range(n)]
            for i in range(n):
                j = (i + 1) % n
                mid = np.array([(outer[i][0] + outer[j][0]) / 2 - cx, (outer[i][1] + outer[j][1]) / 2 - cy])
                nrm = mid / (np.linalg.norm(mid) + 1e-6)
                d.polygon([table[i], outer[i], outer[j], table[j]], fill=sh(float(-nrm @ LIGHT) * 1.0))
                # split each crown facet into two by a star line for more sparkle
                m = ((outer[i][0] + outer[j][0]) / 2, (outer[i][1] + outer[j][1]) / 2)
                ln.line([table[i], m, table[j]], fill=st0 + la_(110), width=SS)
                ln.line([table[i], outer[i]], fill=st1 + la_(150), width=SS)
            d.polygon(table, fill=sh(0.55))
            ln.line(table + [table[0]], fill=st2 + la_(190), width=SS)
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
                d.polygon([sh1, s1, tip, axis_s, axis_b], fill=sh(0.75 if lit_left else -0.1))
                d.polygon([sh2, s2, tip, axis_s, axis_b], fill=sh(-0.1 if lit_left else 0.75))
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
                d.polygon([mid[i], outer[i], outer[j]], fill=sh(t * 0.95 - 0.15))
                d.polygon([mid[i], outer[j], mid[j]], fill=sh(t * 0.7 + 0.05))
                d.polygon([crown[i], mid[i], mid[j], crown[j]], fill=sh(t * 0.6 + 0.3))
                ln.line([crown[i], mid[i], outer[i]], fill=(240, 252, 255, 160), width=SS)
                ln.line([mid[i], outer[j]], fill=(225, 245, 255, 90), width=SS)
            d.polygon(crown, fill=sh(0.8))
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
                d.polygon([sh1, s1, tip, axis_s, basec], fill=sh(0.9 if lit_left else -0.75))
                d.polygon([sh2, s2, tip, axis_s, basec], fill=sh(-0.75 if lit_left else 0.9))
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
                d.polygon([inner[i], outer[i], outer[j], inner[j]], fill=sh(t * 0.85 - 0.1))
                d.polygon([apex, inner[i], inner[j]], fill=sh(t * 0.6 + 0.35))
                ln.line([apex, inner[i], outer[i]], fill=st1 + la_(150), width=SS)
        # inner glow: cold light from inside the stone
        gr = max(rx, ry) * 0.75
        for k in range(10, 0, -1):
            r = gr * k / 10; a = int((18 + (10 - k) * (14 if treatment == 'rough2' else 9)) * tint.get('glow_gain', 1))
            g.ellipse([cx - rx * 0.1 - r * rx / max(rx, ry), cy - r * ry / max(rx, ry), cx - rx * 0.1 + r * rx / max(rx, ry), cy + r * ry / max(rx, ry)], fill=tuple(tint['glow']) + (a,))
        # glint: a small four-point star on the lit upper-left
        gx, gy = cx - rx * 0.35, cy - ry * 0.4; s = max(rx, ry) * 0.33
        ln.polygon([(gx, gy - s), (gx + s * 0.18, gy - s * 0.18), (gx + s, gy), (gx + s * 0.18, gy + s * 0.18), (gx, gy + s), (gx - s * 0.18, gy + s * 0.18), (gx - s, gy), (gx - s * 0.18, gy - s * 0.18)], fill=(255, 255, 255, 235))
    glow = glow.filter(ImageFilter.GaussianBlur(SS * 1.5))
    halo = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); hd = ImageDraw.Draw(halo)
    for (cx, cy, rx, ry, ang) in sites:
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        hd.ellipse([cx - rx * 1.5, cy - ry * 1.5, cx + rx * 1.5, cy + ry * 1.5], fill=tuple(tint['halo']) + (int(60 * tint.get('glow_gain', 1)),))
    halo = halo.filter(ImageFilter.GaussianBlur(SS * 3))
    # glow and lines lie only on the gem
    galpha = np.minimum(np.array(glow)[..., 3], np.array(lay)[..., 3])
    gl = np.array(glow); gl[..., 3] = galpha; glow = Image.fromarray(gl)
    la = np.array(lines); la[..., 3] = np.minimum(la[..., 3], np.array(lay)[..., 3]); lines = Image.fromarray(la)
    lay = Image.alpha_composite(Image.alpha_composite(lay, glow), lines)
    lay = Image.alpha_composite(halo, lay)
    lay = lay.filter(ImageFilter.GaussianBlur(SS * 0.35))  # painterly softening, kills hard vector edges
    return lay.resize((W, H), Image.BOX)

def gem_paint(src, facing, treatment, coat='Blue'):
    """src: a path or a PIL image of the coat's picture."""
    im = (src if isinstance(src, Image.Image) else Image.open(src)).convert('RGBA')
    sites = GEM_SITES[coat][facing]
    if not sites: return im
    lay = gem_layer(im.size, sites, treatment, tint=TINTS[coat])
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
            gem_paint(gem_source("Blue", f), f, t).save(p)
            paths.append(p)
    if mega:
        for f in FACINGS:
            p = out / f"megapleura_eyeless_{f}.png"
            mega_paint(f"{MEGAPLEURA}_{f}.png", f).save(p)
            paths.append(p)
    return paths


def render_coats(out: Path, coats=("Green", "Red", "Yellow"), treatment="brilliant") -> list[Path]:
    """The cut he picked for Blue, painted on each other coat: gembug_<coat>_<treatment>_<facing>.png."""
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for c in coats:
        for f in FACINGS:
            p = out / f"gembug_{c}_{treatment}_{f}.png"
            gem_paint(gem_source(c, f), f, treatment, coat=c).save(p)
            paths.append(p)
    return paths


# head crops of each coat (canvas pixels of its own picture) for the shipped-beside-new images
COAT_HEADS = {"Blue": {"south": (90, 40, 420, 300), "east": (300, 80, 485, 310)},
              "Green": {"south": (78, 112, 178, 172), "east": (178, 104, 256, 184)},
              "Red": {"south": (88, 140, 168, 182), "east": (172, 132, 248, 184)},
              "Yellow": {"south": (196, 236, 316, 326), "east": (330, 236, 426, 324)}}


def _on_ground(im: Image.Image) -> Image.Image:
    bg = Image.new("RGBA", im.size, (92, 74, 62, 255))
    bg.alpha_composite(im.convert("RGBA"))
    return bg


def coat_compare(coat: str, cand_dir: Path, out: Path, treatment="brilliant", width=1400) -> Path:
    """One labelled image: a row per facing (south, east), the shipped head on the left, the new head on the right."""
    rows = []
    for f, box in COAT_HEADS[coat].items():
        pair = [_on_ground(gem_source(coat, f)).crop(box),
                _on_ground(Image.open(cand_dir / f"gembug_{coat}_{treatment}_{f}.png")).crop(box)]
        rows.append((f, pair))
    gap, head, lab = 12, 70, 40
    tw = (width - gap) // 2
    tiles = [(f, [t.resize((tw, round(t.height * tw / t.width)), Image.LANCZOS).convert("RGB") for t in pair])
             for f, pair in rows]
    H = head + sum(lab + p[0].height + gap for _f, p in tiles)
    sheet = Image.new("RGB", (width, H), (22, 17, 13))
    d = ImageDraw.Draw(sheet)
    d.text((12, 16), f"RM_Gembug {coat}: left ships now, right brilliant-cut crystal eyes", fill=(242, 200, 130),
           font=_font(30))
    y = head
    for f, pair in tiles:
        for i, (t, name) in enumerate(zip(pair, ("ships now", "brilliant cut"))):
            d.text((i * (tw + gap) + 12, y + 4), f"{f}: {name}", fill=(230, 220, 200), font=_font(26))
            sheet.paste(t, (i * (tw + gap), y + lab))
        y += lab + pair[0].height + gap
    sheet.save(out)
    return out


def coats(out: Path, coats=("Green", "Red", "Yellow")) -> list[Path]:
    """Render the coats and write one shipped-beside-new head image per coat (each under 2000 px)."""
    cand = out / "candidates"
    paths = render_coats(cand, coats)
    for i, c in enumerate(coats):
        paths.append(coat_compare(c, cand, out / f"{30 + 10 * i}_gembug_{c.lower()}_heads.png"))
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
    # column A is the picture before any repaint (Gembug Blue's live picture is his pick since 2026-12-04)
    before = (lambda f: gem_source("Blue", f)) if defname == "RM_Gembug" else (lambda f: Image.open(f"{base}_{f}.png"))
    cols = [("A", before)] + [(s, lambda f, s=s: Image.open(cand_dir / f"{s}_{f}.png")) for s in stems]
    tiles = {}
    for f, box in boxes.items():
        for key, picture in cols:
            im = picture(f).convert("RGBA")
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
    co = sub.add_parser("coats", help="the picked cut on the other coats, and a shipped-beside-new head image of each")
    co.add_argument("--out", required=True)
    co.add_argument("--coat", nargs="*", default=["Green", "Red", "Yellow"], choices=["Green", "Red", "Yellow"])
    a = ap.parse_args(argv)
    if a.cmd == "phone":
        paths = phone(Path(a.out))
    elif a.cmd == "coats":
        paths = coats(Path(a.out), tuple(a.coat))
    else:
        paths = render(Path(a.out), tuple(a.gem), not a.no_mega)
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
