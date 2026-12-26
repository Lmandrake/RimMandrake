#!/usr/bin/env python3
"""human_heads.py — our own painted human heads, hair, beards, moustaches and makeup, as tintable layers.

Art direction: ~/hansolo/concepts/Faces/HUMAN_ART.md. Look: the near-human alien heads of species_heads_redraw.py.

    human_heads.py list                                  the parts (first set here, the second in human_heads_more.py) and their views
    human_heads.py file KIND [KEY...] --round N [--views V...] [--fix "text"] [--dry-run]
                                                         file the parts' jobs in the art queue on Archmagi
    human_heads.py status KIND [KEY...] --round N        each job: pending | active | done | failed | absent
    human_heads.py fetch  KIND [KEY...] --round N        copy the finished renders here (DATA/renders/)
    human_heads.py sheet DIR                             the first set: pictures of dressed people wearing the built parts, and the texture
                                                         manifest DIR/manifest.json for art_sheet.py --textures, and
                                                         DIR/questions.json for sheet_to_artifact.py --questions
    human_heads.py build [--rounds KEY[_VIEW]=N...]              heads: grey + fitted to the vanilla skull; layers: cut out of the
                                                         mannequin and moved with their head -> DATA/parts/<key>_<view>.png
KIND is head | hair | beard | makeup | all. A moustache is a beard: the game keeps both in BeardDef.

How a layer is made to fit. The head is painted first, bald. A hair, beard or makeup job EDITS the finished render of its
BASE head in the same view (`derive_from`), with every bit of skin repainted flat magenta. The layer is what is not magenta
(`unmix`), and the magenta mannequin still stands where the head stood, so the layer takes the same move and scale as its
head (`place_on_head`). Every head is fitted to one skull (fit_head_canvas.py), so a layer drawn on one head fits the others.

The game tints: head by skin colour, hair and beard by hair colour, makeup by its own colour. All parts are greyscale.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import human_heads_more as MORE  # noqa: E402
import species_heads_redraw as SH  # noqa: E402  (the queue's ssh route, greyscale and level helpers)

ITEM = "RIMMANDRAKE_PAINT_HUMAN_HEADS_HAIR_BEARDS_MAKEUP_FIRST_SET"
CANVAS = 512
KEY_RGB = (255, 0, 255)
NO_SUBJECT = "a new human part of the Faces concept; no def draws it yet"
VIEWS = {"head": ("south", "east", "north"), "hair": ("south", "east", "north"),
         "beard": ("south", "east"), "makeup": ("south", "east")}     # the game never draws a beard on a back view

FICTION = " An invented person with a face of their own, like no actor and no real person."
HEADS = {
    "man_drifter": dict(gender="Male", text=(
        "The head of a man of about thirty-five, of average build: a square, sturdy jaw, a straight heavy nose set a "
        "little crooked by an old break, level brows, lean cheeks, weathered skin with a few fine lines at the eyes.")),
    "man_elder": dict(gender="Male", text=(
        "The head of a thin old man of about seventy: a long, narrow skull, hollow cheeks and temples, a long straight nose, "
        "heavy folded eyelids, deep lines across the forehead, beside the mouth and under the eyes, a narrow bony chin.")),
    "woman_young": dict(gender="Female", text=(
        "The head of a young woman of about twenty-two, of average build: a soft oval face with round cheeks, wide-set "
        "open eyes, a short broad nose, full lips, a small rounded chin, smooth skin.")),
    "woman_matron": dict(gender="Female", text=(
        "The head of a heavy, strong woman of about fifty-five: a broad face with wide cheekbones, full cheeks, a wide "
        "heavy jaw and a soft fold under the chin, narrow calm eyes with creases at the corners, a low wide nose, firm "
        "closed lips, a few clear lines on the forehead.")),
}
HEAD_RULES = (" The scalp is completely bald and clean-shaven, the jaw and upper lip bare, because hair and beards are "
              "separate layers. Two human ears. The eyes are open and look straight ahead, each with a light iris, a dark "
              "pupil and a small highlight; the mouth is closed and relaxed; the skin round the eyes and the mouth is "
              "plain and unmarked, because the game moves them. The eyebrows are short, soft and mid-grey.")

MANNEQUIN = (
    "Turn the attached bald head into a flat mannequin that wears {what}. Keep the head at exactly the same place, the "
    "same size and the same outline on the canvas. Repaint every bit of its skin, ears, eyes, brows and mouth as one "
    "perfectly flat, solid, unshaded magenta, #FF00FF, with one even colour from edge to edge. On that flat magenta head "
    "paint only {what}: {text} {rules} Paint {it} in neutral greyscale only, free of any hue and of any magenta tint or "
    "reflection, because the game multiplies {it} by the pawn's {tint} colour. Same hand as the attached head: broad matte "
    "painted value planes, soft visible brushstrokes that follow the form, simplified detail, softly painted edges. "
    "Everything outside the head and {what} is empty and transparent.")
VIEW_TEXT = {"south": "This is the front view.",
             "east": "This is the right-facing side profile.",
             "north": "This is the back view: the back of the head, no face."}
HAIR_RULES = ("Only hair, with at most a plain cord to tie it: no crown, jewel, band or hat. Hair starts at a "
              "natural hairline above the brow, leaves the whole face bare, and lies close to the skull so that hats fit; its light locks are near-white and its deep partings dark grey, in a few big shapes that "
              "still read when the head is thirty pixels high.")
HAIR = {
    "hair_cropped": dict(base="man_drifter", text=dict(
        all="short hair cropped close all over, a little longer and rough on top, faded short at the sides and nape.")),
    "hair_windswept": dict(base="man_drifter", text=dict(
        all="medium-length hair swept back from the forehead by years of wind, thick and uneven, covering the tops of the "
            "ears and ending at the nape.")),
    "hair_topknot": dict(base="man_drifter", text=dict(
        south="long hair pulled tight to the skull from every side into one small wrapped knot that stands on top of the head, "
              "the sides smooth and flat.",
        east="long hair pulled tight to the skull from every side, upward, into one small wrapped knot that stands on the very "
             "top of the head, straight above the ear, higher than the skull; the back and the nape smooth and flat.",
        north="long hair pulled tight to the skull from every side into one small wrapped knot that stands on top of the head, "
              "the sides smooth and flat.")),
    "hair_loose": dict(base="woman_young", text=dict(
        south="long loose wavy hair with a middle parting, falling over the ears and down both sides in one "
              "unbroken fall to just below the jaw.",
        east="long loose wavy hair, parted in the middle, falling over the ear and down behind the jaw to just "
             "below it, lying close to the skull.",
        north="long loose wavy hair, parted in the middle, covering the whole back of the head and the neck, ending in soft points "
              "just below the jaw line. Only hair: nothing worn in it or on it.")),
    "hair_braids": dict(base="woman_young", text=dict(
        south="two thick braids that run back from a middle parting, lie flat along both sides of the skull like a wreath and "
              "leave the ears free.",
        east="a thick braid that runs from the parting back along the side of the skull above the ear, like a wreath, into a "
             "flat coil at the back of the head.",
        north="two thick braids that run round both sides of the skull like a wreath and meet in one flat coil at the back of "
              "the head, with the nape hair combed up smooth.")),
    "hair_bob": dict(base="woman_young", text=dict(
        all="a blunt chin-length bob with a straight short fringe above the brows, smooth and heavy, covering the ears and "
            "ending level with the mouth.")),
}
BEARD_RULES = ("It grows from the jaw, cheeks and lip of this head and follows them; the mouth stays clear, so that the lips "
               "can move; its light tufts are near-white and its depths dark grey, in a few big shapes.")
BEARD = {
    "beard_full": dict(base="man_drifter", text=dict(
        all="a full, thick beard with a moustache, from ear to ear, trimmed round and ending a little below the chin.")),
    "beard_forked": dict(base="man_drifter", text=dict(
        south="a thick chin beard without a moustache, that covers the whole chin from just under the lower lip and is bound with "
              "plain cords into two short points side by side, a little below the chin; the cheeks shaved clean.",
        east="a thick chin beard without a moustache, that covers the whole chin from just under the lower lip back to the "
             "corner of the jaw and is bound with a plain cord into one short point a little below the chin (the second "
             "point is hidden behind it); the cheeks shaved clean.")),
    "stache_drooping": dict(base="man_drifter", text=dict(
        south="only a heavy drooping moustache that covers the upper lip and hangs past the corners of the mouth to the "
              "jaw; the chin and cheeks bare.",
        east="only the near half of a heavy drooping moustache: it covers the upper lip and hangs past the corner of the "
             "mouth to the jaw, lying on the cheek; nothing hangs in front of the lips or the chin, which are bare.")),
    "stache_trimmed": dict(base="man_drifter", text=dict(
        all="only a short, neat, thick moustache the width of the mouth, combed to both sides; the chin and cheeks bare.")),
}
MAKEUP_RULES = ("It lies on the skin like pigment, flat and thin, with slightly worn edges; the irises, the ears and all other "
                "skin stay flat magenta. The pigment is an even near-white where it is thick and a mid grey where it is thin.")
MAKEUP = {
    "makeup_kohl": dict(base="woman_young", soft=7, text=dict(
        south="desert sun kohl: a broad smudged band of pigment round both eyes, across the bridge of the nose and out to the "
              "temples, the lower edge smeared down on the cheekbones.",
        east="desert sun kohl: a broad smudged band of pigment from the bridge of the nose round the eye and back to the "
             "temple, the lower edge smeared down on the cheekbone.")),
    "makeup_clan": dict(base="man_drifter", soft=1.5, text=dict(
        south="clan paint: three broad finger-drawn vertical stripes on each cheek from under the eye to the jaw, and one "
              "broad stripe from the hairline down the forehead to the tip of the nose.",
        east="clan paint: three broad finger-drawn stripes on the cheek, exactly upright and parallel, from under the eye to the jaw, and the edge "
             "of one broad stripe that runs down the forehead and the ridge of the nose.")),
}
FIRST_SET = {"head": list(HEADS), "hair": list(HAIR), "beard": list(BEARD), "makeup": list(MAKEUP)}   # the parts of his first sheet
for _first, _more in ((HEADS, MORE.HEADS), (HAIR, MORE.HAIR), (BEARD, MORE.BEARD), (MAKEUP, MORE.MAKEUP)):
    _first.update(_more)
KINDS = {"head": HEADS, "hair": HAIR, "beard": BEARD, "makeup": MAKEUP}


def parts(kind: str, keys=()) -> list[tuple[str, str]]:
    """[(kind, key)] of the parts asked for. An unknown key is refused by name."""
    out = [(k, key) for k in (KINDS if kind == "all" else (kind,)) for key in KINDS[k]]
    bad = [x for x in keys if x not in {key for _, key in out}]
    if bad:
        raise SystemExit(f"unknown {kind} part(s): {bad}; `list` names them")
    return [p for p in out if not keys or p[1] in keys]


def job_id(key: str, rnd: int, view: str) -> str:
    return f"human_{key}_v{rnd}_{view}"


def prompt_for(kind: str, key: str, view: str) -> str:
    p = KINDS[kind][key]
    if kind == "head":
        return SH.COMMON + " " + p["text"] + HEAD_RULES + FICTION
    text = p["text"].get(view) or p["text"]["all"]
    what, it, rules, tint = {"hair": ("the hair", "the hair", HAIR_RULES, "hair"),
                             "beard": ("the facial hair", "the facial hair", BEARD_RULES, "hair"),
                             "makeup": ("the face paint", "the face paint", MAKEUP_RULES, "makeup")}[kind]
    return MANNEQUIN.format(what=what, it=it, text=text, rules=rules, tint=tint) + " " + VIEW_TEXT[view]


def rows_for(kind: str, key: str, rnd: int, head_round: int = 1, fix: str = "") -> list[dict]:
    """The art-queue rows of one part. A head is one row (east master, south and north derived from it); a layer is one row
    for each view, an edit of its base head's render in that view."""
    base = dict(rimflow_item_id=ITEM, canvas_w=CANVAS, canvas_h=CANVAS, background="transparent", biome_neutral=True,
                no_subject=NO_SUBJECT, drawsize=1.5, priority=40,
                oversize_reason="a head layer draws on the 1.5-cell head mesh; the shipped species heads are 512 px")
    tail = (" " + fix) if fix else ""
    if kind == "head":
        return [dict(base, id=f"human_{key}_v{rnd}", facings=list(VIEWS["head"]),
                     prompt=prompt_for(kind, key, "south") + tail,
                     style_notes=("Greyscale only (the skin shader tints it). Realistic painted natural-history rendering, "
                                  "soft painted edges, never cartoonish, never cute, no outlines."))]
    head = KINDS[kind][key]["base"]
    return [dict(base, id=job_id(key, rnd, v), derive_from=job_id(head, head_round, v),
                 prompt=prompt_for(kind, key, v) + tail,
                 style_notes="Realistic painted rendering, soft painted edges, never cartoonish, never cute, no outlines.")
            for v in VIEWS[kind]]


