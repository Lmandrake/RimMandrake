#!/usr/bin/env python3
"""selftest_gm_cathedral_regard.py -- CATHEDRAL_REGARD_BLACKBOARD_1 offline verification.

Verifies the Regard counter, stage machine, exposure pressure, go-dark flip, and read-only
jawa/read_paths inputs in gm_blackboard_shadow.py without a live game or bridge:
  1 sold-vs-crafted (A3)   GameComponent_KyberTrade.state.crystalsSold distinguishes sales from
                           crafting consumption / theft / gifts; reload rewind re-baselines;
                           unbound falls back to inventory diff
  2 manners band (A1/A2)   RM_MapComponent_BiomeAttitude.currentBand drives clean-poll streak
                           (bands 0..1 calm, 2+ breaks streak); bounded history; unbound falls back
  3 standing sacrilege     RM_MapComponent_BiomeAttitude.standing mirrors drops 1:1 even while
                           permanentEnemy Mechanoid goodwill stays frozen; map switch re-baselines
  4 §2 inputs & A5         low/high Heat near Cathedral, zero-sale credit, one-time story flags,
                           cumulative RM_CoolantEelCatch bulk volume, never-movers absent
  5 stage machine & sync   single-rung climb/demotion 2->1->0, REVEALED unreachable from Regard
                           alone, go-dark demotes posture keeping history, stage_transition emits
                           jawa/cathedral_attitude_set_stage matching tool_schemas.json
  6 guards & C# contract   read-only safe_call allowlist, fail-closed UNMEASURED read_paths,
                           Oracle-absent CLI run, shipped C# field-name cross-check
  7 stage-sync & fixture   cathedral_stage_sync.py fail-closed executor (--dry-run / --apply /
                           --allow-absent, read-back verify, REVEALED refusal, Oracle-absent) and
                           fixtures/cathedral_regard_ordinary_play.json end-to-end CLI pipeline
"""
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_gm_cathedral_regard_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCHEMA_PATH = os.path.join(HERE, "northstar_driver", "tool_schemas.json")
FAILS = []
RAN = []


def check(name, cond, detail=""):
    RAN.append(name)
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, HERE)
G = _load("gm_blackboard_shadow", os.path.join(HERE, "gm_blackboard_shadow.py"))

BASE_STATE = {
    "mapBiome": "RM_RustCathedral",
    "tile": 678,
    "settlement": "Rust Cathedral plates",
    "trader_present": False,
    "kyber": {"Force_KyberCrystal": 10, "RUT_Mindstone": 0},
    "anomaly": {"RM_CoolantEelCatch": 0},
    "factions": {
        "Mechanoid": {"goodwill": -100, "hostile": True},
        "RUT_Jawa_HuttCartel": {"goodwill": 0, "hostile": False},
    },
}


def run_fixture(state_over=None, changes=None, polls=10, tick_step=15000, story_flags=None, **board_kw):
    st = copy.deepcopy(BASE_STATE)
    if state_over:
        for k, v in state_over.items():
            st[k] = copy.deepcopy(v)
    fx = {
        "about": "selftest_gm_cathedral_regard",
        "polls": polls,
        "tick_step": tick_step,
        "start_tick": 0,
        "state": st,
        "changes": copy.deepcopy(changes or {}),
    }
    log_path = tempfile.mktemp(suffix=".jsonl")
    board = G.ShadowBlackboard(log_path, story_flags=story_flags or {}, **board_kw)
    rb = G.FixtureBridge(fx)
    recs = []
    for i in range(polls):
        recs.append(board.poll(rb))
        if i < polls - 1:
            G.safe_call(rb, "rimworld/step_game_ticks", {"ticks": tick_step})
    return board, recs, log_path


