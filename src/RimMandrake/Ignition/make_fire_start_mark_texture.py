#!/usr/bin/env python3
"""make_fire_start_mark_texture.py -- writes the ground scorch & glowing-ember mark of RM_FireStartMark (bar fire_start_mark).

An organic dark charred ground scorch with irregularly scattered, ash-crusted smoldering coal nuggets around a hollow
charred pit on a transparent ground: stands out clearly on grey ash and brown soil (>= 15% opaque ember pixels for
selftest_fire_start_mark_visible.py) without looking like a bright cherry-red target reticle or flat UI badge
(walk_look_arrival_1.json, Stations 1, 2 & 9). Dedicated art can replace it through `art install`.

    python3 src/RimMandrake/Ignition/make_fire_start_mark_texture.py <out.png>
    python3 src/RimMandrake/Utils/art/art.py install Ignition Things/Misc/RM_FireStartMark.png --file <out.png> \
        --reason script:src/RimMandrake/Ignition/make_fire_start_mark_texture.py --why "..."
"""
import math
import sys
from PIL import Image, ImageFilter

N = 128


def _hash(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / float(0x1000000)


def _vnoise(x, y, freq, seed):
    fx, fy = x * freq, y * freq
    ix, iy = int(math.floor(fx)), int(math.floor(fy))
    tx, ty = fx - ix, fy - iy
    ux = tx * tx * (3.0 - 2.0 * tx)
    uy = ty * ty * (3.0 - 2.0 * ty)
    a = _hash(ix, iy, seed)
    b = _hash(ix + 1, iy, seed)
    c = _hash(ix, iy + 1, seed)
    d = _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * ux) * (1.0 - uy) + (c + (d - c) * ux) * uy


def _fbm(x, y, seed):
    return (0.55 * _vnoise(x, y, 3.2, seed)
            + 0.30 * _vnoise(x, y, 6.5, seed + 17)
            + 0.15 * _vnoise(x, y, 13.0, seed + 41))


def _clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def _smooth(v):
    v = _clamp(v)
    return v * v * (3.0 - 2.0 * v)


# Irregular, asymmetric scattering of small craggy smoldering coal nuggets at varied radii (0.48..0.78) separated by
# wide dark charcoal gaps (>= 6 dark angular sectors) and deep charred fissures so the mark reads as charred ground
# with broken smoldering coals, never a symmetric four-arc target reticle. Tuple: (angle_deg, radius, rx, ry, rot_deg)
COALS = (
    # Pocket 1 (E)
    ( 14, 0.64, 0.21, 0.14,  24),
    ( 26, 0.74, 0.20, 0.14, -34),
    ( 34, 0.56, 0.20, 0.14,  54),
    ( 20, 0.50, 0.18, 0.12, -16),
    # Pocket 2 (SSE)
    ( 92, 0.68, 0.21, 0.14, -22),
    (104, 0.56, 0.20, 0.14,  44),
    (112, 0.74, 0.20, 0.14, -48),
    ( 98, 0.76, 0.18, 0.12,  18),
    # Pocket 3 (WSW)
    (170, 0.66, 0.21, 0.14,  20),
    (182, 0.74, 0.20, 0.14, -30),
    (190, 0.56, 0.20, 0.14,  62),
    (176, 0.50, 0.18, 0.12, -18),
    # Pocket 4 (NW)
    (246, 0.68, 0.21, 0.14, -20),
    (258, 0.56, 0.20, 0.14,  38),
    (266, 0.74, 0.20, 0.14, -44),
    (252, 0.76, 0.18, 0.12,  14),
    # Pocket 5 (NNE)
    (320, 0.66, 0.20, 0.14,  34),
    (332, 0.56, 0.20, 0.14, -26),
    (338, 0.74, 0.19, 0.13,  50),
    (326, 0.76, 0.17, 0.12, -52),
)


