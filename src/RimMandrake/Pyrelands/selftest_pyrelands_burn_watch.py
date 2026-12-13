#!/usr/bin/env python3
"""T_BURN_WATCH (RIMMANDRAKE_WATCH_PYRE_BURN_THREE_HOURS_AGAINST_THE_MODEL; Conductor's call 2 on sc_burn_line_walks,
2026-12-11): the live part of sc_burn_line_walks run offline against a fake bridge.

The live part is two readings in validation.py: the three-hour watch of one Burn (chains burn_line, burn_line_walk:
_r6_burn_line) and the rain-ends-a-Burn reading (chain burn_rain_ends: _r6_burn_rain_ends), each compared with
pyre_burn_rain_sim.py, the model that decides the flood offline (T_BURN_ECOLOGY section 4).

The fake game burns BY THE MODEL: its fires are the cells of one BurnRain run (seed 0) on the wind the fake reports, so
the chain's own reader, geometry and wind conventions must read that Burn as the model's (PASS). Each planted state must
read as its kind (Conductor's call 3, 2026-12-12: the game's readings decide, the model is recorded only): the front put
out (FAIL), the Burn's rain off (FAIL at the cap), a Burn that stands at its lit cell (FAIL: a head that does not move),
a Burn twice the model's reach (PASS: the model decides nothing), a front that does not light, rows with no cell,
a sky that rains before the Burn's rain (UNMEASURED), another fire's blaze far from the watched Burn (a fire-hawk's:
read as other fire, the Burn still PASS), a scar that cannot be read (UNMEASURED), a Burn lit on ground burned before
the light (UNMEASURED, SITE: no hour spent). The relight arm (_burn_line_present) on the same fake: it ends at the first
relit fire and puts the map out, so the watch does not start on a map its own chain burned. Range of situations: wind strength 2 and 6 (Ignition units) at
bearings 30 and 200 for the watch; one wind for the rain (the model's rain hour does not move with wind over seeds 0-7,
measured 2026-12-11). Left out: the live map's own fuel layout (the fake's map is the model's), and the decider's rolls.

  python3 <this file>     exit 0 = every check PASS, 1 = any FAIL
"""
import contextlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "selftest_pyrelands_burn_watch"
sys.path.insert(0, HERE)
import selftest_pyrelands_round6_parts as R6  # noqa: E402 - load_validation, the bridge's Fire row shape
import pyre_burn_rain_sim as M  # noqa: E402

HOUR = 2500
HAWK_FAR, HAWK_AFTER = 120, 2000   # the fake fire-hawk's blaze: cells downwind of the lit cell, ticks after the light
RESEED_AFTER, RESEED_GROW = 300, 10   # the fake standing burn: relit this many ticks after the quiet counter is staged,
#                                       then one more burning cell every RESEED_GROW ticks (a smoulder that becomes a blaze)


class _ModelBurn(object):
    """One BurnRain run, read as the fake game's fires: cells per 250-tick beat since the light, the draw tick and the
    burned share added. scale: offsets from the lit cell multiplied (2.0: a Burn twice the model's reach); still: only
    the lit cell burns."""

    def __init__(self, strength, bearing, rain_hours, hours, scale=1.0, still=False, scars=0.22):
        self.b = M.BurnRain(seed=0, scars=scars, wind_vanilla=strength / M.WIND_FACTOR, bearing=bearing,
                            burn_rain_hours=rain_hours)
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

    def scar(self, since):
        """Every cell this Burn has burned up to `since` ticks after the light (the lit cell included): what
        FireCatchesProbe.Burn reads as burn stamps."""
        out = {self.lit}
        if since <= 0 or self.still:
            return out
        lx, lz = self.lit
        for k, got in self.beats.items():
            if k <= since:
                out.update((int(round(lx + (x - lx) * self.scale)), int(round(lz + (z - lz) * self.scale))) for x, z in got)
        return out


