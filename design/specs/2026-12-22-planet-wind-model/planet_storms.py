#!/usr/bin/env python3
"""The severe-storm layer of Ash'karr, on top of planet_wind.py: humidity, storm energy, the day-night fronts, hazards.

Run:  nice -n 19 python3 design/specs/2026-12-22-planet-wind-model/planet_storms.py [--tiles PATH] [--no-maps]
Reads `world/ASHKARR_WORLDMAP_tiles.csv` through planet_wind.run_model and writes, beside this file:
  planet_storm_tiles.csv    one row per tile
  planet_storm_biomes.csv   one row per biome
  planet_storm_regions.csv  one row per named region
  map_severe_storms.png     (unless --no-maps)

Physics, in order:
  1. Humidity: a steady upwind transport of water vapour on the tile graph by the wind model's own mean ground wind, with
     evaporation by the bulk formula off the Scald, the terminator seas, rivers and swamps; eddy mixing from the wind
     model's swing; drying by entrained free air; dew and fog where the air would pass saturation (dew and fog are not
     rain, world definition section 4).
  2. The upper air: on a slow rotator the free troposphere has almost no horizontal temperature gradient (the weak
     temperature gradient, Mills & Abbot 2013, Wang & Yang 2023). One column, lifted from the planet's most energetic
     day-side ground air, stands over every tile. CAPE and CIN are a lifted surface parcel against that column.
  3. Shear: the ground wind against the return flow aloft and an assumed superrotating jet.
  4. The day-night contrast: where a stable cold layer (the night's cold pool, or the cool capped air of the outer day
     side) meets warmer air, its edge runs as a density current (Benjamin's law): the cold surge.
  5. Triggers and days: a day has a storm when the day's ground air carries CAPE and something lifts it through its CIN.
  6. Hazards from the storm's CAPE: downburst gust, hail aloft and at the ground, lightning, rain at the ground and
     flash floods, and organisation into squall lines and mesoscale systems.
Every number marked ASSUMPTION is a choice, not a measurement. README.md cites the sources for the rest.
"""
import argparse
import csv
import math
import os
import sys

import numpy as np
from scipy import stats
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import planet_wind as pw  # noqa: E402

G, CP, LV = pw.G, pw.CP, pw.LV
RD = 287.04
EPS = 0.622
KAPPA = RD / CP
P_LEVELS = np.arange(1000.0, 95.0, -5.0)       # hPa, the column every parcel is lifted through
YEAR = pw.YEAR_DAYS

# ---------------- 1. humidity ----------------
C_E = 1.2e-3                  # ASSUMPTION: bulk transfer coefficient for evaporation (a usual open-water value)
BL_H = 1000.0                 # ASSUMPTION: depth of the ground layer that carries the vapour, m (as planet_wind's BL_TOP_M)
WET_LAND_BETA = 0.5           # ASSUMPTION: a river or swamp tile evaporates at most half as freely as open water
ENTRAIN_DAYS = 5.0            # ASSUMPTION: the ground layer is renewed by entrained free air once in 5 days
Q_FREE = 0.004                # ASSUMPTION: specific humidity of the entrained free air, kg/kg
MIX_LEN_M = 30e3              # ASSUMPTION: eddy mixing length; diffusivity = wind swing x this length
SOURCE_SEAS = {"RUT_TheScald": "scald", "RUT_TwilightSea": "terminator_sea", "RUT_GreySea": "terminator_sea"}
SCALD_ALT_M = 400.0           # ASSUMPTION: the Scald is a perched ocean "at altitude" (R31); no height is ruled. The
                              # painted -350 m is an engine artifact (world definition section 4) and is not used.

# ---------------- 2. the upper air ----------------
# The free troposphere follows the moist adiabat of the day side's most energetic ground air, and "most energetic" is
# closed by the wind model itself: the share of the day side that convects equals the share that rises in planet_wind's
# substellar ascent (8.2 % of the sphere, so 16.5 % of the day side). Convective quasi-equilibrium: the rising air sets
# the column, and the weak temperature gradient spreads it. ASSUMPTION: the closure; the Stormwall's forced ascent is
# left out of it because it lifts cold air, not buoyant air. The column is the moist adiabat of the MEAN moist static
# energy of that convecting air (convective quasi-equilibrium: convection drives the column to its source air's mean).
# CLOSURE "mean" is the default; "edge" (the coolest convecting air) and "scald" (the Scald alone) bracket it, and
# sensitivity() reports all three.
CLOSURE = "mean"
ENTRAIN_KEEP = 0.5            # ASSUMPTION: share of undiluted CAPE an entraining updraft keeps in the dry air around it
                              # (Peters et al. 2023, https://arxiv.org/abs/2301.04712: entraining CAPE predicts
                              # the peak updraft better than undiluted CAPE)
CAPE_MIN = 100.0              # ASSUMPTION: a day with less CAPE than this makes no thunderstorm

# ---------------- 3. shear ----------------
RETURN_RATIO = 1.0            # ASSUMPTION: the return flow aloft (6 km) is as fast as the ground flow below it
JET_MS = 15.0                 # ASSUMPTION: superrotating eastward jet at 6 km on the equator; R4 puts it aloft, no
JET_LAT_W = 20.0              #   speed is ruled or fetched (Hammond et al. 2020, https://arxiv.org/abs/2009.00358,
                              #   give the mechanism, not a number)
CAPE_ORGANISED = 800.0        # "upstream CAPE above 800 J/kg is usually needed" for an MCS (Wikipedia, MCS page)
SHEAR_ORGANISED = 13.0        # 0-6 km shear for organised storms, "normally above 25 knots" (Wikipedia, MCS page)

# ---------------- 4. the day-night contrast ----------------
SURGE_DEPTH_M = 500.0         # ASSUMPTION: depth of the advancing cold layer
SURGE_REACH_KM = 300.0        # ASSUMPTION: the front is judged across 300 km, two tiles
INV_POOL_K = 10.0             # ASSUMPTION: air under a ground inversion of 10 K or more is a cold pool that can surge
FRONT_DT_K = 3.0              # ASSUMPTION: a cold pool 3 K colder 300 km nightward is a front (1 K per 100 km); a gentler
                              # slope is the steady night ooze, already in planet_wind's mean flow, not a surge

