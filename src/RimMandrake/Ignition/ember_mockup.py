#!/usr/bin/env python3
"""ember_mockup.py -- offline mock-ups of Ignition's Embers (his official ruling, 2026-12-15 9:42 AM PST), drawn before
any C# changes, so he can look at the paths and the look first.

His ruling, as rules (the brief of line RIMMANDRAKE_IGNITION_EMBERS_HIS_OFFICIAL_RULING_OF_9_42_AM):
  an ember is a little glowing bit of ORANGE (a hot core, a short bright streak along its path, a pale smoke trail
  is fine); only wood fires shed them; with no wind they rise on erratic paths and wink out, none lands; with wind
  some rise and wink out and some fly a parabola that touches down on a cell at risk, where the cells at risk (the
  mod's own spread roll) define where the landing parabolas go; the motion is always somewhat erratic with a net wind
  influence, and many wink out along the way.

The model drawn here (each piece is a proposal the C# port follows once he approves the look):
  rise ember   leaves the flame top in the fire's updraft, lifts (height draws up the screen), takes the air's speed
               within TAU seconds, wanders on smooth noise (sums of sines: no per-tick jumps), winks out in the air.
  arc ember    stands for one spread roll on a cell at risk: a parabola from the flame top to a point in that cell,
               the wander enveloped by sin(pi u) so it still meets the cell; it glows on the ground a moment where it
               touched down; if that roll caught, a flare and a young flame grow at the touchdown point.
  dud arc      flies the same kind of parabola toward a cell at risk and winks out on the way (decoration: it never
               touches down, so "an ember landed there" always means "that cell was rolled").
  Wind speed drawn: AIR_CELLS_PER_S_PER_STRENGTH cells per second per unit of Ignition's wind strength (RM_WindLevels:
  Ordinary 3, Gust 7, Gale 18). This is the visible air the embers ride; the kernel's spotting reach stays its own.

Every animation loops: births repeat with the loop's period, so an ember born near the end continues at the start.

    python3 src/RimMandrake/Ignition/ember_mockup.py --bg <campfire walk capture png> --out <dir> [--scenes a,b] [--stills]

The background is a real capture of the Jawa sand at the game's play zoom (28 px per cell, measured on the capture's
1-cell selection box); the close zoom is the same capture enlarged 2x (56 px per cell). Night is that sand multiplied
by NIGHT_TINT, an estimate (no night capture of this sand existed on 2026-12-15).
"""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np
from PIL import Image

FPS = 30
PPC_PLAY = 28.0                      # px per cell of the background capture (measured: the 1-cell selection box)
HEIGHT_TO_SCREEN = 0.6               # one cell of height draws this many cells up the screen
AIR_CELLS_PER_S_PER_STRENGTH = 0.38  # proposal: Ordinary 3 -> 1.1 cells/s, Gust 7 -> 2.7, strength 14 -> 5.3, Gale 18 -> 6.8
TAU = 0.25                           # s for a rising ember to take the air's speed (a light ember follows the air)
NIGHT_TINT = np.array([0.36, 0.40, 0.50])  # estimate of RimWorld's outdoor night light on ground (see the docstring)

# the colours of an ember (0..255): never green, never a dim red dot
CORE_HOT = np.array([255.0, 244.0, 205.0])   # yellow-white core
BODY_HOT = np.array([255.0, 150.0, 30.0])    # orange body
BODY_COOL = np.array([240.0, 105.0, 18.0])   # deeper orange as it cools (still orange: hue ~25 degrees)
HALO = np.array([255.0, 120.0, 20.0])
SMOKE = np.array([222.0, 216.0, 206.0])      # the pale smoke trail he allowed

