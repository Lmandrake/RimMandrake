#!/usr/bin/env python3
"""Selftest: Graffiti's range adapter (range_scenes.py) against its live plan, test table and range.json. No game, no bridge.

Boundary: design/specs/2026-12-10-quiet-range/boundary.md (the WreckedMachines adapter is the model: selftest_wm_range.py).
Run: python3 src/RimMandrake/Graffiti/selftest_graffiti_range.py
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils"))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils" / "modcheck"))
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "rimflow"))
import range_scenes as RS  # noqa: E402
import scene_modcheck as M  # noqa: E402

VERSION = ROOT / "design" / "concepts" / "Graffiti" / "version"
RANGE_TILE, ROOM_TILE = 7, 9
ROOM_SIZE = (200, 180)          # a green room that is not square, so a swapped axis shows
ROOM_PAWNS = ("Room_A", "Room_B")


class Run(object):
    def __init__(self, why, tick_from, tick):
        self.why, self.tick_from, self.tick = why, tick_from, tick


class FakeRange(object):
    """A scene-library session over a small model of two maps: the range (things and pawns that the stage places) and
    the green room (two pawns of its own)."""

    def __init__(self):
        self.id, self.tick, self._insession, self.contract = "drv", 0, True, None
        self.calls, self.things, self.pawns, self.n, self.current = [], [], {}, 0, 0
        self.room_pawns = {p: {"id": p, "x": 5, "z": 5} for p in ROOM_PAWNS}

    def _look(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "jawa/set_current_map":
            if args.get("mapId") == -1:
                return {"success": False, "details": {"loadedMaps": [{"mapId": 0, "tile": RANGE_TILE},
                                                                     {"mapId": 1, "tile": ROOM_TILE}]}}
            self.current = args["mapId"]
            return {"success": True}
        if tool == "jawa/map_info":
            if self.current == 1:
                return {"success": True, "tile": ROOM_TILE, "sizeX": ROOM_SIZE[0], "sizeZ": ROOM_SIZE[1]}
            return {"success": True, "tile": RANGE_TILE, "sizeX": 400, "sizeZ": 400}
        if tool == "jawa/spawn_pawn":
            self.n += 1
            row = {"id": "Pawn_%d" % self.n, "x": args.get("x"), "z": args.get("z")}
            (self.room_pawns if self.current == 1 else self.pawns)[row["id"]] = row
            return {"success": True, "pawns": [dict(row)]}
        if tool == "jawa/list_pawns":
            pool = self.room_pawns if self.current == 1 else self.pawns
            r = [int(v) for v in args["rect"].split(",")] if args.get("rect") else None
            return {"success": True, "pawns": [dict(p) for p in pool.values() if r is None or (
                p.get("x") is not None and r[0] <= p["x"] < r[0] + r[2] and r[1] <= p["z"] < r[1] + r[3])]}
        if tool == "jawa/pawn_force_incapacitate":
            (self.room_pawns if self.current == 1 else self.pawns).pop(args["pawn"], None)
            return {"success": True}
        if tool == "jawa/pen_pin":
            return {"success": True, "pawns": [{"pawn": p, "job": "Wait"} for p in args["pawns"].split(",")]}
        if tool == "jawa/paint_area":
            w, h = [int(n) for n in args["ops"].split(",")[2:]]
            return {"success": True, "failedVerify": 0, "trueCountNow": w * h}
        if tool == "jawa/set_player_settings":
            return {"success": True, "area": args.get("area")}
        if tool == "jawa/set_pawn_backstory":
            return {"success": True, "disabledWorkTypes": []}
        if tool == "jawa/pawn_traits":
            return {"success": True, "traits": []}
        if tool in ("jawa/spawn_batch", "jawa/build_batch"):
            for op in str(args.get("ops") or "").split(";"):
                if ":" in op:
                    d, _, xy = op.partition(":")
                    n = xy.split(",")
                    self.things.append((d, int(n[0]), int(n[1])))
        if tool == "jawa/list_things":
            r = [int(v) for v in args["rect"].split(",")] if args.get("rect") else None
            want = set(str(args.get("defName") or "").split(",")) - {""}
            return {"success": True, "things": [{"def": d, "x": x, "z": z} for d, x, z in self.things
                                                if (not want or d in want) and (r is None or (
                                                    r[0] <= x < r[0] + r[2] and r[1] <= z < r[1] + r[3]))]}
        return {"success": True}

    def run(self, until, limit, speed, record=None):
        self.tick += until
        return Run("hit", self.tick - until, self.tick)


def _spec():
    return json.loads((VERSION / "range.json").read_text(encoding="utf-8"))


def _bay(name, at=(10, 10)):
    w, h = next(s["size"] for s in _spec()["scenes"] if s["name"] == name)
    return {"name": name, "rect": [at[0], at[1], w, h]}


def _staged(name):
    session = FakeRange()
    return session, json.loads(json.dumps(RS.stage(session, _bay(name))))   # saved as JSON between stage and read


def test_scenes_and_bars_equal_the_live_plan_and_range_json():
    import live_plan
    plan = live_plan.parse((VERSION / "live_plan.md").read_text(encoding="utf-8"))["scenarios"]
    spec = _spec()
    want = {row["name"]: (tuple(row["runs"]), set(row["bars"])) for row in plan}
    adapter = {name: (runs, set(RS.bars(name))) for name, runs in RS.SCENES.items()}
    ranged = {s["name"]: (tuple(s["runs"]), set(s["bars"])) for s in spec["scenes"]}
    assert adapter == want, "adapter scenes differ from the live plan"
    assert ranged == want, "range.json scenes differ from the live plan"
    version = json.loads((VERSION / "VERSION.json").read_text(encoding="utf-8"))["version"]
    assert spec["mod"] == "Graffiti" and spec["version"] == version, (spec["mod"], spec["version"], version)
    for s in spec["scenes"]:
        _, size = RS.layout(s["name"])
        assert s["size"] == [max(3, size[0]), max(3, size[1])], (s["name"], s["size"], size)
        assert s["module"] == "src/RimMandrake/Graffiti/range_scenes.py" and s["reads_needs"] is False, s["name"]


def test_bars_are_the_test_tables_decides():
    """Each scene's bar is decided (test_table.json bars[].decides) by a run of that scene, and each bar that a run of
    the plan decides is read by some scene."""
    table = json.loads((VERSION / "test_table.json").read_text(encoding="utf-8"))
    deciders = {row["id"]: set(row.get("decides") or []) for row in table["bars"]}
    runs = {r for rs in RS.SCENES.values() for r in rs}
    assert runs <= set(table["tests"]), sorted(runs - set(table["tests"]))
    for scene, rs in RS.SCENES.items():
        for bar in RS.bars(scene):
            assert deciders.get(bar, set()) & set(rs), "%s reads %s, which no run of it decides" % (scene, bar)
    read = {bar for scene in RS.SCENES for bar in RS.bars(scene)}
    unread = sorted(bar for bar, by in deciders.items() if by & runs and bar not in read)
    assert not unread, "bars decided by a run of the plan and read by no scene: %s" % unread
    # A bar's reading joins only the runs of the scenes that read it: a decider outside them never reaches the bar.
    unjoined = {}
    for bar in read:
        joined = {r for scene, rs in RS.SCENES.items() if bar in RS.bars(scene) for r in rs}
        if (deciders[bar] & runs) - joined:
            unjoined[bar] = (deciders[bar] & runs) - joined
    # the two that range_scenes.py's docstring names
    known = {"inv_mark_art_set": {"sc_spree_variety"}, "inv_viewer_mood": {"sc_hostile_thought"}}
    assert unjoined == known, "deciding runs that reach no reading of their bar: %s, expected %s" % (unjoined, known)


def test_every_run_names_a_chain_of_validation():
    chains = dict(RS.V.suite.chains)
    for runs in RS.SCENES.values():
        for run in runs:
            assert RS.chain_of(run) in chains, "%s names no chain of validation.py" % run


def test_bay_staged_runs_reach_their_start_mark():
    """A scene module holds the START_MARK it imported; the mark reaches it only through validation.start_mark, which
    reads the name that scene_modcheck swaps. A chain whose mark never fires stages nothing that the read can replay."""
    seen = set()
    for name, runs in RS.SCENES.items():
        if not set(runs) & set(RS.BAY_STAGED):
            continue
        _, staged = _staged(name)
        for run in runs:
            if run not in RS.BAY_STAGED:
                continue
            row = staged["runs"][run]
            assert row["marked"] and not row["stage_components"], (run, row["stage_components"][:2])
            assert row["record"], "%s recorded no bay write" % run
            seen.add(run)
    assert seen == set(RS.BAY_STAGED), sorted(set(RS.BAY_STAGED) - seen)
    for run in RS.BAY_STAGED:
        chain = dict(RS.V.suite.chains)[RS.chain_of(run)]
        chain = getattr(chain, "__wrapped__", chain)                       # the suite's step wrapper
        src = Path(chain.__code__.co_filename).read_text(encoding="utf-8")
        assert 'start_mark(t, "%s")' % run in src, "%s's chain has no start_mark of its own run" % run


def test_live_start_and_off_range_runs_are_named_with_their_reason():
    every = [r for rs in RS.SCENES.values() for r in rs]
    assert len(every) == len(set(every)) == 30, len(every)          # live_plan.md: 5 scenarios, 30 runs
    assert set(RS.BAY_STAGED) | set(RS.LIVE_START) == set(every) and not set(RS.BAY_STAGED) & set(RS.LIVE_START)
    assert set(RS.OFF_RANGE) == set(RS.LIVE_START)
    assert set(RS.REASONS) == set(RS.LIVE_START), sorted(set(RS.REASONS) ^ set(RS.LIVE_START))
    groups = ("CENTRE_SITE", "RECRUITS", "CASTS_COLONY", "OWN_SAVE")
    for run, why in RS.REASONS.items():
        group, _, text = why.partition(": ")
        assert group in groups and len(text) > 20, (run, why)
        assert RS.side(run) == RS.NO_BAY, run
    doc = RS.__doc__
    for word in groups + tuple(RS.BAY_STAGED):
        assert word in doc, "the module docstring does not give the reason %s" % word
    _, staged = _staged("dn_social_wall")
    for run, row in staged["runs"].items():
        assert row["skipped"].endswith(RS.REASONS[run]) and not row["record"], (run, row.get("skipped"))
    return "runs %d: bay-staged %d, live-start %d with a reason" % (len(every), len(RS.BAY_STAGED), len(RS.REASONS))


def test_sub_bays_fit_and_do_not_overlap():
    n = pairs = 0
    for name in RS.SCENES:
        bay = _bay(name)
        x, z, w, h = bay["rect"]
        rects = []
        for run, cell in RS.layout(name)[0]:
            ax, az = RS._anchor(bay, cell)
            sx, sz, sw, sh = RS._sub_rect(bay, cell)
            assert x <= sx and sx + sw <= x + w and z <= sz and sz + sh <= z + h, (name, run)
            assert sx <= ax < sx + sw and sz <= az < sz + sh, (name, run)
            rects.append((run, (sx, sz, sw, sh)))
        for i, (ra, a) in enumerate(rects):
            for rb, b in rects[i + 1:]:
                apart = a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
                assert apart, "%s: %s and %s overlap" % (name, ra, rb)
                pairs += 1
        n += len(rects)
    return "sub-bays %d, pairs apart %d, overlaps 0 (limit 0)" % (n, pairs)


def _cells_of(tool, args):
    """The cells a staging write names: spawn/build ops 'def:x,z', terrain ops 'def:x,z,w,h' (corners), spawn_pawn x/z,
    destroy_batch and set_fog rect corners."""
    def corners(text):
        out = []
        for rect in str(text).split(";"):
            x, z, w, h = map(int, rect.split(",")[:4])
            out.extend(((x, z), (x + w - 1, z + h - 1)))
        return out
    if tool == "jawa/spawn_pawn" and "x" in args:
        return [(int(args["x"]), int(args["z"]))]
    if tool == "jawa/destroy_batch":
        return corners(args["rects"])
    if tool == "jawa/set_fog" and args.get("rect"):
        return corners(args["rect"])
    if tool == "jawa/set_terrain_batch":
        return [c for op in str(args.get("ops") or "").split(";") if op
                for c in corners(op.partition(":")[2] if len(op.partition(":")[2].split(",")) == 4 else
                                 op.partition(":")[2] + ",1,1")]
    if tool in ("jawa/build_batch", "jawa/spawn_batch"):
        out = []
        for op in str(args.get("ops") or "").split(";"):
            nums = op.partition(":")[2].split(",")
            if len(nums) >= 2:
                out.append((int(nums[0]), int(nums[1])))
        return out
    return []


def test_every_staged_write_lies_in_its_sub_bay():
    """Every write a bay-staged run makes before its mark names cells inside its own sub-bay (the fake session sees each
    write the stage sends, replayed or not)."""
    bad, read, n_cells = [], set(), 0
    for name, runs in RS.SCENES.items():
        if not set(runs) & set(RS.BAY_STAGED):
            continue
        session, staged = _staged(name)
        for run in runs:
            if run not in RS.BAY_STAGED:
                continue
            row = staged["runs"][run]
            sx, sz, sw, sh = row["rect"]
            cells = [c for r in row["record"] for c in _cells_of(r["tool"], r["args"])]
            n_cells += len(cells)
            if cells:
                read.add(run)
            out = sorted({c for c in cells if not (sx <= c[0] < sx + sw and sz <= c[1] < sz + sh)})
            if out:
                bad.append("%s/%s (side %d) writes outside its sub-bay %s at %s..%s" % (name, run, sw, row["rect"],
                                                                                      out[0], out[-1]))
        sent = [c for t, a in session.calls for c in _cells_of(t, a)]
        bays = [r for r in (staged["runs"][x]["rect"] for x in runs if x in RS.BAY_STAGED)]
        stray = [c for c in sent if not any(b[0] <= c[0] < b[0] + b[2] and b[1] <= c[1] < b[1] + b[3] for b in bays)]
        if stray:
            bad.append("%s: the stage sent writes outside every bay-staged sub-bay, e.g. %s" % (name, stray[:3]))
    assert not bad, bad
    assert read == set(RS.BAY_STAGED), "these runs wrote no cell on the fake game: %s" % sorted(set(RS.BAY_STAGED) - read)
    return "cells read %d, outside a sub-bay 0 (limit 0), runs %d" % (n_cells, len(read))


def test_read_never_calls_stage_and_sends_no_staged_bay_write():
    for name in ("dn_spree_corridor", "dn_gallery_and_devout"):
        _, staged = _staged(name)
        marked = [r for r, row in staged["runs"].items() if row.get("marked")]
        assert marked, "no run of %s reached its start mark on the fake game" % name
        real_stage = RS.stage
        RS.stage = lambda *a, **k: (_ for _ in ()).throw(AssertionError("read called stage"))
        try:
            reader = FakeRange()
            readings = RS.read(reader, staged)
        finally:
            RS.stage = real_stage
        assert set(readings) == set(RS.bars(name)), sorted(readings)
        staged_writes = {(row["tool"], json.dumps(row["args"], sort_keys=True))
                         for r in marked for row in staged["runs"][r]["record"]}
        sent = {(t, json.dumps(a, sort_keys=True)) for t, a in reader.calls}
        assert not staged_writes & sent, "read sent a bay write that the stage made: %s" % sorted(staged_writes & sent)[:2]


def test_off_range_runs_read_live_on_the_green_room_centre():
    """Each OFF_RANGE run is read on the green room, live, at that map's centre, with no rect; the range is current again
    after it; each bay-staged run is read on the range in its sub-bay."""
    for name in RS.SCENES:
        _, staged = _staged(name)
        reader = FakeRange()
        seen = []
        real = M.read_chain

        def spy(V, session, row, live=False, confine_to=None):
            seen.append((row["chain"], list(row["anchor"]), live, confine_to, session.current))
            return dict(marked=True, components=[], maps_made=False, reloads=0, live_calls=0)
        M.read_chain = spy
        try:
            RS.read(reader, staged)
        finally:
            M.read_chain = real
        assert [s[0] for s in seen] == [RS.chain_of(r) for r in RS.SCENES[name]], name
        for run, (chain, anchor, live, confine, current) in zip(RS.SCENES[name], seen):
            if run in RS.OFF_RANGE:
                want = (list((ROOM_SIZE[0] // 2, ROOM_SIZE[1] // 2)), True, None, 1)
            else:
                want = (staged["runs"][run]["anchor"], False, staged["runs"][run]["rect"], 0)
            assert (anchor, live, confine, current) == want, (name, run, (anchor, live, confine, current), want)
        assert reader.current == 0, "%s's read did not end on the range" % name


def test_green_room_keeps_its_own_pawns_and_drops_a_runs_newcomers():
    RS._GREEN_ROOM.clear()
    s = FakeRange()
    s.current = 1
    room = {"mapId": 1, "tile": ROOM_TILE}
    assert RS.tidy_green_room(s, room) == []
    s._look("jawa/spawn_pawn", kindDef="Colonist", x=50, z=50, faction="player")
    newcomer = "Pawn_%d" % s.n
    s.room_pawns["Dead_1"] = {"id": "Dead_1", "dead": True}
    assert RS.tidy_green_room(s, room) == [newcomer]
    assert set(s.room_pawns) == set(ROOM_PAWNS) | {"Dead_1"}, sorted(s.room_pawns)
    RS._GREEN_ROOM.clear()


class _T(object):
    """A TestContext stand-in for the read helpers: `session` is a bridge with or without the run's rect."""

    def __init__(self, rect):
        self.session = type("B", (), {"rect": rect})()
        self.anchor = (60, 60)
        self.calls = []

    def _guard(self):
        return True

    def bridge_call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/map_info":
            return {"sizeX": 250, "sizeZ": 240}
        if tool == "jawa/list_pawns":
            return {"pawns": [{"id": "b"}, {"id": "a"}]}
        return {"success": True}

    def clear_area(self, size=40):
        self.calls.append(("clear_area", {"size": size}))