# ---------------- 5. triggers and the day-to-day swing ----------------
SIGMA_H0 = 3.0e3              # ASSUMPTION: day-to-day swing of the ground air's moist static energy, J/kg
SWING_HOURS = 6.0             # ASSUMPTION: the wind swing moves air for 6 h across the local energy gradient
HILL_TRIGGER = {1: 0.0, 2: 0.1, 3: 0.3, 4: 0.6, 5: 0.8}   # ASSUMPTION: daily chance a slope lifts air to its LFC
CIN_SCALE = {"thermal": 50.0, "hill": 300.0, "breeze": 150.0, "surge": 300.0, "ascent": 200.0}  # ASSUMPTION, J/kg
BREEZE_DT_K = 3.0             # ASSUMPTION: a land-water contrast of 3 K makes a breeze front
LAKE_DT_K = 13.0              # water 13 K warmer than the air at 850 hPa makes lake-effect bands (Wikipedia, lake-effect
                              # snow); here the ground air of the surge stands in for the 850 hPa air: ASSUMPTION

# ---------------- 6. hazards ----------------
UPDRAFT_EFF = 0.5             # ASSUMPTION: real updrafts reach half of sqrt(2 CAPE) (entrainment, loading; Wikipedia CAPE)
DD_EFF = 0.3                  # ASSUMPTION: share of the moist-dry lapse gap a falling downdraft keeps (as COLD_POOL_EFF)
MELT_CM_PER_KM = 1.0          # ASSUMPTION: a hailstone loses 1 cm of diameter per km of fall through air above 0 C
EVAP_SCALE_M = 1500.0         # ASSUMPTION: share of rain reaching the ground = exp(-cloud base height / 1500 m)
H_Q = 2500.0                  # ASSUMPTION: scale height of water vapour, for precipitable water
PW_ORGANISED = 31.8           # mm, "precipitable water above 31.8 mm favors organised complexes" (Wikipedia, MCS page)
SEVERE_CAPE_SHEARED = 1000.0  # ASSUMPTION: a storm is severe at CAPE 1000 J/kg with organising shear,
SEVERE_CAPE_PULSE = 2500.0    #   or at the "generally large" 2500 J/kg without it (Wikipedia, CAPE page)
SEVERE_DAYS_MIN = 0.05        # hazards are reported only where a severe storm comes at least once in 20 years
HAIL_V = (9.0, 48.0)          # fall speed of 1 cm and 8 cm hail, m/s (Wikipedia, hail page)
HAIL_D = (1.0, 8.0)


# ================= thermodynamics =================
def esat_hpa(t_c):
    t_c = np.asarray(t_c, dtype=float)
    return 6.1094 * np.exp(17.625 * t_c / (t_c + 243.04))


def qsat(t_c, p_hpa):
    e = np.minimum(esat_hpa(t_c), 0.9 * np.asarray(p_hpa, dtype=float))
    return EPS * e / (p_hpa - 0.378 * e)


def mse(t_c, q, z):
    """Moist static energy cp T + g z + Lv q, J/kg, with T in C (the 0 C offset cancels in every difference)."""
    return CP * np.asarray(t_c) + G * np.asarray(z) + LV * np.asarray(q)


def _moist_dtdp(t_k, p):
    """Pseudo-adiabat dT/dp = (Rd T + Lv r) / (p (cp + Lv^2 r eps / (Rd T^2))) (the Wikipedia lapse rate in p)."""
    e = np.minimum(esat_hpa(t_k - 273.15), 0.9 * p)
    r = EPS * e / (p - e)
    return (RD * t_k + LV * r) / (p * (CP + LV * LV * r * EPS / (RD * t_k * t_k)))


def moist_lapse_k_per_km(t_c, p_hpa):
    t_k = np.asarray(t_c) + 273.15
    return 1000.0 * _moist_dtdp(t_k, p_hpa) * p_hpa * G / (RD * t_k)


def _lcl(t_c, q, p_s):
    """Pressure and temperature where dry lifting first saturates: bisection on qsat(T(p), p) = q."""
    t0 = np.asarray(t_c, dtype=float) + 273.15
    lo = np.full_like(t0, 50.0)
    hi = np.asarray(p_s, dtype=float).copy()
    sat0 = qsat(t_c, p_s) <= q
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        tm = t0 * (mid / p_s) ** KAPPA
        sat = qsat(tm - 273.15, mid) <= q
        hi = np.where(sat, hi, mid)     # saturated at mid: the LCL is at mid or below it (higher pressure)
        lo = np.where(sat, mid, lo)
    p_l = np.where(sat0, p_s, 0.5 * (lo + hi))
    t_l = t0 * (p_l / p_s) ** KAPPA
    return p_l, t_l


def parcel_profile(t_c, q, p_s):
    """Lift surface parcels (arrays) dry to their LCL, then pseudo-adiabatically; values on P_LEVELS (NaN below ground).

    Returns t_k, q (vapour), z_m (above the parcel's start), each [levels, n], and p_lcl, t_lcl, lcl_m [n]."""
    t_c = np.asarray(t_c, dtype=float)
    q = np.minimum(np.asarray(q, dtype=float), qsat(t_c, p_s))
    p_s = np.asarray(p_s, dtype=float)
    n = len(t_c)
    p_l, t_l = _lcl(t_c, q, p_s)
    t0 = t_c + 273.15
    nl = len(P_LEVELS)
    T = np.full((nl, n), np.nan)
    Q = np.full((nl, n), np.nan)
    Z = np.full((nl, n), np.nan)
    pm, tm = p_l.copy(), t_l.copy()                 # moist state, starts at the LCL
    zc, pc, tvc = np.zeros(n), p_s.copy(), t0 * (1 + 0.61 * q)
    for k, p in enumerate(P_LEVELS):
        above = p <= p_s
        dry = above & (p >= p_l)
        moist = above & (p < p_l)
        tk = np.full(n, np.nan)
        qk = np.full(n, np.nan)
        tk[dry] = t0[dry] * (p / p_s[dry]) ** KAPPA
        qk[dry] = q[dry]
        if moist.any():
            # integrate the moist state from pm down to p in steps of at most 5 hPa (RK2)
            pa, ta = pm[moist], tm[moist]
            while True:
                step = np.maximum(pa - p, 0.0)
                if np.all(step <= 1e-9):
                    break
                dp = -np.minimum(step, 5.0)
                k1 = _moist_dtdp(ta, pa)
                k2 = _moist_dtdp(ta + 0.5 * dp * k1, pa + 0.5 * dp)
                ta = ta + dp * k2
                pa = pa + dp
            pm[moist], tm[moist] = pa, ta
            tk[moist] = ta
            qk[moist] = qsat(ta - 273.15, p)
        tv = tk * (1 + 0.61 * qk)
        # hypsometric height from the last level (the parcel's own column)
        zk = zc + RD * 0.5 * (tvc + tv) / G * np.log(pc / p)
        zk = np.where(above, zk, np.nan)
        T[k], Q[k], Z[k] = tk, qk, zk
        upd = above
        zc = np.where(upd, zk, zc)
        pc = np.where(upd, p, pc)
        tvc = np.where(upd, tv, tvc)
    lcl_m = CP / G * (t0 - t_l)
    return {"t_k": T, "q": Q, "z_m": Z, "p_lcl": p_l, "t_lcl": t_l, "lcl_m": lcl_m}