SCENES = {
    # name: wind strength, wind bearing (deg, 0 = east, 90 = north), zoom (px per cell), night, landing-arc plan
    "calm_day": dict(wind=0.0, bearing=0.0, ppc=56, night=False, fire=(7.0, 3.2), cells=(14, 9), secs=4.0),
    "calm_night": dict(wind=0.0, bearing=0.0, ppc=56, night=True, fire=(7.0, 3.2), cells=(14, 9), secs=4.0),
    "light_wind_day": dict(wind=3.0, bearing=0.0, ppc=56, night=False, fire=(4.0, 3.5), cells=(14, 9), secs=4.0,
                           risk=[(5, 4), (6, 3)], arcs_per_s=0.5, duds_per_arc=2.0,
                           grass=[(5, 4), (6, 3), (5, 2), (7, 4), (6, 5)]),
    "strong_wind_day": dict(wind=14.0, bearing=8.0, ppc=56, night=False, fire=(2.5, 3.5), cells=(14, 9), secs=4.0,
                            risk=[(5, 4), (6, 4), (7, 5), (8, 4)], arcs_per_s=1.5, duds_per_arc=3.0,
                            grass=[(5, 4), (6, 4), (7, 5), (8, 4), (5, 2), (7, 3), (9, 5), (6, 6)]),
    "at_risk_day": dict(wind=9.0, bearing=20.0, ppc=56, night=False, fire=(2.5, 2.5), cells=(14, 9), secs=6.0,
                        risk=[(5, 3), (6, 5), (7, 4), (8, 6)], arcs_per_s=0.8, duds_per_arc=3.0, catch=((7, 4), 2.2),
                        grass=[(5, 3), (6, 5), (7, 4), (8, 6), (6, 3), (9, 5), (8, 7), (7, 6)]),
    "at_risk_night": dict(wind=9.0, bearing=20.0, ppc=56, night=True, fire=(2.5, 2.5), cells=(14, 9), secs=6.0,
                          risk=[(5, 3), (6, 5), (7, 4), (8, 6)], arcs_per_s=0.8, duds_per_arc=3.0, catch=((7, 4), 2.2),
                          grass=[(5, 3), (6, 5), (7, 4), (8, 6), (6, 3), (9, 5), (8, 7), (7, 6)]),
    "strong_wind_play_zoom": dict(wind=14.0, bearing=8.0, ppc=28, night=False, fire=(5.0, 9.0), cells=(32, 20), secs=4.0,
                                  risk=[(8, 9), (9, 10), (10, 9), (11, 10)], arcs_per_s=1.0, duds_per_arc=3.0,
                                  grass=[(8, 9), (9, 10), (10, 9), (11, 10), (9, 8), (12, 9), (10, 11), (13, 10)]),
}


# ------------------------------------------------------------------ drawing primitives (float RGB canvas, 0..255)
def splat(canvas, x, y, sigma, color, amount, additive):
    """A round soft dot (gaussian) at pixel (x, y): additive light, or paint laid over (alpha)."""
    if amount <= 0.0:
        return
    sigma = max(0.55, sigma)
    r = int(math.ceil(3.0 * sigma))
    h, w, _ = canvas.shape
    x0, x1 = max(0, int(x) - r), min(w, int(x) + r + 2)
    y0, y1 = max(0, int(y) - r), min(h, int(y) + r + 2)
    if x0 >= x1 or y0 >= y1:
        return
    gx = np.exp(-((np.arange(x0, x1) + 0.5 - x) ** 2) / (2 * sigma * sigma))
    gy = np.exp(-((np.arange(y0, y1) + 0.5 - y) ** 2) / (2 * sigma * sigma))
    g = np.outer(gy, gx)
    patch = canvas[y0:y1, x0:x1]
    if additive:
        patch += g[..., None] * (np.asarray(color) * amount)
    else:
        a = np.clip(g * amount, 0.0, 1.0)[..., None]
        patch *= (1.0 - a)
        patch += a * np.asarray(color)


class Smooth:
    """Smooth noise in time: a sum of sines with fixed random frequencies and phases (no per-tick random jumps)."""

    def __init__(self, rng, fmin, fmax, n=3):
        self.f = rng.uniform(fmin, fmax, n)
        self.p = rng.uniform(0, 2 * math.pi, n)
        self.w = rng.uniform(0.5, 1.0, n)
        self.w /= self.w.sum()

    def __call__(self, t):
        return float(np.sum(self.w * np.sin(2 * math.pi * self.f * t + self.p)))


