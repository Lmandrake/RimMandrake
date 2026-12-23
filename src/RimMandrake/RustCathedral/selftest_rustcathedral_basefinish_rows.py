"""selftest_rustcathedral_basefinish_rows.py -- validation.py's live `base_finish` chain, run offline against a fake Cathedral
game (RUSTCATHEDRAL_BASE_FINISH_BUILD_1 A5, A7, A8, A9). L0: it proves what the rows can tell apart, never the mod.

The faithful fake must read PASS on every row. Then one fault at a time is planted in the fake game, and the row that owns
the fault must read FAIL. A map of another biome must read UNMEASURED and must never be regenerated; a map with no water
must leave the eel rows UNMEASURED and every other row PASS."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from modcheck import TestContext  # noqa: E402

FAILS = []
SITE, OFF, LOWERS, BACK, S_OFF, S_ON, EELS, E_OFF = (
    "base_finish_stands_on_a_cathedral_map", "line_cycle_off_never_rolls_and_leaves_the_band",
    "line_cycle_lowers_bands_one_to_three_by_one_and_leaves_the_worst", "line_cycle_switched_off_mid_roll_gives_the_band_back",
    "strays_off_leaves_no_strays", "strays_lie_dried_out_at_the_edge_and_none_lives",
    "eels_live_in_the_canals_and_stay_on_water", "eels_off_leaves_no_eels")
ROWS = (SITE, OFF, LOWERS, BACK, S_OFF, S_ON, EELS, E_OFF)
WATER_X = 100                       # the canal: one column of water; every other cell is deck plate


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


class FakeGame(object):
    """The parts of a game the chain reads, with RM_AttitudeKernel's band arithmetic. `fault` plants one defect."""

    def __init__(self, v, fault=None, biome=None, water=True):
        self.v, self.fault, self.water = v, fault, water
        self.biome = biome or v.BIOME
        self.settings = {"humMechanicEnabled": "True", "lineCycleEnabled": "True", "coolantEelsEnabled": "True", "straysEnabled": "True"}
        self.ticks, self.map_id, self.regens = 1000, 1, 0
        self.irritation, self.standing, self.stage, self.raw = 0.0, -10, 0, 0
        self.roll_until = None
        self.eels, self.strays = [], []

    def _ticks(self):
        return self.ticks

    def on(self, field):
        return self.settings[field] == "True"

    def advance(self, n):
        self.ticks += n
        if self.roll_until is not None and (self.ticks >= self.roll_until
                                            or not self.on("lineCycleEnabled") and self.fault != "roll_ignores_switch"):
            self.roll_until = None
        if n >= 250:
            c = max(0.0, min(100.0, self.irritation - 0.5 * self.standing))
            raw = sum(1 for x in (10, 30, 55, 80) if c >= x)
            if raw < self.raw and c >= (10, 30, 55, 80)[self.raw - 1] - 6:
                raw = self.raw
            self.raw = raw
        if self.fault == "eel_walks_ashore" and self.eels and self.ticks % 2 == 0:
            self.eels[0] = (WATER_X + 1, 50)

    def shown(self):
        band = 0 if self.stage == 0 else self.raw
        if self.roll_until is None or self.fault == "roll_drops_nothing":
            return band
        if band >= 4:
            return 3 if self.fault == "worst_drops_too" else 4
        return max(0, band - 1)

    def regenerate(self):
        self.map_id += 1
        self.regens += 1
        self.roll_until = None
        eels = self.on("coolantEelsEnabled") or self.fault == "eels_ignore_switch"
        self.eels = [(WATER_X, 40 + i) for i in range(4)] if eels and self.water and self.fault != "no_eels" else []
        strays = self.on("straysEnabled") or self.fault == "strays_ignore_switch"
        self.strays = [(3, 20 + 10 * i) for i in range(5)] if strays and self.fault != "no_strays" else []
        if self.strays and self.fault == "stray_inland":
            self.strays[0] = (60, 60)

    def pawns(self):
        scaria = {"hediffs": [{"def": "Scaria"}]}
        rows = [{"kind": "RM_CoolantEel", "x": x, "z": z, "dead": False, "health": {"hediffs": []}} for x, z in self.eels]
        rows += [{"kind": "Rat", "x": x, "z": z, "dead": True, "health": scaria} for x, z in self.strays]
        rows.append({"kind": "Colonist", "x": 125, "z": 125, "dead": True, "health": {"hediffs": []}})   # an old ruin's dead
        if self.fault == "stray_alive" and self.strays:
            rows.append({"kind": "Rat", "x": 3, "z": 90, "dead": False, "health": scaria})
        return rows

    def call(self, tool, **kw):
        ok = {"success": True}
        if tool == "jawa/map_info":
            return dict(ok, mapBiome=self.biome, mapId=self.map_id, sizeX=250, sizeZ=250)
        if tool == "jawa/mod_settings_field":
            if kw["action"] == "set":
                self.settings[kw["field"]] = str(kw["value"])
            return dict(ok, value=self.settings[kw["field"]])
        if tool == "jawa/map_comp_read":
            have = {"irritation": self.irritation, "standing": self.standing, "stage": self.stage, "currentBand": self.raw}
            return dict(ok, values=dict((m, str(have[m])) for m in kw["members"].split(",")))
        if tool == "jawa/map_comp_set":
            self.irritation = float(kw["value"])
            return ok
        if tool == "jawa/cathedral_attitude_set_stage":
            self.stage = kw["stage"]
            return dict(ok, present=True)
        if tool == "jawa/fire_incident":
            can = self.on("lineCycleEnabled") or self.fault == "roll_ignores_switch"
            if kw.get("dryRun"):
                return {"success": can, "canFireNow": can, "fired": False}
            self.roll_until = self.ticks + 3600            # TryExecute never asks CanFireNow, as in the game
            return dict(ok, canFireNow=can, fired=True)
        if tool == "jawa/static_call":
            return dict(ok, result="LINECYCLE active %s | elapsed 0/3600 | stopped 0/eligible 0 | band %d"
                                   % (self.roll_until is not None, self.shown()))
        if tool == "rimworld/execute_debug_action":
            self.regenerate()
            return ok
        if tool == "rimworld/get_ui_state":
            return dict(ok, programState="Playing")
        if tool == "rimworld/get_game_info":
            return dict(ok, mapCount=1, ticksGame=self.ticks)
        if tool == "rimbridge/get_bridge_status":
            return dict(ok, state={"automationReady": True, "longEventPending": False})
        if tool == "jawa/spawn_pawn":
            return ok
        if tool == "jawa/list_pawns":
            return dict(ok, pawns=self.pawns())
        if tool == "jawa/list_things":
            return dict(ok, things=[{"id": "Corpse%d" % i, "x": p["x"], "z": p["z"]} for i, p in enumerate(self.pawns()) if p["dead"]])
        if tool == "jawa/comp_read":
            return dict(ok, values={"Stage": "Rotting" if self.fault == "stray_fresh" else "Dessicated"})
        if tool == "jawa/get_terrain_batch":
            names = set()
            for rect in kw["rects"].split(";"):
                x, _z, w, _h = (int(n) for n in rect.split(","))
                wet = self.water and x <= WATER_X < x + w
                names.update((["RM_CanalWater"] if wet else []) + (["RM_DeckPlate"] if w > 1 or not wet else []))
            return dict(ok, distinctTerrains=sorted(names))
        if tool == "jawa/get_defs":
            names = [d.split("/")[1] for d in kw["defs"].split(";")]
            return dict(ok, defs=[{"defName": n, "fields": {"tags": ["Water"] if n == "RM_CanalWater" else []}} for n in names])
        return {"success": False, "error": "fake does not know %s" % tool}