def data() -> Path:
    d = SH.data().parent / "human_heads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def cmd_list(a) -> int:
    n = 0
    for kind, key in parts("all"):
        n += len(VIEWS[kind])
        print(f"{kind:7s} {key:16s} {'/'.join(VIEWS[kind])}  base {KINDS[kind][key].get('base', '-')}")
    print(f"{n} pictures")
    return 0


def cmd_file(a) -> int:
    rows = [r for kind, key in parts(a.kind, a.keys) for r in rows_for(kind, key, a.round, a.head_round, a.fix or "")
            if kind == "head" or not a.views or any(r["id"].endswith("_" + v) for v in a.views)]
    name = f"human_{a.kind}_v{a.round}_{len(rows)}.json"
    (data() / name).write_text(json.dumps(rows, indent=1))
    dest = f"{SH.REMOTE_ROWS}/{name}"
    r = SH.remote(f"mkdir -p {SH.REMOTE_ROWS} && cat > {dest}", json.dumps(rows))
    if r.returncode:
        print("COULD NOT SEND rows to Archmagi:", r.stderr.strip()[-300:])
        return 2
    r = SH.remote(f"cd {SH.REMOTE_CLONE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input {dest}"
                  + (" --dry-run" if a.dry_run else ""))
    print((r.stdout + r.stderr).strip()[-5000:])
    return r.returncode


