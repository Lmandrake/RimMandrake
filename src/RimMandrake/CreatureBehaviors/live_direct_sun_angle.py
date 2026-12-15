#!/usr/bin/env python3
"""Live test of DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME L1: on a fixed-sun world, Direct Sun is a function of the sun's
angle over the tile, never of the biome (design/RimMandrake/unified_direct_sun_heat_2026-10-19.md; promises in
design/specs/2026-11-26-direct-sun/boundary.md). Three rows, each Kind A (deterministic: one valid run decides).

  L1a same angle, same numbers
    claim        one world tile regenerated as each biome in turn (default RM_LongShade, RM_Pyrelands, RM_TheForge) has
                 the same sun elevation E, the same Direct Sun offset (zenith x sin E under clear sky), and the same
                 readings at five probes: a cell and a colonist in the open, under a constructed roof, inside a shade
                 tent, a colonist carrying a parasol, and the shadow ('lee') a wall throws down-sun.
    entry point  the current map of a game whose world has a fixed sun (Creature Behaviors + the Weather Suite with
                 Ash'karr's PlanetGeometryDef: tier direct_sun_fixed), through jawa/shadegrid_read, jawa/read_paths and
                 jawa/static_call RM_SunHeatPatches.SunOffsetFor(pawn|current) (a companion that coerces a MapComponent
                 argument; an older one answers 'Unsupported parameter type' = COULD NOT LOOK).
    opportunity  the map reads sunHeatActive true with E > 0, weather is forced Clear, and the staged square is open
                 ground (no shade, no cause) before staging.
    success      every biome's E, offset, cell exposures, colonist offsets and lee length equal the first biome's (to
                 0.01); each offset matches the configured zenith times sin(E) to 0.01 C; the open cell's exposure
                 is above the roofed and tented cells'; the lee matches the model for E (ShadowLengthPerHeight(E)
                 x the wall's cast height, +-1 cell).
  L1b air heat is a thermometer reading
    claim        on the Forge, the outdoor temperature with RM_ForgeAirHeat on and off differs by the condition's
                 temperatureOffset (+-0.5 C; read just before the condition's hourly sync and 120 ticks after it, the
                 outdoor value's own lag), and turning it off does not change the open cell's Direct Sun exposure.
  L1c the sun stands still
    claim        on a fixed-sun map E reads the same at four points across one in-game day.
  forbidden      a red error in the log naming RM_MapComponent_ShadeGrid, RM_SunHeat, RM_AirHeat or RM_PlanetSunGeometry
                 during the run.
  end            the Forge's air heat is restored to its value at start; the weather lock is removed, on every path out.

What this cannot decide: "the lee is long at low E and absent at high E" needs two tiles of different E, and the
regenerate keeps the tile; that half is the C# selftest's case "a shadow is h / tan E long" (selftest_sun_heat.py).
Live here: the lee length matches the model at this tile's E in every biome.

Run on the machine that hosts the game, with that game's environment, a quicktest map loaded on tier direct_sun_fixed:
    python.exe src/RimMandrake/CreatureBehaviors/live_direct_sun_angle.py [--biomes RM_LongShade,RM_Pyrelands,RM_TheForge]
It writes its result to design/specs/2026-11-26-direct-sun/live_angle_result.json (commit it with the run's log).
    python3 src/RimMandrake/CreatureBehaviors/live_direct_sun_angle.py --verdict
reads that file: exit 0 when L1a, L1b and L1c each read PASS, 1 otherwise (the item's outcome check).
Exit codes of a run: 0 PASS, 1 FAIL (MOD FAILURE), 2 COULD NOT LOOK (the cause named).

Measured 2026-11-26 on ArchBig, tier direct_sun_fixed, a quicktest world (tile 55173, E 32.02): PASS on run 6
(design/specs/2026-11-26-direct-sun/live_angle_ArchBig_2026-11-26.log). Each of the three biomes read E 32.02, offset
29.16 C, exposure open 1.0 / roof 0 / tent 0.15, colonist load open 29.16 / roof 0 / tent 4.37 / parasol 7.29 C, lee 2
cells (the model: 1.6); the Forge's air heat moved the outdoor temperature by 14.93 C for an offset of 15; E stayed 32.02
over 60,000 ticks. Runs 1 to 5 failed, each for the apparatus, never the mod:
  - run 1: the preflight read RM_PlanetSunGeometry's raw fields, which read false until a consumer asks (lazy); it reads
    the getters now. (An earlier ArchBig session really had no Weather Suite: ModsConfig listed it for the next load.)
  - run 2: the Long Shade site was sand, whose glare floor raises shade exposure (a ground property, so the scene lays
    Soil); the random colonists differ in body size (children) and clothes, which scale their own load (adults only,
    stripped); safe_advance stopped after one 60-tick chunk on every downed or hurt pawn the Forge's heat made, so the
    air-heat row never crossed its sync (STOP_ON, and every advance checks `executed`).
  - runs 3 and 4: jawa/cell_temperature's `temperature` is the room's value and lags; `outdoorTemp` follows the
    condition within 120 ticks. A Gray Pall rolled on the Forge forced its weather (sun factor 0.3) over the Clear lock
    (non-permanent conditions are ended first, and a reading needs Clear).
The deciders were seen red on planted readings: L1a on a +1 C Forge offset, a leaking roof, a 6-cell lee and an
ignored parasol; L1c on a drifting E; L1b failed live while its read was wrong.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(ROOT, "src", "RimMandrake", "Utils")]
RESULT = os.path.join(ROOT, "design", "specs", "2026-11-26-direct-sun", "live_angle_result.json")
ROWS = ("L1a", "L1b", "L1c")

HALF = 10              # the staged square is (2 HALF + 1) cells wide
CROWN_REACH = 8        # cells around a square whose plants are cleared with it: past the reach of a crown
# A whole rebuild of the shade grid: it begins at each tick that is a multiple of 2000 (RM_MapComponent_ShadeGrid.
# RecomputeIntervalTicks), runs one slice a tick for 64 ticks (RM_ShadeSweepKernel.DefaultSlices) and swaps the live arrays
# on the last slice. A wait of 2001 read the grid before the swap when the build came 1 to 61 ticks after a multiple
# (DirectSun on ArchSmall 2026-12-12: built at tick 20012, read at 22013, 'the strip beside it is not all shade').
RECOMPUTE = 2000 + 64 + 6
WEATHER_SETTLE = 4200  # a weather transition lerps over about 4000 ticks
SYNC = 2500            # RM_MapComponent_AirHeat syncs at TicksGame % 2500 == 41
OUTDOOR_LAG = 120      # MapTemperature's outdoor value follows a condition change within this many ticks
TOL = 0.01


class CouldNotLook(Exception):
    pass


def verdict():
    try:
        r = json.load(open(RESULT, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("NO RESULT: %s (%s): run the live scene first" % (RESULT, e))
        return 1
    rows = r.get("rows") or {}
    bad = [k for k in ROWS if (rows.get(k) or {}).get("verdict") != "PASS"]
    for k in ROWS:
        print("%s %s" % (k, (rows.get(k) or {}).get("verdict", "ABSENT")))
    return 0 if not bad else 1


def call(s, tool, **kw):
    r = s.call(tool, **kw) or {}
    return r


def shade(s, cells):
    r = call(s, "jawa/shadegrid_read", cells=";".join("%d,%d" % c for c in cells))
    return r, {(c["x"], c["z"]): c for c in r.get("cells") or []}


# Only what spoils the scene stops an advance: the Forge's heat downs and hurts pawns (its natives and the staged
# colonists), and safe_advance's default list stops on each of them after one 60-tick chunk (measured 2026-11-26:
# ticks=2600 ran 60, then 420). A death or a downed pawn is the Forge doing its job, not a fault of this scene.
STOP_ON = "modal_stuck,colony_loss,clock_discontinuity"


def put_back_map(s, home, stop_by=None):
    """After an advance: the current map is `home` again (an advance may hand the view back to an earlier test map), or
    CouldNotLook. home None: nothing to put back."""
    if home is None:
        return
    now = call(s, "jawa/map_info").get("mapId")
    if now != home:
        print("NOTE advance: the current map moved from %s to %s (stopBy %s); put back" % (home, now, stop_by), flush=True)
        back = call(s, "jawa/set_current_map", mapId=home)
        if call(s, "jawa/map_info").get("mapId") != home:
            raise CouldNotLook("the current map moved from %s to %s during an advance and could not be put "
                               "back: %s" % (home, now, json.dumps(back)[:160]))


def advance(s, ticks, home=None):
    """Runs exactly `ticks` ticks (in parts when a stop interrupts), or CouldNotLook naming the stop. The current map
    is put back after each part: a long advance handed the view back to an earlier test map, and the next read took
    that map's sun (DirectSun visit 1, Steve2 2026-12-11: a 4200-tick weather settle on a fresh E 14 map, then E 35).
    home: the current map's id, from a caller that read it and changed no map since (a loop of short advances, whose
    each part ends with the map read back as home); None reads it here."""
    left = int(ticks)
    if home is None:
        home = call(s, "jawa/map_info").get("mapId")
    for _ in range(50):
        if left <= 0:
            return
        r = call(s, "jawa/safe_advance", action="start", ticks=left, stopOn=STOP_ON, budgetTicks=max(left, 30000))
        put_back_map(s, home, r.get("stopBy"))
        ran = int(r.get("executed") or 0)
        left -= ran
        # a part that ran ticks goes on, whatever its state reads: the client's tick wrapper can hand back the game's
        # state (a dict) for the state word, and a 4200-tick settle then stopped at 420 with nothing stopping it
        # (scene_mountain_band_drawn, DirectSun visit 1, Steve2 2026-12-11); a part that runs none is the stop
        if ran == 0 and left > 0:
            raise CouldNotLook("safe_advance ran %d of %d ticks: state %s, stopBy %s, refused %s" % (
                int(ticks) - left, ticks, r.get("state"), r.get("stopBy"), r.get("refused")))
    if left > 0:
        raise CouldNotLook("safe_advance left %d of %d ticks after 50 calls" % (left, ticks))


def tick(s):
    r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "game", "path": "tickManager.ticksGameInt"}]))
    v = (r.get("values") or [{}])[0]
    return int(v.get("v")) if v.get("state") == "ok" else None


def static(s, typ, method, args=""):
    r = call(s, "jawa/static_call", type=typ, method=method, args=args)
    if not r.get("success"):
        raise CouldNotLook("static_call %s.%s(%s): %s" % (typ, method, args, r.get("message")))
    return r.get("result")


def fnum(x):
    return float(str(x).replace(",", "."))


def wait_new_map(s, old_id, limit=300):
    t0 = time.time()
    while time.time() - t0 < limit:
        mi = call(s, "jawa/map_info")
        if mi.get("success") and mi.get("mapId") != old_id:
            return mi
        time.sleep(1)  # wait-for: the regenerated map to replace the old one (a poll, ended by the new map id)
    return None


def regenerate(s, biome):
    mi0 = call(s, "jawa/map_info")
    w = call(s, "jawa/world_tile_set", tiles=str(mi0.get("tile")), biome=biome, hilliness="Flat")
    call(s, "jawa/world_commit")
    g = call(s, "rimworld/execute_debug_action", path=r"Actions\Regenerate Current Map")
    mi = wait_new_map(s, mi0.get("mapId"))
    if not (w.get("success") and g.get("success") and mi and mi.get("mapBiome") == biome):
        raise CouldNotLook("regenerate as %s: tile_set %s, regen %s, map biome %s" % (
            biome, w.get("success"), g.get("success"), (mi or {}).get("mapBiome")))
    return mi


def find_site(s, size):
    """-> (cx, cz) of a cleared square that reads no shade and no cause, or CouldNotLook. The map's own rock and roof go
    first, the whole map: rock outside a square cast its mountain band into it (DirectSun visit 1, Steve2 2026-12-11:
    no open square on the third biome's map)."""
    whole = "0,0,%d,%d" % (size[0], size[1])
    call(s, "jawa/set_roof_batch", ops="None:" + whole, roofDef="None")
    call(s, "jawa/destroy_batch", rects=whole, categories="Building,Item,Filth")
    for cx in range(40, size[0] - 40, 25):
        for cz in range(40, size[1] - 40, 25):
            rect = "%d,%d,%d,%d" % (cx - HALF, cz - HALF, 2 * HALF + 1, 2 * HALF + 1)
            # the plants within a crown's reach of the square go too: a forest's trees just outside it shade its edge
            # (DirectSun rehearsal 9, ArchBig 2026-12-14: no open square on the forest map of the sand glare scene)
            call(s, "jawa/set_plants", ops="CLEAR:%d,%d,%d,%d" % (
                cx - HALF - CROWN_REACH, cz - HALF - CROWN_REACH, 2 * HALF + 1 + 2 * CROWN_REACH, 2 * HALF + 1 + 2 * CROWN_REACH))
            # one ground under every probe in every biome: the sand glare floor is a property of the ground (a
            # mechanic works by its physical conditions), so a sandy site would differ for a reason that is not the biome
            call(s, "jawa/set_terrain_batch", ops="Soil:" + rect)
            ring = [(x, z) for x in range(cx - HALF, cx + HALF + 1, 2) for z in range(cz - HALF, cz + HALF + 1, 2)]
            advance(s, 60)
            _, pre = shade(s, ring)
            if len(pre) == len(ring) and not any(c.get("shade") or c.get("cause") for c in pre.values()):
                return cx, cz
    raise CouldNotLook("no open, unshaded square found on the map")


def stage_and_read(s, site, sdir, e):
    """Builds a wall, a roofed cell, a shade tent; spawns four colonists; returns the readings."""
    cx, cz = site
    dx, dz = sdir
    # the wall stands up-sun of centre so its lee runs across the square; the open probe is up-sun of the wall
    wall = (int(round(cx - 6 * dx)), int(round(cz - 6 * dz)))
    open_c = (int(round(wall[0] - 3 * dx)) + (3 if abs(dz) > abs(dx) else 0),
              int(round(wall[1] - 3 * dz)) + (3 if abs(dx) >= abs(dz) else 0))
    roof_wall = (cx + 7, cz - 7)
    roof_c = (cx + 7, cz - 6)
    tent = (cx - 7, cz + 7)
    parasol_c = (open_c[0] + (2 if abs(dz) > abs(dx) else 0), open_c[1] + (2 if abs(dx) >= abs(dz) else 0))
    b = call(s, "jawa/build_batch", ops="Wall:%d,%d;Wall:%d,%d" % (wall + roof_wall), stuff="Steel", faction="player")
    t = call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d" % tent, stuff="Cloth", faction="player")
    r = call(s, "jawa/set_roof_batch", ops="RoofConstructed:%d,%d,1,1" % roof_c)
    if not (b.get("success") and t.get("success") and r.get("success")):
        raise CouldNotLook("staging refused: wall %s, tent %s, roof %s" % (
            b.get("message") or b.get("success"), t.get("message") or t.get("success"), r.get("message") or r.get("success")))
    advance(s, RECOMPUTE)
    lee = [(int(round(wall[0] + k * dx)), int(round(wall[1] + k * dz))) for k in range(1, 16)]
    g, cells = shade(s, [open_c, roof_c, tent, parasol_c] + lee)
    if len(cells) < 4:
        raise CouldNotLook("shadegrid_read returned %d cells" % len(cells))
    lee_len = 0
    for c in lee:
        row = cells.get(c) or {}
        if (row.get("shade") or 0) > 0 and row.get("cause") not in ("roof", "indoors"):
            lee_len += 1
        else:
            break
    pawns = {}
    for name, c in (("open", open_c), ("roof", roof_c), ("tent", tent), ("parasol", parasol_c)):
        pid = adult_colonist(s, c)
        pawns[name] = pid
        # no clothes: a random colonist's hat or cloak would change its own sun load, which is not the biome
        call(s, "jawa/pawn_gear", pawn=pid, action="clear", clearWhat="apparel")
    w = call(s, "jawa/pawn_gear", **{"pawn": pawns["parasol"], "action": "wear", "def": "RM_Parasol", "stuff": "Cloth"})
    if not w.get("success"):
        raise CouldNotLook("the parasol could not be worn: %s" % (w.get("message")))
    offs = {k: fnum(static(s, "RimMandrake.CreatureBehaviors.RM_SunHeatPatches", "SunOffsetFor", "%s|current" % v))
            for k, v in pawns.items()}
    per_h = fnum(static(s, "RimMandrake.CreatureBehaviors.RM_SunHeatMath", "ShadowLengthPerHeight", "%s" % e))
    sg = g.get("shadeGrid") or {}
    return {
        "E": sg.get("sunElevationDegrees"), "offsetC": sg.get("directSunOffsetC"),
        "exposure": {k: (cells.get(c) or {}).get("exposure") for k, c in
                     (("open", open_c), ("roof", roof_c), ("tent", tent))},
        "cause": {k: (cells.get(c) or {}).get("cause") for k, c in
                  (("open", open_c), ("roof", roof_c), ("tent", tent))},
        "pawnOffsetC": offs, "leeCells": lee_len, "shadowLengthPerHeight": per_h,
        "cells": {"wall": wall, "open": open_c, "roof": roof_c, "tent": tent, "parasol": parasol_c},
    }


ADULT_TICKS = 18 * 3600000   # 18 years: an adult human's body size is 1; a child's is smaller, and the felt load scales by it


def adult_colonist(s, c):
    """Spawns colonists at c until one is an adult (a child is vanished again); -> its ThingID."""
    for _ in range(12):
        p = call(s, "jawa/spawn_pawn", kindDef="Colonist", x=c[0], z=c[1], faction="player")
        pid = ((p.get("pawns") or [{}])[0] or {}).get("id")
        if not pid:
            raise CouldNotLook("spawn_pawn at %s gave no id: %s" % (c, json.dumps(p)[:200]))
        import scene_cast   # the fixed cast: a known-good adult (age 30), never a random colonist
        scene_cast.fix(lambda tool, **a: call(s, tool, **a), pid)
        r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "thing:" + pid, "path": "ageTracker.ageBiologicalTicksInt"}]))
        v = (r.get("values") or [{}])[0]
        if v.get("state") != "ok":
            raise CouldNotLook("cannot read %s's age: %s" % (pid, v))
        if float(v.get("v")) >= ADULT_TICKS:
            return pid
        # jawa/destroy_batch never removes pawns (it refuses and names this call; measured 2026-11-26 on ArchBig: two
        # rejected children stood on in the staged rows), so the child is vanished by id
        v = call(s, "jawa/pawn_force_incapacitate", pawn=pid, action="vanish")
        if not v.get("success"):
            raise CouldNotLook("the child colonist %s could not be removed: %s" % (pid, v.get("message")))
    raise CouldNotLook("no adult colonist in 12 spawns at %s" % (c,))


