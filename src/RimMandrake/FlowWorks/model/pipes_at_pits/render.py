"""Draw a pipe layout over the shipped pit picture (pitdraw's faces, floor shade; underliquid's sheet), from line segments only.

Scale: GAME = 32 px a cell (a 1080p screen at RimWorld's default zoom shows a cell at about 30-40 px [guess ~70%]); x4 = 128 px.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pitdraw  # noqa: E402
import underliquid  # noqa: E402

from heightfn import PIPE_WIDTH  # noqa: E402

GAME = 32
GROUND = (0.74, 0.66, 0.50)
FACE_N = 0.46
FACE_S = 0.60
LINE = (0.10, 0.08, 0.06)
COPPER = (0.80, 0.50, 0.22)
TAR = (0.10, 0.08, 0.07)
OVERLAY = (0.20, 0.95, 1.0)


def _c(rgb, k=1.0, a=255):
    return tuple(max(0, min(255, int(round(v * k * 255)))) for v in rgb) + (a,)


class Canvas:
    def __init__(self, depth, scale):
        self.depth, self.s = depth, scale
        self.rows, self.cols = len(depth), len(depth[0])
        self.img = Image.new("RGB", (self.cols * scale, self.rows * scale), (0, 0, 0))
        self.dr = ImageDraw.Draw(self.img, "RGBA")

    def px(self, X, Z):
        return (X * self.s, (self.rows - Z) * self.s)

    def cell_rect(self, r, c, x0, z0, x1, z1, fill):
        """A rectangle in cell-local units (z up from the cell's south edge)."""
        zb = self.rows - 1 - r
        a = self.px(c + x0, zb + z1)
        b = self.px(c + x1, zb + z0)
        x0, y0, x1, y1 = a[0], a[1], max(a[0], b[0] - 1), max(a[1], b[1] - 1)
        self.dr.rectangle([x0, y0, x1, y1], fill=fill)

    def line(self, p, q, rgb_a, width_cells):
        w = max(1, int(round(width_cells * self.s)))
        self.dr.line([self.px(*p), self.px(*q)], fill=rgb_a, width=w)


def draw_ground(cv: Canvas, levels):
    d = cv.depth
    for r in range(cv.rows):
        for c in range(cv.cols):
            k = pitdraw.floor_brightness(d[r][c]) if d[r][c] > 0 else 1.0
            cv.cell_rect(r, c, 0, 0, 1, 1, _c(GROUND, k))
    for r in range(cv.rows):
        for c in range(cv.cols):
            segs, _ = pitdraw.plan_cell(d, levels, None, r, c)
            for sg in segs:
                k = sg["kind"]
                if k == "north_face" or k.startswith("corner_n"):
                    x0, z0, x1, z1 = sg["rect"]
                    cv.cell_rect(r, c, x0, z0, x1, z1, _c(GROUND, FACE_N))
                elif k.startswith("side_face"):
                    x0, z0, x1, z1 = sg["rect"]
                    cv.cell_rect(r, c, x0, z0, x1, z1, _c(GROUND, FACE_S))
                elif k == "south_lining":
                    cv.cell_rect(r, c, 0, 0, 1, sg["size"], _c(LINE, 1, 200))
                elif k == "rim_line":
                    cv.cell_rect(r, c, 0, 1 - sg["size"], 1, 1, _c(LINE))
                elif k == "side_line_w":
                    cv.cell_rect(r, c, 0, 0, sg["size"], 1, _c(LINE))
                elif k == "side_line_e":
                    cv.cell_rect(r, c, 1 - sg["size"], 0, 1, 1, _c(LINE))


def _shade(h):
    """A pipe in a pit is darkened HALF as much as the floor under it: it still reads as deeper, and it keeps its contrast
    against the floor (a pipe shaded like its floor vanishes on a 4 m floor: first picture of this study)."""
    return 0.5 + 0.5 * pitdraw.floor_brightness(int(round(h))) if h > 0 else 1.0


def draw_spans(cv: Canvas, lay):
    """The span is GSS's aerial mesh, at the aerial altitude: drawn after (above) the liquid sheet."""
    for q in lay.pieces:
        if q.kind == "span":
            cv.line(q.a, q.b, _c(COPPER), PIPE_WIDTH)


def draw_pipe(cv: Canvas, lay, only_seen=True):
    w = PIPE_WIDTH
    for q in lay.pieces:
        if q.kind == "span":
            # its shadow falls on the gap's floor only (bank edge to bank edge: half a cell in from each bank centre)
            L = ((q.b[0] - q.a[0]) ** 2 + (q.b[1] - q.a[1]) ** 2) ** 0.5
            ux, uz = (q.b[0] - q.a[0]) / L, (q.b[1] - q.a[1]) / L
            a = (q.a[0] + ux * 0.5, q.a[1] + uz * 0.5 - 0.10)
            b = (q.b[0] - ux * 0.5, q.b[1] - uz * 0.5 - 0.10)
            cv.line(a, b, (0, 0, 0, 70), w)
    for q in lay.pieces:
        if only_seen and not q.seen:
            continue
        if q.a == q.b:
            continue
        n = 8 if q.kind == "riser" else 1
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            p = (q.a[0] + (q.b[0] - q.a[0]) * t0, q.a[1] + (q.b[1] - q.a[1]) * t0)
            r_ = (q.a[0] + (q.b[0] - q.a[0]) * t1, q.a[1] + (q.b[1] - q.a[1]) * t1)
            h = q.h0 + (q.h1 - q.h0) * (t0 + t1) / 2
            cv.line(p, r_, _c(COPPER, _shade(h)), w)
    for kind, p, _ in lay.marks:
        X, Z = p
        x, y = cv.px(X, Z)
        rr = max(1, int(cv.s * w * 0.75))
        if kind == "elbow":
            cv.dr.ellipse([x - rr * 0.8, y - rr * 0.8, x + rr * 0.8, y + rr * 0.8], fill=_c(LINE, 1, 160))
        elif kind == "collar":
            cv.dr.ellipse([x - rr * 1.6, y - rr * 1.2, x + rr * 1.6, y + rr * 1.2], fill=_c((0.38, 0.30, 0.20)))
            cv.dr.ellipse([x - rr, y - rr, x + rr, y + rr], fill=_c(LINE))
        elif kind == "cap":
            cv.dr.rectangle([x - rr, y - rr, x + rr, y + rr], fill=_c(COPPER, 0.6))
        elif kind == "junction":
            cv.dr.ellipse([x - rr * 1.2, y - rr * 1.2, x + rr * 1.2, y + rr * 1.2], fill=_c(COPPER, 0.8))


def draw_liquid(cv: Canvas, levels, clarity, lay):
    """The shipped sheet: alpha 1 - seen(clarity, metres over the floor); the faces above the line and the pipe pieces on them
    drawn again over it (they stand above the line)."""
    if not levels:
        return
    d = cv.depth
    colour = underliquid.body(underliquid.WATER_COLOUR) if clarity > 0 else TAR
    for r in range(cv.rows):
        for c in range(cv.cols):
            lv = levels[r][c]
            if d[r][c] <= 0 or lv <= 0:
                continue
            a = 1.0 - underliquid.seen(clarity, lv * 0.5)
            cv.cell_rect(r, c, 0, 0, 1, 1, _c(colour, 1, int(a * 255)))
            # above the line: the exposed faces, and any riser on them
            segs, _ = pitdraw.plan_cell(d, levels, None, r, c)
            for sg in segs:
                if "rect" in sg and (sg["kind"] == "north_face" or sg["kind"].startswith("side_face")):
                    x0, z0, x1, z1 = sg["rect"]
                    k = FACE_N if sg["kind"] == "north_face" else FACE_S
                    cv.cell_rect(r, c, x0, z0, x1, z1, _c(GROUND, k))
                    _redraw_risers_in(cv, lay, r, c, sg["rect"])


def _redraw_risers_in(cv, lay, r, c, rect):
    x0, z0, x1, z1 = rect
    zb = cv.rows - 1 - r
    for q in lay.pieces:
        if q.kind != "riser" or q.a == q.b or not q.seen:
            continue
        n = 16
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            p = (q.a[0] + (q.b[0] - q.a[0]) * t0, q.a[1] + (q.b[1] - q.a[1]) * t0)
            s_ = (q.a[0] + (q.b[0] - q.a[0]) * t1, q.a[1] + (q.b[1] - q.a[1]) * t1)
            mid = ((p[0] + s_[0]) / 2 - c, (p[1] + s_[1]) / 2 - zb)
            if x0 - 1e-6 <= mid[0] <= x1 + 1e-6 and z0 - 1e-6 <= mid[1] <= z1 + 1e-6:
                h = q.h0 + (q.h1 - q.h0) * (t0 + t1) / 2
                cv.line(p, s_, _c(COPPER, _shade(h)), PIPE_WIDTH)


def draw_overlay(cv: Canvas, lay):
    for q in lay.pieces:
        if q.a == q.b:
            continue
        cv.line(q.a, q.b, _c(OVERLAY, 1, 230), 0.06)


def picture(depth, lay, levels=None, clarity=0.45, scale=GAME, overlay=False):
    cv = Canvas(depth, scale)
    draw_ground(cv, levels)
    draw_pipe(cv, lay)
    draw_liquid(cv, levels, clarity, lay)
    draw_spans(cv, lay)
    if overlay:
        draw_overlay(cv, lay)
    return cv.img.convert("RGB")
