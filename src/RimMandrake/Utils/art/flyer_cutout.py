#!/usr/bin/env python3
"""flyer_cutout.py - rebuild a flier flip-book so the BODY is pixel-identical in every frame and only the wings move.

FLIER_FRAMES_AUDIT_BODY_NOT_WING_EXTREMES; owner 2026-10-20, by card "Fliers: rebuild all 18 now". Owner, verbatim:
"Their bodies should be kept static while the wings flap. So looking for extreme of the graphic image is not useful
and couples wing motion to body motion incorrectly."

The `flyer_lock` plate recipe, for sets whose frames are separate repaints (body redrawn in a new pose each frame):
ONE master frame per facing is cut into a body PLATE plus wing layers, and every frame is composed from that plate
plus the wing layers turned about their shoulder hinge (cut-out animation). Nothing is generated or repainted; every
pixel comes from the master frame, so identity, palette and canvas are the master's. No alpha bbox is used anywhere.

Config (JSON, one per flip-book set):
  {"set": "Uvak", "folder": "src/.../Textures/swanimals/Uvak", "prefix": "Uvak_Flying_",
   "facings": {"south": {"master": 3, "order": "under",
                          "protect": [[[x, y], ...], ...],      # polygons kept in the plate even inside a wing polygon
                          "wings": [{"poly": [[x, y], ...], "hinge": [x, y], "sign": 1,
                                     "poses": [[deg, scale, sy], ...]}]},   # one pose per frame; sy optional
               "east": {"translate": true}}}                  # frames are one drawing: shift each onto frame 1's body
  A facing may set "wing_src" ({"path", "rev", "pad", "opaque_from"}, as "source"): then each wing layer is that
  layer's pixels inside its polygon (the whole wing, also where the body hides it in the master) and the plate is the
  master inside protect only (recipe 2, a generated wing layer, composed as a cut-out). A wing may carry its own
  "wing_src" (a side view: the near pair's layer over the body, the far pair's under it).
  A wing layer = master pixels inside its polygon and outside every protect polygon. The plate = master minus the
  wing layers. Pose deg > 0 turns the wing counter-clockwise on screen when sign = 1 (clockwise when sign = -1);
  scale shrinks/grows it about the hinge. order "under" draws the plate over the wings, "over" the wings over it;
  a wing may carry its own "order" (side views: far wing under, near wing over). A facing's "wing_specks": N leaves marks of
  fewer than N pixels that lie apart from the wing in the plate. A mark under N pixels apart from the body is then cleared. A wing with "copy": true moves a
  copy of its pixels and leaves the master's wing in the plate (a folded wing hiding a body the static never painted).
  A facing may set "falloff_exclude": [[[x, y], ...], ...] to keep those body parts static in the plate while leaving
  them out of bend()'s falloff distance map (e.g. legs near a lower wing tip that would otherwise shear the tip).
  `poses` may instead be `"cycle": {"amp": A, "bias": B, "scale_amp": S}`: deg_k = B + A*cos(2*pi*k/N + phase), with
  phase 0 for even N (ping-pong: frame N copies frame 2) and pi/(2N) for odd N (every frame distinct).

Verbs:
  build   CONFIG --out DIR [--facing F]    write <prefix><N>_<facing>.png for the configured facings, then check them
  preview CONFIG --out PNG --facing F      master with a 16 px grid, plate (green), wings (red/blue), hinges (yellow)
  check   DIR --prefix P --facing F [--plate PLATE]   body drift (flier_frame_registration) + flyer_lock locked share
  motion  DIR --prefix P [--facings east,north,south]   every facing visibly moves: moved px >= 40% of the east
          facing's (liveliest if no east), silhouette change >= 1% (a faint billow in one facing fails), all counted on
          drawn pixels (alpha > 128) only; a near-blank facing (frame 1 draws < 1% of the canvas) fails

Exit 0 = pass, 1 = a gate failed, 2 = bad input. Never touches src/ Textures: install is `art.py install`.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flier_frame_registration as FR  # noqa: E402
import flyer_lock as FL  # noqa: E402

REPO = HERE.parents[3]
MARGIN = 6
FALLOFF = 0.10        # wing motion fades in over this fraction of the canvas width from the body
SEAM = 2              # px of master kept in the plate across every wing cut
SQUASH_MIN = 0.5      # under this |sy| point sampling skips source rows (flyer_eye_checks.py SQUASH and alias)
DRIFT_PX = 1.0          # target: body drift <= 1 px per facing


def label(mask: np.ndarray, near: np.ndarray):
    """scipy's label, read only by a set that asks for it: the OpenCV venv that also imports this module has no scipy."""
    from scipy.ndimage import label as marks_of
    return marks_of(mask, near)


