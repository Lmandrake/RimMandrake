#!/usr/bin/env python3
"""piinnok_eye.py: the watching glass as an eye. Makes its layer textures, and an offline film of a nub field.

    python3 piinnok_eye.py textures            write Textures/Things/Pawn/Animal/RM_Piinnok/Eye/*.png (from the present dome art)
    python3 piinnok_eye.py film OUTDIR [PPC]   frames of seven nubs, three alive, a walker going round and then through
                                               (FFMPEG=<binary> in the environment also writes OUTDIR/film.mp4)
    python3 piinnok_eye.py selftest            the eye kernel's promises (pure maths, no pictures)

The eye kernel here (class Eye, the constants above it) is the twin of Watchers/Source/Kernel/RM_WatcherEyeKernel.cs: the
film and the game work out the same offsets from the same numbers. Change one, change the other (selftest prints the table
that the C# self-test checks against).

His words, walk of 2026-12-24: the base stays put; a pupil slides on the dome toward what it watches; it must not look
destroyed when it pulls down.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "Textures", "Things", "Pawn", "Animal", "RM_Piinnok")
EYE = os.path.join(TEX, "Eye")

# ---------------------------------------------------------------- geometry of the sprite (256 px art, y down) ----------
ART = 256
FACE_CX, FACE_CY, FACE_RX, FACE_RY = 128.0, 118.0, 92.0, 66.0     # the dome's visible face, where the pupil slides
BASE_CX, BASE_CY = 128.0, 170.0                                   # where the dome meets the sand: it sinks toward here
IRIS_R = 48.0                                                     # iris radius in art px
PUPIL_R = 25.0                                                    # pupil radius at dilation 1
LID_FRAMES = 8

# ---------------------------------------------------------------- the eye kernel (twin of RM_WatcherEyeKernel.cs) ------
LOOK_REACH = 0.62        # how far toward the rim the pupil goes (1 = on the rim)
LOOK_NEAR_REACH = 0.50   # a walker right beside it is looked UP at: the pupil comes back toward the middle
PURSUIT = 0.10           # share of the gap closed each tick while it follows
SACCADE_GAP = 0.30       # a gap wider than this is crossed in a jump
SACCADE = 0.55           # share of the gap closed each tick during a jump
MICRO_AMP = 0.055        # the small jumps of a fixed gaze
MICRO_MIN, MICRO_MAX = 22, 70
BLINK_TICKS = 10
BLINK_MIN, BLINK_MAX = 170, 460
ATTEND_RATE = 0.035
FULL_ATTENTION_CELLS = 13.0
WIDE_FAR_CELLS, WIDE_NEAR_CELLS = 12.0, 6.5
DILATE_REST, DILATE_WIDE = 0.80, 1.38
SHUT_TICKS = 10          # the lid closes
SINK_START, SINK_END = 8, 58
SINK_SCALE = 0.14      # how flat the dome is at the end (its height)
SINK_WIDTH = 0.50      # and how wide: it goes DOWN more than it shrinks
RUN_START, RUN_END = 22, 104         # sand runs into the dimple
RISE_TICKS = 34
SLIT_HOLD_START, SLIT_HOLD_END = 34, 84   # a slit, and the pupil looks round
SLIT_CLOSURE = 0.72
OPEN_END = 100
TWINKLE_PERIOD = 150


def hash01(a: int, b: int) -> float:
    """A fixed pseudo-random number in [0,1) from two ints (no RNG state: drawing must not disturb the game's)."""
    h = (a * 73856093) ^ (b * 19349663)
    h &= 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / float(0x1000000)


def smooth(x: float) -> float:
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)


def blink_closure(t: int) -> float:
    """Lid closure during a blink, t ticks after it began: shut by tick 3, shut until 5, open by BLINK_TICKS."""
    if t < 0 or t >= BLINK_TICKS:
        return 0.0
    if t < 3:
        return (t + 1) / 3.0
    if t < 5:
        return 1.0
    return 1.0 - (t - 4) / float(BLINK_TICKS - 4)


def hide_pose(t: int):
    """t ticks after it went under -> (lid closure, dome scale, dome alpha, dimple alpha, run phase or -1)."""
    lid = min(1.0, (t + 1) / float(SHUT_TICKS))
    s = smooth((t - SINK_START) / float(SINK_END - SINK_START))
    scale = 1.0 - (1.0 - SINK_SCALE) * s
    alpha = 1.0 - smooth((t - (SINK_END - 8)) / 8.0)
    dimple = smooth((t - SINK_START) / 20.0)
    run = (t - RUN_START) / float(RUN_END - RUN_START) if RUN_START <= t < RUN_END else -1.0
    return lid, scale, alpha, dimple, run


def rise_pose(t: int):
    """t ticks after it came up -> (lid closure, dome scale, dome alpha, dimple alpha, glance x or None).
    The hide, backwards: the dome comes up shut, opens to a slit, the pupil looks left and right, then it opens."""
    s = smooth(t / float(RISE_TICKS))
    scale = SINK_SCALE + (1.0 - SINK_SCALE) * s
    alpha = smooth(t / 6.0)
    dimple = 1.0 - smooth((t - 10) / 20.0)
    glance = None
    if t < SLIT_HOLD_START - 8:
        lid = 1.0
    elif t < SLIT_HOLD_START:
        lid = 1.0 - (1.0 - SLIT_CLOSURE) * (t - (SLIT_HOLD_START - 8)) / 8.0
    elif t < SLIT_HOLD_END:
        lid = SLIT_CLOSURE
        k = (t - SLIT_HOLD_START) / float(SLIT_HOLD_END - SLIT_HOLD_START)
        glance = -0.55 if k < 0.45 else 0.55 if k < 0.9 else 0.0
    else:
        lid = SLIT_CLOSURE * (1.0 - smooth((t - SLIT_HOLD_END) / float(OPEN_END - SLIT_HOLD_END)))
    return lid, scale, alpha, dimple, glance


