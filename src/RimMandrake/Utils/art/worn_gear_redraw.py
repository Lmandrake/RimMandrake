#!/usr/bin/env python3
"""worn_gear_redraw.py — redraw the donor pictures of clothing, armour and headgear that people wear.

A worn garment is 15 pictures (Male, Female, Thin, Fat, Hulk x south, east, north) and headgear is 3; most also have an
inventory icon. The queue draws three (one individual garment: the east master and its derived south and north); `fit`
lays them onto the outline of the shipped picture of every body type, so the clothing covers the body it is worn on.

  list                 every donor slot, most-met first (people_reach.py orders the work)
  file --round N [slot ...]        file the drawing jobs on the art queue
  fetch --round N [slot ...]       copy finished drawings here
  fit --round N [slot ...]         -> <data>/fit/<slot>/ : every picture of the slot, and a worn preview
  spec / judge / install           the art-eval path (template `apparel`), then art.py install under the verdict

A slot is ours to redraw only while its installed bytes are a donor's (people_gear_provenance.json, worn_donor below).
Tusken gear is excluded: another line owns it."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
from worn_gear_text import TEXT  # noqa: E402

REPO = D.REPO
FACINGS = D.FACINGS
BODIES = ("Male", "Female", "Thin", "Fat", "Hulk")
ITEM = "RIMMANDRAKE_FEED_ART_QUEUE_WITH_WEAK_PEOPLE_AND_GEAR"
PROVENANCE = HERE / "people_gear_provenance.json"
NOT_OURS = ("usken",)
SOLID_MIN = 0.80        # a front view below it shows the wearer through the garment (an open cloak, a vest, straps)
# straps: their rows have no one span to stretch, so they are fitted by box. Everything else is fitted row by row
HARNESS = ("Accessories/bandolier", "Accessories/suspenders", "RebelPilot", "Immortalus_SithLords/Sion")
CHROMA_COLOUR = 0.06    # a donor picture above it is painted in colour and drawn untinted
CANVAS = 512
SLIVER = 0.07           # head bare beside headgear in a gap thinner than this part of the canvas is a fit fault, wider a face opening
EYES = {"south": ((0.441, 0.549), (0.557, 0.549)), "east": ((0.611, 0.549),)}     # where the eyes are on a vanilla head's canvas
GROW = 0.16             # the most that headgear is scaled up to cover it
EDGE = 5                # px wider on each side than the shipped outline, so no sliver of the wearer shows past a soft edge
KINK, BEND = 0.08, 0.14  # parts of an outline's height: a shorter bump is no body shape; the line is smoothed over this much
STRETCH = 1.25          # no row is stretched, or squeezed, more than this times the usual row
HANGING = 0.35          # parts of the usual width: a narrower piece with nothing opposite it hangs from the garment
LEAN = 0.05             # parts of the width: how far the garment's middle line may bend away from a straight one
COVER_MIN = 0.85        # below it the wearer's outline shows past the redraw where the shipped picture hid it
GARMENT_COVERS = 0.90   # the shipped picture hides this much of a bare body: clothing, not plates or straps

STYLE = ("A hand-painted oil illustration in the manner of vanilla RimWorld pawn art: broad matte painted value planes "
         "with soft visible brushstrokes that follow the folds and plates, simplified detail that reads at small size, "
         "softly blended painted edges, soft light from the upper left.")
GREY = ("Painted in neutral greyscale values only, the main material pale and near-white with soft mid-grey shading and "
        "its fittings darker grey, every surface free of hue, because the game multiplies the picture by the material's "
        "colour.")
COLOUR = "Painted in full natural colour, rich but matte."
BODY = ("A RimWorld worn-clothing texture for the game's apparel layer: {what}. It is shown exactly as the game wears it, "
        "an empty garment that keeps its worn shape: one compact torso shell from the shoulders to the hips, rounded at "
        "the shoulders, about as wide as three quarters of its height, its outline one simple smooth closed shape. "
        "Everything that is a person is empty transparent background: head, neck, arms, hands and legs are drawn by the "
        "game. The garment ends at the shoulder seams and at the hips. From the front and the side the "
        "dark inside of the collar shows at the neck; from behind the collar is a closed band that shows only its outer face.")
CLOSED = ("HeavyBattleArmor/durasteel",)     # the shipped picture left the back bare; two judges of 2026-12-25 want it closed
OPEN = ("A RimWorld worn-gear texture for the game's apparel layer: {what}. It is shown exactly as the game wears it, "
        "empty, hanging in its worn shape as if on an invisible torso from the shoulders to the hips. Every gap in it is "
        "empty transparent background, and so is everything that is a person: the game draws the wearer underneath.")
HEAD = ("A RimWorld worn-headgear texture for the game's headgear layer: {what}. It is shown exactly as the game wears "
        "it, empty, in its worn shape as if on an invisible head. Everything that is a person is empty transparent "
        "background: any opening for the face shows clean through, with no face, no hair and no neck; the game draws "
        "the wearer underneath.")

PACK = ("A RimWorld worn-gear texture for the game's utility layer: {what}. It is the pack alone, one compact closed shape with "
        "no straps, no harness and no loops, as it sits on the back of an invisible wearer. Seen from the wearer's front only "
        "the plain flat inner side of the pack shows, darker and without pockets; from behind its outer side with all its "
        "detail; from the side its slim upright profile, the flat inner side at the right. Everything else is empty "
        "transparent background.")
# Our garments that wear a picture of the game's own: {def: (the path our set gets, painted in colour or tinted by its cloth)}.
# The set is fitted to the outline of the game's picture; `wire_worn` points the def at it when it is installed.
BORROWED = {"RUT_DryHood": ("RimUtinni/UtinniPatches/Apparel/RUT_DryHood/RUT_DryHood", False),
            "RUT_WickingWrap": ("RimUtinni/UtinniPatches/Apparel/RUT_WickingWrap/RUT_WickingWrap", False),
            "RUT_SealedSuit": ("RimUtinni/UtinniPatches/Apparel/RUT_SealedSuit/RUT_SealedSuit", False),
            "RM_Warcasket": ("Things/Pawn/Humanlike/Apparel/RM_Warcasket/RM_Warcasket", True)}
PACKS = ("Accessories/backpacks", "Jetpacks/")     # one picture for every body, drawn on the wearer's back


def is_pack(s: dict) -> bool:
    return any(x in s["worn"] for x in PACKS)


def on_head(s: dict) -> bool:
    return s["kind"] == "head" and not is_pack(s)


def key_of(worn: str) -> str:
    parts = worn.removeprefix("SWApparel/").split("/")
    if len(parts) > 1 and (parts[-1].lower() == "apparel" or parts[-1] == parts[-2]
                           or "Immortalus_SithLords" in parts and parts[-1] not in ("hood", "mask")):
        parts = parts[:-1]
    return "/".join(parts)


def slots() -> list[dict]:
    """Every worn texture set of ours that a def points at, most-met first."""
    defs = people_reach.defs()
    reach = people_reach.apparel(defs)
    out = {}
    for name, d in defs.of_type("ThingDef").items():
        worn = defs.text(d, "apparel/wornGraphicPath")
        if not worn or any(x in worn for x in NOT_OURS):
            continue
        mod = "/".join(defs.defs[("ThingDef", name)][1].relative_to(REPO).parts[:3])
        tex, lent = REPO / mod / "Textures", None
        if name in BORROWED:
            lent, worn = game_picture(worn), BORROWED[name][0]
            tex = tex if (tex / f"{worn}_south.png").is_file() or (tex / f"{worn}_Male_south.png").is_file() else None
        kind = lent and lent[0] if tex is None else ("body" if (tex / f"{worn}_Male_south.png").is_file() else
                "head" if (tex / f"{worn}_south.png").is_file() else None)
        if kind is None:            # the game's own picture or another mod's
            continue
        s = out.setdefault((mod, worn), dict(
            mod=mod, worn=worn, kind=kind, reach=0.0, defs=[], label=defs.text(d, "label"), icons=[],
            desc=defs.text(d, "description").split("\\n")[0].split("\n")[0]))
        if name in BORROWED:
            s.update(lent=lent and lent[1], paint=BORROWED[name][1])
        s["reach"] += reach[name]
        s["defs"].append(name)
        tex = REPO / mod / "Textures"
        icon = defs.text(d, "graphicData/texPath")
        if icon and icon not in s["icons"] and (tex / f"{icon}.png").is_file():
            s["icons"].append(icon)
    res = sorted(out.values(), key=lambda s: (-s["reach"], s["worn"]))
    for s in res:
        s["key"] = key_of(s["worn"])
        s["slot"] = re.sub(r"\W+", "_", f"pack/{s['key'].split('/')[-1]}" if is_pack(s) else s["key"])
    names = [s["slot"] for s in res]
    if len(set(names)) != len(names):
        raise SystemExit(f"two worn sets share a slot name: {sorted({n for n in names if names.count(n) > 1})}")
    return res


def game_picture(worn: str) -> tuple | None:
    """(kind, path without the body and facing) of a worn picture that the game itself ships; None when it is no such picture."""
    sys.path.insert(0, str(HERE.parent))
    import vanilla_art
    for p in sorted(Path(vanilla_art.bundle_root()).glob(f"ludeon.rimworld.*/textures/{worn}*_south.png")):
        base = p.parent / Path(worn).name
        if p.name == f"{base.name}_Male_south.png":
            return "body", str(base)
        if p.name == f"{base.name}_south.png":
            return "head", str(base)
    return None


def wire_worn(text: str, name: str) -> str:
    """The def file's text with the wornGraphicPath of the def `name` pointing at our set."""
    return re.sub(rf"(<defName>{re.escape(name)}</defName>(?:(?!</ThingDef>).)*?<wornGraphicPath>)[^<]*", rf"\g<1>{BORROWED[name][0]}", text, count=1, flags=re.S)


