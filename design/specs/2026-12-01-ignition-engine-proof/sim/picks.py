"""One decision per picture, with matched snapshots and scales."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

from PIL import Image, ImageDraw

from draw import ALERT, BG, FLAME, HOT, PALETTE, SUB, arrow, frame, label, shade
from engines import ENGINES
from experiments import DRYNESS, WINDS, defence_class
from gas import HARM
from metrics import PLUME_TICK, plume_scene
from model import Fuel
from scenarios import SCENARIOS, run_scene

FIRE = {"dies": "#393f4c", "creeps": "#406f90", "runs": "#bf783e", "outruns": "#e5bf70"}
DEFENCE = {"no pressure": "#393f4c", "both hold": "#198175", "water holds": "#3d75af",
           "back-burn holds": "#8669a4", "mixed": "#b87f47", "both breach": "#a94351"}


def key(draw, x, y, items, size=17, minimum=0):
    for title, color in items:
        draw.rectangle((x, y + 4, x + 19, y + 21), fill=color, outline=SUB)
        label(draw, (x + 28, y), title, size)
        x += max(minimum, round(draw.textlength(title, font_size=size)) + 57)


def pick_front(output):
    scene = next(scene for scene in SCENARIOS if scene.key == "turn")
    scene = replace(scene, view=(25, 66, 144, 208), frames=(2090, 4800))
    scale = 4
    x0, y0, x1, y1 = scene.view
    width, height = (x1 - x0) * scale, (y1 - y0) * scale
    sheet = Image.new("RGB", (2 * width + 94, 2 * height + 241), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (28, 17), "Which front reads the wind turn?", 34, True)
    label(draw, (29, 62), "Same grass, starting line and clock. Wind turns from east to south at tick 2,100.", 19, fill=SUB)
    for i, (title, key_name) in enumerate((("A–C  Wind-biased vanilla fire", "a"),
                                           ("D–E  Kernel moving edge", "d"))):
        x = 28 + i * (width + 38)
        label(draw, (x, 100), title, 23, True)
        _, fire, _ = ENGINES[key_name]
        j = 0
        for sim in run_scene(scene, fire()):
            y = 154 + j * (height + 36)
            label(draw, (x, y - 25),
                  "Tick 2,090   just before the turn" if j == 0 else "Tick 4,800   45 seconds after", 16)
            arrow(draw, (x + width - 90, y - 31), scene.wind(sim.tick))
            sheet.paste(frame(sim, scene.view, scale, exposure=False, compare_front=True), (x, y))
            j += 1
    key(draw, 28, sheet.height - 27, [("Grass", PALETTE[Fuel.DRY]), ("Flame", FLAME),
        ("Hot fuel behind the edge", HOT), ("Burned", PALETTE[Fuel.BURNED])])
    sheet.save(output / "pick_a_fire_front.png", optimize=True)


def pick_plume(output):
    view = (41, 96, 154, 129)
    scale = 4
    width, height = (view[2] - view[0]) * scale, (view[3] - view[1]) * scale
    sheet = Image.new("RGB", (4 * width + 128, height + 227), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (26, 17), "Which smoke shape gives you a route around it?", 32, True)
    label(draw, (28, 60), "Strong wind east · same 3 × 3 source held steady for 60 seconds", 19, fill=SUB)
    names = ("Gas grid", "Fine Field", "Plumes and Rooms", "Coarse air graph")
    for i, (key_name, name) in enumerate(zip("abcd", names)):
        x = 26 + i * (width + 25)
        _, _, factory = ENGINES[key_name]
        sim = plume_scene(factory())
        label(draw, (x, 103), f"{key_name.upper()}  {name}", 21, True)
        arrow(draw, (x + width - 93, 128), sim.wind(PLUME_TICK))
        sheet.paste(frame(sim, view, scale), (x, 161))
    key(draw, 28, height + 179, [("Trace smoke", shade(PALETTE[Fuel.DRY], .03)),
        ("At harm threshold", shade(PALETTE[Fuel.DRY], HARM)),
        ("Dense smoke", shade(PALETTE[Fuel.DRY], .8)), ("Harm edge", ALERT), ("Source", "#ffe09c")])
    label(draw, (28, height + 204), "Density is at breathing height. Each cell is 4 pixels wide. Pairing E uses the same plume as C.", 16, fill=SUB)
    sheet.save(output / "pick_b_plume.png", optimize=True)


def grids(draw, x, y, rows, colors, classify):
    w, h = 23, 23
    n = len(DRYNESS)
    for row in rows:
        col = row["wind"]
        level = round(row["dry"] * 10)
        a, b = x + col * w, y + (n - 1 - level) * h
        draw.rectangle((a, b, a + w - 2, b + h - 2), fill=colors[classify(row)])
    for j in (0, 2, 4, 6, 8, 10):
        label(draw, (x - 30, y + (n - 1 - j) * h + 2), f"{j / 10:.1f}", 15, fill=SUB)
    for wind in range(0, WINDS[-1] + 1, 4):
        label(draw, (x + wind * w + 2, y + h * n + 3), f"{wind:d}", 15, fill=SUB)


def pick_windows(output, sweep):
    sheet = Image.new("RGB", (1370, 1204), BG)
    draw = ImageDraw.Draw(sheet)
    label(draw, (28, 17), "Where can the crew hold the line?", 33, True)
    label(draw, (29, 61), "Dryness 0–1 on each vertical axis. Wind strength 0–24 on each horizontal axis.", 19, fill=SUB)
    for i, (name, rule) in enumerate((("A–C  Wind-biased vanilla fire", "vanilla"),
                                     ("D–E  Kernel moving edge", "edge"))):
        x = 68 + 670 * i
        label(draw, (x, 100), name, 24, True)
        label(draw, (x, 137), "Open grass spread · spotting off", 17, fill=SUB)
        grids(draw, x, 165, sweep[rule], FIRE, lambda row: row["regime"])
        label(draw, (x, 498), "Anchored water line or back-burn · spotting on", 17, fill=SUB)
        grids(draw, x, 526, sweep[rule], DEFENCE, defence_class)
        label(draw, (x, 808), "Same water line and back-burn · spotting off", 17, fill=SUB)
        grids(draw, x, 836, sweep[rule], DEFENCE, lambda row: defence_class(row, "_off"))
    key(draw, 68, 448, [("Dies", FIRE["dies"]), ("Creeps", FIRE["creeps"]),
        ("Runs", FIRE["runs"]), ("Outruns a walker", FIRE["outruns"])])
    key(draw, 68, 1127, [(name.title(), color) for name, color in DEFENCE.items()])
    label(draw, (68, 1166), "Hold = every pressuring seed held. Breach = both lines failed in every pressuring seed.", 17, fill=SUB)
    sheet.save(output / "pick_c_fightable_windows.png", optimize=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--sweep", type=Path)
    args = parser.parse_args()
    pick_front(args.output)
    pick_plume(args.output)
    if args.sweep:
        pick_windows(args.output, json.loads(args.sweep.read_text()))


if __name__ == "__main__":
    main()
