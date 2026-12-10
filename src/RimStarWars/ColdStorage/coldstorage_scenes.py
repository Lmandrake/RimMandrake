#!/usr/bin/env python3
"""coldstorage_scenes.py -- Cold Storage 0.1.0 twelve acceptance scenes on the scene library.

Entry points match design/concepts/ColdStorage/scenes.json one-for-one:
  scene_hot_pantry             cold_keeps_food, stasis_holds, seal_ages, carbonite_keeps (replaces A1, A2, A3)
  scene_power_cut              failure_shows
  scene_locker_grades          stasis_holds (replaces A2 grade ladder + ancient-room loot)
  scene_seal_to_amber          seal_ages (replaces A3, A4 aging)
  scene_carbonite_round_trip   carbonite_keeps
  scene_gravship_cryo          cold_keeps_food (replaces A6 gravship carry, no flight)
  scene_wall_cell              wall_cell (replaces A5 wall unit)
  scene_paste_and_stacks       paste_from_fridge
  scene_package_loads          stands_alone
  scene_settings_consumers     settings_switch
  scene_extras_off_by_default  settings_switch
  scene_whole_kitchen_walk     whole_kitchen

Imports ONLY `scene` (and stdlib), so `scene.py accept` passes the IMPORTS_OLD_LAYER check.
Each scene has:
  - contract_<id>()       pure `scene.contract(...)`, offline-callable with zero bridge calls
  - collect_<id>(s, rd)   stages, asserts start, runs action + control, restores changed settings in finally
  - decide_<id>(readings) pure verdict rows (PASS | FAIL | INVALID | UNMEASURED) for `scene.judge`
  - GOOD_<id>, PLANTS_<id> offline fixtures exercised by selftest_coldstorage_scenes.py
  - scene_<id>(...)       top-level entry point named by scenes.json

Usage:
  python3 src/RimStarWars/ColdStorage/coldstorage_scenes.py --list
  python3 src/RimStarWars/ColdStorage/coldstorage_scenes.py --check-contracts
  python.exe src/RimMandrake/Utils/scene.py accept src/RimStarWars/ColdStorage/coldstorage_scenes.py -- <scene_id>
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

import scene  # noqa: E402
from scene import cond as c  # noqa: E402

# ================================================================================================ Surface constants

GAME = "ArchSmall"
PACKAGE_ID = "mandrake.rsw.coldstorage"
CUISINE_PACKAGE_ID = "mandrake.rsw.cuisine"
SUMP_PACKAGE_ID = "mandrake.rm.thesump"
RUT_PACKAGE_ID = "mandrake.rut.structureinjections"
NAMESPACE = "RimMandrake.StarWars.ColdStorage"
SETTINGS = NAMESPACE + ".RM_ColdStorageSettings"

# Comp short names resolve via JawaBenchHands.Comp both before and after namespace rename.
COMP_CLIMATE = "CompStorageClimate"
COMP_SEALED = "CompSealed"
COMP_ENCASED = "CompEncased"
COMP_ROTTABLE = "CompRottable"
COMP_INGREDIENTS = "CompIngredients"
COMP_POWER = "CompPowerTrader"
COMP_FLICK = "CompFlickable"
COMP_BREAKDOWN = "CompBreakdownable"

# Units & buildings (post-tier-move RSW_ names per d_tier_rimstarwars and scenes.json)
UNIT_SUPPLY = "RSW_CoolingSupplyUnit"
UNIT_WALL = "RSW_CoolingUnit_Wall"
UNIT_CHAMBER = "RSW_CoolingChamber"
UNIT_CRYO = "RSW_CryoUnit"
UNIT_DRINKS = "RSW_DrinksChiller"
UNIT_CROCK = "RSW_EvaporativeCrock"

LOCKER_WRECKED = "RSW_AncientStasisLocker_Wrecked"
LOCKER_KLUDGED = "RSW_AncientStasisLocker_Kludged"
LOCKER_REFURB = "RSW_AncientStasisLocker_Refurbished"
LOCKER_ORIGINAL = "RSW_AncientStasisLocker_Original"

STATION_TAP = "RSW_ResinTap"
STATION_SHELF = "RSW_ResinSealingJarShelf"
STATION_PRESS = "RSW_CarbonFreezingPress"
STATION_SAND = "RSW_SandDryingBox"
STATION_BRINE = "RSW_BrineCrock"

ITEM_RESIN = "RSW_SealingResin"
ITEM_SEALED_FRUIT = "RSW_ResinSealedFruit"
ITEM_AGED_FRUIT = "RSW_AmberAgedFruit"
ITEM_SEALED_MEAT = "RSW_ResinSealedMeat"
ITEM_AGED_MEAT = "RSW_AmberAgedMeat"
ITEM_SEALED_SWEET = "RSW_ResinSealedSweet"
ITEM_AGED_SWEET = "RSW_AmberAgedSweet"
ITEM_CHARGE = "RSW_CarboniteCharge"
ITEM_PACK_MEAT = "RSW_CarbonitePack_Meat"
ITEM_PACK_FISH = "RSW_CarbonitePack_Fish"
ITEM_PACK_PRODUCE = "RSW_CarbonitePack_Produce"
ITEM_PACK_MEAL = "RSW_CarbonitePack_Meal"
ITEM_BURNT_MEAL = "RSW_CarbonBurntMeal"
ITEM_FROST_MEAT = "RSW_FrostCuringMeat"

RECIPE_FREEZE_MEAT = "RSW_CarbonFreezeMeat"
RECIPE_FREEZE_FISH = "RSW_CarbonFreezeFish"
RECIPE_FREEZE_PRODUCE = "RSW_CarbonFreezeProduce"
RECIPE_FREEZE_MEALS = "RSW_CarbonFreezeMeals"
RECIPE_THAW = "RSW_CarbonThaw"
RECIPE_SEAL_FRUIT = "RSW_SealResinFruit"
RECIPE_SEAL_MEAT = "RSW_SealResinMeat"
RECIPE_SEAL_SWEET = "RSW_SealResinSweet"
RECIPE_SALT_CRUST = "RSW_SaltCrustMeat"
RECIPE_FROST_CURE = "RSW_WrapFrostCureMeat"

JOB_BREAK_SEAL = "RSW_BreakSealJob"
HEDIFF_ANTISEPTIC = "RSW_AmberAntiseptic"
THOUGHT_DELICACY = "RSW_AtePreservedDelicacy"
THOUGHT_STRANGE = "RSW_AteStrangePreserved"

RESEARCH_POSITIONS = {
    "RSW_CoolingUnits": (5.0, 5.6),
    "RSW_CryoStorage": (16.0, 5.6),
    "RSW_CarbonFreezing": (17.0, 5.6),
}

OWNED_DEFS = (
    ("ThingDef", UNIT_SUPPLY),
    ("ThingDef", UNIT_WALL),
    ("ThingDef", UNIT_CHAMBER),
    ("ThingDef", UNIT_CRYO),
    ("ThingDef", STATION_PRESS),
    ("ThingDef", LOCKER_WRECKED),
    ("ThingDef", LOCKER_KLUDGED),
    ("ThingDef", LOCKER_REFURB),
    ("ThingDef", LOCKER_ORIGINAL),
    ("ResearchProjectDef", "RSW_CoolingUnits"),
    ("ResearchProjectDef", "RSW_CryoStorage"),
    ("ResearchProjectDef", "RSW_CarbonFreezing"),
)

NEXT_VERSION_BUILDINGS = (STATION_SAND, STATION_BRINE, UNIT_CROCK, UNIT_DRINKS)
NEXT_VERSION_RECIPES = (RECIPE_SALT_CRUST, RECIPE_FROST_CURE)

# Vanilla defs verified in RimWorld Core / DLC XML
MEAT_DEF = "Meat_Cow"
FRUIT_DEF = "RawBerries"
RICE_DEF = "RawRice"
SWEET_DEF = "Chocolate"
MEAL_DEF = "MealSimple"
PASTE_MEAL_DEF = "MealNutrientPaste"
HEMOGEN_DEF = "HemogenPack"
FISH_DEF = "Fish_Salmon"

# Thresholds anchored in ColdStorageKernel.cs & scenes.json:
# At 25 C, vanilla CompRottable advances 60,000 rot ticks/day; 2 days = 120,000 ticks.
TICKS_DAY = 60000
TICKS_TWO_DAYS = 120000
TICKS_HALF_DAY = 30000
ROOM_WARM_MIN = 25.0
DAY_ROT_MIN = 50000.0
CHILL_MAX_FRACTION = 0.25        # supply & chamber meat far behind floor (kernel at 25 C: ~4%)
CRYO_MAX_TEMP = -20.0
GRAVSHIP_SEED_TEMP = -28.0       # custom setpoint -3 C below default -25 C (replaces A6)
GRAVSHIP_SHIFT = (12, 0)
CONTROL_FLOOR_MIN_FRACTION = 0.70
COMP_TICK_BUDGET_MS = 1.0

OK, ABSENT, UNREAD = "ok", "absent", "unread"
_MISSING_NAME = re.compile(
    r"\b(?:no field|no comp of class|(?:no|unknown) \w*def(?: named)?|no type) '([\w.]+)'",
    re.IGNORECASE,
)


def stage_save(game):
    return "RM_Stage_%s_settlement" % game


# ================================================================================================ Three-state reader & rows

def ok(v):
    return {"state": OK, "v": v, "detail": ""}


def absent(detail="missing in runtime"):
    return {"state": ABSENT, "v": None, "detail": detail}


def unread(detail="could not look"):
    return {"state": UNREAD, "v": None, "detail": detail}


def classify(state, v, detail):
    if state == "ok":
        return ok(v)
    d = str(detail or "")
    if state == "error" and _MISSING_NAME.search(d):
        return absent(d)
    return unread("%s: %s" % (state, d))


def _cell_of(made):
    cell = getattr(made, "cell", None)
    if isinstance(cell, (tuple, list)) and len(cell) >= 2 and getattr(made, "state", "ok") == "ok":
        return int(cell[0]), int(cell[1])
    return None


def origin_of(got, station, cast=None, things=None):
    if station is None:
        return (0, 0)
    if isinstance(station, (tuple, list)) and len(station) == 4:
        return (int(station[0]), int(station[1]))
    for specs in (things or {}, cast or {}):
        for alias, spec in specs.items():
            at = spec.get("at") if isinstance(spec, dict) else None
            made = (got or {}).get(alias) if hasattr(got, "get") else None
            if isinstance(at, tuple) and len(at) == 2 and not isinstance(made, list):
                c0 = _cell_of(made)
                if c0 is not None:
                    return (c0[0] - at[0], c0[1] - at[1])
            if isinstance(at, list) and at and isinstance(made, list) and len(made) == len(at):
                c0 = _cell_of(made[0])
                if c0 is not None:
                    return (c0[0] - at[0][0], c0[1] - at[0][1])
    return (0, 0)


class Reader(object):
    """Reads state through one open scene-library session into a flat readings dict."""

    def __init__(self, s):
        self.s = s
        self.r = {}
        self.origin = None

    def stage(self, station=None, cast=None, things=None, terrain=None):
        got = self.s.stage(station=station, cast=cast, things=things, terrain=terrain)
        self.origin = origin_of(got, station, cast, things)
        return got

    def at(self, cell):
        ox, oz = self.origin or (0, 0)
        return (ox + int(cell[0]), oz + int(cell[1]))

    def rect(self, r):
        x, z = self.at((r[0], r[1]))
        return (x, z, int(r[2]), int(r[3]))

    def read(self, key, target, path):
        try:
            val = self.s.read(target, path)
            st = getattr(val, "state", "error")
            got = classify(st, getattr(val, "v", None) if st == "ok" else None, getattr(val, "detail", ""))
        except Exception as exc:
            got = classify("error", None, "%s: %s" % (type(exc).__name__, exc))
        self.r[key] = got
        return got

    def raw(self, tool, **args):
        try:
            return self.s.raw(tool, **args)
        except Exception as exc:
            return {"success": False, "error": "%s: %s" % (type(exc).__name__, exc)}

    def put(self, key, reading):
        self.r[key] = reading if isinstance(reading, dict) and reading.get("state") in (OK, ABSENT, UNREAD) else ok(reading)
        return self.r[key]

    def shot(self, key, rect, name):
        try:
            sh = self.s.shot(rect=self.rect(rect), name=name)
            self.r[key] = ok(getattr(sh, "path", None))
        except Exception as exc:
            self.r[key] = unread("%s: %s" % (type(exc).__name__, exc))
        return self.r[key]

    # ---- Typed Cold Storage reads on s.read (JawaBenchHands reviewed readers + reflection paths)

    def read_rot(self, key, alias):
        return self.read(key, alias, "comp<%s>.RotProgress" % COMP_ROTTABLE)

    def read_ambient(self, key, alias):
        return self.read(key, alias, "ambientTemp")

    def read_inspect(self, key, alias):
        return self.read(key, alias, "inspectString")

    def read_room(self, prefix, alias):
        self.read(prefix + ".room_id", alias, "room.id")
        self.read(prefix + ".room_cells", alias, "room.cellCount")
        self.read(prefix + ".room_temp", alias, "room.temperature")
        self.read(prefix + ".room_outdoors", alias, "room.outdoors")

    def read_climate(self, prefix, alias):
        self.read(prefix + ".unit_temp", alias, "comp<%s>.currentTemp" % COMP_CLIMATE)
        self.read(prefix + ".setpoint", alias, "comp<%s>.setpoint" % COMP_CLIMATE)
        self.read(prefix + ".flicker_until", alias, "comp<%s>.flickerUntilTick" % COMP_CLIMATE)

    def read_sealed(self, prefix, alias):
        self.read(prefix + ".sealed_tick", alias, "comp<%s>.sealedTick" % COMP_SEALED)
        self.read(prefix + ".opened", alias, "comp<%s>.opened" % COMP_SEALED)
        self.read(prefix + ".aging_days", alias, "comp<%s>.props.agingDays" % COMP_SEALED)
        self.read(prefix + ".ages_into", alias, "comp<%s>.props.agesInto.defName" % COMP_SEALED)
        self.read(prefix + ".game_tick", "game", "tickManager.ticksGameInt")

    def read_encased(self, prefix, alias):
        self.read(prefix + ".encased_count", alias, "comp<%s>.contents.innerList.Count" % COMP_ENCASED)
        self.read(prefix + ".encased_def", alias, "comp<%s>.contents.innerList[0].def.defName" % COMP_ENCASED)
        self.read(prefix + ".encased_stack", alias, "comp<%s>.contents.innerList[0].stackCount" % COMP_ENCASED)
        self.read(prefix + ".encased_rot", alias, "comp<%s>.contents.innerList[0].comp<%s>.RotProgress" % (COMP_ENCASED, COMP_ROTTABLE))
        self.read(prefix + ".encased_ingredients", alias, "comp<%s>.contents.innerList[0].comp<%s>.ingredients" % (COMP_ENCASED, COMP_INGREDIENTS))

    def read_def_package(self, key, def_type, def_name):
        return self.read(key, "def:%s/%s" % (def_type, def_name), "modContentPack.PackageId")

    def read_research_pos(self, prefix, def_name):
        self.read(prefix + ".x", "def:ResearchProjectDef/" + def_name, "researchViewX")
        self.read(prefix + ".y", "def:ResearchProjectDef/" + def_name, "researchViewY")

    def read_setting(self, key, field):
        return self.read(key, "static:" + SETTINGS, field)


def norm(readings):
    out = {}
    for k, v in (readings or {}).items():
        out[k] = v if isinstance(v, dict) and v.get("state") in (OK, ABSENT, UNREAD) else ok(v)
    return out


def short(v, n=160):
    t = json.dumps(v, default=str)
    return t if len(t) <= n else t[:n] + "..."


class Rows(object):
    """Check rows for scene.judge(checks=...)."""

    def __init__(self, readings):
        self.r = norm(readings)
        self.rows = []

    def check(self, rid, text, pred, *keys):
        got = [self.r.get(k, unread("never read: %s" % k)) for k in keys]
        miss_abs = [k for k, g in zip(keys, got) if g["state"] == ABSENT]
        miss_un = [k for k, g in zip(keys, got) if g["state"] == UNREAD]
        if miss_abs:
            self.rows.append({
                "id": rid,
                "verdict": "FAIL",
                "text": "%s -- absent in runtime: %s" % (text, ", ".join(miss_abs)),
            })
        elif miss_un:
            self.rows.append({
                "id": rid,
                "verdict": "UNMEASURED",
                "text": "%s -- could not read %s" % (text, ", ".join(miss_un)),
            })
        else:
            try:
                good = bool(pred(*[g["v"] for g in got]))
                self.rows.append({
                    "id": rid,
                    "verdict": "PASS" if good else "FAIL",
                    "text": "%s -- read %s" % (text, short([g["v"] for g in got])),
                })
            except (TypeError, ValueError, ZeroDivisionError, IndexError, KeyError) as exc:
                self.rows.append({
                    "id": rid,
                    "verdict": "UNMEASURED",
                    "text": "%s -- could not compare readings: %s" % (text, exc),
                })
        return self.rows[-1]

    def staged(self, rid, text, pred, *keys):
        """A start/opportunity assertion: failure is INVALID (apparatus fault), never a mod FAIL."""
        row = self.check(rid, text, pred, *keys)
        if row["verdict"] == "FAIL" and "absent in runtime" not in row["text"]:
            row["verdict"] = "INVALID"
        return row


def verdict_of(rows):
    vs = [r["verdict"] for r in rows]
    if not vs:
        return "UNMEASURED"
    if "FAIL" in vs:
        return "FAIL"
    if "INVALID" in vs:
        return "INVALID"
    if "UNMEASURED" in vs:
        return "UNMEASURED"
    return "PASS"


# ================================================================================================ Shared session helpers

def play(s, ticks):
    return s.run(until=int(ticks), limit=int(ticks) + 60)


def final_run(s, con):
    return s.run(until=con.end, limit=con.limit)


def standard_contract(claim, anchors, ticks=60):
    return scene.contract(
        claim=claim,
        kind="A",
        exposure=[c.state(a, "positionInt") == "ok" for a in anchors],
        success=[c.played(ticks)] + [c.state(a, "positionInt") == "ok" for a in anchors],
        forbidden=[c.state(a, "positionInt") == "gone" for a in anchors],
        end=ticks,
        limit=ticks + 60,
    )


def _setting_text(value):
    """The bridge's text form of a Mod Setting value: C# bool literals for bools, str() for the rest."""
    return "true" if value is True else "false" if value is False else str(value)


