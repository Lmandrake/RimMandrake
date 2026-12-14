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

    def __init__(self, *, biome="RM_Pyrelands", natural_charred_walls=6, fire_after=True,
                 paint_ok=True, save_ok=True, refuse_ash_sign=False):
        self.biome = biome
        self.natural_charred_walls = natural_charred_walls
        self.fire_after = fire_after
        self.paint_ok = paint_ok
        self.save_ok = save_ok
        self.refuse_ash_sign = refuse_ash_sign
        self.calls = []
        self.spawned_pawns = []
        self.placed_signs = []
        self.laid_ash = []
        self.cleared_ash_at = None
        self.advanced_at = None
        self.pawns_spawned_at = []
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
            self.advanced_at = idx
            return {"success": True, "ticks": kw.get("ticks"), "message": None}
        if tool == "jawa/spawn_pawn":
            self.pawns_spawned_at.append(idx)
            self.spawned_pawns.append(dict(kw))
            return {"success": True, "pawns": [{"id": "Pawn_%d" % idx}]}
        if tool == "jawa/paint_building":
            cells = [c for c in str(kw.get("cells") or "").split(";") if c]
            if not self.paint_ok:
                return {"success": False, "painted": 0, "verified": 0}
            return {"success": True, "painted": len(cells), "verified": len(cells)}
        if tool == "jawa/map_fire":
            if kw.get("action") == "start":
                return {"success": True, "firesStarted": 16}
            return {"success": True}
        if tool == "jawa/list_things":
            d = kw.get("defName")
            if d == "Fire":
                return {"success": True, "countMatched": 10 if self.fire_after else 0, "isCompleteList": True}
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
    finally:
        shutil.rmtree(d)


def t_walk_build_refuses_broken_states():
    WB = _import_walk_build()
    for case, kw, needle in (
        ("wrong_biome", {"biome": "TemperateForest"}, "RM_Pyrelands"),
        ("no_natural_charred_ruins", {"natural_charred_walls": 0}, "charred"),
        ("fire_out_after_advance", {"fire_after": False}, "Fire"),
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
            check("refuses_" + case, err is not None and needle.lower() in err.lower(), str(err))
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