# ------------------------------------------------------------------ embers
class Ember:
    """One ember: pos(age) -> ground x, y and height (cells); glow(age) -> 0..1 (0 = winked out or not drawn)."""

    def __init__(self, rng, kind, birth, src, wind_v, target=None, dud_at=None, ppc=56.0):
        self.kind, self.birth, self.src, self.wind_v = kind, birth, np.array(src, float), np.array(wind_v, float)
        self.rng = rng
        self.nx, self.ny, self.nh = Smooth(rng, 0.8, 3.2), Smooth(rng, 0.8, 3.2), Smooth(rng, 1.0, 3.5)
        self.fl1, self.fl2 = Smooth(rng, 4.0, 9.0, 2), Smooth(rng, 9.0, 15.0, 2)
        self.base = rng.uniform(0.80, 1.0)
        self.size = rng.uniform(0.85, 1.25)
        self.smoky = rng.random() < 0.65
        self.launch_off = np.array([rng.normal(0, 0.12), rng.normal(0, 0.06)])
        wind_speed = float(np.hypot(*self.wind_v))
        if kind == "rise":
            # many short lives, a few long: the wink-out along the way
            self.life = min(2.4, 0.30 + rng.exponential(0.65 if wind_speed < 0.5 else 0.55))
            self.lift = rng.uniform(2.2, 5.0) * (1.0 / (1.0 + 0.15 * wind_speed))   # a strong wind lays the updraft over
            self.lift_t = rng.uniform(0.5, 0.9)
            self.wander = rng.uniform(0.25, 0.45) + 0.02 * wind_speed
            self.kick = np.array([rng.normal(0, 0.35), rng.normal(0, 0.25)])           # the pop out of the wood
            self.landed_at = None
        else:
            self.target = np.array(target, float) + np.array([rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)])
            d = float(np.hypot(*(self.target - self.src)))
            self.dist = d
            speed = max(1.2, 0.85 * wind_speed)
            self.life = float(np.clip(d / speed, 0.45, 1.8)) * rng.uniform(0.9, 1.15)
            self.apex = 0.55 + 0.22 * d * rng.uniform(0.8, 1.2)
            self.wander = rng.uniform(0.10, 0.20) + 0.025 * d
            self.dud_at = dud_at           # share of the flight where a dud winks out (None: it lands)
            self.ground_glow = rng.uniform(0.35, 0.75)   # s it glows on the ground after touchdown
            self.landed_at = None if dud_at is not None else self.target

    # height starts at the flame top
    FLAME_TOP = 0.45

    def pos(self, age):
        if self.kind == "rise":
            t = max(0.0, age)
            drift = self.wind_v * (t - TAU * (1.0 - math.exp(-t / TAU)))
            kick = self.kick * (1.0 - math.exp(-t / 0.15)) * 0.25
            env = t / (t + 0.25)
            wob = self.wander * env * np.array([self.nx(t), self.ny(t)])
            xy = self.src + self.launch_off + drift + kick + wob
            h = self.FLAME_TOP + self.lift * (1.0 - math.exp(-t / self.lift_t)) + 0.12 * env * self.nh(t)
            return xy, h
        u = float(np.clip(age / self.life, 0.0, 1.0))
        e = u ** 1.15                                   # the wind speeds it up a little after the lift-off
        line = self.target - self.src - self.launch_off
        xy = self.src + self.launch_off + line * e
        perp = np.array([-line[1], line[0]]) / max(1e-6, np.hypot(*line))
        env = math.sin(math.pi * u)
        xy = xy + perp * (self.wander * env * self.nx(age)) + line / max(1e-6, np.hypot(*line)) * (0.4 * self.wander * env * self.ny(age))
        h = self.FLAME_TOP * (1.0 - u) + 4.0 * self.apex * u * (1.0 - u) + 0.10 * env * self.nh(age)
        return xy, max(0.0, h)

    def end_of_flight(self):
        if self.kind == "rise":
            return self.life
        return self.life * (self.dud_at if self.dud_at is not None else 1.0)

    def glow(self, age):
        """0..1 in flight: hot at launch, cooling, flickering on smooth noise, a quick flick and wink at the end."""
        end = self.end_of_flight()
        if age < 0.0 or age > end:
            return 0.0
        fade_in = min(1.0, age / 0.05)
        cool = 1.0 - 0.30 * (age / max(end, 1e-6))
        flick = 1.0 + 0.16 * self.fl1(age) + 0.08 * self.fl2(age)
        left = end - age
        wink = 1.0
        if self.landed_at is None or self.kind == "rise":
            if left < 0.10:                           # the wink: a flick brighter, then gone in 3 frames
                wink = 1.15 * (left / 0.10) ** 0.7 if left < 0.07 else 1.15
        return float(np.clip(self.base * fade_in * cool * flick * wink, 0.0, 1.0))