def test_reads_on_the_range_stay_in_the_runs_rect():
    V = RS.V
    rect = [40, 40, 48, 48]
    on, off = _T(rect), _T(None)
    assert V._whole_map(on) == "40,40,48,48" and V._whole_map(off) == "0,0,250,240"
    assert [p["id"] for p in V._all_colonists(on)] == ["a", "b"]
    V._all_colonists(off)
    assert ("jawa/list_pawns", {"limit": 200, "rect": "40,40,48,48"}) in on.calls, on.calls
    assert off.calls[-1] == ("jawa/list_pawns", {"limit": 200})
    who = "WHO Ann pos=(41, 0, 41) mood=1 || Bob pos=(10, 0, 10) mood=2 || Cat mood=3"
    assert V._who_in(who, rect) == "WHO Ann pos=(41, 0, 41) mood=1 || Cat mood=3"
    marks = "(41, 0, 87) RM_Graffiti_Mockery a\n(88, 0, 41) RM_Graffiti_Mockery b\nheader line"
    assert V._marks_line_in(marks, rect) == "(41, 0, 87) RM_Graffiti_Mockery a\nheader line"
    assert V._MAP_WIDE["Who"] is V._who_in and V._MAP_WIDE["Marks"] is V._marks_line_in


def test_prep_site_on_the_range_clears_things_only_in_its_square():
    V = RS.V
    on, off = _T([30, 30, 60, 60]), _T(None)
    V._prep_site(on, 40)
    V._prep_site(off, 40)
    tools_on = [t for t, _ in on.calls]
    assert "clear_area" not in tools_on and "jawa/weather_set" not in tools_on, tools_on
    assert ("jawa/destroy_batch", {"rects": "40,40,40,40", "categories": "All"}) in on.calls, on.calls
    assert [t for t, _ in off.calls][:1] == ["clear_area"] and "jawa/weather_set" in [t for t, _ in off.calls]


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for name, fn in tests:
        try:
            note = fn()
            print("PASS", name, "(%s)" % note if note else "")
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL", name, "%s: %s" % (type(exc).__name__, str(exc)[:600]))
    print("%d of %d green" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
