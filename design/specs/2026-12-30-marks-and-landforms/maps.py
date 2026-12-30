"""maps.py - the drawn maps of the plan: the planet before and after, for the marks, the coasts and the mountains.

build.py calls draw() with --maps <folder>. The pictures use the flat-map drawer of the Map Table (two discs: day and night;
or one place from above). A tile with nothing to show keeps a pale tint of its biome, so the marks stand out.
"""
import os

import numpy as np

import flatmap
import ideas as I

FAMILY = {"Old vault": "salvage", "Old garrison": "salvage", "Fuel works": "salvage", "Launch site": "salvage", "Old quarry": "salvage",
          "Uplink": "salvage", "Ruins": "salvage", "Junk field": "salvage", "Old harbor": "salvage", "Oasis": "water",
          "Great cavern": "land", "Rich lode": "land", "Giant bones": "land", "Sarlacc": "beast", "Dead sarlacc": "beast", "Old vent": "vent"}
FAMILY_COLOUR = {"salvage": "#e8590c", "water": "#1971c2", "land": "#5f3dc4", "beast": "#c2255c", "vent": "#2b8a3e"}
FAMILY_WORD = {"salvage": "old works to strip", "water": "oasis", "land": "cavern, ore, bones", "beast": "sarlacc", "vent": "old vent"}
COAST_COLOUR = {"straight coast": "#74c0fc", "bay": "#f08c00", "peninsula": "#e03131", "island": "#9c36b5", "broken coast": "#9c36b5", "pool shore": "#ced4da"}
RELIEF_COLOUR = {"mountain": "#868e96", "cliffs": "#e8590c", "valley": "#2f9e44", "hollow": "#1971c2", "basin": "#0b7285", "plateau": "#f08c00"}


def pale(hexcolour, keep=0.28):
    r, g, b = (int(hexcolour[k:k + 2], 16) for k in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(255 - (255 - c) * keep) for c in (r, g, b))


def ground(w, t):
    return pale(flatmap.COLOURS.get(w.T[t].biome, flatmap.OTHER))


