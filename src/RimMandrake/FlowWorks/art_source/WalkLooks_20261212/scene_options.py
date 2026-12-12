#!/usr/bin/env python3
"""Offline pictures of the options for the faults of look of the FlowWorks 0.2.0 walk (2026-12-12), except the fountain
(fountain_options.py). Nothing here ships. Each option stands beside what the game drew on the walk.

    python3 scene_options.py OUT_DIR

renders/ (not committed) holds the Codex drawings: the art jobs fwlook_* of the art pipeline, one <job id>.png each.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1]
REPO = MOD.parents[2]
TEX = MOD / "Textures"
RM = TEX / "RimMandrake" / "FlowWorks"
SHOTS = REPO / "design" / "RimMandrake" / "validation_holding" / "flowworks_walk_20261212"
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
GROUND = (112, 90, 68, 255)


def load(p):
    return Image.open(p).convert("RGBA")


def render(name):
    """A Codex render with its faint alpha dust cut off."""
    source = HERE / "round_two" / "pipe_descent_kept.png" if name == "fwlook_pipe_descent_A" else HERE / "renders" / (name + ".png")
    im = load(source)
    im.putalpha(im.getchannel("A").point(lambda v: 0 if v < 24 else v))
    return im


def quad(im, i):
    """Cell i of a 2 x 2 sheet (top left, top right, bottom left, bottom right)."""
    w, h = im.width // 2, im.height // 2
    return im.crop(((i % 2) * w, (i // 2) * h, (i % 2 + 1) * w, (i // 2 + 1) * h))


def view_of(im, i):
    """Cell i of a sheet of four separate views, cut at the empty gutter nearest the middle: a drawing that runs a few
    pixels past the half would otherwise lose a sliver to its neighbour. Returned centred on a half-sheet canvas."""
    a = np.asarray(im)[..., 3] > 128
    h, w = a.shape

    def gutter(counts, n):
        lo, hi = int(n * 0.44), int(n * 0.56)
        best = np.flatnonzero(counts[lo:hi] == counts[lo:hi].min()) + lo
        return int(best[np.abs(best - n // 2).argmin()])

    y = gutter(a.sum(1), h)
    rows = a[:y] if i < 2 else a[y:]
    x = gutter(rows.sum(0), w)
    cell = im.crop(((0, x)[i % 2], (0, y)[i // 2], (x, w)[i % 2], (y, h)[i // 2]))
    art = cell.crop(cell.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox())
    out = Image.new("RGBA", (max(w // 2, art.width), max(h // 2, art.height)))
    out.alpha_composite(art, ((out.width - art.width) // 2, (out.height - art.height) // 2))
    return out


def shot(n):
    return load(next(SHOTS.glob("%d_*.png" % n)))


def ground(w, h):
    """The walk's own ground, sampled from a clean patch of his picture and mirrored so it repeats."""
    p = shot(9).crop((402, 100, 530, 228))
    q = Image.new("RGBA", (256, 256))
    q.paste(p, (0, 0))
    q.paste(p.transpose(Image.FLIP_LEFT_RIGHT), (128, 0))
    q.paste(q.crop((0, 0, 256, 128)).transpose(Image.FLIP_TOP_BOTTOM), (0, 128))
    out = Image.new("RGBA", (w, h))
    for x in range(0, w, 256):
        for y in range(0, h, 256):
            out.paste(q, (x, y))
    return out


def shade(im, k):
    a = np.asarray(im, float)
    a[..., :3] *= k
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def pipe_tile(look, cell):
    """The look's straight east-west tile at `cell` px a square."""
    a = load(RM / "Pipe" / look / "UniversalPipe_Atlas.png")
    t = a.width // 4
    return a.crop((2 * t, t, 3 * t, 2 * t)).resize((cell, cell), Image.LANCZOS)


