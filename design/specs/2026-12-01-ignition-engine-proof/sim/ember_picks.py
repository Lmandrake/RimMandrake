"""Make three review images from the ember sweep and a matched wide-break trial."""
import argparse
import json
from math import ceil
from pathlib import Path

from PIL import Image, ImageDraw

from draw import ALERT, BG, FLAME, PALETTE, SMOKE, SUB, label, frame
from ember_extreme import (CONDITIONS, DEFENCES, WALK_END, WALK_START, WALK_TICKS, WIDE_BREAK,
                           DefenceTrace, run_trial, trial_lane)
from experiments import DRYNESS, LANE_Y, SAFE
from model import Fuel, STEP, TICKS_PER_SECOND
from plumes import PlumeSmoke

HOLD = "#208782"
FAIL = "#8d4660"
EXTREME = "#e99445"
QUIET = "#344755"
ROUTE = "#90edf0"
INK = "#111a21"
BOARD = "#192730"
SEED = 11
HOT_WIND = 17
DRY = 1.
VIEW = (45, 113, 94, 138)
SCALE = 16


def held(trials):
    return any(all(t["breach"] is None for t in defended) for name in DEFENCES
               if (defended := [t for t in trials[name] if t is not None]))


def map_color(row, setting, condition):
    if condition and condition(row["wind"], row["dry"]):
        return EXTREME
    if not any(t["breach"] is not None for t in row[setting]["control"]):
        return QUIET
    return HOLD if held(row[setting]) else FAIL


def key(draw, x, y, items):
    for title, color in items:
        draw.rectangle((x, y + 5, x + 19, y + 21), fill=color, outline=SUB)
        label(draw, (x + 28, y), title, 18)
        x += round(draw.textlength(title, font_size=18)) + 58


def pick_window(output, rows):
    sheet = Image.new("RGB", (1740, 676), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (38, 23), "Where does a fire become an ember extreme?", 42, True)
    label(draw, (40, 83), "Same fire and defences in all three maps. Each square is one wind and grass-dryness setting.", 22, fill=SUB)
    panels = (
        ("Prepared defences", "Long embers off", "off", None),
        ("Two limits", "Very hard wind AND very dry grass", "two_limits", CONDITIONS["two_limits"]),
        ("Wind and dryness together", "Drier grass needs less wind", "combined", CONDITIONS["combined"]),
    )
    for i, (title, subtitle, setting, condition) in enumerate(panels):
        left = 30 + i * 570
        draw.rounded_rectangle((left, 142, left + 540, 567), radius=15, fill=BOARD)
        label(draw, (left + 19, 153), title, 26, True)
        label(draw, (left + 20, 190), subtitle, 18, fill=SUB)
        x, y = left + 49, 248
        for row in rows:
            gx = x + 19 * row["wind"]
            gy = y + 22 * (len(DRYNESS) - 1 - round(row["dry"] * 10))
            color = map_color(row, setting, condition)
            draw.rectangle((gx, gy, gx + 16, gy + 19), fill=color)
        label(draw, (left + 20, 222), "Driest grass", 16, True)
        label(draw, (left + 20, 492), "Damp grass", 16, True)
        label(draw, (x, 527), "Calm", 18, fill=SUB)
        label(draw, (x + 328, 527), "Hardest wind   →", 18, fill=SUB)
        if condition:
            count = sum(condition(row["wind"], row["dry"]) for row in rows)
            badge = f"{count} extreme settings"
            w = int(draw.textlength(badge, font_size=17)) + 28
            draw.rounded_rectangle((left + 518 - w, 215, left + 518, 240), radius=7, fill=EXTREME)
            label(draw, (left + 531 - w, 217), badge, 17, fill=INK)
    key(draw, 40, 585, (("At least one defence holds", HOLD), ("Neither defence holds", FAIL),
                        ("Control fire falls short", QUIET), ("Long embers possible", EXTREME)))
    label(draw, (41, 628),
          "The two-limits rule leaves six very fast settings where the defences already fail. The combined rule covers them.",
          20, fill=SUB)
    sheet.save(output / "pick_a_ember_window.png", optimize=True)


def time_word(tick):
    return f"{tick / TICKS_PER_SECOND:.1f} s"


