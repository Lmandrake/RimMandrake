"""selftest_rustcathedral_stage_hum_rows.py -- offline checks for CATHEDRAL_STAGE_HUM_BRIDGE_1 (A1, A2, and the
non-Cathedral guard in JawaBenchCathedralAttitudeTools.cs). L0: it proves the static contract and what validation.py's
`stage_hum_bridge` rows can tell apart, never a live game.

1. Static contract (`validation.stage_hum_problems`):
   - `RM_RustCathedralAttitude.xml` defines `<stageParams>` in data (stage 0 WARY bandCeiling=0 / decayRateMultiplier=1,
     stages 1 TOLERATED and 2 VOUCHED unrestricted ceiling / decayRateMultiplier > 1, no duplicate stages).
   - `RM_MapComponent_BiomeAttitude.cs` exposes SetStage/GetStage/GetBand/GetRawBand, scribes `stage` and `displayBand`,
     clamps `displayBand` via `ClampToStage`, applies stage decay multiplier in `DecayIrritation`, and leaves raw
     `ComputeBand` stage-blind.
   - `JawaBenchCathedralAttitudeTools.cs` exposes `jawa/cathedral_attitude_set_stage` via `ResolveLiveType`, runs inside
     `ctx.OnMain(..., cancellationToken)`, and checks `getStageMethod` (< 0 -> `present = false`) BEFORE invoking
     `setStageMethod` so non-Cathedral maps never mutate `comp.stage` or report `present = true` with `stage = -1`
     (bridge review cs18 `cathedral-stage-present-on-every-map`).
   Each planted break must redden `stage_hum_problems`.

2. Live chain `stage_hum_bridge` against a fake Cathedral game:
   - Faithful fake reads PASS on every row and restores the map's attitude and settings.
   - Single-fault injection: each defect reddens its owning row while unaffected rows stay PASS and teardown restores.
   - Another biome reads UNMEASURED with zero settings writes and zero save/load calls.
   - Refused save or load reads UNMEASURED on the persistence row, never PASS or FAIL."""
import importlib.util
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TOOL_SRC = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools",
                        "JawaBenchCathedralAttitudeTools.cs")
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from modcheck import TestContext  # noqa: E402

FAILS = []
SITE, WARY_FLAT, TOLERATED_RECOVERY, SAVE_LOAD = (
    "stage_hum_bridge_stands_on_a_cathedral_map",
    "wary_stage_flattens_display_band_and_dark_flip_returns_to_flat",
    "tolerated_stage_widens_band_range_and_accelerates_recovery",
    "stage_baseline_survives_save_and_load",
)
ROWS = (SITE, WARY_FLAT, TOLERATED_RECOVERY, SAVE_LOAD)
TICKS_PER_DAY = 60000.0
CHECK_INTERVAL = 250


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


