#!/usr/bin/env python3
"""Selftest: WreckedMachines' range adapter (range_scenes.py) against its live plan and range.json. No game, no bridge.

Boundary: design/specs/2026-12-10-quiet-range/boundary.md, "Wrecked Machines adapter".
Run: python3 src/RimMandrake/WreckedMachines/selftest_wm_range.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils"))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils" / "modcheck"))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "rimflow"))
import range_scenes as RS  # noqa: E402
import selftest_wm_scenes as WS  # noqa: E402

VERSION = ROOT / "design" / "concepts" / "WreckedMachines" / "version"


class Run(object):
    def __init__(self, why, tick_from, tick):
        self.why, self.tick_from, self.tick = why, tick_from, tick


class FakeRange(WS.FakeSession):
    """selftest_wm_scenes' fake game, as a scene-library session."""

    def __init__(self):
        WS.FakeSession.__init__(self, proof=True)
        self.id, self.tick, self._insession, self.contract = "drv", 0, True, None

    def _look(self, tool, **args):
        if tool == "jawa/set_current_map":
            return {"success": True, "loadedMaps": [{"mapId": 0, "tile": 7}]}
        if tool == "jawa/map_info":
            return {"success": True, "tile": 7}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": [{"id": "Pawn_1"}] if "rect" in args else []}
        if tool == "jawa/pen_pin":
            return {"success": True, "pawns": [{"pawn": p, "job": "Wait"} for p in args["pawns"].split(",")]}
        return self.call(tool, **args)

    def run(self, until, limit, speed):
        self.tick += until
        return Run("hit", self.tick - until, self.tick)


def _bay(name, at=(10, 10)):
    w, h = next(s["size"] for s in json.loads((VERSION / "range.json").read_text())["scenes"] if s["name"] == name)
    return {"name": name, "rect": [at[0], at[1], w, h]}


def test_scenes_and_bars_equal_the_live_plan_and_range_json():
    import live_plan
    plan = live_plan.parse((VERSION / "live_plan.md").read_text(encoding="utf-8"))["scenarios"]
    spec = json.loads((VERSION / "range.json").read_text())
    want = {row["name"]: (tuple(row["runs"]), set(row["bars"])) for row in plan}
    adapter = {name: (runs, set(RS.bars(name))) for name, runs in RS.SCENES.items()}
    ranged = {s["name"]: (tuple(s["runs"]), set(s["bars"])) for s in spec["scenes"]}
    assert adapter == want, "adapter scenes differ from the live plan"
    assert ranged == want, "range.json scenes differ from the live plan"
    for s in spec["scenes"]:
        _, size = RS.layout(s["name"])
        assert s["size"] == [max(3, size[0]), max(3, size[1])], (s["name"], s["size"], size)
        assert s["module"] == "src/RimMandrake/WreckedMachines/range_scenes.py" and s["reads_needs"] is False


def test_every_run_is_a_chain_with_a_start_mark():
    chains = dict(RS.V.suite.chains)
    for runs in RS.SCENES.values():
        for run in runs:
            name = RS.chain_of(run)
            assert name in chains, "%s names no chain of validation.py" % run
            src = WS._fn_source(RS.V, name) or ""
            assert "START_MARK(" in src, "%s has no start mark: its stage half cannot end" % name


def test_sub_bays_fit_the_bay_and_anchor_inside():
    for name in RS.SCENES:
        bay = _bay(name)
        x, z, w, h = bay["rect"]
        for run, cell in RS.layout(name)[0]:
            ax, az = RS._anchor(bay, cell)
            sx, sz, sw, sh = RS._sub_rect(bay, cell)
            assert x <= sx and sx + sw <= x + w and z <= sz and sz + sh <= z + h, (name, run)
            half = cell[2] // 2
            assert sx + half == ax and sz + half == az, (name, run)


