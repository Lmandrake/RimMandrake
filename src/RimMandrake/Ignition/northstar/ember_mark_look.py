"""Stage Ignition's embers in flight and its three fire-start marks for a look (items
RIMMANDRAKE_IGNITION_EMBERS_AND_START_MARKS_LIVE_FIX and the user's words at the 0.2.0 walk, ArchBig, 2026-12-12: embers read
as green seeds; no fire-start mark found). Not a test of any bar: its raw calls stamp the run EXPLORED.

One station of 34 x 40 cells on the game's stage map, midday, clear sky held:
  south (z 0..15)  sc_fire_start_mark's ground: three 6x4 grass patches lit at +30 by lightning, a hot blast and a declared
                   device, under the steady wind. Marks are placed once each fire is large.
  north (z 20..39) a 9 x 9 grass patch (x 4..12, z 24..32) lit on one tick under the held gale (the heat lane of sc_embers),
                   so embers fly east over bare soil.
Two looks are saved:
  IGNITION_EMBER_MARK_LOOK_MARKS   the fires burned out (marks stand over the ash; the lit fires first shot at +1830)
  IGNITION_EMBER_MARK_LOOK_EMBERS  the gale patch burning with at least three cells of flights aloft, paused

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\ember_mark_look.py --game Steve2
With EMBER_MARK_LOAD=<one of the two saves> set, it only loads that save (for judge_beside.py capture and look).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import sc_fire_start_mark as M  # noqa: E402
import ash_cover_look as A  # noqa: E402  (its midday and K_find helpers)

SIZE = (34, 40)
NORTH = 20                                   # the embers' z offset in the station
PATCH = (4, NORTH + 4, 9, 9)                 # the gale patch
SAVES = ("IGNITION_EMBER_MARK_LOOK_MARKS", "IGNITION_EMBER_MARK_LOOK_EMBERS")
BURN_STEP, BURN_LIMIT = 600, 30000
NEEDS_MODS = []


def _cells(r):
    return [(r[0] + i, r[1] + j) for j in range(r[3]) for i in range(r[2])]


def _fires(s, rd):
    got = s.raw("jawa/list_things", defName="Fire",
                rect="%d,%d,%d,%d" % (rd.origin[0], rd.origin[1], SIZE[0], SIZE[1] // 2), limit=1)
    return A.K_find(got, "countMatched")


def collect(s, rd):
    print("MIDDAY %s" % A._set_midday(s), flush=True)
    s.raw("jawa/weather_set", weather="Clear", lockWeather=True)
    grass = [(x, z) for cx, cz in M.PATCHES.values() for x in range(cx, cx + 6) for z in range(cz - 1, cz + 3)]
    things = {
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(17, 8)),
        "home_clear_n": dict(thing="RM_IgnitionFixture_OutsideHome", at=(17, NORTH + 8)),
        "grass": dict(thing="Plant_Grass", at=grass),
        "grass_n": dict(thing="Plant_Grass", at=_cells(PATCH)),
    }
    K.stage(s, rd, station=dict(size=SIZE, margin=4), things=things,
            terrain={"soil": dict(rect=(0, 0, SIZE[0], SIZE[1]), terrain="Soil")})
    print("ORIGIN %s SIZE %s" % (rd.origin, SIZE), flush=True)
    K.play(s, 30)
    with s.act.batch() as b:
        b.place("RM_IgnitionFixture_LightningFire", rd.at(M.PATCHES["L"]))
        b.place("RM_IgnitionFixture_HotBlast", rd.at(M.PATCHES["B"]))
        b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((M.PATCHES["D"][0] - 1, M.PATCHES["D"][1])))
    K.play(s, 1800)
    rd.map_field("diag.marks_at_1830", "fireStartMarksPlaced")
    print("READING marks_at_1830 %s" % rd.r["diag.marks_at_1830"], flush=True)
    rd.shot("shot.marks_burning", (0, 0, 34, 16), "ember_mark_marks_burning")
    waited = 0
    while waited < BURN_LIMIT:
        n = _fires(s, rd)
        print("READING south_fires +%d %s" % (waited, n), flush=True)
        if n == 0:
            break
        K.play(s, BURN_STEP)
        waited += BURN_STEP
    K.play(s, 60)
    rd.shot("shot.marks_out", (0, 0, 34, 16), "ember_mark_marks_burned_out")
    s.raw("rimworld/save_game", saveName=SAVES[0])
    print("SAVED %s" % SAVES[0], flush=True)
    # embers: one wind script at a time, so the steady wind goes before the gale comes
    x, z = rd.at((1, 1))
    print("WIND REMOVED %s" % str(s.raw("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="All"))[:200], flush=True)
    s.act.place("RM_IgnitionFixture_WindScript_Gale", rd.at((1, NORTH + 1)))
    K.play(s, 300)
    with s.act.batch() as b:
        for c in _cells(PATCH):
            b.place("Fire", rd.at(c))
    downwind = [(x, z) for x in range(14, 34) for z in range(NORTH, SIZE[1])]
    best = 0
    for k in range(40):
        K.play(s, 30)
        got = rd.cells("emb.over", "emberOver", downwind)
        n = sum(1 for v in (got.get("v") or []) if v) if got.get("state") == K.OK else -1
        print("READING embers +%d aloft_cells=%s" % (30 * (k + 1), n), flush=True)
        best = max(best, n)
        if n >= 3 and k >= 3:
            break
    rd.shot("shot.embers", (0, NORTH, 34, 20), "ember_mark_embers")
    s.raw("rimworld/save_game", saveName=SAVES[1])
    print("SAVED %s aloft_cells=%s best=%s" % (SAVES[1], n, best), flush=True)


def main():
    import scene
    game = scene.LAUNCH.get("game") or "Steve2"
    con = K.standard_contract("Ignition embers and fire-start marks look (a look save, no bar)", ["home_clear"], ticks=1)
    load = os.environ.get("EMBER_MARK_LOAD")
    needs = {"mods": [K.S.MOD] + list(NEEDS_MODS), "calm": "standard"}
    if load:
        if load not in SAVES:
            raise SystemExit("EMBER_MARK_LOAD names none of %s" % (SAVES,))
        needs["map"] = load
        with scene.open(game, contract=con, needs=needs):
            print("LOADED %s" % load, flush=True)
        return
    needs["map"] = K.stage_save(game)
    with scene.open(game, contract=con, needs=needs) as s:
        rd = K.Reader(s)
        collect(s, rd)
        for k, v in rd.r.items():
            if k.startswith("shot."):
                print("SHOT %s %s" % (k, v), flush=True)


if __name__ == "__main__":
    main()
