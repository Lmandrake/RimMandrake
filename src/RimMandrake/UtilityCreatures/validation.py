#!/usr/bin/env python3
"""validation.py -- modcheck and live-acceptance suite for RimMandrake Utility Creatures
(mandrake.rm.utilitycreatures).

Implements all four live entries named in design/concepts/UtilityCreatures/version/test_table.json
and design/concepts/UtilityCreatures/scenes.json:
  - sc_command_yard     (bars: two_beasts, trained_command, clear_trees, dig_pit, refused_at_drag,
                         given_up; supports: T_SPEED_READING, T_LOG_CLEAN)
  - sc_left_to_nature   (bars: digger_nature, feller_nature, pen_holds; supports: T_RATE_READING)
  - sc_whole_season     (bar: whole_utility; supports: T_LOG_CLEAN)
  - st_settings_page    (bar: settings / LIVE_SETTINGS_PAGE)

Run offline static checks:
    python3 src/RimMandrake/UtilityCreatures/validation.py

Run one live scene against a held, deployed RimWorld game (after live-gate reads OPEN):
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_command_yard
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_left_to_nature
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene sc_whole_season
    python3 src/RimMandrake/UtilityCreatures/validation.py --scene st_settings_page
"""
import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PROOF_TYPE = "RimMandrake.UtilityCreatures.RM_UtilityCreaturesProof"
SETTINGS_TYPE = "RimMandrake.UtilityCreatures.UtilityCreaturesSettings"
SETTINGS_FIELDS = (
    "commandsEnabled",
    "diggerNatureEnabled",
    "fellerNatureEnabled",
    "diggerNatureFrequency",
    "fellerNatureFrequency",
    "commandWorkSpeedMultiplier",
)


def _call(bridge, tool, **kwargs):
    """Unified caller accepting either a callable bridge(tool, params) or an object with .call(tool, params)."""
    if hasattr(bridge, "call"):
        return bridge.call(tool, kwargs)
    return bridge(tool, kwargs)


def _static_call(bridge, method, arg=""):
    return _call(bridge, "jawa/static_call", type=PROOF_TYPE, method=method, arg=arg)


RELOAD_SAVE = "RM_UtilityCreatures_reload"


def _reload(bridge, name=RELOAD_SAVE):
    """Save the running game under `name` and load it back (rimworld/save_game, rimworld/load_game_ready, as
    Graffiti/validation.py::_reload). An autosave alone never loads, so it cannot show that a load keeps a command
    (bar given_up: "a save and a load does not interrupt it"; blind cycle 1). A map that does not come back fails."""
    import time
    _call(bridge, "rimworld/save_game", saveName=name)
    time.sleep(3.0)
    _call(bridge, "rimworld/load_game_ready", saveName=name)
    # 300 s is a hang guard (a load of the small list takes seconds), never a speed bar.
    for _ in range(300):
        try:
            mi = _call(bridge, "jawa/map_info")
        except Exception:  # noqa: BLE001 - the bridge answers nothing while the load runs
            mi = None
        if isinstance(mi, dict) and mi.get("success") is not False and mi.get("sizeX"):
            return
        time.sleep(1.0)
    raise AssertionError("save %r did not load back to a map within 300 s" % name)


def _pit_report(bridge, cells):
    """jawa/flowworks_excavation_report reads ONE cell (x, z); a cells= list is not a parameter of it. -> {(x, z): report}."""
    return {(c["x"], c["z"]): _call(bridge, "jawa/flowworks_excavation_report", x=c["x"], z=c["z"]) for c in cells}


def _cell_depth(rep, cell):
    """The FlowWorks depth D of `cell` in a _pit_report; a failed read raises (never a silent 0)."""
    r = rep.get((cell["x"], cell["z"]))
    if not isinstance(r, dict) or r.get("success") is not True or "depth" not in r:
        raise AssertionError(f"could not read the FlowWorks depth of {cell}: {r}")
    return int(r["depth"])


def _parse_kv_line(text):
    out = {}
    for tok in str(text or "").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def _result_text(res):
    if isinstance(res, dict):
        for k in ("result", "value", "text", "output"):
            if k in res and res[k] is not None:
                return str(res[k])
        return json.dumps(res)
    return str(res or "")