def reference_profile(t_c, q, p_s=1000.0):
    """The one free-tropospheric column (weak temperature gradient): a parcel lifted from sea level."""
    prof = parcel_profile(np.array([t_c]), np.array([q]), np.array([p_s]))
    t = prof["t_k"][:, 0]
    tv = t * (1 + 0.61 * prof["q"][:, 0])
    z = prof["z_m"][:, 0]
    fz = float(np.interp(273.15, t[::-1], z[::-1])) if t.min() < 273.15 else float("nan")
    return {"t_k": t, "tv": tv, "z_m": z, "h_ref": float(mse(t_c, min(q, float(qsat(t_c, p_s))), 0.0)),
            "freezing_m": fz, "t_c": t_c, "q": q}


def cape(t_c, q, p_s, ref):
    """CAPE above the LCL and CIN below the LFC of surface parcels against the reference column, J/kg.

    CAPE = Rd sum (Tv_parcel - Tv_env) dln p over positive levels above the LCL; CIN = the negative area from the ground
    to the first positive level above the LCL (zero when there is no CAPE). Also: the inversion over the ground (the
    reference air 1 km up minus the ground air), and the cloud base height."""
    t_c = np.asarray(t_c, dtype=float)
    p_s = np.asarray(p_s, dtype=float)
    prof = parcel_profile(t_c, q, p_s)
    tvp = prof["t_k"] * (1 + 0.61 * prof["q"])
    dlnp = np.log(P_LEVELS[:-1] / P_LEVELS[1:])
    diff = tvp - ref["tv"][:, None]
    mid = 0.5 * (diff[:-1] + diff[1:])
    above_lcl = (P_LEVELS[1:, None] < prof["p_lcl"][None, :])
    valid = np.isfinite(mid)
    pos = np.where(valid & above_lcl & (mid > 0), mid, 0.0)
    cape_v = RD * (pos * dlnp[:, None]).sum(axis=0)
    # first positive level above the LCL = LFC; CIN = negative area below it
    first = np.where((valid & above_lcl & (mid > 0)).any(axis=0), np.argmax(valid & above_lcl & (mid > 0), axis=0), -1)
    idx = np.arange(len(dlnp))[:, None]
    below_lfc = valid & (idx < first[None, :])
    neg = np.where(below_lfc & (mid < 0), mid, 0.0)
    cin_v = np.where(first >= 0, -RD * (neg * dlnp[:, None]).sum(axis=0), 0.0)
    p1 = p_s * math.exp(-1000.0 / 8000.0)
    t_env_1km = np.interp(-p1, -P_LEVELS, ref["t_k"])
    inv = t_env_1km - (t_c + 273.15)
    return {"cape": cape_v, "cin": cin_v, "inversion_k": inv, "lcl_m": prof["lcl_m"],
            "t_lcl": prof["t_lcl"], "p_lcl": prof["p_lcl"]}


def hail_diameter_aloft_cm(w_ms):
    """Largest stone an updraft holds up: fall speed = a d^b through the two published anchors."""
    b = math.log(HAIL_V[1] / HAIL_V[0]) / math.log(HAIL_D[1] / HAIL_D[0])
    w = np.maximum(np.asarray(w_ms, dtype=float), 0.0)
    out = HAIL_D[0] * (w / HAIL_V[0]) ** (1.0 / b)
    return float(out) if np.ndim(out) == 0 else out


def downburst_gust_ms(nape):
    """Peak downdraft from negative buoyancy, sqrt(2 NAPE); the peak gust is about the peak downdraft (Wikipedia)."""
    out = np.sqrt(2.0 * np.maximum(np.asarray(nape, dtype=float), 0.0))
    return float(out) if np.ndim(out) == 0 else out


def surge_speed_ms(d_t, t_k=283.15):
    """Front speed of the advancing cold layer: Benjamin's gravity current over SURGE_DEPTH_M."""
    if np.ndim(d_t) == 0:
        return 0.0 if d_t <= 0 else pw.gravity_current_speed(float(d_t), SURGE_DEPTH_M, float(t_k))
    d = np.maximum(np.asarray(d_t, dtype=float), 0.0)
    return np.sqrt(G * d / np.asarray(t_k) * SURGE_DEPTH_M)


# ================= the map =================
def _dest(lat, lon, bearing_deg, dist_km):
    la, lo, b = np.radians(lat), np.radians(lon), np.radians(bearing_deg)
    d = dist_km / pw.R_KM
    la2 = np.arcsin(np.sin(la) * np.cos(d) + np.cos(la) * np.sin(d) * np.cos(b))
    lo2 = lo + np.arctan2(np.sin(b) * np.sin(d) * np.cos(la), np.cos(d) - np.sin(la) * np.sin(la2))
    return np.degrees(la2), (np.degrees(lo2) + 540) % 360 - 180


def _grad_mag(values, xyz, east, north, nb):
    out = np.zeros(len(values))
    for i in range(len(values)):
        d = (xyz[nb[i]] - xyz[i]) * pw.R_KM * 1000.0
        A = np.stack([d @ east[i], d @ north[i]], axis=1)
        sol, *_ = np.linalg.lstsq(A, values[nb[i]] - values[i], rcond=None)
        out[i] = math.hypot(*sol)
    return out                                           # per metre


