"""RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN: the FlowWorks fountain's moving liquid as a PURE FUNCTION.

    geometry(tick, case) -> Geom    the quads of one frame: a function of the tick, the flow schedule, the wind, the
                                    temperature, the liquid, the design and the lit flag; nothing is carried between frames
    render(geom, case) -> RGB image at 2x the ship canvas (512 x 768); previews.py scales it to 4x and to true scale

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
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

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

    # everything below is derived from theta; no other per-liquid number drives the look
    @property
    def v_scale(self):                 # how fast the same flow throws it (height goes as the square)
        return 1.0 - 0.72 * self.theta ** 1.4

    @property
    def break_frac(self):              # how far along its flight the ribbon holds before it breaks (> 1: never)
        t = self.theta
        return 0.5 + 0.45 * t + (6.0 * (t - 0.8) if t > 0.8 else 0.0)

    def break_for(self, kind):
        """The break fraction for a stream kind: a sheet over a lip holds longer than an arc, an arc than a jet's top."""
        m = {"arc": 0.6, "curtain": 0.3, "spill": 0.2}.get(kind, 1.0)
        return 1.0 - (1.0 - self.break_frac) * m

    @property
    def piece_rate(self):              # pieces a second per stream, after the break
        return 3.0 + 70.0 * (1.0 - self.theta) ** 2

    @property
    def piece_r(self):                 # piece half-size, px
        return 0.9 + 4.2 * self.theta

    @property
    def spread(self):                  # jitter velocity of a piece after the break, px/s
        return 4.0 + 30.0 * (1.0 - self.theta)

    @property
    def width_k(self):                 # ribbon width factor
        return 1.0 + 1.3 * self.theta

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
    "chemfuel": Liquid("chemfuel", 0.08, (205, 140, 55, 170), (235, 185, 105, 200), (255, 240, 200, 230),
                       (120, 70, 20), (215, 150, 70), -60.0, burns="fast"),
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


@dataclass(frozen=True)
class Design:
    key: str
    water: tuple                       # basin water ellipse on screen: cx, cy, a, b
    streams: tuple
    bowl: tuple = ()                   # A's upper bowl ellipse: cx, cy, a, b
    spring: tuple = ()                 # C's well: cx, cy, r
    occluders: tuple = ()              # stone in the basin, in front of its water: ("rect", x0, y0, x1, y1) | ("ell", cx, cy, a, b)

    @property
    def K(self):
        return self.water[3] / self.water[2]