def hide_from(since_rise: int) -> int:
    """It goes under while it is still coming up (since_rise ticks into the rise): the tick of the hide to start from, so that
    the dome is where it was. A dome still low starts the sink at its height; a whole dome starts with its lid as shut as it was."""
    if since_rise < 0 or since_rise >= OPEN_END:
        return 0
    lid, scale = rise_pose(since_rise)[0], rise_pose(since_rise)[1]
    if scale < 0.999:
        best, gap = SINK_START, 9.0
        for t in range(SINK_START, SINK_END + 1):
            g = abs(hide_pose(t)[1] - scale)
            if g < gap:
                best, gap = t, g
        return best
    return max(0, min(SHUT_TICKS - 1, int(round(lid * SHUT_TICKS)) - 1))


def rise_from(since_hide: int) -> int:
    """It comes up while it is still going under: the tick of the rise to start from. A dome that has begun to sink rises from
    its height; one that was only shutting its lid opens again from the slit."""
    if since_hide < 0 or since_hide > SINK_END:
        return 0
    scale = hide_pose(since_hide)[1]
    if scale > 0.999:
        return SLIT_HOLD_END
    best, gap = 0, 9.0
    for t in range(0, RISE_TICKS + 1):
        g = abs(rise_pose(t)[1] - scale)
        if g < gap:
            best, gap = t, g
    return best


class Eye:
    """The moving state of one eye: where the pupil is, how wide, how awake, when it next blinks. Stepped one tick at a time."""

    def __init__(self, seed: int):
        self.seed = seed
        self.x = 0.0
        self.y = 0.0
        self.attention = 0.0
        self.dilate = DILATE_REST
        self.micro_x = 0.0
        self.micro_y = 0.0
        self.next_micro = 0
        self.blink_start = -1000
        self.next_blink = -1

    def step(self, now: int, has_target: bool, dx: float, dz: float, glance=None):
        """dx,dz: cells from the eye to what it watches (east, north). glance: a forced look x (the look round on rising)."""
        dist = math.hypot(dx, dz)
        want_x = want_y = 0.0
        want_att = 0.0
        want_dil = DILATE_REST
        if has_target and dist > 0.01:
            near = smooth((WIDE_FAR_CELLS - dist) / (WIDE_FAR_CELLS - WIDE_NEAR_CELLS))
            reach = LOOK_REACH + (LOOK_NEAR_REACH - LOOK_REACH) * near
            want_x, want_y = dx / dist * reach, dz / dist * reach
            want_att = 1.0 if dist <= FULL_ATTENTION_CELLS else max(0.35, 1.0 - (dist - FULL_ATTENTION_CELLS) * 0.11)
            want_dil = DILATE_REST + (DILATE_WIDE - DILATE_REST) * near
        if glance is not None:
            want_x, want_y = glance, -0.08
            want_att = max(want_att, 0.9)
        if now >= self.next_micro:
            a = hash01(self.seed, now) * math.tau
            m = MICRO_AMP * (0.4 + 0.6 * hash01(self.seed + 7, now))
            self.micro_x, self.micro_y = math.cos(a) * m, math.sin(a) * m
            self.next_micro = now + MICRO_MIN + int(hash01(self.seed + 13, now) * (MICRO_MAX - MICRO_MIN))
        if want_att > 0.0:
            want_x += self.micro_x
            want_y += self.micro_y
        gx, gy = want_x - self.x, want_y - self.y
        rate = SACCADE if math.hypot(gx, gy) > SACCADE_GAP else PURSUIT
        self.x += gx * rate
        self.y += gy * rate
        self.attention += max(-ATTEND_RATE, min(ATTEND_RATE, want_att - self.attention))
        self.dilate += (want_dil - self.dilate) * 0.08
        if self.next_blink < 0:
            self.next_blink = now + 40 + int(hash01(self.seed + 3, now) * BLINK_MAX)
        if now >= self.next_blink:
            self.blink_start = now
            self.next_blink = now + BLINK_MIN + int(hash01(self.seed + 5, now) * (BLINK_MAX - BLINK_MIN))

    def blink(self, now: int) -> float:
        return blink_closure(now - self.blink_start)


def pupil_frame(x: float, y: float):
    """Pupil at look (x east, y north; length < 1) -> (centre dx, centre dy in face radii, ax, ay, bx, by): the two
    half-axes of the foreshortened disc, as on a ball: squeezed along the line from the middle, full across it."""
    k = math.hypot(x, y)
    if k > 0.97:
        x, y, k = x / k * 0.97, y / k * 0.97, 0.97
    squeeze = math.sqrt(max(0.0, 1.0 - k * k))
    if k < 1e-4:
        ux, uy = 1.0, 0.0
    else:
        ux, uy = x / k, y / k
    # radial half-axis (squeezed), tangential half-axis (full)
    return x, y, ux * squeeze, uy * squeeze, -uy, ux


# ---------------------------------------------------------------- textures -------------------------------------------
def _np():
    import numpy as np
    return np


def dome_mask(inset: float = 0.0):
    """1 inside the glass dome's outline in the art (measured from RM_Piinnok_south.png), soft at the edge."""
    np = _np()
    yy, xx = np.mgrid[0:ART, 0:ART].astype(np.float32)
    a = 108.0 - inset
    up = ((xx - 128) / a) ** 2 + ((150 - yy) / (110.0 - inset)) ** 2
    lo = ((xx - 128) / a) ** 2 + ((yy - 150) / (38.0 - inset * 0.5)) ** 2
    d = np.where(yy < 150, up, lo)
    return np.clip((1.0 - d) * 14.0, 0, 1)