def legend(path, title, items):
    """Write the title and the colour key into the top left corner of a finished picture."""
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    size = max(22, im.width // 70)
    d.rectangle((0, 0, im.width, size * 2), fill="#ffffff")
    d.text((12, size // 3), title, fill="#000000", font_size=size)
    x = 14 + d.textlength(title, font_size=size) + 30
    for colour, word in items:
        d.rectangle((x, size // 2, x + size, size // 2 + size), fill=colour, outline="#000000")
        d.text((x + size + 8, size // 3), word, fill="#000000", font_size=size)
        x += size + 8 + d.textlength(word, font_size=size) + 28
    im.save(path)


def dots(w, path, marks, radius):
    """Draw a round dot on each (tile, colour) of the two-disc picture, so that a single tile can be seen."""
    import math
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    size = im.height - 40
    for t, colour in marks:
        x, y, z = w.p.geom.vec[t]
        night = x < 0
        r = math.sqrt(2) * math.sin(math.acos(max(-1.0, min(1.0, -x if night else x))) / 2)
        m = math.hypot(y, z) or 1.0
        px = 20 + size / 2 + r * (-z if night else z) / m * size * 0.49 + night * (size + 20)
        py = 20 + size / 2 - r * y / m * size * 0.49
        d.ellipse((px - radius, py - radius, px + radius, py + radius), fill=colour, outline="#000000")
    im.save(path)


def centre_of(w, biomes):
    v = np.mean([w.p.geom.vec[t] for t in w.ids if w.T[t].biome in biomes], axis=0)
    return v / np.linalg.norm(v)


def draw(w, shapes, called, folder):
    os.makedirs(folder, exist_ok=True)
    T = w.T
    out = lambda name: os.path.join(folder, name)
    idea_title = {i["key"]: i["title"] for i in I.IDEAS}
    idea_title.update({i["rule"]: i["title"] for i in I.IDEAS if i["cls"] == "CALLED OUT" and i["rule"] != "keep_today"})

    # 1. the marks on the world map: every landmark of today, and the called-out marks of the plan
    flatmap.discs(w.p, out("marks_before.png"), size=1400, value=lambda t: "#b02a37" if T[t].landmark else ground(w, t))
    legend(out("marks_before.png"), "Today: %d marks on the world map." % sum(1 for t in w.ids if T[t].landmark), [("#b02a37", "a tile with a mark")])
    flatmap.discs(w.p, out("marks_after.png"), size=1400, value=lambda t: ground(w, t))
    dots(w, out("marks_after.png"), [(t, FAMILY_COLOUR[FAMILY[idea_title[k]]]) for k, t, _, _, _ in called], 11)
    legend(out("marks_after.png"), "The plan: %d marks." % len(called), [(FAMILY_COLOUR[f], FAMILY_WORD[f]) for f in ("salvage", "water", "land", "beast", "vent")])

    # 2. the coasts of the two salt seas: the coast marks of today, and the shape that the rule reads from the neighbours
    coast_today = {"Bay": "#f08c00", "Peninsula": "#e03131", "CoastalIsland": "#9c36b5", "Archipelago": "#9c36b5", "VEE_LoneIsland": "#9c36b5",
                   "CoastalAtoll": "#9c36b5", "VEE_RisingWaters": "#212529", "RM_SeaCoast": "#74c0fc"}

    def today_coast(t):
        for m, c in coast_today.items():
            if m in T[t].mutators:
                return c
        return ground(w, t)
    for sea, word, deg in ((P_TWI, "Twilight Sea", 30), (P_GREY, "Grey Sea", 27)):
        c = centre_of(w, {sea})
        a, b = out("coast_%s_before.png" % word.split()[0].lower()), out("coast_%s_after.png" % word.split()[0].lower())
        flatmap.close(w.p, c, deg, a, size=1100, value=today_coast)
        legend(a, "Today.", [("#74c0fc", "sea coast"), ("#f08c00", "bay"), ("#e03131", "peninsula"), ("#9c36b5", "island kinds"), ("#212529", "rising waters")])
        flatmap.close(w.p, c, deg, b, size=1100, value=lambda t: COAST_COLOUR[shapes["coast"][t]] if t in shapes["coast"] else ground(w, t))
        legend(b, "By the rule.", [(COAST_COLOUR[k], k) for k in ("straight coast", "bay", "peninsula", "broken coast", "pool shore")])

    # 3. the mountains round the Scald: the mountain marks of today, and the shape that the rule reads from the heights
    relief_today = {"Valley": "#2f9e44", "Cliffs": "#e8590c", "Hollow": "#1971c2", "Basin": "#0b7285", "Plateau": "#f08c00", "Mountain": "#868e96"}

    def today_relief(t):
        lm = T[t].landmark[0] if T[t].landmark else None
        if lm in ("Valley", "Cliffs", "Hollow", "Cavern", "Chasm") and lm not in T[t].mutators:
            return "#000000"                               # the mark names a shape that the tile does not hold
        for m, c in relief_today.items():
            if m in T[t].mutators:
                return c
        return ground(w, t)
    c = centre_of(w, {"RM_TheScald"})
    flatmap.close(w.p, c, 26, out("relief_before.png"), size=1100, value=today_relief)
    legend(out("relief_before.png"), "Today.", [("#868e96", "mountain"), ("#e8590c", "cliffs"), ("#2f9e44", "valley"), ("#1971c2", "hollow"), ("#f08c00", "plateau"), ("#000000", "mark with no such map")])

    def rule_relief(t):
        if t in shapes["relief"]:
            return RELIEF_COLOUR[shapes["relief"][t]]
        if t not in w.sea and T[t].hills >= 5:
            return RELIEF_COLOUR["mountain"]               # a peak that nobody can land on: the game's Mountain, no shape
        return ground(w, t)
    flatmap.close(w.p, c, 26, out("relief_after.png"), size=1100, value=rule_relief)
    legend(out("relief_after.png"), "By the rule.", [(RELIEF_COLOUR[k], k) for k in ("mountain", "cliffs", "valley", "hollow", "basin", "plateau")])
    for name in ("marks", "coast_twilight", "coast_grey", "relief"):
        flatmap.beside([out(name + "_before.png"), out(name + "_after.png")], out(name + ".png"))


def draw_islands(w, shapes, islands, folder):
    """The two salt seas now and with the lone islands of islands.csv: each island in the colour of its biome, ringed, with its name."""
    os.makedirs(folder, exist_ok=True)
    new = {int(r["tile"]): r for r in islands}
    coast = lambda t: COAST_COLOUR["straight coast"] if t in shapes["coast"] else ground(w, t)
    for sea, word, deg in ((P_TWI, "Twilight Sea", 30), (P_GREY, "Grey Sea", 27)):
        here = {t: r for t, r in new.items() if r["sea"] == word}
        c, paths = centre_of(w, {sea}), []
        for when, value, labels, ring in (
                ("before", coast, (), ()),
                ("after", lambda t: flatmap.COLOURS[here[t]["biome"]] if t in here else coast(t), [(t, "%s (%s)" % (r["name"], r["kind"])) for t, r in here.items()], here)):
            paths.append(os.path.join(folder, "islands_%s_%s.png" % (word.split()[0].lower(), when)))
            flatmap.close(w.p, c, deg, paths[-1], size=1100, value=value, labels=labels, ring=ring)
        legend(paths[0], "The %s today." % word, [(COAST_COLOUR["straight coast"], "land that touches the sea")])
        legend(paths[1], "After: %d islands." % len(here), [(flatmap.COLOURS[b], I.NAMES[b]) for b in sorted({r["biome"] for r in here.values()})])
        flatmap.beside(paths, os.path.join(folder, "islands_%s.png" % word.split()[0].lower()))


P_TWI, P_GREY = "RM_TwilightSea", "RM_GreySea"