def test_read_never_calls_stage_and_sends_no_staged_bay_write():
    session = FakeRange()
    staged = RS.stage(session, _bay("smelter_comes_home"))
    assert session.calls[-2:] == [("jawa/research_bulk", {"mode": "reset_all"}), ("jawa/map_commit", {})], \
        "the stage leaves research set before the save: %s" % session.calls[-2:]
    staged = json.loads(json.dumps(staged))            # the record is saved as JSON between stage and read
    marked = [r for r, row in staged["runs"].items() if row.get("marked")]
    assert marked, "no run of the scene reached its start mark on the fake game"
    assert all(staged["runs"][r]["record"] for r in marked), "a marked run recorded no bay write: the stage placed nothing"
    real_stage = RS.stage
    RS.stage = lambda *a, **k: (_ for _ in ()).throw(AssertionError("read called stage"))
    try:
        reader = FakeRange()
        readings = RS.read(reader, staged)
    finally:
        RS.stage = real_stage
    assert set(readings) == set(RS.bars("smelter_comes_home")), sorted(readings)
    staged_writes = [(row["tool"], json.dumps(row["args"], sort_keys=True))
                     for r in marked for row in staged["runs"][r]["record"]]
    sent = [(t, json.dumps(a, sort_keys=True)) for t, a in reader.calls]
    assert not set(staged_writes) & set(sent), "read sent a bay write that the stage made"


def test_other_list_run_is_not_read_here_and_says_where():
    session = FakeRange()
    staged = json.loads(json.dumps(RS.stage(session, _bay("smelter_comes_home"))))
    assert staged["runs"]["sc_study_without_research_reinvented"]["skipped"] == "other list"
    reader = FakeRange()
    readings = RS.read(reader, staged)
    assert not any(t == "jawa/running_mods" for t, _ in reader.calls), "the other-list run ran on this range"
    ev = readings["study_opens_research"]["evidence"]
    assert ev.get("read_on_another_list") == {"sc_study_without_research_reinvented": "wreckedmachines_no_research_reinvented"}, ev


class WorldFake(FakeRange):
    """Two maps at the start (the range on tile 7, the green room on tile 3); each map generation adds one."""

    def __init__(self):
        FakeRange.__init__(self)
        self.maps, self.current, self.dropped = [{"mapId": 0, "tile": 3}, {"mapId": 1, "tile": 7}], 1, []

    def _look(self, tool, **args):
        if tool == "jawa/set_current_map":
            if args["mapId"] == -1:
                return {"success": False, "message": "No loaded map has uniqueID -1.", "details": {"loadedMaps": list(self.maps)}}
            self.current = args["mapId"]
            return {"success": True}
        if tool == "jawa/map_info":
            return {"success": True, "tile": next(m["tile"] for m in self.maps if m["mapId"] == self.current), "sizeX": 250, "sizeZ": 250}
        if tool == "jawa/world_tile_map_generate":
            self.maps.append({"mapId": len(self.maps) + 10, "tile": args["tile"]})
            self.calls.append((tool, args))
            return {"success": True}
        if tool == "jawa/settlement_remove":
            self.dropped.append(args["tile"])
            self.maps = [m for m in self.maps if m["tile"] != args["tile"]]
            return {"success": True}
        if tool == "jawa/world_mutators_get":
            return {"success": True, "tiles": [{"tile": 100 + i, "mutators": "AncientRuins" if i % 2 else ""} for i in range(40)]}
        if tool == "jawa/tile_settleable":
            return {"success": True, "tiles": [{"tile": int(x), "settleable": True} for x in args["tiles"].split(",")]}
        return FakeRange._look(self, tool, **args)


def test_world_map_runs_start_off_the_range_and_drop_only_their_maps():
    staged = json.loads(json.dumps(RS.stage(WorldFake(), _bay("wrecks_in_the_world"))))
    assert all(row["skipped"] == "start placed in the read" for row in staged["runs"].values()), staged["runs"]
    game = WorldFake()
    seen = []
    real = game._look

    def look(tool, **args):
        if tool == "jawa/static_call" and args.get("method") == "Loaded":
            seen.append(game.current)            # the map each run's start reads
        return real(tool, **args)
    game._look = look
    readings = RS.read(game, staged)
    assert set(readings) == set(RS.bars("wrecks_in_the_world")), sorted(readings)
    assert seen[:2] == [0, 0], "the placement runs did not start on the green room: maps %s" % seen
    assert {m["mapId"] for m in game.maps} == {0, 1} and game.current == 1, (game.maps, game.current)
    assert 3 not in game.dropped and 7 not in game.dropped, game.dropped


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL", name, "%s: %s" % (type(exc).__name__, exc))
    print("%d of %d green" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
