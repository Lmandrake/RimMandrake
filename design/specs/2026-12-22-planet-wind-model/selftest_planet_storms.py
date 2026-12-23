#!/usr/bin/env python3
"""Tests for planet_storms.py: simple cases with known answers, then properties of the whole map.

Run: python3 design/specs/2026-12-22-planet-wind-model/selftest_planet_storms.py
Each test prints PASS or FAIL; the last line is RESULT: GREEN or RESULT: RED with the counts.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import planet_storms as ps  # noqa: E402
import planet_wind as pw  # noqa: E402

RESULTS = []


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as e:  # a crash is a failure, with its cause
        ok, detail = False, f"{type(e).__name__}: {e}"
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def near(a, b, tol):
    return abs(a - b) <= tol


# ---------- known answers ----------

def t_mse_conserved():
    # A pseudo-adiabatic parcel keeps its moist static energy to about 1 % (only the dropped condensate's heat is lost).
    prof = ps.parcel_profile(np.array([30.0]), np.array([0.020]), np.array([1000.0]))
    k400 = int(np.argmin(np.abs(ps.P_LEVELS - 400.0)))
    h0 = ps.mse(30.0, 0.020, 0.0)
    t = prof["t_k"][k400, 0]
    q = prof["q"][k400, 0]
    z = prof["z_m"][k400, 0]
    h = ps.CP * (t - 273.15) + ps.G * z + ps.LV * q
    rel = abs(h - h0) / (h0 + ps.CP * 273.15)
    return rel < 0.015, f"h(1000 hPa)={h0 / 1e3:.1f} kJ/kg, h(400 hPa)={h / 1e3:.1f} kJ/kg (relative gap {rel:.4f})"


def t_lcl_espy():
    # Espy's rule: the cloud base is about 125 m per kelvin of dew-point spread.
    t, td = 30.0, 15.0
    q = pw.qsat(td, 1000.0)
    prof = ps.parcel_profile(np.array([t]), np.array([q]), np.array([1000.0]))
    h = float(prof["lcl_m"][0])
    exp = 125.0 * (t - td)
    return abs(h - exp) / exp < 0.08, f"parcel LCL {h:.0f} m vs Espy {exp:.0f} m"


def t_cape_reference_zero():
    ref = ps.reference_profile(45.0, 0.012, 1000.0)
    c = ps.cape(np.array([45.0]), np.array([0.012]), np.array([1000.0]), ref)
    return c["cape"][0] < 30.0, f"CAPE of the reference parcel against its own column = {c['cape'][0]:.1f} J/kg"


def t_cape_grows_with_humidity_and_scale():
    ref = ps.reference_profile(45.0, 0.012, 1000.0)
    qs = np.array([0.012, 0.016, 0.020, 0.024])
    c = ps.cape(np.full(4, 45.0), qs, np.full(4, 1000.0), ref)["cape"]
    mono = all(c[i] < c[i + 1] for i in range(3))
    surplus = ps.mse(45.0, 0.020, 0.0) - ref["h_ref"]
    ratio = c[2] / surplus
    # Wang & Moyer 2022 (arXiv 2212.05548): CAPE grows by about 25 % of the moist static energy surplus
    return mono and 0.1 <= ratio <= 0.5, f"CAPE {np.round(c).tolist()} J/kg; CAPE/surplus {ratio:.2f} (published ~0.25)"


def t_cold_ground_inversion():
    ref = ps.reference_profile(45.0, 0.012, 1000.0)
    c = ps.cape(np.array([-40.0]), np.array([pw.qsat(-40.0)]), np.array([1000.0]), ref)
    return c["cape"][0] == 0.0 and c["inversion_k"][0] > 20.0, \
        f"CAPE {c['cape'][0]:.1f}; the warm upper air sits {c['inversion_k'][0]:.0f} K above -40 C ground"


def t_hail_anchors():
    a = ps.hail_diameter_aloft_cm(9.0)
    b = ps.hail_diameter_aloft_cm(48.0)
    return near(a, 1.0, 1e-6) and near(b, 8.0, 1e-6), f"1 cm at 9 m/s -> {a:.3f}; 8 cm at 48 m/s -> {b:.3f}"


def t_downburst_anchor():
    g = ps.downburst_gust_ms(312.5)
    return near(g, 25.0, 1e-9), f"NAPE 312.5 J/kg -> {g:.2f} m/s (published about 25)"


def t_surge_zero_without_contrast():
    a = ps.surge_speed_ms(0.0)
    b = ps.surge_speed_ms(-5.0)
    c = ps.surge_speed_ms(20.0)
    exp = pw.gravity_current_speed(20.0, ps.SURGE_DEPTH_M, 273.15 + 10.0)
    return a == 0.0 and b == 0.0 and near(c, exp, 1e-9), f"0 K -> {a}, -5 K -> {b}, 20 K -> {c:.1f} m/s"


# ---------- the whole map ----------

_S = {}


def storms():
    if not _S:
        m = pw.run_model(pw.default_tiles_path())
        _S.update(ps.run_storms(m))
    return _S


def t_map_humidity_bounded_and_sourced():
    s = storms()
    worst = float(np.max(s["rh"]))
    scald = s["region"] == "Scald"
    far = (s["biome"] == "RUT_ExtremeDesert") & (s["dist_water_km"] > 1500)
    qs, qd = float(s["q"][scald].mean()), float(s["q"][far].mean())
    return worst <= 1.0 + 1e-9 and qs > 3 * qd, f"max RH {worst:.3f}; q over the Scald {qs * 1e3:.1f} g/kg vs far desert {qd * 1e3:.1f}"


def t_map_no_night_convection():
    # the warm upper column caps the outer day side, the terminator and the night: no storms beyond arc 70
    s = storms()
    outer = s["arc"] > 70
    return float(s["storm_days"][outer].max()) < 0.01, f"max storm days a year beyond arc 70: {s['storm_days'][outer].max():.4f}"


def t_map_vicious_on_day_side():
    s = storms()
    i = int(np.argmax(s["severe_days"]))
    return s["arc"][i] < 85 and s["severe_days"][i] > 1.0, \
        f"worst tile {i} at arc {s['arc'][i]:.0f} ({s['region'][i]}) with {s['severe_days'][i]:.1f} severe days a year"


def t_map_surge_at_cliff():
    s = storms()
    cliff = np.median(s["surge_ms"][(s["arc"] > 90) & (s["arc"] < 125)])
    inner = np.median(s["surge_ms"][(s["arc"] > 20) & (s["arc"] < 60)])
    return cliff > 2 * max(inner, 0.1), f"median surge speed {cliff:.1f} m/s at arc 90-125 vs {inner:.1f} at arc 20-60"


def t_map_days_ordered():
    s = storms()
    ok = np.all(s["severe_days"] <= s["storm_days"] + 1e-9) and np.all(s["storm_days"] <= pw.YEAR_DAYS + 1e-9)
    ok = ok and np.all(s["severe_days"] >= 0)
    return bool(ok), f"severe <= storm <= {pw.YEAR_DAYS:.0f} days on all {len(s['arc'])} tiles"


def t_outputs_written():
    out = ps.write_storm_outputs(storms(), HERE, maps=False)
    need = ["planet_storm_tiles.csv", "planet_storm_biomes.csv"]
    ok = all(os.path.exists(os.path.join(HERE, f)) for f in need)
    with open(os.path.join(HERE, "planet_storm_tiles.csv")) as fh:
        rows = sum(1 for _ in fh) - 1
    return ok and rows == len(storms()["arc"]), f"files {out}; tile rows {rows}"


if __name__ == "__main__":
    for name, fn in [
        ("a lifted parcel keeps its moist static energy", t_mse_conserved),
        ("the parcel's cloud base matches Espy's rule", t_lcl_espy),
        ("the reference parcel has no CAPE against its own column", t_cape_reference_zero),
        ("CAPE grows with humidity, near the published share of the energy surplus", t_cape_grows_with_humidity_and_scale),
        ("cold ground under the warm upper air: no CAPE, a strong inversion", t_cold_ground_inversion),
        ("hail size meets the published fall-speed anchors", t_hail_anchors),
        ("downburst gust meets the published NAPE anchor", t_downburst_anchor),
        ("a cold surge needs a contrast and follows Benjamin's law", t_surge_zero_without_contrast),
        ("map: humidity never over 100 % and highest where the Scald feeds it", t_map_humidity_bounded_and_sourced),
        ("map: no convective storms beyond arc 70 (outer day side, terminator, night)", t_map_no_night_convection),
        ("map: the worst severe-storm tile is on the day side", t_map_vicious_on_day_side),
        ("map: cold-air surges are strongest at the temperature cliff", t_map_surge_at_cliff),
        ("map: severe days <= storm days <= a year", t_map_days_ordered),
        ("storm outputs written with one row per tile", t_outputs_written),
    ]:
        check(name, fn)
    p = sum(RESULTS)
    print(f"RESULT: {'GREEN' if p == len(RESULTS) else 'RED'} {p}/{len(RESULTS)} pass")
    sys.exit(0 if p == len(RESULTS) else 1)
