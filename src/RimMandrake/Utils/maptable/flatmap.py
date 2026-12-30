"""flatmap.py - the planet as a drawn picture, with no game: two discs (day and night), or one place close up.

A picture says what a list of tiles holds before anybody loads a game. Each biome has one flat colour; mountains are dark points,
a river is a line whose width follows nothing but its links, and towns are white dots.
"""
import math

import numpy as np

COLOURS = {
    "RM_Stillsand": "#ecd9a0", "RUT_Umbra": "#2a2350", "RM_LongShade": "#c9a36a", "RM_TheRot": "#a78bb5", "RM_Wastes": "#e4e2dc",
    "RM_SleepingIce": "#b9d6e6", "RM_Abyss": "#17171f", "RM_BlueDesert": "#4a79c4", "RM_FloodedCanyon": "#b5653a",
    "RM_LeaningScrub": "#9aa35a", "RM_TwilightSea": "#1f5a63", "RM_Cauldron": "#6f7a2c", "RM_GreySea": "#8fa6ad",
    "RM_TheScald": "#3fc4c9", "RM_RustCathedral": "#7a3b2a", "RM_Greentide": "#2f9e44", "RM_Pyrelands": "#f08c2e",
    "RM_WeepingStones": "#8be0b0", "RM_Contagion": "#c2185b", "RM_Webwork": "#1c5c33", "RM_GelatinousSlime": "#7be03a",
    "RM_Miasma": "#8a8f3c", "RM_Warscar": "#4d4038", "RM_TheChill": "#000000", "RM_FeverWood": "#0f7a6a", "RM_TheForge": "#ff3d1f",
    "RM_TheSump": "#3a2d22"}
OTHER = "#ff00ff"                     # a biome with no colour here is loud, so nobody reads it as ground


def discs(p, out, size=1500, value=None):
    """Two discs of equal area: left the day, with the sun over its middle; right the night. value(tile) -> colour, or the biome's."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (2 * size + 60, size + 40), "#ffffff")
    d = ImageDraw.Draw(im)
    for t in sorted(p.tiles):
        s = p.tiles[t]
        night = p.geom.vec[t][0] < 0
        pts = []
        for x, y, z in p.geom.corners(t):
            r = math.sqrt(2) * math.sin(math.acos(max(-1.0, min(1.0, -x if night else x))) / 2)
            m = math.hypot(y, z) or 1.0
            pts.append((20 + size / 2 + r * (-z if night else z) / m * size * 0.49 + night * (size + 20), 20 + size / 2 - r * y / m * size * 0.49))
        d.polygon(pts, fill=value(t) if value else COLOURS.get(s.biome, OTHER))
    im.save(out)


def close(p, centre, degrees, out, size=1200, labels=(), value=None, ring=()):
    """One place from straight above, north up. centre is a tile or a vector; labels [(tile, text)]; ring marks tiles."""
    from PIL import Image, ImageDraw
    c = np.array(p.geom.vec[centre] if isinstance(centre, int) else centre, dtype=float)
    c /= np.linalg.norm(c)
    e = np.cross(np.array([0.0, 1.0, 0.0]), c)
    e /= np.linalg.norm(e)
    u, k = np.cross(c, e), size / 2 / math.sin(math.radians(degrees))
    at = lambda v: (size / 2 - k * float(np.dot(v, e)), size / 2 - k * float(np.dot(v, u)))
    im = Image.new("RGB", (size, size), "#ffffff")
    d = ImageDraw.Draw(im)
    seen = [t for t in sorted(p.tiles) if float(np.dot(p.geom.vec[t], c)) > math.cos(math.radians(min(85.0, degrees * 1.5)))]
    r = k * 0.0125                                      # about half the width of a tile
    towns = {o["tile"] for o in p.places if o.get("isSettlement")}
    for t in seen:
        s = p.tiles[t]
        d.polygon([at(np.array(q)) for q in p.geom.corners(t)], fill=value(t) if value else COLOURS.get(s.biome, OTHER))
    for t in seen:
        s, (x, y) = p.tiles[t], at(np.array(p.geom.vec[t]))
        if s.hills >= 3:
            h = r * (0.0, 0.0, 0.0, 0.35, 0.62, 0.85)[s.hills]
            d.polygon([(x - h, y + h * 0.7), (x + h, y + h * 0.7), (x, y - h)], fill="#ffffff" if s.hills == 5 else "#3a3a3a" if s.hills == 4 else "#8a7a66")
    for t in seen:
        x, y = at(np.array(p.geom.vec[t]))
        for n in p.tiles[t].rivers:
            nx, ny = at(np.array(p.geom.vec[n]))
            d.line((x, y, nx, ny), fill="#1530ff", width=max(2, int(r / 3)))
        if p.tiles[t].rivers and not p.downstream(t)[0] and p.tiles[t].biome not in p.dry:
            d.ellipse((x - r / 2, y - r / 2, x + r / 2, y + r / 2), fill="#1530ff", outline="#ffffff")
        if t in towns:
            d.ellipse((x - r / 3, y - r / 3, x + r / 3, y + r / 3), fill="#ffffff", outline="#000000")
        if t in ring:
            d.ellipse((x - r, y - r, x + r, y + r), outline="#ffffff", width=3)
    for t, text in labels:
        x, y = at(np.array(p.geom.vec[t]))
        d.text((x, y - r * 1.6), text, anchor="mm", fill="#000000", stroke_width=4, stroke_fill="#ffffff", font_size=size // 48)
    im.save(out)


def beside(paths, out, gap=20):
    """Pictures of one height, side by side."""
    from PIL import Image
    ims = [Image.open(x).convert("RGB") for x in paths]
    wide = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), max(i.height for i in ims)), "#ffffff")
    x = 0
    for i in ims:
        wide.paste(i, (x, 0))
        x += i.width + gap
    wide.save(out)
