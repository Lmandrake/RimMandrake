"""Ignition scene sc_settings, bar settings: "A player can switch off individual Ignition effects and keep playing after
switching them all off."

FEATURE is None: no single switch is this scene's plant. The scene's whole session is a SETTINGS OVERLAY with several
entries (scene_contracts/open.md needs["overlay"]), so this module runs itself (`run()` below) instead of common.run,
which plants one `<FEATURE>_off` entry only:
  green   overlay "ignition_all_off": every one of the 13 effect switches of RM_IgnitionSettings False (13 entries)
  plants  overlay "all_off_but_<switch>": the same with ONE switch left on (12 entries), for each switch in LIVE_PLANTS.
          The left-on effect's row must FAIL and the others hold: the live plant proves each row can see its effect,
          and that the other switches stay off independently of it.
Staged: steady wind toward +x (RM_IgnitionFixture_WindScript_Steady); a granite wall run with a wooden wall and two
wood-log stacks against its west face, set alight by vanilla flame damage (three Flame hits each); a campfire; a
powered electric stove (a vanometric power cell beside it; the "working installed equipment"); a colonist three cells
south of the fire held by a player-order Wait job; after the late sample a hot blast (RM_IgnitionFixture_HotBlast) far
from the fire with hay beside it. Samples: pre (+60), early (+60 after the flame hits), late (+2400), blast (+120).
Rows (each a clause of the scene's expect or control):
  staged_overlay      the 8 switches no live plant leaves on read False (static:RimMandrake.Ignition.RM_IgnitionSettings)
  staged_campfire     the campfire has fuel;  staged_stove  the stove's power cell is beside it (powered before anything is lit; the scene waits for the net)
  vanilla_fire_burns  the flame-lit wooden wall keeps losing hit points (vanilla fire burns in all-off)
  campfire_burns      the campfire's fuel falls (vanilla refuelable fire)
  orders_work         the colonist runs the player-ordered Wait job at each sample (ordinary controls)
  equipment_usable    the electric stove is powered at the late sample (equipment still usable)
  embers_off          no ember flight launched (moving fire and embers off)
  weather_off         no fire-weather column over the fire
  hot_wall_off        the granite wall beside the fire has no far-face heat
  smoke_off           no head-height smoke in the cells around the fire
  air_harmless        the colonist beside the fire has no lung dose and an unchanged Sight factor (harmful air off, not
                      only its renderer)
  shimmer_off         no shimmer over the campfire and none over the working stove
  residue_off         no ash on the burning log cells and no soot beside the fire
  sky_off             the sky is not tinted
  blast_off           the hot blast adds no handled notice, no soot and does not light the hay beside it
Not a row: "buried goods recoverable" and "restored settings without duplication, off and back on in one save" (a
session overlay is fixed at open; these need a mid-session settings change, which the act verbs do not have: left to
the live settings-UI walk); "defaults visible" (each other heat/fire scene's green run is a defaults session); the
vanilla gas and aiming baselines (no vanilla gas or aiming is staged here); the copied earlier save (the scene opens a
fresh map). Left to the fresh judge's look (shots): a plain vanilla fire with no Ignition draw.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_settings.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_settings.py --plant all_off_but_movingFireEnabled
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "settings", "sc_settings", None
STATION = dict(size=(30, 22), margin=4)
# vanilla defs this scene stages, each read in the game's own Data/*/Defs XML on 2026-12-02 (RimSage was not available):
# Wall, BlocksGranite, WoodLog (stuff and item), Campfire, ElectricStove, VanometricPowerCell, Hay, Colonist (PawnKind),
# Wait (JobDef), Flame (DamageDef)
VANILLA_VERIFIED = {"PowerConduit", "Fire", "Wall", "BlocksGranite", "WoodLog", "Campfire", "ElectricStove", "VanometricPowerCell", "Hay",
                    "Colonist", "Wait", "Flame"}
# the 13 effect switches (Source/RM_IgnitionSettings.cs, all default true)
SWITCHES = ("windEnabled", "movingFireEnabled", "fireWeatherEnabled", "fireOrdersEnabled", "hotWallsEnabled",
            "smokeAndVentilationEnabled", "breathingAndEyesEnabled", "smokeCoverEnabled", "gasDriftAndFansEnabled",
            "blastAftermathEnabled", "ashEnabled", "redSunEnabled", "shimmerEnabled")
# the switches a live plant may leave on: each has an effect this scene stages and a row that reads it
LIVE_PLANTS = ("movingFireEnabled", "hotWallsEnabled", "smokeAndVentilationEnabled", "blastAftermathEnabled",
               "shimmerEnabled")
OTHERS = tuple(f for f in SWITCHES if f not in LIVE_PLANTS)
STONE_X, FIRE_Z = 12, 11
WOOD_WALL, LOGS = (11, FIRE_Z), [(11, FIRE_Z - 1), (11, FIRE_Z + 1)]
AROUND = [(10, FIRE_Z), (10, FIRE_Z - 1), (10, FIRE_Z + 1), (11, FIRE_Z - 2), (11, FIRE_Z + 2), (9, FIRE_Z)]
WATCHER = (11, FIRE_Z + 3)
CAMPFIRE, STOVE, CELL = (5, 4), (22, 4), (25, 4)
BLAST, BLAST_HAY = (22, 16), (24, 16)


def overlay(left_on=None):
    """The session's settings overlay: every effect switch off, except `left_on` (a live plant)."""
    name = "all_off_but_%s" % left_on if left_on else "ignition_all_off"
    return {"name": name, "entries": [{"typeName": S.SETTINGS, "field": f, "value": "False"}
                                      for f in SWITCHES if f != left_on]}


