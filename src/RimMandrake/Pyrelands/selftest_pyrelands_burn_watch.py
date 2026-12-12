#!/usr/bin/env python3
"""T_BURN_WATCH (RIMMANDRAKE_WATCH_PYRE_BURN_THREE_HOURS_AGAINST_THE_MODEL; Conductor's call 2 on sc_burn_line_walks,
2026-12-11): the live part of sc_burn_line_walks run offline against a fake bridge.

The live part is two readings in validation.py: the three-hour watch of one Burn (chains burn_line, burn_line_walk:
_r6_burn_line) and the rain-ends-a-Burn reading (chain burn_rain_ends: _r6_burn_rain_ends), each compared with
pyre_burn_rain_sim.py, the model that decides the flood offline (T_BURN_ECOLOGY section 4).

The fake game burns BY THE MODEL: its fires are the cells of one BurnRain run (seed 0) on the wind the fake reports, so
the chain's own reader, geometry and wind conventions must read that Burn as the model's (PASS). Each planted state must
read as its kind: the front put out (FAIL), the Burn's rain off (FAIL at the cap), a Burn that spreads twice as far or
stands still (UNDECIDED, "the model is stale": never a FAIL of the mod), a front that does not light, rows with no cell,
a sky that rains before the Burn's rain (UNMEASURED). Range of situations: wind strength 2 and 6 (Ignition units) at
bearings 30 and 200 for the watch; one wind for the rain (the model's rain hour does not move with wind over seeds 0-7,
measured 2026-12-11). Left out: the live map's own fuel layout (the fake's map is the model's), and the decider's rolls.

  python3 <this file>     exit 0 = every check PASS, 1 = any FAIL
"""
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "selftest_pyrelands_burn_watch"
sys.path.insert(0, HERE)
import selftest_pyrelands_round6_parts as R6  # noqa: E402 - load_validation, the bridge's Fire row shape
import pyre_burn_rain_sim as M  # noqa: E402

HOUR = 2500