# A lightning storm strikes a cell of the map every 320 to 800 ticks: fire, burnt plants and pawns, and smoke over the sun.
# No Direct Sun bar is about lightning, so a scene ends every condition of this class, permanent or not. Danger: a strike
# on the staged crops, herd or colonist spoils a reading. Evidence: every low-sun tile lies inside the Weather Suite's
# terminator band, where each map carries RM_WS_TerminatorFront (this class, permanent); a low scene map made as the
# scenes make it took 226 ash cells and live fires in 8,280 ticks inside a 52-cell disc (tile 67540, ArchSmall,
# 2026-12-13). The class is read from the live def, so no other mod's def name stands here.
STRIKE_CLASSES = ("RimWorld.GameCondition_Flashstorm",)


def strike_conditions(s, defs):
    """-> the defs among `defs` whose GameConditionDef's class is one of STRIKE_CLASSES. A class that cannot be read is
    CouldNotLook: an unread condition is never taken as harmless."""
    defs = sorted({str(d) for d in defs if d})
    if not defs:
        return []
    r = call(s, "jawa/read_paths", reads=json.dumps(
        [{"of": "def:GameConditionDef/" + d, "path": "conditionClass"} for d in defs]))
    vals = r.get("values")
    if not isinstance(vals, list) or len(vals) != len(defs) or any(
            not isinstance(v, dict) or v.get("state") != "ok" for v in vals):
        raise CouldNotLook("the class of the map's game conditions %s could not be read: %s" % (defs, json.dumps(r)[:200]))
    return [d for d, v in zip(defs, vals) if str(v.get("v")) in STRIKE_CLASSES]