def ids(a) -> list[str]:
    return [job_id(key, a.round, v) for kind, key in parts(a.kind, a.keys)
            for v in VIEWS[kind] if not a.views or v in a.views]


def cmd_status(a) -> int:
    st = SH.queue_states(ids(a))
    for j, s in st.items():
        print(f"{s:12s} {j}")
    print({s: sum(v == s for v in st.values()) for s in sorted(set(st.values()))})
    return 0 if all(v in ("done", "failed") for v in st.values()) else 1


def cmd_fetch(a) -> int:
    from concurrent.futures import ThreadPoolExecutor
    want = ids(a)
    st = SH.queue_states(want)
    out = data() / "renders"
    out.mkdir(exist_ok=True)

    def one(i: str) -> str:
        # hang guard: one 512 px picture over ssh
        r = subprocess.run(SH.ARCHMAGI + [f"cat {SH.REMOTE_QUEUE}/_artsrc/{i}/{i}.png"], capture_output=True, timeout=300)
        if r.returncode or not r.stdout:
            return f"COULD NOT FETCH {i}"
        (out / f"{i}.png").write_bytes(r.stdout)
        return ""

    todo = [i for i in want if st[i] == "done" and not (out / f"{i}.png").is_file()]
    with ThreadPoolExecutor(4) as ex:
        for msg in ex.map(one, todo):
            if msg:
                print(msg)
    have = [i for i in want if (out / f"{i}.png").is_file()]
    print(f"{len(have)} of {len(want)} here; not here: {[i + '=' + st[i] for i in want if i not in have]}")
    return 0 if len(have) == len(want) else 1