def build_embers(sc, rng):
    secs = sc["secs"]
    wind = sc["wind"] * AIR_CELLS_PER_S_PER_STRENGTH
    b = math.radians(sc["bearing"])
    wind_v = (wind * math.cos(b), wind * math.sin(b))
    src = np.array(sc["fire"], float) + 0.5
    embers = []
    # rise embers: a steady trickle plus pops (a log cracks: 3 to 6 at once); more in wind (EmberRate's 1 + 0.055 s)
    rate = 12.0 * (1.0 + 0.055 * sc["wind"])
    t = 0.0
    while True:
        t += rng.exponential(1.0 / rate)
        if t >= secs:
            break
        embers.append(Ember(rng, "rise", t, src, wind_v))
    t = 0.0
    while True:
        t += rng.exponential(0.6)
        if t >= secs:
            break
        for _ in range(int(rng.integers(4, 9))):
            embers.append(Ember(rng, "rise", t + rng.uniform(0, 0.06), src, wind_v))
    # arcs: only in wind, only toward the cells at risk; each landing arc is one roll on its cell
    risk = sc.get("risk") or []
    landed = []
    if sc["wind"] > 0.0 and risk:
        n_land = max(1, int(round(sc["arcs_per_s"] * secs)))
        births = np.sort(rng.uniform(0.0, secs, n_land))
        for bt in births:
            cell = risk[int(rng.integers(0, len(risk)))]
            e = Ember(rng, "arc", float(bt), src, wind_v, target=(cell[0] + 0.5, cell[1] + 0.5))
            embers.append(e)
            landed.append(e)
        n_dud = int(round(n_land * sc["duds_per_arc"]))
        for _ in range(n_dud):
            cell = risk[int(rng.integers(0, len(risk)))]
            embers.append(Ember(rng, "arc", float(rng.uniform(0, secs)), src, wind_v,
                                target=(cell[0] + 0.5, cell[1] + 0.5), dud_at=float(rng.uniform(0.2, 0.9))))
    # the catch: the first landing arc on the catch cell after the catch time
    catch_ember = None
    if sc.get("catch"):
        cands = [e for e in landed if tuple(int(v) for v in np.floor(e.target)) == tuple(sc["catch"][0])]
        cands.sort(key=lambda e: e.birth)
        if not cands:
            cell = sc["catch"][0]
            e = Ember(rng, "arc", sc["catch"][1], src, wind_v, target=(cell[0] + 0.5, cell[1] + 0.5))
            embers.append(e)
            cands = [e]
        catch_ember = min(cands, key=lambda e: abs(e.birth - sc["catch"][1]))
    return embers, catch_ember, wind_v


# ------------------------------------------------------------------ the scene: ground, fuel, campfire
def make_background(bg_path, sc):
    img = Image.open(bg_path).convert("RGB")
    cw, ch = sc["cells"]
    ppc = sc["ppc"]
    W, H = int(cw * ppc), int(ch * ppc)
    scale = ppc / PPC_PLAY
    sw, sh = int(round(W / scale)), int(round(H / scale))
    # a clean stretch of the capture's sand (no label, no crater): measured by eye on the capture
    x0, y0 = 820, 330
    crop = img.crop((x0, y0, x0 + sw, y0 + sh))
    if scale != 1.0:
        crop = crop.resize((W, H), Image.LANCZOS)
    a = np.asarray(crop, dtype=np.float64).copy()
    if sc["night"]:
        a *= NIGHT_TINT
    return a


def to_px(sc, xy, h=0.0):
    ppc = sc["ppc"]
    H = sc["cells"][1] * ppc
    return xy[0] * ppc, H - (xy[1] + h * HEIGHT_TO_SCREEN) * ppc


