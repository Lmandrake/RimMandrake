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
        section("Desalination plant, four true facings", "Yes or no. Each side is now drawn as that side, at all three levels.",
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
    if "--round-two" in argv:
        result = main_round_two(show)
        if "--standalone" in argv:
            standalone_copy(show / PAGE, Path(argv[argv.index("--standalone") + 1]))
        return result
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


def main_round_two(show):
    """Rebuild the four commissioned scene rows. These pictures are not installable art slots."""
    import json
    import fountain_options as F
    import monitor_options as M

    target = show / "img"
    target.mkdir(parents=True, exist_ok=True)
    M.main([str(show / "pieces")])
    S.station_92_round_two().save(show / "pieces" / "pit_pipe.png")
    S.station_92_end_round_two().save(show / "pieces" / "pit_end.png")
    S.pit_round_two(True).save(show / "pieces" / "pit_scene.png")
    for name in ("monitor.png", "monitor_states.png", "monitor_moving.gif", "pit_pipe.png", "pit_end.png", "pit_scene.png"):
        shutil.copyfile(show / "pieces" / name, target / name)
    # Every fountain state has the same pixel bounds; neither the high jet nor wind is shrunk to fit.
    labels = (("trickle", "10% supply"), ("half", "45% supply"), ("full", "100% supply"),
              ("very_high", "400% supply"), ("wind", "wind to the right"), ("strong_wind", "strong wind to the right"))
    for design in "ABC":
        states = []
        for state, caption in labels:
            source = show / "fountain" / ("fountain_R2_design%s_%s.png" % (design, state))
            im = Image.open(source).convert("RGB")
            states.append((caption, im.resize((333, 420), Image.LANCZOS)))
        S.board(states).save(target / ("fountain_design%s.png" % design))
        for state in ("full", "strong_wind", "very_high"):
            name = "fountain_R2_design%s_%s.gif" % (design, state)
            shutil.copyfile(show / "fountain" / name, target / name)
    scale_boards.main([str(show), "--round-two"])
    shutil.copyfile(show / "fountain" / "fountain_R2_rim_geometry.png", target / "fountain_R2_rim_geometry.png")
    (show / PAGE).write_text(page_round_two(), encoding="utf-8")
    # Source scale is recorded independently of the browser's fit-to-window image width.
    facts = {"fountain": {"bounds": F.ROUND_TWO_BOUNDS, "pixels_per_cell": F.ROUND_TWO_PX_PER_CELL,
                          "dry_quad_cells": [1, 1.5], "source": "RM_Fountains.xml drawSize; fountain_options.py fixed canvas bounds"},
             "monitor": {"canvas_px": [M.BODY_EDGE, M.BODY_EDGE], "draw_size_cells": [1, 1],
                         "source": "Defs/Machinery/RM_LiquidLogistics.xml RM_CentralMonitor drawSize (1,1); proposed housing uses same quad"},
             "pit": {"pixels_per_cell": S.PIT_SCENE_PX_PER_CELL, "surface_y": S.SURFACE_PIPE_Y,
                     "collar_entry_y": S.COLLAR_ENTRY_Y, "buried_y": S.PIT_PIPE_Y,
                     "wall_depth_pixels": S.PIT_DROP_PX, "lowered_pixels": S.PIT_PIPE_Y-S.SURFACE_PIPE_Y,
                     "source": "station 92 screenshot: original pipe tile spacing and exposed wall depth"},
             "colonist": {"source": "scale_panel.human_sprite: Core body + Cloth shirt + head + Mop hair", "mesh_cells": 1.5},
             "nothing_installed": True}
    (show / "scale_facts.json").write_text(json.dumps(facts, indent=2)+"\n")
    print(show / PAGE)
    return 0


def page_round_two():
    def picture(name, alt):
        return '<a href="img/%s" target="_blank">%s</a>' % (name, img(name, alt))

    fountain = []
    for design, title in (("A", "Tiered bowl"), ("B", "Spout pillar"), ("C", "Cairn spring")):
        fountain += ["<h3>%s</h3>" % title, picture("fountain_design%s.png" % design, title + " supply and wind states"),
                     '<div class=moving>' + "".join('<figure><figcaption>%s</figcaption>%s</figure>' %
                      (label, picture("fountain_R2_design%s_%s.gif" % (design, state), title + " " + label))
                      for state, label in (("full", "100% supply, calm"), ("strong_wind", "strong wind"), ("very_high", "400% supply, calm"))) + "</div>"]
    parts = ["<h1>FlowWorks walk looks — round two</h1>",
             "<p>Four revised picture rows from your 7:40 AM card. <b>Nothing is installed.</b> Tell me what still needs changing "
             "under each heading, or accept the revised set. Independent judges inspected the pictures before this sheet was offered. "
             "Click any picture to see its full resolution. The scale panels show 128 and 32 pixels per cell beside a vanilla colonist.</p>",
             section("Fountain water", "Accept this ribbon-water set, or describe what needs another redraw. "
                     "The three fountain designs are one set. Each shows trickle, 45%, full and very high supply, then two wind strengths. "
                     "The water fills the carved outlets; free water blows downwind. Wind and very high supply are separate examples.",
                     "<p>At 45% supply the rising jets are shorter. At 400% supply the bowl and pillar throw higher plumes, and the cairn carries more water and foam. "
                     "Wind bends the free water; strong wind carries water onto the ground beyond the basin.</p>",
                     picture("fountain_R2_rim_geometry.png", "Dry carved rim beside its full ribbon flow"),
                     *fountain, picture("scale_fountain.png", "All fountain designs and states at true scale")),
             section("Pipe network monitor", "Accept all four control panels together, or describe what needs another redraw. "
                     "Scrapper, industrial, modern and futuristic are the four build styles of the same device, not competing picks.",
                     picture("monitor.png", "Four distinct control panels with one screen layout"),
                     "<p>One shared three-screen animation: liquid flow, pressure, alarms. Sample states below show normal flow, "
                     "undersupply, oversupply and a warning. These are offline animation sketches.</p>",
                     picture("monitor_states.png", "Shared screen states"), picture("monitor_moving.gif", "The same warning animation in all styles"),
                     picture("scale_monitor.png", "Monitors beside a vanilla colonist at true scale")),
             section("Buried pipe in the pit", "Accept the rough rock openings, or describe what needs another redraw. "
                     "The pipe disappears under chipped rock at each wall. The crossing is lower than the surface pipe.",
                     picture("pit_pipe.png", "Rough holes and lowered pipe in the pit"),
                     picture("scale_pit_sleeves.png", "Pit crossing at true scale")),
             section("Buried pipe where it goes underground", "The collar follows your yes. Review the alignment: "
                     "the surface pipe turns down into the collar; the pipe in the pit is drawn lower on the screen. "
                     "Describe any remaining fault in this picture.",
                     picture("pit_end.png", "Accepted collars in all four styles with the lower pipe in context"),
                     picture("scale_pit_end.png", "Collars and lower crossing beside a vanilla colonist")),
             "<p>Only these four rows are reopened here. The other picks from the earlier sheet are recorded in your card. "
             "This sheet offers offline scene drawings; installing a chosen look is a later act.</p>"]
    return "<!doctype html><html lang=en><meta charset=utf-8><title>FlowWorks looks — round two</title><style>%s</style><body>%s</body></html>" % (CSS, "".join(parts))


def standalone_copy(source, destination):
    """One durable offline file: all pictures travel with the sheet, independent of the scratch clone."""
    import base64
    import re

    def embedded(match):
        attr, name = match.groups()
        if attr == "href":
            return 'href="#detail"'
        path = source.parent / "img" / name
        kind = "image/gif" if path.suffix == ".gif" else "image/png"
        return 'src="data:%s;base64,%s"' % (kind, base64.b64encode(path.read_bytes()).decode("ascii"))

    page = re.sub(r'(src|href)="img/([^\"]+)"', embedded, source.read_text())
    viewer = """<style>#detail{background:#2a211a;color:#fff;max-width:96vw;max-height:94vh}
#detail .viewport{overflow:auto;max-height:82vh}#detail img{max-width:none;width:auto;margin:0}
#detail button{font:18px system-ui;padding:8px 20px}</style>
<dialog id="detail"><button type="button">Close</button><div class="viewport"><img alt="Full resolution picture"></div></dialog>
<script>(()=>{const box=document.getElementById('detail');box.querySelector('button').onclick=()=>box.close();
document.querySelectorAll('a img').forEach(im=>im.addEventListener('click',ev=>{ev.preventDefault();
box.querySelector('img').src=im.src;box.querySelector('img').alt=im.alt;box.showModal();}));})();</script>"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page.replace("</body>", viewer + "</body>"), encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
