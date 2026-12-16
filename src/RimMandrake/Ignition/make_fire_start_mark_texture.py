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


def build():
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    px = img.load()
    c = (N - 1) / 2.0
    max_r = c - 3.0
    for y in range(2, N - 2):
        for x in range(2, N - 2):
            dx = (x - c) / max_r
            dy = (y - c) / max_r
            r = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            n_edge = _fbm(dx + 1.5, dy + 1.5, 11) - 0.5
            n_lobe = _vnoise(math.cos(ang) * 1.3 + 3.0, math.sin(ang) * 1.3 + 3.0, 2.4, 19) - 0.5
            n_coal = _fbm(dx + 4.1, dy + 2.7, 29)
            n_fine = _vnoise(dx + 7.3, dy + 5.9, 16.0, 53)

            # Soft ragged charred-earth scorch bed fading smoothly into soil (Transparent shader; no Cutout rim).
            rr_outer = r + 0.13 * n_edge + 0.07 * n_lobe
            scorch = _smooth((0.97 - rr_outer) / 0.28)
            if scorch <= 0.01:
                continue

            # Domain-warped & rotated coordinates so charcoal fissures look organic rather than grid-aligned.
            wx = 0.80 * dx - 0.60 * dy + 0.22 * (_fbm(dx + 2.1, dy + 5.4, 37) - 0.5)
            wy = 0.60 * dx + 0.80 * dy + 0.22 * (_fbm(dx + 7.2, dy + 1.3, 47) - 0.5)

            # Organic fractured smoldering-coal ring in r ~ 0.23..0.69: dark charcoal fissures split the coals
            # into irregular smoldering chunks embedded in scorched earth rather than a solid flat red disc.
            rr_ring = r + 0.052 * n_edge + 0.022 * n_lobe
            ring_inner = _smooth((rr_ring - 0.23) / 0.036)
            ring_outer = _smooth((0.69 - rr_ring) / 0.036)
            ring_band = ring_inner * ring_outer

            n_chunk = _vnoise(wx + 3.1, wy + 8.4, 7.2, 71)
            n_chunk2 = _vnoise(wx + 9.4, wy + 2.1, 13.5, 83)
            n_crack_a = abs(_vnoise(wx + 6.2, wy + 1.9, 5.4, 97) - 0.5) * 2.0
            n_crack_b = abs(_vnoise(wx + 1.3, wy + 7.8, 9.0, 113) - 0.5) * 2.0
            crack_gap = _smooth((n_crack_a - 0.075) / 0.04) * (0.12 + 0.88 * _smooth((n_crack_b - 0.05) / 0.045))
            chunk_val = 0.58 * n_chunk + 0.42 * n_chunk2
            coal_islands = _smooth((chunk_val - 0.14) / 0.07)
            ember_raw = ring_band * coal_islands * crack_gap
            ember = _smooth((ember_raw - 0.08) / 0.07)

            # Dark charred charcoal scorch bed: soft soot halo around & between coals, hollow scorched center.
            outer_soot = _smooth((rr_outer - 0.22) / 0.16) * scorch * (0.78 + 0.18 * n_coal)
            center_soot = _smooth((0.40 - rr_outer) / 0.20) * (0.32 + 0.16 * n_coal)
            soot_alpha = _clamp(max(outer_soot, center_soot))

            # Semi-translucent coals (alpha 0.58..0.69 >= 0.50 for T_FIRE_START_MARK_VISIBLE) blend naturally over
            # dark scorched earth under Transparent shader instead of painting a flat opaque red badge.
            coal_alpha = ember * (0.58 + 0.11 * n_fine)
            bed_alpha = soot_alpha * (1.0 - 0.48 * ember)
            alpha = _clamp(max(bed_alpha, coal_alpha))
            if alpha <= 0.01:
                continue

            # Deep charred charcoal soot (14, 12, 11) warming into muted smoldering ember coals (162, 40, 11)
            # (HSV v ~ 0.63 >= 0.60, s ~ 0.93 >= 0.50, hue ~ 10 deg; stays dark coal-crimson under firelight).
            char_l = 12 + 15 * n_fine
            warmth = 0.97 + 0.03 * n_fine
            cr = char_l + (164 * warmth - char_l) * ember
            cg = (char_l - 1) + (40 * warmth - (char_l - 1)) * ember
            cb = (char_l - 2) + (11 * warmth - (char_l - 2)) * ember
            px[x, y] = (int(_clamp(cr, 0, 255)), int(_clamp(cg, 0, 255)), int(_clamp(cb, 0, 255)),
                        int(_clamp(alpha * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(0.45))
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
