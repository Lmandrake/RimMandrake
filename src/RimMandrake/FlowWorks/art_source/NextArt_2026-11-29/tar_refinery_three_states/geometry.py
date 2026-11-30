#!/usr/bin/env python3
"""The tar refinery (2 x 4 cells) as one 3D machine, its wound map, and what each facing can see.

Item RIMMANDRAKE_PROVE_ONE_MACHINE_THREE_STATES_ON_TAR_REFINERY. The owner, about 11:30 PM PST 2026-11-29: "They really
should look like the same machine in different states of destruction & strange patched repairs, not totally different
machines ... You'll need to figure out how to make the patches/wounds you add rotationally sensible."

The machine is a list of PARTS in machine coordinates: x runs 0..4 cells from the machine's left end to its right end as
the south picture shows it, y runs 0..2 cells from its front (south) to its back, z is up, in cells. A WOUND SITE is one
place on the machine (a part, an arc of its surface, a band of height); each site has one form per state (Repaired,
Kludged, Wrecked) or none.

A small software renderer (surface points, a depth buffer, the RimWorld building camera: orthographic, 35 degrees above
the horizon) draws each facing as a flat-colour BLOCKOUT and finds, for each site and facing, the pixels where that site
is the nearest surface. That is the wound table: full, partial (at an edge) or hidden, and where in the picture.

Facings follow RimWorld rotation, which names the texture files (_south, _east, _north, _west). The machine's FRONT turns
to face the rotation, and the camera always looks from the bottom of the screen:
    south: the camera sees the front;           its right end shows on the right
    east : front turned to the right (east);    the camera sees the machine's LEFT end
    north: the camera sees the back;            its right end shows on the left
    west : front turned to the left (west);     the camera sees the machine's RIGHT end

    geometry.py build      blockouts, wound_table.json/.md, masks
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE / "geometry"
EL = math.radians(35.0)
PPC = 170            # pixels per cell on the 1024 canvas
CANVAS = 1024
BASE = CANVAS - 60   # pixel row of the footprint's near edge
LX, LY = 4.0, 2.0    # footprint, cells
VIEWS = ["south", "east", "north", "west"]
STATES = ["Repaired", "Kludged", "Wrecked"]
TOWARD = {"south": (0, -1), "north": (0, 1), "east": (-1, 0), "west": (1, 0)}   # machine-local, toward the camera
WIDTH = {"south": LX, "north": LX, "east": LY, "west": LY}
SIDE_WORD = {(0, -1): "front", (0, 1): "back", (-1, 0): "left end", (1, 0): "right end"}


def to_view(x, y, view):
    """machine (x, y) -> (u screen-right, v depth away from the camera), both in cells."""
    if view == "south":
        return x, y
    if view == "north":
        return LX - x, LY - y
    if view == "east":       # camera at the machine's left end, looking along +x; screen-right is the front
        return LY - y, x
    return y, LX - x         # west: camera at the right end, looking along -x; screen-right is the back


# ---------------------------------------------------------------- parts: (name, colour, kind, args)
PARTS = [
    ("skid", (120, 82, 48), "box", (0.0, 4.0, 0.0, 2.0, 0.0, 0.14)),
    ("feed_tank", (40, 40, 44), "cyl", ((0.52, 0.18, 0.62), (0.52, 1.82, 0.62), 0.44)),
    ("exchanger", (128, 132, 136), "box", (1.04, 1.46, 0.18, 0.95, 0.14, 1.30)),
    ("red_vessel", (140, 62, 44), "cyl", ((1.25, 1.45, 0.14), (1.25, 1.45, 1.45), 0.22)),
    ("column", (222, 214, 196), "cyl", ((2.05, 1.0, 0.14), (2.05, 1.0, 3.40), 0.46)),
    ("ladder", (150, 104, 58), "box", (1.96, 2.14, 0.50, 0.55, 0.30, 3.30)),
    ("platform", (110, 110, 112), "cyl", ((2.05, 1.0, 3.04), (2.05, 1.0, 3.10), 0.60)),
    ("column_cap", (92, 96, 100), "cyl", ((2.05, 1.0, 3.40), (2.05, 1.0, 3.62), 0.14)),
    ("overhead_pipe", (100, 104, 110), "cyl", ((2.05, 1.0, 3.55), (3.25, 1.40, 3.55), 0.11)),
    ("drop_pipe", (100, 104, 110), "cyl", ((3.25, 1.40, 2.20), (3.25, 1.40, 3.62), 0.11)),
    ("accumulator", (196, 204, 212), "cyl", ((3.25, 1.40, 0.14), (3.25, 1.40, 2.20), 0.40)),
    ("pump_box", (86, 92, 98), "box", (2.62, 3.30, 0.16, 0.66, 0.14, 0.82)),
    ("tank_frame", (156, 120, 80), "box", (3.52, 3.96, 0.16, 0.92, 0.14, 1.70)),
    ("chimney", (70, 72, 76), "cyl", ((3.74, 1.55, 0.14), (3.74, 1.55, 2.35), 0.10)),
    ("manifold", (96, 100, 106), "cyl", ((0.95, 0.08, 0.30), (3.50, 0.08, 0.30), 0.07)),
]
# a part that exists only in one state (it is drawn only for that state's visibility)
GHOSTS = {
    "Wrecked": [("tar_spill", (20, 18, 16), "box", (0.04, 1.02, 0.0, 0.40, 0.14, 0.16)),
                ("fallen_pipe", (100, 104, 110), "cyl", ((2.55, 0.30, 0.95), (3.45, 0.75, 0.90), 0.11))],
}
NAMES = {
    "feed_tank": "the black feed tank lying on its side, its round end toward the machine's front",
    "exchanger": "the finned heat exchanger in its timber frame",
    "red_vessel": "the small rust-red vessel with a red valve wheel",
    "column": "the tall pale distillation column",
    "ladder": "the ladder up the front of the column",
    "platform": "the ring platform near the top of the column",
    "overhead_pipe": "the overhead pipe from the column top to the second vessel",
    "accumulator": "the pale second vessel (the receiver)",
    "pump_box": "the low grey pump box with its valve wheel",
    "tank_frame": "the timber frame holding two small stacked tanks",
    "chimney": "the thin chimney stack",
}


def _cyl_points(p0, p1, r, ds):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    ax = p1 - p0
    L = float(np.linalg.norm(ax))
    a = ax / L
    t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
    b1 = np.cross(a, t)
    b1 /= np.linalg.norm(b1)
    b2 = np.cross(a, b1)
    nt = max(12, int(2 * math.pi * r / ds))
    nl = max(2, int(L / ds))
    th = np.linspace(0, 2 * math.pi, nt, endpoint=False)
    s = np.linspace(0, L, nl)
    TH, S = np.meshgrid(th, s)
    nrm = np.cos(TH)[..., None] * b1 + np.sin(TH)[..., None] * b2
    pts = p0 + S[..., None] * a + r * nrm
    P, N = [pts.reshape(-1, 3)], [nrm.reshape(-1, 3)]
    nr = max(2, int(r / ds))
    rr = np.linspace(0, r, nr)
    RR, TT = np.meshgrid(rr, th)
    disc = RR[..., None] * (np.cos(TT)[..., None] * b1 + np.sin(TT)[..., None] * b2)
    for c, sgn in ((p0, -1), (p1, 1)):
        P.append((c + disc).reshape(-1, 3))
        N.append(np.tile(sgn * a, (disc.shape[0] * disc.shape[1], 1)))
    return np.concatenate(P), np.concatenate(N)


def _box_points(x0, x1, y0, y1, z0, z1, ds):
    P, N = [], []

    def face(fixed_axis, val, n, a_rng, b_rng):
        na = max(2, int((a_rng[1] - a_rng[0]) / ds))
        nb = max(2, int((b_rng[1] - b_rng[0]) / ds))
        A, B = np.meshgrid(np.linspace(*a_rng, na), np.linspace(*b_rng, nb))
        cols = {0: None, 1: None, 2: None}
        other = [i for i in range(3) if i != fixed_axis]
        cols[fixed_axis] = np.full(A.size, val)
        cols[other[0]], cols[other[1]] = A.ravel(), B.ravel()
        P.append(np.stack([cols[0], cols[1], cols[2]], 1))
        N.append(np.tile(n, (A.size, 1)))

    face(0, x0, (-1, 0, 0), (y0, y1), (z0, z1))
    face(0, x1, (1, 0, 0), (y0, y1), (z0, z1))
    face(1, y0, (0, -1, 0), (x0, x1), (z0, z1))
    face(1, y1, (0, 1, 0), (x0, x1), (z0, z1))
    face(2, z1, (0, 0, 1), (x0, x1), (y0, y1))
    return np.concatenate(P), np.concatenate(N).astype(float)


def part_points(parts, ds=0.010):
    P, N, I = [], [], []
    for i, (_, _, kind, args) in enumerate(parts):
        p, n = _cyl_points(*args, ds) if kind == "cyl" else _box_points(*args, ds)
        P.append(p), N.append(n), I.append(np.full(len(p), i))
    return np.concatenate(P), np.concatenate(N), np.concatenate(I)


def project(P, view):
    u, v = to_view(P[:, 0], P[:, 1], view)
    x0 = (CANVAS - WIDTH[view] * PPC) / 2
    px = x0 + u * PPC
    py = BASE - (v * math.sin(EL) + P[:, 2] * math.cos(EL)) * PPC
    depth = v * math.cos(EL) - P[:, 2] * math.sin(EL)
    return px, py, depth


def render(parts, view):
    """-> (rgba blockout, id buffer (-1 empty), winning point index buffer, points, normals)."""
    P, N, I = part_points(parts)
    tx, ty = TOWARD[view]
    facing = N[:, 0] * tx + N[:, 1] * ty + N[:, 2] * 0.6 > -0.05   # back-face cull (camera looks down 35 deg)
    px, py, depth = project(P, view)
    idx = np.nonzero(facing)[0]
    xs = np.round(px[idx]).astype(int)
    ys = np.round(py[idx]).astype(int)
    win = np.full((CANVAS, CANVAS), -1, dtype=np.int64)
    X = np.concatenate([xs + dx for dx in (0, 1) for dy in (0, 1)])
    Y = np.concatenate([ys + dy for dx in (0, 1) for dy in (0, 1)])
    D = np.tile(depth[idx], 4)
    W = np.tile(idx, 4)
    order = np.argsort(-D, kind="stable")       # far first; nearer splats overwrite (a true depth buffer)
    X, Y, W = X[order], Y[order], W[order]
    ok = (X >= 0) & (X < CANVAS) & (Y >= 0) & (Y < CANVAS)
    win[Y[ok], X[ok]] = W[ok]
    ids = np.where(win >= 0, I[np.maximum(win, 0)], -1)
    # light from overhead and in front of the camera, a little from the left
    L = np.array([tx * 0.55 - ty * 0.2, ty * 0.55 + tx * 0.2, 0.8])
    L /= np.linalg.norm(L)
    shade = 0.38 + 0.62 * np.clip(N @ L, 0, 1)
    img = np.zeros((CANVAS, CANVAS, 4), np.uint8)
    m = win >= 0
    cols = np.array([c for _, c, _, _ in parts], float)
    img[m, :3] = np.clip(cols[ids[m]] * shade[win[m]][:, None], 0, 255).astype(np.uint8)
    img[m, 3] = 255
    return img, ids, win, P, N


# ---------------------------------------------------------------- the wound map
def _az(N):
    return np.degrees(np.arctan2(N[:, 1], N[:, 0]))   # 0 = +x (right end), 90 = +y (back), -90 = front


def arc(part, az, half, z0, z1):
    """A patch on a part's side: outward normal within `half` degrees of compass `az`, height z0..z1 (cells)."""
    def sel(P, N, I, names):
        d = (_az(N) - az + 180) % 360 - 180
        return (names[I] == part) & (np.abs(d) <= half) & (np.abs(N[:, 2]) < 0.5) & (P[:, 2] >= z0) & (P[:, 2] <= z1)
    return sel


