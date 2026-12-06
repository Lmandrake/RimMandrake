#!/usr/bin/env python3
"""Offline selftest for the FlowWorks trial site tooling (FLOWWORKS_NORTHSTAR_SITE_PREP_1).

No game, no bridge, no ModsConfig.xml: every bridge answer comes from FakeFlowWorksGame, every
host path from a temp fixture. Proves: the `flowworks` tier and its refusal guards; the
settings table equals the shipped C#; the layout honours plan 3.4; config backup/restore is
byte-exact; prep builds and saves, refuses a second overwrite and stops (exit 3, nothing
saved) without the classification tool; preflight passes the clean prepped site and REFUSES
each deliberate dirt (rain, a pre-filled plot cell, a stray pawn, a cold cell, drifted
settings, a GameCondition, a temp-terrain overlay) naming the row.
"""
import io
import json
import os
import re
import shutil
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import site_spec as S  # noqa: E402
import preflight_flowworks as PF  # noqa: E402
import prep_site as PS  # noqa: E402
from fakegame import FakeFlowWorksGame, FakeTransport  # noqa: E402
from northstar_driver import PASS, FAIL, UNMEASURED  # noqa: E402
from northstar_driver.session import FastSession  # noqa: E402
import modset_builder as M  # noqa: E402

FAILS = []
TMP = tempfile.mkdtemp(prefix="ns_fw_selftest_")
os.environ["RM_GAME_INSTANCE"] = "a"     # P-B1 reads the planted lock of ArchBig, whatever game this shell names
_HOLDER = None


def holder_pid():
    """A live process outside this test's tree: the planted lock's holder (FOUNDRY), so `mine` never decides P-B1."""
    global _HOLDER
    if _HOLDER is None:
        import atexit
        import subprocess
        _HOLDER = subprocess.Popen(["sleep", "3600"])
        atexit.register(_HOLDER.kill)
    return _HOLDER.pid


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def sub(name):
    d = os.path.join(TMP, name)
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- tier
def test_tier():
    check("tier `flowworks` exists", "flowworks" in M.TIERS)
    check("tier `pits` is gone (renamed)", "pits" not in M.TIERS)
    t = M.TIERS["flowworks"]
    check("tier wants bridge + flowworks + gimmesomeslack (GSS rides along: JawaBench playtest runners share one partial class,"
          " 169e004f6) + patches (285a403024: metal, stone and gem walls do not burn)",
          t["want"] == [M.BRIDGE, "mandrake.rm.flowworks", "mandrake.rm.gimmesomeslack", "mandrake.rm.patches"], t["want"])
    check("tier dlc True", t["dlc"] is True)
    clean = ["brrainz.harmony", "ludeon.rimworld"] + list(M.DLC_IDS) + [M.BRIDGE, "mandrake.rm.flowworks"]
    check("guard: clean closure passes", M.tier_guard(t, clean) == [], M.tier_guard(t, clean))
    check("guard: mandrake.rm.pits refused", any("mandrake.rm.pits" in r for r in M.tier_guard(t, clean + ["mandrake.rm.pits"])))
    check("guard: alpha biomes refused", M.tier_guard(t, clean + ["sarg.alphabiomes"]) != [])
    check("guard: a manywaters donor refused", M.tier_guard(t, clean + ["someone.manywaters"]) != [])
    check("guard: a missing DLC refused",
          any("odyssey" in r for r in M.tier_guard(t, [p for p in clean if p != "ludeon.rimworld.odyssey"])))


VEF_CORE = "oskarpotocki.vanillafactionsexpanded.core"


def _fake_installed(drop=()):
    """packageId -> About record for the fw_gss_sitting closure, minus `drop` (a planted missing mod)."""
    deps = {"mandrake.rm.flowworks": ["brrainz.harmony"], "mandrake.rm.gimmesomeslack": ["brrainz.harmony"],
            "mandrake.rm.biomes": ["brrainz.harmony", "mandrake.rm.flowworks"]}  # Alpha Biomes retired 2026-10-18
    # VEF core: named in the tier's want since 58b13ec551 (Biomes needs it once insectoid2 stopped dragging it in)
    pids = ["ludeon.rimworld", "brrainz.harmony", M.BRIDGE, VEF_CORE] + list(M.DLC_IDS) + list(deps)
    return {p: {"packageId": p, "name": p, "deps": deps.get(p, []), "after": [], "before": []}
            for p in pids if p not in drop}


def test_gss_sitting_tier():
    check("tier `fw_gss_sitting` exists", "fw_gss_sitting" in M.TIERS)
    t = M.TIERS["fw_gss_sitting"]
    # CrackedLands ships COMPOSED in mandrake.rm.biomes; its standalone packageId never exists at runtime
    # 285a403024 put mandrake.rm.patches on the flowworks tier only; the sitting tier was not given it
    check("fw_gss_sitting = bridge + flowworks + gimmesomeslack + biomes (carries CrackedLands AND ExplosiveGrowth; River Colors"
          " is in FlowWorks) + VEF core (58b13ec551: Biomes loses VEF comps and map gen NREs without it)",
          t["want"] == [M.BRIDGE, "mandrake.rm.flowworks", "mandrake.rm.gimmesomeslack", "mandrake.rm.biomes", VEF_CORE],
          t["want"])
    check("fw_gss_sitting never wants the composed members' own ids",
          "mandrake.rm.crackedlands" not in t["want"] and "mandrake.rm.explosivegrowth" not in t["want"])
    check("fw_gss_sitting forbids the folded ExplosiveGrowth standalone id (it would load twice)",
          "mandrake.rm.explosivegrowth" in t["forbid"])
    check("fw_gss_sitting dlc True (all five expansions)", t["dlc"] is True)
    check("fw_gss_sitting keeps the flowworks forbids except Alpha Biomes (biomes hard-depends on it)",
          set(M.TIERS["flowworks"]["forbid"]) - {"sarg.alphabiomes"} <= set(t["forbid"])
          and "sarg.alphabiomes" not in t["forbid"] and t["forbid_substr"] == ["manywaters"])
    ordered, missing, refusals = M.resolve_tier("fw_gss_sitting", _fake_installed())
    check("fw_gss_sitting resolves clean on a full fake install", not missing and not refusals, (missing, refusals))
    check("fw_gss_sitting closure carries all five DLCs", all(d in ordered for d in M.DLC_IDS), ordered)
    check("biomes orders after flowworks",
          ordered.index("mandrake.rm.biomes") > ordered.index("mandrake.rm.flowworks"), ordered)
    check("guard still refuses stale pits on this tier", M.tier_guard(t, ordered + ["mandrake.rm.pits"]) != [])
    # planted: the composed biomes mod (CrackedLands's only carrier) not installed -> missing, and the CLI tier build refuses (exit 1, nothing written)
    inst = _fake_installed(drop=("mandrake.rm.biomes",))
    _, missing, _ = M.resolve_tier("fw_gss_sitting", inst)
    check("planted: missing biomes is reported", missing == ["mandrake.rm.biomes"], missing)
    _, missing_v, _ = M.resolve_tier("fw_gss_sitting", _fake_installed(drop=(VEF_CORE,)))
    check("planted: missing VEF core is reported", missing_v == [VEF_CORE], missing_v)
    real_scan, real_argv, real_write = M.scan, sys.argv, M.write_config
    wrote = []
    try:
        M.scan = lambda: inst
        M.write_config = lambda *a: wrote.append(a)
        sys.argv = ["modset_builder.py", "--tier", "fw_gss_sitting"]
        out = io.StringIO()
        real_stdout, sys.stdout = sys.stdout, out
        try:
            rc = M.main()
        finally:
            sys.stdout = real_stdout
    finally:
        M.scan, sys.argv, M.write_config = real_scan, real_argv, real_write
    check("planted: tier build with a missing mod refuses (exit 1)", rc == 1 and "NOT INSTALLED" in out.getvalue(),
          (rc, out.getvalue()[-200:]))
    check("planted: refusal wrote no config", wrote == [])


