#!/usr/bin/env python3
"""Offline selftest of walk_map.py and the walk check of review_map_coverage.py: the plan keeps every rule, and each guard
goes red on a planted break. No game. Run: python3 <this file>"""
import copy
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import walk_map as W  # noqa: E402
import walk_principles as WP  # noqa: E402
import review_map_coverage as COV  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else str(detail)[:300]))
    if not cond:
        FAILS.append(name)


d = W.plan()
check("the plan keeps every rule of the map", not W.problems(d), W.problems(d)[:5])
check("stations numbered 1..N", [st["n"] for st in d.stations] == list(range(1, len(d.stations) + 1)))
check("every station names a principle and an area", all(st["shows"] in WP.by_id() and st["group"] for st in d.stations))
lines, probs = COV.walk_coverage()
check("walk coverage: every principle has a station, every station a principle, every bar placed", not probs, probs[:5])
# danger: a station of walk_stage.json whose rect or number is not the map's gets its label (and its capture) at the wrong
# cells, and a station that shows no bar new in the version is a label he walks to for nothing (walk_stage.py, 2026-12-11)
import json as _json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
_cfg = _json.load(open(os.path.join(ROOT, "design", "concepts", "FlowWorks", "version", "walk_stage.json"), encoding="utf-8"))
_new = set(_json.load(open(os.path.join(ROOT, "design", "concepts", "FlowWorks", "version", "VERSION.json"), encoding="utf-8"))["bars_new"])
_plan = {st["n"]: st for st in d.stations}
_off = [s_["number"] for s_ in _cfg["stations"] if s_["number"] not in _plan or tuple(s_["rect"]) != tuple(_plan[s_["number"]]["rect"])]
check("walk_stage.json: every station is a map station with the map's number and rect", not _off, _off[:5])
_none = [s_["number"] for s_ in _cfg["stations"] if s_["number"] in _plan and not (_new & set(WP.by_id()[_plan[s_["number"]]["shows"]]["bars"]))]
check("walk_stage.json: every station shows a bar new in the version", not _none, _none[:5])
_missing = sorted(n for n, st_ in _plan.items() if (_new & set(WP.by_id()[st_["shows"]]["bars"])) and n not in {s_["number"] for s_ in _cfg["stations"]})
check("walk_stage.json: every map station that shows a new bar is listed", not _missing, _missing[:5])

# the big pit: one call per run digs exactly its squares; the halves match; the shapes he asked for are there
cells = W.big_cells((14, 18))
cov = {}
for x, z, w, lv in W.runs(cells):
    for i in range(w):
        cov[(x + i, z)] = lv / 2.0
check("the basin runs dig every pit square to its depth and no ground square", cov == {k: v for k, v in cells.items() if v > 0})
h = W.big_half()
check("the big pit is at least 30 x 30", 2 * W.BIG_W + 1 >= 30 and W.BIG_H >= 30)
check("the big pit has floors at 0.5 to 8 m and ground left standing in it",
      {0, 0.5, 1, 2, 3, 4, 6, 8} <= set(h.values()), sorted(set(h.values())))
check("the east half holds water over some floors and leaves others dry",
      any(m > W.BIG_WATER_M for m in h.values()) and any(0 < m < W.BIG_WATER_M for m in h.values()))

# can-fail: each guard reads red on a planted break
bad = copy.deepcopy(d.stations)
bad[5]["text"] = "spawn RM_Spikes here"
check("can-fail: a code name on a sign is caught", any("code name" in p for p in W.sign_problems(bad)))
bad = copy.deepcopy(d.stations)
bad[3]["shows"] = None
check("can-fail: a station with no principle is caught", any("no listed principle" in p for p in W.sign_problems(bad)))
bad = copy.deepcopy(d.stations)
bad[0]["do"] = ""
check("can-fail: a sign with no DO line is caught", any("no LOOK or no DO" in p for p in W.sign_problems(bad)))
bad = copy.deepcopy(d.stations)
fire = [st for st in bad if st["shows"] == "tar_fire"][0]
bad[0]["rect"] = (fire["rect"][0] - 5, fire["rect"][1], 3, 3)
check("can-fail: a station within 15 squares of the tar is caught", W.fire_problems(bad), W.fire_problems(bad))
bad = copy.deepcopy(d.stations)
br = [st for st in bad if st["row"] == "kinds"]
for st in br:
    st["rect"] = (st["rect"][0], st["rect"][1] - 2, st["rect"][2], st["rect"][3])
