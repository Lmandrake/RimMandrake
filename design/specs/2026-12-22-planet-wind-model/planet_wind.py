#!/usr/bin/env python3
"""The wind of Ash'karr by tile: mean ground wind, its variability on the Windswept ladder, and Haboob risk.

Run:  nice -n 19 python3 design/specs/2026-12-22-planet-wind-model/planet_wind.py [--tiles PATH] [--no-maps]
Reads `world/ASHKARR_WORLDMAP_tiles.csv` (the frozen planet) and writes, beside this file:
  planet_wind_tiles.csv     one row per tile
  planet_wind_biomes.csv    one row per biome
  planet_wind_latitude.csv  one row per 10-degree latitude band
  map_mean_wind.png, map_haboob_risk.png   (unless --no-maps)

Every number marked ASSUMPTION below is a choice, not a measurement; README.md lists them with sources for the rest.
Units: m/s inside; the game's scale (vanilla WindManager, 0..2 ordinary) on output. Bearings are degrees clockwise
from north; "toward" is where the wind goes, "from" is where it comes from.
"""
import argparse
import csv
import math
import os
import sys

import numpy as np
from scipy import integrate, stats
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- planet constants ----------------
R_KM = 6371.0                 # ASSUMPTION: Earth-sized; RimWorld names no radius. Tile spacing ~153 km.
DAY_S = 86400.0
YEAR_DAYS = 60.0              # a RimWorld year; locked: one rotation per orbit per year (planet_state: stars drift once a year)
OMEGA = 2 * math.pi / (YEAR_DAYS * DAY_S)
G = 9.81
CP = 1004.0
LV = 2.5e6
DRAG = 1.0e-5                 # ASSUMPTION: boundary-layer linear drag rate (1/s), about a one-day spin-down

# ---------------- mean flow (axisymmetric about the sun axis) ----------------
PEAK_MS = 10.0                # ASSUMPTION: strongest mean ground wind of the overturning cell, m/s
ASCENT_W = 18.0               # ASSUMPTION: width (deg arc) of the substellar ascent; Merlis & Schneider 2010: P>E within ~15 deg
STORMWALL_SHARE = 0.25        # ASSUMPTION: share of all rising air that rises at the terminator (owner's Stormwall, 2026-11-30)
STORMWALL_W = 6.0             # ASSUMPTION: half-width (deg arc) of the Stormwall's rising band


def _w_profile(a_deg):
    """Vertical motion at the top of the ground layer (positive = sinking), per unit area, before scaling."""
    a = np.asarray(a_deg, dtype=float)
    asc0 = np.exp(-(a / ASCENT_W) ** 2)
    asc1 = np.exp(-((a - 90.0) / STORMWALL_W) ** 2)
    return asc0, asc1


def _area_weight(a_deg):
    return 2 * math.pi * np.sin(np.radians(a_deg)) * (math.pi / 180.0)


_GRID = np.linspace(0.0, 180.0, 36001)


def _coefficients():
    """Scale the two ascent bands and the uniform sinking so that rising and sinking balance over the sphere."""
    wa = _area_weight(_GRID)
    asc0, asc1 = _w_profile(_GRID)
    i0 = np.trapezoid(asc0 * wa, _GRID)
    i1 = np.trapezoid(asc1 * wa, _GRID)
    total = np.trapezoid(wa, _GRID)
    a0 = (1 - STORMWALL_SHARE) / i0
    a1 = STORMWALL_SHARE / i1
    d = 1.0 / total
    return a0, a1, d


_A0, _A1, _D = _coefficients()


def sinking(a_deg):
    asc0, asc1 = _w_profile(a_deg)
    return _D - _A0 * asc0 - _A1 * asc1


def _flux_grid():
    """Sunward ground mass flux through the circle at each arc = net sinking in the cap beyond it."""
    wa = _area_weight(_GRID)
    s = sinking(_GRID) * wa
    cum = integrate.cumulative_trapezoid(s, _GRID, initial=0.0)
    return cum[-1] - cum


_FLUX = _flux_grid()
_SPEED_RAW = np.where((_GRID > 0) & (_GRID < 180), _FLUX / np.maximum(2 * math.pi * np.sin(np.radians(_GRID)), 1e-12), 0.0)
_SPEED_MAX = float(_SPEED_RAW.max())


def sunward_speed_shape(a_deg):
    """Mean sunward ground speed as a share of its peak (0..1), from continuity alone."""
    if a_deg <= 0.0 or a_deg >= 180.0:
        return 0.0
    return float(np.interp(a_deg, _GRID, _SPEED_RAW) / _SPEED_MAX)