def pipe_run(dst, look, cell, x0, x1, cy):
    tile = pipe_tile(look, cell)
    x = x0
    while x < x1:
        w = min(cell, x1 - x)
        dst.alpha_composite(tile.crop((0, 0, w, cell)), (x, cy - cell // 2))
        x += w


def font(size):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default()


def board(items, pad=16, label=30, bg=(38, 32, 27), scale=1.0):
    """Pictures side by side, each with its large label."""
    ims = [(t, im if scale == 1.0 else im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)) for t, im in items]
    widths = [max(im.width, int(font(label - 8).getlength(t)) + 8) for t, im in ims]
    out = Image.new("RGB", (sum(widths) + pad * (len(ims) + 1), max(i.height for _, i in ims) + label + pad * 2), bg)
    d = ImageDraw.Draw(out)
    x = pad
    for (t, im), w in zip(ims, widths):
        d.text((x, pad // 2), t, fill=(255, 225, 150), font=font(label - 8))
        out.paste(im, (x, label + pad), im if im.mode == "RGBA" else None)
        x += w + pad
    return out


def stack(rows, bg=(38, 32, 27)):
    out = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), bg)
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height
    return out


# ------------------------------------------------------------------------------------------------ station 92, the pit
def piece_of(cell_im, pipe_px):
    """A descent piece cut from its sheet cell and scaled so its pipe is `pipe_px` thick; returns the picture and the
    row of the pipe's centre in it."""
    a = np.asarray(cell_im)[..., 3] > 128
    box = Image.fromarray((a * 255).astype(np.uint8)).getbbox()
    rows = np.flatnonzero(a[:, box[0] + 8])
    thick, mid = rows[-1] - rows[0] + 1, (rows[-1] + rows[0]) / 2
    k = pipe_px / thick
    c = cell_im.crop(box)
    c = c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), Image.LANCZOS)
    return c, (mid - box[1]) * k


def flange(pipe_px):
    """A thin wall flange: the collar ring of the descent picture, stood upright."""
    cell = quad(render("fwlook_pipe_descent_A"), 1)
    a = np.asarray(cell)[..., 3] > 128
    box = Image.fromarray((a * 255).astype(np.uint8)).getbbox()
    w, h = box[2] - box[0], box[3] - box[1]
    ring = cell.crop((box[0] + int(w * 0.58), box[1] + int(h * 0.68), box[0] + int(w * 0.92), box[1] + int(h * 0.90)))
    ring = ring.rotate(90, expand=True).resize((max(6, round(pipe_px * 0.45)), round(pipe_px * 1.45)), Image.LANCZOS)
    return ring


