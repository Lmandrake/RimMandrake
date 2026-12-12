#!/usr/bin/env python3
"""Round two monitor proposal. Shared screen animation on four independent housings.

The current generated contact sheet is kept unchanged in round_two/monitor_bodies.png.
Each quadrant maps to the existing monitor's one-cell draw quad; screens use ONE
102 x 76 pixel animation, mapped into three measured glass apertures per housing. Nothing installs.
"""
from functools import lru_cache
from pathlib import Path
import sys

from PIL import Image, ImageDraw

import scene_options as S

HERE = Path(__file__).resolve().parent
BODY_EDGE = 627
SCREEN_W, SCREEN_H = 102, 76
# The same animation is mapped onto each body's measured glass aperture. The
# surrounding bezel belongs to the housing; it is never part of the animation.
SCREEN_RECTS = (
    ((127, 188, 240, 274), (263, 187, 374, 274), (400, 187, 508, 274)),
    ((126, 188, 231, 273), (264, 188, 369, 273), (402, 188, 507, 273)),
    ((107, 147, 232, 239), (255, 147, 381, 239), (404, 147, 529, 239)),
    ((109, 158, 222, 243), (254, 158, 369, 243), (400, 158, 509, 243)),
)
STATES = ("normal", "undersupply", "oversupply", "warning")


@lru_cache(maxsize=1)
def bodies():
    im = Image.open(HERE / "round_two" / "monitor_bodies.png").convert("RGBA")
    # As in scene_options.render: remove sub-visible generation dust, retain real alpha.
    im.putalpha(im.getchannel("A").point(lambda a: 0 if a < 24 else a))
    return tuple(S.quad(im, i) for i in range(4))


def screen_bank(state="normal", t=0.0):
    """Liquid circuit, pressure trend and alarms. Reused without style-specific pixels."""
    if state not in STATES:
        raise ValueError(state)
    cyan = (102, 211, 216, 255)
    amber = (245, 184, 66, 255)
    red = (255, 88, 84, 255)
    green = (137, 217, 155, 255)
    ink = (20, 31, 36, 255)
    active = red if state == "warning" else amber if state != "normal" else green
    out = []
    for i in range(3):
        background = (17, 53, 60, 255) if i == 0 else (24, 44, 30, 255) if i == 1 else (42, 23, 25, 255) if state == "warning" else (22, 42, 30, 255)
        im = Image.new("RGBA", (SCREEN_W, SCREEN_H), background)
        d = ImageDraw.Draw(im)
        d.line((6, 16, 95, 16), fill=(55, 77, 79, 255), width=1)
        # These short words are at the inspection size; bold shapes carry play zoom.
        d.text((5, 3), ("LIQUID", "PRESSURE", "ALARMS")[i], font=S.font(10), fill=cyan)
        if i == 0:
            color = amber if state == "oversupply" else cyan
            d.line((8, 39, 88, 39), fill=color, width=12)
            for x in (17, 45, 73):
                dx = int(t * 18) % 12
                d.polygon(((x+dx, 34), (x+dx+7, 39), (x+dx, 44)), fill=ink)
            d.rectangle((13, 50, 31, 67), outline=cyan, width=4)
            d.rectangle((59, 50, 86, 67), outline=cyan, width=4)
            d.line((22, 39, 22, 50), fill=cyan, width=3)
            d.line((72, 39, 72, 50), fill=cyan, width=3)
        elif i == 1:
            d.line((9, 24, 9, 65, 94, 65), fill=(83, 103, 102, 255), width=1)
            height = {"normal": 40, "undersupply": 14, "oversupply": 65, "warning": 26}[state]
            for x in range(15, 90, 12):
                y = int(64-height*0.55 + ((x//12)%2)*4)
                d.rectangle((x, y, x+7, 63), fill=active)
            d.line((12, 31, 94, 31), fill=amber, width=1)
        else:
            blink = state == "warning" and (t % 1.0) < 0.5
            if state == "normal":
                d.ellipse((28, 24, 72, 67), fill=green)
                d.line((38, 45, 47, 55, 64, 34), fill=ink, width=6)
            else:
                color = red if state == "warning" else amber
                d.rectangle((3, 20, 98, 73), fill=(134, 35, 37, 255) if blink else (64, 44, 23, 255))
                d.polygon(((51, 24), (76, 66), (26, 66)), fill=color)
                d.line((51, 37, 51, 51), fill=ink, width=5)
                d.ellipse((49, 56, 53, 60), fill=ink)
        out.append(im)
    return tuple(out)


def console(look, state="normal", t=0.0):
    im = bodies()[look].copy()
    for screen, (x0, y0, x1, y1) in zip(screen_bank(state, t), SCREEN_RECTS[look]):
        im.alpha_composite(screen.resize((x1-x0, y1-y0), Image.Resampling.LANCZOS), (x0, y0))
    return im


def row(state="normal", t=0.0, cell=256):
    return S.board([(look, S.on_ground(console(i, state, t).resize((cell, cell), Image.Resampling.LANCZOS), cell+24, cell+24))
                    for i, look in enumerate(S.LOOKS)])


def main(argv):
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for i, look in enumerate(S.LOOKS):
        console(i).save(out / ("monitor_%s.png" % look.lower()))
    row(cell=360).save(out / "monitor.png")
    S.stack([S.board([(state, row(state, 0.25, 200))]) for state in STATES]).save(out / "monitor_states.png")
    frames = [row("warning", i/8, 180) for i in range(16)]
    frames[0].save(out / "monitor_moving.gif", save_all=True, append_images=frames[1:], duration=125, loop=0)
    print(out / "monitor.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