check("can-fail: a row whose clear would wipe its neighbour is caught (the old z 150 kinds row)", W.clear_problems(bad))
big = [st for st in d.stations if st["shows"] == "complex_pit"][0]
tiles = W.shot_tiles(big["rect"])
check("can-fail: one capture of the big pit shows a cell under 40 px (the screen is 1351 px tall)",
      W.px_per_cell((big["rect"][0], big["rect"][1], big["rect"][2], big["rect"][3] + 1)) < W.MIN_PX)
x, z, width, height = big["rect"]
expected_cells = {(cx, cz) for cx in range(x, x + width) for cz in range(z, z + height + 1)}
captured_cells = [(cx, cz) for tx, tz, tw, th in tiles
                  for cx in range(tx, tx + tw) for cz in range(tz, tz + th)]
check("so the big pit is captured in tiles, each at >= 40 px a cell, covering each cell once",
      len(tiles) > 1 and all(W.px_per_cell(r) >= W.MIN_PX for r in tiles)
      and set(captured_cells) == expected_cells and len(captured_cells) == len(expected_cells), tiles)
_l, p2 = COV.walk_coverage(stations=[st for st in d.stations if st["shows"] != "hose"])
check("can-fail: a principle with no station is caught", any("hose" in p and "no station" in p for p in p2), p2[:3])
_l, p3 = COV.walk_coverage(not_on_walk={k: v for k, v in WP.NOT_ON_THE_WALK.items() if k != "ice_cuts_and_melts"})
check("can-fail: a locked bar neither served nor listed is caught", any("ice_cuts_and_melts" in p for p in p3), p3[:3])
_l, p4 = COV.walk_coverage(md_text="")
check("can-fail: a principle missing from the page is caught", any("not on the page" in p for p in p4))
# the walk serves the locked bars of the version it was built for (WP.WALK_VERSION); a later version that is locked but
# not yet at its walk build (pre_human) owes no station yet, and from pre_human on, a walk of an older version is red
_ids, _note, _pw = COV.walk_locked_bars(walk_version="0.1.0", cur_version="0.2.0", stage="preflight",
                                        cur_ids=["a", "b", "new"], prev_ids={"0.1.0": ["a", "b"]})
check("a locked later version before its walk build: the walk is checked on its own version's bars", _ids == ["a", "b"] and not _pw,
      (_ids, _pw))
for _stage in ("pre_human", "his_walk", "passed"):
    _ids, _note, _pw = COV.walk_locked_bars(walk_version="0.1.0", cur_version="0.2.0", stage=_stage,
                                            cur_ids=["a", "b", "new"], prev_ids={"0.1.0": ["a", "b"]})
    check("can-fail: version 0.2.0 at %s with a walk of 0.1.0 is caught" % _stage,
          _ids == ["a", "b", "new"] and any("0.2.0" in p and "0.1.0" in p for p in _pw), (_ids, _pw))
_ids, _note, _pw = COV.walk_locked_bars(walk_version="0.1.0", cur_version="0.2.0", stage="preflight",
                                        cur_ids=["a", "new"], prev_ids={})
check("can-fail: an older walk version with no locked bars on record is caught", any("0.1.0" in p for p in _pw), _pw)
_ids, _note, _pw = COV.walk_locked_bars(walk_version="0.2.0", cur_version="0.2.0", stage="his_walk",
                                        cur_ids=["a", "new"], prev_ids={})