def cell_at(cell):
    return ((cell[0] - VIEW[0]) * SCALE + SCALE // 2,
            (cell[1] - VIEW[1]) * SCALE + SCALE // 2)


def put_map(sheet, lane, x, y, route=False, flight=None):
    tile = frame(lane.sim, VIEW, SCALE)
    draw = ImageDraw.Draw(tile)
    top = (LANE_Y[0] - VIEW[1]) * SCALE
    bottom = (LANE_Y[1] - VIEW[1]) * SCALE
    for edge in (SAFE - WIDE_BREAK, SAFE):
        gx = (edge - VIEW[0]) * SCALE
        for gy in range(top, bottom, 12):
            draw.line((gx, gy, gx, gy + 6), fill="#fae6af", width=2)
    if route:
        a, b = cell_at(WALK_START)
        _, d = cell_at(WALK_END)
        draw.line((a, b, a, d), fill=INK, width=9)
        draw.line((a, b, a, d), fill=ROUTE, width=4)
        draw.ellipse((a - 6, b - 6, a + 6, b + 6), fill=ROUTE, outline=INK, width=2)
        draw.polygon(((a, d + 4), (a - 9, d - 8), (a + 9, d - 8)), fill=ROUTE)
    if flight:
        a, b = cell_at(flight.source)
        c, d = cell_at(flight.target)
        draw.line((a, b, c, d), fill=INK, width=6)
        draw.line((a, b, c, d), fill="#fff0ac", width=3)
        draw.ellipse((c - 10, d - 10, c + 10, d + 10), outline="#fff0ac", width=4)
    sheet.paste(tile, (x, y))


def pick_night(output, hot, extreme):
    condition = CONDITIONS["combined"]
    wind = HOT_WIND if hot else HOT_WIND - 1
    lane = trial_lane(wind, DRY, SEED, "none", DefenceTrace(), condition, smoke=PlumeSmoke(),
                      wide_break=True)
    flight = extreme.landing
    marks = (
        (0, "Warning appears" if hot else "No ember warning",
         "Dry gale. Embers may cross the break. Move across the wind." if hot else
         "Still dry and windy. The fire is moving fast."),
        (WALK_TICKS, "A walker clears the grass lane" if hot else "Same spot on the clock",
         "The turquoise arrow shows the nine-cell route across the wind." if hot else
         "The fire advances on the same seven-cell break."),
        (flight.tick, "First ember lights grass past the break" if hot else "No flame on the far side",
         "The pale line joins the ember's source and its landing." if hot else
         "At the time the ember landed in the other run, this side is clear."),
        (3600, "Fire spreads through the protected grass" if hot else "The break stops the fire",
         "The bare strip is still there. Fire has taken hold on both sides." if hot else
         "The ground beyond the same strip is still unburned at the check."),
    )
    sheet = Image.new("RGB", (1710, 1176), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (36, 20), "The night the break fails" if hot else "One step less wind, and the same break holds", 43, True)
    label(draw, (39, 78),
          f"Wind {wind} on the simulator scale, driest grass, same starting fire. Wind blows to the right.", 21, fill=SUB)
    for i, (tick, title, caption) in enumerate(marks):
        x, y = 40 + i % 2 * 833, 150 + i // 2 * 489
        lane.advance(ceil(tick / STEP) * STEP)
        color = EXTREME if hot and i in (0, 2) else ROUTE if hot and i == 1 else QUIET
        draw.rounded_rectangle((x, y - 29, x + 103, y + 3), radius=7, fill=color)
        label(draw, (x + 10, y - 26), time_word(tick), 21, True, INK if color != QUIET else "#ffffff")
        label(draw, (x + 118, y - 28), title, 22, True)
        put_map(sheet, lane, x, y + 12, route=hot and i == 1, flight=flight if hot and i == 2 else None)
        label(draw, (x, y + 421), caption, 18, fill=SUB)
    key(draw, 42, 1101, (("Flame", FLAME), ("Bare ground", PALETTE[Fuel.BARE]),
                         ("Grass", PALETTE[Fuel.DRY]), ("Burned ground", PALETTE[Fuel.BURNED]),
                         ("Smoke", SMOKE), ("Cyan edge marks harmful smoke", ALERT)))
    label(draw, (42, 1140),
          "Offline model. The warning text is a mockup. The seven-cell break is in place before the fire starts.",
          18, fill=SUB)
    filename = "pick_b_extreme_night.png" if hot else "pick_c_break_holds.png"
    sheet.save(output / filename, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("sweep", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    pick_window(args.output, json.loads(args.sweep.read_text()))
    extreme = run_trial(HOT_WIND, DRY, SEED, "none", 3600, CONDITIONS["combined"], wide_break=True)
    for hot in (True, False):
        pick_night(args.output, hot, extreme)


if __name__ == "__main__":
    main()