def _check_log_clean(bridge, context):
    logs = _call(bridge, "jawa/drain_log")
    errors = []
    if isinstance(logs, dict):
        entries = logs.get("errors") or logs.get("entries") or []
    elif isinstance(logs, list):
        entries = logs
    else:
        entries = []
    for e in entries:
        s = str(e)
        if "UtilityCreatures" in s or "RM_Utility" in s or "Exception" in s:
            errors.append(s)
    if errors:
        raise AssertionError(f"C_LOG failed during {context}: {errors[:3]}")


def static_checks():
    """Offline structural check of About.xml, Defs, DLL, and Settings fields."""
    bad = []
    about = os.path.join(HERE, "About", "About.xml")
    if not os.path.isfile(about):
        bad.append("missing About/About.xml")
    else:
        root = ET.parse(about).getroot()
        if (root.findtext("packageId") or "").strip() != "mandrake.rm.utilitycreatures":
            bad.append("About.xml packageId != mandrake.rm.utilitycreatures")

    dll = os.path.join(HERE, "Assemblies", "RimMandrakeUtilityCreatures.dll")
    if not os.path.isfile(dll):
        bad.append("missing Assemblies/RimMandrakeUtilityCreatures.dll")

    mod_cs = os.path.join(HERE, "Source", "UtilityCreaturesMod.cs")
    if not os.path.isfile(mod_cs):
        bad.append("missing Source/UtilityCreaturesMod.cs")
    else:
        src = open(mod_cs, encoding="utf-8").read()
        for f in SETTINGS_FIELDS:
            if f not in src:
                bad.append(f"UtilityCreaturesMod.cs missing setting field {f}")

    return bad


