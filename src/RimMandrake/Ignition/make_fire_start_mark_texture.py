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

            # Irregular charred ash/soot ground scorch fading smoothly into soil
            rr = r + 0.18 * n_edge
            scorch = _smooth((0.86 - rr) / 0.24)
            if scorch <= 0.01:
                continue

            # Organic dark charred ground bed with fractured smoldering coal fissures (r ~ 0.36..0.64):
            # broken into irregular ember patches by FBM cracks so it reads as charred earth and glowing coals
            # rather than a continuous stuck-on orange-red target ring around live flames (walk_look_arrival_1, St 2).
            ring_dist = abs(rr - 0.55)
            ring_band = _smooth(1.0 - ring_dist / 0.27)
            # Strong angular/organic charcoal breaks so the scorch has dark soot gaps between glowing coal cracks
            cracks = 0.44 + 0.56 * _smooth((n_coal - 0.18) / 0.34)
            inner_fade = _smooth((rr - 0.26) / 0.14)
            flecks = _smooth((0.84 - rr) / 0.18) * inner_fade * _smooth((n_fine - 0.54) / 0.22) * 0.90

            ember = _clamp(max(ring_band * cracks * inner_fade, flecks))
            # Dark charred soot ground beneath the coals, fading smoothly into soil at outer edge and center
            center_soot = _smooth((0.86 - rr) / 0.26) * (0.34 + 0.22 * n_coal)
            alpha = _clamp(max(center_soot * scorch, ember * 0.86))
            if alpha <= 0.01:
                continue

            # Deep charred charcoal soot (28, 22, 19) warming into smoldering ember-coal (214, 94, 22)
            cr = 28 + (214 - 28) * ember
            cg = 22 + (94 - 22) * ember
            cb = 19 + (22 - 19) * ember
            px[x, y] = (int(_clamp(cr, 0, 255)), int(_clamp(cg, 0, 255)), int(_clamp(cb, 0, 255)),
                        int(_clamp(alpha * 255, 0, 255)))

    img = img.filter(ImageFilter.GaussianBlur(0.65))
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
