#!/usr/bin/env python3
"""The tar refinery's one story across four levels: each large place on the part map, and its form at each level.

Item RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY. The owner, about 6:30 AM PST 2026-11-30: "Each of the
levels must immediately read loudly of their state, and NONE of them should pass for the Pristine version."

The machine is the part map of the run of 2026-11-29 (`PARTS` in ../../NextArt_2026-11-29/tar_refinery_three_states/
geometry.py): the same parts in the same cells, the same camera. A STORY SITE is one place on that machine. Each site has
one form at Wrecked, one at Kludged and one at Repaired: the Wrecked wound, the wrong fix of that wound, and the
wrong-coloured patch or bulge that seals it. Unlike the run of 2026-11-29, the sites are large and many, and each level
also repaints the whole surface (SURFACE): no pixel of the pristine picture is kept.

    story.py      -> story_table.json / story_table.md (which site shows where, in each facing), story_map.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "NextArt_2026-11-29/tar_refinery_three_states"
sys.path.insert(0, str(OLD))
import geometry as G  # noqa: E402  (the part map, the camera and the renderer of 2026-11-29)

LEVELS = ["Wrecked", "Kludged", "Repaired"]
VIEWS = G.VIEWS

# The whole surface at each level: what every part shows that no site names.
SURFACE = {
    "Wrecked": ("The WHOLE machine is an ancient, scavenged, abused wreck that has survived a devastating attack: almost "
                "all the paint is gone; deep orange-brown rust and corrosion cover every steel surface; black soot, "
                "scorch and old tar stains run down every part; every shell is dented; nothing shines and no lamp is lit. "
                "Parts are missing, so the outline of the machine is broken and gappy. It is utterly dead, a broken "
                "memory of the machine, holding only enough of its shape to show what it was."),
    "Kludged": ("The SAME wreck forced back to work with the wrong things: rust stays everywhere that no fix covers; every "
                "fix is plainly the wrong part, of the wrong colour, size and age, bolted, strapped, wired and taped on; "
                "loose cables and hoses run between the parts. It works, badly: a few small added lamps are lit, a dull "
                "orange glow shows through the holes that are still open, grey smoke and steam escape from them, and "
                "black tar leaks and drips from joints into pools on the skid."),
    "Repaired": ("The SAME machine, whole and closed again, but plainly mended by people who did not understand it: every "
                 "surface is a patchwork of plates in several mismatched colours and finishes (olive-green primer, "
                 "rust-orange primer, bare galvanised steel, faded blue), with thick lumpy weld beads; the original "
                 "cream, grey and black paint survives only in pieces between the patches; clumsy boxy bulges stand out "
                 "where messy repairs are boxed in. No leaks, no smoke, no straps or open holes: the insides are inside "
                 "again. It is clean and working, and still reads at a glance as wrong, nothing like the factory-new "
                 "machine."),
}

# compass in degrees: right end 0, back 90, left end 180, front -90 (as in geometry.py)
SITES = [
    {"site": "column_wound", "on": "column", "parts": ["column"],
     "where": "the column's front-right side, from a third to three quarters of its height",
     "sel": G.arc("column", -35, 60, 1.25, 2.55),
     "Wrecked": "a huge ragged hole blasted through the column's shell, half the column wide, its steel edges peeled "
                "outward and blackened, the dark empty inside showing through",
     "Kludged": "a crooked rust-red steel plate bolted over half of that hole and held by a yellow ratchet strap round the "
                "column; the uncovered rest of the hole still gapes, glowing dull orange inside and leaking grey smoke, "
                "with a black tar drip running down the shell below it",
     "Repaired": "a large plate of the WRONG colour (dull olive-green primer) welded over the old hole with a thick lumpy "
                 "weld bead; the plate bulges outward as a clumsy boxy blister, bigger than the hole was"},
    {"site": "column_top", "on": "column", "parts": ["column", "platform", "column_cap"], "whole": True,
     "where": "the top of the column, its ring platform and its cap",
     "sel": lambda P, N, I, names: np.isin(names[I], ["platform", "column_cap"]) | ((names[I] == "column") & (P[:, 2] >= 2.7)),
     "Wrecked": "the ring platform torn half away, its railing bent down and dangling; the column's cap gone; the top rim "
                "of the column torn open and burnt black",
     "Kludged": "the missing half of the platform replaced by rough wooden planks lashed with wire; the cap replaced by an "
                "upturned rusty oil drum; smoke curls from under it",
     "Repaired": "the top closed by an oversized cap of bare galvanised steel, wider than the column and bolted on; the "
                 "platform railing rebuilt from mismatched pipe of another colour"},
    {"site": "overhead_pipe", "on": "overhead_pipe", "parts": ["overhead_pipe", "drop_pipe"], "whole": True,
     "where": "the overhead pipe from the column top to the receiver, and its drop into the receiver",
     "sel": G.whole("overhead_pipe", "drop_pipe"),
     "Wrecked": "the overhead pipe and its drop are GONE: only short jagged torn stubs stand at the column top and the "
                "receiver top, and the broken span lies bent across the top of the low pump box",
     "Kludged": "a sagging black rubber hose replaces the overhead pipe and its drop, bound with wire and hose clamps, tar "
                "dripping from a leaking joint in its middle",
     "Repaired": "a new pipe of the WRONG metal (bright copper) runs the old route, with a clumsy oversized bolted joint "
                 "box bulging in the middle of the span"},
    {"site": "feed_tank", "on": "feed_tank", "parts": ["feed_tank"], "whole": True,
     "where": "the black feed tank lying on its side at the machine's left end",
     "sel": G.whole("feed_tank"),
     "Wrecked": "the tank's round front end caved in and split open, black tar spilled out of it onto the skid; its "
                "shell rusted through in two places; one cradle gone, so it sags",
     "Kludged": "the split end closed with a crude riveted dish of mismatched sheet metal, the tank held together by two "
                "ratchet straps, tar still weeping from the seams into a black pool on the skid",
     "Repaired": "a new end cap of the WRONG colour (orange primer) welded on, too big for the tank and bulging out; the "
                 "old black paint and the new paint do not match"},
    {"site": "exchanger", "on": "exchanger", "parts": ["exchanger"], "whole": True,
     "where": "the finned heat exchanger in its timber frame",
     "sel": G.whole("exchanger"),
     "Wrecked": "the fin panels torn out: the timber frame stands empty, charred and broken, two bent fins hanging",
     "Kludged": "a salvaged car radiator of the wrong size wired into the charred frame, a small electric fan strapped "
                "to it, loose cables",
     "Repaired": "the frame boxed in by a bulky sheet-metal housing of the WRONG colour (faded blue), bulging out of the "
                 "old frame and held shut by a big C-clamp"},
    {"site": "red_vessel", "on": "red_vessel", "parts": ["red_vessel"], "whole": True,
     "where": "the small red vessel with its valve wheel, beside the exchanger",
     "sel": G.whole("red_vessel"),
     "Wrecked": "the small red vessel is GONE: only its broken base flange and a snapped pipe end remain",
     "Kludged": "a dented yellow gas cylinder stands in its place, tied upright with wire and joined by a hose",
     "Repaired": "a squat vessel of another shape and colour (dull yellow) stands in its place, plumbed with mismatched "
                 "fittings"},
    {"site": "receiver_hole", "on": "accumulator", "parts": ["accumulator"],
     "where": "the front-left side of the pale receiver vessel, at its middle height",
     "sel": G.arc("accumulator", -120, 60, 0.6, 1.7),
     "Wrecked": "a large hole torn in the receiver's shell, edges bent inward, long rust streaks running down from it",
     "Kludged": "a sheet of rusty corrugated iron wired over that hole, a dribble of tar leaking below it",
     "Repaired": "a welded patch plate of the WRONG colour (rust-orange primer) over the old hole"},
    {"site": "pump_box", "on": "pump_box", "parts": ["pump_box"], "whole": True,
     "where": "the low pump box with its valve wheel",
     "sel": G.whole("pump_box"),
     "Wrecked": "the pump box crushed under the fallen pipe, its casing burst open, broken gears and wires spilling out",
     "Kludged": "a salvaged old computer box with a small green screen and blinking lamps strapped on top, a tangle of "
                "mismatched cables running into the still-open casing",
     "Repaired": "the casing closed again, its lid a different colour and bulging, held down by a big steel C-clamp"},
    {"site": "tank_frame", "on": "tank_frame", "parts": ["tank_frame"], "whole": True,
     "where": "the timber frame of two small stacked tanks at the machine's right end",
     "sel": G.whole("tank_frame"),
     "Wrecked": "the timber frame broken and half collapsed, one small tank gone, the other fallen askew",
     "Kludged": "a dented blue plastic drum shoved into the empty slot, the frame lashed back together with rope and "
                "wire",
     "Repaired": "the frame rebuilt in steel angle bolted to the old timber, the missing tank replaced by one of another "
                 "colour and size"},
    {"site": "chimney", "on": "chimney", "parts": ["chimney"], "whole": True,
     "where": "the thin chimney stack at the machine's right end",
     "sel": G.whole("chimney"),
     "Wrecked": "the chimney snapped off at half its height, the stump jagged",
     "Kludged": "the stump extended with a crooked length of bent stovepipe of another metal, black smoke from its top",
     "Repaired": "the upper half of the chimney a different metal and a little crooked, joined by a thick clumsy collar"},
    {"site": "ladder", "on": "ladder", "parts": ["ladder"], "whole": True,
     "where": "the ladder up the front of the column",
     "sel": G.whole("ladder"),
     "Wrecked": "the ladder torn away below its middle, half its rungs gone, the rest bent",
     "Kludged": "the missing rungs replaced by lashed sticks and rope",
     "Repaired": "the lower half replaced by a ladder of another metal, painted yellow"},
    {"site": "skid", "on": "skid", "parts": ["skid"], "whole": True,
     "where": "the low timber skid under the whole machine",
     "sel": G.whole("skid"),
     "Wrecked": "the timber skid charred black and broken off at its front-left corner",
     "Kludged": "loose planks and bricks shoved under the broken corner",
     "Repaired": "the broken corner replaced by a steel beam of the wrong colour"},
]

# Where the accepted pristine PAINTING departs from its blockout (measured on 2026-11-29; geometry.py OVERRIDES).
OVERRIDE_FULL = {("exchanger", "north")}


# A whole-part site whose wound sits at one END or CORNER of its part: where that end is, in each facing. The 3D part map
# gives it (machine-local front = y 0, left end = x 0; geometry.to_view turns it per facing).
ENDS = {
    "feed_tank": {
        "south": "its round FRONT end faces you: that end is the caved, split one",
        "east": "the tank lies across the bottom of the picture; its FRONT end is the end on the RIGHT of the picture, "
                "and that right end is the caved, split one (or the fix of it); its left end is whole, only rusted",
        "north": "you see its round BACK end, which was never caved in: draw that back end whole, the old black steel "
                 "(rusted at Wrecked), never with the dish, cap or patch of the front end; the caved front end and its "
                 "fix are hidden on the far side, so at Wrecked only tar seeps out from under the tank's far end",
        "west": "only its top shows, behind the other parts"},
    "skid": {
        "south": "the broken corner is at the front-left, the near left corner of the picture",
        "east": "the broken corner is the NEAR RIGHT corner of the skid in this picture",
        "north": "the broken corner is the FAR RIGHT corner of the skid in this picture, mostly hidden",
        "west": "the broken corner is on the far side, hidden: the near skid is charred but whole"},
}


def site_masks(view: str, cache: dict = {}) -> dict:
    if view in cache:
        return cache[view]
    img, ids, win, P, N = G.render(G.PARTS, view)
    names = np.array([p[0] for p in G.PARTS])
    _, _, I = G.part_points(G.PARTS)
    out = {}
    for s in SITES:
        sel = s["sel"](P, N, I, names)
        out[s["site"]] = (win >= 0) & sel[np.maximum(win, 0)]
    cache[view] = (out, ids)
    return cache[view]


def words(mask: np.ndarray, ids: np.ndarray) -> str:
    ys, xs = np.nonzero(mask)
    my, mx = np.nonzero(ids >= 0)
    fx = (xs.mean() - mx.min()) / (mx.max() - mx.min())
    fy = (my.max() - ys.mean()) / (my.max() - my.min())
    h = "left" if fx < 0.33 else "right" if fx > 0.67 else "middle"
    v = "low" if fy < 0.33 else "high" if fy > 0.67 else "middle height"
    return f"{h}, {v}"


def side_on_part(site: dict, view: str) -> str:
    """For a site on part of a part's surface: which side of that part it shows on, in this facing."""
    masks, ids = site_masks(view)
    m = masks[site["site"]]
    names = [p[0] for p in G.PARTS]
    hy, hx = np.nonzero(ids == names.index(site["on"]))
    ys, xs = np.nonzero(m)
    if not len(xs) or not len(hx):
        return ""
    fx = (xs.mean() - hx.min()) / max(1, hx.max() - hx.min())
    side = ("on the LEFT side of that part as you see it" if fx < 0.35 else
            "on the RIGHT side of that part as you see it" if fx > 0.65 else "on the side of that part facing you")
    return side