def continuity_residual():
    """Largest relative gap between the tabulated flux and an independent adaptive integral, at eight arcs."""
    worst = 0.0
    fmax = float(np.max(np.abs(_FLUX)))
    for a in (5, 20, 45, 80, 89, 95, 130, 170):
        ref, _ = integrate.quad(lambda x: sinking(x) * 2 * math.pi * math.sin(math.radians(x)) * math.pi / 180.0,
                                a, 180.0, points=[90.0], limit=200)
        got = float(np.interp(a, _GRID, _FLUX))
        worst = max(worst, abs(got - ref) / fmax)
    return worst


# ---------------- geometry ----------------
def bearing_toward_substellar(lat, lon):
    """Initial great-circle bearing from (lat, lon) toward (0, 0), degrees clockwise from north."""
    p1, l1 = math.radians(lat), math.radians(lon)
    p2, l2 = 0.0, 0.0
    y = math.sin(l2 - l1) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(l2 - l1)
    return math.degrees(math.atan2(y, x)) % 360.0


def coriolis_f(lat, omega=OMEGA):
    return 2 * omega * math.sin(math.radians(lat))


def turning_angle_deg(lat):
    """Steady drag-Coriolis balance turns the ground wind by atan(f/r): to the right in the north, left in the south."""
    return math.degrees(math.atan(coriolis_f(lat) / DRAG))


def rossby_number(u, length_m, lat, omega=OMEGA):
    f = abs(coriolis_f(lat, omega))
    return float("inf") if f == 0 else u / (f * length_m)


# ---------------- the game's scale ----------------
# The Windswept ladder (spec section 4) in game units, matched to the Beaufort scale's m/s edges of the same names:
# calm < 0.3 m/s; breeze from light air; fresh wind from moderate breeze 5.5; strong from strong breeze 10.8;
# gale from 17.2; storm from 24.5; hurricane from 32.7.  ASSUMPTION: the pairing of names is ours.
_MS = [0.0, 0.3, 5.5, 10.8, 17.2, 24.5, 32.7]
_GAME = [0.0, 0.1, 0.6, 1.2, 2.0, 3.0, 4.5]
RUNG_NAMES = ["calm", "breeze", "fresh", "strong", "gale", "storm", "hurricane"]
FIRE_DRIVING_GAME = 1.0      # Ignition: dry grass runs from about 4 on its unit = 4 x vanilla (RM_GameRulesKernel.cs)
_SLOPE_TOP = (_GAME[-1] - _GAME[-2]) / (_MS[-1] - _MS[-2])


def ms_to_game(ms):
    if ms >= _MS[-1]:
        return _GAME[-1] + (ms - _MS[-1]) * _SLOPE_TOP
    return float(np.interp(ms, _MS, _GAME))


def game_to_ms(g):
    if g >= _GAME[-1]:
        return _MS[-1] + (g - _GAME[-1]) / _SLOPE_TOP
    return float(np.interp(g, _GAME, _MS))


def rice_cdf(x, nu, sigma):
    """P(speed <= x) when the wind is a steady vector of size nu plus isotropic Gaussian swings of sigma per axis."""
    if sigma < 1e-3:
        return 1.0 if x >= nu else 0.0
    return float(stats.rice.cdf(x, nu / sigma, scale=sigma))


# ---------------- moist thermodynamics ----------------
def esat_hpa(t_c):
    return 6.1094 * math.exp(17.625 * t_c / (t_c + 243.04))    # August-Roche-Magnus (Alduchov & Eskridge 1996)


def qsat(t_c, p_hpa=1000.0):
    e = esat_hpa(t_c)
    return 0.622 * e / (p_hpa - 0.378 * e)


def wet_bulb_c(t_c, rh):
    """Solve cp (T - Tw) = Lv (qs(Tw) - q) by bisection; the coldest air that evaporating rain can make."""
    q = rh * qsat(t_c)
    lo, hi = t_c - 60.0, t_c
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if CP * (t_c - mid) - LV * (qsat(mid) - q) > 0:
            lo = mid        # too little cooling for the evaporation at mid: the wet bulb is warmer
        else:
            hi = mid
    return 0.5 * (lo + hi)


def gravity_current_speed(d_theta, depth_m, t_k, froude=1.0):
    """Front speed of a cold outflow: u = Fr sqrt(g' h), g' = g dT / T (Benjamin; Fr about 0.7 to 1.4)."""
    return froude * math.sqrt(max(0.0, G * d_theta / t_k * depth_m))


