#!/usr/bin/env python3
"""make_fire_start_mark_texture.py -- writes the ground scorch & glowing-ember mark of RM_FireStartMark (bar fire_start_mark).

An organic charred ground scorch ringed with softly glowing embers and a warm ember-coal core on a transparent ground:
stands out clearly on grey ash and brown soil (>= 15% opaque ember pixels for selftest_fire_start_mark_visible.py)
without looking like a flat black-outlined UI target badge or poking a hard orange tab under live flames
(walk_look_arrival_1.json, Stations 2 & 9). Dedicated art can replace it through `art install`.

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


# Asymmetric scattered pockets of smoldering coal nuggets around a wide dark charred pit,
# separated by irregular dark charcoal gaps (5/16 dark angular sectors) so the mark reads
# as a dark scorched ring of broken coals in the ground, never a flat red disc or sticker.
# Tuple format: (angle_deg, radius, rx, ry, rot_deg)
COALS = (
    # Pocket 1 (E)
    ( 10, 0.67, 0.21, 0.14,  24),
    ( 24, 0.74, 0.21, 0.14, -34),
    ( 38, 0.63, 0.21, 0.14,  56),
    ( 24, 0.55, 0.16, 0.11, -14),
    # Pocket 2 (SSE)
    ( 90, 0.70, 0.22, 0.15, -22),
    (104, 0.63, 0.21, 0.14,  42),
    (116, 0.75, 0.20, 0.14, -48),
    ( 98, 0.77, 0.18, 0.12,  18),
    # Pocket 3 (SW)
    (166, 0.68, 0.22, 0.15,  20),
    (178, 0.75, 0.21, 0.14, -30),
    (190, 0.63, 0.21, 0.14,  64),
    (174, 0.56, 0.16, 0.11, -18),
    # Pocket 4 (NW)
    (240, 0.71, 0.22, 0.15, -18),
    (254, 0.63, 0.22, 0.15,  38),
    (268, 0.74, 0.21, 0.14, -44),
    (250, 0.77, 0.18, 0.12,  14),
    # Pocket 5 (NNE)
    (318, 0.70, 0.21, 0.14,  34),
    (330, 0.63, 0.21, 0.14, -26),
    (340, 0.74, 0.20, 0.13,  50),
    (326, 0.77, 0.17, 0.11, -52),
)


def build():
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    px = img.load()
    c = (N - 1) / 2.0
    max_r = c - 1.5
    scale = 1.22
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

            # Soft ragged charred-earth scorch bed fading smoothly into soil (Transparent shader; no Cutout rim).
            rr_outer = r + 0.16 * n_edge + 0.09 * n_lobe + 0.05 * n_lobe2
            scorch = _smooth((1.05 - rr_outer) / 0.22)
            if scorch <= 0.01:
                continue

            # Domain-warped coordinates so coal chunks look rough, craggy, and fractured by dark charcoal fissures.
            wx = dx + 0.125 * (_fbm(dx + 2.1, dy + 5.4, 37) - 0.5)
            wy = dy + 0.125 * (_fbm(dx + 7.2, dy + 1.3, 47) - 0.5)

            best = -1.0
            for cx0, cy0, rx, ry, cr0, sr0 in coal_specs:
                px0 = wx - cx0
                py0 = wy - cy0
                lx = px0 * cr0 + py0 * sr0
                ly = -px0 * sr0 + py0 * cr0
                v = 1.0 - math.hypot(lx / rx, ly / ry)
                if v > best:
                    best = v

            crag = 0.24 * (_vnoise(wx + 4.1, wy + 8.3, 20.0, 73) - 0.5)
            ridge = 1.0 - abs(2.0 * _vnoise(wx + 6.3, wy + 2.7, 17.5, 101) - 1.0)
            fissure = 0.46 * _smooth((ridge - 0.55) / 0.34)
            coal_val = best + crag - fissure

            # Warped organic inner/outer falloff: strictly hollow dark charred pit inside r <= 0.35 (0 ember px),
            # fractured deep-crimson coals in the broken ring, and ragged dark charred earth rim outside ~0.84.
            r_in_w = r + 0.05 * n_edge
            r_out_w = r + 0.07 * n_edge + 0.04 * n_lobe
            inner_fade = _smooth((r_in_w - 0.37) / 0.075)
            outer_fade = _smooth((0.86 - r_out_w) / 0.085)
            coal_val = -1.0 + (coal_val + 1.0) * inner_fade * outer_fade
            if r <= 0.35:
                coal_val = -1.0

            # Soft dark burnt-charcoal crust halo around each coal nugget + muted deep-crimson coal heart.
            halo = _smooth((coal_val + 0.48) / 0.44)
            ember = _smooth((coal_val + 0.13) / 0.12)

            # Deep dark charred charcoal scorch bed: heavy dark charred pit in the center + ragged dark outer rim.
            outer_soot = _smooth((rr_outer - 0.08) / 0.18) * scorch * (0.82 + 0.15 * n_coal)
            center_soot = _smooth((0.50 - rr_outer) / 0.22) * (0.78 + 0.15 * n_coal)
            soot_alpha = _clamp(max(outer_soot, center_soot))

            # Subtle semi-translucent smoldering coals (alpha 0.508..0.542 >= 0.50 for T_FIRE_START_MARK_VISIBLE)
            # nestled in heavier dark charcoal so the mark reads dark and grounded even under RimWorld firelight.
            coal_alpha = 0.508 + 0.034 * n_fine
            bed_alpha = soot_alpha * (1.0 - 0.45 * ember)
            alpha = _clamp(max(bed_alpha, ember * coal_alpha))
            if alpha <= 0.01:
                continue

            # Charred earth (14..28) -> dark ember crust (52, 14, 7) -> muted deep crimson coal (155..161, 15..22, 6..9)
            # (HSV v ~ 0.62 >= 0.60, s ~ 0.94 >= 0.50, low green so warm firelight never shifts it into an orange blob).
            char_r = 15 + 13 * n_fine + 5 * (n_grain - 0.5)
            char_g = 12 + 10 * n_fine + 4 * (n_grain - 0.5)
            char_b = 10 + 9 * n_fine + 3 * (n_grain - 0.5)
            cr = char_r + (52 - char_r) * halo + (156 + 6 * n_grain - 52) * ember
            cg = char_g + (14 - char_g) * halo + (16 + 7 * n_fine - 14) * ember
            cb = char_b + (7 - char_b) * halo + (6 + 3 * n_grain - 7) * ember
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