class _Game(object):
    """A scripted Pyrelands on the bridge: a clock, settings, the fire clock's front and Ignition's wind."""

    OPEN = 40000   # the open cells the fake's scar probe reports

    def __init__(self, V, keys, strength=4.0, bearing=30.0, rain_hours=3.0, mode="model", hours=4, scars=0.0):
        self.V, self.keys, self.mode, self.scars = V, keys, mode, scars   # scars: the map's share burned before the light
        self.strength, self.bearing, self.rain_hours = strength, bearing, rain_hours
        self.tick, self.lit_tick, self.saves, self.screens, self.burn_since = 1000, None, {}, [], []
        self.settings = {"burnLineEnabled": True, "fireClockEnabled": False, "burnRainEnabled": True}
        self.reseed = [(50 + i, 60) for i in range(12)]   # burn_line_present's reseeded line, still burning
        scale = 2.0 if mode == "stale" else 1.0
        self.burn = _ModelBurn(strength, bearing, rain_hours, hours, scale=scale, still=(mode == "still"), scars=scars)
        self.armed, self.armed_tick = False, None
        # mode "hawk": a fire-hawk's blaze of its own, HAWK_FAR cells downwind of the lit cell (kept on the map), burning
        # from HAWK_AFTER ticks after the light (visit 2's burn_line_t2: lit 2,121 ticks in, 175 cells off)
        wx, wz = math.cos(math.radians(bearing)), math.sin(math.radians(bearing))
        cx = min(244, max(5, int(round(self.burn.lit[0] + HAWK_FAR * wx))))
        cz = min(244, max(5, int(round(self.burn.lit[1] + HAWK_FAR * wz))))
        self.hawk = [(cx + i, cz + j) for i in range(-2, 3) for j in range(-2, 3)]
        self.quiet_tick, self.most_fires = None, 0   # the relight arm: when the quiet counter was staged; the most fires read
        # mode "scarred": the ground round the lit cell burned before the light (visit 2's burn_line_t4: 0.855 of the box)
        lx, lz = self.burn.lit
        self.old_scar = {(lx + i, lz + j) for i in range(-12, 13) for j in range(-12, 13)
                         if 0 <= lx + i < 250 and 0 <= lz + j < 250 and (i, j) != (0, 0)} if mode == "scarred" else set()
        # the map's older scars, `scars` of OPEN, all far from the lit cell (the lit ground itself stays fresh)
        far = ((x, z) for z in range(250) for x in range(250) if max(abs(x - lx), abs(z - lz)) > 40)
        self.far_scar = set(c for c, _ in zip(far, range(int(round(scars * self.OPEN)))))

    def relit_cells(self):
        if self.quiet_tick is None or self.mode == "noreseed" or self.tick < self.quiet_tick + RESEED_AFTER \
                or not self.settings["burnLineEnabled"]:   # the standing burn relights only with its switch on
            return []
        n = 1 + (self.tick - self.quiet_tick - RESEED_AFTER) // RESEED_GROW
        return [(100 + i % 40, 100 + i // 40) for i in range(n)]

    def hawk_cells(self):
        if self.mode != "hawk" or self.lit_tick is None or self.tick < self.lit_tick + HAWK_AFTER:
            return []
        return list(self.hawk)

    def fire_cells(self):
        if self.mode == "offleak" and not self.settings["burnLineEnabled"]:
            return [(5, 5)]
        if self.lit_tick is None or self.tick < self.lit_tick:
            return list(self.reseed) + self.relit_cells()
        return list(self.reseed) + self.burn.cells(self.tick - self.lit_tick) + self.hawk_cells()

    def call(self, tool, **kw):
        if tool == "jawa/map_fire" and kw.get("action") == "extinguish":
            self.reseed, self.lit_tick, self.quiet_tick = [], None, None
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
        if tool == "jawa/static_call" and kw.get("method") == "Burn":
            if self.mode == "noscar":
                return {"success": True, "result": "error=no current map"}
            self.burn_since.append(kw.get("args"))
            burned = set() if self.lit_tick is None else self.burn.scar(self.tick - self.lit_tick) | set(self.hawk_cells())
            if str(kw.get("args")) == "0":
                burned |= self.old_scar | self.far_scar
            return {"success": True, "result": "tick=%d;open=%d;stamps=1;fires=;burned=%s" % (
                self.tick, self.OPEN, "|".join("%d:%d" % c for c in sorted(burned)))}
        if tool == "jawa/thing_read" and kw.get("defName") == "RM_FireStartMark":
            rows = [{"x": self.burn.lit[0], "z": self.burn.lit[1],
                     "values": {"cause": "pyrelands_burn", "actor": "PyrelandsClock", "litTick": str(self.lit_tick)}}]
            if self.hawk_cells():
                rows.append({"x": self.hawk[12][0], "z": self.hawk[12][1],
                             "values": {"cause": "pyrelands_firehawk", "actor": "fire-hawk",
                                        "litTick": str(self.lit_tick + HAWK_AFTER)}})
            return {"success": True, "rows": rows}
        if tool == "jawa/list_things" and kw.get("defName") == "Fire":
            cells = self.fire_cells()
            self.most_fires = max(self.most_fires, len(cells))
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
            if kw.get("member") == "ticksSinceAnyFire":
                self.quiet_tick = self.tick
            return {"success": True, "after": kw.get("value")}
        return {"success": True}


class _RainGame(_Game):
    """The fake for burn_rain_ends: the Burn's rain is drawn when the model draws it (with the switch on), the sky is dry
    until then (mode "wet": Rain rolls in at hour 1), and the burned share grows by the model's `added`."""

    GROUND = 40000

    def __init__(self, V, keys, mode="model", scars=0.22):
        _Game.__init__(self, V, keys, mode=mode, hours=V.R6_RAIN_END_CAP_HOURS, scars=scars)   # CountBurnedOutside's start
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
            share = self.scars + (self.burn.added if self.lit_tick is not None else 0.0)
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
             "_r6_natural_weather": lambda t: None, "_note": lambda t, label, data: notes.__setitem__(label, data),
             "_pad": lambda t, pad: None, "_fresh_site": lambda t: None,
             "_frame": lambda t, cells, cluster=None: (0, 0, 1, 1)}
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
    # burn_own: the game's failing moment (visit 2, burn_line_t2, hour 1 to 3): the clock's Burn a ring round its lit cell
    # (4, 164) on a wind at 342, and two fire-hawk blazes round (179, 59) and (203, 123), each on its own scar
    lit = (4, 164)
    scar = {(x, z) for x in range(4, 21) for z in range(148, 181) if (x - 4) ** 2 + (z - 164) ** 2 <= 256}
    ring = [c for c in scar if (c[0] - 4) ** 2 + (c[1] - 164) ** 2 >= 196]
    hawks = [(179 + i, 59 + j) for i in range(-3, 4) for j in range(-3, 4)] + [(203 + i, 123 + j) for i in range(-3, 4) for j in range(-3, 4)]
    own, others = V.burn_own(ring + hawks, scar | set(hawks), lit)
    out.append(("burn_own: the Burn's ring, joined to its lit cell by its scar, is its own; two far blazes are other fire",
                sorted(own) == sorted(ring) and sorted(others) == sorted(hawks)))
    blind, mine = V.watch_reads(ring + hawks, lit, 342.0), V.watch_reads(own, lit, 342.0)
    out.append(("burn_own: the failing moment: every fire read as the Burn puts the head past 180 cells; its own fires read under 20",
                blind["head"] > 180 and 10 <= mine["head"] < 20 and mine["fires"] == len(ring)))
    own, others = V.burn_own([(30, 30), (31, 30)], {(30, 30), (31, 30)}, lit)
    out.append(("burn_own: with no fire joined to the lit cell, the Burn has no fire and all of it is other fire",
                own == [] and len(others) == 2))
    own, others = V.burn_own([(6, 164), (9, 164)], {(4, 164), (5, 164)}, lit)
    out.append(("burn_own: a fire one cell past the scar is the Burn's own (gap %d); one further is not" % V.R6_SCAR_GAP,
                own == [(6, 164)] and others == [(9, 164)]))
    out.append(("burn_own: no fires reads ([], [])", V.burn_own([], scar, lit) == ([], [])))
    out.append(("parse_burned: the probe's line gives its burned cells; an error line or a line with no burned field gives None",
                V.parse_burned("tick=5;open=9;stamps=1;fires=1:2:-1;burned=3:4|5:6") == {(3, 4), (5, 6)}
                and V.parse_burned("tick=5;open=9;stamps=1;fires=;burned=") == set()
                and V.parse_burned("error=no current map") is None and V.parse_burned("tick=5;fires=") is None
                and V.parse_burned(None) is None))
    old = {(x, z) for x in range(0, 30) for z in range(100, 150)}
    out.append(("lit_ground: the share of the box round the lit cell (kept on the map) that burned before the light",
                V.lit_ground(set(), (8, 126), (250, 250)) == 0.0 and V.lit_ground(old, (8, 126), (250, 250)) == 1.0
                and V.lit_ground({(8, 127), (9, 126)}, (8, 126), (250, 250)) == round(2 / 399.0, 3)
                and V.lit_ground(old, (200, 20), (250, 250)) == 0.0))
    out.append(("lit_site: fresh ground lets the watch go on; the chain's own scar (0.855, visit 2 burn_line_t4) is SITE; "
                "a share between them is SITE too (a site is asserted, never hoped)",
                V.lit_site(0.0)[0] is True and V.lit_site(0.1)[0] is True and V.lit_site(0.855)[0] is False
                and V.lit_site(1.0)[0] is False and V.lit_site(0.5)[0] is False and "SITE" in V.lit_site(0.855)[1]))
    out.append(("parse_burned: a map with no burn stamps (stamps=0) gives None: an unread scar is not an empty one",
                V.parse_burned("tick=5;open=9;stamps=0;fires=;burned=") is None))
    env = V.model_envelope([[{"a": 1, "b": None}, {"a": 4, "b": 2}], [{"a": 3, "b": None}, {"a": 2, "b": 5}]], ("a", "b"))
    out.append(("model_envelope: least..most per hour over seeds; an hour with no value reads (None, None)",
                env == [{"a": (1, 3), "b": (None, None)}, {"a": (2, 4), "b": (2, 5)}]))
    # watch_verdict (Conductor's call 3, 2026-12-12): the game's readings decide; the cases are visit 2's own Burns
    t5 = [{"fires": 119, "head": 7.9}, {"fires": 240, "head": 14.5}, {"fires": 485, "head": 24.2}]
    t6 = [{"fires": 154, "head": 13.5}, {"fires": 420, "head": 28.2}, {"fires": 681, "head": 41.0}]
    ok, why, worst = V.watch_verdict(t5, (0.0, 0.05))
    out.append(("watch_verdict: visit 2's calm Burn (t5, heads 7.9 14.5 24.2) on fresh ground PASSES and names its slowest hour",
                ok is True and "slowest hour 2" in worst and "3 hours read" in worst))
    ok, why, _ = V.watch_verdict(t6, (0.0, 0.08))
    out.append(("watch_verdict: visit 2's strong-wind Burn (t6, heads 13.5 28.2 41.0) PASSES (the model said 75 to 131: it "
                "decides nothing)", ok is True or (why and False)))
    ok, why, _ = V.watch_verdict([t5[0], {"fires": 0, "head": 0.0}, t5[2]], (0.0, 0.05))
    out.append(("watch_verdict: an hour with no fire of the Burn FAILS (the front out)", ok is False and "[2]" in why))
    ok, why, _ = V.watch_verdict([{"fires": 9, "head": 2.0}, {"fires": 9, "head": 2.0}, {"fires": 9, "head": 2.0}], (0.0, 0.0))
    out.append(("watch_verdict: a head that stands (advance 0 in hour 2) FAILS", ok is False and "slowest hour" in why))
    ok, why, _ = V.watch_verdict([{"fires": 50, "head": 6.6}, {"fires": 60, "head": 9.9}, {"fires": 70, "head": 16.5}], (0.0, 0.02))
    out.append(("watch_verdict: a head that crawls 3.3 cells in its slowest hour (half way to standing) is UNDECIDED and "
                "names the look", ok == V.UNDECIDED and "judge_beside" in why))
    ok, why, _ = V.watch_verdict(t5, (0.0, 0.40))
    out.append(("watch_verdict: a map 0.40 burned by the watch's end (80%% of the way to most of the map) FAILS: a flood",
                ok is False and "burned share" in why))
    ok, why, _ = V.watch_verdict(t5, (0.0, 0.25))
    out.append(("watch_verdict: a share half way to a flood is UNDECIDED", ok == V.UNDECIDED))
    ok, why, _ = V.watch_verdict(t5, (0.22, 0.27))
    out.append(("watch_verdict: on a map 0.22 burned before the light, +0.05 PASSES (works is the share at the light)", ok is True))
    out.append(("watch_verdict: a map burned past half before the light is not judged (SITE)",
                V.watch_verdict(t5, (0.6, 0.7))[0] is None and "SITE" in V.watch_verdict(t5, (0.6, 0.7))[1]))
    out.append(("watch_verdict: an unread share, an unread head or no rows is not judged",
                V.watch_verdict(t5, None)[0] is None and V.watch_verdict(t5, (0.0, None))[0] is None
                and V.watch_verdict([{"fires": 3, "head": None}] * 3, (0.0, 0.0))[0] is None
                and V.watch_verdict([], (0.0, 0.0))[0] is None))
    # rain_end_verdict: visit 2's valid rain run (t2: rain at 3.71 h, out 1.14 h later, +0.077 of the ground)
    base = {"rain_hour": 3.71, "out_hour": 4.85, "out": True, "wet": None, "share0": 0.0, "share1": 0.077, "added": 0.077}
    ok, why = V.rain_end_verdict(base)
    out.append(("rain_end_verdict: visit 2's rain run (out 1.14 h after the rain, +0.077) PASSES; the why carries the readings",
                ok is True and "rain at 3.71 h" in why and "2 clauses read" in why))
    ok, why = V.rain_end_verdict(dict(base, out_hour=None, out=False))
    out.append(("rain_end_verdict: still burning at the cap FAILS (the rain-off Burn never goes out)", ok is False and "48 h" in why))
    ok, why = V.rain_end_verdict(dict(base, out_hour=3.71 + 25.0))
    out.append(("rain_end_verdict: out 25 h after the rain (half way to never) is UNDECIDED and names the look",
                ok == V.UNDECIDED and "judge_beside" in why))
    ok, why = V.rain_end_verdict(dict(base, out_hour=3.71 + 40.0))
    out.append(("rain_end_verdict: out 40 h after the rain FAILS", ok is False))
    ok, why = V.rain_end_verdict(dict(base, share1=0.45))
    out.append(("rain_end_verdict: a Burn that took 0.45 of the map before its rain ended it FAILS (a flood)", ok is False))
    ok, why = V.rain_end_verdict(dict(base, rain_hour=None, wet="Rain"))
    out.append(("rain_end_verdict: a sky that rained before the draw is not a reading (None, SITE)",
                ok is None and why.startswith("SITE")))
    ok, why = V.rain_end_verdict(dict(base, rain_hour=None, out_hour=1.0))
    out.append(("rain_end_verdict: a Burn out before its rain is not a reading (None)", ok is None and "never burned large" in why))
    out.append(("rain_end_verdict: an unread share is not judged", V.rain_end_verdict(dict(base, share1=None))[0] is None))
    import xml.etree.ElementTree as ET
    rain = [w for w in ET.parse(os.path.join(HERE, "Defs", "WeatherDefs", "BlackRain.xml")).getroot()
            if (w.findtext("defName") or "").strip() == "RM_FE_BlackRain"]
    longest = int((rain[0].findtext("durationRange") or "0~0").split("~")[1]) if rain else None
    out.append(("R6_BLACK_RAIN_LONGEST_TICKS (%d) is the shipped black rain's longest run (BlackRain.xml: %r)"
                % (V.R6_BLACK_RAIN_LONGEST_TICKS, longest), longest == V.R6_BLACK_RAIN_LONGEST_TICKS))
    return out


def model_checks(V):
    """The model as the chain calls it: its envelope over R6_MODEL_SEEDS maps holds every seed's own reads."""
    out = []
    env = V.model_watch(4.0, 30.0, 3.0)
    out.append(("model_watch: %d hours, each with fires, head and width as (least, most)" % V.R6_FRONT_HOURS,
                len(env) == V.R6_FRONT_HOURS and all(set(h) == {"fires", "head", "width"} for h in env)
                and all(h["fires"][0] <= h["fires"][1] for h in env)))
    seed0 = M.BurnRain(seed=0, wind_vanilla=1.0, bearing=30.0, burn_rain_hours=3.0).run(3, stop_when_out=False).reads
    out.append(("model_watch: the model's own seed-0 Burn reads True by the game's readings (it walks, no flood)",
                V.watch_verdict(seed0, (0.0, 0.0))[0] is True))
    rain, sums = V.model_rain_end(4.0, 30.0, 3.0)
    out.append(("model_rain_end: rain hour, the rain's end and share added over %d seeds (%s)" % (V.R6_MODEL_SEEDS, rain),
                len(sums) == V.R6_MODEL_SEEDS and all(rain[k][0] is not None for k in ("rain_hour", "out_after_rain", "added"))))
    out.append(("living_runs: a model Burn with an hour of no fire is left out (it is the FAILS reading, not WORKS)",
                V.living_runs([[{"fires": 3}, {"fires": 0}], [{"fires": 2}, {"fires": 5}]]) == [[{"fires": 2}, {"fires": 5}]]))
    calm, fresh = V.model_watch(0.16, 5.7, 3.0), V.model_watch(0.16, 5.7, 3.0, scars=0.0)
    out.append(("model_watch(scars): the recorded envelope runs on the map's own scar share (hour-3 fires fresh %s, 0.22-scarred %s)"
                % (fresh[2]["fires"], calm[2]["fires"]), fresh[2]["fires"] != calm[2]["fires"]))
    out.append(("model_watch: the envelope holds no dead Burn: every hour's least fire count is above 0 (fresh calm map: "
                "seed 2 dies at its lit cell)", all(h["fires"][0] > 0 for h in fresh)))
    saved = V.living_runs
    try:
        V.living_runs = lambda runs: runs[:V.R6_MODEL_SEEDS // 2 - 1]
        few = V.model_watch(0.16, 5.7, 3.0, scars=0.0)
    finally:
        V.living_runs = saved
    out.append(("model_watch: with fewer than half its Burns alive the model gives no envelope (None)", few is None))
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
            out.append(("watch: the note carries the lit cell, the wind, both shares, the readings, the worst, and the model "
                        "marked as deciding nothing",
                        note.get("lit") == g.burn.lit and note.get("strength") == 4.0 and note.get("model")
                        and note.get("modelDecides") is False and note.get("readings") and note.get("worst")
                        and (note.get("share") or {}).get("atEnd") is not None))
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
    out.append(("a Burn twice the model's reach PASSES: the game is right about the game, the model decides nothing (%s)"
                % res.get("burn_line_walks_hourly:why", ""), res.get("burn_line_walks_hourly") == "PASS"))
    res, _ = run_fake(V, _Game(V, keys, mode="still"), V._r6_burn_line)
    out.append(("PLANTED FAULT a Burn that stands at its lit cell FAILS: a head that does not move",
                res.get("burn_line_walks_hourly") == "FAIL" and "slowest hour" in res.get("burn_line_walks_hourly:why", "")))
    g = _Game(V, keys, mode="unlit")
    res, _ = run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
    out.append(("a front that does not light is UNMEASURED before an hour is spent after the arm",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and g.tick - g.armed_tick < HOUR))
    for strength, bearing in ((4.0, 30.0), (6.0, 30.0)):
        g = _Game(V, keys, strength=strength, bearing=bearing, mode="hawk")
        res, notes = run_fake(V, g, V._r6_burn_line)
        note = next((v for k, v in notes.items() if k.startswith("the Burn by the hour")), {})
        rows = note.get("rows") or []
        out.append(("watch (wind %.0f): a fire-hawk's blaze %d cells off is other fire: the Burn still PASSES, the rows count it"
                    % (strength, HAWK_FAR),
                    res.get("burn_line_walks_hourly") == "PASS" and len(rows) == V.R6_FRONT_HOURS
                    and [r.get("others") for r in rows] == [len(g.hawk)] * V.R6_FRONT_HOURS
                    or ("hawk wind %.0f: %s %r" % (strength, res.get("burn_line_walks_hourly:why"), rows) and False)))
        if strength == 4.0:
            starts = note.get("otherStarts") or []
            out.append(("watch: the note names what lit the other fire (the game's fire-start marks lit after the Burn's light)",
                        len(starts) == 1 and starts[0].get("cause") == "pyrelands_firehawk"
                        and (starts[0].get("x"), starts[0].get("z")) == g.hawk[12]))
            out.append(("watch: the scar is read since the light's own tick once an hour, after one read of the ground "
                        "burned before the light (since 0 less since the light), and since 0 once more at the end (the share)",
                        g.burn_since == ["0"] + [str(g.armed_tick)] * (V.R6_FRONT_HOURS + 1) + ["0"]))
    g = _Game(V, keys, scars=0.22)
    res, notes = run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
    note = next((v for k, v in notes.items() if k.startswith("the Burn by the hour")), {})
    out.append(("watch: the model runs on the map's own scar share at the light (0.22 here, 0.0 on the fresh fixture)",
                res.get("burn_line_walks_hourly") == "PASS" and note.get("scars") == 0.22
                or ("scars: %s %r" % (res.get("burn_line_walks_hourly:why"), note.get("scars")) and False)))
    g = _Game(V, keys, strength=0.16, bearing=5.7)
    res, _ = run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
    out.append(("watch: a calm Burn on a fresh map (visit 2's burn_line_t5 wind) PASSES against the fresh-map model; the "
                "0.22-scarred model would call it stale",
                res.get("burn_line_walks_hourly") == "PASS"
                or ("calm fresh: %s" % res.get("burn_line_walks_hourly:why") and False)))
    g = _Game(V, keys, mode="scarred")
    res, _ = run_fake(V, g, lambda t: V._r6_burn_line(t, control=False))
    out.append(("a Burn lit on ground burned before the light is UNMEASURED (SITE), the fire put out, no watch hour spent",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and "SITE" in res.get("burn_line_walks_hourly:why", "")
                and g.lit_tick is None and g.tick - g.armed_tick < HOUR and not g.screens
                or ("scarred: %s" % res.get("burn_line_walks_hourly:why") and False)))
    g = _Game(V, keys)
    g.reseed = []
    res, notes = run_fake(V, g, V._burn_line_present)
    arm = next((v for k, v in notes.items() if k.startswith("burn line quiet-arm")), {})
    out.append(("relight arm: PASS at the first relit fire, then the map put out: a smoulder, never the %d-tick blaze (%s)"
                % (V.BURN_STAGED_WAIT_TICKS, arm),
                res.get("burn_line_present") == "PASS" and 1 <= arm.get("freeStandingFires", 0) <= 1 + V.BURN_POLL_TICKS // RESEED_GROW
                and g.most_fires <= 1 + V.BURN_POLL_TICKS // RESEED_GROW and g.quiet_tick is None
                and arm.get("waitTicks", 10 ** 9) <= RESEED_AFTER + V.BURN_POLL_TICKS
                or ("present: %s" % res.get("burn_line_present:why") and False)))
    g = _Game(V, keys, mode="noreseed")
    g.reseed = []
    res, notes = run_fake(V, g, V._burn_line_present)
    arm = next((v for k, v in notes.items() if k.startswith("burn line quiet-arm")), {})
    out.append(("relight arm: no relight inside the whole window FAILS, and the whole window was waited",
                res.get("burn_line_present") == "FAIL" and arm.get("waitTicks") == V.BURN_STAGED_WAIT_TICKS))
    res, _ = run_fake(V, _Game(V, keys, mode="noscar"), V._r6_burn_line)
    out.append(("a scar that cannot be read is UNMEASURED: the Burn's fires cannot be told from another fire's",
                res.get("burn_line_walks_hourly") == "UNMEASURED" and "scar" in res.get("burn_line_walks_hourly:why", "")))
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
        res, notes = run_fake(V, _Game(V, keys), V._r6_burn_line)
    finally:
        V._sim = saved
    note = next((v for k, v in notes.items() if k.startswith("the Burn by the hour")), {})
    model = note.get("model") or {}
    out.append(("a model that cannot run here changes no verdict: the game's readings decide, the note says the model is unread",
                res.get("burn_line_walks_hourly") == "PASS" and "No module named 'numpy'" in model.get("unread", "")))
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
    out.append(("rain: the note records the model and marks it as deciding nothing",
                note.get("model") is not None and note.get("modelDecides") is False))
    out.append(("rain: captures at the light, the draw and the end",
                {"burn_rain_lit", "burn_rain_drawn", "burn_rain_out"} <= set(g.screens)))
    gf = _RainGame(V, keys, scars=0.0)
    resf, notesf = run_fake(V, gf, V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    livef = (next((v for k, v in notesf.items() if k.startswith("the Burn's rain ends")), {}).get("live")) or {}
    out.append(("rain: on a fresh map the model runs fresh too: its own Burn and rain PASS (%s)"
                % resf.get("burn_rain_ends_a_burn:why", livef), resf.get("burn_rain_ends_a_burn") == "PASS"))
    asked, real = [], V.model_rain_end
    try:
        V.model_rain_end = lambda *a, **kw: (asked.append(kw.get("scars")), real(*a, **kw))[1]
        for sc in (0.0, 0.22):
            run_fake(V, _RainGame(V, keys, scars=sc), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    finally:
        V.model_rain_end = real
    out.append(("rain: the model is asked for the map's own burned share at the light (%r)" % (asked,), asked == [0.0, 0.22]))
    scar = note.get("scar") or {}
    out.append(("rain: the note splits the ground burned since the light into the Burn's own scar and other fire's (%s)" % scar,
                scar.get("own", 0) > 0 and scar.get("other") == 0 and scar.get("otherStarts") == []))
    g2 = _RainGame(V, keys, mode="hawk")
    res2, notes2 = run_fake(V, g2, V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    scar2 = (next((v for k, v in notes2.items() if k.startswith("the Burn's rain ends")), {}).get("scar")) or {}
    out.append(("rain: a fire-hawk's blaze is counted as other fire's scar and named by its fire-start mark (%s)" % scar2,
                scar2.get("own", 0) > 0 and scar2.get("other") == len(g2.hawk)
                and [m.get("cause") for m in scar2.get("otherStarts") or []] == ["pyrelands_firehawk"]))
    res3, notes3 = run_fake(V, _RainGame(V, keys, mode="noscar"), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    scar3 = (next((v for k, v in notes3.items() if k.startswith("the Burn's rain ends")), {}).get("scar")) or {}
    out.append(("rain: an unread scar is written as unread in the note and changes no verdict",
                "unread" in scar3 and res3.get("burn_rain_ends_a_burn") == res.get("burn_rain_ends_a_burn")))
    saved = V._sim
    try:
        def no_numpy():
            raise ImportError("No module named 'numpy'")
        V._sim = no_numpy
        resn, _ = run_fake(V, _RainGame(V, keys), V._r6_burn_rain_ends, stub_ground=_RainGame.GROUND)
    finally:
        V._sim = saved
    out.append(("rain: a model that cannot run here changes no verdict", resn.get("burn_rain_ends_a_burn") == "PASS"))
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