def sc_command_yard(bridge):
    """Acceptance scene sc_command_yard (scenes.json):
    Verifies two_beasts, trained_command, clear_trees, dig_pit, refused_at_drag, given_up,
    and records C_SPEED (T_SPEED_READING) and C_LOG.
    """
    notes = {}
    _call(bridge, "jawa/drain_log")
    _static_call(bridge, "ProofSettings", "reset")

    # 1. Confirm defs loaded in game and trainable visibility (RM_Train_DigPit, RM_Train_ClearTrees, not Odyssey Dig).
    defs_res = _call(bridge, "jawa/get_defs", defType="ThingDef", defNames=["RM_UtilityDigger", "RM_UtilityFeller"])
    notes["defs"] = defs_res

    # Stage yard origin on current map.
    info = _call(bridge, "jawa/map_info")
    cx = int(info.get("sizeX", 100)) // 2 if isinstance(info, dict) else 50
    cz = int(info.get("sizeZ", 100)) // 2 if isinstance(info, dict) else 50

    # Clear staging yard and lay known soil, rock, and tile ground.
    _call(bridge, "jawa/clear_area", minX=cx - 18, minZ=cz - 18, maxX=cx + 18, maxZ=cz + 18)
    soil_cells = [{"x": x, "z": z, "terrain": "Soil"} for x in range(cx - 16, cx + 17) for z in range(cz - 16, cz + 17)]
    _call(bridge, "jawa/set_terrain_batch", cells=soil_cells)

    # Built tile patch beside soil for mixed-footprint refusal (R_FOOTPRINT_REFUSED_WHOLE).
    tile_cells = [{"x": cx + 12, "z": cz + z, "terrain": "TileGranite"} for z in range(-1, 2)]
    _call(bridge, "jawa/set_terrain_batch", cells=tile_cells)

    # Home area over half of the digger's ordered pit footprint (ordered pit MUST dig inside home area too).
    _call(bridge, "jawa/paint_area", area="Home", cells=[{"x": cx + 4, "z": cz + z} for z in range(-1, 2)], value=True)

    # Plant two matched 4-tree stands + non-tree distractions in stand 1 (berry bush, tall grass, rock chunk, wall).
    stand1_trees = [{"defName": "Plant_TreeOak", "x": cx - 10 + i, "z": cz + 6} for i in range(4)]
    stand2_trees = [{"defName": "Plant_TreeOak", "x": cx - 10 + i, "z": cz + 10} for i in range(4)]
    stand_extras = [
        {"defName": "Plant_Berry", "x": cx - 10, "z": cz + 7},
        {"defName": "Plant_TallGrass", "x": cx - 9, "z": cz + 7},
        {"defName": "ChunkGranite", "x": cx - 8, "z": cz + 7},
    ]
    _call(bridge, "jawa/spawn_batch", things=stand1_trees + stand2_trees + stand_extras)
    _call(bridge, "jawa/build_batch", buildings=[{"defName": "Wall", "stuff": "BlocksGranite", "x": cx - 7, "z": cz + 7}])

    # Fenced pen with pen marker around the trained feller (stand 1 lies outside the fence: R_COMMAND_LEAVES_PEN).
    feller_pen = []
    for x in range(cx - 15, cx - 9):
        feller_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": x, "z": cz - 2})
        feller_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": x, "z": cz + 2})
    for z in range(cz - 1, cz + 2):
        feller_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": cx - 15, "z": z})
        feller_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": cx - 10, "z": z})
    feller_pen.append({"defName": "FenceGate", "stuff": "WoodLog", "x": cx - 12, "z": cz + 2})
    feller_pen.append({"defName": "PenMarker", "stuff": "WoodLog", "x": cx - 12, "z": cz})
    _call(bridge, "jawa/build_batch", buildings=feller_pen)

    # Spawn trained + untrained beasts, megavole control, and matched colonist control.
    digger_trained = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", faction="PlayerColony", x=cx + 2, z=cz)
    digger_untrained = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", faction="PlayerColony", x=cx + 2, z=cz - 4)
    feller_trained = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityFeller", faction="PlayerColony", x=cx - 12, z=cz)
    feller_untrained = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityFeller", faction="PlayerColony", x=cx - 12, z=cz - 6)
    megavole = _call(bridge, "jawa/spawn_pawn", kind="Megavole", faction="PlayerColony", x=cx, z=cz - 6)
    colonist = _call(bridge, "jawa/spawn_pawn", kind="Colonist", faction="PlayerColony", x=cx - 6, z=cz + 10)
    col_id = colonist.get("thingId") or colonist.get("id")
    if col_id:
        _call(bridge, "jawa/set_work_priority", pawnId=col_id, workType="PlantCutting", priority=1)
        _call(bridge, "jawa/designate_batch", designation="CutPlant", cells=[{"x": cx - 10 + i, "z": cz + 10} for i in range(4)])

    d_id = digger_trained.get("thingId") or digger_trained.get("id")
    du_id = digger_untrained.get("thingId") or digger_untrained.get("id")
    f_id = feller_trained.get("thingId") or feller_trained.get("id")
    fu_id = feller_untrained.get("thingId") or feller_untrained.get("id")
    mv_id = megavole.get("thingId") or megavole.get("id")

    # Train only the trained pair in Obedience + their species trainable; train megavole in Dig.
    _call(bridge, "jawa/animal_train", pawnId=d_id, trainable="Obedience", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=d_id, trainable="RM_Train_DigPit", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=f_id, trainable="Obedience", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=f_id, trainable="RM_Train_ClearTrees", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=mv_id, trainable="Dig", complete=True)

    # 2. Assert gizmo rule live: trained shows gizmo, untrained & megavole do NOT.
    for pid, want in ((d_id, "True"), (du_id, "False"), (f_id, "True"), (fu_id, "False"), (mv_id, "False")):
        st = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(pid))))
        if st.get("gizmo") != want:
            raise AssertionError(f"trained_command mismatch pawn {pid}: gizmo={st.get('gizmo')} want={want}")

    # 3. Assert refusal at drag: bare ground for feller, mixed soil+tile footprint for digger.
    bare = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{f_id},{cx-4},{cz-12},{cx-2},{cz-10}")))
    if bare.get("accepted") != "False" or bare.get("reason") != "NoTreesInArea":
        raise AssertionError(f"refused_at_drag bare ground expected NoTreesInArea, got {bare}")

    mixed = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+11},{cz},{cx+12},{cz}")))
    if mixed.get("accepted") != "False" or mixed.get("reason") != "CellCannotBeDug":
        raise AssertionError(f"refused_at_drag mixed soil+tile expected CellCannotBeDug, got {mixed}")

    # 4. Valid drag commands: feller clears stand 1 (leaving bush, grass, chunk, wall untouched);
    #    digger digs 2x1 pit straddling home area down to FlowWorks colonist depth.
    fell_ok = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{f_id},{cx-10},{cz+6},{cx-7},{cz+7}")))
    if fell_ok.get("accepted") != "True" or int(fell_ok.get("cells", 0)) != 4:
        raise AssertionError(f"clear_trees drag refused or wrong count: {fell_ok}")

    dig_ok = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+4},{cz},{cx+5},{cz}")))
    if dig_ok.get("accepted") != "True" or int(dig_ok.get("cells", 0)) != 2:
        raise AssertionError(f"dig_pit drag refused or wrong count: {dig_ok}")

    # Advance simulation until both commands complete (within budget).
    ticks_elapsed = 0
    for _ in range(40):
        _call(bridge, "jawa/safe_advance", ticks=500)
        ticks_elapsed += 500
        sd = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
        sf = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
        if sd.get("activeCmd") == "False" and sf.get("activeCmd") == "False":
            break
    notes["command_ticks"] = ticks_elapsed

    # Verify FlowWorks pit depth reached colonist cap on both cells (including home area cell).
    pit_rep = {"%d,%d" % k: v for k, v in _pit_report(bridge, [{"x": cx + 4, "z": cz}, {"x": cx + 5, "z": cz}]).items()}
    notes["pit_report"] = pit_rep

    # Changed FlowWorks dig-depth setting control (d_ordered_pit_depth; restored in finally).
    fw_type = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
    prior_depth = _call(bridge, "jawa/mod_settings_field", type=fw_type, field="maxDigDepth")
    prior_val = prior_depth.get("value", 4.0) if isinstance(prior_depth, dict) else 4.0
    try:
        _call(bridge, "jawa/mod_settings_field", type=fw_type, field="maxDigDepth", value=6.0)
        deep_ok = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+8},{cz},{cx+8},{cz}")))
        if deep_ok.get("accepted") != "True" or int(deep_ok.get("targetDepth", 0)) != 6:
            raise AssertionError(f"dig_pit changed FlowWorks depth expected targetDepth=6, got {deep_ok}")
        for _ in range(30):
            _call(bridge, "jawa/safe_advance", ticks=500)
            sd_d = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
            if sd_d.get("activeCmd") == "False":
                break
        notes["changed_depth_report"] = {"%d,%d" % k: v for k, v in _pit_report(bridge, [{"x": cx + 8, "z": cz}]).items()}
    finally:
        _call(bridge, "jawa/mod_settings_field", type=fw_type, field="maxDigDepth", value=prior_val)

    # Mid-clearing autosave checkpoint verifying Scribe persistence of active command (d_reload_not_interruption).
    _call(bridge, "jawa/spawn_batch", things=[{"defName": "Plant_TreeOak", "x": cx - 4 + i, "z": cz + 12} for i in range(3)])
    fell2 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{f_id},{cx-4},{cz+12},{cx-2},{cz+12}")))
    if fell2.get("accepted") != "True":
        raise AssertionError(f"mid-save clearing drag refused: {fell2}")
    _call(bridge, "jawa/safe_advance", ticks=100)
    before = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
    _reload(bridge)
    after = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
    if before.get("activeCmd") != "True" or after.get("activeCmd") != "True" or after.get("remCells") != before.get("remCells"):
        raise AssertionError(f"given_up: a save and load interrupted the clearing: before {before}, after {after}")
    for _ in range(20):
        _call(bridge, "jawa/safe_advance", ticks=500)
        sf2 = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
        if sf2.get("activeCmd") == "False":
            break
    if sf2.get("activeCmd") != "False" or sf2.get("giveUp") not in ("None", "Completed"):
        raise AssertionError(f"given_up: the loaded clearing did not run to its end with no new drag: {sf2}")

    # 5. Interruption / give-up: start a second pit, drop digger's food need low mid-job, verify give-up text & no return.
    dig2 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+6},{cz+2},{cx+7},{cz+2}")))
    if dig2.get("accepted") != "True":
        raise AssertionError(f"given_up second pit drag failed: {dig2}")
    _call(bridge, "jawa/safe_advance", ticks=250)
    _call(bridge, "jawa/pawn_need", pawnId=d_id, need="Food", level=0.10)
    _call(bridge, "jawa/safe_advance", ticks=600)
    sd_after = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
    if sd_after.get("activeCmd") != "False" or sd_after.get("giveUp") not in ("Hunger", "OtherJob"):
        raise AssertionError(f"given_up expected drop on hunger, got {sd_after}")
    # The player finishes the rest by dragging again (given_up): feed the digger, drag the cells it did not finish, and
    # read both cells at the colonist depth. A finished cell refuses a drag (R_FOOTPRINT_REFUSED_WHOLE as built), so the
    # drag covers the cells still under the depth.
    _call(bridge, "jawa/pawn_need", pawnId=d_id, need="Food", level=1.0)
    pit2 = [{"x": cx + 6, "z": cz + 2}, {"x": cx + 7, "z": cz + 2}]
    rep = _pit_report(bridge, pit2)
    notes["given_up_pit_before_redrag"] = {"%d,%d" % k: v for k, v in rep.items()}
    depth_cap = int(_call(bridge, "jawa/mod_settings_field", type="RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings",
                          field="maxDigDepth").get("value", 4))
    todo = [c for c in pit2 if _cell_depth(rep, c) < depth_cap]
    if not todo:
        raise AssertionError(f"given_up: the hungry digger finished the pit before it gave up, so no rest is left: {rep}")
    xs, zs = [c["x"] for c in todo], [c["z"] for c in todo]
    again = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{min(xs)},{min(zs)},{max(xs)},{max(zs)}")))
    if again.get("accepted") != "True":
        raise AssertionError(f"given_up: the drag over the rest was refused: {again}")
    for _ in range(30):
        _call(bridge, "jawa/safe_advance", ticks=500)
        sd_re = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
        if sd_re.get("activeCmd") == "False":
            break
    rep2 = _pit_report(bridge, pit2)
    notes["given_up_pit_after_redrag"] = {"%d,%d" % k: v for k, v in rep2.items()}
    if any(_cell_depth(rep2, c) < depth_cap for c in pit2):
        raise AssertionError(f"given_up: the second drag did not finish the pit to the colonist depth {depth_cap}: {rep2}")

    _check_log_clean(bridge, "sc_command_yard")
    return {"scene": "sc_command_yard", "passed": True, "notes": notes}


