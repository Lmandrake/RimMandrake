"""Stage Ignition's fallen ash for a look (item RIMMANDRAKE_IGNITION_ASH_VANISHES_LIVE_FIX; his words at the 0.2.0 walk,
ArchBig, 2026-12-12: "The ash FALL still adds ash that is then rapidly also removed ... WAY more ash needs to stack up on
the map and cover things"). Not a test of any bar: its raw calls stamp the run EXPLORED.

One station of 50 x 28 cells on the game's stage map, at midday under a clear sky held for the whole run (no rain):
  west (x 0..23)  sc_ash's ground: the point ash fall (RM_IgnitionFixture_AshPlumeWhole, +0..+6000) under the turning
                  wind (TurnNorth), the roofed lane on granite stubs, loose stacks A, B, C under the fall and R under the
                  roof, grass, a seedling and a bush.
  east (x 26..49) sc_ash_storm's ground: an open path with stacks A (Steel) and B (WoodLog), the roofed lane with R.
Then, after the point fall has ended: a map-wide fall in a gale (RM_IgnitionFixture_AshFall and _WindScript_Gale, the
fixtures he spawns at the walk's Ash storm station) for STORM ticks, both removed, and the map left alone for REST ticks.

It prints a READING line at each sample: the ash depth and the drawn cover step (RM_AshKernel.CoverLevel) of a few exposed
cells, and the number of ash filth things in the station, so the reading answers "does the ash leave the ground after a fall
ends?" on the game. It saves three looks:
  IGNITION_ASH_COVER_PLUME_ENDED  the point fall just over (+6600)
  IGNITION_ASH_COVER_STORM        the storm blowing (STORM ticks into it)
  IGNITION_ASH_COVER_LATER        REST ticks after the storm was removed, no rain and no sweep

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\ash_cover_look.py --game Steve1
With ASH_COVER_LOAD=<one of the three saves> set, it only loads that save (for judge_beside.py capture and look).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_ash as P  # noqa: E402
import sc_ash_storm as T  # noqa: E402

SIZE = (50, 28)
EAST = 26                                    # the storm ground's x offset in the station
STORM = 1800                                 # 30 air steps of gale: sc_ash_storm's path buries within about 34 (StormLoft)
REST = 9000                                  # 2.5 game hours with no fall, no rain and no sweep
SAVES = ("IGNITION_ASH_COVER_PLUME_ENDED", "IGNITION_ASH_COVER_STORM", "IGNITION_ASH_COVER_LATER")
# exposed cells read at each sample (station cells): the plume's east ring, A's cell, and the storm's open path
WATCH = {"plume_E1": P.RING["E"][0], "plume_E3": P.RING["E"][2], "plume_N1": P.RING["N"][0], "plume_A": P.PAY["A"][1],
         "storm_path0": (EAST + T.PATH[0][0], T.PATH[0][1]), "storm_path3": (EAST + T.PATH[3][0], T.PATH[3][1]),
         "storm_open": (EAST + 20, 18), "plume_far": (20, 22)}
VISIBLE, BURY, LEVELS = 0.03, 0.35, 12       # HeatAshSky.AshVisibleDepth, RM_AshKernel.BuryDepth, .CoverLevels


def cover_level(d):
    """RM_AshKernel.CoverLevel, for the printed reading (the C# is the decider; this only labels the number)."""
    if d is None or d < VISIBLE:
        return 0
    a = max(0.25, min(1.0, (min(1.0, d / BURY)) ** 0.5))
    return max(1, int(round(a * LEVELS)))


def _set_midday(s):
    clock = s.raw("jawa/time_clock")
    game_t = K_find(clock, "ticksGame")
    abs_t = K_find(clock, "ticksAbs")
    where = s.raw("jawa/time_date_at")
    lon = K_find(where, "longitude")
    if lon is None or abs_t is None or game_t is None:
        return {"midday": "clock not read"}
    local = int(abs_t) + int(60000 * float(lon) / 360.0)
    delta = (int(11.0 * 2500) - local % 60000) % 60000
    s.raw("jawa/time_set_ticks", ticks=int(game_t) + delta, timeException=True,
          why="Ignition ash cover look: midday light for the pictures")
    return {"delta": delta}


def K_find(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            got = K_find(v, key)
            if got is not None:
                return got
    if isinstance(obj, list):
        for v in obj:
            got = K_find(v, key)
            if got is not None:
                return got
    return None


def sample(s, rd, tag, t):
    rd.cells("%s.depth" % tag, "ashDepth", list(WATCH.values()))
    got = rd.r["%s.depth" % tag]
    vals = got["v"] if got["state"] == K.OK else [None] * len(WATCH)
    parts = ["%s=%s/L%d" % (k, "?" if v is None else "%.3f" % v, cover_level(v)) for k, v in zip(WATCH, vals)]
    filth = s.raw("jawa/list_things", defName="Filth_Ash",
                  rect="%d,%d,%d,%d" % (rd.origin[0], rd.origin[1], SIZE[0], SIZE[1]), limit=1)
    n = K_find(filth, "countMatched")
    print("READING %s +%d %s ash_filth_things=%s" % (tag, t, " ".join(parts), n), flush=True)


def collect(s, rd):
    print("MIDDAY %s" % _set_midday(s), flush=True)
    s.raw("jawa/weather_set", weather="Clear", lockWeather=True)
    things = {"w%d" % i: dict(thing="Wall", at=c, stuff="BlocksGranite") for i, c in enumerate(P.WALLS)}
    things.update({
        "plume": dict(thing="RM_IgnitionFixture_AshPlumeWhole", at=P.SRC),
        "wind": dict(thing="RM_IgnitionFixture_WindScript_TurnNorth", at=(1, 24)),
        "roof": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=P.ROOF),
        "grass": dict(thing="Plant_Grass", at=P.GRASS), "seedling": dict(thing="Plant_Potato", at=P.SEED),
        "bush": dict(thing="Plant_Bush", at=P.BUSH),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=P.HOME_CLEAR),
        "home_clear_e": dict(thing="RM_IgnitionFixture_OutsideHome", at=(EAST + T.HOME_CLEAR[0], T.HOME_CLEAR[1])),
        "roof_e": dict(thing="RM_IgnitionFixture_RoofLaneWhole", at=(EAST + T.ROOF[0], T.ROOF[1])),
    })
    for i, c in enumerate(T.WALLS):
        things["we%d" % i] = dict(thing="Wall", at=(EAST + c[0], c[1]), stuff="BlocksGranite")
    for k, (d, c) in P.PAY.items():
        things["p" + k] = dict(thing=d, at=c)
    for k, (d, c) in T.PAY.items():
        things["q" + k] = dict(thing=d, at=(EAST + c[0], c[1]))
    K.stage(s, rd, station=dict(size=SIZE, margin=4), things=things,
            terrain={"soil": dict(rect=(0, 0, SIZE[0], SIZE[1]), terrain="Soil")})
    print("ORIGIN %s SIZE %s" % (rd.origin, SIZE), flush=True)
    t = 0
    for step in (1500, 1500, 1500, 1500, 600):
        K.play(s, step)
        t += step
        sample(s, rd, "plume", t)
    rd.shot("shot.plume_ended", (0, 0, 24, 26), "ash_cover_plume_ended")
    s.raw("rimworld/save_game", saveName=SAVES[0])
    print("SAVED %s at +%d" % (SAVES[0], t), flush=True)
    # the storm: his fixtures at the walk's Ash storm station; the turning wind goes first (one wind script at a time)
    x, z = rd.at((1, 24))
    print("WIND REMOVED %s" % str(s.raw("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="All"))[:200], flush=True)
    s.act.place("RM_IgnitionFixture_AshFall", rd.at((EAST + 2, 20)))
    s.act.place("RM_IgnitionFixture_WindScript_Gale", rd.at((EAST + 1, 20)))
    for step in (600, 600, 600):
        K.play(s, step)
        t += step
        sample(s, rd, "storm", t)
    rd.shot("shot.storm", (0, 0, SIZE[0], SIZE[1]), "ash_cover_storm")
    s.raw("rimworld/save_game", saveName=SAVES[1])
    print("SAVED %s at +%d" % (SAVES[1], t), flush=True)
    x, z = rd.at((EAST + 1, 20))
    gone = s.raw("jawa/destroy_batch", rects="%d,%d,2,1" % (x, z), categories="All")
    print("STORM REMOVED %s" % str(gone)[:200], flush=True)
    for step in (1500,) * (REST // 1500):
        K.play(s, step)
        t += step
        sample(s, rd, "rest", t)
    rd.shot("shot.later", (0, 0, SIZE[0], SIZE[1]), "ash_cover_later")
    s.raw("rimworld/save_game", saveName=SAVES[2])
    print("SAVED %s at +%d" % (SAVES[2], t), flush=True)


def recover(s, after):
    """Play the recovery on the loaded look and stop paused (for judge_beside.py capture; sc_ash_cover's swept and rained
    states). sweep: a colonist spawned beside stack A's mound is ordered to sweep it (RM_SweepAsh). rain: vanilla rain at full
    rate from RM_IgnitionFixture_RainWhole for 4500 ticks (sc_ash's K5 reads at +4500)."""
    rd = K.Reader(s)
    rd.origin = (1, 1)   # the stage map's station corner (ORIGIN printed by the run that saved these looks)
    if after == "rain":
        s.act.place("RM_IgnitionFixture_RainWhole", rd.at((1, 1)))
        K.play(s, 4500)
        print("RAINED 4500", flush=True)
        return
    if after != "sweep":
        raise SystemExit("ASH_COVER_AFTER is sweep or rain, not %r" % (after,))
    a = rd.at(P.PAY["A"][1])
    r = s._call("jawa/spawn_pawn", kindDef="Colonist", x=a[0] + 2, z=a[1], faction="player", count=1)
    made = ((r or {}).get("readBack") or {}).get("made") or []
    pid = str(made[0]["id"]) if made and made[0].get("id") else None
    if not pid:
        raise SystemExit("no sweeper was spawned: %s" % str(r)[:300])
    pid = pid.split(":", 1)[-1]
    import scene_cast   # the fixed cast: a known-good adult, so no random backstory, trait or age disables the sweep
    scene_cast.fix(lambda tool, **a: s._call(tool, **a), pid)
    print("SWEEPER %s at %s" % (pid, (a[0] + 2, a[1])), flush=True)
    got = s.raw("jawa/ordered_job", pawnId=pid, jobDef="RM_SweepAsh", targetAX=a[0], targetAZ=a[1], waitTicks=0)
    print("ORDER %s" % str(got)[:300], flush=True)
    for _ in range(12):
        K.play(s, 300)
        job = s.raw("jawa/list_pawns")
        print("SWEEP +300 %s" % str(job)[:160], flush=True)


def main():
    import scene
    game = scene.LAUNCH.get("game") or "Steve1"
    con = K.standard_contract("Ignition ash cover look: a point fall and a storm, then rest (a look save, no bar)",
                              ["w0"], ticks=1)
    load = os.environ.get("ASH_COVER_LOAD")
    if load:
        # load one kept look for the judge (judge_look_scenes.json sc_ash_cover) and change nothing on it
        if load not in SAVES:
            raise SystemExit("ASH_COVER_LOAD names none of %s" % (SAVES,))
        needs = {"mods": [K.S.MOD] + list(P.NEEDS_MODS), "map": load, "calm": "standard"}
        after = os.environ.get("ASH_COVER_AFTER")   # "sweep" or "rain": the recovery the bar asks for, played on the kept look
        with scene.open(game, contract=con, needs=needs) as s:
            print("LOADED %s" % load, flush=True)
            if after:
                recover(s, after)
        return
    needs = {"mods": [K.S.MOD] + list(P.NEEDS_MODS), "map": K.stage_save(game), "calm": "standard"}
    with scene.open(game, contract=con, needs=needs) as s:
        rd = K.Reader(s)
        collect(s, rd)
        for k, v in rd.r.items():
            if k.startswith("shot."):
                print("SHOT %s %s" % (k, v), flush=True)


if __name__ == "__main__":
    main()