def solve_humidity(m, temp, p_s, wet_beta, sigma, xyz, east, north, nb, sources=None, cap=True,
                   tol=1e-8, max_iter=20000):
    """Steady water vapour of the ground layer, q (kg/kg), on the tile graph.

    0 = -v.grad q + K lap q + (C_E |V| / H)(qs_surface - q) beta + (q_free - q)/tau, capped at saturation (dew, fog).
    Upwind differences for the transport (advective form, so converging air does not pile vapour up: it rises)."""
    n = m["n"]
    b = np.radians(m["bearing_toward"])
    v = np.stack([m["mean_ms"] * np.sin(b), m["mean_ms"] * np.cos(b)], axis=1)
    d = xyz[nb] - xyz[:, None, :]                          # [n, 6, 3]
    de = np.einsum("ijk,ik->ij", d, east)
    dn = np.einsum("ijk,ik->ij", d, north)
    dist = np.hypot(de, dn) * pw.R_KM * 1000.0
    ue, un = de / (np.hypot(de, dn) + 1e-15), dn / (np.hypot(de, dn) + 1e-15)
    cosv = -(v[:, 0:1] * ue + v[:, 1:2] * un)              # wind blowing from neighbour j to i is upwind
    w_up = np.maximum(cosv, 0.0) / (1.5 * dist)             # 1/s
    r = w_up.sum(axis=1)
    K = np.maximum(sigma, 0.5) * MIX_LEN_M
    kdiff = (4.0 / nb.shape[1]) * K[:, None] / dist ** 2    # 1/s per neighbour
    ksum = kdiff.sum(axis=1)
    speed = np.sqrt(m["mean_ms"] ** 2 + 2 * sigma ** 2)
    ce = C_E * speed / BL_H * wet_beta                      # 1/s
    if sources is not None:
        ce = np.where(sources, ce, 0.0)
    qs_surf = qsat(temp, p_s)
    lam = 1.0 / (ENTRAIN_DAYS * 86400.0)
    q_free = Q_FREE if sources is None else 0.0
    qmax = qsat(temp, p_s)
    q = np.minimum(np.full(n, Q_FREE), qmax)
    den = r + ksum + ce + lam
    for it in range(max_iter):
        q_new = ((w_up * q[nb]).sum(axis=1) + (kdiff * q[nb]).sum(axis=1) + ce * qs_surf + lam * q_free) / den
        if cap:
            q_new = np.minimum(q_new, qmax)
        delta = float(np.max(np.abs(q_new - q)))
        q = q_new
        if delta < tol:
            break
    return q, it + 1


def ascent_share_of_day_side():
    """Share of the day side's area under planet_wind's substellar ascent (net rising air, arc below the Stormwall)."""
    g = pw._GRID
    wa = pw._area_weight(g)
    rising = (pw.sinking(g) < 0) & (g < 60.0)
    return float(np.trapezoid(wa * rising, g) / np.trapezoid(wa * (g <= 90.0), g))