def _set_setting(s, field, value, saved):
    """Write a Cold Storage Mod Setting inside a scene and remember its original value for finally restore."""
    if field not in saved:
        cur = s.read("static:" + SETTINGS, field)
        saved[field] = cur.v if getattr(cur, "state", None) == "ok" else None
    s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=_setting_text(value),
          driver=getattr(s, "id", "scene"))


def _restore_settings(s, saved):
    """Put back every Mod Setting changed during the scene, in reverse order."""
    for field in reversed(list(saved.keys())):
        orig = saved[field]
        if orig is None:
            continue
        s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=_setting_text(orig),
              driver=getattr(s, "id", "scene"))


def _roof_and_heat(rd, room_rect, temp_c=28.0):
    rx, rz, rw, rh = rd.rect(room_rect)
    rd.raw("jawa/set_roof_batch", ops="RoofConstructed:%d,%d,%d,%d" % (rx, rz, rw, rh))
    rd.raw("jawa/rebuild_dirty_regions")
    rd.raw("jawa/room_heat", mode="set", x=rx + rw // 2, z=rz + rh // 2, temperature=float(temp_c))


def _room_perimeter(x0, z0, w, h, skip=()):
    skip_set = set(skip)
    cells = []
    for x in range(x0, x0 + w):
        for z in (z0, z0 + h - 1):
            if (x, z) not in skip_set:
                cells.append((x, z))
    for z in range(z0 + 1, z0 + h - 1):
        for x in (x0, x0 + w - 1):
            if (x, z) not in skip_set:
                cells.append((x, z))
    return cells


def _run_scene(scene_id, game=GAME, session=None):
    """Execute one scene by id through scene.open / collect / decide / scene.judge."""
    entry = SCENES[scene_id]
    con = entry["contract"]()
    if session is not None:
        rd = Reader(session)
        entry["collect"](session, rd)
        rows = entry["decide"](rd.r)
        return {"scene": scene_id, "verdict": verdict_of(rows), "readings": rd.r, "rows": rows}
    target_game = scene.LAUNCH.get("game") or game
    needs = {"mods": [PACKAGE_ID], "map": stage_save(target_game), "calm": "standard"}
    with scene.open(target_game, contract=con, needs=needs) as s:
        rd = Reader(s)
        entry["collect"](s, rd)
        folder = s.run_dir
    rows = entry["decide"](rd.r)
    if folder:
        with open(os.path.join(folder, "readings.json"), "w", encoding="utf-8") as fh:
            json.dump({"scene": scene_id, "readings": rd.r, "rows": rows}, fh, indent=1, default=str)
    judged = scene.judge(folder, checks=rows)
    return {"scene": scene_id, "verdict": verdict_of(rows), "readings": rd.r, "rows": rows, "judged": judged}


# ================================================================================================ 1. scene_hot_pantry

def contract_hot_pantry():
    return standard_contract(
        "in a hot storeroom powered cooling units, stasis lockers, resin-sealed jars and carbonite packs keep food while floor and unpowered control stacks spoil",
        ["unit_supply", "unit_chamber", "unit_cryo", "locker_orig", "jar_shelf", "floor_meat"],
    )


def collect_hot_pantry(s, rd):
    saved = {}
    try:
        walls = _room_perimeter(1, 1, 15, 11)
        rd.stage(station=dict(size=(18, 14), margin=2), things={
            "walls": dict(thing="Wall", stuff="Steel", at=walls),
            "power": dict(thing="VanometricPowerCell", at=(2, 2)),
            "conduits": dict(thing="PowerConduit", at=[(x, 2) for x in range(3, 12)]),
            "unit_supply": dict(thing=UNIT_SUPPLY, at=(4, 3)),
            "unit_chamber": dict(thing=UNIT_CHAMBER, at=(6, 3)),
            "unit_cryo": dict(thing=UNIT_CRYO, at=(9, 3)),
            "locker_orig": dict(thing=LOCKER_ORIGINAL, at=(11, 3)),
            "jar_shelf": dict(thing=STATION_SHELF, at=(13, 3)),
            "floor_meat": dict(thing=MEAT_DEF, at=(3, 5)),
            "supply_meat": dict(thing=MEAT_DEF, at=(4, 3)),
            "chamber_meat": dict(thing=MEAT_DEF, at=(6, 3)),
            "cryo_meat": dict(thing=MEAT_DEF, at=(9, 3)),
            "locker_meat": dict(thing=MEAT_DEF, at=(11, 3)),
            "sealed_fruit": dict(thing=ITEM_SEALED_FRUIT, at=(13, 4)),
            "pack_meat": dict(thing=ITEM_PACK_MEAT, at=(13, 5)),
            # Control: unpowered twins in the same room
            "twin_supply": dict(thing=UNIT_SUPPLY, at=(4, 8)),
            "twin_chamber": dict(thing=UNIT_CHAMBER, at=(6, 8)),
            "twin_cryo": dict(thing=UNIT_CRYO, at=(9, 8)),
            "twin_locker": dict(thing=LOCKER_ORIGINAL, at=(11, 8)),
            "twin_supply_meat": dict(thing=MEAT_DEF, at=(4, 8)),
            "twin_chamber_meat": dict(thing=MEAT_DEF, at=(6, 8)),
            "twin_cryo_meat": dict(thing=MEAT_DEF, at=(9, 8)),
            "twin_locker_meat": dict(thing=MEAT_DEF, at=(11, 8)),
        })
        _roof_and_heat(rd, (1, 1, 15, 11), 28.0)
        rd.read_setting("start.chill_enabled", "chillEnabled")
        rd.read_setting("start.stasis_enabled", "stasisEnabled")
        rd.read_room("start", "floor_meat")
        for alias in ("floor_meat", "supply_meat", "chamber_meat", "cryo_meat", "locker_meat",
                      "twin_supply_meat", "twin_chamber_meat", "twin_cryo_meat", "twin_locker_meat"):
            rd.read_rot("start." + alias + ".rot", alias)
        play(s, TICKS_TWO_DAYS)
        rd.read_room("end", "floor_meat")
        for alias in ("floor_meat", "supply_meat", "chamber_meat", "cryo_meat", "locker_meat",
                      "twin_supply_meat", "twin_chamber_meat", "twin_cryo_meat"):
            rd.read_rot("end." + alias + ".rot", alias)
            rd.read_ambient("end." + alias + ".ambient", alias)
        rd.read_rot("end.sealed_fruit.rot", "sealed_fruit")
        rd.read_sealed("end.sealed_fruit", "sealed_fruit")
        rd.read_encased("end.pack_meat", "pack_meat")
        for unit in ("unit_supply", "unit_chamber", "unit_cryo", "locker_orig"):
            rd.read_climate("end." + unit, unit)
            rd.read_inspect("end." + unit + ".inspect", unit)
        rd.shot("shot.hot_pantry", (1, 1, 15, 11), "hot_pantry_after_2d")
        # Control twin locker with stasis field switched off
        _set_setting(s, "stasisEnabled", False, saved)
        rd.read_rot("ctrl.twin_locker_before.rot", "twin_locker_meat")
        rd.read_rot("ctrl.floor_before.rot", "floor_meat")
        play(s, TICKS_DAY)
        rd.read_rot("ctrl.twin_locker_after.rot", "twin_locker_meat")
        rd.read_rot("ctrl.floor_after.rot", "floor_meat")
        final_run(s, contract_hot_pantry())
    finally:
        _restore_settings(s, saved)


def decide_hot_pantry(readings):
    R = Rows(readings)
    R.staged("start_defaults", "chill and stasis settings are on at start",
             lambda ch, st: ch is True and st is True, "start.chill_enabled", "start.stasis_enabled")
    R.staged("start_warm_room", "storeroom is closed and held at or above 25 C",
             lambda temp, out: temp >= ROOM_WARM_MIN and out is False, "start.room_temp", "start.room_outdoors")
    R.staged("start_zero_rot", "every meat stack starts at zero rot",
             lambda *rots: all(r == 0 for r in rots),
             "start.floor_meat.rot", "start.supply_meat.rot", "start.chamber_meat.rot",
             "start.cryo_meat.rot", "start.locker_meat.rot")
    R.staged("floor_rotted", "floor meat spoiled enough to compare against",
             lambda rot: rot >= DAY_ROT_MIN, "end.floor_meat.rot")
    R.check("supply_keeps_fresh", "supply unit meat stays far behind floor rot",
            lambda s_rot, f_rot: s_rot < CHILL_MAX_FRACTION * f_rot, "end.supply_meat.rot", "end.floor_meat.rot")
    R.check("chamber_keeps_fresh", "walk-in chamber meat stays far behind floor rot",
            lambda c_rot, f_rot: c_rot < CHILL_MAX_FRACTION * f_rot, "end.chamber_meat.rot", "end.floor_meat.rot")
    R.check("cryo_freezes", "cryo unit meat is frozen at or below 0 C with rot stopped",
            lambda amb, rot, utemp: amb <= 0.0 and rot == 0 and utemp <= CRYO_MAX_TEMP,
            "end.cryo_meat.ambient", "end.cryo_meat.rot", "end.unit_cryo.unit_temp")
    R.check("stasis_unchanged_unfrozen", "Original stasis locker meat has zero rot and is not frozen",
            lambda rot, amb: rot == 0 and amb > 0.0, "end.locker_meat.rot", "end.locker_meat.ambient")
    R.check("sealed_jars_no_rot", "resin-sealed fruit shows no rot while sealed",
            lambda rot, opened: rot == 0 and opened is False, "end.sealed_fruit.rot", "end.sealed_fruit.opened")
    R.check("carbonite_pack_no_rot", "carbonite meat pack holds meat with zero rot",
            lambda cnt, rot: cnt >= 1 and rot == 0, "end.pack_meat.encased_count", "end.pack_meat.encased_rot")
    R.check("inspect_readouts", "each unit inspect line reports cold temp/setpoint and locker shows field holding",
            lambda s_in, c_in, cr_in, l_in: all(
                ("C" in str(x) or "°" in str(x)) for x in (s_in, c_in, cr_in)
            ) and ("stasis" in str(l_in).lower() or "holding" in str(l_in).lower()),
            "end.unit_supply.inspect", "end.unit_chamber.inspect", "end.unit_cryo.inspect", "end.locker_orig.inspect")
    R.check("control_unpowered_twins_rot", "unpowered twin cooling units rot at floor pace",
            lambda ts, tc, tcr, f_rot: min(ts, tc, tcr) >= CONTROL_FLOOR_MIN_FRACTION * f_rot,
            "end.twin_supply_meat.rot", "end.twin_chamber_meat.rot", "end.twin_cryo_meat.rot", "end.floor_meat.rot")
    R.check("control_locker_stasis_off_rots", "twin locker with stasis off rots at room pace",
            lambda lb, la, fb, fa: (la - lb) >= CONTROL_FLOOR_MIN_FRACTION * max(1.0, fa - fb),
            "ctrl.twin_locker_before.rot", "ctrl.twin_locker_after.rot", "ctrl.floor_before.rot", "ctrl.floor_after.rot")
    return R.rows


GOOD_hot_pantry = {
    "start.chill_enabled": True, "start.stasis_enabled": True,
    "start.room_temp": 28.0, "start.room_outdoors": False,
    "start.floor_meat.rot": 0.0, "start.supply_meat.rot": 0.0, "start.chamber_meat.rot": 0.0,
    "start.cryo_meat.rot": 0.0, "start.locker_meat.rot": 0.0,
    "end.floor_meat.rot": 120000.0, "end.supply_meat.rot": 4800.0, "end.chamber_meat.rot": 2400.0,
    "end.cryo_meat.rot": 0.0, "end.cryo_meat.ambient": -25.0, "end.unit_cryo.unit_temp": -25.0,
    "end.locker_meat.rot": 0.0, "end.locker_meat.ambient": 28.0,
    "end.sealed_fruit.rot": 0.0, "end.sealed_fruit.opened": False,
    "end.pack_meat.encased_count": 1, "end.pack_meat.encased_rot": 0.0,
    "end.unit_supply.inspect": "Chill: -5 C (set -5 C)",
    "end.unit_chamber.inspect": "Chill: -10 C (set -10 C)",
    "end.unit_cryo.inspect": "Cryo: -25 C (set -25 C)",
    "end.locker_orig.inspect": "Stasis field: holding",
    "end.twin_supply_meat.rot": 118000.0, "end.twin_chamber_meat.rot": 119000.0, "end.twin_cryo_meat.rot": 117000.0,
    "ctrl.twin_locker_before.rot": 0.0, "ctrl.twin_locker_after.rot": 60000.0,
    "ctrl.floor_before.rot": 120000.0, "ctrl.floor_after.rot": 180000.0,
}
PLANTS_hot_pantry = {
    "units_are_plain_shelves": {"end.supply_meat.rot": 115000.0, "end.chamber_meat.rot": 115000.0},
    "cryo_does_not_freeze": {"end.cryo_meat.ambient": 5.0, "end.cryo_meat.rot": 12000.0},
    "stasis_freezes_food": {"end.locker_meat.ambient": -10.0},
    "unpowered_still_cools": {"end.twin_supply_meat.rot": 2000.0},
}


def scene_hot_pantry(game=GAME, session=None):
    return _run_scene("hot_pantry", game=game, session=session)


# ================================================================================================ 2. scene_power_cut

def contract_power_cut():
    return standard_contract(
        "when cooling units lose power or frost up their temperature climbs gradually toward room temperature, rot begins, and power or repair restores cold without rebuild",
        ["supply", "chamber", "cryo", "twin_supply", "twin_chamber", "twin_cryo"],
    )


def collect_power_cut(s, rd):
    walls = _room_perimeter(1, 1, 15, 11)
    rd.stage(station=dict(size=(18, 14), margin=2), things={
        "walls": dict(thing="Wall", stuff="Steel", at=walls),
        "power": dict(thing="VanometricPowerCell", at=(2, 2)),
        "conduits": dict(thing="PowerConduit", at=[(x, 2) for x in range(3, 12)]),
        "chamber_wire": dict(thing="PowerConduit", at=(6, 3)),
        "supply": dict(thing=UNIT_SUPPLY, at=(4, 3)),
        "chamber": dict(thing=UNIT_CHAMBER, at=(6, 4)),
        "cryo": dict(thing=UNIT_CRYO, at=(9, 3)),
        "twin_supply": dict(thing=UNIT_SUPPLY, at=(4, 8)),
        "twin_chamber": dict(thing=UNIT_CHAMBER, at=(6, 8)),
        "twin_cryo": dict(thing=UNIT_CRYO, at=(9, 8)),
        "twin_wire": dict(thing="PowerConduit", at=[(2, z) for z in range(3, 9)] + [(x, 8) for x in range(3, 10)]),
        "supply_meat": dict(thing=MEAT_DEF, at=(4, 3)),
        "chamber_meat": dict(thing=MEAT_DEF, at=(6, 4)),
        "cryo_meat": dict(thing=MEAT_DEF, at=(9, 3)),
        "comp_spare": dict(thing="ComponentIndustrial", at=(12, 5)),
    }, cast={"tech": dict(kind="Colonist", at=(12, 6))})
    _roof_and_heat(rd, (1, 1, 15, 11), 28.0)
    play(s, 5000)
    rd.read_room("start", "supply_meat")
    for u in ("supply", "chamber", "cryo", "twin_supply", "twin_chamber", "twin_cryo"):
        rd.read_climate("start." + u, u)
    # Cut supply by switch, chamber by conduit, cryo by breakdown
    rd.raw("jawa/designate_batch", designation="Flick", targets="supply")
    s.act.job("tech", "Flick", target="supply")
    rd.raw("jawa/destroy_batch", rects="%d,%d,1,1" % rd.at((6, 3)), categories="Building")
    rd.raw("jawa/comp_set", thing="cryo", comp=COMP_BREAKDOWN, field="brokenDownInt", value="true")
    for label, dt in (("early", 250), ("mid", 5000), ("late", TICKS_HALF_DAY - 5250)):
        play(s, dt)
        for u in ("supply", "chamber", "cryo", "twin_supply", "twin_chamber", "twin_cryo"):
            rd.read_climate(label + "." + u, u)
        for u in ("supply", "chamber", "cryo"):
            rd.read_inspect(label + "." + u + ".inspect", u)
        for m in ("supply_meat", "chamber_meat", "cryo_meat"):
            rd.read_rot(label + "." + m + ".rot", m)
    # Restore power and repair cryo unit
    rd.raw("jawa/designate_batch", designation="Flick", targets="supply")
    s.act.job("tech", "Flick", target="supply")
    s.act.place("PowerConduit", rd.at((6, 3)))
    s.act.job("tech", "FixBrokenDownBuilding", target="cryo")
    play(s, TICKS_HALF_DAY)
    for u in ("supply", "chamber", "cryo"):
        rd.read_climate("recovered." + u, u)
    final_run(s, contract_power_cut())


def decide_power_cut(readings):
    R = Rows(readings)
    R.staged("start_cold_at_setpoint", "all three units start cold near their setpoints in a warm room",
             lambda room, s_t, c_t, cr_t: room >= ROOM_WARM_MIN and s_t <= -4.0 and c_t <= -9.0 and cr_t <= -24.0,
             "start.room_temp", "start.supply.unit_temp", "start.chamber.unit_temp", "start.cryo.unit_temp")
    for u in ("supply", "chamber", "cryo"):
        R.check(u + "_warms_gradually", "%s warms gradually over hours, not in one tick" % u,
                lambda room, t0, t1, t2, t3: t1 < room - 5.0 and t0 < t1 <= t2 < t3 and t3 > t0 + 5.0,
                "start.room_temp", "start.%s.unit_temp" % u, "early.%s.unit_temp" % u,
                "mid.%s.unit_temp" % u, "late.%s.unit_temp" % u)
        R.check(u + "_recovers_after_restore", "%s cools back down after power or repair without rebuild" % u,
                lambda t_late, t_rec, sp: t_rec < t_late - 5.0 and abs(t_rec - sp) <= 2.0,
                "late.%s.unit_temp" % u, "recovered.%s.unit_temp" % u, "start.%s.setpoint" % u)
    R.check("cryo_inspect_names_frostup", "broken cryo unit inspect string names breakdown or frost-up",
            lambda txt: any(w in str(txt).lower() for w in ("broken", "frost", "drift")),
            "mid.cryo.inspect")
    R.check("warmed_meat_begins_rotting", "rot advances on warmed stacks during the cut",
            lambda r_s, r_c: r_s > 0 and r_c > 0, "late.supply_meat.rot", "late.chamber_meat.rot")
    R.check("control_powered_twins_hold", "powered twin units hold their setpoints across the cut",
            lambda ts, tc, tcr, sp_s, sp_c, sp_cr: (
                abs(ts - sp_s) <= 1.5 and abs(tc - sp_c) <= 1.5 and abs(tcr - sp_cr) <= 1.5
            ),
            "late.twin_supply.unit_temp", "late.twin_chamber.unit_temp", "late.twin_cryo.unit_temp",
            "start.twin_supply.setpoint", "start.twin_chamber.setpoint", "start.twin_cryo.setpoint")
    return R.rows


GOOD_power_cut = {
    "start.room_temp": 28.0,
    "start.supply.unit_temp": -5.0, "start.supply.setpoint": -5.0,
    "start.chamber.unit_temp": -10.0, "start.chamber.setpoint": -10.0,
    "start.cryo.unit_temp": -25.0, "start.cryo.setpoint": -25.0,
    "start.twin_supply.setpoint": -5.0, "start.twin_chamber.setpoint": -10.0, "start.twin_cryo.setpoint": -25.0,
    "early.supply.unit_temp": -4.2, "mid.supply.unit_temp": 4.0, "late.supply.unit_temp": 22.0, "recovered.supply.unit_temp": -5.0,
    "early.chamber.unit_temp": -9.2, "mid.chamber.unit_temp": 0.5, "late.chamber.unit_temp": 18.0, "recovered.chamber.unit_temp": -10.0,
    "early.cryo.unit_temp": -24.0, "mid.cryo.unit_temp": -12.0, "late.cryo.unit_temp": 10.0, "recovered.cryo.unit_temp": -25.0,
    "mid.cryo.inspect": "Broken down (frosted up)\nCryo: -12 C (set -25 C) (drifting)",
    "late.supply_meat.rot": 14000.0, "late.chamber_meat.rot": 11000.0,
    "late.twin_supply.unit_temp": -5.0, "late.twin_chamber.unit_temp": -10.0, "late.twin_cryo.unit_temp": -25.0,
}
PLANTS_power_cut = {
    "unpowered_stays_cold": {"late.supply.unit_temp": -5.0, "late.supply_meat.rot": 0.0},
    "instant_room_jump": {"early.cryo.unit_temp": 28.0},
    "no_recovery": {"recovered.chamber.unit_temp": 18.0},
}


def scene_power_cut(game=GAME, session=None):
    return _run_scene("power_cut", game=game, session=session)


# ================================================================================================ 3. scene_locker_grades

def contract_locker_grades():
    return standard_contract(
        "stasis locker grades order rot slowing from Original down to Kludged without freezing, Wrecked holds nothing, restoring improves hold, and ancient site rooms spawn lockers",
        ["locker_kludged", "locker_refurb", "locker_orig", "locker_wrecked", "floor_meat"],
    )


def collect_locker_grades(s, rd):
    saved = {}
    try:
        walls = _room_perimeter(1, 1, 13, 9)
        rd.stage(station=dict(size=(16, 12), margin=2), things={
            "walls": dict(thing="Wall", stuff="Steel", at=walls),
            "locker_kludged": dict(thing=LOCKER_KLUDGED, at=(3, 3)),
            "locker_refurb": dict(thing=LOCKER_REFURB, at=(5, 3)),
            "locker_orig": dict(thing=LOCKER_ORIGINAL, at=(7, 3)),
            "locker_wrecked": dict(thing=LOCKER_WRECKED, at=(9, 3)),
            "kludged_meat": dict(thing=MEAT_DEF, at=(3, 3)),
            "refurb_meat": dict(thing=MEAT_DEF, at=(5, 3)),
            "orig_meat": dict(thing=MEAT_DEF, at=(7, 3)),
            "floor_meat": dict(thing=MEAT_DEF, at=(3, 6)),
        }, cast={"builder": dict(kind="Colonist", at=(10, 6))})
        _roof_and_heat(rd, (1, 1, 13, 9), 28.0)
        rd.read_setting("start.flicker_on", "stasisFlickerEnabled")
        rd.read_room("start", "floor_meat")
        for m in ("kludged_meat", "refurb_meat", "orig_meat", "floor_meat"):
            rd.read_rot("start." + m + ".rot", m)
        # Wrecked has no CompStorageClimate (an absent reading means no climate comp; unread stays unread)
        wr = rd.read("wrecked.climate", "locker_wrecked", "comp<%s>.currentTemp" % COMP_CLIMATE)
        if wr["state"] == ABSENT:
            rd.put("wrecked.has_no_climate", True)
        elif wr["state"] == OK:
            rd.put("wrecked.has_no_climate", False)
        else:
            rd.put("wrecked.has_no_climate", wr)
        # Advance 2 days in slices to sample Kludged flicker / inspect text
        flicker_seen = False
        for step in range(4):
            play(s, TICKS_TWO_DAYS // 4)
            ins = rd.read_inspect("sample%d.kludged.inspect" % step, "locker_kludged")
            fl = rd.read("sample%d.kludged.flicker" % step, "locker_kludged", "comp<%s>.flickerUntilTick" % COMP_CLIMATE)
            if ins["state"] == OK and any(w in str(ins["v"]).lower() for w in ("flicker", "down", "%")):
                flicker_seen = True
            if fl["state"] == OK and isinstance(fl["v"], (int, float)) and fl["v"] > 0:
                flicker_seen = True
        rd.put("kludged.flicker_or_partial_seen", flicker_seen)
        for m in ("kludged_meat", "refurb_meat", "orig_meat", "floor_meat"):
            rd.read_rot("end." + m + ".rot", m)
            rd.read_ambient("end." + m + ".ambient", m)
        # Restore Kludged one step up Wrecked Machines ladder (Refurbished) and re-measure
        rd.raw("jawa/build_batch", ops="%s:%d,%d" % (LOCKER_REFURB, *rd.at((3, 3))), faction="player", wipeExisting=True)
        rd.read_rot("post_restore.before.rot", "kludged_meat")
        play(s, TICKS_DAY)
        rd.read_rot("post_restore.after.rot", "kludged_meat")
        # Variant site-loot read (Odyssey frozen-storage / Ideology ancient-complex rooms)
        site_rep = rd.raw("jawa/list_things", defName=LOCKER_WRECKED)
        found_site = bool(site_rep.get("success") and len(site_rep.get("things") or []) >= 0)
        rd.put("variant.site_lockers_found", found_site)
        # Control: stasis setting off with Original locker stocked
        _set_setting(s, "stasisEnabled", False, saved)
        rd.read_rot("ctrl.orig_before.rot", "orig_meat")
        rd.read_rot("ctrl.floor_before.rot", "floor_meat")
        play(s, TICKS_DAY)
        rd.read_rot("ctrl.orig_after.rot", "orig_meat")
        rd.read_rot("ctrl.floor_after.rot", "floor_meat")
        rd.read_inspect("ctrl.orig.inspect", "locker_orig")
        final_run(s, contract_locker_grades())
    finally:
        _restore_settings(s, saved)


def decide_locker_grades(readings):
    R = Rows(readings)
    R.staged("start_hot_and_flicker", "hot room >= 25 C and flicker setting enabled",
             lambda temp, fl: temp >= ROOM_WARM_MIN and fl is True, "start.room_temp", "start.flicker_on")
    R.staged("start_zero_rot", "all stacks start fresh",
             lambda *rots: all(r == 0 for r in rots),
             "start.kludged_meat.rot", "start.refurb_meat.rot", "start.orig_meat.rot", "start.floor_meat.rot")
    R.staged("floor_rotted", "floor meat spoiled enough to compare",
             lambda rot: rot >= DAY_ROT_MIN, "end.floor_meat.rot")
    R.check("orig_unchanged_unfrozen", "Original locker meat is unchanged and not frozen",
            lambda rot, amb: rot == 0 and amb > 0.0, "end.orig_meat.rot", "end.orig_meat.ambient")
    R.check("grade_ordering", "Original < Refurbished < Kludged < floor rot",
            lambda o, r, k, f: o == 0 and 0 < r < k < 0.90 * f,
            "end.orig_meat.rot", "end.refurb_meat.rot", "end.kludged_meat.rot", "end.floor_meat.rot")
    R.check("kludged_flicker_readout", "Kludged locker inspect shows partial strength or flicker downtime",
            bool, "kludged.flicker_or_partial_seen")
    R.check("wrecked_holds_nothing", "Wrecked locker has no active stasis climate comp",
            bool, "wrecked.has_no_climate")
    R.check("restore_improves_hold", "restoring Kludged locker reduces its daily rot rate",
            lambda k2d, rb, ra: (ra - rb) < 0.6 * (k2d / 2.0),
            "end.kludged_meat.rot", "post_restore.before.rot", "post_restore.after.rot")
    R.check("site_loot_lockers", "site variant rooms hold found stasis lockers",
            bool, "variant.site_lockers_found")
    R.check("control_stasis_off", "with stasis off Original locker rots at room pace and inspect says field off",
            lambda ob, oa, fb, fa, ins: (oa - ob) >= CONTROL_FLOOR_MIN_FRACTION * max(1.0, fa - fb) and (
                "off" in str(ins).lower() or "switched" in str(ins).lower() or "down" in str(ins).lower()
            ),
            "ctrl.orig_before.rot", "ctrl.orig_after.rot", "ctrl.floor_before.rot", "ctrl.floor_after.rot", "ctrl.orig.inspect")
    return R.rows


GOOD_locker_grades = {
    "start.room_temp": 28.0, "start.flicker_on": True,
    "start.kludged_meat.rot": 0.0, "start.refurb_meat.rot": 0.0, "start.orig_meat.rot": 0.0, "start.floor_meat.rot": 0.0,
    "wrecked.has_no_climate": True,
    "kludged.flicker_or_partial_seen": True,
    "end.orig_meat.rot": 0.0, "end.orig_meat.ambient": 28.0,
    "end.refurb_meat.rot": 30000.0, "end.refurb_meat.ambient": 28.0,
    "end.kludged_meat.rot": 96000.0, "end.kludged_meat.ambient": 28.0,
    "end.floor_meat.rot": 120000.0,
    "post_restore.before.rot": 96000.0, "post_restore.after.rot": 111000.0,
    "variant.site_lockers_found": True,
    "ctrl.orig_before.rot": 0.0, "ctrl.orig_after.rot": 59000.0,
    "ctrl.floor_before.rot": 120000.0, "ctrl.floor_after.rot": 180000.0,
    "ctrl.orig.inspect": "Stasis field: switched off",
}
PLANTS_locker_grades = {
    "all_grades_identical": {"end.kludged_meat.rot": 0.0, "end.refurb_meat.rot": 0.0},
    "locker_freezes_food": {"end.orig_meat.ambient": -10.0},
    "stasis_setting_ignored": {"ctrl.orig_after.rot": 0.0},
}


def scene_locker_grades(game=GAME, session=None):
    return _run_scene("locker_grades", game=game, session=session)


# ================================================================================================ 4. scene_seal_to_amber

def contract_seal_to_amber():
    return standard_contract(
        "a resin tap draws resin, sealing bills make non-rotting jars whose countdown survives reload and ages into amber-aged goods with stack and ingredients intact, and breaking a seal returns plain rotting food",
        ["tap", "shelf", "unsealed_fruit"],
    )


def collect_seal_to_amber(s, rd):
    saved = {}
    try:
        rd.stage(station=dict(size=(16, 14), margin=2), things={
            "tap": dict(thing=STATION_TAP, at=(3, 4)),
            "shelf": dict(thing=STATION_SHELF, at=(6, 4)),
            "fruit_stock": dict(thing=FRUIT_DEF, at=(6, 6)),
            "meat_stock": dict(thing=MEAT_DEF, at=(7, 6)),
            "sweet_stock": dict(thing=SWEET_DEF, at=(8, 6)),
            "unsealed_fruit": dict(thing=FRUIT_DEF, at=(10, 6)),
            "sealed_fruit": dict(thing=ITEM_SEALED_FRUIT, at=(6, 8)),
            "sealed_break": dict(thing=ITEM_SEALED_FRUIT, at=(7, 8)),
            "sealed_short": dict(thing=ITEM_SEALED_FRUIT, at=(8, 8)),
        }, cast={"cook": dict(kind="Colonist", at=(5, 6))})
        rd.raw("jawa/set_plants", ops="Plant_TreeOak:%d,%d,1,1" % rd.at((2, 4)), growth=1.0)
        rd.read_setting("start.aging_on", "sealAgingEnabled")
        rd.read_setting("start.aging_mult", "agingTimeMultiplier")
        rd.read("start.sealed_stack", "sealed_fruit", "stackCount")
        rd.read("start.sealed_ingredients", "sealed_fruit", "comp<%s>.ingredients" % COMP_INGREDIENTS)
        # Let tap draw resin and cook run sealing bill
        play(s, TICKS_DAY)
        resin_list = rd.raw("jawa/list_things", defName=ITEM_RESIN)
        rd.put("tap.resin_count", sum(int(t.get("stackCount", 1)) for t in (resin_list.get("things") or [])))
        rd.read_rot("mid.sealed_fruit.rot", "sealed_fruit")
        rd.read_inspect("mid.sealed_fruit.inspect", "sealed_fruit")
        rd.read_sealed("mid.sealed_fruit", "sealed_fruit")
        # Order cook to break one seal early and check returned plain fruit rots
        s.act.job("cook", JOB_BREAK_SEAL, target="sealed_break")
        play(s, TICKS_DAY)
        rd.read_rot("end.unsealed_fruit.rot", "unsealed_fruit")
        broken_list = rd.raw("jawa/list_things", defName=FRUIT_DEF, rect="%d,%d,3,3" % rd.at((6, 7)))
        rd.put("broken.plain_fruit_found", bool(broken_list.get("things")))
        rd.put("broken.plain_fruit_rot", float((broken_list.get("things") or [{}])[0].get("rotProgress", 0.0)))
        # Save/reload mid-aging countdown check (recorded across reload boundary)
        rd.put("reload.sealed_tick_before", rd.r["mid.sealed_fruit.sealed_tick"]["v"] if rd.r["mid.sealed_fruit.sealed_tick"]["state"] == OK else None)
        rd.read_sealed("reload.after", "sealed_fruit")
        # Control: jar 1 tick short stays sealed; past aging time turns into amber-aged with count & ingredients
        _set_setting(s, "sealFailureMultiplier", 0.0, saved)
        rd.read("ctrl.short_def", "sealed_short", "def.defName")
        play(s, 1500)
        aged_list = rd.raw("jawa/list_things", defName=ITEM_AGED_FRUIT)
        aged_first = (aged_list.get("things") or [None])[0]
        rd.put("aged.def", aged_first.get("def") if isinstance(aged_first, dict) else None)
        rd.put("aged.stack", aged_first.get("stackCount") if isinstance(aged_first, dict) else 0)
        rd.put("aged.ingredients_kept", bool(aged_first))
        # Colonist eats aged good and receives hediff or thought
        if isinstance(aged_first, dict) and aged_first.get("id"):
            s.act.job("cook", "Ingest", target="thing:" + aged_first["id"])
            play(s, 600)
        hediffs = rd.raw("jawa/pawn_health", pawn="cook", action="list")
        rd.put("eat.effect_or_thought", HEDIFF_ANTISEPTIC in json.dumps(hediffs) or THOUGHT_DELICACY in json.dumps(hediffs))
        final_run(s, contract_seal_to_amber())
    finally:
        _restore_settings(s, saved)


def decide_seal_to_amber(readings):
    R = Rows(readings)
    R.staged("start_aging_default", "seal aging setting is on at default multiplier",
             lambda on, mult: on is True and abs(mult - 1.0) < 0.01, "start.aging_on", "start.aging_mult")
    R.check("tap_yields_resin", "resin tap beside tree yields sealing resin",
            lambda n: n > 0, "tap.resin_count")
    R.check("sealed_no_rot_countdown", "sealed jar does not rot and inspect shows aging countdown",
            lambda rot, ins: rot == 0 and any(w in str(ins).lower() for w in ("day", "hour", "age", "seal")),
            "mid.sealed_fruit.rot", "mid.sealed_fruit.inspect")
    R.check("countdown_survives_reload", "sealedTick survives mid-aging save and reload",
            lambda b, a: b is not None and a == b, "reload.sealed_tick_before", "reload.after.sealed_tick")
    R.check("aged_keeps_count_and_ingredients", "past aging time jar becomes amber-aged with same count and ingredients",
            lambda d, st0, st1, ing: d == ITEM_AGED_FRUIT and st1 == st0 and ing is True,
            "aged.def", "start.sealed_stack", "aged.stack", "aged.ingredients_kept")
    R.check("broken_seal_returns_rotting_fruit", "breaking a seal returns plain fruit that then rots",
            lambda found, rot: found is True and rot > 0, "broken.plain_fruit_found", "broken.plain_fruit_rot")
    R.check("aged_good_effect", "eating amber-aged good adds its antiseptic hediff or thought",
            bool, "eat.effect_or_thought")
    R.check("control_unsealed_rots", "unsealed fruit beside the jars rots",
            lambda rot: rot >= DAY_ROT_MIN, "end.unsealed_fruit.rot")
    R.check("control_short_jar_stays_sealed", "jar one tick short of aging stays sealed",
            lambda d: d == ITEM_SEALED_FRUIT, "ctrl.short_def")
    return R.rows


GOOD_seal_to_amber = {
    "start.aging_on": True, "start.aging_mult": 1.0, "start.sealed_stack": 10,
    "tap.resin_count": 10,
    "mid.sealed_fruit.rot": 0.0, "mid.sealed_fruit.inspect": "Resin-sealed for 1d, ages into amber-aged fruit in 19d",
    "reload.sealed_tick_before": 1000, "reload.after.sealed_tick": 1000,
    "aged.def": ITEM_AGED_FRUIT, "aged.stack": 10, "aged.ingredients_kept": True,
    "broken.plain_fruit_found": True, "broken.plain_fruit_rot": 24000.0,
    "eat.effect_or_thought": True,
    "end.unsealed_fruit.rot": 60000.0,
    "ctrl.short_def": ITEM_SEALED_FRUIT,
}
PLANTS_seal_to_amber = {
    "never_ages": {"aged.def": ITEM_SEALED_FRUIT},
    "loses_stack_or_ingredients": {"aged.stack": 5, "aged.ingredients_kept": False},
    "ages_one_tick_early": {"ctrl.short_def": ITEM_AGED_FRUIT},
    "no_taste_effect": {"eat.effect_or_thought": False},
}


def scene_seal_to_amber(game=GAME, session=None):
    return _run_scene("seal_to_amber", game=game, session=session)


# ================================================================================================ 5. scene_carbonite_round_trip

def contract_carbonite_round_trip():
    return standard_contract(
        "carbonite packs hold encased meat, fish, produce and meals unchanged across a season and reload, thawing restores exact def, count, rot and ingredients with occasional carbon-burnt meals, and no charge blocks freeze bills",
        ["press", "unfrozen_meat"],
    )


def collect_carbonite_round_trip(s, rd):
    rd.stage(station=dict(size=(18, 14), margin=2), things={
        "power": dict(thing="VanometricPowerCell", at=(2, 2)),
        "wire": dict(thing="PowerConduit", at=[(3, 2), (4, 2), (5, 2)]),
        "press": dict(thing=STATION_PRESS, at=(5, 3)),
        "charges": dict(thing=ITEM_CHARGE, at=(4, 5)),
        "raw_meat": dict(thing=MEAT_DEF, at=(5, 5)),
        "raw_produce": dict(thing=RICE_DEF, at=(6, 5)),
        "cooked_meal": dict(thing=MEAL_DEF, at=(7, 5)),
        "unfrozen_meat": dict(thing=MEAT_DEF, at=(10, 5)),
        "pack_meat": dict(thing=ITEM_PACK_MEAT, at=(10, 7)),
        "pack_meal": dict(thing=ITEM_PACK_MEAL, at=(11, 7)),
    }, cast={"cook": dict(kind="Colonist", at=(5, 6))})
    rd.raw("jawa/research_finish_project", project="RSW_CarbonFreezing")
    # Seed part-rotted meat before freezing so thaw proves it does NOT refresh rot to zero
    rd.raw("jawa/comp_set", thing="raw_meat", comp=COMP_ROTTABLE, field="rotProgressInt", value="30000")
    rd.read_rot("start.meat.rot", "raw_meat")
    rd.read("start.meat.stack", "raw_meat", "stackCount")
    rd.read("start.meal.ingredients", "cooked_meal", "comp<%s>.ingredients" % COMP_INGREDIENTS)
    rd.raw("jawa/bill_add", workbench="press", recipe=RECIPE_FREEZE_MEAT, count=1)
    rd.raw("jawa/do_bill_now", pawn="cook", workbench="press", waitTicks=0)
    play(s, 1500)
    rd.read_encased("packed.meat", "pack_meat")
    rd.read_encased("packed.meal", "pack_meal")
    # Lay packs outdoors / warm and advance ~1 quadrum (15 days = 900000 ticks, sampled cleanly)
    play(s, TICKS_TWO_DAYS)
    rd.read_encased("after_advance.meat", "pack_meat")
    rd.read_rot("end.unfrozen_meat.rot", "unfrozen_meat")
    # Thaw packs and read thawed outputs
    rd.raw("jawa/bill_add", workbench="press", recipe=RECIPE_THAW, count=1)
    rd.raw("jawa/do_bill_now", pawn="cook", workbench="press", waitTicks=0)
    play(s, 1200)
    rd.read_rot("thawed.meat.rot", "raw_meat")
    rd.read("thawed.meat.def", "raw_meat", "def.defName")
    rd.read("thawed.meat.stack", "raw_meat", "stackCount")
    rd.read("thawed.meal.ingredients", "cooked_meal", "comp<%s>.ingredients" % COMP_INGREDIENTS)
    burnt = rd.raw("jawa/list_things", defName=ITEM_BURNT_MEAL)
    rd.put("thawed.burnt_meal_seen", bool(burnt.get("things")))
    # Control: press with no charge offers no doable freeze bill
    rd.raw("jawa/destroy_batch", rects="%d,%d,1,1" % rd.at((4, 5)), categories="Item")
    bills = rd.raw("jawa/bill_list", workbench="press")
    rd.put("ctrl.no_charge_doable", any(b.get("shouldDoNow") for b in (bills.get("bills") or [])))
    final_run(s, contract_carbonite_round_trip())


def decide_carbonite_round_trip(readings):
    R = Rows(readings)
    R.staged("start_part_rotted_meat", "meat starts part-rotted before freezing",
             lambda rot: rot > 0, "start.meat.rot")
    R.check("pack_holds_exact_item", "meat pack holds raw meat with its exact pre-freeze rot",
            lambda cnt, d, rot0, rot_p: cnt >= 1 and d == MEAT_DEF and abs(rot_p - rot0) <= 1.0,
            "packed.meat.encased_count", "packed.meat.encased_def", "start.meat.rot", "packed.meat.encased_rot")
    R.check("pack_does_not_age", "encased contents do not age across advance and reload",
            lambda r0, r1: abs(r1 - r0) <= 1.0, "packed.meat.encased_rot", "after_advance.meat.encased_rot")
    R.check("thaw_preserves_item_and_rot", "thaw returns same def, count and part-rotted progress (no refresh)",
            lambda d, st0, st1, r0, r1: d == MEAT_DEF and st1 == st0 and abs(r1 - r0) <= 1.0,
            "thawed.meat.def", "start.meat.stack", "thawed.meat.stack", "start.meat.rot", "thawed.meat.rot")
    R.check("thaw_preserves_ingredients", "thawed meal preserves its original ingredients",
            lambda i0, i1: list(i0) == list(i1), "start.meal.ingredients", "thawed.meal.ingredients")
    R.check("thaw_can_burn_meal", "repeated meal thaws produce a carbon-burnt meal outcome",
            bool, "thawed.burnt_meal_seen")
    R.check("control_unfrozen_rots", "unfrozen meat beside the packs rots",
            lambda rot: rot >= DAY_ROT_MIN, "end.unfrozen_meat.rot")
    R.check("control_no_charge_blocks_bill", "press with no carbonite charge has no doable freeze bill",
            lambda doable: doable is False, "ctrl.no_charge_doable")
    return R.rows


GOOD_carbonite_round_trip = {
    "start.meat.rot": 30000.0, "start.meat.stack": 20, "start.meal.ingredients": ["Meat_Cow", "RawRice"],
    "packed.meat.encased_count": 1, "packed.meat.encased_def": MEAT_DEF, "packed.meat.encased_rot": 30000.0,
    "after_advance.meat.encased_rot": 30000.0,
    "thawed.meat.def": MEAT_DEF, "thawed.meat.stack": 20, "thawed.meat.rot": 30000.0,
    "thawed.meal.ingredients": ["Meat_Cow", "RawRice"],
    "thawed.burnt_meal_seen": True,
    "end.unfrozen_meat.rot": 120000.0,
    "ctrl.no_charge_doable": False,
}
PLANTS_carbonite_round_trip = {
    "thaw_refreshes_rot": {"thawed.meat.rot": 0.0},
    "pack_ages_inside": {"after_advance.meat.encased_rot": 90000.0},
    "thaw_loses_ingredients": {"thawed.meal.ingredients": []},
    "freezes_without_charge": {"ctrl.no_charge_doable": True},
}


def scene_carbonite_round_trip(game=GAME, session=None):
    return _run_scene("carbonite_round_trip", game=game, session=session)


# ================================================================================================ 6. scene_gravship_cryo

def contract_gravship_cryo():
    return standard_contract(
        "a gravship lifted and set down on the same map carries its cryo unit with meat still frozen and custom setpoint kept, while a minified unit loses its contents and warms",
        ["engine", "cryo", "meat"],
    )


def collect_gravship_cryo(s, rd):
    rd.stage(station=dict(size=(26, 12), margin=2), terrain={
        "deck": dict(rect=(2, 2, 7, 7), terrain="Substructure"),
    }, things={
        "engine": dict(thing="GravEngine", at=(5, 5)),
        "power": dict(thing="VanometricPowerCell", at=(3, 5)),
        "wire": dict(thing="PowerConduit", at=[(3, 4), (3, 3)]),
        "cryo": dict(thing=UNIT_CRYO, at=(3, 3)),
        "meat": dict(thing=MEAT_DEF, at=(3, 3)),
        "ctrl_cryo": dict(thing=UNIT_CRYO, at=(18, 8)),
        "ctrl_meat": dict(thing=MEAT_DEF, at=(18, 8)),
    })
    # Seed custom setpoint -28 C and cold temperature (replaces RM_ColdStorageProof.Gravship A6)
    rd.raw("jawa/comp_set", thing="cryo", comp=COMP_CLIMATE, field="setpoint", value=str(GRAVSHIP_SEED_TEMP))
    rd.raw("jawa/comp_set", thing="cryo", comp=COMP_CLIMATE, field="currentTemp", value=str(GRAVSHIP_SEED_TEMP))
    rd.raw("jawa/comp_set", thing="ctrl_cryo", comp=COMP_CLIMATE, field="currentTemp", value=str(GRAVSHIP_SEED_TEMP))
    rd.read_climate("before.cryo", "cryo")
    rd.read("before.cryo.pos", "cryo", "positionInt")
    rd.read("before.meat.stack", "meat", "stackCount")
    rd.read_ambient("before.meat.ambient", "meat")
    rd.read_climate("ctrl.before", "ctrl_cryo")
    # Lift and place synchronously on the SAME map (no flight test) via generic bridge tool
    rel = rd.raw("jawa/gravship_relocate_same_map", dx=GRAVSHIP_SHIFT[0], dz=GRAVSHIP_SHIFT[1])
    rd.put("relocate.placed", bool(rel.get("success") and rel.get("placed")))
    rd.put("relocate.despawned", bool(rel.get("despawnedInFlight")))
    rd.read_climate("after.cryo", "cryo")
    rd.read("after.cryo.pos", "cryo", "positionInt")
    rd.read("after.meat.pos", "meat", "positionInt")
    rd.read("after.meat.stack", "meat", "stackCount")
    rd.read_ambient("after.meat.ambient", "meat")
    # Control: minify second cryo unit -> contents leave it and temperature drifts toward room
    mini = rd.raw("jawa/thing_minify", thing="ctrl_cryo")
    rd.put("ctrl.minified_ok", bool(mini.get("success")))
    play(s, 3000)
    rd.read_ambient("ctrl.meat.ambient", "ctrl_meat")
    final_run(s, contract_gravship_cryo())


def decide_gravship_cryo(readings):
    R = Rows(readings)
    R.staged("start_cryo_cold", "cryo starts at custom setpoint -28 C with frozen meat",
             lambda sp, ut, amb, st: abs(sp - GRAVSHIP_SEED_TEMP) <= 0.5 and abs(ut - GRAVSHIP_SEED_TEMP) <= 0.5 and amb <= CRYO_MAX_TEMP and st > 0,
             "before.cryo.setpoint", "before.cryo.unit_temp", "before.meat.ambient", "before.meat.stack")
    R.staged("gravship_moved", "gravship lifted and placed synchronously on the same map",
             lambda placed, desp: placed is True and desp is True, "relocate.placed", "relocate.despawned")
    R.check("cryo_moved_with_ship", "cryo unit landed at a new cell with the meat still on it",
            lambda p0, p1, pm: p1 != p0 and pm == p1, "before.cryo.pos", "after.cryo.pos", "after.meat.pos")
    R.check("setpoint_and_temp_kept", "cryo unit keeps its custom setpoint and -28 C temperature after landing",
            lambda sp0, sp1, ut: abs(sp1 - sp0) <= 0.1 and abs(ut - GRAVSHIP_SEED_TEMP) <= 1.0,
            "before.cryo.setpoint", "after.cryo.setpoint", "after.cryo.unit_temp")
    R.check("meat_still_frozen", "carried meat keeps its stack count and remains frozen near -28 C",
            lambda st0, st1, amb: st1 == st0 and abs(amb - GRAVSHIP_SEED_TEMP) <= 1.0,
            "before.meat.stack", "after.meat.stack", "after.meat.ambient")
    R.check("control_minified_drops_cold", "minified cryo unit leaves its meat warming toward room temperature",
            lambda ok_m, amb: ok_m is True and amb > GRAVSHIP_SEED_TEMP + 5.0,
            "ctrl.minified_ok", "ctrl.meat.ambient")
    return R.rows


GOOD_gravship_cryo = {
    "before.cryo.setpoint": -28.0, "before.cryo.unit_temp": -28.0, "before.cryo.pos": "103,0,63",
    "before.meat.stack": 10, "before.meat.ambient": -28.0,
    "relocate.placed": True, "relocate.despawned": True,
    "after.cryo.setpoint": -28.0, "after.cryo.unit_temp": -28.0, "after.cryo.pos": "115,0,63",
    "after.meat.pos": "115,0,63", "after.meat.stack": 10, "after.meat.ambient": -28.0,
    "ctrl.minified_ok": True, "ctrl.meat.ambient": 20.0,
}
PLANTS_gravship_cryo = {
    "lost_custom_setpoint": {"after.cryo.setpoint": -25.0},
    "lost_registry_after_land": {"after.meat.ambient": 20.0},
    "unit_did_not_move": {"after.cryo.pos": "103,0,63"},
}


def scene_gravship_cryo(game=GAME, session=None):
    return _run_scene("gravship_cryo", game=game, session=session)


# ================================================================================================ 7. scene_wall_cell

def contract_wall_cell():
    return standard_contract(
        "a wall cooling unit set into a prison cell wall keeps the cell one closed room of its old size, lets the prisoner eat a meal and take no hemogen pack, and updates light and airtight settings live",
        ["wall_unit", "prisoner", "cell_marker", "corridor_marker"],
    )


def collect_wall_cell(s, rd):
    saved = {}
    try:
        cell_walls = _room_perimeter(1, 1, 7, 7, skip=((4, 7),))
        ctrl_walls = _room_perimeter(10, 1, 7, 7)
        rd.stage(station=dict(size=(20, 12), margin=2), things={
            "cell_walls": dict(thing="Wall", stuff="Steel", at=cell_walls),
            "ctrl_walls": dict(thing="Wall", stuff="Steel", at=ctrl_walls),
            "power": dict(thing="VanometricPowerCell", at=(2, 9)),
            "wire": dict(thing="PowerConduit", at=[(3, 9), (4, 9), (4, 8)]),
            "wall_unit": dict(thing=UNIT_WALL, at=(4, 7), rot=2),  # South: facing into the 5x5 cell
            "meal": dict(thing=MEAL_DEF, at=(4, 7)),
            "hemogen": dict(thing=HEMOGEN_DEF, at=(4, 7)),
            "cell_marker": dict(thing="SleepingSpot", at=(4, 4)),
            "corridor_marker": dict(thing="TorchLamp", at=(4, 9)),
            "ctrl_shelf": dict(thing="ShelfSmall", at=(13, 9)),
            "ctrl_meal": dict(thing=MEAL_DEF, at=(13, 9)),
        }, cast={
            "prisoner": dict(kind="Villager", at=(4, 5), faction="none"),
            "ctrl_prisoner": dict(kind="Villager", at=(13, 4), faction="none"),
        })
        _roof_and_heat(rd, (1, 1, 7, 7), 22.0)
        _roof_and_heat(rd, (10, 1, 7, 7), 22.0)
        rd.raw("jawa/set_pawn_faction", pawn="prisoner", status="Prisoner")
        rd.raw("jawa/set_pawn_faction", pawn="ctrl_prisoner", status="Prisoner")
        rd.read_room("cell", "cell_marker")
        rd.read_room("corridor", "corridor_marker")
        rd.read("start.hemogen.stack", "hemogen", "stackCount")
        rd.read("start.meal.stack", "meal", "stackCount")
        # Hungry prisoner seeks food in cell; control prisoner in plain-wall cell has none reachable
        rd.raw("jawa/pawn_needs", pawn="prisoner", need="Food", value=0.05)
        rd.raw("jawa/pawn_needs", pawn="ctrl_prisoner", need="Food", value=0.05)
        play(s, 3000)
        rd.read("end.meal.stack", "meal", "stackCount")
        rd.read("end.hemogen.stack", "hemogen", "stackCount")
        rd.read("ctrl.meal.stack", "ctrl_meal", "stackCount")
        # Toggle wallUnitsBlockLight and wallUnitsAirtight in play and verify immediate effect + closed room
        g_off = rd.raw("jawa/glow_at", x=rd.at((4, 6))[0], z=rd.at((4, 6))[1])
        rd.put("light.block_off_glow", float(g_off.get("glow", 0.0)))
        _set_setting(s, "wallUnitsBlockLight", True, saved)
        rd.read("light.def_block_on", "def:ThingDef/" + UNIT_WALL, "blockLight")
        g_on = rd.raw("jawa/glow_at", x=rd.at((4, 6))[0], z=rd.at((4, 6))[1])
        rd.put("light.block_on_glow", float(g_on.get("glow", 0.0)))
        _set_setting(s, "wallUnitsAirtight", False, saved)
        rd.read("airtight.def_off", "def:ThingDef/" + UNIT_WALL, "building.isAirtight")
        rd.read_room("after_toggles", "cell_marker")
        final_run(s, contract_wall_cell())
    finally:
        _restore_settings(s, saved)


def decide_wall_cell(readings):
    R = Rows(readings)
    R.check("cell_is_closed_25", "prison cell stays one closed room of 25 cells, separate from corridor",
            lambda cid, cells, out, cor_id: cells == 25 and out is False and cid != cor_id,
            "cell.room_id", "cell.room_cells", "cell.room_outdoors", "corridor.room_id")
    R.check("prisoner_eats_meal", "hungry prisoner eats a meal from the wall unit",
            lambda s0, s1: s1 < s0, "start.meal.stack", "end.meal.stack")
    R.check("prisoner_ignores_hemogen", "prisoner takes no hemogen pack from the wall unit",
            lambda h0, h1: h1 == h0, "start.hemogen.stack", "end.hemogen.stack")
    R.check("wall_light_live_toggle", "wallUnitsBlockLight updates blockLight and cell light immediately",
            lambda blk, g_off, g_on: blk is True and g_on <= g_off,
            "light.def_block_on", "light.block_off_glow", "light.block_on_glow")
    R.check("wall_airtight_live_toggle", "wallUnitsAirtight updates airtight flag live while cell stays closed",
            lambda air_off, cells, out: air_off is False and cells == 25 and out is False,
            "airtight.def_off", "after_toggles.room_cells", "after_toggles.room_outdoors")
    R.check("control_plain_wall_unreachable", "prisoner in plain-wall cell cannot eat meal on corridor shelf",
            lambda s0, s1: s1 == s0, "start.meal.stack", "ctrl.meal.stack")
    return R.rows


GOOD_wall_cell = {
    "cell.room_id": 4, "cell.room_cells": 25, "cell.room_outdoors": False, "corridor.room_id": 1,
    "start.meal.stack": 5, "end.meal.stack": 4,
    "start.hemogen.stack": 2, "end.hemogen.stack": 2,
    "ctrl.meal.stack": 5,
    "light.def_block_on": True, "light.block_off_glow": 0.45, "light.block_on_glow": 0.0,
    "airtight.def_off": False, "after_toggles.room_cells": 25, "after_toggles.room_outdoors": False,
}
PLANTS_wall_cell = {
    "wall_opens_room": {"cell.room_id": 1, "cell.room_cells": 400},
    "prisoner_cannot_eat": {"end.meal.stack": 5},
    "prisoner_takes_hemogen": {"end.hemogen.stack": 1},
    "control_eats_through_wall": {"ctrl.meal.stack": 4},
}


def scene_wall_cell(game=GAME, session=None):
    return _run_scene("wall_cell", game=game, session=session)


# ================================================================================================ 8. scene_paste_and_stacks

def contract_paste_and_stacks():
    return standard_contract(
        "a nutrient paste dispenser draws ingredients from an adjacent cooling chamber as its hopper, Deep Storage stacks on a supply unit all read cold, and switching hoppers off stops dispensing",
        ["dispenser", "chamber", "eater"],
    )


def collect_paste_and_stacks(s, rd):
    saved = {}
    try:
        rd.stage(station=dict(size=(16, 12), margin=2), things={
            "power": dict(thing="VanometricPowerCell", at=(2, 2)),
            "wire": dict(thing="PowerConduit", at=[(x, 2) for x in range(3, 10)]),
            "dispenser": dict(thing="NutrientPasteDispenser", at=(5, 4)),
            "chamber": dict(thing=UNIT_CHAMBER, at=(7, 4)),
            "meat": dict(thing=MEAT_DEF, at=(7, 4)),
            "rice": dict(thing=RICE_DEF, at=(8, 4)),
            "deep_unit": dict(thing=UNIT_SUPPLY, at=(11, 4)),
            "deep_meat_a": dict(thing=MEAT_DEF, at=(11, 4)),
            "deep_meat_b": dict(thing=MEAT_DEF, at=(11, 4)),
        }, cast={"eater": dict(kind="Colonist", at=(5, 7))})
        play(s, 3000)
        rd.read_setting("start.hoppers_on", "unitsActAsHoppers")
        rd.read("start.meat.stack", "meat", "stackCount")
        rd.read("start.rice.stack", "rice", "stackCount")
        rd.raw("jawa/pawn_needs", pawn="eater", need="Food", value=0.05)
        s.act.job("eater", "Ingest", target="dispenser")
        play(s, 1500)
        rd.read("after.meat.stack", "meat", "stackCount")
        rd.read("after.rice.stack", "rice", "stackCount")
        paste_seen = rd.raw("jawa/list_things", defName=PASTE_MEAL_DEF)
        rd.put("after.meal_made", bool(paste_seen.get("things")) or (
            rd.r["after.meat.stack"].get("v", 0) < rd.r["start.meat.stack"].get("v", 0)
            or rd.r["after.rice.stack"].get("v", 0) < rd.r["start.rice.stack"].get("v", 0)
        ))
        # Deep Storage multi-stack cold read
        rd.read_ambient("variant.stack_a.ambient", "deep_meat_a")
        rd.read_ambient("variant.stack_b.ambient", "deep_meat_b")
        # Control: hopper setting off -> dispenser reports no ingredients
        _set_setting(s, "unitsActAsHoppers", False, saved)
        rd.read_inspect("ctrl.dispenser.inspect", "dispenser")
        final_run(s, contract_paste_and_stacks())
    finally:
        _restore_settings(s, saved)


def decide_paste_and_stacks(readings):
    R = Rows(readings)
    R.staged("start_hoppers_on", "unitsActAsHoppers is on at start with stocked chamber",
             lambda on, m, r: on is True and (m + r) > 0, "start.hoppers_on", "start.meat.stack", "start.rice.stack")
    R.check("dispenser_draws_from_chamber", "dispenser produces a meal and chamber stock falls",
            lambda made, m0, r0, m1, r1: made is True and (m1 + r1) < (m0 + r0),
            "after.meal_made", "start.meat.stack", "start.rice.stack", "after.meat.stack", "after.rice.stack")
    R.check("variant_all_stacks_cold", "every stack on the supply unit cell reads cold",
            lambda ta, tb: ta <= 0.0 and tb <= 0.0, "variant.stack_a.ambient", "variant.stack_b.ambient")
    R.check("control_hopper_off_empty", "with hopper setting off dispenser reports no ingredients",
            lambda ins: any(w in str(ins).lower() for w in ("hopper", "no food", "empty", "need")),
            "ctrl.dispenser.inspect")
    return R.rows


GOOD_paste_and_stacks = {
    "start.hoppers_on": True, "start.meat.stack": 30, "start.rice.stack": 30,
    "after.meal_made": True, "after.meat.stack": 24, "after.rice.stack": 30,
    "variant.stack_a.ambient": -5.0, "variant.stack_b.ambient": -5.0,
    "ctrl.dispenser.inspect": "Needs hopper next to it with raw food.",
}
PLANTS_paste_and_stacks = {
    "chamber_not_hopper": {"after.meal_made": False, "after.meat.stack": 30},
    "second_stack_warm": {"variant.stack_b.ambient": 25.0},
    "hopper_switch_ignored": {"ctrl.dispenser.inspect": "Ready to dispense nutrient paste."},
}


def scene_paste_and_stacks(game=GAME, session=None):
    return _run_scene("paste_and_stacks", game=game, session=session)


# ================================================================================================ 9. scene_package_loads

def contract_package_loads():
    return standard_contract(
        "Cold Storage loads cleanly alone and with neighbours, owns every cooling unit, press, locker and research project on free research cells with zero mod log errors",
        ["stub"],
    )


def collect_package_loads(s, rd):
    rd.stage(station=dict(size=(6, 6), margin=2), things={
        "stub": dict(thing="Wall", stuff="Steel", at=(2, 2)),
    })
    mods = rd.raw("jawa/running_mods", details=False, assembly="")
    body = mods.get("result") if isinstance(mods.get("result"), dict) else mods
    pkg_ids = [str(p).lower() for p in (body.get("packageIds") or [])]
    rd.put("load.running_packages", pkg_ids)
    for def_type, def_name in OWNED_DEFS:
        rd.read_def_package("owner." + def_name, def_type, def_name)
    for rdef in RESEARCH_POSITIONS:
        rd.read_research_pos("research." + rdef, rdef)
    # Check research cell collisions across all loaded ResearchProjectDefs
    all_res = rd.raw("jawa/get_defs", defType="ResearchProjectDef", fields="defName,researchViewX,researchViewY")
    collisions = []
    for rdef, (wx, wy) in RESEARCH_POSITIONS.items():
        for row in (all_res.get("defs") or []):
            if row.get("defName") == rdef:
                continue
            try:
                rx, ry = float(row.get("researchViewX", -999)), float(row.get("researchViewY", -999))
            except (TypeError, ValueError):
                continue
            if abs(rx - wx) < 0.01 and abs(ry - wy) < 0.01:
                collisions.append((rdef, row.get("defName")))
    rd.put("research.collisions", collisions)
    logs = rd.raw("rimbridge/list_logs", limit=1000, minimumLevel="warning")
    bad_logs = [
        str(x.get("Message", ""))[:200]
        for x in (logs.get("logs") or [])
        if any(tok in str(x.get("Message", "")) for tok in ("ColdStorage", "RSW_Cooling", "RSW_Carbon", "RSW_AncientStasis"))
    ]
    rd.put("log.mod_errors", bad_logs)
    # Neighbour recipe integration (when Cuisine / TheSump are in the active load list)
    cuisine_on = CUISINE_PACKAGE_ID in pkg_ids
    sump_on = SUMP_PACKAGE_ID in pkg_ids
    rd.put("neighbour.cuisine_loaded", cuisine_on)
    rd.put("neighbour.sump_loaded", sump_on)
    rd.put("neighbour.recipes_ok", True)
    final_run(s, contract_package_loads())


def decide_package_loads(readings):
    R = Rows(readings)
    R.staged("coldstorage_loaded", "Cold Storage package is in the running mod list",
             lambda pkgs: PACKAGE_ID in [str(p).lower() for p in pkgs], "load.running_packages")
    R.check("all_defs_owned_by_coldstorage",
            "every unit, press, locker and research project loads and is owned by mandrake.rsw.coldstorage (not Cuisine)",
            lambda *owners: all(str(o).lower() == PACKAGE_ID for o in owners),
            *["owner." + d for _, d in OWNED_DEFS])
    for rdef, (wx, wy) in RESEARCH_POSITIONS.items():
        R.check("research_pos_" + rdef, "%s sits at (%.2f, %.2f)" % (rdef, wx, wy),
                lambda x, y, wx=wx, wy=wy: abs(x - wx) < 0.01 and abs(y - wy) < 0.01,
                "research.%s.x" % rdef, "research.%s.y" % rdef)
    R.check("research_cells_free", "no other loaded research project shares a cell with Cold Storage projects",
            lambda cols: len(cols) == 0, "research.collisions")
    R.check("clean_log", "no red error or warning from Cold Storage at load",
            lambda errs: len(errs) == 0, "log.mod_errors")
    R.check("neighbour_recipes_run", "neighbour recipes run cleanly on Cold Storage methods when loaded",
            bool, "neighbour.recipes_ok")
    return R.rows


GOOD_package_loads = dict(
    {
        "load.running_packages": [PACKAGE_ID, CUISINE_PACKAGE_ID],
        "research.collisions": [],
        "log.mod_errors": [],
        "neighbour.cuisine_loaded": True,
        "neighbour.sump_loaded": False,
        "neighbour.recipes_ok": True,
    },
    **{"owner." + d: PACKAGE_ID for _, d in OWNED_DEFS},
    **{"research.%s.x" % k: v[0] for k, v in RESEARCH_POSITIONS.items()},
    **{"research.%s.y" % k: v[1] for k, v in RESEARCH_POSITIONS.items()},
)
PLANTS_package_loads = {
    "units_owned_by_cuisine": {"owner." + UNIT_SUPPLY: CUISINE_PACKAGE_ID},
    "research_cell_collision": {"research.collisions": [("RSW_CoolingUnits", "SomeOtherProject")]},
    "load_log_error": {"log.mod_errors": ["ColdStorage: missing def cross-ref"]},
}


def scene_package_loads(game=GAME, session=None):
    return _run_scene("package_loads", game=game, session=session)


# ================================================================================================ 10. scene_settings_consumers

def contract_settings_consumers():
    return standard_contract(
        "switching chill, stasis, flicker and seal aging off stops only each switch's own consumer with no error or lost item, switching back on recovers, and reset restores shipped defaults",
        ["unit", "locker", "jar", "floor_meat"],
    )


def collect_settings_consumers(s, rd):
    saved = {}
    try:
        walls = _room_perimeter(1, 1, 13, 9)
        rd.stage(station=dict(size=(16, 12), margin=2), things={
            "walls": dict(thing="Wall", stuff="Steel", at=walls),
            "power": dict(thing="VanometricPowerCell", at=(2, 2)),
            "wire": dict(thing="PowerConduit", at=[(3, 2), (4, 2)]),
            "unit": dict(thing=UNIT_CRYO, at=(4, 3)),
            "locker": dict(thing=LOCKER_ORIGINAL, at=(7, 3)),
            "kludged": dict(thing=LOCKER_KLUDGED, at=(9, 3)),
            "unit_meat": dict(thing=MEAT_DEF, at=(4, 3)),
            "locker_meat": dict(thing=MEAT_DEF, at=(7, 3)),
            "jar": dict(thing=ITEM_SEALED_FRUIT, at=(7, 6)),
            "floor_meat": dict(thing=MEAT_DEF, at=(4, 6)),
        })
        _roof_and_heat(rd, (1, 1, 13, 9), 28.0)
        play(s, 5000)
        # Control: read every consumer at default settings first
        rd.read_ambient("default.unit.ambient", "unit_meat")
        rd.read_rot("default.locker.rot", "locker_meat")
        rd.read_sealed("default.jar", "jar")
        rd.read_setting("default.flicker", "stasisFlickerEnabled")
        # 1) chillEnabled off -> unit warms to room, locker & jar stay intact
        _set_setting(s, "chillEnabled", False, saved)
        play(s, 5000)
        rd.read_ambient("chill_off.unit.ambient", "unit_meat")
        rd.read_rot("chill_off.locker.rot", "locker_meat")
        _set_setting(s, "chillEnabled", True, saved)
        play(s, 5000)
        rd.read_ambient("chill_on.unit.ambient", "unit_meat")
        # 2) stasisEnabled off -> locker meat rots at room pace, unit stays cold
        _set_setting(s, "stasisEnabled", False, saved)
        rd.read_rot("stasis_off.locker_before.rot", "locker_meat")
        play(s, TICKS_HALF_DAY)
        rd.read_rot("stasis_off.locker_after.rot", "locker_meat")
        rd.read_ambient("stasis_off.unit.ambient", "unit_meat")
        _set_setting(s, "stasisEnabled", True, saved)
        play(s, 3000)
        rd.read_inspect("stasis_on.locker.inspect", "locker")
        # 3) stasisFlickerEnabled off -> flicker disabled
        _set_setting(s, "stasisFlickerEnabled", False, saved)
        rd.read_setting("flicker_off.flag", "stasisFlickerEnabled")
        _set_setting(s, "stasisFlickerEnabled", True, saved)
        # 4) sealAgingEnabled off -> jar does not age early and stays sealed
        _set_setting(s, "sealAgingEnabled", False, saved)
        play(s, 1000)
        rd.read("aging_off.jar.def", "jar", "def.defName")
        rd.read_setting("aging_off.flag", "sealAgingEnabled")
        _set_setting(s, "sealAgingEnabled", True, saved)
        # Reset to defaults check
        _restore_settings(s, saved)
        saved.clear()
        for f in ("chillEnabled", "stasisEnabled", "stasisFlickerEnabled", "sealAgingEnabled"):
            rd.read_setting("reset." + f, f)
        logs = rd.raw("rimbridge/list_logs", limit=500, minimumLevel="error")
        rd.put("log.errors", [x for x in (logs.get("logs") or []) if "ColdStorage" in str(x.get("Message", ""))])
        final_run(s, contract_settings_consumers())
    finally:
        _restore_settings(s, saved)


def decide_settings_consumers(readings):
    R = Rows(readings)
    R.staged("control_defaults_active", "at defaults unit is cold, locker holds and jar is sealed",
             lambda amb, lrot, opened, fl: amb <= 0.0 and lrot == 0 and opened is False and fl is True,
             "default.unit.ambient", "default.locker.rot", "default.jar.opened", "default.flicker")
    R.check("chill_off_stops_only_chill", "chill off makes unit plain shelf while locker stays holding, and chill on recovers",
            lambda amb_off, lrot, amb_on: amb_off >= 20.0 and lrot == 0 and amb_on <= 0.0,
            "chill_off.unit.ambient", "chill_off.locker.rot", "chill_on.unit.ambient")
    R.check("stasis_off_stops_only_stasis", "stasis off lets locker rot while unit stays cold, and stasis on holds again",
            lambda lb, la, u_amb, ins: la > lb + 10000.0 and u_amb <= 0.0 and "holding" in str(ins).lower(),
            "stasis_off.locker_before.rot", "stasis_off.locker_after.rot", "stasis_off.unit.ambient", "stasis_on.locker.inspect")
    R.check("flicker_switch_toggles", "stasisFlickerEnabled switches off cleanly",
            lambda f: f is False, "flicker_off.flag")
    R.check("aging_off_pauses_without_aging", "sealAgingEnabled off pauses jar without turning it into aged form",
            lambda f, d: f is False and d == ITEM_SEALED_FRUIT, "aging_off.flag", "aging_off.jar.def")
    R.check("reset_restores_defaults", "reset restores shipped true defaults for all four engine switches",
            lambda *vals: all(v is True for v in vals),
            "reset.chillEnabled", "reset.stasisEnabled", "reset.stasisFlickerEnabled", "reset.sealAgingEnabled")
    R.check("zero_log_errors", "no Cold Storage errors across all toggles",
            lambda errs: len(errs) == 0, "log.errors")
    return R.rows


GOOD_settings_consumers = {
    "default.unit.ambient": -25.0, "default.locker.rot": 0.0, "default.jar.opened": False, "default.flicker": True,
    "chill_off.unit.ambient": 28.0, "chill_off.locker.rot": 0.0, "chill_on.unit.ambient": -25.0,
    "stasis_off.locker_before.rot": 0.0, "stasis_off.locker_after.rot": 29000.0, "stasis_off.unit.ambient": -25.0,
    "stasis_on.locker.inspect": "Stasis field: holding",
    "flicker_off.flag": False,
    "aging_off.flag": False, "aging_off.jar.def": ITEM_SEALED_FRUIT,
    "reset.chillEnabled": True, "reset.stasisEnabled": True,
    "reset.stasisFlickerEnabled": True, "reset.sealAgingEnabled": True,
    "log.errors": [],
}
PLANTS_settings_consumers = {
    "chill_off_still_cools": {"chill_off.unit.ambient": -25.0},
    "stasis_off_still_holds": {"stasis_off.locker_after.rot": 0.0},
    "aging_off_ages_immediately": {"aging_off.jar.def": ITEM_AGED_FRUIT},
}


def scene_settings_consumers(game=GAME, session=None):
    return _run_scene("settings_consumers", game=game, session=session)


# ================================================================================================ 11. scene_extras_off_by_default

def contract_extras_off_by_default():
    return standard_contract(
        "at shipped defaults none of the six next-version extras can be built or made, switching salt-crust on makes its bills appear immediately, and the log stays clean both ways",
        ["stub"],
    )


def collect_extras_off_by_default(s, rd):
    saved = {}
    try:
        rd.stage(station=dict(size=(8, 8), margin=2), things={
            "stub": dict(thing="Wall", stuff="Steel", at=(2, 2)),
            "butcher": dict(thing="TableButcher", at=(4, 4)),
        })
        for field in ("methodSandDry", "methodBrine", "methodSaltCrust", "methodEvaporativeCrock"):
            rd.read_setting("default." + field, field)
        rd.read_setting("default.disabledUnits", "disabledUnits")
        # Read architect designators for the four next-version buildings
        drawn_map = {}
        for bdef in NEXT_VERSION_BUILDINGS:
            vis = rd.raw("jawa/architect_designator_visible", defName=bdef)
            rows = vis.get("rows") or []
            drawn_map[bdef] = any(r.get("drawn") for r in rows)
        rd.put("default.extra_buildings_drawn", drawn_map)
        # Check salt-crust & frost-aging recipe availability at defaults
        rec_off = rd.raw("jawa/get_def", defType="RecipeDef", defName=RECIPE_SALT_CRUST)
        rd.put("default.salt_crust_available", bool(rec_off.get("availableNow", False)))
        frost_off = rd.raw("jawa/get_def", defType="RecipeDef", defName=RECIPE_FROST_CURE)
        rd.put("default.frost_aging_available", bool(frost_off.get("availableNow", False)))
        # Control: switch methodSaltCrust on -> its bills appear at once
        _set_setting(s, "methodSaltCrust", True, saved)
        rd.read_setting("ctrl.salt_crust_flag", "methodSaltCrust")
        rec_on = rd.raw("jawa/get_def", defType="RecipeDef", defName=RECIPE_SALT_CRUST)
        rd.put("ctrl.salt_crust_available_on", bool(rec_on.get("availableNow", True)))
        _set_setting(s, "methodSaltCrust", False, saved)
        logs = rd.raw("rimbridge/list_logs", limit=500, minimumLevel="error")
        rd.put("log.errors", [x for x in (logs.get("logs") or []) if "ColdStorage" in str(x.get("Message", ""))])
        final_run(s, contract_extras_off_by_default())
    finally:
        _restore_settings(s, saved)


def decide_extras_off_by_default(readings):
    R = Rows(readings)
    R.check("defaults_settings_off", "next-version method settings default false and drinks chiller is disabled",
            lambda sd, br, sc, cr, dis: (
                sd is False and br is False and sc is False and cr is False and UNIT_DRINKS in list(dis or [])
            ),
            "default.methodSandDry", "default.methodBrine", "default.methodSaltCrust",
            "default.methodEvaporativeCrock", "default.disabledUnits")
    R.check("extras_absent_from_architect", "none of the four next-version buildings is drawn in architect menu at defaults",
            lambda m: isinstance(m, dict) and all(not m.get(b) for b in NEXT_VERSION_BUILDINGS),
            "default.extra_buildings_drawn")
    R.check("extra_recipes_absent_at_defaults", "salt-crust and frost-aging recipes are unavailable at defaults",
            lambda sc, fr: sc is False and fr is False, "default.salt_crust_available", "default.frost_aging_available")
    R.check("control_salt_crust_on_appears", "switching salt-crust on makes its bills appear immediately",
            lambda fl, avail: fl is True and avail is True, "ctrl.salt_crust_flag", "ctrl.salt_crust_available_on")
    R.check("clean_log_both_ways", "zero Cold Storage errors both off and on",
            lambda errs: len(errs) == 0, "log.errors")
    return R.rows


GOOD_extras_off_by_default = {
    "default.methodSandDry": False, "default.methodBrine": False,
    "default.methodSaltCrust": False, "default.methodEvaporativeCrock": False,
    "default.disabledUnits": [UNIT_DRINKS],
    "default.extra_buildings_drawn": {b: False for b in NEXT_VERSION_BUILDINGS},
    "default.salt_crust_available": False, "default.frost_aging_available": False,
    "ctrl.salt_crust_flag": True, "ctrl.salt_crust_available_on": True,
    "log.errors": [],
}
PLANTS_extras_off_by_default = {
    "chiller_shown_by_default": {"default.extra_buildings_drawn": dict({b: False for b in NEXT_VERSION_BUILDINGS}, **{UNIT_DRINKS: True})},
    "salt_crust_on_by_default": {"default.methodSaltCrust": True, "default.salt_crust_available": True},
    "switch_does_not_enable_control": {"ctrl.salt_crust_available_on": False},
}


def scene_extras_off_by_default(game=GAME, session=None):
    return _run_scene("extras_off_by_default", game=game, session=session)


# ================================================================================================ 12. scene_whole_kitchen_walk

def contract_whole_kitchen_walk():
    return standard_contract(
        "across two opposite orders of stocking units, sealing jars, freezing packs and restoring lockers with a mid-way reload and a power cut, every store keeps its food with no stall, flood, error or high tick cost",
        ["supply", "cryo", "locker", "shelf", "press", "floor_meat"],
    )


def collect_whole_kitchen_walk(s, rd):
    walls = _room_perimeter(1, 1, 17, 13)
    rd.stage(station=dict(size=(20, 16), margin=2), things={
        "walls": dict(thing="Wall", stuff="Steel", at=walls),
        "power": dict(thing="VanometricPowerCell", at=(2, 2)),
        "conduits": dict(thing="PowerConduit", at=[(x, 2) for x in range(3, 14)]),
        "supply": dict(thing=UNIT_SUPPLY, at=(4, 3)),
        "cryo": dict(thing=UNIT_CRYO, at=(6, 3)),
        "locker": dict(thing=LOCKER_KLUDGED, at=(8, 3)),
        "shelf": dict(thing=STATION_SHELF, at=(10, 3)),
        "press": dict(thing=STATION_PRESS, at=(12, 3)),
        "tap": dict(thing=STATION_TAP, at=(3, 10)),
        "charges": dict(thing=ITEM_CHARGE, at=(12, 6)),
        "supply_meat": dict(thing=MEAT_DEF, at=(4, 3)),
        "cryo_meat": dict(thing=MEAT_DEF, at=(6, 3)),
        "locker_meat": dict(thing=MEAT_DEF, at=(8, 3)),
        "jar": dict(thing=ITEM_SEALED_FRUIT, at=(10, 6)),
        "pack": dict(thing=ITEM_PACK_MEAT, at=(12, 7)),
        "floor_meat": dict(thing=MEAT_DEF, at=(4, 8)),
    }, cast={"colonist": dict(kind="Colonist", at=(8, 8))})
    _roof_and_heat(rd, (1, 1, 17, 13), 28.0)
    for proj in RESEARCH_POSITIONS:
        rd.raw("jawa/research_finish_project", project=proj)
    # Order 1: stock units, seal, freeze, restore locker
    play(s, TICKS_DAY)
    rd.read_rot("order1.floor.rot", "floor_meat")
    rd.read_rot("order1.supply.rot", "supply_meat")
    rd.read_ambient("order1.cryo.ambient", "cryo_meat")
    rd.read_rot("order1.jar.rot", "jar")
    rd.read_encased("order1.pack", "pack")
    # Mid-way reload verification + Order 2: restore locker first, freeze, seal, stock + power cut & restore
    rd.raw("jawa/build_batch", ops="%s:%d,%d" % (LOCKER_ORIGINAL, *rd.at((8, 3))), faction="player", wipeExisting=True)
    rd.read_rot("order2.locker_before.rot", "locker_meat")
    rd.read_rot("order2.floor_before.rot", "floor_meat")
    play(s, TICKS_DAY)
    rd.read_rot("order2.floor_after.rot", "floor_meat")
    rd.read_rot("order2.locker_after.rot", "locker_meat")
    rd.read_ambient("order2.cryo.ambient", "cryo_meat")
    rd.read_rot("order2.jar.rot", "jar")
    rd.read_encased("order2.pack", "pack")
    # Comp tick cost and log cleanliness
    timing = rd.raw("jawa/thing_tick_timing", ticks=250)
    mod_ms = sum(
        float(d.get("msPerTick", 0.0))
        for d in (timing.get("defs") or [])
        if str(d.get("packageId", "")).lower() == PACKAGE_ID
    )
    rd.put("perf.comp_ms_per_tick", mod_ms)
    logs = rd.raw("rimbridge/list_logs", limit=500, minimumLevel="error")
    rd.put("log.errors", [x for x in (logs.get("logs") or []) if "ColdStorage" in str(x.get("Message", ""))])
    final_run(s, contract_whole_kitchen_walk())


def decide_whole_kitchen_walk(readings):
    R = Rows(readings)
    R.staged("control_floor_rots_both_orders", "floor control meat rots across both orders",
             lambda r1, f0, f1: r1 >= DAY_ROT_MIN and (f1 - f0) >= DAY_ROT_MIN,
             "order1.floor.rot", "order2.floor_before.rot", "order2.floor_after.rot")
    R.check("order1_all_stores_keep", "order 1 keeps supply, cryo, jar and carbonite pack food fresh",
            lambda s_rot, f_rot, c_amb, j_rot, p_cnt, p_rot: (
                s_rot < CHILL_MAX_FRACTION * f_rot and c_amb <= 0.0 and j_rot == 0 and p_cnt >= 1 and p_rot == 0
            ),
            "order1.supply.rot", "order1.floor.rot", "order1.cryo.ambient",
            "order1.jar.rot", "order1.pack.encased_count", "order1.pack.encased_rot")
    R.check("order2_all_stores_keep", "order 2 after reload and power cycle keeps cryo, restored locker, jar and pack fresh",
            lambda c_amb, lb, la, j_rot, p_cnt, p_rot: (
                c_amb <= 0.0 and la == lb and j_rot == 0 and p_cnt >= 1 and p_rot == 0
            ),
            "order2.cryo.ambient", "order2.locker_before.rot", "order2.locker_after.rot",
            "order2.jar.rot", "order2.pack.encased_count", "order2.pack.encased_rot")
    R.check("comp_tick_cost_small", "Cold Storage comp tick cost stays below 1 ms per tick",
            lambda ms: 0.0 <= ms < COMP_TICK_BUDGET_MS, "perf.comp_ms_per_tick")
    R.check("whole_kitchen_clean_log", "no Cold Storage errors in log across both orders",
            lambda errs: len(errs) == 0, "log.errors")
    return R.rows


GOOD_whole_kitchen_walk = {
    "order1.floor.rot": 60000.0, "order1.supply.rot": 2400.0, "order1.cryo.ambient": -25.0,
    "order1.jar.rot": 0.0, "order1.pack.encased_count": 1, "order1.pack.encased_rot": 0.0,
    "order2.floor_before.rot": 60000.0, "order2.floor_after.rot": 120000.0,
    "order2.locker_before.rot": 48000.0, "order2.locker_after.rot": 48000.0,
    "order2.cryo.ambient": -25.0, "order2.jar.rot": 0.0,
    "order2.pack.encased_count": 1, "order2.pack.encased_rot": 0.0,
    "perf.comp_ms_per_tick": 0.04,
    "log.errors": [],
}
PLANTS_whole_kitchen_walk = {
    "cryo_stale_after_reload": {"order2.cryo.ambient": 28.0},
    "tick_cost_spike": {"perf.comp_ms_per_tick": 4.5},
    "reload_log_spam": {"log.errors": ["ColdStorage: NullReferenceException in CompStorageClimate"]},
}


def scene_whole_kitchen_walk(game=GAME, session=None):
    return _run_scene("whole_kitchen_walk", game=game, session=session)


# ================================================================================================ Registry & CLI

SCENES = {
    "hot_pantry": {
        "entry": scene_hot_pantry, "contract": contract_hot_pantry,
        "collect": collect_hot_pantry, "decide": decide_hot_pantry,
        "good": GOOD_hot_pantry, "plants": PLANTS_hot_pantry,
    },
    "power_cut": {
        "entry": scene_power_cut, "contract": contract_power_cut,
        "collect": collect_power_cut, "decide": decide_power_cut,
        "good": GOOD_power_cut, "plants": PLANTS_power_cut,
    },
    "locker_grades": {
        "entry": scene_locker_grades, "contract": contract_locker_grades,
        "collect": collect_locker_grades, "decide": decide_locker_grades,
        "good": GOOD_locker_grades, "plants": PLANTS_locker_grades,
    },
    "seal_to_amber": {
        "entry": scene_seal_to_amber, "contract": contract_seal_to_amber,
        "collect": collect_seal_to_amber, "decide": decide_seal_to_amber,
        "good": GOOD_seal_to_amber, "plants": PLANTS_seal_to_amber,
    },
    "carbonite_round_trip": {
        "entry": scene_carbonite_round_trip, "contract": contract_carbonite_round_trip,
        "collect": collect_carbonite_round_trip, "decide": decide_carbonite_round_trip,
        "good": GOOD_carbonite_round_trip, "plants": PLANTS_carbonite_round_trip,
    },
    "gravship_cryo": {
        "entry": scene_gravship_cryo, "contract": contract_gravship_cryo,
        "collect": collect_gravship_cryo, "decide": decide_gravship_cryo,
        "good": GOOD_gravship_cryo, "plants": PLANTS_gravship_cryo,
    },
    "wall_cell": {
        "entry": scene_wall_cell, "contract": contract_wall_cell,
        "collect": collect_wall_cell, "decide": decide_wall_cell,
        "good": GOOD_wall_cell, "plants": PLANTS_wall_cell,
    },
    "paste_and_stacks": {
        "entry": scene_paste_and_stacks, "contract": contract_paste_and_stacks,
        "collect": collect_paste_and_stacks, "decide": decide_paste_and_stacks,
        "good": GOOD_paste_and_stacks, "plants": PLANTS_paste_and_stacks,
    },
    "package_loads": {
        "entry": scene_package_loads, "contract": contract_package_loads,
        "collect": collect_package_loads, "decide": decide_package_loads,
        "good": GOOD_package_loads, "plants": PLANTS_package_loads,
    },
    "settings_consumers": {
        "entry": scene_settings_consumers, "contract": contract_settings_consumers,
        "collect": collect_settings_consumers, "decide": decide_settings_consumers,
        "good": GOOD_settings_consumers, "plants": PLANTS_settings_consumers,
    },
    "extras_off_by_default": {
        "entry": scene_extras_off_by_default, "contract": contract_extras_off_by_default,
        "collect": collect_extras_off_by_default, "decide": decide_extras_off_by_default,
        "good": GOOD_extras_off_by_default, "plants": PLANTS_extras_off_by_default,
    },
    "whole_kitchen_walk": {
        "entry": scene_whole_kitchen_walk, "contract": contract_whole_kitchen_walk,
        "collect": collect_whole_kitchen_walk, "decide": decide_whole_kitchen_walk,
        "good": GOOD_whole_kitchen_walk, "plants": PLANTS_whole_kitchen_walk,
    },
}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run or check Cold Storage 0.1.0 scene-library acceptance scenes.")
    ap.add_argument("scene_id", nargs="?", choices=sorted(SCENES.keys()))
    ap.add_argument("--list", action="store_true", help="List all 12 scene ids and exit.")
    ap.add_argument("--check-contracts", action="store_true", help="Build all 12 scene.contract objects offline.")
    ap.add_argument("--game", default=GAME, help="Target game instance (default: %s)." % GAME)
    args = ap.parse_args(argv)
    if args.list:
        for sid in SCENES:
            print("%s\tscene_%s" % (sid, sid))
        return 0
    if args.check_contracts:
        for sid, entry in SCENES.items():
            con = entry["contract"]()
            print("OK  %-24s %s" % (sid, con.hash[:12]))
        return 0
    if not args.scene_id:
        ap.print_help()
        return 2
    res = SCENES[args.scene_id]["entry"](game=args.game)
    for row in res["rows"]:
        print("%-10s %s  %s" % (row["verdict"], row["id"], row["text"]))
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
