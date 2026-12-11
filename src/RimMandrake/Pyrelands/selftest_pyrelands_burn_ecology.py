#!/usr/bin/env python3
# selftest-timeout: 900
"""T_BURN_ECOLOGY: the Pyrelands burn as ONE whole-map system (fire, grass, weather).

Why it exists (RIMMANDRAKE_RESCUE_PYRELANDS_BLACK_RAIN_DOUSES_NEEDED_FIRE, 2026-11-16): every in-game scene stages one pad on
a site built with the fire mechanics off and the sky locked clear, so nothing ever watched the system run. It reads the
EXPERIENCES the bars state:

  burn_line_walks              it is never a flood; it is never out for long (sections 3 and 4)
  grass_carpets_and_regreens   the carpet stays; a fresh scar does not carry fire again at once
  three_skies                  black rain puts fires out

Sections 1 to 3 run pyre_burn_sim.py (vanilla Fire, the retired Pyrelands carry, regrowth), checked against the visit-1 walk
saves. Section 4 runs pyre_burn_rain_sim.py: Ignition 0.3.0's moving fire (its edge kernel in Python, checked against
RM_FireEdgeKernel.cs's constants) and the Burn's own rain (b60237c605), calibrated on Pyrelands 0.3.0 visit 1's readings; by
the Conductor's call 2 on sc_burn_line_walks (2026-12-11) it decides the flood clause, 'never out for long' and the carpet,
and its rain-off arm must read a flood, as the game did.

Rows print: what was sampled, the worst value, and the line it must hold. No row pins a tuning number of the mod: each
limit is either a comparison against a control run on the same map, or is derived from a bar's own words (named beside it).

    python3 src/RimMandrake/Pyrelands/selftest_pyrelands_burn_ecology.py [--quick]
"""
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "Utils")))   # two_readings
import pyre_burn_sim as M  # noqa: E402

DAY = M.DAY
KERNEL = os.path.join(HERE, "Source", "Kernel", "RM_BurnKernel.cs")
FUZZ = os.path.join(HERE, "Source", "SelfTest", "Fuzz", "PyrelandsFuzz.cs")
FIXTURE = os.path.join(HERE, "testdata", "pyre_walk_visit1.npz")
rows = []


def row(name, ok, worst, limit, sampled):
    rows.append(ok)
    print("%-4s %-46s worst %-22s must %-34s | %s" % ("ok" if ok else "FAIL", name, worst, limit, sampled))


def kernel_const(name):
    m = re.search(r"const int %s = (\d+);" % name, open(KERNEL, encoding="utf-8").read())
    if not m:
        raise SystemExit("FAIL: %s not found in %s" % (name, KERNEL))
    return int(m.group(1))


def probe_checksum(reach):
    h = 0
    for b10 in range(0, 3600, 25):
        for r8 in range(8):
            for r2 in (0.25, 0.75):
                for dx, dz in M.wind_probes(b10 / 10.0, r8 / 8.0, r2, reach):
                    h = (h * 31 + (dx + 5) * 11 + (dz + 5)) % 1000000007
    return h


def line_run(cover, seed, wind, carried=True, splits=1, size=250, **rule):
    rng = np.random.default_rng(seed)
    plant = np.where(rng.random((size, size)) < cover, np.where(rng.random((size, size)) < 0.79, 1, 2), 0).astype(np.int8)
    s = M.Sim(plant, np.ones_like(plant, bool), seed, weather=False, clock=False, keepalive=False, sprout_per_day=0,
              loss_per_day=0, wind=wind, carried=carried, carry_splits=splits, **dict(CARRY, **rule))
    r = math.radians(wind)
    s.light_line(int(size / 2 - 100 * math.sin(r)), int(size / 2 - 100 * math.cos(r)), WIDTH, 0.35)
    lit = int((s.size > 0).sum())
    zl, xl = np.nonzero(s.size > 0)
    across = lambda x, z: (x - size / 2) * math.cos(r) - (z - size / 2) * math.sin(r)
    a0 = across(xl, zl)
    peak = lit
    while s.tick < 8 * DAY and (s.size > 0).any():
        s.beat()
        peak = max(peak, int((s.size > 0).sum()))
    zs, xs = np.nonzero(s.burn >= 0)
    reach = float(((xs - size / 2) * math.sin(r) + (zs - size / 2) * math.cos(r)).max() + 100) if len(xs) else 0.0
    a = across(xs, zs)
    s.widen = max(float(a0.min() - a.min()), float(a.max() - a0.max()), 0.0) if len(xs) and len(xl) else 0.0
    return lit, reach, peak, s


