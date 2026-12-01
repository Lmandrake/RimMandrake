"""Paint profiles for the offline fountain raster. Positions and lifetimes come from jet.geometry."""
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw


@dataclass(frozen=True)
class Pigment:
    shadow: tuple
    body: tuple
    glint: tuple
    deep: tuple
    rim: tuple
    opacity: float
    diffuse: float


PIGMENTS = {
    "water": Pigment((54, 85, 97), (145, 190, 204), (245, 252, 250),
                     (36, 65, 78), (139, 181, 189), 0.65, 0.25),
    "chemfuel": Pigment((87, 46, 19), (184, 112, 48), (255, 231, 179),
                        (66, 40, 21), (176, 113, 51), 0.57, 0.27),
    "mucus": Pigment((57, 60, 31), (133, 139, 74), (217, 220, 164),
                     (51, 57, 31), (141, 151, 83), 0.88, 0.58),
    "tar": Pigment((12, 12, 12), (50, 47, 42), (191, 180, 161),
                   (11, 12, 12), (68, 62, 53), 0.98, 0.14),
    "ice": Pigment((62, 94, 112), (158, 193, 205), (244, 251, 249),
                   (111, 151, 170), (212, 227, 223), 0.98, 0.48),
}
MIST = Pigment((124, 151, 161), (194, 213, 219), (251, 254, 250),
               (124, 151, 161), (194, 213, 219), 0.66, 0.61)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def mix(a, b, amount):
    amount = np.clip(amount, 0, 1)[..., None]
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return a + (b - a) * amount


