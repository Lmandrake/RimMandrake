#!/usr/bin/env python3
"""look.py - one page for a person: the pictures of the names on the globe, before and after, and the full list of names.

    python3 look.py <folder with the pictures> [--save "<name of the stamped save>"] [--note "<a line under the title>"]...

The folder holds before_<view>.png and after_<view>.png of prove_world_names_live.py in live/, and may hold regions.png (maps.py)
and work/mock_*.png. The page is written as look.html into that folder; it names its pictures by their place beside it.
"""
import argparse
import csv
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = (("whole_day", "The whole globe, day side"), ("whole_dusk", "The whole globe, the edge of night"), ("whole_night", "The whole globe, night side"),
         ("whole_far_day", "Farther out, day side: the names begin to leave (camera height 860; gone at 1000)"),
         ("middle_day", "Middle height, day side"), ("middle_scald", "Middle height, the Scald"), ("middle_dusk", "Middle height, the edge of night"),
         ("middle_night", "Middle height, night side"),
         ("close_day", "Close, day side: the peak Cloudthief"), ("close_scald", "Close, the ring of the Scald"), ("close_dusk", "Close, the Fever Wood"),
         ("close_night", "Close, night side"))
KIND = {"sea": "sea", "sand": "desert", "land": "land", "wood": "forest", "range": "range", "ice": "ice", "dark": "dark land", "summit": "summit"}
TIER = {1: "the whole globe", 2: "the middle", 3: "close"}
SOURCE = {"lore": "the lore fixed it", "kept": "kept from the old map", "new": "new"}
CSS = """body{background:#1b1815;color:#e8e0d2;font:16px/1.5 Georgia,serif;margin:0 auto;max-width:1500px;padding:24px}
h1{font-weight:normal;letter-spacing:.04em}h2{font-weight:normal;border-bottom:1px solid #5a4d3c;margin-top:44px;padding-bottom:4px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:10px 0 30px}.pair figure,.one figure{margin:0}
img{width:100%;border:1px solid #3a3229;display:block}figcaption{color:#b9ac97;font-size:14px;padding-top:4px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #3a3229;padding:5px 10px;text-align:left;vertical-align:top}
th{color:#b9ac97;font-weight:normal}td.n{white-space:nowrap;font-variant:small-caps;letter-spacing:.06em;font-size:18px}td.sea{font-style:italic;font-variant:normal;letter-spacing:0}
.note{color:#b9ac97}code{color:#d8c7a0}"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--save", default="")
    ap.add_argument("--note", action="append", default=[])
    a = ap.parse_args(argv)
    e = html.escape
    has = lambda rel: os.path.exists(os.path.join(a.folder, rel))
    with open(os.path.join(HERE, "regions.csv"), encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["kind"]]
    with open(os.path.join(HERE, "labels.json"), encoding="utf-8") as fh:
        tiles = {l["name"]: l["tiles"] for l in json.load(fh)}
    out = ["<!doctype html><meta charset='utf-8'><title>The names of lands and seas on the world map</title><style>%s</style>" % CSS,
           "<h1>The names of lands and seas on the world map of Ash'karr</h1>",
           "<p>%d names, made again from the planet as it is today. Each lies on the land or sea that it names; each is sized to its land and never "
           "tall on the screen; lands in spaced capitals, seas in italic; dark ink in the light and pale ink in the dark. All names are gone from orbit "
           "(camera height 1000), together with the seals of the settlements.</p>" % len(rows)]
    out += ["<p class='note'>%s</p>" % e(n) for n in a.note]
    if a.save:
        out.append("<p>The save with the new names: <code>%s</code>. Mod Settings of Baroque Biomes: <i>Planet: names of lands and seas in map lettering</i> "
                   "(on by default; off gives the names of the game) and <i>Size of the names</i> (60%% to 160%%).</p>" % e(a.save))
    out.append("<h2>Before and after</h2><p class='note'>Left: the old names as the game writes them. Right: the new names in the new lettering. The same camera.</p>")
    for key, title in VIEWS:
        b, c = "live/before_%s.png" % key, "live/after_%s.png" % key
        if not has(c):
            continue
        out.append("<h3>%s</h3>" % e(title))
        if has(b):
            out.append("<div class='pair'><figure><a href='%s'><img src='%s'></a><figcaption>before</figcaption></figure>"
                       "<figure><a href='%s'><img src='%s'></a><figcaption>after</figcaption></figure></div>" % (b, b, c, c))
        else:
            out.append("<div class='one'><figure><a href='%s'><img src='%s'></a><figcaption>after</figcaption></figure></div>" % (c, c))
    if has("regions.png"):
        out.append("<h2>Which tiles each name holds</h2><p class='note'>Day side left, night side right. Each name on its own line of letters, as the "
                   "tool set it; the colours are the biomes.</p><div class='one'><figure><a href='regions.png'><img src='regions.png'></a></figure></div>")
    mocks = [m for m in ("work/styles_globe.png", "work/mock_globe_garamond-halo.png", "work/mock_scald_garamond-halo.png") if has(m)]
    if mocks:
        out.append("<h2>The mock pictures that the lettering was chosen from</h2><p class='note'>Drawn over two real pictures of the globe before anything "
                   "was built: four styles, then the chosen one (EB Garamond, with a soft glow).</p>")
        out += ["<div class='one'><figure><a href='%s'><img src='%s'></a></figure></div><p></p>" % (m, m) for m in mocks]
    out.append("<h2>The full list of names</h2><table><tr><th>name</th><th>what</th><th>read from</th><th>tiles</th><th>where it comes from</th><th>why</th></tr>")
    for r in rows:
        out.append("<tr><td class='n%s'>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            " sea" if r["kind"] == "sea" else "", e(r["name"]), KIND[r["kind"]], TIER[int(r["tier"])], tiles.get(r["name"], "none"), SOURCE[r["source"]], e(r["why"])))
    out.append("</table>")
    path = os.path.join(a.folder, "look.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print("%s: %d names, %d views with a picture" % (path, len(rows), sum(1 for k, _ in VIEWS if has("live/after_%s.png" % k))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
