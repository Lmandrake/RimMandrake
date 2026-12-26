#!/usr/bin/env python3
"""fixture_redraw.py - draw the pictures of our things that are neither worn nor carried: buildings, ship things, food,
projectiles, floors, button pictures. What each one shows is in fixture_text.py.

  list [--group G]                       every row, with the state of its picture (installed, or owed)
  file --round N [--fix TEXT] [--group G | key ...] [--dry-run]      file the drawing jobs on the art queue
  file --sides --round N [...]           the other sides of the buildings, each painted anew after their finished front (file the
                                         front first, then this when the front is drawn)
  fetch / fit --round N [keys]           copy finished drawings here; make the game's files from them
  sheet --round N --out FILE [keys]      a page for the judge: each picture on the ground at game scale beside a person
  install --round N --verdict FILE [--dry-run] [keys]     install what the verdict file says KEEP for, by art.py's own
                                         install, and point the def at it (`wire`)

The judge is a fresh agent under design/RimMandrake/art_judge_brief.md; its verdict file names each picture by its key."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import carried_gear_redraw as C  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402
from fixture_text import TEXT  # noqa: E402

REPO = D.REPO
ITEM = "RIMMANDRAKE_REGENERATE_THE_ART_OF_OUR_CUSTOM_GEAR_AND_THE"
FACINGS = ("east", "south", "north")
PX = 128                # pixels for each map cell, from 256 up to 1024 on a side
FILL = 0.96             # the part of the canvas that a fitted picture reaches on its longer side
NO_FILE = ("design/",)  # pictures for a design, with no mod to install into
CAMERA = ("Seen by the game's fixed camera: orthographic, looking down from about thirty-five degrees above level, the front edge parallel to the "
          "lower edge of the canvas, the top face fully visible and lit from above, every round top an ellipse about half as tall as it is wide.")
FRAMES = {
    "single": "A RimWorld building sprite: {what}. The object alone, whole, filling most of the canvas. " + CAMERA,
    "multi": "A RimWorld building sprite: {what}. The object alone, whole, filling most of the canvas. It covers a footprint of {cells} map cells. " + CAMERA,
    "item": "A RimWorld item icon: {what}. The object alone as it lies on the ground, seen from slightly above, no hand and no person, filling most of the canvas.",
    "worn": "A RimWorld clothing item icon: {what}. The garment alone, laid out facing the viewer, no person inside it, filling most of the canvas.",
    "icon": "A RimWorld button picture: {what}. One bold simple shape that reads at the size of a thumbnail, filling most of the canvas, no writing and no frame.",
    "ground": ("A seamless repeating RimWorld ground texture seen from straight above: {what}. It fills the whole square to every edge, evenly lit, the detail "
               "small and even over the whole square, with no large single feature, no border and no shadow, so that it repeats edge to edge."),
}
FRAMES |= {
    "shot": "A RimWorld sprite: {what}. That one object alone, whole and centred, filling most of the canvas.",
    "flat": "A RimWorld sprite: {what}. It lies flat and is seen from straight above, square to the canvas, whole, filling most of the canvas.",
    "tank": FRAMES["single"] + " The whole inside of the glass cylinder is painted as one flat pure magenta area, with nothing in it and no reflections over it.",
}
LOOKS = {                # the materials that fixture_made.py puts together
    "ground": FRAMES["ground"],
    "strip": ("A repeating RimWorld wall and pipe texture band: {what}. One level band that runs unbroken from the left edge of the canvas to the right edge, "
              "a third of the canvas high, across its middle, seen exactly straight on with no perspective, evenly lit, its top and bottom edges straight. Above and below it is transparent background."),
    "full": "A flat RimWorld texture: {what}. It fills the whole square to every edge, seen exactly straight on with no perspective, evenly lit, nothing around it.",
    "object": FRAMES["shot"],
}
PAINT = C.STYLE
FLAT = "A hand-painted oil illustration in the manner of vanilla RimWorld floor art: broad matte painted values, soft visible brushstrokes, muted natural colour."
GREY = "Painted only in neutral greys from near-white to mid grey: the game multiplies its colour in."
TONE = " Unlit and matte: no lit lamp, no glow, no smoke, nothing around it, no writing."
GLOWS = {               # one drawing of light for each family; the code makes the colours
    "bolt": "one short fat streak of light, a rounded blunt head at the top and a tail that thins to nothing at the bottom",
    "lance": "one long slim straight streak of light, rounded at the top, even in width for most of its length and narrowing to a fine point at the bottom",
    "ion": "one short ragged streak of electric light, a round bright head at the top, thin forked sparks curling close round its tail, thinning to nothing at the bottom",
    "beam": "one long straight ray of light running the full height of the canvas at even width, bright narrow core and soft edges",
    "ball": "one round ball of churning light with a bright centre and a soft uneven rim",
    "ring": "one thin round ring of light, open and dark in its middle, soft on both edges",
    "arc": "one straight upright bolt of forked electric discharge with small side branches, running the full height of the canvas",
}
GLOW = ("A light effect for a game, on a pure black background: {shape}. White and pale grey light only, brightest in its middle and falling off smoothly to pure "
        "black well inside the canvas edges, upright and exactly centred, no object, no smoke, no scenery.")


VIEWS = {               # a building is drawn front first; its other sides are painted after the finished front, never turned pictures of it
    "south": "It is seen from its front: the front wall stands upright across the lower part of the picture and the top face lies above it.",
    "east": ("Paint the object of the attached picture again as it stands after a quarter turn on the ground, seen by the same fixed camera from the same height. Its front "
             "now faces the right edge of the canvas. The end that was at the left of the attached picture is now nearest to the viewer, at the bottom; the end that "
             "was at the right is farthest away, at the top. The near end wall stands upright at the bottom of the picture and the top face runs away above it, its two long edges parallel, as wide at the far end as at the near end. "
             "Everything that stands on the object still stands upright, bases down, seen from its side. This is a new view with new shapes, not the attached picture turned round."),
    "north": ("Paint the object of the attached picture again as seen from behind, by the same fixed camera from the same height. Left and right change places. Its plain back wall "
              "stands upright across the lower part of the picture, without the doors, screens and handles of the front, and the top face lies above it. Everything "
              "that stands on the object still stands upright, bases down, seen from its back."),
}


def view_of(r: dict, facing: str) -> str:
    w, h = r["cells"] if facing != "east" else r["cells"][::-1]
    shape = ("" if w == h else " On the canvas the object is a wide low shape, about {:g} times as wide as it is tall.".format(round(w / h, 1)) if w > h else
             " On the canvas the object is a narrow tall shape running from the bottom to the top, about {:g} times as tall as it is wide.".format(round(h / w, 1)))
    return VIEWS[facing] + shape


def rows(keys=(), group=None) -> list[tuple[str, dict]]:
    if bad := [k for k in keys if k not in TEXT]:
        raise SystemExit(f"unknown key(s): {bad}; `list` names them")
    return [(k, r) for k, r in TEXT.items() if (not keys or k in keys) and (not group or r["group"] == group)]


def jobs_of(k: str, r: dict, rnd: int) -> dict:
    """{part: queue job id}. A colour of a glow has no job of its own: it is made from its family's one drawing."""
    if r["kind"] == "made":
        return {p + f: j for p in r["parts"] for f, j in jobs_of(p, TEXT[p], rnd).items()}
    if r["kind"] == "glow":
        return {"": f"fixt_glow_{r['shape']}_v{r.get('round', rnd)}"}
    base = f"fixt_{k}_v{rnd}"
    return {f: f"{base}_{f}" for f in facings(r)} if r["kind"] == "multi" else {"": base}