def glaze(img, origin, rgb, alpha):
    rgba = np.empty((*alpha.shape, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(rgb, 0, 255)
    rgba[..., 3] = np.clip(alpha * 255, 0, 255) + 0.001
    layer = Image.fromarray(rgba)
    img.paste(layer, origin, layer)


def surface(img, design, pigment, state, mask, lum, pad, scale):
    """Glaze the existing pool mask. The wet art supplies variations in the reflected light."""
    H, W = mask.shape
    x, y = np.arange(W, dtype=np.float32)[None, :], np.arange(H, dtype=np.float32)[:, None]
    pools = [design.water]
    if design.bowl:
        pools.append(design.bowl)
    if design.spring:
        sx, sy, sr = design.spring
        pools.append((sx, sy, sr + 3, sr * 0.6 + 2))
    radii = [np.hypot((x - cx) / a, (y - cy) / b) for cx, cy, a, b in pools]
    band = np.minimum.reduce(radii)
    depth = 0.13 + 0.56 * ease((band - 0.2) / 0.82) + 0.19 * ease((band - 0.81) / 0.16)
    # Let the upper-left stone and the near shallows catch the light differently.
    light_side = 0.91 + 0.09 * np.sin(x * 0.031 + y * 0.018)
    still = state["frozen"]
    phase = 0 if still else 2 * np.pi * state["t"] / state["P"]
    reflected = (lum - 0.53) * (0.50 if pigment.diffuse > 0.3 else 0.62)
    grain = np.sin(x * 0.31 + y * 0.59 + phase * 4) * np.sin(x * 0.101 - y * 0.22 - phase * 3)
    streak = np.sin(y * 0.58 + 0.86 * np.sin(x * 0.12 + y * 0.18) + phase * 4)
    roughness = 0.043 * grain + 0.038 * streak
    rgb = mix(pigment.deep, pigment.rim, depth * light_side + reflected + roughness)
    if state["burning"]:
        ember = ease(0.79 * np.sin(x * 0.084 + phase * 2) * np.sin(y * 0.16 - x * 0.05 - phase))
        glow = (218, 111, 44) if pigment is PIGMENTS["chemfuel"] else (149, 62, 22)
        rgb = mix(rgb, glow, 0.25 * ember)
    alpha = mask * (0.92 + 0.08 * ease((pigment.opacity - 0.59) / 0.4) - 0.09 * ease((band - 0.7) / 0.32))
    if still:
        # A level, clouded sheet with a frost band and broad, quiet internal facets.
        cloud = np.sin(x * 0.034 + y * 0.061) * np.cos(x * 0.087 - y * 0.018)
        frost = 0.33 + 0.49 * ease((band - 0.70) / 0.30)
        facet = 0.075 * np.sin(x * 0.071 + y * 0.138 + 0.7 * np.sin(y * 0.17))
        rgb = mix((102, 140, 158), (226, 236, 231), frost + cloud * 0.14 + facet)
        glaze_grain = 0.016 * grain + 0.028 * ease(np.cos(y * 1.64 + 0.9 * np.sin(x * 0.054)))
        rgb = mix(rgb, (240, 247, 246), glaze_grain)
        alpha = mask * 0.98
    layer = np.dstack((np.clip(rgb, 0, 255), alpha * 255)).astype(np.uint8)
    layer = Image.fromarray(layer).resize((W * scale, H * scale), Image.Resampling.BILINEAR)
    img.paste(layer, (pad[0] * scale, pad[1] * scale), layer)


def bounds(img, x0, y0, x1, y1):
    """Clip a patch before making its pixel grid."""
    return (max(0, int(np.floor(x0))), max(0, int(np.floor(y0))),
            min(img.width, int(np.ceil(x1))), min(img.height, int(np.ceil(y1))))


def ribbon(img, pts, widths, pigment, sheet, seconds, scale, opacity=None, outlet=False):
    """Shade in ribbon space, choosing the closest segment once at each pixel."""
    if len(pts) < 2:
        return
    pts = np.asarray(pts, dtype=np.float64) * scale
    widths = np.asarray(widths, dtype=np.float32) * (scale / 2)
    left, top, right, bottom = bounds(img, *(pts.min(axis=0) - widths.max() - 1),
                                      *(pts.max(axis=0) + widths.max() + 1))
    if left >= right or top >= bottom:
        return
    shape = (bottom - top, right - left)
    best = np.full(shape, np.inf, dtype=np.float32)
    cross = np.zeros(shape, dtype=np.float32)
    along = np.zeros(shape, dtype=np.float32)
    reach = np.zeros(shape, dtype=np.float32)
    fade = np.ones(shape, dtype=np.float32) if opacity is not None else 1.0
    distance = 0.
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(pts[:-1], pts[1:])):
        dx, dy = x1 - x0, y1 - y0
        length = float(np.hypot(dx, dy))
        if length < 1e-5:
            continue
        r0, r1 = widths[i:i+2]
        pad = max(r0, r1) + 1
        lx, ty, rx, by = bounds(img, min(x0, x1) - pad, min(y0, y1) - pad,
                                 max(x0, x1) + pad, max(y0, y1) + pad)
        sl = np.s_[ty-top:by-top, lx-left:rx-left]
        x = np.arange(lx, rx, dtype=np.float32)[None, :] + 0.5 - x0
        y = np.arange(ty, by, dtype=np.float32)[:, None] + 0.5 - y0
        u = (dx * x + dy * y) / length ** 2
        v = (dx * y - dy * x) / length
        seg = np.clip(u, 0, 1)
        gap = (u - seg) * length
        d2 = v * v + gap * gap
        near = d2 < best[sl]
        radius = np.maximum(r0 + (r1 - r0) * seg, 0.05)
        best[sl][near] = d2[near]
        cross[sl][near] = (v / radius)[near]
        along[sl][near] = (distance + seg * length)[near]
        reach[sl][near] = (gap / radius)[near]
        if opacity is not None:
            fade[sl][near] = (opacity[i] + (opacity[i+1] - opacity[i]) * seg)[near]
        distance += length

    # Paint turbulence and reflections in the same pass as the volume. Only the glaze changes width.
    z = along / scale
    brush = z - seconds * 94
    drift = np.sin(brush * 0.18 + 0.9 * np.sin(brush * 0.069)) * 0.66 + np.sin(brush * 0.41 + z * 0.08) * 0.34
    ragged = 0.86 + 0.11 * np.sin(brush * 0.36 + cross * 3.5) + 0.07 * drift
    form = np.hypot(cross, reach)
    edge = ease((ragged - form) / (0.52 if sheet else 0.42))
    caps = 1 - ease(np.abs(reach) / 0.26)
    light = -0.30 + 0.18 * drift
    if sheet:
        # Neighboring filaments pick up different amounts of light. The water between them stays thin.
        lane_a = np.exp(-((cross - light) / 0.20) ** 2)
        lane_b = np.exp(-((cross - 0.47 - 0.11 * drift) / 0.14) ** 2)
        lane_c = np.exp(-((cross + 0.70 + 0.09 * drift) / 0.12) ** 2)
        ripple = ease(0.60 + 0.46 * np.sin(brush * 0.58 + cross * 7 + drift * 2))
        gleam = lane_a * (0.47 + 0.53 * ripple) + lane_b * (0.11 + 0.75 * (1 - ripple)) + lane_c * 0.58
        film = 0.64 + 0.20 * drift + 0.32 * gleam
        if pigment.opacity > 0.75:
            film = 0.89 + 0.11 * drift + 0.05 * gleam
    else:
        gleam = np.exp(-((cross - light) / (0.17 + pigment.diffuse * 0.5)) ** 2) * (0.68 + 0.32 * drift)
        film = 0.90 + 0.1 * drift + 0.12 * gleam
    cloud = pigment.diffuse * (0.50 + 0.32 * np.sin(brush * 0.25 + cross * 4.8 + drift)
                               + 0.14 * np.sin(brush * 0.51 - cross * 7.0))
    body = mix(pigment.shadow, pigment.body, 0.28 + 0.32 * ease(1 - np.abs(cross + 0.37)) + cloud)
    rgb = mix(body, pigment.glint, gleam * (0.91 - pigment.diffuse * 0.40))
    if outlet:
        gloss = (0.30 + 0.26 * drift) * np.exp(-((abs(cross) - 0.57) / 0.21) ** 2)
        rgb = mix(rgb, pigment.glint, gloss)
        film = np.maximum(film, 0.88 + 0.16 * drift)
    alpha = pigment.opacity * edge * caps * film * np.isfinite(best) * fade
    if pigment.opacity < 0.7:
        alpha = np.minimum(alpha, 0.74)
    glaze(img, (left, top), rgb, alpha)


def droplet(img, x, y, ux, uy, r, pigment, opacity):
    """A soft, oriented bead with its highlight and dark underside on the same patch."""
    length = max(float(np.hypot(ux, uy)), 1e-6)
    ex, ey = ux / length, uy / length
    a, b = max(length, r * 0.6), max(r, 0.6)
    dx, dy = np.hypot(ex * a, ey * b) + 1, np.hypot(ey * a, ex * b) + 1
    left, top, right, bottom = bounds(img, x - dx, y - dy, x + dx, y + dy)
    if left >= right or top >= bottom:
        return
    px = np.arange(left, right, dtype=np.float32)[None, :] + 0.5 - x
    py = np.arange(top, bottom, dtype=np.float32)[:, None] + 0.5 - y
    u = (px * ex + py * ey) / a
    v = (py * ex - px * ey) / b
    radius = np.hypot(u, v + 0.11 * u * u)
    edge = ease((1 - radius) / 0.38)
    shade = ease(0.62 - (px + py * 0.77) / (a + b))
    glint = np.exp(-((u + 0.28) / 0.58) ** 2 - ((v - 0.20) / (0.26 + pigment.diffuse * 0.22)) ** 2)
    glass = pigment.opacity < 0.7
    rgb = mix(pigment.shadow, pigment.body, shade * 0.7 + 0.12)
    rgb = mix(rgb, pigment.glint, (0.57 if glass else 0.08) + glint * 0.65)
    alpha = edge * opacity * pigment.opacity * (0.75 + 0.24 * glint if glass else 1)
    glaze(img, (left, top), rgb, alpha)


def landings(img, rings, pigment, mask, pad, scale):
    """A single stamp per landing ring has a broken crest, trough and a little fresh foam."""
    if not rings:
        return
    alpha = np.zeros((img.height, img.width), dtype=np.float32)
    light = np.zeros_like(alpha)
    for group in rings:
        for x, y, rx, ry, strength in zip(group["x"], group["y"], group["rx"], group["ry"], group["alpha"]):
            x, y, rx, ry = x * scale, y * scale, rx * scale, ry * scale
            left, top, right, bottom = bounds(img, x - rx - 2*scale, y - ry - 2*scale,
                                              x + rx + 2*scale, y + ry + 2*scale)
            if left >= right or top >= bottom:
                continue
            gx = np.arange(left, right)
            gy = np.arange(top, bottom)
            u = (gx[None, :] + 0.5 - x) / rx
            v = (gy[:, None] + 0.5 - y) / ry
            angle = np.arctan2(v, u)
            sample_x, sample_y = x - pad[0] * scale, y - pad[1] * scale
            a = angle * 3 + sample_x * 0.13 + sample_y * 0.42
            wobble = 1 + 0.095 * np.sin(a) + 0.04 * np.cos(2 * a + sample_x)
            r = np.hypot(u, v) / wobble
            crest = np.exp(-((r - 0.93) * rx / (scale * 0.74)) ** 2)
            trough = np.exp(-((r - 0.82) * rx / (scale * 0.62)) ** 2)
            patch = ease(0.55 + 0.36 * np.sin(a + 1) + 0.22 * np.cos(angle * 5 + sample_y))
            foam = np.exp(-((u + 0.08) / 0.46) ** 2 - ((v + 0.12) / 0.72) ** 2)
            foam *= ease(0.57 + 0.34 * np.cos(u * 10 + v * 5 + sample_x) + 0.25 * np.sin(v * 8 - sample_y))
            fresh = ease((strength - 45) / 65)
            foam *= fresh * (1.10 if pigment.opacity < 0.7 else 0.27)
            white = np.maximum(crest * patch * (0.49 + 0.22 * (v < 0)), foam)
            ink = trough * (1 - patch) * 0.23
            coverage = np.maximum(white, ink) * strength / 120
            # Rings on the pool stop at its stone lip or pedestal. Ground and bowl impacts use their own positions.
            cx, cy = int(x / scale - pad[0]), int(y / scale - pad[1])
            if 0 <= cy < mask.shape[0] and 0 <= cx < mask.shape[1] and mask[cy, cx]:
                xx = np.clip(gx // scale - pad[0], 0, mask.shape[1] - 1)
                yy = np.clip(gy // scale - pad[1], 0, mask.shape[0] - 1)
                coverage *= mask[yy[:, None], xx[None, :]]
            sl = np.s_[top:bottom, left:right]
            strongest = coverage > alpha[sl]
            alpha[sl][strongest] = coverage[strongest]
            light[sl][strongest] = (white > ink)[strongest]
    covered = np.argwhere(alpha > 0.006)
    if covered.size:
        top, left = covered.min(axis=0)
        bottom, right = covered.max(axis=0) + 1
        sl = np.s_[top:bottom, left:right]
        color = mix(pigment.shadow, pigment.glint, 0.79 * light[sl])
        glaze(img, (left, top), color, alpha[sl] * (0.72 if pigment.opacity < 0.7 else 0.51))


def ice_cracks(img, design, mask, pad, scale, hash01):
    """The same fixed crack pattern, clipped to the frozen pool."""
    H, W = mask.shape
    layer = Image.new("RGBA", (W * scale, H * scale))
    dr = ImageDraw.Draw(layer)
    cx, cy, a, b = design.water
    for q in range(12):
        h = hash01(q, 501, np.arange(8))
        pts = [(cx + (h[0] - 0.5) * a * 1.82, cy + (h[1] - 0.5) * b * 1.60)]
        angle = h[2] * 2 * np.pi
        for j in range(5):
            x, y = pts[-1]
            direction = angle + (h[j + 3] - 0.5) * 2.5
            pts.append((x + 11 * np.cos(direction), y + 7 * np.sin(direction)))
        pixels = [(x * scale, y * scale) for x, y in pts]
        dr.line([(x, y + scale) for x, y in pixels], fill=(203, 234, 238, 121), width=scale)
        dr.line(pixels, fill=(71, 114, 140, 119), width=1)
        x, y = pixels[2]
        dr.line([(x, y), (x + scale * 12 * np.cos(angle + 1), y + scale * 8 * np.sin(angle + 1))],
                fill=(98, 143, 159, 105), width=1)
    cut = np.asarray(layer).copy()
    cut[..., 3] *= mask.repeat(scale, axis=0).repeat(scale, axis=1)
    layer = Image.fromarray(cut)
    img.paste(layer, (pad[0] * scale, pad[1] * scale), layer)


def flame(img, x, y, height, width, lean, heat, wobble, slow):
    """A curled, tapered flame with overlapping hot and cool portions."""
    if height < 1:
        return
    span = width * 0.96 + abs(lean * height)
    left, top, right, bottom = bounds(img, x - span, y - height * 1.10, x + span, y + width * 0.32)
    if left >= right or top >= bottom:
        return
    u = (y - np.arange(top, bottom, dtype=np.float32)[:, None] - 0.5) / height
    rise = np.clip(u, 0, 1)
    bend = lean * height * rise ** 1.36 + width * 0.37 * rise * np.sin(rise * 5.9 + wobble)
    v = (np.arange(left, right, dtype=np.float32)[None, :] + 0.5 - x - bend) / width
    shape = (0.32 + 0.22 * np.sin(np.pi * rise)) * (1 - 0.91 * rise ** 1.14)
    shape *= 0.94 + 0.11 * np.sin(rise * 15 - wobble)
    silhouette = ease((1 - abs(v) / shape) / 0.46)
    foot = ease((u + 0.12) / 0.19)
    tip = ease((1.02 - u) / 0.15)
    inner = ease((0.62 - abs(v + 0.047 * np.sin(wobble)) / shape) / 0.37)
    hot = inner * ease((0.64 - rise) / 0.48)
    orange = ease((0.94 - rise) / 0.46) * (0.53 + 0.43 * silhouette)
    ember_rgb = (179, 46, 21) if slow else (222, 57, 23)
    middle = (249, 130, 43) if slow else (255, 155, 48)
    core = (255, 232, 174) if slow else (255, 246, 207)
    rgb = mix(mix(ember_rgb, middle, orange), core, hot)
    alpha = foot * tip * silhouette * np.minimum(0.99, 0.47 + 0.50 * heat + 0.10 * hot)
    glaze(img, (left, top), rgb, alpha)


def firelight(img, groups, scale):
    """Sum nearby tongues into one warm light pass over the painted liquid and stone."""
    for b in groups:
        if not len(b["x"]):
            continue
        x, y, w, h = (b[k] * scale for k in ("x", "y", "w", "h"))
        rx = 1.36 * w + 0.10 * h
        ry = 0.75 * w + 0.23 * h
        left, top, right, bottom = bounds(img, (x - rx).min(), (y - ry).min(), (x + rx).max(), (y + ry).max())
        if left >= right or top >= bottom:
            continue
        light = np.zeros((bottom - top, right - left), dtype=np.float32)
        for cx, cy, a, d, height, heat in zip(x, y, rx, ry, h, b["heat"]):
            x0, y0, x1, y1 = bounds(img, cx - a, cy - d, cx + a, cy + d)
            u = (np.arange(x0, x1)[None, :] + 0.5 - cx) / a
            v = (np.arange(y0, y1)[:, None] + 0.5 - cy) / d
            falloff = ease(1 - np.hypot(u, v))
            light[y0-top:y1-top, x0-left:x1-left] += falloff * (0.19 + 0.1 * heat) * ease(height / (22 * scale))
        alpha = 0.54 * (1 - np.exp(-light))
        glaze(img, (left, top), (255, 147, 67), alpha)


def smoke(img, x, y, radius, rgba, sample_x, sample_y):
    """A smoke puff fades into the backdrop without a visible boundary."""
    left, top, right, bottom = bounds(img, x - radius, y - radius, x + radius, y + radius)
    if left >= right or top >= bottom:
        return
    u = (np.arange(left, right, dtype=np.float32)[None, :] + 0.5 - x) / radius
    v = (np.arange(top, bottom, dtype=np.float32)[:, None] + 0.5 - y) / (radius * 0.85)
    r = np.hypot(u, v)
    turbulence = 0.88 + 0.12 * np.sin(7 * u + sample_x) * np.cos(6 * v - sample_y)
    alpha = 0.58 * rgba[3] / 255 * ease(1 - r) * turbulence
    rgb = np.asarray(rgba[:3]) * 0.76 + np.array([57, 49, 40]) * 0.24
    glaze(img, (left, top), rgb, alpha)


def snow_cap(img, pts, width, scale, pad):
    """A snowy ledge with a soft, uneven shoulder and a cool shaded underside."""
    pts = np.asarray(pts) * scale
    radius = width * scale * 0.67
    left, top, right, bottom = bounds(img, *(pts.min(axis=0) - 2 * radius), *(pts.max(axis=0) + 2 * radius))
    if left >= right or top >= bottom:
        return
    x = np.arange(left, right, dtype=np.float32)[None, :] + 0.5
    y = np.arange(top, bottom, dtype=np.float32)[:, None] + 0.5
    best = np.full((bottom - top, right - left), np.inf, dtype=np.float32)
    slope = np.zeros_like(best)
    for p, q in zip(pts[:-1], pts[1:]):
        dx, dy = q - p
        u = np.clip(((x - p[0]) * dx + (y - p[1]) * dy) / (dx*dx + dy*dy), 0, 1)
        sx, sy = x - (p[0] + u*dx), y - (p[1] + u*dy)
        rr = np.hypot(sx, sy * 1.15)
        select = rr < best
        best[select] = rr[select]
        slope[select] = sy[select]
    x, y = x - pad[0] * scale, y - pad[1] * scale
    grain = np.sin(x * 0.61 + y * 0.49) * np.cos(y * 0.77 - x * 0.24)
    drift = (0.17 * np.sin(x * 0.15 + y * 0.12) + 0.055 * np.sin(x * 0.69 - y * 0.37)
             + 0.10 * np.sin(x * 0.061 - y * 0.054))
    alpha = ease((1.03 + drift - best / radius) / 0.42) * 0.99
    light = ease(0.73 - slope / radius * 0.82 + 0.060 * grain + 0.105 * np.sin(x * 0.12))
    glaze(img, (left, top), mix((127, 151, 164), (253, 252, 247), light), alpha)


def icicle(img, pts, width, scale, pad):
    """A glass spike with cold transparent flanks, internal striations and a near-white face."""
    pts = np.asarray(pts) * scale
    width = np.asarray(width) * scale / 2
    x0, y0 = pts[0]
    y1 = pts[-1, 1]
    left, top, right, bottom = bounds(img, pts[:, 0].min() - width[0] - 1, y0 - 2 * scale,
                                      pts[:, 0].max() + width[0] + 1, y1 + scale)
    if left >= right or top >= bottom:
        return
    yy = np.arange(top, bottom, dtype=np.float32)[:, None] + 0.5
    xx = np.arange(left, right, dtype=np.float32)[None, :] + 0.5
    u = (yy - y0) / (y1 - y0)
    seed_x, seed_y = x0 - pad[0] * scale, y0 - pad[1] * scale
    wobble = 0.11 * np.sin(u * 22 + seed_x) + 0.045 * np.sin(u * 66 + seed_y)
    rad = np.interp(yy, pts[:, 1], width)
    v = (xx - np.interp(yy, pts[:, 1], pts[:, 0])) / np.maximum(rad, 0.3)
    edge = ease((1.09 + wobble - abs(v)) / 0.50)
    coverage = edge * ease((yy - y0 + 2 * scale) / (3 * scale)) * ease((y1 + scale - yy) / (1.8 * scale))
    ripples = 0.58 + 0.42 * np.sin(u * 38 + v * 3 + 0.4 * np.sin(u * 59 + seed_x))
    core = np.exp(-((v + 0.20 + wobble * 0.5) / 0.33) ** 2)
    rim = np.exp(-((v - 0.61) / 0.16) ** 2) * (0.43 + 0.57 * ripples)
    glow = 0.22 + (0.68 + 0.09 * ripples) * core + 0.50 * rim
    rgb = mix((108, 156, 187), (254, 255, 253), glow)
    glaze(img, (left, top), rgb, coverage * (0.47 + 0.43 * core + 0.20 * rim))