def section_1_sold_vs_crafted():
    print("\n[1] Sold-vs-crafted kyber sales via GameComponent_KyberTrade.state.crystalsSold (A3)")
    # Crafting consumes 5 crystals on poll 2 while crystalsSold stays 0; real sale of 2 on poll 3
    _, recs, _ = run_fixture(
        state_over={"kyber_trade": {"crystalsSold": 0}},
        changes={
            "2": {"kyber": {"Force_KyberCrystal": 5}},
            "3": {"kyber": {"Force_KyberCrystal": 3}, "kyber_trade": {"crystalsSold": 2}, "trader_present": True},
        },
        polls=4,
    )
    p2, p3 = recs[1], recs[2]
    check("1a crafting drop moves zero sale counter when trade ledger is live",
          p2["kyber_sale_source"] == "trade_ledger"
          and p2["kyber_inventory_delta_lost"] == 5
          and p2["kyber_delta_lost"] == 0
          and p2["heat_bump_this_poll"] == 0.0
          and p2["hutt_interest_bump_this_poll"] == 0.0
          and p2["exposure_pressure_after"] == 0.0
          and p2["zero_sale_credit_this_poll"] == G.CATHEDRAL_REGARD_GAIN_ZERO_SALE_CREDIT_PER_POLL
          and not any(e["type"] == "heat_bump" for e in p2["would_fire"]),
          (p2["kyber_sale_source"], p2["kyber_delta_lost"], p2["heat_bump_this_poll"], p2["exposure_pressure_after"]))
    expected_heat = G.HEAT_PER_KYBER_SOLD * (2 ** 0.5)
    check("1b real kyber sale increments Heat, Hutt Interest, Exposure, and cuts Regard",
          p3["kyber_sale_source"] == "trade_ledger"
          and p3["kyber_delta_lost"] == 2
          and abs(p3["heat_bump_this_poll"] - expected_heat) < 1e-6
          and abs(p3["hutt_interest_bump_this_poll"] - 2 * G.HUTT_INTEREST_PER_KYBER_SOLD) < 1e-6
          and p3["exposure_pressure_after"] > 0.0
          and p3["cathedral_regard_delta_this_poll"] < -9.0
          and any(e["type"] == "heat_bump" for e in p3["would_fire"]),
          (p3["kyber_delta_lost"], p3["heat_bump_this_poll"], p3["cathedral_regard_delta_this_poll"]))

    # Historical sales before run start (crystalsSold=4 on poll 1) + reload rewind (5 -> 2) + new sale (2 -> 3)
    _, recs2, _ = run_fixture(
        state_over={"kyber_trade": {"crystalsSold": 4}},
        changes={
            "2": {"kyber_trade": {"crystalsSold": 5}},
            "3": {"kyber_trade": {"crystalsSold": 2}},
            "4": {"kyber_trade": {"crystalsSold": 3}},
        },
        polls=4,
    )
    check("1c historical crystalsSold on poll 1 charges 0; reload rewind re-baselines cleanly",
          [r["kyber_delta_lost"] for r in recs2] == [0, 1, 0, 1],
          [r["kyber_delta_lost"] for r in recs2])

    # Unbound fallback when KyberTradePlot is absent
    _, recs3, _ = run_fixture(
        changes={"2": {"kyber": {"Force_KyberCrystal": 8}}},
        polls=3,
    )
    check("1d absent KyberTradePlot falls back honestly to inventory diff",
          recs3[1]["kyber_sale_source"] == "inventory_diff_fallback"
          and recs3[1]["kyber_crystals_sold_total"] is None
          and recs3[1]["kyber_delta_lost"] == 2,
          (recs3[1]["kyber_sale_source"], recs3[1]["kyber_delta_lost"]))

    # Malformed non-int (bool True / negative -1) rejected cleanly by _read_path_int
    bad_entries = {
        G.KYBER_TRADE_CRYSTALS_SOLD_PATH: {"of": "game", "path": G.KYBER_TRADE_CRYSTALS_SOLD_PATH[1], "state": "ok", "v": True},
        G.ATTITUDE_CURRENT_BAND_PATH: {"of": "map", "path": G.ATTITUDE_CURRENT_BAND_PATH[1], "state": "ok", "v": -1},
    }
    check("1e _read_path_int rejects bool and negative when allow_negative=False",
          G._read_path_int(bad_entries, G.KYBER_TRADE_CRYSTALS_SOLD_PATH, allow_negative=False) is None
          and G._read_path_int(bad_entries, G.ATTITUDE_CURRENT_BAND_PATH, allow_negative=False) is None)


def section_2_manners_band_history():
    print("\n[2] Manners band history via RM_MapComponent_BiomeAttitude.currentBand (A1/A2)")
    _, recs, _ = run_fixture(
        state_over={
            "biome_attitude": {"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"},
        },
        changes={
            "2": {"biome_attitude": {"currentBand": 1}},
            "3": {"biome_attitude": {"currentBand": 2}},
            "4": {"biome_attitude": {"currentBand": 4}},
            "5": {"biome_attitude": {"currentBand": 0}},
        },
        polls=6,
        story_flags={"restore_choice_made": True},
    )
    check("2a calm bands 0 and 1 increment streak with manners_proxy_used=False",
          recs[0]["manners_source"] == "biome_attitude_band"
          and recs[0]["manners_proxy_used"] is False
          and recs[0]["cathedral_attitude_band_calm"] is True
          and recs[1]["cathedral_attitude_band"] == 1
          and recs[1]["manners_proxy_clean_streak"] == 2
          and recs[1]["manners_proxy_gain_this_poll"] == G.CATHEDRAL_REGARD_GAIN_MANNERS_PROXY_PER_CLEAN_POLL,
          [(r["cathedral_attitude_band"], r["manners_proxy_clean_streak"], r["manners_proxy_used"]) for r in recs[:2]])
    check("2b irritated/alarm bands 2 and 4 break streak and grant 0 manners credit",
          recs[2]["cathedral_attitude_band_calm"] is False
          and recs[2]["manners_proxy_clean_streak"] == 0
          and recs[2]["manners_proxy_gain_this_poll"] == 0.0
          and recs[3]["manners_proxy_clean_streak"] == 0
          and recs[3]["conduct_posture"] == 0,
          [(r["cathedral_attitude_band"], r["manners_proxy_clean_streak"], r["conduct_posture"]) for r in recs[2:4]])
    check("2c recovery to calm band 0 restarts streak and records band history",
          recs[4]["manners_proxy_clean_streak"] == 1
          and recs[5]["manners_proxy_clean_streak"] == 2
          and recs[5]["cathedral_attitude_band_history"] == [0, 1, 2, 4, 0, 0],
          recs[5]["cathedral_attitude_band_history"])

    # Bounded history window
    _, recs_long, _ = run_fixture(
        state_over={"biome_attitude": {"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"}},
        polls=G.CATHEDRAL_BAND_HISTORY_WINDOW + 7,
    )
    check("2d band history stays bounded at CATHEDRAL_BAND_HISTORY_WINDOW",
          len(recs_long[-1]["cathedral_attitude_band_history"]) == G.CATHEDRAL_BAND_HISTORY_WINDOW,
          len(recs_long[-1]["cathedral_attitude_band_history"]))

    # Post-load poll 1 before first MapComponentTick: cachedDef is not scribed (null),
    # while currentBand >= 0 and standingInitialized == True ARE scribed in ExposeData().
    _, recs_reload, _ = run_fixture(
        state_over={
            "biome_attitude": {"currentBand": 0, "standing": -5, "standingInitialized": True, "cachedDef": None},
        },
        changes={"2": {"biome_attitude": {"standing": -10}}},
        polls=2,
    )
    check("2f post-load poll with cachedDef=None still reads scribed currentBand and standing",
          recs_reload[0]["manners_source"] == "biome_attitude_band"
          and recs_reload[0]["manners_proxy_used"] is False
          and recs_reload[0]["cathedral_attitude_band"] == 0
          and recs_reload[1]["sacrilege_source"] == "biome_attitude_standing"
          and recs_reload[1]["sacrilege_regard_loss_this_poll"] == 5.0,
          (recs_reload[0]["manners_source"], recs_reload[1]["sacrilege_source"], recs_reload[1]["sacrilege_regard_loss_this_poll"]))

    # Uninitialized / non-Cathedral map falls back to clean_poll_proxy
    _, recs_off, _ = run_fixture(
        state_over={
            "mapBiome": "AridShrubland",
            "settlement": "Outpost",
            "biome_attitude": {"currentBand": -1, "standing": 0, "standingInitialized": False, "cachedDef": None},
        },
        polls=2,
    )
    check("2e non-Cathedral map with currentBand=-1 and standingInitialized=False falls back to clean_poll_proxy",
          recs_off[0]["manners_source"] == "clean_poll_proxy"
          and recs_off[0]["manners_proxy_used"] is True
          and recs_off[0]["cathedral_attitude_band"] is None
          and recs_off[0]["sacrilege_source"] == "faction_goodwill_fallback",
          (recs_off[0]["manners_source"], recs_off[0]["manners_proxy_used"], recs_off[0]["sacrilege_source"]))