# ---------------- biomes: ground and roughness ----------------
# (erodibility 0..1 = loose dry dust or sand to lift; vegetation roughness z0 in m).  ASSUMPTION, all values.
BIOME_GROUND = {
    "RUT_ExtremeDesert": (1.0, 0.001), "RUT_Desert": (0.9, 0.002), "RUT_CrackedLands": (0.9, 0.002),
    "RUT_Wasteland": (0.7, 0.005), "RUT_TheScald": (0.0, 0.0002), "RUT_Scarlands": (0.7, 0.01),
    "RUT_RustCathedral": (0.4, 0.3), "RUT_TheForge": (0.5, 0.02), "ZBiome_Grasslands": (0.6, 0.03),
    "RUT_AridShrubland": (0.5, 0.05), "RUT_WeepingStones": (0.3, 0.05), "RUT_Contagion": (0.2, 0.5),
    "RUT_Webwork": (0.15, 0.5), "RUT_Greentide": (0.1, 0.8), "RUT_Miasma": (0.1, 0.3), "RUT_FeverWood": (0.05, 0.8),
    "RUT_PoisonForest": (0.1, 0.8), "RUT_Slime": (0.05, 0.05), "RUT_Sump": (0.2, 0.05),
    "RUT_TwilightSea": (0.0, 0.0002), "RUT_GreySea": (0.0, 0.0002), "RUT_PropaneLake": (0.0, 0.0002),
    "RUT_ForsakenCrags": (0.2, 0.05), "RUT_TheRot": (0.1, 0.3), "RUT_NightsideIce": (0.0, 0.001),
    "RUT_BlueDesert": (0.0, 0.002), "RUT_Umbra": (0.0, 0.003),
}
HILL_Z0 = {1: 0.0, 2: 0.03, 3: 0.1, 4: 0.3, 5: 0.6}            # ASSUMPTION: terrain roughness added by hilliness
BL_TOP_M = 1000.0
Z0_REF = 0.003

# ---------------- katabatic drainage on the cold side ----------------
# Equilibrium slope wind of a cold layer: u = sqrt(g (dT/T) h sin(slope) / Cd) (buoyancy along the slope against drag).
KAT_INVERSION_K = 10.0        # ASSUMPTION: ground inversion, growing to 10 K at -80 C
KAT_DEPTH_M = 100.0           # ASSUMPTION: depth of the draining cold layer
KAT_CD = 3.0e-3               # ASSUMPTION: drag coefficient of the slope flow
KAT_CAP_MS = 15.0             # ASSUMPTION: cap; tile-scale slopes on this map are gentle

# ---------------- variability ----------------
H_SENS_MAX = 400.0            # ASSUMPTION: sensible heat flux of dry ground under an overhead sun, W/m2
BL_DEPTH_DAY = 3000.0         # ASSUMPTION: depth of the hot desert's mixed layer, m
SIGMA_PER_WSTAR = 0.6         # ASSUMPTION: horizontal swing per unit convective velocity
GUST_REF_MS = 6.0             # ASSUMPTION: a swing of 6 m/s each way reads as fully squally (gustiness 1)

# ---------------- Haboobs ----------------
COLD_POOL_EFF = 0.3           # ASSUMPTION: share of the wet-bulb depression that the outflow keeps
COLD_POOL_DEPTH = 1000.0      # ASSUMPTION: outflow depth, m
FRONT_GUST = 1.4              # ASSUMPTION: peak gust at the front over the front speed
OUTFLOW_L_KM = 300.0          # Knippertz et al. 2007: leading edges several hundred km long
OUTFLOW_MAX_KM = 900.0
DUST_LIFT_MS = 7.0            # ASSUMPTION: wind at 10 m that lifts loose dust
STORMS_PER_YEAR_TOP = 12.0    # ASSUMPTION: storm cells a game year at the wettest, hottest source tile
HABOOB_TOP_PER_YEAR = 24.0    # ASSUMPTION: the most haboob-struck tile; order of the most haboob-prone real places (not fetched)


def default_tiles_path():
    return os.path.normpath(os.path.join(HERE, "..", "..", "..", "world", "ASHKARR_WORLDMAP_tiles.csv"))


def _unit(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1)


def _local_frame(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    east = np.stack([-np.sin(lo), np.cos(lo), np.zeros_like(lo)], axis=-1)
    north = np.stack([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)], axis=-1)
    return east, north


def _bearing_of(e, n):
    return (np.degrees(np.arctan2(e, n)) + 360.0) % 360.0