def pictures(s: dict) -> dict:
    """{(body or '', facing): path} of the slot's installed worn pictures (some donor sets have no north), or, for a set that
    we do not have yet, the game's own that it wears now."""
    if s.get("lent"):
        return {(b, f): p for b in (BODIES if s["kind"] == "body" else ("",)) for f in FACINGS
                if (p := Path(f"{s['lent']}{'_' + b if b else ''}_{f}.png")).is_file()}
    tex = REPO / s["mod"] / "Textures"
    return {(b, f): p for b in (BODIES if s["kind"] == "body" else ("",)) for f in FACINGS
            if (p := tex / f"{s['worn']}{'_' + b if b else ''}_{f}.png").is_file()}


def donor_shas() -> set:
    return {r["sha"] for r in json.loads(PROVENANCE.read_text())["rows"]}


def copies(rel: str, donor: set) -> list[str]:
    """The mods whose Textures/<rel> is still a donor's. The game shows the copy of the mod that loads last."""
    return [p.relative_to(REPO).as_posix().split("/Textures/")[0]
            for p in sorted((REPO / "src").glob(f"*/*/Textures/{rel}")) if D.sha(p) in donor]


def hiding() -> list[str]:
    """Donor pictures that can hide one of ours: the same texture path in another mod, or a _west beside our _east
    (with no _west the game mirrors _east)."""
    donor, out = donor_shas(), []
    for r in json.loads(PROVENANCE.read_text())["rows"]:
        p = REPO / r["ours"]
        if not p.is_file() or D.sha(p) not in donor:
            continue
        rel = r["ours"].partition("/Textures/")[2]
        same = [q for q in (REPO / "src").glob(f"*/*/Textures/{rel}") if q != p]
        same += [p.with_name(p.name.replace("_west.", "_east."))] if "_west." in p.name else []
        if any(q.is_file() and D.sha(q) not in donor for q in same):
            out.append(r["ours"])
    return out


def ours_there(s: dict) -> bool:
    return (REPO / s["mod"] / "Textures" / f"{s['worn']}{'_Male' if s['kind'] == 'body' else ''}_south.png").is_file()


def worn_donor(s: dict, donor: set) -> bool:
    """True while a picture the slot shows is still a donor's byte for byte."""
    return bool(s.get("lent")) and not ours_there(s) or any(D.sha(p) in donor for p in pictures(s).values())


def owed(donor: set | None = None) -> list[dict]:
    donor = donor_shas() if donor is None else donor
    return [s for s in slots() if worn_donor(s, donor)]


def by_name(names) -> list[dict]:
    allv = slots()
    if not names:
        return owed()
    known = {s["slot"]: s for s in allv}
    bad = [n for n in names if n not in known]
    if bad:
        raise SystemExit(f"unknown slot(s): {bad}; `list` names them")
    return [known[n] for n in names]


# ------------------------------------------------------------------------------------------------- shape of a picture
def _rgba(p):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0


def squared(im):
    """`im` on a square canvas: a shipped picture of 512 x 511 has no body picture of its size."""
    import numpy as np
    from PIL import Image
    n, m = im.shape[:2]
    if n == m:
        return im
    k = max(n, m)
    return np.asarray(Image.fromarray((im * 255 + 0.5).astype(np.uint8)).resize((k, k)), dtype=np.float32) / 255.0