def section_3_standing_sacrilege_mirror():
    print("\n[3] Sacrilege mirror reads RM_MapComponent_BiomeAttitude.standing (RUSTCATHEDRAL_GOODWILL_FLOOR_1)")
    _, recs, _ = run_fixture(
        state_over={
            "anomaly": {"RM_CoolantEelCatch": 20},
            "biome_attitude": {"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"},
        },
        changes={
            "2": {"biome_attitude": {"standing": -15}},
            "3": {"biome_attitude": {"standing": -10}},
            "4": {
                "tile": 999,
                "kyber": {"Force_KyberCrystal": 0, "RUT_Mindstone": 0},
                "anomaly": {"RM_CoolantEelCatch": 0},
                "biome_attitude": {"standing": -40},
            },
        },
        polls=4,
    )
    check("3a standing drop mirrors 1:1 into Regard loss while permanentEnemy Mechanoid goodwill stays -100",
          recs[1]["sacrilege_source"] == "biome_attitude_standing"
          and recs[1]["cathedral_goodwill"] == -100
          and recs[1]["cathedral_goodwill_delta"] == 0
          and recs[1]["cathedral_standing_delta"] == -15
          and recs[1]["sacrilege_regard_loss_this_poll"] == 15.0
          and recs[1]["manners_proxy_clean_streak"] == 0
          and any(e["type"] == "sacrilege_mirror" and e.get("source") == "biome_attitude_standing" for e in recs[1]["would_fire"]),
          (recs[1]["sacrilege_source"], recs[1]["cathedral_standing_delta"], recs[1]["sacrilege_regard_loss_this_poll"]))
    check("3b standing rise does not trigger sacrilege loss",
          recs[2]["cathedral_standing_delta"] == 5
          and recs[2]["sacrilege_regard_loss_this_poll"] == 0.0
          and not any(e["type"] == "sacrilege_mirror" for e in recs[2]["would_fire"]))
    check("3c map tile switch re-baselines standing and map-local inventory without cross-map deltas",
          recs[3]["cathedral_standing_delta"] is None
          and recs[3]["sacrilege_regard_loss_this_poll"] == 0.0
          and recs[3]["anomaly_delta_lost"] == 0
          and recs[3]["anomaly_bulk_crossings_this_poll"] == 0
          and recs[3]["kyber_inventory_delta_lost"] == 0
          and recs[3]["kyber_delta_lost"] == 0
          and not any(e["type"] in ("sacrilege_mirror", "anomaly_bulk_exposure", "heat_bump")
                      for e in recs[3]["would_fire"]),
          (recs[3]["cathedral_standing_delta"], recs[3]["anomaly_delta_lost"],
           recs[3]["anomaly_bulk_crossings_this_poll"], recs[3]["kyber_delta_lost"]))

    # Fallback to faction goodwill when BiomeAttitude standing is unavailable
    _, recs_fb, _ = run_fixture(
        state_over={"factions": {"Mechanoid": {"goodwill": 0, "hostile": False}, "RUT_Jawa_HuttCartel": {"goodwill": 0, "hostile": False}}},
        changes={"2": {"factions": {"Mechanoid": {"goodwill": -12, "hostile": False}}}},
        polls=2,
    )
    check("3d absent BiomeAttitude standing falls back to Mechanoid goodwill delta",
          recs_fb[1]["sacrilege_source"] == "faction_goodwill_fallback"
          and recs_fb[1]["sacrilege_regard_loss_this_poll"] == 12.0
          and any(e["type"] == "sacrilege_mirror" for e in recs_fb[1]["would_fire"]))