class FakeGame(object):
    """The parts of a RimWorld Cathedral map that `stage_hum_bridge` drives, using RM_AttitudeKernel's band,
    stage-ceiling, exponential decay, and ExposeData save/load rules. `fault` plants one defect."""

    def __init__(self, v, fault=None, biome=None):
        self.v, self.fault = v, fault
        self.biome = biome or v.BIOME
        self.settings = {
            "humMechanicEnabled": "True",
            "irritationDecayRateMultiplier": "1",
        }
        self.settings_writes = 0
        self.save_calls = 0
        self.load_calls = 0
        self.saved = {}
        self.ticks = 50000
        self.irritation = 0.0
        self.standing = -10
        self.stage = 0
        self.raw = 0
        self.display = 0

    def _ticks(self):
        return self.ticks

    def on(self, field):
        return self.settings[field] == "True"

    def _ceiling(self, stage):
        if stage == 0:
            return 4 if self.fault == "wary_not_clamped" else 0
        if stage == 1 and self.fault == "tolerated_stays_clamped":
            return 0
        return 4

    def _decay_mult(self, stage):
        if stage in (1, 2):
            return 1.0 if self.fault == "tolerated_same_decay" else 1.5
        return 1.0

    def _clamp(self, raw_band, stage):
        c = self._ceiling(stage)
        return max(0, min(raw_band, c))

    def _decay_step(self):
        if self.irritation <= 0.0 or self.fault == "no_decay":
            return
        rate_setting = float(self.settings["irritationDecayRateMultiplier"])
        stage_mult = self._decay_mult(self.stage)
        half_life_days = max(0.01, 1.0 / max(0.01, rate_setting * stage_mult))
        half_life_ticks = half_life_days * TICKS_PER_DAY
        factor = math.pow(0.5, CHECK_INTERVAL / half_life_ticks)
        self.irritation *= factor
        if self.irritation < 0.05:
            self.irritation = 0.0

    def advance(self, n):
        self.ticks += n
        if not self.on("humMechanicEnabled"):
            return
        steps = n // CHECK_INTERVAL
        for _ in range(steps):
            self._decay_step()
            comp = max(0.0, min(100.0, self.irritation - 0.5 * self.standing))
            raw = sum(1 for x in (10, 30, 55, 80) if comp >= x)
            if raw < self.raw and comp >= (10, 30, 55, 80)[self.raw - 1] - 6:
                raw = self.raw
            if self.fault == "wary_clamps_raw_band" and self.stage == 0:
                raw = 0
            self.raw = raw
            self.display = self._clamp(self.raw, self.stage)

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
            if self.fault == "comp_read_refused":
                return {"success": False, "error": "comp read refused"}
            have = {
                "irritation": self.irritation,
                "standing": self.standing,
                "stage": self.stage,
                "currentBand": self.raw,
                "displayBand": self.display,
            }
            return dict(ok, values=dict((m, str(have[m])) for m in kw["members"].split(",")))
        if tool == "jawa/map_comp_set":
            member = kw["member"]
            if member == "irritation":
                self.irritation = float(kw["value"])
            else:
                return {"success": False, "error": "unknown member %s" % member}
            return ok
        if tool == "jawa/cathedral_attitude_set_stage":
            if self.biome != self.v.BIOME:
                return dict(ok, present=False, reason="no RM_BiomeAttitudeDef targets this map's biome")
            if self.fault == "stage_setter_ignored":
                return dict(ok, present=True, stage=self.stage, displayBand=self.display, rawBand=self.raw)
            new_stage = int(kw["stage"])
            if self.fault == "dark_flip_sticky" and self.stage == 2 and new_stage == 0:
                self.stage = 0
                # Bug: forgot to re-clamp displayBand on dark flip
                return dict(ok, present=True, stage=self.stage, displayBand=self.display, rawBand=self.raw)
            self.stage = new_stage
            self.display = self._clamp(self.raw, self.stage)
            return dict(ok, present=True, stage=self.stage, displayBand=self.display, rawBand=self.raw)
        if tool == "rimworld/save_game":
            self.save_calls += 1
            if self.fault == "save_refused":
                return {"success": False, "error": "save refused"}
            name = kw["saveName"]
            self.saved[name] = {
                "irritation": self.irritation,
                "standing": self.standing,
                "stage": 0 if self.fault == "save_drops_stage" else self.stage,
                "raw": self.raw,
                "display": 0 if self.fault == "save_drops_display_band" else self.display,
            }
            return ok
        if tool == "rimworld/load_game_ready":
            self.load_calls += 1
            if self.fault == "load_refused":
                return {"success": False, "error": "load refused"}
            name = kw["saveName"]
            if name not in self.saved:
                return {"success": False, "error": "save not found: %s" % name}
            snap = self.saved[name]
            self.irritation = snap["irritation"]
            self.standing = snap["standing"]
            self.stage = snap["stage"]
            self.raw = snap["raw"]
            self.display = snap["display"]
            return ok
        return {"success": False, "error": "fake does not know %s" % tool}


class Context(TestContext):
    def wait_ticks(self, n, _chunk=2000):
        if self._guard():
            self.game.advance(n)


def run(v, **kw):
    game = FakeGame(v, **kw)
    t = Context(game)
    t.game = game
    dict(v.suite.chains)["stage_hum_bridge"](t)
    return dict((c.name, c.verdict) for c in t.components), dict((c.name, c.detail) for c in t.components), game