def spans(alpha, thr=0.12):
    """(top, bottom, left[], right[]) of the opaque part, one left and right per row from top to bottom inclusive."""
    import numpy as np
    m = alpha > thr
    rows = np.flatnonzero(m.any(1))
    if not len(rows):
        raise ValueError("an empty picture has no outline")
    t, b = int(rows[0]), int(rows[-1])
    sub = m[t:b + 1]
    has = sub.any(1)
    left = np.where(has, sub.argmax(1), 0).astype(float)
    right = np.where(has, sub.shape[1] - 1 - sub[:, ::-1].argmax(1), 0).astype(float)
    idx = np.arange(len(sub))
    if not has.all():           # a gap between two parts: carry the outline across it
        left = np.interp(idx, idx[has], left[has])
        right = np.interp(idx, idx[has], right[has])
    return t, b, left, right


def solidity(alpha) -> float:
    t, b, left, right = spans(alpha)
    return float((alpha[t:b + 1] > 0.12).sum() / (right - left + 1).sum())


def is_open(s: dict) -> bool:
    """A harness, an open vest, a cloak: something with the wearer visible through it."""
    if s["kind"] == "head" or any(h in s["worn"] for h in CLOSED):
        return False
    return solidity(_rgba(pictures(s)[("Male", "south")])[..., 3]) < SOLID_MIN


def coloured(s: dict) -> bool:
    """Painted in its own colours, so the game does not tint it: most of the shipped picture has hue, or is one of the
    named lords' outfits (black cloth has no hue to measure)."""
    import numpy as np
    if "Immortalus_SithLords" in s["worn"]:
        return True
    if "paint" in s:
        return s["paint"]
    a = _rgba(next(iter(pictures(s).values())))
    px = a[a[..., 3] > 0.5][:, :3]
    return bool(len(px)) and float(np.median(px.max(1) - px.min(1))) > CHROMA_COLOUR


