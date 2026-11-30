#!/usr/bin/env python3
"""Draw the tar refinery at Wrecked, Kludged and Repaired, four facings, each level a repaint of the WHOLE machine.

Item RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY. The method (story.py holds the places and forms):
  - Wrecked <view>  : one Codex $imagegen edit of the pristine picture of that facing (2026-11-29, accepted).
  - Kludged <view>  : one Codex edit of the accepted Wrecked picture of that facing (the wreck, forced back to work).
  - Repaired <view> : one Codex edit of the accepted Kludged picture of that facing (the wrong fixes made whole).
  - every facing but south also gets the accepted SOUTH picture of the same level as image 2, so that each wound, fix
    and patch keeps its look across the facings; image 1 holds the camera and the place of each part.
  No paste-back: the whole surface is the edit's. The fit (scale and shift onto the input's silhouette) only undoes the
  edit's redraw of the whole machine larger or smaller.

    draw4.py prompt <Level> <view>          print the prompt
    draw4.py draw <Level> <view>... [--tag T] [--ref smelter] [--hold pristine|blockout]   draw raw/<Level>_<view>[_T].png (skips one that exists)
    draw4.py accept <Level> <view> [--tag T]                     register onto the input and keep pictures/...
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
NA29 = HERE.parents[1] / "NextArt_2026-11-29"
sys.path.insert(0, str(NA29))
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import story as S  # noqa: E402

# Pictures are read from the seat clone when this clone is slim (the brief: read media there, never write there).
BENCH = Path("/home/mandrake/rm/bench")


def media(rel: Path) -> Path:
    p = C.REPO / rel
    if p.is_file() and p.stat().st_size > 0:
        return p
    q = BENCH / rel
    if q.is_file():
        return q
    raise SystemExit(f"missing picture: {rel} (looked in {C.REPO} and {BENCH})")


OLD_PICS = Path("src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/pictures")
SMELTER = Path("src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter")
RAW, FIN = HERE / "raw", HERE / "pictures"
CANVAS = 1024
PREV = {"Wrecked": "Pristine", "Kludged": "Wrecked", "Repaired": "Kludged"}

FACING = {"south": "seen from its FRONT",
          "east": "turned to face right: the camera sees the machine's LEFT END (the feed tank's end), and its long body "
                  "runs away up the picture",
          "north": "seen from its BACK: its left and right ends are swapped against the front view",
          "west": "turned to face left: the camera sees the machine's RIGHT END (the timber tank frame and chimney end), "
                  "and its long body runs away up the picture"}

LEAD = {
    "Wrecked": "Image 1 is a newly built tar refinery for a RimWorld game, {facing}. Redraw it as the WRECK of this "
               "same machine. Repaint the WHOLE machine: no surface stays clean or as it is in image 1.",
    "Kludged": "Image 1 is the wreck of a tar refinery for a RimWorld game, {facing}. Redraw this same wreck forced back "
               "to life by desperate scavengers with the wrong salvage. Repaint the WHOLE machine.",
    "Repaired": "Image 1 is a tar refinery for a RimWorld game, {facing}, that scavengers forced back to work with "
                "salvage. Redraw this same machine after its resurrection is complete: the leaks, straps and open holes "
                "are gone, and each wrong fix is now a permanent mend that is still plainly wrong. Repaint the WHOLE "
                "machine.",
}

OUTLINE = {
    "Wrecked": "Every part that remains sits in its place from image 1, at the same size. Where a part is gone, the "
               "outline of the machine has a gap; the broken outline is wanted. Nothing reaches past image 1's outline "
               "except the fallen pipe span and the spilled tar on the skid. Every fallen piece lies ON the skid, inside "
               "image 1's outline, never on the ground beside the machine.",
    "Kludged": "Every part keeps its place from image 1, at the same size. The added salvage may stick out a little past "
               "image 1's outline; smoke and steam may rise above it, thin and translucent.",
    "Repaired": "Every part keeps its place from image 1, at the same size. The clumsy bulges may stick out a little past "
                "image 1's outline.",
}

CAM = ("Keep the canvas, the framing and the camera exactly as in image 1: orthographic, about 35 degrees above the "
       "horizon, light from overhead and in front, round tops are ellipses about 0.56 as tall as they are wide. "
       "Painterly-realistic RimWorld mod art, a few bold readable shapes, strong value and colour contrast, no drawn "
       "outline. Real transparent background (alpha channel), no ground, no cast shadow, no text. The state must read "
       "LOUDLY at a glance even when the picture is shown small: make the changes big and bold, not fine detail.")


HOLD = {"pristine": "Image {n} is this machine as it was built, from the same camera, shown ONLY for the size, shape and "
                    "place of each part: every part of your picture keeps exactly the width, height and place it has in "
                    "image {n}; no part grows, the column and the vessels stay as slim as there. Take none of its clean "
                    "paint. ",
        "blockout": "Image {n} is a flat-coloured blockout of this machine from the same camera: it fixes the exact size "
                    "and place of each part. Every part of your picture keeps exactly the width, height and place it has "
                    "in image {n}; no part grows. "}
BLOCKOUT = Path("src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/geometry")


def hold_image(view: str, hold: str) -> Path:
    if hold == "pristine":
        return media(OLD_PICS / f"TarRefinery_Pristine_{view}.png")
    return media(BLOCKOUT / f"blockout_{view}.png")


def prompt(level: str, view: str, ref: str | None = None, hold: str | None = None) -> str:
    items = []
    for s, r in S.visible(view):
        part = "" if r["visible"] == "full" else " (only partly in view from this side)"
        where = f"in the picture {r['words']}"
        if r.get("side"):
            where += ", " + r["side"]
        if r.get("end"):
            where += "; " + r["end"]
        items.append(f"{len(items) + 1}) {s['where']}{part}, {where}: {s[level]}.")
    hid = S.hidden(view)
    if hid:
        items.append("Out of sight from this side, so draw no wound, fix or patch of them here: "
                     + "; ".join(h["where"] for h in hid) + ".")
    img2 = ""
    if view != "south":
        img2 = (f"Image 2 is this same machine at the same {level} level, seen from its front. Copy from image 2 the "
                "look, materials and colours of the machine and of every wound, fix and patch, each on the same part; "
                "take the camera, the view and the place of each part from image 1 only. ")
        if level != "Wrecked":
            img2 += ("Add no part that image 1 lacks, and leave nothing on the ground beside the skid. "
                     "Each fix or patch sits exactly over its wound as image 1 shows that wound from THIS side: where "
                     "image 1 shows a hole, a gap or a wreck, the fix covers it there, and nowhere that image 2 shows it "
                     "from the front. The machine is no bigger than image 1: same width, same height. ")
        if view in ("east", "west"):
            img2 += ("Keep image 1's view: the narrow END view of the machine, its long body running away up the "
                     "picture; never turn it into the long front view of image 2. ")
        if level == "Repaired":
            img2 += ("Nothing of the Kludged state is left: no ratchet straps, no rope, no wire lashings, no hoses, no "
                     "smoke, no steam, no leaks, no drips, no tar pools; each Kludged fix is now a welded, bolted, "
                     "permanent mend of the wrong colour, as in image 2. ")
    elif ref == "smelter":
        img2 = ("Image 2 is a different machine (a smelting furnace from the same game), shown ONLY for how far the "
                "damage goes: rust over everything, black holes through the shell, plates missing. Take nothing of its "
                "shape, camera or layout. ")
    if hold:
        img2 += HOLD[hold].format(n=2 if view == "south" and ref != "smelter" else 3)
    return ("Use $imagegen to edit. " + LEAD[level].format(facing=FACING[view]) + " " + img2 + S.SURFACE[level] + " "
            "Each of these places carries its own big change, in this place on the machine: " + " ".join(items) + " "
            + OUTLINE[level] + " " + CAM)


def input_picture(level: str, view: str) -> Path:
    prev = PREV[level]
    if prev == "Pristine":
        return media(OLD_PICS / f"TarRefinery_Pristine_{view}.png")
    return FIN / f"TarRefinery_{prev}_{view}.png"


def draw_one(level: str, view: str, tag: str = "", ref: str | None = None, hold: str | None = None) -> int:
    RAW.mkdir(exist_ok=True)
    name = f"{level}_{view}" + (f"_{tag}" if tag else "")
    out = RAW / f"{name}.png"
    if out.exists():
        return 0
    imgs = [input_picture(level, view)]
    if view != "south":
        imgs.append(FIN / f"TarRefinery_{level}_south.png")
    elif ref == "smelter":
        imgs.append(media(SMELTER / "Wrecked/AutomatedSmelter_south.png"))
    if hold:
        imgs.append(hold_image(view, hold))
    for i in imgs:
        if not i.is_file():
            raise SystemExit(f"{name}: input missing: {i}")
    p = prompt(level, view, ref, hold)
    (RAW / f"{name}.prompt.txt").write_text(p + "\n\nimages: " + ", ".join(str(i) for i in imgs) + "\n")
    return C.codex_one(out, p, imgs)[1]


def to_canvas(p: Path) -> Image.Image:
    im = Image.open(p).convert("RGBA")
    return im if im.size == (CANVAS, CANVAS) else im.resize((CANVAS, CANVAS), Image.LANCZOS)


def shift_to(ref_alpha: np.ndarray, im: Image.Image, limit: int = 16) -> tuple[Image.Image, tuple[int, int]]:
    """Register by phase correlation of alpha; a shift beyond `limit` px is a changed silhouette, not drift: keep 0."""
    a = np.asarray(im)[..., 3].astype(float) / 255
    b = ref_alpha.astype(float) / 255
    F = np.fft.fft2(b) * np.conj(np.fft.fft2(a))
    r = np.fft.ifft2(F / (np.abs(F) + 1e-9)).real
    dy, dx = np.unravel_index(np.argmax(r), r.shape)
    dy = dy - CANVAS if dy > CANVAS // 2 else dy
    dx = dx - CANVAS if dx > CANVAS // 2 else dx
    if max(abs(dx), abs(dy)) > limit:
        dx = dy = 0
    out = Image.new("RGBA", im.size)
    out.paste(im, (int(dx), int(dy)))
    return out, (int(dx), int(dy))


def scaled(im: Image.Image, k: float) -> Image.Image:
    """`im` scaled by k about the canvas centre, on the same canvas."""
    n = round(CANVAS * k)
    r = im.resize((n, n), Image.LANCZOS)
    out = Image.new("RGBA", (CANVAS, CANVAS))
    off = (CANVAS - n) // 2
    if n >= CANVAS:
        out.paste(r.crop((-off, -off, -off + CANVAS, -off + CANVAS)), (0, 0))
    else:
        out.paste(r, (off, off))
    return out


def _base(alpha: np.ndarray) -> tuple[float, int]:
    """The horizontal centre and the bottom row of the solid machine (alpha > 200: no smoke, no haze)."""
    ys, xs = np.nonzero(alpha > 200)
    return (xs.min() + xs.max()) / 2, int(ys.max())


def moved(im: Image.Image, dx: int, dy: int) -> Image.Image:
    out = Image.new("RGBA", im.size)
    out.paste(im, (int(dx), int(dy)))
    return out


def fit(ref: Image.Image, im: Image.Image) -> tuple[Image.Image, float, tuple[int, int]]:
    """A Codex edit can redraw the machine larger, smaller or higher. Undo that: the scale (0.75..1.25) and shift that
    best lay the edit's silhouette on its input's silhouette (alpha IoU). Per scale two shifts are tried: phase
    correlation, and the bottom-centre of the solid machine laid on the input's."""
    ra = np.asarray(ref)[..., 3]
    rb = ra > 128
    rcx, rby = _base(ra)
    best = (-1.0, 1.0, im, (0, 0))
    for k in np.arange(0.75, 1.2501, 0.01):
        sc = scaled(im, float(k))
        a0 = np.asarray(sc)[..., 3]
        cx, by = _base(a0)
        cands = [shift_to(ra, sc, limit=150)[1], (int(round(rcx - cx)), int(rby - by))]
        for dx, dy in cands:
            c = moved(sc, dx, dy)
            a = np.asarray(c)[..., 3] > 128
            iou = float((a & rb).sum() / max(1, (a | rb).sum()))
            if iou > best[0]:
                best = (iou, float(k), c, (dx, dy))
    return best[2], round(best[1], 2), best[3]