def section_4_regard_inputs_and_anomaly_volume():
    print("\n[4] §2 Regard inputs, A5 cumulative anomaly volume, and never-movers")
    # Low Heat on Cathedral ground vs off Cathedral ground
    _, on_cat, _ = run_fixture(polls=3)
    _, off_cat, _ = run_fixture(state_over={"mapBiome": "AridShrubland", "settlement": "Camp"}, polls=3)
    check("4a low Heat on Cathedral ground gains more Regard than off Cathedral ground",
          on_cat[0]["cathedral_regard_after"] > off_cat[0]["cathedral_regard_after"]
          and abs((on_cat[0]["cathedral_regard_after"] - off_cat[0]["cathedral_regard_after"])
                  - G.CATHEDRAL_REGARD_GAIN_LOW_HEAT_NEAR) < 1e-3,
          (on_cat[0]["cathedral_regard_after"], off_cat[0]["cathedral_regard_after"]))

    # High Heat on Cathedral ground costs Regard and raises Exposure
    _, hi_cat, _ = run_fixture(
        state_over={"kyber": {"Force_KyberCrystal": 40, "RUT_Mindstone": 0}},
        changes={"2": {"kyber": {"Force_KyberCrystal": 4}}},   # 36 sold -> Heat = 48 >= 40
        polls=4,
    )
    check("4b high Heat on Cathedral ground adds exposure and drags Regard down",
          hi_cat[2]["heat_after"] >= G.HEAT_HIGH_BAND
          and hi_cat[2]["exposure_pressure_delta_this_poll"] > 0.0
          and hi_cat[2]["cathedral_regard_after"] < hi_cat[1]["cathedral_regard_after"],
          (hi_cat[2]["heat_after"], hi_cat[2]["exposure_pressure_delta_this_poll"]))

    # One-time story flags apply on poll 1 only
    _, sf_recs, _ = run_fixture(
        polls=3,
        story_flags={"assailant_mission_completions": 2, "restore_choice_made": True, "misdirection_quest_success": True},
    )
    expected_story = (
        2 * G.CATHEDRAL_REGARD_GAIN_MISSION_COMPLETION
        + G.CATHEDRAL_REGARD_GAIN_RESTORE_CHOICE
        + G.CATHEDRAL_REGARD_GAIN_MISDIRECTION_SUCCESS
    )
    check("4c discrete story flags apply once on poll 1 and 0 on poll 2+",
          abs(sf_recs[0]["story_beat_gain_this_poll"] - expected_story) < 1e-6
          and sf_recs[1]["story_beat_gain_this_poll"] == 0.0
          and sf_recs[2]["story_beat_gain_this_poll"] == 0.0,
          [r["story_beat_gain_this_poll"] for r in sf_recs])

    # A5 cumulative anomaly volume (RM_CoolantEelCatch): 5 + 14 = 19 moves nothing; +1 crosses 20
    _, eel_recs, _ = run_fixture(
        state_over={"anomaly": {"RM_CoolantEelCatch": 25}},
        changes={
            "2": {"anomaly": {"RM_CoolantEelCatch": 20}},   # cumulative 5
            "3": {"anomaly": {"RM_CoolantEelCatch": 6}},    # cumulative 19 (still below 20)
            "4": {"anomaly": {"RM_CoolantEelCatch": 5}},    # cumulative 20 -> 1 bulk crossing
        },
        polls=4,
    )
    check("4d occasional eel sales below bulk threshold 20 move nothing; crossing 20 costs Regard + raises exposure",
          eel_recs[1]["anomaly_bulk_crossings_this_poll"] == 0
          and eel_recs[2]["anomaly_bulk_crossings_this_poll"] == 0
          and eel_recs[2]["exposure_pressure_after"] == 0.0
          and eel_recs[3]["anomaly_cumulative_sold_volume"] == 20
          and eel_recs[3]["anomaly_bulk_crossings_this_poll"] == 1
          and eel_recs[3]["exposure_pressure_after"] == G.CATHEDRAL_EXPOSURE_GAIN_ANOMALY_BULK_CROSSING
          and eel_recs[3]["cathedral_regard_delta_this_poll"] < -2.0
          and abs((eel_recs[2]["cathedral_regard_delta_this_poll"] - eel_recs[3]["cathedral_regard_delta_this_poll"])
                  - G.CATHEDRAL_REGARD_LOSS_ANOMALY_BULK_SALE) < 1e-3
          and any(e["type"] == "anomaly_bulk_exposure" for e in eel_recs[3]["would_fire"]),
          [(r["anomaly_cumulative_sold_volume"], r["anomaly_bulk_crossings_this_poll"],
            r["exposure_pressure_after"], r["cathedral_regard_delta_this_poll"]) for r in eel_recs])

    # Never-movers: no salvage/mining/kill counter exists in gm_blackboard_shadow.py
    src = open(os.path.join(HERE, "gm_blackboard_shadow.py"), encoding="utf-8").read()
    check("4e bulk salvage and Sentinel kill signals are absent by construction",
          "RM_CoolantEelCatch" in G.ANOMALY_DEFNAMES
          and "RUT_BoltShedCuriosity" not in G.ANOMALY_DEFNAMES
          and not re.search(r"jawa/kill_log|salvage_count|sentinel_kills|mined_count", src))