def facings(r: dict) -> tuple:
    return tuple(r.get("facings", FACINGS))


def size_px(r: dict, facing: str = "") -> tuple[int, int]:
    """The canvas of the installed picture; a building that lies longer one way is drawn the other way round from the side."""
    if "px" in r:
        w, h = r["px"]
    elif r["kind"] in ("part", "made"):
        w = h = 1024 if r.get("look") == "ground" else 512
    elif r.get("like") and r["kind"] != "ground":
        w, h = max((Image_size(p) for p in shipped(r)), default=(256, 256))
        w, h = (max(256, w), max(256, h)) if w == h else (w, h)
        if r["kind"] in ("multi", "single", "tank", "shot", "flat"):       # never coarser than the brief's 128 px for each cell (D2)
            need = min(1024, 128 * max(r.get("draw", r.get("cells", (1, 1)))))
            if (k := need / max(w, h)) > 1.1:
                w, h = round(w * k), round(h * k)
        return (w, h)
    elif r["kind"] in ("item", "worn", "icon", "glow"):
        w = h = 256
    elif r["kind"] == "ground":
        w = h = 1024
    else:
        w, h = r.get("draw", r["cells"])
        k = max(256 / min(w, h), PX)
        k = min(k, 1024 / max(w, h))
        w, h = round(w * k), round(h * k)
    return (h, w) if facing in ("east", "west") else (w, h)


def Image_size(p: Path) -> tuple[int, int]:
    from PIL import Image
    return Image.open(p).size


def shipped(r: dict, facing: str = "") -> list[Path]:
    """The pictures that stand at the row's path now (of one facing, when it is named)."""
    root, tex = REPO / r["mod"] / "Textures", r["tex"] + r.get("suffix", "")
    ends = [f"_{facing}"] if facing else [""] if r["kind"] != "multi" else [f"_{f}" for f in (*FACINGS, "west")]
    return [p for e in ends if (p := root / f"{tex}{e}.png").is_file()]


def donor_box(r: dict, facing: str = "") -> tuple | None:
    """Where the shipped picture stood on its canvas, as four parts of one. A light that lies on black is measured by its brightness."""
    if "box" in r:
        return r["box"]
    turned = facing == "east" and not shipped(r, "east") and shipped(r, "west")       # the old set drew the other side only
    ps = [p for p in shipped(r, facing) or turned or shipped(r, "south") or shipped(r) if min(Image_size(p)) > 16]
    if not r.get("like") or not ps:
        return None
    a = W._rgba(W.outline_of(ps[0]))
    seen = a[..., 3] * (a[..., :3].max(2) if r.get("beam") else 1)
    x0, y0, x1, y1 = C.box(seen)
    h, w = seen.shape
    x0, x1 = (1 - x1 / w, 1 - x0 / w) if turned else (x0 / w, x1 / w)
    more = (x1 - x0) * (r.get("broad", 1) - 1) / 2
    return x0 - more, y0 / h, x1 + more, y1 / h


def prompt_for(r: dict) -> str:
    if r["kind"] == "glow":
        return GLOW.format(shape=GLOWS[r["shape"]])
    text = (LOOKS[r["look"]] if r["kind"] == "part" else FRAMES[r["kind"]]).format(what=r["what"], cells=" by ".join(map(str, r.get("cells", ()))))
    paint = FLAT if r.get("look", r["kind"]) in ("ground", "full") else PAINT
    if r.get("tint"):
        paint = re.sub(r"(Painted in full natural colour, rich but matte|muted natural colour)\.", GREY, paint)
    return f"{text} {paint}{'' if r['kind'] in ('ground', 'icon', 'shot', 'part') or r.get('lit') else TONE}"