def settle_ticks(w):
    """-> the ticks still needed for the sky to stand Clear, from one jawa/weather_get reply: 0 when the weather is Clear
    and was Clear before (no lerp under way: a freshly generated map starts so), else the rest of WEATHER_SETTLE after
    the weather's age. A reply with no `last` or no `curWeatherAge` (an older companion) gets the whole WEATHER_SETTLE.
    The flat 4,200-tick settle ran on every map of every scene, about 30 maps a pass: at Normal speed 70 s each."""
    wx = (w or {}).get("weather") or {}
    cur, last, age = wx.get("current"), wx.get("last"), wx.get("curWeatherAge")
    if cur == "Clear" and last == "Clear":
        return 0
    if cur == "Clear" and isinstance(age, (int, float)):
        return max(0, WEATHER_SETTLE - int(age))
    return WEATHER_SETTLE


def hold_sky_clear(s, biome):
    """Ends every condition that is neither permanent nor ours (a rolled Gray Pall forces its own weather over the lock:
    measured 2026-11-26 on the Forge, sun factor 0.3) and every lightning storm, permanent or not (STRIKE_CLASSES),
    forces Clear, and refuses unless the weather then reads Clear and no lightning storm stands."""
    w = call(s, "jawa/weather_get")
    conds = w.get("conditions") or []
    strikes = strike_conditions(s, [c.get("def") for c in conds if c.get("def") != "WeatherController"])
    ended = 0
    for cnd in conds:
        if cnd.get("def") in strikes or (not cnd.get("permanent") and cnd.get("def") != "WeatherController"):
            call(s, "jawa/game_condition", action="end", condition=cnd.get("def"))
            ended += 1
    call(s, "jawa/weather_set", weather="Clear", lockWeather=True)
    # an ended condition may have forced its own weather: its fade is not in the weather's age, so the whole settle runs
    left_ticks = WEATHER_SETTLE if ended else settle_ticks(call(s, "jawa/weather_get"))
    if left_ticks:
        advance(s, left_ticks)  # advance-for: the rest of the weather's own lerp into Clear (settle_ticks)
    w = call(s, "jawa/weather_get")
    cur = (w.get("weather") or {}).get("current")
    left = [c.get("def") for c in w.get("conditions") or []]
    if cur != "Clear":
        raise CouldNotLook("%s: the weather reads %s, not Clear, after the lock (conditions %s)" % (biome, cur, left))
    still = [d for d in left if d in strikes]
    if still:
        raise CouldNotLook("%s: the lightning storm %s still stands after it was ended (conditions %s)" % (biome, still, left))
    return left