# ------------------------------------------------------------------------------------------------- cutting a layer
def unmix(im):
    """(layer, mannequin alpha) of a mannequin render: the layer is the neutral-grey paint with its own alpha, the
    mannequin is where flat magenta stands. A pixel is k parts magenta over (1 - k) parts grey g: with magenta (255, 0, 255)
    its red and blue stand k x 255 above its green, whatever g is; the grey under it is green / (1 - k)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGBA")).astype(float)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    k = np.clip((np.minimum(r, b) - g) / 255.0, 0, 1)
    k = np.clip((k - 0.06) / (0.90 - 0.06), 0, 1)      # painted magenta is never perfectly pure, nor painted grey
    keep = 1 - k
    tone = np.where(keep > 0.05, np.clip(g / np.maximum(keep, 0.05), 0, 255), 0)
    tone = np.where(k < 0.02, (r + g + b) / 3, tone)
    la = al * keep
    la[la < SH.HAZE] = 0
    lay = np.stack([tone, tone, tone, la], -1).round().astype("uint8")
    man = (al * k).round().astype("uint8")
    return Image.fromarray(lay, "RGBA"), Image.fromarray(man, "L")


# ------------------------------------------------------------------------------------------------- fitting to the skull
def head_moves(files: dict) -> dict:
    """{view: (scale, dx, dy)}: raw picture px -> 512 canvas px, so that a head's skull stands where the vanilla skull
    stands: one scale for all views (the south skull as tall as the vanilla one), chin on the vanilla chin, skull centre on
    the vanilla centre. A view whose skull then differs from the vanilla height is scaled on its own, by at most 8%."""
    import fit_head_canvas as FH
    from PIL import Image
    env = FH.load_envelope()
    van = env["vanilla_skull"]
    meas = {v: FH.measure_image(Image.open(p)) for v, p in files.items()}
    s, _ = FH.fit_scale(meas, {v: 1.0 for v in files}, {v: 1.0 for v in files}, env, 1.0)
    tall = {v: drawn_height(Image.open(p)) for v, p in files.items()}
    out = {}
    for v, p in files.items():
        w, h = Image.open(p).size
        k = meas[v]["skull"]
        r = tall["south"] / tall[v]       # a bald head is as tall from every side: another height is a view drawn at another size
        s_v = s if 1 / VIEW_SCALE <= r <= VIEW_SCALE else s * r
        own = min(max(van[v]["h"] / (k["h"] * s_v), 1 / VIEW_SCALE), VIEW_SCALE)
        f = s_v * own * CANVAS / w
        out[v] = (f, van[v]["cx"] * CANVAS - k["cx"] * w * f, van[v]["b"] * CANVAS - k["b"] * h * f)
    return out


VIEW_SCALE = 1.08


def drawn_height(im) -> float:
    """How much of the canvas height the drawing fills, 0 to 1."""
    box = im.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    return (box[3] - box[1]) / im.height


def move(im, m: tuple):
    """The picture under (scale, dx, dy), on the 512 canvas. Alpha is premultiplied, so no dark rim appears."""
    from PIL import Image
    f, dx, dy = m
    pre = im.convert("RGBa")
    if f < 1:      # an affine transform samples; shrink by area first so that nothing aliases
        n = (max(1, round(im.width * f)), max(1, round(im.height * f)))
        pre, f = pre.resize(n, Image.BOX if f < 0.5 else Image.LANCZOS), 1.0
    return pre.transform((CANVAS, CANVAS), Image.AFFINE, (1 / f, 0, -dx / f, 0, 1 / f, -dy / f),
                         Image.BICUBIC).convert("RGBA")


def seat(head, man, layer) -> tuple:
    """((scale, dx, dy), fit): the small move that puts the mannequin back on its head, and how well it stands there: the
    share of the head's outline area that mannequin and layer together explain (1.0 = the painter kept the head in place).
    The mannequin must lie inside the head, and what it leaves of the head must be under the layer."""
    import numpy as np
    from PIL import Image
    n = 128
    size = head.size
    H = np.asarray(head.getchannel("A").resize((n, n), Image.BOX)).astype(float) / 255 > 0.5
    M = Image.fromarray(np.asarray(man)).resize((n, n), Image.BOX)
    L = layer.getchannel("A").resize((n, n), Image.BOX)

    def score(f, dx, dy):
        t = (1 / f, 0, -dx / f, 0, 1 / f, -dy / f)
        m = np.asarray(M.transform((n, n), Image.AFFINE, t, Image.BILINEAR)).astype(float) / 255
        c = np.asarray(L.transform((n, n), Image.AFFINE, t, Image.BILINEAR)).astype(float) / 255
        out = (m * ~H).sum()
        gap = (np.clip(1 - m - c, 0, 1) * H).sum()
        return 1 - (out + gap) / H.sum()

    best = (score(1, 0, 0), 1.0, 0.0, 0.0)
    for step_f, step in ((0.04, 3.0), (0.02, 1.0), (0.01, 0.5)):
        moved = True
        while moved:
            moved = False
            _, f0, x0, y0 = best
            for df in (-step_f, 0, step_f):
                f = f0 + df
                if not 0.7 < f < 1.4:
                    continue
                # scale about the canvas centre, so that scale and shift stay independent
                cx, cy = x0 - n / 2 * df, y0 - n / 2 * df
                for ddx in (-step, 0, step):
                    for ddy in (-step, 0, step):
                        q = score(f, cx + ddx, cy + ddy)
                        if q > best[0] + 1e-6:
                            best, moved = (q, f, cx + ddx, cy + ddy), True
    q, f, dx, dy = best
    return (f, dx * size[0] / n, dy * size[1] / n), q


def mirrored(layer, head):
    """The layer turned left to right about the middle of its head."""
    from PIL import Image
    a, _, b, _ = head.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    out = Image.new("RGBA", layer.size)
    out.paste(layer.transpose(Image.FLIP_LEFT_RIGHT), (a + b - layer.width, 0))
    return out


def feather(im, px: float):
    """A layer whose edges fade: the painter cuts every layer hard against the magenta, but pigment smeared on skin fades out.
    The edge is eaten inward, so that nothing spreads into the eyes."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = im.getchannel("A")
    soft = np.asarray(a.filter(ImageFilter.GaussianBlur(px))).astype(float)
    inner = np.clip((soft - 127.5) * 2, 0, 255)          # half strength lies on the old edge: fade from there inward
    out = im.copy()
    out.putalpha(Image.fromarray(np.minimum(inner, np.asarray(a)).round().astype("uint8"), "L"))
    return out