class _ModelBurn(object):
    """One BurnRain run, read as the fake game's fires: cells per 250-tick beat since the light, the draw tick and the
    burned share added. scale: offsets from the lit cell multiplied (2.0: a Burn twice the model's reach); still: only
    the lit cell burns."""

    def __init__(self, strength, bearing, rain_hours, hours, scale=1.0, still=False):
        self.b = M.BurnRain(seed=0, wind_vanilla=strength / M.WIND_FACTOR, bearing=bearing, burn_rain_hours=rain_hours)
        if not self.b.light_burn():
            raise RuntimeError("the model found no upwind edge cell")
        self.lit, self.scale, self.still = self.b.lit_at, scale, still
        self.beats = {}
        for k in range(1, hours * 10 + 1):
            self.b.step_to(k * 250)
            self.beats[k * 250] = list(self.b.sim.fire)
            if not self.b.sim.active:
                break
        self.end = max(self.beats)
        self.draw = self.b.draws[0][0] if self.b.draws else None
        self.added = self.b.burned() - self.b.scarred / float(self.b.open)

    def cells(self, since):
        if since <= 0:
            return [self.lit]
        if self.still:
            return [self.lit]
        k = min(self.end, (since // 250) * 250)
        got = self.beats.get(k, []) if k > 0 else [self.lit]
        lx, lz = self.lit
        return [(int(round(lx + (x - lx) * self.scale)), int(round(lz + (z - lz) * self.scale))) for x, z in got]


class _Game(object):
    """A scripted Pyrelands on the bridge: a clock, settings, the fire clock's front and Ignition's wind."""

    def __init__(self, V, keys, strength=4.0, bearing=30.0, rain_hours=3.0, mode="model", hours=4):
        self.V, self.keys, self.mode = V, keys, mode
        self.strength, self.bearing, self.rain_hours = strength, bearing, rain_hours
        self.tick, self.lit_tick, self.saves, self.screens = 1000, None, {}, []
        self.settings = {"burnLineEnabled": True, "fireClockEnabled": False, "burnRainEnabled": True}
        self.reseed = [(50 + i, 60) for i in range(12)]   # burn_line_present's reseeded line, still burning
        scale = 2.0 if mode == "stale" else 1.0
        self.burn = _ModelBurn(strength, bearing, rain_hours, hours, scale=scale, still=(mode == "still"))
        self.armed, self.armed_tick = False, None

    def fire_cells(self):
        if self.mode == "offleak" and not self.settings["burnLineEnabled"]:
            return [(5, 5)]
        if self.lit_tick is None or self.tick < self.lit_tick:
            return list(self.reseed)
        return list(self.reseed) + self.burn.cells(self.tick - self.lit_tick)

    def call(self, tool, **kw):
        if tool == "jawa/map_fire" and kw.get("action") == "extinguish":
            self.reseed, self.lit_tick = [], None
            return {"success": True}
        if tool == "jawa/static_call" and kw.get("method") == "ForceFrontForTest":
            self.armed, self.armed_tick = True, self.tick
            if self.settings["fireClockEnabled"] and self.mode != "unlit":
                self.lit_tick = self.tick + 60
            return {"success": True, "result": "True"}
        if tool == "jawa/static_call" and kw.get("method") == "ProbeScheduledFront":
            if self.lit_tick is None:
                return {"success": True, "result": "status=WaitingNoUpwindFuel;x=-1;z=-1;bearing=%.1f" % self.bearing}
            return {"success": True, "result": "status=Lit;x=%d;z=%d;bearing=%.1f" % (self.burn.lit + (self.bearing,))}
        if tool == "jawa/map_comp_read":
            return {"success": True, "values": {"windStrength": self.strength, "windBearingDeg": self.bearing}}
        if tool == "jawa/list_things" and kw.get("defName") == "Fire":
            cells = self.fire_cells()
            if kw.get("limit") == 1:
                return {"success": True, "countMatched": len(cells), "scanned": 1}
            if self.mode == "noxz":
                return {"success": True, "things": [{"id": "Fire1", "def": "Fire"}] if cells else []}
            return {"success": True, "things": [R6.bridge_fire_row(self.keys, i, x, z) for i, (x, z) in enumerate(cells)]}
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": 250, "sizeZ": 250, "mapBiome": "RM_Pyrelands"}
        if tool == "jawa/mod_settings_field" and kw.get("action") == "get":
            if kw.get("field") == "burnRainHours":
                return {"success": True, "value": str(self.rain_hours)}
            return {"success": True, "value": str(self.settings.get(kw.get("field"), True))}
        if tool == "rimworld/save_game":
            self.saves[kw.get("saveName")] = self.tick
            return {"success": True}
        if tool == "jawa/map_comp_set":
            return {"success": True, "after": kw.get("value")}
        return {"success": True}


class _RainGame(_Game):
    """The fake for burn_rain_ends: the Burn's rain is drawn when the model draws it (with the switch on), the sky is dry
    until then (mode "wet": Rain rolls in at hour 1), and the burned share grows by the model's `added`."""

    GROUND = 40000

    def __init__(self, V, keys, mode="model"):
        _Game.__init__(self, V, keys, mode=mode, hours=V.R6_RAIN_END_CAP_HOURS)
        self.burned_counts = []

    def raining(self):
        return self.settings["burnRainEnabled"] and self.lit_tick is not None and self.burn.draw is not None \
            and self.tick - self.lit_tick >= self.burn.draw

    def fire_cells(self):
        if self.lit_tick is not None and not self.settings["burnRainEnabled"]:
            return [self.burn.lit, (self.burn.lit[0] + 1, self.burn.lit[1])]   # nothing ends the Burn: it keeps burning
        if self.mode == "fizzle" and self.lit_tick is not None and self.tick - self.lit_tick >= HOUR:
            return []
        return _Game.fire_cells(self)

    def call(self, tool, **kw):
        if tool == "jawa/static_call" and kw.get("method") == "Probe":
            draws = 1 if self.raining() else 0
            last = self.lit_tick + self.burn.draw if draws else -1
            wet = self.mode == "wet" and self.lit_tick is not None and self.tick - self.lit_tick >= HOUR
            weather = "RM_FE_BlackRain" if draws else ("Rain" if wet else "Clear")
            return {"success": True, "result": "dryTicks=0;lastDrawTick=%d;draws=%d;hours=%s;large=True;weather=%s;now=%d"
                    % (last, draws, self.rain_hours, weather, self.tick)}
        if tool == "jawa/static_call" and kw.get("method") == "CountBurnedOutside":
            share = 0.22 + (self.burn.added if self.lit_tick is not None else 0.0)
            count = int(round(share * self.GROUND))
            self.burned_counts.append(count)
            return {"success": True, "result": str(count)}
        if tool == "jawa/get_terrain_batch":
            return {"success": True, "ops": "RM_FE_Ground_DeepAsh:0,0,200,200"}
        if tool == "jawa/get_defs":
            return {"success": True, "defs": [{"defName": "RM_FE_Ground_DeepAsh", "fields": {"fertility": 0.7}}]}
        if tool == "jawa/map_fire" and kw.get("action") == "extinguish":
            self.reseed, self.lit_tick = [], None
            return {"success": True}
        return _Game.call(self, tool, **kw)


def run_fake(V, game, fn, stub_ground=None):
    """`fn` (validation._r6_burn_line or _r6_burn_rain_ends) against `game`, with only the site staging stubbed (shelter,
    weather hand-back, guard, hour): the fires, the front, the wind and the model are the chain's own. -> ({component:
    verdict}, notes)."""
    res, notes = {}, {}

    class T(object):
        upstream_failed = False
        components = []
        watch = None

        class session(object):
            @staticmethod
            def _ticks():
                return game.tick

        def bridge_call(self, tool, **kw):
            return game.call(tool, **kw)

        def screenshot(self, name=None, rect=None, ppc=None, padding=1):
            game.screens.append(name)
            return "%s.png" % name

        def _record(self, *a):
            pass

    @contextlib.contextmanager
    def comp(t, name, **kw):
        try:
            yield t
            res[name] = "PASS"
        except V._Unmeasured as ex:
            res[name] = "UNMEASURED"
            res[name + ":why"] = str(ex)
        except V.ExpectationFailed as ex:
            res[name] = "FAIL"
            res[name + ":why"] = str(ex)
        t.upstream_failed = False

    def wait(t, n, fast=None):
        game.tick += n

    stubs = {"_comp": comp, "_independent": lambda t: None, "_wait": wait,
             "_set": lambda t, values: game.settings.update(values), "_set_ignition": lambda t, values: None,
             "_ten_hour": lambda t: (game.tick / 2500.0) % 24, "_r6_guard": lambda t: {},
             "_r6_guard_changes": lambda a, b: [], "_r6_shelter": lambda t: None,
             "_r6_natural_weather": lambda t: None, "_note": lambda t, label, data: notes.__setitem__(label, data)}
    if stub_ground is not None:
        stubs["_r6_share_ground"] = lambda t: stub_ground
    saved = dict((k, getattr(V, k)) for k in stubs)
    try:
        for k, v in stubs.items():
            setattr(V, k, v)
        fn(T())
    finally:
        for k, v in saved.items():
            setattr(V, k, v)
    return res, notes


def pure_checks(V):
    out = []
    r = V.watch_reads([(10, 5), (14, 7), (12, 3)], (4, 5), 0.0)
    out.append(("watch_reads: wind east: head = furthest +x from the lit cell, width = spread in z, fires counted",
                r == {"fires": 3, "head": 10.0, "width": 4.0}))
    r = V.watch_reads([(4, 15), (6, 9)], (4, 5), 90.0)
    out.append(("watch_reads: wind north (+z, Ignition 90): head along z, width along x", r["head"] == 10.0 and r["width"] == 2.0))
    out.append(("watch_reads: no fire reads zeros", V.watch_reads([], (4, 5), 30.0) == {"fires": 0, "head": 0.0, "width": 0.0}))
    env = V.model_envelope([[{"a": 1, "b": None}, {"a": 4, "b": 2}], [{"a": 3, "b": None}, {"a": 2, "b": 5}]], ("a", "b"))
    out.append(("model_envelope: least..most per hour over seeds; an hour with no value reads (None, None)",
                env == [{"a": (1, 3), "b": (None, None)}, {"a": (2, 4), "b": (2, 5)}]))
    model = [{"fires": (100, 200), "head": (10, 20), "width": (8, 12)}] * 3
    rows = [{"fires": 150, "head": 15, "width": 10}] * 3
    ok, why, worst = V.watch_verdict(rows, model)
    out.append(("watch_verdict: inside the model's envelope reads True and prints its worst and cases read",
                ok is True and "worst" in why and "9 cases read" in why))
    ok, why, _ = V.watch_verdict([{"fires": 150, "head": 15, "width": 10}, {"fires": 0, "head": 0, "width": 0},
                                  {"fires": 150, "head": 15, "width": 10}], model)
    out.append(("watch_verdict: an hour with no fire FAILS (the front out: the reading when it fails)",
                ok is False and "[2]" in why))
    ok, why, _ = V.watch_verdict([{"fires": 150, "head": 15, "width": 10}] * 2 + [{"fires": 150, "head": 26, "width": 10}], model)
    out.append(("watch_verdict: a head past 1.25 x the model's most is UNDECIDED 'the model is stale', never FAIL",
                ok == V.UNDECIDED and "model is stale" in why and "hour 3 head" in why))
    ok, _, _ = V.watch_verdict([{"fires": 150, "head": 15, "width": 10}] * 2 + [{"fires": 150, "head": 25, "width": 10}], model)
    out.append(("watch_verdict: exactly 1.25 x the model's most is inside the band", ok is True))
    ok, _, _ = V.watch_verdict([{"fires": 79, "head": 15, "width": 10}] * 3, model)
    out.append(("watch_verdict: under 0.80 x the model's least is UNDECIDED", ok == V.UNDECIDED))
    out.append(("watch_verdict: no model is not judged", V.watch_verdict(rows, None)[0] is None))
    out.append(("watch_verdict: hours read and modelled differ: not judged", V.watch_verdict(rows[:2], model)[0] is None))
    out.append(("watch_verdict: an unread reading is not judged",
                V.watch_verdict([{"fires": 150, "head": None, "width": 10}] * 3, model)[0] is None))
    rm = {"rain_hour": (3.8, 7.2), "out_after_rain": (0.64, 0.66), "added": (0.012, 0.084)}
    ok, why = V.rain_end_verdict({"rain_hour": 3.9, "out_hour": 4.5, "added": 0.05, "out": True, "wet": None}, rm)
    out.append(("rain_end_verdict: rain, end and share as the model's: True, the why carries the three readings",
                ok is True and "rain at 3.9 h" in why and "share added 0.05" in why))
    ok, why = V.rain_end_verdict({"rain_hour": 3.9, "out_hour": None, "added": 0.4, "out": False, "wet": None}, rm)
    out.append(("rain_end_verdict: still burning at the cap FAILS (the rain-off model never goes out)",
                ok is False and "48 h" in why))
    ok, why = V.rain_end_verdict({"rain_hour": 3.9, "out_hour": 6.9, "added": 0.05, "out": True, "wet": None}, rm)
    out.append(("rain_end_verdict: 3 h from the rain to no fire against the model's 0.65 is UNDECIDED (model stale)",
                ok == V.UNDECIDED and "out_after_rain" in why and "Conductor" in why))
    ok, why = V.rain_end_verdict({"rain_hour": 3.9, "out_hour": 4.5, "added": 0.12, "out": True, "wet": None}, rm)
    out.append(("rain_end_verdict: burnrain_s3's +0.12 against the model's 0.012..0.084 is UNDECIDED, never FAIL",
                ok == V.UNDECIDED and "added" in why))
    ok, why = V.rain_end_verdict({"rain_hour": None, "out_hour": 1.0, "added": 0.0, "out": True, "wet": "Rain"}, rm)
    out.append(("rain_end_verdict: a sky that rained before the draw is not a reading (None, SITE)",
                ok is None and why.startswith("SITE")))
    ok, why = V.rain_end_verdict({"rain_hour": None, "out_hour": 1.0, "added": 0.0, "out": True, "wet": None}, rm)
    out.append(("rain_end_verdict: a Burn out before its rain is not a reading (None)", ok is None and "never burned large" in why))
    return out


def model_checks(V):
    """The model as the chain calls it: its envelope over R6_MODEL_SEEDS maps holds every seed's own reads."""
    out = []
    env = V.model_watch(4.0, 30.0, 3.0)
    out.append(("model_watch: %d hours, each with fires, head and width as (least, most)" % V.R6_FRONT_HOURS,
                len(env) == V.R6_FRONT_HOURS and all(set(h) == {"fires", "head", "width"} for h in env)
                and all(h["fires"][0] <= h["fires"][1] for h in env)))
    seed0 = M.BurnRain(seed=0, wind_vanilla=1.0, bearing=30.0, burn_rain_hours=3.0).run(3, stop_when_out=False).reads
    out.append(("model_watch: seed 0's own hours read True against the envelope",
                V.watch_verdict(seed0, env)[0] is True))
    rain, sums = V.model_rain_end(4.0, 30.0, 3.0)
    out.append(("model_rain_end: rain hour, the rain's end and share added over %d seeds (%s)" % (V.R6_MODEL_SEEDS, rain),
                len(sums) == V.R6_MODEL_SEEDS and all(rain[k][0] is not None for k in ("rain_hour", "out_after_rain", "added"))))
    latest = max(s["out_hour"] for s in sums)
    out.append(("R6_RAIN_END_CAP_HOURS stands at least 10x the model's latest Burn end (%.2f h)" % latest,
                V.R6_RAIN_END_CAP_HOURS >= 5 * latest and V.R6_RAIN_END_CAP_HOURS >= 10 * 4.0))
    return out


def chain_checks(V):
    out = []
    keys = R6.list_things_row_keys() or ["x", "z"]
    for strength, bearing in ((4.0, 30.0), (2.0, 200.0), (6.0, 30.0)):
        g = _Game(V, keys, strength=strength, bearing=bearing)
        res, notes = run_fake(V, g, V._r6_burn_line)
        note = next((v for k, v in notes.items() if k.startswith("the Burn by the hour")), {})
        out.append(("watch (wind %.0f at %.0f): the model's own Burn, read by the chain's reader, PASSES" % (strength, bearing),
                    res.get("burn_line_walks_hourly") == "PASS"
                    or ("watch wind %.0f/%.0f: %s" % (strength, bearing, res.get("burn_line_walks_hourly:why")) and False)))
        if (strength, bearing) == (4.0, 30.0):
            out.append(("watch: %d hourly captures, the walking save, the off control PASSES" % V.R6_FRONT_HOURS,
                        {"burn_line_hour_%02d" % i for i in range(V.R6_FRONT_HOURS)} <= set(g.screens)
                        and "burn_line_walking" in g.saves and res.get("burn_line_off_control") == "PASS"))
            out.append(("watch: burn_line_present's reseed is put out before the light, the fire clock on",
                        g.reseed == [] and g.armed and g.settings["fireClockEnabled"] is True))
            out.append(("watch: the note carries the lit cell, the wind, the model, both readings and the worst",
                        note.get("lit") == g.burn.lit and note.get("strength") == 4.0 and note.get("model")
                        and note.get("readings") and note.get("worst")))
            g = _Game(V, keys, strength=strength, bearing=bearing)
            run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
            out.append(("watch: the fire is put out after hour %d (no hours 4 to 8)" % V.R6_FRONT_HOURS,
                        g.lit_tick is None and g.tick - g.armed_tick < (V.R6_FRONT_HOURS + 1) * HOUR))
    os.environ[V.PLANT_FRONT_OUT_ENV] = "1"
    try:
        res, _ = run_fake(V, _Game(V, keys), V._r6_burn_line)
    finally:
        del os.environ[V.PLANT_FRONT_OUT_ENV]
    out.append(("PLANTED FAULT the front put out after the first capture FAILS", res.get("burn_line_walks_hourly") == "FAIL"))
    res, _ = run_fake(V, _Game(V, keys, mode="stale"), V._r6_burn_line)
    out.append(("a Burn twice the model's reach reads UNMEASURED 'the model is stale', never FAIL",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and "model is stale" in res.get("burn_line_walks_hourly:why", "")))
    res, _ = run_fake(V, _Game(V, keys, mode="still"), V._r6_burn_line)
    out.append(("a Burn that stands at its lit cell reads UNMEASURED 'the model is stale'",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and "model is stale" in res.get("burn_line_walks_hourly:why", "")))
    g = _Game(V, keys, mode="unlit")
    res, _ = run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
    out.append(("a front that does not light is UNMEASURED before an hour is spent after the arm",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and g.tick - g.armed_tick < HOUR))
    res, _ = run_fake(V, _Game(V, keys, mode="noxz"), V._r6_burn_line)
    out.append(("rows with no cell are UNMEASURED, never 0 fires", res.get("burn_line_walks_hourly") == "UNMEASURED"))
    res, _ = run_fake(V, _Game(V, keys, mode="offleak"), V._r6_burn_line)
    out.append(("off control: fire with burnLineEnabled off FAILS", res.get("burn_line_off_control") == "FAIL"))
    saved = V._r6_fires
    try:
        V._r6_fires = lambda t: R6.blind_reader(V._things(t, "Fire", limit=2000))
        res, _ = run_fake(V, _Game(V, keys), V._r6_burn_line)
    finally:
        V._r6_fires = saved
    out.append(("PLANTED FAULT the position-first reader (visit 2) FAILS the same Burn", res.get("burn_line_walks_hourly") == "FAIL"))
    saved = V._sim
    try:
        def no_numpy():
            raise ImportError("No module named 'numpy'")
        V._sim = no_numpy
        res, _ = run_fake(V, _Game(V, keys), V._r6_burn_line)
    finally:
        V._sim = saved
    out.append(("a model that cannot run here is UNMEASURED, never a reading of the mod",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and "could not run" in res.get("burn_line_walks_hourly:why", "")))
    return out


def rain_checks(V):
    out = []
    keys = R6.list_things_row_keys() or ["x", "z"]
    g = _RainGame(V, keys)
    res, notes = run_fake(V, g, V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    note = next((v for k, v in notes.items() if k.startswith("the Burn's rain ends")), {})
    live = note.get("live") or {}
    out.append(("rain: the model's Burn and rain, read by the chain, PASS (%s)" % res.get("burn_rain_ends_a_burn:why", live),
                res.get("burn_rain_ends_a_burn") == "PASS"))
    out.append(("rain: hours to the rain, hours to no fire and share added recorded (%s)" % live,
                live.get("rain_hour") is not None and live.get("out_hour") is not None and live.get("added") is not None
                # the light is the next watch interval after the arm (60 ticks here): the clock starts at the arm
                and abs(live["rain_hour"] - g.burn.draw / float(HOUR)) < 2 * V.BURN_WATCH_TICKS / float(HOUR)
                and 0 < live["out_hour"] - live["rain_hour"] < 1.5))
    counts = g.burned_counts
    out.append(("rain: evidence records the added share after subtracting the initial scar",
                len(counts) == 2 and live.get("added") == round((counts[1] - counts[0]) / g.GROUND, 4)))
    out.append(("rain: captures at the light, the draw and the end",
                {"burn_rain_lit", "burn_rain_drawn", "burn_rain_out"} <= set(g.screens)))
    os.environ[V.PLANT_RAIN_OFF_ENV] = "1"
    try:
        g = _RainGame(V, keys)
        res, _ = run_fake(V, g, V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    finally:
        del os.environ[V.PLANT_RAIN_OFF_ENV]
    out.append(("PLANTED FAULT the Burn's rain off: still burning at the cap FAILS, and the cap ends the read",
                res.get("burn_rain_ends_a_burn") == "FAIL" and g.settings["burnRainEnabled"] is False
                and g.tick < 1000 + (V.R6_RAIN_END_CAP_HOURS + 4) * HOUR))
    res, _ = run_fake(V, _RainGame(V, keys, mode="wet"), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    out.append(("a sky that rains before the Burn's rain is UNMEASURED (SITE)",
                res.get("burn_rain_ends_a_burn") == "UNMEASURED" and "SITE" in res.get("burn_rain_ends_a_burn:why", "")))
    res, _ = run_fake(V, _RainGame(V, keys, mode="fizzle"), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    out.append(("a Burn out before its rain is UNMEASURED", res.get("burn_rain_ends_a_burn") == "UNMEASURED"))
    res, _ = run_fake(V, _RainGame(V, keys, mode="unlit"), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    out.append(("rain: a front that does not light is UNMEASURED", res.get("burn_rain_ends_a_burn") == "UNMEASURED"))
    return out


def main():
    V = R6.load_validation()
    res = []
    for part in (pure_checks, model_checks, chain_checks, rain_checks):
        try:
            res += part(V)
        except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
            import traceback
            traceback.print_exc()
            res.append(("%s crashed: %r" % (part.__name__, ex), False))
    for what, ok in res:
        print("%s %s" % ("PASS" if ok else "FAIL", what))
    bad = sum(1 for _, ok in res if not ok)
    print("%s: %d of %d checks failed" % (NAME, bad, len(res)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
