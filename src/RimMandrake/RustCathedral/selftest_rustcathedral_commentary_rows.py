"""selftest_rustcathedral_commentary_rows.py -- validation.py's live `commentary_pools` chain, run offline against a
fake Cathedral game (CATHEDRAL_STAGE_COMMENTARY_POOLS_1 A4). L0: it proves what the rows can tell apart, never the mod.

The faithful fake must read PASS on every row and restore the map's attitude, settings, and spawned droid. Then one
fault at a time is planted in the fake game, and the row that owns the fault must read FAIL while the rows it does not
touch stay PASS. A map of another biome must read UNMEASURED with zero settings mutations and zero spawned pawns; a
malformed rimworld/list_messages reply or refused droid spawn must read UNMEASURED, never PASS or FAIL."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from modcheck import TestContext  # noqa: E402

FAILS = []
SITE, OFF, ANY_FALLBACK, STAGE_POOLS, COOLDOWN = (
    "commentary_pools_stands_on_a_cathedral_map",
    "commentary_off_stays_silent_on_band_transition",
    "stage_keyed_off_uses_any_stage_pool",
    "stage_keyed_on_fires_each_stage_pool",
    "commentary_cooldown_suppresses_immediate_repeat",
)
ROWS = (SITE, OFF, ANY_FALLBACK, STAGE_POOLS, COOLDOWN)
COOLDOWN_TICKS = 12 * 2500


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


class FakeGame(object):
    """The parts of a RimWorld Cathedral map that `commentary_pools` drives, using RM_AttitudeKernel's band,
    stage-selection, and cooldown rules. `fault` plants one defect."""

    def __init__(self, v, fault=None, biome=None):
        self.v, self.fault = v, fault
        self.biome = biome or v.BIOME
        self.pools = v.commentary_pools_map()
        # Shipped defaults (a8b17de93: stageKeyedCommentaryEnabled defaults OFF).
        self.settings = {
            "humMechanicEnabled": "True",
            "commentaryEnabled": "True",
            "stageKeyedCommentaryEnabled": "False",
        }
        self.settings_writes = 0
        self.ticks = 50000
        self.irritation, self.standing, self.stage, self.raw = 0.0, -10, 0, 0
        self.last_commentary_tick = -999999
        self.droids = []
        self.spawned_count = 0
        self.messages = []

    def _ticks(self):
        return self.ticks

    def on(self, field):
        return self.settings[field] == "True"

    def _pick_line(self, band):
        keyed = self.on("stageKeyedCommentaryEnabled")
        if self.fault == "stage_keyed_off_uses_stage_pool" and not keyed:
            keyed = True
        if self.fault == "stage_keyed_on_uses_any_stage" and keyed:
            keyed = False
        lookup_band = 0 if (self.fault == "stage0_clamped_silent" and self.stage == 0) else band
        lookup_stage = 2 if (self.fault == "stage3_falls_back" and self.stage == 3) else self.stage
        if keyed and (lookup_band, lookup_stage) in self.pools:
            return self.pools[(lookup_band, lookup_stage)][0]
        if (lookup_band, -1) in self.pools:
            return self.pools[(lookup_band, -1)][0]
        return None

    def _maybe_fire_commentary(self, band):
        if not self.on("commentaryEnabled") and self.fault != "commentary_ignores_off":
            return
        if self.fault == "stage_keyed_off_silent" and not self.on("stageKeyedCommentaryEnabled"):
            return
        if not self.droids:
            return
        if self.ticks - self.last_commentary_tick < COOLDOWN_TICKS and self.fault != "cooldown_ignored":
            return
        line = self._pick_line(band)
        if not line:
            return
        self.messages.append({"text": line})
        self.last_commentary_tick = self.ticks

    def advance(self, n):
        self.ticks += n
        if n >= 250 and self.on("humMechanicEnabled"):
            c = max(0.0, min(100.0, self.irritation - 0.5 * self.standing))
            raw = sum(1 for x in (10, 30, 55, 80) if c >= x)
            if raw < self.raw and c >= (10, 30, 55, 80)[self.raw - 1] - 6:
                raw = self.raw
            changed = raw != self.raw
            self.raw = raw
            if changed:
                self._maybe_fire_commentary(raw)

    def call(self, tool, **kw):
        ok = {"success": True}
        if tool == "jawa/map_info":
            return dict(ok, mapBiome=self.biome, mapId=1, sizeX=250, sizeZ=250)
        if tool == "jawa/mod_settings_field":
            if kw["action"] == "set":
                self.settings[kw["field"]] = str(kw["value"])
                self.settings_writes += 1
            return dict(ok, value=self.settings[kw["field"]])
        if tool == "jawa/map_comp_read":
            have = {
                "irritation": self.irritation,
                "standing": self.standing,
                "stage": self.stage,
                "currentBand": self.raw,
                "lastCommentaryTick": self.last_commentary_tick,
            }
            return dict(ok, values=dict((m, str(have[m])) for m in kw["members"].split(",")))
        if tool == "jawa/map_comp_set":
            member = kw["member"]
            if member == "irritation":
                self.irritation = float(kw["value"])
            elif member == "lastCommentaryTick":
                self.last_commentary_tick = int(kw["value"])
            else:
                return {"success": False, "error": "unknown member %s" % member}
            return ok
        if tool == "jawa/cathedral_attitude_set_stage":
            if self.fault == "stage_setter_ignored":
                return dict(ok, present=True, stage=self.stage)
            self.stage = int(kw["stage"])
            return dict(ok, present=True, stage=self.stage)
        if tool == "jawa/spawn_pawn":
            if self.fault == "spawn_refused":
                return {"success": False, "error": "spawn refused"}
            self.spawned_count += 1
            pid = "Mech_Lifter%d" % self.spawned_count
            self.droids.append(pid)
            return dict(ok, pawns=[{"id": pid, "kind": kw["kindDef"], "x": kw["x"], "z": kw["z"]}])
        if tool == "jawa/pawn_force_incapacitate":
            pid = kw.get("pawn")
            if pid in self.droids:
                self.droids.remove(pid)
                return dict(ok, destroyedAfter=True)
            return dict(ok, destroyedAfter=False)
        if tool == "rimworld/list_messages":
            if self.fault == "list_messages_malformed":
                return dict(ok)
            return dict(ok, messages=list(self.messages))
        return {"success": False, "error": "fake does not know %s" % tool}


class Context(TestContext):
    def wait_ticks(self, n, _chunk=2000):
        if self._guard():
            self.game.advance(n)


def run(v, **kw):
    game = FakeGame(v, **kw)
    t = Context(game)
    t.game = game
    dict(v.suite.chains)["commentary_pools"](t)
    return dict((c.name, c.verdict) for c in t.components), dict((c.name, c.detail) for c in t.components), game


def main():
    spec = importlib.util.spec_from_file_location("rc_commentary_rows", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    if "commentary_pools" not in dict(v.suite.chains if v.suite else ()):
        check("validation.py has the commentary_pools chain", False, "no such chain")
        return 1

    got, why, game = run(v)
    check("the rows are the five named ones, in order", tuple(got) == ROWS, tuple(got))
    check("faithful game: every row PASS", set(got.values()) == {"PASS"}, why)
    check("player settings restored to shipped defaults",
          game.settings == {"humMechanicEnabled": "True", "commentaryEnabled": "True", "stageKeyedCommentaryEnabled": "False"},
          game.settings)
    check("map attitude restored (irritation, stage, lastCommentaryTick)",
          game.irritation == 0.0 and game.stage == 0 and game.last_commentary_tick == -999999,
          (game.irritation, game.stage, game.last_commentary_tick))
    check("spawned test droid vanished on teardown", game.spawned_count == 1 and game.droids == [],
          (game.spawned_count, game.droids))

    faults = (
        ("commentary_ignores_off", OFF),
        ("stage_keyed_off_uses_stage_pool", ANY_FALLBACK),
        ("stage_keyed_off_silent", ANY_FALLBACK),
        ("stage_keyed_on_uses_any_stage", STAGE_POOLS),
        ("stage0_clamped_silent", STAGE_POOLS),
        ("stage3_falls_back", STAGE_POOLS),
        ("stage_setter_ignored", STAGE_POOLS),
        ("cooldown_ignored", COOLDOWN),
    )
    for fault, row in faults:
        got, why, g = run(v, fault=fault)
        check("%s: %s reads FAIL" % (fault, row), got[row] == "FAIL", (got, why[row]))
        others = [r for r in (OFF, ANY_FALLBACK, STAGE_POOLS, COOLDOWN)
                  if r != row and not (fault == "stage_setter_ignored" and r in (OFF, ANY_FALLBACK, COOLDOWN))
                  and not (fault == "stage_keyed_off_silent" and r == COOLDOWN)
                  and got[r] != "PASS"]
        check("%s: unaffected rows still PASS" % fault, not others, [(r, got[r], why[r]) for r in others])
        if fault == "stage_keyed_off_silent":
            check("%s: %s reads UNMEASURED when baseline does not fire" % (fault, COOLDOWN),
                  got[COOLDOWN] == "UNMEASURED", (got[COOLDOWN], why[COOLDOWN]))
        check("%s: teardown still vanishes droid and restores stageKeyedCommentaryEnabled" % fault,
              g.droids == [] and g.settings["stageKeyedCommentaryEnabled"] == "False",
              (g.droids, g.settings))

    got, why, game = run(v, biome="TemperateForest")
    check("another biome: every row UNMEASURED", set(got.values()) == {"UNMEASURED"}, got)
    check("another biome: zero settings written and zero pawns spawned",
          game.settings_writes == 0 and game.spawned_count == 0,
          (game.settings_writes, game.spawned_count))
    check("another biome: site row names SITE_COMMAND", v.SITE_COMMAND in str(why[SITE]), why[SITE])

    got, why, game = run(v, fault="list_messages_malformed")
    check("malformed list_messages: probe rows read UNMEASURED, never PASS or FAIL",
          all(got[r] == "UNMEASURED" for r in (OFF, ANY_FALLBACK, STAGE_POOLS, COOLDOWN)), got)

    got, why, game = run(v, fault="spawn_refused")
    check("refused droid spawn: probe rows read UNMEASURED, never PASS or FAIL",
          all(got[r] == "UNMEASURED" for r in (OFF, ANY_FALLBACK, STAGE_POOLS, COOLDOWN)), got)

    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