FORBIDDEN = ("RM_MapComponent_ShadeGrid", "RM_SunHeat", "RM_AirHeat", "RM_PlanetSunGeometry")


def log_seq(s):
    lg = call(s, "rimbridge/list_logs", limit=1, minimumLevel="trace")
    if not isinstance(lg.get("logs"), list):
        raise CouldNotLook("rimbridge/list_logs gave no journal: %s" % json.dumps(lg)[:200])
    return max([int(x.get("Sequence", 0)) for x in lg["logs"]] or [0])


def forbidden_since(s, base):
    """-> the errors naming a Direct Sun or air-heat type since base. The journal is a ring of 1,000."""
    lg = call(s, "rimbridge/list_logs", afterSequence=base, limit=1000, minimumLevel="error")
    logs = lg.get("logs")
    if not isinstance(logs, list):
        raise CouldNotLook("rimbridge/list_logs gave no journal: %s" % json.dumps(lg)[:200])
    hits = [str(x.get("Message", ""))[:300] for x in logs if any(f in str(x.get("Message", "")) for f in FORBIDDEN)]
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verdict", action="store_true", help="read the recorded result; exit 0 when every row passed")
    ap.add_argument("--biomes", default="RM_LongShade,RM_Pyrelands,RM_TheForge")
    ap.add_argument("--wall-height", type=float, default=1.0,
                    help="the wall's cast height in cells (vanilla Wall: staticSunShadowHeight 1)")
    ap.add_argument("--start", action="store_true", help="from the main menu, start a quicktest game first")
    a = ap.parse_args()
    if a.verdict:
        return verdict()
    from northstar_driver.session import FastSession
    biomes = [b for b in a.biomes.split(",") if b]
    out = {"when_ticks": None, "biomes": {}, "rows": {}, "notes": []}
    rc = 0
    with FastSession(strict=False, focus=False) as s:
        try:
            if a.start:
                start_quicktest(s)
            base = log_seq(s)
            # the getters, never the raw fields: the class resolves lazily, so its fields read false until a consumer asks
            # (measured 2026-11-26 on ArchBig: raw 'loaded' False right after the quicktest started, True a minute later)
            gv = {p: static(s, "RimMandrake.CreatureBehaviors.RM_PlanetSunGeometry", "get_" + p)
                  for p in ("Loaded", "FixedSun", "DefName")}
            out["planet"] = gv
            if not (str(gv.get("Loaded")).lower() == "true" and str(gv.get("FixedSun")).lower() == "true"):
                raise CouldNotLook("the world has no fixed sun (RM_PlanetSunGeometry %s): load tier direct_sun_fixed" % gv)
            settings = call(s, "jawa/mod_settings_fields",
                            typeName="RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings",
                            fields="directSunZenithC")
            try:
                zenith = fnum((settings.get("values") or {}).get("directSunZenithC"))
            except (TypeError, ValueError):
                zenith = math.nan
            if not math.isfinite(zenith):
                raise CouldNotLook("cannot read directSunZenithC: %s" % json.dumps(settings)[:200])
            for b in biomes:
                mi = regenerate(s, b)
                conditions = hold_sky_clear(s, b)
                g, _ = shade(s, [])
                sg = g.get("shadeGrid") or {}
                if not g.get("sunHeatActive") or not (sg.get("sunElevationDegrees") or 0) > 0:
                    raise CouldNotLook("%s: Direct Sun is not active (sunHeatActive %s, E %s)" % (
                        b, g.get("sunHeatActive"), sg.get("sunElevationDegrees")))
                site = find_site(s, (mi["sizeX"], mi["sizeZ"]))
                rd = stage_and_read(s, site, (sg.get("shadowDirX") or 0.0, sg.get("shadowDirZ") or 0.0), sg["sunElevationDegrees"])
                rd["zenithC"] = zenith
                rd["tile"] = mi.get("tile")
                rd["conditions"] = conditions
                if (call(s, "jawa/weather_get").get("weather") or {}).get("current") != "Clear":
                    raise CouldNotLook("%s: the weather left Clear while staging" % b)
                out["biomes"][b] = rd
                print("READ %s: %s" % (b, json.dumps(rd)), flush=True)
                if b == "RM_TheForge":
                    out["rows"]["L1b"] = air_heat_row(s, rd["cells"]["open"])
                    print("L1b %s" % json.dumps(out["rows"]["L1b"]), flush=True)
            out["rows"]["L1a"] = same_numbers_row(out["biomes"], a.wall_height)
            out["rows"]["L1c"] = still_sun_row(s)
            if "L1b" not in out["rows"]:
                out["rows"]["L1b"] = {"verdict": "UNMEASURED", "why": "RM_TheForge not in --biomes"}
            out["when_ticks"] = tick(s)
            out["forbidden"] = forbidden_since(s, base)
            if out["forbidden"]:
                for k in ROWS:
                    out["rows"][k] = dict(out["rows"].get(k) or {}, verdict="FAIL",
                                          fails=((out["rows"].get(k) or {}).get("fails") or []) + ["forbidden log error: %s" % out["forbidden"][0]])
        except CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e, flush=True)
            out["couldNotLook"] = str(e)
            rc = 2
        finally:
            # the end step runs on every path: a COULD NOT LOOK left the map's weather locked Clear
            try:
                call(s, "jawa/weather_set", unlock=True)
            except Exception as ex:
                out["notes"].append("the weather unlock failed: %s: %s" % (type(ex).__name__, ex))
    for k in ROWS:
        row = out["rows"].get(k) or {"verdict": "UNMEASURED"}
        print("%s %s %s" % (k, row.get("verdict"), "; ".join(row.get("fails") or [])), flush=True)
        if rc == 0 and row.get("verdict") != "PASS":
            rc = 1 if row.get("verdict") == "FAIL" else 2
    out["verdict"] = {0: "PASS", 1: "FAIL", 2: "COULD NOT LOOK"}[rc]
    os.makedirs(os.path.dirname(RESULT), exist_ok=True)
    with open(RESULT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)
    print("%s live direct sun angle -> %s" % (out["verdict"], RESULT))
    return rc