def table() -> list[dict]:
    rows = []
    for s in SITES:
        counts = {v: int(site_masks(v)[0][s["site"]].sum()) for v in VIEWS}
        top = max(counts.values()) or 1
        for v in VIEWS:
            masks, ids = site_masks(v)
            n = counts[v]
            vis = "full" if n >= 0.6 * top else "partial" if n >= 150 else "hidden"
            if (s["site"], v) in OVERRIDE_FULL:
                vis = "full"
            row = {"site": s["site"], "view": v, "visible": vis, "pixels": n}
            if vis != "hidden" and n:
                row["words"] = words(masks[s["site"]], ids)
                if not s.get("whole"):
                    row["side"] = side_on_part(s, v)
            elif vis != "hidden":
                row["words"] = "low, middle (the pristine painting shows it there)"
            if s["site"] in ENDS:
                row["end"] = ENDS[s["site"]][v]
            rows.append(row)
    return rows


def hidden(view: str, rows: list[dict] | None = None) -> list[dict]:
    rows = rows or json.loads((HERE / "story_table.json").read_text())
    return [s for s in SITES if next(r for r in rows if r["site"] == s["site"] and r["view"] == view)["visible"] == "hidden"]


def visible(view: str, rows: list[dict] | None = None) -> list[tuple[dict, dict]]:
    rows = rows or json.loads((HERE / "story_table.json").read_text())
    out = []
    for s in SITES:
        r = next(r for r in rows if r["site"] == s["site"] and r["view"] == view)
        if r["visible"] != "hidden":
            out.append((s, r))
    return out


def build():
    rows = table()
    (HERE / "story_table.json").write_text(json.dumps(rows, indent=1) + "\n")
    lines = ["| site | south | east | north | west |", "|---|---|---|---|---|"]
    for s in SITES:
        cells = []
        for v in VIEWS:
            r = next(r for r in rows if r["site"] == s["site"] and r["view"] == v)
            extra = "; " + r["side"] if r.get("side") else ""
            extra += "; " + r["end"] if r.get("end") else ""
            cells.append(r["visible"] + (f" ({r['words']}{extra})" if r["visible"] != "hidden" else ""))
        lines.append(f"| {s['site']} | " + " | ".join(cells) + " |")
    (HERE / "story_table.md").write_text("\n".join(lines) + "\n")
    smap = {"surface": SURFACE,
            "sites": [{k: v for k, v in s.items() if k != "sel"} for s in SITES],
            "part_map": "PARTS in src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/geometry.py",
            "compass": "x 0..4 left end to right end of the south picture; y 0..2 front to back; z up; cells"}
    (HERE / "story_map.json").write_text(json.dumps(smap, indent=1) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    build()