def run_model(path):
    with open(path) as fh:
        rows = list(csv.DictReader(fh))
    n = len(rows)
    col = lambda k, f=float: np.array([f(r[k]) for r in rows])  # noqa: E731
    lat, lon, arc = col("lat"), col("lon"), col("arc")
    elev, temp, rain = col("elev_m"), col("temp_c"), col("rain_mm")
    water = col("water", int).astype(bool)
    hill = col("hilliness", int)
    swamp = col("swampiness")
    biome = [r["biome"] for r in rows]
    region = [r["region"] for r in rows]
    unknown = sorted({b for b in biome if b not in BIOME_GROUND})
    if unknown:
        raise SystemExit(f"planet_wind: biome(s) with no ground values: {unknown}")

    xyz = _unit(lat, lon)
    east, north = _local_frame(lat, lon)
    tree = cKDTree(xyz)
    _, nb = tree.query(xyz, k=7)
    nb = nb[:, 1:]

    # coast: land next to water
    coast = np.array([(not water[i]) and bool(water[nb[i]].any()) for i in range(n)], dtype=int)

    # elevation slope by least squares in the tangent plane (km), land only; the drawn sea floors are engine artifacts
    grad = np.zeros((n, 2))
    for i in range(n):
        if water[i]:
            continue
        js = [j for j in nb[i] if not water[j]]
        if len(js) < 3:
            continue
        d = (xyz[js] - xyz[i]) * R_KM
        A = np.stack([d @ east[i], d @ north[i]], axis=1)
        b = elev[js] - elev[i]
        sol, *_ = np.linalg.lstsq(A, b, rcond=None)
        grad[i] = sol                                     # metres of rise per km, east and north
    slope = np.hypot(grad[:, 0], grad[:, 1])              # m/km

    # temperature gradient (K per 100 km), all tiles
    tgrad = np.zeros(n)
    for i in range(n):
        d = (xyz[nb[i]] - xyz[i]) * R_KM
        A = np.stack([d @ east[i], d @ north[i]], axis=1)
        sol, *_ = np.linalg.lstsq(A, temp[nb[i]] - temp[i], rcond=None)
        tgrad[i] = math.hypot(*sol) * 100.0

    # --- 1. mean wind vector ---
    sun_b = np.array([bearing_toward_substellar(a, b) for a, b in zip(lat, lon)])
    shape = np.array([sunward_speed_shape(a) for a in arc])
    turn = np.array([turning_angle_deg(a) for a in lat])
    b_mean = np.radians(sun_b + turn)
    u_free = PEAK_MS * shape
    ve, vn = u_free * np.sin(b_mean), u_free * np.cos(b_mean)

    # katabatic drainage where the ground is cold: cold air runs downhill
    kat = np.zeros(n)
    cold = (temp < 0) & (~water) & (slope > 0)
    inv = np.clip(-temp, 0, 80) / 80.0 * KAT_INVERSION_K
    sin_a = slope / 1000.0
    kat[cold] = np.minimum(KAT_CAP_MS, np.sqrt(G * inv[cold] / (temp[cold] + 273.15) * KAT_DEPTH_M * sin_a[cold] / KAT_CD))
    gu = np.where(slope[:, None] > 0, grad / np.maximum(slope[:, None], 1e-9), 0.0)
    ve += -kat * gu[:, 0]
    vn += -kat * gu[:, 1]

    # steep ground turns the wind along the contours: remove part of the uphill component
    up = ve * gu[:, 0] + vn * gu[:, 1]
    steer = np.clip(slope / 20.0, 0, 0.8) * (up > 0)      # ASSUMPTION: 20 m/km turns 100 %, capped at 80 %
    ve -= steer * up * gu[:, 0]
    vn -= steer * up * gu[:, 1]

    # roughness: the 10 m wind under a fixed wind at the top of the ground layer (log profile)
    z0 = np.array([BIOME_GROUND[b][1] for b in biome]) + np.array([HILL_Z0[int(h)] for h in hill])
    z0 = np.where(water, 0.0002, np.maximum(z0, 0.0002))
    rough = (np.log(10.0 / z0) / np.log(BL_TOP_M / z0)) / (math.log(10.0 / Z0_REF) / math.log(BL_TOP_M / Z0_REF))
    ve *= rough
    vn *= rough
    nu = np.hypot(ve, vn)
    toward = _bearing_of(ve, vn)

    # --- 2. variability ---
    erod = np.array([BIOME_GROUND[b][0] for b in biome])
    insol = np.clip(np.cos(np.radians(arc)), 0, 1)
    wet = np.clip(swamp + rain / 800.0, 0, 1)
    h_sens = H_SENS_MAX * insol * (1 - 0.7 * wet) * (~water)
    t_k = temp + 273.15
    wstar = np.cbrt(G / t_k * h_sens / (1.1 * CP) * BL_DEPTH_DAY)
    s_conv = SIGMA_PER_WSTAR * wstar
    # ASSUMPTION: transient eddies scale with the flow; the stable night side (an inversion over cold ground) has half
    s_base = np.where(arc <= 90, 1.0 + 0.25 * nu, 0.5 + 0.15 * nu)
    g0 = float(np.median(tgrad))
    s_front = 4.0 * np.clip((tgrad - g0) / g0, 0, 3)       # ASSUMPTION: Stormwall swing from a steep temperature cliff
    s_oro = 0.5 * (hill - 1)
    s_kat = 0.3 * kat
    sigma = np.sqrt(s_base ** 2 + s_conv ** 2 + s_front ** 2 + s_oro ** 2 + s_kat ** 2)

    edges = [game_to_ms(g) for g in _GAME[1:]]
    fire_ms = game_to_ms(FIRE_DRIVING_GAME)
    rung_share = [np.zeros(n) for _ in range(7)]
    fire = np.zeros(n)
    mean_game = np.zeros(n)
    median_game = np.zeros(n)
    xs = np.linspace(0, 60, 601)
    for i in range(n):
        cdf = [rice_cdf(e, nu[i], sigma[i]) for e in edges]
        prev = 0.0
        for r, c in enumerate(cdf):
            rung_share[r][i] = c - prev
            prev = c
        rung_share[6][i] = 1.0 - prev
        fire[i] = 1.0 - rice_cdf(fire_ms, nu[i], sigma[i])
        pdf = stats.rice.pdf(xs, nu[i] / sigma[i], scale=sigma[i])
        pdf /= pdf.sum()
        gx = np.interp(xs, _MS + [200.0], _GAME + [ms_to_game(200.0)])
        mean_game[i] = float((gx * pdf).sum())
        median_game[i] = float(np.interp(0.5, np.cumsum(pdf), gx))
    speed_mean = np.sqrt(nu ** 2 + 2 * sigma ** 2)        # rms speed of the Rice wind
    gustiness = np.clip(sigma / GUST_REF_MS, 0, 1)        # 0 steady .. 1 squally, the Windswept contract's scale
    steadiness = nu / speed_mean                          # 1 = always the same way, 0 = no preferred way

    # --- 3. Haboobs ---
    # storm cells: the planet's own rain record on the sunlit side (rain condenses only at altitude on the dayside; R8)
    src = np.where((rain > 0) & (arc < 90) & (~water))[0]
    raw = (rain[src] / (rain[src] + 300.0)) * insol[src]      # ASSUMPTION: storminess saturates past ~300 mm
    storm_rate = STORMS_PER_YEAR_TOP * raw / max(1e-9, raw.max())
    # the air the rain falls into: the dry ground air around the cell
    rh_amb = np.clip(0.05 + 0.5 * wet, 0.05, 0.9)
    dtheta = np.array([COLD_POOL_EFF * (temp[s] - wet_bulb_c(temp[s], 0.5 * rh_amb[s] + 0.05)) for s in src])
    u_front0 = np.array([gravity_current_speed(dt, COLD_POOL_DEPTH, t_k[s]) for dt, s in zip(dtheta, src)])
    hab_rate = np.zeros(n)
    hab_ms = np.zeros(n)
    hab_e = np.zeros(n)
    hab_n = np.zeros(n)
    chord = 2 * math.sin(OUTFLOW_MAX_KM / R_KM / 2)
    for k, s in enumerate(src):
        js = np.array(tree.query_ball_point(xyz[s], chord))
        dk = np.arccos(np.clip(xyz[js] @ xyz[s], -1, 1)) * R_KM
        # direction the outflow travels from the cell to each tile
        v = xyz[js] - xyz[s]
        oe = np.einsum("ij,j->i", v, east[s])
        on = np.einsum("ij,j->i", v, north[s])
        norm = np.hypot(oe, on) + 1e-12
        amb = np.array([ve[s], vn[s]]) / (nu[s] + 1e-9)
        align = np.where(dk > 1, (oe * amb[0] + on * amb[1]) / norm, 1.0)
        kern = np.exp(-dk / OUTFLOW_L_KM) * (1 + 0.5 * align)     # the cold pool rides the ground wind
        u_here = u_front0[k] * np.exp(-dk / (2 * OUTFLOW_L_KM)) * FRONT_GUST + 0.5 * nu[js] * np.maximum(align, 0)
        lifts = (u_here > DUST_LIFT_MS) & (~water[js]) & (arc[js] < 100)
        add = storm_rate[k] * kern * erod[js] * (1 - wet[js]) * lifts
        hab_rate[js] += add
        hab_ms[js] = np.maximum(hab_ms[js], np.where(add > 0, u_here, 0))
        # where it comes from, at each struck tile: back toward the cell
        hab_e[js] += add * (-oe / norm)
        hab_n[js] += add * (-on / norm)
    # where it comes from at each struck tile: the summed pull back toward its storm cells
    hab_from = np.where(hab_rate > 0, _bearing_of(hab_e, hab_n), np.nan)
    # calibration: overlapping outflows from many source tiles add up; scale so the worst tile has HABOOB_TOP_PER_YEAR
    hab_rate *= HABOOB_TOP_PER_YEAR / max(1e-9, hab_rate.max())

    # spin without Coriolis: dust devils want strong heating, bare flat ground and little wind
    devil = insol * erod * (1 - wet) * (hill <= 2) * np.exp(-nu / 6.0) * (~water)

    return {
        "n": n, "rows": rows, "lat": lat, "lon": lon, "arc": arc, "biome": biome, "region": region,
        "water": water, "hilliness": hill, "coast": coast, "sun_bearing": sun_b, "bearing_toward": toward,
        "turn_deg": turn, "kat_ms": kat, "mean_ms": nu, "sigma_ms": sigma, "mean_game": mean_game,
        "median_game": median_game, "gustiness": gustiness, "steadiness": steadiness, "rung_share": rung_share, "fire_share": fire,
        "haboob_per_year": hab_rate, "haboob_ms": hab_ms, "haboob_from": hab_from, "dust_devil": devil,
        "stormwall_ms": s_front, "tgrad": tgrad, "n_sources": len(src),
    }


