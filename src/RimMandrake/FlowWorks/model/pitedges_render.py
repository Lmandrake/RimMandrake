"""Render the pit joins of model/pitedges.py: one grid as the walls layer draws it (floors toned by depth, faces lit by their
facing, the black outline, the pale lip band laid one translucent layer per piece so a doubled corner shows brighter), and the
before/after sheet of every join kind on all four sides plus station 1's whole half.

    python3 src/RimMandrake/FlowWorks/model/pitedges.py --sheet <folder>
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import pitedges as M

GROUND = (150, 118, 84)
LIP_RGB = (255, 248, 232)
LIP_A = 0.38
SS = 4          # supersampling


def step_k(notches: float) -> float:
    """RM_PitReliefMath.StepK: the tone of a surface at a depth (1 at the ground)."""
    return 0.22 + 0.78 * (1.0 + max(0.0, notches) * 0.5 / 1.6) ** -0.8


def face_light(facing: int) -> float:
    """RM_PitReliefMath.FaceLight: 0 north wall (faces south), 1 west wall (faces east), 2 east wall (faces west)."""
    a, e = math.radians(315.0), math.radians(55.0)
    sx, sy, sz = math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)
    nx = 1.0 if facing == 1 else (-1.0 if facing == 2 else 0.0)
    ny = -1.0 if facing == 0 else 0.0
    flat = 0.55 + 0.45 * sz
    return (0.85 + 0.45 * max(0.0, nx * sx + ny * sy)) / flat


def _tone(k: float):
    return tuple(max(0, min(255, int(round(ch * k)))) for ch in GROUND)


FACING = {"north": 0, "west": 1, "east": 2, "corner_nw": 1, "corner_ne": 2, "wedge_w": 0, "wedge_e": 0, "wedge_nw": 1, "wedge_ne": 2}


def _lip_mask(poly, size):
    """Assign shared edges once by testing the centers of the supersamples."""
    centers = (np.arange(size) + 0.5) / size
    xs, ys = np.meshgrid(centers, centers)
    return Image.fromarray(M._poly_inside(poly, xs, ys).astype(np.uint8) * int(255 * LIP_A))


def render(grid, planner, px=40, window=None):
    """A grid (or the window (r0, c0, rows, cols) of it, planned with its whole neighbourhood) drawn at px pixels a square."""
    R0, C0, rows, cols = window or (0, 0, len(grid), len(grid[0]))
    S = px * SS
    base = Image.new("RGB", (cols * S, rows * S), GROUND)
    dr = ImageDraw.Draw(base)
    cells = [(r, c) for r in range(R0, R0 + rows) for c in range(C0, C0 + cols)]
    plans = {rc: planner(M.n9_at(grid, *rc)) for rc in cells}

    def P(r, c, pts):
        return [((c - C0 + x) * S, (r - R0 + y) * S) for x, y in pts]

    for r, c in cells:
        dr.rectangle([(c - C0) * S, (r - R0) * S, (c - C0 + 1) * S - 1, (r - R0 + 1) * S - 1], fill=_tone(step_k(grid[r][c])))
    for (r, c), p in plans.items():
        (nw, n, ne), (w, d, e), _ = M.n9_at(grid, r, c)
        tops = {"north": n, "west": w, "east": e, "corner_nw": nw, "corner_ne": ne, "wedge_w": nw, "wedge_e": ne, "wedge_nw": nw, "wedge_ne": ne}
        for kind, poly in p.faces:
            k = step_k(tops[kind]) * face_light(FACING[kind]) * 0.92
            dr.polygon(P(r, c, poly), fill=_tone(min(k, 1.25)))
    # the lip band: one translucent layer per piece, composited inside its own square (a doubled corner shows brighter)
    white = Image.new("RGB", (S, S), LIP_RGB)
    for (r, c), p in plans.items():
        if not p.lips:
            continue
        box = ((c - C0) * S, (r - R0) * S, (c - C0 + 1) * S, (r - R0 + 1) * S)
        tile = base.crop(box)
        for poly in p.lips:
            tile = Image.composite(white, tile, _lip_mask(poly, S))
        base.paste(tile, box[:2])
    dr = ImageDraw.Draw(base)
    for (r, c), p in plans.items():
        for (x0, y0, x1, y1) in p.lines:
            dr.rectangle([(c - C0 + x0) * S, (r - R0 + y0) * S, (c - C0 + x1) * S - 1, (r - R0 + y1) * S - 1], fill=(0, 0, 0))
    return base.resize((cols * px, rows * px), Image.LANCZOS)


def _font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def _fails_text(grid, planner):
    f, _ = M.check_grid(grid, planner)
    bad = [k for k, v in f.items() if v]
    return "checks: all pass" if not bad else "fails: " + ", ".join(bad)


def _wrap(text, width_px, font, draw):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) > width_px and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])


def kinds_sheet(out: Path, hs=(2, 12, 8), px=34):
    """Every join kind (rows) on all four sides (column pairs: before | after), labelled, with the failing checks under each."""
    kinds = M.kinds(*hs)
    names = list(kinds)
    tiles = {}
    for name in names:
        g = kinds[name]
        for side in ("N", "E", "S", "W"):
            tiles[(name, side)] = (render(g, M.plan_old, px), render(g, M.plan_new, px),
                                   _fails_text(g, M.plan_old), _fails_text(g, M.plan_new))
            g = M.rot90(g)
    tw = max(t[0].width for t in tiles.values())
    cw = tw * 2 + 40
    head = 120
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f, fs, fb = _font(16), _font(12), _font(24)
    row_h = []
    for name in names:
        th = max(tiles[(name, s)][0].height for s in "NESW")
        nl = max(len(_wrap(tiles[(name, s)][k], tw, fs, probe)) for s in "NESW" for k in (2, 3))
        row_h.append(th + 10 + 15 * nl + 18)
    W, H = 230 + 4 * cw, head + sum(row_h)
    sheet = Image.new("RGB", (W, H), (245, 242, 236))
    d = ImageDraw.Draw(sheet)
    d.text((16, 12), "FlowWorks pit joins, every kind on all four sides: BEFORE (shipped 0.2.0) | AFTER (new rules)", fill=(0, 0, 0), font=fb)
    d.text((16, 46), "Heights here: high %.1f m, low %.1f m, middle %.1f m. North is up. Each column pair turns the kind a quarter "
                     "clockwise (side N, E, S, W)." % (hs[0] / 2, hs[1] / 2, hs[2] / 2), fill=(0, 0, 0), font=f)
    d.text((16, 68), "Under each picture: the offline checks that fail on it (line gap / spur / width, lip gap / notch / overlap, "
                     "faces meeting strips, corner pieces meeting strip and band).", fill=(0, 0, 0), font=f)
    for j, side in enumerate(("N", "E", "S", "W")):
        x = 230 + j * cw
        d.text((x, 94), "side %s: BEFORE" % side, fill=(140, 0, 0), font=f)
        d.text((x + tw + 16, 94), "AFTER", fill=(0, 100, 0), font=f)
    y = head
    for i, name in enumerate(names):
        th = max(tiles[(name, s)][0].height for s in "NESW")
        d.text((12, y + th // 2 - 8), name.replace("_", " "), fill=(0, 0, 0), font=f)
        for j, side in enumerate(("N", "E", "S", "W")):
            a, b, fa, fb_ = tiles[(name, side)]
            x = 230 + j * cw
            sheet.paste(a, (x, y))
            sheet.paste(b, (x + tw + 16, y))
            for k, line in enumerate(_wrap(fa, tw, fs, d)):
                d.text((x, y + th + 6 + 15 * k), line, fill=(150, 0, 0), font=fs)
            for k, line in enumerate(_wrap(fb_, tw, fs, d)):
                d.text((x + tw + 16, y + th + 6 + 15 * k), line, fill=(0, 110, 0), font=fs)
        d.line([(10, y + row_h[i] - 6), (W - 10, y + row_h[i] - 6)], fill=(210, 205, 195))
        y += row_h[i]
    sheet.save(out)
    return out


def station_sheet(out: Path, px=34):
    g = M.station1_half()
    a, b = render(g, M.plan_old, px), render(g, M.plan_new, px)
    head = 70
    W, H = a.width * 2 + 60, a.height + head + 20
    sheet = Image.new("RGB", (W, H), (245, 242, 236))
    d = ImageDraw.Draw(sheet)
    d.text((16, 10), "Station 1, the west (dry) half of the very large pit (walk_map.py big_half): BEFORE (left) | AFTER (right)",
           fill=(0, 0, 0), font=_font(20))
    d.text((16, 40), "base floor 4 m; north steps 0.5-4 m; floors 1/2/3/6 m; island 1 m in a 6 m moat; pillar of ground; inner pit 8 m; "
                     "peninsula; 1 m ridge; L-shelf 2 m; diagonal 2/6 m; notch in the south rim", fill=(0, 0, 0), font=_font(13))
    sheet.paste(a, (20, head))
    sheet.paste(b, (a.width + 40, head))
    sheet.save(out)
    return out


def zoom_sheet(out: Path, px=90):
    """The places of his pictures, large: island corner, L-shelf at the rim (north and south edges), notch, pillar corner, ridge."""
    g = M.station1_half()
    rows = len(g)
    # (label, row0, col0, rows, cols) in station1_half's grid (north first; u -> col u + 1, v -> row 32 - v)
    spots = [("1 island (1 m top, 6 m moat)", 32 - 21, 0, 9, 7),
             ("2 L-shelf 2 m at the west rim, 4 m base", 32 - 12, 0, 13, 9),
             ("3 notch in the south rim", 32 + 0 - 1, 6, 5, 6),
             ("5 pillar of ground in the 4 m floor", 32 - 19, 8, 6, 6),
             ("6 ridge 1 m between 6 m floors", 32 - 15, 9, 8, 6)]
    tiles = []
    for label, r0, c0, nr, nc in spots:
        a = render(g, M.plan_old, px, (r0, c0, nr, nc))
        b = render(g, M.plan_new, px, (r0, c0, nr, nc))
        tiles.append((label, a, b))
    W = max(a.width for _, a, _ in tiles) * 2 + 80
    H = sum(a.height + 46 for _, a, _ in tiles) + 60
    sheet = Image.new("RGB", (W, H), (245, 242, 236))
    d = ImageDraw.Draw(sheet)
    d.text((16, 10), "The places of his station-1 pictures, large: BEFORE (left) | AFTER (right)", fill=(0, 0, 0), font=_font(22))
    y = 50
    for label, a, b in tiles:
        d.text((20, y), label, fill=(0, 0, 0), font=_font(16))
        sheet.paste(a, (20, y + 24))
        sheet.paste(b, (40 + a.width, y + 24))
        y += a.height + 46
    sheet.save(out)
    return out


def sheet(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    outs = [kinds_sheet(folder / "1_every_join_kind_four_sides.png"),
            kinds_sheet(folder / "2_every_join_kind_ground_to_4m.png", hs=(0, 8, 4)),
            station_sheet(folder / "3_station1_west_half.png"),
            zoom_sheet(folder / "4_station1_his_pictures_places.png")]
    return "\n".join(str(o) for o in outs)