# ---------------------------------------------------------------- settings vs C#
def test_settings_match_source():
    src_root = os.path.join(S.MOD_DIR, "So" + "urce")
    decl = re.compile(r"public\s+static\s+(bool|float|int)\s+(\w+)\s*=(?!>)\s*([^;]+);")
    for t, rel in S.SETTINGS_SOURCES.items():
        text = open(os.path.join(src_root, rel), encoding="utf-8").read()
        body = text[text.index("class %s" % t.rsplit(".", 1)[1]):]
        found = {}
        pairs = []
        for kind, name, val in decl.findall(body):
            # one declaration may carry several fields (`float a = 4f, b = 2f, c = 1f;`, RM_SheetSettings): split them
            parts = re.split(r",\s*(?=\w+\s*=)", val)
            pairs.append((kind, name, parts[0]))
            pairs.extend((kind,) + tuple(x.strip() for x in p.split("=", 1)) for p in parts[1:])
        for kind, name, val in pairs:
            v = val.strip().rstrip("f")
            m = re.match(r"(?:\(\w+\))?HoseMath\.(\w+)$", v)      # the hose section names HoseMath's own constants
            if m:
                hm = open(os.path.join(src_root, "Hose", "HoseMath.cs"), encoding="utf-8").read()
                v = re.search(r"public const \w+ %s = ([0-9.]+)" % m.group(1), hm).group(1)
            m = re.match(r"RM_SprinklerKernel\.(\w+)$", v)          # the sprinkler section names its kernel's ruled constants
            if m:
                sk = open(os.path.join(src_root, "Sprinklers", "RM_SprinklerKernel.cs"), encoding="utf-8").read()
                v = re.search(r"public const \w+ %s = ([0-9.]+)" % m.group(1), sk).group(1)
            m = re.match(r"(RM_\w+)\.(Default\w+)$", v)        # symbolic default: a public const in another Source file
            if m:
                hit = [open(os.path.join(d, f), encoding="utf-8").read() for d, _, fs in os.walk(src_root) for f in fs
                       if f == m.group(1) + ".cs"]
                v = re.search(r"public const \w+ %s = ([0-9.]+)" % m.group(2), hit[0]).group(1)
            found[name] = (v == "true") if kind == "bool" else float(v)
        want = S.SETTINGS[t]
        check("settings %s: same field set as the C#" % t.rsplit(".", 1)[1], set(found) == set(want),
              "C# only %s / table only %s" % (sorted(set(found) - set(want)), sorted(set(want) - set(found))))
        bad = [f for f in want if f in found and not S.settings_equal(found[f], want[f])]
        check("settings %s: defaults equal the C#" % t.rsplit(".", 1)[1], not bad, bad)
    audit_settings_coverage(src_root)


def _class_body(text, name):
    """The brace-balanced body of `class <name>` (comments/strings are not parsed: settings classes hold neither braces in
    strings nor in comments that would unbalance this)."""
    i = text.index("{", re.search(r"\bclass %s\b" % name, text).end())
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
    return text[i:]


SETTINGS_CLASS = re.compile(r"\bclass (\w+)\s*:\s*ModSettings\b|\bstatic class (\w+Settings)\b")
SCRIBED = re.compile(r'Scribe_Values\.Look\(ref (\w+),')


def settings_coverage(src_root, table=None, sources=None):
    """SITE_SPEC_WIRE_TOWER_COST_KEY: the reverse of the field-set check above, which only sees classes already listed.
    Returns (unlisted classes, {class: Scribed fields the table lacks}). Every ModSettings subclass and every static
    `*Settings` class under Source/ must be in SETTINGS_SOURCES, and every field its own body Scribes must be in SETTINGS
    (the bool/float/int regex above cannot see a string/enum setting, and towerCostMultiplier sat in the C# unlisted)."""
    table = S.SETTINGS if table is None else table
    sources = S.SETTINGS_SOURCES if sources is None else sources
    listed = {t.rsplit(".", 1)[1] for t in sources}
    unlisted, gaps, seen = [], {}, {}
    for d, _, fs in os.walk(src_root):
        if os.sep + "SelfTest" in d or os.sep + "obj" in d:
            continue
        for f in fs:
            if not f.endswith(".cs"):
                continue
            text = open(os.path.join(d, f), encoding="utf-8").read()
            for m in SETTINGS_CLASS.finditer(text):
                name = m.group(1) or m.group(2)
                if name not in listed:
                    unlisted.append("%s (%s)" % (name, os.path.relpath(os.path.join(d, f), src_root)))
                    continue
                t = next(k for k in sources if k.rsplit(".", 1)[1] == name)
                want = table.get(t, {})
                scribed = set(SCRIBED.findall(_class_body(text, name)))
                seen[name] = scribed
                miss = sorted(scribed - set(want) - set(S.UNSAVED_FLAGS) - set(S.NON_SCALAR_SETTINGS.get(name, ())))
                if miss:
                    gaps[name] = miss
    stale = sorted("%s.%s" % (c, f) for c, fs in S.NON_SCALAR_SETTINGS.items() for f in fs if f not in seen.get(c, ()))
    if stale:
        gaps["stale NON_SCALAR_SETTINGS"] = stale
    return sorted(unlisted), gaps