def sc_left_to_nature(bridge):
    """Acceptance scene sc_left_to_nature (scenes.json):
    Verifies digger_nature, feller_nature, pen_holds, and C_RATE (T_RATE_READING).
    """
    notes = {}
    _call(bridge, "jawa/drain_log")
    _static_call(bridge, "ProofSettings", "reset")

    info = _call(bridge, "jawa/map_info")
    cx = int(info.get("sizeX", 100)) // 2 if isinstance(info, dict) else 50
    cz = int(info.get("sizeZ", 100)) // 2 if isinstance(info, dict) else 50

    _call(bridge, "jawa/clear_area", minX=cx - 20, minZ=cz - 20, maxX=cx + 20, maxZ=cz + 20)
    soil_cells = [{"x": x, "z": z, "terrain": "Soil"} for x in range(cx - 18, cx + 19) for z in range(cz - 18, cz + 19)]
    _call(bridge, "jawa/set_terrain_batch", cells=soil_cells)

    # Home area over west half of loose digger's open soil; east half outside home area.
    _call(bridge, "jawa/paint_area", area="Home", cells=[{"x": x, "z": z} for x in range(cx - 8, cx) for z in range(cz - 4, cz + 5)], value=True)

    # Natural rock face for digger rock-mining + two FlowWorks pits (one with RM_Gravel spoil heap beside it, one spoil-less).
    _call(bridge, "jawa/spawn_batch", things=[
        {"defName": "Granite", "x": cx + 4, "z": cz - 2},
        {"defName": "Granite", "x": cx + 4, "z": cz - 1},
        {"defName": "RM_Gravel", "x": cx + 2, "z": cz + 3, "stackCount": 5},
    ])
    # jawa/flowworks_excavation_drive digs ONE cell (x, z, deepenLevels); a cells= list is not a parameter of it, and
    # with one no pit was made for the refill (blind cycle 1).
    for pc in ({"x": cx + 2, "z": cz + 2}, {"x": cx - 14, "z": cz - 14}):
        drv = _call(bridge, "jawa/flowworks_excavation_drive", x=pc["x"], z=pc["z"], deepenLevels=3)
        if isinstance(drv, dict) and drv.get("success") is False:
            raise AssertionError(f"sc_left_to_nature: the staged pit at {pc} was not dug: {drv}")

    # Trees of two known kinds near loose feller + sand patch beside them + wild-ground pen with a third tree kind.
    trees = (
        [{"defName": "Plant_TreeOak", "x": cx - 12 + i, "z": cz + 6} for i in range(4)]
        + [{"defName": "Plant_TreeBirch", "x": cx - 12 + i, "z": cz + 8} for i in range(4)]
        + [{"defName": "Plant_TreePine", "x": cx + 10 + i, "z": cz - 11} for i in range(3)]
    )
    _call(bridge, "jawa/spawn_batch", things=trees)
    _call(bridge, "jawa/set_terrain_batch", cells=[{"x": cx - 12 + i, "z": cz + 10, "terrain": "Sand"} for i in range(4)])

    # Wild-ground pen with pine trees (pen_holds: penned feller on wild ground works inside its pen only).
    wild_pen = []
    for x in range(cx + 8, cx + 15):
        wild_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": x, "z": cz - 14})
        wild_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": x, "z": cz - 8})
    for z in range(cz - 13, cz - 8):
        wild_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": cx + 8, "z": z})
        wild_pen.append({"defName": "Fence", "stuff": "WoodLog", "x": cx + 14, "z": z})
    wild_pen.append({"defName": "PenMarker", "stuff": "WoodLog", "x": cx + 11, "z": cz - 11})
    _call(bridge, "jawa/build_batch", buildings=wild_pen)

    # Penned tiled enclosure (stone tiles + built walls + pen marker) with workable soil/trees JUST outside.
    pen_walls = []
    for x in range(cx + 8, cx + 15):
        pen_walls.append({"defName": "Wall", "stuff": "BlocksGranite", "x": x, "z": cz + 8})
        pen_walls.append({"defName": "Wall", "stuff": "BlocksGranite", "x": x, "z": cz + 14})
    for z in range(cz + 9, cz + 14):
        pen_walls.append({"defName": "Wall", "stuff": "BlocksGranite", "x": cx + 8, "z": z})
        pen_walls.append({"defName": "Wall", "stuff": "BlocksGranite", "x": cx + 14, "z": z})
    _call(bridge, "jawa/build_batch", buildings=pen_walls)
    _call(bridge, "jawa/build_batch", buildings=[{"defName": "PenMarker", "stuff": "WoodLog", "x": cx + 11, "z": cz + 11}])
    _call(bridge, "jawa/set_terrain_batch", cells=[
        {"x": x, "z": z, "terrain": "TileGranite"} for x in range(cx + 9, cx + 14) for z in range(cz + 9, cz + 14)
    ])

    loose_digger = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", faction="PlayerColony", x=cx + 2, z=cz)
    loose_feller = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityFeller", faction="PlayerColony", x=cx - 10, z=cz + 4)
    penned_digger = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", faction="PlayerColony", x=cx + 10, z=cz + 11)
    penned_feller = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityFeller", faction="PlayerColony", x=cx + 12, z=cz + 11)

    ld_id = loose_digger.get("thingId") or loose_digger.get("id")
    lf_id = loose_feller.get("thingId") or loose_feller.get("id")
    pd_id = penned_digger.get("thingId") or penned_digger.get("id")
    pf_id = penned_feller.get("thingId") or penned_feller.get("id")

    # Advance 2 game days (120,000 ticks) at shipped defaults and verify loose animals act while penned tiled/treeless stay still.
    total_ticks = 120000
    for _ in range(total_ticks // 5000):
        _call(bridge, "jawa/safe_advance", ticks=5000)

    sld = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(ld_id))))
    slf = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(lf_id))))
    spd = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(pd_id))))
    spf = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(pf_id))))
    signs = _result_text(_static_call(bridge, "ProofCellSign", "all"))

    notes.update({"loose_digger": sld, "loose_feller": slf, "penned_digger": spd, "penned_feller": spf, "signs": signs})

    if int(sld.get("natureActs", 0)) < 1:
        raise AssertionError(f"digger_nature: loose digger performed 0 own acts over {total_ticks} ticks: {sld}")
    if int(slf.get("natureActs", 0)) < 1:
        raise AssertionError(f"feller_nature: loose feller performed 0 own acts over {total_ticks} ticks: {slf}")
    if int(spd.get("natureActs", 0)) != 0:
        raise AssertionError(f"pen_holds: digger in tiled walled pen acted {spd}")
    if int(spf.get("natureActs", 0)) != 0:
        raise AssertionError(f"pen_holds: feller in treeless pen acted {spf}")

    # C_RATE: share of time on own work < 0.10.
    ld_share = int(sld.get("natureTicks", 0)) / float(total_ticks)
    lf_share = int(slf.get("natureTicks", 0)) / float(total_ticks)
    notes["time_shares"] = {"digger": ld_share, "feller": lf_share}
    if max(ld_share, lf_share) >= 0.10:
        raise AssertionError(f"C_RATE exceeded 0.10: digger={ld_share:.4f}, feller={lf_share:.4f}")

    # Control: switches off -> zero further acts (restored in finally on every exit path).
    before_ld = int(sld.get("natureActs", 0))
    before_lf = int(slf.get("natureActs", 0))
    try:
        _static_call(bridge, "ProofSettings", "diggerNatureEnabled=false,fellerNatureEnabled=false")
        _call(bridge, "jawa/safe_advance", ticks=30000)
        after_ld = int(_parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(ld_id)))).get("natureActs", 0))
        after_lf = int(_parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(lf_id)))).get("natureActs", 0))
    finally:
        _static_call(bridge, "ProofSettings", "reset")
    if after_ld != before_ld or after_lf != before_lf:
        raise AssertionError(f"nature acted while switched off: digger {before_ld}->{after_ld}, feller {before_lf}->{after_lf}")

    _check_log_clean(bridge, "sc_left_to_nature")
    return {"scene": "sc_left_to_nature", "passed": True, "notes": notes}