def section_5_stage_machine_and_sync_payload():
    print("\n[5] Stage machine (§1), 2->1->0 demotion, REVEALED unreachable, go-dark, stage_transition payload")
    # Single-rung climb and demotion via pure compute_conduct_posture
    check("5a single-rung climb: 0 -> 1 -> 2 (never 0 -> 2 in one poll)",
          G.compute_conduct_posture(100.0, 10, 5, 0) == 1
          and G.compute_conduct_posture(100.0, 10, 5, 1) == 2)
    check("5b single-rung hysteresis demotion: 2 -> 1 -> 0 (never 2 -> 0 in one poll)",
          G.compute_conduct_posture(30.0, 10, 5, 2) == 2
          and G.compute_conduct_posture(29.9, 10, 5, 2) == 1
          and G.compute_conduct_posture(0.0, 10, 5, 2) == 1
          and G.compute_conduct_posture(10.0, 10, 5, 1) == 1
          and G.compute_conduct_posture(9.9, 10, 5, 1) == 0)
    check("5c REVEALED (3) is structurally unreachable from compute_conduct_posture",
          G.compute_conduct_posture(10_000.0, 999, 999, 2) == 2)

    # Full poll sequence: climb 0 -> 1 -> 2, demote 2 -> 1 -> 0 via standing sacrilege, then re-climb & go-dark 2 -> 0
    _, recs, _ = run_fixture(
        state_over={
            "biome_attitude": {"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"},
        },
        changes={
            # After poll 6 reaches VOUCHED (regard ~51), drop standing by 25 on poll 7 (regard ~26 -> TOLERATED 1),
            # then drop standing by 20 more on poll 8 (regard ~6 -> WARY 0)
            "7": {"biome_attitude": {"standing": -25}},
            "8": {"biome_attitude": {"standing": -45}},
        },
        polls=9,
        story_flags={"assailant_mission_completions": 5, "restore_choice_made": True},
    )
    postures = [r["conduct_posture"] for r in recs]
    check("5d live-poll climb 0->1->2 and hysteresis demotion 2->1->0 step by step",
          postures[4] == 1 and postures[5] == 2 and postures[6] == 1 and postures[7] == 0
          and all(r["effective_stage"] < 3 for r in recs),
          postures)

    # Go-dark forces VOUCHED (2) -> WARY (0) while keeping Regard, missions, and knowledge_revealed intact
    _, dark_recs, _ = run_fixture(
        state_over={
            "biome_attitude": {"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"},
        },
        polls=8,
        story_flags={"assailant_mission_completions": 5, "restore_choice_made": True, "reveal_beat_fired": True},
        exposure_godark_threshold=10.0,
        pursuit_event_on_poll=7,
    )
    p6, p7 = dark_recs[5], dark_recs[6]
    check("5e go-dark demotes VOUCHED->WARY without erasing Regard, missions, or knowledge_revealed",
          p6["conduct_posture"] == 2
          and p7["go_dark_fired_this_poll"] is True
          and p7["conduct_posture"] == 0
          and p7["cathedral_regard_after"] > 45.0
          and p7["mission_completions_total"] == 5
          and p7["knowledge_revealed"] is True
          and p7["effective_stage"] == 3,
          (p6["conduct_posture"], p7["conduct_posture"], p7["cathedral_regard_after"], p7["knowledge_revealed"]))

    # Every stage_transition carries a valid jawa/cathedral_attitude_set_stage bridge_call matching tool_schemas.json
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        stage_schema = json.load(f)["tools"][G.CATHEDRAL_STAGE_BRIDGE_TOOL]
    allowed_params = set(stage_schema["parameters"])
    required_params = set(stage_schema["required"])
    transitions = [
        ev for r in (recs + dark_recs) for ev in r["would_fire"]
        if ev["type"] == "stage_transition"
    ]
    check("5f every stage_transition emits structured jawa/cathedral_attitude_set_stage bridge_call (stage in 0..2)",
          len(transitions) >= 5
          and all(
              isinstance(ev.get("bridge_call"), dict)
              and ev["bridge_call"].get("tool") == G.CATHEDRAL_STAGE_BRIDGE_TOOL
              and isinstance(ev["bridge_call"].get("params"), dict)
              and set(ev["bridge_call"]["params"].keys()) <= allowed_params
              and required_params <= set(ev["bridge_call"]["params"].keys())
              and ev["bridge_call"]["params"]["stage"] == ev["to_posture"]
              and ev["to_posture"] in (0, 1, 2)
              and ev["from_posture"] != ev["to_posture"]
              for ev in transitions
          ),
          transitions[:2])