def start_quicktest(s, budget_s=600):
    """Main menu -> start_debug_game_ready once (a timed-out socket is polled, never resent)."""
    try:
        s.call("rimworld/start_debug_game_ready", timeoutMs=300000, readiness="mapData", pauseIfNeeded=True)
    except Exception as ex:
        print("  start_debug_game_ready raised %s -- polling, not resending" % type(ex).__name__, flush=True)
    t0 = time.time()
    while time.time() - t0 < budget_s:
        gi = call(s, "rimworld/get_game_info")
        if gi.get("ticksGame") is not None:
            return
        time.sleep(2)  # wait-for: the quicktest game to report a tick (a poll, ended by ticksGame)
    raise CouldNotLook("the quicktest game did not start within %d s" % budget_s)


def same_numbers_row(biomes, wall_height):
    fails = []
    names = list(biomes)
    if len(names) < 2:
        return {"verdict": "UNMEASURED", "why": "fewer than two biomes read"}
    ref = biomes[names[0]]

    def flat(rd):
        d = {"E": rd["E"], "offsetC": rd["offsetC"], "leeCells": rd["leeCells"]}
        d.update({"exposure." + k: v for k, v in rd["exposure"].items()})
        d.update({"pawnOffsetC." + k: v for k, v in rd["pawnOffsetC"].items()})
        return d
    fr = flat(ref)
    for n in names[1:]:
        fo = flat(biomes[n])
        for k, v in fr.items():
            w = fo.get(k)
            if v is None or w is None or abs(float(v) - float(w)) > TOL:
                fails.append("%s %s = %s, %s = %s" % (k, names[0], v, n, w))
    for n, rd in biomes.items():
        e, offset, zenith = rd["E"], rd["offsetC"], rd.get("zenithC")
        if zenith is None:
            return {"verdict": "UNMEASURED", "why": "%s: no configured zenith offset read" % n}
        if e is not None and offset is not None:
            expected = zenith * math.sin(math.radians(min(90.0, e)))
            if not math.isclose(offset, expected, rel_tol=0.0, abs_tol=TOL):
                fails.append("%s: offset %.2f C, zenith × sin(E) gives %.2f C" % (n, offset, expected))
        ex = rd["exposure"]
        if not (ex["open"] is not None and ex["roof"] is not None and ex["tent"] is not None
                and ex["open"] > ex["roof"] and ex["open"] > ex["tent"]):
            fails.append("%s: open exposure %s not above roof %s and tent %s" % (n, ex["open"], ex["roof"], ex["tent"]))
        po = rd["pawnOffsetC"]
        if not (po["open"] > po["roof"] and po["open"] > po["tent"] and po["open"] > po["parasol"]):
            fails.append("%s: colonist offsets open %s, roof %s, tent %s, parasol %s (open must be the highest)" % (
                n, po["open"], po["roof"], po["tent"], po["parasol"]))
        if wall_height is not None:
            want = wall_height * rd["shadowLengthPerHeight"]
            if abs(rd["leeCells"] - want) > 1.0:
                fails.append("%s: lee %d cells, the model says %.1f at E %.1f" % (n, rd["leeCells"], want, rd["E"]))
    return {"verdict": "PASS" if not fails else "FAIL", "fails": fails, "biomes": names}