def whole(*parts, zmin=-1.0):
    def sel(P, N, I, names):
        return np.isin(names[I], parts) & (P[:, 2] >= zmin)
    return sel


# compass in degrees: right end 0, back 90, left end 180, front -90
SITES = [
    {"site": "column_right_flank", "on": "column", "where": "the column's right-end side (toward the right end of the "
     "machine as the south picture shows it), from 40% to 65% of its height",
     "sel": arc("column", 0, 60, 1.45, 2.25), "parts": ["column"],
     "Repaired": "a neat welded patch plate, painted pale to match, a clean bright weld seam around it",
     "Kludged": "a mismatched rust-red square steel plate bolted on crooked over a hole, held by a ratchet strap around "
                "the column",
     "Wrecked": "a torn gash in the column's shell, its steel edges peeled outward, dark inside, black soot streaked "
                "above it"},
    {"whole": True, "site": "feed_tank", "on": "feed_tank", "where": "the whole feed tank at the machine's left end",
     "sel": whole("feed_tank"), "parts": ["feed_tank"],
     "Repaired": None,
     "Kludged": "a DIFFERENT tank in its place: a shorter, rounder salvaged tank painted faded green, sitting on timber "
                "blocks, joined to the pipes by a rubber hose with clamps",
     "Wrecked": None},
    {"whole": True, "site": "feed_tank_front_end", "on": "feed_tank",
     "where": "the front end of the black feed tank (the end toward the machine's front) and the skid under it",
     "sel": lambda P, N, I, names: ((names[I] == "feed_tank") & (P[:, 1] < 0.75)) | (names[I] == "tar_spill"),
     "parts": ["feed_tank", "skid"],
     "Repaired": None, "Kludged": None,
     "Wrecked": "that round end caved in and split open, black tar spilled out under it"},
    {"whole": True, "site": "overhead_pipe", "on": "overhead_pipe", "where": "the overhead pipe span from the column top to the receiver",
     "sel": whole("overhead_pipe", "drop_pipe", "column_cap", "fallen_pipe"),
     "parts": ["overhead_pipe", "drop_pipe", "column_cap", "platform"],
     "Repaired": "one new bright steel section in the overhead pipe between two fresh flanges",
     "Kludged": "a bypass: the overhead pipe AND its vertical drop into the receiver both replaced by a thinner, "
                "sagging pipe of mismatched metal with a rubber hose joint and two hose clamps; none of the original "
                "grey pipe is left between the column top and the receiver",
     "Wrecked": "the overhead pipe span broken off at both ends (jagged stubs left at the column top and the receiver "
                "top); the fallen span lies across the top of the low pump box"},
    {"site": "receiver_back", "on": "accumulator", "where": "the back side of the receiver vessel, from 30% to 70% of "
     "its height", "sel": arc("accumulator", 90, 60, 0.75, 1.55), "parts": ["accumulator"],
     "Repaired": "a neat welded patch plate, painted to match, a clean weld seam",
     "Kludged": "a sheet of rusty corrugated iron wired over a hole in the vessel's back",
     "Wrecked": "a ragged hole torn in the back of the vessel's shell, edges bent inward"},
    {"whole": True, "site": "exchanger", "on": "exchanger", "where": "the finned heat exchanger in its timber frame",
     "sel": whole("exchanger"), "parts": ["exchanger"],
     "Repaired": None,
     "Kludged": "the fin panel replaced by mismatched scrap plates screwed into the old timber frame",
     "Wrecked": "the fins torn out: the timber frame stands empty and charred, a few bent fins hang from it"},
    {"whole": True, "site": "column_top_soot", "on": "column", "where": "the top third of the column and its ring platform, all round",
     "sel": lambda P, N, I, names: (np.isin(names[I], ["column", "platform", "column_cap"]) & (P[:, 2] >= 2.4)),
     "parts": ["column", "platform", "column_cap", "ladder", "overhead_pipe", "drop_pipe"],
     "Repaired": None, "Kludged": None,
     "Wrecked": "black soot and scorch all round the top third of the column and its platform"},
]


