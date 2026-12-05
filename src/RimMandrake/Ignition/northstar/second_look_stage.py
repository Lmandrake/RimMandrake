"""Stage Ignition's second-look grid (second_look_grid.py) on the dense stage map at midday, let the fires burn until the
plumes are long, and save the raw state as IGNITION_0.1.0_SECOND_LOOK_RAW (every column still as the mod ships it; the
offline step second_look_recolor.py then makes columns B and C). Not a test of any bar: its raw calls stamp the run
EXPLORED. Item RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\second_look_stage.py --game ArchSmall

Prints one READING line per sample (each cell's plume reach: cells east of its source with smokeHead over the visible
threshold, unbroken) and SAVED <name> at tick <t>.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import dense  # noqa: E402
import second_look_grid as G  # noqa: E402

RAW_SAVE = "IGNITION_0.1.0_SECOND_LOOK_RAW"
VISIBLE = 0.013                  # IgnitionMath.VisibleThreshold
START_HOUR = 11.4                # local hour when the fires are lit; the save lands near noon
SMALL_LIT_AT = 700               # the small fires are lit later, so they burn at full size when the save is made
SAMPLES = (700, 1000, 1300, 1600, 1900)
LONG_ENOUGH = 20                 # a broad plume this many cells long is long: save at the first sample that reaches it


def _things(tag, kind, wind):
    th = {}
    if kind == "small":
        th["%s_grass" % tag] = dict(thing="Plant_Grass", at=list(G.SMALL_GRASS))
    elif kind == "broad":
        th["%s_grass" % tag] = dict(thing="Plant_Grass", at=list(G.BROAD_GRASS))
    elif kind == "tar":
        th["%s_tar" % tag] = dict(thing="RM_IgnitionFixture_TarSmoke", at=G.TAR)
    elif kind == "camp":
        x0, z0, w, h = G.ROOM
        for x in range(x0, x0 + w):
            for z in range(z0, z0 + h):
                if (x in (x0, x0 + w - 1) or z in (z0, z0 + h - 1)) and (x, z) != G.DOOR:
                    th["%s_w_%d_%d" % (tag, x, z)] = dict(thing="Wall", at=(x, z), stuff="BlocksGranite")
        th["%s_door" % tag] = dict(thing="Door", at=G.DOOR, stuff="Steel")
        th["%s_roof" % tag] = dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=G.ROOF_AT)
        th["%s_camp" % tag] = dict(thing="Campfire", at=G.CAMP)
    if wind:
        th["wind"] = dict(thing="RM_IgnitionFixture_WindScript_Steady", at=G.WIND_FIXTURE)
    return th


def _terrain(tag, kind):
    if kind == "small":
        return {"%s_soil" % tag: dict(rect=G.SMALL_SOIL, terrain="Soil")}
    if kind == "broad":
        return {"%s_soil" % tag: dict(rect=G.BROAD_SOIL, terrain="Soil")}
    return None


def _v(x):
    return getattr(x, "v", None) if getattr(x, "state", "") == "ok" else None


def reach(s):
    """-> {cell id: plume reach in cells, or None when unread}: smokeHead along the source's row, east of the source."""
    out = {}
    for cid, _c, kind, (x0, z0, _w, _h) in G.cells():
        sx, sz = G.SOURCE[kind]
        reads = [("map", K.S.mp("smokeHead", (x0 + sx + d, z0 + sz))) for d in range(1, G.PLUME_LEN + 1)]
        try:
            vals = [_v(r) for r in s.read_many(reads=reads)]
        except Exception as e:   # one unread cell row never stops the staging
            out[cid] = "unread: %s" % e
            continue
        n = 0
        for v in vals:
            if v is None:
                n = None
                break
            if float(v) <= VISIBLE:
                break
            n += 1
        out[cid] = {"reach": n, "head": [None if v is None else round(float(v), 3) for v in vals[:12]]}
    return out


def _find(d, key):
    """-> the first value of `key` anywhere in a nested reply, else None."""
    if isinstance(d, dict):
        if key in d:
            return d[key]
        for v in d.values():
            got = _find(v, key)
            if got is not None:
                return got
    elif isinstance(d, list):
        for v in d:
            got = _find(v, key)
            if got is not None:
                return got
    return None


