#!/usr/bin/env python3
"""live_rot_sweep_freeze.py -- the accelerated-rot sweep makes no freeze a player sees.

    python.exe src/RimMandrake/EnvironmentalHazards/live_rot_sweep_freeze.py

Windows python: the bridge binds Windows loopback. The same check runs as the `rot_sweep_no_freeze` chain of
validation.py (modcheck), through `check(call)`.

Item RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD. The 50-100 ms freezes that every perf row on our lists
measured were tick work, not the engine. The largest and most regular freezes were RM_MapComponent_AcceleratedRot. It swept
the whole map in the one tick in 250, and on a fresh RM_TheRot quicktest that tick took 185-475 ms. Every test scene
starts on such a map. Nearly all of that time was vanilla Filth.ThinFilth (about 0.5 ms a call, mostly the filth it
destroys); 3,573 map-gen filth thinned 15% a sweep. The cost falls as the map-gen filth goes (1,232 -> 454 filth in 3,000
ticks), so a fresh map is the case to read.

What it reads, in the RUNNING game:
  - the current map is RM_TheRot (live_site.py --biome RM_TheRot makes one);
  - the map holds at least MIN_FILTH filth. The freeze is the sweep's filth thinning. On a map that has lost its filth the
    old one-tick sweep is cheap too, so the check could not fail there;
  - acceleratedRotEnabled is on (off, the component does nothing to time);
  - the clock runs: when it is paused or not at Normal, this sets Normal speed and puts the speed back after;
  - jawa/map_comp_timing over TICKS ticks (three sweep periods), and the largest single MapComponentTick of the component;
  - the component's ThingsSwept counter rose while it was timed: the sweep really ran (the biome's kit gate can leave
    the component ticking idle, and an idle tick is fast).
PASS under FREEZE_MS. FAIL at FREEZE_MS or over it. UNMEASURED when the map, the filth, the setting, the clock or the
timing cannot be read, with the reason.

FREEZE_MS = 50. The danger is a freeze that a player sees. 50 ms is the low end of the freezes this item was about and the
frame line of Explosive Knockback's barrage bar. Readings (ArchBig, 21-mod FlowWorks list, fresh RM_TheRot quicktests,
2026-12-03): the one-tick sweep (DLL before the fix) took 276 ms in its largest call over 2,105 ticks (3,573 filth), and
the TPS record of that session read 185-475 ms on every tick where TicksGame % 250 == 0. The fixed sweep took 23.0,
20.6 and 16.6 ms (3,511-3,482 filth).
Exit 0 PASS, 1 FAIL, 2 UNMEASURED. `--selftest` runs check() on a fake bridge, with no game.
"""
import os
import sys

COMPONENT = "RimMandrake.EnvironmentalHazards.RM_MapComponent_AcceleratedRot"
SETTINGS = "RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings"
BIOME = "RM_TheRot"
FREEZE_MS = 50.0
MIN_FILTH = 1000
TICKS = 750
SPEEDS = {"Paused": 0, "Normal": 1, "Fast": 2, "Superfast": 3, "Ultrafast": 4}
PASS, FAIL, UNMEASURED = "PASS", "FAIL", "UNMEASURED"
# budget: danger=a game paused or gone mid-timing would keep Thing ticks patched and this check waiting with no end;
# budget: evidence=750 ticks at Normal speed took 13-17 s in four runs (ArchBig, 2026-12-03); longest=17 s; 300 s is over 10 times it
TIMING_MAX_S = 300
# budget: danger=a bridge that never answers holds the check with no end; evidence=the timing call answered in 13-17 s
# budget: (ArchBig, 2026-12-03); longest=17 s; 400 s is over the call's own 300 s bound
CALL_TIMEOUT_S = 400


def verdict(max_ms, calls):
    """The rule, pure: (verdict, why) from the component's largest call and its call count."""
    if not calls or max_ms is None:
        return UNMEASURED, "the component was not timed (%s calls): it did not tick on this map" % calls
    if max_ms >= FREEZE_MS:
        return FAIL, "the largest AcceleratedRot tick took %.1f ms, a freeze (line %.0f ms), over %d calls" % (max_ms, FREEZE_MS, calls)
    return PASS, "the largest AcceleratedRot tick took %.1f ms (line %.0f ms) over %d calls" % (max_ms, FREEZE_MS, calls)


def _swept(call):
    """RM_MapComponent_AcceleratedRot.ThingsSwept through the bridge -> int, or None when unreadable."""
    r = call("jawa/mod_settings_field", typeName=COMPONENT, action="get", field="ThingsSwept") or {}
    try:
        return int(str(r.get("value")))
    except (TypeError, ValueError):
        return None