# Where a pristine PAINTING departs from its blockout, the table follows the painting (measured by eye on the accepted
# pristine picture, 1024 canvas). Each entry names why.
OVERRIDES = {
    ("exchanger", "north"): {"box": [590, 700, 684, 885],
                             "why": "the pristine north painted the exchanger lower and fully in view, under the red "
                                    "vessel, where the blockout hides it behind; judge round 1 found the edits cut off"},
    ("feed_tank_front_end", "north"): {"visible": "hidden",
                                       "why": "from the back the tank body covers its front end and the spill; the "
                                              "blockout's sliver of spill invited a tar pool on the near side"},
}


def site_pixels(state, view, cache={}):
    """-> {site: bool mask of the pixels where that site is the nearest surface}, blockout image, id buffer."""
    key = (state, view)
    if key in cache:
        return cache[key]
    parts = PARTS + (GHOSTS.get(state, []) if state else [])
    if state == "Wrecked":
        parts = [p for p in parts if p[0] != "overhead_pipe"] + [p for p in PARTS if p[0] == "overhead_pipe"]
    img, ids, win, P, N = render(parts, view)
    names = np.array([p[0] for p in parts])
    I_full = None
    out = {}
    _, _, I_full = part_points(parts)
    for s in SITES:
        if state and not s.get(state):
            continue
        sel = s["sel"](P, N, I_full, names)
        m = (win >= 0) & sel[np.maximum(win, 0)]
        ov = OVERRIDES.get((s["site"], view))
        if ov and ov.get("visible") == "hidden":
            m = np.zeros_like(m)
        elif ov and "box" in ov:
            x0, y0, x1, y1 = ov["box"]
            m = m.copy()
            m[y0:y1, x0:x1] = True
        out[s["site"]] = m
    cache[key] = (out, img, ids)
    return cache[key]


