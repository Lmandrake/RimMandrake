#!/usr/bin/env python3
"""Selftest: DirectSun's range adapter (direct_sun_range_scenes.py) against its live plan and range.json. No game.

Boundary: design/specs/2026-12-10-quiet-range/boundary.md, "Direct Sun adapter".
Run: python3 src/RimMandrake/CreatureBehaviors/selftest_direct_sun_range.py
Exit 0 every test green, 1 otherwise. The chains themselves run on the toy world of selftest_live_direct_sun_scenes.py.
"""
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(HERE), str(ROOT / "src" / "RimMandrake" / "Utils"), str(ROOT / "src" / "RimMandrake" / "Utils" / "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import direct_sun_range_scenes as RS  # noqa: E402
import live_direct_sun_scenes as S  # noqa: E402

VERSION = ROOT / "design" / "concepts" / "DirectSun" / "version"
RANGE = 7       # the range's map tile in the fakes; the green room is on tile 3


def _plan_runs():
    """{scenario: [checks]} of the live plan's table."""
    out = {}
    for line in (VERSION / "live_plan.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(ds_\w+)\s*\|([^|]*)\|", line)
        if m:
            out[m.group(1)] = [x.strip() for x in m.group(2).split(",") if x.strip()]
    return out


class Fake(object):
    """A scene-library session: the range map (tile 7) and the green room (tile 3) are loaded; a run's map generation
    adds one map; settlement_remove drops a map by tile."""

    def __init__(self):
        self.maps, self.current, self.dropped, self.calls = [{"mapId": 0, "tile": 3}, {"mapId": 1, "tile": RANGE}], 1, [], []
        self.id = "drv"

    def _look(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "jawa/set_current_map":
            if args["mapId"] == -1:
                return {"success": False, "details": {"loadedMaps": list(self.maps)}}
            self.current = args["mapId"]
            return {"success": True}
        if tool == "jawa/map_info":
            return {"success": True, "tile": next(m["tile"] for m in self.maps if m["mapId"] == self.current)}
        if tool == "jawa/settlement_remove":
            self.dropped.append(args["tile"])
            self.maps = [m for m in self.maps if m["tile"] != args["tile"]]
            if all(m["mapId"] != self.current for m in self.maps):
                self.current = self.maps[0]["mapId"]
            return {"success": True}
        raise AssertionError("unexpected call %s %s" % (tool, args))


def _bay(name):
    w, h = next(s["size"] for s in json.loads((VERSION / "range.json").read_text())["scenes"] if s["name"] == name)
    return {"name": name, "rect": [10, 10, w, h]}


def _patched(fake, verdicts=None, seen=None, rows=None):
    """read_chain and set_rows stand-ins: each run "generates" its own map on tile 100 + n and reads `verdicts[run]`."""
    real = (RS.M.read_chain, S.set_rows, RS.M.context)

    def read_chain(validation, session, staged, live=False, confine_to=None):
        run = "sc_" + staged["chain"][len("scene_"):]
        assert validation is S and live is True and confine_to is None, (validation, live, confine_to)
        if seen is not None:
            seen.append((run, set(S.KEEP_TILES), S.CROWNS_KEEP_TREE, dict(rows or {})))
        fake.current = 100 + len(fake.maps)
        fake.maps.append({"mapId": fake.current, "tile": fake.current})
        v = (verdicts or {}).get(run, "PASS")
        return dict(marked=True, components=[dict(name="c", verdict=v, detail="")], maps_made=True, reloads=0, live_calls=1)

    def set_rows(t, **values):
        if rows is not None:
            rows.update(values)

    RS.M.read_chain, S.set_rows, RS.M.context = read_chain, set_rows, (lambda *a: type("T", (), {"session": None})())
    return real


def _restore(real):
    RS.M.read_chain, S.set_rows, RS.M.context = real


def test_scenes_and_bars_equal_the_live_plan_and_range_json():
    plan = _plan_runs()
    assert {k: list(v) for k, v in RS.SCENES.items()} == plan, (RS.SCENES, plan)
    spec = json.loads((VERSION / "range.json").read_text())
    by = {s["name"]: s for s in spec["scenes"]}
    assert set(by) == set(RS.SCENES), sorted(by)
    for name, runs in RS.SCENES.items():
        assert by[name]["runs"] == list(runs), name
        assert by[name]["bars"] == RS.bars(name), name
        assert by[name]["module"] == "src/RimMandrake/CreatureBehaviors/direct_sun_range_scenes.py", name
    table = json.loads((VERSION / "test_table.json").read_text())
    live = {k for k, r in table["tests"].items() if r.get("kind") == "live_minimal"}
    assert live == {r for runs in RS.SCENES.values() for r in runs}, live ^ {r for runs in RS.SCENES.values() for r in runs}


def test_every_run_is_a_registered_chain_that_never_marks():
    chains = dict(S.suite.chains)
    for runs in RS.SCENES.values():
        for run in runs:
            assert RS.chain_of(run) in chains, run
    src = (HERE / "live_direct_sun_scenes.py").read_text(encoding="utf-8")
    assert not re.search(r"START_MARK\(t, [\"']", src), "a DirectSun chain marks a start: its staging would be replayed from a bay"


def test_stage_places_nothing():
    fake = Fake()
    staged = RS.stage(fake, _bay("ds_fixed_sun_and_biomes"))
    assert fake.calls == [], fake.calls
    assert all(r["record"] == [] and r["skipped"] == "start placed in the read" for r in staged["runs"].values())
    json.dumps(staged)


def test_read_never_calls_stage_and_keeps_the_range_tiles():
    staged = json.loads(json.dumps(RS.stage(Fake(), _bay("ds_sun_cover_and_casters"))))
    fake, seen = Fake(), []
    real, stage = _patched(fake, seen=seen), RS.stage
    read_chain = RS.M.read_chain

    def read_from_range(validation, session, staged, **kwargs):
        assert fake.current == 1, ("range is not current before", staged["chain"], fake.current)
        return read_chain(validation, session, staged, **kwargs)

    RS.M.read_chain = read_from_range
    RS.stage = lambda *a: (_ for _ in ()).throw(AssertionError("read called stage"))
    try:
        out = RS.read(fake, staged)
    finally:
        _restore(real)
        RS.stage = stage
    assert set(out) == set(RS.bars("ds_sun_cover_and_casters")) and all(v["value"] == "PASS" for v in out.values()), out
    assert [r for r, *_ in seen] == list(RS.SCENES["ds_sun_cover_and_casters"]), seen
    assert all(keep == {3, RANGE} for _, keep, _, _ in seen), seen
    assert S.KEEP_TILES == set(), S.KEEP_TILES
    assert {m["tile"] for m in fake.maps} == {3, RANGE} and fake.current == 1, (fake.maps, fake.current)
    assert 3 not in fake.dropped and RANGE not in fake.dropped, fake.dropped


def test_a_run_never_takes_or_drops_a_kept_tile():
    class World(object):
        def __init__(self):
            self.drops = []

        def call(self, tool, **kw):
            if tool == "jawa/read_paths":
                reads = json.loads(kw["reads"])
                if reads[0]["path"] == "maps.Count":
                    return {"values": [{"state": "ok", "v": 3}]}
                if "tileId" in reads[0]["path"]:
                    return {"values": [{"state": "ok", "v": t} for t in (3, RANGE, 50)]}
                return {"values": [{"state": "ok", "v": 0}, {"state": "ok", "v": 0}]}
            if tool == "jawa/map_drop":
                self.drops.append(kw["mapIndex"])
                return {"success": True, "mapCountBefore": 3, "mapCountAfter": 2}
            if tool == "jawa/world_tile_export":
                path = Path(os.environ.get("TMPDIR", "/tmp")) / "ds_range_tiles.csv"
                # E = 90 - long here (substellar point 0, 0): the range's tile stands at the band's middle (E 85), 51 beside it
                path.write_text("tile,lat,long,biome,temperature\n%d,0,5,Desert,20\n51,0,7,Desert,20\n" % RANGE)
                return {"path": str(path)}
            if tool == "jawa/glow_at":
                return {"hour": 10.0}
            if tool == "jawa/map_info":
                return {"tile": RANGE}
            return {"success": True, "result": "True"}
    w = World()
    S.KEEP_TILES = {3, RANGE}
    try:
        S.drop_maps(w, keep_first=False)
        tile, _ = S.tile_in_band(w, (80.0, 90.0))
    finally:
        S.KEEP_TILES = set()
    assert w.drops == [2], "a map on a kept tile was dropped: indexes %s" % w.drops
    assert tile == 51, "the range's tile was picked for a run's map: %s" % tile


def test_plant_turns_its_row_off_for_its_run_only_and_names_it():
    staged = json.loads(json.dumps(RS.stage(Fake(), _bay("ds_sun_cover_and_casters"))))
    fake, seen, rows = Fake(), [], {}
    os.environ[RS.PLANT_ENV] = "sc_lee_of_solids:directionalShadeEnabled"
    real = _patched(fake, verdicts={"sc_lee_of_solids": "FAIL"}, seen=seen, rows=rows)
    try:
        out = RS.read(fake, staged)
    finally:
        _restore(real)
        del os.environ[RS.PLANT_ENV]
    during = {run: r for run, _, _, r in seen}
    assert during["sc_lee_of_solids"] == {"directionalShadeEnabled": False}, during
    assert during["sc_sun_by_height"] == {} and during["sc_sand_glare"] == {"directionalShadeEnabled": True}, during
    assert rows == {"directionalShadeEnabled": True}, "the planted row was not put back: %s" % rows
    lee = out["inv_wall_lee"]
    assert lee["value"] == "FAIL" and lee["evidence"]["planted"] == {"sc_lee_of_solids": ["directionalShadeEnabled"]}, lee
    assert "planted" not in out["sun_felt_by_height"]["evidence"], out["sun_felt_by_height"]


def test_keep_tree_plant_and_bad_words():
    staged = json.loads(json.dumps(RS.stage(Fake(), _bay("ds_forest_crowns_and_herds"))))
    fake, seen = Fake(), []
    os.environ[RS.PLANT_ENV] = "sc_crown_disc_and_felling:keep_tree"
    real = _patched(fake, seen=seen)
    try:
        RS.read(fake, staged)
    finally:
        _restore(real)
        del os.environ[RS.PLANT_ENV]
    assert [(r, k) for r, _, k, _ in seen] == [("sc_crown_disc_and_felling", True), ("sc_animals_dash", False)], seen
    assert S.CROWNS_KEEP_TREE is False
    for bad in ("lee_of_solids:x", "sc_lee_of_solids", "sc_x:", "sc_lee_of_solids:keep_tree"):
        try:
            RS.plants(bad)
        except ValueError:
            continue
        raise AssertionError("plant word %r was taken" % bad)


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