def run_storms(m, closure=None):
    closure = closure or CLOSURE
    rows = m["rows"]
    n = m["n"]
    col = lambda k: np.array([float(r[k]) for r in rows])  # noqa: E731
    lat, lon, arc = m["lat"], m["lon"], m["arc"]
    temp, elev, rain = col("temp_c"), col("elev_m"), col("rain_mm")
    river = col("river_flow")
    swamp = col("swampiness")
    hill = m["hilliness"]
    water = m["water"]
    biome = np.array(m["biome"])
    region = np.array(m["region"])

    z_s = np.where(water, 0.0, np.maximum(elev, 0.0))
    z_s = np.where(biome == "RUT_TheScald", SCALD_ALT_M, z_s)
    p_s = 1000.0 * np.exp(-z_s / 8000.0)

    xyz = pw._unit(lat, lon)
    east, north = pw._local_frame(lat, lon)
    tree = cKDTree(xyz)
    _, nb = tree.query(xyz, k=7)
    nb = nb[:, 1:]

    # --- 1. humidity ---
    kind = np.array([SOURCE_SEAS.get(b, "") for b in biome])
    open_water = water & (kind != "")
    wet_land = (~water) & ((river > 0) | (swamp > 0))
    beta = np.where(open_water, 1.0, 0.0) + np.where(wet_land, WET_LAND_BETA * np.clip(swamp + (river > 0) * 0.4, 0, 1), 0.0)
    sigma = m["sigma_ms"]
    q, iters = solve_humidity(m, temp, p_s, beta, sigma, xyz, east, north, nb)
    rh = q / qsat(temp, p_s)
    # where the vapour came from (linear runs without the saturation cap or the free-air background)
    tags = {}
    for name, src in (("scald", kind == "scald"), ("terminator_sea", kind == "terminator_sea"), ("wet_land", wet_land)):
        tags[name], _ = solve_humidity(m, temp, p_s, beta, sigma, xyz, east, north, nb, sources=src, cap=False)
    src_pts = xyz[open_water]
    dist_water_km = cKDTree(src_pts).query(xyz)[0] * pw.R_KM

    # --- 2. the upper air ---
    h = mse(temp, q, z_s)
    day = arc < 90
    conv_pct = 100.0 * (1.0 - ascent_share_of_day_side())
    h_edge = float(np.percentile(h[day], conv_pct))
    if closure == "edge":
        h_ref = h_edge
    elif closure == "scald":
        h_ref = float(np.mean(h[region == "Scald"]))
    else:
        h_ref = float(np.mean(h[day & (h >= h_edge)]))
    band = day & (np.abs(h - h_ref) < 2e3)
    t_ref = float(np.median(temp[band]))
    q_ref = (h_ref - CP * t_ref) / LV                         # the reference parcel at sea level
    ref = reference_profile(t_ref, q_ref, 1000.0)
    mean_state = cape(temp, q, p_s, ref)

    # CAPE as a line in the ground air's surplus over the reference: two raised states (q raised, T kept)
    def raised(surplus):
        qr = np.minimum((h_ref + surplus - CP * temp - G * z_s) / LV, qsat(temp, p_s))
        qr = np.maximum(qr, 1e-6)
        return cape(temp, qr, p_s, ref), mse(temp, qr, z_s) - h_ref
    c10, s10 = raised(10e3)
    c30, s30 = raised(30e3)
    kappa = np.where(s30 - s10 > 1e3, (c30["cape"] - c10["cape"]) / np.maximum(s30 - s10, 1e3), 0.0)
    kappa = np.maximum(kappa, 0.0)
    s0 = np.where(kappa > 1e-4, s10 - c10["cape"] / np.maximum(kappa, 1e-9), np.inf)
    surplus = h - h_ref

    # --- 3. shear ---
    sb = np.radians(m["sun_bearing"])
    u_free = np.array([pw.PEAK_MS * pw.sunward_speed_shape(a) for a in arc])
    up_e = -RETURN_RATIO * u_free * np.sin(sb) + JET_MS * np.exp(-(lat / JET_LAT_W) ** 2)
    up_n = -RETURN_RATIO * u_free * np.cos(sb)
    bt = np.radians(m["bearing_toward"])
    g_e, g_n = m["mean_ms"] * np.sin(bt), m["mean_ms"] * np.cos(bt)
    shear = np.hypot(up_e - g_e, up_n - g_n)

    # --- 4. the day-night contrast: cold surges ---
    la2, lo2 = _dest(lat, lon, (m["sun_bearing"] + 180.0) % 360.0, SURGE_REACH_KM)
    j_night = tree.query(pw._unit(la2, lo2))[1]
    d_t = temp - temp[j_night]
    pool = (mean_state["inversion_k"][j_night] >= INV_POOL_K) & (d_t >= FRONT_DT_K)
    surge = np.where(pool, surge_speed_ms(d_t, temp + 273.15), 0.0)

    # --- 5. triggers and storm days ---
    cin = np.where(mean_state["cape"] > 0, mean_state["cin"], c10["cin"])
    insol = np.clip(np.cos(np.radians(arc)), 0, 1)
    coast_dt = np.zeros(n)
    for i in np.where(~water)[0]:
        js = [j for j in nb[i] if open_water[j]]
        if js:
            coast_dt[i] = abs(temp[i] - temp[js].mean())
    asc0, _ = pw._w_profile(arc)
    p_trig = {
        "thermal": 0.5 * insol,                    # sunlit ground, and sunlit sea (a hot sea heats and wets its air)
        "hill": np.array([HILL_TRIGGER[int(x)] for x in hill]),
        "breeze": np.where(coast_dt >= BREEZE_DT_K, 0.5, 0.0),
        "surge": 0.7 * np.clip(surge / 10.0, 0, 1),
        "ascent": 0.5 * asc0,     # the substellar ascent only: the Stormwall's forced lifting lifts cold, capped air
    }
    none = np.ones(n)
    for k, p in p_trig.items():
        none *= 1.0 - p * np.exp(-cin / CIN_SCALE[k])
    trig = 1.0 - none

    hgrad = _grad_mag(h, xyz, east, north, nb)
    sig_h = np.sqrt(SIGMA_H0 ** 2 + (hgrad * sigma * SWING_HOURS * 3600.0) ** 2)

    def p_above(thr):
        return stats.norm.sf((thr - surplus) / sig_h)

    def cond_mean(thr):
        a = (thr - surplus) / sig_h
        ratio = np.exp(stats.norm.logpdf(a) - stats.norm.logsf(a))
        return surplus + sig_h * ratio

    has = np.isfinite(s0)
    thr_storm = np.where(has, s0 + CAPE_MIN / np.maximum(kappa, 1e-9), np.inf)
    sev_cape = np.where(shear >= SHEAR_ORGANISED, SEVERE_CAPE_SHEARED, SEVERE_CAPE_PULSE)
    thr_sev = np.where(has, s0 + sev_cape / np.maximum(kappa, 1e-9), np.inf)
    thr_org = np.where(has, s0 + CAPE_ORGANISED / np.maximum(kappa, 1e-9), np.inf)
    storm_days = np.where(has, YEAR * p_above(thr_storm) * trig, 0.0)
    severe_days = np.where(has, YEAR * p_above(thr_sev) * trig, 0.0)
    severe_days = np.minimum(severe_days, storm_days)
    s0f = np.where(has, s0, 0.0)
    cape_storm = np.where(has & (storm_days > 0), kappa * (cond_mean(np.where(has, thr_storm, 0)) - s0f), 0.0)
    cape_sev = np.where(has & (severe_days > 0), kappa * (cond_mean(np.where(has, thr_sev, 0)) - s0f), 0.0)
    cape_storm = np.nan_to_num(np.maximum(cape_storm, 0.0))
    cape_sev = np.nan_to_num(np.maximum(cape_sev, 0.0))

    # --- 6. hazards on a severe-storm day ---
    q_sev = np.minimum(np.maximum((np.where(has, h_ref + cond_mean(np.where(has, thr_sev, 0)), h) - CP * temp
                                   - G * z_s) / LV, q), qsat(temp, p_s))
    q_sev = np.nan_to_num(q_sev, nan=0.0)
    st = cape(temp, q_sev, p_s, ref)
    base_m = st["lcl_m"]
    gam_m = moist_lapse_k_per_km(st["t_lcl"] - 273.15, st["p_lcl"])
    deficit = DD_EFF * np.maximum(9.8 - gam_m, 0.0) * np.minimum(base_m, 6000.0) / 1000.0
    nape = G * 0.5 * deficit / (temp + 273.15) * np.minimum(base_m, 6000.0)
    hazard = severe_days >= SEVERE_DAYS_MIN
    gust = np.where(hazard, downburst_gust_ms(nape) + 0.5 * m["mean_ms"], 0.0)
    w_up = UPDRAFT_EFF * np.sqrt(2.0 * ENTRAIN_KEEP * cape_sev)
    hail_aloft = np.where(hazard, hail_diameter_aloft_cm(w_up), 0.0)
    warm_fall_km = np.maximum(ref["freezing_m"] - z_s, 0.0) / 1000.0
    hail_ground = np.maximum(hail_aloft - MELT_CM_PER_KM * warm_fall_km, 0.0)
    f_ground = np.exp(-base_m / EVAP_SCALE_M)
    # PROXY, not a rain rate: the vapour the storm's inflow carries stands in for how much it can rain out
    condensate = q_sev
    lightning_raw = storm_days * cape_storm * np.maximum(q_sev, 0.0)        # the CAPE x precipitation proxy
    lightning = 100.0 * lightning_raw / max(1e-12, lightning_raw.max())
    dry_lightning_share = np.where(storm_days > 0, 1.0 - f_ground, 0.0)
    # ASSUMPTION: runoff share; steep ground sheds more, loose sand soaks up more (Wikipedia, flash flood: hard,
    # "clay-like" desert soils shed the rain)
    erod = np.array([pw.BIOME_GROUND[b][0] for b in biome])
    runoff = np.where(water, 0.0, (0.4 + 0.15 * (hill - 1) + 0.3 * (1 - np.clip(swamp, 0, 1)) * (hill >= 3))
                      * (1.0 - 0.5 * erod))
    flood_raw = severe_days * f_ground * condensate * runoff
    flood = 100.0 * flood_raw / max(1e-12, flood_raw.max())
    pw_mm = q_sev * (p_s * 100.0 / (RD * (temp + 273.15))) * H_Q
    f_shear = np.clip((shear - 8.0) / (SHEAR_ORGANISED - 8.0), 0, 1)
    f_pw = np.clip((pw_mm - 20.0) / (PW_ORGANISED - 20.0), 0, 1)
    organised_days = np.where(has, YEAR * p_above(thr_org) * trig, 0.0) * f_shear * f_pw
    organised_days = np.minimum(organised_days, storm_days)

    # --- 7. shallow cold-air squalls over the terminator seas (lake-effect), a PROXY ---
    # A front carries night air for a day at its own speed. The tile data has no water temperature, so the sea tile's
    # painted temperature stands in for the water: where it is LAKE_DT_K warmer than the air arriving from a day's run
    # nightward, the sea heats that air from below and shallow snow-squall bands come ashore on the sunward shore. Sea
    # tiles painted below about -2 C would be ice unless they are brine; the count of those is reported.
    reach = np.maximum(surge, 0.0) * 86400.0 / 1000.0
    la3, lo3 = _dest(lat, lon, (m["sun_bearing"] + 180.0) % 360.0, np.maximum(reach, 1.0))
    j_far = tree.query(pw._unit(la3, lo3))[1]
    lake_dt = np.where(open_water & (kind == "terminator_sea") & (surge > 0), temp - temp[j_far], 0.0)
    lake = lake_dt >= LAKE_DT_K
    lake_below_freezing = int((lake & (temp < -2.0)).sum())
    lake_shore = np.zeros(n, dtype=bool)
    sun_xyz = np.array([1.0, 0.0, 0.0])
    for i in np.where(lake)[0]:
        for j in nb[i]:
            if not water[j] and xyz[j] @ sun_xyz > xyz[i] @ sun_xyz:     # the land beside it, toward the sun
                lake_shore[j] = True

    # rulings check: physics puts rain on the ground where the painted map has none
    # A "wet storm" is one whose rain mostly reaches the ground (cloud base under about 1.8 km). Painted rain is 0 on the
    # lowlands by ruling (world definition section 6b); a tile where physics gives a wet storm day or more a year and the
    # painting gives none is a conflict for the owner, not a change.
    # Rain reaching the ground, in storm-day equivalents: storm days x the share of the rain that lands. A land tile with
    # 0.1 or more (a landing storm once in 10 years) and painted rain_mm = 0 conflicts with the painting (section 6b:
    # at 0 the game can never rain there), and in the lowlands with section 4.1 (rain only at altitude).
    ground_rain_days = storm_days * f_ground
    wet_storm_days = storm_days * (f_ground >= 0.3)
    conflict_rain = (~water) & (rain == 0) & (ground_rain_days >= 0.1)
    vapour_terminator = tags["terminator_sea"] / (tags["scald"] + tags["terminator_sea"] + tags["wet_land"] + 1e-12)
    conflict_r8 = (~water) & (storm_days * f_ground >= 0.5) & (vapour_terminator > 0.5)
    # (the lake-effect shores below are the other R8 conflict: night air carries terminator-sea vapour sunward as snow)

    return {
        "n": n, "rows": rows, "lat": lat, "lon": lon, "arc": arc, "biome": biome, "region": region, "water": water,
        "temp": temp, "z_s": z_s, "p_s": p_s, "q": q, "rh": rh, "dist_water_km": dist_water_km, "q_tags": tags,
        "h": h, "h_ref": h_ref, "ref": ref, "surplus": surplus, "cape_mean": mean_state["cape"], "cin": cin,
        "inversion_k": mean_state["inversion_k"], "kappa": kappa, "shear": shear, "surge_ms": surge, "trig": trig,
        "p_trig": p_trig, "storm_days": storm_days, "severe_days": severe_days, "organised_days": organised_days,
        "cape_storm": cape_storm, "cape_severe": cape_sev, "cloud_base_m": base_m, "gust_ms": gust,
        "hail_aloft_cm": hail_aloft, "hail_ground_cm": hail_ground, "lightning": lightning,
        "dry_lightning_share": dry_lightning_share, "ground_rain_share": f_ground, "flood": flood, "pw_mm": pw_mm,
"conflict_rain": conflict_rain, "conflict_r8": conflict_r8,
        "wet_storm_days": wet_storm_days, "ground_rain_days": ground_rain_days, "rain": rain, "hum_iters": iters,
        "t_ref": t_ref, "q_ref": q_ref, "wind": m, "conv_pct": conv_pct, "lake_dt": lake_dt, "lake": lake,
        "lake_shore": lake_shore, "lake_below_freezing": lake_below_freezing,
    }


