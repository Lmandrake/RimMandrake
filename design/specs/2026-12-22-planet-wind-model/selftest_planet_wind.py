#!/usr/bin/env python3
"""Tests for planet_wind.py: simple cases with known answers, then properties of the whole map.

Run: python3 design/specs/2026-12-22-planet-wind-model/selftest_planet_wind.py
Each test prints PASS or FAIL; the last line is RESULT: GREEN or RESULT: RED with the counts.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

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

def t_bearing():
    cases = [((0, 90), 270), ((0, -90), 90), ((30, 0), 180), ((-30, 0), 0), ((45, 45), None)]
    got = [pw.bearing_toward_substellar(la, lo) for (la, lo), _ in cases]
    ok = all(exp is None or near(g, exp, 1e-6) for g, (_, exp) in zip(got, cases))
    ok = ok and 180 < got[4] < 270  # north-east of the sun point: the sun lies south-west
    return ok, f"got {[round(g, 3) for g in got]}"


def t_flux_profile_ends_and_peak():
    s0 = pw.sunward_speed_shape(0.0)
    s180 = pw.sunward_speed_shape(180.0)
    arcs = [a / 2 for a in range(0, 361)]
    vals = [pw.sunward_speed_shape(a) for a in arcs]
    peak_arc = arcs[vals.index(max(vals))]
    ok = s0 == 0.0 and s180 == 0.0 and near(max(vals), 1.0, 1e-3) and 5 <= peak_arc <= 45
    ok = ok and pw.sunward_speed_shape(150) < pw.sunward_speed_shape(95) < pw.sunward_speed_shape(30)
    return ok, f"s(0)={s0} s(180)={s180} peak at arc {peak_arc}"


def t_flux_continuity():
    # The ground-layer mass flux through the circle at arc a equals the net sinking inside the cap beyond a:
    # checked by an independent numeric integral of the model's own vertical-motion profile.
    worst = pw.continuity_residual()
    return worst < 1e-3, f"worst relative residual {worst:.2e}"


def t_beaufort_anchors():
    pairs = [(0.0, 0.0), (0.3, 0.1), (5.5, 0.6), (10.8, 1.2), (17.2, 2.0), (24.5, 3.0), (32.7, 4.5)]
    ok = all(near(pw.ms_to_game(ms), g, 1e-9) for ms, g in pairs)
    mono = all(pw.ms_to_game(x) < pw.ms_to_game(x + 0.5) for x in [i * 0.5 for i in range(80)])
    back = all(near(pw.game_to_ms(pw.ms_to_game(x)), x, 1e-9) for x in [0.1, 3, 9, 20, 30, 40])
    return ok and mono and back, f"anchors {ok} monotonic {mono} inverse {back}"


def t_rice_limits():
    sig = 2.0
    ray = 1 - math.exp(-(3.0 ** 2) / (2 * sig ** 2))
    a = pw.rice_cdf(3.0, 0.0, sig)
    b = pw.rice_cdf(4.9, 5.0, 1e-6)
    c = pw.rice_cdf(5.1, 5.0, 1e-6)
    return near(a, ray, 1e-6) and b < 1e-6 and c > 1 - 1e-6, f"rayleigh {a:.6f} vs {ray:.6f}; step {b:.1e} {c:.6f}"


def t_coriolis_tiny():
    om = pw.OMEGA
    f_pole = pw.coriolis_f(90.0, om)
    f_earth_45 = 2 * 7.292e-5 * math.sin(math.radians(4.5))  # Earth's f at 4.5 deg, where cyclones barely form
    ang_eq = pw.turning_angle_deg(0.0)
    ang_n = pw.turning_angle_deg(60.0)
    ang_s = pw.turning_angle_deg(-60.0)
    ro = pw.rossby_number(20.0, 500e3, 60.0, om)
    ok = f_pole < f_earth_45 and ang_eq == 0.0 and 0 < ang_n < 20 and near(ang_s, -ang_n, 1e-12) and ro > 5
    return ok, f"f_pole={f_pole:.2e} < Earth f(4.5deg)={f_earth_45:.2e}; turn(60N)={ang_n:.1f}deg; Ro(500km,20m/s,60N)={ro:.1f}"


def t_wet_bulb():
    sat = pw.wet_bulb_c(30.0, 1.0)
    dry = pw.wet_bulb_c(40.0, 0.10)
    # energy balance closes: cp (T - Tw) = L (qs(Tw) - q)
    q = 0.10 * pw.qsat(40.0)
    lhs = pw.CP * (40.0 - dry)
    rhs = pw.LV * (pw.qsat(dry) - q)
    return near(sat, 30.0, 1e-3) and dry < 25 and near(lhs, rhs, 1.0), f"Tw(30C,100%)={sat:.3f}; Tw(40C,10%)={dry:.2f}"


def t_gravity_current():
    u = pw.gravity_current_speed(10.0, 1000.0, 300.0, 1.0)
    exp = math.sqrt(9.81 * 10.0 / 300.0 * 1000.0)
    in_range = 35 / 3.6 <= u <= 100 / 3.6  # published haboob peak winds 35-100 km/h
    return near(u, exp, 1e-9) and in_range, f"u={u:.2f} m/s (haboob range 9.7-27.8 m/s)"


# ---------- the whole map ----------

_MAP = {}


def model():
    if not _MAP:
        _MAP.update(pw.run_model(pw.default_tiles_path()))
    return _MAP


def t_map_points_at_sun():
    m = model()
    flat = [i for i in range(m["n"]) if m["hilliness"][i] <= 2 and not m["water"][i] and m["coast"][i] == 0
            and 10 < m["arc"][i] < 170 and m["kat_ms"][i] < 0.5]
    good = 0
    for i in flat:
        d = (m["bearing_toward"][i] - m["sun_bearing"][i] + 540) % 360 - 180
        good += abs(d) <= 25
    share = good / max(1, len(flat))
    return share >= 0.95, f"{good}/{len(flat)} flat inland tiles blow within 25deg of the sun bearing ({share:.3f})"


def t_map_night_slower():
    m = model()
    day = [m["mean_game"][i] for i in range(m["n"]) if 15 < m["arc"][i] < 60]
    # flat deep night only: on slopes the cold air drains downhill (katabatic), which is real and is tested apart
    night = [m["mean_game"][i] for i in range(m["n"]) if m["arc"][i] > 130 and m["kat_ms"][i] < 0.5]
    dm, nm = sum(day) / len(day), sum(night) / len(night)
    return dm > 2 * nm, f"inner dayside mean {dm:.2f} vs deep night {nm:.2f} (game units)"


def t_map_no_night_haboobs():
    m = model()
    night = [m["haboob_per_year"][i] for i in range(m["n"]) if m["arc"][i] > 100]
    day = [m["haboob_per_year"][i] for i in range(m["n"]) if m["arc"][i] < 85]
    return max(night) < 0.05 and max(day) > 1.0, f"night max {max(night):.3f}/yr, day max {max(day):.2f}/yr"


def t_map_shares_sum():
    m = model()
    worst = max(abs(sum(m["rung_share"][r][i] for r in range(7)) - 1.0) for i in range(m["n"]))
    return worst < 1e-6, f"worst |sum of rung shares - 1| = {worst:.1e}"


def t_map_katabatic_downhill():
    m = model()
    idx = [i for i in range(m["n"]) if m["kat_ms"][i] > 3.0]
    return len(idx) > 50, f"{len(idx)} cold sloping tiles carry a downhill drainage over 3 m/s"


def t_outputs_written():
    out = pw.write_outputs(model(), HERE, maps=False)
    need = ["planet_wind_tiles.csv", "planet_wind_biomes.csv", "planet_wind_latitude.csv"]
    ok = all(os.path.exists(os.path.join(HERE, f)) for f in need)
    with open(os.path.join(HERE, "planet_wind_tiles.csv")) as fh:
        rows = sum(1 for _ in fh) - 1
    return ok and rows == model()["n"], f"files {out}; tile rows {rows}"


if __name__ == "__main__":
    for name, fn in [
        ("bearing toward the sun point", t_bearing),
        ("sunward speed shape: zero at both poles of the sun axis, one peak on the inner dayside", t_flux_profile_ends_and_peak),
        ("ground mass flux obeys continuity", t_flux_continuity),
        ("game scale meets the Beaufort anchors of the Windswept ladder", t_beaufort_anchors),
        ("Rice distribution limits (Rayleigh, step)", t_rice_limits),
        ("Coriolis on a 60-day locked world is weaker than Earth's at 4.5 deg", t_coriolis_tiny),
        ("wet-bulb solver closes its energy balance", t_wet_bulb),
        ("gravity current speed matches Benjamin's form and real haboobs", t_gravity_current),
        ("map: flat inland ground wind points at the sun", t_map_points_at_sun),
        ("map: flat deep night is much stiller than the inner day", t_map_night_slower),
        ("map: no Haboobs on the night side", t_map_no_night_haboobs),
        ("map: rung shares sum to one", t_map_shares_sum),
        ("map: cold slopes drain downhill", t_map_katabatic_downhill),
        ("outputs written with one row per tile", t_outputs_written),
    ]:
        check(name, fn)
    p = sum(RESULTS)
    print(f"RESULT: {'GREEN' if p == len(RESULTS) else 'RED'} {p}/{len(RESULTS)} pass")
    sys.exit(0 if p == len(RESULTS) else 1)