def _plant_file(path, old, new):
    text = open(path, encoding="utf-8").read()
    assert old in text, (path, old)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text.replace(old, new, 1))


def test_static_contract(v):
    if not hasattr(v, "stage_hum_problems"):
        check("validation.py defines stage_hum_problems", False, "missing stage_hum_problems")
        return
    bad, unmeasured = v.stage_hum_problems()
    check("shipped stage_hum static contract clean", not bad and not unmeasured, (bad, unmeasured))

    # Planted breaks on temp copies of mod_root and tool_path
    xml_rel = os.path.join("Defs", "RM_BiomeAttitudeDefs", "RM_RustCathedralAttitude.xml")
    comp_rel = os.path.join("Source", "Hum", "RM_MapComponent_BiomeAttitude.cs")

    mod_breaks = [
        ("stage 0 ceiling raised from 0 to 2", xml_rel,
         "<bandCeiling>0</bandCeiling>", "<bandCeiling>2</bandCeiling>"),
        ("stage 1 decay multiplier flattened to 1", xml_rel,
         "<stage>1</stage>\n        <decayRateMultiplier>1.5</decayRateMultiplier>",
         "<stage>1</stage>\n        <decayRateMultiplier>1</decayRateMultiplier>"),
        ("stage 2 entry removed", xml_rel,
         "      <li>\n        <stage>2</stage>\n        <decayRateMultiplier>1.5</decayRateMultiplier>\n      </li>",
         ""),
        ("stage 0 duplicate entry added", xml_rel,
         "    </stageParams>",
         "      <li>\n        <stage>0</stage>\n        <bandCeiling>0</bandCeiling>\n      </li>\n    </stageParams>"),
        ("ExposeData stops scribing stage", comp_rel,
         'Scribe_Values.Look(ref stage, "stage", 0);',
         '// Scribe_Values.Look(ref stage, "stage", 0);'),
        ("ExposeData stops scribing displayBand", comp_rel,
         'Scribe_Values.Look(ref displayBand, "displayBand", -1);',
         '// Scribe_Values.Look(ref displayBand, "displayBand", -1);'),
        ("DecayIrritation ignores stageParams decayRateMultiplier", comp_rel,
         "float stageDecayMultiplier = stageParams?.decayRateMultiplier ?? 1f;",
         "float stageDecayMultiplier = 1f;"),
    ]
    for name, rel, old, new in mod_breaks:
        tmp = tempfile.mkdtemp(prefix="rc_stage_hum_")
        try:
            dst = os.path.join(tmp, "RustCathedral")
            os.makedirs(os.path.dirname(os.path.join(dst, xml_rel)), exist_ok=True)
            os.makedirs(os.path.dirname(os.path.join(dst, comp_rel)), exist_ok=True)
            shutil.copy2(os.path.join(HERE, xml_rel), os.path.join(dst, xml_rel))
            shutil.copy2(os.path.join(HERE, comp_rel), os.path.join(dst, comp_rel))
            _plant_file(os.path.join(dst, rel), old, new)
            got_bad, _u = v.stage_hum_problems(mod_root=dst, tool_path=TOOL_SRC)
            check("static break caught: " + name, bool(got_bad), "stage_hum_problems stayed clean")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # Planted breaks on JawaBenchCathedralAttitudeTools.cs
    tool_breaks = [
        ("bridge tool drops pre-SetStage non-Cathedral guard", "existingStage < 0", "false"),
        ("bridge tool allows negative stage", "if (stage < 0)", "if (false)"),
    ]
    for name, old, new in tool_breaks:
        tmp = tempfile.mkdtemp(prefix="rc_stage_tool_")
        try:
            tool_copy = os.path.join(tmp, "JawaBenchCathedralAttitudeTools.cs")
            shutil.copy2(TOOL_SRC, tool_copy)
            src = open(tool_copy, encoding="utf-8").read()
            if old in src:
                with open(tool_copy, "w", encoding="utf-8") as fh:
                    fh.write(src.replace(old, new, 1))
                got_bad, _u = v.stage_hum_problems(mod_root=HERE, tool_path=tool_copy)
                check("static break caught: " + name, bool(got_bad), "stage_hum_problems stayed clean")
            else:
                check("static break caught: " + name, False, "anchor not found: " + old)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    spec = importlib.util.spec_from_file_location("rc_stage_hum_rows", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)

    test_static_contract(v)

    if "stage_hum_bridge" not in dict(v.suite.chains if v.suite else ()):
        check("validation.py has the stage_hum_bridge chain", False, "no such chain")
        print("FAIL %d" % len(FAILS))
        return 1

    got, why, game = run(v)
    check("the rows are the four named ones, in order", tuple(got) == ROWS, tuple(got))
    check("faithful game: every row PASS", set(got.values()) == {"PASS"}, why)
    check("player settings restored",
          game.settings == {"humMechanicEnabled": "True", "irritationDecayRateMultiplier": "1"},
          game.settings)
    check("map attitude restored (irritation, stage)",
          game.irritation == 0.0 and game.stage == 0,
          (game.irritation, game.stage))

    faults = (
        ("wary_not_clamped", WARY_FLAT),
        ("dark_flip_sticky", WARY_FLAT),
        ("wary_clamps_raw_band", WARY_FLAT),
        ("tolerated_stays_clamped", TOLERATED_RECOVERY),
        ("tolerated_same_decay", TOLERATED_RECOVERY),
        ("save_drops_stage", SAVE_LOAD),
        ("save_drops_display_band", SAVE_LOAD),
        ("stage_setter_ignored", WARY_FLAT),
    )
    for fault, row in faults:
        got, why, g = run(v, fault=fault)
        check("%s: %s reads FAIL" % (fault, row), got[row] == "FAIL", (got, why[row]))
        others = [r for r in (WARY_FLAT, TOLERATED_RECOVERY, SAVE_LOAD)
                  if r != row
                  and not (fault in ("stage_setter_ignored", "tolerated_stays_clamped") and r in (TOLERATED_RECOVERY, SAVE_LOAD))
                  and got[r] != "PASS"]
        check("%s: unaffected rows still PASS" % fault, not others, [(r, got[r], why[r]) for r in others])
        check("%s: teardown restores settings and stage" % fault,
              g.settings == {"humMechanicEnabled": "True", "irritationDecayRateMultiplier": "1"} and g.stage == 0,
              (g.settings, g.stage))

    got, why, game = run(v, biome="TemperateForest")
    check("another biome: every row UNMEASURED", set(got.values()) == {"UNMEASURED"}, got)
    check("another biome: zero settings written and zero save/load calls",
          game.settings_writes == 0 and game.save_calls == 0 and game.load_calls == 0,
          (game.settings_writes, game.save_calls, game.load_calls))
    check("another biome: site row names SITE_COMMAND", v.SITE_COMMAND in str(why[SITE]), why[SITE])

    for fault in ("save_refused", "load_refused"):
        got, why, _g = run(v, fault=fault)
        check("%s: persistence row reads UNMEASURED, never PASS or FAIL" % fault,
              got[SAVE_LOAD] == "UNMEASURED" and got[WARY_FLAT] == "PASS" and got[TOLERATED_RECOVERY] == "PASS",
              got)

    got, why, _g = run(v, fault="no_decay")
    check("no_decay: recovery row reads UNMEASURED when baseline WARY does not decay",
          got[TOLERATED_RECOVERY] == "UNMEASURED", (got, why[TOLERATED_RECOVERY]))

    got, why, game = run(v, fault="comp_read_refused")
    check("comp_read_refused: site PASS and dependent rows UNMEASURED",
          got.get(SITE) == "PASS" and all(got.get(r) == "UNMEASURED" for r in (WARY_FLAT, TOLERATED_RECOVERY, SAVE_LOAD)),
          (got, why))
    check("comp_read_refused: zero settings written and zero save/load calls",
          game.settings_writes == 0 and game.save_calls == 0 and game.load_calls == 0,
          (game.settings_writes, game.save_calls, game.load_calls))

    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
