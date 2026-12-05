#!/usr/bin/env python3
"""selftest_deeps_eye_repaint — the brilliant-cut crystal eyes of RM_Gembug sit on each coat's real eyes and leave
no animal eye behind (item RIMMANDRAKE_INSTALL_GEMBUG_MEGAPLEURA_EYES_AFTER_HIS_PICK, 2026-12-04).

Why: the owner picked the brilliant cut for the Blue coat ("Brilliant cut is awesome") after he refused gem eyes that
kept pupils ("Gem bug cannot look like carbon based life. No normal eyes even if strangely arranged. Visual crystals
please."). The Green, Red and Yellow coats are drawn differently from the Blue one (other canvas sizes, other heads),
so each coat has its own eye sites. A site list that misses an eye leaves a pupil; a site off the eye paints a gem on
the shell.

Checks, for each of Green, Red and Yellow, south and east, on the source picture the recipe paints from:
  (1) the source sha is the one the recipe names, read from the art store;
  (2) the coat's eye detector finds at least one eye in the head box, every detected eye pixel lies inside a site
      ellipse, and every site holds a detected eye pixel (the sites match the picture, one to one);
  (3) after the brilliant paint: alpha is unchanged, the detector finds no eye pixel in the head box, the core of
      each crystal is pale (mean luminance over 140), its darkest core pixel is not a pupil (luminance over 90), the
      core's tint fits the coat (dominant channel), and no pixel far from every site changed;
  (4) north has no sites and is returned unchanged;
  (5) Blue still renders byte for byte the pictures that he picked (south f0c239b6e4c1, east b421c05a1baa) from its
      own source shas, so the coat work did not move his pick.
  (6) the Blue phone sheet's "ships now" column shows the installed texture on both facings.
The art store is outside the repo: when it cannot be read the test prints the unmeasured phrase, never a pass.
"""
from __future__ import annotations

import hashlib
import io
import math
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

UNMEASURED = "UNMEASURED, not a pass or a fail"
COATS = ("Green", "Red", "Yellow")
# the box around the eyes of each facing, where the eye detector looks (canvas pixels of that coat's picture); Red's
# box starts below the shell's lip, whose red edge over the dark underside would read as a glint
HEAD_BOX = {("Green", "south"): (98, 134, 158, 156), ("Green", "east"): (214, 136, 242, 158),
            ("Red", "south"): (108, 160, 148, 170), ("Red", "east"): (198, 161, 222, 170),
            ("Yellow", "south"): (220, 288, 292, 314), ("Yellow", "east"): (384, 278, 410, 306)}
BLUE_PICKED = {"south": "f0c239b6e4c1", "east": "b421c05a1baa"}


def lum(a):
    return 0.3 * a[..., 0] + 0.59 * a[..., 1] + 0.11 * a[..., 2]