def audit_settings_coverage(src_root):
    unlisted, gaps = settings_coverage(src_root)
    check("every settings class under Source/ is in site_spec.SETTINGS_SOURCES", not unlisted, unlisted)
    check("every Scribed settings field is in site_spec.SETTINGS", not gaps, gaps)
    # the audit can see: drop a class and a key from copies of the table, both must be reported
    t2 = {k: dict(v) for k, v in S.SETTINGS.items()}
    t2["RimMandrake.FlowWorks.Pits.RM_SuspensionSettings"].pop("towerCostMultiplier")
    s2 = {k: v for k, v in S.SETTINGS_SOURCES.items() if not k.endswith(".RM_WaterLookSettings")}
    unlisted, gaps = settings_coverage(src_root, t2, s2)
    check("planted: an unlisted settings class is reported", any(u.startswith("RM_WaterLookSettings ") for u in unlisted),
          unlisted)
    check("planted: the towerCostMultiplier gap is reported", gaps.get("RM_SuspensionSettings") == ["towerCostMultiplier"],
          gaps)
    # 27 until PIT_LEGACY_CODE_RETIRE_1 (2026-10-02): escapeEnabled and pitCellExposureEnabled died with
    # the building pit; trapTriggerEnabled and fallDamageEnabled moved into RimMandrakeFlowWorksSettings.
    # history: 83 toggles at plan 2.5 after the pit retirement, then +ladderPrisonDoorEnabled, LADDER_PRISON_DOOR_1; +spikesEnabled, CANAL_BOTTOM_SPIKES_1; +flowDoorsSealedFromPitEnabled +sluiceLetsBigThroughEnabled, FLOWWORKS_DOOR_FAMILY_1; +swaleEnabled, CRACKEDLANDS_MECHANICS_BUILD_1; +pitExposureEnabled, PIT_TEMPERATURE_SOFTENING_1; +pitDepthDrawOffsetEnabled, PIT_DEPTH_DRAW_OFFSET_1; +canalFireEnabled, FLOWWORKS_BUILD_PROGRAM_1 Phase 6; +pitDrowningEnabled +poisonFillEnabled, PIT_FILL_EFFECTS_1; +viscosityEnabled, Phase 3/7 viscosity; +12 from the 2026-10-05 build pass: 3 fire, 3 superdeep room, wall faces, bottle revert, pump, digFinds + digFindsLocalOnly + digFindLetter; +22 Rivers (merge 409d1f57c); +5 machinery (3e473f37c); +5 visual principles (wall material, lip occlusion, surface motion, wakes, scorch); +3 liquid looks, pit outline, pit hides shadow; +4 ladderRaiseLowerEnabled, liquidBubblesEnabled, liquidSeeThroughEnabled, pitWalkNormalEnabled; +liquidHeatPushEnabled, LIQUID_HEAT_PUSH_1)
    check("217 toggles: every registry bool (S.toggles), not the harness floor", len(S.toggles()) == 281, len(S.toggles()))  # 281: +fountainEnabled +fountainMotionEnabled (fountain_runs_and_returns, fountain_liquid_reads_by_motion, FlowWorks 0.2.0); 279: +liquidPickerEnabled +networkMonitorEnabled (set_liquid_per_tank_and_outlet, monitor_opens_network_panel, FlowWorks 0.2.0); 277: +tankGaugeEnabled (tank_side_shows_fill_and_liquid, FlowWorks 0.2.0); 276: +rainCollectionEnabled (rain_fills_open_moat_and_tank, FlowWorks 0.2.0); 275: +pourSpreadEnabled (pour_spreads_inspect_tells, FlowWorks 0.2.0); 274: +poolIntakeEnabled (pool_intake_feeds_pump, FlowWorks 0.2.0); 273: +pipeFollowsPitEnabled (pipe_follows_pit_floor_and_wall, FlowWorks 0.2.0); 272: +unifiedDigControlsEnabled (dig_fill_repair_in_one_place, FlowWorks 0.2.0); 271: +buriedPipeEnabled (buried_pipe_shows_and_exposes, FlowWorks 0.2.0); 270: +pumpRateEnabled (bigger_pump_serves_more, FlowWorks 0.2.0) +reelFeedHidesUnderArt +cleanShores +canalFilmEnabled (three 0.2.0 bars scribed them; table caught up by bigger_pump_serves_more); 266: +ladderWeightLimitOn +ladderWeightCountsCarried +ladderHeavyCreaturesTry (RM_LadderParitySettings, RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH b049a7c95a; table caught up by fresh read WB-pipeline-read-other-20261128-214105); 263: +pitRainFillAlertEnabled (red alert: rain filling an occupied pit, RIMMANDRAKE_WARN_WHEN_RAIN_IS_FILLING_AN_OCCUPIED_PIT_KEEP_THE_FLOOD, his card 2026-11-23); 262: +chemfuelIgnitionBlastEnabled (lit chemfuel explodes, RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK, owner 2026-11-25); 261: -wetWallBandEnabled (the wet-wall shadow band deleted: one water surface, RIMMANDRAKE_DRILL_FLOWWORKS_WATER_LAYERS_HE_SAW_STACKED_BLUE); 262: +pitLipMeleeDeniedEnabled (melee across a pit edge needs reach, 2026-11-23); 261: +pitSteppedReliefEnabled (stepped pit relief 52182cca96; table caught up by RIMMANDRAKE_GREEN_FLOWWORKS_PY_FLOWWORKS_NORTHSTAR_RED_DECIDER); 260: +pitWaterWetGroundEnabled, pitWaterRippleLightEnabled (the water look, scribed since the FIRM look; table caught up 2026-11-21); 258: +raiderFetchFallenEnabled (RM_RaiderFetchFallen 636550d40b, FLOWWORKS_RAIDERS_BUILD_LADDER_FOR_FALLEN); 257: +tossFlameOrderEnabled (RM_TossFlame 30cc533cf3; table caught up by RIMMANDRAKE_LIST_TOSS_FLAME_TOGGLE_MOCK_RED_ON_LANDING); 256: +liquidCoatEnabled (RIMMANDRAKE_BUILD_FLOWWORKS_COATING_WASH_PASSED_ON_NOTHING, bar inv_liquid_coating); 255: -pondHeadRuleEnabled (RIMMANDRAKE_DECIDE_SIXTH_WATER_SWITCH_THE_FIVE_MISSED, owner card 2026-11-14); 256: -pumpFedSpreadEnabled -thickCreepEnabled -waterFrontCreepEnabled -levelBySurfaceEnabled -levelSetEnabled (RIMMANDRAKE_DECIDE_FIVE_WATER_SWITCHES_THAT_FEED_NOTHING, owner card 2026-11-14: they fed only the deleted whole-notch kernel); 261: +pitEdgeStraddleRefusedEnabled (RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE) +14 RM_GeyserPitSettings bools (RIMMANDRAKE_SINK_GEYSER_INTO_PIT_BUBBLING_HOT_TUB; the class was missing from the table); 246: two bools among e2fffa4f50's six added settings (the count was not raised then); 244: -levelExactEnabled (RIMMANDRAKE_DELETE_FILL_N_ONE_WATER_NUMBER_SEVEN_FIXES: the whole-notch engine switch is deleted); 245: +raiderFillLineFollowsDigCap (RM_RaiderTrenchSettings, owner ruling 2026-10-31 3c4a9ba173) +deepWaterTintEnabled +wetWallBandEnabled (RM_WaterLookSettings, unlisted until SITE_SPEC_WIRE_TOWER_COST_KEY's coverage audit); 242: -dbhBottleBridge (THIRST_DUBS_EXCISE_WARN_NOT_BRIDGE, Dubs thirst cut 2026-10-31); 243: +rainPocketApproxEnabled (RAIN_POCKET_APPROX, rain review 2026-10-27); 242: +12 RM_SheetSettings bools +4 RM_LadderParitySettings bools (review FF_validation_suite_5.1: both sections were missing from the table); 226: +shovelRequired (SHOVELS_BUILD_NO_DIGGING_BARE_HANDED; the two shares are floats); 225: +iceDigEnabled (ICE_DIG_BUILD_CRUSHED_ICE_MELTS_DOWN; digLabourMultiplier is a float); 224: +buildInDugWaterEnabled (DEEP_WATER_BUILD_REFUSED_BY_LIGHT_AFFORDANCE); 223: +sandMudSlidesBackEnabled +digSpoilEnabled +fillCostsSpoilEnabled +mineGravelEnabled +gravelRecipesEnabled (DIG_SPOIL_BUILD_GRAVEL_PAYS_ITS_WAY); 218: +gatesWithDrag (RM_DrawbridgeSettings, DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL); 217: -sluiceLetsBigThroughEnabled (SLUICE_GATE_REBUILD_LIFTS_UP_NOT_SIDEWAYS: a shut sluice holds everyone); 218: +pipeStraightVariants +sprinklerSprayEffects (art toggles, 2026-10-24; +1 untraced before them); 215: +deepWaterAimPenalty +wetFeelsColder +swimmersCannotShoot (RM_SwimSettings, WET_FOXHOLE_BUILD_COLD_FEET_SHAKY_AIM); 212: +digDeepStoneEnabled (PIT_DEEPSTONE_BUILD_DIGGING_FINALLY_PAYS); 211: +pipeFaucetsEnabled (RM_ThirstSettings, PIPE_FAUCET_BUILD_TAP_NAME_NOW_FREE); 210: -sluiceGatesEnabled (SLUICE_GATE_SETTINGS_EXCISE_KNOBS_ON_NOTHING: the gate building had no def); 211: +reachSeesWallsAndCliffs (REACH_MAP_BUILD_WALLS_AND_DEPTH_AGREE); 210: +machineDigEnabled (DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL); 209: +pipePolesEnabled (RM_MachinerySettings, PIPE_POLES phase 4); 208: +lineCrossingRulesEnabled (RM_MachinerySettings, PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE); 207: +drawbridgesEnabled +raidsBringPlanks (RM_DrawbridgeSettings, DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS); 205: +gravityLevellingEnabled (PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL); 204: +pitFreeTravelEnabled (FLOWWORKS_PIT_TRAVEL_BUILD_FLY_JUMP_FLOAT); 203: +freezeCountMendEnabled (in the C# since 95e2af617e; table caught up 2026-10-20); 202: +12 suspension bools (RM_SuspensionSettings), 2026-10-19; 190: +4 wall climb (wallClimbEnabled raidersMayClimbWalls wallClimbAutoRoute raidersCarryClimbingGear) +4 raider trench +8 swim +6 water mend, 2026-10-19; 168: +trenchCoverEnabled +trenchAiAvoidsCages +portableLadderEnabled +climbingGearEnabled +pitJumpLandsSafe +pitTeleportLandsSafe +pitRescueLadderEnabled +pipesUnderToCentre; 160: +pitGuardrailEnabled; 159: +fallDeathEnabled; 158: +pitStuckAlertEnabled; 157: +wetnessCutoffEnabled; 156: +lastResortDrinking +saltBreakEnabled +roughDrinkPenalty +bucketFirefighting +snowGathering +sanguophageBloodQuenches (THIRST_RULES_BUILD_SALT_OFF_THE_MENU, c72cea8a08); 150: +digCostRisesWithDepth (DIG_COST_TUNE_DEEP_IS_A_MEGAPROJECT); 149: +levelExactEnabled (WATER_LEVEL_BUILD_DECILITRES_NOT_NOTCHES); 148: +sprinklersEnabled +sprinklerNonWaterEffects +vfeSprinklerAdapterEnabled +vfeThirstValve (SPRINKLER_HEADS_BUILD_PUMP_REQUIRED), +pondDepthEnabled +pondHeadRuleEnabled (POND_DEPTH_BUILD_SHALLOWS_BEFORE_MUD); 142: +6 thirst bools (THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY); 136: +riverColorsEnabled (RIVERCOLORS_MERGE_RAINBOW_JOINS_THE_FLOW); 135: +levelSetEnabled (WATER_LEVELSET_SOLVE; 134 measured before it, three earlier additions unrecorded here); 131: +mouseoverDepthEnabled (LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS); 130: +mapControlsEnabled (FLOW_SOURCE_SINK_BUILD_TAPS_FOR_MAPMAKERS); 129: +digRockGroundEnabled +digRockChunksEnabled (DIG_ROCK_TUNE_STONE_FIGHTS_BACK); 127: +slimeSlipEnabled (SLIME_CROSSING_BUILD_SLIPPERY_SLOPE); 126: +levelBySurfaceEnabled (WATER_SURFACE_REWIRE_PUDDLES_LEFT_BEHIND); 125: +chemfuelInfernoEnabled +astrofuelDetonationEnabled (CHEMFUEL_MOAT_WIRE_MISSING_CHANNEL); 123: +deepBedsEnabled (POND_ELEVATION_BUILD_LAKES_RUN_DEEP); 122: +5 the kit and sluice-gate sections always had (liquidBath/Reactions, hotLiquid, fluidResidue, sluiceGates; registered 2026-10-15); 117: +pitRampsEnabled (PIT_RAMP_BUILD_STAIRS_BEAT_LADDERS); 116: +pondBedHollowEnabled (POND_BED_BUILD_HOLLOW_KEEPS_ITS_SHAPE step 2); 115: +pitRelativeClimbEnabled (PIT_POCKET_GRID_BUILD_SLOPES_NEVER_TRAP); 114: +pondReturnLegEnabled +refillWaitsForOccupants +dugBedLeavesPondEnabled (POND_RETURN_LEG_BUILD_WATER_GOES_HOME); 111: +waterFrontCreepEnabled (CANAL_FRONT_FIX_WRONG_END_WETS_FIRST); 110: +liquidTheftEnabled (liquid networks L9); 109: +hoseHoldsLiquid (liquid networks L8); 108: +freeEndRolesEnabled (liquid networks L5); 107: tanksFeedHoses renamed tankModesEnabled (liquid networks L4); 107: +tanksFeedHoses (hose port review S2, owner Q7 switch); 106: -useFlowWorksPumps (hose port step 6: real flow); 107: +5 hose section bools (enabled, autoResumeDroppedHose, tintByContents, fillWobble, useFlowWorksPumps; hoseSettingsImported is internal), hose port 2026-10-11; 102: +sluiceBoxEnabled +panningEnabled +placerFloodRefill (FLOWWORKS_QUARRY_DIGGING_1 river half); 99: +networkSeamsMoveEnabled (FLOW_ORDER_EXTERNAL_INPUT_1 part 2); 98: +recedeKeepsLastCell +recedeSparesOutflow +legacyFillFallbackEnabled +legacyFloodViaEngineEnabled +pumpFedSpreadEnabled (already in the C#, 2026-10-09; table caught up); 93: +pitLipOccupantCutEnabled (FLOWWORKS_PIT_OCCUPANT_LIP_CUT_1); 92: +excavationLoadRepairEnabled (EXCAVATION_LOAD_SANITY_REPAIR_1); 91: +thickCreepEnabled (THICK_LIQUID_CREEP_1) +takenByLandTraceEnabled (TAKEN_BY_LAND_SERVICE_1); 88: +pitSinkClampEnabled (default off), owner 2026-10-07; 89: +liquidHeatPushEnabled 2026-10-08



