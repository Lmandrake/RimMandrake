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
            n_edge = _fbm(dx + 1.5, dy + 1.5, 11) - 0.5
            n_coal = _fbm(dx + 4.1, dy + 2.7, 29)
            n_fine = _vnoise(dx + 7.3, dy + 5.9, 14.0, 53)

            # Irregular outer charred charcoal scorch bed fading smoothly into soil (r ~ 0.56..0.95):
            # strong dark soot around the outside clearly darkens the soil past the base of a live flame.
            rr_outer = r + 0.08 * n_edge
            scorch = _smooth((0.95 - rr_outer) / 0.24)
            if scorch <= 0.01:
                continue

            # Organic fractured smoldering-coal ring tucked cleanly inside the dark charcoal scorch bed
            # (r ~ 0.26..0.64): multi-scale charcoal fissures break the coals into natural glowing chunks
            # rather than a flat geometric bullseye or ragged bright-orange spikes poking past the soot halo.
            rr_ring = r + 0.055 * n_edge
            ring_inner = _smooth((rr_ring - 0.24) / 0.08)
            ring_outer = _smooth((0.66 - rr_ring) / 0.08)
            ring_band = ring_inner * ring_outer
            n_chunk = _vnoise(dx + 3.1, dy + 8.4, 10.5, 71)
            n_crackle = abs(_vnoise(dx + 6.2, dy + 1.9, 13.0, 97) - 0.5) * 2.0
            # Dark charcoal chunks and cracks cut organically through the coal bed
            coal_texture = _smooth((n_chunk - 0.20) / 0.24) * (0.35 + 0.65 * _smooth((n_crackle - 0.06) / 0.20))
            coal_boost = _smooth((n_coal - 0.24) / 0.22)
            ember_raw = ring_band * _clamp(0.75 * coal_texture + 0.45 * coal_boost)
            # Softly shape coals while keeping crisp dark-charcoal contrast between chunks
            ember = _smooth((ember_raw - 0.11) / 0.30)
            # Subtle warmth variation across coals without exceeding muted deep-coal crimson
            warmth = 0.94 + 0.06 * n_fine

            # Strong dark charred charcoal ground ring outside and beneath the coals, softer dark ash inside the hollow core
            outer_soot_band = _smooth((rr_outer - 0.26) / 0.16) * scorch * (0.76 + 0.16 * n_coal)
            center_soot = _smooth((0.46 - rr_outer) / 0.20) * (0.50 + 0.16 * n_coal)
            soot_alpha = _clamp(max(outer_soot_band, center_soot))
            alpha = _clamp(max(soot_alpha, ember * 0.94))
            if alpha <= 0.01:
                continue

            # Deep charred charcoal soot (16, 14, 13) warming into deep smoldering dark-crimson coals (164, 34, 13)
            # (HSV v ~ 0.64 >= 0.60, s ~ 0.92 >= 0.50, hue ~ 8 deg; dark enough to stay coal-red under firelight).
            cr = 16 + (164 * warmth - 16) * ember
            cg = 14 + (34 * warmth - 14) * ember
            cb = 13 + (13 * warmth - 13) * ember
            px[x, y] = (int(_clamp(cr, 0, 255)), int(_clamp(cg, 0, 255)), int(_clamp(cb, 0, 255)),
                        int(_clamp(alpha * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(0.55))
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