def pit_pipe(sleeves, descent):
    """His picture with the pit crossing and the two surface ends redrawn. sleeves: now | none | flange."""
    base = shot(9)
    im = base.copy()
    if sleeves != "now":
        floor = base.crop((232, 276, 380, 306))
        im.paste(floor, (232, 306))
        im.paste(floor.crop((0, 22, 148, 30)).resize((148, 4)), (232, 336))
        run = base.crop((270, 310, 338, 336))
        for x in range(232, 379, 68):
            w = min(68, 379 - x)
            im.paste(run.crop((0, 0, w, 26)), (x, 310))
    if sleeves == "flange":
        f = shade(flange(20), 0.62)
        for x in (233, 379 - f.width):
            im.alpha_composite(f, (x, 322 - f.height // 2))
    if descent:
        cell = quad(render("fwlook_pipe_descent_" + descent), 0)
        piece, mid = piece_of(cell, 21)
        im.alpha_composite(piece, (38, round(322 - mid)))
        im.alpha_composite(piece.transpose(Image.FLIP_LEFT_RIGHT), (600 - piece.width, round(322 - mid)))
    return im


def descent_styles(letter):
    cell = 150
    out = ground(cell * 4, cell)
    sheet = render("fwlook_pipe_descent_" + letter)
    for i, look in enumerate(LOOKS):
        piece, mid = piece_of(quad(sheet, i), round(cell * 0.102))
        y = cell // 2
        x = cell * i + 62
        pipe_run(out, look, cell, cell * i + 6, x + 4, y)
        out.alpha_composite(piece, (x, round(y - mid)))
        _collar_coupler(out,look,x+1,y,cell)
    return out


def station_92():
    near = board([(t, pit_pipe(s, None).crop((206, 278, 406, 366)).resize((600, 264), Image.LANCZOS))
                  for t, s in (("now, close up", "now"), ("pit A, close up", "none"), ("pit B, close up", "flange"))])
    a = board([("now", pit_pipe("now", None)), ("pit A: no sleeves", pit_pipe("none", None)),
               ("pit B: thin wall flange", pit_pipe("flange", None))])
    return stack([near, a])


def station_92_end():
    """Where a surface pipe becomes a buried pipe: the elbow-down end piece, in place and in the four pipe styles."""
    b = board([("now: the pipe just stops", pit_pipe("none", None)), ("A: elbow down into a ground collar", pit_pipe("none", "A"))])
    c = board([("A in the four pipe styles (scrapper, industrial, modern, futuristic)", descent_styles("A"))], scale=2.0)
    return stack([b, c])


# Round two: wall penetrations are small rock pockets; the accepted surface collar stays intact.
SURFACE_PIPE_Y = 322
PIT_DROP_PX = 49             # north rim y93 to floor y142 in station 92's capture
COLLAR_ENTRY_Y = 371         # accepted collar's ground flange centre after registering its arm at y322
PIT_PIPE_Y = COLLAR_ENTRY_Y + PIT_DROP_PX
PIT_RUN = (236, 376)
PIT_SCENE_PX_PER_CELL = 196


def rough_hole_bounds():
    # The edge-on pockets stay strictly inside the vertical black surface rim at x226..231 and x379..382.
    return ((233, PIT_PIPE_Y - 14, 251, PIT_PIPE_Y + 15),
            (361, PIT_PIPE_Y - 14, 379, PIT_PIPE_Y + 15))


def _wall_hole(dst, cx, cy, right=False, foreground=False):
    """Darken the real painterly wall grain into a close-fitting entry pocket. A ragged wall lip occludes the pipe.
    The aperture is only a few pixels taller than the pipe, and narrow because this wall is nearly edge-on."""
    box = rough_hole_bounds()[int(right)]
    w,h = box[2]-box[0], box[3]-box[1]
    mask = Image.new("L",(w*3,h*3))
    md = ImageDraw.Draw(mask)
    if foreground:
        pts = [(0,1),(3,4),(5,7),(4,11),(6,15),(3,19),(5,23),(2,27),(0,28)]
    else:
        pts = [(1,7),(4,3),(8,0),(12,3),(16,6),(17,11),(15,18),(17,22),(12,27),(7,28),(2,24),(0,17)]
    if right:
        pts = [(w-1-x,y + (1 if x%3==0 and y<h-1 else 0)) for x,y in pts]
    md.polygon([(x*3,y*3) for x,y in pts],fill=255)
    mask = mask.resize((w,h),Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.30))
    if foreground:
        # Use actual stone from immediately above, not a painted flat rim or a metal band.
        patch = dst.crop((box[0],box[1]-61,box[2],box[3]-61))
        patch = shade(patch,0.91)
    else:
        patch = shade(dst.crop(box),0.36)
    dst.paste(patch,box[:2],mask)


def _collar_coupler(dst, look, x, cy, cell):
    """A short cylindrical sleeve makes the accepted elbow arm's join to the current pipe explicit.
    The sleeve uses that style's real pipe texture and round cross-section, rather than recolouring kept art."""
    tile = pipe_tile(look,cell)
    a = np.asarray(tile)[...,3]
    rows = np.flatnonzero(a[:,cell//4]>128)
    if not len(rows):
        return
    top,bottom = int(rows[0]),int(rows[-1])+1
    wide = max(5,round(cell*0.075))
    high = max(5,round((bottom-top)*1.24))
    strip = tile.crop((cell//4,top,cell//4+wide,bottom)).resize((wide,high),Image.Resampling.LANCZOS)
    strip = shade(strip,0.79)
    # Two brighter shoulders share the same cylindrical profile and read as a compression connection.
    edge = shade(strip.crop((0,0,1,high)),1.22)
    strip.alpha_composite(edge,(1,0))
    strip.alpha_composite(edge,(wide-2,0))
    dst.alpha_composite(strip,(round(x-wide/2),round(cy-high/2)))


def pit_round_two(descent=False, look="Scrapper"):
    """A complete, same-scale walk composite: the buried pipe is one wall depth below the surface collar entry.
    Both rock pockets are strictly inside the pit rim. Optional collars reuse the owner's accepted drawing."""
    base = shot(9)
    im = base.copy()
    # Erase old sleeves and the high crossing using the capture's floor and wall grain.
    im.paste(base.crop((232,270,379,305)),(232,305))
    if look != "Scrapper":
        for x0,x1 in ((0,70),(538,base.width)):
            im.paste(base.crop((x0,274,x1,302)),(x0,309))
            pipe_run(im,look,PIT_SCENE_PX_PER_CELL,x0,x1,SURFACE_PIPE_Y)
    for x,right in ((242,False),(369,True)):
        _wall_hole(im,x,PIT_PIPE_Y,right)
    tile = shade(pipe_tile(look,PIT_SCENE_PX_PER_CELL),0.66)
    x = PIT_RUN[0]
    while x<PIT_RUN[1]:
        width = min(tile.width,PIT_RUN[1]-x)
        im.alpha_composite(tile.crop((0,0,width,tile.height)),(x,PIT_PIPE_Y-tile.height//2))
        x += width
    for x,right in ((242,False),(369,True)):
        _wall_hole(im,x,PIT_PIPE_Y,right,foreground=True)
    if descent:
        i = LOOKS.index(look)
        piece,mid = piece_of(quad(render("fwlook_pipe_descent_A"),i),21)
        im.alpha_composite(piece,(38,round(SURFACE_PIPE_Y-mid)))
        im.alpha_composite(piece.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                           (600-piece.width,round(SURFACE_PIPE_Y-mid)))
        _collar_coupler(im,look,39,SURFACE_PIPE_Y,PIT_SCENE_PX_PER_CELL)
        _collar_coupler(im,look,599,SURFACE_PIPE_Y,PIT_SCENE_PX_PER_CELL)
    return im


def station_92_round_two():
    """Close entry pockets and all four complete pipe-style composites."""
    im = pit_round_two()
    near = im.crop((218,PIT_PIPE_Y-26,393,PIT_PIPE_Y+27)).resize((1050,318),Image.Resampling.LANCZOS)
    return stack([board([("Small rough rock pockets inside the pit rim",near)]),
                  board([("Walk before",shot(9)),("Scrapper: crossing below collar ground entry",im)]),
                  board([(look,pit_round_two(False,look)) for look in LOOKS[1:]])])


def station_92_end_round_two():
    """All four accepted collar styles, with real join sleeves and the repaired lower crossing in the same scene."""
    rows = [board([(look+": collar and buried crossing",pit_round_two(True,look)) for look in LOOKS[i:i+2]])
            for i in (0,2)]
    rows.append(board([("Accepted collars with joined arms: Scrapper / Industrial / Modern / Futuristic",descent_styles("A"))],scale=2.0))
    return stack(rows)


# ------------------------------------------------------------------------------------------------ the monitor
def monitor_row(letter, cell):
    sheet = render("fwlook_monitor_" + letter)
    out = ground(cell * 4 * 2, int(cell * 1.3))
    for i, look in enumerate(LOOKS):
        x = cell * 2 * i
        cy = int(cell * 0.75)
        art = quad(sheet, i).resize((cell, cell), Image.LANCZOS)
        a = np.asarray(art)
        col = int(np.flatnonzero((a[..., 3] > 128).any(0))[0]) + 1
        rows = np.flatnonzero(a[:, col, 3] > 128)               # the pipe stub where it enters
        mid = (rows[0] + rows[-1]) / 2 if rows.size else cell / 2
        pipe_run(out, look, cell, x + 4, x + cell * 2 - 4, cy)     # the pipe passes under the instrument
        out.alpha_composite(art, (x + cell // 2, round(cy - mid)))
    return out


def monitor():
    now = shot(10)
    rows = [board([("now (no style picker)", now)], scale=0.6)]
    for letter, name in (("A", "A: instrument cabinet, one big dial"), ("B", "B: gauge saddle with a lever"), ("C", "C: operator console")):
        rows.append(board([(name + "  (scrapper, industrial, modern, futuristic)", monitor_row(letter, 170))]))
        rows.append(board([("%s at true size in play, 64 px a square" % letter, monitor_row(letter, 64))]))
    return stack(rows)


# ------------------------------------------------------------------------------------------------ the four works
PX = 80                  # px a square on the works boards


# How the game turns a Graphic_Single picture for south, east, north, west (PIL degrees, counter-clockwise): the picture
# is drawn as it is facing north and turned clockwise by Rot4.AsAngle, so south is upside down.
TURNS = (180, -90, 0, 90)


def sized(im, cells_w, cells_h):
    return im.resize((round(cells_w * PX), round(cells_h * PX)), Image.LANCZOS)


def on_ground(im, w, h):
    out = ground(w, h)
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    return out


def machine(name):
    return load(TEX / "Things" / "Building" / "FlowWorks" / "Machinery" / ("RM_" + name + ".png"))


def wrecked(kind, name, draw):
    items = [("now", on_ground(sized(machine(name), draw, draw), 280, 280))]
    for letter, note in (("A", "A: rust, salt, tar"), ("B", "B: plus sand and dead weed")):
        items.append((note, on_ground(sized(render("fwlook_%s_wrecked_%s" % (kind, letter)), draw, draw), 280, 280)))
    return board(items)


DESAL_SHOWN = (("Wrecked", "Wrecked"), ("Kludged", "Kludged"), ("Repaired", "Refurbished"))


def desal_sheet(level):
    """The newest drawing of a level's four views. Kludged v3 (2026-12-12): the first set put the boiler in front in both
    the east and the west view; its east picture was the true west view, and v3 draws the east anew."""
    for again in ("_v3", "_v2", ""):
        name = "fwlook_desal_%s_facings%s" % (level, again)
        if (HERE / "renders" / (name + ".png")).exists():
            return render(name)
    raise FileNotFoundError("no drawing of the %s desalination plant in %s" % (level, HERE / "renders"))


def desal():
    rows = []
    for level, shown in DESAL_SHOWN:
        south = machine("DesalPlant_" + level)
        now = ground(PX * 17, PX * 4 + 10)
        for i, ang in enumerate(TURNS):                       # the game turns the one picture
            now.alpha_composite(sized(south, 4, 4).rotate(ang, expand=True), (i * PX * 4 + 14 * i, 5))
        sheet = desal_sheet(level)
        new = ground(PX * 17, PX * 4 + 10)
        for i, q in enumerate((0, 1, 2, 3)):                  # sheet: south, east, north, west
            new.alpha_composite(sized(view_of(sheet, q), 4, 4), (i * PX * 4 + 14 * i, 5))
        rows.append(board([("%s, now: south, east, north, west are one picture turned" % shown, now)]))
        rows.append(board([("%s, A: each side drawn" % shown, new)]))
    return stack(rows)


def works():
    title = Image.new("RGBA", (10, 1))                       # a heading row only: no picture under the title
    return stack([board([("WRECKED PUMPING STATION", title)], pad=8), wrecked("pumping", "PumpingStation_Wrecked", 3),
                  board([("WRECKED DETOX WORKS", title)], pad=8), wrecked("detox", "DetoxWorks_Wrecked", 3)])


TAR_SIDES = ("south", "east", "north", "west")
TAR_DRAW = 5.3            # squares a picture is drawn across: the one size at which his passed set fits 4 x 2


def tar_passed():
    """His passed set of 2026-11-30 (art_source/NextArt_2026-11-30), level by level, in the order south, east, north, west."""
    nx = HERE.parent / "NextArt_2026-11-30"
    fc, rf = nx / "tar_refinery_facings" / "pictures", nx / "tar_refinery_refine" / "pictures"
    return {
        "Wrecked": [rf / ("TarRefinery_WreckedTrial_%s.png" % d) for d in TAR_SIDES],
        "Kludged": [rf / "TarRefinery_Kludged_south.png"] + [fc / ("TarRefinery_Kludged_%s.png" % d) for d in TAR_SIDES[1:]],
        "Repaired": [fc / ("TarRefinery_Repaired_%s_lid.png" % d) for d in TAR_SIDES],
    }


def tar_fit(im, i):
    """One passed picture at TAR_DRAW squares, on the footprint turned so the long side faces south (4 x 2; east and west
    2 x 4). Returns (picture, its offset in squares from the footprint centre to the picture centre, footprint w, h): the
    picture is centred across the footprint and its foot stands on the footprint's south edge."""
    wide, deep = (2, 4) if i % 2 else (4, 2)
    box = im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    k = TAR_DRAW / im.width
    dx = -((box[0] + box[2]) / 2 - im.width / 2) * k            # the art centred across its footprint
    dz = (box[3] - im.height / 2) * k - deep / 2                  # its lowest pixel on the south edge
    return im.resize((round(TAR_DRAW * PX), round(TAR_DRAW * PX)), Image.LANCZOS), (dx, dz), wide, deep


def outline(dst, left, top, wide, deep):
    d = ImageDraw.Draw(dst)
    right, bottom = left + wide * PX - 1, top + deep * PX - 1
    d.rectangle((left, top, right, bottom), outline=(255, 225, 150, 200), width=2)
    for c in range(1, wide):
        d.line((left + c * PX, top, left + c * PX, bottom), fill=(255, 225, 150, 90))
    for r in range(1, deep):
        d.line((left, top + r * PX, right, top + r * PX), fill=(255, 225, 150, 90))


def tar():
    """Today's art (one picture turned, drawSize 3 x 3 on the 2 x 4 footprint) beside his passed set fitted to the
    footprint turned 4 x 2, every view on its footprint outline. No picture is redrawn or stretched."""
    slot, high = 6 * PX, int(6.4 * PX)
    rows = []
    for level, files in tar_passed().items():
        shown = "Refurbished" if level == "Repaired" else level
        now, new = ground(slot * 4 + 42, high), ground(slot * 4 + 42, high)
        lines, fits = Image.new("RGBA", now.size), Image.new("RGBA", new.size)
        south = machine("TarRefinery_" + level)
        for i, ang in enumerate(TURNS):
            cx, cy = i * (slot + 14) + slot // 2, high - int(2.4 * PX)
            wide, deep = (4, 2) if i % 2 else (2, 4)
            pic = sized(south, 3, 3).rotate(ang, expand=True)
            now.alpha_composite(pic, (cx - pic.width // 2, cy - pic.height // 2))
            outline(lines, cx - wide * PX // 2, cy - deep * PX // 2, wide, deep)
            pic, (dx, dz), wide, deep = tar_fit(load(files[i]), i)
            px, py = cx + dx * PX, cy - dz * PX
            new.alpha_composite(pic, (round(px - pic.width / 2), round(py - pic.height / 2)))
            outline(fits, cx - wide * PX // 2, cy - deep * PX // 2, wide, deep)
        now.alpha_composite(lines)
        new.alpha_composite(fits)
        rows.append(board([("%s, now: one picture turned (south, east, north, west), on its 2 x 4 footprint" % shown, now)]))
        rows.append(board([("%s, A: your passed set, long side to the south (4 x 2), drawn %.1f squares across" % (shown, TAR_DRAW), new)]))
    return stack(rows)


# ------------------------------------------------------------------------------------------------ station 83, the reel
def sweep(im, pts, tile, half=11):
    """The straight pipe tile bent along a path of points: its cross-section follows the path, so a bend reads as pipe."""
    mid = tile.height // 2
    prof = np.asarray(tile.crop((0, mid - half, tile.width, mid + half)), float)
    path = []
    for p, q in zip(pts, pts[1:]):
        n = max(2, int(((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5 * 4))
        path += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
    path.append(pts[-1])
    path = np.array(path, float)
    path = path[np.concatenate([[True], np.hypot(*np.diff(path, axis=0).T) > 1e-6])]   # no doubled points
    arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(path, axis=0).T))])
    tan = np.gradient(path, axis=0)
    tan /= np.linalg.norm(tan, axis=1)[:, None]
    out = np.asarray(im, float).copy()
    x0, y0 = (path.min(0) - half - 1).astype(int)
    x1, y1 = (path.max(0) + half + 2).astype(int)
    for y in range(y0, y1):
        for x in range(x0, x1):
            d2 = ((path - (x, y)) ** 2).sum(1)
            i = int(d2.argmin())
            if i in (0, len(path) - 1):
                if abs((x - path[i][0]) * tan[i][0] + (y - path[i][1]) * tan[i][1]) > 0.6:
                    continue
            off = tan[i][0] * (y - path[i][1]) - tan[i][1] * (x - path[i][0])
            row = off + half - 0.5
            if not -0.5 <= row <= 2 * half - 0.5:
                continue
            c = prof[int(min(max(round(row), 0), 2 * half - 1)), int(arc[i]) % tile.width]
            a = c[3] / 255
            out[y, x, :3] = out[y, x, :3] * (1 - a) + c[:3] * a
    im.paste(Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA"))


def bezier(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    return [tuple(v) for v in ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)]


def reel_feed(option):
    """His picture with the brown cloth strip replaced by the pipe's own tile, run to the middle of the reel's base."""
    base = shot(13)
    im = base.copy()
    clean = base.crop((370, 500, 520, 540))
    im.paste(clean, (366, 452))                               # the cloth strip goes
    im.paste(clean.crop((0, 0, 80, 14)), (440, 466))
    plate = base.crop((430, 396, 599, 470))
    tile = pipe_tile("Scrapper", 196)                          # his picture's pipe is 20 px thick
    P = lambda x, y: np.array((x, y), float)
    mx, my = 514, 438                                          # the middle of the reel's base plate
    piece, mid = piece_of(quad(render("fwlook_pipe_descent_A"), 0), 21)   # elbow and collar: the pipe enters the base
    cr = piece.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    foot = cr.crop((0, int(piece.height * 0.8), piece.width, piece.height)).getbbox()
    cx = (foot[0] + foot[2]) / 2                               # the collar's centre line
    cy = piece.height - (foot[2] - foot[0]) * 0.32
    im.paste(plate, (430, 396), plate)
    if option == "A":                                          # along at the pump's height, then an elbow up into it
        up = piece.transpose(Image.FLIP_TOP_BOTTOM)
        x0, y0 = int(round(mx - cx)), int(round(my - (up.height - cy)))
        sweep(im, [(366, 465), (x0 + 6, 465)], tile)
        im.alpha_composite(up, (x0, int(round(465 - (up.height - mid)))))
    else:                                                      # up to the middle height first, then in from the side
        sweep(im, bezier(P(366, 465), P(428, 465), P(418, my), P(468, my)) + [(mx, my)], tile)
        ring = piece.crop((foot[0], int(cy - (foot[2] - foot[0]) * 0.36), foot[2], piece.height))
        im.alpha_composite(ring, (int(round(mx - ring.width / 2)), int(round(my - ring.height / 2))))
    return im.crop((180, 300, 760, 540))


def reel():
    now = shot(13).crop((180, 300, 760, 540))
    return board([("now: hose cloth along the bottom edge", now), ("A: elbow up into the middle of the base", reel_feed("A")),
                  ("B: bend up, then straight into the middle", reel_feed("B"))], scale=1.1)


# ------------------------------------------------------------------------------------------------ station 75, the jetty
def jetty_two(im):
    """A jetty two squares long at 128 px a square, from one picture of its whole deck."""
    box = im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    return im.crop(box).resize((256, 150), Image.LANCZOS)


def jetty():
    d = RM / "SuspensionBridge" / "Scrapper"
    now = Image.new("RGBA", (256, 256))
    now.alpha_composite(load(d / "RM_SuspensionJetty_Steel_Strip_root.png"))
    two = Image.new("RGBA", (512, 256))
    two.alpha_composite(load(d / "RM_SuspensionJetty_Steel_Strip_root.png"), (0, 0))
    two.alpha_composite(load(d / "RM_SuspensionJetty_Steel_Strip_tip.png"), (256, 0))
    bridge = Image.new("RGBA", (512, 256))
    bridge.alpha_composite(load(d / "RM_SuspensionDeck_Steel_Strip_root.png"), (0, 0))
    bridge.alpha_composite(load(d / "RM_SuspensionDeck_Steel_Strip_tip.png"), (256, 0))

    def view(art):
        g = ground(300, 190)
        g.alpha_composite(jetty_two(art), (22, 20))
        return g.resize((450, 285), Image.LANCZOS)

    rows = board([("now (scrapper): planks with rust plates", view(two)),
                  ("A: new scrapper steel plate and grating", view(render("fwlook_jetty_steel_scrapper")))])
    others = []
    for look in ("Industrial", "Modern", "Futuristic"):
        others.append((look + " (unchanged, reads as steel)", view(load(RM / "SuspensionBridge" / look / "RM_SuspensionJetty_Steel_Strip_solo.png"))))
    return stack([board([("your walk picture, station 75", shot(14))], scale=0.6), rows, board(others, scale=0.7)])


# ------------------------------------------------------------------------------------------------ station 69, fences
CELL = 145
SUN_X, SUN_Z = 0.42, -0.30
RAIL_H, RAIL_T, BRACE, DECK_W = 0.45, 0.07, 0.12, 0.6953


def beam(dst, tex, p, q, w):
    """A textured beam from screen point p to q, w px wide."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = max(1, int(round((dx * dx + dy * dy) ** 0.5)))
    t = tex.resize((max(1, int(round(w))), max(1, int(round(w * tex.height / tex.width)))), Image.LANCZOS)
    strip = Image.new("RGBA", (t.width, n))
    for y in range(0, n, t.height):
        strip.alpha_composite(t.crop((0, 0, t.width, min(t.height, n - y))), (0, y))
    ang = np.degrees(np.arctan2(dx, dy))
    r = strip.rotate(ang, expand=True, resample=Image.BICUBIC)
    dst.alpha_composite(r, (int(round((p[0] + q[0] - r.width) / 2)), int(round((p[1] + q[1] - r.height) / 2))))


def timber_bridge(mode, north_south, look="Scrapper", cells=3):
    """The railed timber bridge as RM_DeckArt.PrintTimberRail lays it out. mode: now | lean | upright."""
    size = (int(2.2 * CELL), int((cells + 0.9) * CELL)) if north_south else (int((cells + 0.6) * CELL), int(2.2 * CELL))
    im = ground(*size)
    ImageDraw.Draw(im).rectangle((0, int(0.9 * CELL), size[0], size[1] - int(0.8 * CELL)) if north_south else
                                 (int(0.8 * CELL), 0, size[0] - int(0.8 * CELL), size[1]), fill=(46, 34, 25, 255))
    strip = load(RM / "SuspensionBridge" / look / "RM_SuspensionDeck_Timber_Strip_mid.png")
    tex = load(RM / "SuspensionBridge" / "Cables" / ("RM_Rail_Timber_%s.png" % look))
    origin = (size[0] / 2, size[1] - 0.45 * CELL) if north_south else (0.3 * CELL, size[1] / 2 + 0.15 * CELL)

    def at(along, side, h, shadow=False):
        """Cells along the bridge and across it (positive = screen right or up), at height h cells."""
        x, z = (side, along) if north_south else (along, side)
        if shadow:
            x, z = x + SUN_X * h, z + SUN_Z * h
        else:
            z += h
        return origin[0] + x * CELL, origin[1] - z * CELL

    deck = strip.resize((CELL, CELL), Image.LANCZOS)
    if north_south:
        deck = deck.rotate(90, expand=True)
    for i in range(cells):
        x, y = at(i + 0.5, 0, 0)
        im.alpha_composite(deck, (int(x - CELL / 2), int(y - CELL / 2)))
    sw = DECK_W / 2
    runs = []
    for sg in (-1, 1):
        flare = BRACE * sg if mode == "lean" else 0.0
        runs.append(((0, sw * sg + flare, RAIL_H), (cells, sw * sg + flare, RAIL_H), RAIL_T))
        for s in range(cells + 1):
            runs.append(((s, sw * sg, 0), (s, sw * sg + flare, RAIL_H + RAIL_T * 0.5), RAIL_T))
            if mode == "now":
                runs.append(((s, sw * sg + BRACE * sg, 0), (s, sw * sg, RAIL_H * 0.5), RAIL_T * 0.7))
    shadows = Image.new("RGBA", size)
    sd = ImageDraw.Draw(shadows)
    for p, q, w in runs:
        sd.line((at(*p, shadow=True), at(*q, shadow=True)), fill=(10, 8, 5, 82), width=max(1, int(w * CELL)))
    im.alpha_composite(shadows)
    for p, q, w in runs:
        beam(im, tex, at(*p), at(*q), w * CELL)
    if mode == "upright":                                   # a cap on each post head says "upright"
        d = ImageDraw.Draw(im)
        for sg in (-1, 1):
            for s in range(cells + 1):
                x, y = at(s, sw * sg, RAIL_H + RAIL_T * 0.5)
                r = RAIL_T * CELL * 0.85
                d.rectangle((x - r, y - r, x + r, y + r), fill=(96, 58, 32, 255))
                d.rectangle((x - r * 0.6, y - r * 0.6, x + r * 0.6, y + r * 0.6), fill=(178, 124, 76, 255))
    return im


def fences():
    rows = [board([("your walk picture, station 69", shot(15))], scale=0.5)]
    for ns, name in ((True, "north-south"), (False, "east-west")):
        rows.append(board([("now, " + name, timber_bridge("now", ns)), ("A: posts lean out, no braces", timber_bridge("lean", ns))], scale=0.8))
    rows.append(board([("A in the other three looks", stack([board([(l, timber_bridge("lean", False, l, 2)) for l in LOOKS[1:]])]).convert("RGBA"))],
                      scale=0.7))
    return stack(rows)


def main(argv):
    out = Path(argv[0]) if argv else Path(".")
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in (("pit_pipe", station_92), ("pit_end", station_92_end), ("monitor", monitor), ("works_wrecked", works), ("desal", desal),
                     ("tar", tar), ("reel", reel), ("jetty", jetty), ("fences", fences)):
        if argv[1:] and name not in argv[1:]:
            continue
        im = fn()
        im.save(out / (name + ".png"))
        print(name, im.size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