def boxmean(x, k):
    p = k // 2
    c = np.pad(np.pad(x, p, mode="edge").cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    H, W = x.shape
    return (c[k:k + H, k:k + W] - c[0:H, k:k + W] - c[k:k + H, 0:W] + c[0:H, 0:W]) / (k * k)


def eye_pixels(coat, a):
    """The tell-tale pixels of an animal eye on each coat's own drawing."""
    L, solid = lum(a), a[..., 3] > 200
    if coat == "Yellow":   # a black pupil
        return (L < 60) & solid
    if coat == "Red":      # a red glint, brighter than its neighbours, in the dark under the shell, inside the body
        m = boxmean(L, 7)
        inside = boxmean(solid.astype(float), 7) > 0.99
        return ((a[..., 0] - a[..., 1]) > 40) & (L > 35) & (L - m > 15) & (m < 42) & inside
    # Green: a bright catch-light inside a dark socket
    return (L > 120) & (boxmean((L < 80).astype(float), 7) > 0.45) & solid


def in_ellipse(shape, site, k=1.0):
    cx, cy, rx, ry, ang = site
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    a = math.radians(ang)
    dx, dy = xx - cx, yy - cy
    u = dx * math.cos(a) + dy * math.sin(a)
    v = -dx * math.sin(a) + dy * math.cos(a)
    return (u / (rx * k)) ** 2 + (v / (ry * k)) ** 2 <= 1.0


def boxmask(shape, box):
    m = np.zeros(shape, bool)
    x0, y0, x1, y1 = box
    m[y0:y1, x0:x1] = True
    return m



def blue_phone_baseline(repaint):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        stem = "gembug_brilliant"
        # Use the live textures as a reference column with the same crop and scale as column A.
        for facing in ("south", "east"):
            shutil.copyfile(f"{repaint.GEMBUG}_{facing}.png", out / f"{stem}_{facing}.png")
        sheet = repaint.heads_image("RM_Gembug", [stem], out, out / "heads.png")
        with Image.open(sheet) as im:
            # Compare only the picture rows below the column labels.
            gap, header = 10, 64
            width = (im.width - gap) // 2
            baseline = im.crop((0, header, width, im.height))
            live = im.crop((width + gap, header, im.width, im.height))
            return np.array_equal(np.asarray(baseline), np.asarray(live))


def main() -> int:
    import deeps_eye_repaint as R
    import artledger as A
    fails: list[str] = []
    if not A.store_dir().is_dir():
        print(f"art store unreadable (no folder {A.store_dir()}): {UNMEASURED}")
        return 0

    for coat in COATS:
        for facing in ("south", "east", "north"):
            tag = f"{coat} {facing}"
            sites = R.GEM_SITES.get(coat, {}).get(facing)
            if sites is None:
                fails.append(f"{tag}: no site list in GEM_SITES")
                continue
            try:
                src = R.gem_source(coat, facing)
            except Exception as e:  # noqa: BLE001 — the reason is the finding
                fails.append(f"{tag}: source picture unreadable: {e}")
                continue
            a = np.array(src.convert("RGBA")).astype(float)
            if facing == "north":
                if sites:
                    fails.append(f"{tag}: north has no eyes, yet sites {sites}")
                out = R.gem_paint(src, facing, "brilliant", coat=coat)
                if not np.array_equal(np.array(out), np.array(src.convert("RGBA"))):
                    fails.append(f"{tag}: north changed")
                continue
            if not sites:
                fails.append(f"{tag}: no eye sites")
                continue
            head = boxmask(a.shape[:2], HEAD_BOX[(coat, facing)])
            eyes = eye_pixels(coat, a) & head
            union = np.zeros(a.shape[:2], bool)
            for s in sites:
                e = in_ellipse(a.shape[:2], s)
                union |= e
                if not (eyes & e).any():
                    fails.append(f"{tag}: site {s} holds no eye pixel of the picture")
            if not eyes.any():
                fails.append(f"{tag}: the detector finds no eye in the head box (instrument blind)")
            stray = eyes & ~union
            if stray.any():
                ys, xs = np.nonzero(stray)
                fails.append(f"{tag}: {len(ys)} eye pixel(s) outside every site, e.g. x={xs[0]} y={ys[0]}")

            out = np.array(R.gem_paint(src, facing, "brilliant", coat=coat)).astype(float)
            if not np.array_equal(out[..., 3], a[..., 3]):
                fails.append(f"{tag}: alpha changed")
            left = eye_pixels(coat, out) & head
            if left.any():
                ys, xs = np.nonzero(left)
                fails.append(f"{tag}: {len(ys)} eye pixel(s) survive the paint, e.g. x={xs[0]} y={ys[0]}")
            near = np.zeros(a.shape[:2], bool)
            for s in sites:
                cx, cy, rx, ry, ang = s
                near |= in_ellipse(a.shape[:2], (cx, cy, rx * 1.6 + 12, ry * 1.6 + 12, ang))
            moved = (np.abs(out[..., :3] - a[..., :3]).max(2) > 0) & ~near
            if moved.any():
                fails.append(f"{tag}: {int(moved.sum())} pixel(s) changed far from every eye")
            for s in sites:
                core = in_ellipse(a.shape[:2], s, 0.5)
                if not core.any():
                    core = in_ellipse(a.shape[:2], s, 0.8)
                rgb = out[..., :3][core]
                L = lum(rgb)
                r, g, b = rgb.mean(0)
                fit = {"Green": g > r and g > b, "Red": r > g and r > b, "Yellow": r > b + 30 and g > b + 30}[coat]
                if L.mean() <= 140:
                    fails.append(f"{tag}: crystal at {s[:2]} not pale (core mean luminance {L.mean():.0f})")
                if L.min() <= 90:
                    fails.append(f"{tag}: crystal at {s[:2]} keeps a dark core pixel (luminance {L.min():.0f})")
                if not fit:
                    fails.append(f"{tag}: crystal at {s[:2]} tint {r:.0f},{g:.0f},{b:.0f} does not fit the coat")

    for facing, want in BLUE_PICKED.items():
        try:
            im = R.gem_paint(R.gem_source("Blue", facing), facing, "brilliant", coat="Blue")
        except Exception as e:  # noqa: BLE001
            fails.append(f"Blue {facing}: render failed: {e}")
            continue
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        got = hashlib.sha256(buf.getvalue()).hexdigest()[:12]
        if got != want:
            fails.append(f"Blue {facing}: renders {got}, his pick is {want}")

    if not blue_phone_baseline(R):
        fails.append('Blue phone sheet: "ships now" differs from the live textures')

    for f in fails:
        print("FAIL", f)
    if fails:
        return 1
    print("PASS deeps_eye_repaint: Green, Red and Yellow eye sites match their pictures and paint out every eye; "
          "Blue renders his pick byte for byte and shows the live textures in column A")
    return 0


if __name__ == "__main__":
    sys.exit(main())