def _circ_mean(deg, w=None):
    r = np.radians(np.asarray(deg))
    w = np.ones_like(r) if w is None else np.asarray(w)
    s, c = (w * np.sin(r)).sum(), (w * np.cos(r)).sum()
    tot = w.sum()
    return (math.degrees(math.atan2(s, c)) % 360.0, math.hypot(s, c) / tot if tot else 0.0)


_COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


def prevailing_words(toward, agreement, off):
    """One phrase for a group's prevailing wind: a compass way when its tiles agree, else 'toward the sun point'."""
    turn = float(np.degrees(np.arctan2(np.sin(np.radians(off)), np.cos(np.radians(off)))).mean())
    if agreement >= 0.7:
        return f"toward the {_COMPASS[int(((toward + 22.5) % 360) // 45)]}"
    side = "" if abs(turn) < 3 else (f", turned {abs(turn):.0f} deg " + ("clockwise" if turn > 0 else "anticlockwise"))
    return "toward the sun point" + side


def write_outputs(m, outdir, maps=True):
    n = m["n"]
    f_t = os.path.join(outdir, "planet_wind_tiles.csv")
    with open(f_t, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tile", "lat", "lon", "arc", "biome", "region", "toward_deg", "from_deg", "sun_bearing_deg",
                    "mean_ms", "sigma_ms", "mean_game", "ordinary_game", "gustiness", "steadiness",
                    *[f"share_{r}" for r in RUNG_NAMES], "share_fire_driving", "haboobs_per_year",
                    "haboob_peak_ms", "haboob_peak_game", "haboob_from_deg", "katabatic_ms", "stormwall_sigma_ms",
                    "dust_devil_index"])
        for i in range(n):
            hf = m["haboob_from"][i]
            w.writerow([m["rows"][i]["tile"], f"{m['lat'][i]:.4f}", f"{m['lon'][i]:.4f}", f"{m['arc'][i]:.2f}",
                        m["biome"][i], m["region"][i], f"{m['bearing_toward'][i]:.1f}",
                        f"{(m['bearing_toward'][i] + 180) % 360:.1f}", f"{m['sun_bearing'][i]:.1f}",
                        f"{m['mean_ms'][i]:.2f}", f"{m['sigma_ms'][i]:.2f}", f"{m['mean_game'][i]:.3f}",
                        f"{m['median_game'][i]:.3f}", f"{m['gustiness'][i]:.3f}", f"{m['steadiness'][i]:.3f}",
                        *[f"{m['rung_share'][r][i]:.4f}" for r in range(7)], f"{m['fire_share'][i]:.4f}",
                        f"{m['haboob_per_year'][i]:.3f}", f"{m['haboob_ms'][i]:.1f}",
                        f"{ms_to_game(m['haboob_ms'][i]):.2f}", "" if np.isnan(hf) else f"{hf:.0f}",
                        f"{m['kat_ms'][i]:.2f}", f"{m['stormwall_ms'][i]:.2f}", f"{m['dust_devil'][i]:.3f}"])

    def group_rows(keyf, keys):
        out = []
        for key in keys:
            idx = np.array([i for i in range(n) if keyf(i) == key])
            if len(idx) == 0:
                continue
            tw, tr = _circ_mean(m["bearing_toward"][idx])
            off = ((m["bearing_toward"][idx] - m["sun_bearing"][idx] + 540) % 360) - 180
            hr = m["haboob_per_year"][idx]
            hf, hfr = _circ_mean(np.nan_to_num(m["haboob_from"][idx]), hr) if hr.sum() > 0 else (float("nan"), 0)
            out.append([key, len(idx), f"{m['arc'][idx].mean():.1f}", f"{m['mean_game'][idx].mean():.2f}",
                        f"{np.median(m['median_game'][idx]):.2f}", f"{m['gustiness'][idx].mean():.2f}",
                        f"{m['rung_share'][0][idx].mean():.3f}", f"{m['fire_share'][idx].mean():.3f}",
                        f"{m['rung_share'][4][idx].mean() + m['rung_share'][5][idx].mean() + m['rung_share'][6][idx].mean():.4f}",
                        f"{hr.mean():.2f}", f"{hr.max():.2f}",
                        f"{ms_to_game(m['haboob_ms'][idx].max()):.2f}",
                        "" if hr.sum() == 0 or hfr < 0.5 else f"{hf:.0f}",   # blank when its storms come from all ways
                        f"{np.degrees(np.arctan2(np.sin(np.radians(off)), np.cos(np.radians(off)))).mean():+.0f}",
                        f"{tw:.0f}", f"{tr:.2f}", prevailing_words(tw, tr, off)])
        return out

    head = ["group", "tiles", "mean_arc", "mean_game", "ordinary_game", "gustiness", "calm_share",
            "share_fire_driving", "share_gale_or_more", "haboobs_per_year_mean", "haboobs_per_year_max",
            "haboob_peak_game", "haboob_from_deg", "turn_from_sun_deg", "prevailing_toward_deg", "bearing_agreement",
            "prevailing"]
    f_b = os.path.join(outdir, "planet_wind_biomes.csv")
    biomes = sorted(set(m["biome"]), key=lambda b: np.mean([m["arc"][i] for i in range(n) if m["biome"][i] == b]))
    with open(f_b, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["biome"] + head[1:])
        w.writerows(group_rows(lambda i: m["biome"][i], biomes))
    f_l = os.path.join(outdir, "planet_wind_latitude.csv")
    def band(i):
        b = int(min(80, math.floor(m["lat"][i] / 10) * 10))
        return f"{b:+d}..{b + 10:+d} {'day' if m['arc'][i] <= 90 else 'night'}"
    keys = [f"{b:+d}..{b + 10:+d} {side}" for side in ("day", "night") for b in range(-90, 90, 10)]
    with open(f_l, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["latitude_band_side"] + head[1:] + ["coriolis_turn_deg"])
        for row in group_rows(band, keys):
            lo = int(row[0].split("..")[0])
            row.append(f"{turning_angle_deg(lo + 5):+.1f}")
            w.writerow(row)
    written = [os.path.basename(f) for f in (f_t, f_b, f_l)]
    if maps:
        written += draw_maps(m, outdir)
    return written