def section_6_guards_and_csharp_contract():
    print("\n[6] Read-only guard, UNMEASURED fail-closed, Oracle-absent CLI, and C# field contract")

    class DummyBridge:
        def call(self, tool, params, check=True):
            return {"success": True, "values": []}

    dummy = DummyBridge()
    # Allowed read
    res = G.safe_call(dummy, "jawa/read_paths", {"reads": "[]"})
    check("6a safe_call allows jawa/read_paths", res.get("success") is True)
    # Refused write tools
    for forbidden, params in (
        ("jawa/cathedral_attitude_set_stage", {"stage": 1}),
        ("jawa/trade_execute", {"defName": "Force_KyberCrystal", "dryRun": False}),
        ("jawa/fire_incident", {"incidentDef": "RaidEnemy"}),
        ("jawa/send_letter", {"label": "x", "text": "y"}),
        ("jawa/map_comp_set", {"comp": "BiomeAttitude", "member": "stage", "value": "1"}),
        ("jawa/static_call", {"type": "X", "method": "Y"}),
        ("jawa/quest_lifecycle", {"action": "end", "questId": 1}),
    ):
        refused = False
        try:
            G.safe_call(dummy, forbidden, params)
        except RuntimeError:
            refused = True
        check("6b safe_call refuses %s" % forbidden, refused)

    # UNMEASURED fail-closed on jawa/read_paths error
    for bad_reply in ({"success": False, "error": "NO_GAME"}, {"success": True}, None):
        raised = False
        try:
            G._parse_read_paths_reply(bad_reply)
        except RuntimeError:
            raised = True
        check("6c _parse_read_paths_reply raises UNMEASURED on %r" % (bad_reply,), raised)

    # Oracle-absent CLI run with empty PATH
    empty_bin = tempfile.mkdtemp()
    env = dict(os.environ, PATH=empty_bin)
    fx_path = os.path.join(tempfile.mkdtemp(), "regard_cli.json")
    log_path = os.path.join(tempfile.mkdtemp(), "regard_cli.jsonl")
    with open(fx_path, "w", encoding="utf-8") as f:
        json.dump({
            "about": "Oracle-absent Regard CLI check",
            "polls": 6,
            "tick_step": 15000,
            "start_tick": 0,
            "state": dict(BASE_STATE,
                          kyber_trade={"crystalsSold": 0},
                          biome_attitude={"currentBand": 0, "standing": 0, "standingInitialized": True, "cachedDef": "RM_RustCathedralAttitude"}),
            "changes": {"3": {"kyber": {"Force_KyberCrystal": 7}}},
        }, f)
    check("6d child PATH resolves no claude", shutil.which("claude", path=env["PATH"]) is None)
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "gm_blackboard_shadow.py"), "--fixture", fx_path, "--log", log_path],
        env=env, capture_output=True, text=True, timeout=120,
    )
    recs_cli = [json.loads(ln) for ln in open(log_path, encoding="utf-8") if ln.strip()] if os.path.exists(log_path) else []
    check("6e Oracle-absent CLI run exits 0 and writes 6 read_paths-backed records",
          proc.returncode == 0
          and len(recs_cli) == 6
          and recs_cli[2]["kyber_sale_source"] == "trade_ledger"
          and recs_cli[2]["kyber_delta_lost"] == 0
          and recs_cli[2]["manners_proxy_used"] is False,
          proc.stderr[-250:])

    # Shipped C# field-name contract cross-check (guards against silent rename turning live reads into unbound)
    kyber_cs = open(os.path.join(REPO, "src", "RimUtinni", "KyberTradePlot", "Source", "KyberTrade.cs"), encoding="utf-8").read()
    kyber_k = open(os.path.join(REPO, "src", "RimUtinni", "KyberTradePlot", "Source", "KyberTradeKernel.cs"), encoding="utf-8").read()
    att_cs = open(os.path.join(REPO, "src", "RimMandrake", "RustCathedral", "Source", "Hum", "RM_MapComponent_BiomeAttitude.cs"), encoding="utf-8").read()
    check("6f shipped C# sources still declare every field read by BLACKBOARD_READ_PATHS",
          "class GameComponent_KyberTrade : GameComponent" in kyber_cs
          and "public KyberPlotState state" in kyber_cs
          and "public int crystalsSold;" in kyber_k
          and "class RM_MapComponent_BiomeAttitude : MapComponent" in att_cs
          and "private int currentBand" in att_cs
          and "private int standing;" in att_cs
          and "private bool standingInitialized;" in att_cs
          and "private RM_BiomeAttitudeDef cachedDef;" in att_cs)