# the wait for the stove's power before the flame. POWER_WAIT is a hang guard: a stove that never connects would hold the
# scene; 10 x the longest connection measured (within 2520 ticks of staging, live pass 7: late read powered)
POWER_STEP, POWER_WAIT = 60, 25200


def contract():
    return K.standard_contract("all Ignition effects off: vanilla fire, orders and equipment keep working, no effect shows",
                               ["stone[0]", "stone[6]"])


def stage_trial(s, rd):
    K.stage(s, rd, station=STATION, things={
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
        "stone": dict(thing="Wall", stuff="BlocksGranite", at=[(STONE_X, FIRE_Z - 3 + i) for i in range(7)]),
        "woodwall": dict(thing="Wall", stuff="WoodLog", at=WOOD_WALL),
        "logs": dict(thing="WoodLog", at=LOGS),
        "campfire": dict(thing="Campfire", at=CAMPFIRE),
        "stove": dict(thing="ElectricStove", at=STOVE),
        "cell": dict(thing="VanometricPowerCell", at=CELL),
        # wired, not left to auto-connect (repair 2026-12-03, b8: the stove read unpowered at pre and early; it had in b5)
        "wire": dict(thing="PowerConduit", at=(CELL[0] - 1, CELL[1])),   # the one free cell between stove and cell
        "hay": dict(thing="Hay", at=BLAST_HAY),
    }, cast={"watcher": dict(kind="Colonist", at=WATCHER)})