def poly_mask(shape, polys) -> np.ndarray:
    h, w = shape
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for p in polys or []:
        d.polygon([tuple(map(float, q)) for q in p], fill=255)
    return np.asarray(im) > 0


def cycle_poses(n: int, amp: float, bias: float = 0.0, scale_amp: float = 0.0) -> list[list[float]]:
    phase = 0.0 if n % 2 == 0 else math.pi / (2 * n)
    out = []
    for k in range(n):
        c = math.cos(2 * math.pi * k / n + phase)
        out.append([round(bias + amp * c, 3), round(1.0 - scale_amp * (1 - abs(c)) if scale_amp else 1.0, 4)])
    return out


def _premul(a: np.ndarray) -> np.ndarray:
    f = a.astype(np.float32)
    f[..., :3] *= f[..., 3:4] / 255.0
    return f


def _unpremul(f: np.ndarray) -> np.ndarray:
    al = f[..., 3:4]
    rgb = np.where(al > 0.5, f[..., :3] * 255.0 / np.maximum(al, 1e-3), 0)
    return np.clip(np.concatenate([rgb, al], -1) + 0.5, 0, 255).astype(np.uint8)


def turn(layer: np.ndarray, hinge, deg: float, scale: float, sy: float = 1.0) -> np.ndarray:
    """Rotate LAYER (RGBA uint8) by DEG counter-clockwise on screen about HINGE, scale it by SCALE, then squash it
    vertically by SY about the hinge's row (side views: a wing beating about the body's long axis projects as a
    vertical squash; SY < 0 swings it below the shoulder). Resampled premultiplied, so edges keep no dark fringe.
    Samples without averaging: under |SY| 0.5 it skips source rows and the wing breaks into specks (the owner's "static-like
    noise", 2026-11-07), so a facing with such poses sets `"area": true` (bend() then area-samples them); flyer_eye_checks.py
    alias measures it."""
    if abs(deg) < 1e-6 and abs(scale - 1) < 1e-6 and abs(sy - 1) < 1e-6:
        return layer.copy()
    if abs(sy) < 0.08:
        sy = 0.08 if sy >= 0 else -0.08
    h, w = layer.shape[:2]
    hx, hy = hinge
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    # forward, y-down screen coords: p' = H + diag(1, sy) * scale * R * (p - H), R = [[c, s], [-s, c]] (CCW on screen)
    fwd = np.array([[1.0, 0.0], [0.0, sy]]) @ (scale * np.array([[c, s], [-s, c]]))
    inv = np.linalg.inv(fwd)
    ia, ib, id_, ie = inv[0, 0], inv[0, 1], inv[1, 0], inv[1, 1]
    coeffs = (ia, ib, hx - ia * hx - ib * hy, id_, ie, hy - id_ * hx - ie * hy)
    pm = _premul(layer)
    ch = [np.asarray(Image.fromarray(pm[..., i], "F").transform((w, h), Image.AFFINE, coeffs, Image.BICUBIC))
          for i in range(4)]
    f = np.clip(np.stack(ch, -1), 0, 255)
    f[..., :3] = np.minimum(f[..., :3], f[..., 3:4])
    return _unpremul(f)


def _dilate8(m: np.ndarray) -> np.ndarray:
    o = FL._dilate(m)
    o[1:, 1:] |= m[:-1, :-1]; o[:-1, :-1] |= m[1:, 1:]; o[1:, :-1] |= m[:-1, 1:]; o[:-1, 1:] |= m[1:, :-1]
    return o


def distance_from(mask: np.ndarray, maxd: int) -> np.ndarray:
    """Chessboard distance (px) of every pixel from MASK, capped at MAXD."""
    d = np.full(mask.shape, float(maxd), np.float32)
    cur = mask.copy()
    for i in range(maxd):
        d[cur & (d == maxd)] = i
        cur = _dilate8(cur)
    return d


