"""The reference of the shared powder edge (RM_PowderEdgeKernel.cs is a line-for-line port of the KERNEL part).

Units are map cells. x runs along the cut, z is up the screen. Every number the C# also holds lives in STYLES and the
constants below it.
"""
import math

M32 = 0xFFFFFFFF


def h32(seed, a, b=0):
    """Integer hash to a uint32 (the same steps in C#, unchecked uint)."""
    x = (seed * 0x9E3779B1) & M32
    x ^= (a * 0x85EBCA6B) & M32
    x = ((x << 13) | (x >> 19)) & M32
    x = (x * 0xC2B2AE35) & M32
    x ^= (b * 0x27D4EB2F) & M32
    x ^= x >> 15
    x = (x * 0x2C1B3C6D) & M32
    x ^= x >> 12
    x = (x * 0x297A2D39) & M32
    x ^= x >> 15
    return x


def h01(seed, a, b=0):
    return h32(seed, a & M32, b & M32) / 4294967296.0


def vnoise(seed, x, y):
    """Smooth value noise in [-1, 1]."""
    xi, yi = math.floor(x), math.floor(y)
    fx, fy = x - xi, y - yi
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = h01(seed, xi, yi)
    b = h01(seed, xi + 1, yi)
    c = h01(seed, xi, yi + 1)
    d = h01(seed, xi + 1, yi + 1)
    return ((a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy) * 2 - 1


SAND, SNOW, ASH = 0, 1, 2
STYLES = {
    SAND: dict(amp=0.095, f0=0.55, drift=0.075, f1=2.3, f2=6.1, tAmp=0.095, tSpace=0.42, tProb=0.60, tUp=0.62, shadow=0.075,
               endDrop=0.6, nook=1.1, bank=0.9),
    SNOW: dict(amp=0.050, f0=0.45, drift=0.040, f1=1.25, f2=2.7, tAmp=0.030, tSpace=0.70, tProb=0.45, tUp=0.75, shadow=0.06,
               endDrop=0.7, nook=1.2, bank=1.0),
    ASH: dict(amp=0.018, f0=0.5, drift=0.012, f1=2.0, f2=7.0, tAmp=0.016, tSpace=0.50, tProb=0.35, tUp=0.5, shadow=0.045,
              endDrop=0.6, nook=0.8, bank=0.5),
}
END_ROUND = 0.30      # cells over which the edge sinks toward an end of the picture
END_CAP = 0.05        # cells the powder runs on past the end of the solid part (the contact shadow thins out over them)
PITCH = 1.0 / 12.0    # cells between two points of the edge of a full-sized thing (closer on a small one)
MAX_COLUMNS = 64

# the edge is scaled to the thing: a thing FULL_WIDTH wide that stands FULL_HEIGHT out of the powder has the edge at full size
FULL_WIDTH = 1.6
FULL_HEIGHT = 0.8
FOOT_WEIGHT = 0.6     # how much the height goes by the width that meets the powder, the rest by the whole width
MIN_WIDE = 0.22       # the least share of the wavelength (a coin has waves too)
FINEST = 0.4          # the least share of PITCH
HEIGHT_LEAST = 0.02   # cells: what is all but under keeps an edge this share of FULL_HEIGHT
BELLY = 0.18          # a small thing's edge is the near side of its round foot: its ends stand this share of its width higher
BELLY_MOST = 0.45     # ... and never more than this share of what stands out of the powder
SLUMP, SLUMP_MOST, SLUMP_F = 0.07, 0.25, 6.0   # a small thing's edge is broken by small slumps: cells high, at most this share of what stands out, how many to a cell
LIVE = 0.62           # how fast the shape drifts with the depth (1 = as in the first build)
# a wall's face: long low waves only
CALM_AMP = 0.16
CALM_F = 0.62
CALM_RISE = 0.18      # cells of climb at which the waves have their full height


def offset(seed, x, phase, churn, style, width=1.0):
    """How far the edge of a full-sized thing stands above (+) or below (-) the level line at x. phase: the cover height
    (the shape drifts as the powder rises and falls). churn: a clock for a body that works in its hole (0 for what
    stands still)."""
    s = STYLES[style]
    p = phase * LIVE
    e = s['amp'] * (0.6 * vnoise(seed, x * s['f1'], p * 1.7 + churn) + 0.4 * vnoise(seed + 1, x * s['f2'], p * 2.9 + churn * 1.6))
    # a broad drift: the wider the thing, the more one side stands above the other
    e += s['drift'] * min(3.0, max(0.6, width)) * vnoise(seed + 8, x * s['f0'], p * 0.9 + churn * 0.3)
    sp = s['tSpace']
    k0 = math.floor(x / sp)
    for k in (k0 - 1, k0, k0 + 1):
        if h01(seed + 2, k) >= s['tProb']:
            continue
        centre = (k + 0.2 + 0.6 * h01(seed + 3, k)) * sp
        width = sp * (0.20 + 0.30 * h01(seed + 4, k))
        d = abs(x - centre) / width
        if d >= 1:
            continue
        sign = 1.0 if h01(seed + 5, k) < s['tUp'] else -1.0
        live = 0.75 + 0.25 * vnoise(seed + 6, k * 1.0, p * 2.0 + churn * 0.7)
        q = 1 - d * d
        e += sign * s['tAmp'] * q * q * (0.55 + 0.45 * h01(seed + 7, k)) * live
    return e


def calm_offset(seed, x, phase, style):
    """The edge along a wall's face: long, low, rounded waves, no tongues. phase: how high the powder has climbed."""
    a = CALM_AMP * STYLES[style]['amp'] / STYLES[SAND]['amp']
    a *= min(1.0, max(0.0, phase) / CALM_RISE)
    p = phase * LIVE
    return a * (0.72 * vnoise(seed, x * CALM_F, p * 1.1) + 0.28 * vnoise(seed + 1, x * CALM_F * 2.3, p * 1.6))


def wide_share(solid_width):
    """The share of the full wavelength for a thing whose picture is solid over solid_width cells."""
    return min(1.0, max(MIN_WIDE, solid_width / FULL_WIDTH))


def high_share(stands):
    """The share of the full height for a thing that stands `stands` cells out of the powder."""
    return min(1.0, max(HEIGHT_LEAST, stands / FULL_HEIGHT))


def columns(width, wide=1.0, most=0):
    n = max(4, min(MAX_COLUMNS, int(math.ceil(width / (PITCH * max(FINEST, wide))))))
    return min(most, n) if most > 0 else n


def build_edge(x_left, x_right, z0, seed, phase, churn, wind, style, opaque=None, continues=False, bowl_cx=0.0, bowl_half=0.0, bowl_rise=0.0,
               continues_left=None, continues_right=None, solid_width=0.0, z_top=0.0, calm=False, most=0):
    """The edge across a picture from x_left to x_right whose level line is z0.
    opaque(x, z) -> bool: is the picture solid there (None: all of it). continues: the picture runs on past both ends
    (a wall in a row), so its ends are no ends. bowl_*: the level line is the near rim of a round hole (a body that
    stands in its hole): it rises by bowl_rise from the hole's middle bowl_cx to its sides bowl_half away.
    solid_width, z_top: how wide the picture is solid anywhere, and its highest solid point: the edge is scaled to them
    (0: a full-sized edge). calm: a wall's face. most: the most columns (0: as many as the shape needs).
    Returns xs, zs (the cut line), thick (0..1: how much powder stands there: it scales the contact shadow)."""
    s = STYLES[style]
    width = x_right - x_left
    wide = 1.0 if calm or solid_width <= 0.0 else wide_share(solid_width)
    high = 1.0 if calm or solid_width <= 0.0 else min(wide, high_share(z_top - z0))
    n = columns(width, wide, most)
    xs = [x_left + width * i / n for i in range(n + 1)]
    base = []
    for x in xs:
        b = z0
        if bowl_half > 0.0:
            q = min(1.0, abs(x - bowl_cx) / bowl_half)
            b += bowl_rise * (1.0 - math.sqrt(1.0 - q * q))
        base.append(b)
    if opaque is None:
        cov = [1] * (n + 1)
    else:
        cov = [1 if (opaque(x, base[i] + 0.03) or opaque(x, base[i] + 0.10)) else 0 for i, x in enumerate(xs)]
    first = next((i for i in range(n + 1) if cov[i]), -1)
    if first < 0:
        return xs, base, [0.0] * (n + 1)
    last = max(i for i in range(n + 1) if cov[i])
    step = width / n
    # where the picture is solid round the level line, taken over FOOT_ROWS rows: as the powder passes a ledge of the
    # picture, nothing of the edge jumps
    left, right, full = x_left, x_right, [1.0] * (n + 1)
    if opaque is not None and not calm:
        left, right, full = foot_of(xs, base, n, opaque)
    cont_l = continues if continues_left is None else continues_left
    cont_r = continues if continues_right is None else continues_right
    # the height goes by what meets the powder (a trunk under wide arms is a narrow thing)
    foots = 1.0 if calm or solid_width <= 0.0 else wide + FOOT_WEIGHT * (min(wide, wide_share(right - left)) - wide)
    high = min(high, foots)
    small = 1.0 - foots
    mid_x = 0.5 * (x_left + x_right)
    half = max(0.5 * (right - left), 1e-6)
    big = 1.0 - min(1.0, small * 2.0)
    belly = min(BELLY * 2.0 * half, BELLY_MOST * max(0.0, z_top - z0)) * (1.0 - big)
    slump = min(SLUMP, SLUMP_MOST * max(0.0, z_top - z0)) * (1.0 - big) * s['amp'] / STYLES[SAND]['amp']
    reach = max(1, int(NOOK_REACH / step + 0.5))
    zs, thick = [], []
    for i in range(n + 1):
        # powder: where the picture is solid, held through small gaps (sand lies between two ribs), fading out past the ends
        if first <= i <= last:
            t = 1.0 if cov[i] else 0.75
        else:
            d = (first - i if i < first else i - last) * step
            t = math.sqrt(1.0 - (d / END_CAP) ** 2) if d < END_CAP else 0.0     # a round end, not a sliver
        thick.append(t)
        if calm:
            zs.append(base[i] + calm_offset(seed, xs[i], phase, style))
            continue
        x = xs[i]
        e = high * offset(seed, mid_x + (x - mid_x) / wide, phase, churn, style, width)
        xn = max(-1.0, min(1.0, (x - 0.5 * (left + right)) / half))
        e += high * s['amp'] * s['bank'] * wind * xn
        e += belly * (xn * xn - 0.35)
        if slump > 0.0:
            e += slump * (1.0 - xn * xn * xn * xn) * vnoise(seed + 9, x * SLUMP_F, phase * LIVE * 1.3 + churn)
        if big > 0.0:
            d_end = max(0.0, min(float('inf') if cont_l else x - left, float('inf') if cont_r else right - x))
            if d_end < END_ROUND:
                q = 1.0 - d_end / END_ROUND
                e -= big * s['amp'] * s['endDrop'] * q * q * (3.0 - 2.0 * q)     # lower round a sharp edge, with no crease
        inside = min(1.0, min(x - left, right - x) / NOOK_IN) if opaque is not None else 0.0
        if inside > 0.0:
            # a nook between two solid parts: the powder heaps there (the narrower the gap, the higher)
            near = wide_gap = w_near = w_wide = 0.0
            for j in range(max(0, i - 4 * reach), min(n, i + 4 * reach) + 1):
                gap = 1.0 - full[j]
                wn = max(0.0, 1.0 - abs(j - i) / (reach + 1.0))
                ww = 1.0 - abs(j - i) / (4.0 * reach + 1.0)
                near += wn * gap
                w_near += wn
                wide_gap += ww * gap
                w_wide += ww
            e += high * s['amp'] * s['nook'] * (near / w_near) * (1.0 - wide_gap / w_wide) * inside
        zs.append(base[i] + e)
    return xs, zs, thick


FOOT_ROWS = 12
FOOT_LOW, FOOT_ROW = -0.18, 0.04     # cells from the level line to the lowest row, and between two rows
NOOK_REACH = 0.12     # cells over which a gap between two solid parts is felt
NOOK_IN = 0.25        # cells from an end of the foot over which the heaping sets in


def foot_of(xs, base, n, opaque):
    """(left end, right end, how solid each column is 0..1) of the picture round the level line: the mean over the rows,
    the middle rows counting most."""
    full = [0.0] * (n + 1)
    left = right = ends = total = 0.0
    for r in range(FOOT_ROWS):
        w = min(r + 1, FOOT_ROWS - r)
        dz = FOOT_LOW + FOOT_ROW * r
        lo = hi = -1
        for i in range(n + 1):
            if opaque(xs[i], base[i] + dz):
                if lo < 0:
                    lo = i
                hi = i
                full[i] += w
        total += w
        if lo >= 0:
            left += w * xs[lo]
            right += w * xs[hi]
            ends += w
    if ends <= 0.0:
        return xs[0], xs[n], [1.0] * (n + 1)
    return left / ends, right / ends, [f / total for f in full]


SHADOW_STEPS = 6
SHADOW_ALPHA = 0.057     # each of the bands; they overlap, so the foot is darkest
# the powder's own edge is grains, not a knife's: the picture thins out over the last cells above the edge
FEATHER = 0.055          # cells (times the thing's share of the full size, never less than FEATHER_LEAST)
FEATHER_LEAST = 0.022
FEATHER_STEPS = 3
# the shade a standing thing lays on the powder at its foot
FOOT = 0.13              # cells below the edge