def draw_grass(canvas, sc, cells, rng_seed=5):
    """Dry grass on the cells that can burn: thin tan blades (lit by the scene's light)."""
    rng = np.random.default_rng(rng_seed)
    ppc = sc["ppc"]
    light = NIGHT_TINT if sc["night"] else np.ones(3)
    for (cx, cy) in cells:
        for _ in range(30):
            bx, by = cx + rng.uniform(0.08, 0.92), cy + rng.uniform(0.05, 0.75)
            ln = rng.uniform(0.15, 0.32)
            lean = rng.uniform(-0.12, 0.12)
            col = np.array([214.0, 182.0, 108.0]) * rng.uniform(0.7, 1.05) * light
            for k in range(8):
                f = k / 7.0
                x, y = to_px(sc, (bx + lean * f * f, by + ln * f))
                splat(canvas, x, y, max(0.6, 0.022 * ppc * (1.0 - 0.5 * f)), col, 0.85, False)


def draw_flame(canvas, sc, xy, t, scale=1.0, seed=0):
    """A wood fire's flame: layered soft tongues that lick upward and flicker on smooth noise (drawn unlit: it glows
    at night). About 0.7 cells tall at scale 1."""
    ppc = sc["ppc"] * scale
    rng = np.random.default_rng(seed)
    tongues = [(rng.uniform(-0.16, 0.16), rng.uniform(0, 2 * math.pi), rng.uniform(3.0, 6.0), rng.uniform(0.75, 1.1))
               for _ in range(6)]
    x0, y0 = to_px(sc, xy, 0.0)
    splat(canvas, x0, y0 - 0.2 * ppc, 0.45 * ppc, HALO, 0.07, True)
    for dx, ph, f, tall in tongues:
        hgt = (0.50 + 0.14 * math.sin(2 * math.pi * f * t + ph)) * tall
        for k in range(10):
            q = k / 9.0
            sway = 0.05 * math.sin(2 * math.pi * f * 0.6 * t + ph + q * 4.0) * q
            x = x0 + (dx * (1 - 0.7 * q) + sway) * ppc
            y = y0 - (0.02 + hgt * q) * ppc
            col = np.array([255.0, 200.0, 70.0]) * (1 - q) + np.array([235.0, 80.0, 12.0]) * q
            splat(canvas, x, y, (0.075 - 0.05 * q) * ppc, col, 0.45 * (1 - 0.6 * q), False)
    splat(canvas, x0, y0 - 0.12 * ppc, 0.055 * ppc, CORE_HOT, 0.7, False)


def draw_campfire_base(canvas, sc, xy):
    ppc = sc["ppc"]
    light = NIGHT_TINT * 1.6 if sc["night"] else np.ones(3)   # the fire lights its own logs and stones a little
    cx, cy = to_px(sc, xy, 0.0)
    for i in range(9):
        a = 2 * math.pi * i / 9
        splat(canvas, cx + math.cos(a) * 0.36 * ppc, cy + math.sin(a) * 0.28 * ppc, 0.06 * ppc,
              np.array([74.0, 64.0, 54.0]) * light, 0.95, False)
    for a in (0.5, 2.1, 3.6, 5.0):
        for k in range(7):
            q = (k / 6.0 - 0.5) * 0.5
            splat(canvas, cx + math.cos(a) * q * ppc, cy + math.sin(a) * q * 0.8 * ppc, 0.05 * ppc,
                  np.array([52.0, 30.0, 16.0]) * light, 0.95, False)