def sensitivity(m, regions=("Scald", "Anvil", "Rust Cathedral", "Dune Sea", "Cratercrown", "Scorch")):
    """Severe-storm days a year (region mean) and the worst tile's CAPE under each closure of the upper air; and the
    tiles with organised systems under three jet speeds (the jet is assumed)."""
    global JET_MS
    out = {"jet": {}}
    keep = JET_MS
    try:
        for j in (0.0, 15.0, 30.0):
            JET_MS = j
            s = run_storms(m)
            out["jet"][f"{j:.0f}"] = {"organised_tiles": int((s["organised_days"] >= 1).sum()),
                                      "severe_tiles": int((s["severe_days"] >= 1).sum())}
    finally:
        JET_MS = keep
    for c in ("edge", "mean", "scald"):
        s = run_storms(m, closure=c)
        out[c] = {"h_ref_kjkg": s["h_ref"] / 1e3, "freezing_m": s["ref"]["freezing_m"],
                  "severe_tiles": int((s["severe_days"] >= 1).sum()),
                  "max_arc_storm_any": float(s["arc"][s["storm_days"] >= 0.01].max()),
                  "max_arc_severe_1_per_year": float(s["arc"][s["severe_days"] >= 1].max()),
                  "region_cape_severe_median": {r: round(float(np.median(s["cape_severe"][(s["region"] == r)
                                                    & (s["severe_days"] >= 1)])), 0)
                                                if ((s["region"] == r) & (s["severe_days"] >= 1)).any() else 0.0
                                                for r in regions},
                  "regions": {r: round(float(s["severe_days"][s["region"] == r].mean()), 1) for r in regions},
                  "cape_severe_max": float(s["cape_severe"].max())}
    return out


def rung_name(ms):
    g = pw.ms_to_game(ms)
    names = pw.RUNG_NAMES
    r = 0
    for k, edge in enumerate(pw._GAME):
        if g >= edge:
            r = k
    return names[r]


