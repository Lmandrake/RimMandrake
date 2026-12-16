"""Stage Ignition's ember look for his eyes and a fresh judge (item RIMMANDRAKE_IGNITION_EMBERS_PORT_THE_LOOK_HE_APPROVED_AT_11:
his look of 11:00 AM PST 2026-12-15 at the mock-up, and his rulings of 9:42, 9:54 and 10:57 AM PST that day). Not a test of
any bar: its raw calls stamp the run EXPLORED. The bar ember_look is read from these captures by judge_beside.py.

One station of 64 x 40 cells on the game's stage map, soil, clear sky held; the wind toward +x (bearing 0):
  1 START  (x 0..26,  z 2..12)   the grass tufts of station 1 with no campfire: the ground before any ember
  1 AFTER  (x 0..26,  z 14..26)  a campfire at (4,20) and five 2 x 3 grass tufts downwind (east) across its row, 2 bare cells apart
  2        (x 28..34, z 15..21)  a closed granite room, roofed (RM_IgnitionFixture_RoofFiveSquare), a campfire inside
  3        (x 38..50, z 18)      a torch lamp, a brazier (both throw embers) and a fueled stove (throws none)
  4 START  (x 53..57, z 3..7)    a penned muffalo, not burning
  4 AFTER  (x 53..57, z 17..21)  a penned muffalo set alight (RM_IgnitionFixture_AttachFire)
  5        (x 2..20, z 30..35)   the catch: a 6 x 6 grass field lit at one cell of its west edge in the night gale (one
                                 start, so one fire-start mark: six lit cells drew six stacked marks), a bare break of
                                 3 cells (x 8..10), then three 2 x 3 dry grass tufts downwind. A campfire's ember lands too
                                 cool to light grass in all but rare landings (its catch chance 1 - exp(-0.95 heat^4 fl) is
                                 about 0.002 at hearth heat 0.2; the Steve1 run of 2026-12-15 saw 8 landings, none lit), so a
                                 grass fire's hotter embers make the catch, as sc_embers' bank does across its 3-cell break
Order: midday calm (no ember lands) -> midday gale (some land, on tufts only) -> night calm -> night gale -> the
muffalo lit -> the catch field lit, played in short steps until an ember lights a tuft, paused at that step so the
flare and the young flame stand in the frame -> signs, paused, saved as IGNITION_EMBER_LOOK_20261215_C (never unpaused
after). Every capture is the on-screen frame (screen=True): the off-screen render showed no light (sc_embers' note of 2026-12-15).

    python3 src/RimMandrake/Utils/scene.py accept src/RimMandrake/Ignition/northstar/ember_look.py --game <game>
With EMBER_LOOK_LOAD=1 set, it only loads the saved look (for judge_beside.py capture and look).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import ash_cover_look as A  # noqa: E402  (its K_find helper)

SIZE = (64, 40)
SAVE = "IGNITION_EMBER_LOOK_20261215_C"   # _B (Steve1, 2026-12-15) had no catch; run 1 had no tuft on the flight axis
HEARTH = (4, 20)
# 2 x 3 grass tufts across the flight axis (z 19..21; the campfire stands on z 20), 2 bare cells between them, so a landing
# lights one tuft and direct spread does not walk the row (run 1 put every tuft off the axis: no flight could land)
TUFTS_AFTER = [(x, 19) for x in (7, 11, 15, 19, 23)]
TUFTS_START = [(x, z - 14) for x, z in TUFTS_AFTER]
ROOM = (28, 15)                      # the room's south-west wall corner; 7 x 7 walls, 5 x 5 inside
ROOM_HEARTH = (31, 18)
TORCH, BRAZIER, STOVE = (38, 18), (43, 18), (48, 18)
BEAST_AFTER, BEAST_START = (55, 19), (55, 5)
WIND_AT = (62, 38)
A_RECT, ROOM_RECT, ROW_RECT = (0, 12, 28, 16), (24, 10, 16, 16), (34, 10, 20, 16)
BEAST_RECT = (48, 12, 16, 14)
FIELD = [(x, z) for x in range(2, 8) for z in range(30, 36)]        # the catch field
FIELD_START = (2, 32)                                               # its one lit cell
TUFTS_CATCH = [(x, 31) for x in (11, 15, 19)]                       # beyond the bare break x 8..10
CATCH_RECT = (0, 27, 28, 12)
CATCH_STEP, CATCH_MAX = 4, 3600      # ticks between looks for a catch (a flare fades in about 0.3 s), and the last look
SHOW = "comp<RM_IgnitionMapComponent>.emberShow."
NEEDS_MODS = []


def _tuft(c):
    return [(c[0] + i, c[1] + j) for i in (0, 1) for j in (0, 1, 2)]


def _ring(c):
    return [(c[0] + dx, c[1] + dz) for dz in (-1, 0, 1) for dx in (-1, 0, 1) if (dx, dz) != (0, 0)]


def _room_walls():
    x0, z0 = ROOM
    return [(x, z) for x in range(x0, x0 + 7) for z in range(z0, z0 + 7) if x in (x0, x0 + 6) or z in (z0, z0 + 6)]


def _set_hour(s, hour):
    clock = s.raw("jawa/time_clock")
    game_t, abs_t = A.K_find(clock, "ticksGame"), A.K_find(clock, "ticksAbs")
    lon = A.K_find(s.raw("jawa/time_date_at"), "longitude")
    if lon is None or abs_t is None or game_t is None:
        return {"hour": hour, "state": "clock not read"}
    local = int(abs_t) + int(60000 * float(lon) / 360.0)
    delta = (int(hour * 2500) - local % 60000) % 60000
    s.raw("jawa/time_set_ticks", ticks=int(game_t) + delta, timeException=True,
          why="Ignition ember look: %s light for the pictures" % ("night" if hour >= 20 or hour < 5 else "day"))
    return {"hour": hour, "delta": delta}


def _wind(s, rd, script):
    x, z = rd.at(WIND_AT)
    s.raw("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="All")
    s.act.place(script, (x, z))
    print("WIND %s" % script, flush=True)


def _refuel(s, rd, defs):
    x, z = rd.at((0, 0))
    got = s.raw("jawa/list_things", rect="%d,%d,%d,%d" % (x, z, SIZE[0], SIZE[1]), limit=200)
    things = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("def") in defs or o.get("defName") in defs:
                things.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(got)
    out = []
    for t in things:
        tid = t.get("id") or t.get("thingId")
        out.append((t.get("def") or t.get("defName"), str(s.raw("jawa/thing_refuel", thingId=tid, amount=30))[:120]))
    print("REFUEL %s" % out, flush=True)
    return out


def _counts(s, rd, tag):
    vals = {}
    for f in ("Arcs", "Duds", "Touchdowns"):   # Count is a property, refused by the reviewed read list
        try:
            v = s.read("map", SHOW + f)
            vals[f] = getattr(v, "v", None) if getattr(v, "state", "") == "ok" else "unread: %s" % getattr(v, "detail", "")
        except Exception as e:
            vals[f] = "unread: %s: %s" % (type(e).__name__, e)
    lit = rd.cells("lit." + tag, "emberLitTick", [c for t in TUFTS_AFTER for c in _tuft(t)])
    room_lit = rd.cells("roomlit." + tag, "emberLitTick", [(x, z) for x in range(ROOM[0] - 3, ROOM[0] + 10)
                                                             for z in range(ROOM[1] - 3, ROOM[1] + 10)])
    start_lit = rd.cells("startlit." + tag, "emberLitTick", [c for t in TUFTS_START for c in _tuft(t)])
    n = lambda r: sum(1 for v in (r.get("v") or []) if isinstance(v, (int, float)) and v >= 0) if r.get("state") == K.OK else "unread"  # noqa: E731
    vals.update(tufts_ember_lit=n(lit), round_room_ember_lit=n(room_lit), start_tufts_ember_lit=n(start_lit))
    print("READING %s %s" % (tag, json.dumps(vals)), flush=True)
    rd.put("count." + tag, K.ok(vals))
    return vals


def _shots(rd, tag, which):
    for key, rect in which:
        try:
            sh = rd.s.shot(rect=rd.rect(rect), name="ember_look_%s_%s" % (tag, key), screen=True)
            rd.r["shot.%s.%s" % (tag, key)] = K.ok(getattr(sh, "path", None))
        except Exception as e:
            rd.r["shot.%s.%s" % (tag, key)] = K.unread("%s: %s" % (type(e).__name__, e))
        print("SHOT %s.%s %s" % (tag, key, rd.r["shot.%s.%s" % (tag, key)]), flush=True)


def _sign(rd, cell, key, name, look, decide):
    x, z = rd.at(cell)
    clean = lambda t: " ".join(str(t).replace("|", "/").split())  # noqa: E731
    title = "SIGN %s %s" % (key, clean(name))
    body = "\\n".join(["%s  %s" % (key, clean(name)), "", "LOOK: %s" % clean(look), "DECIDE: %s" % clean(decide)])
    return "%d|%d|%s|%s" % (x, z, title, body)


def _catch(s, rd):
    """Light one cell of the catch field in the held gale; play CATCH_STEP ticks at a time until an ember lights a tuft
    (emberLitTick >= 0), then stop there, paused: the flare and the young flame are in the frame. -> the readings."""
    s.act.place("Fire", rd.at(FIELD_START))
    cells = [c for t in TUFTS_CATCH for c in _tuft(t)]
    played, lit = 0, []
    while played < CATCH_MAX:
        K.play(s, CATCH_STEP)
        played += CATCH_STEP
        got = rd.cells("catch.lit", "emberLitTick", cells)
        lit = [(c, v) for c, v in zip(cells, got.get("v") or []) if isinstance(v, (int, float)) and v >= 0]
        if lit:
            break
    land = dict(zip(cells, rd.cells("catch.land", "emberLandTick", cells).get("v") or []))
    spread = dict(zip(cells, rd.cells("catch.spread", "spreadLitTick", cells).get("v") or []))
    vals = {"played": played, "ember_lit": [[c[0], c[1], v, land.get(c), spread.get(c)] for c, v in lit],
            "columns": "station x, z, emberLitTick, emberLandTick, spreadLitTick"}
    print("READING catch %s" % json.dumps(vals), flush=True)
    rd.put("count.catch", K.ok(vals))
    _shots(rd, "night_catch", [("catch", CATCH_RECT)])
    return vals


def collect(s, rd):
    s.raw("jawa/weather_set", weather="Clear", lockWeather=True)
    print("DAY %s" % _set_hour(s, 11.0), flush=True)
    things = {
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Calm", at=WIND_AT),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(26, 2)),
        "hearth": dict(thing="Campfire", at=HEARTH),
        "tufts": dict(thing="Plant_Grass", at=[c for t in TUFTS_AFTER + TUFTS_START for c in _tuft(t)]),
        "room": dict(thing="Wall", at=_room_walls(), stuff="BlocksGranite"),
        "roof": dict(thing="RM_IgnitionFixture_RoofFiveSquare", at=(ROOM[0] + 1, ROOM[1] + 1)),
        "room_hearth": dict(thing="Campfire", at=ROOM_HEARTH),
        "torch": dict(thing="TorchLamp", at=TORCH),
        "brazier": dict(thing="Brazier", at=BRAZIER, stuff="BlocksGranite"),
        "stove": dict(thing="FueledStove", at=STOVE),
        "pen_after": dict(thing="Wall", at=_ring(BEAST_AFTER), stuff="BlocksGranite"),
        "pen_start": dict(thing="Wall", at=_ring(BEAST_START), stuff="BlocksGranite"),
        "catch_grass": dict(thing="Plant_Grass", at=FIELD + [c for t in TUFTS_CATCH for c in _tuft(t)]),
    }
    K.stage(s, rd, station=dict(size=SIZE, margin=4), things=things,
            terrain={"soil": dict(rect=(0, 0, SIZE[0], SIZE[1]), terrain="Soil")},
            cast={"beast": dict(kind="Muffalo", at=BEAST_AFTER), "beast_start": dict(kind="Muffalo", at=BEAST_START)})
    print("ORIGIN %s SIZE %s" % (rd.origin, SIZE), flush=True)
    _refuel(s, rd, {"Campfire", "TorchLamp", "Brazier", "FueledStove"})
    everything = [("campfire", A_RECT), ("room", ROOM_RECT), ("torch_brazier_stove", ROW_RECT)]
    K.play(s, 600)
    _counts(s, rd, "day_calm")
    _shots(rd, "day_calm", everything)
    _wind(s, rd, "RM_IgnitionFixture_WindScript_Gale")
    K.play(s, 600)
    _counts(s, rd, "day_gale")
    _shots(rd, "day_gale", everything)
    print("NIGHT %s" % _set_hour(s, 22.0), flush=True)
    _wind(s, rd, "RM_IgnitionFixture_WindScript_Calm")
    K.play(s, 600)
    _counts(s, rd, "night_calm")
    _shots(rd, "night_calm", everything)
    _wind(s, rd, "RM_IgnitionFixture_WindScript_Gale")
    K.play(s, 600)
    _counts(s, rd, "night_gale")
    _shots(rd, "night_gale", everything)
    s.act.place("RM_IgnitionFixture_AttachFire", rd.at((BEAST_AFTER[0], BEAST_AFTER[1] + 2)))
    K.play(s, 150)
    _counts(s, rd, "night_pawn")
    _shots(rd, "night_pawn", [("burning_pawn", BEAST_RECT)])
    _catch(s, rd)
    signs = [
        _sign(rd, (1, 3), "1", "campfire tufts START", "the grass tufts as they stood before any ember: nothing burns here",
              "compare with 1 AFTER"),
        _sign(rd, (1, 15), "1", "campfire tufts AFTER", "unpause: in the gale embers rise and wink out; now and then one arcs "
              "east, glows on the ground and lights a tuft; in calm none lands", "do the embers read as the mock-up you approved?"),
        _sign(rd, (28, 24), "2", "closed roofed room", "a campfire in a closed roofed room: its embers rise straight up and "
              "ignore the gale outside", "do they ignore the wind?"),
        _sign(rd, (38, 21), "3", "torch lamp brazier stove", "torch lamp and brazier throw embers; the fueled stove throws none",
              "right sources?"),
        _sign(rd, (52, 3), "4", "burning muffalo START", "the muffalo before it burns", "compare with 4 AFTER"),
        _sign(rd, (52, 23), "4", "burning muffalo AFTER", "a burning muffalo throws embers", "does it read?"),
        _sign(rd, (1, 37), "5", "the catch", "a grass fire in the gale: its embers arc over the bare break; one landed on a "
              "tuft, flared and lit a young flame (paused at that moment)", "does the catch read as the mock-up's?"),
    ]
    print("SIGNS %s" % str(s.raw("jawa/review_sign", action="clear", prefix="SIGN "))[:160], flush=True)
    print("SIGNS %s" % str(s.raw("jawa/review_sign", action="place", ops="\n".join(signs)))[:300], flush=True)
    s.raw("rimworld/pause_game", pause=True)
    print("SAVE %s" % str(s.raw("rimworld/save_game", saveName=SAVE))[:200], flush=True)
    print("SAVED %s" % SAVE, flush=True)


def main():
    import scene
    game = scene.LAUNCH.get("game") or K.GAME
    con = K.standard_contract("Ignition ember look (a look save, no bar)", ["hearth"], ticks=1)
    needs = {"mods": [K.S.MOD] + list(NEEDS_MODS)}
    if os.environ.get("EMBER_LOOK_LOAD"):
        needs["map"] = SAVE
        with scene.open(game, contract=con, needs=needs) as s:
            # Standard calm extinguishes the saved catch before the judge can see it.
            s.raw("jawa/quiet_site", action="calm", clear=False, minutes=240, weather="Clear")
            print("LOADED %s" % SAVE, flush=True)
        return
    needs["calm"] = "standard"
    needs["map"] = K.stage_save(game)
    with scene.open(game, contract=con, needs=needs) as s:
        rd = K.Reader(s)
        collect(s, rd)
        print("READINGS %s" % json.dumps({k: v for k, v in rd.r.items() if k.startswith(("count.", "shot."))}), flush=True)


if __name__ == "__main__":
    main()