LABEL_REGIONS = ["Anvil", "Dune Sea", "Scald", "Dew Horn", "Ashfall Range", "Cracklands", "Twilight Crags",
                 "Nightspill", "Gray Crags", "Umbra"]


def draw_maps(m, outdir):
    from PIL import Image, ImageDraw
    W, H = 720, 360
    lons = np.linspace(-180, 180, W, endpoint=False) + 180.0 / W
    lats = np.linspace(90, -90, H, endpoint=False) - 90.0 / H
    LO, LA = np.meshgrid(lons, lats)
    tree = cKDTree(_unit(m["lat"], m["lon"]))
    _, idx = tree.query(_unit(LA.ravel(), LO.ravel()))
    idx = idx.reshape(H, W)
    water = m["water"][idx]

    def ramp(v, stops):
        v = np.clip(v, 0, 1)
        xs = np.array([s[0] for s in stops])
        out = np.zeros(v.shape + (3,))
        for c in range(3):
            out[..., c] = np.interp(v, xs, [s[1][c] for s in stops])
        return out.astype(np.uint8)

    def rings(d):
        for a in (45, 90, 135):
            pts = []
            for t in range(0, 361, 2):
                la = math.degrees(math.asin(math.sin(math.radians(a)) * math.sin(math.radians(t))))
                lo = math.degrees(math.atan2(math.sin(math.radians(a)) * math.cos(math.radians(t)), math.cos(math.radians(a))))
                pts.append(((lo + 180) / 360 * W, (90 - la) / 180 * H))
            d.point(pts, fill=(255, 255, 255) if a == 90 else (180, 180, 180))

    # region labels at each region's circular-mean position
    labels = []
    for name in LABEL_REGIONS:
        sel = [i for i in range(m["n"]) if m["region"][i] == name]
        if not sel:
            continue
        u = _unit(m["lat"][sel], m["lon"][sel])
        k = sel[int(np.argmax(u @ u.mean(axis=0)))]          # the region's own tile nearest its centre (rings too)
        la, lo = m["lat"][k], m["lon"][k]
        labels.append((name, (lo + 180) / 360 * W, (90 - la) / 180 * H))

    def box(d, xy, text, fg=(255, 255, 255)):
        x, y = xy
        l, t, r, b = d.textbbox((x, y), text)
        d.rectangle([l - 2, t - 1, r + 2, b + 1], fill=(0, 0, 0))
        d.text((x, y), text, fill=fg)

    def sun_mark(d):
        cx, cy = W / 2, H / 2
        d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], outline=(255, 255, 0), width=2)
        box(d, (cx + 6, cy - 4), "sun point", (255, 255, 0))
        for name, x, y in labels:
            d.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], fill=(255, 255, 255))
            box(d, (x + 3, y - 5), name)
        box(d, (6, H - 14), "longitude -180 .. +180, latitude +90 top; terminator = white dotted ring")

    files = []
    # map 1: mean wind (colour = ordinary game speed), arrows = where it blows
    v = m["median_game"][idx] / 1.2
    img = ramp(v, [(0, (30, 40, 70)), (0.3, (60, 120, 170)), (0.55, (220, 200, 120)), (0.8, (230, 120, 50)),
                   (1.0, (170, 30, 30))])
    img[water] = (img[water] * 0.8 + np.array([20, 60, 120]) * 0.2).astype(np.uint8)   # seas keep their speed colour
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    for py in range(12, H, 24):
        for px in range(12, W, 24):
            i = idx[py, px]
            b = math.radians(m["bearing_toward"][i])
            L = 4 + 7 * min(1.0, m["mean_ms"][i] / 8.0)
            x2, y2 = px + L * math.sin(b), py - L * math.cos(b)
            d.line([(px, py), (x2, y2)], fill=(255, 255, 255), width=1)
            d.ellipse([x2 - 1.5, y2 - 1.5, x2 + 1.5, y2 + 1.5], fill=(255, 255, 255))
    rings(d)
    box(d, (6, 4), "Mean ground wind: colour = ordinary speed (game 0 dark blue .. 1.2 red), ticks point where it blows; "
                   "grey rings arc 45/135")
    sun_mark(d)
    f1 = os.path.join(outdir, "map_mean_wind.png")
    im.save(f1, optimize=True)
    files.append(os.path.basename(f1))

    # map 2: Haboob risk (colour = Haboobs per game year), Stormwall shading at the terminator
    hr = m["haboob_per_year"][idx]
    v = np.log1p(hr) / math.log1p(max(1.0, m["haboob_per_year"].max()))
    img = ramp(v, [(0, (70, 70, 70)), (0.08, (120, 100, 70)), (0.35, (215, 160, 60)), (0.7, (235, 80, 30)),
                   (1.0, (255, 245, 210))])
    sw = np.clip(m["stormwall_ms"][idx] / 8.0, 0, 1)
    img = (img * (1 - 0.6 * sw[..., None]) + np.array([90, 60, 160]) * 0.6 * sw[..., None]).astype(np.uint8)
    img[water] = (20, 50, 100)
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    box(d, (6, 4), "Haboobs per game year: grey none, tan ~0.3, orange ~3, red ~10, white 24; violet = Stormwall "
                   "gusts; blue = water")
    rings(d)
    sun_mark(d)
    f2 = os.path.join(outdir, "map_haboob_risk.png")
    im.save(f2, optimize=True)
    files.append(os.path.basename(f2))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tiles", default=default_tiles_path())
    ap.add_argument("--no-maps", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.exists(a.tiles):
        print(f"planet_wind: tiles file not found: {a.tiles}", file=sys.stderr)
        return 2
    m = run_model(a.tiles)
    files = write_outputs(m, HERE, maps=not a.no_maps)
    print(f"planet_wind: {m['n']} tiles, {m['n_sources']} storm-source tiles; wrote {', '.join(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