# ---------------------------------------------------------------- every setting is read by live code
# RIMMANDRAKE_DECIDE_FIVE_WATER_SWITCHES_THAT_FEED_NOTHING (owner card 2026-11-14 "Remove them now"): five water switches sat
# in the menu for a month after the whole-notch kernel that read them was deleted. A setting row is DEAD when no code reads
# it outside its own class's menu and save methods: comments, string literals, `ref x` (Scribe/checkbox/slider), plain writes
# and the bodies of ExposeData, DoWindowContents and any method taking a Listing_Standard do not count.
CS_NOISE = re.compile(r'//[^\n]*|/\*.*?\*/|@"(?:[^"]|"")*"|\$?"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\])\'', re.S)
MENU_METHOD = re.compile(r"\b(?:void|bool|float|int|string|System\.IDisposable|IDisposable)\s+(\w+)\s*\(([^)]*)\)\s*\{")
# Known dead rows, each with the item that owns its fate; an entry that is read again (or gone) fails as stale.
KNOWN_UNREAD = {
}


def _cut_menu_methods(text):
    out, k = [], 0
    for m in MENU_METHOD.finditer(text):
        if m.start() < k or not (m.group(1) in ("ExposeData", "DoWindowContents") or "Listing_Standard" in m.group(2)):
            continue
        depth, j = 0, m.end() - 1
        for j in range(m.end() - 1, len(text)):
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            if depth == 0:
                break
        out.append(text[k:m.start()])
        k = j + 1
    out.append(text[k:])
    return "".join(out)


def source_texts(src_root):
    """{path: code with comments and strings blanked} for every non-SelfTest .cs file under Source/."""
    texts = {}
    for d, _, fs in os.walk(src_root):
        if os.sep + "SelfTest" in d or os.sep + "obj" in d:
            continue
        for f in fs:
            if f.endswith(".cs"):
                texts[os.path.join(d, f)] = CS_NOISE.sub(" ", open(os.path.join(d, f), encoding="utf-8").read())
    return texts


def unread_settings(src_root, table=None, texts=None):
    """Every SETTINGS row ("Class.field") that no live code reads (the definition above)."""
    table = S.SETTINGS if table is None else table
    texts = source_texts(src_root) if texts is None else texts
    own = {t: os.path.join(src_root, S.SETTINGS_SOURCES[t]) for t in table}
    cut = {p: _cut_menu_methods(x) for p, x in texts.items() if p in own.values()}
    dead = []
    for t, fields in table.items():
        for f in fields:
            if f in S.INTERNAL_FLAGS:
                continue
            read = re.compile(r"(?<!ref )\b%s\b(?!\s*=[^=>])" % re.escape(f))
            if not any(read.search(cut.get(p, x)) for p, x in texts.items()):
                dead.append("%s.%s" % (t.rsplit(".", 1)[1], f))
    return sorted(dead)