def felt(s, pid):
    """-> a pawn's felt temperature (AmbientTemperature, through the bridge's reader ambientTemp on thing:<id>), or None."""
    r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "thing:%s" % pid, "path": "ambientTemp"}]))
    v = (r.get("values") or [{}])[0]
    return fnum(v.get("v")) if v.get("state") == "ok" else None


def _shaded_pawn_state(s, pid, tent):
    """What the shaded colonist stood in when its felt temperature did not follow the air (a diagnostic only, never a
    verdict): its cell, whether it still stands, the cell's own temperatures, the tent, and the felt reading again."""
    out = []
    try:
        rd = call(s, "jawa/read_paths", reads=json.dumps([{"of": "thing:" + pid, "path": p} for p in (
            "Position.x", "Position.z", "Spawned", "Dead", "Downed", "Drafted")]))
        out.append("pawn " + ",".join("%s=%s" % (k, (v or {}).get("v")) for k, v in zip(
            ("x", "z", "spawned", "dead", "downed", "drafted"), rd.get("values") or [])))
        vals = rd.get("values") or []
        if len(vals) >= 2 and (vals[0] or {}).get("state") == "ok" and (vals[1] or {}).get("state") == "ok":
            ct = call(s, "jawa/cell_temperature", cell="%d,%d" % (int(float(vals[0]["v"])), int(float(vals[1]["v"]))))
            out.append("its cell outdoorTemp=%s temperature=%s" % (ct.get("outdoorTemp"), ct.get("temperature")))
        ct = call(s, "jawa/cell_temperature", cell="%d,%d" % tent)
        out.append("tent cell outdoorTemp=%s temperature=%s" % (ct.get("outdoorTemp"), ct.get("temperature")))
        advance(s, 300)
        out.append("felt again 300 ticks on: %s" % felt(s, pid))
    except Exception as e:  # noqa: BLE001  a diagnostic must never turn a FAIL into a crash
        out.append("state unreadable: %s: %s" % (type(e).__name__, e))
    return "; ".join(out)


