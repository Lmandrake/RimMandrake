#!/usr/bin/env python3
"""The one pick sheet for the faults of look of the FlowWorks 0.2.0 walk (2026-12-12). Nothing here ships.

    python3 scene_options.py SHOW/pieces ; python3 fountain_options.py SHOW/fountain ; python3 sheet.py SHOW

SHOW holds pieces/ and fountain/ (the two renderers' output); the page is written to SHOW.
"""
from __future__ import annotations

import html
import shutil
import sys
from pathlib import Path

from PIL import Image

import scale_boards
import scene_options as S

PAGE = "flowworks_walk_looks_PICK.html"

CSS = """body{background:#2a211a;color:#f1e3cd;font:17px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1500px;padding:20px}
h1{color:#ffd58a;font-size:28px}h2{color:#ffd58a;border-top:3px solid #6b4a2c;padding-top:18px;margin-top:40px;font-size:24px}
img{max-width:100%;height:auto;display:block;margin:10px 0;border:1px solid #5a4330}
.pick{background:#3a2c20;border-left:6px solid #d98b3a;padding:10px 14px}.moving{display:flex;gap:14px;flex-wrap:wrap}
.moving figure{margin:0}.moving img{width:384px}figcaption{color:#ffe1a0;font-weight:700}a{color:#ffc56a}"""


def fountain_stills(show):
    now = S.shot(11)
    f = show / "fountain"
    k = 700 / now.height
    ims = [("now", now.resize((int(now.width * k), 700), Image.LANCZOS))]
    for key in "ABC":
        ims.append((key, Image.open(f / ("fountain_%s_designA_full.png" % key)).convert("RGBA").resize((466, 700), Image.LANCZOS)))
    S.board(ims).save(show / "img" / "fountain_compare.png")
    gauge = [("%s: %s" % (key, label), Image.open(f / ("fountain_%s_designA_%s.png" % (key, name))).convert("RGBA").resize((300, 450), Image.LANCZOS))
             for key in "ABC" for name, label in (("half", "45% supply"), ("trickle", "trickle"))]
    S.board(gauge).save(show / "img" / "fountain_low_supply.png")
    others = [("%s: %s" % (key, name), Image.open(f / ("fountain_%s_design%s_full.png" % (key, d))).convert("RGBA").resize((300, 450), Image.LANCZOS))
              for key in "ABC" for d, name in (("B", "spout pillar"), ("C", "cairn spring"))]
    S.board(others).save(show / "img" / "fountain_other_designs.png")


def img(name, alt):
    return '<img src="img/%s" alt="%s">' % (name, html.escape(alt))


def section(title, pick, *body):
    return "<h2>%s</h2><p class=pick>%s</p>%s" % (title, pick, "".join(body))


def scale(name):
    return "<p>True size beside a vanilla colonist, at close zoom and at play zoom:</p>" + img("scale_%s.png" % name, name + " at true size")