def _words(mask, ids):
    """Where a pixel set sits in the machine's picture: horizontal third and height band, as words."""
    ys, xs = np.nonzero(mask)
    my, mx = np.nonzero(ids >= 0)
    bx0, bx1, by0, by1 = mx.min(), mx.max(), my.min(), my.max()
    fx = (xs.mean() - bx0) / (bx1 - bx0)
    fy = (by1 - ys.mean()) / (by1 - by0)
    h = "left" if fx < 0.33 else "right" if fx > 0.67 else "middle"
    v = "low" if fy < 0.33 else "high" if fy > 0.67 else "middle height"
    return f"{h}, {v}", round(float(fx), 2), round(float(fy), 2)


def table():
    rows = []
    for state in STATES:
        for s in SITES:
            if not s.get(state):
                continue
            counts = {}
            for view in VIEWS:
                masks, _, ids = site_pixels(state, view)
                counts[view] = int(masks[s["site"]].sum())
            top = max(counts.values()) or 1
            for view in VIEWS:
                masks, _, ids = site_pixels(state, view)
                m = masks[s["site"]]
                n = counts[view]
                vis = "full" if n >= 0.6 * top else "partial" if n >= 150 else "hidden"
                row = {"state": state, "site": s["site"], "view": view, "visible": vis, "pixels": n}
                if vis != "hidden":
                    ys, xs = np.nonzero(m)
                    row["box"] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
                    row["words"], row["fx"], row["fy"] = _words(m, ids)
                rows.append(row)
    return rows