def test_every_setting_is_read():
    src_root = os.path.join(S.MOD_DIR, "So" + "urce")
    texts = source_texts(src_root)
    dead = unread_settings(src_root, texts=texts)
    check("every Mod Settings field is read by live code (or named in KNOWN_UNREAD with its item)",
          not [d for d in dead if d not in KNOWN_UNREAD], [d for d in dead if d not in KNOWN_UNREAD])
    check("KNOWN_UNREAD holds no stale entry (each still a dead row)", all(k in dead for k in KNOWN_UNREAD),
          [k for k in KNOWN_UNREAD if k not in dead])
    # the check can see: plant a dead setting (declared, saved, a menu row, a comment and a string naming it) ...
    fw = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
    p = os.path.join(src_root, S.SETTINGS_SOURCES[fw])
    raw = open(p, encoding="utf-8").read()
    i = raw.index("{", re.search(r"\bclass RimMandrakeFlowWorksSettings\b", raw).end()) + 1
    plant = ("\n        public static bool plantedDeadEnabled = true; // plantedDeadEnabled in a comment\n"
             "        public override void ExposeData() { Scribe_Values.Look(ref plantedDeadEnabled, \"plantedDeadEnabled\", true); }\n"
             "        static void PlantRow(Listing_Standard list) { list.CheckboxLabeled(\"x\", ref plantedDeadEnabled, \"plantedDeadEnabled\"); "
             "if (plantedDeadEnabled) { plantedDeadEnabled = false; } }\n")
    t2 = {k: dict(v) for k, v in S.SETTINGS.items()}
    t2[fw]["plantedDeadEnabled"] = True
    x2 = dict(texts)
    x2[p] = CS_NOISE.sub(" ", raw[:i] + plant + raw[i:])
    check("planted: a declared, saved, menu-only setting is reported dead",
          "RimMandrakeFlowWorksSettings.plantedDeadEnabled" in unread_settings(src_root, t2, x2))
    # ... and one live read elsewhere clears it (the check is not reporting everything)
    x2[os.path.join(src_root, "PlantedReader.cs")] = "class R { bool F() => RimMandrakeFlowWorksSettings.plantedDeadEnabled; }"
    check("planted: the same setting with one live read is not reported",
          "RimMandrakeFlowWorksSettings.plantedDeadEnabled" not in unread_settings(src_root, t2, x2))

# ---------------------------------------------------------------- layout
def test_layout():
    for n in (200, 225, 250, 275, 300):
        try:
            L = S.layout((n, n))
            check("layout fits %dx%d" % (n, n), S.validate_layout(L, (n, n)) == [])
        except ValueError as ex:
            check("layout fits %dx%d" % (n, n), False, ex)
    try:
        S.layout((174, 174))
        check("layout refuses 174x174 (below plan minimum)", False)
    except ValueError:
        check("layout refuses 174x174 (below plan minimum)", True)
    L = S.layout((200, 200))
    ids = [p["id"] for p in L]
    check("plot ids unique", len(ids) == len(set(ids)))
    sea = [b for p in L for b in p["bodies"] if b["limitless"]]
    check("one limitless body >= 80 cells on the edge", len(sea) == 1 and sea[0]["rect"][0] == 0
          and sea[0]["rect"][2] * sea[0]["rect"][3] >= 80, sea)
    broken = [dict(L[0], rect=(1, 1, 8, 3), buffered=S._buffered((1, 1, 8, 3)))] + L[1:]
    check("validate_layout catches a limited plot at the edge", S.validate_layout(broken, (200, 200)) != [])
    m = S.expected_cells(S.plot_by_id(L, "R"), (200, 200))
    check("manifest marks no cell roofed (the rain twin is roofed by its bar, not the golden)", sum(1 for v in m.values() if v["roof"] != "none") == 0)
    check("parse_ops expands runs", S.parse_ops("Soil:1,2,3,1;WaterDeep:5,5,1,2") ==
          {(1, 2): "Soil", (2, 2): "Soil", (3, 2): "Soil", (5, 5): "WaterDeep", (5, 6): "WaterDeep"})


# ---------------------------------------------------------------- backup / restore
def test_backup_restore():
    cfg, bk = sub("cfg"), sub("bk")
    mc = os.path.join(cfg, "ModsConfig.xml")
    with open(mc, "wb") as f:
        f.write(b"<ModsConfigData>\r\n<activeMods><li>ludeon.rimworld</li></activeMods>\r\n</ModsConfigData>\r\n")
    ms = os.path.join(cfg, "Mod_mandrake.rm.flowworks_RimMandrakeFlowWorksMod.xml")
    with open(ms, "wb") as f:
        f.write(b"<SettingsBlock>x</SettingsBlock>")
    orig = {p: open(p, "rb").read() for p in (mc, ms)}
    man = S.backup_configs(cfg, bk, stamp="T1")
    check("backup manifest verifies", S.verify_backup(man) == [])
    with open(mc, "wb") as f:
        f.write(b"<ModsConfigData>swapped</ModsConfigData>")
    created = os.path.join(cfg, "Mod_mandrake.rm.flowworks_RiverSteamMod.xml")
    with open(created, "wb") as f:
        f.write(b"new")
    res = S.restore_configs(man)
    check("restore reproduces exact bytes (CRLF kept)", all(open(p, "rb").read() == b for p, b in orig.items()))
    check("restore removes a ModSettings file the run created", not os.path.exists(created), res)
    e = json.load(open(man))["entries"][0]
    with open(os.path.join(bk, e["backup"]), "ab") as f:
        f.write(b" ")
    check("verify_backup catches a tampered backup", S.verify_backup(man) != [])


# ---------------------------------------------------------------- prep + preflight on the fake
def fixtures(run):
    d = sub(run)
    saves, shots = sub(run + "/saves"), sub(run + "/shots")
    prefs = os.path.join(d, "Prefs.xml")
    with open(prefs, "w") as f:
        f.write("<PrefsData><screenWidth>1920</screenWidth><screenHeight>1080</screenHeight>"
                "<fullscreen>False</fullscreen><uiScale>1</uiScale><langFolderName>English</langFolderName>"
                "<textureCompression>False</textureCompression><autosaveIntervalDays>14</autosaveIntervalDays>"
                "</PrefsData>")
    log = os.path.join(d, "Player.log")
    with open(log, "w") as f:
        f.write("RimWorld 1.6.4633 rev1261\nLoading mods...\nAll good.\n")
    lock = PF.plant_lock(os.path.join(d, "DRIVER_LOCK.json"), "FOUNDRY", holder_pid(), "FlowWorks trial")
    tier = ["brrainz.harmony", "ludeon.rimworld"] + list(M.DLC_IDS) + [M.BRIDGE, "mandrake.rm.flowworks"]
    mc = os.path.join(d, "ModsConfig.xml")
    with open(mc, "w") as f:
        f.write("<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>"
                % "".join("<li>%s</li>" % i for i in tier))
    dep = sub(run + "/Mods/FlowWorks/Assemblies")
    for suf in ("", ".srchash"):
        shutil.copyfile(os.path.join(S.MOD_DIR, S.DLL_REL) + suf, os.path.join(dep, "RimMandrakeFlowWorks.dll" + suf))
    P = PF.Paths(config_dir=d, mods_config=mc, prefs=prefs, player_log=log, saves=saves,
                 deployed_mod=os.path.dirname(dep), mod_roots=[os.path.join(d, "Mods")], driver_lock=lock,
                 sidecar=os.path.join(saves, S.GOLDEN_NAME + ".json"), expected_tier=tier,
                 backup_dir=sub(run + "/bk"))
    return P, saves, shots


def session(g):
    return FastSession(transport=FakeTransport(g), strict=False)


def quiet(*a):
    pass


def prepped(run, **gkw):
    P, saves, shots = fixtures(run)
    g = FakeFlowWorksGame(saves_dir=saves, shots_dir=shots, **gkw)
    g.dll_sha = S.sha256_file(os.path.join(P.deployed_mod, S.DLL_REL))
    with session(g) as s:
        sc = PS.prep(s, saves, "FOUNDRY", prefs=P.prefs, player_log=P.player_log, repo_copy_dir=None,
                     bridge_paths=P, log=quiet)
    return P, g, sc


def live(P, g, seat="FOUNDRY"):
    if g.running is None:
        g.running = list(P.expected_tier)       # the process loaded exactly the tier unless a test says otherwise
    with session(g) as s:
        rows = PF.run_live(s, P, seat)
    return {c.name: c for c in rows}, rows