def _bilinear(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Sample IMG (H x W [x C] float) at float coords; outside the canvas reads 0."""
    h, w = img.shape[:2]
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    out = 0
    for dy, wy in ((0, 1 - fy), (1, fy)):
        for dx, wx in ((0, 1 - fx), (1, fx)):
            xi, yi = x0 + dx, y0 + dy
            ok = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
            v = img[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)]
            wgt = (wx * wy * ok)
            out = out + (v * wgt[..., None] if v.ndim == 3 else v * wgt)
    return out


def area_rows(sy: float, area: bool) -> int:
    """Sub-rows averaged per output row: 1 (point sampling) unless AREA is on and |SY| is under SQUASH_MIN, then
    enough that no source row is skipped (2 per source row the squash folds into one output row)."""
    if not area or abs(sy) >= SQUASH_MIN:
        return 1
    return int(math.ceil(2.0 / max(abs(sy), 0.08)))


def bend(layer: np.ndarray, body: np.ndarray, hinge, deg: float, scale: float, sy: float, falloff: int,
         area: bool = False) -> np.ndarray:
    """Like turn(), but the motion fades in with distance from the BODY: pixels touching the body stay put and the
    pose is reached FALLOFF px out, so membrane joined along a flank flexes instead of tearing away from it (rigid
    cut-outs leave a see-through gap there). Inverse-mapped per output pixel; bilinear, premultiplied.
    AREA (a facing's `"area": true`): a pose under |SY| SQUASH_MIN averages area_rows() sub-rows per output row, so
    the squash reads every source row instead of skipping them into specks (the owner's "static-like noise",
    2026-11-07). Off, the bake is byte-identical to the bake before AREA existed."""
    k = area_rows(sy, area)
    if falloff <= 0 and k == 1:
        return turn(layer, hinge, deg, scale, sy)
    h, w = layer.shape[:2]
    hx, hy = hinge
    if falloff > 0:
        dmap = distance_from(body, falloff) / float(falloff)
        alpha_map = dmap * dmap * (3 - 2 * dmap)                   # smoothstep 0..1
    else:
        alpha_map = np.ones((h, w), np.float32)                    # a rigid wing: the whole pose everywhere
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = xx - hx

    def inv_at(al, px, py):
        th = math.radians(deg) * al
        sc = 1 + (scale - 1) * al
        sv = 1 + (sy - 1) * al
        sv = np.where(np.abs(sv) < 0.08, np.where(sv >= 0, 0.08, -0.08), sv)
        # forward A = diag(1, sv) * sc * [[c, s], [-s, c]];  inverse = R^T / sc * diag(1, 1/sv)
        c, s_ = np.cos(th), np.sin(th)
        ux, uy = px, py / sv
        return (c * ux - s_ * uy) / sc, (s_ * ux + c * uy) / sc

    # the blend weight is read at the OUTPUT pixel: the body is static, so distance from it is the same in both
    # spaces, and every output pixel gets one well-defined source (no iteration, no fold-over fragments)
    pm = _premul(layer)
    acc = 0
    for j in range(k):                                             # k == 1: the one sample at the pixel centre
        py = yy + ((j + 0.5) / k - 0.5) - hy
        qx, qy = inv_at(alpha_map, px, py)
        acc = acc + _bilinear(pm, qx + hx, qy + hy)
    f = np.clip(acc / k, 0, 255)
    f[..., :3] = np.minimum(f[..., :3], f[..., 3:4])
    return _unpremul(f)


def over(bottom: np.ndarray, top: np.ndarray) -> np.ndarray:
    return np.asarray(Image.alpha_composite(Image.fromarray(bottom, "RGBA"), Image.fromarray(top, "RGBA")))


def pale_body(master: np.ndarray, protect: np.ndarray, rule: dict) -> np.ndarray:
    """`"keep_pale": {"min_value": V, "max_sat": S}`: the pale pixels (HSV value >= V of 255, saturation <= S) joined
    4-ways to a pale pixel inside PROTECT. They are body (a belly under a folded wing), so split() keeps them in the
    plate even inside a wing polygon, and the wing lifts off without tearing the belly away (Porg, owner 2026-11-07:
    "some of the white flesh appears to rip away from the body")."""
    rgb = master[..., :3].astype(np.int32)
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0.0)
    pale = (master[..., 3] > 128) & (mx >= int(rule["min_value"])) & (sat <= float(rule["max_sat"]))
    grown = pale & protect
    while True:                                   # flood fill; ends when a pass adds no pixel
        nxt = FL._dilate(grown) & pale
        if (nxt == grown).all():
            return grown
        grown = nxt


def split(master: np.ndarray, fc: dict) -> tuple[np.ndarray, list[np.ndarray]]:
    shape = master.shape[:2]
    protect = poly_mask(shape, fc.get("protect"))
    if fc.get("wing_src") or any(wg.get("wing_src") for wg in fc["wings"]):
        # recipe 2 as a cut-out: the wings come whole from their own layer (pixels the body hides in the master turn
        # with the wing), and the plate is the master inside protect only, the same in every frame. A wing may name its
        # own layer (a side view: the near pair over the body, the far pair under it)
        srcs: dict = {}
        used: dict = {}
        wings = []
        for wg in fc["wings"]:
            spec = wg.get("wing_src") or fc["wing_src"]
            key = json.dumps(spec, sort_keys=True)
            if key not in srcs:
                srcs[key], used[key] = source_master(spec, shape[0]), np.zeros(shape, bool)
            m = poly_mask(shape, [wg["poly"]]) & ~used[key] & (srcs[key][..., 3] > 0)
            used[key] |= m
            wings.append(np.where(m[..., None], srcs[key], 0).astype(np.uint8))
        return np.where((protect & (master[..., 3] > 0))[..., None], master, 0).astype(np.uint8), wings
    if fc.get("keep_pale"):
        protect = protect | pale_body(master, protect, fc["keep_pale"])
    used = np.zeros(shape, bool)          # wing pixels that leave the plate
    claimed = np.zeros(shape, bool)       # wing pixels some wing took (a later wing never takes them again)
    wings = []
    for wg in fc["wings"]:
        m = poly_mask(shape, [wg["poly"]]) & ~protect & ~claimed & (master[..., 3] > 0)
        if fc.get("wing_specks"):         # marks apart from the wing (a hair of a leg, a neighbour's edge) stay in the plate
            marks, _ = label(m, np.ones((3, 3)))
            m &= np.bincount(marks.ravel(), (m & (master[..., 3] > 64)).ravel())[marks] >= int(fc["wing_specks"])
        claimed |= m
        if not wg.get("copy"):            # `"copy": true`: the master's wing stays in the plate, a copy moves (a folded
            used |= m                     # wing hiding a body the static never painted: nothing is uncovered)
        wings.append(np.where(m[..., None], master, 0).astype(np.uint8))
    if any(wg.get("copy") for wg in fc["wings"]) and not used.any():
        return master.copy(), wings
    # SEAM: the plate keeps the master's pixels for SEAM px into each wing cut, so a turned wing's resampled edge
    # never shows a see-through line along the cut (the overlap is master pixels, drawn under or over the wing)
    keep = ~used & (master[..., 3] > 0)
    for _ in range(fc.get("seam", SEAM)):
        keep = FL._dilate(keep)
    keep &= master[..., 3] > 0
    if fc.get("wing_specks"):             # a crumb of the cut edge that no body holds would hang in the air under a lifted wing
        marks, _ = label(keep & (master[..., 3] > 64), np.ones((3, 3)))     # a faint rim does not join a crumb to the body
        keep &= np.bincount(marks.ravel())[marks] >= int(fc["wing_specks"])
    plate = np.where(keep[..., None], master, 0).astype(np.uint8)
    if fc.get("underfill"):
        plate = underfill(plate, used & (master[..., 3] > 0) & ~keep & poly_mask(shape, fc["underfill"]))
    return plate, wings


def underfill(plate: np.ndarray, hole: np.ndarray, rounds: int = 400) -> np.ndarray:
    """Opt-in (`"underfill": [[[x, y], ...], ...]` per facing, polygons): paint the body under a cut wing, inside those
    polygons only, by diffusing the plate's own opaque colours inward, so a lifted wing uncovers smeared body instead of
    a see-through hole. Annotate the polygons over the body the wing lies ON (a side view), never over wing that hangs
    clear of it. Every filled pixel is opaque, inside the master's silhouette and the same in every frame."""
    out = plate.astype(np.float32)
    have = plate[..., 3] == 255
    todo = hole & ~have
    for _ in range(rounds):
        if not todo.any():
            break
        acc = np.zeros(plate.shape[:2] + (3,), np.float32)
        cnt = np.zeros(plate.shape[:2], np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    h = np.roll(np.roll(have, dy, 0), dx, 1)
                    acc += np.where(h[..., None], np.roll(np.roll(out[..., :3], dy, 0), dx, 1), 0)
                    cnt += h
        grow = todo & (cnt > 0)
        out[grow, :3] = acc[grow] / cnt[grow, None]   # np.roll wraps, harmless: the 1 px canvas border is margin
        out[grow, 3] = 255
        have = have | grow
        todo &= ~grow
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def poses_of(wg: dict, n: int) -> list[list[float]]:
    if "poses" in wg:
        p = wg["poses"]
        if len(p) != n:
            raise SystemExit(f"wing has {len(p)} poses, set has {n} frames")
        return p
    c = wg["cycle"]
    return cycle_poses(n, c["amp"], c.get("bias", 0.0), c.get("scale_amp", 0.0))


def falloff_body(plate: np.ndarray, wings: list[np.ndarray], fc: dict) -> np.ndarray:
    """Body mask whose distance map drives bend() falloff (plate minus wing seam). With `"falloff_exclude"`
    (polygons), pixels inside those polygons stay static in the plate but leave the distance map so nearby legs or
    lower body parts do not drag a swinging wing tip into a sheared hook."""
    body = (plate[..., 3] > 0) & ~np.logical_or.reduce([w_[..., 3] > 0 for w_ in wings])   # plate minus the seam band
    if fc.get("falloff_exclude"):
        body = body & ~poly_mask(plate.shape[:2], fc["falloff_exclude"])
    return body


def compose_facing(master: np.ndarray, fc: dict, n: int) -> tuple[list[np.ndarray], np.ndarray, list[np.ndarray]]:
    """Frames, the plate, and per frame the mask of pixels an OVER wing paints (where the plate may not show)."""
    plate, wings = split(master, fc)
    body = falloff_body(plate, wings, fc)
    frames, covers = [], []
    for k in range(n):
        acc = np.zeros_like(master, dtype=np.uint8)
        layers = []
        for wg, layer in zip(fc["wings"], wings):
            pose = list(poses_of(wg, n)[k]) + [1.0, 1.0][len(poses_of(wg, n)[k]) - 1:]
            deg, sc, sy = pose[0], pose[1], pose[2] if len(pose) > 2 else 1.0
            layers.append(bend(layer, body, wg["hinge"], deg * wg.get("sign", 1), sc, sy,
                               int(wg.get("falloff", fc.get("falloff", round(FALLOFF * master.shape[1])))),
                               bool(fc.get("area"))))
        default = fc.get("order", "under")
        rim = (plate[..., 3] > 0) & (plate[..., 3] < 255) \
            if fc.get("wing_src") or any(wg.get("wing_src") for wg in fc["wings"]) else None
        for wg, L in zip(fc["wings"], layers):          # wings drawn under the plate first (far side)
            if wg.get("order", default) == "under":
                # wing_src: the plate's soft rim already holds the level wing's colour; a wing drawn under it again
                # would darken that edge in the frames where the wing lies there
                acc = over(acc, L if rim is None else np.where(rim[..., None], 0, L).astype(np.uint8))
        acc = over(acc, plate)
        cover = np.zeros(master.shape[:2], bool)
        for wg, L in zip(fc["wings"], layers):          # then wings over it (near side)
            if wg.get("order", default) == "over":
                acc = over(acc, L)
                cover |= L[..., 3] > 0
        covers.append(cover)
        frames.append(acc)
    return frames, plate, covers


def translate_facing(paths: list[Path]) -> tuple[list[np.ndarray], list]:
    """Frames that are one drawing, only shifted: move each so its rigid body lies on frame 1's (mask overlap)."""
    rg = [np.asarray(Image.open(p).convert("RGBA")) for p in paths]
    bm = [FR.body_of(a[..., 3]) for a in rg]
    out, shifts = [rg[0].copy()], [(0, 0)]
    for a, b in zip(rg[1:], bm[1:]):
        dx, dy = FR.mask_shift(bm[0], b)
        # mask_shift gives the shift that lays b on ref: ref[y+dy, x+dx] ~ b[y, x] -> move frame by (dx, dy)
        out.append(FL.shift(a.astype(np.int16), dx, dy).astype(np.uint8))
        shifts.append((dx, dy))
    return out, shifts


def measure(frames: list[np.ndarray]) -> dict:
    r = FR.measure_frames([a[..., 3] for a in frames], frames)
    h, w = frames[0].shape[:2]
    marg = 10 ** 9
    for a in frames:
        ys, xs = np.nonzero(a[..., 3] > FL.OPAQUE)   # the animal shader is a cutout: what draws is alpha > 128
        if len(ys):
            marg = min(marg, ys.min(), xs.min(), h - 1 - ys.max(), w - 1 - xs.max())
    share = FL.locked_share([a.astype(np.int16) for a in frames])
    return {"body_px": round(r["match_span"], 2), "body_frac": round(r["match_span"] / r["body_size"], 4) if r["body_size"] else 0,
            "colour_px": round(r["colour_span"], 2), "open_px": round(r["body_span"], 2), "bbox_px": round(r["bbox_span"], 2),
            "colour_share": round(r["colour_share"], 3), "locked_share": round(share, 4), "margin": int(marg)}


def drift_ok(m: dict, plate_ident: float | None = None) -> bool:
    """Body drift target. The mask-overlap span (body_px) is the audit's primary figure, but the opened mask keeps
    broad wing roots, so a pixel-identical body can still read tens of px. The colour registration (colour_px) is
    exact when the body pixels really are shared (colour_share high), so either at <= DRIFT_PX passes."""
    shared = m["colour_share"] >= 0.5 or (plate_ident or 0) >= 0.99   # a byte-identical plate is the shared body
    return m["body_px"] <= DRIFT_PX or (m["colour_px"] <= DRIFT_PX and shared)


def plate_identical(frames: list[np.ndarray], plate: np.ndarray, covers: list[np.ndarray] | None = None) -> float:
    """Share of opaque plate pixels that are byte-identical to the plate in EVERY frame (wings excused where they
    actually cover them: a pixel counts as covered when it differs from the plate in that frame)."""
    pm = plate[..., 3] == 255      # soft plate edges blend with the wing drawn under them, so only solid pixels count
    if covers is None:
        covers = [np.zeros(pm.shape, bool)] * len(frames)
    free = pm & ~np.logical_or.reduce(covers)
    same = np.logical_and.reduce([(a == plate).all(-1) for a in frames]) & free
    return float(same.sum()) / max(int(free.sum()), 1)


def source_master(spec: dict, size: int) -> np.ndarray:
    """A facing's recorded `"source"` master: {"path": repo path, "rev": a git revision or null (the working tree),
    "pad": px, "opaque_from": optional alpha at or over which a pixel is made 255, "drop_specks": optional, a separate mark of
    fewer pixels than this is cleared}, centred on a SIZE canvas. It lets `build` re-bake a set whose folder no longer holds its master."""
    if spec.get("rev"):
        # hang guard: a `git show` of one blob ran under 1 s on 2026-11-26; 60 s is far past any real run
        blob = subprocess.run(["git", "show", f"{spec['rev']}:{spec['path']}"], capture_output=True, cwd=REPO,
                              check=True, timeout=60).stdout
        im = Image.open(io.BytesIO(blob)).convert("RGBA")
    else:
        im = Image.open(REPO / spec["path"]).convert("RGBA")
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    out = np.array(canvas)
    if spec.get("opaque_from") is not None:      # a resampled static's body interior (alpha 250..254) made solid
        out[..., 3] = np.where(out[..., 3] >= int(spec["opaque_from"]), 255, out[..., 3])
    if spec.get("drop_specks"):                  # stray dots of a render, apart from the animal: a turned wing would carry them
        marks, n = label(out[..., 3] > 0, np.ones((3, 3)))
        size = np.bincount(marks.ravel())
        out[size[marks] < int(spec["drop_specks"])] = 0
    return out


def cmd_build(a) -> int:
    cfg = json.loads(Path(a.config).read_text())
    folder = REPO / cfg["folder"] if not Path(cfg["folder"]).is_absolute() else Path(cfg["folder"])
    src_root = Path(a.src) if a.src else folder
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep, ok = {"set": cfg["set"], "facings": {}}, True
    for facing, fc in cfg["facings"].items():
        if a.facing and facing != a.facing:
            continue
        paths = FL.frame_paths(src_root, cfg["prefix"], facing)
        if len(paths) < 2:
            print(f"ERROR {facing}: {len(paths)} frames in {src_root}", file=sys.stderr)
            return 2
        orig = [np.asarray(Image.open(p).convert("RGBA")) for p in paths]
        sizes = sorted({o.shape[1] for o in orig})
        before = measure(orig) if len(sizes) == 1 else {"body_px": None, "colour_px": None, "locked_share": None,
                                                         "error": f"mixed canvas sizes {sizes}"}
        if fc.get("translate"):
            frames, shifts = translate_facing(paths)
            info = {"mode": "translate", "shifts": shifts}
            plate, covers = None, None
        else:
            if fc.get("source"):
                master = source_master(fc["source"], orig[0].shape[0])
            else:
                master = np.asarray(Image.open(paths[fc["master"] - 1]).convert("RGBA"))
            frames, plate, covers = compose_facing(master, fc, len(paths))
            info = {"mode": "cutout", "master": fc.get("source", {}).get("path") or fc["master"]}
        for i, fr in enumerate(frames, 1):
            Image.fromarray(fr, "RGBA").save(out / f"{cfg['prefix']}{i}_{facing}.png")
        if plate is not None:
            Image.fromarray(plate, "RGBA").save(out / f"_plate_{cfg['prefix']}{facing}.png")
        after = measure(frames)
        info.update(before=before, after=after)
        if plate is not None:
            info["plate_identical"] = round(plate_identical(frames, plate, covers), 4)
            info["plate_never_covered"] = round(float((plate[..., 3] == 255).sum() and ((plate[..., 3] == 255) & ~np.logical_or.reduce(covers)).sum() / (plate[..., 3] == 255).sum()), 4)
        fails = []
        if not drift_ok(after, info.get("plate_identical")):
            fails.append(f"body drift {after['body_px']} px (colour {after['colour_px']} px at share {after['colour_share']}) > {DRIFT_PX}")
        floor = MARGIN if plate is None else min(MARGIN, measure([master, master])["margin"])
        if after["margin"] < floor:   # a master drawn closer to the edge than 6 px keeps its own margin, no less
            fails.append(f"margin {after['margin']} < {floor}")
        for i in range(len(frames)):
            if np.array_equal(frames[i], frames[(i + 1) % len(frames)]):
                fails.append(f"frames {i + 1} and {(i + 1) % len(frames) + 1} identical")
        info["fails"] = fails
        ok &= not fails
        rep["facings"][facing] = info
        print(f"{'PASS' if not fails else 'FAIL'} {cfg['set']} {facing} {info['mode']}: drift {before['body_px']} -> "
              f"{after['body_px']} px (colour {before['colour_px']} -> {after['colour_px']} @ {after['colour_share']}), locked {before['locked_share']} -> {after['locked_share']}, margin {after['margin']}"
              + (f", plate_identical {info['plate_identical']}" if plate is not None else "") + (f"  {fails}" if fails else ""))
    (out / f"_report_{cfg['set']}.json").write_text(json.dumps(rep, indent=1, default=int))
    return 0 if ok else 1


def cmd_preview(a) -> int:
    cfg = json.loads(Path(a.config).read_text())
    folder = REPO / cfg["folder"]
    src_root = Path(a.src) if a.src else folder
    fc = cfg["facings"][a.facing]
    paths = FL.frame_paths(src_root, cfg["prefix"], a.facing)
    master = np.asarray(Image.open(paths[fc.get("master", 1) - 1]).convert("RGBA"))
    h, w = master.shape[:2]
    k = max(1, 768 // w)
    bg = Image.new("RGBA", (w, h), (118, 118, 118, 255))
    img = Image.alpha_composite(bg, Image.fromarray(master, "RGBA"))
    if "wings" in fc:
        plate, wings = split(master, fc)
        tint = np.zeros((h, w, 4), np.uint8)
        tint[plate[..., 3] > 0] = (0, 255, 0, 35)
        for i, wl in enumerate(wings):
            tint[wl[..., 3] > 0] = ((255, 0, 0, 90), (0, 80, 255, 90), (255, 0, 255, 90), (0, 255, 255, 90))[i % 4]
        img = Image.alpha_composite(img, Image.fromarray(tint, "RGBA"))
    img = img.resize((w * k, h * k), Image.NEAREST)
    d = ImageDraw.Draw(img)
    step = 16 if w <= 256 else 32
    for g in range(0, w, step):
        col = (255, 255, 255, 110) if g % (step * 4) else (255, 255, 0, 160)
        d.line([(g * k, 0), (g * k, h * k)], fill=col)
        d.line([(0, g * k), (w * k, g * k)], fill=col)
        d.text((g * k + 1, 1), str(g), fill=(255, 255, 255, 255))
        d.text((1, g * k + 1), str(g), fill=(255, 255, 255, 255))
    for wg in fc.get("wings", []):
        x, y = wg["hinge"]
        d.ellipse([x * k - 5, y * k - 5, x * k + 5, y * k + 5], outline=(255, 255, 0, 255), width=2)
    img.convert("RGB").save(a.out)
    print(a.out)
    return 0


def cmd_check(a) -> int:
    paths = FL.frame_paths(Path(a.dir), a.prefix, a.facing)
    frames = [np.asarray(Image.open(p).convert("RGBA")) for p in paths]
    if len(frames) < 2:
        print("ERROR fewer than 2 frames", file=sys.stderr)
        return 2
    m = measure(frames)
    if a.plate:
        m["plate_identical"] = round(plate_identical(frames, np.asarray(Image.open(a.plate).convert("RGBA"))), 4)
    ok = drift_ok(m, m.get("plate_identical")) and m["margin"] >= MARGIN
    print(f"{'PASS' if ok else 'FAIL'} {a.prefix}{a.facing}: {json.dumps(m)}")
    return 0 if ok else 1


MOTION_DELTA = 24        # a pixel "moved" when any RGBA channel changes by more than this between two frames
MOTION_FLOOR = 0.40      # each facing's moved-pixel count must reach this share of the east facing's
GROWTH_FLOOR = 0.01      # and its silhouette must change by at least this share of frame 1's coverage
MIN_COVER = 0.01         # a facing whose frame 1 draws less than this share of the canvas is near-blank: it fails


def facing_motion(frames: list[np.ndarray]) -> dict:
    """How much a facing's flip-book visibly moves, counted only on what the game DRAWS (the animal shader is a cutout:
    alpha > FL.OPAQUE; RGB under a transparent pixel and a soft halo below the cutoff are invisible and never count).
    `moved` = pixels whose drawn state changes, or that stay drawn and change colour (> MOTION_DELTA on any RGB
    channel), between frame 1 and its most different frame; `growth` = largest silhouette change from frame 1 (drawn
    pixels gained or lost), as a share of frame 1's drawn coverage; `cover` = frame 1's drawn share of the canvas."""
    a = [f.astype(np.int16) for f in frames]
    if len({x.shape for x in a}) > 1:
        raise ValueError(f"mixed frame sizes {sorted({x.shape for x in a})}")
    drawn = [x[..., 3] > FL.OPAQUE for x in a]
    cov = [int(d.sum()) for d in drawn]
    moved = [int(((d0 != d) | (d0 & d & (np.abs(a[0][..., :3] - x[..., :3]).max(-1) > MOTION_DELTA))).sum())
             for d0, d, x in ((drawn[0], d, x) for d, x in zip(drawn[1:], a[1:]))]
    # silhouette change = drawn pixels gained OR lost vs frame 1 (XOR), so a rigid wing swing that keeps the area counts
    # too; it is always >= the net area change, and 0 for a billow that stays inside the silhouette (w83 north)
    sil = [int((drawn[0] ^ d).sum()) for d in drawn[1:]]
    return {"moved": max(moved) if moved else 0, "coverage": cov,
            "cover": round(cov[0] / drawn[0].size, 4) if cov else 0.0,
            "growth": round(max(sil) / cov[0], 4) if sil and cov[0] else 0.0}


def motion_rows(per: dict, floor: float = MOTION_FLOOR, growth_floor: float = GROWTH_FLOOR) -> dict:
    """SHIRREL_BILLOW_WIDEN_NORTH_FAINT: one facing of a flip-book can be nearly still while the others move (the w83
    Shirrel north moved 444 px and its coverage changed 0 px, against east 1011 px / +5.4% and south 2356 px / +2.3%;
    the eval ACCEPTed it from the east row). Reference = the EAST facing (the side view; west mirrors it in game), or
    the liveliest facing when a set has no east. The moved-px row alone would have PASSED that north (444 >= 40% of
    1011), so the silhouette-change row (drawn pixels gained or lost, alpha > 128; the alpha > 0 area it first used
    mostly measured resampling halo) is what catches a billow that stays inside the silhouette. A facing livelier
    than the reference is never a failure (the liveliest-facing reference failed east once north was fixed).
    FAIL when moved < floor * ref or growth < growth_floor; a zero reference fails every facing."""
    ref_f = "east" if "east" in per else max(per, key=lambda f: per[f]["moved"], default=None)
    ref = per[ref_f]["moved"] if ref_f else 0
    out = {}
    for f, m in per.items():
        fails = []
        if ref == 0 or m["moved"] < floor * ref:
            fails.append(f"moved {m['moved']} px < {floor:.0%} of the {ref_f} facing ({ref} px)")
        if m["growth"] < growth_floor:
            fails.append(f"silhouette change {m['growth']:.2%} < {growth_floor:.0%}")
        if m.get("cover", 0.0) < MIN_COVER:   # a missing key is an old/foreign measurement: refuse, never pass
            fails.append(f"frame 1 draws {m.get('cover', 0.0):.2%} of the canvas < {MIN_COVER:.0%} (near-blank)")
        out[f] = dict(m, ref=ref, ref_facing=ref_f, share=round(m["moved"] / ref, 3) if ref else 0.0, fails=fails)
    return out


def cmd_motion(a) -> int:
    per = {}
    for f in a.facings.split(","):
        paths = FL.frame_paths(Path(a.dir), a.prefix, f)
        if len(paths) < 2:
            print(f"ERROR {f}: {len(paths)} frames in {a.dir}", file=sys.stderr)
            return 2
        try:
            per[f] = facing_motion([np.asarray(Image.open(p).convert("RGBA")) for p in paths])
        except ValueError as e:
            print(f"ERROR {f}: {e}", file=sys.stderr)
            return 2
    rows = motion_rows(per, a.floor, a.growth_floor)
    for f, r in rows.items():
        print(f"{'FAIL' if r['fails'] else 'PASS'} {a.prefix}{f} motion: moved {r['moved']} px ({r['share']:.0%} of {r['ref']}), "
              f"growth {r['growth']:.2%}" + (f"  {r['fails']}" if r["fails"] else ""))
    return 1 if any(r["fails"] for r in rows.values()) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    b = sub.add_parser("build")
    b.add_argument("config")
    b.add_argument("--out", required=True)
    b.add_argument("--facing")
    b.add_argument("--src", help="read the frames from here instead of the config folder (e.g. a before/ copy)")
    p = sub.add_parser("preview")
    p.add_argument("config")
    p.add_argument("--out", required=True)
    p.add_argument("--facing", required=True)
    p.add_argument("--src")
    c = sub.add_parser("check")
    c.add_argument("dir")
    c.add_argument("--prefix", required=True)
    c.add_argument("--facing", required=True)
    c.add_argument("--plate")
    mo = sub.add_parser("motion", help="every facing must visibly move: moved px vs the east facing, silhouette change")
    mo.add_argument("dir")
    mo.add_argument("--prefix", required=True)
    mo.add_argument("--facings", default="east,north,south")
    mo.add_argument("--floor", type=float, default=MOTION_FLOOR)
    mo.add_argument("--growth-floor", type=float, default=GROWTH_FLOOR)
    a = ap.parse_args(argv)
    return {"build": cmd_build, "preview": cmd_preview, "check": cmd_check, "motion": cmd_motion}[a.verb](a)


if __name__ == "__main__":
    sys.exit(main())
