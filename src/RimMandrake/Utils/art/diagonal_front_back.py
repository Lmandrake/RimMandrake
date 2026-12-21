#!/usr/bin/env python3
"""diagonal_front_back.py: redraw the front (south) and back (north) of an animal that does not lend itself to a
head-on view, from its kept side (east) view, with the body turned a little diagonal and seen from above.

The owner, 2026-12-02: "If the animal doesn't lend itself to look at head-on, turning it a little diagonal helps."
Such an animal has a long body that a head-on view shrinks to its cross-section: a fish, an eel, a serpent, a long low
walker. Vizhik, Murrin, Vhakk and Heemin each failed three judged rounds head-on on 2026-12-01. Each got a passing-size
pair on 2026-12-02 with this method (lesson 20261202T222200Z-BENCH-front-back-redraw-that-must-match):

1. guides: turn the kept side picture itself into a LAYOUT GUIDE for each view. A side picture drawn on a slant is
   levelled along its long axis first, so both guides have one steepness. South turns the head down toward the
   viewer (clockwise); north turns the head up and away (counter-clockwise). A long low animal takes a shallow angle
   (12-22 deg) because the facing-scale lint's elevation band caps a steep diagonal at a small area (Vhakk).
2. draw: one image-model edit per view, given [kept side, guide]: match the side picture's design, keep the guide's
   position, diagonal and size, show the face (south) or the rear with no face (north), never a head-on cross-section.
3. fit: crop each drawing to its body and place it on the kept side's canvas, bottom on the side view's bottom row,
   at the LARGEST scale that facing_scale_lint.truth() passes with the kept side.

Nothing is installed. The art judge (art_eval) decides each pair; the owner's pick decides any kept picture.

    diagonal_front_back.py guides --east E.png --out DIR [--deg N]
    diagonal_front_back.py prompt --facing south|north --name NAME --design "<what the side view shows>" [--low]
    diagonal_front_back.py draw   --east E.png --out DIR --name NAME --design "..." [--facing south|north] [--deg N]
                                  [--low] [--extra "..."] [--round r1]
    diagonal_front_back.py fit    --east E.png --south S.png --north N.png --out DIR [--plan PLAN] [--prefix P]

`draw` writes DIR/guide_<f>.png, DIR/<round>/raw_<f>.png and DIR/<round>/draw_<f>.json. `fit` writes
DIR/<prefix>_south.png, DIR/<prefix>_north.png and DIR/fit.json, and exits 0 when the lint passes, 1 when no scale
passes. --plan is a facing_body_plan plan (quadruped, lowslung, fish, serpent, ...); without it the lint judges
plan-free.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

GUIDE_PX = 1024
LONG_LOW_ASPECT = 3.0   # side silhouette length / height at or above which the default angle is the shallow one
DEG_STEEP, DEG_SHALLOW = 30, 18
ALPHA_SOLID = 128
HAZE = 24               # an image model leaves faint alpha haze; below this the pixel is clear


def _values(band: Image.Image):
    """The pixel values of one band (Pillow 12 deprecates getdata; get_flattened_data replaces it)."""
    return band.get_flattened_data() if hasattr(band, "get_flattened_data") else band.getdata()


def solid_box(im: Image.Image):
    return im.getchannel("A").point(lambda a: 255 if a >= ALPHA_SOLID else 0).getbbox()


ELONGATED = 1.5        # principal-axis variance ratio under which a body has no clear axis and is not levelled


def axis_deg(im: Image.Image) -> float:
    """The visual angle of the solid silhouette's long axis, degrees counter-clockwise from level (head right), or 0.0
    for a body with no clear long axis. A side picture drawn on a slant (Iliss) reads about +35."""
    import math
    a = im.convert("RGBA").getchannel("A")
    w = a.width
    pts = [(i % w, i // w) for i, v in enumerate(_values(a)) if v >= ALPHA_SOLID]
    if len(pts) < 3:
        return 0.0
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts) / n
    syy = sum((p[1] - my) ** 2 for p in pts) / n
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts) / n
    tr, det = sxx + syy, sxx * syy - sxy * sxy
    disc = math.sqrt(max(0.0, tr * tr / 4 - det))
    l1, l2 = tr / 2 + disc, tr / 2 - disc
    if l2 <= 0 or l1 / l2 < ELONGATED ** 2:
        return 0.0
    ang = 0.5 * math.degrees(math.atan2(2 * sxy, sxx - syy))   # image coordinates, y down
    return round(-ang, 1)                                     # visual: counter-clockwise positive


def level(im: Image.Image) -> Image.Image:
    """The side picture turned so its long axis is level; the cropped solid body."""
    im = im.convert("RGBA")
    d = axis_deg(im)
    if d:
        im = im.rotate(-d, resample=Image.BICUBIC, expand=True)
    return im.crop(solid_box(im))


def side_aspect(east: Path) -> float:
    """Length / height of the kept side view's solid silhouette, measured along its long axis."""
    b = level(Image.open(east))
    return b.width / max(1, b.height)