def _set_midday(s):
    clock, where = s.raw("jawa/time_clock"), s.raw("jawa/time_date_at")
    lon, abs_t, game_t = _find(where, "longitude"), _find(clock, "ticksAbs"), _find(clock, "ticksGame")
    if lon is None or abs_t is None or game_t is None:
        raise RuntimeError("the clock or the map's longitude could not be read: %s | %s" % (str(clock)[:300], str(where)[:300]))
    local = int(abs_t) + int(60000 * float(lon) / 360.0)
    delta = (int(START_HOUR * 2500) - local % 60000) % 60000
    r = s.raw("jawa/time_set_ticks", ticks=int(game_t) + delta, timeException=True,
              why="Ignition second-look save: midday light for his look (the first look was at dawn)")
    return {"longitude": lon, "delta": delta, "reply": str(r)[:300]}


def main():
    import scene
    game = scene.LAUNCH.get("game") or "ArchSmall"
    con = K.standard_contract("Ignition second-look grid: four fires in three smoke renderings at midday (a look save, "
                              "no bar)", ["A4_door", "B4_door", "C4_door"], ticks=1)
    needs = {"mods": [K.S.MOD], "map": dense.dense_save(game), "calm": "standard"}
    bad = G.check_layout()
    if bad:
        raise SystemExit("layout: %s" % bad)
    log = {"cells": {}, "samples": {}}
    with scene.open(game, contract=con, needs=needs) as s:
        log["kill"] = str(s.raw("jawa/kill_hostiles"))[:400]
        log["weather"] = str(s.raw("jawa/weather_set", weather="Clear", lockWeather=True))[:400]
        log["midday"] = _set_midday(s)
        for cid, col, kind, rect in G.cells():
            got = s.stage(station=rect, things=_things(cid, kind, cid == "A1"), terrain=_terrain(cid, kind))
            log["cells"][cid] = {"rect": rect, "kind": kind, "made": len(dict(got or {}))}
            print("STAGED %s %s %s" % (cid, kind, rect), flush=True)
        for cid, col, kind, (x0, z0, _w, _h) in G.cells():
            if kind == "broad":
                lx, lz, lw, lh = G.BROAD_LIGHT
                r = s.raw("jawa/map_fire", action="start", rect="%d,%d,%d,%d" % (x0 + lx, z0 + lz, lw, lh), fireSize=1.0)
                log["cells"][cid]["lit"] = str(r)[:300]
        done, saved = 0, None
        for t in SAMPLES:
            K.play(s, t - done)
            done = t
            if t == SMALL_LIT_AT:
                for cid, col, kind, (x0, z0, _w, _h) in G.cells():
                    if kind == "small":
                        r = s.raw("jawa/map_fire", action="start", rect="%d,%d,3,3" % (x0 + 8, z0 + 20), fireSize=0.6)
                        log["cells"][cid]["lit"] = str(r)[:300]
                continue
            got = reach(s)
            log["samples"][t] = got
            print("READING +%d %s" % (t, json.dumps({k: (v.get("reach") if isinstance(v, dict) else v) for k, v in got.items()})),
                  flush=True)
            kinds = {cid: kind for cid, _c, kind, _r in G.cells()}
            broad = [v.get("reach") for k, v in got.items() if isinstance(v, dict) and kinds[k] == "broad"]
            if broad and all(isinstance(b, int) and b >= LONG_ENOUGH for b in broad):
                break
        log["weather_now"] = str(s.raw("jawa/weather_get"))[:300]
        log["clock_now"] = str(s.raw("jawa/time_clock"))[:400]
        s.raw("rimworld/save_game", saveName=RAW_SAVE)
        saved = done
        log["saved"] = {"name": RAW_SAVE, "tick": saved}
        print("SAVED %s at +%d" % (RAW_SAVE, saved), flush=True)
        folder = s.run_dir
    with open(os.path.join(folder, "second_look_stage.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=str)
    print("LOG %s" % os.path.join(folder, "second_look_stage.json"))


if __name__ == "__main__":
    main()