def make_textures(out: str = EYE):
    np = _np()
    from PIL import Image, ImageFilter
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(20261224)
    yy, xx = np.mgrid[0:ART, 0:ART].astype(np.float32)

    # --- Base: the present dome, its painted spot taken out (the pupil is a layer now)
    src = np.array(Image.open(os.path.join(TEX, "RM_Piinnok_south.png")).convert("RGBA")).astype(np.float32)
    base = src.copy()
    sx, sy, sr = 128, 137, 17
    m = np.clip(1.0 - np.hypot(xx - sx, yy - sy) / sr, 0, 1) ** 0.6
    m = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255
    donor = np.roll(src, 34, axis=1)                    # glass a little to the left of the spot
    base[..., :3] = base[..., :3] * (1 - m[..., None]) + donor[..., :3] * m[..., None]
    Image.fromarray(base.astype(np.uint8)).save(os.path.join(out, "Base.png"))

    # --- Blank: the sign Thing on a hidden one's cell draws nothing (the dimple is the eye's own layer)
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(os.path.join(out, "Blank.png"))

    # --- Shine: the dome's bright glass, laid back over the iris so the eye is UNDER the glass
    lum = (base[..., 0] * 0.3 + base[..., 1] * 0.59 + base[..., 2] * 0.11) / 255
    sh = np.clip((lum - 0.80) / 0.17, 0, 1) * (base[..., 3] / 255) * dome_mask(2)
    shine = np.zeros((ART, ART, 4), np.float32)
    shine[..., :3] = 255
    shine[..., 3] = sh * 215
    Image.fromarray(shine.astype(np.uint8)).save(os.path.join(out, "Shine.png"))

    # --- Iris: bottle-glass teal with fibres, a dark ring round it
    n = 128
    y2, x2 = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (x2 + 0.5) / n * 2 - 1, (y2 + 0.5) / n * 2 - 1
    r = np.hypot(u, v) / 0.94
    ang = np.arctan2(v, u)
    fib = np.zeros_like(r)
    for kk in range(46):
        a0 = rng.uniform(0, math.tau)
        w = rng.uniform(0.03, 0.09)
        d = np.abs(np.angle(np.exp(1j * (ang - a0))))
        fib += np.exp(-(d / w) ** 2) * rng.uniform(-1, 1)
    fib = np.clip(fib * 0.5, -1, 1)
    inner = np.array([34, 150, 150], np.float32)
    outer = np.array([10, 74, 92], np.float32)
    t = np.clip((r - 0.35) / 0.6, 0, 1)[..., None]
    col = inner * (1 - t) + outer * t
    col = col * (1.0 + 0.30 * fib[..., None] * np.clip(r * 1.4, 0, 1)[..., None])
    ring = np.exp(-((r - 0.93) / 0.09) ** 2)[..., None]
    col = col * (1 - 0.85 * ring) + np.array([6, 20, 26], np.float32) * 0.85 * ring
    alpha = np.clip((1.0 - r) * 18, 0, 1)
    iris = np.dstack([np.clip(col, 0, 255), alpha * 255])
    Image.fromarray(iris.astype(np.uint8)).save(os.path.join(out, "Iris.png"))

    # --- Pupil: near black, a little light in the depth of the glass low on its far side, soft-edged
    n = 64
    y2, x2 = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.hypot((x2 + 0.5) / n * 2 - 1, (y2 + 0.5) / n * 2 - 1) / 0.92
    pup = np.zeros((n, n, 4), np.float32)
    deep = np.clip(r, 0, 1)[..., None] ** 2 * (0.55 + 0.45 * np.clip((x2 + y2) / (2 * n), 0, 1))[..., None]
    pup[..., :3] = np.array([4, 6, 8], np.float32) * (1 - deep) + np.array([34, 44, 50], np.float32) * deep
    pup[..., 3] = np.clip((1.0 - r) * 10, 0, 1) * 255
    Image.fromarray(pup.astype(np.uint8)).save(os.path.join(out, "Pupil.png"))

    # --- Glint: a hot dot with a short halo
    r = np.hypot((x2 + 0.5) / n * 2 - 1, (y2 + 0.5) / n * 2 - 1)
    g = np.zeros((n, n, 4), np.float32)
    warm = np.clip(r / 0.6, 0, 1)[..., None]                   # white in the middle, the sun's own warmth at the rim
    g[..., :3] = np.array([255, 254, 250], np.float32) * (1 - warm) + np.array([255, 236, 196], np.float32) * warm
    g[..., 3] = np.clip(np.exp(-(r / 0.30) ** 2) * 1.25 + 0.30 * np.exp(-(r / 0.62) ** 2), 0, 1) * np.clip((1 - r) * 5, 0, 1) * 255
    Image.fromarray(g.astype(np.uint8)).save(os.path.join(out, "Glint.png"))

    # --- Lids: sand closing over the dome from above and below, an almond between them
    sand = np.array([208, 192, 160], np.float32)
    grain = rng.normal(0, 1, (ART, ART)).astype(np.float32)
    grain = np.array(Image.fromarray(np.clip(grain * 40 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 128 - 1
    speck = (rng.random((ART, ART)) > 0.985).astype(np.float32)
    speck = np.array(Image.fromarray((speck * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))).astype(np.float32) / 255
    # dome normals for a soft lambert, sun up and to the left like the art's highlight
    nx = (xx - 128) / 108.0
    nyv = np.where(yy < 150, (150 - yy) / 110.0, (150 - yy) / 38.0)
    nz = np.sqrt(np.clip(1 - nx ** 2 - nyv ** 2, 0, 1))
    lam = np.clip(-0.50 * nx + 0.52 * nyv + 0.69 * nz, 0, 1)
    body = sand[None, None, :] * (0.80 + 0.30 * lam[..., None]) * (1 + 0.12 * grain[..., None]) * (1 - 0.38 * speck[..., None])
    mask = dome_mask(3)
    fu, fv = (xx - FACE_CX) / FACE_RX, (yy - FACE_CY) / FACE_RY
    s = np.sqrt(np.clip(1 - (fu / 1.12) ** 2, 0, 1))
    v0 = 0.22
    for k in range(1, LID_FRAMES + 1):
        c = k / float(LID_FRAMES)
        top = v0 - (1 - c) * 1.75 * s          # upper lid's edge (v up is negative)
        bot = v0 + (1 - c) * 1.45 * s
        d_top = (top - fv) * FACE_RY           # >0 inside the upper lid, px
        d_bot = (fv - bot) * FACE_RY
        d = np.maximum(d_top, d_bot)
        if k == LID_FRAMES:
            d = np.full_like(d, 50.0)
        a = np.clip(d * 0.9 + 0.5, 0, 1) * mask
        edge = np.exp(-(np.clip(d, 0, None) / 3.2) ** 2) * (d > -1)      # the lid's edge: a dark lip, lit above
        lid = body * (1 - 0.42 * edge[..., None])
        lash = np.exp(-((d_top - 4.5) / 2.0) ** 2)[..., None] * 0.10
        lid = lid * (1 + lash)
        if k == LID_FRAMES:                    # shut: one dark seam where the lids meet
            seam = np.exp(-((fv - v0) * FACE_RY / 2.2) ** 2) * np.clip(s * 1.3, 0, 1)
            lid = body * (1 - 0.45 * seam[..., None])
        img = np.dstack([np.clip(lid, 0, 255), a * 255])
        Image.fromarray(img.astype(np.uint8)).save(os.path.join(out, "Lid_%d.png" % k))

    # --- Dimple: a shallow dish, dark on the sun side's inner wall, lit on the far wall, a speck of glass at the bottom
    du, dv = (xx - BASE_CX) / 70.0, (yy - BASE_CY) / 30.0
    rr = np.hypot(du, dv)
    inside = np.clip((1 - rr) * 6, 0, 1)
    wall = np.clip(rr, 0, 1) ** 1.6 * inside
    side = (-du * 0.62 - dv * 0.78)            # +1 on the upper-left wall (in shade), -1 on the lower-right (lit)
    dark = np.clip(side, 0, 1) * wall * 0.66 + inside * 0.10
    lit = np.clip(-side, 0, 1) * wall * 0.62
    rim = np.exp(-((rr - 1.0) / 0.07) ** 2) * np.clip(-side + 0.3, 0, 1) * 0.30
    dim = np.zeros((ART, ART, 4), np.float32)
    a_d, a_l = dark, np.clip(lit + rim, 0, 1)
    a = np.clip(a_d + a_l, 0, 1)
    colr = (np.array([104, 92, 78], np.float32)[None, None] * a_d[..., None] + np.array([255, 248, 228], np.float32)[None, None] * a_l[..., None]) / np.maximum(a[..., None], 1e-4)
    dim[..., :3] = colr
    dim[..., 3] = a * 255
    sp = np.hypot((xx - BASE_CX) / 11.0, (yy - BASE_CY - 1) / 6.5)      # the top of the dome, just showing
    spa = np.clip((1 - sp) * 3, 0, 1)
    spc = np.array([214, 232, 232], np.float32) * (0.82 + 0.25 * np.clip(-(xx - BASE_CX) / 9.0 - (yy - BASE_CY) / 5.5, -1, 1)[..., None])
    dim[..., :3] = dim[..., :3] * (1 - spa[..., None]) + np.clip(spc, 0, 255) * spa[..., None]
    dim[..., 3] = np.clip(dim[..., 3] + spa * 235, 0, 255)
    Image.fromarray(dim.astype(np.uint8)).save(os.path.join(out, "Dimple.png"))

    # --- Run: grains of sand on their way down the dish (drawn shrinking toward the middle)
    run = np.zeros((ART, ART, 4), np.float32)
    run[..., :3] = np.array([236, 224, 196], np.float32)
    acc = np.zeros((ART, ART), np.float32)
    for kk in range(54):
        a0 = rng.uniform(0, math.tau)
        r0 = rng.uniform(0.55, 1.0)
        ln = rng.uniform(0.08, 0.2)
        for j in range(8):
            rj = r0 - ln * j / 8.0
            px, py = BASE_CX + math.cos(a0) * rj * 74, BASE_CY + math.sin(a0) * rj * 32
            acc += np.exp(-(((xx - px) / 1.5) ** 2 + ((yy - py) / 1.2) ** 2)) * (0.35 + 0.65 * j / 8.0)
    run[..., 3] = np.clip(acc, 0, 1) * 200
    Image.fromarray(run.astype(np.uint8)).save(os.path.join(out, "Run.png"))
    return out


# ---------------------------------------------------------------- compositing (the film; the game draws the same quads) -
def sink_width(scale: float) -> float:
    """The dome's width while its height is `scale`: it flattens into the sand more than it narrows."""
    return 1.0 - (1.0 - SINK_WIDTH) * (1.0 - scale) / (1.0 - SINK_SCALE)


def eye_layers(pose):
    """pose -> list of (texture name, centre x, centre y, ax, ay, bx, by, alpha) in art px, y DOWN, the half-axes of each quad.
    The same list, in the same order, is what RM_WatcherEyeDraw.cs draws."""
    out = []
    H = ART / 2.0
    lid, scale, alpha, dimple, run = pose["lid"], pose["scale"], pose["alpha"], pose["dimple"], pose["run"]
    if dimple > 0.003:
        out.append(("Dimple", 128, 128, H, 0, 0, H, dimple))
    if run >= 0:
        s = 1.0 - 0.6 * run
        out.append(("Run", BASE_CX + (128 - BASE_CX) * s, BASE_CY + (128 - BASE_CY) * s, H * s, 0, 0, H * s, math.sin(math.pi * min(1.0, run * 1.15)) * 0.9))
    if alpha <= 0.003:
        if pose.get("twinkle", 0) > 0.01:
            g = 13.0 * pose["twinkle"]
            out.append(("Glint", BASE_CX - 2, BASE_CY - 1, g, 0, 0, g, pose["twinkle"]))
        return out

    wide = sink_width(scale)

    def sink(px, py):
        return BASE_CX + (px - BASE_CX) * wide, BASE_CY + (py - BASE_CY) * scale

    cx, cy = sink(128, 128)
    out.append(("Base", cx, cy, H * wide, 0, 0, H * scale, alpha))
    if lid < 0.999:
        x, y, ax, ay, bx, by = pupil_frame(pose["x"], pose["y"])
        px, py = sink(FACE_CX + x * FACE_RX, FACE_CY - y * FACE_RY)
        flat = 0.82                           # the dome's face is wider than tall
        ia = (0.16 + 0.84 * pose["attention"]) * alpha
        ri = IRIS_R
        out.append(("Iris", px, py, ax * ri * wide, -ay * ri * flat * scale, bx * ri * wide, -by * ri * flat * scale, ia))
        rp = PUPIL_R * pose["dilate"]
        out.append(("Pupil", px, py, ax * rp * wide, -ay * rp * flat * scale, bx * rp * wide, -by * rp * flat * scale, (0.30 + 0.70 * pose["attention"]) * alpha))
        out.append(("Shine", cx, cy, H * wide, 0, 0, H * scale, alpha * 0.85))
        g = 9.5 * scale * (0.7 + 0.3 * pose["dilate"])
        out.append(("Glint", px - 8.0 * scale, py - 7.0 * scale, g, 0, 0, g, (0.25 + 0.75 * pose["attention"]) * alpha))
    k = int(math.floor(lid * LID_FRAMES + 0.5))
    if k >= 1:
        out.append(("Lid_%d" % min(k, LID_FRAMES), cx, cy, H * wide, 0, 0, H * scale, alpha))
    return out


_TEX = {}


def tex(name):
    from PIL import Image
    if name not in _TEX:
        _TEX[name] = Image.open(os.path.join(EYE, name + ".png")).convert("RGBA")
    return _TEX[name]


def draw_layers(canvas, layers, ox, oy, px_per_art):
    """Composite quads on a PIL RGBA canvas. (ox, oy) = canvas px of the art's top-left corner."""
    from PIL import Image
    np = _np()
    for name, cx, cy, ax, ay, bx, by, alpha in layers:
        t = tex(name)
        n = t.size[0]
        # destination quad: centre +- a +- b (canvas px). inverse affine maps canvas px -> texture px.
        k = px_per_art
        ccx, ccy = ox + cx * k, oy + cy * k
        A = (ax * k, ay * k)
        B = (bx * k, by * k)
        det = A[0] * B[1] - A[1] * B[0]
        if abs(det) < 1e-6:
            continue
        ext = abs(A[0]) + abs(B[0]), abs(A[1]) + abs(B[1])
        x0, y0 = int(math.floor(ccx - ext[0])) - 1, int(math.floor(ccy - ext[1])) - 1
        w, h = int(math.ceil(ext[0] * 2)) + 3, int(math.ceil(ext[1] * 2)) + 3
        # canvas (x,y) -> local (p,q) in [-1,1]: [x-ccx, y-ccy] = p*A + q*B ; texture u = (p+1)/2*n, v = (q+1)/2*n
        ia, ib = B[1] / det, -B[0] / det
        ic, idd = -A[1] / det, A[0] / det
        dx0, dy0 = x0 + 0.5 - ccx, y0 + 0.5 - ccy
        h2 = n / 2.0
        coef = (ia * h2, ib * h2, (ia * dx0 + ib * dy0 + 1) * h2, ic * h2, idd * h2, (ic * dx0 + idd * dy0 + 1) * h2)
        patch = t.transform((w, h), Image.AFFINE, coef, resample=Image.BILINEAR)
        # outside the texture PIL repeats nothing (transparent) only if we mask it ourselves
        pa = np.array(patch).astype(np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        uu = coef[0] * xx + coef[1] * yy + coef[2]
        vv = coef[3] * xx + coef[4] * yy + coef[5]
        ok = (uu >= 0) & (uu < n) & (vv >= 0) & (vv < n)
        pa[..., 3] *= ok * alpha
        canvas.alpha_composite(Image.fromarray(pa.astype(np.uint8)), (x0, y0)) if x0 >= 0 and y0 >= 0 else _safe_comp(canvas, pa, x0, y0)


def _safe_comp(canvas, pa, x0, y0):
    from PIL import Image
    np = _np()
    cx0, cy0 = max(0, -x0), max(0, -y0)
    pa = pa[cy0:, cx0:]
    if pa.shape[0] > 0 and pa.shape[1] > 0:
        canvas.alpha_composite(Image.fromarray(pa.astype(np.uint8)), (max(0, x0), max(0, y0)))


# ---------------------------------------------------------------- the piinnok's whole cycle (film's stand-in for the job) -
FLINCH_CELLS = 6.0
WATCH_CELLS = 19.0
DRAW_CELLS = 1.25        # adult drawSize


class Piinnok:
    def __init__(self, seed, x, z):
        self.eye = Eye(seed)
        self.seed, self.x, self.z = seed, x, z
        self.hidden = False
        self.hide_tick = -10000
        self.rise_tick = -10000
        self.hidden_until = 0

    def step(self, now, wx, wz):
        dx, dz = wx - self.x, wz - self.z
        dist = math.hypot(dx, dz)
        if now % 15 == 0:                       # the watch job's step
            if not self.hidden and dist <= FLINCH_CELLS:
                self.hidden, self.hide_tick = True, now - hide_from(now - self.rise_tick)
                self.hidden_until = now + 300 + int(hash01(self.seed, now) * 400)
            elif self.hidden and dist > FLINCH_CELLS and now >= self.hidden_until:
                self.hidden, self.rise_tick = False, now - rise_from(now - self.hide_tick)
        glance = None
        if not self.hidden:
            glance = rise_pose(now - self.rise_tick)[4] if now - self.rise_tick < OPEN_END else None
        self.eye.step(now, (not self.hidden) and dist <= WATCH_CELLS, dx, dz, glance)

    def pose(self, now):
        e = self.eye
        p = dict(x=e.x, y=e.y, attention=e.attention, dilate=e.dilate, lid=e.blink(now), scale=1.0, alpha=1.0, dimple=0.0, run=-1.0, twinkle=0.0)
        if self.hidden:
            t = now - self.hide_tick
            lid, scale, alpha, dimple, run = hide_pose(t)
            p.update(lid=max(p["lid"], lid), scale=scale, alpha=alpha, dimple=dimple, run=run)
            ph = ((now + self.seed * 37) % TWINKLE_PERIOD) / 18.0
            p["twinkle"] = math.sin(math.pi * ph) if ph < 1 else 0.0
        elif now - self.rise_tick < OPEN_END:
            lid, scale, alpha, dimple, _ = rise_pose(now - self.rise_tick)
            p.update(lid=max(p["lid"], lid), scale=scale, alpha=alpha, dimple=dimple)
        return p


def make_ground(w, h, ppc, seed=5):
    """Deep Stillsand sand: pale, smooth, faintly mottled (colour sampled from a live capture of the nub field)."""
    np = _np()
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(seed)
    base = np.array([211, 199, 173], np.float32)
    lo = rng.normal(0, 1, (h // 8 + 2, w // 8 + 2)).astype(np.float32)
    lo = np.array(Image.fromarray(np.clip(lo * 50 + 128, 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(ppc * 0.9))).astype(np.float32) / 128 - 1
    fine = rng.normal(0, 1, (h, w)).astype(np.float32) * 0.012
    g = base[None, None] * (1 + 0.05 * lo[..., None] + fine[..., None])
    return Image.fromarray(np.clip(np.dstack([g, np.full((h, w), 255, np.float32)]), 0, 255).astype(np.uint8), "RGBA")


def draw_walker(canvas, cx, cy, ppc, step_phase, facing):
    """A small robed figure, about a cell tall, RimWorld-like: body blob, head, a soft shadow."""
    from PIL import Image, ImageDraw
    s = ppc
    im = Image.new("RGBA", (int(s * 2), int(s * 2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ox, oy = s, s
    bob = math.sin(step_phase) * s * 0.03
    d.ellipse([ox - s * 0.30, oy + s * 0.22, ox + s * 0.42, oy + s * 0.46], fill=(60, 50, 40, 70))
    d.ellipse([ox - s * 0.30, oy - s * 0.18 + bob, ox + s * 0.30, oy + s * 0.42 + bob], fill=(92, 64, 42, 255), outline=(40, 28, 18, 255))
    d.ellipse([ox - s * 0.25, oy - s * 0.52 + bob, ox + s * 0.25, oy - s * 0.04 + bob], fill=(110, 78, 50, 255), outline=(40, 28, 18, 255))
    fx, fy = facing
    hx, hy = ox + fx * s * 0.07, oy - s * 0.27 + bob - fy * s * 0.05
    if fy < 0.6:
        d.ellipse([hx - s * 0.16, hy - s * 0.12, hx + s * 0.16, hy + s * 0.14], fill=(18, 12, 10, 255))
        for e in (-1, 1):
            ex = hx + e * s * 0.07
            d.ellipse([ex - s * 0.035, hy - s * 0.02, ex + s * 0.035, hy + s * 0.05], fill=(255, 190, 60, 255))
    canvas.alpha_composite(im, (int(cx - s), int(cy - s)))


def field():
    """Seven nubs round (0,0), three alive (the game's nub field: 8-12 nubs, 2-3 piinnok among them)."""
    alive = [(-2.5, 1.5), (2.0, 2.5), (0.5, -2.5)]
    dead = [(-0.5, 3.5, "A", 1.05), (3.5, -0.5, "B", 0.95), (-3.5, -1.5, "A", 0.9), (0.0, 0.5, "A", 1.1)]
    return alive, dead


def walker_path():
    """Cells per tick ~0.047 (a walking pawn, 2.8 cells a second). Round the field once at 10.5 cells, then straight through it."""
    pts = []
    R = 10.5
    speed = 0.047
    n = int(math.tau * R / speed)
    for i in range(n + 1):
        a = math.pi * 0.75 - i / float(n) * math.tau        # starts upper-left, goes clockwise
        pts.append((math.cos(a) * R, math.sin(a) * R))
    x, z = pts[-1]
    tx, tz = -x, -z                                         # through the middle and out the other side
    d = math.hypot(tx - x, tz - z)
    m = int(d / speed)
    for i in range(1, m + 1):
        pts.append((x + (tx - x) * i / m, z + (tz - z) * i / m))
    for i in range(1, int(4.0 / speed)):                    # on, four cells further, then stands and looks back
        pts.append((tx + (tx / R) * speed * i, tz + (tz / R) * speed * i))
    last = pts[-1]
    pts += [last] * 760                                     # stands while they come up again
    return pts


def film(outdir, ppc=48, every=2, view=(23.5, 22.5), ffmpeg=None, keep=10):
    from PIL import Image
    os.makedirs(outdir, exist_ok=True)
    W, Hh = int(view[0] * ppc), int(view[1] * ppc)
    W -= W % 2
    Hh -= Hh % 2
    ground = make_ground(W, Hh, ppc)
    alive, dead = field()
    eyes = [Piinnok(101 + 17 * i, x, z) for i, (x, z) in enumerate(alive)]
    path = walker_path()
    nubs = {k: Image.open(os.path.join(HERE, "Textures", "Things", "Plant", "RM_LightPipeNub", "RM_LightPipeNub%s.png" % k)).convert("RGBA") for k in "AB"}

    def to_px(x, z):
        return W / 2.0 + x * ppc, Hh / 2.0 - z * ppc

    frame = 0
    log = []
    proc = None
    if ffmpeg:
        import subprocess
        proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, Hh), "-framerate", str(60 // every),
                                 "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", os.path.join(outdir, "film.mp4")], stdin=subprocess.PIPE)
    for now, (wx, wz) in enumerate(path):
        for e in eyes:
            e.step(now, wx, wz)
        if now % every:
            continue
        can = ground.copy()
        things = []
        for (x, z, kind, size) in dead:
            things.append((z, "nub", (x, z, kind, size)))
        for e in eyes:
            things.append((e.z, "eye", e))
        things.append((wz - 0.01, "walker", None))
        for z, what, o in sorted(things, key=lambda t: -t[0]):      # north first: the south draws in front
            if what == "nub":
                x, z, kind, size = o
                s = int(size * ppc)
                cx, cy = to_px(x, z)
                can.alpha_composite(nubs[kind].resize((s, s), Image.LANCZOS), (int(cx - s / 2), int(cy - s / 2)))
            elif what == "eye":
                cx, cy = to_px(o.x, o.z)
                k = DRAW_CELLS * ppc / ART
                draw_layers(can, eye_layers(o.pose(now)), cx - 128 * k, cy - 128 * k, k)
            else:
                cx, cy = to_px(wx, wz)
                prev = path[max(0, now - 1)]
                fx, fz = wx - prev[0], wz - prev[1]
                moving = math.hypot(fx, fz) > 1e-6
                n = math.hypot(fx, fz) or 1.0
                face = (fx / n, fz / n) if moving else (-wx / (math.hypot(wx, wz) or 1), -wz / (math.hypot(wx, wz) or 1))
                draw_walker(can, cx, cy, ppc, now * 0.35 if moving else 0.0, face)
        rgb = can.convert("RGB")
        if proc:
            proc.stdin.write(rgb.tobytes())
        busy = any(0 <= now - e.hide_tick < 130 or 0 <= now - e.rise_tick < 130 for e in eyes)
        if not proc or frame % keep == 0 or busy:
            for attempt in range(6):        # a Windows drive under WSL now and then refuses one write (ENOMEM); the next one passes
                try:
                    rgb.save(os.path.join(outdir, "f%05d.png" % frame))
                    break
                except OSError:
                    if attempt == 5:
                        raise
                    import time
                    time.sleep(0.5)
        log.append((frame, now, [(round(e.eye.x, 3), round(e.eye.y, 3), e.hidden) for e in eyes]))
        frame += 1
    if proc:
        proc.stdin.close()
        proc.wait()
    with open(os.path.join(outdir, "film_log.txt"), "w") as f:
        for row in log:
            f.write("%d\t%d\t%s\n" % row)
    return frame


# ---------------------------------------------------------------- self-test ------------------------------------------
def kernel_table():
    """Fixed inputs -> outputs. The C# self-test (WatcherEyeFuzz) holds the same table."""
    rows = []
    for t in (0, 3, 8, 20, 45, 60, 200):
        rows.append(("hide", t) + tuple(round(v, 4) for v in hide_pose(t)))
    for t in (0, 10, 30, 40, 70, 90, 120):
        r = rise_pose(t)
        rows.append(("rise", t) + tuple(round(v, 4) for v in r[:4]) + (r[4],))
    for (x, y) in ((0, 0), (0.62, 0), (0, -0.5), (0.4, 0.4), (2, 0)):
        rows.append(("pupil", x, y) + tuple(round(v, 4) for v in pupil_frame(x, y)))
    for t in (-1, 0, 2, 4, 7, 9, 10):
        rows.append(("blink", t, round(blink_closure(t), 4)))
    for t in (-5, 0, 10, 20, 30, 40, 70, 90, 99, 100):
        rows.append(("hidefrom", t, hide_from(t)))
    for t in (-1, 0, 5, 12, 25, 40, 55, 58, 59, 300):
        rows.append(("risefrom", t, rise_from(t)))
    e = Eye(101)
    for now in range(0, 400):
        e.step(now, now >= 50, 9.0 - now * 0.02, 4.0)
        if now in (49, 60, 120, 399):
            rows.append(("eye", now, round(e.x, 4), round(e.y, 4), round(e.attention, 4), round(e.dilate, 4)))
    return rows


def selftest():
    fails = []

    def check(name, ok):
        if not ok:
            fails.append(name)

    # the dome is whole and open when nothing happens; shut and gone when it is under
    lid, scale, alpha, dimple, run = hide_pose(0)
    check("hide starts on a whole dome", scale == 1.0 and alpha == 1.0 and dimple == 0.0)
    lid, scale, alpha, dimple, run = hide_pose(SINK_END + 1)
    check("hide ends as a dimple", lid == 1.0 and alpha == 0.0 and dimple == 1.0 and abs(scale - SINK_SCALE) < 1e-6)
    check("the lid is shut before the dome is half down", hide_pose(SHUT_TICKS)[0] == 1.0 and hide_pose(SHUT_TICKS)[1] > 0.95)
    check("rise starts where hide ended", abs(rise_pose(0)[1] - SINK_SCALE) < 1e-6 and rise_pose(0)[0] == 1.0 and rise_pose(0)[3] == 1.0)
    r = rise_pose(OPEN_END)
    check("rise ends open and whole", r[0] == 0.0 and r[1] == 1.0 and r[2] == 1.0 and r[3] == 0.0 and r[4] is None)
    g = [rise_pose(t)[4] for t in range(SLIT_HOLD_START, SLIT_HOLD_END)]
    check("it looks one way and then the other through a slit", min(g) < -0.3 and max(g) > 0.3)
    # a hide in the middle of a rise, and a rise in the middle of a hide, start where the dome is: no jump of height or lid
    for t in range(0, OPEN_END):
        was, now_ = rise_pose(t), hide_pose(hide_from(t))
        check("hide from a rise at %d keeps the height" % t, abs(was[1] - now_[1]) < 0.09)
        check("hide from a rise at %d does not open the lid" % t, now_[0] >= was[0] - 0.13)
    for t in range(0, SINK_END + 1):
        was, now_ = hide_pose(t), rise_pose(rise_from(t))
        check("rise from a hide at %d keeps the height" % t, abs(was[1] - now_[1]) < 0.09)
        check("rise from a hide at %d: a dome that still stands is not made to vanish" % t, was[1] < 0.3 or now_[2] > 0.9)
    check("a settled state starts at the beginning", hide_from(OPEN_END) == 0 and hide_from(100000) == 0 and rise_from(SINK_END + 1) == 0 and rise_from(100000) == 0)
    # the pupil never leaves the dome, is round in the middle and squeezed at the rim
    for i in range(200):
        a = i * 0.37
        for k in (0.0, 0.3, 0.62, 0.97, 3.0):
            x, y, ax, ay, bx, by = pupil_frame(math.cos(a) * k, math.sin(a) * k)
            check("pupil inside", math.hypot(x, y) <= 0.9701)
            check("tangent full", abs(math.hypot(bx, by) - 1) < 1e-6)
            check("radial squeezed", math.hypot(ax, ay) <= 1.0 + 1e-6 and (k < 0.5 or math.hypot(ax, ay) < 0.9))
    # an eye ends up looking at its target, on the target's side
    e = Eye(5)
    for now in range(600):
        e.step(now, True, -8.0, 3.0)
    check("looks toward the walker", e.x < -0.4 and e.y > 0.1 and e.attention == 1.0)
    for now in range(600, 900):
        e.step(now, False, 0, 0)
    check("rests when nobody is there", math.hypot(e.x, e.y) < 0.02 and e.attention == 0.0)
    # near is wider than far
    a, b = Eye(1), Eye(1)
    for now in range(300):
        a.step(now, True, 16.0, 0.0)
        b.step(now, True, 6.6, 0.0)
    check("widens when somebody is close", b.dilate > a.dilate * 1.4)
    # a blink comes now and then
    e = Eye(9)
    blinks = 0
    was = 0.0
    for now in range(6000):
        e.step(now, True, 9, 0)
        c = e.blink(now)
        blinks += 1 if (c >= 1.0 and was < 1.0) else 0
        was = c
    check("blinks now and then (%d in 6000 ticks)" % blinks, 10 <= blinks <= 40)
    table = ["\t".join(str(v) for v in row) for row in kernel_table()]
    for line in table:
        print("TABLE\t" + line)
    twin = os.path.join(HERE, "..", "Watchers", "Source", "SelfTest", "WatcherEyeFuzz.cs")
    if os.path.exists(twin):
        held = open(twin, encoding="utf-8").read().split("// BEGIN TABLE")[-1].split("// END TABLE")[0]
        held = [ln for ln in held.replace("\r", "").split("\n") if "\t" in ln]
        check("the C# self-test holds this kernel's table (WatcherEyeFuzz.cs; paste the TABLE lines there)", held == table)
        for name, val in (("LookReach", LOOK_REACH), ("SinkScale", SINK_SCALE), ("SinkWidthEnd", SINK_WIDTH), ("SinkEnd", SINK_END), ("OpenEnd", OPEN_END), ("LidFrames", LID_FRAMES)):
            src = open(os.path.join(HERE, "..", "Watchers", "Source", "Kernel", "RM_WatcherEyeKernel.cs"), encoding="utf-8").read()
            import re
            m = re.search(r"\b%s = ([0-9.]+)" % name, src)
            check("C# kernel constant %s equals the film's" % name, m is not None and abs(float(m.group(1)) - val) < 1e-9)
    print("piinnok_eye selftest: %s" % ("PASS" if not fails else "FAIL " + "; ".join(sorted(set(fails)))))
    return 0 if not fails else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="The piinnok's eye: its pictures, its offline film and the check of its motion.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("textures", help="write the eye's pictures")
    p.add_argument("folder", nargs="?", default=EYE)
    p = sub.add_parser("film", help="write the frames of the offline film")
    p.add_argument("outdir")
    p.add_argument("ppc", nargs="?", type=int, default=48)
    sub.add_parser("selftest", help="check the motion (what no word does too)")
    args = ap.parse_args()
    if args.cmd == "textures":
        print(make_textures(args.folder))
    elif args.cmd == "film":
        print("frames", film(args.outdir, args.ppc, ffmpeg=os.environ.get("FFMPEG")))
    else:
        sys.exit(selftest())
