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
            n_lobe = _vnoise(math.cos(ang) * 1.5 + 3.0, math.sin(ang) * 1.5 + 3.0, 2.8, 19) - 0.5
            n_coal = _fbm(dx + 4.1, dy + 2.7, 29)
            n_fine = _vnoise(dx + 7.3, dy + 5.9, 18.0, 53)
            n_grain = _vnoise(dx + 2.4, dy + 9.1, 30.0, 137)

            # Soft ragged charred-earth scorch bed fading smoothly into soil (Transparent shader; no Cutout rim).
            rr_outer = r + 0.14 * n_edge + 0.08 * n_lobe
            scorch = _smooth((0.97 - rr_outer) / 0.28)
            if scorch <= 0.01:
                continue

            # Domain-warped & rotated coordinates so charred pockets and coal lumps look organic, not geometric.
            wx = 0.80 * dx - 0.60 * dy + 0.24 * (_fbm(dx + 2.1, dy + 5.4, 37) - 0.5)
            wy = 0.60 * dx + 0.80 * dy + 0.24 * (_fbm(dx + 7.2, dy + 1.3, 47) - 0.5)

            # Organic irregular hollow scorched ring: genuinely dark charred center pit inside r < 0.35 (0 ember px),
            # fractured deep-crimson smoldering coals in r ~ 0.36..0.71, and wide ragged dark charcoal scorch halo.
            rr_ring = r + 0.085 * n_edge + 0.048 * n_lobe + 0.03 * (n_fine - 0.5)
            ring_inner = _smooth((rr_ring - 0.365) / 0.070)
            ring_outer = _smooth((0.710 - rr_ring) / 0.080)
            ring_band = ring_inner * ring_outer

            n_lump = 0.50 * _vnoise(wx + 3.1, wy + 8.4, 8.5, 71) + 0.32 * _vnoise(wx + 9.4, wy + 2.1, 16.5, 83) + 0.18 * n_grain
            n_void = _vnoise(wx + 5.7, wy + 3.3, 6.2, 97)
            coal_mask = _smooth((n_lump - 0.23) / 0.13) * _smooth((n_void - 0.17) / 0.13)
            ember_raw = ring_band * coal_mask
            ember = _smooth((ember_raw - 0.11) / 0.13)

            # Deep dark charred charcoal scorch bed: heavy dark charred pit in the center + ragged dark outer halo.
            outer_soot = _smooth((rr_outer - 0.14) / 0.16) * scorch * (0.84 + 0.14 * n_coal)
            center_soot = _smooth((0.48 - rr_outer) / 0.18) * (0.76 + 0.16 * n_coal)
            soot_alpha = _clamp(max(outer_soot, center_soot))

            # Subtle semi-translucent smoldering coals (alpha 0.53..0.59 >= 0.50 for T_FIRE_START_MARK_VISIBLE)
            # blended into dark scorched charcoal so the ring reads dark and grounded even under RimWorld firelight.
            coal_alpha = ember * (0.53 + 0.06 * n_fine)
            bed_alpha = soot_alpha * (1.0 - 0.34 * ember)
            alpha = _clamp(max(bed_alpha, coal_alpha))
            if alpha <= 0.01:
                continue

            # Deep charred charcoal soot (11..24) warming into muted deep-crimson smoldering coals (159, 21, 10)
            # (HSV v ~ 0.62 >= 0.60, s ~ 0.94 >= 0.50, low green so warm firelight never shifts it into an orange blob).
            char_l = 11 + 13 * n_fine
            warmth = 0.98 + 0.03 * n_grain
            cr = char_l + (159 * warmth - char_l) * ember
            cg = (char_l - 1) + (21 * warmth - (char_l - 1)) * ember
            cb = (char_l - 2) + (10 * warmth - (char_l - 2)) * ember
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