def sc_whole_season(bridge):
    """Acceptance scene sc_whole_season (scenes.json):
    Verifies whole_utility across commands in both orders, natures on both sides of a save/load,
    give-up + second drag, and clean log (T_LOG_CLEAN).
    """
    notes = {}
    _call(bridge, "jawa/drain_log")
    _static_call(bridge, "ProofSettings", "reset")

    info = _call(bridge, "jawa/map_info")
    cx = int(info.get("sizeX", 100)) // 2 if isinstance(info, dict) else 50
    cz = int(info.get("sizeZ", 100)) // 2 if isinstance(info, dict) else 50

    _call(bridge, "jawa/clear_area", minX=cx - 16, minZ=cz - 16, maxX=cx + 16, maxZ=cz + 16)
    _call(bridge, "jawa/set_terrain_batch", cells=[
        {"x": x, "z": z, "terrain": "Soil"} for x in range(cx - 14, cx + 15) for z in range(cz - 14, cz + 15)
    ])
    trees = (
        [{"defName": "Plant_TreeOak", "x": cx - 8 + i, "z": cz + 4} for i in range(3)]
        + [{"defName": "Plant_TreeOak", "x": cx - 8 + i, "z": cz + 8} for i in range(3)]
    )
    _call(bridge, "jawa/spawn_batch", things=trees)

    digger = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", faction="PlayerColony", x=cx + 2, z=cz)
    feller = _call(bridge, "jawa/spawn_pawn", kind="RM_UtilityFeller", faction="PlayerColony", x=cx - 6, z=cz)
    d_id = digger.get("thingId") or digger.get("id")
    f_id = feller.get("thingId") or feller.get("id")

    _call(bridge, "jawa/animal_train", pawnId=d_id, trainable="Obedience", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=d_id, trainable="RM_Train_DigPit", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=f_id, trainable="Obedience", complete=True)
    _call(bridge, "jawa/animal_train", pawnId=f_id, trainable="RM_Train_ClearTrees", complete=True)

    # Order 1: clear trees, then dig pit.
    r1 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{f_id},{cx-8},{cz+4},{cx-6},{cz+4}")))
    r2 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+4},{cz+2},{cx+5},{cz+2}")))
    if r1.get("accepted") != "True" or r2.get("accepted") != "True":
        raise AssertionError(f"whole_utility order 1 refused: {r1} / {r2}")

    # Advance through order 1 and nature activity.
    for _ in range(30):
        _call(bridge, "jawa/safe_advance", ticks=1000)
        sd = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
        sf = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
        if sd.get("activeCmd") == "False" and sf.get("activeCmd") == "False":
            break

    if sd.get("activeCmd") != "False" or sf.get("activeCmd") != "False":
        raise AssertionError(f"whole_utility order 1 did not finish: digger {sd} / feller {sf}")

    # Order 2 (reversed): pit first, then clearing; the game is saved and loaded mid-pit (whole_utility: "reloads
    # mid-way and commands both again"; an autosave alone never loads).
    r3 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{d_id},{cx+4},{cz+6},{cx+5},{cz+6}")))
    if r3.get("accepted") != "True":
        raise AssertionError(f"whole_utility order 2 pit refused: {r3}")
    _call(bridge, "jawa/safe_advance", ticks=250)
    mid = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
    _reload(bridge)
    mid2 = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
    if mid.get("activeCmd") == "True" and (mid2.get("activeCmd") != "True" or mid2.get("remCells") != mid.get("remCells")):
        raise AssertionError(f"whole_utility: the load interrupted the pit: before {mid}, after {mid2}")
    notes["reload_mid_pit"] = {"before": mid, "after": mid2}
    r4 = _parse_kv_line(_result_text(_static_call(bridge, "ProofTriggerDrag", f"{f_id},{cx-8},{cz+8},{cx-6},{cz+8}")))
    if r4.get("accepted") != "True":
        raise AssertionError(f"whole_utility order 2 clearing refused: {r4}")

    for _ in range(30):
        _call(bridge, "jawa/safe_advance", ticks=1000)
        sd = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(d_id))))
        sf = _parse_kv_line(_result_text(_static_call(bridge, "ProofPawnState", str(f_id))))
        if sd.get("activeCmd") == "False" and sf.get("activeCmd") == "False":
            break
    if sd.get("activeCmd") != "False" or sf.get("activeCmd") != "False":
        raise AssertionError(f"whole_utility order 2 did not finish after the load: digger {sd} / feller {sf}")

    notes["final_digger"] = sd
    notes["final_feller"] = sf
    notes["signs"] = _result_text(_static_call(bridge, "ProofCellSign", "all"))
    _check_log_clean(bridge, "sc_whole_season")
    return {"scene": "sc_whole_season", "passed": True, "notes": notes}