# measured on the aligned wet pictures (art_source/NextArt_2026-11-29/fountain_three_aligned, grid views 2026-11-30)
DESIGNS = {
    "A": Design("A", water=(128, 234, 105, 56), bowl=(128, 84, 44, 22), occluders=(("rect", 107, 92, 149, 244),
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
    wind: float = 0.0                  # 0 calm ... 1 strong
    temp_c: float = 20.0
    lit: bool = False
    alg: str = "ribbon"                # ribbon | pieces
    period_ticks: int = 240            # the loop period P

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
    a = 230.0 * case.wind * gust * (1.0 - 0.75 * lq.theta)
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
    blobs: list = field(default_factory=list)       # arrays: x, y, ux, uy, r, rgba (n,4)
    rings: list = field(default_factory=list)       # arrays: x, y, rx, ry, alpha, rgb
    strands: list = field(default_factory=list)     # arrays: x0, y0, x1, y1, w, rgba
    flames: list = field(default_factory=list)      # arrays: x, y, h, w, lean, heat (0..1)
    smoke: list = field(default_factory=list)       # arrays: x, y, r, rgba
    ice: list = field(default_factory=list)         # dict(pts, w)
    surface: dict = field(default_factory=dict)     # basin: level, frozen, burning, shimmer phase

    def quads(self):
        """The count of quads a GPU would draw: a ribbon segment, a piece, a ring, a strand, a flame, a puff each one."""
        n = sum(max(0, len(r["pts"]) - 1) for r in self.ribbons)
        n += sum(len(b["x"]) for b in self.blobs)
        n += sum(len(b["x"]) for b in self.rings)
        n += sum(len(b["x0"]) for b in self.strands)
        n += sum(len(b["x"]) for b in self.flames)
        n += sum(len(b["x"]) for b in self.smoke)
        n += sum(max(0, len(r["pts"]) - 1) for r in self.ice)
        return n

    def liquid_quads(self):
        return self.quads() - sum(len(b["x"]) for b in self.flames) - sum(len(b["x"]) for b in self.smoke)


def ballistic(st, lq, case, s, tau, K, jit=None, wind_k=1.0):
    """Screen position and screen velocity of parcels launched at s (array) at age tau (array)."""
    f, _ = flow_at(s, case)
    sp = np.sqrt(np.maximum(f, 0.0)) * lq.v_scale
    vx, vy, vz = (np.asarray(c, float) * sp for c in st.v)
    if jit is not None:
        vx = vx + jit[0]; vy = vy + jit[1]; vz = vz + jit[2]
    ax, ay = wind_acc(s, case, lq)
    ax = ax * wind_k; ay = ay * wind_k
    X = vx * tau + 0.5 * ax * tau ** 2
    Y = vy * tau + 0.5 * ay * tau ** 2
    Z = vz * tau - 0.5 * G * tau ** 2
    sx = st.origin[0] + X
    sy = st.origin[1] + Y * K - Z
    dvx = vx + ax * tau
    dvy = (vy + ay * tau) * K - (vz - G * tau)
    return sx, sy, Z, dvx, dvy, f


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
        _ice(g, d, lq, case)
        return g
    for st in d.streams:
        if st.kind == "path":
            _path_stream(g, d, st, lq, case, t)
        else:
            _ballistic_stream(g, d, st, lq, case, t)
    if d.spring:
        _spring(g, d, lq, case, t)
    if case.lit and lq.burns:
        _fire(g, d, lq, case, t)
    return g


def _ballistic_stream(g, d, st, lq, case, t):
    P, K = case.P, d.K
    # the longest flight at full flow sets the window of live parcels
    vz_full = st.v[2] * lq.v_scale
    T_full = float(flight_time(vz_full, st.z_land if st.z_land < 0 else -0.5)) + 0.05
    if st.landing == "water":
        T_full = float(flight_time(vz_full, st.z_land - WALL)) + 0.05
    sheet = st.kind in ("curtain", "spill")
    w0 = st.width * (1.0 if sheet else lq.width_k)             # a sheet is as wide as its lip, whatever the liquid
    seed = st.sid * 1000 + ord(d.key)
    if case.alg == "pieces":
        _pieces_only(g, d, st, lq, case, t, T_full, w0, seed)
        return
    # ---- the ribbon: parcels at ages 0 .. break age, sampled at fixed ages (the samples move with the flow)
    nseg = 14 if lq.theta < 0.3 else 26
    tau = np.linspace(0.0, 1.0, nseg + 1)
    s = t - tau * T_full
    f, spill = flow_at(s, case)
    fl = spill if st.kind == "spill" else f
    sp = np.sqrt(np.maximum(fl, 0.0)) * lq.v_scale
    vz = st.v[2] * sp
    Tland = flight_time(vz, st.z_land if st.z_land < 0 else -0.5)
    Tland = np.where(fl > 1e-3, Tland, 0.0)
    brk = lq.break_for(st.kind) * Tland
    if st.kind == "jet":
        brk = np.minimum(brk, (vz / G) * (0.75 + 0.6 * lq.theta))
    age = tau * T_full
    alive = (age <= np.minimum(brk, Tland)) & (fl > 0.02)
    sx, sy, Z, dvx, dvy, _ = ballistic(st, lq, case, s, age, K)
    if st.kind == "spill":
        sx, sy, Z, dvx, dvy, _ = _spill_pos(st, lq, case, s, age, K, fl)
    # sputter: tar's gas pockets thin the ribbon for a moment
    sput = _sputter_gate(st, lq, case, s)
    bead = 1.0 + lq.bead * (0.45 if sheet and lq.theta < 0.8 else 1.0) * np.sin(2 * np.pi * s / P * 16 + st.sid)
    w = w0 * flow_width(fl) * bead * (1.0 - 0.7 * sput)
    if st.kind in ("curtain", "spill"):
        # a thin sheet widens a little as it falls; a thick one draws in to a tongue
        w = w * (0.85 + 0.25 * (1.0 - lq.theta) * np.minimum(age / 0.25, 1.0))
    else:
        w = w * (1.0 - 0.35 * np.minimum(age / max(T_full, 1e-3), 1.0))
    idx = np.flatnonzero(alive)
    if idx.size >= 2:
        # the ribbon is the contiguous run from the spout
        run = idx[: np.argmax(np.diff(np.r_[idx, idx[-1] + 2]) != 1) + 1]
        if run.size >= 2:
            g.ribbons.append(dict(pts=np.stack([sx[run], sy[run]], 1), w=w[run], body=lq.body, core=lq.core, hi=lq.hi,
                                  phase=(s[run] * 9.0) % 1.0, sheet=st.kind in ("curtain", "spill"), tar=lq.theta > 0.8))
    # where the ribbon itself reaches the surface without breaking (tar's rope, a sheet's foot): a landing emitter
    # the parcel landing now: launched Tland ago; when the ribbon holds that far, its foot is a landing emitter
    f_now, sp_now = flow_at(np.array([t]), case)
    fl_now = float((sp_now if st.kind == "spill" else f_now)[0])
    if fl_now > 0.02 and lq.break_for(st.kind) >= 0.85 and st.kind != "jet":
        vz_now = st.v[2] * math.sqrt(fl_now) * lq.v_scale
        Tl_now = float(flight_time(vz_now, st.z_land))
        s_l = np.array([t - Tl_now])
        if st.kind == "spill":
            fx, fy = _spill_pos(st, lq, case, s_l, np.array([Tl_now]), K, flow_at(s_l, case)[1])[:2]
        else:
            fx, fy = ballistic(st, lq, case, s_l, np.array([Tl_now]), K)[:2]
        _landing_emitter(g, d, st, lq, case, t, float(fx[0]), float(fy[0]))
    elif st.kind == "jet" and lq.break_frac > 1.0 and np.any(alive):
        _landing_emitter(g, d, st, lq, case, t, st.origin[0], st.origin[1] + 1)
    # ---- the pieces: launched at discrete times, drawn only after their own break age
    dt = 1.0 / lq.piece_rate
    if st.kind in ("curtain", "spill"):
        dt = dt / 2.2                                        # a sheet breaks into more pieces across its width
    k, kn, N = launch_window(t, T_full, dt, P)
    sk = k * dt
    ag = t - sk
    fk, spk = flow_at(sk, case)
    flk = spk if st.kind == "spill" else fk
    h1, h2, h3, h4, h5 = (hash01(kn, seed, q) for q in (1, 2, 3, 4, 5))
    spd = np.sqrt(np.maximum(flk, 0.0)) * lq.v_scale
    vzk = st.v[2] * spd
    Tl = flight_time(vzk, st.z_land if st.z_land < 0 else -0.5)
    bk = np.minimum(lq.break_for(st.kind) * (0.88 + 0.24 * h1), 1.02) * Tl
    if lq.break_for(st.kind) > 1.0:
        bk = Tl * 2.0
    if st.kind == "jet":
        bk = np.minimum(bk, (vzk / G) * (0.6 + 0.5 * h1 + 0.6 * lq.theta))
    jsp = lq.spread * (0.4 + 0.6 * np.sqrt(np.maximum(flk, 0.0)))
    ang = 2 * np.pi * h2
    jx, jy, jz = jsp * np.cos(ang) * h3, jsp * np.sin(ang) * h3, jsp * (h4 - 0.5) * 0.6
    if st.kind in ("curtain", "spill"):
        # spread across the sheet's width at the lip
        lat = (h5 - 0.5) * st.width * lq.width_k * 0.9
    else:
        lat = np.zeros_like(h5)
    since = np.maximum(ag - bk, 0.0)
    if st.kind == "spill":
        sx2, sy2, Z2, dvx2, dvy2, _ = _spill_pos(st, lq, case, sk, ag, d.K, flk)
    else:
        sx2, sy2, Z2, dvx2, dvy2, _ = ballistic(st, lq, case, sk, ag, d.K, wind_k=1.0 + 0.8 * (1 - lq.theta))
    px = sx2 + lat + jx * since
    py = sy2 + (jy * d.K - jz) * since
    # landing: at the water level when over the basin, else WALL lower on the ground
    zl = st.z_land
    z_now = Z2 + jz * since
    over_rim = _land_level(st, d, px, py)
    zl_eff = np.where(over_rim, zl - WALL, zl)
    live = (ag > bk) & (z_now > zl_eff) & (flk > 0.02) & (ag < T_full + 0.4)
    if st.kind == "jet" and st.landing == "bowl":
        live &= z_now > st.z_land - 1.0
    # tar never breaks: its pieces are the sputters only
    if lq.break_frac > 1.0:
        live &= False
    r = lq.piece_r * (0.6 + 0.8 * h4) * (0.6 + 0.4 * np.sqrt(np.maximum(flk, 0.0)))
    stretch = np.clip(np.hypot(dvx2, dvy2) * 0.012 * (1.0 - lq.theta), 0.0, 4.0)
    sel = np.flatnonzero(live)
    if sel.size:
        v = np.hypot(dvx2[sel], dvy2[sel]) + 1e-6
        ux = dvx2[sel] / v * (r[sel] * (1.0 + stretch[sel]))
        uy = dvy2[sel] / v * (r[sel] * (1.0 + stretch[sel]))
        col = np.tile(np.array(lq.core if lq.theta < 0.5 else lq.body, float), (sel.size, 1))
        if lq.theta < 0.5:
            col[:, 3] = col[:, 3] * (0.75 + 0.25 * h3[sel])
        g.blobs.append(dict(x=px[sel], y=py[sel], ux=ux, uy=uy, r=r[sel], rgba=col, hi=lq.hi))
        if lq.strand > 0:
            _strands(g, px, py, live, ag - bk, lq)
    # landings of the pieces that came down in the last moment: rings, splats, flecks
    _piece_landings(g, d, st, lq, case, t, sk, bk, Tl, jx, jy, jz, lat, flk, h1, h2, kn, seed)
    if lq.sputter_rate > 0:
        _sputters(g, d, st, lq, case, t, seed)
    if lq.theta > 0.8 and st.kind != "jet":
        _gob(g, d, st, lq, case, t)


def _spill_pos(st, lq, case, s, age, K, fl):
    """A spill sheet: over the notch lip and down the basin's outer wall to the ground, then nothing."""
    sp = np.sqrt(np.maximum(fl, 0.0)) * lq.v_scale
    vy = st.v[1] * sp
    ax, ay = wind_acc(s, case, lq)
    X = 0.5 * ax * 0.2 * age ** 2
    Y = vy * age
    Z = -0.5 * G * age ** 2
    sx = st.origin[0] + X
    sy = st.origin[1] + Y * K - Z
    return sx, sy, Z, ax * 0.2 * age, vy * K + G * age, fl


def flow_width(f):
    """How wide a stream is for the flow drawn: a thread at a trickle, full at full flow (the gauge reads here too)."""
    return 0.12 + 0.88 * np.maximum(f, 0.0) ** 0.75


def _gob(g, d, st, lq, case, t):
    """Very thick liquid (tar): a gob swells at the mouth, hangs, then drops down the rope. Three a loop, closed form."""
    P = case.P
    Tg = P / 3.0
    ph = ((t + 0.37 * st.sid * Tg) % Tg) / Tg
    f, sp = flow_at(np.array([t]), case)
    fl = float((sp if st.kind == "spill" else f)[0])
    if fl < 0.05:
        return
    w = st.width * (lq.width_k if st.kind != "curtain" and st.kind != "spill" else 1.0)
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
    f, spill = flow_at(te, case)
    fl = spill if st.kind == "spill" else f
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


def _piece_landings(g, d, st, lq, case, t, sk, bk, Tl, jx, jy, jz, lat, flk, h1, h2, kn, seed):
    """Each piece that landed in the last moment leaves a ring (thin), a splat with flecks (mucus) or a dent (tar)."""
    if lq.break_frac > 1.0:
        return
    # the landing time of each piece: its parcel's flight time (the small vertical jitter after the break is ignored)
    tl = Tl
    since_land = t - (sk + tl)
    life = 0.45 + 1.3 * lq.theta
    m = (since_land >= 0) & (since_land < life) & (flk > 0.02) & (tl > bk)
    if st.kind == "spill" or not np.any(m):
        return
    sel = np.flatnonzero(m)
    ag = tl[sel]
    sx, sy, Z, _, _, _ = ballistic(st, lq, case, sk[sel], ag, d.K, wind_k=1.0 + 0.8 * (1 - lq.theta))
    since_b = np.maximum(ag - bk[sel], 0.0)
    x = sx + lat[sel] + jx[sel] * since_b
    y = sy + (jy[sel] * d.K - jz[sel]) * since_b
    if st.landing == "water":
        wet = in_water(d, x, y)
        y = np.where(wet, y, y + WALL)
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
    dt = 1.0 / (480.0 if st.kind in ("curtain", "spill") else 160.0)
    k, kn, N = launch_window(t, T_full, dt, P)
    sk = k * dt
    ag = t - sk
    f, spill = flow_at(sk, case)
    fl = spill if st.kind == "spill" else f
    h1, h2, h3, h4, h5 = (hash01(kn, seed, q) for q in (1, 2, 3, 4, 5))
    jsp = lq.spread * 0.7
    ang = 2 * np.pi * h2
    jx, jy, jz = jsp * np.cos(ang) * h3, jsp * np.sin(ang) * h3, jsp * (h4 - 0.5) * 0.6
    lat = (h5 - 0.5) * st.width * lq.width_k * 0.9 if st.kind in ("curtain", "spill") else np.zeros_like(h5)
    if st.kind == "spill":
        sx, sy, Z, dvx, dvy, _ = _spill_pos(st, lq, case, sk, ag, d.K, fl)
    else:
        sx, sy, Z, dvx, dvy, _ = ballistic(st, lq, case, sk, ag, d.K)
    px = sx + lat + jx * ag
    py = sy + (jy * d.K - jz) * ag
    zl = st.z_land
    over = _land_level(st, d, px, py)
    zl_eff = np.where(over, zl - WALL, zl)
    live = ((Z + jz * ag) > zl_eff) & (fl > 0.02)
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
    f_now, _ = flow_at(np.array([t]), case)
    speed_full = 150.0 * lq.v_scale
    T = L / max(speed_full, 1e-3)
    n = 22 if lq.theta < 0.3 else 34
    tau = np.linspace(0, 1, n + 1)
    s = t - tau * T
    f, _ = flow_at(s, case)
    sp = speed_full * (0.4 + 0.6 * np.sqrt(np.maximum(f, 0.0)))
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
    h = (2.0 + 7.0 * fm) * lq.v_scale ** 2 * (1 + 0.15 * math.sin(2 * math.pi * t / P * 24))
    g.blobs.append(dict(x=np.array([cx]), y=np.array([cy - h * 0.5]), ux=np.array([rr * 0.75]), uy=np.array([0.0]),
                        r=np.array([max(h * 0.6, 1.5)]), rgba=np.array([lq.core], float), hi=lq.hi))


def _fire(g, d, lq, case, t):
    """A lit fountain of a burning liquid: flame along each stream and over the basin, smoke above. Closed form:
    each tongue and each puff is born at k*dt (hash jitter), grows, flickers and dies over its life. Chemfuel: tall,
    bright, fast, little smoke. Tar: lower, redder, slower flames under heavy black smoke."""
    P = case.P
    slow = lq.burns == "slow"
    cx, cy, a, b = d.water
    ax, _ = wind_acc(np.array([t]), case, lq)
    lean = float(ax[0]) * 0.004
    mask = _base(d.key)[1]
    H, W = mask.shape
    fx, fy, fh, fw, fl_, fheat, fwob = [], [], [], [], [], [], []
    # along the streams: a tongue at every other ribbon sample, flickering (periodic in P)
    for ri, r in enumerate(g.ribbons):
        pts = r["pts"]
        idx = range(0, len(pts), 2) if not r["sheet"] else [len(pts) - 1]
        for i in idx:
            ph = float(hash01(i, ri, 51))
            fr = 10 if not slow else 4
            fl = 0.5 + 0.5 * math.sin(2 * math.pi * (t / P * fr * 4 + ph))
            fx.append(pts[i, 0]); fy.append(pts[i, 1] + 1)
            big = 1.0 if not r["sheet"] else 1.8
            fh.append(big * (17.0 if not slow else 11.0) * (0.55 + 0.45 * fl))
            fw.append(big * (10.0 if not slow else 10.0) + min(r["w"][i], 12) * 0.4)
            fl_.append(lean); fheat.append(0.95 if not slow else 0.6); fwob.append(2 * math.pi * ph + t * 6)
    # over the basin: tongues born at k*dt at seeded visible places on the surface
    dt = 0.008 if not slow else 0.035
    life = 0.55 if not slow else 1.6
    k, kn, N = launch_window(t, life, dt, P)
    age = t - k * dt
    h1, h2, h3 = hash01(kn, 71), hash01(kn, 72), hash01(kn, 73)
    rr = np.sqrt(h1) * 0.92
    th = 2 * np.pi * h2
    x = cx + a * rr * np.cos(th); y = cy + b * rr * np.sin(th)
    xi = np.clip(x.astype(int), 0, W - 1); yi = np.clip(y.astype(int), 0, H - 1)
    vis = mask[yi, xi] & (age >= 0)
    u = np.clip(age / life, 0, 1)
    hgt = (34.0 if not slow else 22.0) * np.sin(np.pi * u) ** 0.7 * (0.55 + 0.6 * h3)
    for i in np.flatnonzero(vis):
        fx.append(x[i]); fy.append(y[i]); fh.append(hgt[i]); fw.append((17.0 if not slow else 16.0) + 7.0 * h3[i])
        fl_.append(lean + (h2[i] - 0.5) * 0.3); fheat.append((1.0 - 0.5 * u[i]) * (1.0 if not slow else 0.65))
        fwob.append(2 * math.pi * float(h1[i]) + age[i] * (9 if not slow else 3))
    if fx:
        g.flames.append(dict(x=np.array(fx), y=np.array(fy), h=np.array(fh), w=np.array(fw), lean=np.array(fl_),
                             heat=np.array(fheat), wob=np.array(fwob)))
    # smoke: puffs from the basin, rising, growing, drifting with the wind
    sdt = 0.2 if not slow else 0.06
    slife = 2.2 if not slow else 3.6
    k, kn, N = launch_window(t, slife, sdt, P)
    age = t - k * sdt
    h1, h2, h3 = hash01(kn, 81), hash01(kn, 82), hash01(kn, 83)
    u = np.clip(age / slife, 0, 1)
    sx = cx + (h1 - 0.5) * a * 1.3 + float(ax[0]) * 0.3 * age ** 2 + (h3 - 0.5) * 12 * age
    sy = cy - 24 - (45.0 if not slow else 32.0) * age - 10 * h2
    r = (5.0 if not slow else 9.0) + (14.0 if not slow else 26.0) * u
    al = (55.0 if not slow else 215.0) * np.sin(np.pi * u) ** 0.5
    grey = 160.0 if not slow else 26.0
    ok = (age >= 0) & (sy > -PAD[1] - 20)
    col = np.stack([np.full(ok.sum(), grey), np.full(ok.sum(), grey), np.full(ok.sum(), grey * 0.95), al[ok]], 1)
    g.smoke.append(dict(x=sx[ok], y=sy[ok], r=r[ok], rgba=col))


def _ice(g, d, lq, case):
    """Below the freezing point: the jet is an ice picture, its streams as they stood at full flow, still."""
    calm = replace(case, schedule="full", wind=0.0, temp_c=20.0, lit=False, alg="ribbon")
    warm = Geom()
    for st in d.streams:
        if st.kind == "path":
            _path_stream(warm, d, st, lq, calm, 0.0)
        else:
            _ballistic_stream(warm, d, st, lq, calm, 0.0)
    for r in warm.ribbons:
        g.ice.append(dict(pts=r["pts"], w=r["w"] * 1.15, sheet=r["sheet"]))


# ---------------------------------------------------------------------------------------------------------- raster
_BASE_CACHE: dict = {}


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
    mean = lum[filled].mean() if filled.any() else 0.5
    lum = np.where(surf, lum, mean)
    _BASE_CACHE[design_key] = (base, filled, lum)
    return _BASE_CACHE[design_key]


def _surface(img, d, lq, geom, mask, lum):
    """Paint the basin pools in the liquid's colour from the wet picture's painted luminance, with a moving shimmer;
    ice when frozen; a fire glow when burning. Periodic in P."""
    s = geom.surface
    H, W = mask.shape
    yy, xx = np.mgrid[0:H, 0:W]
    L = lum.copy()
    if lq.theta > 0.4:
        L = 0.45 + (L - L[mask].mean()) * (0.35 if lq.theta < 0.8 else 0.2)   # thick: fewer, softer highlights
    if s["frozen"]:
        dark, light = np.array((150, 178, 200)), np.array((235, 244, 250))
        L = 0.55 + 0.45 * (L - 0.5)
    else:
        dark, light = np.array(lq.surf_dark), np.array(lq.surf_light)
        k = 2 * np.pi / s["P"]
        L = L + 0.07 * np.sin(xx * 0.21 + yy * 0.37 - s["t"] * k * 6) * np.sin(xx * 0.13 - yy * 0.29 + s["t"] * k * 4)
    L = np.clip(L, 0, 1)
    rgb = dark[None, None, :] * (1 - L[..., None]) + light[None, None, :] * L[..., None]
    if s["burning"]:
        if lq.burns == "fast":
            rgb = rgb * 0.5 + np.array((255, 170, 60)) * 0.5
        else:
            k = 2 * np.pi / s["P"]
            emb = np.clip((np.sin(xx * 0.09 + s["t"] * k * 2) * np.sin(yy * 0.17 - xx * 0.05 - s["t"] * k) - 0.2) * 1.6, 0, 1)
            rgb = rgb * (1 - 0.7 * emb[..., None]) + np.array((200, 70, 15)) * 0.7 * emb[..., None]
    a = mask.astype(float)
    alpha = 1.0 if (lq.theta > 0.4 or s["frozen"]) else 0.92
    layer = np.zeros((H, W, 4), np.uint8)
    layer[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    layer[..., 3] = (a * 255 * alpha).astype(np.uint8)
    lay = Image.fromarray(layer, "RGBA").resize((W * SS, H * SS), Image.BILINEAR)
    img.paste(lay, (PAD[0] * SS, PAD[1] * SS), lay)
    if s["frozen"]:
        dr = ImageDraw.Draw(img, "RGBA")
        cx, cy, aa, bb = d.water
        for q in range(9):                                     # cracks in the ice, a fixed pattern from the seed
            h = hash01(q, 501, np.arange(8))
            x0 = cx + (float(h[0]) - 0.5) * aa * 1.3; y0 = cy + (float(h[1]) - 0.5) * bb * 1.2
            ptsc = [(x0, y0)]
            for j in range(4):
                hj = hash01(q, j, 502)
                ptsc.append((ptsc[-1][0] + (float(hj) - 0.5) * 30, ptsc[-1][1] + (float(hash01(q, j, 503)) - 0.5) * 12))
            ptsc = [((px + PAD[0]) * SS, (py + PAD[1]) * SS) for px, py in ptsc if mask[int(min(max(py, 0), H - 1)), int(min(max(px, 0), W - 1))]]
            if len(ptsc) >= 2:
                dr.line(ptsc, fill=(120, 150, 175, 150), width=SS)


def _poly_ribbon(pts, w):
    p = np.asarray(pts, float)
    t = np.gradient(p, axis=0)
    t /= (np.hypot(t[:, 0], t[:, 1])[:, None] + 1e-9)
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    left = p + n * (w[:, None] / 2)
    right = p - n * (w[:, None] / 2)
    return np.vstack([left, right[::-1]]), t, n


PAD = (64, 40)                # the preview canvas pads the 256 x 384 sprite: spray in the wind leaves the footprint


def _shift(geom: Geom, dx: float, dy: float) -> Geom:
    """A copy of the frame's geometry moved by (dx, dy): the raster's padding. Pure."""
    g = Geom(surface=dict(geom.surface))
    for r in geom.ribbons:
        g.ribbons.append(dict(r, pts=r["pts"] + (dx, dy)))
    for r in geom.ice:
        g.ice.append(dict(r, pts=r["pts"] + (dx, dy)))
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


def _canvas(design_key):
    base, mask, lum = _base(design_key)
    W, H = base.size
    c = Image.new("RGB", (W + 2 * PAD[0] * SS, H + PAD[1] * SS), GROUND)
    c.paste(base, (PAD[0] * SS, PAD[1] * SS))
    return c


def _flame_poly(x, y, h, w, lean, wob):
    """A tongue of flame: a teardrop with a wavy tip, as a polygon."""
    pts = []
    n = 7
    for i in range(n + 1):                                    # left side up
        u = i / n
        pts.append((x - w / 2 * math.sin(math.pi * (0.15 + 0.85 * (1 - u)) ) ** 0.6 * (1 - u) ** 0.35 * (1 + 0.2 * math.sin(u * 5 + wob)) + lean * h * u * u, y - h * u))
    for i in range(n, -1, -1):                                # right side down
        u = i / n
        pts.append((x + w / 2 * math.sin(math.pi * (0.15 + 0.85 * (1 - u)) ) ** 0.6 * (1 - u) ** 0.35 * (1 + 0.2 * math.sin(u * 4 - wob)) + lean * h * u * u, y - h * u))
    pts.append((x, y + w * 0.2))
    return pts


def render(geom: Geom, case: Case) -> Image.Image:
    d = DESIGNS[case.design]
    lq = LIQUIDS[case.liquid]
    base, mask, lum = _base(case.design)
    img = _canvas(case.design)
    S = SS
    has_liquid = geom.liquid_quads() > 0 or geom.surface.get("frozen")
    if has_liquid:
        _surface(img, d, lq, geom, mask, lum)
    geom = _shift(geom, PAD[0], PAD[1])
    dr = ImageDraw.Draw(img, "RGBA")
    # rings on the surface
    for rg in geom.rings:
        for i in range(len(rg["x"])):
            x, y, rx, ry = rg["x"][i] * S, rg["y"][i] * S, rg["rx"][i] * S, rg["ry"][i] * S
            c = tuple(int(v) for v in rg["rgb"][i]) + (int(max(0, min(255, rg["alpha"][i]))),)
            dr.ellipse([x - rx, y - ry, x + rx, y + ry], outline=c, width=max(1, S))
    # ice
    for r in geom.ice:
        poly, t_, n_ = _poly_ribbon(r["pts"] * S, r["w"] * S)
        dr.polygon([tuple(p) for p in poly], fill=(214, 232, 244, 235), outline=(140, 168, 190, 255))
        core, _, _ = _poly_ribbon(r["pts"] * S, r["w"] * S * 0.35)
        dr.polygon([tuple(p) for p in core], fill=(250, 253, 255, 200))
        if r["sheet"]:                                        # icicles along the lower edge of a sheet
            p = r["pts"][-1]
            for q in range(5):
                hx = (q - 2) * r["w"][-1] * 0.22
                L = 4 + 5 * float(hash01(q, int(p[0]), 7))
                dr.polygon([((p[0] + hx - 1.5) * S, p[1] * S), ((p[0] + hx + 1.5) * S, p[1] * S),
                            ((p[0] + hx) * S, (p[1] + L) * S)], fill=(225, 240, 250, 240))
    # ribbons: body, core, highlights that ride the flow
    for r in geom.ribbons:
        pts = r["pts"] * S
        w = r["w"] * S
        poly, t_, n_ = _poly_ribbon(pts, w)
        dr.polygon([tuple(p) for p in poly], fill=tuple(r["body"]))
        inner = 0.55 if not r["tar"] else 0.4
        core, _, _ = _poly_ribbon(pts, w * inner)
        dr.polygon([tuple(p) for p in core], fill=tuple(r["core"]))
        hi = r["hi"]
        ph = r["phase"]
        for i in range(len(pts) - 1):
            if (ph[i] < 0.45) == (ph[i + 1] < 0.45) and ph[i] < 0.45:
                off = n_[i] * w[i] * (0.18 if not r["sheet"] else 0.0)
                if r["sheet"]:
                    for lane in (-0.3, 0.0, 0.3):
                        o = n_[i] * w[i] * lane
                        dr.line([tuple(pts[i] + o), tuple(pts[i + 1] + o)], fill=tuple(hi), width=max(1, int(S * 0.8)))
                else:
                    dr.line([tuple(pts[i] - off), tuple(pts[i + 1] - off)], fill=tuple(hi), width=max(1, int(S * 0.9)))
    for s_ in geom.strands:
        for i in range(len(s_["x0"])):
            c = tuple(int(v) for v in s_["rgba"][i])
            dr.line([(s_["x0"][i] * S, s_["y0"][i] * S), (s_["x1"][i] * S, s_["y1"][i] * S)], fill=c,
                    width=max(1, int(s_["w"][i] * S)))
    for b in geom.blobs:
        x, y, ux, uy, rr = b["x"] * S, b["y"] * S, b["ux"] * S, b["uy"] * S, b["r"] * S
        for i in range(len(x)):
            L = math.hypot(ux[i], uy[i]) + 1e-6
            ex, ey = ux[i] / L, uy[i] / L
            a_, b_ = max(L, rr[i] * 0.6), max(rr[i], 0.6)
            ang = np.linspace(0, 2 * np.pi, 10, endpoint=False)
            px = x[i] + ex * a_ * np.cos(ang) - ey * b_ * np.sin(ang)
            py = y[i] + ey * a_ * np.cos(ang) + ex * b_ * np.sin(ang)
            c = tuple(int(max(0, min(255, v))) for v in b["rgba"][i])
            dr.polygon(list(zip(px.tolist(), py.tolist())), fill=c)
            if b.get("hi") is not None and rr[i] > 1.2 * S:
                hx, hy = x[i] - ex * a_ * 0.25 - 0.35 * rr[i], y[i] - ey * a_ * 0.25 - 0.35 * rr[i]
                hr = max(0.5, rr[i] * 0.28)
                dr.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=tuple(b["hi"]))
    # smoke: soft puffs on their own layer, blurred
    if any(len(s_["x"]) for s_ in geom.smoke):
        from PIL import ImageFilter
        sm = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ds = ImageDraw.Draw(sm, "RGBA")
        for s_ in geom.smoke:
            for i in range(len(s_["x"])):
                x, y, r = s_["x"][i] * S, s_["y"][i] * S, s_["r"][i] * S
                c = tuple(int(max(0, min(255, v))) for v in s_["rgba"][i])
                ds.ellipse([x - r, y - r * 0.85, x + r, y + r * 0.85], fill=c)
        sm = sm.filter(ImageFilter.GaussianBlur(3 * S))
        img.paste(sm, (0, 0), sm)
    # flames: a glow layer (blurred) under three layers of tongues
    if any(len(f["x"]) for f in geom.flames):
        from PIL import ImageFilter
        fl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        df = ImageDraw.Draw(fl, "RGBA")
        slow = lq.burns == "slow"
        cols = (((150, 25, 5), (220, 80, 10), (250, 170, 60)) if slow else
                ((215, 60, 10), (250, 145, 25), (255, 238, 150)))
        for f in geom.flames:
            for i in range(len(f["x"])):
                x, y, h, w, ln, heat = f["x"][i] * S, f["y"][i] * S, f["h"][i] * S, f["w"][i] * S, f["lean"][i], f["heat"][i]
                if h < 1:
                    continue
                wob = float(f["wob"][i]) if "wob" in f else 0.0
                for k_, (col, sc) in enumerate(zip(cols, (1.0, 0.7, 0.4))):
                    al = int((120 + 55 * k_) * min(1.0, heat + 0.2))
                    df.polygon(_flame_poly(x, y, h * sc, w * sc, ln, wob + k_), fill=col + (al,))
        glow = fl.filter(ImageFilter.GaussianBlur(5 * S))
        img.paste(glow, (0, 0), glow)
        img.paste(fl, (0, 0), fl)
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