# ------------------------------------------------------------------ one ember on a frame
def draw_ember(canvas, sc, e, age):
    ppc = sc["ppc"]
    zoom = math.sqrt(ppc / 56.0)
    end = e.end_of_flight()
    if age < 0.0:
        return
    if age > end:
        # touched down: a speck that glows on the ground a moment and cools (a landing arc only)
        if e.kind == "arc" and e.landed_at is not None:
            g_age = age - end
            if g_age < e.ground_glow:
                q = g_age / e.ground_glow
                g = (1.0 - q) ** 1.5 * (1.0 + 0.6 * math.exp(-g_age / 0.05))
                x, y = to_px(sc, e.target)
                col = BODY_HOT * (1 - q) + BODY_COOL * q
                splat(canvas, x, y, 3.2 * zoom, HALO, 0.10 * g, True)
                splat(canvas, x, y, 1.7 * zoom, col, min(1.0, 0.95 * g), False)
                splat(canvas, x, y, 0.9 * zoom, CORE_HOT, 0.8 * g * (1 - q), False)
        return
    g = e.glow(age)
    if g <= 0.0:
        return
    xy, h = e.pos(age)
    x, y = to_px(sc, xy, h)
    def path_px(span):
        """Pixel length of the path over the last span seconds (to sample a trail densely: no beads)."""
        bxy, bh = e.pos(max(0.0, age - span))
        bx, by = to_px(sc, bxy, bh)
        return math.hypot(x - bx, y - by)

    # the pale smoke trail: the path of the last 0.4 s, widening and fading behind
    if e.smoky:
        n = max(10, int(path_px(0.4) / 1.5))
        for k in range(1, n + 1):
            back = age - 0.4 * k / n
            if back < 0:
                break
            pxy, ph = e.pos(back)
            sx, sy = to_px(sc, pxy, ph)
            q = k / n
            splat(canvas, sx, sy, (0.9 + 2.6 * q) * zoom, SMOKE, 0.085 * 10.0 / n * (1 - q) * min(1.0, g * 1.3), False)
    # the streak: the path over the last 1/12 s (as his picture's sparks), bright at the head
    n = max(7, int(path_px(0.1) / 0.7))
    for k in range(1, n + 1):
        back = age - (1.0 / 10.0) * k / n
        if back < 0:
            break
        pxy, ph = e.pos(back)
        sx, sy = to_px(sc, pxy, ph)
        q = k / n
        col = BODY_HOT * (1 - q) + BODY_COOL * q
        splat(canvas, sx, sy, 1.0 * zoom * e.size, col, min(1.0, 0.8 * 7.0 / n * 2.0) * g * (1 - 0.85 * q), False)
    body = BODY_HOT * g + BODY_COOL * (1 - g)
    splat(canvas, x, y, 5.0 * zoom * e.size, HALO, 0.15 * g, True)          # the glow around it
    splat(canvas, x, y, 1.9 * zoom * e.size, body, min(1.0, 1.05 * g), False)  # the orange body
    splat(canvas, x, y, 0.95 * zoom * e.size, CORE_HOT, min(1.0, 1.1 * g * g), False)  # the hot core


def render(sc, bg_path, seed):
    rng = np.random.default_rng(seed)
    embers, catch_ember, wind_v = build_embers(sc, rng)
    base = make_background(bg_path, sc)
    if sc.get("grass"):
        draw_grass(base, sc, sc["grass"])
    fire_xy = np.array(sc["fire"], float) + 0.5
    draw_campfire_base(base, sc, fire_xy)
    secs = sc["secs"]
    frames = []
    nframes = int(round(secs * FPS))
    catch_t = None
    if catch_ember is not None:
        catch_t = catch_ember.birth + catch_ember.life
    for i in range(nframes):
        t = i / FPS
        c = base.copy()
        draw_flame(c, sc, fire_xy, t)
        if catch_t is not None and t >= catch_t:
            dt = t - catch_t
            cxy = catch_ember.target
            x, y = to_px(sc, cxy)
            fl = math.exp(-dt / 0.12)
            splat(c, x, y, 5.0 * math.sqrt(sc["ppc"] / 56.0), HALO, 0.35 * fl, True)      # the flare at touchdown
            grow = min(1.0, dt / 1.6) ** 0.8
            if dt > 0.08:
                draw_flame(c, sc, cxy, t, scale=0.25 + 0.6 * grow, seed=3)
        for e in embers:
            # looping: an ember born near the end of the loop goes on at its start
            for wrap in (0.0, secs):
                age = t + wrap - e.birth
                if e.kind == "arc" and e is catch_ember and wrap > 0:
                    continue
                draw_ember(c, sc, e, age)
        frames.append(Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)))
    return frames, base, dict(embers=len(embers), rise=sum(e.kind == "rise" for e in embers),
                        landing_arcs=sum(e.kind == "arc" and e.dud_at is None for e in embers),
                        dud_arcs=sum(e.kind == "arc" and e.dud_at is not None for e in embers),
                        wind_cells_per_s=round(float(np.hypot(*wind_v)), 2), catch=catch_t)


