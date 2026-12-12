"""RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN: the FlowWorks fountain's moving liquid as a PURE FUNCTION.

    geometry(tick, case) -> Geom    the quads of one frame: a function of the tick, the flow schedule, the wind, the
                                    temperature, the liquid, the design and the lit flag; nothing is carried between frames
    render(geom, case) -> RGB image at 2x the ship canvas, with padding for spray; previews.py scales it to 4x and true scale

Units: pixels of the 256 x 384 ship canvas (256 px a cell, drawSize 1 x 1.5); time in seconds = tick / 60.
Each stream has a screen origin and a local 3D frame: screen = origin + (X, Y*K - Z), K the basin's ellipse ratio.
A parcel of liquid launched at time s sits, at age tau, at p0 + v(s)*tau + 0.5*(g + wind(s))*tau^2: closed form.
Every random number is a hash of (stream, parcel index mod N, salt); every periodic function has the loop period P,
so frame(tick) == frame(tick + P) bit for bit, by construction.

Two algorithms (the ticket asks for at least two):
  "pieces"  every parcel is a droplet quad, from the spout to the landing (the plain particle fountain, closed form)
  "ribbon"  a continuous ribbon along the arc from the spout to the break age, then pieces after the break
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

import paint

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "NextArt_2026-11-29" / "fountain_three_aligned"
TPS = 60                      # RimWorld ticks per second at speed 1
G = 1100.0                    # gravity, px/s^2 (a 1.5 m cell ~ 256 px: true g would be ~1700; a little slower reads calmer)
SS = 2                        # supersample of the raster
GROUND = (128, 104, 74)       # the ground colour of the judge panels (judge_three.py)
WALL = 44.0                   # basin water surface to the ground, px (from the wet pictures: water front ~290, base 338)


# ---------------------------------------------------------------------------------------------------------- liquids
@dataclass(frozen=True)
class Liquid:
    name: str
    theta: float                       # the ONE thickness number: 0 thin ... 1 very thick
    body: tuple                        # RGBA of the stream's body
    core: tuple                        # RGBA of its lit core
    hi: tuple                          # RGBA of its highlights
    surf_dark: tuple                   # basin surface, dark and light
    surf_light: tuple
    freeze_c: float                    # below this the jet is an ice picture
    burns: str = ""                    # "" | "fast" (chemfuel) | "slow" (tar)

    density: float = 1.0               # relative wind inertia
    stream_scale: float = 1.0                 # cross-section relative to the viscosity-based stream

    # Viscosity controls cohesion. A lighter fluid can also form finer streams and drops.
    @property
    def v_scale(self):                 # how fast the same flow throws it (height goes as the square)
        return 1.0 - 0.72 * self.theta ** 1.4

    @property
    def break_frac(self):              # how far along its flight the ribbon holds before it breaks (> 1: never)
        t = self.theta
        return 0.5 + 0.45 * t + (6.0 * (t - 0.8) if t > 0.8 else 0.0)

    def break_for(self, kind):
        """The break fraction for a stream kind: a sheet over a lip holds longer than an arc, an arc than a jet's top."""
        m = {"arc": 0.6, "curtain": 0.3}.get(kind, 1.0)
        frac = 1.0 - (1.0 - self.break_frac) * m
        return frac * self.stream_scale ** 0.48

    @property
    def piece_rate(self):              # pieces a second per stream, after the break
        return 3.0 + 70.0 * (1.0 - self.theta) ** 2

    @property
    def piece_r(self):                 # piece half-size, px
        return (0.9 + 4.2 * self.theta) * self.stream_scale

    @property
    def spread(self):                  # jitter velocity of a piece after the break, px/s
        return 4.0 + 30.0 * (1.0 - self.theta)

    @property
    def width_k(self):                 # ribbon width factor
        return (1.0 + 1.3 * self.theta) * self.stream_scale

    @property
    def bead(self):                    # how lumpy the ribbon is (beads that ride the flow)
        return 2.2 * self.theta * (1.0 - self.theta) if self.theta < 0.8 else 0.38   # tar: a lumpy rope

    @property
    def strand(self):                  # seconds a piece stays tied to the next by a strand (mucus)
        t = self.theta
        return 0.35 * max(0.0, 1.0 - abs(t - 0.6) / 0.3)

    @property
    def sputter_rate(self):            # sputters a second (tar)
        return 1.4 * max(0.0, (self.theta - 0.75) / 0.25)

    @property
    def ripple(self):                  # landing: rings (thin) ... splats (mucus) ... domes (tar)
        return max(0.0, 1.0 - 1.6 * self.theta)


LIQUIDS = {
    "water": Liquid("water", 0.05, (140, 190, 235, 185), (210, 234, 252, 215), (255, 255, 255, 240),
                    (40, 105, 165), (140, 200, 240), 0.0),
    # FlowWorks has no liquid named mucus; its slimes (viscosityClass Heavy) are the thick liquids: this is the owner's
    # "mucus", a green-yellow slime
    "mucus": Liquid("mucus", 0.6, (150, 168, 62, 225), (196, 206, 96, 240), (238, 244, 186, 225),
                    (88, 98, 30), (170, 182, 78), -5.0),
    "tar": Liquid("tar", 0.93, (24, 19, 14, 245), (48, 38, 28, 250), (150, 132, 112, 215),
                  (14, 12, 10), (58, 50, 42), -40.0, burns="slow"),
    "chemfuel": Liquid("chemfuel", 0.012, (205, 140, 55, 170), (235, 185, 105, 200), (255, 240, 200, 230),
                       (120, 70, 20), (215, 150, 70), -60.0, burns="fast", density=0.58, stream_scale=0.70),
}


# ---------------------------------------------------------------------------------------------------------- designs
@dataclass(frozen=True)
class Stream:
    kind: str                          # jet | arc | curtain | path | spill
    origin: tuple                      # screen point of the spout or lip
    v: tuple = (0.0, 0.0, 0.0)         # launch velocity at full flow (X, Y, Z), px/s
    z_land: float = 0.0                # landing height, relative to the origin (negative: below)
    width: float = 4.0                 # ribbon width at full flow, px
    landing: str = "water"             # water | ground | bowl
    path: tuple = ()                   # kind "path": screen points from the source down
    sid: int = 0
    starts_above: float = 0.0          # a relief spout opens only above this supply


@dataclass(frozen=True)
class Design:
    key: str
    water: tuple                       # basin water ellipse on screen: cx, cy, a, b
    streams: tuple
    bowl: tuple = ()                   # A's upper bowl ellipse: cx, cy, a, b
    spring: tuple = ()                 # C's well: cx, cy, r
    relief: Stream | None = None
    occluders: tuple = ()              # stone in the basin, in front of its water: ("rect", x0, y0, x1, y1) | ("ell", cx, cy, a, b)
    standing: tuple = ()               # painted water standing in a pool, kept out of its mask: (x0, far water edge y, x1, foot y)

    @property
    def K(self):
        return self.water[3] / self.water[2]


# measured on the aligned wet pictures (art_source/NextArt_2026-11-29/fountain_three_aligned, grid views 2026-11-30)
DESIGNS = {
    "A": Design("A", water=(128, 234, 105, 56), bowl=(128, 84, 44, 22), standing=((121, 66, 135, 86),), occluders=(("rect", 107, 92, 149, 244),
                                                                                ("ell", 128, 240, 21, 7)), streams=(
        Stream("jet", (128, 83), (0, 0, 362), 0.0, 5.0, "bowl", sid=1),
        Stream("curtain", (86, 104), (-16, -6, 0), -111.0, 11.0, "water", sid=2),
        Stream("curtain", (128, 112), (0, 22, 0), -133.0, 13.0, "water", sid=3),
        Stream("curtain", (170, 104), (16, -6, 0), -111.0, 11.0, "water", sid=4),
        Stream("spill", (129, 291), (0, 34, 0), -43.0, 22.0, "ground", sid=5),
    )),
    "B": Design("B", water=(128, 236, 104, 55), occluders=(("rect", 104, 40, 152, 244), ("ell", 128, 242, 24, 7)),
                streams=(
        Stream("jet", (128, 47), (0, 0, 273), -2.0, 4.4, "bowl", sid=1),
        Stream("arc", (84, 84), (-92, 0, 22), -142.0, 7.0, "water", sid=2),
        Stream("arc", (172, 84), (92, 0, 22), -142.0, 7.0, "water", sid=3),
        Stream("spill", (128, 290), (0, 34, 0), -45.0, 30.0, "ground", sid=4),
    )),
    "C": Design("C", water=(129, 252, 100, 50), spring=(130, 92, 13),
                relief=Stream("jet", (130, 96), (0, 0, 275), -12.0, 5.0, "bowl", sid=3, starts_above=1.0),
                occluders=(("rect", 64, 80, 194, 224), ("ell", 129, 224, 65, 24)), streams=(
        Stream("path", (130, 96), width=14.0, landing="water", sid=1,
               path=((130, 96), (130, 106), (131, 113), (131, 128), (132, 136), (133, 152), (133, 168),
                     (134, 177), (134, 196), (135, 214), (135, 222), (135, 248))),
        Stream("spill", (129, 303), (0, 30, 0), -50.0, 26.0, "ground", sid=2),
    )),
}