def read_trial(s, rd):
    s.act.job("watcher", "Wait", cell=rd.at(WATCHER))
    K.play(s, 60)
    # the stove's power, before anything is lit: in a freshly loaded game the net connected later than +60 and +120
    # (live pass 7, 2026-12-04: pre and early read unpowered, late powered), so wait for it in steps, and keep the wait
    waited = 0
    while True:
        on = rd.read("pre.stove_on", "stove", "comp<CompPowerTrader>.powerOnInt")
        powered = on["state"] == K.OK and on["v"] is True
        if powered or waited >= POWER_WAIT:
            break
        K.play(s, POWER_STEP)
        waited += POWER_STEP
    rd.r["pre.stove_wait"] = K.ok(waited)
    if not powered:
        K.final_run(s, contract())
        return
    for f in OTHERS:
        rd.read("static." + f, "static:" + S.SETTINGS, f)
    rd.read("pre.campfire_fuel", "campfire", "comp<CompRefuelable>.fuel")
    rd.read("pre.job", "watcher", "jobs.curJob.def.defName")
    rd.map_field("pre.embers", "emberLaunched")
    for target in ("woodwall", "logs[0]", "logs[1]"):
        for _ in range(3):
            s.act.damage(target, 5, kind="Flame")
    # a vanilla flame on the wall and the logs: flame damage alone attaches no fire to a building or an item (vanilla
    # DamageWorker_Flame: TryAttachFire), so the wall stopped at -15 (repair 2026-12-03: 180 / 180)
    for cell in [WOOD_WALL] + LOGS:
        s.act.place("Fire", rd.at(cell))
    K.play(s, 60)
    rd.read("early.wall_hp", "woodwall", "HitPoints")
    rd.read("early.job", "watcher", "jobs.curJob.def.defName")
    K.play(s, 2400)
    rd.read("late.wall_hp", "woodwall", "HitPoints")
    rd.read("late.campfire_fuel", "campfire", "comp<CompRefuelable>.fuel")
    rd.read("late.stove_on", "stove", "comp<CompPowerTrader>.powerOnInt")
    rd.read("late.job", "watcher", "jobs.curJob.def.defName")
    rd.map_field("late.embers", "emberLaunched")
    rd.map_field("late.column", "columnStrength")
    rd.map_field("late.far_heat", "wallFarHeat", (STONE_X, FIRE_Z))
    rd.cells("late.smoke", "smokeHead", AROUND)
    rd.read("late.dose", "watcher", S.comp("RM_CompBreathingWatch", "dose"))
    rd.read("late.sight", "watcher", S.comp("RM_CompBreathingWatch", "sightFactor"))
    rd.cells("late.shimmer", "shimmer", [CAMPFIRE, STOVE])
    rd.cells("late.ash", "ashDepth", LOGS)
    rd.cells("late.soot", "sootDepth", AROUND)
    rd.map_field("late.sky", "skyRedness")
    rd.map_field("late.notices", "blastNotices")
    rd.shot("shot.late", (0, 0, 30, 22), "settings_all_off_late")
    s.act.place("RM_IgnitionFixture_HotBlast", rd.at(BLAST))
    K.play(s, 120)
    rd.map_field("blast.notices", "blastNotices")
    rd.map_field("blast.soot", "sootDepth", (BLAST[0] + 1, BLAST[1]))
    rd.map_field("blast.hay_lit", "blastLitTick", BLAST_HAY)
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    R.staged("staged_overlay", "the switches no live plant leaves on read off",
             lambda *v: all(x is False for x in v), *["static." + f for f in OTHERS])
    R.staged("staged_campfire", "the campfire has fuel", lambda f: f > 0, "pre.campfire_fuel")
    R.staged("staged_stove", "the stove is powered by the cell beside it before anything is lit (the scene waits for the "
             "net, up to %d ticks; the second reading is the wait)" % POWER_WAIT, lambda on, waited: on is True,
             "pre.stove_on", "pre.stove_wait")
    R.check("vanilla_fire_burns", "the flame-lit wooden wall keeps losing hit points", lambda e, l: l < e,
            "early.wall_hp", "late.wall_hp")
    R.check("campfire_burns", "the campfire's fuel falls", lambda a, b: b < a, "pre.campfire_fuel", "late.campfire_fuel")
    R.check("orders_work", "the colonist runs the player-ordered Wait job at every sample",
            lambda *v: all(x == "Wait" for x in v), "pre.job", "early.job", "late.job")
    R.check("equipment_usable", "the electric stove is still powered", lambda on: on is True, "late.stove_on")
    R.check("embers_off", "no ember flight was launched during the scene (emberLaunched counts since load: the scene "
            "reads its own rise)", lambda a, b: b - a == 0, "pre.embers", "late.embers")
    R.check("weather_off", "no fire-weather column stands over the fire", lambda c: c == 0, "late.column")
    R.check("hot_wall_off", "the granite wall beside the fire has no far-face heat", lambda h: h == 0, "late.far_heat")
    R.check("smoke_off", "no head-height smoke around the fire", lambda v: all(x == 0 for x in v), "late.smoke")
    R.check("air_harmless", "the colonist beside the fire has no lung dose and an unchanged Sight factor",
            lambda d, s: d == 0 and s == 1, "late.dose", "late.sight")
    R.check("shimmer_off", "no shimmer over the campfire or the working stove", lambda v: all(x == 0 for x in v),
            "late.shimmer")
    R.check("residue_off", "no ash on the burning logs' cells and no soot around the fire",
            lambda a, s: all(x == 0 for x in a) and all(x == 0 for x in s), "late.ash", "late.soot")
    R.check("sky_off", "the sky is not tinted", lambda r: r == 0, "late.sky")
    R.check("blast_off", "the hot blast adds no handled notice, lays no soot and does not light the hay",
            lambda a, b, s, t: b == a and s == 0 and t == -1, "late.notices", "blast.notices", "blast.soot", "blast.hay_lit")
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
GOOD = dict({"static." + f: False for f in OTHERS}, **{
    "pre.campfire_fuel": 20.0, "pre.stove_on": True, "pre.stove_wait": 60, "pre.job": "Wait", "pre.embers": 21429,
    "early.wall_hp": 180, "early.job": "Wait",
    "late.wall_hp": 120, "late.campfire_fuel": 19.6, "late.stove_on": True, "late.job": "Wait",
    "late.embers": 21429, "late.column": 0.0, "late.far_heat": 0.0, "late.smoke": [0.0] * len(AROUND),
    "late.dose": 0.0, "late.sight": 1.0, "late.shimmer": [0.0, 0.0], "late.ash": [0.0, 0.0],
    "late.soot": [0.0] * len(AROUND), "late.sky": 0.0, "late.notices": 0,
    "blast.notices": 0, "blast.soot": 0.0, "blast.hay_lit": -1,
})
PLANTS = {
    # the moving-fire switch does not reach embers: embers ride on with it off
    "embers_ride_on": {"late.embers": 21432},
    # shimmer off only hides it from one draw path: the stove still wavers
    "shimmer_display_only": {"late.shimmer": [0.0, 0.4]},
    # all-off breaks vanilla fire: the wall stops burning and the campfire stops consuming fuel
    "all_off_breaks_vanilla_fire": {"late.wall_hp": 180, "late.campfire_fuel": 20.0},
    # all-off breaks ordinary controls: the ordered job is dropped
    "orders_broken": {"early.job": "", "late.job": ""},
    # only the smoke renderer is off: the air still harms
    "renderer_only_air": {"late.dose": 0.3, "late.sight": 0.8},
    # the blast aftermath still runs with its switch off
    "blast_still_handled": {"blast.notices": 1, "blast.soot": 0.5, "blast.hay_lit": 2600},
    # the stove loses power when Ignition is off (equipment not usable)
    "equipment_dead": {"late.stove_on": False},
    # coupled toggles: hot walls off also leaves the far face heated by a shared path
    "hot_wall_coupled": {"late.far_heat": 12.0},
}


