"""Render the three ember showings from the simulator's flights and measured sweep."""
import argparse
import json
from math import hypot
from pathlib import Path
from statistics import mean

from PIL import Image, ImageDraw

from draw import BG, FG, FLAME, SUB, frame, label
from ember_trials import BANK, WIDE_BREAK, gale_scene, rising_wind
from experiments import LANE_Y, TRIAL_END, WALK
from kernel import KernelFire
from model import STEP, TICKS_PER_SECOND, Fuel, Simulation, World
from plumes import PlumeSmoke
from scenarios import start, steady

INK = "#0d151e"
LINE = "#334653"
GOLD = "#fff0b5"
TRACK = "#d88539"
CYAN = "#81dee7"
GRASS = "#72755b"
BARE = "#baa890"


def heading(draw, title, subtitle):
    label(draw, (56, 29), title, 52, True)
    label(draw, (58, 98), subtitle, 27, fill=SUB)


class AirPaths:
    """Keep the observed drift so tracks use the real wind at each step."""

    def __init__(self):
        self.offset = {}

    def record(self, sim):
        self.offset[sim.tick] = (sim.embers.wind_x, sim.embers.wind_y)

    def draw(self, sim, draw, project, radius):
        field = sim.embers
        for flight in field.flights.values():
            points = [
                project(*field.coordinates(flight, tick, *self.offset[tick]))
                for tick in range(flight.launched, sim.tick + STEP, STEP)
            ]
            if len(points) > 1:
                draw.line(points, fill=TRACK, width=2)
            x, y = points[-1]
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=GOLD)


def four_winds(output):
    sheet = Image.new("RGB", (2520, 708), BG)
    draw = ImageDraw.Draw(sheet)
    heading(draw, "One fire in four winds",
            "Side view of the same patch of burning grass at 30 seconds. Wind blows from left to right.")
    for i, (name, strength, description) in enumerate((
        ("Calm", 0, "Sparks lift and fall close to the flame."),
        ("Breeze", 4, "A slight bend, with most sparks close in."),
        ("Strong wind", 15, "Glowing coals drift several cells downwind."),
        ("Gale", 24, "Wide arcs carry coals far past the fire."),
    )):
        x = 56 + 608 * i
        label(draw, (x, 166), name, 35, True)
        label(draw, (x, 217), description, 21, fill=SUB)
        draw.rounded_rectangle((x, 261, x + 584, 529), radius=12, fill=INK)
        gx, ground = x + 73, 472
        draw.line((x + 12, ground, x + 572, ground), fill=GRASS, width=3)
        for distance in (0, 5, 10, 15, 20, 25):
            mark = gx + distance * 18
            draw.line((mark, ground, mark, ground + 8), fill=SUB, width=2)
            label(draw, (mark - 6, ground + 14), str(distance), 16, fill=SUB)
        world = World(default=Fuel.BARE)
        world.fill(99, 99, 102, 102, Fuel.DRY)
        sim = Simulation(world, KernelFire(), wind=steady(strength))
        start(sim, [(a, b) for a in range(99, 102) for b in range(99, 102)])
        paths = AirPaths()
        counts = []
        for tick in range(STEP, 1800 + STEP, STEP):
            sim.advance(tick)
            paths.record(sim)
            if tick > 1200:
                counts.append(len(sim.embers.flights))
        draw.ellipse((gx - 26, ground - 21, gx + 26, ground + 4), fill=FLAME)
        paths.draw(sim, draw, lambda a, b, h: (gx + 18 * (a - 100), ground - 118 * h),
                   radius=4)
        spans = []
        for flight in sim.embers.flights.values():
            a, b, _ = sim.embers.position(flight, sim.tick)
            spans.append(hypot(a - flight.source[0], b - flight.source[1]))
        label(draw, (x, 554), f"{len(spans)} airborne  ·  longest track {max(spans, default=0):.1f} cells",
              23, True)
        label(draw, (x, 591), f"{mean(counts):.0f} airborne on average over the last 10 s", 21, fill=SUB)
    label(draw, (57, 655), "Bright dots are live embers. Lines show the paths already flown. "
          "The ground scale is in cells. Height is enlarged.", 23, fill=SUB)
    sheet.save(output / "pick_a_four_winds.png", optimize=True)


def ramp(value):
    stops = ((29, 49, 73), (51, 89, 120), (62, 122, 131), (128, 139, 112),
             (202, 152, 91), (251, 199, 112))
    position = value * (len(stops) - 1)
    left = min(int(position), len(stops) - 2)
    mix = position - left
    return tuple(round(a + (b - a) * mix) for a, b in zip(stops[left], stops[left + 1]))


