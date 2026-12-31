#!/usr/bin/env python3
"""art_finish.py: a render as the image tool made it becomes the picture that a job asked for.

The Codex agent did this work itself until 2026-12-25: three to five more turns for each picture, each one reading the whole
context again. A program does the same steps in under a second. It never draws: it clears invisible dust, scales, places, and
takes the hue out of a picture that the game tints. Page: design/specs/2026-12-25-art-drawn-together/boundary.md.

    art_finish.py RENDER JOB.json OUT.png       finish one render by hand; prints what it did
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

DUST = 8            # alpha at or under this shows nowhere; one render in two is covered with it (measured 2026-12-25)
SOLID = 24          # the subject's box is measured on alpha above this: a faint fringe must not shrink the subject
FOG = 0.05          # share of the canvas edge under a faint grey fog; 193 good renders of 198 read 0.014 or less, 5 foggy ones 0.09 up
FILL = 0.94         # the subject's longer side on the canvas: the prompt asks for a margin of three percent on every side

_EDGES = re.compile(r"\b(?:enters?|comes in|leaves?) (?:[\w ]{0,30} )?at the (?:left|right|top|bottom) edge|"
                    r"from the (?:left|right|top|bottom) edge\b[^.]{0,60}\bto the \w+ edge|"
                    r"from the (?:top|bottom) to the (?:top|bottom) of the picture|touch\w* the edges", re.I)
_STRIP = re.compile(r"\bstrip that runs from the left edge\b[^.]{0,60}\bto the right edge", re.I)
_HALF = re.compile(r"\bfills? about the middle half of (?:it|the canvas)\b", re.I)
_GREY = re.compile(r"\b(?:neutral|pure|only) gr[ae]y ?scale\b|\bgr[ae]y ?scale (?:values )?only\b", re.I)

_KEY = re.compile(r"\bmagenta\b|#[0-9a-f]{6}\b", re.I)    # a grey picture on a key colour: a later step cuts it by that hue

_SAME_VIEW = re.compile(r"\bview is unchanged\b|\bsame parts, colours, camera and size\b|\bkeep the same object\b|\bat exactly the same place\b", re.I)
SNAP = 0.25         # a turned view this near to its master's height gets that height; further off, the turn itself made it


def same_view(job: dict) -> bool:
    """The job changes the picture that is attached to it, and does not turn it or only follow it."""
    return common.new_outline(job) or bool(job.get("reference") or job.get("derive_from")) and bool(_SAME_VIEW.search(job["prompt"]))


def rule(job: dict) -> str:
    """How the subject is placed: a job says it itself in `finish`, else its own words decide.

    frame   the whole render on the whole canvas: a ground texture, a picture that meets its edges, a change of a picture, a
            sheet of parts (each part stays in its own place on the sheet: a tool cuts it out there)
    strip   the subject meets the left and the right edge, so that copies side by side join
    turned  another view of an attached picture: as tall as it stands there, and centred from side to side
    half    the subject's longer side is half the canvas: a head of the game's head layer
    fit     the subject is centred and fills the canvas up to the margin: every other object alone"""
    if job.get("finish"):
        return job["finish"]
    if common.is_sheet(job):
        return "frame"
    words = "%s %s" % (job["prompt"], job.get("style_notes") or "")
    if (job.get("background") or "transparent") != "transparent" or re.search(r"\bseamless\b", words, re.I):
        return "frame"
    if _STRIP.search(words):
        return "strip"
    if _EDGES.search(words):
        return "frame"
    if job.get("reference") or job.get("derive_from"):
        return "frame" if same_view(job) or _KEY.search(job["prompt"]) else "turned"
    return "half" if _HALF.search(words) else "fit"


def finish(render: Path, job: dict, out: Path, master: Path | None = None) -> dict:
    """Write the finished picture of `job` at `out` -> what was done, for the job's record. `master`: the attached picture."""
    from PIL import Image
    how, (tw, th) = rule(job), (job["canvas"]["width"], job["canvas"]["height"])
    clear = (job.get("background") or "transparent") == "transparent"
    with Image.open(render) as im:
        im = im.convert("RGBA" if clear else "RGB")
    done = {"rule": how, "render": "%dx%d" % im.size}
    box = None
    if clear:
        a = im.getchannel("A")
        im.putalpha(a.point([0 if v <= DUST else v for v in range(256)]))
        box = _solid(a)
        if box is None:
            raise ValueError("the render is empty: no pixel of it shows")
        if how in ("fit", "half", "turned") and all(a.getpixel(c) > SOLID for c in
                                                    ((0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1))):
            raise ValueError("the render has a solid ground where the job asked for a transparent one")
        if _wants_margin(job) and how != "strip" and _foggy(a):
            raise ValueError("a grey fog stands round the subject of the render, out to the edge of the canvas")
    tall = _master_height(master) if how == "turned" and master else None
    if tall and abs((box[3] - box[1]) / im.height / tall - 1) <= SNAP:
        done["height"] = round(tall, 3)
        s = min(tall * th / (box[3] - box[1]), FILL * tw / (box[2] - box[0]))
        pic = _put(im, box, tw, th, s)
    elif box is None or how in ("frame", "turned"):
        pic = _frame(im, box, tw, th, margin=box is not None and _wants_margin(job) and not common.is_sheet(job))
    elif how == "strip":
        pic = im.resize((tw, th), Image.Resampling.LANCZOS, box=_strip_ends(im, box))
    else:
        pic = _place(im, box, tw, th, 0.5 if how == "half" else FILL)
    if _GREY.search("%s %s" % (job["prompt"], job.get("style_notes") or "")) and not _KEY.search(job["prompt"]):
        grey = pic.convert("L")
        pic = Image.merge("RGBA", (grey, grey, grey, pic.getchannel("A"))) if clear else grey.convert("RGB")
        done["greyscale"] = True
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(".%s.part.png" % out.stem)
    pic.save(part)
    part.replace(out)
    return done