class Context(TestContext):
    def wait_ticks(self, n, _chunk=2000):
        if self._guard():
            self.game.advance(n)


def run(v, **kw):
    game = FakeGame(v, **kw)
    t = Context(game)
    t.game = game
    dict(v.suite.chains)["base_finish"](t)
    return dict((c.name, c.verdict) for c in t.components), dict((c.name, c.detail) for c in t.components), game


def main():
    spec = importlib.util.spec_from_file_location("rc_rows", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    if "base_finish" not in dict(v.suite.chains if v.suite else ()):
        check("validation.py has the base_finish chain", False, "no such chain")
        return 1

    got, why, game = run(v)
    check("the rows are the eight named ones, in order", tuple(got) == ROWS, tuple(got))
    check("faithful game: every row PASS", set(got.values()) == {"PASS"}, why)
    check("the player's settings and the hum's stage come back", set(game.settings.values()) == {"True"} and game.stage == 0,
          (game.settings, game.stage))

    for fault, row in (("roll_ignores_switch", OFF), ("roll_drops_nothing", LOWERS), ("worst_drops_too", LOWERS),
                       ("strays_ignore_switch", S_OFF), ("no_strays", S_ON), ("stray_inland", S_ON), ("stray_alive", S_ON),
                       ("stray_fresh", S_ON), ("no_eels", EELS), ("eel_walks_ashore", EELS), ("eels_ignore_switch", E_OFF)):
        got, why, _g = run(v, fault=fault)
        check("%s: %s reads FAIL" % (fault, row), got[row] == "FAIL", (got, why[row]))
        others = [r for r in (S_OFF, S_ON, EELS) if r != row and got[r] != "PASS"]
        check("%s: the rows it does not touch still PASS" % fault, not others, [(r, got[r], why[r]) for r in others])

    got, why, game = run(v, biome="TemperateForest")
    check("another biome: every row UNMEASURED and no map regenerated", set(got.values()) == {"UNMEASURED"} and game.regens == 0,
          (got, game.regens))
    check("another biome: the row names the command that makes the site", v.SITE_COMMAND in str(why[SITE]), why[SITE])

    got, why, _g = run(v, water=False)
    want = dict((r, "UNMEASURED" if r in (EELS, E_OFF) else "PASS") for r in ROWS)
    check("a tile with no water: only the eel rows are UNMEASURED", got == want, (got, why[EELS]))

    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    check("no text says that the bridge cannot generate a Cathedral map", "cannot generate one" not in src)
    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