ROOM_STEP = 120         # ticks between two reads of a tent cell's temperature while it follows the outdoor air
ROOM_STEPS = 40         # at most 4800 ticks: the scene's tick cap (30000) holds the sync wait, both settles and the reads


def _settle_room(s, cell):
    """A shade tent makes a room: the cell's own temperature (cell_temperature `temperature`) follows the outdoor air
    (`outdoorTemp`) hundreds of ticks late, and a colonist under the tent feels the room. Plays on until the cell is
    within 0.5 C of the air; -> None when it is, else the last gap (the room never followed within ROOM_STEPS steps)."""
    gap = None
    for _ in range(ROOM_STEPS + 1):
        ct = call(s, "jawa/cell_temperature", cell="%d,%d" % cell)
        if ct.get("outdoorTemp") is None or ct.get("temperature") is None:
            return None     # no room temperature to wait on: the cell reads as the air
        gap = abs(float(ct["temperature"]) - float(ct["outdoorTemp"]))
        if gap <= 0.5:
            return None
        advance(s, ROOM_STEP)
    return gap


def air_heat_row(s, open_c):
    """The Forge's air heat on, then off: the open air falls by its offset and the open cell's exposure does not move
    with it; and the half of the claim that a fresh judge found unread (Steve2 2026-12-15, the claim's own words "the
    colonist in shade still feels the hot air"): an unclothed adult colonist under a shade tent beside the open cell,
    in shade by the shade grid's reading, feels the air fall by the same offset (shade takes the sun's part, never the
    air's)."""
    fs = "RimMandrake.TheForge.RM_TheForgeSettings"
    st = call(s, "jawa/mod_settings_fields", typeName=fs, fields="airHeatEnabled,airHeatC")
    vals = st.get("values") or {}
    if "airHeatEnabled" not in vals:
        return {"verdict": "UNMEASURED", "why": "cannot read the Forge's air-heat settings: %s" % json.dumps(st)[:200]}
    was_on = str(vals["airHeatEnabled"]).lower() == "true"
    offset = fnum(vals["airHeatC"])
    fails = []
    tent = (open_c[0] + 5, open_c[1] + 5)       # inside find_site's cleared square (HALF 10 about open_c)
    try:
        b = call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d" % tent, stuff="Cloth", faction="player")
        if not b.get("success"):
            return {"verdict": "UNMEASURED", "why": "the shade tent could not be built at %s: %s" % (tent, b.get("message"))}
        pid = adult_colonist(s, tent)
        call(s, "jawa/pawn_gear", pawn=pid, action="clear", clearWhat="apparel")
        # drafted, so it stands under the tent: undrafted, it walked into the sun and felt the air rise 11.9 C as the air
        # heat went off (Steve2 2026-12-15, one run in three); the waits below are far under AutoUndrafter's 10,000 ticks
        d = call(s, "jawa/set_draft", pawnId=pid, drafted=True)
        if d.get("success") is False:
            return {"verdict": "UNMEASURED", "why": "the colonist under the tent could not be drafted: %s" % d.get("message")}
        if not was_on:
            call(s, "jawa/mod_settings_fields", typeName=fs, setField="airHeatEnabled", setValue="true")
            static(s, "RimMandrake.TheForge.RM_TheForgeAirHeatApplier", "Apply")
            advance(s, SYNC)   # advance-for: the air heat starts at the next sync (TicksGame % 2500 == 41)
        else:
            advance(s, RECOMPUTE)   # advance-for: the grid takes in the tent at its next rebuild
        t = tick(s)
        if t is None:
            return {"verdict": "UNMEASURED", "why": "cannot read the tick"}
        advance(s, (40 - t % SYNC) % SYNC or SYNC)
        gap = _settle_room(s, tent)
        if gap is not None:
            return {"verdict": "UNMEASURED", "why": "the tent's room stood %.1f C from the air, not following it, with the air "
                    "heat on" % gap}
        on = call(s, "jawa/cell_temperature", cell="%d,%d" % open_c)
        g_on, c_on = shade(s, [open_c, tent])
        felt_on = felt(s, pid)
        call(s, "jawa/mod_settings_fields", typeName=fs, setField="airHeatEnabled", setValue="false")
        static(s, "RimMandrake.TheForge.RM_TheForgeAirHeatApplier", "Apply")
        # the condition ends at the sync (tick % 2500 == 41); MapTemperature's outdoor value follows within 120 ticks
        # (measured 2026-11-26: 34.15 -> 34.15 two ticks after the sync, 19.22 at +120). The wait counts from the tick
        # read now, not from the tick the advance above aimed at: the quiet range's clock (scene.py run, "tick >= start
        # + n") can stop past its aim, past the sync, and the air heat then read unchanged 122 ticks later (DirectSun
        # rehearsal on ArchBig 2026-12-12: fell -0.08 C; the same chain off the range read PASS). On an exact clock the
        # wait is the same 122 ticks as before.
        t_off = tick(s)
        if t_off is None:
            return {"verdict": "UNMEASURED", "why": "cannot read the tick before the air heat went off"}
        wait = ((41 - t_off) % SYNC or SYNC) + 1 + OUTDOOR_LAG
        advance(s, wait)
        t_read = tick(s)
        off = call(s, "jawa/cell_temperature", cell="%d,%d" % open_c)
        g_off, c_off = shade(s, [open_c])
        # the colonist under the tent feels the tent's room, which follows the air later than the open cell does
        gap = _settle_room(s, tent)
        if gap is not None:
            return {"verdict": "UNMEASURED", "why": "the tent's room stood %.1f C from the air, not following it, after the "
                    "air heat went off" % gap}
        felt_off = felt(s, pid)
        # outdoorTemp, not temperature: the cell's 'temperature' is its room's value, which lags the outdoor one
        ton, toff = on.get("outdoorTemp"), off.get("outdoorTemp")
        if ton is None or toff is None:
            return {"verdict": "UNMEASURED", "why": "cell_temperature gave no temperature: %s" % json.dumps(on)[:200]}
        drop = float(ton) - float(toff)
        if abs(drop - offset) > 0.5:
            fails.append("outdoor temperature fell %.2f C in %s ticks (tick %s to %s) when the air heat went off; its "
                         "offset is %.2f C" % (drop, (t_read - t_off) if t_read is not None else "?", t_off, t_read, offset))
        e_on, e_off = (c_on.get(open_c) or {}).get("exposure"), (c_off.get(open_c) or {}).get("exposure")
        if e_on is None or e_off is None or abs(e_on - e_off) > TOL:
            fails.append("the open cell's Direct Sun exposure moved with the air heat: %s -> %s" % (e_on, e_off))
        e_tent = (c_on.get(tent) or {}).get("exposure")
        if e_tent is None or e_tent >= 1.0 - TOL:
            return {"verdict": "UNMEASURED", "why": "the tent cell %s is not in shade (exposure %s): no colonist in shade "
                    "to read" % (tent, e_tent), "on": ton, "off": toff}
        if felt_on is None or felt_off is None:
            return {"verdict": "UNMEASURED", "why": "the colonist in shade has no felt temperature: %s / %s" % (felt_on, felt_off)}
        if abs((felt_on - felt_off) - offset) > 0.5:
            fails.append("the colonist in shade (exposure %.2f) felt the air fall %.2f C when the air heat went off; its "
                         "offset is %.2f C; %s" % (e_tent, felt_on - felt_off, offset, _shaded_pawn_state(s, pid, tent)))
        return {"verdict": "PASS" if not fails else "FAIL", "fails": fails, "on": ton, "off": toff, "offsetC": offset,
                "exposureOn": e_on, "exposureOff": e_off, "tentExposure": e_tent, "shadeFeltOn": felt_on,
                "shadeFeltOff": felt_off}
    finally:
        call(s, "jawa/mod_settings_fields", typeName=fs, setField="airHeatEnabled", setValue="true" if was_on else "false")
        try:
            static(s, "RimMandrake.TheForge.RM_TheForgeAirHeatApplier", "Apply")
        except CouldNotLook:
            pass


