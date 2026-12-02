"""Pillow renderer. Images use the exposure model directly."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from gas import HARM, VISIBLE
from model import Fuel

BG = "#121c23"
FG = "#f2f6f8"
SUB = "#bfced8"
ALERT = (137, 252, 255)
FLAME = (255, 140, 38)
HOT = "#713d2d"
SMOKE = (227, 221, 204)
PALETTE = {
    Fuel.DRY: (112, 111, 55), Fuel.GREEN: (82, 121, 72), Fuel.BRUSH: (56, 82, 52),
    Fuel.WOOD: (140, 88, 45), Fuel.STONE: (86, 94, 105), Fuel.WATER: (25, 81, 133),
    Fuel.WET: (44, 124, 184), Fuel.BARE: (166, 144, 111),
    Fuel.BURNED: (41, 35, 34), Fuel.DOOR: (226, 166, 95),
}


@lru_cache(maxsize=16)
def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(name, size)


def label(draw, xy, line, size=19, bold=False, fill=FG):
    draw.text(xy, line, fill=fill, font=font(size, bold))


def arrow(draw, pos, wind):
    x, y = pos
    vx, vy = wind.vector
    if wind.strength:
        cx, cy = x + 18, y + 13
        tx, ty = cx + 16 * vx, cy + 16 * vy
        draw.line((cx - 16 * vx, cy - 16 * vy, tx, ty), fill=FG, width=3)
        draw.polygon(((tx, ty), (tx - 10 * vx + 6 * vy, ty - 10 * vy - 6 * vx),
                      (tx - 10 * vx - 6 * vy, ty - 10 * vy + 6 * vx)), fill=FG)
        label(draw, (x + 40, y + 4), f'Wind {wind.strength:g}', 13)
    else:
        draw.ellipse((x + 13, y + 8, x + 23, y + 18), outline=FG, width=2)
        label(draw, (x + 40, y + 4), "Calm", 13)


def shade(color, amount, smoke=SMOKE):
    if amount < VISIBLE:
        return color
    share = min(.85, .18 + .7 * amount ** .48)
    return tuple(round(a + (b - a) * share) for a, b in zip(color, smoke))


def frame(sim, view, scale, exposure=True, compare_front=False, airborne=True, night=False):
    world = sim.world
    x0, y0, x1, y1 = view
    width, height = x1 - x0, y1 - y0
    tile = Image.new("RGB", (width, height))
    pixels = tile.load()
    harm = set()
    for y in range(y0, y1):
        for x in range(x0, x1):
            cell = x, y
            amount = sim.air.density(cell, world) if exposure and sim.air else 0
            local = x - x0, y - y0
            if amount >= HARM and not night:
                harm.add(local)
            color = PALETTE[world.at(cell)]
            if world.room and world.room.contains(cell):
                color = tuple(int(channel * .78) for channel in color)
            if night:
                color = tuple(round(channel * factor) for channel, factor in zip(color, (.39, .44, .60)))
                pixels[local] = shade(color, amount, (104, 113, 133))
            else:
                pixels[local] = shade(color, amount)
    tile = tile.resize((width * scale, height * scale), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(tile)
    for x, y in harm:
        a, b = x * scale, y * scale
        c, d = a + scale - 1, b + scale - 1
        for neighbour, edge in (((x-1, y), (a, b, a, d)), ((x+1, y), (c, b, c, d)),
                                ((x, y-1), (a, b, c, b)), ((x, y+1), (a, d, c, d))):
            if neighbour not in harm:
                draw.line(edge, fill=ALERT, width=1 if scale <= 3 else 2)
    if compare_front:
        from kernel import KernelFire
        visible = KernelFire.flame
    else:
        visible = getattr(sim.engine, "flame", None)
    for (x, y), burn in sim.fire.items():
        if x0 <= x < x1 and y0 <= y < y1:
            a, b = (x - x0) * scale, (y - y0) * scale
            if visible is None or visible(sim, (x, y), burn):
                draw.rectangle((a, b, a + scale - 1, b + scale - 1), fill=FLAME)
            elif (x - x0, y - y0) not in harm:
                draw.rectangle((a, b, a + scale - 1, b + scale - 1), fill=HOT)
    for x, y in sim.spots:
        if x0 <= x < x1 and y0 <= y < y1 and (x, y) in sim.fire:
            a, b = (x - x0) * scale, (y - y0) * scale
            draw.point((a + scale // 2, b + scale // 2), fill=FG)
    for x, y in world.hearths:
        if x0 <= x < x1 and y0 <= y < y1:
            a, b = (x - x0) * scale, (y - y0) * scale
            draw.ellipse((a, b, a + scale, b + scale), fill="#ffe09c")
    if airborne and sim.embers:
        for flight in sim.embers.flights.values():
            x, y, height = sim.embers.position(flight, sim.tick)
            a = (x - x0 + .5) * scale
            b = (y - y0 + .5 - height) * scale
            if 0 <= a < tile.width and 0 <= b < tile.height:
                radius = max(1, scale // 4)
                draw.ellipse((a - radius, b - radius, a + radius, b + radius), fill="#ffe19b")
    return tile


def legend(draw, y, exposure=True):
    items = [("Grass", PALETTE[Fuel.DRY]), ("Green", PALETTE[Fuel.GREEN]),
             ("Brush", PALETTE[Fuel.BRUSH]), ("Fire", FLAME), ("Hot", HOT), ("Burned", PALETTE[Fuel.BURNED]),
             ("Bare", PALETTE[Fuel.BARE]), ("Water / wet line", PALETTE[Fuel.WET])]
    if exposure:
        items += [("Smoke", SMOKE), ("Harm edge", ALERT)]
    x = 28
    for name, color in items:
        draw.rectangle((x, y + 5, x + 13, y + 18), fill=color, outline=SUB)
        label(draw, (x + 19, y), name, 16)
        x += round(draw.textlength(name, font=font(16))) + 49


def render_strip(path, scene, name, simulations):
    x0, y0, x1, y1 = scene.view
    scale = max(2, min(7, 440 // (x1 - x0)))
    width, height = (x1 - x0) * scale, (y1 - y0) * scale
    pitch = max(width + 32, 424)
    row = height + (67 if scene.key == "barn" else 43)
    sheet = Image.new("RGB", (3 * pitch + 24, 2 * row + 140), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (26, 16), scene.title, 29, True)
    label(draw, (27, 52), f"{name}  ·  offline simulation  ·  {scale} pixels per cell", 18, fill=SUB)
    for i, sim in enumerate(simulations):
        x, y = 26 + i % 3 * pitch, 99 + i // 3 * row
        sheet.paste(frame(sim, scene.view, scale), (x, y))
        label(draw, (x, y - 25), f"Tick {sim.tick:,}", 17, True)
        arrow(draw, (x + width - 95, y - 27), scene.wind(sim.tick))
        if scene.key == "barn" and hasattr(sim.air, "layers"):
            values = sim.air.layers
            label(draw, (x, y + height + 5), "Roof / head / floor  " +
                  " / ".join(f"{v:.2f}" for v in reversed(values)), 13, fill=SUB)
    legend(draw, sheet.height - 57)
    if scene.key == "barn":
        label(draw, (28, sheet.height - 29),
              "Wood wall · stone side walls · open door at right · yellow hearth. Layer values are relative densities.", 15, fill=SUB)
    elif scene.embers is not False:
        label(draw, (28, sheet.height - 29),
              "Gold points are airborne embers. White points in flames mark successful landings.",
              15, fill=SUB)
    sheet.save(path, optimize=True)
