"""validation.py -- modcheck suite for RimMandrake FlowWorks (mandrake.rm.flowworks): the WIRING, not the checks.

Densified 2026-10-05 (owner: "simplify and compress the northstar validation script for flow works ... separate the
extension tests"; lessons: design/RimMandrake/northstar_densification_lessons.md). Three layers, three files:

  CORE proof   northstar/validation_v2.py   one live session on the calm saved test site (python.exe, --live;
               --phases X runs one phase), every mechanism row once, one log budget, one result JSON recorded with
               `modcheck record FlowWorks --result <json> --tier flowworks`. Offline tier O + --mock first.
  EXTENSIONS   northstar/extensions.py      the visual-trial plots (golden site, judge screenshots) and the
               optional-feature toggle chains; run on request (northstar/extension_proof.py), never by the core.
  THIS FILE    which core row is evidence for which north-star bar (`shows=`) and Mod Settings toggle
               (`toggle=`), so `modcheck floor --all` reads coverage off the rows that actually run; plus the
               extension chains, registered unchanged so their own claims and a situational re-run still count.

Chains:
  core_offline       v2's offline tier (O1-O10, O-NEG, O-LIVE-NEG) as rows, 0 ticks, no bridge.
  core_live_rows     v2's live rows. On a live `modcheck run` they report the newest v2 result made AT the current
                     mod hash (the same contract `modcheck record` enforces); with none, each row is UNMEASURED and
                     names the command -- never PASS from a stale or missing result.
  <extension chains> northstar/extensions.py, registered as-is.

Every bar named in ROW_SHOWS is a row that already exists in v2; no check was added or relaxed to claim a bar.
Bars with NO core row (only an extension chain claims them) are listed in EXTENSION_ONLY_BARS: proven by nothing
that runs by default -- that list is the owed promotion work, not a coverage hole to hide.
Bars that a Stage-3 scene of northstar/concept_scenes.py shows, and no component of this suite claims, are listed in
SCENE_BARS with the scene's test-table row; the scene's own run decides them (test_table.json).
"""
import glob
import json
import os
import sys

from modcheck import Suite, ExpectationFailed
from modcheck.suite import RAID_PAUSED

HERE = os.path.dirname(os.path.abspath(__file__))
NS = os.path.join(HERE, "northstar")
if NS not in sys.path:
    sys.path.insert(0, NS)
import extensions as EXT  # noqa: E402

suite = Suite("FlowWorks")
suite.toggles = list(EXT.suite.toggles)
suite.anchor_margin = EXT.ANCHOR_MARGIN   # the extension plot grid stays out of the edge-sink band (PROPANE_POUR_DIAGNOSE_DRAINS_TO_NOWHERE)

# v2's live rows (selftest_extensions asserts this equals a clean --mock run's row ids, in order)
CORE_LIVE_IDS = [
    "L1_fresh_map", "L2_tier_live", "L3_defs_live", "E1a_cadence_shipped", "L4_site_ready",
    "S1_dig_ladder", "S1n_superdeep_is_max", "S1p_pit_is_grid_only", "S2_fill_clamp", "S3_classification",
    "S4_sink_band", "S5_sticky_limitless", "S6_digToDepth_gate",
    "A0_instrument", "E2_twins_identical", "E2_channels_fill_every_direction", "E2_dry_ring", "E3b_recession_shipped",
    "E5_sink_drains", "E5_inner_holds", "E2s_shared_source_both_fill", "E3_budget_exhaustion",
    "E3n_budget_off_supplies", "E5n_sinks_off", "E5_sinks_back_on", "E2_rerun_determinism", "G_every_cell_vs_oracle",
    "J_workgiver_selection", "J_orders_accepted", "E4_engine_off", "E1b_pulse_clamp", "E1c_cadence_real_scheduler",
    "E4_engine_on_scheduled", "E6n_rain_toggle_off", "E7a_fillin_displaces", "E7b_overflow_sanctioned",
    "E8_player_dig", "E6_roof_readback", "E6_rain_fills_unroofed",
    "P1_width_matrix", "P2_fillin_releases_large", "P3_walk_in_held", "P3f_forced_entry_falls", "P4_ladder_frees", "P4f_ladder_frees_forced",
    "P4b_ladder_raised_strands",
    "P5n_own_faction_carveout",
    "X1_pawn_height_ladder", "X2_pawn_lowers_walking_in", "X3_pawn_rises_walking_out", "X4_pit_wall_over_head",
    "X5_slime_occupant_below_surface", "X7_tar_front_lags_water", "X6_two_fluids_distinct", "X7n_viscosity_off",
    "X8_cover_hides_pit", "X9_cover_deck_uniform", "X8b_cover_occupant_stays_below", "X10_canal_fire", "T0n_fluid_switch_refused", "E9_log_budget", "Z_settings_restored",
]

# core row -> the north-star bars (design/validation_walks/RimMandrake/FlowWorks.md `## north star`) whose
# mechanism it proves. The LOOK of each bar is the human review sheet's (human_review.py) and the visual trial's.
ROW_SHOWS = {
    "S1_dig_ladder": ["canal_reads_as_dug_channel", "never_gravel_path", "pit_depth_ladder_legible",
                      "depth_and_fill_jointly_legible"],
    "E8_player_dig": ["canal_reads_as_dug_channel"],
    "L3_defs_live": ["canal_dry_reads_as_obstacle", "filled_excavation_reads_as_obstacle"],
    "S2_fill_clamp": ["fill_tier_legible", "canal_partial_fill_distinct", "depth_and_fill_jointly_legible"],
    "E2_channels_fill_every_direction": ["canal_fill_spreads_along_itself", "canal_fill_front_watchable"],
    "G_every_cell_vs_oracle": ["canal_fill_front_watchable", "canal_partial_fill_distinct"],
    "E2_dry_ring": ["canal_holds_only_the_channel", "never_liquid_on_open_ground"],
    "X7_tar_front_lags_water": ["tar_fill_front_lags_water", "slime_reads_as_viscous_not_water"],
    "X6_two_fluids_distinct": ["fill_fluid_distinct", "canal_reads_as_same_liquid_as_reservoir"],
    "T0n_fluid_switch_refused": ["canal_reads_as_same_liquid_as_reservoir"],
    "E3_budget_exhaustion": ["reservoir_fill_visibly_drops", "never_full_reservoir_after_heavy_draw",
                             "empty_reservoir_stops_flow"],
    "E3b_recession_shipped": ["reservoir_shoreline_recedes"],
    "X5_slime_occupant_below_surface": ["slime_occupant_below_surface"],
    "X1_pawn_height_ladder": ["pawn_height_ladder_legible"],
    "X2_pawn_lowers_walking_in": ["pawn_lowers_on_deeper_cell", "pit_occupant_below_floor", "never_snared_standing"],
    "X3_pawn_rises_walking_out": ["pawn_rises_on_shallower_cell"],
    "X4_pit_wall_over_head": ["pit_walls_have_visible_depth", "pit_trapped_reads_as_trapped", "pit_occupant_below_floor"],
    "S1p_pit_is_grid_only": ["pit_reads_as_hole", "pit_not_vanilla_trap", "never_reads_as_building"],
    "P1_width_matrix": ["pit_reads_at_size"],
    "P3_walk_in_held": ["pit_occupied_distinguishable", "pit_trapped_reads_as_trapped", "never_snared_standing"],
    "X8_cover_hides_pit": ["pit_covered_invisible"],
    "X9_cover_deck_uniform": ["pit_covered_seam_at_max_zoom"],
    "P4_ladder_frees": ["ladder_state_legible"],
    "P4b_ladder_raised_strands": ["ladder_state_legible"],
    "X10_canal_fire": ["canal_burning_reads_as_burning_liquid", "canal_fire_persists", "canal_spent_after_burn"],
}
# bars only an extension chain claims (selftest_extensions asserts this list is exactly the difference)
EXTENSION_ONLY_BARS = ["canal_fire_reaches_reservoir", "reservoir_recharge_progress_visible", "sluice_gate_state_legible",
                       "spikes_read_distinct", "still_water_one_surface_height",
                       # of the 16 bars accepted at the 2026-10-20 sitting, 5 now rest on driver rows (DRIVER_BAR_ROWS); these 11
                       # are claimed by UNMEASURED live components only: no existing driver row measures them
                       "climbing_gear_reads_as_kit", "deep_water_pawn_swims",
                       "geared_pawn_scales_built_wall", "half_metre_water_reads_as_silt",
                       "pipe_meets_building_centre",
                       "pit_cover_unlike_bridge", "portable_ladder_leans_on_its_wall", "pump_hose_joins_at_side_port",
                       "raiders_never_shelter_in_a_cage", "suspension_bridge_reads_hung",
                       "wall_ladder_rides_on_rails",
                       # added to the section 2026-10-26 by card (NORTHSTAR_BARS_FIX_ICE_LABOUR_ORPHANED)
                       "ice_cuts_to_crushed_ice_that_melts", "digging_takes_hours"]

# North-star bars that no component here claims, because a Stage-3 scene of northstar/concept_scenes.py shows each one
# (RIMMANDRAKE_CLAIM_FLOWWORKS_FOUR_BARS_SELFTESTS_RED_ON_MAIN; the four bars he kept in 0.1.0, 82e59b2d76).
# bar -> (the scene's test-table row in design/concepts/FlowWorks/version/test_table.json, the test-table bar whose
# `decides` list holds that row). The scene's run decides the bar; selftest_extensions checks each entry against the test
# table and concept_scenes.py, and counts these bars as claimed only through that check.
SCENE_BARS = {
    "drained_hole_is_a_prison": ("sc_hole_prison", "drained_hole_is_a_prison"),
    "toss_flame_from_rim": ("sc_toss_flame", "toss_flame_from_rim"),
    "geyser_pit_is_a_hot_tub": ("sc_geyser_tub", "inv_geyser_tub"),
    "liquid_coating_washes_off": ("sc_coating_wash", "inv_liquid_coating"),
}

# core row -> the Mod Settings toggle it flips (both sides proven in the same row or its pair)
ROW_TOGGLES = {
    "S5_sticky_limitless": "stickyLimitlessEnabled", "S6_digToDepth_gate": "digToDepthEnabled",
    "E3_budget_exhaustion": "sourceBudgetEnabled", "E3n_budget_off_supplies": "sourceBudgetEnabled",
    "E5_sink_drains": "edgeSinksEnabled", "E5n_sinks_off": "edgeSinksEnabled", "E5_sinks_back_on": "edgeSinksEnabled",
    "E4_engine_off": "depthEngineEnabled", "E4_engine_on_scheduled": "depthEngineEnabled",
    "E6_rain_fills_unroofed": "rainFillsExcavationsEnabled", "E6n_rain_toggle_off": "rainFillsExcavationsEnabled",
    "P4b_ladder_raised_strands": "superdeepCapturesOwnFaction", "P5n_own_faction_carveout": "superdeepCapturesOwnFaction",
    "X7_tar_front_lags_water": "viscosityEnabled", "X7n_viscosity_off": "viscosityEnabled",
}
NOT_MEASURED = ("UNMEASURED", "UNBUILT", "UNCOVERED")


def _shows(rid):
    return ROW_SHOWS.get(rid) or HOSE_ROW_SHOWS.get(rid)


def _report_rows(t, rows, declare=()):
    """One component per row, same id. FAIL raises (-> FAIL + finding); UNMEASURED/UNBUILT/UNCOVERED record
    UNMEASURED with the status in the detail. The rows are already-measured, independent results, so a FAIL row
    does not blank the rows after it. Under the declaration probe (no game) `declare` lists the ids to declare,
    so toggle and bar coverage is answerable offline. (Same shape as GimmeSomeSlack/validation.py.)"""
    if not t._guard() and not rows:
        for rid in declare:
            with t.component(rid, toggle=ROW_TOGGLES.get(rid), shows=_shows(rid)):
                pass
        return
    for r in rows:
        st = r["status"]
        with t.component(r["id"], toggle=ROW_TOGGLES.get(r["id"]), shows=_shows(r["id"])):
            if t._guard() and st == "FAIL":
                raise ExpectationFailed("[%s] %s" % (r.get("cls"), str(r.get("detail"))[:600]))
        c = t.components[-1]
        c.evidence.append({"call": "row %s" % r["id"], "result": r})
        if c.verdict == "FAIL":
            t.upstream_failed = False        # this row only; it touched nothing
        elif c.verdict == "PASS":
            # P12 (hose port step 0): a SKIP row never certifies -- it is UNMEASURED, same as an unknown status.
            if st in NOT_MEASURED or st not in ("PASS", "FAIL"):
                c.verdict, c.detail = "UNMEASURED", "%s: %s" % (st, str(r.get("detail"))[:400])
            else:
                c.detail = str(r.get("detail"))[:400]


def _v2():
    import validation_v2 as V2  # noqa: E402 - northstar/ is on sys.path
    return V2


def offline_rows():
    """v2's offline tier as rows; a repeated check id would get a #n suffix (none repeats today: see OFFLINE_IDS)."""
    V2 = _v2()
    checks = V2.run_offline() + [V2.selftest_live_mock()]
    rows, seen = [], {}
    for c in checks:
        seen[c.cid] = seen.get(c.cid, 0) + 1
        rid = "v2_%s" % c.cid if seen[c.cid] == 1 else "v2_%s#%d" % (c.cid, seen[c.cid])
        rows.append({"id": rid, "status": "PASS" if c.ok else "FAIL", "cls": "" if c.ok else "MOD", "detail": c.detail})
    return rows


# exactly offline_rows()' ids, in order (northstar/selftest_extensions.py asserts it): the declaration probe declares these
OFFLINE_IDS = ["v2_O1", "v2_O2", "v2_O3", "v2_O4", "v2_O5", "v2_O7", "v2_O8", "v2_O10", "v2_O-NEG",   # O6/O9/O11: deleted with the notch kernel (a43f10c55d)
               "v2_O-LIVE-NEG"]


def latest_core_result(mod_hash):
    """Newest v2 result JSON made AT `mod_hash` (None if there is none): the only live evidence this suite trusts."""
    best = None
    for p in sorted(glob.glob(os.path.join(NS, "validation_v2_result_*.json"))):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("mode") == "live" and d.get("mod_hash") == mod_hash:
            best = (p, d)
    return best


def _reusable(pattern, certifiable=False):
    """(reuse module, (path, d) or None): the newest result matching `pattern` that modcheck.reuse may reuse at this
    runtime + test manifest and DLL (focused_testing_plan option B). Only consulted when no FRESH result exists; under
    MODCHECK_REUSE=0 it is not looked for. Never raises: a broken reuse lookup leaves the fresh contract as it was."""
    try:
        from modcheck import reuse as _ru  # noqa: E402
        if _ru.mode() == _ru.OFF:
            return _ru, None
        return _ru, _ru.newest(sorted(glob.glob(os.path.join(NS, pattern))), HERE, repo_dll_sha256(), certifiable)
    except Exception:  # noqa: BLE001 - reuse is advisory; the fresh path stands alone
        return None, None


def _mark_reuse(t, ru, hit, ids):
    """Tag the components `ids` with the freshness of reusable result `hit` (path, d); evidence names the file."""
    if ru is None or hit is None:
        return
    name, f = os.path.basename(hit[0]), ru.tag(os.path.basename(hit[0]))
    for c in t.components:
        if c.name in set(ids):
            c.freshness = f
            c.evidence.append({"call": "reuse", "result": {"file": name, "freshness": f}})


@suite.chain("core_offline", offline=True)
def core_offline(t):
    """v2 offline tier: defs, shipped settings, UNBUILT register, geometry, pulse oracle (+ selftest), scene
    predictions, schema lint, shared source, pit width, every offline check mutated red, and the --mock live tier
    green with every MockBridge fault turning its row red. 0 ticks."""
    rows = []
    with t.component("offline_tier_ran"):
        if t._guard():
            rows = offline_rows()
    if t.components and t.components[-1].verdict == "PASS":
        _report_rows(t, rows, declare=OFFLINE_IDS)


def core_rows_from(found):
    """Rows for every CORE_LIVE_IDS id, in order, from one v2 result (p, d): an id the run never emitted (an aborted run
    stops early) is UNMEASURED "not emitted by <file>", never silently absent; rows outside CORE_LIVE_IDS (the ABORT row)
    are kept after them."""
    p, d = found
    got = {r["id"]: r for r in d.get("rows") or []}
    why = "not emitted by %s%s" % (os.path.basename(p), " (run aborted: %s)" % str(d["aborted"])[:200] if d.get("aborted") else "")
    rows = [got[rid] if rid in got else {"id": rid, "status": "UNMEASURED", "cls": "HARNESS", "detail": why}
            for rid in CORE_LIVE_IDS]
    return rows + [r for rid, r in got.items() if rid not in set(CORE_LIVE_IDS)]


@suite.chain("core_live_rows")
def core_live_rows(t):
    """v2's live rows, read from the newest v2 result made at the current mod hash. 0 ticks."""
    rows, found, ru, hit = [], None, None, None
    if t._guard():
        from modcheck import status as _st  # noqa: E402
        found = latest_core_result(_st.mod_hash(HERE))
        if not found:
            ru, hit = _reusable("validation_v2_result_*.json")
        if found:
            rows = core_rows_from(found)
        elif hit is not None and ru.mode() == ru.REUSE:
            rows = core_rows_from(hit)
        else:
            rows = [{"id": rid, "status": "UNMEASURED", "cls": "HARNESS",
                     "detail": "no v2 live result at the current mod hash: run `python.exe "
                               "src/RimMandrake/FlowWorks/northstar/validation_v2.py --live` (the calm saved site), then "
                               "`modcheck record FlowWorks --result <json> --tier flowworks`"} for rid in CORE_LIVE_IDS]
    _report_rows(t, rows, declare=CORE_LIVE_IDS)
    if rows and not found:
        _mark_reuse(t, ru, hit, [r["id"] for r in rows])


# ============================================================================ the flexible hose (hose port, 2026-10-11)
# Moved from Gimme Some Slack's validation.py with the hose. Offline: FlowWorks/validation_hose_offline.py (HO5-HO8, the hose
# halves of GSS's O5/O6/O7). Live: the hose block rows (validation_hose.py H/M/P/RL/CR, validation_style_hose.py R, the nine
# hose matrix scenes MX_H0*), which only the hose live driver measures (northstar/proof_hose.py, hose port step 8). The newest
# certifiable proof_hose result at the current mod hash is read WHOLE: the HOSE_LIVE_IDS (the rows a bar shows) first, then
# every other row it holds, so a FAIL anywhere in the proof reaches modcheck (hose_rows_from); with no result each
# HOSE_LIVE_IDS row is UNMEASURED naming that driver (hose_live_rows below). Their north-star bars moved to FlowWorks.md.
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import validation_hose_offline as HOFF  # noqa: E402