def check(call):
    """call(tool, **params) -> dict. Returns (verdict, why, evidence)."""
    ev = {}
    info = call("jawa/map_info") or {}
    ev["biome"] = info.get("mapBiome")
    if ev["biome"] != BIOME:
        return UNMEASURED, "the map is %s, not %s (live_site.py --biome %s)" % (ev["biome"], BIOME, BIOME), ev
    filth = (call("jawa/list_things", group="Filth", limit=1) or {}).get("scanned")
    ev["filth"] = filth
    if not isinstance(filth, int) or filth < MIN_FILTH:
        return UNMEASURED, "the map holds %s filth, under %d: the sweep has little to thin and could not freeze; a fresh %s " \
                           "map holds about 3,500" % (filth, MIN_FILTH, BIOME), ev
    on = (call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="acceleratedRotEnabled") or {}).get("value")
    ev["acceleratedRotEnabled"] = on
    if str(on).lower() != "true":
        return UNMEASURED, "acceleratedRotEnabled reads %r: the component does nothing to time" % (on,), ev
    clock = call("jawa/time_clock") or {}
    before = "Paused" if clock.get("paused") else str(clock.get("curTimeSpeed"))
    ev["speed_before"] = before
    if before not in SPEEDS:
        return UNMEASURED, "the clock is unreadable: %r" % (clock,), ev
    swept0 = _swept(call)
    try:
        if before != "Normal":
            call("rimworld/set_time_speed", speed=1)
        t = call("jawa/map_comp_timing", ticks=TICKS, maxSeconds=TIMING_MAX_S, top=200) or {}
    finally:
        if before != "Normal":
            call("rimworld/set_time_speed", speed=SPEEDS[before])
    swept1 = _swept(call)
    ev["swept"] = None if swept0 is None or swept1 is None else swept1 - swept0
    if not ev["swept"] or ev["swept"] <= 0:
        return UNMEASURED, "the sweep handled %s things while it was timed (counter %s -> %s): the biome's kit gate or the " \
                           "setting left it idle, so its timing says nothing" % (ev["swept"], swept0, swept1), ev
    ev["ticks"], ev["coverage"] = t.get("ticksElapsed"), t.get("coverage")
    if t.get("coverage") != "ok" or not isinstance(t.get("ticksElapsed"), int) or t["ticksElapsed"] < TICKS:
        return UNMEASURED, "map_comp_timing read %s ticks, coverage %r (%s)" % (t.get("ticksElapsed"), t.get("coverage"),
                                                                            t.get("waitEnded")), ev
    row = next((c for c in t.get("components") or [] if c.get("type") == COMPONENT), {})
    ev["component"] = row
    v, why = verdict(row.get("maxMs"), row.get("calls"))
    return v, why, ev


def fake_bridge(biome=BIOME, filth=3500, setting="True", swept=(100, 190000), max_ms=5.9):
    """A stand-in bridge for selftest(): answers the reads check() makes, from the given state."""
    counter = list(swept)

    def call(tool, **p):
        if tool == "jawa/map_info":
            return {"mapBiome": biome}
        if tool == "jawa/list_things":
            return {"scanned": filth}
        if tool == "jawa/mod_settings_field" and p.get("field") == "acceleratedRotEnabled":
            return {"value": setting}
        if tool == "jawa/mod_settings_field" and p.get("field") == "ThingsSwept":
            return {"value": str(counter.pop(0) if len(counter) > 1 else counter[0])}
        if tool == "jawa/time_clock":
            return {"paused": True, "curTimeSpeed": "Normal"}
        if tool == "jawa/map_comp_timing":
            return {"ticksElapsed": TICKS, "coverage": "ok",
                    "components": [{"type": COMPONENT, "calls": TICKS, "maxMs": max_ms}]}
        return {}
    return call


def selftest():
    """check() on a fake bridge, no game -> 0 when every case reads its verdict."""
    cases = [("the fixed sweep", fake_bridge(), PASS),
             ("a one-tick sweep", fake_bridge(max_ms=154.6), FAIL),
             ("the kit gate leaves the sweep idle", fake_bridge(swept=(100, 100), max_ms=0.01), UNMEASURED),
             ("the counter is unreadable", fake_bridge(swept=("?", "?")), UNMEASURED),
             ("another biome", fake_bridge(biome="AridShrubland"), UNMEASURED),
             ("a map that lost its filth", fake_bridge(filth=385), UNMEASURED),
             ("the setting off", fake_bridge(setting="False"), UNMEASURED)]
    failed = 0
    for name, call, want in cases:
        got = check(call)[0]
        print("%-4s %s: %s (want %s)" % ("ok" if got == want else "FAIL", name, got, want))
        failed += got != want
    return 1 if failed else 0


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))
    import rimbridge_client as rc
    host, port, token = rc.resolve_endpoint(None, None, None, None)
    if not token:
        print("UNMEASURED: no bridge token (is a game up?)")
        return 2
    with rc.RimBridge(host, port, token, timeout=CALL_TIMEOUT_S) as rb:
        def call(tool, **params):
            r = rb.call(tool, params)
            return r if isinstance(r, dict) else {}
        v, why, ev = check(call)
    print("%s: %s" % (v, why))
    print("evidence: %s" % ev)
    return {PASS: 0, FAIL: 1}.get(v, 2)


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