def test_prep():
    P, g, sc = prepped("prep", season="Spring")
    golden = os.path.join(P.saves, S.GOLDEN_NAME + ".rws")
    check("prep wrote the golden save", os.path.isfile(golden))
    check("golden save is read-only", not (os.stat(golden).st_mode & stat.S_IWRITE))
    check("sidecar carries the version contract",
          set(sc["contract"]) >= {"save_sha256", "game_build", "flowworks_dll_sha256", "defs_hash", "settings",
                                  "prep_version"}, sorted(sc["contract"]))
    check("game build parsed from Player.log", sc["contract"]["game_build"] == "1.6.4633 rev1261",
          sc["contract"]["game_build"])
    check("prep advanced the clock FORWARD to summer", sc["generation"]["season"] == "Summer",
          sc["generation"]["season"])
    check("4 bodies classified, C_sea limitless", len(sc["bodies"]) == 4 and sc["bodies"]["C_sea"]["record"]["limitless"])
    check("manifest covers every plot", set(sc["manifest"]) == {p["id"] for p in sc["plots"]})
    check("start pawns despawned and recorded", sorted(sc["despawned"]) == ["Colonist1", "Muffalo1"])
    check("render profile recorded", sc["render_profile"]["screenWidth"] == "1920")
    # never overwrite a golden save
    g2 = FakeFlowWorksGame(saves_dir=P.saves, shots_dir=P.saves)
    try:
        with session(g2) as s:
            PS.prep(s, P.saves, "FOUNDRY", repo_copy_dir=None, bridge_paths=P, log=quiet)
        check("second prep without --rebuild refuses", False)
    except PS.Refused as ex:
        check("second prep without --rebuild refuses at step 8", ex.step == "8", ex)
    # the afternoon jump never moves the clock BACKWARD (it rewound up to 25,000 ticks when t % 60000 > 35000)
    for t0 in (0, 34999, 35000, 35001, 59999, 120000 + 50000):
        tt = PS.afternoon_target(t0)
        check("afternoon_target(%d) = %d: forward, at afternoon" % (t0, tt), tt >= t0 and tt % 60000 == PS.AFTERNOON_TICKS)
    # a missing excavatedCellCount is unread, never "no excavation" (step 7 used to pass it)

    class _NoCount(FakeFlowWorksGame):
        def handle(self, tool, p):
            r = FakeFlowWorksGame.handle(self, tool, p)
            if tool == "jawa/flowworks_excavation_report" and isinstance(r, dict):
                r = {k: v for k, v in r.items() if k != "excavatedCellCount"}
            return r
    Pn, savesn, shotsn = fixtures("prep_nocount")
    gn = _NoCount(saves_dir=savesn, shots_dir=shotsn)
    gn.dll_sha = S.sha256_file(os.path.join(Pn.deployed_mod, S.DLL_REL))
    try:
        with session(gn) as s:
            PS.prep(s, savesn, "FOUNDRY", prefs=Pn.prefs, player_log=Pn.player_log, repo_copy_dir=None,
                    bridge_paths=Pn, log=quiet)
        check("prep with no excavatedCellCount refuses", False)
    except PS.Refused as ex:
        check("prep with no excavatedCellCount refuses at step 7", ex.step == "7" and "excavatedCellCount" in str(ex), ex)
    # today's tool set: stop before saving
    P3, saves3, shots3 = fixtures("prep_notool")
    g3 = FakeFlowWorksGame(saves_dir=saves3, shots_dir=shots3, new_tools=False)
    try:
        with session(g3) as s:
            PS.prep(s, saves3, "FOUNDRY", repo_copy_dir=None, bridge_paths=P3, log=quiet)
        check("prep without body_report stops", False)
    except PS.Refused as ex:
        check("prep without body_report stops at step 6, exit 3", ex.step == "6" and ex.code == 3, ex)
    check("...and saved nothing", os.listdir(saves3) == [], os.listdir(saves3))
    # the wrong bridge holder refuses before touching anything
    P4, saves4, shots4 = fixtures("prep_bench")
    g4 = FakeFlowWorksGame(saves_dir=saves4, shots_dir=shots4)
    try:
        with session(g4) as s:
            PS.prep(s, saves4, "BENCH", repo_copy_dir=None, bridge_paths=P4, log=quiet)
        check("prep refuses when another seat holds the bridge", False)
    except PS.Refused as ex:
        check("prep refuses when another seat holds the bridge (step 1)", ex.step == "1" and g4.pawns, ex)
    return P, g


def test_preflight_clean(P, g):
    c, rows = live(P, g)
    bad = [(r.name, r.status, r.evidence) for r in rows if r.status != PASS]
    check("clean prepped site: every live row PASS", not bad, bad)
    check("every live row of plan 3.9 ran", set(c) == set(PF.ROWS) - set(PF.OFFLINE), sorted(set(PF.ROWS) - set(c)))
    out = io.StringIO()
    check("report exits 0 on a clean site", PF.report(rows, stream=out) == 0, out.getvalue()[-300:])


DIRT = (("rain", "P-E1"), ("prefilled", "P-S1"), ("prefilled", "P-S3"), ("stray_pawn", "P-S1"),
        ("stray_pawn", "P-E4"), ("cold", "P-E2"), ("settings_drift", "P-B4"), ("settings_absent", "P-B4"), ("condition", "P-E1"),
        ("temp_terrain", "P-S1"))