check("a walk of the current version is checked on the current locked bars", _ids == ["a", "new"] and not _pw, (_ids, _pw))
check("the plan stands clear of the calm site's own geysers", not W.geyser_problems(d.stations, [(192, 184), (162, 97), (222, 69), (59, 141), (129, 211)]))
check("can-fail: a geyser inside a station is caught (the calm site's 59,141 in the old north-south row)",
      W.geyser_problems([dict(n=1, short="x", shows="bridge_kinds", rect=(57, 140, 3, 6))], [(59, 141)]))
bad = copy.deepcopy(d.stations)
bad[15]["short"] = "1 m of water in a 1 m hole"
check("can-fail: a name longer than its label's room is caught", any("label's room" in p for p in W.sign_problems(bad)))
order = [r[0] for r in W.staging_order(W.ROWS)]
check("the rows that advance the clock are staged before any colonist goes in",
      order[:len(W.TICK_ROWS)] == [r for r in order if r in W.TICK_ROWS], order)
s2 = W.WalkStage(None, True)
import contextlib, io  # noqa: E401,E402
with contextlib.redirect_stdout(io.StringIO()):
    for name, o, fn in W.staging_order(W.ROWS):
        W.stage_row(s2, name, o, fn)
W.renumber(s2.stations, d.stations)
check("staged in that order, the stations keep the plan's numbers", [(st["n"], st["short"]) for st in s2.stations] == [(st["n"], st["short"]) for st in d.stations])
# Visit 1 of 0.2.0 (ArchBig, 2026-12-07): rows outside TICK_ROWS step the clock too (the bridge walk, the tar fire, the ladder
# climb), so a colonist spawned into water by an earlier row tired and drowned before the save: the moat's swimmer was saved
# downed at RM_PitDrowning 0.79, the big pit's east 6 m colonist died of it. Every colonist that stands in water is deferred.
_deferred = {label for _c, label in s2.swimmers}
for _want in ("swims the moat", "east half, on the 4 m floor", "east half, on the 6 m floor"):
    check("the colonist who %s is placed after every clock step (Stage.swimmer)" % _want.replace("east half, ", "stands "),
          _want in _deferred, sorted(_deferred))
check("the dry west half's colonists still stand from the start", not any(l.startswith("west half") for l in _deferred),
      sorted(_deferred))
# settle_load: a save made before a mod's factions existed (the calm site, 11 mods, on the 22-mod list) opens VEF's
# Dialog_NewFactionSpawning, one per missing faction, and while one is open no map click selects anything: visit 1 of 0.2.0
# (ArchBig 2026-12-07) staged three walk saves whose open sluice and four pipe looks never took. Each is answered "Don't ask for this faction again".
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "..", "Utils", "modcheck"))
import quiet_site as _QS  # noqa: E402


def _settle(problems, handled):
    seen, real = [], _QS.QuietSite

    class _Fake(object):
        def __init__(self, session, controls=None, **kw):
            seen.append(tuple(controls or ()))
            self.problems = list(problems)

        def modals(self):
            return {"handled": handled, "unknown": []}
    _QS.QuietSite = _Fake
    st = W.WalkStage(None, True)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            W.settle_load(st, None)
    finally:
        _QS.QuietSite = real
    return seen, st.notes


_seen, _notes = _settle([], [{"type": "VEF.Factions.Dialog_NewFactionSpawning", "handler": "click Don't ask for this faction again"}] * 3)
check("a loaded site's faction dialogs are answered through the modal broker", _seen == [("modal_broker",)] and not _notes,
      (_seen, _notes))
_seen, _notes = _settle(["modal VEF.Factions.Dialog_NewFactionSpawning (window 7) still open after its handler ran"], [])
check("can-fail: a load window left open is a NOT note (the walk exits 1)", any("NOT " in n for n in _notes), _notes)
md = W.stations_md(d.stations, "X.rws")
check("stations.md lists every station", all("| %d | " % st["n"] in md for st in d.stations))