def compose_moves(a: tuple, b: tuple) -> tuple:
    """The one move that does `a` first and `b` after it."""
    return (a[0] * b[0], a[1] * b[0] + b[1], a[2] * b[0] + b[2])


# Our heads differ in skull width by up to 12%; hair painted tight on one leaves a rim of bare skin on a wider one. Grown by
# this much about the skull's centre, a tight style leaves at most about one pixel a side (vanilla hair stands off its skull too).
HAIR_GROW = 1.05
SKULL_AT = (256, 258)
SEAT_MIN = 0.93     # below it the painter moved or reshaped the head: the layer is not registered, so it is repainted


# The round of each part, or of one view of it, that passed the look (round 1 where none is named). Refused: man_elder 1 (hooked
# nose), hair_loose 1 front and back (a crown; ears left out), hair_topknot 1 side (knot too low), hair_bob 1 front (bleached
# mannequin), beard_forked 1 (hung under the chin), stache_drooping 1 side (a floating far half), makeup_kohl 2 (a hard mask).
ROUNDS = {"man_elder": 2, "hair_loose": 2, "hair_loose_east": 1, "hair_topknot_east": 2, "hair_bob_south": 2, "beard_forked": 2,
          "stache_drooping_east": 2, "makeup_clan_east": 2, "hair_buzz_east": 2, "beard_long_south": 2,
          "hair_undercut_south": 3, "hair_undercut_north": 3, "hair_locs_south": 3, "hair_locs_north": 3, "hair_long_straight": 3, "hair_undercut_east": 2, "hair_cornrows_north": 2,
          "beard_stubble": 2, "beard_goatee": 2, "beard_goatee_south": 4, "beard_braided": 2, "makeup_oil_thumb": 2, "makeup_debt_mark": 2, "makeup_field_paint": 2, "makeup_field_paint_east": 3,
          "makeup_kill_tally_east": 3, "makeup_kill_tally_south": 2, "makeup_mourning_ash_east": 2, "makeup_mourning_ash_south": 2, "makeup_feast_dots_east": 3}


# a view with a mark on the other side of the person than the right-facing view, which shows the right side
MIRRORED = {"man_guard_south", "makeup_oil_thumb_south", "makeup_debt_mark_south", "makeup_rank_bars_south"}


def layer_gain(paths) -> float:
    """The tone correction of a layer. A layer with no solid pixel, as SH.peak counts them (stubble), has no lightest solid tone, so it keeps its own."""
    from PIL import Image
    if not any(Image.open(p).convert("RGBA").getchannel("A").getextrema()[1] > 200 for p in paths):
        return 1.0
    return SH.level_gain(paths)


def is_empty(layer) -> bool:
    """The painter returned the bare mannequin: under 0.05% of the canvas is painted (a trimmed moustache fills 0.3%)."""
    return sum(layer.getchannel("A").histogram()[65:]) < layer.width * layer.height * 0.0005