def protected(state, view, rows, shrink=3):
    """Pixels of parts that no wound listed in this state and facing names (eroded): an edit may not touch them."""
    names = [p[0] for p in PARTS]
    free = set()
    for r in rows:
        if r["state"] == state and r["view"] == view and r["visible"] != "hidden":
            free |= set(next(s for s in SITES if s["site"] == r["site"])["parts"])
    _, ids, *_ = render(PARTS, view)
    prot = np.isin(ids, [i for i, n in enumerate(names) if n not in free and n not in ("manifold",)])
    im = Image.fromarray((prot * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(2 * shrink + 1))
    return np.asarray(im) > 0


def masks_for(state, view, rows, grow=22, feather=7):
    """The edit region of one state in one facing: the union of its visible sites, grown and feathered (L image)."""
    masks, _, _ = site_pixels(state, view)
    acc = np.zeros((CANVAS, CANVAS), bool)
    for r in rows:
        if r["state"] == state and r["view"] == view and r["visible"] != "hidden":
            acc |= masks[r["site"]]
    im = Image.fromarray((acc * 255).astype(np.uint8))
    im = im.filter(ImageFilter.MaxFilter(2 * (grow // 2) + 1)).filter(ImageFilter.MaxFilter(2 * (grow // 2) + 1))
    return im.filter(ImageFilter.GaussianBlur(feather))


def site_mask(state, view, site, grow=22):
    masks, _, _ = site_pixels(state, view)
    im = Image.fromarray((masks[site] * 255).astype(np.uint8))
    return im.filter(ImageFilter.MaxFilter(2 * (grow // 2) + 1)).filter(ImageFilter.MaxFilter(2 * (grow // 2) + 1))


def build():
    OUT.mkdir(exist_ok=True)
    for view in VIEWS:
        img, ids, *_ = render(PARTS, view)
        Image.fromarray(img).save(OUT / f"blockout_{view}.png")
    rows = table()
    (HERE / "wound_table.json").write_text(json.dumps(rows, indent=1) + "\n")
    wmap = [{k: v for k, v in s.items() if k != "sel"} for s in SITES]
    (HERE / "wound_map.json").write_text(json.dumps({"parts": [[n, c, k, a] for n, c, k, a in PARTS],
                                                      "ghost_parts": GHOSTS, "sites": wmap,
                                                      "overrides": {f"{k[0]} @ {k[1]}": v for k, v in OVERRIDES.items()},
                                                      "compass": "x 0..4 left end to right end of the south picture; "
                                                                 "y 0..2 front to back; z up; cells"},
                                                     indent=1) + "\n")
    lines = ["| state | site | south | east | north | west |", "|---|---|---|---|---|---|"]
    for state in STATES:
        for s in SITES:
            if not s.get(state):
                continue
            cells = []
            for view in VIEWS:
                r = next(r for r in rows if r["state"] == state and r["site"] == s["site"] and r["view"] == view)
                cells.append(r["visible"] + (f" ({r['words']})" if r["visible"] != "hidden" else ""))
            lines.append(f"| {state} | {s['site']} | " + " | ".join(cells) + " |")
    (HERE / "wound_table.md").write_text("\n".join(lines) + "\n")
    for state in STATES:
        for view in VIEWS:
            masks_for(state, view, rows).save(OUT / f"mask_{state}_{view}.png")
    print("\n".join(lines))


if __name__ == "__main__":
    build()