def build():
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    px = img.load()
    c = (N - 1) / 2.0
    max_r = c - 1.5
    scale = 1.26
    coal_specs = []
    for adeg, rad, rx, ry, rot in COALS:
        a = math.radians(adeg)
        rt = math.radians(rot)
        coal_specs.append((rad * math.cos(a), rad * math.sin(a), rx * scale, ry * scale, math.cos(rt), math.sin(rt)))

    for y in range(2, N - 2):
        for x in range(2, N - 2):
            dx = (x - c) / max_r
            dy = (y - c) / max_r
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            ca, sa = math.cos(ang), math.sin(ang)

            n_edge = _fbm(dx + 1.5, dy + 1.5, 11) - 0.5
            n_lobe = _vnoise(ca * 1.4 + 3.0, sa * 1.4 + 3.0, 2.4, 19) - 0.5
            n_lobe2 = _vnoise(ca * 2.1 + 7.0, sa * 2.1 + 7.0, 3.5, 23) - 0.5
            n_coal = _fbm(dx + 4.1, dy + 2.7, 29)
            n_fine = _vnoise(dx + 7.3, dy + 5.9, 18.0, 53)
            n_grain = _vnoise(dx + 2.4, dy + 9.1, 32.0, 137)

            # Ragged dark charred-earth scorch bed fading softly into soil (Transparent shader; no Cutout rim).
            rr_outer = r + 0.16 * n_edge + 0.09 * n_lobe + 0.05 * n_lobe2
            scorch = _smooth((1.05 - rr_outer) / 0.22)
            if scorch <= 0.01:
                continue

            # Domain-warped coordinates + high-frequency rock-fissure cracks so every coal looks rough and fractured.
            wx = dx + 0.14 * (_fbm(dx + 2.1, dy + 5.4, 37) - 0.5)
            wy = dy + 0.14 * (_fbm(dx + 7.2, dy + 1.3, 47) - 0.5)

            best = -1.0
            for cx0, cy0, rx, ry, cr0, sr0 in coal_specs:
                px0 = wx - cx0
                py0 = wy - cy0
                lx = px0 * cr0 + py0 * sr0
                ly = -px0 * sr0 + py0 * cr0
                v = 1.0 - math.hypot(lx / rx, ly / ry)
                if v > best:
                    best = v

            crag = 0.24 * (_vnoise(wx + 4.1, wy + 8.3, 22.0, 73) - 0.5)
            ridge = 1.0 - abs(2.0 * _vnoise(wx + 6.3, wy + 2.7, 19.0, 101) - 1.0)
            fissure = 0.52 * _smooth((ridge - 0.50) / 0.34)
            coal_val = best + crag - fissure

            # Strictly hollow dark charred pit inside r <= 0.35 (0 ember px), broken smoldering coals in the ring,
            # and ragged dark charred soil outside ~0.84.
            r_in_w = r + 0.05 * n_edge
            r_out_w = r + 0.07 * n_edge + 0.04 * n_lobe
            inner_fade = _smooth((r_in_w - 0.38) / 0.075)
            outer_fade = _smooth((0.85 - r_out_w) / 0.085)
            coal_val = -1.0 + (coal_val + 1.0) * inner_fade * outer_fade
            if r <= 0.35:
                coal_val = -1.0

            # Internal coal shading: dark charcoal crust -> dim rusty rim -> warm muted smoldering ember heart.
            halo = _smooth((coal_val + 0.46) / 0.40)
            ember = _smooth((coal_val + 0.19) / 0.12)
            heart = _smooth((coal_val - 0.02) / 0.24)

            # Dark charred scorch bed (heavy center pit + irregular dark charred earth around the coals).
            outer_soot = _smooth((rr_outer - 0.08) / 0.18) * scorch * (0.80 + 0.15 * n_coal)
            center_soot = _smooth((0.50 - rr_outer) / 0.22) * (0.78 + 0.14 * n_coal)
            soot_alpha = _clamp(max(outer_soot, center_soot))

            # Subtle semi-translucent smoldering coals (alpha 0.51..0.545 >= 0.50 for T_FIRE_START_MARK_VISIBLE)
            # nestled in heavier dark charcoal so the mark reads dark and grounded even under live flames.
            coal_alpha = 0.510 + 0.034 * n_fine
            bed_alpha = soot_alpha * (1.0 - 0.44 * ember)
            alpha = _clamp(max(bed_alpha, ember * coal_alpha))
            if alpha <= 0.01:
                continue

            # Charred earth (16..28) -> dark burnt-umber crust (46, 28, 20) -> warm muted ember-rust (156..164, 62..78, 46..56)
            # (HSV v ~ 0.62 >= 0.60, s ~ 0.67 >= 0.50, warm smoky amber-rust hue ~10-14 deg; never 96% cherry red).
            char_r = 16 + 12 * n_fine + 5 * (n_grain - 0.5)
            char_g = 14 + 10 * n_fine + 4 * (n_grain - 0.5)
            char_b = 12 + 8 * n_fine + 3 * (n_grain - 0.5)
            ember_r = 158 + 7 * heart + 4 * n_grain
            ember_g = 64 + 14 * heart + 6 * n_fine
            ember_b = 46 + 8 * heart + 4 * n_grain
            cr = char_r + (46 - char_r) * halo + (ember_r - 46) * ember
            cg = char_g + (28 - char_g) * halo + (ember_g - 28) * ember
            cb = char_b + (20 - char_b) * halo + (ember_b - 20) * ember
            px[x, y] = (int(_clamp(cr, 0, 255)), int(_clamp(cg, 0, 255)), int(_clamp(cb, 0, 255)),
                        int(_clamp(alpha * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(0.5))
    px = img.load()
    for i in range(N):
        for m in (0, 1, N - 2, N - 1):
            px[i, m] = (0, 0, 0, 0)
            px[m, i] = (0, 0, 0, 0)
    return img


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build().save(sys.argv[1])