def cmd_build(a) -> int:
    from PIL import Image
    cli = dict(r.split("=", 1) for r in a.rounds)       # KEY=N, or KEY_VIEW=N for one view; overrides ROUNDS
    rend, out = data() / "renders", data() / "parts"
    out.mkdir(exist_ok=True)
    raw = lambda key, v: rend / f"{job_id(key, int(cli.get(f'{key}_{v}', cli.get(key, ROUNDS.get(f'{key}_{v}', ROUNDS.get(key, 1))))), v)}.png"      # noqa: E731
    bad, moves, facts = 0, {}, {}
    for kind, key in parts("all"):
        files = {v: raw(key, v) for v in VIEWS[kind]}
        miss = [v for v, p in files.items() if not p.is_file()]
        if miss:
            print(f"NOT READY {key}: no render for {miss}")
            bad += 1
            continue
        if kind == "head":
            gain = SH.level_gain(files.values())
            moves[key] = head_moves(files)
            for v, p in files.items():
                g = out / f"{key}_{v}.png"
                SH.grey(p, g, gain)
                im = move(Image.open(g), moves[key][v])
                (mirrored(im, im) if f"{key}_{v}" in MIRRORED else im).save(g)
            print(f"ok        {key}: gain {gain:.2f}, scale " + " ".join(f"{v} {m[0]:.2f}" for v, m in moves[key].items()))
            continue
        base = KINDS[kind][key]["base"]
        if base not in moves:
            print(f"NOT READY {key}: its base head {base} is not built")
            bad += 1
            continue
        cut, fits = {}, {}
        for v, p in files.items():
            layer, man = unmix(Image.open(p))
            if is_empty(layer):
                print(f"EMPTY LAYER {key} {v}: the painter returned the bare mannequin; refile this view")
                bad += 1
            head = Image.open(raw(base, v)).convert("RGBA")
            if layer.size != head.size:
                layer, man = layer.resize(head.size, Image.LANCZOS), man.resize(head.size, Image.LANCZOS)
            m, fits[v] = seat(head, man, layer)
            grow = HAIR_GROW if kind == "hair" else 1.0
            cut[v] = move(layer, compose_moves(compose_moves(m, moves[base][v]),
                                               (grow, SKULL_AT[0] * (1 - grow), SKULL_AT[1] * (1 - grow))))
        tmp = {}
        for v, im in cut.items():
            tmp[v] = out / f"{key}_{v}.png"
            (mirrored(im, Image.open(out / f"{base}_{v}.png").convert("RGBA")) if f"{key}_{v}" in MIRRORED else im).save(tmp[v])
        gain = layer_gain(tmp.values())
        for v, p in tmp.items():
            SH.grey(p, p, gain)
            if KINDS[kind][key].get("soft"):
                feather(Image.open(p).convert("RGBA"), KINDS[kind][key]["soft"]).save(p)
        poor = {v: round(q, 3) for v, q in fits.items() if q < SEAT_MIN}
        bad += bool(poor)
        facts[key] = {v: round(q, 3) for v, q in fits.items()}
        print(f"{'POOR SEAT' if poor else 'ok       '} {key}: gain {gain:.2f}, stands on its head " + str(facts[key]))
    (out / "seats.json").write_text(json.dumps(facts, indent=1))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------- a person, as the game draws
def tint(im, rgb):
    """The skin and hair shaders: the picture times the colour."""
    from PIL import Image
    r, g, b, a = im.convert("RGBA").split()
    return Image.merge("RGBA", [c.point(lambda v, k=k: round(v * k / 255)) for c, k in zip((r, g, b), rgb)] + [a])


def head_stack(view: str, head: str, hair=None, beard=None, makeup=(), skin=(228, 158, 90), hair_rgb=(90, 58, 32),
               at: Path | None = None, size: int = CANVAS):
    """Head, makeup, beard, hair as the game stacks them (layers 50, 52, 60, 62), on a canvas of the 1.5-cell head mesh.
    Every layer is drawn at the head's own size, so a head type that uses these heads sets hairMeshSize and beardMeshSize to
    (1.5, 1.5) and no beard offset: the squeeze of the game's narrow heads leaves bare skull beside the hair.
    makeup = [(key, rgb, opacity)]; it shows only on the head's own skin, as the game masks a face tattoo by the head."""
    from PIL import Image, ImageChops
    at = at or data() / "parts"
    pic = lambda k: Image.open(at / f"{k}_{view}.png").convert("RGBA")       # noqa: E731

    base = tint(pic(head), skin)
    skin_alpha = base.getchannel("A")
    for key, rgb, op in makeup:
        if view in VIEWS["makeup"]:
            m = tint(pic(key), rgb)
            m.putalpha(ImageChops.multiply(m.getchannel("A").point(lambda v: round(v * op)), skin_alpha))
            base.alpha_composite(m)
    if beard and view in VIEWS["beard"]:
        base.alpha_composite(tint(pic(beard), hair_rgb))
    if hair:
        base.alpha_composite(tint(pic(hair), hair_rgb))
    return base.resize((size, size), Image.LANCZOS) if size != CANVAS else base


# ------------------------------------------------------------------------------------------------- the review sheet
HEAD_AT = {"Male": (0.04, 0.34), "Female": (0.10, 0.34), "Thin": (0.09, 0.34), "Fat": (0.09, 0.34)}   # BodyTypeDef.headOffset
WHO = {"man_drifter": ("Male", "vest_scout"), "man_elder": ("Thin", "poncho"), "woman_young": ("Female", "vest_scout"),
       "woman_matron": ("Fat", "poncho")}
CLOTH = {"vest_scout": (140, 104, 74), "poncho": (112, 74, 66)}      # plain leather, rust-red cloth
CLOTHES = HERE.parents[2] / "RimStarWars" / "Armoury" / "Textures" / "SWApparel" / "Accessories"
ALIEN = (HERE.parents[2] / "RimStarWars" / "StarWarsRaces" / "Textures" / "RimMandrakeSW" / "OR" / "Things" / "Pawn" /
         "Humanlike" / "Heads" / "Mirialan" / "Male_Mirialan0")