# ---------------------------------------------------------------------------------------------------------- the case
@dataclass(frozen=True)
class Case:
    design: str = "B"
    liquid: str = "water"
    schedule: str = "full"             # full | gauge | off | a number as text ("0.5")
    wind_dir_deg: float = 0.0          # direction the wind blows TO, on the ground plane, 0 = east (+X)
    wind: float = 0.0                  # normalized force; the preview ladder reaches 16
    temp_c: float = 20.0
    lit: bool = False
    alg: str = "ribbon"                # ribbon | pieces
    period_ticks: int = 240            # the loop period P
    max_head: float | None = None     # vertical distance in cells above each vertical spout

    def __post_init__(self):
        if self.max_head is not None and (not math.isfinite(self.max_head) or self.max_head < 0):
            raise ValueError("maximum head must be a finite, nonnegative height in cells")

    @property
    def P(self):
        return self.period_ticks / TPS


GAUGE_PHASES = ((0.0, "off"), (1.0, "climbing"), (3.5, "full height"), (6.0, "sagging and sputtering"),
                (9.0, "backed up"))


def gauge_phase(t, P):
    t = t % P
    name = GAUGE_PHASES[0][1]
    for start, n in GAUGE_PHASES:
        if t >= start * P / 12.0:
            name = n
    return name


# ---------------------------------------------------------------------------------------------------------- pure helpers
_M64 = np.uint64(0xFFFFFFFFFFFFFFFF)