def main(argv):
    quick = "--quick" in argv
    global CARRY
    CARRY = dict(carry_ticks=kernel_const("WindCarryTicks"), carry_reach=kernel_const("WindCarryReach"))
    tun = open(os.path.join(HERE, "Source", "PyrelandsTuning.cs"), encoding="utf-8").read()
    global WIDTH
    WIDTH = int(re.search(r"const int FireFrontWidthCells = (\d+);", tun).group(1))
    M.DEFAULTS["front_width"] = WIDTH          # the fire clock and the keep-alive light the shipped width

    # ---- 1. the model's wind step IS the kernel's -------------------------------------------------------------------
    want = re.search(r"WindProbeChecksum = (\d+)L;", open(FUZZ, encoding="utf-8").read())
    got = probe_checksum(2)
    row("wind step equals RM_BurnKernel.WindProbes", bool(want) and int(want.group(1)) == got, str(got),
        "== %s (the fuzz asserts its side)" % (want.group(1) if want else "?"), "2,304 bearing x roll cases, 6 probes each")

    # ---- 2. the model against the real game: the visit-1 walk saves ---------------------------------------------------
    F = np.load(FIXTURE)
    plant, plantable, mid = F["plant"], F["plantable"], F["mid_burn"]
    n = float(plantable.sum())

    def speed(b):
        bb = np.where(b >= 0, b.astype(float), np.nan)
        gy, gx = np.gradient(bb)
        g = np.sqrt(gx ** 2 + gy ** 2)
        sp = DAY / g[np.isfinite(g) & (g > 0)]
        return float(np.median(sp))

    game_cum = np.cumsum(np.bincount((mid[mid >= 0] // DAY).astype(int), minlength=8)[:7]) / n
    s = M.Sim(plant, plantable, 0, weather=False)
    for x, z in F["fires"]:
        s.start(z, x, 0.35)
    s.run(7.025)
    sim_cum = np.cumsum(np.bincount((s.burn[s.burn >= 0] // DAY).astype(int), minlength=8)[:7]) / n
    ratio = speed(s.burn) / speed(mid)
    gap = float(np.abs(sim_cum - game_cum).max())
    row("model front speed against the game's", 0.8 <= ratio <= 1.25, "ratio %.2f" % ratio, "within 0.80 .. 1.25",
        "the real walk's burn-stamp grid, day 7 (game 43 cells a day)")
    row("model burned share by day against the game's", gap <= 0.20, "gap %.2f" % gap, "<= 0.20 on every day 1..7",
        "cumulative burned share, same map, same 20 opening fires")
    flood_game = float(game_cum[3])
    flood_sim = float(sim_cum[3])
    # Bar grass_carpets_and_regreens: "largely green again within about a week". A fire that takes more than a seventh of
    # the open ground in a day outruns that regrowth: that is what "a flood" means here.
    row("RED CONTROL the game's even spread is a flood", flood_game > 0.5 and flood_sim > 0.5,
        "game %.2f model %.2f" % (flood_game, flood_sim), "> 0.50 of the map in 4 days (both)", "visit-1 walk, sky locked clear")

    # ---- 3. a line stays a line: every cover, bearing and seed --------------------------------------------------------
    seeds = (0, 1) if quick else (0, 1, 2)
    worst_reach, worst_widen, ctrl_widen, worst_case, widen_case = 1e9, 0.0, 0.0, "", ""
    for cover in (0.70, 0.80, 0.97):
        for wind in (0.0, 30.0, 90.0, 200.0, 315.0):
            for sd in seeds:
                lit, reach, peak, s = line_run(cover, sd, wind)
                if reach < worst_reach:
                    worst_reach, worst_case = reach, "cover %.2f wind %.0f seed %d" % (cover, wind, sd)
                if s.widen > worst_widen:
                    worst_widen, widen_case = s.widen, "cover %.2f wind %.0f seed %d" % (cover, wind, sd)
                ctrl_widen = max(ctrl_widen, line_run(cover, sd, wind, heal_reach=0, carry_merge=False, flank=False)[3].widen)
                assert s.carry_lit <= s.carries
    row("a lit line crosses the map (burn_line_walks)", worst_reach >= 200, "reach %.0f cells (%s)" % (worst_reach, worst_case),
        ">= 200 of the 200+ to the far edge", "%d-cell line, cover 0.70/0.80/0.97 x 5 bearings x %d seeds" % (WIDTH, len(seeds)))
    # RIMMANDRAKE_WIDEN_PYRE_FIRE_TRAILS_RUN_AS_RULER_STRAIGHT_LANES: this row read "peak fires <= 3 x cells lit (no fire makes
    # two)". The gap heal now lets a carried fire light one cell beside it, into its own line's gap, so a line lit with holes
    # (patchy grass, or the checkerboard across a diagonal wind) burns solid: 5.2 x lit, while the burn grew no wider (27-63
    # cells across against 35-67 under the carry alone, the same 45 runs). The row now reads the width itself, against the
    # carry alone on the same runs; a fire that makes two outside its line still floods it (the planted row below).
    row("a line never widens", worst_widen <= ctrl_widen, "%.1f cells beyond the lit line (%s)" % (worst_widen, widen_case),
        "<= %.1f (the carry alone, no merge, no heal)" % ctrl_widen, "the same 45 line runs, each also run as the control")
    died = max(line_run(0.30, sd, 90.0)[1] for sd in seeds)
    row("a fresh scar does not carry the line again", died < 100, "reach %.0f cells" % died, "< 100 (it dies in thin regrowth)",
        "%d-cell line into 30%% cover x %d seeds" % (WIDTH, len(seeds)))
    lit, reach, peak, s2 = line_run(0.97, 0, 90.0, splits=2)
    row("PLANTED FAULT a fire that lights two cells is caught", s2.widen > ctrl_widen, "%.1f cells beyond the lit line" % s2.widen,
        "> %.1f (the row above goes red)" % ctrl_widen, "the same line with carry_splits=2")

    # ---- 4. the Burn on Ignition 0.3.0's moving fire, with the Burn's own rain (pyre_burn_rain_sim.py) ---------------
    # CONDUCTOR'S CALL 2 on sc_burn_line_walks (2026-12-11): the season rows above ran on the retired Pyrelands carry and
    # read 'never a flood: 0.094 in a day' and 'peak fires 334' while the game at Ignition's pace read 4,000 to 7,123 fires
    # and shares of 0.73 to 0.95. The model below is Ignition's edge kernel (the Python RM_FireEdgeKernel.cs was ported from)
    # with vanilla's fire size, FireWatcher, the weather blend and the Burn's rain (b60237c605). It decides the flood
    # clause, 'never out for long' and the carpet; the rain-off row must read a flood, as the game did, before 'never a
    # flood' may read green with the rain at the shipped hours.
    import two_readings
    import pyre_burn_rain_sim as BR
    cs = open(os.path.join(HERE, "..", "Ignition", "Source", "Kernel", "RM_FireEdgeKernel.cs"), encoding="utf-8").read()
    miss = BR.check_travel_against_cs(cs)
    planted = BR.check_travel_against_cs(cs.replace("0.048 * Math.Pow", "0.096 * Math.Pow"))
    row("model fire travel equals RM_FireEdgeKernel.TravelTicks", not miss and bool(planted),
        "%d constants differ; planted 0.096: %d" % (len(miss), len(planted)), "0 (and the planted change caught)",
        "slow, calm-side, fast and cap constants of TravelTicks against design/specs/...ignition-engine-proof/sim/kernel.py")
    eco = open(os.path.join(HERE, "Source", "Kernel", "RM_FireEcoKernel.cs"), encoding="utf-8").read()
    rain_cs = open(os.path.join(HERE, "Source", "PyrelandsBurnRain.cs"), encoding="utf-8").read()
    rain_xml = open(os.path.join(HERE, "Defs", "WeatherDefs", "BlackRain.xml"), encoding="utf-8").read()
    num = lambda pat, text: float(re.search(pat, text).group(1)) if re.search(pat, text) else None
    shipped_hours = num(r"BurnRainHoursDefault = ([\d.]+)f;", eco)
    mod = dict(hour=num(r"TicksPerHour = (\d+);", eco), beat=num(r"BeatTicks = (\d+);", rain_cs),
               douse=num(r"BlackRainDousingDefault = ([\d.]+)f;", eco), rate=num(r"<rainRate>([\d.]+)</rainRate>", rain_xml),
               lo=num(r"<durationRange>(\d+)~\d+</durationRange>", rain_xml), hi=num(r"<durationRange>\d+~(\d+)</durationRange>", rain_xml))
    sim = dict(hour=BR.HOUR, beat=BR.BEAT_RAIN, douse=BR.BLACK_DOUSE * 100, rate=BR.BLACK_RAIN_RATE, lo=BR.BLACK_RAIN_TICKS[0],
               hi=BR.BLACK_RAIN_TICKS[1])
    off = [k for k in mod if mod[k] is None or abs(mod[k] - sim[k]) > 1e-6]
    row("model Burn's rain equals the mod's", bool(not off and shipped_hours), "differ: %s; shipped hours %s" % (off or "none", shipped_hours),
        "none differ", "RM_FireEcoKernel, MapComponent_PyrelandsBurnRain.BeatTicks, Defs/WeatherDefs/BlackRain.xml")

    # Calibration on what visit 1 paid for (design/concepts/Pyrelands/version/in_game/visit_1/SUMMARY.md, Continuation 4;
    # evidence burnrain_s3.json, rows burn_line_f1, burn_line_g7). The game's wind on those maps was not read, so each game
    # reading must fall inside the model's range over the ordinary wind band (vanilla WindSpeed 0.5 to 1.5 = Ignition
    # strength 2 to 6), on the same kind of map (scars at the 0.22 the visit's maps started with).
    band = (0.5, 1.0, 1.5)
    one = [BR.BurnRain(seed=0, bearing=90.0, wind_vanilla=w, burn_rain_hours=shipped_hours).run(12) for w in band]
    s3 = [b.summary() for b in one]
    added, peak = [x["added"] for x in s3], [x["peak"] for x in s3]
    after = [x["out_after_rain"] for x in s3]
    ok = min(added) <= 0.12 <= max(added) and min(peak) <= 3357 <= max(peak) and all(a is not None and a <= 1.2 for a in after)
    row("CALIBRATION one Burn, the rain at the shipped hours", ok,
        "added %.3f..%.3f, peak %d..%d, out %.2f..%.2f h after the rain" % (min(added), max(added), min(peak), max(peak),
                                                                          min(a or 0 for a in after), max(a or 0 for a in after)),
        "holds the game's +0.12, 3,357 fires, out by 1.2 h", "burnrain_s3 (lightning Burn, 3 h) against wind %s" % (band,))
    eight = [BR.BurnRain(seed=0, bearing=90.0, wind_vanilla=w, burn_rain_hours=8.0).run(24).burned() for w in band]
    never = [BR.BurnRain(seed=0, bearing=90.0, wind_vanilla=w, burn_rain_hours=None).run(72).burned() for w in band[1:]]
    row("CALIBRATION the rain at 8 h and never", min(eight) <= 0.577 <= max(eight) and min(never) >= 0.804,
        "8 h day 1 %.3f..%.3f; never %.3f..%.3f" % (min(eight), max(eight), min(never), max(never)),
        "holds g7's 0.577; never >= f1's 0.804", "burn_line_g7 (rain at 8 h, day 1), burn_line_f1 (no rain, day 3)")

    maps = [(0, 1.0, 90.0), (1, 1.5, 30.0)] if quick else [(0, 1.0, 90.0), (1, 1.5, 30.0), (2, 0.5, 200.0), (3, 1.25, 315.0)]
    days = 10
    worst_on, worst_off, gap, cost, verdicts = 0.0, 1.0, 0.0, 0.0, []
    for sd, w, brg in maps:
        on = BR.BurnRain(seed=sd, bearing=brg, wind_vanilla=w, burn_rain_hours=shipped_hours).season(days)
        off = BR.BurnRain(seed=sd, bearing=brg, wind_vanilla=w, burn_rain_hours=None).season(days)
        base = BR.BurnRain(seed=sd, bearing=brg, wind_vanilla=w, burn_rain_hours=None).season(days, fire=False)
        start = on.scarred / float(on.open)
        w_on, w_off = max(on.day_shares[:4]), max(off.day_shares[:4])      # the live check's four day ends
        v, why = two_readings.decide(w_on, start, w_off, "the burn_line_walks station's look at the walk",
                                     what="map %d: the worst day-end burned share (days 1-4)" % sd)
        verdicts.append((v, w_on <= 0.5, why))
        worst_on, worst_off = max(worst_on, w_on), min(worst_off, w_off)
        gap = max(gap, on.longest_gap / float(DAY))
        lost_on, lost_off = base.cover_min - on.cover_min, base.cover_min - off.cover_min
        cost = max(cost, lost_on / max(1e-9, lost_off))
    what = "%d maps (seed, vanilla wind, bearing: %s), %d days, scars 0.22, the sky dry but for the Burn's rain" % (
        len(maps), maps, days)
    row("RED CONTROL the Burn floods with its rain off", worst_off > 0.5, "%.3f at the least, by a day end of 1-4" % worst_off,
        "> 0.50 (most of the map)", what)
    row("never a flood (burn_line_walks)", all(v == two_readings.PASS and half for v, half, _ in verdicts),
        "%.3f by a day end of 1-4 (the rain at %s h)" % (worst_on, shipped_hours),
        "clearly near the start, and <= 0.50", what)
    for v, half, why in verdicts:
        if v != two_readings.PASS or not half:
            print("     " + why)
    # Bar burn_line_walks, red: "by day three the map holds no fire".
    row("never out for long (burn_line_walks)", gap < 3.0, "%.2f days with no fire" % gap, "< 3 days (the bar's red)", what)
    row("the carpet stays (grass_carpets_and_regreens)", cost < 0.5, "%.2f of the rain-off flood's cover loss" % cost,
        "under half what the flood costs the carpet", what + "; against the same maps with no fire")

    # ---- 5. black rain still puts a fire out (three_skies), wind or no wind ------------------------------------------
    def pad(rain, dousing):
        p = np.zeros((12, 12), np.int8); p[2:10, 2:10] = 1
        s = M.Sim(p, p > 0, 0, weather=rain, clock=False, keepalive=False, sprout_per_day=0, loss_per_day=0, dousing=dousing)
        if rain:
            s.weather = s.last_weather = "BlackRain"; s.w_age = 4500; s.w_dur = 10 ** 9; s.weather_beat = lambda: None
        zs, xs = np.nonzero(p); s.size[zs, xs] = 0.1
        while (s.size > 0).any() and s.tick < 5000:
            s.beat()
        return s.tick
    clear, rained, vanilla_rain = pad(False, 0), pad(True, 40.0), pad(True, 0.0)
    row("black rain puts a pad fire out (three_skies)", rained <= clear - 1000, "out at %d, clear sky %d" % (rained, clear),
        "1,000 ticks before the clear pad", "8 x 8 ember-grass pad, every cell lit (visit 1's rain_fire.py)")
    row("RED CONTROL vanilla rain alone does not", vanilla_rain > clear - 1000, "out at %d, clear sky %d" % (vanilla_rain, clear),
        "not 1,000 ticks sooner", "the same pad, dousing 0 (visit 1 measured both pads out at 2,250)")

    bad = rows.count(False)
    print("%s: %d of %d rows hold" % ("PASS" if not bad else "FAIL", len(rows) - bad, len(rows)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