def write_storm_outputs(s, outdir, maps=True):
    n = s["n"]
    f_t = os.path.join(outdir, "planet_storm_tiles.csv")
    head = ["tile", "lat", "lon", "arc", "biome", "region", "q_gkg", "rh", "vapour_from_scald", "vapour_from_terminator_seas",
            "mse_surplus_kjkg", "cape_mean", "cin", "inversion_k", "shear_0_6km_ms", "surge_ms", "trigger_daily",
            "storm_days", "severe_days", "organised_days", "cape_storm", "cape_severe", "cloud_base_m",
            "downburst_ms", "downburst_game", "downburst_rung", "hail_aloft_cm", "hail_ground_cm", "lightning_index",
            "dry_lightning_share", "rain_reaching_ground_share", "flash_flood_index", "precipitable_water_mm",
            "physics_rain_but_painted_dry", "rain_from_terminator_sea_vapour", "lake_effect_dt_k",
            "lake_effect_shore", "wet_bulb_c"]
    tag_total = s["q_tags"]["scald"] + s["q_tags"]["terminator_sea"] + s["q_tags"]["wet_land"] + 1e-12
    with open(f_t, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        for i in range(n):
            w.writerow([s["rows"][i]["tile"], f"{s['lat'][i]:.4f}", f"{s['lon'][i]:.4f}", f"{s['arc'][i]:.2f}",
                        s["biome"][i], s["region"][i], f"{s['q'][i] * 1e3:.2f}", f"{s['rh'][i]:.3f}",
                        f"{s['q_tags']['scald'][i] / tag_total[i]:.3f}",
                        f"{s['q_tags']['terminator_sea'][i] / tag_total[i]:.3f}",
                        f"{s['surplus'][i] / 1e3:.2f}", f"{s['cape_mean'][i]:.0f}", f"{s['cin'][i]:.0f}",
                        f"{s['inversion_k'][i]:.1f}", f"{s['shear'][i]:.1f}", f"{s['surge_ms'][i]:.1f}",
                        f"{s['trig'][i]:.3f}", f"{s['storm_days'][i]:.2f}", f"{s['severe_days'][i]:.2f}",
                        f"{s['organised_days'][i]:.2f}", f"{s['cape_storm'][i]:.0f}", f"{s['cape_severe'][i]:.0f}",
                        f"{s['cloud_base_m'][i]:.0f}", f"{s['gust_ms'][i]:.1f}", f"{pw.ms_to_game(s['gust_ms'][i]):.2f}",
                        rung_name(s["gust_ms"][i]) if s["gust_ms"][i] > 0 else "",
                        f"{s['hail_aloft_cm'][i]:.1f}", f"{s['hail_ground_cm'][i]:.1f}", f"{s['lightning'][i]:.2f}",
                        f"{s['dry_lightning_share'][i]:.2f}", f"{s['ground_rain_share'][i]:.2f}",
                        f"{s['flood'][i]:.2f}", f"{s['pw_mm'][i]:.0f}",
                        int(s["conflict_rain"][i]), int(s["conflict_r8"][i]), f"{s['lake_dt'][i]:.1f}",
                        int(s["lake_shore"][i]), f"{pw.wet_bulb_c(float(s['temp'][i]), float(min(1.0, s['rh'][i]))):.1f}"])

    def summary(sel):
        idx = np.where(sel)[0]
        sd, sv = s["storm_days"][idx], s["severe_days"][idx]
        wsum = sv.sum()
        wavg = (lambda x: float((x[idx] * sv).sum() / wsum)) if wsum > 0 else (lambda x: 0.0)
        worst = idx[int(np.argmax(sv))] if len(idx) else 0
        return [len(idx), f"{s['arc'][idx].mean():.1f}", f"{s['q'][idx].mean() * 1e3:.1f}", f"{s['rh'][idx].mean():.2f}",
                f"{np.percentile(s['cape_mean'][idx], 90):.0f}", f"{s['shear'][idx].mean():.1f}",
                f"{s['surge_ms'][idx].mean():.1f}", f"{sd.mean():.2f}", f"{sd.max():.1f}", f"{sv.mean():.2f}",
                f"{sv.max():.1f}", f"{s['organised_days'][idx].mean():.2f}", f"{s['cape_severe'][worst]:.0f}",
                f"{s['gust_ms'][idx].max():.1f}", f"{pw.ms_to_game(float(s['gust_ms'][idx].max())):.2f}",
                rung_name(float(s["gust_ms"][idx].max())) if s["gust_ms"][idx].max() > 0 else "",
                f"{s['hail_aloft_cm'][idx].max():.1f}", f"{s['hail_ground_cm'][idx].max():.1f}",
                f"{s['lightning'][idx].mean():.2f}", f"{s['lightning'][idx].max():.1f}", f"{wavg(s['dry_lightning_share']):.2f}",
                f"{s['flood'][idx].mean():.2f}", f"{s['flood'][idx].max():.1f}", int(s["conflict_rain"][idx].sum())]

    sh = ["tiles", "mean_arc", "q_gkg", "rh", "cape_mean_p90", "shear_ms", "surge_ms", "storm_days_mean",
          "storm_days_max", "severe_days_mean", "severe_days_max", "organised_days_mean", "cape_severe_worst_tile",
          "downburst_max_ms", "downburst_max_game", "downburst_rung", "hail_aloft_max_cm", "hail_ground_max_cm",
          "lightning_mean", "lightning_max", "dry_lightning_share", "flood_mean", "flood_max", "tiles_rain_conflict"]
    f_b = os.path.join(outdir, "planet_storm_biomes.csv")
    biomes = sorted(set(s["biome"]), key=lambda b: s["arc"][s["biome"] == b].mean())
    with open(f_b, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["biome"] + sh)
        for b in biomes:
            w.writerow([b] + summary(s["biome"] == b))
    f_r = os.path.join(outdir, "planet_storm_regions.csv")
    regions = sorted(set(s["region"]), key=lambda r: -s["severe_days"][s["region"] == r].mean())
    with open(f_r, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["region"] + sh)
        for r in regions:
            w.writerow([r] + summary(s["region"] == r))
    written = [os.path.basename(f) for f in (f_t, f_b, f_r)]
    if maps:
        written.append(draw_storm_map(s, outdir))
    return written


def draw_storm_map(s, outdir):
    """Two panels: the whole planet (storm days, cold surges, organised systems), and a zoom on the storm core."""
    from PIL import Image, ImageDraw
    tree = cKDTree(pw._unit(s["lat"], s["lon"]))
    top = max(1.0, float(s["severe_days"].max()))
    stops = [(0, (55, 55, 60)), (0.05, (70, 90, 120)), (0.3, (60, 150, 160)), (0.55, (230, 200, 70)),
             (0.8, (235, 90, 30)), (1.0, (255, 240, 230))]
    xs = np.array([a for a, _ in stops])

    def panel(W, H, lon0, lon1, lat0, lat1, label_names, rings_on, storm_labels):
        lons = np.linspace(lon0, lon1, W, endpoint=False) + (lon1 - lon0) / (2 * W)
        lats = np.linspace(lat1, lat0, H, endpoint=False) - (lat1 - lat0) / (2 * H)
        LO, LA = np.meshgrid(lons, lats)
        _, idx = tree.query(pw._unit(LA.ravel(), LO.ravel()))
        idx = idx.reshape(H, W)
        v = np.log1p(s["severe_days"][idx]) / math.log1p(top)
        img = np.zeros((H, W, 3))
        for c in range(3):
            img[..., c] = np.interp(np.clip(v, 0, 1), xs, [col[c] for _, col in stops])
        surge = np.clip(s["surge_ms"][idx] / 10.0, 0, 1)
        img = img * (1 - 0.55 * surge[..., None]) + np.array([150, 90, 210]) * 0.55 * surge[..., None]
        wat = s["water"][idx]
        img[wat] = img[wat] * 0.55 + np.array([30, 70, 150]) * 0.45
        lake = s["lake"][idx] | s["lake_shore"][idx]
        img[lake] = (120, 220, 255)
        im = Image.fromarray(img.astype(np.uint8))
        d = ImageDraw.Draw(im)
        org = s["organised_days"][idx] >= 1.0
        step = max(4, W // 120)
        for py in range(0, H, step):
            for px in range(0, W, step):
                if org[py, px]:
                    d.line([(px, py + step // 2), (px + step // 2, py)], fill=(255, 255, 255))

        def to_px(la, lo):
            return (lo - lon0) / (lon1 - lon0) * W, (lat1 - la) / (lat1 - lat0) * H
        if rings_on:
            for a in (45, 90, 135):
                pts = []
                for t in range(0, 361, 1):
                    la = math.degrees(math.asin(math.sin(math.radians(a)) * math.sin(math.radians(t))))
                    lo = math.degrees(math.atan2(math.sin(math.radians(a)) * math.cos(math.radians(t)),
                                                 math.cos(math.radians(a))))
                    pts.append(to_px(la, lo))
                d.point(pts, fill=(255, 255, 255) if a == 90 else (170, 170, 170))

        def box(xy, text, fg=(255, 255, 255)):
            x, y = xy
            l, t, r, b = d.textbbox((x, y), text)
            d.rectangle([l - 2, t - 1, r + 2, b + 1], fill=(0, 0, 0))
            d.text((x, y), text, fill=fg)
        for name in label_names:
            sel = np.where(s["region"] == name)[0]
            if len(sel) == 0:
                continue
            u = pw._unit(s["lat"][sel], s["lon"][sel])
            k = sel[int(np.argmax(u @ u.mean(axis=0)))]
            x, y = to_px(s["lat"][k], s["lon"][k])
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255))
            box((x + 4, y - 5), name)
        # a region whose storms sit in only part of it is labelled at its storm-struck part, as "<name> (its storm part)"
        for name in storm_labels:
            sel = np.where((s["region"] == name) & (s["severe_days"] >= 1))[0]
            if len(sel) == 0:
                continue
            u = pw._unit(s["lat"][sel], s["lon"][sel])
            k = sel[int(np.argmax(u @ u.mean(axis=0)))]
            x, y = to_px(s["lat"][k], s["lon"][k])
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255))
            box((x + 4, y + 4), f"{name} (its storm part)")
        cx, cy = to_px(0.0, 0.0)
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=(255, 255, 0), width=2)
        return im, d, box

    W, H = 720, 360
    big, d1, box1 = panel(W, H, -180, 180, -90, 90, ["Scald", "Twilight Sea", "Grey Sea", "Nightspill", "Umbra",
                                                    "Ashfall Range", "Dew Horn"], True, [])
    box1((6, 4), f"Whole planet. Severe-storm days per game year (log): grey none, teal ~1, yellow ~{top ** 0.55:.0f}, "
                 f"red ~{top ** 0.8:.0f}, white {top:.0f}")
    box1((6, 17), "violet = standing cold-air front off the night side; light blue = lake-effect squalls; blue tint = water")
    box1((6, H - 14), "lon -180 .. +180, lat +90 top; sun point (yellow) at centre; white dotted = terminator (lon +-90); "
                      "grey dotted = arc 45 and arc 135")
    zoom, d2, box2 = panel(W, H, -60, 45, -45, 45, ["Scald", "Cratercrown", "Anvil", "Dew Horn", "Fever Wood",
                                                   "Hollow Verge"], True, ["Dune Sea", "Scorch", "Rust Cathedral"])
    box2((6, 4), "Zoom on the storm core: longitude -60 .. +45, latitude -45 .. +45. Same colours; white hatching = "
                 "storms organise into lines or systems (1+ day a year)")
    box2((6, H - 14), "grey dotted ring = arc 45 from the sun point")
    out = Image.new("RGB", (W, 2 * H + 4), (0, 0, 0))
    out.paste(big, (0, 0))
    out.paste(zoom, (0, H + 4))
    f = os.path.join(outdir, "map_severe_storms.png")
    out.save(f, optimize=True)
    return os.path.basename(f)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tiles", default=pw.default_tiles_path())
    ap.add_argument("--no-maps", action="store_true")
    ap.add_argument("--sensitivity", action="store_true", help="also run the three closures and write sensitivity.json")
    a = ap.parse_args(argv)
    if not os.path.exists(a.tiles):
        print(f"planet_storms: tiles file not found: {a.tiles}", file=sys.stderr)
        return 2
    m = pw.run_model(a.tiles)
    s = run_storms(m)
    files = write_storm_outputs(s, HERE, maps=not a.no_maps)
    if a.sensitivity:
        import json
        with open(os.path.join(HERE, "planet_storm_sensitivity.json"), "w") as fh:
            json.dump(sensitivity(m), fh, indent=1)
        files.append("planet_storm_sensitivity.json")
    print(f"planet_storms: {s['n']} tiles; humidity converged in {s['hum_iters']} sweeps; reference column "
          f"{s['t_ref']:.1f} C, {s['q_ref'] * 1e3:.1f} g/kg, freezing level {s['ref']['freezing_m']:.0f} m; "
          f"wrote {', '.join(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