TITLE = {
    "man_drifter": "Man, about 35", "man_elder": "Old man, about 70", "woman_young": "Woman, about 22",
    "woman_matron": "Strong woman, about 55", "hair_cropped": "Short crop", "hair_windswept": "Swept back by the wind",
    "hair_topknot": "Topknot", "hair_loose": "Long and loose", "hair_braids": "Braids round the head",
    "hair_bob": "Bob with a fringe", "beard_full": "Full beard", "beard_forked": "Forked beard with cords",
    "stache_drooping": "Drooping moustache", "stache_trimmed": "Trimmed moustache", "makeup_kohl": "Sun kohl round the eyes",
    "makeup_clan": "Clan stripes"}
ABOUT = {
    "man_drifter": "An ordinary man's face: square jaw, a nose once broken.",
    "man_elder": "An old, thin face. Only people over about 55 would get it. Shown with a beard and swept-back hair.",
    "woman_young": "A young woman's face: round cheeks, full lips.",
    "woman_matron": "A heavy, strong face for a woman of middle age.",
    "hair_cropped": "Everyday hair for workers and soldiers; it fits under any hat.",
    "hair_windswept": "Everyday hair for people who live outside.",
    "hair_topknot": "Long hair tied up, out of the way of work and helmets.",
    "hair_loose": "Long hair for people who can afford the time for it.",
    "hair_braids": "Long hair, braided and pinned up round the head.",
    "hair_bob": "A neat town cut that covers the ears.",
    "beard_full": "A thick beard with a moustache. The mouth stays free, so that it can move.",
    "beard_forked": "A chin beard tied into two points: a tribe or a trader.",
    "stache_drooping": "A heavy moustache with bare chin and cheeks.",
    "stache_trimmed": "A short, neat moustache.",
    "makeup_kohl": "Soot smeared round the eyes against the glare. It has its own colour, not the skin's.",
    "makeup_clan": "Finger stripes that say which clan you belong to. Each clan can have its own colour."}
# (skin, hair) pairs the sheet shows: the game's own Melanin and hair-colour gene values, light to dark
COLOURS = [((242, 237, 224), (132, 83, 47)), ((249, 219, 165), (237, 202, 156)), ((228, 158, 90), (90, 58, 32)),
           ((130, 91, 48), (51, 51, 51)), ((99, 70, 36), (250, 250, 250))]
PIGMENTS = {"makeup_kohl": [(38, 32, 30), (92, 52, 30), (40, 60, 92), (38, 32, 30), (190, 150, 60)],
            "makeup_clan": [(150, 52, 30), (196, 140, 50), (236, 228, 208), (236, 228, 208), (196, 140, 50)]}
SKETCH = {"man_drifter": dict(hair="hair_cropped"), "man_elder": dict(hair="hair_windswept", beard="beard_full"),
          "woman_young": dict(hair="hair_loose"), "woman_matron": dict(hair="hair_braids")}
CELL = 256      # px of one map cell in the sheet's pictures: 384 px of head, the most the game can show