def _solid(alpha):
    return alpha.point([255 if v > SOLID else 0 for v in range(256)]).getbbox()


def _foggy(alpha) -> bool:
    """The image tool left part of the ground it was to clear. A subject at the edge is solid there; a cloud has no solid part."""
    w, h = alpha.size
    edge = [0] * 256
    for strip in ((0, 0, w, 1), (0, h - 1, w, h), (0, 0, 1, h), (w - 1, 0, w, h)):
        edge = [n + m for n, m in zip(edge, alpha.crop(strip).histogram())]
    return (sum(edge[DUST + 1:]) >= FOG * sum(edge) and not sum(edge[200:])
            and sum(alpha.histogram()[251:]) >= 0.03 * w * h)


def _master_height(master: Path) -> float | None:
    """How much of its canvas the subject of the master fills from top to bottom."""
    from PIL import Image
    with Image.open(master) as m:
        box = _solid(m.convert("RGBA").getchannel("A"))
        return (box[3] - box[1]) / m.height if box else None


def _strip_ends(im, box):
    """The part of the render where the strip has its whole width: its feathered ends would leave a gap at each join."""
    a = im.getchannel("A").point([1 if v > 127 else 0 for v in range(256)])
    thick = [a.crop((x, 0, x + 1, im.height)).histogram()[1] for x in range(im.width)]
    need = 0.85 * sorted(t for t in thick if t)[sum(1 for t in thick if t) // 2] if any(thick) else 0
    full = [x for x, t in enumerate(thick) if t >= need] or [box[0], box[2] - 1]
    return full[0], 0, full[-1] + 1, im.height


def _wants_margin(job: dict) -> bool:
    words = "%s %s" % (job["prompt"], job.get("style_notes") or "")
    return not (_EDGES.search(words) or re.search(r"\bseamless\b", words, re.I) or _KEY.search(job["prompt"]))


def _frame(im, box, tw, th, margin):
    """The whole render on the whole canvas. A subject that would stand in the margin is made smaller, about its own centre."""
    from PIL import Image
    s = max(tw / im.width, th / im.height)          # another shape of render is cut at two edges, never squashed
    if abs(tw / im.width - th / im.height) * im.width / tw < 0.02:
        whole = (0, 0, im.width, im.height)
    else:
        w, h = tw / s, th / s
        whole = ((im.width - w) / 2, (im.height - h) / 2, (im.width + w) / 2, (im.height + h) / 2)
    if margin:
        room = min(FILL * tw / ((box[2] - box[0]) * s), FILL * th / ((box[3] - box[1]) * s))
        if room < 1:
            s2 = min(s * room, 1.0)
            hw, hh = (box[2] - box[0]) * s2 / 2, (box[3] - box[1]) * s2 / 2
            mx, my = (1 - FILL) * tw / 2, (1 - FILL) * th / 2
            cx = min(max(((box[0] + box[2]) / 2 - whole[0]) * s, mx + hw), tw - mx - hw)
            cy = min(max(((box[1] + box[3]) / 2 - whole[1]) * s, my + hh), th - my - hh)
            return _put(im, box, tw, th, s2, (cx, cy))
    return im.resize((tw, th), Image.Resampling.LANCZOS, box=whole)


def _place(im, box, tw, th, share):
    """The subject centred, its longer side (of the canvas) at `share`; a render is never enlarged."""
    return _put(im, box, tw, th, min(share * tw / (box[2] - box[0]), share * th / (box[3] - box[1]), 1.0))


def _put(im, box, tw, th, s, at=None):
    """The render at scale `s`, the middle of its subject on `at` (default: the middle of the canvas)."""
    from PIL import Image
    cx, cy = at or (tw / 2, th / 2)
    small = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.Resampling.LANCZOS)
    pic = Image.new("RGBA", (tw, th))
    pic.paste(small, (round(cx - (box[0] + box[2]) / 2 * s), round(cy - (box[1] + box[3]) / 2 * s)))
    return pic


if __name__ == "__main__":
    print(json.dumps(finish(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]))))