def stats(a: Image.Image, b: Image.Image) -> dict:
    A, B = np.asarray(a).astype(float), np.asarray(b).astype(float)
    ma, mb = A[..., 3] > 128, B[..., 3] > 128
    both = ma & mb
    return {"silhouette_iou": round(float(both.sum() / max(1, (ma | mb).sum())), 3),
            "mean_rgb_change_on_shared_pixels": round(float(np.abs(A[both, :3] - B[both, :3]).mean()), 1),
            "share_of_shared_pixels_changed_over_40": round(float((np.abs(A[both, :3] - B[both, :3]).max(1) > 40).mean()), 3)}


def accept(level: str, view: str, tag: str = "") -> dict:
    FIN.mkdir(exist_ok=True)
    name = f"{level}_{view}" + (f"_{tag}" if tag else "")
    src = Image.open(input_picture(level, view)).convert("RGBA")
    im, k, sh = fit(src, to_canvas(RAW / f"{name}.png"))
    im.save(FIN / f"TarRefinery_{level}_{view}.png")
    pristine = Image.open(media(OLD_PICS / f"TarRefinery_Pristine_{view}.png")).convert("RGBA")
    rec = {"raw": name, "scale": k, "shift": sh, "against_its_input": stats(src, im), "against_pristine": stats(pristine, im)}
    p = HERE / "accepted.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[f"{level}_{view}"] = rec
    p.write_text(json.dumps(d, indent=1) + "\n")
    return rec


def main(argv):
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else ""
    ref = argv[argv.index("--ref") + 1] if "--ref" in argv else None
    hold = argv[argv.index("--hold") + 1] if "--hold" in argv else None
    args = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or not argv[i - 1].startswith("--"))]
    cmd = args[0] if args else ""
    if cmd == "prompt":
        print(prompt(args[1], args[2], ref, hold))
    elif cmd == "draw":
        lvl, views = args[1], args[2:]
        with ThreadPoolExecutor(4) as ex:
            for v, rc in zip(views, ex.map(lambda v: draw_one(lvl, v, tag, ref, hold), views)):
                print(lvl, v, tag, "rc", rc, flush=True)
    elif cmd == "accept":
        print(json.dumps(accept(args[1], args[2], tag), indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