HOSE_ROW_SHOWS = {
    "HO6_hose_fittings": ["hose_joiner_reads_brass_screwed_together"],
    "H2_hose_laid_as_hose_cord": ["hose_thicker_stiffer_than_cord"],
    "MX_H01_Flat_corner_L14": ["hose_thicker_stiffer_than_cord"],
    "H9_stiffness_setting": ["hose_thicker_stiffer_than_cord"],
    "MX_H00_Flat_straight_L6": ["hose_plump_when_flowing_flat_when_not"],
    "MX_H03_Plump_straight_L14": ["hose_plump_when_flowing_flat_when_not"],
    "H6_plump_within_transition": ["hose_plump_when_flowing_flat_when_not"],
    "H8_collapse_after_release": ["hose_plump_when_flowing_flat_when_not"],
    "MX_H04_Plump_corner_L24": ["hose_joiner_reads_brass_screwed_together"],
    "MX_H02_Flat_water_L24": ["never_hose_across_impassable"],
    "R3_laid_out_per_look": ["reel_laid_and_wound_look_differ", "reel_hose_leaves_brass_outlet_nozzle"],
    "R5_reeled_in_per_look": ["reel_laid_and_wound_look_differ"],
    "CR6_retract_stored": ["reel_laid_and_wound_look_differ"],
    "RL3_hose_onto_relay_B": ["relay_chain_reads_connected"],
    "RL4_relay_B_onward_to_C": ["relay_chain_reads_connected"],
    "RL8_chain_beyond_one_hose": ["relay_chain_reads_connected"],
    "RL9_overhead_drawn_over_hose": ["hose_drawn_under_overhead_span"],
    "R2_built_reels_stored_art": ["four_reel_looks_distinguishable"],
    "CR7_no_instant_gizmos_without_devmode": ["reel_offers_choose_style"],
}
# the real-flow bars (hose port step 6, measured by proof_hose.py's realflow block, FINAL §3.6)
HOSE_ROW_SHOWS.update({
    "NS_hose_plumps_only_from_powered_pump": ["hose_plumps_only_from_powered_pump"],
    "NS_hose_carries_real_units": ["hose_carries_real_units"],
    "NS_hose_tint_is_carried_liquid": ["hose_tint_is_carried_liquid"],
    "NS_hose_dropped_carries_nothing": ["hose_dropped_carries_nothing"],
    "NS_hose_port_removed_discovered": ["hose_follows_port_changes"],
    "NS_hose_port_removed_moves": ["hose_follows_port_changes"],
    "NS_hose_far_end_pump": ["hose_far_end_pump_reaches_reel_tank"],
    "NS_relay_chain_carries": ["relay_chain_carries_liquid"],
    "NS_pipe_and_hose_one_net": ["pipe_and_hose_one_net"],
    "NS_tank_does_not_bridge_pipe_runs": ["never_tank_bridges_pipe_runs"],
    "NS_external_pipe_is_visual_only": ["never_external_pipe_carries"],
    "NS_tank_feeds_hose": ["tank_feeds_hose_without_pump"],
})
HOSE_LIVE_IDS = [r for r in HOSE_ROW_SHOWS if r not in HOFF.OFFLINE_IDS]


def _posix_path(p):
    """Windows/UNC path -> the WSL path (same rule as modcheck/runner._wsl_path; a POSIX path passes through)."""
    import re
    u = re.match(r"^[\\/]{2}wsl(?:\.localhost|\$)[\\/][^\\/]+[\\/](.*)$", p)
    if u:
        return "/" + u.group(1).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p


def _posix_python(args):
    """argv that runs a POSIX python3 script. `modcheck run` lives under Windows python.exe (the bridge side), which
    has no numpy and no fcntl and cannot find the SelfTest's dotnet by its /mnt path: the 2026-10-24 GREEN-MIN run
    lost the hose offline rows (ModuleNotFoundError numpy) and every SelfTest-backed chain (dotnet.exe not found)
    to that. Under nt the script is shelled through `wsl.exe python3` with its paths translated."""
    if os.name == "nt":
        return ["wsl.exe", "python3"] + [_posix_path(a) for a in args]
    return ["python3"] + list(args)


def _hose_offline_rows():
    """HOFF.run_offline() rows, run in-process on POSIX and through WSL python3 under Windows (it needs numpy)."""
    import io
    import contextlib
    if os.name != "nt":
        with contextlib.redirect_stdout(io.StringIO()):
            return HOFF.run_offline()
    import subprocess
    code = ("import sys,json,io,contextlib; sys.path.insert(0, %r); import validation_hose_offline as H\n"
            "with contextlib.redirect_stdout(io.StringIO()): rows = H.run_offline()\n"
            "print('HOFF_ROWS ' + json.dumps(rows, default=str))") % _posix_path(HERE)
    r = subprocess.run(["wsl.exe", "python3", "-c", code], capture_output=True, text=True, timeout=600)
    for ln in r.stdout.splitlines():
        if ln.startswith("HOFF_ROWS "):
            return json.loads(ln[len("HOFF_ROWS "):])
    raise RuntimeError("hose offline rows did not run under WSL python3 (rc=%s): %s"
                       % (r.returncode, (r.stderr or r.stdout)[-300:]))


@suite.chain("hose_offline")
def hose_offline(t):
    """The hose's offline art/source rows (HO5-HO8). 0 ticks."""
    rows = []
    with t.component("hose_offline_ran"):
        if t._guard():
            rows = [dict(r, cls=r.get("class")) for r in _hose_offline_rows()]
    if t.components and t.components[-1].verdict == "PASS":
        _report_rows(t, rows, declare=HOFF.OFFLINE_IDS)


def latest_hose_result(mod_hash, dll_sha=None, ns=None):
    """Newest proof_hose result JSON made AT `mod_hash`, live and certifiable, whose game ran the repo's DLL
    (env.assembly_sha256 == `dll_sha`, stamped by proof_hose only when type_probe's mvidMatchesFile holds); None if
    there is none. A result without that identity is not read: a repo-hash match alone certified a rebuilt hose fix the
    game had never loaded (GPT 7.1, FW_PROOF_TOOLS_HARDEN_READ_GAPS; driver_rows_at's rule)."""
    best = None
    for p in sorted(glob.glob(os.path.join(ns or NS, "proof_hose_*.json"))):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("mode") == "live" and d.get("certifiable") and d.get("mod_hash") == mod_hash and dll_sha \
                and str((d.get("env") or {}).get("assembly_sha256") or "").lower() == dll_sha.lower():
            best = (p, d)
    return best


def hose_rows_from(found):
    """Rows for every HOSE_LIVE_IDS id, in order, then EVERY other row of the result: `certifiable` does not require the
    rows to PASS (proof_hose: live, not aborted, nothing raised), so reading only HOSE_LIVE_IDS hid a FAIL in the other
    rows (36 of 66 on 2026-10-11, MX_H05..MX_H08 among them) while the suite read green."""
    p, d = found
    got = {r["id"]: r for r in d.get("rows") or []}
    rows = [dict(got[rid], cls=got[rid].get("class")) if rid in got else
            {"id": rid, "status": "UNMEASURED", "cls": "HARNESS", "detail": "not emitted by %s" % os.path.basename(p)}
            for rid in HOSE_LIVE_IDS]
    return rows + [dict(r, cls=r.get("class")) for rid, r in got.items() if rid not in set(HOSE_LIVE_IDS)]


@suite.chain("hose_live_rows")
def hose_live_rows(t):
    """The hose block rows the hose live driver measures (northstar/proof_hose.py), read from its newest certifiable result
    made AT the current mod hash -- the same contract as core_live_rows; with none, each row is UNMEASURED and names the
    command, never PASS from a stale or missing result. 0 ticks."""
    rows, found, ru, hit = [], None, None, None
    if t._guard():
        from modcheck import status as _st  # noqa: E402
        found = latest_hose_result(_st.mod_hash(HERE), dll_sha=repo_dll_sha256())
        if not found:
            ru, hit = _reusable("proof_hose_*.json", certifiable=True)
        if found:
            rows = hose_rows_from(found)
        elif hit is not None and ru.mode() == ru.REUSE:
            rows = hose_rows_from(hit)
        else:
            rows = [{"id": rid, "status": "UNMEASURED", "cls": "HARNESS",
                     "detail": "no proof_hose result at the current mod hash: run `python.exe src/RimMandrake/FlowWorks/northstar/"
                               "proof_hose.py --live`, then `modcheck record FlowWorks --result <json>`"} for rid in HOSE_LIVE_IDS]
    _report_rows(t, rows, declare=HOSE_LIVE_IDS)
    if rows and not found:
        _mark_reuse(t, ru, hit, [r["id"] for r in rows])


# RIVER_TOGGLE_PROOFS_BUILD_ELEVEN_UNCLAIMED: offline switch-flip proofs for the Rivers toggles no live component claims.
# Each is one Case in the C# SelfTest (Source/SelfTest/RiverSwitchFlipChecks.cs, `RiverSwitchFlip_<toggle>`): the
# setting is flipped through its Verse-free RM_RiverMath gate, the outcome must change, and the production call site
# must pass the setting into that gate. Offline proof only -- what a live map decides (a flood spawning, a pawn
# routing, a bruise landing) is still owed to a live row.
RIVER_FLIP_TOGGLES = ["riverWorksEnabled", "scaleWithRiverSize", "floodSurgeEnabled", "countSeasonalFloods",
                      "countTorrentialRainFloods", "carryAnimals", "carryStrangers", "carryItems",
                      "crossingHazardsEnabled", "pathfinderAvoidsCurrents", "weirWhiteWater", "flotsamEnabled"]


def _selftest_parse(stdout):
    """{case: "ok"|"FAIL"} from the SelfTest's `ok    name` / `FAIL  name` lines."""
    cases = {}
    for ln in (stdout or "").splitlines():
        if ln.startswith("ok    ") or ln.startswith("FAIL  "):
            cases[ln[6:].strip()] = ln[:4].strip()
    return cases


def _selftest_why(text):
    """The reason a SelfTest run gave: its first exception/error line, then its tail. The tail alone (the sweep's
    rc=5 row) kept only the stack frames and lost the line that said what went wrong."""
    text = text or ""
    head = next((ln.strip() for ln in text.splitlines()
                 if "xception" in ln or "error" in ln.lower()), "")
    tail = text[-300:]
    return tail if not head or head in tail else "%s ... %s" % (head[:300], tail)


_SELFTEST_CASES = {}
_SELFTEST_STATE = {"built": False, "full": False}


def _selftest_cases(names=None):
    """Run the FlowWorks C# SelfTest; {case name: "ok"|"FAIL"}, or raise UNMEASURED when it could not run.
    `names` (SELFTEST_FILTER_BUILD_SERIAL_DLL): only those cases run (`--only`), so a targeted run of one chain no
    longer pays for all ~1000; None runs everything. Memoised per process (review 2026-10-17: the source cannot
    change within one suite run): a name already answered is not run again, and every call after the first that
    built passes `--no-build` (no re-stage, no rebuild). A failed run is not memoised, so each chain still reports
    its own UNMEASURED. A name the SelfTest does not have comes back missing, and its chain says so."""
    if names is not None:
        names = list(names)
    if _SELFTEST_STATE["full"] or (names is not None and all(n in _SELFTEST_CASES for n in names)):
        return dict(_SELFTEST_CASES)
    import subprocess
    run_options = {"capture_output": True, "text": True, "timeout": 1200}
    if os.name != "nt" and os.environ.get("RM_NATIVE_DOTNET"):
        import tempfile
        if "native_stage" not in _SELFTEST_STATE:
            _SELFTEST_STATE["native_stage"] = tempfile.TemporaryDirectory(prefix="flowworks-suite-")
        run_options["env"] = dict(os.environ, RM_FLOWWORKS_NATIVE_STAGE=_SELFTEST_STATE["native_stage"].name)
    runner = os.path.join(HERE, "selftest_flowworks_stock.py")
    args = [runner] + (["--no-build"] if _SELFTEST_STATE["built"] else [])
    if names is not None:
        args += ["--only", ",".join(n for n in names if n not in _SELFTEST_CASES)]
    print("[validation] running the FlowWorks C# SelfTest (offline, %s; the game idles meanwhile)"
          % ("all cases, minutes" if names is None else "%d case(s)" % len(names)), file=sys.stderr, flush=True)
    r = subprocess.run(_posix_python(args), **run_options)
    cases = _selftest_parse(r.stdout)
    if not cases and r.returncode not in (0, 1, 2, 3) and "--no-build" in args:
        # Sweep J20261026T004751Z-6e5292: one `dotnet run --no-build` crashed inside the dotnet CLI itself (rc=5,
        # RunCommand.Execute stack, no case output) between two calls that ran. That is the toolchain, not a verdict:
        # rebuild once and ask again before calling the chain UNMEASURED.
        print("[validation] the SelfTest run crashed (rc=%s) before any case ran; rebuilding once"
              % r.returncode, file=sys.stderr, flush=True)
        args = [a for a in args if a != "--no-build"]
        r = subprocess.run(_posix_python(args), **run_options)
        cases = _selftest_parse(r.stdout)
    nothing_selected = names is not None and r.returncode == 3 and "--only" in r.stdout   # Program.cs: none matched
    if not cases and not nothing_selected:
        raise ExpectationFailed("UNMEASURED: the FlowWorks SelfTest did not run (rc=%s): %s"
                                % (r.returncode, _selftest_why(r.stderr or r.stdout)))
    _SELFTEST_STATE["built"] = True
    _SELFTEST_STATE["full"] = _SELFTEST_STATE["full"] or names is None
    _SELFTEST_CASES.update(cases)
    return dict(_SELFTEST_CASES)