def gif_palette(frames, base):
    """One palette for every frame: 150 colours for the still ground, 105 for what moves (embers, flame, smoke), taken
    from the pixels that differ from the ground. A palette from whole frames gave nearly every colour to the sand and
    drew the flame and the embers in a few flat colours."""
    ground = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).quantize(colors=150, method=Image.Quantize.MEDIANCUT)
    moving = []
    b = np.clip(base, 0, 255)
    for f in frames[:: max(1, len(frames) // 24)]:
        a = np.asarray(f, dtype=np.float64)
        m = np.abs(a - b).max(axis=2) > 8.0
        moving.append(a[m])
    pts = np.concatenate(moving) if moving else np.zeros((1, 3))
    if len(pts) == 0:
        pts = np.zeros((1, 3))
    side = int(math.ceil(math.sqrt(len(pts))))
    pad = np.zeros((side * side, 3))
    pad[: len(pts)] = pts
    pad[len(pts):] = pts[-1]
    mv = Image.fromarray(pad.reshape(side, side, 3).astype(np.uint8)).quantize(colors=105, method=Image.Quantize.MEDIANCUT)
    pal = ground.getpalette()[: 150 * 3] + mv.getpalette()[: 105 * 3]
    pal += [0] * (768 - len(pal))
    img = Image.new("P", (1, 1))
    img.putpalette(pal)
    return img


def save(frames, out_base, base):
    dur = int(round(1000 / FPS))
    frames[0].save(out_base + ".png", save_all=True, append_images=frames[1:], duration=dur, loop=0, format="PNG")
    pal_img = gif_palette(frames, base)
    pal = [f.quantize(palette=pal_img, dither=Image.Dither.NONE) for f in frames]
    # GIF stores centiseconds. Round frame boundaries so rounding errors do not accumulate.
    boundaries = [round(i * 100 / FPS) for i in range(len(pal) + 1)]
    delays_ms = [10 * (end - start) for start, end in zip(boundaries, boundaries[1:])]
    pal[0].save(out_base + ".gif", save_all=True, append_images=pal[1:], duration=delays_ms, loop=0, optimize=True)


def stills(frames, out_path, picks=(0, 9, 18, 27, 36, 45)):
    picks = [p for p in picks if p < len(frames)]
    w, h = frames[0].size
    sheet = Image.new("RGB", (w * 3, h * ((len(picks) + 2) // 3)), (20, 20, 20))
    for i, p in enumerate(picks):
        sheet.paste(frames[p], ((i % 3) * w, (i // 3) * h))
    sheet.save(out_path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bg", required=True, help="the campfire walk capture of the Jawa sand (28 px per cell)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--scenes", default=",".join(SCENES))
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--stills", action="store_true", help="also write a sheet of six frames per scene")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    with open(a.bg, "rb") as fh:
        bg_sha = hashlib.sha256(fh.read()).hexdigest()
    record = dict(tool="src/RimMandrake/Ignition/ember_mockup.py", background=a.bg, background_sha256=bg_sha,
                  seed=a.seed, fps=FPS, air_cells_per_s_per_strength=AIR_CELLS_PER_S_PER_STRENGTH,
                  night_tint=NIGHT_TINT.tolist(), scenes={})
    prov = os.path.join(a.out, "provenance.json")
    if os.path.exists(prov):                      # a run of some scenes keeps the record of the others
        with open(prov) as fh:
            old = json.load(fh)
        if old.get("background_sha256") == bg_sha and old.get("seed") == a.seed:
            record["scenes"].update(old.get("scenes", {}))
    for name in a.scenes.split(","):
        sc = SCENES[name]
        frames, ground, info = render(sc, a.bg, a.seed)
        base = os.path.join(a.out, "embers_" + name)
        save(frames, base, ground)
        if a.stills:
            stills(frames, base + "_stills.png")
        record["scenes"][name] = dict(sc, **info, frames=len(frames))
        print(name, json.dumps(info))
    with open(prov, "w") as fh:
        json.dump(record, fh, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