# Review-stage swimmers (Steve2 job J20261124T165357Z-e3c928): owner_review_stage.Stage.swimmer defers the joint row's two swimmers to
# place_swimmers(); walk_map reuses that row, so a walk map that never calls it would stage no swimmer at all.
import contextlib  # noqa: E402
import io  # noqa: E402
import tempfile  # noqa: E402
import fw_walk_common as C  # noqa: E402
_games, _Real = [], C.FakeGame


def _mk():
    g = _Real()
    _games.append(g)
    return g


C.FakeGame = _mk
try:
    with contextlib.redirect_stdout(io.StringIO()):
        _rc = W.main(["--mock", "--only", "joint", "--no-save", "--no-shots", "--out", tempfile.mkdtemp(prefix="wm_joint_")])
finally:
    C.FakeGame = _Real
_spawned = {tuple(p) for p in _games[-1].pawns.values()} if _games else set()
check("the walk map's joint row stages both swimmers (placed after the staging's clock steps)",
      _rc == 0 and {(143, 19), (143, 25)} <= _spawned, (_rc, sorted(_spawned)))
# A partial map (--only) is not his walk (nightly red 2026-11-30, SELFTEST_FIX_WALK_MAP_GIUV): the 79 stations it does not stage
# are not "removed since his last look", and its save must not become the last look that the next whole map is labelled against.
import look_changed_labels as _LC  # noqa: E402  (look_labels put Utils on the path)
_part = W.WalkStage(None, False)
_part.stations = [dict(st) for st in W.plan(["joint"]).stations]
_whole = W.WalkStage(None, False)
_whole.stations = [dict(st) for st in W.plan(["joint"]).stations]
_part.partial = True
with contextlib.redirect_stdout(io.StringIO()):
    W.look_labels(_part)
    W.look_labels(_whole)
_last = _LC.label_cells("FlowWorks", W.look_cells(_whole.stations))
check("a partial map lists no station as removed since his last look", not _part.look_notes and not _part.notes,
      (_part.look_notes[:2], _part.notes))
check("can-fail: the same stations as a whole map list his removed stations", not _last.get("last_look")
      or bool(_whole.look_notes), (_last.get("last_look"), len(_whole.look_notes)))
_rec, _real_rec = [], _LC.record
_LC.record = lambda *a, **k: _rec.append(a) or "x"
try:
    with contextlib.redirect_stdout(io.StringIO()):
        W.record_look(_part, "PARTIAL")
        _n_part = len(_rec)
        W.record_look(_whole, "WHOLE")
finally:
    _LC.record = _real_rec
check("a partial map's save is not recorded as his look; a whole map's is", (_n_part, len(_rec)) == (0, 1), (_n_part, len(_rec)))

# station 83 (2026-11-28): an inline comment after the rect swallowed the first half of the sign's LOOK text, so the sign read
# "its reel to a tank on the east." A sign that starts mid-sentence (lower case) lost its start. Seen red on the parent of the fix.
_cut = [(st["n"], st["text"][:40]) for st in W.plan(None).stations if not (str(st.get("text") or "")[:1].isupper() or str(st.get("text") or "")[:1].isdigit())]
check("every station's LOOK text starts a sentence (none cut by an inline comment)", not _cut, _cut)

# station 83 (2026-11-28): a pump draws only from liquid beside it, so the hose station stages a pool touching its pump and
# its pipe tank full; live, without them the pump moved nothing and the hose never plumped
_hp = W.plan(["hose"]).plan
_pump = (100 + 6, 150 + 5)
_basin = [ln for ln in _hp if "ProofStageBasin(%d;%d;" % (_pump[0] - 1, _pump[1] + 1) in ln]
check("the hose station digs a pool touching its pump and fills it", bool(_basin)
      and any("fill body at (%d, %d)" % (_pump[0] - 1, _pump[1] + 1) in ln for ln in _hp), _hp[-6:])