def queue_rows(todo, rnd: int, fix: str, priority: int, sides: bool = False, only=(), front: int = 0) -> list[dict]:
    """The queue rows of a round. A building gives its front, or with `sides` its other sides, made after the finished front
    (that of round `front`, when this round draws no new one); `only`: these sides alone."""
    out, seen = [], set()
    for k, r in todo:
        if r["kind"] == "made":         # its parts are rows of their own
            continue
        ids = jobs_of(k, r, rnd)
        for f, base in ids.items():
            if base in seen or (sides if f in ("", "south") else not sides) or (only and f not in only):
                continue
            seen.add(base)
            out.append(queue_row(r, base, f, jobs_of(k, r, front or rnd), fix, priority))
    return out


def queue_row(r: dict, base: str, facing: str, ids: dict, fix: str, priority: int) -> dict:
    big = 1024 if max(size_px(r)) > 512 else 512
    row = dict(id=base, rimflow_item_id=ITEM, prompt=prompt_for(r) + (f" {view_of(r, facing)}" if facing else "") + (f" {fix}" if fix else ""), canvas_w=big, canvas_h=big,
               facings=[], priority=priority,
               background="#000000" if r["kind"] == "glow" else "transparent", target_texpath=r["tex"], biome_neutral=True,
               drawsize=r.get("ds") or max(r.get("draw", r.get("cells", (1,)))), oversize_reason="drawn large, then fitted to the game's size",
               style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines, no writing.")
    if r.get("look", r["kind"]) in ("ground", "full"):
        row["background"] = "#7a6a52"
    if r["defs"]:
        row["target_def"] = r["defs"][0]
    else:
        row["no_subject"] = "a picture with no def of its own yet, or the light of a projectile"
    if r.get("canon"):
        row["canon_reference"] = f"/home/mandrake/rm/bench/{r['canon']}"
    if facing not in ("", "south"):
        row["derive_from"] = ids["south"]
    if r.get("after"):          # another side of a thing that is drawn already: painted after that picture
        row["derive_from"] = last_drawing(data() / "renders" / f"fixt_{r['after']}_v99.png").stem
    return row


# ------------------------------------------------------------------------------------------------- from a drawing to the game's files
def data() -> Path:
    p = D.data().parent / "fixtures"
    (p / "renders").mkdir(parents=True, exist_ok=True)
    return p


def fit_box(src, wh: tuple[int, int], fill: float = FILL, box: tuple | None = None, tall: bool = False, foot: bool = False):
    """The drawing trimmed, scaled evenly and centred in `box` (parts of the canvas `wh`), or in the middle `fill` of the canvas.
    foot: it stands on the lower edge of `box`, where the old picture stood.
    tall: the height of the box alone decides, so a figure with spread arms is as big from the front as from the side."""
    import numpy as np
    from PIL import Image
    clean = W.without_crumbs(src)
    im = Image.fromarray((np.clip(clean, 0, 1) * 255 + 0.5).astype(np.uint8)).crop(C.box(clean[..., 3]))
    x0, y0, x1, y1 = box or ((1 - fill) / 2, (1 - fill) / 2, (1 + fill) / 2, (1 + fill) / 2)
    k = min(wh[0] * (1 if tall else x1 - x0) / im.width, wh[1] * (y1 - y0) / im.height)
    im = im.resize((max(round(im.width * k), 1), max(round(im.height * k), 1)), Image.LANCZOS)
    out = Image.new("RGBA", wh)
    out.paste(im, (round(wh[0] * (x0 + x1) / 2 - im.width / 2), round(wh[1] * y1 - im.height if foot else wh[1] * (y0 + y1) / 2 - im.height / 2)))
    return np.asarray(out, dtype=np.float32) / 255.0


def without_haze(im, floor: float = 0.16):
    """The picture without its faintest alpha. A painter leaves a thin veil round a flying thing, which shows as a pale box in the game."""
    im = im.copy()
    im[..., 3] = ((im[..., 3] - floor) / (1 - floor)).clip(0, 1)
    return im


def light(src, colour, wh, box: tuple | None = None, on_black: bool = False, rings: int = 1, double: bool = False, thick: float = 0):
    """White light on black, coloured and laid in `box`: a white core that falls to `colour` at the edge. rings: that many of it, one
    below the other and each smaller; double: two side by side. Alpha is the light itself, so no dark
    fringe shows; on_black keeps it opaque on black for a shader that adds light."""
    import numpy as np
    from PIL import Image, ImageFilter
    v = src[..., :3].max(2) * src[..., 3]
    v = np.clip((v - 0.03) / max(float(np.percentile(v[v > 0.03], 99)) - 0.03, 1e-3), 0, 1) if (v > 0.03).any() else v * 0
    y, x = np.nonzero(v > 0.04)
    if not len(x):
        raise ValueError("the drawing holds no light")
    im = Image.fromarray((v[y.min():y.max() + 1, x.min():x.max() + 1] * 255 + 0.5).astype(np.uint8))
    x0, y0, x1, y1 = (round(v) for v in np.array(box or (0.2, 0.02, 0.8, 0.98)) * (wh * 2))
    bw, bh = x1 - x0, y1 - y0
    spots = [(x0, y0, bw, bh)]
    if double:
        spots = [(x0, y0, round(bw * 0.42), bh), (x1 - round(bw * 0.42), y0, round(bw * 0.42), bh)]
    elif rings > 1:
        spots = [(round(x0 + bw * 0.1 * i), round(y0 + bh * i / (rings + 0.3)), round(bw * (1 - 0.2 * i)), round(bh / rings * (1.25 - 0.12 * i))) for i in range(rings)]
    v = np.zeros((wh[1], wh[0]), dtype=np.float32)
    for x, y, w, h in spots:
        page = Image.new("L", wh)
        page.paste(im.resize((max(w, 1), max(h, 1)), Image.LANCZOS), (x, y))
        v = np.maximum(v, np.asarray(page, dtype=np.float32) / 255.0)
    if thick:                       # a line widened to this part of the page's width, with a soft edge
        n = 2 * round(wh[0] * thick / 2) + 1
        v = np.asarray(Image.fromarray((v * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(n)).filter(ImageFilter.GaussianBlur(n / 4)), dtype=np.float32) / 255.0
    v = np.clip((v - 0.06) / 0.94, 0, 1)[..., None]      # the light ends at nothing before the edge of its box: no square shows
    core = np.clip((v - 0.55) / 0.4, 0, 1)
    rgb = np.array(colour, dtype=np.float32) / 255.0 * (1 - core) + core
    if on_black:
        return np.concatenate([rgb * v, np.ones_like(v)], 2)
    return np.concatenate([rgb, np.clip(v * 1.25, 0, 1)], 2)


def files_of(k: str, r: dict) -> list[str]:
    """The paths, under the mod's Textures folder, that a finished row installs."""
    if r["kind"] in ("part", "made"):
        return r.get("files", [])
    if r["kind"] == "multi":
        return [f"{r['tex']}_{f}.png" for f in (*facings(r), *(("west",) if west(r) else ()))]
    if r["kind"] == "item" and r.get("pile", 1) > 1:
        name = r["tex"].split("/")[-1]
        return [f"{r['tex']}/{name}_{c}.png" for c in "abcdef"[:r["pile"]]]
    return [f"{r['tex']}{r.get('suffix', '')}.png"] + ([f"{r['tex']}_m.png"] if r.get("mask") else [])


def west(r: dict) -> bool:
    """An old west picture stands at the path: ours must replace it, or the game goes on showing it."""
    return r["kind"] == "multi" and bool(shipped(r, "west"))


def glass(pic):
    """The flat magenta that stands for the glass turned into nearly clear pale glass."""
    import numpy as np
    r, g, b, a = (pic[..., i] for i in range(4))
    k = np.clip((np.minimum(r, b) - g - 0.15) / 0.35, 0, 1)[..., None]
    rgb = pic[..., :3] * (1 - k) + np.array((0.80, 0.93, 0.95), dtype=np.float32) * k
    return np.concatenate([rgb, a[..., None] * (1 - 0.88 * k)], 2)


def render(job: str) -> Path:
    """The newest drawing of a job, whatever round the thing made from it is in."""
    have = sorted((data() / "renders").glob(f"{job.rpartition('_v')[0]}_v*.png"), key=lambda p: int(p.stem.rpartition("_v")[2]))
    return have[-1] if have else data() / "renders" / f"{job}.png"


def made(k: str, r: dict, raw: dict, out: Path) -> list[Path]:
    import fixture_made
    from PIL import Image
    if r["make"].startswith("floor"):
        r = dict(r, means=[float(W._rgba(W.outline_of(REPO / r["mod"] / "Textures" / f))[..., :3].mean()) for f in r["files"]])
    parts = []
    for p in r["parts"]:
        q = TEXT[p]
        src = W._rgba(render(next(iter(jobs_of(p, q, 1).values()))))
        if q.get("span"):
            src = spanned(without_haze(src), q)
        parts.append(light(src, q["colour"], size_px(q), donor_box(q)) if q["kind"] == "glow" else
                     src if q["kind"] == "part" else fit_box(src, size_px(q), box=donor_box(q)))
    res = []
    for f, im in zip(r["files"], fixture_made.MAKE[r["make"]](r, parts), strict=True):
        q = out / Path(f).name
        im.save(q)
        if r["make"].startswith("floor"):
            import terrain_wrap
            if bad := terrain_wrap.problems(q):
                raise ValueError(f"{k}: {q.name} does not repeat cleanly: {bad}")
        res.append(q)
    return res


def colour_mask(size: int, second, bare):
    """The two-colour shader's mask of a grey hull. All of it takes the ship's first colour (red), the plates `second` take the second
    (green), and `bare` (cockpit glass, vents, engines) keep the drawing's own. Each is a list of outlines in hundredths of the canvas."""
    from PIL import Image, ImageDraw
    page = Image.new("RGB", (size * 2, size * 2), (255, 0, 0))
    d = ImageDraw.Draw(page)
    for shapes, c in ((second, (0, 255, 0)), (bare, (0, 0, 0))):
        for shape in shapes:
            d.polygon([(x * size / 50, y * size / 50) for x, y in shape], fill=c)
    return page.resize((size, size), Image.LANCZOS)


def last_drawing(p: Path) -> Path:
    """This round's drawing, or the newest earlier one: a round that redraws one side, or changes the fitting only, keeps the rest."""
    stem, n, tail = re.fullmatch(r"(.*_v)(\d+)(.*)", p.name).groups()
    return next((q for i in range(int(n), 0, -1) if (q := p.with_name(f"{stem}{i}{tail}")).is_file()), p)


def squared(im, back: float, front: float, narrow: float, middle: float = 0.5):
    """A box drawn with a vanishing point, made parallel: `narrow` is the width at the part `back` of the height over the width at the part
    `front`. Each row above `front` is widened about `middle` by its share."""
    import numpy as np
    h, w = im.shape[:2]
    mid = (w - 1) * middle
    out, at = im.copy(), np.arange(w) - mid
    for y in range(round(front * h)):
        t = min((front - y / h) / (front - back), 1)
        x = np.clip(at * (1 - t * (1 - narrow)) + mid, 0, w - 1)
        i = np.minimum(x.astype(int), w - 2)
        f = (x - i)[:, None]
        out[y] = im[y, i] * (1 - f) + im[y, i + 1] * f
    return out


def spanned(im, r: dict, ends: float = 0.2):
    """The drawing stretched to the shape of the place where the old picture stood: `span` "ends" keeps the outer fifths as they are
    drawn and stretches the middle alone (a door frame keeps its posts), "all" stretches the whole."""
    import numpy as np
    from PIL import Image
    how, box, (w, h) = r["span"], donor_box(r), size_px(r)
    x0, y0, x1, y1 = C.box(im[..., 3])
    cut = Image.fromarray((np.clip(im[y0:y1, x0:x1], 0, 1) * 255 + 0.5).astype(np.uint8))
    wide = round(cut.height * (box[2] - box[0]) * w / ((box[3] - box[1]) * h))
    if how == "all":
        out = cut.resize((wide, cut.height), Image.LANCZOS)
    else:
        e = round(cut.width * ends)
        if wide <= 2 * e:
            raise ValueError("the place is too narrow for the two ends of the drawing")
        out = Image.new("RGBA", (wide, cut.height))
        out.paste(cut.crop((e, 0, cut.width - e, cut.height)).resize((wide - 2 * e, cut.height), Image.LANCZOS), (e, 0))
        out.paste(cut.crop((0, 0, e, cut.height)), (0, 0))
        out.paste(cut.crop((cut.width - e, 0, cut.width, cut.height)), (wide - e, 0))
    return np.asarray(out, dtype=np.float32) / 255


def see_through(im, part: float, scan: bool = False):
    """The strongly coloured light or glass of a picture made half clear, its brightest lines less so; its grey metal stays solid.
    scan: every fourth pair of rows fainter, as a hologram shows."""
    import numpy as np
    out, rgb = im.copy(), im[..., :3]
    top = rgb.max(2)
    hue = np.clip(((top - rgb.min(2)) / np.maximum(top, 1e-3) - 0.25) / 0.15, 0, 1) * np.clip((top - 0.12) / 0.1, 0, 1)
    clear = part + (1 - part) * 0.6 * np.clip((rgb.min(2) - 0.45) / 0.3, 0, 1)
    if scan:
        clear = clear * np.where(np.arange(im.shape[0]) % 8 < 2, 0.7, 1.0)[:, None]
    out[..., 3] *= 1 - hue * (1 - clear)
    return out


def worker_side(pics: dict, order: tuple) -> list:
    """The pictures of a bench in the game's order. Unturned (rotation north) its worker stands south of it, so the game's `north`
    picture shows the front, `south` the back, and `east` the front at the left."""
    turned = dict(north=pics["south"], south=pics["north"], east=pics["east"][:, ::-1])
    return [turned[f] for f in order]


def pressed(im, top: float, bottom: float, part: float):
    """A round thing on a long top that was drawn from too high: the rows from `top` to `bottom` end at `part` of their height, and the
    rest of the picture grows evenly to fill the canvas again."""
    import numpy as np
    h, share = im.shape[0], bottom - top
    k = part * (1 - share) / (1 - part * share)          # before the whole grows back
    whole = 1 - share * (1 - k)
    at = np.interp(np.arange(h) / (h - 1) * whole, [0, top, top + share * k, whole], [0, top, bottom, 1]) * (h - 1)
    i = np.minimum(at.astype(int), h - 2)
    f = (at - i)[:, None, None]
    return (im[i] * (1 - f) + im[i + 1] * f).astype(np.float32)


def standing(im, r: dict):
    """The picture moved down until its foot stands just inside the south edge of its own cells."""
    import numpy as np
    h, cells, draw = im.shape[0], r["cells"][1], r.get("draw", r["cells"])[1]
    foot, edge = int(np.nonzero(im[..., 3].max(1) > 0.5)[0][-1]) + 1, round(h * (0.5 + cells / draw / 2 - 0.03))
    return np.roll(im, max(min(edge, h) - foot, 0), axis=0)


def halo(im, small: float = 0.6, wide: float = 0.04):
    """The picture smaller, with a soft white glow close round it."""
    import numpy as np
    from PIL import Image, ImageFilter
    h, w = im.shape[:2]
    a = Image.fromarray((im * 255 + 0.5).astype(np.uint8)).resize((round(w * small), round(h * small)), Image.LANCZOS)
    page = Image.new("RGBA", (w, h))
    page.paste(a, ((w - a.width) // 2, (h - a.height) // 2))
    v = np.asarray(page.getchannel("A").filter(ImageFilter.MaxFilter(2 * round(w * wide / 2) + 1)).filter(ImageFilter.GaussianBlur(w * wide / 1.5)), np.float32) / 255 * 0.8
    top = np.asarray(page, np.float32) / 255
    al = top[..., 3] + v * (1 - top[..., 3])
    rgb = (top[..., :3] * top[..., 3:] + (v * (1 - top[..., 3]))[..., None]) / np.maximum(al, 1e-4)[..., None]
    return np.dstack([rgb, al]).astype(np.float32)


def fit(k: str, r: dict, rnd: int, earlier: bool = False) -> list[Path]:
    import numpy as np
    from PIL import Image
    import item_icon_redraw as I
    if r["kind"] == "part":
        return []
    raw = {f: render(j) if r["kind"] == "made" else data() / "renders" / f"{j}.png" for f, j in jobs_of(k, r, rnd).items()}
    if earlier:
        raw = {f: last_drawing(p) for f, p in raw.items()}
    if gone := [p.name for p in raw.values() if not p.is_file()]:
        raise FileNotFoundError(f"{k}: not drawn yet: {gone}")
    out = data() / "fit" / k / f"v{rnd}"
    out.mkdir(parents=True, exist_ok=True)
    if r["kind"] == "made":
        return made(k, r, raw, out)
    if r["kind"] == "ground":
        import terrain_wrap
        a, b = out / "drawn.png", out / Path(files_of(k, r)[0]).name
        im = Image.open(raw[""]).convert("RGB")
        if part := r.get("rows_kept"):      # a floor with bars: the share of the height that holds a whole number of steps
            im = im.crop((0, 0, im.width, round(im.height * part)))
        im.resize(size_px(r), Image.LANCZOS).save(a)
        with contextlib.redirect_stdout(io.StringIO()):
            terrain_wrap.main(["heal", str(a), str(b)])
        if r.get("tint"):
            D.grey(b, b)
        return [b]
    src = {f: W._rgba(p) for f, p in raw.items()}
    if r["kind"] == "shot":
        src = {f: without_haze(im) for f, im in src.items()}
    if r.get("span"):
        src = {f: spanned(im, r) for f, im in src.items()}
    if r.get("wider"):
        src = {f: np.repeat(im, round(r["wider"]), axis=1) for f, im in src.items()}
    if r["kind"] == "glow":
        pics = [light(src[""], r["colour"], size_px(r), donor_box(r), r.get("beam", False), r.get("rings", 1), r.get("double", False), r.get("thick", 0))]
    elif r["kind"] == "multi":
        pics = [fit_box(src[f], size_px(r, f), r.get("fill", FILL), donor_box(r, f), r.get("tall", False), foot=True) for f in facings(r)]
        pics = [squared(q, *r["square"][f]) if f in r.get("square", {}) else q for q, f in zip(pics, facings(r))]
        pics = [pressed(q, *r["press"][f]) if f in r.get("press", {}) else q for q, f in zip(pics, facings(r))]
        if r.get("see"):
            pics = [see_through(q, **r["see"]) for q in pics]
        if r.get("work"):
            pics = worker_side(dict(zip(facings(r), pics)), facings(r))
        if west(r):
            pics.append(pics[facings(r).index("east")][:, ::-1])
    else:
        unit = fit_box(src[""], size_px(r) if r["kind"] != "item" or r.get("pile", 1) == 1 else (I.CANVAS,) * 2, r.get("fill", FILL), donor_box(r), foot=r["kind"] in ("single", "tank"))
        if r.get("stand"):
            unit = standing(unit, r)
        if "" in r.get("square", {}):
            unit = squared(unit, *r["square"][""])
        if r.get("halo"):
            unit = halo(unit)
        if m := dict(r.get("mend", {})):        # a drawn side put right; `part` = (the round of an earlier drawing, the box it is fitted to)
            import fixture_made
            if part := m.pop("part", None):
                src = without_haze(W._rgba(data() / "renders" / f"fixt_{k}_v{part[0]}.png"))
                m["tail"] = fit_box(src, size_px(r), r.get("fill", FILL), part[1])
            unit = fixture_made.MEND[m.pop("how")](unit, **m)
        if r["kind"] == "tank":
            unit = glass(unit)
        pics = [I.pile(unit, i + 1) for i in range(r["pile"])] if r.get("pile", 1) > 1 else [unit]
    res = []
    for rel, pic in zip(files_of(k, r), pics):
        im = Image.fromarray((np.clip(pic, 0, 1) * 255 + 0.5).astype(np.uint8))
        if r["kind"] == "item" and im.width > 256 and not r.get("like"):
            im = im.resize((256, 256), Image.LANCZOS)
        q = out / Path(rel).name
        im.save(q)
        if r.get("tint"):
            D.grey(q, q, D.level_gain([q]))
        res.append(q)
    if r.get("mask"):
        res.append(out / Path(files_of(k, r)[1]).name)
        colour_mask(Image_size(res[0])[0], **r["mask"]).save(res[1])
    return res


# ------------------------------------------------------------------------------------------------- the def that names the picture
def wire(text: str, name: str, r: dict) -> str:
    """The def file's text with the graphicData of def `name` pointing at our picture. Only the lines that name or colour
    the texture change."""
    m = re.search(rf"<ThingDef\b[^>]*>(?:(?!</ThingDef>).)*?<defName>{re.escape(name)}</defName>.*?</ThingDef>", text, re.S)
    g = m and re.search(r"<graphicData>.*?</graphicData>", m.group(0), re.S)
    if not g:
        raise ValueError(f"{name}: no graphicData of its own in this file")
    cls = "Graphic_Multi" if r["kind"] == "multi" else "Graphic_StackCount" if r.get("pile", 1) > 1 else "Graphic_Single"
    new = re.sub(r"<texPath>[^<]*</texPath>", f"<texPath>{r['tex']}</texPath>", g.group(0))
    new = re.sub(r"<graphicClass>[^<]*</graphicClass>", f"<graphicClass>{cls}</graphicClass>", new)
    if not r.get("tint"):
        new = re.sub(r"\s*<color>[^<]*</color>", "", new)
        # The old picture's two-colour mask went with it: without a mask the game would paint ours in the mask colours.
        new = re.sub(r"\s*(<colorTwo>[^<]*</colorTwo>|<shaderType>CutoutComplex</shaderType>|<maskPath>[^<]*</maskPath>)", "", new)
    if r.get("see"):                # the game's plain shader draws no half-clear pixel
        new = re.sub(r"\s*<shaderType>[^<]*</shaderType>", "", new)
        new = re.sub(r"(\s*)(<texPath>[^<]*</texPath>)", r"\1\2\1<shaderType>Transparent</shaderType>", new, count=1)
    if r.get("draw"):
        new = re.sub(r"<drawSize>[^<]*</drawSize>", "<drawSize>({:g},{:g})</drawSize>".format(*r["draw"]), new)
    body = m.group(0).replace(g.group(0), new, 1)
    return text[:m.start()] + body + text[m.end():]


def wire_defs(r: dict, dry: bool) -> int:
    n = 0
    for name in r["defs"]:
        for f in (REPO / r["mod"]).rglob("*.xml"):
            t = f.read_bytes().decode("utf-8-sig")
            if f"<defName>{name}</defName>" not in t or "Defs" not in f.parts:
                continue
            new = wire(t, name, r)
            if new != t:
                n += 1
                if not dry:
                    raw = f.read_bytes()
                    f.write_bytes((b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + new.encode("utf-8"))
    return n


# ------------------------------------------------------------------------------------------------- commands
def installed(k: str, r: dict) -> bool:
    """Our picture stands in the mod: every file is there and none is a donor's."""
    root = REPO / r["mod"] / ("" if r["mod"].startswith(NO_FILE) else "Textures")
    donor = W.donor_shas()
    return bool(files_of(k, r)) and all((root / f).is_file() and D.sha(root / f) not in donor for f in files_of(k, r))


def cmd_list(a) -> int:
    n = 0
    for k, r in rows((), a.group):
        if r["kind"] == "part":
            continue
        ok = installed(k, r)
        n += not ok
        print(f"{'done' if ok else 'owed'} {r['group']:8} {r['kind']:7} {k:32} {r['mod'].split('/')[-1]}/{r['tex']}")
    print(f"{n} owed")
    return 0


FINER = ("Paint the attached picture again, finer: the same object, seen by the same camera from the same height, with the same shapes, parts, proportions, "
         "colours and light, every part where it is, now with crisp painted detail at twice the size. Transparent background.")


def repaint_rows(todo, rnd: int, old: int, fix: str, priority: int) -> list[dict]:
    """Every side of a building painted again at a finer size, each from its own finished picture of round `old`."""
    out = []
    for k, r in todo:
        was = jobs_of(k, r, old)
        for f, base in jobs_of(k, r, rnd).items():
            row = queue_row(r, base, "", was, "", priority)
            out.append({**row, "prompt": f"{FINER} {fix}".strip(), "derive_from": was[f]})
    return out


def cmd_file(a) -> int:
    todo = rows(a.keys, a.group)
    if a.repaint:
        q = repaint_rows(todo, a.round, a.repaint, a.fix or "", a.priority)
        print(f"{len(q)} drawings")
        return W.send_rows(q, f"fixtures_v{a.round}_{len(q)}_{q[0]['id']}.json", a.dry_run)
    if not a.keys:
        todo = [(k, r) for k, r in todo if not installed(k, r)]
    q = queue_rows(todo, a.round, a.fix or "", a.priority, a.sides, a.only or (), a.front)
    print(f"{len(q)} drawings")
    return W.send_rows(q, f"fixtures_v{a.round}_{len(q)}_{q[0]['id']}.json", a.dry_run) if q else 0


def cmd_fetch(a) -> int:
    return W.fetch_renders(sorted({j for k, r in rows(a.keys, a.group) for j in jobs_of(k, r, a.round).values()}), data() / "renders")


def cmd_fit(a) -> int:
    bad = 0
    for k, r in rows(a.keys, a.group):
        try:
            print(k, *(p.name for p in fit(k, r, a.round, bool(a.keys))))
        except (FileNotFoundError, ValueError) as e:
            bad += 1
            print("NOT FITTED", e)
    return 1 if bad else 0


def shas(rs, rnd: int) -> dict:
    return {f"{k}/{p.name}": D.sha(p) for k, r in rs for f in files_of(k, r)
            if (p := data() / "fit" / k / f"v{rnd}" / Path(f).name).is_file()}


PLAN = ("######", "#..#.#", "#..###", "####..", "#...#.")


def built(p: Path, colour=None, cell: int = 64):
    """A sheet of joining tiles as the game lays it on a map: the plan above, each cell the middle of its own tile."""
    import fixture_made as M
    import numpy as np
    from PIL import Image
    src = np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255
    if colour:
        src = src * np.array([*(c / 255 for c in colour), 1], dtype=np.float32)
    src = Image.fromarray((src * 255).astype(np.uint8))
    page = Image.new("RGBA", (len(PLAN[0]) * cell, len(PLAN) * cell))
    on = {(x, y) for y, row in enumerate(PLAN) for x, c in enumerate(row) if c == "#"}
    for x, y in on:
        n = sum(b for b, q in ((1, (x, y - 1)), (2, (x + 1, y)), (4, (x, y + 1)), (8, (x - 1, y))) if q in on)
        u, v = n % 4 * M.S + M.PAD, (3 - n // 4) * M.S + M.PAD
        page.paste(src.crop((u, v, u + M.CELL, v + M.CELL)).resize((cell, cell), Image.LANCZOS), (x * cell, y * cell))
    return page


def cmd_sheet(a) -> int:
    """Each row: a vanilla person, then the row's pictures at the size the game draws them, 64 px for each cell, then the
    first picture large (a sheet of joining tiles: as it stands built). The name above it is the key that the verdict file uses."""
    from PIL import Image, ImageDraw
    import numpy as np
    cell, high, tiles = 64, 300, []
    man = Image.new("RGBA", (96, 96))
    for rel, up in (("Bodies/Naked_Male_south.png", 0), ("Heads/Male/Male_Average_Normal_south.png", 0.34)):
        b = Image.fromarray((W.vanilla(rel) * 255).astype(np.uint8)).resize((96, 96), Image.LANCZOS)
        man.alpha_composite(b, (0, 0)) if not up else man.alpha_composite(b.crop((0, round(up * cell), 96, 96)), (0, 0))
    for k, r in rows(a.keys, a.group):
        out = data() / "fit" / k / f"v{a.round}"
        ps = [out / Path(f).name for f in files_of(k, r)]
        if not ps or not all(p.is_file() for p in ps):
            continue
        t = Image.new("RGB", (880, high + 16), (120, 107, 84))
        d = ImageDraw.Draw(t)
        d.text((4, 2), f"{k}  ({r['kind']})", fill="white")
        t.paste(man, (0, high - 90), man)
        x = 92
        for i, p in enumerate(ps):
            im = Image.open(p).convert("RGBA")
            f = p.stem.rsplit("_", 1)[1] if r["kind"] == "multi" else ""
            w, h = r.get("draw", r.get("cells", (1, 1)))
            w, h = (h, w) if f in ("east", "west") else (w, h)
            if r["kind"] == "ground" or r.get("make", "").startswith("floor"):
                s = im.resize((128, 128), Image.LANCZOS)
                for q in range(4):
                    t.paste(s, (x + 128 * (q % 2), 40 + 128 * (q // 2)))
                x += 262
                continue
            if r["kind"] == "made":
                w, h = (1.7, 1.7) if im.width == 1280 else (1, 1) if im.width == im.height else (im.width / 180, im.height / 180)
            k_ = min(1.0, 4.4 / w)
            s = im.resize((round(w * cell * k_), round(h * cell * k_)), Image.LANCZOS)
            t.paste(s, (x, high + 8 - s.height), s)
            x += s.width + 6
        joins = next((p for p in ps if r.get("make") in ("wall", "rough", "pipes") and Image_size(p)[0] == 1280 and "Blueprint" not in p.name), None)
        big = built(joins, next(iter(r["colours"]), None) if r.get("colours") else None) if joins else Image.open(ps[0]).convert("RGBA")
        big.thumbnail((400, 290) if joins else (280, 280), Image.LANCZOS)
        t.paste(big, (870 - big.width, 16), big)
        tiles.append(t)
    if not tiles:
        print("nothing fitted")
        return 2
    page = Image.new("RGB", (1764, (high + 20) * ((len(tiles) + 1) // 2)), (40, 34, 28))
    for i, t in enumerate(tiles):
        page.paste(t, (884 * (i % 2), (high + 20) * (i // 2)))
    page.save(a.out)
    # What this page shows, so that install takes the pictures the judge saw and no later ones.
    Path(a.out).with_suffix(".sha256.json").write_text(json.dumps(shas(rows(a.keys, a.group), a.round), indent=1))
    print(f"{len(tiles)} on {a.out}")
    return 0


def verdicts(p: Path) -> dict:
    """{key: verdict} of a judge's file; a key with two verdicts takes the worst."""
    worst = ("KEEP", "UNSURE", "REDO")
    res = {}
    for v in json.loads(p.read_text())["verdicts"]:
        res[v["picture"]] = max(res.get(v["picture"], "KEEP"), v["verdict"], key=worst.index)
    return res


def cmd_install(a) -> int:
    sys.path.insert(0, str(HERE))
    import art
    vf = Path(a.verdict).resolve()
    said, bad, done = verdicts(vf), 0, 0
    for k, r in rows(a.keys, a.group):
        if said.get(k) != "KEEP":
            continue
        ps = [data() / "fit" / k / f"v{a.round}" / Path(f).name for f in files_of(k, r)]
        if gone := [p.name for p in ps if not p.is_file()]:
            print(k, f"NOT INSTALLED: round {a.round} has no fitted {gone}; name the keys of this round")
            bad += 1
            continue
        want = json.loads(vf.read_text()).get("sha256", {})
        if any(want.get(f"{k}/{p.name}") != D.sha(p) for p in ps):
            print(k, "NOT INSTALLED: the pictures are not the ones judged")
            bad += 1
            continue
        if r["mod"].startswith(NO_FILE):
            for f, p in zip(files_of(k, r), ps):
                if not a.dry_run:
                    (REPO / r["mod"] / f).parent.mkdir(parents=True, exist_ok=True)
                    (REPO / r["mod"] / f).write_bytes(p.read_bytes())
            print(k, "kept with its design")
            done += 1
            continue
        rcs = []
        for f, p in zip(files_of(k, r), ps):
            stage = REPO / "Transient" / "fixture_stage" / f"{k}_{p.name}"
            stage.parent.mkdir(parents=True, exist_ok=True)
            stage.write_bytes(p.read_bytes())
            with contextlib.redirect_stdout(io.StringIO()) as heard:
                rcs.append(art.main(["install", r["mod"].split("/")[-1], f, "--file", str(stage), "--why",
                                     f"delegated: art {vf.relative_to(REPO)}"] + (["--dry-run"] if a.dry_run else [])))
            stage.unlink()
            if rcs[-1]:
                print("  " + heard.getvalue().strip()[-300:])
        n = wire_defs(r, a.dry_run) if not any(rcs) and r["defs"] and r["kind"] != "glow" else 0
        print(k, f"{sum(not c for c in rcs)} of {len(rcs)} pictures installed, {n} def file(s) pointed at them")
        bad += any(rcs)
        done += not any(rcs)
    print(f"{done} installed, {bad} not")
    return 1 if bad else 0


def cmd_shas(a) -> int:
    """Print {key/file: sha256} of the fitted pictures: it goes into the verdict file, so the install can prove what was judged."""
    print(json.dumps(shas(rows(a.keys, a.group), a.round), indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("list", cmd_list), ("file", cmd_file), ("fetch", cmd_fetch), ("fit", cmd_fit), ("sheet", cmd_sheet), ("shas", cmd_shas), ("install", cmd_install)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        p.add_argument("--group")
        if name == "list":
            continue
        p.add_argument("--round", type=int, required=True)
        p.add_argument("keys", nargs="*")
        if name == "file":
            p.add_argument("--fix"); p.add_argument("--sides", action="store_true"); p.add_argument("--repaint", type=int, default=0, help="paint each side again, finer, from this round's picture"); p.add_argument("--only", nargs="*", help="these sides alone"); p.add_argument("--front", type=int, default=0, help="the round of the finished front"); p.add_argument("--priority", type=int, default=20, help="lower is drawn sooner")
        if name in ("file", "install"):
            p.add_argument("--dry-run", action="store_true")
        if name == "sheet":
            p.add_argument("--out", required=True)
        if name == "install":
            p.add_argument("--verdict", required=True)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