def page():
    gifs = "".join('<figure><figcaption>%s</figcaption><img src="img/fountain_%s_moving.gif" alt="fountain %s moving"></figure>' % (t, k, k)
                   for k, t in (("A", "A: painted water (Codex's advice)"), ("B", "B: see-through ribbons"), ("C", "C: bold, chunky")))
    parts = [
        "<h1>FlowWorks 0.2.0 walk: your looks, one pick each</h1>",
        "<p>Every option is an offline picture. <b>Nothing is installed.</b> Each new option passed a Codex judge that did not draw it. "
        "Under each heading, tell me your pick by the heading's name (or none). Each piece ends with its options at true size beside "
        "a vanilla colonist.</p>",
        "<p class=pick>Already fixed, no pick needed (not yet seen in the game): the tar refinery and desalination plant are no longer "
        "stretched; \"Desal plant\" now reads \"Desalination plant\"; the fixed pale-blue panels in the two fountain basins are gone.</p>",
        section("Fountain water", "Pick A, B or C. All three: real falls in place of the sprinkle dots, a broad pour at the lip in place "
                "of the triangle, a splash and rings at each foot. The jet still rises with its supply and never above its maximum head.",
                '<div class=moving>%s</div>' % gifs, img("fountain_compare.png", "fountain now, A, B, C"),
                "<p>At 45% supply and at a trickle:</p>", img("fountain_low_supply.png", "low supply"),
                "<p>The other two fountains:</p>", img("fountain_other_designs.png", "other fountains"), scale("fountain")),
        section("Buried pipe in the pit (station 92)", "Pick A or B for the pipe where it crosses the pit: A takes the brown sleeves "
                "away; B swaps them for a thin flange at each wall.", img("pit_pipe.png", "pit pipe options"), scale("pit_sleeves")),
        section("Buried pipe where it goes underground", "Yes or no to A: where a surface pipe becomes a buried pipe, it turns down "
                "into a collar in the ground, in all four pipe styles. Today it just stops.", img("pit_end.png", "buried end option"),
                scale("pit_end")),
        section("Pipe network monitor", "Pick A, B or C. Each comes in the four pipe looks and gets the same style picker as the other "
                "FlowWorks buildings.", img("monitor.png", "monitor options"), scale("monitor")),
        section("Wrecked pumping station and wrecked detox works", "Pick A or B for each: the same wreck with no green plants. "
                "A is rust, salt and tar; B adds sand and dead brown weed.", img("works_wrecked.png", "wrecked works"), scale("works")),
        section("Desalination plant, four true facings", "Yes or no, for the wrecked and the refurbished plant. Each side is now "
                "drawn as that side. The kludged plant is not offered yet: in its new set the east and the west view both put the "
                "boiler in front, so they cannot be two sides of one machine; its east view is being drawn again.",
                img("desal.png", "desalination facings"), scale("desal")),
        section("Tar refinery, four true facings", "Yes or no to A. No new drawing: A is the set you passed on 30 November, "
                "never installed. Drawn as it is, it fits the 2 by 4 footprint only with the long side to the south (4 wide, 2 deep; "
                "east and west 2 wide, 4 deep). The refinery turns, so every placement stays possible. Each view stands on its "
                "footprint outline, all drawn %.1f squares across, nothing stretched." % S.TAR_DRAW,
                img("tar.png", "tar refinery facings"), scale("tar")),
        section("Hose reel feed (station 83)", "Pick A or B: the pipe's own style, ending in a collar at the middle of the reel's base.",
                img("reel.png", "reel feed options"), scale("reel")),
        section("Steel jetty (station 75), scrapper style", "Yes or no to A: riveted plate and grating. The other three styles already "
                "read as steel and stay.", img("jetty.png", "steel jetty option"), scale("jetty")),
        section("Timber bridge fences (station 69)", "Yes or no to A: the posts lean out from the deck, and the knee braces that made "
                "them read as leaning in are gone. All four looks draw the rail the same way. The steel bridges already lean out.",
                img("fences.png", "timber fence options"), scale("fences")),
    ]
    return "<!doctype html><meta charset=utf-8><title>FlowWorks walk looks</title><style>%s</style>%s" % (CSS, "".join(parts))


def main(argv):
    show = Path(argv[0])
    (show / "img").mkdir(parents=True, exist_ok=True)
    fountain_stills(show)
    scale_boards.main([str(show)])
    for name in ("pit_pipe", "pit_end", "monitor", "works_wrecked", "desal", "tar", "reel", "jetty", "fences"):
        shutil.copyfile(show / "pieces" / (name + ".png"), show / "img" / (name + ".png"))
    for key in "ABC":
        shutil.copyfile(show / "fountain" / ("fountain_%s_moving.gif" % key), show / "img" / ("fountain_%s_moving.gif" % key))
    (show / PAGE).write_text(page(), encoding="utf-8")
    print(show / PAGE)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