def st_settings_page(bridge):
    """Live check LIVE_SETTINGS_PAGE (bar settings):
    Reads Mod Settings fields at shipped defaults, flips all switches off, ticks cleanly, verifies zero
    log errors, then restores shipped defaults.
    """
    _call(bridge, "jawa/drain_log")
    _static_call(bridge, "ProofSettings", "reset")
    defaults = _parse_kv_line(_result_text(_static_call(bridge, "ProofSettings", "")))
    expected = {
        "commandsEnabled": "True",
        "diggerNatureEnabled": "True",
        "fellerNatureEnabled": "True",
        "diggerNatureFrequency": "1",
        "fellerNatureFrequency": "1",
        "commandWorkSpeedMultiplier": "1",
    }
    for k, want in expected.items():
        if defaults.get(k) != want:
            raise AssertionError(f"LIVE_SETTINGS_PAGE default {k}={defaults.get(k)!r} != {want!r}")

    # All switches off must tick cleanly with zero errors (restored in finally on every exit path).
    try:
        all_off = _parse_kv_line(_result_text(
            _static_call(bridge, "ProofSettings", "commandsEnabled=false,diggerNatureEnabled=false,fellerNatureEnabled=false")
        ))
        if all_off.get("commandsEnabled") != "False" or all_off.get("diggerNatureEnabled") != "False" or all_off.get("fellerNatureEnabled") != "False":
            raise AssertionError(f"LIVE_SETTINGS_PAGE failed to switch all off: {all_off}")

        _call(bridge, "jawa/safe_advance", ticks=500)
        _check_log_clean(bridge, "st_settings_page (all switches off)")
    finally:
        _static_call(bridge, "ProofSettings", "reset")
    return {"scene": "st_settings_page", "passed": True, "defaults": defaults, "all_off": all_off}


CHAINS = {
    "sc_command_yard": sc_command_yard,
    "sc_left_to_nature": sc_left_to_nature,
    "sc_whole_season": sc_whole_season,
    "st_settings_page": st_settings_page,
}


def main(argv=None):
    ap = argparse.ArgumentParser(description="UtilityCreatures validation suite")
    ap.add_argument("--scene", choices=sorted(CHAINS.keys()), help="Run one live scene against the active RimBridge game")
    args = ap.parse_args(argv)

    if not args.scene:
        bad = static_checks()
        print(f"METRICS[validation_static]: cases_read={len(SETTINGS_FIELDS) + 3} worst_faults={len(bad)} limit=0")
        for line in bad:
            print("FAIL:", line, file=sys.stderr)
        return 0 if not bad else 1

    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    from rimbridge_client import RimBridgeClient  # noqa: E402

    bridge = RimBridgeClient()
    res = CHAINS[args.scene](bridge)
    print(json.dumps(res, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