@suite.chain("rivers_switch_flips", offline=True)
def rivers_switch_flips(t):
    """Offline: each Rivers toggle flipped through its RM_RiverMath gate, plus its call site. 0 ticks, no bridge."""
    cases = {}
    with t.component("rivers_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(["RiverSwitchFlip_" + tg for tg in RIVER_FLIP_TOGGLES])
    for tg in RIVER_FLIP_TOGGLES:
        with t.component("flip_" + tg, toggle=tg):
            if t._guard():
                got = cases.get("RiverSwitchFlip_" + tg)
                if got != "ok":
                    raise ExpectationFailed("RiverSwitchFlip_%s: %s" % (tg, got or "case missing from the SelfTest output"))


# SLUICE_GATE_REWIRE_TURNS_LIKE_A_DOOR (owner 2026-10-16): a sluice or grate on a dug canal cell turns so its leaf spans
# between the banks, as a door spans between walls (RM_Patch_FlowDoorFacing on DoorUtility.DoorRotationAt). Offline proof
# of the verdict on small grids and the call site (Source/SelfTest/FlowDoorFacingChecks.cs). OWED live: a sluice and a grate
# placed in a N-S and an E-W canal (one superdeep), blueprint and finished door both drawn across the channel.
FLOW_DOOR_FACING_CASES = ["FlowDoorFacing_spans_between_the_banks", "FlowDoorFacing_superdeep_channel_is_not_a_wall",
                          "FlowDoorFacing_ends_bends_and_mouths", "FlowDoorFacing_gates_side_by_side_form_one_barrier",
                          "FlowDoorFacing_walls_still_win_and_dry_ground_is_vanilla",
                          "FlowDoorFacing_call_site_is_vanilla_door_rotation"]


@suite.chain("flow_door_facing")
def flow_door_facing(t):
    """Offline: sluices and grates turn across their canal (RM_FlowDoorFacingMath + call site). 0 ticks, no bridge."""
    cases = {}
    with t.component("flow_door_facing_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(FLOW_DOOR_FACING_CASES)
    for name in FLOW_DOOR_FACING_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    with t.component("flow_door_facing_live"):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- sluice and grate drawn across a N-S, an E-W and a "
                                    "superdeep canal, blueprint and finished door (SLUICE_GATE_REWIRE_TURNS_LIKE_A_DOOR)")


# still_water_one_surface_height (owner R9, 2026-10-17, OWNER.jsonl tsn 1792258162801304562): every square of a connected
# still body at one surface height within 1 cm, read from game state. Measuring script: northstar/level_surface_bar.py, which
# reads RM_NorthstarProofs.ProofLevelSurface (WATER_LEVEL_BUILD_DECILITRES_NOT_NOTCHES); UNMEASURED on a DLL without it.
@suite.chain("water_level_surface")
def water_level_surface(t):
    """Live state read: the worst surface gap inside any connected still body is under 1 cm (run on a settled site)."""
    with t.component("level_surface_within_1cm", shows=["still_water_one_surface_height"]):
        if t._guard():
            import level_surface_bar
            level_surface_bar.measure(t)


# PIT_LADDER_REDRAW_HUNG_ON_THE_WALL (owner 2026-10-16: "installed along a side of the pit, like a door to a room"): the
# ladder stands on the pit square hung on ONE wall (its rotation; auto-turned to the biggest drop), joins only that wall,
# and slid up holds everyone below. Offline proof of the wall verdict, the state->climb rule and the call sites
# (Source/SelfTest/LadderWallChecks.cs). OWED live: review map stations hold_ladder / hold_ladder_raised -- a ladder on each
# of N, S, W, E drawn against its wall; a colonist climbs out by a slid-down one and not by a slid-up one; a colonist in a
# corner square does not climb out over the wall the ladder does NOT hang on; per-wall art once installed.
LADDER_WALL_CASES = ["LadderWall_placed_rotation_stands_on_a_wall", "LadderWall_auto_turns_to_the_biggest_drop",
                     "LadderWall_no_wall_refused", "LadderWall_joins_only_the_wall_it_hangs_on",
                     "LadderWall_slid_up_holds_everyone_slid_down_is_the_prison_door", "LadderWall_call_sites"]


@suite.chain("ladder_hung_on_wall")
def ladder_hung_on_wall(t):
    """Offline: the pit ladder hangs on one wall (RM_LadderWallMath + call sites). 0 ticks, no bridge."""
    cases = {}
    with t.component("ladder_wall_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(LADDER_WALL_CASES)
    for name in LADDER_WALL_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    with t.component("ladder_wall_live"):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- ladders on N/S/E/W walls drawn against their wall, "
                                    "slid down climbed and slid up not, no climb over a wall it does not hang on "
                                    "(PIT_LADDER_REDRAW_HUNG_ON_THE_WALL; review map hold_ladder / hold_ladder_raised)")


# North-star bars that rest on rows an existing live driver ALREADY measures (K3, 2026-10-21): bar -> [(driver result row ids that
# must ALL be PASS at the current mod hash and deployed DLL, why those rows are the bar)]. Read by _bar_chain(rows=...) through
# driver_rows_at; no row at the current hash = UNMEASURED naming the driver, never PASS. Each id must exist in its driver (the
# selftest greps the driver source). Look halves of a bar stay the human review sheet's; the rest of the 21 former extension-only
# bars have NO measuring row in any driver yet (EXTENSION_ONLY_BARS says which).
DRIVER_BAR_ROWS = {
    "pawn_walks_under_deck": (("UND_floor_path_walks_under", "UND_both_arrive"), "suspension_bridge_proof.py",
                              "a colonist on a trench floor walks to the far side of an RM_SuspensionBridge deck (production under-path found, "
                              "position read from jawa/order_pawn)"),
    "geared_pawn_climbs_out": (("B4_access_gear_climbs_sheer_4m", "B4_access_no_gear_stays_in"), "live_session.py",
                               "a colonist wearing RM_ClimbingGear leaves a sheer 4 m pit, the gearless control stays in (depth read from game state)"),
    "jump_into_pit_lands_unhurt": (("B4_access_jump_pack_in_no_fall",), "live_session.py",
                                   "a jump-packed colonist lands in a pit with no fall hediff (the flyer/floater halves are the "
                                   "offline PitTravel cases)"),
    "limitless_body_marked": (("B2_readout_sea_never_dry", "B2_readout_drainable_not_endless"), "live_session.py",
                              "an edge-touching painted sea reads 'Endless', a dug square, canal and pond do not"),
    "trench_wall_cover_shown": (("TRENCH_square_on_hit_falls", "TRENCH_one_back_third"), "trench_cover_proof.py",
                                "the hit-chance report of a shot at a colonist in a 1 m trench falls by the trench block (HitReportFor "
                                "with the setting on vs off), square-on and one back from the lip"),
}


def _driver_bar_component(t, live_id, bar):
    """One component `live_id` claiming `bar`, verdict from the driver rows DRIVER_BAR_ROWS names (see above)."""
    ids, drv, what = DRIVER_BAR_ROWS[bar]
    got = None
    if t._guard():
        from modcheck import status as _st  # noqa: E402
        got = driver_rows_at(_st.mod_hash(HERE), dll_sha=repo_dll_sha256())
    ru, spare = None, {}
    if got is not None and any(i not in got for i in ids):
        ru, reu = driver_rows_reusable(exclude=got)
        spare = {i: reu[i] for i in ids if i in reu}
        if spare and ru.mode() == ru.REUSE:
            got = dict(got, **spare)
    with t.component(live_id, shows=[bar]):
        if t._guard():
            miss = [i for i in ids if i not in got]
            if miss:
                raise ExpectationFailed("UNMEASURED: live check owed -- no %s result at the current mod hash and deployed DLL carries %s: "
                                        "run `python.exe src/RimMandrake/FlowWorks/northstar/%s` (%s)" % (drv, ", ".join(miss), drv, what))
            bad = [(i, got[i]) for i in ids if got[i][0].get("status") == "FAIL"]
            if bad:
                raise ExpectationFailed("[%s] %s: %s" % (bad[0][1][0].get("class"), bad[0][1][1], str(bad[0][1][0].get("detail"))[:600]))
            unm = [(i, got[i]) for i in ids if got[i][0].get("status") != "PASS"]
            if unm:
                raise ExpectationFailed("UNMEASURED: %s %s [%s]: %s" % (unm[0][1][1], unm[0][1][0].get("status"), unm[0][1][0].get("class"),
                                                                         str(unm[0][1][0].get("detail"))[:400]))
    if got is not None:
        c = t.components[-1]
        for i in ids:
            if i in got:
                c.evidence.append({"call": "row %s (%s)" % (i, got[i][1]), "result": got[i][0]})
        if c.verdict == "PASS":
            c.detail = "; ".join("%s %s" % (got[i][1], i) for i in ids)[:380]
        if spare:
            c.freshness = ru.tag(sorted({v[1] for v in spare.values()})[-1])
            c.evidence.append({"call": "reuse", "result": {"files": sorted({v[1] for v in spare.values()}),
                                                           "freshness": c.freshness}})


def _bar_chain(t, ran_id, cases, live_id, bar, owed):
    """The 2026-10-20 bar-fix chains: the C# SelfTest cases that prove the mechanism offline, then ONE live component
    that claims the bar (shows=) and reports UNMEASURED naming the live check until a bridge session runs it (owed)."""
    got = {}
    with t.component(ran_id):
        if t._guard():
            got = _selftest_cases(cases)
    for name in cases:
        with t.component(name):
            if t._guard():
                if got.get(name) != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got.get(name) or "case missing from the SelfTest output"))
    t.upstream_failed = False   # the live row only names what is owed: an offline FAIL above must not blank it
    if bar in DRIVER_BAR_ROWS:  # a driver already measures this bar: read its rows (UNMEASURED until one ran at this hash)
        _driver_bar_component(t, live_id, bar)
        t.upstream_failed = False
        return
    with t.component(live_id, shows=[bar]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- " + owed)


# FLOWWORKS_ENDLESS_LABEL_WIRE_READOUT_PLAINLY (bar limitless_body_marked; he typed 2026-10-20: "it should simply say
# Endless, for simplicity"). Offline: the mark, the drainable readouts and the call site (Source/SelfTest/RewireChecks.cs).
ENDLESS_CASES = ["Readout_limitless_says_Endless", "Readout_two_numbers_and_the_limitless_mark"]


@suite.chain("limitless_endless")
def limitless_endless(t):
    """Offline: never-drying water reads "Endless", drainable water never does. 0 ticks, no bridge."""
    _bar_chain(t, "endless_selftest_ran", ENDLESS_CASES, "endless_live", "limitless_body_marked",
               "northstar/live_session.py block B2 (rows B2_readout_sea_never_dry + B2_readout_drainable_not_endless): "
               "an edge-touching painted sea reads 'Endless', the dug dry square, canal and pond beside it do not; plus a "
               "river square by mouseover (FLOWWORKS_ENDLESS_LABEL_WIRE_READOUT_PLAINLY)")


# FLOWWORKS_RAIL_LADDER_BUILD_LOWER_FROM_ABOVE (bar wall_ladder_rides_on_rails; he typed 2026-10-20: "It can be raised from
# either below or above. But it can only be lowered from above."). Offline: the rule and the gizmo / work giver / job call
# sites (Source/SelfTest/LadderWallChecks.cs). The rails ART half of the bar is the art ledger's, judged by eye.
LADDER_RAIL_CASES = ["LadderRails_raise_either_side_lower_only_from_above", "LadderRails_gizmo_job_and_ai_ask_the_rule"]


@suite.chain("ladder_rails_raise_lower")
def ladder_rails_raise_lower(t):
    """Offline: a wall ladder is raised from above or below, lowered only from above. 0 ticks, no bridge."""
    _bar_chain(t, "ladder_rails_selftest_ran", LADDER_RAIL_CASES, "ladder_rails_live", "wall_ladder_rides_on_rails",
               "a lowered wall ladder in a 3 m pit (RM_PromotionProofs.ProofLadder x,z,order_raise / order_lower / read): "
               "(1) ordered up with the only colonist in the pit -> he walks to the ladder square and it reads raised; "
               "(2) ordered down with him still in the pit -> no job, it stays raised (want=False ordered=True); "
               "(3) a second colonist on the rim -> walks to top= and it reads lowered; (4) ordered up from the rim -> "
               "raised; the rails drawn on each of N/S/E/W walls by eye (FLOWWORKS_RAIL_LADDER_BUILD_LOWER_FROM_ABOVE)")


# FLOWWORKS_PIT_TRAVEL_BUILD_FLY_JUMP_FLOAT (bar jump_into_pit_lands_unhurt; he typed 2026-10-20: "plus flying creatures can
# simply fly in/out, jumping creatures jump in or out, floating creatures float in/out"). Offline: the free-traveller rule,
# the fall rule and every trap / mask / reach / fall call site (Source/SelfTest/PitAccessChecks.cs). The jump-pack and skip
# halves were built by PIT_ACCESS_BUILD_LADDERS_CLIMBING_JUMPS (PitAccess_jumps_and_skips_land_safely). Flight is NEVER
# live-watched (owner 2026-09-25): the live row is a STATE read (RM_PromotionProofs.ProofPitTravel), the look waits for him.
PIT_TRAVEL_CASES = ["PitTravel_fly_jump_float_cross_freely_and_never_fall", "PitTravel_every_trap_mask_reach_and_fall_read_asks_it",
                    "PitAccess_jumps_and_skips_land_safely"]


@suite.chain("pit_travel_fly_jump_float")
def pit_travel_fly_jump_float(t):
    """Offline: jump packs, skips, flyers, jumpers and floaters arrive in a pit unhurt and are never held. 0 ticks."""
    _bar_chain(t, "pit_travel_selftest_ran", PIT_TRAVEL_CASES, "pit_travel_live", "jump_into_pit_lands_unhurt",
               "state reads only, no flight watched: a colonist jump-packed (extensions.py jump landing) and one skipped into "
               "a 3 m pit read health unchanged and descents +0; a MaxFlightTime animal and a race marked RM_PitTravelExtension "
               "(jumps / floats) placed on a pit floor read ProofPitTravel free=True held=False, and a thrown one "
               "(ProofForcedFlyer) takes no fall damage (FLOWWORKS_PIT_TRAVEL_BUILD_FLY_JUMP_FLOAT)")


# ICE_DIG_BUILD_CRUSHED_ICE_MELTS_DOWN (owner card 2026-10-25: "Cutting into packed snow or ice should give crushed ice. Acts
# like gravel on cold maps. Turns into water if warmed"; and "the blue ice blocks that could be cut from the nightside should
# also be able to go into the melter."). Offline: Source/SelfTest/GroundClassChecks.cs. Live rows: northstar/gravel_live.py.
ICE_DIG_CASES = ["IceDig_ice_and_packed_snow_cut_into_crushed_ice (ICE_DIG owner card 2026-10-25)",
                 "IceDig_blue_ice_blocks_go_into_the_melter (owner 2026-10-25)",
                 "IceMelt_one_pile_at_a_time_cools_the_room (ICE_MELT_TAME_STACK_FLOOD owner card 2026-10-25)"]


@suite.chain("ice_dig_crushed_ice")
def ice_dig_crushed_ice(t):
    """Offline: ice ground cuts to crushed ice, which fills like gravel and melts to the notch its cut removed
    (ICE_YIELD_DECIDE_ONE_CUT_FOUR_NOTCHES), a stack one pile at a time, cooling its room (ICE_MELT_TAME_STACK_FLOOD);
    blue ice melts at the melter."""
    _bar_chain(t, "ice_dig_selftest_ran", ICE_DIG_CASES, "ice_dig_live", "ice_cuts_to_crushed_ice_that_melts",
               "northstar/gravel_live.py rows GS_ice_cut_yields_crushed_ice + GS_crushed_ice_melts_to_water + "
               "GS_crushed_ice_stack_thaws_one_at_a_time; then a powered RM_IceMelter with a tank on its net melts a crushed "
               "ice (+10,000 dL) and 25 RM_BlueIce (+750 dL); and crushed ice melting in a roofed room cools it "
               "(ICE_DIG_BUILD_CRUSHED_ICE_MELTS_DOWN, ICE_YIELD_DECIDE_ONE_CUT_FOUR_NOTCHES, ICE_MELT_TAME_STACK_FLOOD)")


# DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK (owner card 2026-10-25: "Everyone pays and it's backbreaking work. Like real life. Digging
# a ditch or filling a ditch takes hours."). Offline: GroundClassChecks + RaiderTrenchChecks. Live: northstar/gravel_live.py.
DIG_FILL_CASES = ["DigFill_hours_of_shovel_work_labour_multiplier (DIG_FILL owner card 2026-10-25)",
                  "RaiderTrench_breach_fits_a_raid"]


@suite.chain("dig_fill_shovel_hours")
def dig_fill_shovel_hours(t):
    """Offline: dig and fill carry the labour multiplier (x4: 3 h a soil notch, 1.5 h to fill); raiders fetch fill and pay."""
    _bar_chain(t, "dig_fill_selftest_ran", DIG_FILL_CASES, "dig_fill_live", "digging_takes_hours",
               "northstar/gravel_live.py row GS_dig_labour_multiplier_scales_the_cut (x4 cut 3..5x the x1 cut); then a raid at "
               "a trench (raid_ladder_live.py) shows a raider carrying gravel or a chunk (RM_RaiderFetchFill) before filling "
               "(DIG_FILL_TUNE_HOURS_OF_SHOVEL_WORK)")


# FLOWWORKS_PUMP_PORTS_REBUILD_ONE_PER_SIDE (bar pump_hose_joins_at_side_port; he typed 2026-10-20: "No. a HOSE must connect
# at one of the four sides. A solid pipe must only be adjacent and is then drawn undernead to the center of the object as
# ruled previously."). Offline: the port rule, hose couplings gated, pipes unchanged (Source/SelfTest/PumpChecks.cs). The
# drawn port and coupling art is the look half, judged by eye.
PUMP_PORT_CASES = ["PumpPorts_hose_at_a_side_port", "PumpPorts_pipes_join_adjacent_hoses_at_ports",
                   "PipeStub_corner_adjacent_runs_under_to_centre", "PipeStub_tank_corner_joins_and_runs_under"]


@suite.chain("pump_ports_one_per_side")
def pump_ports_one_per_side(t):
    """Offline: a hose joins a pump only at one of its four side ports, one to a port; pipes join wherever adjacent. 0 ticks."""
    _bar_chain(t, "pump_ports_selftest_ran", PUMP_PORT_CASES, "pump_ports_live", "pump_hose_joins_at_side_port",
               "a powered RM_LiquidPump with a reel on its north port and a hose end laid at its east port (hose net probe reads "
               "both linked); a second reel at the north port and a hose end at a corner read uncoupled; a pipe at a corner "
               "and one on a side are both on its net and drawn under to its centre; one port drawn per side by eye "
               "(FLOWWORKS_PUMP_PORTS_REBUILD_ONE_PER_SIDE)")


# The rest of the 16 bars accepted at the 2026-10-20 sitting (commit 70f488619; SELFTEST_SWEEP_FIX_FOUR_REDS_REMAIN): each
# is claimed by ONE live component that reports UNMEASURED naming its live check, after the C# SelfTest cases that already
# prove its mechanism offline. Nothing here is a PASS: every bar below stays owed live work (EXTENSION_ONLY_BARS).
# Look bars ("reads as") are judged by eye on a staged frame; mechanism bars by a state read through the bridge.
WATER_LADDER_CASES = ["P14_one_ladder_maps_metres_to_def_for_every_rung"]


@suite.chain("water_ladder_silt")
def water_ladder_silt(t):
    """Offline: 0.5 m of water maps to RM_WaterThin (the silt rung), 1 m to WaterShallow. 0 ticks, no bridge."""
    _bar_chain(t, "water_ladder_selftest_ran", WATER_LADDER_CASES, "water_silt_live", "half_metre_water_reads_as_silt",
               "a dug channel filled to 0.5 m beside one filled to 1 m on a review map: the 0.5 m squares read grey-brown "
               "silt (terrain RM_WaterThin), the 1 m squares the first blue (WaterShallow), judged by eye "
               "(POND_DEPTH_BUILD_SHALLOWS_BEFORE_MUD)")


SWIM_CASES = ["Swim_pawn_dropped_in_deep_water", "Swim_swimmer_vs_nonswimmer_in_2m_8m_and_lake_water",
              "Swim_who_swims_by_race_gene_and_load", "Swim_wired_at_call_sites"]


@suite.chain("deep_water_swims")
def deep_water_swims(t):
    """Offline: a swimmer in water 2 m or deeper swims, a non-swimmer never enters it. 0 ticks, no bridge."""
    _bar_chain(t, "swim_selftest_ran", SWIM_CASES, "swim_live", "deep_water_pawn_swims",
               "a colonist ordered into a 3 m dug pool: drawn at the surface, head and shoulders above it, never on the floor "
               "nor standing on top of it, judged by eye on a staged frame; RM_Swim reads him swimming (DEEP_WATER_BUILD_SWIM_OR_SINK)")


def _trench_cover_selftest():
    """The trench-cover C# SelfTest (SelfTestTrench, net8.0); raise UNMEASURED when it could not run, FAIL when it failed."""
    import subprocess
    runner = os.path.join(HERE, "selftest_flowworks_trench_cover.py")
    r = subprocess.run(_posix_python([runner]), capture_output=True, text=True, timeout=1200)
    out = (r.stderr or "") + (r.stdout or "")
    if "UNMEASURED" in out and r.returncode != 0:
        raise ExpectationFailed("UNMEASURED: the trench-cover SelfTest did not run: %s" % out[-300:])
    if r.returncode != 0:
        raise ExpectationFailed("trench-cover SelfTest failed (rc=%s): %s" % (r.returncode, out[-300:]))


@suite.chain("trench_cover_and_raiders")
def trench_cover_and_raiders(t):
    """Offline: the trench-wall cover table (SelfTestTrench). No bridge."""
    with t.component("trench_cover_selftest_ran"):
        if t._guard():
            _trench_cover_selftest()
    t.upstream_failed = False
    # trench_cover_proof.py's square-on and one-back hit-report rows (DRIVER_BAR_ROWS); the chest-deep 1.5 m hole and the
    # breakdown's drawn text line are still the look half (human review sheet)
    _driver_bar_component(t, "trench_cover_live", "trench_wall_cover_shown")
    t.upstream_failed = False
    # the cage guard (RM_TrenchCover.IsCageFor, setting trenchAiAvoidsCages) has NO offline case yet: the live read is all of it
    with t.component("trench_cage_live", shows=["raiders_never_shelter_in_a_cage"]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- a raid on a map with a climbable trench and a sheer 4 m "
                                    "pocket beside it: every raider that takes cover in the dug ground stands on a square "
                                    "with a way out, none in the pocket; the TRENCH hit-report line reads cage=False for each "
                                    "(RM_TrenchCover.IsCageFor; TRENCH_COVER_BUILD_SANDBAGS_MADE_OF_DIRT Q5)")


PIT_GEAR_CASES = ["PitAccess_climbing_gear_climbs_every_step", "PitAccess_gear_is_slow_only_past_the_natural_limit",
                  "PitAccess_portable_ladder_reach", "PitAccess_defs_and_settings_shipped", "PitAccess_call_sites_wired"]


@suite.chain("pit_access_gear_ladders")
def pit_access_gear_ladders(t):
    """Offline: climbing gear climbs out of a sheer pit, a portable ladder reaches only so deep. 0 ticks, no bridge."""
    _bar_chain(t, "pit_access_selftest_ran", PIT_GEAR_CASES, "climb_out_live", "geared_pawn_climbs_out",
               "a colonist wearing RM_ClimbingGear dropped on the floor of a sheer 4 m pit with no ladder: BEFORE frame on the "
               "floor, AFTER frame on the ground beside it, position read from game state (PIT_ACCESS_BUILD_LADDERS_CLIMBING_JUMPS)")
    t.upstream_failed = False
    with t.component("portable_ladder_live", shows=["portable_ladder_leans_on_its_wall"]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- RM_LadderPortable set in a 2 m pit leans diagonally against "
                                    "the wall it serves and a colonist climbs out by it; one set against a wall too tall for it "
                                    "lies flat and gives no way out, judged by eye and read from game state")
    with t.component("climbing_gear_look", shows=["climbing_gear_reads_as_kit"]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: look owed -- RM_ClimbingGear on the ground and worn reads as one belt-or-"
                                    "backpack kit of ropes, small grappling hooks and climbing claws, judged by eye on a "
                                    "staged frame (art ledger)")


WALL_CLIMB_CASES = ["WallClimb_unroofed_on_both_sides_and_the_wall", "WallClimb_gear_required_raiders_by_setting",
                    "WallClimb_is_slow_x20", "WallClimb_routes_only_when_shorter", "WallClimb_wiring"]


@suite.chain("wall_scaling_gear")
def wall_scaling_gear(t):
    """Offline: a pawn with climbing gear scales an unroofed built wall, slowly; one without cannot. 0 ticks, no bridge."""
    _bar_chain(t, "wall_climb_selftest_ran", WALL_CLIMB_CASES, "wall_climb_live", "geared_pawn_scales_built_wall",
               "two colonists on one side of an unroofed doorless built wall, one wearing RM_ClimbingGear, both ordered to a "
               "cell on the far side: BEFORE/AFTER frames show the geared one across and the other not, read from game state "
               "(WALL_SCALING_BUILD_ROPE_OVER_RAMPARTS)")


SUSPENSION_CASES = ["Suspension_spans_supports_and_swing_order", "Suspension_deck_built_over_the_hole_floor",
                    "Underpass_band_step_clearance_and_sunken_height", "Underpass_wiring_masks_sites_not_tunnels",
                    "SpanBase_cover_is_the_trap_tier_of_the_base", "SpanBase_cover_read_is_decked_surface_no_underpass",
                    "Suspension_SteelHeavyAnchors_no_rope_table"]


@suite.chain("suspension_bridges_and_covers")
def suspension_bridges_and_covers(t):
    """Offline: a suspension deck hangs between end supports over a hole, pawns pass beneath, a cover is the trap tier."""
    _bar_chain(t, "suspension_selftest_ran", SUSPENSION_CASES, "under_deck_live", "pawn_walks_under_deck",
               "a colonist on the floor of a 2 m trench crossed by an RM_SuspensionBridge deck, ordered to the far side: "
               "BEFORE frame on one side of the deck, AFTER on the other, having walked beneath it, position read from game "
               "state (SUSPENSION_UNDERPASS_BUILD_MIND_YOUR_HEAD; UNDERPASS_REACH_VERIFY_WALK_UNDER_FOR_REAL)")
    t.upstream_failed = False
    with t.component("suspension_look", shows=["suspension_bridge_reads_hung"]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: look owed -- an RM_SuspensionBridge over a dug hole reads as a deck hung "
                                    "between anchors at its two ends, not a floor tile or the game's own bridge, judged by eye "
                                    "(SUSPENSION_ART_RESKIN_HE_SEES_FIRST)")
    with t.component("cover_vs_bridge_look", shows=["pit_cover_unlike_bridge"]):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: look owed -- a pit cover and a suspension bridge side by side: the cover "
                                    "passes for ground, the bridge reads as a built crossing, judged by eye")