def person(view: str, head_im, body: str, clothes: str, skin):
    """A dressed pawn on a 2 x 2-cell canvas: vanilla body, our clothes, the given 1.5-cell head picture where the body
    type puts it. North draws the head under nothing, as the game does without a hat."""
    from PIL import Image
    import scale_panel as SP
    n = round(1.5 * CELL)
    im = Image.new("RGBA", (2 * CELL, 2 * CELL))
    at = ((2 * CELL - n) // 2, 2 * CELL - n)
    im.alpha_composite(tint(SP._vanilla(f"Naked_{body}_{view}").resize((n, n), Image.LANCZOS), skin), at)
    worn = Image.open(CLOTHES / clothes / f"Apparel_{body}_{view}.png").resize((n, n), Image.LANCZOS)
    im.alpha_composite(tint(worn, CLOTH[clothes]), at)
    ox, oz = HEAD_AT[body]
    dx = round(ox * CELL) if view == "east" else 0
    im.alpha_composite(head_im.resize((n, n), Image.LANCZOS), (at[0] + dx, at[1] - round(oz * CELL)))
    return im


def wearing(kind: str, key: str, view: str, colour: int, head: str | None = None):
    """The person who shows a part: a head with its usual hair, or the part on a head. Returns the 2 x 2-cell picture."""
    skin, hair_rgb = COLOURS[colour]
    head = head or (key if kind == "head" else KINDS[kind][key]["base"])
    on = {"head": lambda: SKETCH[key], "hair": lambda: dict(hair=key), "beard": lambda: dict(hair="hair_cropped", beard=key),
          "makeup": lambda: dict(hair=SKETCH[head]["hair"], makeup=[(key, PIGMENTS[key][colour], 0.9)])}[kind]()
    return person(view, head_stack(view, head, skin=skin, hair_rgb=hair_rgb, **on), *WHO[head], skin)


def grid(ims, across: int = 3):
    """People side by side, `across` in a row, each on 1.5 of the 2 cells of its picture (a phone shows them larger)."""
    from PIL import Image
    ims = [i.crop((CELL // 4, 0, 2 * CELL - CELL // 4, 2 * CELL)) for i in ims]
    w, h = ims[0].size
    out = Image.new("RGBA", (w * min(across, len(ims)), h * -(-len(ims) // across)))
    for n, i in enumerate(ims):
        out.alpha_composite(i, (n % across * w, n // across * h))
    return out


def cmd_sheet(a) -> int:
    from PIL import Image
    out = Path(a.dir).resolve()
    (out / "pics").mkdir(parents=True, exist_ok=True)

    def save(name, im):
        p = out / "pics" / f"{name}.png"
        im.save(p)
        return p

    def size(p):
        w, h = Image.open(p).size
        return {"drawSize": [w / CELL, h / CELL], "footprint": [1, 1], "source": "body and head at the game's 1.5-cell person size"}

    alien_skin = (150, 170, 90)
    alien = {v: person(v, tint(Image.open(f"{ALIEN}_{v}.png"), alien_skin), "Male", "vest_scout", alien_skin)
             for v in ("south", "east", "north")}
    crowd = {v: save(f"together_{v}", grid([alien[v]] + [wearing("head", h, v, c) for h, c in zip(FIRST_SET["head"], (2, 0, 3, 1))]))
             for v in ("south", "east", "north")}
    source = "painted for this set"

    def row(key, title, about, what, faces, refs=()):
        return {"key": key, "label": title, "part": key, "look": what, "section": what, "description": about,
                "resources": [f"RimMandrake/Faces/{key}"], "render_match": "^none$", "slot": {"label": what, "desc": about},
                "reference_textures": [{"path": str(p), "label": lab, "size": size(p)} for p, lab in refs],
                "candidates": [{"label": title, "source": source, "faces": {v: str(p) for v, p in faces.items()}}],
                "size": size(faces["south"])}

    rows = [row("HumanSet_Together", "All together", "Four new people beside one of your painted Mirialans (green).",
                "THE STYLE", crowd)]
    asks = [dict(id="style", title="Do these people belong beside your aliens?", rows=["HumanSet_Together"],
                 deciding="Your painted Mirialan stands first, in green. This sets the style for all the people still to be painted.",
                 options=[dict(label="Yes, paint the rest like this", members={"HumanSet_Together": "A"}),
                          dict(label="No, change the style", look="Say in the box what to change.",
                               members={"HumanSet_Together": "redo"})])]
    names = {"head": "HEAD", "hair": "HAIR", "beard": "BEARD", "makeup": "MAKEUP"}
    for kind, key in ((k, x) for k, xs in FIRST_SET.items() for x in xs):
        faces = {v: save(f"{key}_{v}", wearing(kind, key, v, 2)) for v in VIEWS[kind]}
        refs = [(save(f"{key}_colours", grid([wearing(kind, key, "south", c) for c in range(len(COLOURS))])),
                 "The same picture in five skin and hair colours")]
        others = [h for h in FIRST_SET["head"] if kind in ("hair", "beard") and h != KINDS[kind][key].get("base") and (
            kind == "hair" or HEADS[h]["gender"] == "Male")]
        if others:
            refs.append((save(f"{key}_others", grid([wearing(kind, key, "south", c, h) for c, h in enumerate(others)])),
                         "On the other heads" if len(others) > 1 else "On the old man's narrow head"))
        rid = "Human_" + key
        rows.append(row(rid, TITLE[key], ABOUT[key], names[kind], faces, refs))
        asks.append(dict(id=key, title=TITLE[key], deciding=ABOUT[key], rows=[rid], options=[
            dict(label="Keep it", members={rid: "A"}),
            dict(label="Redraw it", look="Say in the box what to change.", members={rid: "redo"})]))
    (out / "manifest.json").write_text(json.dumps({"rows": rows, "lead_html": f"<p>{LEAD}</p>"}, indent=1))
    (out / "questions.json").write_text(json.dumps({"intro": LEAD, "questions": asks}, indent=1))
    print(f"{len(rows)} rows, {len(list((out / 'pics').glob('*.png')))} pictures -> {out / 'manifest.json'}, questions.json")
    return 0


LEAD = ("The first set of new painted people: four heads, six hair styles, two beards, two moustaches and two kinds of makeup. "
        "The game colours the skin, the hair and the makeup, so each part is shown in several colours. For each one, choose "
        "Keep or Redraw; the answer saves by itself. Tap a picture to see it large. Your answers decide how about 350 more "
        "pictures are painted; a part you skip waits.")

COMMANDS = {"sheet": cmd_sheet, "list": cmd_list, "file": cmd_file, "status": cmd_status, "fetch": cmd_fetch, "build": cmd_build}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("build").add_argument("--rounds", nargs="*", default=[], metavar="KEY[_VIEW]=N",
                                         help="use this round instead of the one in ROUNDS")
    sub.add_parser("sheet").add_argument("dir")
    for name in ("file", "status", "fetch"):
        p = sub.add_parser(name)
        p.add_argument("kind", choices=[*KINDS, "all"])
        p.add_argument("keys", nargs="*")
        p.add_argument("--round", type=int, required=True)
        p.add_argument("--views", nargs="*", choices=["south", "east", "north"], help="only these views (a layer's)")
        if name == "file":
            p.add_argument("--head-round", type=int, default=1, help="round of the base head a layer is painted on")
            p.add_argument("--fix", help="what the judge asked to change, added to the prompt")
            p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    return COMMANDS[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