def break_surface(output, evidence):
    widths = {(int(round(row["dry"] * 10)), row["wind"]): 1 + max(row["crossed"])
              for row in evidence["bins"]}
    top = max(widths.values())
    sheet = Image.new("RGB", (2470, 1040), BG)
    draw = ImageDraw.Draw(sheet)
    heading(draw, "How wide a bare break held",
            "Smallest whole-cell width that held in all three runs of the same grass fire in each square.")
    gx, gy, dx, dy = 220, 177, 84, 55
    for dry in range(10, -1, -1):
        y = gy + (10 - dry) * dy
        label(draw, (143, y + 14), f"{dry / 10:.1f}", 22, True, SUB)
        for wind in range(25):
            x = gx + wind * dx
            width = widths[dry, wind]
            draw.rectangle((x, y, x + dx - 2, y + dy - 2), fill=ramp((width - 1) / (top - 1)))
            label(draw, (x + 29, y + 12), f"{width:2}", 22, True, INK if width > top * .54 else FG)
    label(draw, (49, 153), "Grass", 20, True, SUB)
    label(draw, (49, 179), "dryness", 20, True, SUB)
    label(draw, (49, 219), "Drier ↑", 20, fill=SUB)
    label(draw, (49, 735), "Damp", 20, fill=SUB)
    for wind in range(25):
        label(draw, (gx + wind * dx + 28, gy + 11 * dy + 14), f"{wind:2}", 20, fill=SUB)
    label(draw, (gx, 846), "Wind strength in the simulator, from calm to gale →", 27, True)
    gx = 1395
    for i in range(400):
        color = ramp(i / 399)
        draw.line((gx + i, 852, gx + i, 879), fill=color)
    label(draw, (gx - 128, 852), "1 cell", 22, fill=SUB)
    label(draw, (gx + 416, 852), f"{top} cells", 22, fill=SUB)
    label(draw, (220, 917), "The fire ends on the near bank. A crossing counts only if a real ember would light "
          "grass on the far side at that row’s dryness.", 24, fill=SUB)
    label(draw, (220, 958), f"Runs follow the fire and its embers until both are gone or for at most {TRIAL_END / TICKS_PER_SECOND:g} s. "
          "A longer fire or a gust can change the result.", 24, fill=SUB)
    sheet.save(output / "pick_b_break_width.png", optimize=True)


def gale_strip(output, evidence):
    record = evidence["rising_gale"][0]
    flight = record["spot"]["flight"]
    spot = record["spot"]["target"]
    cue, clear, end = record["cue"], record["clear_at"], flight["lands"]
    stages = {
        60: ("Before the long arcs", 0),
        cue: ("Long tracks become visible", 1),
        end - TICKS_PER_SECOND: ("A second before the spot fire", 2),
        end: ("First spot fire across the break", 3),
    }
    sheet = Image.new("RGB", (2290, 1360), BG)
    draw = ImageDraw.Draw(sheet)
    heading(draw, "A dry grass fire as the wind rises",
            f"A {WIDE_BREAK}-cell break at night, over {end / TICKS_PER_SECOND:g} seconds. Wind blows east.")
    paths = AirPaths()
    view = (43, 112, 100, 138)
    scale = 18
    x0, y0, x1, y1 = view
    pitch = (x1 - x0) * scale
    pane_height = (y1 - y0) * scale
    far = BANK + WIDE_BREAK

    def snapshot(sim, sky):
        paths.record(sim)
        if sim.tick not in stages:
            return
        story, i = stages[sim.tick]
        px, py = 56 + (pitch + 82) * (i % 2), 230 + 574 * (i // 2)
        tile = frame(sim, view, scale, airborne=False, night=True)
        tile_draw = ImageDraw.Draw(tile)

        def project(a, b, height):
            return ((a - x0 + .5) * scale, (b - y0 + .5 - height) * scale)

        paths.draw(sim, tile_draw, project, radius=3)
        if sim.tick >= cue:
            walked = min(LANE_Y[1] - 125, (sim.tick - cue) * WALK / TICKS_PER_SECOND)
        else:
            walked = 0
        ax, ay = project(far, 125, 0)
        wx, wy = project(far, 125 + walked, 0)
        tile_draw.line((ax, ay, ax, project(far, LANE_Y[1], 0)[1]), fill=CYAN, width=2)
        tile_draw.ellipse((wx - 8, wy - 8, wx + 8, wy + 8), fill=CYAN, outline=INK, width=2)
        if sim.tick == end:
            sx, sy = project(*spot, 0)
            tile_draw.ellipse((sx - 14, sy - 14, sx + 14, sy + 14), outline=GOLD, width=4)
            label(tile_draw, (sx + 20, sy - 17), "New fire", 22, True, GOLD)
        label(tile_draw, (20, 17), "Upwind fire", 19, True, FG)
        label(tile_draw, ((BANK - x0) * scale + 6, 17), "Bare break", 18, True, FG)
        label(tile_draw, ((far - x0) * scale + 14, 17), "Far grass", 19, True, FG)
        sheet.paste(tile, (px, py))
        label(draw, (px, py - 76), f"{sim.tick / TICKS_PER_SECOND:.2f} s   {story}", 31, True)
        label(draw, (px, py - 35), f"{sky.airborne} in the air  ·  longest visible track {sky.span:.1f} cells",
              22, fill=SUB)
        label(draw, (px + pitch - 126, py - 31), f"Wind {sim.wind(sim.tick).strength:.1f} →", 18, fill=SUB)

    actual = gale_scene(rising_wind, record["dry"], record["seed"], PlumeSmoke(), snapshot)
    if json.dumps(actual, sort_keys=True) != json.dumps(record, sort_keys=True):
        raise ValueError("the pictured gale run differs from the recorded measurement")
    label(draw, (56, 1301),
          f"Gold shows live embers and their flown paths. Blue shows the walker, who starts at {cue / TICKS_PER_SECOND:.2f} s "
          f"and clears the grass at {clear / TICKS_PER_SECOND:.2f} s.", 25, fill=SUB)
    sheet.save(output / "pick_c_gale_night.png", optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    evidence = json.loads(args.evidence.read_text())
    four_winds(args.output)
    break_surface(args.output, evidence)
    gale_strip(args.output, evidence)


if __name__ == "__main__":
    main()