def test_preflight_dirt(P, g0):
    for fault, rid in DIRT:
        g = FakeFlowWorksGame(faults=[fault], saves_dir=P.saves, shots_dir=P.saves)
        g.dll_sha = g0.dll_sha
        g.map_id, g.tile = g0.map_id, g0.tile
        g.finish_site(S.plots_from_json(json.load(open(P.sidecar))["plots"]))
        g.dirty(S.plots_from_json(json.load(open(P.sidecar))["plots"]))
        c, rows = live(P, g)
        check("dirt %-14s refused by %s" % (fault, rid), c[rid].status == FAIL, (c[rid].status, c[rid].evidence))
        out = io.StringIO()
        rc = PF.report(rows, stream=out)
        check("dirt %-14s -> exit 1 naming %s" % (fault, rid), rc == 1 and ("REFUSED %s" % rid) in out.getvalue())
    # an INTERNAL flag the mod flips itself (hoseSettingsImported after the hose port) is not a player setting: P-B4 used
    # to refuse it as drift (FLOWWORKS_NORTHSTAR_BASELINE_RUN_1 preflight, 2026-10-11)
    g = FakeFlowWorksGame(faults=["hose_imported"], saves_dir=P.saves, shots_dir=P.saves)
    g.dll_sha, g.map_id, g.tile = g0.dll_sha, g0.map_id, g0.tile
    g.finish_site(S.plots_from_json(json.load(open(P.sidecar))["plots"]))
    g.dirty(S.plots_from_json(json.load(open(P.sidecar))["plots"]))
    c, _ = live(P, g)
    check("internal hoseSettingsImported=True does not refuse P-B4", c["P-B4"].status == PASS, c["P-B4"].evidence)
    with session(g) as s:
        snap = PF.settings_snapshot(s)[0]
    check("... and P-B4 really read it as True (the fault took)",
          (snap.get("RimMandrake.FlowWorks.Hose.RM_HoseSettings") or {}).get("hoseSettingsImported") == "True", snap.get(
              "RimMandrake.FlowWorks.Hose.RM_HoseSettings"))
    # can-fail control: the same flip on a PLAYER hose bool still refuses
    g.settings[("RimMandrake.FlowWorks.Hose.RM_HoseSettings", "fillWobble")] = "False"
    c, _ = live(P, g)
    check("a player hose bool off its default still refuses P-B4", c["P-B4"].status == FAIL, c["P-B4"].evidence)
    # the combined dirty working copy the item asks for
    g = FakeFlowWorksGame(faults=["rain", "prefilled", "stray_pawn", "cold"], saves_dir=P.saves, shots_dir=P.saves)
    g.dll_sha, g.map_id, g.tile = g0.dll_sha, g0.map_id, g0.tile
    plots = S.plots_from_json(json.load(open(P.sidecar))["plots"])
    g.finish_site(plots)
    g.dirty(plots)
    c, rows = live(P, g)
    failed = {r.name for r in rows if r.status == FAIL}
    check("combined dirt refused on P-E1, P-S1, P-E4, P-E2", {"P-E1", "P-S1", "P-E4", "P-E2"} <= failed, failed)
    # a different map is not the trial site
    g = FakeFlowWorksGame(saves_dir=P.saves, shots_dir=P.saves)
    g.finish_site(plots)
    g.dll_sha, g.map_id = g0.dll_sha, 99
    c, _ = live(P, g)
    check("wrong map refused by P-B2", c["P-B2"].status == FAIL, c["P-B2"].evidence)
    # today's tool set: the new-tool rows are UNMEASURED, and UNMEASURED refuses
    g = FakeFlowWorksGame(saves_dir=P.saves, shots_dir=P.saves, new_tools=False, identity=False)
    g.finish_site(plots)
    g.dll_sha, g.map_id, g.tile = g0.dll_sha, g0.map_id, g0.tile
    c, rows = live(P, g)
    check("no new tools: P-S2, P-E6, P-E7 UNMEASURED",
          all(c[r].status == UNMEASURED for r in ("P-S2", "P-E6", "P-E7")),
          [(r, c[r].status) for r in ("P-S2", "P-E6", "P-E7")])
    check("UNMEASURED refuses the run", PF.report(rows, stream=io.StringIO()) == 1)
    check("--allow-unmeasured still refuses nothing else", PF.report(rows, True, stream=io.StringIO()) == 0)
    # the other seat holds the bridge
    c, _ = live(P, FakeFlowWorksGame(saves_dir=P.saves, shots_dir=P.saves), seat="BENCH")
    check("bridge held by FOUNDRY refuses a BENCH run (P-B1)", c["P-B1"].status == FAIL)
    # log + list
    real_log, empty_log = P.player_log, os.path.join(TMP, "empty_Player.log")
    open(empty_log, "w").close()
    P.player_log = empty_log
    check("empty Player.log is UNMEASURED on P-L2, never PASS", PF.p_l2(None, P, None).status == UNMEASURED)
    P.player_log = real_log
    with open(P.player_log, "a") as f:
        f.write("Exception in RimMandrake.FlowWorks.RM_MapComponent_Excavation.MapComponentTick\n")
    check("FlowWorks exception in Player.log refused by P-L2", PF.p_l2(None, P, None).status == FAIL)
    # the sanctioned dev-mode overflow announcement is not an exception (it used to refuse P-L2)
    cons = os.path.join(TMP, "cons_Player.log")
    with open(cons, "w") as f:
        f.write("harmless line\n[RimMandrake.FlowWorks] conservation exception: 2.0 fill level(s) overflowed with nowhere "
                "to go and were destroyed (spec §5 — the only sanctioned case). Map total now 2.0.\n")
    P.player_log = cons
    check("P-L2 passes the sanctioned conservation-exception warning", PF.p_l2(None, P, None).status == PASS,
          PF.p_l2(None, P, None).evidence)
    P.player_log = real_log
    # hose port G6.3: each new needle refuses on its own line (a fresh log per line), and a harmless line passes
    for label, line in (("mixed-version line", "[FlowWorks] Gimme Some Slack is older than this FlowWorks (it still carries the flexible hose); update both."),
                        ("legacy hose class", "Could not find class RimMandrake.GimmeSomeSlack.Hose.Jobs.JobDriver_CarryHoseEnd while resolving node curDriver"),
                        ("FlowWorks hose class", "Could not find class RimMandrake.FlowWorks.Hose.Jobs.JobDriver_RetractHose"),
                        ("lost job", "Cleaning up invalid job state for Bob"),
                        ("essential patch", "[FlowWorks] ESSENTIAL hose patch missing: save-skip (Map.ExposeComponents).")):
        one = os.path.join(TMP, "needle_Player.log")
        with open(one, "w") as f:
            f.write("harmless line\n" + line + "\n")
        P.player_log = one
        check("P-L2 refuses the %s" % label, PF.p_l2(None, P, None).status == FAIL)
    with open(one, "w") as f:
        f.write("harmless line\nCould not find class Some.Other.Mod.Thing\n")
    check("P-L2 can-fail: another mod's missing class is not ours", PF.p_l2(None, P, None).status == PASS)
    P.player_log = real_log
    # P-L1 reads the RUNNING list: ModsConfig on disk names the NEXT load, so it alone used to pass an edited list
    g = FakeFlowWorksGame(saves_dir=P.saves, shots_dir=P.saves)
    with session(g) as s_:
        check("P-L1 running list unread -> UNMEASURED, not the disk read's PASS", PF.p_l1(s_, P, None).status == UNMEASURED)
        g.running = list(P.expected_tier)
        check("P-L1 running list == tier -> PASS", PF.p_l1(s_, P, None).status == PASS, PF.p_l1(s_, P, None).evidence)
        g.running = [i for i in P.expected_tier if i != "mandrake.rm.flowworks"]
        check("P-L1 running list != tier while disk == tier -> FAIL", PF.p_l1(s_, P, None).status == FAIL)
    P.expected_tier = P.expected_tier + ["mandrake.rm.pits"]
    check("list != tier refused by P-L1", PF.p_l1(None, P, None).status == FAIL)