@suite.chain("pipes_meet_centre")
def pipes_meet_centre(t):
    """Offline: a pipe or hose beside a tank or machine is drawn on beneath it to its centre. 0 ticks, no bridge."""
    _bar_chain(t, "pipe_centre_selftest_ran", ["PipeStub_1x1_runs_edge_to_centre",
                                               "PipeStub_multicell_enters_at_edge_then_turns_to_centre",
                                               "PipeStub_wiring_shipped"], "pipe_centre_live", "pipe_meets_building_centre",
               "a pipe and a hose each meeting a tank, a pump, a tap and a sprinkler: each drawn running on beneath it to its "
               "centre, seen through its see-through margins and hidden by its solid body, never stopping at its edge, "
               "judged by eye at play zoom (PIPE_ENDS_BUILD_MEET_IN_THE_MIDDLE)")


# FLOW_SOURCE_SINK_BUILD_TAPS_FOR_MAPMAKERS (owner 2026-10-16): dev-placed flow source and flow sink (Source/MapControls/).
# Offline proof of the rate math, a source and a sink driven through the production kernel with its ledger balanced every
# pulse, and the wiring incl. the mapControlsEnabled master switch gating the pulse (Source/SelfTest/MapControlChecks.cs).
# OWED live: place both on a dug channel (RM_MapControls.PlaceSource / PlaceSink via jawa/static_call), watch the level
# rise and fall, read the L0 ledger (flowSources= / flowSinks=) and see no conservation warning; save and reload.
MAP_CONTROL_CASES = ["MapControl_rate_to_levels", "MapControl_rate_clamps", "MapControl_blocked_source_never_banks",
                     "MapControl_pick_targets", "MapControl_source_and_sink_conserve_through_the_kernel",
                     # RIMMANDRAKE_WEIGH_TAP_BACKS_UP_AT_HALF_FULL_CHANNEL (owner card 2026-11-14 "Pour whatever fits")
                     "MapControl_source_pours_what_fits"]
# live: northstar/tap_fill_live.py (a 0.5 source and 0.25 sink on a 12-square row dug to 2; fills and conserves)
suite.toggles += [t for t in ["mapControlsEnabled"] if t not in suite.toggles]


@suite.chain("flow_map_controls")
def flow_map_controls(t):
    """Offline: flow source / sink math, kernel conservation and wiring (RM_MapControlMath + call sites). 0 ticks, no bridge."""
    cases = {}
    with t.component("map_controls_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(MAP_CONTROL_CASES + ["MapControl_wiring_and_master_switch"])   # it reads that case too: ask for it (sweep 2026-10-26)
    for name in MAP_CONTROL_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    with t.component("MapControl_wiring_and_master_switch", toggle="mapControlsEnabled"):
        if t._guard():
            got = cases.get("MapControl_wiring_and_master_switch")
            if got != "ok":
                raise ExpectationFailed("MapControl_wiring_and_master_switch: %s" % (got or "case missing from the SelfTest output"))
    with t.component("flow_map_controls_live"):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- a flow source and sink on a dug channel move liquid, "
                                    "the L0 ledger shows them and no conservation warning fires; survives save/reload "
                                    "(FLOW_SOURCE_SINK_BUILD_TAPS_FOR_MAPMAKERS)")


# FLOW_CONTROLS_BUILD_EIGHT_QUIET_PEBBLES (owner card 2026-10-16): six further dev-placed map controls (Source/MapControls/), all
# small stones: flow meter, level holder, timer switch, map-edge setter, current painter, liquid thermostat. Offline: their
# math (setpoint, schedule, edge rules, thermostat energy), a level holder driven through the production kernel with the
# ledger balanced every pulse, and the wiring into IsSinkCell / the kernel gate / body classification / liquid heat /
# river current, all behind mapControlsEnabled (Source/SelfTest/MapControlChecks.cs).
# OWED live (RM_MapControls static_calls): PlaceMeter/ReadMeter on a dug channel; PlaceLevelHolder holds a channel and a
# limited pond at 50%; PlaceTimer + PulseTimer flips a source and holds a sluice open; PlaceEdgeSetter "ssss" makes an
# edge-touching lake LIMITED and "dddd" drains a dug edge band with edge sinks off (EdgeSinkReport); PlacePainter on a
# hand-dug water channel carries a pawn (CurrentAt); PlaceThermostat + HeatNow moves a roofed room's temperature.
MAP_CONTROL_SIX_CASES = ["MapControl_level_holder_need", "MapControl_level_holder_conserves_through_the_kernel",
                         "MapControl_timer_schedule", "MapControl_edge_rules", "MapControl_thermostat_energy"]


@suite.chain("flow_map_controls_six")
def flow_map_controls_six(t):
    """Offline: meter, level holder, timer, map-edge setter, current painter, thermostat (math, kernel conservation, wiring)."""
    cases = {}
    with t.component("map_controls_six_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(MAP_CONTROL_SIX_CASES + ["MapControl_six_wiring"])   # it reads that case too: ask for it (sweep 2026-10-26)
    for name in MAP_CONTROL_SIX_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    with t.component("MapControl_six_wiring", toggle="mapControlsEnabled"):
        if t._guard():
            got = cases.get("MapControl_six_wiring")
            if got != "ok":
                raise ExpectationFailed("MapControl_six_wiring: %s" % (got or "case missing from the SelfTest output"))
    for ctl in ["flow_meter", "level_holder", "timer_switch", "map_edge_setter", "current_painter", "liquid_thermostat"]:
        with t.component(ctl + "_live"):
            if t._guard():
                raise ExpectationFailed("UNMEASURED: live check owed -- %s placed by RM_MapControls static_call does its job, "
                                        "the L0 ledger shows no conservation warning, survives save/reload "
                                        "(FLOW_CONTROLS_BUILD_EIGHT_QUIET_PEBBLES)" % ctl)


# Hose port review S2/S3 (2026-10-11), liquid networks L4: the tank-jobs switch tankModesEnabled (default on; was tanksFeedHoses). One C#
# SelfTest case flips it through RM_LiquidNetKernel.SettlePlan (jobs vs all-Store) and reads the production call site
# (Source/SelfTest/HoseSwitchFlipChecks.cs, `HoseSwitchFlip_<toggle>`). Offline proof only -- a tank actually draining
# between tanks with jobs on a live map is still owed to a live row (proof_hose).
HOSE_FLIP_TOGGLES = ["tankModesEnabled", "freeEndRolesEnabled", "hoseHoldsLiquid", "liquidTheftEnabled"]   # liquidTheftEnabled lives in RM_MachinerySettings   # liquid networks L4: tanksFeedHoses became tank jobs (rev 2 §3.11)
suite.toggles += [t for t in HOSE_FLIP_TOGGLES if t not in suite.toggles]


@suite.chain("hose_switch_flips")
def hose_switch_flips(t):
    """Offline: each claimed hose toggle flipped through its RM_LiquidNetKernel gate, plus its call site. 0 ticks, no bridge."""
    cases = {}
    with t.component("hose_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(["HoseSwitchFlip_" + tg for tg in HOSE_FLIP_TOGGLES]
                                    + ["HoseTankFeed_refused_add_puts_back"])   # read below: ask for it (sweep 2026-10-26)
    for tg in HOSE_FLIP_TOGGLES:
        with t.component("flip_" + tg, toggle=tg):
            if t._guard():
                got = cases.get("HoseSwitchFlip_" + tg)
                if got != "ok":
                    raise ExpectationFailed("HoseSwitchFlip_%s: %s" % (tg, got or "case missing from the SelfTest output"))
    with t.component("tank_feed_refused_add_puts_back"):
        if t._guard():
            got = cases.get("HoseTankFeed_refused_add_puts_back")
            if got != "ok":
                raise ExpectationFailed("HoseTankFeed_refused_add_puts_back: %s" % (got or "case missing from the SelfTest output"))


# RIGID_PIPE_BUILD_WIRE_STYLE_PICKER + FLOWWORKS_TABS_RECONCILE_PIPES_WITH_PIPES (owner rulings 2026-10-11 #1, #4, #6, #8):
# the rigid pipe's four looks through the shared style picker, the build-menu placement, and "pitch stays pitch". Offline
# halves only (Source/SelfTest/PipeStyleChecks.cs); the menu, the look surviving blueprint -> frame -> save and the atlas
# joining up on a map are owed to a live row.
PIPE_LOOK_CASES = ["PipeStyles_looks_are_the_wires_looks", "PipeStyles_resolve_rule", "PipeStyles_shipped_style_defs",
                   "PipeStyles_pipe_is_styleable", "BuildMenu_pipes_and_tanks_in_the_pipe_networks_tab",
                   "Pitch_never_solidifies_in_bulk",
                   # TANK_LOOKS_WIRE_FOUR_STYLE_SWITCH (owner 2026-10-16): the four tanks' looks and their Choose style gizmo
                   "TankStyles_four_looks_per_tank", "TankStyles_choose_style_gizmo"]


@suite.chain("pipe_looks")
def pipe_looks(t):
    """Offline: rigid pipe looks, build-menu placement, no bulk solidification. 0 ticks, no bridge."""
    cases = {}
    with t.component("selftest_cases"):
        if t._guard():
            cases = _selftest_cases(PIPE_LOOK_CASES)
            bad = {c: cases.get(c) for c in PIPE_LOOK_CASES if cases.get(c) != "ok"}
            if bad:
                raise ExpectationFailed("pipe look cases not ok: %s" % bad)
    with t.component("owned_art_installed"):
        if t._guard():
            looks = ("Scrapper", "Industrial", "Modern", "Futuristic")
            want = [os.path.join(HERE, "Textures", "RimMandrake", "FlowWorks", "Pipe", l, n + ".png")
                    for l in looks for n in ("UniversalPipe_Atlas", "UniversalPipe_MenuIcon")]
            missing = [w for w in want if not os.path.isfile(w)]
            if missing:
                raise ExpectationFailed("pipe art missing: %s" % missing)
    with t.component("tank_art_installed"):
        if t._guard():
            want = [os.path.join(HERE, "Textures", "RimMandrake", "FlowWorks", "Tank", l, d + ".png")
                    for l in ("Scrapper", "Industrial", "Modern", "Futuristic")
                    for d in ("RM_LiquidTank", "RM_LiquidTankTall", "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall")]
            missing = [w for w in want if not os.path.isfile(w)]
            if missing:
                raise ExpectationFailed("tank art missing: %s" % missing)
    with t.component("tank_choose_style_live"):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- select a built tank, Choose style -> Modern: the art "
                                    "changes in place, survives save/reload; multi-select restyles every selected tank "
                                    "(TANK_LOOKS_WIRE_FOUR_STYLE_SWITCH; review map station tank_styles)")


# LIQUID_CONTAINERS_REDRAW_NO_MANA_POTIONS (owner 2026-10-16: "They too should have the four styles of art."; sheet approved
# 100%; by card: material colour on the TRIM only, body keeps its painted style, liquid in the masked window). Offline: the
# style rules, the shipped style defs / ItemBases / Dubs Bad Hygiene bottles / generated filled defs, and the call sites
# (Source/SelfTest/ContainerStyleChecks.cs); the 24 installed PNGs (12 sprites + 12 masks). OWED live: review map station
# containers_styles -- each look drawn, the window in the liquid's colour, the trim in steel, the body untinted; a bill's
# Style button -> Modern makes Modern bottles; fill/drink/wash keeps the look; two looks never merge on one cell.
CONTAINER_STYLE_CASES = ["ContainerStyle_looks_and_names", "ContainerStyle_tech_default",
                         "ContainerStyle_stacks_keep_looks_apart", "ContainerStyle_window_colours",
                         "ContainerStyle_shipped_style_defs", "ContainerStyle_item_bases_wired",
                         "ContainerStyle_dbh_bottles_masked", "ContainerStyle_call_sites"]