QUARTER_DAY = 20000     # the four reads stand a third of a game day (60,000 ticks) apart: dawn, noon, dusk, night


def still_sun_row(s, jump=True):
    """E read at four points across one game day. jump: the clock is moved a third of a day less one grid rebuild in a
    declared jump (jawa/time_set_ticks, nothing simulated) and one rebuild (RECOMPUTE) is played, so the grid's E is the
    one it built at the new hour; the old form played all 60,000 ticks (122 to 128 s of a 131 s scene, Steve2
    2026-12-15) for the same four reads. jump False plays them (the comparison)."""
    es, ts, hours = [], [], []
    for i in range(4):
        if i:
            if jump:
                t0 = tick(s)
                r = call(s, "jawa/time_set_ticks", ticks=int(t0) + QUARTER_DAY - RECOMPUTE, timeException=True,
                         why="DirectSun still sun: the next third of the day, then one shade grid rebuild")
                if not r.get("success"):
                    return {"verdict": "UNMEASURED", "why": "the clock could not be moved: %s" % json.dumps(r)[:200]}
                advance(s, RECOMPUTE)
            else:
                advance(s, QUARTER_DAY)  # advance-for: the comparison form, every tick of the day played
        g, _ = shade(s, [])
        es.append((g.get("shadeGrid") or {}).get("sunElevationDegrees"))
        ts.append(tick(s))
        hours.append(call(s, "jawa/glow_at", cells="0,0").get("hour"))
    if any(e is None for e in es) or any(t is None for t in ts) or ts[-1] - ts[0] < 60000:
        return {"verdict": "UNMEASURED", "why": "an elevation or tick read came back empty, or less than a day ran: %s %s" % (es, ts)}
    spread = max(es) - min(es)
    return {"verdict": "PASS" if spread <= TOL else "FAIL", "elevations": es, "ticks": ts, "hours": hours,
            "fails": [] if spread <= TOL else ["E moved %.3f degrees across a day: %s" % (spread, es)]}


if __name__ == "__main__":
    sys.exit(main())