def section_7_stage_sync_executor_and_fixture():
    print("\n[7] Stage-sync bridge executor (cathedral_stage_sync.py) and Regard ordinary-play fixture")
    S = _load("cathedral_stage_sync", os.path.join(HERE, "cathedral_stage_sync.py"))

    def make_ev(fp=0, tp=1, fl=None, tl=None, tool="jawa/cathedral_attitude_set_stage", params=None, etype="stage_transition"):
        labels = {0: "WARY", 1: "TOLERATED", 2: "VOUCHED"}
        return {
            "type": etype,
            "from_posture": fp,
            "to_posture": tp,
            "from_label": labels.get(fp, "BAD") if fl is None else fl,
            "to_label": labels.get(tp, "BAD") if tl is None else tl,
            "bridge_call": {
                "tool": tool,
                "params": {"stage": tp} if params is None else params,
            },
        }

    # 7a: validate_stage_call accepts valid transitions and rejects every bad/dangerous payload
    ok_call = S.validate_stage_call(make_ev(2, 0), poll=7)
    check("7a valid 2->0 go-dark stage_transition accepted",
          ok_call["tool"] == "jawa/cathedral_attitude_set_stage"
          and ok_call["params"] == {"stage": 0}
          and ok_call["from_label"] == "VOUCHED"
          and ok_call["to_label"] == "WARY")

    bad_cases = [
        ("non-dict", "not-a-dict"),
        ("wrong-event-type", make_ev(0, 1, etype="cathedral_go_dark")),
        ("stage-3-REVEALED", make_ev(2, 3, tl="REVEALED", params={"stage": 3})),
        ("negative-stage", make_ev(0, -1, tl="WARY", params={"stage": -1})),
        ("bool-stage-True", make_ev(0, True, tl="TOLERATED", params={"stage": True})),
        ("bool-params-stage", make_ev(0, 1, params={"stage": True})),
        ("noop-transition", make_ev(1, 1)),
        ("mismatched-from-label", make_ev(0, 1, fl="TOLERATED")),
        ("mismatched-to-label", make_ev(0, 1, tl="VOUCHED")),
        ("wrong-tool", make_ev(0, 1, tool="jawa/static_call")),
        ("extra-param", make_ev(0, 1, params={"stage": 1, "dryRun": False})),
        ("missing-param", make_ev(0, 1, params={})),
        ("stage-to-posture-mismatch", make_ev(0, 1, params={"stage": 2})),
        ("missing-bridge-call", {"type": "stage_transition", "from_posture": 0, "to_posture": 1,
                                 "from_label": "WARY", "to_label": "TOLERATED"}),
    ]
    rejected_all = True
    failed_case = None
    for name, payload in bad_cases:
        try:
            S.validate_stage_call(payload, poll=1)
            rejected_all = False
            failed_case = name
            break
        except ValueError:
            pass
    check("7a validate_stage_call refuses all %d malformed/REVEALED/wrong-tool payloads" % len(bad_cases),
          rejected_all, failed_case)

    # 7b: extract_stage_calls preserves multi-poll cycles and deduplicates same-poll duplicates only
    sample_records = [
        {"poll": 1, "ticksGame": 60000, "cathedral_regard_after": 15.5, "exposure_pressure_after": 0.0,
         "go_dark_fired_this_poll": False, "knowledge_revealed": False,
         "would_fire": [make_ev(0, 1), make_ev(0, 1)]},
        {"poll": 2, "ticksGame": 120000, "cathedral_regard_after": 42.0, "exposure_pressure_after": 0.0,
         "go_dark_fired_this_poll": False, "knowledge_revealed": True,
         "would_fire": [make_ev(1, 2)]},
        {"poll": 3, "ticksGame": 180000, "cathedral_regard_after": 42.5, "exposure_pressure_after": 0.0,
         "go_dark_fired_this_poll": True, "knowledge_revealed": True,
         "would_fire": [make_ev(2, 0)]},
        {"poll": 4, "ticksGame": 240000, "cathedral_regard_after": 43.0, "exposure_pressure_after": 0.0,
         "go_dark_fired_this_poll": False, "knowledge_revealed": True,
         "would_fire": [make_ev(0, 1)]},
    ]
    extracted = S.extract_stage_calls(sample_records)
    check("7b extract_stage_calls deduplicates same-poll repeats while preserving cross-poll re-climb",
          [(c["poll"], c["from_posture"], c["to_posture"], c["go_dark"]) for c in extracted]
          == [(1, 0, 1, False), (2, 1, 2, False), (3, 2, 0, True), (4, 0, 1, False)],
          extracted)
    bad_rec_refused = True
    for bad_recs in (["not-a-dict"], [{"poll": 1, "would_fire": "not-a-list"}]):
        try:
            S.extract_stage_calls(bad_recs)
            bad_rec_refused = False
        except ValueError:
            pass
    check("7b extract_stage_calls refuses non-dict record and non-list would_fire", bad_rec_refused)

    # 7c: apply_stage_calls dry-run, mock apply with read-back check, absent handling, fail-closed before bridge
    class MockStageBridge:
        def __init__(self, replies=None):
            self.calls = []
            self.replies = list(replies or [])

        def call(self, tool, params):
            self.calls.append((tool, copy.deepcopy(params)))
            if self.replies:
                return self.replies.pop(0)
            return {"success": True, "present": True, "stage": params["stage"], "displayBand": 0, "rawBand": 0}

    dry = S.apply_stage_calls(sample_records, dry_run=True)
    check("7c dry-run plans 4 calls and applies 0",
          dry["dry_run"] is True and dry["applied"] == 0 and len(dry["planned"]) == 4)

    no_rb_refused = False
    try:
        S.apply_stage_calls(sample_records, rb=None, dry_run=False)
    except ValueError:
        no_rb_refused = True
    check("7c apply_stage_calls refuses dry_run=False with rb=None", no_rb_refused)

    mb = MockStageBridge()
    applied = S.apply_stage_calls(sample_records, rb=mb, dry_run=False)
    check("7c live apply invokes exact jawa/cathedral_attitude_set_stage sequence and checks read-back",
          applied["dry_run"] is False
          and applied["applied"] == 4
          and applied["skipped_absent"] == 0
          and mb.calls == [
              ("jawa/cathedral_attitude_set_stage", {"stage": 1}),
              ("jawa/cathedral_attitude_set_stage", {"stage": 2}),
              ("jawa/cathedral_attitude_set_stage", {"stage": 0}),
              ("jawa/cathedral_attitude_set_stage", {"stage": 1}),
          ],
          mb.calls)

    # Fail-closed validation prevents ANY bridge call when a later record is invalid
    bad_records = sample_records + [{"poll": 5, "ticksGame": 300000, "would_fire": [make_ev(2, 3, tl="REVEALED", params={"stage": 3})]}]
    mb_never = MockStageBridge()
    raised_bad = False
    try:
        S.apply_stage_calls(bad_records, rb=mb_never, dry_run=False)
    except ValueError:
        raised_bad = True
    check("7c validation failure aborts before making any bridge call",
          raised_bad and len(mb_never.calls) == 0)

    # Read-back mismatch, success=False, and present=False fail closed
    for label, reply in (
        ("success-false", {"success": False, "error": "boom"}),
        ("present-false-default", {"success": True, "present": False, "reason": "no RM_BiomeAttitudeDef"}),
        ("present-missing", {"success": True, "stage": 1}),
        ("readback-mismatch", {"success": True, "present": True, "stage": 0}),
        ("readback-bool", {"success": True, "present": True, "stage": True}),
    ):
        mb_err = MockStageBridge(replies=[reply])
        err_raised = False
        try:
            S.apply_stage_calls(sample_records[:1], rb=mb_err, dry_run=False)
        except RuntimeError:
            err_raised = True
        check("7c apply_stage_calls refuses %s" % label, err_raised)

    # allow-absent (require_present=False) counts skipped_absent without failing
    mb_abs = MockStageBridge(replies=[
        {"success": True, "present": False, "reason": "off Cathedral map"},
        {"success": True, "present": True, "stage": 2, "displayBand": 0, "rawBand": 0},
    ])
    res_abs = S.apply_stage_calls(sample_records[:2], rb=mb_abs, dry_run=False, require_present=False)
    check("7c require_present=False skips present=False cleanly and still applies present=True",
          res_abs["applied"] == 1 and res_abs["skipped_absent"] == 1,
          res_abs)

    # 7d: cathedral_stage_sync.py is strictly Oracle-absent
    sync_path = os.path.join(HERE, "cathedral_stage_sync.py")
    sync_src = open(sync_path, encoding="utf-8").read()
    check("7d cathedral_stage_sync.py is Oracle-absent (no subprocess/Popen/os.system/claude)",
          not re.search(r"\bsubprocess\b|\bPopen\b|os\.system|\bclaude\b", sync_src))

    # 7e: End-to-end CLI pipeline on fixtures/cathedral_regard_ordinary_play.json in Oracle-absent PATH
    fixture_path = os.path.join(HERE, "fixtures", "cathedral_regard_ordinary_play.json")
    check("7e fixtures/cathedral_regard_ordinary_play.json exists", os.path.isfile(fixture_path))
    empty_bin = tempfile.mkdtemp()
    env = dict(os.environ, PATH=empty_bin)
    work_dir = tempfile.mkdtemp()
    log_path = os.path.join(work_dir, "regard_ordinary.jsonl")
    out_path = os.path.join(work_dir, "regard_stage_transcript.txt")
    proc_bb = subprocess.run(
        [sys.executable, os.path.join(HERE, "gm_blackboard_shadow.py"), "--fixture", fixture_path, "--log", log_path],
        env=env, capture_output=True, text=True, timeout=120,
    )
    recs_fx = S.load_records(log_path) if os.path.exists(log_path) else []
    proc_sync = subprocess.run(
        [sys.executable, sync_path, log_path, "--dry-run", "--out", out_path],
        env=env, capture_output=True, text=True, timeout=120,
    )
    tx_text = open(out_path, encoding="utf-8").read() if os.path.exists(out_path) else ""
    calls_fx = S.extract_stage_calls(recs_fx) if recs_fx else []
    pairs_fx = [(c["from_posture"], c["to_posture"]) for c in calls_fx]
    check("7e ordinary-play fixture exercises crafting=0 sale, band break, bulk eel, standing sacrilege, go-dark, real sale",
          proc_bb.returncode == 0
          and len(recs_fx) == 260
          and recs_fx[9]["kyber_sale_source"] == "trade_ledger"
          and recs_fx[9]["kyber_inventory_delta_lost"] == 4
          and recs_fx[9]["kyber_delta_lost"] == 0
          and recs_fx[19]["manners_proxy_used"] is False
          and recs_fx[19]["cathedral_attitude_band"] == 2
          and recs_fx[19]["manners_proxy_clean_streak"] == 0
          and recs_fx[119]["anomaly_bulk_crossings_this_poll"] == 1
          and recs_fx[124]["sacrilege_source"] == "biome_attitude_standing"
          and recs_fx[124]["cathedral_goodwill"] == -100
          and recs_fx[124]["sacrilege_regard_loss_this_poll"] == 22.0
          and recs_fx[244]["go_dark_fired_this_poll"] is True
          and recs_fx[244]["conduct_posture"] == 0
          and recs_fx[244]["cathedral_regard_after"] > 50.0
          and recs_fx[251]["kyber_sale_source"] == "trade_ledger"
          and recs_fx[251]["kyber_delta_lost"] == 2,
          (proc_bb.returncode, len(recs_fx)))
    check("7e cathedral_stage_sync.py CLI dry-run validates full 0->1->2->1->0->1->2->0->1->2 cycle with [GO-DARK]",
          proc_sync.returncode == 0
          and pairs_fx == [(0, 1), (1, 2), (2, 1), (1, 0), (0, 1), (1, 2), (2, 0), (0, 1), (1, 2)]
          and all(c["params"]["stage"] in (0, 1, 2) for c in calls_fx)
          and "[GO-DARK]" in tx_text
          and '"stage": 3' not in tx_text,
          (proc_sync.returncode, pairs_fx, proc_sync.stderr[-200:]))

    # 7f: Cross-check JawaBenchCathedralAttitudeTools.cs reply shape and tool_schemas.json
    att_tool_cs = open(
        os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchCathedralAttitudeTools.cs"),
        encoding="utf-8",
    ).read()
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        schema_entry = json.load(f)["tools"][S.STAGE_BRIDGE_TOOL]
    check("7f JawaBenchCathedralAttitudeTools.cs and tool_schemas.json match cathedral_stage_sync.py contract",
          '"jawa/cathedral_attitude_set_stage"' in att_tool_cs
          and "present = true" in att_tool_cs
          and "present = false" in att_tool_cs
          and "stage = readBackStage" in att_tool_cs
          and set(schema_entry["parameters"]) == {"stage"}
          and set(schema_entry["required"]) == {"stage"})


def main():
    section_1_sold_vs_crafted()
    section_2_manners_band_history()
    section_3_standing_sacrilege_mirror()
    section_4_regard_inputs_and_anomaly_volume()
    section_5_stage_machine_and_sync_payload()
    section_6_guards_and_csharp_contract()
    section_7_stage_sync_executor_and_fixture()
    print("\n%d/%d checks passed" % (len(RAN) - len(FAILS), len(RAN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