check("the hose station's pipe tank is staged full (160000)", any("fill tank" in ln and " 160000 dL" in ln for ln in _hp), _hp[-6:])

from types import SimpleNamespace
from unittest.mock import Mock, patch

import objects_sheet as O
import owner_review_stage as R
import water_scenes_walk as A


def loaded_walk(shots_only):
    """Drive main's live load branch with two sequential faction prompts and no game."""
    modal_type = "VEF.Factions.Dialog_NewFactionSpawning"
    windows, events = [], []
    w = Mock()
    w.hp.return_value = {"pawns": [{"id": 1}]}

    def call(tool, **kw):
        if tool == "rimworld/load_game":
            windows[:] = [7, 8]
        elif tool == "jawa/window_list_close":
            return {"windows": [{"type": modal_type, "ID": n} for n in windows[:1]]}
        elif tool == "rimworld/get_ui_layout":
            return {"surfaces": [{"type": modal_type, "label": "Don't ask for this faction again", "targetId": windows[0]}]}
        elif tool == "rimworld/click_ui_target":
            events.append(("answered", windows.pop(0)))
        elif tool == "jawa/clear_ui" and windows:
            events.append(("cleared", windows.pop(0)))
        elif tool == "jawa/map_info":
            return {"sizeX": 250, "sizeZ": 250, "mapBiome": "TemperateForest"}
        events.append(tool)
        return {"success": True, "pawns": [{"id": "Human2"}]}

    w.call.side_effect = call
    w.clear_site.side_effect = lambda rect: events.append(("staging", tuple(windows)))
    def capture(stage, walk, args, common, out):
        if not args.no_shots and stage.stations:
            events.append(("capture", tuple(windows)))
        return []

    args = ["--load", "WALK", "--no-save"]
    args += ["--shots-only", "all"] if shots_only else ["--only", "dig", "--no-shots"]
    with patch.object(C, "make_walk", return_value=w), patch(
        "await_lifecycle.await_lifecycle", return_value=SimpleNamespace(ok=True)
    ), patch.object(W, "place_signs"), patch.object(W, "capture", capture), contextlib.redirect_stdout(io.StringIO()):
        rc = W.main(args)
    return rc, events


_rc, _events = loaded_walk(False)
_stage = _events.index(("staging", ())) if ("staging", ()) in _events else len(_events)
_answers = [e for e in _events[:_stage] if isinstance(e, tuple) and e[0] == "answered"]
check("load answers both faction prompts before staging", _rc == 0 and _stage < len(_events)
      and _answers == [("answered", 7), ("answered", 8)], _events)
_rc, _events = loaded_walk(True)
_shot = next((i for i, event in enumerate(_events) if isinstance(event, tuple) and event[0] == "capture"), None)
_answers = [e for e in _events[:_shot] if isinstance(e, tuple) and e[0] == "answered"]
check("shots-only answers both faction prompts before the first capture",
      _shot is not None and _events[_shot] == ("capture", ())
      and _answers == [("answered", 7), ("answered", 8)], _events)
check("shots-only preserves loaded hostiles and weather",
      _rc == 0 and not {"jawa/kill_hostiles", "jawa/weather_set"}.intersection(_events), _events)


_rig = Mock()
_rig.call.return_value = {"storedEnergyPctAfter": 1.0}
_rig.proof.return_value = (True, "OK")
_sprinklers = W.WalkStage(_rig, False)
with patch.object(C, "list_things", side_effect=lambda w, defs, rect: [
    {"cell": (rect[0] + 2, rect[1] + 2), "raw": {"id": 1}}
]), patch.object(C, "place", return_value={"survived": True}), patch.object(
    O, "choose_look", side_effect=lambda w, cell, look, run: "default" if look == "Futuristic" else look
), contextlib.redirect_stdout(io.StringIO()):
    R.row_sprinklers(_sprinklers, {"sprinklers": (100, 136)})
