#!/usr/bin/env python3
"""selftest_pyrelands_walk_build.py - offline selftest of Pyrelands's self-contained walk builder and walk_stage.json.

No game, no bridge. Verifies that Pyrelands's walk staging rebuilds cleanly on any host (including SteveDesktop) with no
pre-existing save, stays untuned (zero mod_settings_field writes), stages all 8 stations at fixed coordinates matching
design/concepts/Pyrelands/version/walk_stage.json, and refuses loudly on broken mapgen/fire/ruin-paint reads.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import walk_stage as WS  # noqa: E402
import walk_twins as WT  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def _import_walk_build():
    import walk_build as WB
    return WB


class FakeBridge:
    """In-memory RimBridge fake for walk_build.py: records every call and returns plausible answers."""

    def __init__(self, *, biome="RM_Pyrelands", natural_charred_walls=6, front_fires=10, spark_fires=1,
                 paint_ok=True, save_ok=True, refuse_ash_sign=False):
        self.biome = biome
        self.natural_charred_walls = natural_charred_walls
        self.fire_counts = {"20,20,20,16": front_fires, "60,56,20,16": spark_fires}
        self.paint_ok = paint_ok
        self.save_ok = save_ok
        self.refuse_ash_sign = refuse_ash_sign
        self.calls = []
        self.spawned_pawns = []
        self.placed_signs = []
        self.laid_ash = []
        self.cleared_ash_at = None
        self.advances = []
        self.advanced_at = None
        self.fire_starts = []
        self.plant_clears = []
        self.ethereal_destroys = []
        self.pawns_spawned_at = []
        self.pawn_rotations = []
        self.spawn_batches = []
        self.roof_batches = []
        self.saved = []

    def call(self, tool, **kw):
        idx = len(self.calls)
        self.calls.append((tool, dict(kw)))
        if tool == "jawa/map_info":
            return {"mapId": 1, "tile": 83626, "mapBiome": self.biome, "sizeX": 250, "sizeZ": 250,
                    "outdoorTempNow": 50.2, "season": "PermanentSummer"}
        if tool == "jawa/export_things":
            walls = [{"def": "Wall", "paint": "RM_FE_Charred", "x": 180 + i, "z": 180, "category": "Building"}
                     for i in range(self.natural_charred_walls)]
            return {"success": True, "things": walls}
        if tool == "jawa/static_call":
            method = kw.get("method")
            if method == "ClearAsh":
                self.cleared_ash_at = idx
                return {"success": True, "result": "0"}
            if method == "LayAsh":
                self.laid_ash.append((idx, kw.get("args")))
                return {"success": True, "result": "24"}
            return {"success": True, "result": "ok"}
        if tool == "jawa/safe_advance":
            self.advances.append((idx, int(kw.get("ticks") or 0)))
            self.advanced_at = idx
            return {"success": True, "ticks": kw.get("ticks"), "message": None}
        if tool == "jawa/set_plants":
            for op in str(kw.get("ops") or "").split(";"):
                if op.startswith("CLEAR:"):
                    self.plant_clears.append((idx, tuple(int(v) for v in op[6:].split(","))))
            return {"success": True}
        if tool == "jawa/destroy_batch":
            if "Ethereal" in str(kw.get("categories") or ""):
                self.ethereal_destroys.append((idx, str(kw.get("rects") or "")))
            return {"success": True}
        if tool == "jawa/spawn_pawn":
            self.pawns_spawned_at.append(idx)
            self.spawned_pawns.append(dict(kw))
            return {"success": True, "pawns": [{"id": "Pawn_%d" % idx}]}
        if tool == "jawa/set_pawn_rotation":
            self.pawn_rotations.append(dict(kw))
            return {"success": True, "applied": 1}
        if tool == "jawa/set_roof_batch":
            self.roof_batches.append((idx, str(kw.get("ops") or "")))
            return {"success": True}
        if tool == "jawa/spawn_batch":
            self.spawn_batches.append((idx, str(kw.get("ops") or ""), str(kw.get("stuff") or "")))
            return {"success": True}
        if tool == "jawa/paint_building":
            cells = [c for c in str(kw.get("cells") or "").split(";") if c]
            if not self.paint_ok:
                return {"success": False, "painted": 0, "verified": 0}
            return {"success": True, "painted": len(cells), "verified": len(cells)}
        if tool == "jawa/map_fire":
            if kw.get("action") == "start":
                self.fire_starts.append((idx, str(kw.get("rect") or ""), float(kw.get("fireSize") or 0.0)))
                return {"success": True, "firesStarted": 1}
            return {"success": True}
        if tool == "jawa/list_things":
            d = kw.get("defName")
            if d == "Fire":
                return {"success": True, "countMatched": self.fire_counts.get(kw.get("rect"), 0),
                        "isCompleteList": True}
            return {"success": True, "countMatched": 16, "isCompleteList": True}
        if tool == "jawa/review_sign":
            if kw.get("action") == "place":
                ops = [ln for ln in str(kw.get("ops") or "").split("\n") if ln.strip()]
                refused = []
                if self.refuse_ash_sign:
                    ash_sign = next(op for op in ops if op.startswith("110|69|SIGN 7 "))
                    ops.remove(ash_sign)
                    refused.append(ash_sign + " -> could not place")
                self.placed_signs = ops
                return {"success": not refused, "placed": ops, "refused": refused, "count": len(ops)}
            return {"success": True}
        if tool == "jawa/storyteller_swap":
            return {"success": True, "after": {"storytellerDef": kw.get("storytellerDef"),
                                               "difficultyDef": kw.get("difficultyDef")}}
        if tool == "rimworld/save_game":
            self.saved.append(kw.get("saveName"))
            return {"success": self.save_ok}
        return {"success": True}


def _fake_prepare_map(fb):
    def prepare(session, export_dir):
        mi = session.call("jawa/map_info")
        if mi.get("mapBiome") != "RM_Pyrelands":
            raise _import_walk_build().Refused("current map biome %s, want RM_Pyrelands" % mi.get("mapBiome"))
        return {"tile": 83626, "mapId": 1, "mapInfo": mi}
    return prepare


def t_pyrelands_walk_config_needs_no_preexisting_save():
    cfg = WS.load_config("Pyrelands", root=REPO)
    loads = WS.rebuild_loads(cfg["rebuild"], "Steve3")
    check("pyrelands_rebuild_loads_no_preexisting_save", loads == [], str(loads))
    steps = cfg["rebuild"]["steps"]
    run_steps = [s for s in steps if "run" in s]
    load_steps = [s for s in steps if "load" in s]
    check("pyrelands_rebuild_runs_walk_build_then_loads_its_save",
          len(run_steps) == 1 and run_steps[0]["run"] == "src/RimMandrake/Pyrelands/walk_build.py"
          and len(load_steps) == 1 and load_steps[0]["load"] == cfg["save"]
          and steps.index(run_steps[0]) < steps.index(load_steps[0]),
          str(steps))
    for s in run_steps:
        p = os.path.join(REPO, s["run"])
        check("rebuild_script_exists_" + os.path.basename(p), os.path.isfile(p), p)
    labels, notes = WS.walk_labels([("Pyrelands", cfg)])
    check("pyrelands_labels_have_no_missing_test_now_notes",
          len(labels) == 8 and not notes, "labels=%d notes=%s" % (len(labels), notes))
    check("every_station_has_look_test_now_bars_and_holds",
          all(s.get("look") and s.get("test_now") and s.get("bars") and s.get("holds") for s in cfg["stations"]),
          str([(s["name"], bool(s.get("look")), bool(s.get("test_now")), bool(s.get("bars")), bool(s.get("holds")))
               for s in cfg["stations"]]))
    WB = _import_walk_build()
    cfg_rects = {s["name"]: s["rect"] for s in cfg["stations"]}
    wb_rects = {s["name"]: list(s["rect"]) for s in WB.STATIONS}
    check("walk_stage_json_rects_match_walk_build_stations", cfg_rects == wb_rects,
          "cfg=%s wb=%s" % (cfg_rects, wb_rects))


def t_walk_build_stages_all_stations_untuned_on_fake_bridge():
    WB = _import_walk_build()
    fb = FakeBridge()
    d = tempfile.mkdtemp()
    try:
        rec = WB.build(fb, d, save="PYRELANDS_0.3.0_WALK", record_as="PYRELANDS_0.3.0_WALK_REBUILT",
                       prepare_map=_fake_prepare_map(fb), record_look=False)
        tools = [t for t, _ in fb.calls]
        check("zero_mod_settings_writes_stays_untuned", "jawa/mod_settings_field" not in tools, str(tools))
        check("zero_preexisting_save_loads",
              "rimworld/load_game" not in tools and "rimworld/load_game_ready" not in tools, str(tools))
        check("clear_ash_runs_before_lay_ash",
              fb.cleared_ash_at is not None and bool(fb.laid_ash)
              and all(fb.cleared_ash_at < idx for idx, _ in fb.laid_ash),
              "cleared=%s laid=%s" % (fb.cleared_ash_at, fb.laid_ash))
        check("creatures_spawned_after_advance",
              fb.advanced_at is not None and bool(fb.pawns_spawned_at)
              and all(idx > fb.advanced_at for idx in fb.pawns_spawned_at),
              "adv=%s pawns=%s" % (fb.advanced_at, fb.pawns_spawned_at))
        kinds = [p.get("kindDef") for p in fb.spawned_pawns]
        check("all_three_creature_kinds_staged",
              kinds.count("RM_Ullai") == 6 and kinds.count("RM_FurnaceBeast") == 1 and kinds.count("RM_Ashwallow") == 2,
              str(kinds))
        check("signs_pass_walk_twins",
              len(fb.placed_signs) >= 8 and not WT.why(WT.of_ops(fb.placed_signs)),
              "n=%d lack=%s" % (len(fb.placed_signs), WT.why(WT.of_ops(fb.placed_signs))))
        check("saved_under_requested_name", fb.saved == ["PYRELANDS_0.3.0_WALK"], str(fb.saved))
        check("walk_build_json_written_in_out", os.path.isfile(os.path.join(d, "walk_build.json")), d)
        check("no_hardcoded_claudework_path", "ClaudeWork" not in json.dumps(rec), str(rec)[:200])

        # Walk-look fixes (RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_RUN_TWO & RUN_FOUR):
        # 1. Station 1 burn front is an organic, gapped west-edge line (x in 20..21, <= 14 ignitions, not a wide block
        #    or uniform checkerboard) lit AFTER the 60-tick ash flush and warmed <= 45 ticks (same 30-tick tail as
        #    Station 6's spark, so it never spreads into an 8-column stamped grid or a flat north-south smoke wall).
        front_starts = [(i, tuple(int(v) for v in r.split(",")), sz)
                        for i, r, sz in fb.fire_starts if r.startswith(("20,", "21,", "22,", "23,"))]
        front_xs = {r[0] for _, r, _ in front_starts}
        front_zs = {r[1] for _, r, _ in front_starts}
        front_sizes = {round(sz, 2) for _, _, sz in front_starts}
        check("burn_front_is_organic_west_edge_line_with_gaps",
              10 <= len(front_starts) <= 14
              and not any(r[2] > 1 or r[3] > 1 for _, r, _ in front_starts)
              and front_xs <= {20, 21} and len(front_xs) == 2
              and len(front_zs) < 16 and len(front_sizes) >= 4,
              "n=%d xs=%s zs=%d sizes=%s" % (len(front_starts), sorted(front_xs), len(front_zs), sorted(front_sizes)))

        # 2. Both Station 1's west-edge line and Station 6's single spark are lit AFTER the >= 60-tick ash flush
        #    and warmed <= 45 ticks (< EmissionIntervalTicks=60 so no airborne ember, no 8-column grid, no smoke wall).
        spark_starts = [(i, r, sz) for i, r, sz in fb.fire_starts if r == "61,64,1,1"]
        check("both_fire_stations_warmed_briefly_after_ash_flush",
              len(spark_starts) == 1 and len(fb.advances) == 2
              and fb.advances[0][1] >= 60
              and all(fb.advances[0][0] < fi < fb.advances[1][0] for fi, _, _ in front_starts)
              and fb.advances[0][0] < spark_starts[0][0] < fb.advances[1][0]
              and 15 <= fb.advances[1][1] <= 45,
              "advances=%s front_idx=%s spark=%s" % (fb.advances, [fi for fi, _, _ in front_starts[:2]], spark_starts))

        # 3. Any RM_FireStartMark (Ethereal) in fire stations is cleared after warm-up.
        last_adv = fb.advances[-1][0] if fb.advances else -1
        check("fire_start_marks_cleared_after_warmup",
              any(i > last_adv and "16,16,28,24" in r and "56,52,28,24" in r for i, r in fb.ethereal_destroys),
              "last_adv=%s destroys=%s" % (last_adv, fb.ethereal_destroys))

        # 4. Station 7 light ash (106,61,4,6) is visibly lighter than deep ash (depth <= 0.08 vs 0.75), and the bare
        #    deep-ash patch uses feathered multi-tier drifts rather than one flat stamped 116,61,4,6|0.75 fog box,
        #    while keeping the 1-cell bare gap x=115 completely clear of ash.
        light_ash = [float(a.split("|")[1]) for _, a in fb.laid_ash if a.startswith("106,61,4,6|")]
        deep_ash = [float(a.split("|")[1]) for _, a in fb.laid_ash if a.startswith("111,61,4,6|")]
        bare_ash_calls = [a for _, a in fb.laid_ash if a.startswith(("116,", "117,", "118,", "119,", "120,"))]
        bare_depths = {round(float(a.split("|")[1]), 2) for a in bare_ash_calls}
        bare_hits_gap = any(
            int(a.split("|")[0].split(",")[0]) <= 115
            < int(a.split("|")[0].split(",")[0]) + int(a.split("|")[0].split(",")[2])
            for a in bare_ash_calls
        )
        check("station7_light_ash_distinct_from_deep_ash",
              len(light_ash) == 1 and len(deep_ash) == 1 and 0.03 <= light_ash[0] <= 0.08 and deep_ash[0] >= 0.70,
              "light=%s deep=%s" % (light_ash, deep_ash))
        check("station7_bare_deep_ash_is_feathered_not_flat_box",
              len(bare_ash_calls) >= 3 and len(bare_depths) >= 2 and "116,61,4,6|0.75" not in bare_ash_calls
              and not bare_hits_gap,
              "bare_ash=%s" % bare_ash_calls)

        # 5. Post-advance bare-margin & gap plant sweep clears wild sprouts without touching planted patches.
        post_clears = [r for i, r in fb.plant_clears if i > last_adv]
        def _covered(x, z):
            return any(rx <= x < rx + rw and rz <= z < rz + rh for rx, rz, rw, rh in post_clears)
        check("post_advance_clears_bare_gaps_and_margins",
              _covered(108, 59) and _covered(117, 63) and _covered(105, 63) and _covered(65, 25) and _covered(138, 27),
              "post_clears=%d" % len(post_clears))
        check("post_advance_preserves_planted_patches",
              not _covered(25, 25) and not _covered(105, 27) and not _covered(133, 27)
              and not _covered(141, 27) and not _covered(150, 27) and not _covered(70, 64)
              and not _covered(102, 63) and not _covered(107, 63) and not _covered(112, 63),
              "planted cell was cleared by post_clears")

        # 6. Station 4 & 4a roofed patches sit inside walled 7x7 granite shelters (with Door + 7x7 RoofConstructed
        #    covering the walls so zero overhanging grass blades stick out of roof shading), and Station 4's open
        #    grass sits >= 2 cells clear of Station 4a's rect so no orange grass bleeds into 4a's padded shot.
        roof_ops = ";".join(op for _, op in fb.roof_batches)
        spawn_ops = ";".join(op for _, op, _ in fb.spawn_batches)
        check("station4_and_4a_roofed_patches_sit_inside_walled_7x7_shelters",
              "RoofConstructed:130,24,7,7" in roof_ops and "RoofConstructed:147,24,7,7" in roof_ops
              and "Wall:130,24" in spawn_ops and "Door:133,24" in spawn_ops
              and "Wall:147,24" in spawn_ops and "Door:150,24" in spawn_ops,
              "roof=%r" % roof_ops)

        # 7. Station 2, 4, 4a, 6, 7 LOOK descriptions match actual staging parameters & owner-kept art under amber sky.
        cfg = WS.load_config("Pyrelands", root=REPO)
        st2_cfg = next(s for s in cfg["stations"] if s["name"] == "02_creatures")
        st4_cfg = next(s for s in cfg["stations"] if s["name"] == "04_roofed_grass_START")
        st4a_cfg = next(s for s in cfg["stations"] if s["name"] == "04a_roofed_grass_AFTER")
        st6_cfg = next(s for s in cfg["stations"] if s["name"] == "06_one_spark")
        st7_cfg = next(s for s in cfg["stations"] if s["name"] == "07_grass_under_ash")
        st6_wb = next(s for s in WB.STATIONS if s["name"] == "06_one_spark")
        st7_wb = next(s for s in WB.STATIONS if s["name"] == "07_grass_under_ash")
        check("station2_look_matches_ullai_under_amber_sky",
              "pale cream" not in st2_cfg["look"].lower() and "amber" in st2_cfg["look"].lower()
              and "tan" in st2_cfg["look"].lower(),
              "look=%r" % st2_cfg["look"])
        check("station4_and_4a_look_name_roofed_shelter",
              "shelter" in st4_cfg["look"].lower() and "shelter" in st4a_cfg["look"].lower(),
              "st4=%r st4a=%r" % (st4_cfg["look"], st4a_cfg["look"]))
        check("station4a_rect_keeps_two_bare_cells_from_station4_open_grass",
              st4a_cfg["rect"][0] >= 146,
              "st4a_rect=%r" % (st4a_cfg["rect"],))
        check("station6_look_reflects_short_spark_warmup",
              "600 ticks" not in st6_cfg["look"] and "600 ticks" not in st6_wb["look"],
              "cfg=%r wb=%r" % (st6_cfg["look"], st6_wb["look"]))
        check("station7_look_reflects_light_ash_005",
              "0.05" in st7_cfg["look"] and "0.05" in st7_wb["look"]
              and "0.25" not in st7_cfg["look"] and "0.25" not in st7_wb["look"],
              "cfg=%r wb=%r" % (st7_cfg["look"], st7_wb["look"]))

        # Walk-look arrival 3 run 3 fixes:
        # 7. Station 2 creatures are rotated out of default North (rear-view) into readable east/south/west facings
        #    with lockRotation=False so Ashwallows show head/face/legs and Ullai/FurnaceBeast show side/front profiles.
        rot_dirs = [r.get("dir") for r in fb.pawn_rotations]
        check("station2_creatures_rotated_to_readable_facings_unlocked",
              len(fb.pawn_rotations) == 9
              and all(r.get("lockRotation") is False for r in fb.pawn_rotations)
              and all(d in ("east", "south", "west") for d in rot_dirs)
              and "east" in rot_dirs and "south" in rot_dirs,
              "rotations=%s" % fb.pawn_rotations)

        # 8. Station 5 charred ruin ash uses multi-tier feathered drifts rather than one flat stamped rectangle.
        ruin_ash_calls = [a for _, a in fb.laid_ash if a.startswith(("20,", "21,", "22,", "23,", "24,", "25,", "26,"))]
        ruin_depths = {round(float(a.split("|")[1]), 2) for a in ruin_ash_calls}
        check("station5_ruin_ash_is_feathered_not_single_box",
              len(ruin_ash_calls) >= 3 and len(ruin_depths) >= 2 and "22,59,12,10|0.45" not in ruin_ash_calls,
              "ruin_ash=%s" % ruin_ash_calls)

        # 9. Station 1 test_now clarifies scorch-fruit spawns after fire passes; Station 7 look distinguishes
        #    Pyrelands dark ash terrain from Ignition's fallen ash layer.
        st1_cfg = next(s for s in cfg["stations"] if s["name"] == "01_burn_front")
        check("station1_test_now_notes_pods_spawn_after_burn",
              "unburned" in st1_cfg["test_now"].lower() and "spawns scorch-fruit" in st1_cfg["test_now"].lower(),
              "test_now=%r" % st1_cfg["test_now"])
        check("station7_look_distinguishes_terrain_from_fallen_ash",
              "no fallen" in st7_cfg["look"].lower() and "dark ash terrain" in st7_cfg["look"].lower(),
              "look=%r" % st7_cfg["look"])
    finally:
        shutil.rmtree(d)


def t_walk_build_refuses_broken_states():
    WB = _import_walk_build()
    for case, kw, needle in (
        ("wrong_biome", {"biome": "TemperateForest"}, "RM_Pyrelands"),
        ("no_natural_charred_ruins", {"natural_charred_walls": 0}, "charred"),
        ("burn_front_out_spark_survives", {"front_fires": 0}, "01_burn_front holds no Fire"),
        ("spark_out_burn_front_survives", {"spark_fires": 0}, "06_one_spark holds no Fire"),
        ("ruin_paint_unverified", {"paint_ok": False}, "RM_FE_Charred"),
        ("save_failed", {"save_ok": False}, "save"),
    ):
        fb = FakeBridge(**kw)
        d = tempfile.mkdtemp()
        try:
            err = None
            try:
                WB.build(fb, d, save="PYRELANDS_0.3.0_WALK", record_as="PYRELANDS_0.3.0_WALK_REBUILT",
                         prepare_map=_fake_prepare_map(fb), record_look=False)
            except WB.Refused as e:
                err = str(e)
            check("refuses_" + case, err is not None and needle.lower() in err.lower()
                  and (case == "save_failed" or not fb.saved), "refusal=%r saved=%r" % (err, fb.saved))
        finally:
            shutil.rmtree(d)


def t_walk_build_does_not_save_with_refused_station_sign():
    WB = _import_walk_build()
    fb = FakeBridge(refuse_ash_sign=True)
    with tempfile.TemporaryDirectory() as out:
        err = None
        try:
            WB.build(fb, out, prepare_map=_fake_prepare_map(fb), record_look=False)
        except WB.Refused as e:
            err = str(e)
        check("refuses_missing_ash_station_sign_before_save",
              err is not None and "SIGN 7" in err and not fb.saved,
              "refusal=%r saved=%r" % (err, fb.saved))


def main():
    for t in (t_pyrelands_walk_config_needs_no_preexisting_save,
              t_walk_build_stages_all_stations_untuned_on_fake_bridge,
              t_walk_build_refuses_broken_states,
              t_walk_build_does_not_save_with_refused_station_sign):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check(t.__name__[2:], False, "raised %s: %s" % (type(e).__name__, e))
    print("selftest_pyrelands_walk_build: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