def run():
    """`scene.py accept .../sc_settings.py [--plant all_off_but_<switch>]`: common.run with this scene's multi-entry
    overlay (green: all 13 switches off; a plant: one of LIVE_PLANTS left on)."""
    import scene
    planted = scene.plant()
    left_on = None
    if planted:
        if not planted.startswith("all_off_but_") or planted[len("all_off_but_"):] not in LIVE_PLANTS:
            raise scene.Refused("BAD_ARGS", "this scene plants only all_off_but_<one of %s>" % ", ".join(LIVE_PLANTS))
        left_on = planted[len("all_off_but_"):]
    game = scene.LAUNCH.get("game") or K.GAME
    # the game's stage save, as common.run asks: in its own fresh process the game stands at the menu (live pass 7)
    needs = {"mods": [S.MOD], "map": K.MAP or K.stage_save(game), "calm": "standard", "overlay": overlay(left_on)}
    con = contract()
    with scene.open(game, contract=con, needs=needs) as s:
        rd = K.Reader(s)
        collect(s, rd)
        folder = s.run_dir
    rows = decide(rd.r)
    with open(os.path.join(folder, "readings.json"), "w", encoding="utf-8") as f:
        json.dump({"scene": SCENE, "bar": BAR, "plant": planted, "overlay": needs["overlay"]["name"], "readings": rd.r,
                   "rows": rows}, f, indent=1, default=str)
    for row in rows:
        print("%-10s %s  %s" % (row["verdict"], row["id"], row["text"]))
    v = scene.judge(folder, checks=rows)
    print(v)
    out = getattr(v, "outcome", None) or (v.get("outcome") if isinstance(v, dict) else None)
    sys.exit(0 if out == "SUCCESS" else 1)


if __name__ == "__main__":
    run()