def hash01(*keys):
    """A float in [0,1) from integer keys (arrays broadcast): splitmix64. Pure."""
    with np.errstate(over="ignore"):
        x = np.uint64(0x9E3779B97F4A7C15)
        for k in keys:
            k = np.asarray(k).astype(np.int64).astype(np.uint64)
            x = (x ^ k) * np.uint64(0xBF58476D1CE4E5B9)
            x = x ^ (x >> np.uint64(31))
            x = x * np.uint64(0x94D049BB133111EB)
            x = x ^ (x >> np.uint64(29))
    return (x >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def flow_at(s, case):
    """(flow, spill) drawn at launch time s: the gauge. Periodic in P."""
    P = case.P
    s = np.mod(s, P)
    if case.schedule == "full":
        return np.ones_like(s), np.ones_like(s)
    if case.schedule == "off":
        return np.zeros_like(s), np.zeros_like(s)
    if case.schedule != "gauge":
        f = float(case.schedule)
        return np.full_like(s, f), np.full_like(s, f)
    u = s * 12.0 / P                                       # the gauge loop in twelfths (= seconds at P = 12 s)
    climb = smooth((u - 1.0) / 2.5)
    sag = 1.0 - 0.65 * smooth((u - 6.0) / 3.0)
    slot = np.floor(u / 0.14).astype(np.int64)
    cut = (hash01(slot, 77) < 0.45 * smooth((u - 6.3) / 1.0)) & (u >= 6.0) & (u < 9.0)
    f = np.where(u < 1.0, 0.0, climb)
    f = np.where(u >= 6.0, sag, f)
    f = np.where(cut, 0.08, f)
    burble = 0.05 + 0.03 * np.sin(2 * np.pi * s / P * 48)
    f = np.where(u >= 9.0, burble, f)
    spill = np.where(u >= 9.0, 0.0, f)
    return f, spill


def wind_acc(s, case, lq):
    """Wind acceleration (X, Y) at launch time s; gusts periodic in P; thick liquids bend less."""
    if case.wind <= 0:
        z = np.zeros_like(s)
        return z, z
    P = case.P
    gust = 1.0 + 0.25 * np.sin(2 * np.pi * s / P * 2) + 0.12 * np.sin(2 * np.pi * s / P * 7 + 1.3)
    a = 230.0 * case.wind * gust * (1.0 - 0.75 * lq.theta) / lq.density
    th = math.radians(case.wind_dir_deg)
    return a * math.cos(th), a * math.sin(th)


def launch_window(t, life, dt, P):
    """Parcel indices k (launch time k*dt) alive at t (age 0 .. life); N = P/dt parcels in a loop."""
    N = int(round(P / dt))
    k1 = int(math.floor(t / dt))
    k0 = int(math.floor((t - life) / dt))
    k = np.arange(k0, k1 + 1, dtype=np.int64)
    return k, np.mod(k, N), N


# ---------------------------------------------------------------------------------------------------------- geometry
@dataclass
class Geom:
    ribbons: list = field(default_factory=list)     # dict(pts (n,2), w (n,), body, core, hi, phase (n,))
    mist: list = field(default_factory=list)        # translucent strips carried with the detached spray
    blobs: list = field(default_factory=list)       # arrays: x, y, ux, uy, r, rgba (n,4)
    rings: list = field(default_factory=list)       # arrays: x, y, rx, ry, alpha, rgb
    strands: list = field(default_factory=list)     # arrays: x0, y0, x1, y1, w, rgba
    flames: list = field(default_factory=list)      # arrays: x, y, h, w, lean, heat (0..1)
    smoke: list = field(default_factory=list)       # arrays: x, y, r, rgba
    ice: list = field(default_factory=list)         # icicles: dict(pts, w, lip)
    snow: list = field(default_factory=list)        # caps: dict(pts, w)
    surface: dict = field(default_factory=dict)     # basin: level, frozen, burning, shimmer phase

    def quads(self):
        """The count of quads a GPU would draw: a ribbon segment, a piece, a ring, a strand, a flame, a puff each one."""
        n = sum(max(0, len(r["pts"]) - 1) for r in (*self.ribbons, *self.mist))
        n += sum(len(b["x"]) for b in self.blobs)
        n += sum(len(b["x"]) for b in self.rings)
        n += sum(len(b["x0"]) for b in self.strands)
        n += sum(len(b["x"]) for b in self.flames)
        n += sum(len(b["x"]) for b in self.smoke)
        n += len(self.ice) + len(self.snow)
        return n

    def liquid_quads(self):
        return self.quads() - sum(len(b["x"]) for b in self.flames) - sum(len(b["x"]) for b in self.smoke)


def vertical_speed(st, lq, case, flow):
    """Flow sets speed squared. The optional head caps only upward jets."""
    active_flow = np.maximum(flow - st.starts_above, 0.0)
    vz = st.v[2] * lq.v_scale * np.sqrt(active_flow)
    if st.kind == "jet" and case.max_head is not None:
        vz = np.minimum(vz, math.sqrt(2 * G * 256 * case.max_head))
    return vz


def wind_travel(age, lq):
    """Integrate lateral acceleration with a smooth approach to terminal drift at high winds."""
    if lq.theta > 0.8:
        return 0.5 * age ** 2, age
    ratio = age / 0.64
    return 0.5 * age ** 2 / (1 + ratio), 0.5 * age * (2 + ratio) / (1 + ratio) ** 2


def ballistic(st, lq, case, s, tau, K):
    """Screen position and velocity of the coherent liquid at the given age."""
    f, _ = flow_at(s, case)
    sp = np.sqrt(np.maximum(f, 0.0)) * lq.v_scale
    vx, vy = (c * sp for c in st.v[:2])
    vz = vertical_speed(st, lq, case, f)
    ax, ay = wind_acc(s, case, lq)
    travel, speed = wind_travel(tau, lq)
    X = vx * tau + ax * travel
    Y = vy * tau + ay * travel
    Z = vz * tau - 0.5 * G * tau ** 2
    sx = st.origin[0] + X
    sy = st.origin[1] + Y * K - Z
    dvx = vx + ax * speed
    dvy = (vy + ay * speed) * K - (vz - G * tau)
    return sx, sy, Z, dvx, dvy, f


def spray_position(st, lq, case, s, age, K, breakup, jit=(0, 0, 0)):
    """Detached drops inherit the ribbon position and velocity, then respond to extra drag."""
    x, y, z, dx, dy, f = ballistic(st, lq, case, s, age, K)
    since = np.maximum(age - breakup, 0.0)
    ax, ay = wind_acc(s, case, lq)
    travel, speed = wind_travel(since, lq)
    ax *= 0.92 * (1 - lq.theta)
    ay *= 0.92 * (1 - lq.theta)
    jx, jy, jz = jit
    return (x + ax * travel + jx * since,
            y + ay * travel * K + (jy * K - jz) * since,
            z + jz * since,
            dx + ax * speed + jx, dy + ay * speed * K + jy * K - jz, f)


def flight_time(vz, dz):
    """Time for a parcel launched with vertical speed vz to fall to dz (< 0) below its start (or back to it)."""
    vz = np.asarray(vz, float)
    return (vz + np.sqrt(np.maximum(vz * vz - 2 * G * dz, 0.0))) / G


def in_water(design, x, y):
    cx, cy, a, b = design.water
    return ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2 < 1.0


def _land_level(st, design, x, y):
    """Where a piece that reached the water level actually lands: in the basin, or past its rim on the ground."""
    if st.landing != "water":
        return np.zeros_like(x, dtype=bool)
    return ~in_water(design, x, y)


def geometry(tick: int, case: Case) -> Geom:
    """The whole frame at this tick. Reads only (tick mod P) and the case: a pure function."""
    P = case.P
    t = (int(tick) % case.period_ticks) / TPS
    d = DESIGNS[case.design]
    lq = LIQUIDS[case.liquid]
    g = Geom()
    frozen = case.temp_c < lq.freeze_c
    g.surface = dict(frozen=frozen, burning=bool(case.lit and lq.burns), t=t, P=P)
    if frozen:
        _ice(g, d)
        return g
    for st in d.streams:
        if st.kind == "path":
            _path_stream(g, d, st, lq, case, t)
        else:
            _ballistic_stream(g, d, st, lq, case, t)
    if d.spring:
        _spring(g, d, lq, case, t)
        if d.relief and case.schedule not in ("off", "full", "gauge") and float(case.schedule) > d.relief.starts_above:
            _ballistic_stream(g, d, d.relief, lq, case, t)
    if case.lit and lq.burns:
        _fire(g, d, lq, case, t)
    return g


def _ballistic_stream(g, d, st, lq, case, t):
    P, K = case.P, d.K
    if st.kind == "spill":
        _outlet(g, d, st, lq, case, t)
        return
    supply = 1.0 if case.schedule in ("full", "gauge", "off") else max(0.0, float(case.schedule))
    vz_full = float(vertical_speed(st, lq, case, supply))
    if st.kind == "jet" and case.max_head == 0:
        return
    level = min(st.z_land, -0.5)
    deep = level
    if st.landing == "water":
        deep -= WALL
    elif st.kind == "jet" and case.wind:
        deep = level + st.origin[1] - (d.water[1] + WALL)
    T_full = float(flight_time(vz_full, deep)) + 0.10
    sheet = st.kind == "curtain"
    w0 = st.width * (lq.stream_scale if sheet else lq.width_k)
    seed = st.sid * 1000 + ord(d.key)
    if case.alg == "pieces":
        _pieces_only(g, d, st, lq, case, t, T_full, w0, seed)
        return
    # Sample the full coherent run. With steady supply, include the handoff exactly.
    nseg = 14 if lq.theta < 0.3 else 26
    wind_break = 1.0 - min(0.17, case.wind * 0.015) * (1 - lq.theta)
    frac = lq.break_for(st.kind) * wind_break

    def break_at(vz, land):
        result = frac * land
        if st.kind == "jet":
            jet_frac = (0.75 + 0.6 * lq.theta) * lq.stream_scale ** 0.45 * wind_break
            if case.max_head is not None or supply > 1:
                jet_frac = 1.0
            result = np.minimum(result, vz / G * jet_frac)
        return result

    if lq.theta > 0.8 and supply == 1 and case.max_head is None:
        prior_full = float(flight_time(vz_full, st.z_land - WALL if st.landing == "water" else level)) + 0.05
        age = np.linspace(0, 1, nseg + 1) * prior_full
        T_full = prior_full
    elif case.schedule == "gauge":
        age = np.linspace(0, T_full, nseg + 1)
    else:
        land = float(flight_time(vz_full, level))
        reach = min(float(break_at(vz_full, land)), land)
        nseg = max(2, round(nseg * reach / max(land, 1e-6)))
        age = np.linspace(0, reach, nseg + 1)
    s = t - age
    fl, _ = flow_at(s, case)
    vz = vertical_speed(st, lq, case, fl)
    Tland = flight_time(vz, level)
    brk = break_at(vz, Tland)
    active = np.maximum(fl - st.starts_above, 0.0)
    alive = (age <= np.minimum(brk, Tland) + 1e-9) & (active > 0.02)
    sx, sy, _, _, _, _ = ballistic(st, lq, case, s, age, K)
    sput = _sputter_gate(st, lq, case, s)
    bead = 1.0 + lq.bead * (0.45 if sheet and lq.theta < 0.8 else 1.0) * np.sin(2 * np.pi * s / P * 16 + st.sid)
    w = w0 * flow_width(active) * bead * (1.0 - 0.7 * sput)
    if sheet:
        w *= 0.85 + 0.25 * (1.0 - lq.theta) * np.minimum(age / 0.25, 1.0)
    else:
        w *= 1.0 - 0.35 * np.minimum(age / max(T_full, 1e-3), 1.0)
        if st.kind == "jet":
            w *= 1 + 0.27 * np.log1p(np.maximum(active - 1, 0))
    idx = np.flatnonzero(alive)
    if idx.size >= 2:
        run = idx[:np.argmax(np.diff(np.r_[idx, idx[-1] + 2]) != 1) + 1]
        if run.size >= 2:
            g.ribbons.append(dict(pts=np.stack([sx[run], sy[run]], 1), w=w[run], body=lq.body, core=lq.core, hi=lq.hi,
                                  phase=(s[run] * 9.0) % 1.0, sheet=sheet, tar=lq.theta > 0.8,
                                  kind=st.kind, sid=st.sid))
    # where the ribbon itself reaches the surface without breaking (tar's rope, a sheet's foot): a landing emitter
    # the parcel landing now: launched Tland ago; when the ribbon holds that far, its foot is a landing emitter
    f_now, _ = flow_at(np.array([t]), case)
    fl_now = float(f_now[0])
    if fl_now > 0.02 and lq.break_for(st.kind) >= 0.85 and st.kind != "jet":
        vz_now = st.v[2] * math.sqrt(fl_now) * lq.v_scale
        Tl_now = float(flight_time(vz_now, st.z_land))
        s_l = np.array([t - Tl_now])
        fx, fy = ballistic(st, lq, case, s_l, np.array([Tl_now]), K)[:2]
        _landing_emitter(g, d, st, lq, case, t, float(fx[0]), float(fy[0]))
    elif st.kind == "jet" and lq.break_frac > 1.0 and np.any(alive):
        _landing_emitter(g, d, st, lq, case, t, st.origin[0], st.origin[1] + 1)
    # ---- the pieces: launched at discrete times, drawn only after their own break age
    dt = 1.0 / lq.piece_rate
    if st.kind == "jet":
        dt /= 1.0 + min(0.75, case.wind * 0.07)
    elif sheet:
        dt /= 2.2
    if case.wind or lq.stream_scale < 1:
        dt = P / max(1, round(P / dt))
    k, kn, N = launch_window(t, T_full, dt, P)
    sk = k * dt
    ag = t - sk
    flk, _ = flow_at(sk, case)
    h1, h2, h3, h4, h5 = (hash01(kn, seed, q) for q in (1, 2, 3, 4, 5))
    vzk = vertical_speed(st, lq, case, flk)
    Tl = flight_time(vzk, level)
    bk = np.minimum(break_at(vzk, Tl) * (0.88 + 0.24 * h1), Tl * 1.02)
    if lq.break_for(st.kind) > 1.0:
        bk = Tl * 2.0
    jsp = lq.spread * (0.4 + 0.6 * np.sqrt(np.maximum(flk, 0.0)))
    if case.wind and lq.theta < 0.3:
        jsp *= 1.0 + min(1.35, case.wind * 0.13)
    ang = 2 * np.pi * h2
    jx, jy, jz = jsp * np.cos(ang) * h3, jsp * np.sin(ang) * h3, jsp * (h4 - 0.5) * 0.6
    if st.kind == "jet" and case.max_head is not None:
        # Detached drops cannot kick above a limited jet's apex.
        jz = np.minimum(jz, 0)
    lat = (h5 - 0.5) * st.width * lq.width_k * 0.9 if sheet else np.zeros_like(h5)
    jit = (jx, jy, jz)
    px, py, z_now, dvx2, dvy2, _ = spray_position(st, lq, case, sk, ag, K, bk, jit)
    px += lat
    zl_eff = np.full_like(Tl, level)
    if case.wind and st.landing in ("water", "bowl"):
        lx, ly = spray_position(st, lq, case, sk, Tl, K, bk, jit)[:2]
        lx += lat
        if st.landing == "water":
            misses = ~in_water(d, lx, ly)
        else:
            radius = d.bowl[2] if d.bowl else (d.spring[2] if d.spring else 21)
            misses = np.hypot(lx - st.origin[0], ly - st.origin[1] - 2) > radius
        zl_eff[misses] = deep
        if st.landing == "bowl":
            basin_z = deep + WALL
            basin_time = flight_time(vzk, basin_z)
            bx, by = spray_position(st, lq, case, sk, basin_time, K, bk, jit)[:2]
            zl_eff[misses & in_water(d, bx, by)] = basin_z
    elif st.landing == "water":
        zl_eff[_land_level(st, d, px, py)] = level - WALL
    live = (ag > bk) & (z_now > zl_eff) & (flk > st.starts_above + 0.02)
    radius_flow = np.clip(flk - st.starts_above, 0, 2.5)
    r = lq.piece_r * (0.6 + 0.8 * h4) * (0.6 + 0.4 * np.sqrt(np.maximum(radius_flow, 0.0)))
    stretch = np.clip(np.hypot(dvx2, dvy2) * 0.012 * (1.0 - lq.theta), 0.0, 4.0)
    sel = np.flatnonzero(live)
    if sel.size:
        v = np.hypot(dvx2[sel], dvy2[sel]) + 1e-6
        ux = dvx2[sel] / v * (r[sel] * (1.0 + stretch[sel]))
        uy = dvy2[sel] / v * (r[sel] * (1.0 + stretch[sel]))
        col = np.tile(np.array(lq.core if lq.theta < 0.5 else lq.body, float), (sel.size, 1))
        if lq.theta < 0.5:
            col[:, 3] *= 0.75 + 0.25 * h3[sel]
        if case.wind and st.kind == "jet":
            fade = 1.0 - 0.84 * smooth((ag[sel] - bk[sel]) / 0.86)
            col[:, 3] *= fade
        g.blobs.append(dict(x=px[sel], y=py[sel], ux=ux, uy=uy, r=r[sel], rgba=col, hi=lq.hi,
                            kind=st.kind, sid=st.sid))
        if lq.strand > 0:
            _strands(g, px, py, live, ag - bk, lq)
        if st.kind == "jet" and case.wind > 1 and lq.theta < 0.3:
            _carried_mist(g, d, st, lq, case, t, float(brk[0]), ag[sel])
    # landings of the pieces that came down in the last moment: rings, splats, flecks
    if case.wind:
        # Solve z = effective landing level after the vertical breakup impulse.
        Tl = flight_time(vzk + jz, zl_eff + jz * bk)
    _piece_landings(g, d, st, lq, case, t, sk, bk, Tl, jit, lat, flk, kn, seed)
    if lq.sputter_rate > 0:
        _sputters(g, d, st, lq, case, t, seed)
    if lq.theta > 0.8 and st.kind != "jet":
        _gob(g, d, st, lq, case, t)


def _carried_mist(g, d, st, lq, case, t, start, live_ages):
    """Fine spray between the streaks. Both veils follow the same continuous wind path."""
    end = float(np.percentile(live_ages, 95))
    if end - start < 0.05:
        return
    strength = float(smooth((case.wind - 0.8) / 5))
    u = np.linspace(0, 1, 15)
    age = start + (end - start) * u
    x, y = spray_position(st, lq, case, t - age, age, d.K, start)[:2]
    phase = 2 * np.pi * t / case.P
    for side in (-1, 1):
        drift = np.sin(u * 6.3 + phase * 5 + side) + 0.43 * np.sin(u * 16 + phase * 9)
        rise = (4.8 + 5.0 * strength) * (side + drift * 0.38) * u ** 0.75
        w = (3.7 + (2.0 + 10.0 * strength) * np.sin(u * np.pi * 0.87)) * lq.stream_scale
        alpha = (0.48 + 0.23 * strength) * (1 - u) ** 1.34 * (0.76 + 0.22 * drift)
        alpha *= float(smooth(case.wind - 0.8))
        g.mist.append(dict(pts=np.stack((x, y + rise), axis=1), w=w, alpha=alpha))


def _outlet(g, d, st, lq, case, t):
    """The notch feeds a single tapering sheet, with a narrow point and splash at its foot."""
    end = float(flight_time(0.0, st.z_land))
    age = np.linspace(0.0, end, 15)
    s = t - age
    _, spill = flow_at(s, case)
    alive = spill > 0.02
    if not alive.any():
        return
    age = age[alive]
    s = s[alive]
    spill = spill[alive]
    ax, _ = wind_acc(s, case, lq)
    forward = st.v[1] * np.sqrt(spill) * lq.v_scale
    x = st.origin[0] + 0.10 * ax * age ** 2
    y = st.origin[1] + forward * age * d.K + 0.5 * G * age ** 2
    down = (age / end) ** 2
    # The stone lip fixes the maximum width. Even low flow spreads at the mouth.
    wet_width = 0.66 + 0.34 * smooth(spill)
    variation = 1.0 + 0.055 * np.sin(2 * np.pi * s / case.P * 18 + st.sid)
    w = st.width * 1.57 * wet_width * (1.0 - 0.94 * down ** 1.23) * variation
    if len(x) > 1:
        g.ribbons.append(dict(pts=np.stack((x, y), axis=1), w=w, body=lq.body, core=lq.core,
                              hi=lq.hi, phase=(s * 9) % 1, sheet=True, tar=lq.theta > 0.8,
                              kind=st.kind, sid=st.sid))
    if age[-1] == end:
        _foot(g, st, lq, case, t, x[-1], y[-1])


def flow_width(f):
    """How wide a stream is for the flow drawn: a thread at a trickle, full at full flow (the gauge reads here too)."""
    f = np.maximum(f, 0.0)
    return 0.12 + 0.88 * np.minimum(f, 1.0) ** 0.75 + 0.46 * np.log1p(np.maximum(f - 1, 0))


def _gob(g, d, st, lq, case, t):
    """Very thick liquid (tar): a gob swells at the mouth, hangs, then drops down the rope. Three a loop, closed form."""
    P = case.P
    Tg = P / 3.0
    ph = ((t + 0.37 * st.sid * Tg) % Tg) / Tg
    f, _ = flow_at(np.array([t]), case)
    fl = float(f[0])
    if fl < 0.05:
        return
    w = st.width * (lq.width_k if st.kind != "curtain" else 1.0)
    if ph < 0.78:
        r = w * (0.45 + 0.55 * ph / 0.78)
        x, y = st.origin[0], st.origin[1] + r * 0.6
    else:
        a = (ph - 0.78) * Tg
        r = w * 0.95
        x, y = st.origin[0] + st.v[0] * lq.v_scale * a * 0.5, st.origin[1] + 0.5 * G * a * a + r * 0.6
        if y - st.origin[1] > -st.z_land:
            return
    g.blobs.append(dict(x=np.array([x]), y=np.array([y]), ux=np.array([0.001]), uy=np.array([r * 0.62]),
                        r=np.array([r * 0.5]), rgba=np.array([lq.core], float), hi=lq.hi))


def _sputter_gate(st, lq, case, s):
    if lq.sputter_rate <= 0:
        return np.zeros_like(s)
    P = case.P
    slot_dt = 1.0 / lq.sputter_rate
    N = int(round(P / slot_dt))
    slot_dt = P / N
    j = np.floor(np.mod(s, P) / slot_dt).astype(np.int64)
    happens = hash01(j, st.sid, 91) < 0.6
    t0 = j * slot_dt + slot_dt * 0.3 * hash01(j, st.sid, 92)
    dtm = np.mod(s, P) - t0
    return np.where(happens & (dtm > 0) & (dtm < 0.12), 1.0, 0.0)


def _sputters(g, d, st, lq, case, t, seed):
    """Tar's vile sputters: a gas pocket bursts at the spout and spits a few blobs, closed form from the event time."""
    P = case.P
    slot_dt = 1.0 / lq.sputter_rate
    N = int(round(P / slot_dt))
    slot_dt = P / N
    life = 0.9
    j0 = int(math.floor((t - life - slot_dt) / slot_dt))
    j1 = int(math.floor(t / slot_dt))
    js = np.arange(j0, j1 + 1)
    jn = np.mod(js, N)
    happens = hash01(jn, st.sid, 91) < 0.6
    te = js * slot_dt + slot_dt * 0.3 * hash01(jn, st.sid, 92) + 0.06
    fl, _ = flow_at(te, case)
    xs, ys, rs, cols = [], [], [], []
    for e in range(js.size):
        if not happens[e] or fl[e] < 0.03:
            continue
        a = t - te[e]
        if a < 0 or a > life:
            continue
        nb = 3 + int(3 * hash01(jn[e], seed, 5))
        b = np.arange(nb)
        hb1, hb2, hb3 = hash01(jn[e], b, seed, 6), hash01(jn[e], b, seed, 7), hash01(jn[e], b, seed, 8)
        ang = 2 * np.pi * hb1
        sp = 40 + 60 * hb2
        vx, vy, vz = sp * np.cos(ang), sp * np.sin(ang), 70 + 110 * hb3
        if st.kind == "jet" and case.max_head is not None:
            vz = np.minimum(vz, math.sqrt(2 * G * 256 * case.max_head))
        X = vx * a; Y = vy * a; Z = vz * a - 0.5 * G * a * a
        ok = Z > (st.z_land if st.z_land < 0 else -6.0) - 6
        x = st.origin[0] + X; y = st.origin[1] + Y * d.K - Z
        xs.append(x[ok]); ys.append(y[ok]); rs.append((2.0 + 2.5 * hb2[ok]))
    if xs:
        x = np.concatenate(xs); y = np.concatenate(ys); r = np.concatenate(rs)
        col = np.tile(np.array(lq.body, float), (x.size, 1))
        g.blobs.append(dict(x=x, y=y, ux=r * 0.0 + 0.001, uy=r * 1.0, r=r, rgba=col, hi=lq.hi))


def _strands(g, px, py, live, since, lq):
    """Mucus: a piece stays tied to the one launched after it by a thin strand for a moment after the break."""
    a = np.flatnonzero(live[:-1] & live[1:] & (since[:-1] < lq.strand) & (since[1:] < lq.strand))
    if a.size == 0:
        return
    b = a + 1
    keep = np.hypot(px[a] - px[b], py[a] - py[b]) < 26
    a, b = a[keep], b[keep]
    w = 0.9 * (1.0 - np.maximum(since[a], since[b]) / lq.strand) + 0.3
    col = np.tile(np.array(lq.body, float), (a.size, 1))
    col[:, 3] = 200
    g.strands.append(dict(x0=px[a], y0=py[a], x1=px[b], y1=py[b], w=w, rgba=col))


def _landing_emitter(g, d, st, lq, case, t, x, y):
    """Where a stream meets the surface: ripples (thin), splat rings (mucus), a slow dome (tar); periodic in P."""
    P = case.P
    if st.landing == "ground" or (st.landing == "water" and not in_water(d, np.array([x]), np.array([y]))[0]):
        _foot(g, st, lq, case, t, x, y)              # the foot of a spill (or a stream past the rim) on the ground
        return
    if lq.theta > 0.8:
        # a dome that swells and slumps
        ph = np.sin(2 * np.pi * t / P * 3 + st.sid)
        r = 5.0 + 1.2 * ph
        g.blobs.append(dict(x=np.array([x]), y=np.array([y + 1.0]), ux=np.array([r * 1.3]), uy=np.array([0.0]),
                            r=np.array([r * 0.55]), rgba=np.array([lq.core], float), hi=lq.hi))
        dt = 0.8
    else:
        dt = 0.22 + 0.5 * lq.theta
    life = 0.7 + 1.2 * lq.theta
    k, kn, N = launch_window(t, life, dt, P)
    age = t - k * dt
    ok = (age >= 0) & (age < life)
    r = 2.0 + 16.0 * (age / life) * (1.0 - 0.6 * lq.theta)
    a = (1.0 - age / life) * 140 * (0.5 + 0.5 * lq.ripple + 0.3 * lq.theta)
    rgb = lq.hi if lq.theta < 0.5 else lq.core
    g.rings.append(dict(x=np.full(ok.sum(), x), y=np.full(ok.sum(), y), rx=r[ok], ry=r[ok] * d.K, alpha=a[ok],
                        rgb=np.tile(np.array(rgb[:3], float), (ok.sum(), 1))))


def _foot(g, st, lq, case, t, x, y):
    """A spill's foot on the ground: a burst of splash pieces (thin) or a heap (thick)."""
    P = case.P
    n = int(10 * (1.0 - lq.theta)) + 2
    dt = 0.05 + 0.2 * lq.theta
    life = 0.25 + 0.4 * lq.theta
    k, kn, N = launch_window(t, life, dt, P)
    age = t - k * dt
    xs, ys, rs = [], [], []
    for q in range(n):
        h1 = hash01(kn, st.sid, q, 31); h2 = hash01(kn, st.sid, q, 32)
        vx = (h1 - 0.5) * 2 * st.width * 2.2
        vz = 40 + 80 * h2 * (1 - lq.theta)
        Z = vz * age - 0.5 * G * age ** 2
        ok = (Z >= -0.5) & (age >= 0)
        xs.append(x + vx[ok] * age[ok]); ys.append(y - Z[ok] + 2); rs.append(np.full(ok.sum(), lq.piece_r * 0.8 + 0.4))
    x_ = np.concatenate(xs); y_ = np.concatenate(ys); r_ = np.concatenate(rs)
    col = np.tile(np.array(lq.core if lq.theta < 0.5 else lq.body, float), (x_.size, 1))
    g.blobs.append(dict(x=x_, y=y_, ux=r_, uy=r_ * 0.0, r=r_, rgba=col, hi=lq.hi))


def _piece_landings(g, d, st, lq, case, t, sk, bk, Tl, jit, lat, flk, kn, seed):
    """Each piece that landed in the last moment leaves a ring (thin), a splat with flecks (mucus) or a dent (tar)."""
    if lq.break_frac > 1.0:
        return
    # the landing time of each piece: its parcel's flight time (the small vertical jitter after the break is ignored)
    tl = Tl
    since_land = t - (sk + tl)
    life = 0.45 + 1.3 * lq.theta
    m = (since_land >= 0) & (since_land < life) & (flk > st.starts_above + 0.02) & (tl > bk)
    if not np.any(m):
        return
    sel = np.flatnonzero(m)
    ag = tl[sel]
    x, y = spray_position(st, lq, case, sk[sel], ag, d.K, bk[sel], tuple(v[sel] for v in jit))[:2]
    x += lat[sel]
    if st.landing == "water" and not case.wind:
        y = np.where(in_water(d, x, y), y, y + WALL)
    a = since_land[sel] / life
    if lq.theta < 0.4:
        # thin: a small ring that widens and fades
        r = 1.5 + 7.0 * a
        g.rings.append(dict(x=x, y=y, rx=r, ry=r * d.K, alpha=(1 - a) * 120,
                            rgb=np.tile(np.array(lq.hi[:3], float), (x.size, 1))))
    else:
        # mucus: a flattened splat that spreads and sinks, and two flecks flung off it
        r = lq.piece_r * (1.2 + 0.8 * np.sqrt(a))
        col = np.tile(np.array(lq.body, float), (x.size, 1))
        col[:, 3] = 230 * (1 - a ** 2)
        g.blobs.append(dict(x=x, y=y, ux=r * 1.4, uy=r * 0.0, r=r * 0.45, rgba=col, hi=None))
        ff = a < 0.35
        if np.any(ff):
            fa = since_land[sel][ff]
            for q in (0, 1):
                hq = hash01(kn[sel][ff], seed, 40 + q)
                vx = (hq - 0.5) * 120
                vz = 50 + 40 * hq
                Zf = vz * fa - 0.5 * G * fa ** 2
                okf = Zf > -1
                fx = x[ff][okf] + vx[okf] * fa[okf]; fy = y[ff][okf] - Zf[okf]
                rr = np.full(fx.size, 1.4)
                cf = np.tile(np.array(lq.core, float), (fx.size, 1))
                g.blobs.append(dict(x=fx, y=fy, ux=rr, uy=rr * 0, r=rr, rgba=cf, hi=None))


def _pieces_only(g, d, st, lq, case, t, T_full, w0, seed):
    """Algorithm "pieces": no ribbon; every parcel is a droplet quad from the spout to its landing, closed form.
    To look continuous near the spout it needs a dense launch rate (here 160 a second a stream; a sheet 3x)."""
    P = case.P
    dt = 1.0 / (480.0 if st.kind == "curtain" else 160.0)
    k, kn, N = launch_window(t, T_full, dt, P)
    sk = k * dt
    ag = t - sk
    fl, _ = flow_at(sk, case)
    h2, h3, h4, h5 = (hash01(kn, seed, q) for q in (2, 3, 4, 5))
    jsp = lq.spread * 0.7
    ang = 2 * np.pi * h2
    jx, jy, jz = jsp * np.cos(ang) * h3, jsp * np.sin(ang) * h3, jsp * (h4 - 0.5) * 0.6
    lat = (h5 - 0.5) * st.width * lq.width_k * 0.9 if st.kind == "curtain" else np.zeros_like(h5)
    if st.kind == "jet" and case.max_head is not None:
        jz = np.minimum(jz, 0)
    sx, sy, Z, dvx, dvy, _ = ballistic(st, lq, case, sk, ag, d.K)
    px = sx + lat + jx * ag
    py = sy + (jy * d.K - jz) * ag
    zl = st.z_land
    over = _land_level(st, d, px, py)
    zl_eff = np.where(over, zl - WALL, zl)
    live = ((Z + jz * ag) > zl_eff) & (fl > st.starts_above + 0.02)
    if st.kind == "jet":
        live &= (Z + jz * ag) > st.z_land - 1.0
    sel = np.flatnonzero(live)
    if sel.size == 0:
        return
    r = np.maximum(np.minimum(w0 * 0.42, 3.0), lq.piece_r) * (0.7 + 0.6 * h4[sel])
    v = np.hypot(dvx[sel], dvy[sel]) + 1e-6
    st_k = np.clip(v * 0.008, 0, 2.5)
    col = np.tile(np.array(lq.core if lq.theta < 0.5 else lq.body, float), (sel.size, 1))
    g.blobs.append(dict(x=px[sel], y=py[sel], ux=dvx[sel] / v * r * (1 + st_k), uy=dvy[sel] / v * r * (1 + st_k),
                        r=r, rgba=col, hi=lq.hi))


def _path_stream(g, d, st, lq, case, t):
    """C's cascade: liquid that runs down the stones along a path; the ribbon covers the whole path, the pieces are
    spray flung off each step's lip (thin) or drips (thick)."""
    P = case.P
    pts = np.array(st.path, float)
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    cum = np.r_[0.0, np.cumsum(seg)]
    L = cum[-1]
    speed_full = 150.0 * lq.v_scale
    T = L / max(speed_full, 1e-3)
    n = 22 if lq.theta < 0.3 else 34
    tau = np.linspace(0, 1, n + 1)
    s = t - tau * T
    f, _ = flow_at(s, case)
    dist = tau * L
    x = np.interp(dist, cum, pts[:, 0]); y = np.interp(dist, cum, pts[:, 1])
    # a gentle sideways wander, riding the flow; wind pushes the falls
    ax, _ = wind_acc(s, case, lq)
    x = x + 1.2 * np.sin(2 * np.pi * s / P * 12 + dist * 0.15) + ax * 0.004 * (dist / L) * 10
    bead = 1.0 + lq.bead * np.sin(2 * np.pi * s / P * 12)
    w = st.width * lq.width_k * flow_width(f) * bead
    # ledges (short, nearly flat segments) read wider than the falls
    sl = np.interp(dist, cum[:-1], (np.abs((pts[1:, 1] - pts[:-1, 1])) < 9).astype(float))
    w = w * (1.0 + 0.5 * sl)
    alive = f > 0.02
    run = np.flatnonzero(alive)
    if run.size >= 2:
        run = run[: np.argmax(np.diff(np.r_[run, run[-1] + 2]) != 1) + 1]
    if run.size >= 2:
        g.ribbons.append(dict(pts=np.stack([x[run], y[run]], 1), w=w[run], body=lq.body, core=lq.core, hi=lq.hi,
                              phase=(s[run] * 9.0) % 1.0, sheet=True, tar=lq.theta > 0.8))
    if alive[-1]:
        _landing_emitter(g, d, st, lq, case, t, x[-1], y[-1])
    # spray off each fall's foot: pieces launched at discrete times from the lip points, closed form
    lips = [i for i in range(1, len(pts) - 1) if (pts[i + 1, 1] - pts[i, 1]) >= 9]
    if lq.break_frac > 1.0:
        lips = []
    dt = 1.0 / (lq.piece_rate * 0.6)
    life = 0.35 + 0.3 * lq.theta
    for li in lips:
        k, kn, N = launch_window(t, life, dt, P)
        sk = k * dt
        a = t - sk
        fk, _ = flow_at(sk, case)
        h1, h2, h3 = hash01(kn, li, 61), hash01(kn, li, 62), hash01(kn, li, 63)
        vx = (h1 - 0.5) * 2 * lq.spread * 1.3
        vz = 20 + 50 * h2 * (1 - lq.theta)
        vy = 20 + 20 * h3
        X = vx * a; Z = vz * a - 0.5 * G * a * a
        ok = (fk > 0.05) & (Z > -26)
        # the foot of the fall under this lip
        fx, fy = pts[li + 1]
        px = fx + X[ok]; py = fy + vy[ok] * a[ok] * d.K - Z[ok]
        r = lq.piece_r * (0.6 + 0.6 * h3[ok])
        col = np.tile(np.array(lq.core if lq.theta < 0.5 else lq.body, float), (px.size, 1))
        g.blobs.append(dict(x=px, y=py, ux=r, uy=r * 0.3, r=r, rgba=col, hi=lq.hi))


def _spring(g, d, lq, case, t):
    """C's well: the liquid wells up as a dome whose height is the flow (the gauge on a fountain with no jet)."""
    cx, cy, rr = d.spring
    f, _ = flow_at(np.array([t, t - 0.15, t - 0.3]), case)
    fm = float(np.mean(f))
    if fm < 0.02:
        return
    P = case.P
    h = (2.0 + 7.0 * min(fm, 1.0)) * lq.v_scale ** 2 * (1 + 0.15 * math.sin(2 * math.pi * t / P * 24))
    g.blobs.append(dict(x=np.array([cx]), y=np.array([cy - h * 0.5]), ux=np.array([rr * 0.75]), uy=np.array([0.0]),
                        r=np.array([max(h * 0.6, 1.5)]), rgba=np.array([lq.core], float), hi=lq.hi))


def _fire(g, d, lq, case, t):
    """Overlapping tongues on the liquid and a slower, widening column of smoke."""
    P = case.P
    slow = lq.burns == "slow"
    cx, cy, a, b = d.water
    ax, ay = (float(v[0]) for v in wind_acc(np.array([t]), case, lq))
    lean = 0.72 * math.tanh(ax / 580)
    sources = []
    for r in g.ribbons:
        kind = r.get("kind", "path")
        if kind == "jet":
            # Separate lobes rise together at the nozzle and along the lower jet.
            x0, y0 = r["pts"][0]
            for i, x in enumerate((-6, -3, 1, 4, 7)):
                sources.append((x0 + x, y0 + abs(x) * 0.25, 9 if slow else 11,
                                21 if slow else 34, r["sid"] * 100 + i, -x * 0.034))
            if np.hypot(*(r["pts"][-1] - r["pts"][0])) > 32:
                x, y = r["pts"][-2]
                sources.append((x, y + 2, 8, 18 if slow else 23, 131, 0.2))
        elif kind == "arc":
            pts = r["pts"]
            if not slow:
                # Follow freshly atomized fuel for part of its descent with the same connected flame front.
                st = next(s for s in d.streams if s.sid == r["sid"])
                end = float(flight_time(vertical_speed(st, lq, case, float(flow_at(np.array([t]), case)[0][0])),
                                        st.z_land))
                start = end * lq.break_for("arc") * (1 - min(0.17, case.wind * 0.015) * (1 - lq.theta))
                ages = np.linspace(start, end * 0.88, 9)[1:]
                tail = spray_position(st, lq, case, t - ages, ages, d.K, start)
                pts = np.vstack((pts, np.column_stack(tail[:2])))
            dist = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
            n = max(2, math.ceil(dist[-1] / (7.5 if slow else 7.0)) + 1)
            along = np.linspace(0, dist[-1], n)
            sid = r["sid"] * 100
            for i, (x, y) in enumerate(zip(np.interp(along, dist, pts[:, 0]),
                                            np.interp(along, dist, pts[:, 1]))):
                h = float(hash01(i, sid, 51))
                shape = 0.5 + 0.5 * math.sin(i * 0.87 + sid)
                sources.append((x, y + 2, (11 if slow else 12) + 4 * h,
                                (18 if slow else 22) + 11 * shape + h * 8, sid + i, (h - 0.45) * 0.56))
        elif kind == "spill":
            pts = r["pts"]
            for i, shift in enumerate((-3, 5)):
                x, y = pts[(i + 1) * len(pts) // 4]
                sources.append((x + shift, y + 3, 8 if slow else 13, 15 if slow else 23,
                                390 + i, shift * 0.06))
        else:
            x, y = r["pts"][-1]
            sources.append((x, y + 2, 17, 24, 80 + r.get("sid", 0), -0.20))

    # Larger, spaced island flames make room for the basin edge and the dark liquid to show between them.
    mask = _base(d.key)[1]
    n = 48 if slow else 64
    keys = np.arange(n)
    h1, h2, h3 = (hash01(keys, key) for key in (712, 723, 734))
    theta = 2 * np.pi * (keys + h2) / n
    rad = np.sqrt(h1) * 0.88
    x = cx + a * rad * np.cos(theta)
    y = cy + b * rad * np.sin(theta)
    f = float(flow_at(np.array([t]), case)[0][0])
    if f > 0.02:
        for i in np.flatnonzero(mask[y.astype(int), x.astype(int)])[::2]:
            sources.append((x[i], y[i], (13 if slow else 12) + 12 * h3[i],
                            (24 if slow else 29) + 13 * h3[i], 400 + i, (h2[i] - 0.50) * 0.60))

    if sources:
        x, y, w, h, keys, fan = np.asarray(sources).T
        h1, h2, h3 = (hash01(keys, salt) for salt in (551, 552, 553))
        phase = 2 * np.pi * t / P
        flicker = np.sin(phase * (9 if slow else 16) + 2 * np.pi * h1)
        flutter = np.sin(phase * (17 if slow else 30) + 2 * np.pi * h2)
        strength = 0.76 + 0.19 * flicker + 0.10 * flutter
        g.flames.append(dict(x=x, y=y, h=h * strength, w=w * (0.88 + 0.12 * flutter),
                             lean=lean + fan + 0.15 * flicker,
                             heat=(0.83 if slow else 0.97) + 0.08 * flutter,
                             wob=2 * np.pi * h3 + phase * (6 if slow else 13)))

    # Closed-form smoke follows the local wind and puffs fade both at birth and at the end of life.
    life = 3.5 if slow else 2.0
    dt = P / max(1, round(P / (0.092 if slow else 0.21)))
    k, kn, _ = launch_window(t, life, dt, P)
    age = t - k * dt
    h1, h2, h3 = (hash01(kn, salt) for salt in (81, 82, 83))
    u = np.clip(age / life, 0, 1)
    shift = age ** 2 / (1 + age * 1.6) * 0.16
    sx = cx + (h1 - 0.5) * a * 1.28 + ax * shift + (h3 - 0.5) * 16 * age
    sy = cy - 28 - (47.0 if not slow else 36.0) * age + ay * shift * d.K - 13 * h2
    r = (5.0 if not slow else 10.0) + (13.0 if not slow else 27.0) * u
    al = (58.0 if not slow else 198.0) * np.sin(np.pi * u) ** 0.75
    grey = 151.0 if not slow else 29.0
    fed, _ = flow_at(k * dt, case)
    ok = (age >= 0) & (age < life) & (fed > 0.02)
    col = np.stack([np.full(ok.sum(), grey), np.full(ok.sum(), grey), np.full(ok.sum(), grey * 0.95), al[ok]], 1)
    g.smoke.append(dict(x=sx[ok], y=sy[ok], r=r[ok], rgba=col))


# Measured on the dry art. Caps sit on the upper plane and icicles start just below its outer lip.
# Each icicle anchor is (x, y, length, shoulder width), in ship-canvas pixels.
BASIN_SNOW = {
    "A": (((16, 235), (27, 212), (49, 195), (76, 182), (106, 175)),
          ((150, 175), (181, 182), (210, 196), (231, 215), (238, 238)),
          ((17, 249), (29, 268), (54, 283), (80, 292), (105, 296)),
          ((152, 296), (181, 291), (213, 278), (232, 261), (238, 245))),
    "B": (((16, 235), (27, 212), (52, 194), (78, 183), (107, 177)),
          ((150, 177), (181, 184), (210, 197), (231, 214), (239, 235)),
          ((16, 245), (29, 267), (53, 283), (82, 291), (99, 292)),
          ((158, 292), (181, 291), (212, 279), (232, 263), (240, 244))),
    "C": (((16, 250), (27, 232), (47, 213), (66, 201)),
          ((188, 198), (211, 211), (232, 232), (240, 250)),
          ((16, 259), (30, 280), (57, 293), (81, 300), (102, 304)),
          ((158, 304), (186, 297), (215, 285), (232, 271), (240, 255))),
}
WINTER = {
    "A": (
        ("crown", (((83, 77), (97, 68), (114, 64), (133, 64), (153, 68), (171, 79)),),
         ((78, 83, 18, 5), (83, 83, 9, 4), (172, 84, 16, 4), (178, 89, 10, 3))),
        ("upper rim", (((75, 94), (83, 103), (102, 112), (125, 115), (150, 111), (172, 103), (181, 93)),),
         ((77, 102, 28, 6), (82, 106, 54, 14), (90, 110, 41, 11), (98, 115, 17, 6),
          (108, 118, 25, 6), (128, 120, 52, 11), (135, 120, 36, 8), (149, 116, 21, 6),
          (155, 115, 11, 4), (165, 110, 36, 8), (172, 107, 42, 9), (178, 103, 24, 6))),
        ("notch", (((110, 299), (126, 302), (141, 300)),),
         ((109, 301, 19, 7), (117, 304, 29, 9), (127, 306, 38, 10), (135, 305, 23, 6), (143, 303, 15, 5))),
    ),
    "B": (
        ("crown", (((107, 53), (114, 47), (124, 45), (138, 46), (149, 53)),
                    ((107, 57), (118, 62), (135, 62), (149, 57))),
         ((105, 59, 18, 6), (111, 64, 25, 7), (119, 67, 12, 4), (140, 66, 11, 5), (149, 60, 23, 7))),
        ("left spout", (((83, 82), (94, 81), (102, 81)),),
         ((82, 85, 33, 8), (87, 88, 50, 13), (94, 89, 24, 6), (101, 88, 15, 5))),
        ("right spout", (((156, 81), (167, 81), (173, 83)),),
         ((155, 86, 15, 4), (162, 89, 32, 7), (169, 89, 43, 11), (173, 86, 19, 6))),
        ("notch", (((106, 300), (123, 305), (148, 301)),),
         ((103, 298, 20, 6), (112, 304, 37, 10), (121, 309, 31, 8),
          (129, 309, 41, 9), (140, 306, 26, 9), (150, 302, 12, 5))),
    ),
    "C": (
        ("well", (((108, 89), (117, 83), (129, 82), (143, 84), (152, 90)),
                  ((107, 96), (115, 102), (130, 105), (145, 101), (152, 94))),
         ((107, 100, 17, 5), (118, 107, 15, 6), (128, 109, 26, 7), (137, 109, 15, 5), (150, 103, 18, 6))),
        ("upper step", (((95, 121), (106, 127), (120, 132), (141, 133), (156, 127), (166, 118)),),
         ((94, 124, 22, 6), (102, 130, 17, 5), (112, 135, 18, 5), (128, 139, 27, 8),
          (139, 139, 25, 7), (151, 134, 13, 5), (166, 125, 21, 6))),
        ("middle step", (((81, 154), (91, 164), (107, 170), (130, 174), (153, 170), (170, 162), (180, 153)),),
         ((81, 161, 21, 6), (89, 170, 30, 8), (100, 174, 18, 5), (115, 177, 21, 6),
          (129, 180, 38, 9), (137, 179, 28, 8), (160, 173, 16, 5), (173, 165, 33, 8))),
        ("lower step", (((65, 204), (79, 214), (105, 222), (128, 225), (154, 222), (180, 213), (192, 204)),),
         ((67, 211, 23, 7), (79, 219, 34, 8), (91, 225, 21, 6), (107, 229, 14, 5),
          (127, 233, 43, 10), (136, 232, 35, 8), (147, 231, 25, 6), (168, 225, 30, 7), (186, 216, 18, 6))),
        ("notch", (((107, 315), (127, 319), (148, 315)),),
         ((104, 310, 18, 7), (112, 318, 26, 8), (121, 322, 30, 8), (130, 322, 36, 9), (145, 318, 22, 8))),
    ),
}


def _ice(g, d):
    """Build a still overlay registered to the stone, with caps and gravity-hung ice."""
    basin = BASIN_SNOW[d.key]
    anchors = []
    for line in basin[2:]:
        for x, y in line:
            for q in range(3):
                h = float(hash01(x, q, ord(d.key)))
                anchors.append((x + q * 4 - 4, y + 4 + q % 2, 8 + 29 * h ** 1.7, 4 + 3 * h))
    features = (*WINTER[d.key], ("basin rim", basin, anchors))
    for name, caps, spikes in features:
        for cap in caps:
            path = np.array(cap, float)
            width = 12.0 if name == "basin rim" else 11.5
            if name == "notch":
                width = 6.5
            g.snow.append(dict(pts=path, w=width))
            if name in ("crown", "well", "upper rim", "lower step"):
                # A little drift on one shoulder keeps the stone's rim from reading as a white outline.
                side = path[1:4].copy()
                side[:, 1] -= 3
                g.snow.append(dict(pts=side, w=width * 0.90))
        for x, y, height, width in spikes:
            lean = (float(hash01(x, y, 451)) - 0.5) * height * 0.18
            pts = np.array(((x, y), (x + lean * 0.35, y + height * 0.54), (x + lean, y + height)))
            g.ice.append(dict(pts=pts, w=np.array((width, width * 0.48, 0.25)), lip=name))


# ---------------------------------------------------------------------------------------------------------- raster
_BASE_CACHE: dict = {}


def _ripple_fill(lum, hole, source):
    """Fill the pool where a painted stream stood with the ripples beside it, never a flat value (which the game drew as
    a standing blue panel, walk of 2026-12-12). Each hole pixel mirrors the water across the hole's left and right edge in
    its row and blends the two by distance."""
    out = lum.copy()
    mean = lum[source].mean() if source.any() else 0.5
    H, W = lum.shape
    for y in np.flatnonzero(hole.any(axis=1)):
        x = 0
        while x < W:
            if not hole[y, x]:
                x += 1
                continue
            x1 = x
            while x1 + 1 < W and hole[y, x1 + 1]:
                x1 += 1
            for px in range(x, x1 + 1):
                vals, weights = [], []
                for sx, dist in ((x - 1 - (px - x), px - x + 1), (x1 + 1 + (x1 - px), x1 - px + 1)):
                    if 0 <= sx < W and source[y, sx]:
                        vals.append(lum[y, sx])
                        weights.append(1.0 / dist)
                if not vals:                               # no water on either side: the nearest water below, else above
                    col = np.flatnonzero(source[:, px])
                    col = col[np.argsort(np.abs(col - y) + (col < y) * H)]
                    if col.size:
                        reflected = 2 * col[0] - y
                        out[y, px] = lum[col[np.abs(col - reflected).argmin()], px]
                    else:
                        out[y, px] = mean
                else:
                    out[y, px] = float(np.average(vals, weights=weights))
            x = x1 + 1
    return out


def _base(design_key):
    """The DRY picture on the ground at 2x, and the basin surface mask and its painted luminance (from the WET
    picture). A memo of immutable inputs (the two committed pictures), not state carried between frames."""
    if design_key in _BASE_CACHE:
        return _BASE_CACHE[design_key]
    dry = Image.open(ART / f"RM_Fountain_{design_key}_dry.png").convert("RGBA")
    wet = Image.open(ART / f"RM_Fountain_{design_key}_wet.png").convert("RGBA")
    fr = Image.open(ART / f"RM_Fountain_{design_key}_water_f1.png").convert("RGBA")
    W, H = dry.size
    bg = Image.new("RGBA", (W, H), GROUND + (255,))
    bg.alpha_composite(dry)
    base = bg.convert("RGB").resize((W * SS, H * SS), Image.LANCZOS)
    w = np.asarray(wet).astype(int); dr = np.asarray(dry).astype(int)
    blue = (w[..., 2] - w[..., 0] > 30) & (w[..., 3] > 128)
    diff = (np.abs(w[..., :3] - dr[..., :3]).sum(-1) > 60) & (w[..., 3] > 128)
    stream = np.asarray(fr)[..., 3] > 0
    # dilate the stream pixels by 1 so their soft edges go too
    st = stream.copy()
    st[1:] |= stream[:-1]; st[:-1] |= stream[1:]; st[:, 1:] |= stream[:, :-1]; st[:, :-1] |= stream[:, 1:]
    nb = blue.copy()                                        # foam counts only beside blue water (C's stones differ too)
    for _ in range(3):
        nb[1:] |= nb[:-1].copy(); nb[:-1] |= nb[1:].copy(); nb[:, 1:] |= nb[:, :-1].copy(); nb[:, :-1] |= nb[:, 1:].copy()
    surf = (blue | (diff & nb & (w[..., :3].mean(-1) > 170))) & ~st
    D = DESIGNS[design_key]
    # only the basin pools: the upper bowl, the well and the main basin (not the spill below the notch)
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy, a, b = D.water
    pool = ((xx - cx) / (a + 1)) ** 2 + ((yy - cy) / (b + 1)) ** 2 < 1
    if D.bowl:
        bx, by, ba, bb = D.bowl
        pool |= ((xx - bx) / (ba + 2)) ** 2 + ((yy - by) / (bb + 2)) ** 2 < 1
    if D.spring:
        sx, sy, sr = D.spring
        pool |= ((xx - sx) / (sr + 4)) ** 2 + ((yy - sy) / (sr * 0.6 + 4)) ** 2 < 1
    occ = np.zeros_like(pool)
    for o in D.occluders:
        if o[0] == "rect":
            occ |= (xx >= o[1]) & (xx <= o[3]) & (yy >= o[2]) & (yy <= o[4])
        else:
            occ |= ((xx - o[1]) / o[3]) ** 2 + ((yy - o[2]) / o[4]) ** 2 < 1
    # behind a stream there is surface too, unless stone stands in front of it
    filled = pool & (surf | (st & ~occ))
    lum = (w[..., :3].mean(-1) / 255.0)
    hole = filled & ~surf
    for x0, far_y, x1, foot_y in D.standing:             # painted water standing in the pool: not surface
        filled[:far_y, x0:x1 + 1] = False                # above the far water edge there is no pool
        hole[far_y:foot_y + 1, x0:x1 + 1] = filled[far_y:foot_y + 1, x0:x1 + 1]
    lum = _ripple_fill(lum, hole & filled, surf & filled & ~hole)
    _BASE_CACHE[design_key] = (base, filled, lum)
    return _BASE_CACHE[design_key]


PAD = (64, 40)                # the preview canvas pads the 256 x 384 sprite: spray in the wind leaves the footprint


@dataclass(frozen=True)
class Viewport:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def offset(self):
        return -self.left, -self.top

    @property
    def size(self):
        return self.right - self.left, self.bottom - self.top


DEFAULT_VIEW = Viewport(-PAD[0], -PAD[1], 256 + PAD[0], 384)


def geometry_bounds(g):
    """Conservative ship-pixel bounds including soft paint beyond the geometry's centers."""
    left, top, right, bottom = 8., 8., 248., 360.

    def include(x, y, dx, dy):
        nonlocal left, top, right, bottom
        if np.size(x):
            left = min(left, float(np.min(x - dx)))
            top = min(top, float(np.min(y - dy)))
            right = max(right, float(np.max(x + dx)))
            bottom = max(bottom, float(np.max(y + dy)))

    for r in (*g.ribbons, *g.mist, *g.ice, *g.snow):
        include(*r["pts"].T, np.max(r["w"]), np.max(r["w"]))
    for b in g.blobs:
        reach = np.hypot(b["ux"], b["uy"]) + b["r"] + 1
        include(b["x"], b["y"], reach, reach)
    for b in g.rings:
        include(b["x"], b["y"], b["rx"] + 2, b["ry"] + 2)
    for b in g.strands:
        include(b["x0"], b["y0"], b["w"] + 1, b["w"] + 1)
        include(b["x1"], b["y1"], b["w"] + 1, b["w"] + 1)
    for b in g.flames:
        include(b["x"], b["y"], 1.5 * b["w"] + abs(b["lean"] * b["h"]), 1.24 * b["h"] + b["w"])
    for b in g.smoke:
        include(b["x"], b["y"], b["r"], b["r"])
    return left, top, right, bottom


def _viewport(bounds):
    left, top, right, bottom = bounds
    # Align bounds to native pixels so both review scales sample the art consistently.
    step = 4
    margin = 16
    return Viewport(min(DEFAULT_VIEW.left, math.floor((left - margin) / step) * step),
                    min(DEFAULT_VIEW.top, math.floor((top - margin) / step) * step),
                    max(DEFAULT_VIEW.right, math.ceil((right + margin) / step) * step),
                    max(DEFAULT_VIEW.bottom, math.ceil((bottom + margin) / step) * step))


@lru_cache(maxsize=128)
def loop_viewport(case):
    """One viewport contains every tick of the loop, allowing a stable camera in GIFs."""
    if case.temp_c < LIQUIDS[case.liquid].freeze_c:
        return _viewport(geometry_bounds(geometry(0, case)))
    boxes = np.array([geometry_bounds(geometry(t, case)) for t in range(case.period_ticks)])
    return _viewport((*boxes[:, :2].min(axis=0), *boxes[:, 2:].max(axis=0)))


def _shift(geom: Geom, dx: float, dy: float) -> Geom:
    """A copy of the frame's geometry moved by (dx, dy): the raster's padding. Pure."""
    g = Geom(surface=dict(geom.surface))
    for r in geom.ribbons:
        g.ribbons.append(dict(r, pts=r["pts"] + (dx, dy)))
    for r in geom.mist:
        g.mist.append(dict(r, pts=r["pts"] + (dx, dy)))
    for r in geom.ice:
        g.ice.append(dict(r, pts=r["pts"] + (dx, dy)))
    for r in geom.snow:
        g.snow.append(dict(r, pts=r["pts"] + (dx, dy)))
    for b in geom.blobs:
        g.blobs.append(dict(b, x=b["x"] + dx, y=b["y"] + dy))
    for b in geom.rings:
        g.rings.append(dict(b, x=b["x"] + dx, y=b["y"] + dy))
    for b in geom.strands:
        g.strands.append(dict(b, x0=b["x0"] + dx, y0=b["y0"] + dy, x1=b["x1"] + dx, y1=b["y1"] + dy))
    for b in geom.flames:
        g.flames.append(dict(b, x=b["x"] + dx, y=b["y"] + dy))
    for b in geom.smoke:
        g.smoke.append(dict(b, x=b["x"] + dx, y=b["y"] + dy))
    return g


def _canvas(design_key, viewport=DEFAULT_VIEW):
    base, _, _ = _base(design_key)
    c = Image.new("RGB", tuple(v * SS for v in viewport.size), GROUND)
    c.paste(base, tuple(v * SS for v in viewport.offset))
    return c


def render(geom: Geom, case: Case, viewport=None) -> Image.Image:
    d = DESIGNS[case.design]
    lq = LIQUIDS[case.liquid]
    _, mask, lum = _base(case.design)
    if viewport is None:
        viewport = _viewport(geometry_bounds(geom))
    pad = viewport.offset
    img = _canvas(case.design, viewport)
    S = SS
    frozen = geom.surface.get("frozen")
    pigment = paint.PIGMENTS["ice" if frozen else case.liquid]
    if geom.liquid_quads() > 0 or frozen:
        paint.surface(img, d, pigment, geom.surface, mask, lum, pad, S)
    if frozen:
        paint.ice_cracks(img, d, mask, pad, S, hash01)
    geom = _shift(geom, *pad)
    paint.landings(img, geom.rings, pigment, mask, pad, S)
    for r in geom.snow:
        paint.snow_cap(img, r["pts"], r["w"], S, pad)
    for r in geom.ice:
        paint.icicle(img, r["pts"], r["w"], S, pad)
    for r in geom.mist:
        paint.ribbon(img, r["pts"], r["w"], paint.MIST, True, geom.surface["t"], S, opacity=r["alpha"])
    for r in geom.ribbons:
        paint.ribbon(img, r["pts"], r["w"], pigment, r["sheet"], geom.surface["t"], S,
                     outlet=r.get("kind") == "spill")
    for strand in geom.strands:
        for x0, y0, x1, y1, w in zip(strand["x0"], strand["y0"], strand["x1"], strand["y1"], strand["w"]):
            paint.ribbon(img, [(x0, y0), (x1, y1)], [w, w], pigment, False, geom.surface["t"], S)
    for b in geom.blobs:
        for x, y, ux, uy, r, rgba in zip(b["x"], b["y"], b["ux"], b["uy"], b["r"], b["rgba"]):
            paint.droplet(img, x*S, y*S, ux*S, uy*S, r*S, pigment, rgba[3] / 255)
    paint.firelight(img, geom.flames, S)
    for cloud in geom.smoke:
        for x, y, r, rgba in zip(cloud["x"], cloud["y"], cloud["r"], cloud["rgba"]):
            paint.smoke(img, x*S, y*S, r*S, rgba, (x - pad[0]) * S, (y - pad[1]) * S)
    for flames in geom.flames:
        vals = (flames[key] for key in ("x", "y", "h", "w", "lean", "heat", "wob"))
        for x, y, h, w, lean, heat, wobble in zip(*vals):
            paint.flame(img, x*S, y*S, h*S, w*S, lean, heat, wobble, lq.burns == "slow")
    return img


def frame(tick: int, case: Case) -> Image.Image:
    return render(geometry(tick, case), case)


if __name__ == "__main__":
    import sys
    import time
    c = Case(design=sys.argv[1] if len(sys.argv) > 1 else "B")
    t0 = time.perf_counter(); g = geometry(37, c); t1 = time.perf_counter()
    im = render(g, c); t2 = time.perf_counter()
    if os.environ.get("OUT"):
        im.save(os.environ["OUT"])
    print("quads", g.quads(), "geom ms %.2f raster ms %.1f" % ((t1 - t0) * 1e3, (t2 - t1) * 1e3))