@suite.chain("container_styles")
def container_styles(t):
    """Offline: bottles, buckets and barrels in the four looks (RM_ContainerStyleMath, shipped XML, call sites). 0 ticks."""
    cases = {}
    with t.component("container_style_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(CONTAINER_STYLE_CASES)
    for name in CONTAINER_STYLE_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    with t.component("container_art_installed"):
        if t._guard():
            want = [os.path.join(HERE, "Textures", "Things", "Item", "Resource", "FlowWorks", look, "RM_%s%s.png" % (size, m))
                    for look in ("Scrapper", "Industrial", "Modern", "Futuristic")
                    for size in ("Bottle", "Bucket", "Barrel") for m in ("", "_m")]
            missing = [os.path.relpath(w, HERE) for w in want if not os.path.isfile(w)]
            if missing:
                raise ExpectationFailed("container art missing (%d of 24): %s" % (len(missing), missing[:6]))
    with t.component("container_styles_live"):
        if t._guard():
            raise ExpectationFailed("UNMEASURED: live check owed -- review map station containers_styles: each look drawn, "
                                    "window = liquid colour, trim = steel, body untinted; bill Style button -> Modern makes "
                                    "Modern bottles; fill/drink/wash keeps the look; two looks never merge on one cell "
                                    "(LIQUID_CONTAINERS_REDRAW_NO_MANA_POTIONS)")


# The two standalone live drivers written on the 2026-10-17 review walk (northstar/thirst_live.py, northstar/sprinkler_live.py)
# each run a SUBSET of rows (--only) and write {script, mode, mod, mod_hash, env.running, env.assembly_sha256, rows}
# (northstar/driver_stamp.py) to northstar/<script>_result_<stamp>.json (their default out; a result written elsewhere is not
# read). A result counts only if its mod_hash is the repo's now AND the game ran the repo's DLL (a run before the deploy of a
# fix must not certify it). The THIRST_LIVE / SPRINKLER_LIVE rows below read
# them: across every result made AT the current mod hash, the newest row per id wins (a later FAIL overrides an earlier PASS);
# a row no such result carries is UNMEASURED naming the driver. T21 / T22 are thirst rows the sprinkler driver measures, so
# both chains read one pool. Same contract as core_live_rows: never PASS from a stale or missing result.
DRIVER_RESULTS = ("thirst_live_result_*.json", "sprinkler_live_result_*.json", "drawbridge_result_*.json", "lines_result_*.json",
                  "suspension_bridge_result_*.json", "trench_cover_proof_result_*.json", "live_session_result_*.json",
                  "mission_fixture_result_*.json", "sheet_overflow_result_*.json",
                  "droid_dig_result_*.json", "pit_exposure_result_*.json", "pit_floor_ladder_result_*.json",
                  "pit_floor_ground_result_*.json")
DRIVER_OF = {"T21_drinking_reserve": "sprinkler_live.py", "T22_no_brine_spray": "sprinkler_live.py"}


def driver_emits(driver):
    """-> the row ids northstar/<driver> can ever write, read from its PLAN ((--only key, (row ids...), ...) tuples, parsed
    with ast, never imported), or None when it declares no PLAN (then every row named on it is taken as its).
    HARNESS_REPAIR_CAUSE_5F134E3C: sprinkler_live.py never drives sprinkler.liquid_key or the two VFE rows ("Not driven
    here"), yet the missing result was blamed on it; testq read that as driver_undelivered and held the sprinklers chain
    behind a repair no rerun of the driver could ever pass."""
    import ast
    try:
        with open(os.path.join(HERE, "northstar", driver), encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(n, ast.Name) and n.id == "PLAN" for n in node.targets):
            try:
                return {rid for entry in ast.literal_eval(node.value) for rid in entry[1]}
            except (ValueError, TypeError, IndexError):
                return None
    return None


def repo_dll_sha256():
    """sha256 of the committed FlowWorks assembly (None if unreadable)."""
    import hashlib
    try:
        with open(os.path.join(HERE, "Assemblies", "RimMandrakeFlowWorks.dll"), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def driver_rows_at(mod_hash, ns=None, dll_sha=None):
    """{row id: (row, result file basename)} from every live driver result made at `mod_hash` whose game ran the repo's
    DLL (env.assembly_sha256 == `dll_sha`; a result without it is not read), newest per id. Pure but for the reads."""
    found = []
    for g in DRIVER_RESULTS:
        for p in glob.glob(os.path.join(ns or NS, g)):
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            if d.get("mode") == "live" and mod_hash and d.get("mod_hash") == mod_hash and dll_sha \
                    and str((d.get("env") or {}).get("assembly_sha256") or "").lower() == dll_sha.lower():
                found.append((str(d.get("started") or ""), os.path.basename(p), d))
    found.sort(key=lambda x: (x[0], x[1]))
    got = {}
    for _, name, d in found:
        for r in d.get("rows") or []:
            if r.get("id"):
                got[r["id"]] = (r, name)
    return got


def driver_rows_reusable(exclude=(), ns=None, dll_sha=None):
    """(reuse module, {row id: (row, basename)}) from the driver results modcheck.reuse may reuse (manifest + DLL, see
    modcheck/reuse.py), ids in `exclude` (the fresh rows) left out; ({}) under MODCHECK_REUSE=0. Never raises."""
    try:
        from modcheck import reuse as _ru  # noqa: E402
        if _ru.mode() == _ru.OFF:
            return _ru, {}
        return _ru, _ru.rows(DRIVER_RESULTS, ns or NS, HERE, dll_sha if dll_sha is not None else repo_dll_sha256(), exclude)
    except Exception:  # noqa: BLE001 - reuse is advisory; the fresh path stands alone
        return None, {}


def _raid_paused_text(r):
    det = r.get("detail")
    txt = det.get("why") if isinstance(det, dict) and det.get("why") else str(det or "")
    return str(txt)[:400]


def _driver_live_report(t, spec, default_driver, item):
    """One component per (id, toggle, bar) of `spec`, its verdict read from driver_rows_at (see above). Each row is an
    independent result, so a FAIL or UNMEASURED row does not blank the rows after it."""
    got = None
    if t._guard():
        from modcheck import status as _st  # noqa: E402
        got = driver_rows_at(_st.mod_hash(HERE), dll_sha=repo_dll_sha256())
    ru, reu = driver_rows_reusable(exclude=got) if got is not None and any(r not in got for r, _, _ in spec) else (None, {})
    for rid, toggle, bar in spec:
        found = got.get(rid) if got is not None else None
        spare = reu.get(rid) if found is None else None
        if spare is not None and ru.mode() == ru.REUSE:
            found = spare
        drv = DRIVER_OF.get(rid, default_driver)
        emits = driver_emits(drv)
        with t.component(rid, toggle=toggle):
            if t._guard():
                if found is None and emits is not None and rid not in emits:
                    # a real GAP: no driver writes this row, so no rerun can measure it (never "no <driver> result")
                    raise ExpectationFailed("UNMEASURED: live check owed (%s) -- no driver drives this row (%s's PLAN does "
                                            "not emit it): a look or a new driver step is owed; bar: %s" % (item, drv, bar))
                if found is None:
                    raise ExpectationFailed("UNMEASURED: live check owed (%s) -- no %s result at the current mod hash carries "
                                            "this row: run `python.exe src/RimMandrake/FlowWorks/northstar/%s --only ...` on "
                                            "the calm site; bar: %s" % (item, drv, drv, bar))
                r, name = found
                st = r.get("status")
                if st == "FAIL":
                    raise ExpectationFailed("[%s] %s: %s" % (r.get("class"), name, str(r.get("detail"))[:600]))
                if st == "NOT_RUN" and RAID_PAUSED in _raid_paused_text(r):
                    raise RuntimeError("%s: %s" % (name, _raid_paused_text(r)))
                if st != "PASS":
                    raise ExpectationFailed("UNMEASURED: %s %s [%s]: %s" % (name, st, r.get("class"), str(r.get("detail"))[:400]))
        if got is not None:
            c = t.components[-1]
            if found is not None:
                c.evidence.append({"call": "row %s (%s)" % (rid, found[1]), "result": found[0]})
                if c.verdict == "PASS":
                    c.detail = "%s: %s" % (found[1], str(found[0].get("detail"))[:380])
            if spare is not None:
                c.freshness = ru.tag(spare[1])
                c.evidence.append({"call": "reuse", "result": {"file": spare[1], "freshness": c.freshness}})
            t.upstream_failed = False        # this row only; it touched nothing
            t.upstream_reason = ""


# THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY (design/RimMandrake/thirst_bottles_design_2026-10-16.md §9; OQ-1..OQ-5 ruled by the
# owner by card 2026-10-16). The design's T-rows: the offline halves run here off the C# SelfTest (Source/SelfTest/
# ThirstChecks.cs: the production RM_ThirstMath, the shipped XML, the Dubs cut, the Harmony target and call sites); every
# live row is written and reports UNMEASURED with its call and pass bar until a bridge session runs it (owed).
# THIRST_DUBS_EXCISE_WARN_NOT_BRIDGE (owner 2026-10-31): Dubs thirst interop is cut; no row loads Dubs.
THIRST_OFFLINE = [("T0_dubs_cut", "Thirst_dubs_cut_incompatible"), ("T3o_fall_rate", "Thirst_fall_rate_ruled"),
                  ("T3h_heat_cap", "Thirst_heat_cap_ruled"), ("T4o_bottle_and_quality", "Thirst_bottle_and_quality"),
                  ("T6o_dehydration", "Thirst_dehydration_ruled"), ("T8_coloured_bottles_without_dbh", "Thirst_bottles_generated"),
                  ("Td_defs_shipped", "Thirst_defs_shipped"),
                  ("Th_harmony_target", "Thirst_harmony_target_and_call_sites"),
                  # THIRST_RULES_BUILD_SALT_OFF_THE_MENU (04-merged.md §8): the use-class gate and the auto-fill fix
                  ("Tu_use_class_gate", "Thirst_use_class_gate_ruled"),
                  ("Ta_autofill_potable_only", "Thirst_autofill_potable_only_in_source"),
                  ("Ts_slime_last_resort", "Thirst_slime_last_resort_ruled"),
                  ("Tb_salt_break", "Thirst_salt_break_ruled"),
                  ("Tk_awkward_access", "Thirst_awkward_access_ruled"),
                  ("Tr_reserve_orders_sprinklers", "Thirst_reserve_orders_sprinklers_ruled"),
                  ("Tq_q12_defaults", "Thirst_q12_defaults_ruled"),
                  ("Tt_bottle_stock_batches", "Thirst_bottle_stock_batches_ruled")]
THIRST_LIVE = [
    ("T1_provider_line", None, "Player.log grep 'thirst provider:' + parsed ModsConfig on the walk list "
     "(no Dubs): the line reads Own"),
    ("T2_one_thirst_need", "thirstEnabled", "bridge pawn needs read on every free colonist: count(RM_Thirst) == 1, "
     "no DBHThirst (== 0 with thirstEnabled off)"),
    # toggle None (review 7.10): thirst_live.py's T3 sets thirstHeatScaling OFF to measure the baseline drop, so its PASS
    # says nothing about heat scaling ON; crediting it to that switch certified a feature no row measures
    ("T3_need_falls", None, "read RM_Thirst, advance 0.25 day at 20 C: drop 0.2 +/- 0.03 x thirstRateMultiplier"),
    ("T4_bottle_satisfies", None, "set need 0.2, give RM_Bottle_FreshWater, order Ingest: level rises >= 0.45; "
     "a dirty bottle appears"),
    ("T5_salt_water_quality", "waterQualityEffects", "ORDERED drink of RM_Bottle_SaltWater x4 on test pawns: hydrate x0.7; "
     "RM_SaltPoisoning +0.25 each and RM_Thought_SaltRelief (no FoodPoisoning since THIRST_RULES_BUILD_SALT_OFF_THE_MENU)"),
    ("T6_dehydration_readable", None, "need held at 0, advance 1 day: RM_Dehydration 0.30 +/- 0.03 on the health tab"),
    ("T7_no_dbh_clean_log", None, "Player.log first exception since load names none of DubsBadHygiene, RM_Thirst, RM_Bottle_"),
    ("T9_animals_drink", "animalsGetThirst", "RM_Thirst on a wild and a tame animal (Own); advance until < 0.3 beside fresh "
     "water: each reaches RM_DrinkFromTerrain, level rises, no bottle touched"),
    ("T10_terrain_drink", "drinkFromTerrain", "colonist at 0.2, no bottles, pond 10 cells away: RM_DrinkFromTerrain job, "
     "+0.5 after ~300 ticks; with drinkFromTerrain off: no job"),
    # THIRST_RULES_BUILD_SALT_OFF_THE_MENU. Informative false theory if T11 fails: "the fill giver ignored the rule" when
    # the empty container was FORCED by a float-menu order (forced fills take any liquid, by ruling).
    ("T11_autofill_skips_salt", None, "empty RM_BottleEmpty x3 beside salt water, fresh pond 20 cells away, colonist on "
     "hauling: every RM_FillBottleJob targets a fresh-water cell; no RM_Bottle_SaltWater is made"),
    ("T12_no_routine_salt", None, "colonist at 0.2 standing on a salt shore, no potable water anywhere: no drink job "
     "for 2000 ticks (need falls); a fresh bottle dropped 30 cells away is then fetched"),
    ("T13_desperate_toxic_last", "lastResortDrinking", "colonist at 0.05 beside toxic water only: no job; set 0: "
     "RM_DrinkFromTerrain on toxic water and ToxicBuildup rises; with a fresh bottle on the map: the bottle wins"),
    ("T15_slime_effects", "waterQualityEffects", "four colonists at need 0, each beside one slime colour only: each drinks "
     "(RM_DrinkFromTerrain), gains RM_Thought_DrankSlime and RM_SlimePurge; red adds RM_ContagionTouched 1.0, green "
     "RM_Slimification >= 0.3, white RM_SporeFlesh, yellow RM_SlimeNausea; a fifth at 0.05 does not drink"),
    ("T16_living_slime", "lastResortDrinking", "Gelatinous Slime map, colonist at 0 beside RM_Slime_Liquid only: drinks it, "
     "RM_Slimification rises; with lastResortDrinking off: no job"),
    ("T17_salt_break", "saltBreakEnabled", "colonist at 0.05, mood forced below the Major threshold, only salt water in reach: "
     "dev 'Mental break' list offers RM_Break_DrinkBrine; started: drinks salt until >= 0.9, RM_Thought_SaltRelief, "
     "RM_SaltPoisoning 0.25 per drink, state ends; offered again only after the poisoning is gone; with a fresh bottle on "
     "the map it is not offered. Informative false theory if it never fires: 'the worker is wrong' when mood was above the "
     "Major threshold (the mood half is vanilla's)"),
    ("T19_awkward_access", "roughDrinkPenalty", "home map: colonist drinks a bottle and a tank: no RM_Thought_DrankRough; "
     "only a filled RM_Bucket_FreshWater in reach: RM_DrinkFromContainer, -3 thought, the bucket reads 'Partly drunk: 1.5 L' "
     "and no longer stacks; an Ascetic and a tribal pawn drinking the same: no thought; a pond: no thought"),
    ("T20_bucket_drunk_dry", None, "a 15 L bucket drunk 10 times becomes RM_BucketDirty (or Empty with the dirty stage off); "
     "emptying a part-drunk bucket into a tank adds only what is left"),
    ("T21_drinking_reserve", None, "net: one fresh tank at 300 L, a sprinkler over crops, reserve 200 L: the "
     "head sprays until 200 L, then reads Dry; a colonist still drinks at the tank; a salt tank on a still drains to 0"),
    ("T22_no_brine_spray", None, "a sprinkler net holding only brine: head reads 'No liquid'; brine + a little fresh: sprays fresh"),
    ("T23_fill_tank_is_the_order", None, "a Fill-mode tank holding brine with room, empty buckets, brine shore: pawns fill "
     "buckets with brine unforced and pour them in; set the tank to Store: the brine fills stop"),
    ("T24_bucket_douses_fire", "bucketFirefighting", "home-area fire 3x3, a filled RM_Bucket_FreshWater 8 cells from a "
     "firefighter: RM_DouseFireWithBucket, fires within 1.5 cells out at once, an empty bucket left; no bucket: vanilla BeatFire"),
    ("T25_snow_to_water", "snowGathering", "snowy map, no liquid water in 40 cells, an empty bucket: RM_GatherSnow, snow depth "
     "drops 0.4, RM_BucketSnow made; at 5 C it becomes RM_Bucket_FreshWater after ~5000 ticks; with a pond near: no snow job"),
    ("T26_ice_block_bill", None, "campfire bill RM_MeltBlueIceIntoBucket with 5 RM_BlueIce + a wooden empty bucket: a wooden "
     "RM_Bucket_FreshWater appears, no error in Player.log"),
    ("T27_water_items", None, "thirsty colonist, only RM_BlueIceMeltwaterCan on the map: RM_DrinkWaterItem, +0.67 need, the "
     "distilled thought"),
    ("T28_sanguophage_blood", "sanguophageBloodQuenches", "sanguophage at thirst 0.2 ingests a HemogenPack: thirst +0.5 and "
     "hemogen up; a baseliner given the same pack: no thirst change"),
    ("T29_bottle_stock_and_batches", None, "2 colonists, target 3, 20 empty bottles beside a pond: one hauler fills them in "
     "trips of up to 10 and stops at 6 filled (packed ones counted); 15 dirty bottles washed in two trips"),
    ("T30_pipe_faucet", "pipeFaucetsEnabled", "PIPE_FAUCET_BUILD_TAP_NAME_NOW_FREE: an RM_PipeFaucet on a universal pipe "
     "joined to a Store tank of fresh water, a thirsty colonist and nothing else drinkable: RM_DrinkFromFaucet, the tank "
     "drops 1.5 L, no RM_Thought_DrankRough at home; an empty bottle nearby: RM_FillAtFaucet makes a filled bottle and the "
     "tank drops by its litres; a Dump tank only: the faucet reads Dry; setting off: no faucet job"),
    ("T14_native_animal_terrible_water", "animalsGetThirst", "on a salt/brine biome map, a roster-native animal at 0.2 "
     "drinks the brine (no FoodPoisoning); a non-native animal beside the same brine does not"),
]


@suite.chain("thirst")
def thirst(t):
    """Offline: FlowWorks thirst + bottles (ThirstChecks.cs cases), 0 ticks, no bridge. Live T-rows: read from the newest
    thirst_live / sprinkler_live results at the current mod hash (driver_rows_at), else UNMEASURED naming the driver."""
    cases = {}
    with t.component("thirst_selftest_ran"):
        if t._guard():
            cases = _selftest_cases([n for _, n in THIRST_OFFLINE])
    for rid, name in THIRST_OFFLINE:
        with t.component(rid):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    t.upstream_failed = False   # the live rows only read result files: an offline FAIL above must not blank them
    _driver_live_report(t, THIRST_LIVE, "thirst_live.py", "THIRST_BUILD_OWN_BOTTLES_DUBS_FRIENDLY")


# SPRINKLER_HEADS_BUILD_PUMP_REQUIRED (design/RimMandrake/sprinklers_design_2026-10-16.md §6, §8; OQ-S1..S7 ruled by the owner
# by card 2026-10-16). Offline halves run off the C# SelfTest (Source/SelfTest/SprinklerChecks.cs: the production
# RM_SprinklerKernel, the shipped defs, the VFE FindMod patch, the draw call sites); every live row is written and reports
# UNMEASURED with its call and pass bar until a bridge session runs it (owed). Staging for every live row: a quicktest map,
# spawn a RM_LiquidTank + 3 RM_UniversalPipe + RM_SprinklerHead on the last pipe + a Building_LiquidPump on the run (powered),
# fill the tank through the probe's filltank verb, advance 2,600 ticks, read the head's inspect line and the tank's units.
SPRINKLER_OFFLINE = [("S0_ruled_cost", "Sprinkler_ruled_cost"), ("S1o_all_or_nothing", "Sprinkler_pulse_all_or_nothing"),
                     ("S2o_needs_a_pump", "Sprinkler_needs_a_pump"), ("S3o_thick_clogs", "Sprinkler_thick_liquid_clogs"),
                     ("S4o_expiry", "Sprinkler_expiry_one_pulse_plus_grace"), ("S5o_spend", "Sprinkler_spend_dries_until_next_pulse"),
                     ("S6o_liquid_key", "Sprinkler_liquid_key_per_cell"), ("S7o_sealed", "Sprinkler_sealed_cells_never_charged"),
                     ("S8o_valve", "Sprinkler_valve_budget_and_reserve"), ("S9o_conserves", "Sprinkler_conserves_litres"),
                     ("S10o_walls_effects", "Sprinkler_walls_and_effects_wired"), ("S11o_defs", "Sprinkler_shipped_defs"),
                     ("S12o_vfe_patch", "Sprinkler_vfe_patch_findmod")]
SPRINKLER_LIVE = [
    ("sprinkler.draws_and_wets", None, "1 kL water tank, pump on: after one pulse the tank lost cells x 5 units (145 for 29 "
     "cells) and the head reads 'Spraying water'; ExplosiveGrowth's wet read says 'sprinkled' on a covered cell"),
    ("sprinkler.dries_when_starved", None, "empty the tank: the head reads 'Dry' and covered cells read dry within 2,750 ticks"),
    ("sprinkler.no_pressure", None, "despawn the pump: next pulse reads 'No pressure: no pump on this network', tank unchanged; "
     "respawn it: the next pulse sprays (design §8 item 1)"),
    ("sprinkler.thick_clogs", None, "a tar tank: the head reads 'Clogged: tar too thick to spray' and the tank is unchanged"),
    ("sprinkler.liquid_key", None, "a slime tank: covered cells' liquid key = that slime's FluidDef (probe RM_MapComponent_Sprinklers.WetAt)"),
    ("sprinkler.acid_hurts_fuel_puddles", "sprinklerNonWaterEffects", "an acid tank with a colonist in the spray: one contact "
     "hit per pulse; a chemfuel tank: its spill filth on covered cells; setting off: neither"),
    ("sprinkler.walls_stop_spray", None, "a wall between the head and a cell: that cell never reads sprinkled"),
    ("sprinkler_switch_flips.flip_sprinklersEnabled", "sprinklersEnabled", "setting off: the head draws nothing and reads "
     "'Sprinklers are off in Mod Settings'"),
    ("sprinkler.vfe_boost_skipped", "vfeSprinklerAdapterEnabled", "VFE Farming list, our biome: RM_SprinklerVFE.BoostsSkipped "
     "rises at hour 7 and a plant's Growth is not +0.04; a vanilla biome: BoostsPassed rises"),
    ("sprinkler.vfe_valve", "vfeThirstValve", "VFE head on a pump net, powered, half its cells bare: inspect 'Thirst valve: "
     "watering N of M cells' with N < M; daily budget 100 L stops it after ~100 L"),
]


@suite.chain("sprinklers")
def sprinklers(t):
    """Offline: FlowWorks sprinklers (SprinklerChecks.cs cases), 0 ticks, no bridge. Live rows: read from the newest
    sprinkler_live results at the current mod hash (driver_rows_at), else UNMEASURED naming the driver."""
    cases = {}
    with t.component("sprinkler_selftest_ran"):
        if t._guard():
            cases = _selftest_cases([n for _, n in SPRINKLER_OFFLINE])
    for rid, name in SPRINKLER_OFFLINE:
        with t.component(rid):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    t.upstream_failed = False   # the live rows only read result files: an offline FAIL above must not blank them
    _driver_live_report(t, SPRINKLER_LIVE, "sprinkler_live.py", "SPRINKLER_HEADS_BUILD_PUMP_REQUIRED")


# DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS (design/RimMandrake/flowworks_drawbridge_design_2026-10-20.md §Ruled design R1-R13 and
# §Owner's follow-up answers). Offline: the C# SelfTest cases of phases 1-6 (Source/SelfTest/DrawbridgeChecks.cs). Live: the
# R13 rows (DRAWBRIDGE_LIVE) of northstar/drawbridge_proof.py (phase 6b), read from its newest result at the current mod hash and deployed
# DLL (driver_rows_at), else UNMEASURED naming the driver. The driver calls the C# class RM_DrawbridgeProofs (contracts:
# drawbridge_proof.OWED_PROOFS); against a deployed FlowWorks without it, a live run writes every row UNMEASURED/HARNESS.
DRAWBRIDGE_CASES = [
    "Drawbridge_P1_materials_timber_and_steel_only", "Drawbridge_P1_one_leaf_on_the_colony_bank_never_two",
    "Drawbridge_P1_leaf_is_rigid_off_its_seat_and_reversible", "Drawbridge_P1_decked_reads_raised_and_only_drawbridge_decks_raise",
    "Drawbridge_P1_structure_reads_see_a_raised_leaf", "Drawbridge_P1_toggle_forces_pocket_rebuild_and_repath",
    "Drawbridge_P1_raise_never_collapses", "Drawbridge_P1_leaf_record_saves_per_leaf_versioned",
    "Drawbridge_P2_tip_order_nearest_hinge_then_cell", "Drawbridge_P2_six_riders_one_free_square_one_lands_five_fall",
    "Drawbridge_P2_landings_never_through_a_wall_and_within_reach",
    "Drawbridge_P2_tip_wiring_once_per_raise_band_aware_overflow_falls", "Drawbridge_P3_sides_raise_either_lower_winch_only",
    "Drawbridge_P3_drive_any_winch_powered_moves_itself_else_hands", "Drawbridge_P3_winch_lost_crashes_down_and_hits",
    "Drawbridge_P3_winch_gone_any_way_crashes_and_unlinks", "Drawbridge_P1_tower_mid_span_refused",
    "Drawbridge_P3_one_winch_per_leaf_on_its_own_bank", "Drawbridge_P3_peace_auto_lowers_free_hostiles_lock",
    "Drawbridge_P4_raid_plank_fits_and_commits_once", "Drawbridge_P4_raiders_trench_hand_off_and_winch",
    "Drawbridge_P5_hoses_on_a_leaf_cut_while_raised_rejoin_lowered", "Drawbridge_P5_gravship_edge_bridge_collapses_at_launch",
    "Drawbridge_P5_length_by_material_from_settings", "Drawbridge_P6_gate_never_open_on_a_raised_leaf_locked_only_by_order",
    "Drawbridge_P6_real_build_buttons", "Drawbridge_P6_art_contract_paths_with_stand_ins",
    "Drawbridge_Looks_paths_look_first_then_material", "Drawbridge_Looks_raid_plank_pieces",
    "Drawbridge_Looks_wired_at_the_draw_sites",
    "Drawbridge_raised_leaf_draws_without_its_winch",
    "Drawbridge_Cables_lowered_reach_deck_raised_slack_vs_art", "Drawbridge_Cables_canfail_old_stop_short_and_moved_attach",
    "Drawbridge_Cables_raised_leaf_edge_crops_the_stiff_rope", "Drawbridge_Cables_call_sites",
    "Drawbridge_Cables_ropes_for_unmeasured_print_is_null_not_throw", "Drawbridge_Cables_slack_coil_lies_flat_canfail_old_hook",
    "Drawbridge_BaseAnchors_upright_multi_per_facing",
    "Drawbridge_hose_cut_by_a_raised_leaf_carries_no_liquid",
    "Drawbridge_raid_plank_between_sunken_banks_lies_at_their_depth",
    "Drawbridge_OneDrag_hinge_bank_is_where_the_drag_started", "Drawbridge_OneDrag_every_planned_winch_is_beside_its_own_hinge",
    "Drawbridge_OneDrag_designator_plans_and_places_the_whole_package", "Drawbridge_Leaf_toggle_repaints_things_layer",
    "Drawbridge_WinchRelink_rebuilt_leaf_takes_the_winch", "Drawbridge_WinchRelink_planned_before_beside_and_live_winch_kept",
    "Drawbridge_WinchRelink_shadowed_record_dropped_jetty_kept", "Drawbridge_WinchRelink_call_sites",
    "Drawbridge_Pose_raised_leaf_no_longer_reads_lowered",
    "Drawbridge_Frame_near_lines_taut_far_side_bare_doorway_clear", "Drawbridge_Frame_wired_at_the_draw_sites",
    "Drawbridge_Order_shows_itself_and_its_worker_until_done", "Drawbridge_Lower_leaves_whoever_is_beneath_beneath",
    "Drawbridge_Timber_winch_never_links_a_steel_leaf", "Drawbridge_R5_winch_attack_spares_the_leaf_it_would_cross",
    "Drawbridge_OneOrder_raise_or_lower_reverses_anywhere_on_the_bridge", "Drawbridge_Hold_freezes_where_it_is_until_released",
    "Drawbridge_Dev_raise_leaf_gizmo_gone", "Drawbridge_Ends_drum_pulley_ring_every_look_facing_and_state",
    "Drawbridge_Ends_styled_peg_rings_use_the_measured_pixels",
    "Drawbridge_Ends_every_winch_picture_has_its_drum_inside_the_picture"]
DRAWBRIDGE_LIVE = [
    ("RAISE_PATH", None, "a colonist holding a path over a lowered steel leaf; raised: the production path no longer crosses "
     "it, ToggleCount and RepathCount rise within 10 ticks"),
    ("RAISE_TIPS_RIDERS", None, "six hostile riders on a 3-wide leaf, one free hinge-bank square: one lands on the bank, "
     "five fall into the hole, all still hostile"),
    ("RAISE_SPARES_UNDERPASS", None, "a colonist under the deck keeps its cell and health; the rider on it tips"),
    ("LOWER_ONLY_FROM_WINCH", None, "the WorkGiver gives a far-bank colonist a raise job but no lower job; the winch-bank "
     "colonist gets the lower job"),
    ("LONG_SPAN_NOT_A_DRAWBRIDGE", None, "a 6-square timber span is longer than one leaf, so the drawbridge drag is refused "
     "(his rulings of 2026-11-03: one leaf only)"),
    ("HOSTILE_LOCKS", None, "a raid cancels a pending auto-lower (target back to raised); a hostile trapped in a pit does "
     "not lock (FreeHostileCount 0)"),
    ("STEEL_UNPOWERED_FREEZES", None, "a steel leaf part-way up, its winch unpowered: it no longer moves by itself and a colonist "
     "is offered the winch job; powered again: no job, it reaches full by itself (his power rule of 2026-12-12)"),
    ("WINCH_LOST_CRASHES", None, "a destroyed winch house crashes its raised leaf down at once and hurts the pawn under it"),
    ("WINCH_DESPAWN_CRASHES", None, "a winch house despawned without being destroyed (a gravship launch's WillReplace) "
     "unlinks and crashes its raised leaf, hurting the pawn under it"),
    ("RAID_UP", None, "raised leaf, winch inside, decoy outside: raiders make legal progress (winch jobs, planks, trench, "
     "decoy) and no job loop"),
    ("RAID_PLANK", None, "an interrupted plank carrier makes no duplicate crossing: exactly one plank crossing laid"),
    ("ONE_DRAG_PACKAGE", None, "one drag of the steel drawbridge button builds the leaf hinged on the starting bank, its "
     "winch house on its planned square and linked, and a gate; the path crosses when down, not when raised, and again when lowered"),
    ("ONE_DRAG_FOUR_WIDE", None, "one drag of the steel drawbridge button 4 lanes wide builds one leaf over all 4 lanes, its "
     "winch linked and a gate per lane; the 4-lane leaf lifts in 4/3 the time and every lane rises; a 5-lane drag is refused"),
    ("SAVE_MIDRAISE", None, "saved and loaded mid-raise: progress kept, the tip not replayed, the raise completes"),
]


@suite.chain("drawbridges")
def drawbridges(t):
    """Offline: drawbridge phases 1-6 (DrawbridgeChecks.cs cases), 0 ticks, no bridge. Live R13 rows: read from the newest
    drawbridge_proof results at the current mod hash (driver_rows_at), else UNMEASURED naming the driver."""
    cases = {}
    with t.component("drawbridge_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(DRAWBRIDGE_CASES)
    for name in DRAWBRIDGE_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    t.upstream_failed = False   # the live rows only read result files: an offline FAIL above must not blank them
    _driver_live_report(t, DRAWBRIDGE_LIVE, "drawbridge_proof.py", "DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS")


# PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE (design/RimMandrake/flowworks_pipes_across_pits_design_2026-10-20.md §Ruled design P1-P9)
# and POWER_CORD_BUILD_BENDS_WHERE_CONDUIT_BREAKS. Offline: the C# SelfTest cases of phases 1-7 and the cord (the files in
# LINES_CASE_FILES; selftest_lines_proof checks the list against them). Live: the nine rows of northstar/lines_proof.py, read
# from its newest result at the current mod hash and deployed DLL (driver_rows_at), else UNMEASURED naming the driver. The
# driver calls the C# class RM_LineProofs (contracts: lines_proof.OWED_PROOFS); against a deployed FlowWorks without it, a
# live run writes every row UNMEASURED/HARNESS.
LINES_CASE_FILES = ("LineCrossingChecks.cs", "LineDigBreakChecks.cs", "DeckCollapseLinesChecks.cs", "PipePoleChecks.cs", "PipeSpanNetChecks.cs", "HoseBandChecks.cs", "LineReadoutChecks.cs", "PowerCordChecks.cs", "ReelRiserShadowChecks.cs", "CoverFloorSurveyChecks.cs")
LINES_CASES = [
    "LineCrossing_P2_table_every_kind_by_every_surface",
    "LineCrossing_P2_rigid_only_on_solid_ground_cover_carries_nothing",
    "LineCrossing_P2_surface_deck_wins_over_the_hole_under_it",
    "LineCrossing_P2_every_refusal_has_a_reason_every_allow_none",
    "LineCrossing_P1_style_change_does_not_change_permission",
    "LineCrossing_P2_gates_at_placement_rebuild_and_frame_completion",
    "LineDigBreak_cancelled_or_refused_dig_breaks_nothing", "LineDigBreak_commit_breaks_rigid_and_cords_once_never_hose",
    "LineDigBreak_repeat_commit_is_idempotent", "LineDigBreak_liquid_net_splits_where_the_pipe_broke",
    "DeckCollapse_cord_drops_one_live_fallen_wire_and_the_net_splits_once", "DeckCollapse_repeat_teardown_is_idempotent",
    "DeckCollapse_unpowered_or_disconnected_cord_shocks_nobody", "DeckCollapse_hose_across_a_collapsed_deck_is_reeled_in",
    "DeckCollapse_every_collapse_path_clears_through_ClearDeckTop", "DeckCollapse_GSS_shock_seam_is_soft_and_load_safe",
    "PipePole_P3_support_on_solid_ground_only_refused_on_deck_cover_dug", "PipePole_P3_span_length_cap_follows_the_slider",
    "PipePole_P3_sag_at_the_slider_extremes", "PipePole_P3_span_is_not_walkable_and_not_in_pawn_topology",
    "PipePole_P4_dig_kills_the_pole_so_its_spans_fall", "PipePole_P3_settings_and_the_gss_seam_line_up",
    "PipePole_D5_ground_pipe_reaches_the_pole_and_the_span_is_the_looks_pipe",
    "PipeSpan_P3_edge_joins_two_60pct_components_cap_after_join_refused",
    "PipeSpan_P3_edge_joins_two_40pct_components_accepted_as_one",
    "PipeSpan_P3_one_logical_edge_no_duplicate_cardinal_or_reverse_span",
    "PipeSpan_P3_ring_of_two_pole_routes_cut_in_turn", "PipeSpan_P3_cut_span_splits_the_net_once",
    "PipeSpan_P3_production_wiring_adapter_callback_join_order",
    "PipeSpan_P3_callback_guard_rejects_normalized_counter_only", "PipeSpan_P3_callback_guard_scopes_changed_bump", "HoseBand_P5_refuses_a_dug_square_without_ramp_or_ladder",
    "HoseBand_P5_routes_lip_ramp_floor", "HoseBand_P5_routes_lip_ladder_floor_and_raised_ladder_leaves_it_hanging",
    "HoseBand_P5_endpoint_reach_respects_band", "HoseBand_P5_newly_dug_square_replans_or_retracts_once",
    "HoseBand_P2_pit_cover_carries_no_hose", "HoseBand_P5_no_bands_leaves_gss_signatures_unchanged",
    "HoseBand_swim_split_pool_stays_one_floor", "Scenario_C4_C10_hoses_lay_offline",
    # RIMMANDRAKE_TELL_LIQUID_IN_EACH_FLOWWORKS_PIPE_AND_FOUNTAIN (LineReadoutChecks.cs)
    "LiquidOnNet_tells_flowing_standing_and_empty", "LiquidOnNet_ignores_whitespace_labels",
    "LiquidOnNet_inspect_result_includes_flow", "LiquidOnNet_every_pipe_and_network_building_calls_the_line",
    "LineReadout_P9_four_cases_read_apart", "LineReadout_P9_counts_and_dry_pole",
    "LineReadout_P9_adapters_print_the_lines", "PipePoleGravship_P8_aboard_span_rekeys_on_landing",
    "PipePoleGravship_P8_edge_span_coils_and_no_support_loss", "PowerCord_def_is_a_FlexCord_power_transmitter_of_its_own",
    "PowerCord_placeable_on_rope_timber_steel_decks_and_leaf_refused_dug_and_cover",
    "PowerCord_restyled_conduit_still_refused_on_decks", "PowerCord_dig_break_catches_the_cord_def",
    "PowerCord_leaf_raise_disconnects_lower_rejoins_the_power_net",
    "PowerCord_deck_collapse_destroys_it_and_records_the_fallen_wire_first",
    # owner cards 2026-10-22: REEL_OUTLET_DECIDE_ALWAYS_GOES_WEST, PIPE_TANK_JOIN_FIX_SLIPS_UNDER_SKID, HOSE_GIRTH_TUNE_MUCH_THINNER
    "ReelFacing_outlet_nozzle_and_picture_turn_with_the_reel", "ReelFacing_target_on_the_outlet_side_lays_with_no_U_loop",
    "ReelFacing_relay_inlet_turns_with_the_relay", "ReelFacing_def_rotatable_west_default_preview_and_legacy_saves",
    "PipeTankRiser_bends_onto_the_port_no_cap_no_collar", "PipeTankRiser_wiring_link_stops_layer_prints_flange_follows",
    "HoseShadow_empty_is_darker_and_wider_full_unchanged",
    # owner cards 2026-10-22: PIT_COVER_WIDEN_PLANKS_BEAR_BOOTS, DRILL_PLACEMENT_ENFORCE_NO_DRY_HOLES
    "CoverFloor_planked_squares_are_ground_open_squares_the_pit", "CoverFloor_laying_or_lifting_a_lid_invalidates_path_and_reach",
    "DrillSurvey_empty_survey_refuses_unsurveyed_allows", "DrillSurvey_placeworker_wired_on_drill_and_bleed_well",
    "DrillSurvey_caller_charges_what_landed_and_returns_what_it_holds",
    "DrillWhyNot_each_condition_names_its_reason"]
LINES_LIVE = [
    ("ROPE_DECK_RIGID_REFUSED_FLEX_OK", None, "on a rope deck square the placement gate refuses a pipe and a conduit and accepts "
     "a power cord; a hose to the far bank is laid over >= 3 deck squares"),
    ("COVER_CARRIES_NO_HOSE", None, "an intact pit cover reads hoseClosed and a hose to the far bank lies on no cover square"),
    ("POLE_SPAN_CARRIES_LIQUID", None, "two tanks joined only by a strung pipe-pole span share one liquid net (tank B in tank A's "
     "store); destroying a pole splits it"),
    ("DIG_UNDER_PIPE_SPLITS_NET", None, "a square dug under a pipe destroys that pipe once and splits the net; a second dig "
     "breaks nothing"),
    ("CORD_DECK_LAMP_LIT", None, "a cord across a timber deck powers a lamp on the far bank; the deck cord reads 'Lying on a "
     "bridge deck.'"),
    ("LEAF_RAISED_LAMP_DARK", None, "a raised drawbridge leaf cuts its cord (lamp dark, 'Disconnected:' readout); lowered, the "
     "lamp lights again"),
    ("COLLAPSE_CORD_SHOCKS_ONCE", None, "a collapsing deck drops its powered cord as a live fallen wire: the net split exactly "
     "once, a colonist on a fallen square shocked"),
    ("LADDER_HOSE_DRAINS_RAISED_STAYS", None, "a hose down a ladder with an Intake end drains the pit into the tank; raising the "
     "ladder leaves the hose laid, unmoved"),
    ("DIG_REROUTES_LAID_HOSE", None, "a pit dug under a laid hose: within one corridor check it re-routes round the pit, "
     "still laid"),
    ("COVER_BREAK_DROPS_RIDER", None, "a pit cover destroyed by damage under a colonist drops him into the pit (one descent, "
     "held)"),
    ("PITFALL_SAVED_ARRIVAL_FALLS", None, "a forced arrival into a pit saved before the detector judged it still falls after "
     "the load (lastCell scribed)"),
]


@suite.chain("lines")
def lines(t):
    """Offline: pipe-pole phases 1-7 and the power cord (LINES_CASES), 0 ticks, no bridge. Live rows: read from the newest
    lines_proof results at the current mod hash (driver_rows_at), else UNMEASURED naming the driver."""
    cases = {}
    with t.component("lines_selftest_ran"):
        if t._guard():
            cases = _selftest_cases(LINES_CASES)
    for name in LINES_CASES:
        with t.component(name):
            if t._guard():
                got = cases.get(name)
                if got != "ok":
                    raise ExpectationFailed("%s: %s" % (name, got or "case missing from the SelfTest output"))
    t.upstream_failed = False   # the live rows only read result files: an offline FAIL above must not blank them
    import lines_proof as _LP  # noqa: E402  (pure python: the row to item map)
    for item in ("PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE", "POWER_CORD_BUILD_BENDS_WHERE_CONDUIT_BREAKS"):
        _driver_live_report(t, [r for r in LINES_LIVE if _LP.ROW_ITEM[r[0]] == item], "lines_proof.py", item)


# MISSION_FIXTURE_FIX_RESEARCH_WINDOW_BLINDS / MISSION_PROBE_WIRE_PLAYER_MISSIONS_CHAIN: northstar/player_missions.py is played by
# an agent, so no chain runs it. northstar/mission_fixture_probe.py starts each mission (fixture + baseline) and reports once,
# asking only whether the fixture left the game readable (a research-complete window used to blind the tank read). The rows
# below read its result at the current mod hash; modcheck --drivers on runs it before this chain.
MISSION_LIVE = [
    ("PM_canal_fixture", None, "canal mission: every fixture op succeeds"),
    ("PM_canal_report_reads", None, "canal mission: report's goal check gives PASS/FAIL/TIMEOUT, not UNMEASURED"),
    ("PM_pit_fixture", None, "pit mission: every fixture op succeeds"),
    ("PM_pit_report_reads", None, "pit mission: report's goal check gives PASS/FAIL/TIMEOUT, not UNMEASURED"),
    ("PM_chain_fixture", None, "chain mission: every fixture op succeeds"),
    ("PM_chain_tank_baseline_read", None, "chain mission: the start-of-mission tank baseline is read (not None) after the "
     "fixture's research-complete window is cleared"),
    ("PM_chain_report_reads", None, "chain mission: report's goal check gives PASS/FAIL/TIMEOUT, not UNMEASURED"),
]


@suite.chain("player_missions")
def player_missions(t):
    """Live rows only: read from the newest mission_fixture_probe results at the current mod hash, else UNMEASURED."""
    _driver_live_report(t, MISSION_LIVE, "mission_fixture_probe.py", "MISSION_FIXTURE_FIX_RESEARCH_WINDOW_BLINDS")


# CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED stage 4: its acceptance is northstar/sheet_overflow_proof.py (13 rows, each one
# owner ruling D1-D10 of design/RimMandrake/canal_overflow_flooding_2026-10-21.md). The proof turns the master switch
# (RM_SheetSettings.sheetOverflowEnabled, shipped OFF) ON in its preflight and restores it at the end; the default-ON flip
# (D7) waits for these rows to PASS and is not made here. Its perf rows (res["perf"], PROVISIONAL 1 ms bar) are recorded by
# the driver and never scored. Rows read its result at the current mod hash; modcheck --drivers on runs it first.
import sheet_overflow_proof as _SOP  # noqa: E402  (pure python at import: ROW_IDS, no bridge)
CANAL_OVERFLOW_LIVE = [
    ("PUMP_FULL_CANAL_SPILLS_SHEET", None, "a pump pouring into a brim-full canal spills the excess as a sheet (inPump > 0), "
     "conserved to the dL"),
    ("RAIN_FULL_CANAL_SPILLS_SHEET", None, "rain on a brim-full, unroofed canal spills a sheet (inRain > 0)"),
    ("FILLIN_HOMELESS_SPILLS", None, "filling in a wet dug square spills its homeless water (D1), destroying none"),
    ("SHEET_RETURNS_TO_PIT", None, "a sheet beside an empty superdeep pit runs back into it (returned > 0)"),
    ("SPILL_EXTENT_FINITE", None, "a 20,000 dL spill on open soil stops spreading at a finite extent"),
    ("BACKPRESSURE_REFUSES_DESTROYS_NOTHING", None, "a walled yard offered 3x its room refuses the excess; nothing destroyed"),
    ("DOOR_LEAKS_SLOWLY", None, "a closed door leaks slowly; a gap in the twin ring drains fast (D4)"),
    ("SETTING_OFF_STOPS_NEW_KEEPS_DRAINING", None, "switch OFF: no new spill accepted, the existing sheet keeps draining (D7)"),
    ("CROPS_IRRIGATE_THEN_DROWN", None, "standing water irrigates a crop, then drowns it only after the (compressed) crop "
     "delay (D3)"),
    ("SHEET_FREEZES_AND_THAWS", None, "a sheet below 0 C freezes into its ice tier keeping its volume and thaws back (D10)"),
    ("LOWERED_CAP_KEEPS_DEEPER_WATER", None, "lowering sheetCapCm stops further filling; deeper water drains by its normal "
     "exits"),
    ("LEDGER_CONSERVES_TO_THE_DL", None, "over the whole run the sheet ledger closes and OverflowDestroyedTotal gains 0"),
    ("SAVE_LOAD_CONTINUES_IDENTICAL", None, "save then 3 pulses == load then the same 3 pulses (sheet hash)"),
]
assert [r[0] for r in CANAL_OVERFLOW_LIVE] == list(_SOP.ROW_IDS), "CANAL_OVERFLOW_LIVE drifted from sheet_overflow_proof.ROW_IDS"


@suite.chain("canal_overflow")
def canal_overflow(t):
    """Live rows only: read from the newest sheet_overflow_proof results at the current mod hash, else UNMEASURED."""
    _driver_live_report(t, CANAL_OVERFLOW_LIVE, "sheet_overflow_proof.py", "CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED")


# DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL row 3: a Droidworks labour droid (RSW_DW_OuterRim_ImperialLaborDroid; Droidworks'
# FlowWorks_DroidsDigDeep.xml puts RM_MachineDigger on RSW_DW_FleshType_Droid) cuts a 2 m square deeper while a colonist is
# held at the shipped 2 m cap. Needs Droidworks deployed and running (testq --deploy Droidworks); without it every row is
# UNMEASURED/HARNESS. Rows read northstar/droid_dig_live.py's result at the current mod hash.
import droid_dig_live as _DDL  # noqa: E402  (pure python at import: ROW_IDS, no bridge)
DROID_DIG_LIVE = [
    ("DD_colonist_held_at_2m", None, "a colonist with Mining on is NOT offered RM_DigCanalJob on a D4 (2 m) square: the "
     "colonist cap holds (the control)"),
    ("DD_droid_digs_past_2m", None, "a Droidworks labour droid, no shovel, is offered RM_DigCanalJob on the D4 square "
     "(census needs=False) and cuts it to D5"),
]
assert [r[0] for r in DROID_DIG_LIVE] == list(_DDL.ROW_IDS), "DROID_DIG_LIVE drifted from droid_dig_live.ROW_IDS"


@suite.chain("droid_dig")
def droid_dig(t):
    """Live rows only: read from the newest droid_dig_live results at the current mod hash, else UNMEASURED."""
    _driver_live_report(t, DROID_DIG_LIVE, "droid_dig_live.py", "DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL")


# PIT_TEMPERATURE_SOFTENING_1: an open pit at a desert noon beside a roofed twin and a normal prison cell
# (northstar/pit_exposure_live.py, its rows named in its PLAN).
PIT_EXPOSURE_LIVE = [
    ("PEX_A1_defs_resolve", None, "jawa/get_defs resolves the RM_PitExposure hediff and the RM_ExposedPrisoner thought"),
    ("PEX_A2_open_pit_tracks_noon", "pitExposureEnabled", "the open pit stays within 1 C of outdoors from 06:00 to "
     "15:00 of a hot day while the roofed twin trails outdoors by more than 2 C more"),
    ("PEX_A3_pit_wears_resistance", "pitExposureEnabled", "the open-pit prisoner, hurting in the heat, loses more resistance "
     "from placement than the roofed twin's and the walled cell's prisoners (the suite's run: wardens reduce all three, the "
     "pit prisoner chatted no more than the others; a run without --interaction: no warden, the others lose none)"),
    ("PEX_A4_compassion_not_psycho", "pitExposureEnabled", "at 12:00 a colonist of a Charity ideoligion has "
     "RM_ExposedPrisoner; the psychopath of that ideoligion and a colonist of an ideoligion without Charity do not"),
]


@suite.chain("pit_exposure")
def pit_exposure(t):
    """Live rows only (PIT_TEMPERATURE_SOFTENING_1): read from the newest pit_exposure_live results at the current mod hash."""
    _driver_live_report(t, PIT_EXPOSURE_LIVE, "pit_exposure_live.py", "PIT_TEMPERATURE_SOFTENING_1")


# RIMMANDRAKE_FIX_PIT_FLOOR_TINT_PAST_TWO_M_DRAWS_ONE_COLOUR: a ladder of dry 3x3 pits at 2, 3, 4, 8 and 16 m, each pit's CENTRE
# square read from its own capture (northstar/pit_floor_ladder_live.py, its rows named in its PLAN). Lessons of the 2026-11-22
# sitting, kept in the driver's anti-guessing notes: a square on a pit's south edge carries a light band (a whole-square mean
# there read "one colour" at every depth: HARNESS); the shade tint was (10, 8, 7), not black, so deep floors drew lighter than
# the law (MOD, fixed: RM_PitReliefMath.FloorTint = 0, C# case PitRelief_floor_shade_draws_the_brightness_law).
PIT_FLOOR_LADDER_LIVE = [
    ("FLOOR_LADDER_EACH_DOUBLING_DARKER_relief_off", None, "relief off: each floor 2 -> 4 -> 8 -> 16 m draws at least 10 % "
     "darker than the one before (centre squares, full daylight)"),
    ("FLOOR_LADDER_DRAWS_THE_LAW_relief_off", None, "relief off: every depth's drawn brightness against the 2 m floor's is "
     "within 0.06 of FloorBrightness read from the running game"),
    ("FLOOR_LADDER_EACH_DOUBLING_DARKER_relief_on", None, "relief on (the shipped default): each doubling at least 10 % darker"),
    ("FLOOR_LADDER_DRAWS_THE_LAW_relief_on", None, "relief on: no depth draws more than 0.06 brighter than StepFloorBrightness "
     "(the walls' cast shadow may only darken it)"),
    ("FLOOR_DEEPEST_KEEPS_GRAIN_relief_on", None, "relief on: the 16 m floor's centre square keeps its dirt grain (grey spread at "
     "least 2.0 levels; the art judge's ruling of 2026-11-23)"),
]

# RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER (Test Pilot sitting 2026-11-23): the depth tone is laid over one
# gravel floor on any ground, so a pit floor is darker than its ground only on soil-bright ground. Per ground, dry 0.5 m and
# 2 m floors against the undug margin of the same capture (northstar/pit_floor_ground_live.py; its notes hold the readings and
# the two theories ruled out: the 2026-11-23 lift as the cause of the bright shallow floor, and a light floor under water).
PIT_FLOOR_GROUND_LIVE = [
    ("FLOOR_DARKER_THAN_ITS_GROUND_" + _g, None, "relief on, full daylight: dry 0.5 m and 2 m pit floors dug in %s both draw at "
     "least 10 %% darker than the %s beside them" % (_g, _g))
    for _g in ("Soil", "SoilRich", "Sand", "Gravel", "MarshyTerrain", "Mud", "Slate_Rough", "Granite_Rough", "Marble_Rough")
]


@suite.chain("pit_floor_ladder")
def pit_floor_ladder(t):
    """Live rows only: read from the newest pit_floor_ladder_live results at the current mod hash, else UNMEASURED."""
    _driver_live_report(t, PIT_FLOOR_LADDER_LIVE, "pit_floor_ladder_live.py", "RIMMANDRAKE_FIX_PIT_FLOOR_TINT_PAST_TWO_M_DRAWS_ONE_COLOUR")


@suite.chain("pit_floor_ground")
def pit_floor_ground(t):
    """Live rows only: read from the newest pit_floor_ground_live results at the current mod hash, else UNMEASURED."""
    _driver_live_report(t, PIT_FLOOR_GROUND_LIVE, "pit_floor_ground_live.py", "RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER")


# the extension suites, registered unchanged (their chains carry their own toggle=/shows= claims): the main
# extensions and, since the River Works merge (409d1f57c), the rivers suite
import extensions_rivers as RIV  # noqa: E402
# Rivers toggles no component claims. Named so the hole is visible and fixed-size: selftest_extensions fails if it grows
# OR shrinks without this list changing. rivers_switch_flips (above) claims eleven offline; these two had components
# that could not fail (review 2026-10-11: forced refill ignores the setting; the trace read held for any bool).
RIVER_TOGGLES_OWED = ["takenByLandTraceEnabled"]
suite.toggles += [t for t in RIV.suite.toggles if t not in suite.toggles]
# hose port (2026-10-11): the flexible hose's player-facing switches join the toggle floor. No row flips them yet (the hose
# live rows flip minBendRadius / maxLength, numbers), so they are owed, named and fixed-size like the rivers' list.
HOSE_TOGGLES_OWED = ["autoResumeDroppedHose", "enabled", "fillWobble", "tintByContents"]
suite.toggles += [t for t in HOSE_TOGGLES_OWED if t not in suite.toggles]
suite.toggles += [t for t in ["thirstEnabled", "thirstHeatScaling", "waterQualityEffects", "animalsGetThirst",
                                 "drinkFromTerrain", "lastResortDrinking", "saltBreakEnabled", "roughDrinkPenalty", "bucketFirefighting",
                                 "snowGathering", "sanguophageBloodQuenches", "pipeFaucetsEnabled"] if t not in suite.toggles]
suite.toggles += [t for t in ["sprinklersEnabled", "sprinklerNonWaterEffects", "vfeSprinklerAdapterEnabled", "vfeThirstValve"]
                  if t not in suite.toggles]
# extension toggles whose every component is an `_owed` placeholder (northstar/extensions.py; it waited and recorded PASS
# until 2026-10-11): on the floor, claimed by no component, named and fixed-size like the lists above.
# 2026-10-11 re-review: liquidIgnition (water fill + vanilla Fire could not tell ON from OFF), riverSteam (setting
# read-back only) and the three machinery rows that were UNMEASURED by construction joined it. riverSteamEnabled and
# bottleDirtyStageEnabled left it 2026-10-15 (toggle_river_steam, toggle_bottle_dirty claim both sides).
# 2026-11-12 (proofs_20261112 plan): fallDamage, liquidCorrosion, liquidIgnition and superdeepShootingRule left it
# (toggle_fall_damage, toggle_liquid_corrosion, toggle_liquid_ignition, toggle_superdeep_shooting claim both sides).
EXTENSION_TOGGLES_OWED = ["liquidDrillingEnabled", "liquidWorksRuinStockEnabled",
                          "liquidWorksRuinsEnabled", "pipeAdaptersEnabled",
                          "typedLiquidShoresEnabled",
                          "machineDigEnabled",   # DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL: needs a staged colony mech (design §8)
                          # review 7.10 (2026-10-26): THIRST_LIVE T3 runs with heat scaling OFF, so no row claims ON
                          "thirstHeatScaling",
                          # RM_TossFlame (30cc533cf3): sc_toss_flame is a concept scene, not an extension component; unrun live
                          "tossFlameOrderEnabled",
                          # bigger_pump_serves_more (FlowWorks 0.2.0): sc_pump_station_gain is a concept scene; unrun live
                          "pumpRateEnabled"]
# Every bool switch the C# settings sections expose (northstar/settings_registry.py) is either on the toggle floor above
# or named here. These were never on it (a gap older than the hose port, listed so it cannot grow unseen).
TOGGLES_NOT_ON_FLOOR = ["rainPocketApproxEnabled", "blastsBreakPitCovers", "pitStuckAlertEnabled", "pitRainFillAlertEnabled", "fallDeathEnabled", "pitGuardrailEnabled", "excavationLoadRepairEnabled", "excavationWallMaterialEnabled",
                        "ladderRaiseLowerEnabled", "legacyFillFallbackEnabled", "legacyFloodViaEngineEnabled",
                        "liquidBubblesEnabled", "liquidLooksEnabled", "liquidSeeThroughEnabled", "liquidSurfaceMotionEnabled",
                        "liquidWakesEnabled", "networkSeamsMoveEnabled", "pitHidesShadowEnabled", "pitLipOcclusionEnabled",
                        "pitLipOccupantCutEnabled", "pitOutlineEnabled", "pitScorchEnabled", "pitSinkClampEnabled",
                        "pitWalkNormalEnabled", "recedeKeepsLastCell", "recedeSparesOutflow",
                        "wetnessCutoffEnabled",
                        # POND_RETURN_LEG_BUILD_WATER_GOES_HOME (2026-10-13): their live rows (L3 return leg, L6 refill
                        # over things) are owed on the item, not yet a toggle chain
                        "dugBedLeavesPondEnabled", "pondReturnLegEnabled", "refillWaitsForOccupants",
                        # PIT_POCKET_GRID_BUILD_SLOPES_NEVER_TRAP (2026-10-13): its live rows are the climb proof owed on
                        # the item (design §8.6), not yet a toggle chain
                        "pitRelativeClimbEnabled",
                        # RIMMANDRAKE_BUILD_FLOWWORKS_COATING_WASH_PASSED_ON_NOTHING (2026-11-15): its live rows are
                        # concept_scenes.scene_coating_wash (COAT_*), not yet a toggle chain
                        "liquidCoatEnabled",
                        # RIMMANDRAKE_LIST_FLOWWORKS_SEVENTEEN_SWITCHES_NO_FLOOR_KNEW (2026-11-15): on the registry, on neither list.
                        # The geyser pit (RIMMANDRAKE_SINK_GEYSER_INTO_PIT_BUBBLING_HOT_TUB): offline selftest_flowworks_geyser_tub.py,
                        # live concept_scenes.scene_geyser_tub, not yet a toggle chain
                        "geyserBathBloodEnabled", "geyserBathFilthEnabled", "geyserBathMoodCostEnabled", "geyserBathOilEnabled",
                        "geyserBathSlimeEnabled", "geyserBathSlipEnabled", "geyserBathTarEnabled", "geyserGeneratorOnSunkEnabled",
                        "geyserPlumeEnabled", "geyserPoolAfterglowEnabled", "geyserPoolEnabled", "geyserPoolHidesClothes",
                        "geyserPoolMoodEnabled", "geyserSinksEnabled",
                        # furniture never straddles a pit edge (RIMMANDRAKE_PROVE_UNDER_LIQUID_LAW_LIVE, its own live proof)
                        "pitEdgeStraddleRefusedEnabled",
                        # RIMMANDRAKE_ALLOW_MEDIUM_FURNITURE_ON_PIT_FLOOR: offline selftest_flowworks_pit_floor_ground.py
                        "pitFloorCarriesGroundEnabled",
                        # RM_SubmergeDraw: a draw-only switch (a picture, never the flow)
                        "pitSubmergeCutEnabled",
                        # SHOVELS_BUILD_NO_DIGGING_BARE_HANDED (2026-10-25): its live rows are the SH_* targeted run owed on
                        # the item, not yet a toggle chain
                        "shovelRequired",
                        # PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL (2026-10-20): its live rows (two ponds level; pond and oil
                        # pit do not) are owed on the item, not yet a toggle chain
                        "gravityLevellingEnabled",
                        # art-only switches (cf7b88f400 listed them in the settings table; nothing on the floor named them):
                        # RM_PipeStraightVariantsDraw and RM_SprinklerSprayFx change a picture, never the flow -- their
                        # proof is the C# self-checks (PipeStraightVariantChecks, SprinklerChecks), not a toggle chain
                        "pipeStraightVariants", "sprinklerSprayEffects",
                        # POND_DEPTH_BUILD_SHALLOWS_BEFORE_MUD (2026-10-16): its live row is liquid_checks.pond_depth_verdict (L8, run
                        # with the bridge, selftested offline), not yet a toggle chain
                        "pondDepthEnabled",
                        # POND_BED_BUILD_HOLLOW_KEEPS_ITS_SHAPE step 2 (2026-10-14): its live rows (A1 hollow, A2 LIFO refill)
                        # are owed on the item, not yet a toggle chain
                        "pondBedHollowEnabled",
                        # POND_ELEVATION_BUILD_LAKES_RUN_DEEP (2026-10-15): its live rows are northstar/deep_lake_proof.py (run on
                        # request with the bridge), not yet a toggle chain
                        "deepBedsEnabled",
                        # PIT_RAMP_BUILD_STAIRS_BEAT_LADDERS (2026-10-14): its live rows are owed on the item, not yet a
                        # toggle chain
                        "pitRampsEnabled",
                        # DIG_COST_TUNE_DEEP_IS_A_MEGAPROJECT (2026-10-17): the dig cost curve; offline in SelfTest
                        # DeepDig_cost_curve_numbers_measured, its live row is the P10 walk's dig (FLOWWORKS_DEPTH_REBUILD_ONE_BIG_DIG)
                        "digCostRisesWithDepth",
                        # DIG_ROCK_TUNE_STONE_FIGHTS_BACK (2026-10-16): digging rock takes longer and drops chunks; no live
                        # toggle chain yet (the rows are owed on the item)
                        "digRockGroundEnabled", "digRockChunksEnabled",
                        # PIT_DEEPSTONE_BUILD_DIGGING_FINALLY_PAYS (2026-10-23): superdeep chunk roll draws the deep stone; offline in
                        # SelfTest DeepStone_superdeep_strikes_and_stable_pick; live rows northstar/deep_stone_live.py (owed, A2)
                        "digDeepStoneEnabled",
                        # DIG_SPOIL_BUILD_GRAVEL_PAYS_ITS_WAY + PIT_DIG_FIX_SAND_SLIDES_BACK_IN (2026-10-25): offline in SelfTest
                        # GroundClassChecks; live rows northstar/gravel_live.py (owed)
                        "sandMudSlidesBackEnabled", "digSpoilEnabled", "fillCostsSpoilEnabled", "mineGravelEnabled",
                        "gravelRecipesEnabled",
                        # ICE_DIG_BUILD_CRUSHED_ICE_MELTS_DOWN (2026-10-25): chain ice_dig_crushed_ice; live rows
                        # northstar/gravel_live.py (owed)
                        "iceDigEnabled",
                        # LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS (2026-10-16; absorbed into LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD): the cell readout's depth/litres line is UI text
                        # read by eye (review map station pond_bed); no live toggle chain yet
                        "mouseoverDepthEnabled",
                        # the liquid-kit section, registered in site_spec 2026-10-15 (they were scribed
                        # all along but missing from the registry): no live row flips them yet
                        "fluidResidueEnabled", "hotLiquidEnabled", "liquidBathRecipesEnabled", "liquidReactionsEnabled",
                        # HOSE_JOINTS_REDESIGN_PUMP_TOO_PUNY / FLOWWORKS_WATERBODY_DIAGNOSE_SOIL_THROW (site_spec 2026-10-16):
                        # art/diagnostic switches, no live row flips them yet
                        "pipeLinksIntoMachines", "joinFittings", "waterBodyTypeFlipFixEnabled",
                        # RIVERCOLORS_MERGE_RAINBOW_JOINS_THE_FLOW (2026-10-16): the planet-map river gradient; what it
                        # paints is read by eye on the world map (the old mod's script had no live row for it either)
                        "riverColorsEnabled",
                        # TRENCH_COVER_BUILD_SANDBAGS_MADE_OF_DIRT / PIT_ACCESS_BUILD_LADDERS_CLIMBING_JUMPS /
                        # PIPE_ENDS_BUILD_MEET_IN_THE_MIDDLE (built 2026-10-18, registered in site_spec by the F2 settings
                        # audit): their live rows are owed on the items (A1-A5), not yet a toggle chain
                        "trenchCoverEnabled", "trenchAiAvoidsCages", "portableLadderEnabled", "climbingGearEnabled",
                        "pitJumpLandsSafe", "pitTeleportLandsSafe", "pitFreeTravelEnabled", "reachSeesWallsAndCliffs", "pitRescueLadderEnabled", "pipesUnderToCentre",
                        # DEEP_WATER_BUILD_REFUSED_BY_LIGHT_AFFORDANCE (2026-10-25): live rows owed on the item
                        "buildInDugWaterEnabled",
                        # registered 2026-10-19 (settings audit catch-up): wall climb, raider trench, swim, water mend. Live
                        # rows are owed on their items; not yet a toggle chain
                        "wallClimbEnabled", "raidersMayClimbWalls", "wallClimbAutoRoute", "raidersCarryClimbingGear",
                        "raiderTrenchEnabled", "raiderJumpsEnabled", "raiderLaddersEnabled", "raiderFillEnabled",
                        # FLOWWORKS_RAIDERS_BUILD_LADDER_FOR_FALLEN (2026-11-16): its live row is sc_fetch_fallen, not a toggle chain
                        "raiderFetchFallenEnabled",
                        # the water look's wet ground and ripple light (registered in site_spec 2026-11-21): looks, read by the
                        # water look checks and by eye; no live toggle chain
                        "pitWaterWetGroundEnabled", "pitWaterRippleLightEnabled",
                        "deepSwimEnabled", "swimOpenWaterEnabled", "humanlikesSwim", "mechanoidsSink", "animalsAvoidDeepWater",
                        "tiredSwimmersHeadForShore", "deepSwimJoyEnabled", "shallowWaterDrowningEnabled",
                        "waterBodyMendsEnabled", "fishRollOnGrowth", "fishReturnOnRefill", "fishingZoneReturnOnRefill",
                        "waterBodySplitEnabled", "waterPlantGraceEnabled", "freezeCountMendEnabled",
                        # WET_FOXHOLE_BUILD_COLD_FEET_SHAKY_AIM (c414cbc02): its live rows are northstar/wet_costs_live.py, not a toggle chain
                        "deepWaterAimPenalty", "wetFeelsColder", "swimmersCannotShoot",
                        # RM_SuspensionSettings registered 2026-10-19 (SETTINGS_REGISTRY_FILL_FOUR_SECTIONS_UNSEEN): the suspension
                        # items' live rows are owed on them (B4); not yet a toggle chain
                        "suspensionBridgesBuildable", "suspensionWeightCollapse", "suspensionAnchorLossFalls",
                        "vanillaBridgeRefusedOverDug", "suspensionOwnPeopleFall", "grateFirePasses", "grateDrainsSpills",
                        "suspensionWalkUnder", "sunkenBridges", "suspensionOverWater", "suspensionOverSea",
                        "floodsDamageLightBridges",
                        # RM_DrawbridgeSettings registered 2026-10-20 (DRAWBRIDGE_BUILD_MOAT_WITH_MANNERS): its live rows are
                        # northstar/drawbridge_proof.py (owed to its first live run), not yet a toggle chain
                        "drawbridgesEnabled", "raidsBringPlanks",
                        # DRAWBRIDGE_BUILD_ONE_DRAG_DOES_IT_ALL (2026-10-25): the drag's gates; ONE_DRAG_PACKAGE reads it default-on
                        "gatesWithDrag",
                        # PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 1 (2026-10-21): live rows owed on the item (L2), not yet a
                        # toggle chain
                        "lineCrossingRulesEnabled",
                        # PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 4 (2026-10-21): pipe poles need GSS; live rows owed (L2)
                        "pipePolesEnabled",
                        # review 5.1 (2026-10-26): the sheet-overflow and ladder-parity sections joined the settings
                        # table; their live proofs (sheet_overflow_proof.py, the ladder items) are not toggle chains yet
                        "sheetOverflowEnabled", "spillFromPumps", "spillFromRain", "spillFromFloods", "spillFromFillIn",
                        "spillFromGravity", "cropsDrownEnabled", "irrigateEnabled", "pawnEffectsEnabled",
                        "putsOutFireEnabled", "otherLiquidsSpillEnabled", "fuelSpillsBurnEnabled",
                        "ladderNoKeys", "raiderTakeLadders", "breachRepairEnabled", "ladderOverWalls",
                        # SITE_SPEC_WIRE_TOWER_COST_KEY (2026-10-31): the coverage audit found these Scribed bools missing
                        # from the table (raider fill-line cap, owner ruling 3c4a9ba173; the deep-water look); no chain yet
                        "raiderFillLineFollowsDigCap", "deepWaterTintEnabled",
                        # RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK: offline FuelFire_chemfuel_ignition_blast_*;
                        # live northstar/live_chemfuel_blast.py (Explosive Knockback throws), not yet a toggle chain
                        "chemfuelIgnitionBlastEnabled",
                        # RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH (b049a7c95a): offline LadderWeight_*
                        # C# cases (RM_LadderWeightMath), not yet a toggle chain
                        "ladderWeightLimitOn", "ladderWeightCountsCarried", "ladderHeavyCreaturesTry",
                        # melee across a pit edge needs reach: live northstar/pit_melee_reach_live.py and
                        # concept_scenes.py's melee scene; stepped pit relief (52182cca96): a look; neither a toggle chain yet
                        "pitLipMeleeDeniedEnabled", "pitSteppedReliefEnabled",
                        # FlowWorks 0.2.0 bars (table caught up 2026-12-05): their live reads are concept scenes
                        # (scene_reel_deployed, scene_drawbridge_shores, scene_canal_film_crops, scene_pipe_down_pit_wall, scene_dig_controls, scene_water_based_damp), not toggle chains
                        "reelFeedHidesUnderArt", "cleanShores", "canalFilmEnabled", "buriedPipeEnabled", "unifiedDigControlsEnabled", "pipeFollowsPitEnabled", "poolIntakeEnabled", "pourSpreadEnabled", "rainCollectionEnabled", "tankGaugeEnabled", "liquidPickerEnabled", "networkMonitorEnabled", "fountainEnabled", "fountainMotionEnabled", "waterBasedDampOnlyEnabled"]
# KNOWN_GOOD_BUILD_SKIP_UNCHANGED_PASS (modcheck/gate.py): what these chains read beyond their code and the game. A chain
# that shells out or reads files and declares nothing is never skipped by the known-good gate; a declaration must name
# EVERYTHING the chain reads (it replaces the gate's read scan). The C# SelfTest: the sources it compiles and the runner
# script. A driver_rows_at reader: the mod hash those results are keyed on, the result files, and the drivers' code
# (driver_rows_reusable compares driver manifests).
GATE_SELFTEST_INPUTS = ["Source/**/*.cs", "Source/**/*.csproj", "@closure:selftest_flowworks_stock.py"]
GATE_READER_INPUTS = ["@mod_hash", "?northstar/*.py"] + ["?northstar/" + _g for _g in DRIVER_RESULTS]
for _name in ("rivers_switch_flips", "flow_door_facing", "ladder_hung_on_wall", "flow_map_controls",
              "flow_map_controls_six", "hose_switch_flips", "pipe_looks", "container_styles"):
    suite.chain_inputs[_name] = list(GATE_SELFTEST_INPUTS)
for _name in ("limitless_endless", "ladder_rails_raise_lower", "pit_travel_fly_jump_float", "ice_dig_crushed_ice",
              "dig_fill_shovel_hours", "pump_ports_one_per_side", "water_ladder_silt", "deep_water_swims",
              "pit_access_gear_ladders", "wall_scaling_gear", "suspension_bridges_and_covers", "pipes_meet_centre",
              "thirst", "sprinklers", "drawbridges", "lines", "player_missions", "canal_overflow",
              "droid_dig", "pit_exposure", "pit_floor_ladder", "pit_floor_ground"):
    suite.chain_inputs[_name] = GATE_SELFTEST_INPUTS + GATE_READER_INPUTS
suite.chain_inputs["trench_cover_and_raiders"] = (["Source/**/*.cs", "Source/**/*.csproj",
                                                   "@closure:selftest_flowworks_trench_cover.py"]
                                                  + GATE_READER_INPUTS)
suite.chain_inputs["hose_offline"] = []      # validation_hose_offline: its code and data literals are in the slice

for _src in (EXT.suite, RIV.suite):
    for _name, _fn in _src.chains:
        suite.chains.append((_name, _fn))
        if _name in _src.chain_caps:
            suite.chain_caps[_name] = _src.chain_caps[_name]
        if _name in _src.chain_inputs:          # targeting.changed and the known-good gate read them from this suite
            suite.chain_inputs[_name] = list(_src.chain_inputs[_name])
        if _name in _src.offline_chains:
            suite.offline_chains.add(_name)

# TESTQ_SWEEP_WIRE_FLOWWORKS_DRIVERS / FLOWWORKS_LIVE_ROWS_REMEASURE_STALE_HASH: the external drivers whose result files the
# reader chains above take their rows from (driver_rows_at, latest_core_result, the proof_hose reader). `modcheck run
# --drivers on` (the SteveDesktop worker) runs each, before the chains, when one of its chains is selected
# (Utils/modcheck/drivers.py), so a sweep measures those rows at the mod hash instead of reading UNMEASURED. Order is
# deliberate: thirst then sprinklers on the run's own map (they shared a map in the desk runs of 2026-10-22), then the
# --fresh-map drivers; live_session B2,B4 on the trench driver's map. v2 loads the calm saved test site
# (RM_TestSite_calm_v3, on all three SteveDesktop games since; read 2026-12-15) instead of a fresh random map, which
# can hold sleeping mechanoids and gives a verdict partly of the map's luck (lessons 20261215T022031Z, 20261215T063254Z);
# on ArchBig 2026-12-15 both runs on the calm site read X10_canal_fire PASS (full suite 376 s, phase X alone 139 s).
# Thirst T15R stays opt-in and is left out.
# timeout_s is the wall a driver may take AND what testq reserves for it (a targeted job's timeout is sized from it;
# a driver whose timeout exceeds the budget left is never started): keep it near 1.5-3x the observed worst, not padded.
# TESTQ_SIZING_FIX_DRIVER_BUDGET_FROM_PLAN, measured started->ended in the result JSONs: thirst_live full 26-row runs
# took 1090 / 897 / 823 s (SteveDesktop 2026-10-26) and 807 / 849 / 855 s (desk 2026-10-17) -> 1800; sprinkler_live
# took 27 / 54 / 37 s (SteveDesktop 2026-10-26), 203 s worst (2026-10-22 belt) -> 600.
suite.live_drivers = [
    {"name": "thirst_live", "script": "northstar/thirst_live.py", "args": ["--site", "150,130", "--log", "@player_log"],
     "chains": ["thirst"], "timeout_s": 1800},
    {"name": "sprinkler_live", "script": "northstar/sprinkler_live.py", "args": ["--origin", "120,140"],
     "chains": ["sprinklers", "thirst"], "timeout_s": 600},           # it also measures thirst T21/T22 (DRIVER_OF)
    {"name": "drawbridge_proof", "script": "northstar/drawbridge_proof.py", "args": ["--origin", "140,140", "--fresh-map"],
     "chains": ["drawbridges"], "timeout_s": 1200},
    {"name": "lines_proof", "script": "northstar/lines_proof.py", "args": ["--origin", "30,30", "--fresh-map"],
     "chains": ["lines"], "timeout_s": 900},
    {"name": "suspension_bridge_proof", "script": "northstar/suspension_bridge_proof.py",
     "args": ["--origin", "140,140", "--fresh-map"], "chains": ["suspension_bridges_and_covers"], "timeout_s": 1200},
    {"name": "trench_cover_proof", "script": "northstar/trench_cover_proof.py", "args": ["--origin", "120,120", "--fresh-map"],
     "chains": ["trench_cover_and_raiders"], "timeout_s": 900},
    {"name": "live_session_B2_B4", "script": "northstar/live_session.py", "args": ["--only", "B2,B4", "--no-owner-save"],
     "chains": ["limitless_endless", "pit_access_gear_ladders", "pit_travel_fly_jump_float"], "timeout_s": 1500},
    {"name": "validation_v2_live", "script": "northstar/validation_v2.py", "args": ["--live"],
     "chains": ["core_live_rows"], "timeout_s": 1500},
    {"name": "mission_fixture_probe", "script": "northstar/mission_fixture_probe.py", "args": ["--fresh-map"],
     "chains": ["player_missions"], "timeout_s": 1200},
    {"name": "proof_hose_live", "script": "northstar/proof_hose.py", "args": ["--live"],
     "chains": ["hose_live_rows"], "timeout_s": 1500},
    # CANAL_OVERFLOW_BUILD_EVERY_PUDDLE_AUDITED: belt runs 2026-10-22 took ~11 and ~13 min started->noted (13 rows + perf,
    # row K polls up to 2 x 24,000 ticks) -> 1800.
    {"name": "sheet_overflow_proof", "script": "northstar/sheet_overflow_proof.py", "args": ["--origin", "30,30", "--fresh-map"],
     "chains": ["canal_overflow"], "timeout_s": 1800},
    # DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL row 3: fresh map (~3-5 min) + two pawns + at most 15,000 ticks of digging -> 1200.
    {"name": "droid_dig_live", "script": "northstar/droid_dig_live.py", "args": ["--origin", "40,40", "--fresh-map"],
     "chains": ["droid_dig"], "timeout_s": 1200},
    # PIT_TEMPERATURE_SOFTENING_1: a fresh map (up to 8 re-rolls for a desert, ~70 s each; no desert = one UNMEASURED
    # SITE row, never a forest judged as a desert) + a site + 15 game hours sampled hourly; the desk runs took ~12 min
    # (2026-11-11) -> 1800.
    {"name": "pit_exposure_live", "script": "northstar/pit_exposure_live.py", "args": ["--fresh-map", "--rolls", "8",
     "--interaction", "ReduceResistance"],   # wardens work every prisoner, as a player sets them (ordinary use)
     "chains": ["pit_exposure"], "timeout_s": 1800},
    # RIMMANDRAKE_FIX_PIT_FLOOR_TINT_PAST_TWO_M_DRAWS_ONE_COLOUR: five 3x3 pits dug by bridge calls on the loaded map + ten
    # captures; the sitting's runs took 14-20 s (2026-11-22) -> 300.
    {"name": "pit_floor_ladder_live", "script": "northstar/pit_floor_ladder_live.py", "args": [],
     "chains": ["pit_floor_ladder"], "timeout_s": 300},
    # RIMMANDRAKE_DARKEN_PIT_FLOOR_BELOW_GROUND_SLATE_DRAWS_BRIGHTER: eighteen 3x3 pits on nine ground patches + eighteen captures;
    # the sitting's run took about 40 s (2026-11-23) -> 300, a hang guard.
    {"name": "pit_floor_ground_live", "script": "northstar/pit_floor_ground_live.py", "args": [],
     "chains": ["pit_floor_ground"], "timeout_s": 300},
    # RIVER_CHAINS_WIRE_SWEEP_TO_RIVER_SITE: the river chains need a map with a river (they ran on AridShrubland). The
    # river site replaces the current map, so it is settled on demand by the FIRST river chain, which the composition
    # above puts after every other chain. toggle_river_steam's biome-gate half
    # (river cells, no vent) runs on the river site too, moved last below; its ON/OFF half needs a Pyrelands map
    # (the chain toggle_river_steam_pyrelands below) runs on the same site re-tiled to the Pyrelands biome.
    {"name": "river_site", "script": "northstar/river_site.py", "args": [], "stage": "chain",
     "chains": ["works", "current", "swept", "placer", "placer_flood", "taken_by_land", "toggle_river_steam"], "timeout_s": 900},
    # RIVER_STEAM_BUILD_PYRELANDS_SWEEP_SITE: river_site.py --biome re-tiles the chosen river tile to the Pyrelands (an
    # edit of the existing world's tile, the way biome_site.retile does; no worldgen) before it founds and generates the map.
    {"name": "river_site_pyrelands", "script": "northstar/river_site.py", "args": ["--biome", "RM_Pyrelands"],
     "stage": "chain", "chains": ["toggle_river_steam_pyrelands"], "timeout_s": 900},
]


def _on_river_site(fn, entry):
    import functools

    @functools.wraps(fn)
    def chain(t):
        if getattr(t, "session", None) is None:
            return fn(t)    # the offline declaration probe (targeting.catalogue walks every chain): no game, no site
        _mc = os.path.join(os.path.dirname(HERE), "Utils", "modcheck")
        if _mc not in sys.path:
            sys.path.insert(0, _mc)
        import drivers as _DRV  # noqa: E402
        rec = _DRV.once(HERE, entry)
        if rec is not None and rec["status"] != "RC0":
            print("[FlowWorks] river_site %s rc=%s: the river chains run on the current map: %s"
                  % (rec["status"], rec["rc"], rec["tail"][-300:].replace("\n", " | ")), file=sys.stderr)
        return fn(t)
    return chain


_RIVER = [_d for _d in suite.live_drivers if _d.get("stage") == "chain"][0]
suite.chains = [(_n, _on_river_site(_f, _RIVER) if _n in _RIVER["chains"] else _f) for _n, _f in suite.chains]
# toggle_river_steam lives in the extension suite, ahead of the river chains; it settles the river site, so it goes last.
suite.chains = ([_c for _c in suite.chains if _c[0] != "toggle_river_steam"]
                + [_c for _c in suite.chains if _c[0] == "toggle_river_steam"])


@suite.chain("toggle_river_steam_pyrelands")
def toggle_river_steam_pyrelands(t):
    """RIVER_STEAM_BUILD_PYRELANDS_SWEEP_SITE: the ON/OFF half of RIVER_STEAM_ANIMATION_1 on a Pyrelands river map
    (RiverSteamBiomeExtension present). Same staging and counters as toggle_river_steam (extensions.py), which on a
    non-steam river site can only prove the biome gate. UNMEASURED naming the biome when the map is not Pyrelands."""
    x0, z0 = EXT._prep_plot(t, "C")
    EXT._stage(t, "jawa/set_terrain_batch", ops="WaterMovingShallow:%s" % EXT._rect(x0 + 4, z0 + 6, 8, 1))
    s0 = EXT._steam(t, "rescan", strict=False)
    if "ext" not in s0:
        why = "ProofSteam unread on this map: %r" % s0
    elif s0["ext"] != "True":
        why = "biome %s carries no RiverSteamBiomeExtension; this chain needs a Pyrelands river map (RM_Pyrelands)" % s0.get("biome")
    else:
        why = None
    with EXT._unmeasured_if(t, why, "river_steam_on", toggle="riverSteamEnabled"):
        t.wait_ticks(300)
        s1 = EXT._steam(t)
        if t._guard():
            EXT._expect((s1["vents"] or 0) > 0, "a steam biome with %s river cells has no vent: %s" % (s1["river"], s1))
            if (s1["due"] or 0) > 0 and not s1["thrown"]:
                raise ExpectationFailed("UNMEASURED: every vent is fogged (due %s, thrown 0)" % s1["due"])
            EXT._expect((s1["thrown"] or 0) > 0, "no steam ribbon in 300 ticks with riverSteamEnabled ON: %s" % s1)
    with EXT._unmeasured_if(t, why, "river_steam_off", toggle="riverSteamEnabled"):
        with EXT._setting(t, "riverSteamEnabled", False):
            EXT._steam(t, "rescan")
            t.wait_ticks(300)
            s2 = EXT._steam(t)
            if t._guard():
                EXT._expect(s2["due"] == 0 and s2["thrown"] == 0, "steam with riverSteamEnabled OFF: %s" % s2)


_PYRE = [_d for _d in suite.live_drivers if _d.get("name") == "river_site_pyrelands"][0]
suite.chains = [(_n, _on_river_site(_f, _PYRE) if _n in _PYRE["chains"] else _f) for _n, _f in suite.chains]
# it replaces the map like the river site does, so it runs after the river-site chains
suite.chains = ([_c for _c in suite.chains if _c[0] != "toggle_river_steam_pyrelands"]
                + [_c for _c in suite.chains if _c[0] == "toggle_river_steam_pyrelands"])