check("a default-looking Futuristic sprinkler fails staging",
      any("NOT AS SIGNED" in n and "Futuristic" in n for n in _sprinklers.notes), _sprinklers.notes)


def sluice_for_close(can_close):
    w = Mock()
    w.hp.return_value = {"pawns": []}
    w.tick_now.return_value = 0
    opened, ordered = True, True

    def call(tool, **kw):
        nonlocal opened, ordered
        if tool == "rimworld/list_selected_gizmos":
            return {"gizmos": [{"label": "Gate lifted" if ordered else "Gate down", "id": "toggle"},
                               {"label": "Force close", "id": "close"}]}
        if tool == "rimworld/execute_gizmo":
            if kw["gizmoId"] == "toggle":
                ordered = not ordered
            if kw["gizmoId"] == "close" and can_close:
                opened = False
        return {"success": True}

    w.call.side_effect = call
    w.proof.side_effect = lambda *args: (True, "open=%s seals=%s" % (opened, not opened))
    return w


_gate = sluice_for_close(True)
check("the sluice closes via its own controls",
      "open=False" in A.gate_shut(_gate, (16, 75)))
try:
    A.gate_shut(sluice_for_close(False), (16, 75))
except RuntimeError:
    _refused = True
else:
    _refused = False
check("S4 cannot proceed when the sluice stays open", _refused)

_groups = [{"id": g, "images": [g + ".png"]} for g in O.EXPECT["ladders"]]
_rows = [{"id": g["id"] + "." + wall, "status": "MATCHES"} for g in _groups for wall in C.ROT_NAMES]
check("the complete ladder sheet proves", not O.prove_verdict(_rows, _groups, ["ladders"]))
_duplicate = [_rows[0]] * 4 + _rows[4:]
check("four north rows cannot replace the other three walls", O.prove_verdict(_duplicate, _groups, ["ladders"]))

import tempfile as _tf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_walk_save as _SWS
with _tf.TemporaryDirectory() as _d:
    check("no earlier staged save: nothing parked", _SWS.park_old(_d, "X_STAGED", "t1") is None)
    open(os.path.join(_d, "X_STAGED.rws"), "w").write("old")
    _np = _SWS.park_old(_d, "X_STAGED", "t1")
    check("an earlier staged save moves aside, whole, and the name is free",
          _np and os.path.exists(_np) and open(_np).read() == "old" and not os.path.exists(os.path.join(_d, "X_STAGED.rws")))

# A failed copy can leave a truncated save visible to the game before staging even starts.
with _tf.TemporaryDirectory() as _d:
    from errno import ENOSPC
    from pathlib import Path

    _saves = Path(_d)
    (_saves / (_SWS.CALM + ".rws")).write_bytes(b"calm site")
    _base = _saves / "FW_WALKBASE_X_STAGED.rws"

    def _copy_out_of_space(src, dst):
        Path(dst).write_bytes(b"partial")
        raise OSError(ENOSPC, "No space left on device")

    with patch.dict(sys.modules, {
        "game_instance": SimpleNamespace(a_saves_dir=lambda: _d),
        "game_paths": SimpleNamespace(SAVES=_d),
    }), patch.object(_SWS.shutil, "copyfile", side_effect=_copy_out_of_space), patch.object(
        _SWS.subprocess, "run"
    ) as _run:
        try:
            _SWS.main(["X_STAGED", _d])
        except OSError as exc:
            _copy_failed = exc.errno == ENOSPC
        else:
            _copy_failed = False
    check("an interrupted calm-site copy is removed before staging",
          _copy_failed and not _base.exists() and not _run.called, list(_saves.iterdir()))

print("SELFTEST walk_map: %d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