# ---------------------------------------------------------------- offline rows with fixtures
def test_offline(P):
    full = os.path.join(TMP, "FULL.xml")
    ids = ["ludeon.rimworld", "a.b", "mandrake.rm.pits", "mandrake.rm.flowworks"]
    with open(full, "w") as f:
        f.write("<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>" % "".join("<li>%s</li>" % i for i in ids))
    pre = os.path.join(TMP, "pre.xml")

    def write_pre(lst):
        with open(pre, "w") as f:
            f.write("<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>"
                    % "".join("<li>%s</li>" % i for i in lst))
    roots = sub("o_modroot")
    Q = PF.Paths(full_latest=full, pre_swap=pre, backup_dir=sub("o_bk"), mod_roots=[roots])
    write_pre(ids)
    check("P-O4 equal lists PASS", PF.p_o4(Q).status == PASS)
    write_pre([i for i in ids if i != "mandrake.rm.pits"])
    check("P-O4 minus pits PASS", PF.p_o4(Q).status == PASS)
    # the real 2026-10-02 shape: FULL.LATEST dropped pits, the live list still carries it
    with open(full, "w") as f:
        f.write("<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>"
                % "".join("<li>%s</li>" % i for i in ids if i != "mandrake.rm.pits"))
    write_pre(ids)
    check("P-O4 live has dangling pits, not installed -> PASS", PF.p_o4(Q).status == PASS, PF.p_o4(Q).evidence)
    os.makedirs(os.path.join(roots, "Pits", "About"))
    with open(os.path.join(roots, "Pits", "About", "About.xml"), "w") as f:
        f.write("<ModMetaData><packageId>mandrake.rm.pits</packageId></ModMetaData>")
    check("P-O4 pits diff while Pits IS installed -> FAIL", PF.p_o4(Q).status == FAIL, PF.p_o4(Q).evidence)
    Q.mod_roots = [os.path.join(roots, "nope")]
    check("P-O4 pits diff, unreadable roots -> UNMEASURED", PF.p_o4(Q).status == UNMEASURED, PF.p_o4(Q).evidence)
    with open(full, "w") as f:
        f.write("<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>" % "".join("<li>%s</li>" % i for i in ids))
    write_pre(ids + ["x.y"])
    check("P-O4 unexpected extra FAIL", PF.p_o4(Q).status == FAIL)
    write_pre(["a.b", "ludeon.rimworld", "mandrake.rm.flowworks"])
    check("P-O4 reorder FAIL", PF.p_o4(Q).status == FAIL)

    # P-O5: git clean stubbed; contract on the prepped fake save
    P.run = lambda cmd, cwd=None: (0, "")
    check("P-O5 clean tree + matching contract PASS", PF.p_o5(P).status == PASS, PF.p_o5(P).evidence)
    # a proof run's own untracked result JSON is run output, not an uncommitted change (it used to fail P-O5 every run)
    P.run = lambda cmd, cwd=None: (0, "?? src/RimMandrake/FlowWorks/northstar/validation_v2_result_20261011T151120.json\n")
    check("P-O5 ignores the proofs' untracked result JSONs", PF.p_o5(P).status == PASS, PF.p_o5(P).evidence)
    P.run = lambda cmd, cwd=None: (0, "?? src/RimMandrake/FlowWorks/northstar/new_tool.py\n")
    check("P-O5 still refuses an untracked harness file", PF.p_o5(P).status == FAIL)
    P.run = lambda cmd, cwd=None: (0, "")
    golden = os.path.join(P.saves, S.GOLDEN_NAME + ".rws")
    os.chmod(golden, stat.S_IREAD | stat.S_IWRITE)
    check("P-O5 writable golden FAIL", PF.p_o5(P).status == FAIL)
    with open(golden, "a") as f:
        f.write(" ")
    check("P-O5 changed golden sha FAIL", "sha changed" in PF.p_o5(P).evidence)
    P.run = lambda cmd, cwd=None: (0, " M src/RimMandrake/FlowWorks/Defs/x.xml\n")
    check("P-O5 dirty FlowWorks tree FAIL", PF.p_o5(P).status == FAIL)

    # P-O3: stubbed deploy + stamp, real DLL bytes in the fixture deploy folder
    P.run = lambda cmd, cwd=None: (0, "FlowWorks\n    in sync (68 files)\n" if "deploy_custom_mods.py" in cmd[1]
                                   else "MATCH src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll\n")
    check("P-O3 in sync + identical DLL + MATCH PASS", PF.p_o3(P).status == PASS, PF.p_o3(P).evidence)
    # a proof run's own result JSONs are deploy "drift" too (northstar/ is not excluded): run output, not mod content
    head = "FlowWorks        mandrake.rm.flowworks      15 file(s) HELD\n"
    res_only = (head + "    +  northstar/validation_v2_result_20261011T151120.json\n"
                "    -  northstar/proof_hose_20261005T195337.json   (in game, not in repo; kept)\n"
                "    H  northstar/review/FlowWorks_review.html   (game copy left as-is)\n\nDrift found.\n")
    stamp_ok = "MATCH src/RimMandrake/FlowWorks/Assemblies/RimMandrakeFlowWorks.dll\n"
    P.run = lambda cmd, cwd=None: (1, res_only) if "deploy_custom_mods.py" in cmd[1] else (0, stamp_ok)
    check("P-O3 ignores drift that is only proof result JSONs", PF.p_o3(P).status == PASS, PF.p_o3(P).evidence)
    P.run = lambda cmd, cwd=None: ((1, res_only + "    ~  Defs/Hose/RM_HoseReel.xml\n") if "deploy_custom_mods.py" in cmd[1]
                                   else (0, stamp_ok))
    check("P-O3 still refuses real drift beside the result JSONs", PF.p_o3(P).status == FAIL)
    P.run = lambda cmd, cwd=None: (2, "Traceback ...\n") if "deploy_custom_mods.py" in cmd[1] else (0, stamp_ok)
    check("P-O3 refuses a dry run that printed no plan", PF.p_o3(P).status == FAIL)
    P.run = lambda cmd, cwd=None: (0, "FlowWorks\n    in sync (68 files)\n") if "deploy_custom_mods.py" in cmd[1] else (0, stamp_ok)
    check("P-O3 back in sync before the drift case", PF.p_o3(P).status == PASS)
    with open(os.path.join(P.deployed_mod, S.DLL_REL), "ab") as f:
        f.write(b"\0")
    check("P-O3 deployed DLL drift FAIL", PF.p_o3(P).status == FAIL)

    # P-O6: duplicates + backups
    P.backup_manifest = None
    os.makedirs(os.path.join(P.deployed_mod, "About"), exist_ok=True)
    with open(os.path.join(P.deployed_mod, "About", "About.xml"), "w") as f:
        f.write("<ModMetaData><packageId>%s</packageId></ModMetaData>" % S.PACKAGE_ID)
    check("P-O6 no backup manifest FAIL", "no ModsConfig/ModSettings backup" in PF.p_o6(P).evidence)
    P.backup_manifest = S.backup_configs(P.config_dir, P.backup_dir, stamp="T2")
    check("P-O6 one copy + verified backup PASS", PF.p_o6(P).status == PASS, PF.p_o6(P).evidence)
    pits = os.path.join(os.path.dirname(P.deployed_mod), "Pits", "Assemblies")
    os.makedirs(pits)
    open(os.path.join(pits, "RimMandrakePits.dll"), "wb").close()
    check("P-O6 stale Pits DLL FAIL", "RimMandrakePits.dll" in PF.p_o6(P).evidence)

    # P-O2's toggle floor: the suite's floor against its NAMED owed lists (it used to use every registry bool and could
    # never pass), and it can fail both ways
    comps = [{"toggle": "a"}, {"toggle": "b"}, {"toggle": None}]
    check("P-O2 floor met with the owed toggle named", PF.toggle_floor_problems(["a", "b", "c"], comps, ["c"]) == [])
    check("P-O2 floor: a planted uncovered toggle FAILs", PF.toggle_floor_problems(["a", "b", "c", "d"], comps, ["c"]) != [])
    check("P-O2 floor: an owed toggle now claimed FAILs (stale owed list)",
          PF.toggle_floor_problems(["a", "b", "c"], comps, ["b", "c"]) != [])
    # P-O1/P-O2 read the real walk + validation.py: they must answer, not raise
    for r in PF.run_offline(PF.Paths(), only=("P-O1", "P-O2")):
        check("%s answers from the real repo (%s)" % (r.name, r.status), r.status in (PASS, FAIL), r.evidence)


def test_fill_costs():
    """DEPTH_FILL_COST_MATRIX_1: the O1 fill-cost row reds on the named regression (Half 42 < Mid 45)."""
    import validation_v2 as V
    defs = V._xml_blocks()
    check("O1 fill costs: shipped flooded > dry at every depth 1-3", V.fill_cost_findings(defs) == [],
          V.fill_cost_findings(defs))
    k, a, b, fn = defs["RM_Fill_Water_Half"]
    mut = dict(defs)
    mut["RM_Fill_Water_Half"] = (k, a, re.sub(r"<pathCost>\d+</pathCost>", "<pathCost>42</pathCost>", b), fn)
    found = V.fill_cost_findings(mut)
    # LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD: the Half look is 1 m of water now (F2), not "half full" (F1 of D2)
    check("O1 fill costs: Half 42 regression reds at D2 F2", any("D2 F2" in x and "RM_Channel_Mid" in x for x in found), found)
    k, a, b, fn = defs["RM_Fill_SlimeRed_Trace"]
    mut = dict(defs)
    mut["RM_Fill_SlimeRed_Trace"] = (k, a, re.sub(r"\s*<pathCost>\d+</pathCost>", "", b), fn)
    found = V.fill_cost_findings(mut)
    check("O1 fill costs: trace inheriting WaterShallow 30 reds at D3 F1", any("SlimeRed D3 F1" in x for x in found), found)


def main():
    try:
        test_fill_costs()
        test_tier()
        test_gss_sitting_tier()
        test_settings_match_source()
        test_every_setting_is_read()
        test_layout()
        test_backup_restore()
        P, g = test_prep()
        test_preflight_clean(P, g)
        test_preflight_dirt(P, g)
        test_offline(P)
    finally:
        for dp, dn, fn in os.walk(TMP):
            for f in fn:
                os.chmod(os.path.join(dp, f), stat.S_IREAD | stat.S_IWRITE)
        shutil.rmtree(TMP, ignore_errors=True)
    print("\n%s: %d failure(s)%s" % ("FAIL" if FAILS else "PASS", len(FAILS), (": %s" % FAILS) if FAILS else ""))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