def default_deg(east: Path) -> int:
    return DEG_SHALLOW if side_aspect(east) >= LONG_LOW_ASPECT else DEG_STEEP


def guide(east: Path, facing: str, deg: int, size: int = GUIDE_PX) -> Image.Image:
    """The kept side picture turned into the layout of one view. East's head points right. South: the head swings
    DOWN-right toward the viewer (clockwise, PIL's negative angle). North: the head swings UP-right, away."""
    body = level(Image.open(east).convert("RGBA").resize((size, size), Image.LANCZOS))
    r = body.rotate(-deg if facing == "south" else deg, resample=Image.BICUBIC, expand=True)
    r = r.crop(solid_box(r))
    s = min(1.0, (size * 0.94) / max(r.size))
    if s < 1:
        r = r.resize((max(1, int(r.width * s)), max(1, int(r.height * s))), Image.LANCZOS)
    cv = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cv.alpha_composite(r, ((size - r.width) // 2, (size - r.height) // 2))
    return cv


def guides(east: Path, out: Path, deg: int | None = None) -> dict:
    deg = deg if deg is not None else default_deg(east)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for f in ("south", "north"):
        paths[f] = out / f"guide_{f}.png"
        guide(east, f, deg).save(paths[f])
    return {"deg": deg, "side_aspect": round(side_aspect(east), 2), "guides": {k: str(v) for k, v in paths.items()}}


PROMPT = {
    "south": (
        "Image 1 is the kept SIDE view of the {name}: it is the design reference. {design} Match its palette, painted "
        "texture and soft edges. Image 2 is a LAYOUT GUIDE: the same animal turned to lie {slant} across the frame, "
        "head at the lower right. Draw a NEW game sprite of this same individual seen by a {camera} camera ABOVE and "
        "IN FRONT of it, so we look down onto its back and toward its face. Keep the position, the diagonal and the "
        "overall size of image 2. The head is at the lower right, closest to the viewer, with its face turned toward "
        "us: both eyes are visible on the top-front of the head. The whole length of the body is visible from above, "
        "receding diagonally to the upper left, with the tail end at the upper left. Do NOT draw a head-on "
        "cross-section: the full body length must show, as long as in image 2.{extra} One animal only, no water, no "
        "ground, no shadow, no text, on a genuinely transparent background."),
    "north": (
        "Image 1 is the kept SIDE view of the {name}: it is the design reference. {design} Match its palette, painted "
        "texture and soft edges. Image 2 is a LAYOUT GUIDE: the same animal turned to lie {slant} across the frame, "
        "tail end at the lower left and head at the upper right. Draw a NEW game sprite of this same individual seen "
        "by a {camera} camera ABOVE and BEHIND it, moving AWAY from the viewer. Keep the position, the diagonal and "
        "the overall size of image 2. The tail end is at the lower left, closest to the viewer. The back fills the "
        "diagonal, seen from above. The head is at the upper right, farthest away, pointing away from us: we see only "
        "the top and back of the head. NO eye, NO face and NO mouth is visible from this rear angle. Do NOT draw a "
        "tail-on cross-section: the full body length must show, as long as in image 2.{extra} One animal only, no "
        "water, no ground, no shadow, no text, on a genuinely transparent background."),
}
LOW_EXTRA = (" The animal is long and low: keep it as wide across the frame and as low as image 2, at the same shallow "
             "angle; do not tilt it steeper, and do not let the body narrow or shrink toward the viewer.")


def prompt(facing: str, name: str, design: str, low: bool = False, extra: str = "") -> str:
    slant = "at a SHALLOW diagonal, almost level," if low else "diagonally"
    camera = "LOW three-quarter camera, only slightly raised," if low else "raised three-quarter"
    more = (LOW_EXTRA if low else "") + ((" " + extra.strip()) if extra.strip() else "")
    return PROMPT[facing].format(name=name, design=design.strip(), slant=slant, camera=camera, extra=more)


def _art_model():
    """The model of every Codex picture: the control store's role codex-art (rimflow/codex_art_model.py)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rimflow"))
    import codex_art_model
    return codex_art_model.art_model()


def draw(east: Path, out: Path, name: str, design: str, facings=("south", "north"), deg: int | None = None,
         low: bool | None = None, extra: str = "", rnd: str = "r1", runner=subprocess.run) -> dict:
    """One image-model edit per facing, [kept side, guide] -> out/<rnd>/raw_<f>.png. `runner` is the subprocess call
    (a test passes a fake)."""
    import art_job_name
    import image_skills
    g = guides(east, out, deg)
    low = (g["deg"] <= DEG_SHALLOW) if low is None else low
    rdir = out / rnd
    rdir.mkdir(parents=True, exist_ok=True)
    res = {"guides": g, "low": low, "views": {}}
    for f in facings:
        p = prompt(f, name, design, low, extra)
        raw = rdir / f"raw_{f}.png"
        job = art_job_name.art_job_name(art_job_name.plain_thing_name(name), size_or_view=f"diagonal {f}", job_id=rnd)
        cmd = [sys.executable, str(image_skills.CODEX_IMAGE), "edit", "--image", str(east), "--image",
               g["guides"][f], "--prompt", p, "--out", str(raw), "--force", "--job-name", job,
               "--model", _art_model()]
        # budget: danger=a hung image call holds the run; codex_image's own --timeout (default 2100 s, >= 10x the
        # slowest 210 s measured sprite) is the guard, and this outer bound only adds a margin over it
        r = runner(cmd, capture_output=True, text=True, timeout=2400)
        rec = {"facing": f, "raw": str(raw), "ok": r.returncode == 0 and raw.is_file(), "rc": r.returncode,
               "prompt": p, "err": (r.stderr or "")[-400:] if r.returncode else ""}
        (rdir / f"draw_{f}.json").write_text(json.dumps(rec, indent=1))
        res["views"][f] = rec
    return res


def alpha_clean(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    im.putalpha(im.getchannel("A").point(lambda v: 0 if v < HAZE else v))
    return im


def opaque_area(im: Image.Image) -> int:
    return sum(1 for v in _values(im.getchannel("A")) if v >= ALPHA_SOLID)


def place(body: Image.Image, scale: float, east_box, canvas) -> Image.Image:
    """Scale `body` (cropped RGBA), bottom on east's bottom row, centred on east's centre column, inside the canvas."""
    W, H = canvas
    w, h = max(1, round(body.width * scale)), max(1, round(body.height * scale))
    b = body.resize((w, h), Image.LANCZOS)
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, _y0, x1, y1 = east_box
    left = round((x0 + x1) / 2 - w / 2)
    left = min(max(left, 0), W - w) if w <= W else 0
    cv.alpha_composite(b, (left, max(y1 - h, 0)))
    return cv


def fit(east: Path, south: Path, north: Path, out: Path, plan: str | None = None, prefix: str | None = None,
        truth=None) -> dict:
    """Place both drawings at the largest scale pair that facing_scale_lint.truth passes with the kept east.
    -> the record written to out/fit.json; verdict 'ok' or 'NO_SCALE_PASSES'. `truth` is the lint (a test fakes it)."""
    if truth is None:
        import facing_scale_lint as L
        truth = L.truth
    out.mkdir(parents=True, exist_ok=True)
    prefix = prefix or east.stem.rsplit("_", 1)[0]
    e = Image.open(east).convert("RGBA")
    ebox, earea = solid_box(e), opaque_area(e)
    bodies = {}
    for f, p in (("south", south), ("north", north)):
        im = alpha_clean(Image.open(p))
        bodies[f] = im.crop(solid_box(im))
    # a body flush with row 0 is refused by the art judge as cut off (Iliss 55 deg), so leave the side margin on top too
    max_height = min(e.height * 0.977, ebox[3] - max(1, round(e.height * 0.012)))
    base = {f: min(e.width * 0.977 / b.width, max_height / b.height) for f, b in bodies.items()}
    steps = [x / 100 for x in range(100, 29, -2)]
    best = None
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        for ks in steps:
            south_im = place(bodies["south"], base["south"] * ks, ebox, e.size)
            if best is not None and opaque_area(south_im) / max(1, earea) <= best[0]:
                break   # south only shrinks from here, so no later pair beats the best one's smaller area
            for kn in steps:
                ims = {"south": south_im, "north": place(bodies["north"], base["north"] * kn, ebox, e.size)}
                files = {"east": str(east)}
                for f, im in ims.items():
                    files[f] = str(tdir / f"{prefix}_{f}.png")
                    im.save(files[f])
                if truth(files, "elevation", plan)["verdict"] == "ok":
                    areas = {f: opaque_area(ims[f]) / max(1, earea) for f in ims}
                    if best is None or min(areas.values()) > best[0]:
                        best = (min(areas.values()), ks, kn, areas)
                    break   # the largest north scale that passes with this south scale; a smaller one only loses area
    if not best:
        rec = {"verdict": "NO_SCALE_PASSES", "east": str(east)}
        (out / "fit.json").write_text(json.dumps(rec, indent=1))
        return rec
    _, ks, kn, areas = best
    files = {"east": str(east)}
    for f, k in (("south", ks), ("north", kn)):
        files[f] = str(out / f"{prefix}_{f}.png")
        place(bodies[f], base[f] * k, ebox, e.size).save(files[f])
    r = truth(files, "elevation", plan)
    rec = {"verdict": r["verdict"], "severity": r.get("severity"), "plan": plan,
           "area_of_side": {k: round(v, 2) for k, v in areas.items()}, "scale": {"south": ks, "north": kn},
           "files": files}
    (out / "fit.json").write_text(json.dumps(rec, indent=1))
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("guides")
    g.add_argument("--east", required=True, type=Path)
    g.add_argument("--out", required=True, type=Path)
    g.add_argument("--deg", type=int)
    p = sub.add_parser("prompt")
    p.add_argument("--facing", required=True, choices=("south", "north"))
    p.add_argument("--name", required=True)
    p.add_argument("--design", required=True, help="what the kept side view shows: its body, parts and colours")
    p.add_argument("--low", action="store_true", help="a long low animal: shallow diagonal, low camera")
    p.add_argument("--extra", default="")
    d = sub.add_parser("draw")
    d.add_argument("--east", required=True, type=Path)
    d.add_argument("--out", required=True, type=Path)
    d.add_argument("--name", required=True)
    d.add_argument("--design", required=True)
    d.add_argument("--facing", choices=("south", "north"), action="append")
    d.add_argument("--deg", type=int)
    d.add_argument("--low", action="store_true", default=None)
    d.add_argument("--extra", default="")
    d.add_argument("--round", dest="rnd", default="r1")
    f = sub.add_parser("fit")
    f.add_argument("--east", required=True, type=Path)
    f.add_argument("--south", required=True, type=Path)
    f.add_argument("--north", required=True, type=Path)
    f.add_argument("--out", required=True, type=Path)
    f.add_argument("--plan")
    f.add_argument("--prefix")
    a = ap.parse_args(argv)
    if a.cmd == "guides":
        print(json.dumps(guides(a.east, a.out, a.deg)))
    elif a.cmd == "prompt":
        print(prompt(a.facing, a.name, a.design, a.low, a.extra))
    elif a.cmd == "draw":
        res = draw(a.east, a.out, a.name, a.design, tuple(a.facing or ("south", "north")), a.deg, a.low, a.extra, a.rnd)
        for f, v in res["views"].items():
            print(f"{'OK' if v['ok'] else 'FAIL'} {f} -> {v['raw']}" + (f" rc={v['rc']} {v['err'][-200:]}" if not v["ok"] else ""))
        return 0 if all(v["ok"] for v in res["views"].values()) else 1
    elif a.cmd == "fit":
        rec = fit(a.east, a.south, a.north, a.out, a.plan, a.prefix)
        print(json.dumps(rec))
        return 0 if rec["verdict"] == "ok" else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