def _smooth(v, w):
    import numpy as np
    k = np.ones(w) / w
    return np.convolve(np.pad(v, w // 2, mode="edge"), k, mode="valid")[:len(v)]


def _slide(v, w, fn):
    import numpy as np
    return fn(np.lib.stride_tricks.sliding_window_view(np.pad(v, w // 2, mode="edge"), w), axis=1)


def broad(edge, outward):
    """The broad line of one side of an outline: a bump or dent shorter than KINK of the height goes, then the line is
    smoothed over BEND of it. outward: np.min for a left edge, np.max for a right one."""
    import numpy as np
    inward = np.max if outward is np.min else np.min
    k, w = (max(round(len(edge) * part) | 1, 3) for part in (KINK, BEND))
    for first, then in ((inward, outward), (outward, inward)):
        edge = _slide(_slide(edge, k, first), k, then)
    return _smooth(_smooth(edge, w), w)


def garment_only(alpha):
    """`alpha` without what hangs from one side of the garment: a hilt on a strap drew the whole jacket out into a tail
    towards it. Row by row, a run narrower than HANGING of the usual width goes when nothing stands opposite it."""
    import numpy as np
    top, bottom, left, right = spans(alpha)
    usual, twice = np.median(right - left), int(round(np.median(left + right)))
    out, n = alpha.copy(), alpha.shape[1]
    for y in range(top, bottom + 1):
        there = np.pad(alpha[y] > 0.03, 1).astype(np.int8)
        edges = np.flatnonzero(np.diff(there)).reshape(-1, 2)
        for a, b in edges:
            across = there[1:-1][max(twice - b + 1, 0):max(min(twice - a + 1, n), 0)]
            if b - a < HANGING * usual and not across.any():
                out[y, a:b] = 0
    return out if (out > 0.12).any() else alpha


def unbent(left, right, have, middle):
    """The shipped outline (left, right) without the bends that a drawing of width `have` and middle line `middle` per row
    cannot follow: a shipped side view with a loose belt turned a breastplate into an S."""
    import numpy as np
    wide, at = right - left, np.arange(len(left))
    usual = np.median(wide / np.maximum(have, 1))
    off = (left + right) / 2 - middle * usual
    bend = off - np.polyval(np.polyfit(at, off, 1), at) if len(at) > 2 else off * 0
    most = LEAN * np.median(wide)
    centre = (left + right) / 2 - (bend - np.clip(bend, -most, most))
    wide = np.maximum(wide, have * usual / STRETCH)
    return centre - wide / 2, centre + wide / 2


def lay(src, donor_alpha, solid: bool, level: bool = False):
    """`src` (RGBA 0..1) resampled onto the outline of `donor_alpha`: its box, and for a solid garment the body's broad shape.
    Only the broad lines of the two outlines are matched: followed row by row, the shipped belt and collar pinched ours.
    level: a front or back view, whose two sides are alike; what sticks out on one side only is not followed."""
    import numpy as np
    n_out, m_out = donor_alpha.shape
    if solid:
        donor_alpha = garment_only(donor_alpha)
    st, sb, sl, sr = spans(src[..., 3])
    dt, db, dl, dr = spans(donor_alpha)
    if solid and level:
        twice, slack = np.median(dl + dr), LEAN * np.median(dr - dl)
        dl, dr = np.maximum(dl, twice - dr - slack), np.minimum(dr, twice - dl + slack)
    pre = src.copy()
    pre[..., :3] *= pre[..., 3:]
    out = np.zeros((n_out, m_out, 4), np.float32)
    if solid:
        sl, sr = broad(sl, np.min), broad(sr, np.max)
        dl, dr = broad(dl, np.min) - EDGE, broad(dr, np.max) + EDGE
        # no row is stretched far past the others: a tattered hem would smear to a spike
        ours, theirs = np.linspace(0, 1, len(sl)), np.linspace(0, 1, len(dl))
        have = np.interp(theirs, ours, sr - sl)
        dl, dr = unbent(dl, dr, have, np.interp(theirs, ours, (sl + sr) / 2))
        spare = np.maximum((dr - dl) / (STRETCH * np.median((dr - dl) / np.maximum(have, 1))) - have, 0) / 2
        spare = np.interp(ours, theirs, spare)
        sl, sr = sl - spare, sr + spare
    else:
        sl[:], sr[:], dl[:], dr[:] = sl.min(), sr.max(), dl.min(), dr.max()
    xs = np.arange(m_out, dtype=np.float32)
    cols = np.arange(src.shape[1])
    for y in range(dt, db + 1):
        v = (y - dt) / max(db - dt, 1) * (sb - st)
        i = min(int(v), sb - st)
        j, w = min(i + 1, sb - st), v - i
        a, b = sl[i] * (1 - w) + sl[j] * w, sr[i] * (1 - w) + sr[j] * w
        l, r = dl[y - dt], dr[y - dt]
        x = a + (xs - l) / max(r - l, 1.0) * (b - a)
        row = pre[st + i] * (1 - w) + pre[st + j] * w
        for c in range(4):
            out[y, :, c] = np.interp(x, cols, row[:, c], left=0, right=0)
    al = np.clip(out[..., 3:], 0, 1)
    out[..., :3] = np.where(al > 1e-4, out[..., :3] / np.maximum(al, 1e-4), 0)
    return np.clip(out, 0, 1)


def without_crumbs(im):
    """`im` without its detached specks (frayed threads cut loose): what does not hold a 7 px block and touches nothing
    that does. The mask is eroded, then grown back inside itself until it stops growing."""
    import numpy as np
    mask = im[..., 3] > 0.03

    def near(m, fn):
        p = np.pad(m, 1)
        return fn.reduce([p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    keep = mask
    for _ in range(3):
        keep = near(keep, np.logical_and)
    if not keep.any():          # nothing but thin straps: no block to grow from
        return im
    while True:
        grown = near(keep, np.logical_or) & mask
        if (grown == keep).all():
            break
        keep = grown
    im = im.copy()
    im[mask & ~keep] = 0
    return im


def without_loose(im, part: float = 0.12):
    """An open garment without the small pieces (under `part` of its largest one) that hang loose beside it: a painter who leaves
    the torso out still paints its neck opening."""
    import numpy as np
    from PIL import Image, ImageDraw
    h, w = im.shape[:2]
    k = max(max(h, w) // 200, 1)
    mask = np.zeros((-(-h // k), -(-w // k)), bool)
    ys, xs = np.nonzero(im[..., 3] > 0.03)
    mask[ys // k, xs // k] = True
    page, n = Image.fromarray(mask.astype(np.uint8) * 255).copy(), 0       # copied: a picture made from an array cannot be painted on
    while (left := np.argwhere((got := np.asarray(page)) == 255)).size and n < 250:
        n += 1
        ImageDraw.floodfill(page, (int(left[0][1]), int(left[0][0])), n)
    sizes = np.bincount(got[(got > 0) & (got < 255)], minlength=2)
    small = [i for i in range(1, len(sizes)) if sizes[i] < part * sizes[1:].max()]
    if not small:
        return im
    gone = np.repeat(np.repeat(np.isin(got, small), k, 0), k, 1)[:h, :w]
    im = im.copy()
    im[gone] = 0
    return im


def face_hole(donor_alpha, ours, facing: str):
    """The see-through opening of headgear in the shipped picture (0..1, soft edge) where the wearer's eyes look out of it
    and `ours` would hide them. The rest of the shipped picture's gaps (a chin notch, a bare nape) are its own cut and
    no hole in ours: cut into a closed helmet they showed as bites with skin in them."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    n, none = len(donor_alpha), np.zeros_like(donor_alpha)
    eyes = [(round(x * n), round(y * n)) for x, y in EYES.get(facing, ())]
    eyes = [(x, y) for x, y in eyes if ours[y, x] > 0.5]
    if not eyes:
        return none
    t, b, left, right = spans(donor_alpha)
    xs = np.arange(donor_alpha.shape[1])
    inside = np.zeros_like(donor_alpha, bool)
    for y in range(t, b + 1):
        inside[y] = (xs > left[y - t]) & (xs < right[y - t])
    under = np.maximum.accumulate(donor_alpha > 0.12, axis=0)
    im = Image.fromarray(((inside & under & (donor_alpha < 0.12)) * 100).astype("uint8")).copy()     # a copy: PIL floods no read-only picture
    for x, y in eyes:
        if im.getpixel((x, y)) == 100:
            ImageDraw.floodfill(im, (x, y), 255)
    hole = np.asarray(im) == 255
    if not hole.any():
        return none
    im = Image.fromarray((hole * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.5))
    return np.asarray(im, dtype=np.float32) / 255.0


def over_body(garment, body):
    """The outline a closed garment is drawn to: the shipped one, and from its collar down all of the wearer. The shipped
    plates left hips and belly bare, which a whole suit of ours must not."""
    import numpy as np
    garment = garment_only(garment)
    top = spans(garment)[0]
    out = garment.copy()
    out[top:] = np.maximum(garment[top:], body[top:])
    return out


def fit_picture(src, donor, solid: bool, head: str, level: bool = False, body=None):
    """head: the facing for headgear, "" for anything else. body: the bare wearer's alpha, for a closed garment."""
    out = lay(src, donor[..., 3] if body is None else over_body(donor[..., 3], body), solid, level)
    if head:
        out[..., 3] *= 1 - face_hole(donor[..., 3], out[..., 3], head)
    return out


def _beyond(mask):
    """The pixels left of, right of or above a picture's outline: an opening inside the outline is not outside."""
    import numpy as np
    return ~(np.maximum.accumulate(mask, 1) & np.maximum.accumulate(mask[:, ::-1], 1)[:, ::-1] & np.maximum.accumulate(mask, 0))


def head_to_cover(ours, need):
    """The pixels of the head (`need`: head that the shipped picture covers) that ours must cover: what it covers already,
    and the slivers beside and above its edge: runs of rows (or columns) where the gap stays thinner than SLIVER. A run that gets wider is a face
    opening, drawn on purpose."""
    import numpy as np
    out = need & ~_beyond(ours)
    most = round(SLIVER * len(ours))
    for turn in (lambda m: m, lambda m: m[:, ::-1], lambda m: m.T):         # the left side, the right side, the top
        o, h, res = turn(ours), turn(need), turn(out)
        gap = np.where(o.any(1) & h.any(1), o.argmax(1) - h.argmax(1), 0)
        edges = np.flatnonzero(np.diff(np.pad(gap > 0, 1).astype(np.int8))).reshape(-1, 2)
        for a, b in edges:
            if gap[a:b].max() <= most:
                for y in range(a, b):
                    res[y, :o[y].argmax()] |= h[y, :o[y].argmax()]
    return out


def onto_head(ims: dict, donors: dict, heads: dict) -> dict:
    """{facing: picture} with every picture scaled up (at most GROW) and moved just enough to cover the slivers of the
    head that show beside it. The height and the up-down move are the same on every facing, so the set stays one size.
    donors: the shipped pictures; heads: the bare head's alpha."""
    import itertools
    import numpy as np
    from PIL import Image
    n, i = 128, np.arange(128)
    mid = (n - 1) / 2

    def small(m):
        return np.asarray(Image.fromarray((m * 255).astype("uint8")).resize((n, n), Image.BOX)) > 127

    def moved(m, sx, sy, dx, dy):
        x, y = (np.rint((i - d - mid) / k + mid).astype(int) for d, k in ((dx, sx), (dy, sy)))
        ok = ((x >= 0) & (x < n))[None] & ((y >= 0) & (y < n))[:, None]
        return m[np.clip(y, 0, n - 1)][:, np.clip(x, 0, n - 1)] & ok
    mask = {f: small(im[..., 3] > 0.5) for f, im in ims.items()}
    need = {f: head_to_cover(mask[f], small((donors[f][..., 3] > 0.12) & (heads[f] > 0.5))) for f in ims}
    steps, moves = [1 + GROW * k / 4 for k in range(5)], (-4, -2, 0, 2, 4)
    best = None
    for sy, dy in itertools.product(steps, moves):
        pick = {f: min(((need[f] & _beyond(moved(mask[f], sx, sy, dx, dy))).sum() + 60 * (sx + sy - 2) + abs(dx) + abs(dy), sx, dx)
                       for sx in steps for dx in moves) for f in ims}
        total = sum(p[0] for p in pick.values())
        if best is None or total < best[0]:
            best = total, {f: (sx, sy, dx, dy) for f, (_, sx, dx) in pick.items()}
    out = {}
    for f, im in ims.items():
        sx, sy, dx, dy = best[1][f]
        out[f] = im if (sx, sy, dx, dy) == (1, 1, 0, 0) else _placed(im, ((dx / n * 1.5, -dy / n * 1.5), (sx, sy)))
    return out


def coverage(out, donor) -> float:
    """The part of the shipped picture's opaque area that the redraw also covers."""
    d = donor[..., 3] > 0.5
    return float((out[..., 3][d] > 0.5).mean())


# --------------------------------------------------------------------------------------------------------- the queue
def job_base(s: dict, rnd: int) -> str:
    return f"wgear_{s['slot']}_v{rnd}"


def prompt_for(s: dict) -> str:
    what = TEXT.get(s["key"]) or f"{s['label']}: {s['desc']}".rstrip(". ")
    frame = PACK if is_pack(s) else HEAD if s["kind"] == "head" else OPEN if is_open(s) else BODY
    return " ".join((frame.format(what=what), COLOUR if coloured(s) else GREY, STYLE))


def row_for(s: dict, rnd: int, fix: str = "", priority: int = 35) -> dict:
    tail = "_Male_{facing}.png" if s["kind"] == "body" else "_{facing}.png"
    return dict(id=job_base(s, rnd), rimflow_item_id=ITEM, prompt=prompt_for(s) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=list(FACINGS), priority=priority, background="transparent",
                target_def=s["defs"][0], target_texpath=s["worn"],
                install_to=f"{s['mod']}/Textures/{s['worn']}{tail}", biome_neutral=True, drawsize=1.0,
                oversize_reason="worn textures draw on the 1.5-cell pawn mesh; the shipped sets are 512 px",
                style_notes=("An empty garment, never a person or a mannequin. Realistic painted rendering, soft painted "
                             "edges, never cartoonish, no outlines."))


def cmd_list(a) -> int:
    donor = donor_shas()
    rows = [s for s in slots() if a.all or worn_donor(s, donor)]
    for s in rows:
        print(f"{s['reach']:6.1f} {s['kind']} {s['slot']:55} {s['label']}")
    print(f"{len(rows)} worn sets" + ("" if a.all else " still on donor pictures"))
    return 0


def last_decisions(run: str) -> dict:
    """{subject: its last decision row} of an art-eval run."""
    out = {}
    for line in (D.RUNS / run / "decisions.jsonl").read_text().splitlines():
        r = json.loads(line)
        out[r["subject"]] = r
    return out


def send_rows(rows: list, name: str, dry: bool) -> int:
    """File `rows` on the art queue on Archmagi (fill_queue there refuses duplicates)."""
    body = json.dumps(rows)      # the name carries the content: two runs that file at once must not take each other's rows
    name = f"{Path(name).stem}_{hashlib.sha256(body.encode()).hexdigest()[:10]}.json"
    r = D.remote(f"mkdir -p {D.REMOTE_ROWS} && cat > {D.REMOTE_ROWS}/{name}", body)
    if r.returncode:
        print("COULD NOT SEND rows to Archmagi:", r.stderr.strip()[-300:])
        return 2
    r = D.remote(f"cd {D.REMOTE_CLONE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input "
                 f"{D.REMOTE_ROWS}/{name}" + (" --dry-run" if dry else ""))
    print((r.stdout + r.stderr).strip()[-4000:])
    return r.returncode


def cmd_file(a) -> int:
    """File drawing jobs; with --from-run, one per REGEN of that art-eval run, carrying the judge's own edits."""
    if a.from_run:
        a.slots = a.slots or [k.removeprefix("wgear_") for k, r in last_decisions(a.from_run).items()
                              if r["decision"] == "REGEN"]
        if not a.slots:
            print("no REGEN in", a.from_run)
            return 0
    # five sets share a step, so the queue draws what players meet most first
    fix = lambda s: a.fix or (D.judge_fix(a.from_run, f"wgear_{s['slot']}") if a.from_run else "")  # noqa: E731
    rows = [row_for(s, a.round, fix(s), min(a.priority + i // 5, 90)) for i, s in enumerate(by_name(a.slots)[:a.cap])]
    return send_rows(rows, f"worn_v{a.round}_{len(rows)}.json", a.dry_run)


def data() -> Path:
    p = D.data().parent / "worn_gear"
    p.mkdir(exist_ok=True)
    return p


def renders(s: dict, rnd: int) -> dict:
    return {f: data() / "renders" / f"{job_base(s, rnd)}_{f}.png" for f in FACINGS}


def fetch_renders(want: list, out: Path) -> int:
    """Copy the finished drawings of the job ids `want` from the queue on Archmagi to `out`."""
    out.mkdir(parents=True, exist_ok=True)
    st = D.queue_states(want)
    get = [i for i in want if st[i] == "done" and not (out / f"{i}.png").is_file()]
    for k in range(0, len(get), 40):
        names = " ".join(f"{i}/{i}.png" for i in get[k:k + 40])
        r = subprocess.run(D.ARCHMAGI + [f"tar -C {D.REMOTE_QUEUE}/_artsrc -cf - {names}"], capture_output=True, timeout=600)
        if r.returncode or not r.stdout:
            print("COULD NOT FETCH:", r.stderr.decode(errors="replace").strip()[-300:])
            return 2
        subprocess.run(["tar", "-C", str(out), "--strip-components=1", "-xf", "-"], input=r.stdout, check=True,
                       timeout=600)     # hang guard: 40 pictures unpack in a second
    states = {}
    for i in want:
        states[st[i]] = states.get(st[i], 0) + 1
    print(f"fetched {len(get)}; {sum((out / f'{i}.png').is_file() for i in want)} of {len(want)} here; queue {states}")
    return 0


def cmd_fetch(a) -> int:
    return fetch_renders([p.stem for s in by_name(a.slots) for p in renders(s, a.round).values()], data() / "renders")


def without_key(im):
    """The picture with its flat magenta made transparent. An open garment (straps, a one-shoulder cape) is drawn on a flat magenta
    torso, because a painter who is asked for empty gaps fills them with a body."""
    import numpy as np
    k = np.clip((np.minimum(im[..., 0], im[..., 2]) - im[..., 1] - 0.35) / 0.3, 0, 1)
    if (k > 0.5).mean() < 0.005:
        return im
    out = im.copy()
    spill = np.clip(np.minimum(im[..., 0], im[..., 2]) - im[..., 1], 0, 1) * (k > 0)
    out[..., 0] -= spill
    out[..., 2] -= spill
    out[..., 3] *= 1 - k
    return out


def on_body(im, body):
    """Straps lie on the body they are worn on: what stands out past its outline by more than a hundredth of the canvas is cut."""
    import numpy as np
    from PIL import Image, ImageFilter
    r = max(round(im.shape[0] / 100), 1)
    wide = Image.fromarray((np.clip(body, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))
    out = im.copy()
    out[..., 3] *= np.asarray(wide, dtype=np.float32) / 255
    return out


def fit_slot(s: dict, rnd: int) -> dict:
    """{(body, facing): fitted file} plus the icon, under <data>/fit/<slot>/v<rnd>/. Raises when a drawing is missing."""
    import numpy as np
    from PIL import Image
    out = data() / "fit" / s["slot"] / f"v{rnd}"
    out.mkdir(parents=True, exist_ok=True)
    raw = renders(s, rnd)
    (out / "keyed").mkdir(exist_ok=True)
    for f, p in list(raw.items()):
        im = _rgba(p)
        if (clear := without_key(im)) is not im:
            raw[f] = out / "keyed" / f"{f}.png"
            Image.fromarray((np.clip(without_loose(clear), 0, 1) * 255 + 0.5).astype(np.uint8)).save(raw[f])
    if not coloured(s):     # greyscale at the lit tone of the shipped set: the material's colour multiplies it
        gain = D.level_gain(raw.values(), min(D.peak(outline_of(p) for p in pictures(s).values()), D.SKIN_WHITE))
        (out / "tone").mkdir(exist_ok=True)
        for f, p in list(raw.items()):
            raw[f] = out / "tone" / f"{f}.png"
            D.grey(p, raw[f], gain)
    src = {f: without_crumbs(_rgba(p)) for f, p in raw.items()}
    solid = s["kind"] == "body" and not any(h in s["worn"] for h in HARNESS)
    closed = solid and not is_open(s)
    res, cover, done, donors = {}, {}, {}, {}
    for (b, f), p in pictures(s).items():
        donor = donors[(b, f)] = outline(p)
        body = vanilla(f"Bodies/Naked_{b}_{f}.png", donor.shape[0])[..., 3] if closed and b else None
        done[(b, f)] = fit_picture(src[f], donor, solid, f if on_head(s) else "", f != "east", body)
        if b and "Accessories/" in s["worn"] and not solid:
            done[(b, f)] = on_body(done[(b, f)], vanilla(f"Bodies/Naked_{b}_{f}.png", donor.shape[0])[..., 3])
    if on_head(s):
        done = {("", f): im for f, im in onto_head({f: im for (_, f), im in done.items()}, {f: x for (_, f), x in donors.items()}, {
            f: vanilla(f"Heads/Male/Male_Average_Normal_{f}.png", x.shape[0])[..., 3] for (_, f), x in donors.items()}).items()}
    for (b, f), im in done.items():
        donor = donors[(b, f)]
        cover[f"{b}{'_' if b else ''}{f}"] = round(coverage(im, donor), 3)
        q = out / f"{b}{'_' if b else ''}{f}.png"
        Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(q)
        res[(b, f)] = q
    (out / "coverage.json").write_text(json.dumps(cover))
    worn_preview(s, res, out)
    return res


# BodyTypeDef.headOffset (x for a side view, z), in cells, vanilla Core; a pawn texture's canvas is 1.5 cells
HEAD_OFFSET = {"Male": (0.04, 0.34), "Female": (0.10, 0.34), "Thin": (0.09, 0.34), "Fat": (0.09, 0.34), "Hulk": (0.10, 0.34)}
SKIN, CLOTH = (0.80, 0.62, 0.47), (0.52, 0.40, 0.28)


def _over(base, top):
    a = top[..., 3:]
    out = base.copy()
    out[..., :3] = top[..., :3] * a + base[..., :3] * (1 - a)
    return out


def _shift(im, dx, dy):
    import numpy as np
    out = np.zeros_like(im)
    n, m = im.shape[:2]
    out[max(dy, 0):n + min(dy, 0), max(dx, 0):m + min(dx, 0)] = im[max(-dy, 0):n - max(dy, 0), max(-dx, 0):m - max(dx, 0)]
    return out


def vanilla(rel: str, size: int = CANVAS):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(HERE.parent))
    import vanilla_art
    p = Path(vanilla_art.bundle_root()) / "ludeon.rimworld.core/textures/Things/Pawn/Humanlike" / rel
    im = Image.open(p).convert("RGBA").resize((size, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    a[..., :3] *= SKIN
    return a


def pack_place(s: dict, facing: str, body: str = "Male") -> tuple:
    """((x, up), (width, height)): how far the game moves a pack on this facing and how it scales it (the engine's
    WornGraphicData.BeltOffsetAt and BeltScaleAt), from the def or its parents."""
    defs = people_reach.defs()
    d = defs.of_type("ThingDef")[s["defs"][0]]

    def pair(path, none):
        v = defs.text(d, f"apparel/wornGraphicData/{path}")
        return tuple(float(x) for x in v.strip("()").split(",")) if v else none
    b = body.lower()
    offs = pair(f"{facing}/offset", (0.0, 0.0)), pair(f"{facing}/{b}/offset", (0.0, 0.0))
    scales = pair(f"{facing}/scale", (1.0, 1.0)), pair(f"{b}/scale", (1.0, 1.0))
    return (tuple(round(sum(v), 4) for v in zip(*offs)), tuple(round(v[0] * v[1], 4) for v in zip(*scales)))


def _placed(im, place: tuple):
    """A picture scaled about the canvas's middle and then moved: ((x, up) in cells, (width, height))."""
    import numpy as np
    from PIL import Image
    (x, up), (w, h) = place
    n = im.shape[0]
    size = round(n * w), round(n * h)
    pre = im.copy()
    pre[..., :3] *= pre[..., 3:]        # so that no colour bleeds in from the empty background
    new = np.stack([np.asarray(Image.fromarray(pre[..., c]).resize(size, Image.LANCZOS)) for c in range(4)], -1).clip(0, 1)
    new[..., :3] = np.where(new[..., 3:] > 1e-3, new[..., :3] / np.maximum(new[..., 3:], 1e-3), 0).clip(0, 1)
    out = np.zeros_like(im)
    top, left = (n - size[1]) // 2, (n - size[0]) // 2
    a, b = max(top, 0), max(left, 0)
    part = new[a - top:a - top + n, b - left:b - left + n]
    out[a:a + part.shape[0], b:b + part.shape[1]] = part
    return _shift(out, round(x / 1.5 * n), -round(up / 1.5 * n))


def worn_preview(s: dict, files: dict, out: Path) -> Path:
    """The pictures as the game layers them, on a vanilla person of every body type (rows: south, east, north), tinted
    like brown cloth where the game tints them."""
    import numpy as np
    from PIL import Image
    tint = (1, 1, 1) if coloured(s) else CLOTH
    bodies = BODIES if s["kind"] == "body" else ("Male",)
    cell = 300 if s["kind"] == "body" else 420
    sheet = Image.new("RGB", (cell * len(bodies) * (1 if s["kind"] == "body" else 3), cell * (3 if s["kind"] == "body" else 1)))
    for i, b in enumerate(bodies):
        for j, f in enumerate(FACINGS):
            scene = np.ones((CANVAS, CANVAS, 4), np.float32) * np.array([0.47, 0.42, 0.33, 1], np.float32)
            down = 70 if on_head(s) else -45
            pack = None
            if is_pack(s) and ("", f) in files:
                pack = _rgba(files[("", f)])
                pack[..., :3] *= tint
                pack = _shift(_placed(pack, pack_place(s, f, b)), 0, 60 + down)
            if pack is not None and f == "south":                      # behind the wearer
                scene = _over(scene, pack)
            scene = _over(scene, _shift(vanilla(f"Bodies/Naked_{b}_{f}.png"), 0, 60 + down))
            if (b if s["kind"] == "body" else "", f) not in files:
                continue
            dx = round(HEAD_OFFSET[b][0] / 1.5 * CANVAS) if f == "east" else 0
            dy = 60 + down - round(HEAD_OFFSET[b][1] / 1.5 * CANVAS)
            head = _shift(vanilla(f"Heads/{'Female' if b == 'Female' else 'Male'}/{'Female' if b == 'Female' else 'Male'}"
                                  f"_Average_Normal_{f}.png"), dx, dy)
            worn = _rgba(files[(b if s["kind"] == "body" else "", f)])
            worn[..., :3] *= tint
            if is_pack(s):
                layers = {"south": (head,), "east": (pack, head), "north": (head, pack)}[f]
            elif s["kind"] == "body":
                worn = _shift(worn, 0, 60 + down)
                layers = (head, worn) if f == "north" else (worn, head)
            else:
                layers = (head, _shift(worn, dx, dy))
            for x in layers:
                scene = _over(scene, x)
            im = Image.fromarray((np.clip(scene[..., :3], 0, 1) * 255).astype(np.uint8)).resize((cell, cell), Image.LANCZOS)
            sheet.paste(im, (i * cell, j * cell) if s["kind"] == "body" else (j * cell, 0))
    q = out / "worn.png"
    sheet.save(q)
    return q


def outline_of(p: Path) -> Path:
    """The outline to fit to: the shipped picture as the repo first carried it (kept beside the fits, because an install
    replaces the file and a second round must still fit the original outline)."""
    if not p.is_relative_to(REPO):      # a picture of the game's own: no install replaces it
        return p
    keep = data() / "outline" / p.relative_to(REPO)
    if not keep.is_file():
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(p.read_bytes())
    return keep


def outline(p: Path):
    """The picture to fit to, square and no smaller than ours are drawn: the game's own pictures are smaller."""
    import numpy as np
    from PIL import Image
    a = squared(_rgba(outline_of(p)))
    if a.shape[0] >= CANVAS:
        return a
    return np.asarray(Image.fromarray((a * 255 + 0.5).astype(np.uint8)).resize((CANVAS, CANVAS), Image.LANCZOS), dtype=np.float32) / 255.0


def cmd_fit(a) -> int:
    bad = 0
    for s in by_name(a.slots):
        if not all(p.is_file() for p in renders(s, a.round).values()):
            continue
        res = fit_slot(s, a.round)
        c = json.loads((next(iter(res.values())).parent / "coverage.json").read_text())
        worst = min(c, key=c.get)
        print(f"{s['slot']:45} {len(res)} pictures, least coverage {c[worst]:.2f} ({worst})")
        bad += c[worst] < 0.85
    print(f"{bad} slot(s) cover less than 0.85 of an outline")
    return 0


# ------------------------------------------------------------------------------------------------- judge and install
def module_of(s: dict) -> str:
    """garment (hides the body), partial (plates, straps, open vests: the body or its clothing shows), headgear."""
    if is_pack(s):
        return "partial"
    if s["kind"] == "head":
        return "headgear"
    body = vanilla("Bodies/Naked_Male_south.png")
    return "garment" if coverage(outline(pictures(s)[("Male", "south")]), body) >= GARMENT_COVERS else "partial"


def spec_for(s: dict, rnd: int) -> dict:
    """The art-eval spec of a fitted set; `pictures` pins every file an ACCEPT will install."""
    d = data() / "fit" / s["slot"] / f"v{rnd}"
    b = "Male_" if s["kind"] == "body" else ""
    imgs = {f: str(d / f"{b}{f}.png") for f in FACINGS if (d / f"{b}{f}.png").is_file()}
    cover = json.loads((d / "coverage.json").read_text())
    return dict(template="apparel", module=module_of(s), subject=f"wgear_{s['slot']}", candidate=f"r{rnd}",
                label=s["label"], tinted=not coloured(s), owner_kept=False, kept_install=[],
                description=(TEXT.get(s["key"]) or f"{s['label']}: {s['desc']}")
                + (". By design the set shows the pack alone, with no straps on any facing" if is_pack(s) else "")
                + f". Code measured that it covers at least {min(cover.values()):.0%} of the outline the game's shipped "
                  "set has on every body type.",
                images=dict(imgs, assembled=[str(d / "worn.png")]), artpipe_job=job_base(s, rnd),
                target_texpath=s["worn"], previous_prompt=prompt_for(s),
                pictures={p.name: D.sha(p) for p in sorted(d.glob("*.png")) if p.name != "worn.png"},
                provenance=f"{ITEM}: our drawing, artpipe job {job_base(s, rnd)}, fitted by worn_gear_redraw.py")


def cmd_spec(a) -> int:
    out = data() / "specs"
    out.mkdir(exist_ok=True)
    n = failed = 0
    for s in by_name(a.slots):
        if not all(p.is_file() for p in renders(s, a.round).values()):
            continue
        try:
            fit_slot(s, a.round)
        except (ValueError, OSError) as e:      # one picture that cannot be read or fitted holds back only its own set
            print(f"NOT FITTED {s['slot']}: {type(e).__name__}: {e}")
            (out / f"wgear_{s['slot']}.spec.json").unlink(missing_ok=True)
            failed = 1
            continue
        sp = spec_for(s, a.round)
        cover = json.loads((data() / "fit" / s["slot"] / f"v{a.round}" / "coverage.json").read_text())
        if min(cover.values()) < COVER_MIN and module_of(s) == "garment":
            (out / f"{sp['subject']}.spec.json").unlink(missing_ok=True)
            print(s["slot"], "NOT SENT: covers", min(cover.values()), "of the shipped outline; refile it")
            continue
        (out / f"{sp['subject']}.spec.json").write_text(json.dumps(sp, indent=1))
        print(sp["subject"])
        n += 1
    print(f"{n} spec(s) written", file=sys.stderr)
    return failed


def cmd_judge(a) -> int:
    specs = [str(data() / "specs" / f"wgear_{s['slot']}.spec.json") for s in by_name(a.slots)]
    specs = [p for p in specs if Path(p).is_file()]
    if not specs:
        print("no specs")
        return 2
    return subprocess.run([sys.executable, "runner.py", "run", "--spec", *specs, "--run-id", a.run_id, "--record"],
                          cwd=D.ART_EVAL, timeout=6 * 3600).returncode     # hang guard: 1-3 min per set


def install_plan(s: dict, sp: dict) -> list[tuple]:
    """[(texture path under Textures, fitted file)]: every worn picture, and the inventory icons still on a donor's
    bytes, which show the front view (a pack: its outer side). Raises when a file is not the one the verdict judged."""
    d = Path(sp["images"]["south"]).parent
    plan = []
    for (b, f) in pictures(s):
        name = f"{b}{'_' if b else ''}{f}.png"
        if D.sha(d / name) != sp["pictures"].get(name):
            raise ValueError(f"{name} changed after the verdict")
        plan.append((f"{s['worn']}{'_' + b if b else ''}_{f}.png", d / name))
    donor = donor_shas()
    front = d / ("Male_south.png" if s["kind"] == "body" else "north.png" if is_pack(s) else "south.png")
    for icon in s["icons"]:
        if is_pack(s) or copies(f"{icon}.png", donor):
            plan.append((f"{icon}.png", front))
    return plan


def install_set(subj: str, s: dict, sp: dict, verdict: Path, plan_of, dry: bool) -> bool:
    """Install one set's fitted pictures under a verdict file, through art.py's own install, over every donor copy
    that the game could show in their place."""
    sys.path.insert(0, str(HERE.parent))
    import art
    from PIL import Image, ImageOps
    try:
        plan = plan_of(s, sp)
    except ValueError as e:
        print(subj, "NOT INSTALLED:", e)
        return False
    rcs, donor, jobs = [], donor_shas(), []
    for rel, f in plan:
        jobs += [(mod, rel, f, False) for mod in dict.fromkeys([s["mod"], *copies(rel, donor)])]
        if rel.endswith("_east.png"):
            west = rel.replace("_east.png", "_west.png")
            jobs += [(mod, west, f, True) for mod in copies(west, donor)]
    for mod, rel, f, mirror in jobs:         # art.py takes a picture from inside this clone only
        stage = REPO / "Transient" / "worn_stage" / f"{subj}_{'mirrored_' if mirror else ''}{f.name}"
        stage.parent.mkdir(parents=True, exist_ok=True)
        if mirror:
            ImageOps.mirror(Image.open(f)).save(stage)
        else:
            stage.write_bytes(f.read_bytes())
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rcs.append(art.main(["install", mod.split("/")[-1], rel, "--file", str(stage), "--why",
                                 f"delegated: art {verdict.relative_to(REPO)}"] + (["--dry-run"] if dry else [])))
        stage.unlink()
        if rcs[-1]:
            print("  " + said.getvalue().strip()[-300:])
    if not any(rcs) and not dry:
        for name in set(s.get("defs", ())) & set(BORROWED):
            for x in (REPO / s["mod"] / "Defs").rglob("*.xml"):
                if f"<defName>{name}</defName>" in (t := x.read_bytes().decode("utf-8")) and (new := wire_worn(t, name)) != t:
                    x.write_bytes(new.encode("utf-8"))
    print(subj, f"{sum(rc == 0 for rc in rcs)} of {len(rcs)} pictures installed")
    return not any(rcs)


def install_runs(runs: list, known: dict, specs: Path, plan_of, dry: bool) -> int:
    """Install every ACCEPT of the runs through art.py's own install, one process for all (its index loads once).
    known {subject: slot}; plan_of(slot, spec) names the files, and raises when one is not the judged one."""
    bad = done = 0
    for run in runs:
        for subj, r in sorted(last_decisions(run).items()):
            if r["decision"] != "ACCEPT" or subj not in known:
                continue
            s = known[subj]
            vf = sorted(D.DELEGATED.glob(f"*/{subj}__{r['candidate']}.json"))
            sp = json.loads((specs / f"{subj}.spec.json").read_text())
            judged = r.get("source_sha256") or {}
            if not vf or sp["candidate"] != r["candidate"] or any(
                    judged.get(f) != D.sha(p) for f, p in sp["images"].items() if f in FACINGS + ("single",)):
                print(subj, "NOT INSTALLED: no verdict file, or the pictures are not the ones judged")
                bad += 1
                continue
            ok = install_set(subj, s, sp, vf[-1], plan_of, dry)
            bad += not ok
            done += ok
    print(f"{done} set(s) installed, {bad} not")
    return 1 if bad else 0


def cmd_install(a) -> int:
    return install_runs(a.runs, {f"wgear_{s['slot']}": s for s in slots()}, data() / "specs", install_plan, a.dry_run)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--all", action="store_true"); p.set_defaults(fn=cmd_list)
    for name, fn in (("file", cmd_file), ("fetch", cmd_fetch), ("fit", cmd_fit), ("spec", cmd_spec)):
        p = sub.add_parser(name)
        p.add_argument("--round", type=int, required=True)
        p.add_argument("slots", nargs="*")
        p.set_defaults(fn=fn)
        if name == "file":
            p.add_argument("--fix"); p.add_argument("--from-run", help="refile this run's REGENs"); p.add_argument("--dry-run", action="store_true")
            p.add_argument("--cap", type=int, default=None, help="file only the first N")
            p.add_argument("--priority", type=int, default=35, help="lower is drawn sooner (heads are 30)")
    p = sub.add_parser("judge"); p.add_argument("--run-id", required=True); p.add_argument("slots", nargs="+")
    p.set_defaults(fn=cmd_judge)
    p = sub.add_parser("install"); p.add_argument("--dry-run", action="store_true"); p.add_argument("runs", nargs="+")
    p.set_defaults(fn=cmd_install)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
