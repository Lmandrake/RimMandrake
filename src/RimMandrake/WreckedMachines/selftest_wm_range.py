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
        if tool == "jawa/paint_area":
            self.calls.append((tool, args))
            w, h = [int(n) for n in args["ops"].split(",")[2:]]
            return {"success": True, "failedVerify": 0, "trueCountNow": w * h}
        if tool == "jawa/set_player_settings":
            self.calls.append((tool, args))
            return {"success": True, "area": args.get("area")}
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


class TwentyLines(FakeRange):
    """FakeRange with the game's twenty machine lines (range.json names twenty lines' research projects)."""

    FORGES = {"RM_alloyforge_W", "RM_alloyforge_K", "RM_alloyforge_R"}  # each occupies 5 x 5 cells
    LINES = ("autofarmer", "autoloom", "alloyforge", "ammopress", "assembler", "biofuel", "cannery", "crematorium",
             "distillery", "drill", "fishfarm", "machiningbay", "masonrysaw", "mincer", "smelter", "oven", "emanator",
             "granulator", "neutroamine", "powercell")

    def call(self, tool, **kw):
        if tool == "jawa/thing_set_sample":                # recorded: no stage may sample a generator
            self.calls.append((tool, kw))
        if tool == "jawa/research_availability" and kw.get("project") in RS.V.FACTORY_RESEARCH:
            return {"success": True, "result": {"isFinished": True}}   # the factory mod's research, finished at a start
        if tool == "jawa/cond_eval":                       # the hour: daylight, so sc_three_looks_rows lays its rows
            return {"success": True, "values": [{"pv": 12}]}
        if tool == "jawa/power_net":                       # a fed net, so the powered starts go on to their writes
            return {"success": True, "connected": True,
                    "net": {"hasPowerSource": True, "currentEnergyGainRate": 0.01, "currentStoredEnergy": 0}}
        return FakeRange.call(self, tool, **kw)

    def answer(self, method, args):
        if method == "Machines":
            return "\n".join("MACHINE %s | on true | wrecked RM_%s_W | kludged RM_%s_K | refurbished RM_%s_R | original O_%s"
                             % (k, k, k, k, k) for k in self.LINES)
        return FakeRange.answer(self, method, args)


def _cells_of(tool, args):
    """The cells a staging write names: build_batch/spawn_batch ops 'def:x,z[,...]', set_terrain_batch ops 'x,z',
    spawn_pawn x/z and the opposite corners of each destroy_batch rectangle. Include the full alloy forge footprint."""
    if tool == "jawa/spawn_pawn" and "x" in args:
        return [(int(args["x"]), int(args["z"]))]
    if tool == "jawa/destroy_batch":
        corners = []
        for rect in args["rects"].split(";"):
            x, z, width, height = map(int, rect.split(","))
            corners.extend(((x, z), (x + width - 1, z + height - 1)))
        return corners
    if tool in ("jawa/build_batch", "jawa/spawn_batch", "jawa/set_terrain_batch"):
        out = []
        for op in str(args.get("ops") or "").split(";"):
            nums = (op.split(":", 1)[1] if ":" in op else op).split(",")
            if len(nums) >= 2:
                x, z = int(nums[0]), int(nums[1])
                if tool == "jawa/build_batch" and op.partition(":")[0] in TwentyLines.FORGES:
                    out.extend((x + dx, z + dz) for dx in range(-2, 3) for dz in range(-2, 3))
                else:
                    out.append((x, z))
        return out
    return []


def test_every_staged_write_lies_in_its_sub_bay():
    """sc_three_looks_rows laid its twenty rows six cells apart from a 68-cell sub-bay: the rows reached 90 cells past
    its anchor, into another run's sub-bay, and RM_WM_NeutroamineSynthesizer_Kludged did not stand at (390,220) after
    its build (rehearsal 2026-12-12). Every placing write of a staged run names cells inside its own sub-bay."""
    bad, wrote, cleared = [], set(), set()
    for name in RS.SCENES:
        session = TwentyLines()
        bay = _bay(name)
        staged = json.loads(json.dumps(RS.stage(session, bay)))
        for run, row in staged["runs"].items():
            if run in RS.LIVE_START or run in RS.OTHER_LIST:
                continue
            sx, sz, sw, sh = row["rect"]
            ax, az = row["anchor"]
            if run == "sc_three_looks_rows":
                built = {op.partition(":")[0] for r in row["record"] if r["tool"] == "jawa/build_batch"
                         for op in r["args"]["ops"].split(";")}
                assert session.FORGES <= built, ("missing forge footprints", session.FORGES - built)
            out = sorted({(c[0] - ax, c[1] - az) for r in row["record"] for c in _cells_of(r["tool"], r["args"])
                          if not (sx <= c[0] < sx + sw and sz <= c[1] < sz + sh)})
            if any(_cells_of(r["tool"], r["args"]) for r in row["record"] if r["tool"] == "jawa/build_batch"):
                wrote.add(run)
            if any(r["tool"] == "jawa/destroy_batch" for r in row["record"]):
                cleared.add(run)
            if out:
                bad.append("%s/%s (side %d) writes outside its sub-bay at anchor offsets %s..%s"
                           % (name, run, sw, out[0], out[-1]))
    assert not bad, bad
    assert "sc_three_looks_rows" in cleared, "the art row clear was never exercised"
    # The fake game answers enough for these runs to build; a run that stops before its builds is not read by this test.
    blind = {"sc_three_looks_rows", "sc_cell_and_emanator", "sc_marks_agree", "sc_every_machine_onboarded",
             "sc_carry_wreck_home"} - wrote
    assert not blind, "these runs built nothing on the fake game, so their writes were not read: %s" % sorted(blind)


class LetterContext(object):
    """A chain's context whose clock stops (the research-finished letter pauses the game) with the project finished or
    not."""

    def __init__(self, finished):
        self.finished, self.calls, self.notes = finished, [], []

    def wait_ticks(self, n):
        raise RS.V.ExpectationFailed("UNMEASURED: the range clock stopped after 5659 of %d tick(s): fault" % n)

    def bridge_call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/research_availability":
            return {"success": True, "result": {"isFinished": self.finished}}
        return {"success": True, "closedCount": 1}

    def _record(self, what, result):
        self.notes.append(what)


def test_research_letter_is_closed_only_when_the_project_finished():
    """The researcher finishing the first project opens a letter that pauses the game; the clock stood still and the run,
    and every later run, was cancelled (rehearsal 2026-12-12). A stop with the project finished closes the letter; a stop
    with it unfinished stays UNMEASURED."""
    done = LetterContext(True)
    RS.V._wait_past_research_letter(done, 15000, "RM_P")
    assert ("jawa/window_list_close", {"action": "close", "typeName": "Dialog_NodeTree", "closeAll": True}) in done.calls
    open_ = LetterContext(False)
    try:
        RS.V._wait_past_research_letter(open_, 15000, "RM_P")
        raise AssertionError("a stop with the project unfinished passed")
    except RS.V.ExpectationFailed as exc:
        assert "clock stopped" in str(exc)
    assert not [c for c in open_.calls if c[0] == "jawa/window_list_close"], "a window closed with nothing finished"


def test_staging_never_samples_a_generator():
    """A generator sampled in staging (the security crate's Anomaly Tome) logged "Research book had no valid projects"
    and the error made the whole range SITE (rehearsal 2026-12-12). No stage sends jawa/thing_set_sample."""
    for name in RS.SCENES:
        session = TwentyLines()
        RS.stage(session, _bay(name))
        sampled = [a for tool, a in session.calls if tool == "jawa/thing_set_sample" and a.get("kind") != "list"]
        assert not sampled, "%s samples generators in its stage: %s" % (name, sampled[:2])


def test_switch_scenes_see_the_factory_menu_and_its_cell():
    """With every line off no factory machine read as in the build menu: each start resets research, and the menu shows
    a factory machine only with its research done. The power cell's line off read no base-game cell: the sampled
    generator (RoomLoot_Default) lists none (rehearsal 2026-12-12)."""
    import inspect
    for chain in (RS.V.scene_switch_machine_off, RS.V.scene_all_switches_off):
        src = inspect.getsource(chain)
        assert 0 <= src.find("_factory_researched(") < src.find("START_MARK("), chain.__name__
    session = TwentyLines()
    try:
        RS.V._reads(_context(session), ("powercell",), gen=True)
    except RS.V.ExpectationFailed:
        pass
    sampled = [a for tool, a in session.calls if tool == "jawa/thing_set_sample" and a.get("kind") != "list"]
    assert sampled and all(a.get("kind") == "thingSetMaker" and a.get("def") == "MapGen_AncientComplex_SecurityCrate"
                           for a in sampled), sampled
    game = Floor()
    try:
        RS.V._factory_researched(_context(game), "sc_x")
    except RS.V.ExpectationFailed:
        pass
    asked = [a.get("project") for tool, a in game.calls if tool == "jawa/research_finish_project"]
    assert asked == list(RS.V.FACTORY_RESEARCH), asked
    assert not any(tool == "jawa/research_bulk" for tool, _ in game.calls), game.calls
    game_all = Floor()
    try:
        RS.V._factory_researched(_context(game_all), "sc_x", every=True)
    except RS.V.ExpectationFailed:
        pass
    assert ("jawa/research_bulk", {"mode": "finish_all"}) in game_all.calls, game_all.calls
    assert "every=True" in inspect.getsource(RS.V.scene_all_switches_off), "every original's own research, all lines off"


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


def test_each_run_works_in_its_own_sub_bay():
    """On the shared range a free colonist took another run's work (2026-12-11): each run's area is its sub-bay, painted
    before its stage and its read; a run whose start is placed in its read (another map or save) is not confined."""
    session = FakeRange()
    bay = _bay("smelter_comes_home")
    staged = json.loads(json.dumps(RS.stage(session, bay)))
    painted = [a["ops"] for t, a in session.calls if t == "jawa/paint_area"]
    want = ["%d,%d,%d,%d" % tuple(RS._sub_rect(bay, cell)) for run, cell in RS.layout("smelter_comes_home")[0]
            if run not in RS.LIVE_START and run not in RS.OTHER_LIST]
    assert painted == want, (painted, want)
    bound = {a["pawnId"] for t, a in session.calls if t == "jawa/set_player_settings"}
    spawned = {r["result"]["pawns"][0]["id"] for row in staged["runs"].values() for r in row["record"]
               if r["tool"] == "jawa/spawn_pawn" and r["args"].get("faction") == "player"}
    assert spawned and bound == spawned, (bound, spawned)
    reader = FakeRange()
    RS.read(reader, staged)
    read_painted = [a["ops"] for t, a in reader.calls if t == "jawa/paint_area"]
    assert read_painted == want, (read_painted, want)


class Floor(WS.StalledSession):
    """A fake game (whose start reads are healthy) that keeps each built footprint; every machine is 5 x 5, the largest
    of the factory lines."""

    def __init__(self, refuse_work=()):
        WS.StalledSession.__init__(self, proof=True)
        self.rects, self.refuse_work = [], refuse_work

    def call(self, tool, **kw):
        if tool == "jawa/get_defs" and kw.get("fields") == "size":
            self.calls.append((tool, kw))
            return {"success": True, "defs": [{"defName": d.split("/", 1)[1], "fields": {"size": {"x": 5, "z": 5}}}
                                              for d in kw["defs"].split(";")]}
        if tool == "jawa/build_batch":
            x, z = [int(n) for n in kw["ops"].split(":")[1].split(",")[:2]]
            self.rects.append((x - 2, z - 2, x + 2, z + 2))
        if tool == "jawa/set_work_priority" and kw.get("workType") in self.refuse_work and kw.get("priority"):
            self.calls.append((tool, kw))
            return {"success": False, "message": "work type disabled for this pawn"}
        return WS.StalledSession.call(self, tool, **kw)


def _context(game, anchor=(100, 100)):
    from suite import TestContext
    t = TestContext(game, anchor=anchor)
    t.feed, t.wait_ticks, t.screenshot, t.mark_log = False, (lambda n, **kw: None), (lambda *a, **kw: None), (lambda: None)
    return t


def test_take_apart_machines_stand_apart():
    """sc_no_handouts staged each machine's three levels two cells apart: 134 of its 180 builds destroyed a machine it had
    placed (build_batch `displaced`, rehearsal 2026-12-11), and its take-apart read a quarter of what it named."""
    game = Floor()
    t = _context(game)
    RS.V.START_MARK = lambda ctx, sid: (_ for _ in ()).throw(RS.M.Staged(sid))
    RS.M.bind(RS.V)
    try:
        dict(RS.V.suite.chains)["scene_no_handouts"](t)
    except RS.M.Staged:
        pass
    rects = game.rects
    assert len(rects) == 3 * 3 * 6, "the fake lists six lines: %d builds" % len(rects)
    for i, a in enumerate(rects):
        assert 100 - 40 <= a[0] and a[2] < 100 + 40 and 100 - 44 <= a[1] and a[3] < 100 + 44, ("off the floor", a)
        for b in rects[i + 1:]:
            assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1], ("footprints overlap", a, b)


def test_colonist_takes_the_work_of_its_scenes():
    """12 of 16 staged colonists had Construction off and never uninstalled or repaired (read live 2026-12-11); 3 of 30
    could not construct or research at all."""
    game = Floor()
    pid = RS.V._colonist(_context(game), 1, 2)
    work = {(a["workType"], a["priority"]) for tool, a in game.calls if tool == "jawa/set_work_priority" and a["pawnId"] == pid}
    assert work == {("Construction", 3)}, "a colonist who is not the researcher keeps Research as the game set it: %s" % work
    game = Floor()
    RS.V._colonist(_context(game), 1, 2, research=True)
    assert {(a["workType"], a["priority"]) for t, a in game.calls if t == "jawa/set_work_priority"} == {("Construction", 3), ("Research", 3)}
    game = Floor()
    RS.V._colonist(_context(game), 1, 2, research=False)
    assert {(a["workType"], a["priority"]) for t, a in game.calls if t == "jawa/set_work_priority"} == {("Construction", 3), ("Research", 0)}
    # a caravan crew unloads its pack animal by Hauling work before it can install the carried wreck (sc_caravan_wreck_home)
    game = Floor()
    RS.V._colonist(_context(game), 1, 2, hauling=True)
    assert {(a["workType"], a["priority"]) for t, a in game.calls if t == "jawa/set_work_priority"} == {("Construction", 3), ("Hauling", 3)}
    import inspect
    assert inspect.getsource(RS.V.scene_caravan_wreck_home).count("hauling=True") == 2, "the caravan crew hauls"

    class OnceUnable(Floor):
        def call(self, tool, **kw):
            if tool == "jawa/set_work_priority" and not any(t == "jawa/set_draft" for t, _ in self.calls):
                self.calls.append((tool, kw))
                return {"success": False, "message": "'Construction' is DISABLED for this pawn"}
            return Floor.call(self, tool, **kw)
    game = OnceUnable()
    RS.V._colonist(_context(game), 1, 2)
    tools = [t for t, _ in game.calls]
    assert tools.count("jawa/spawn_pawn") == 2 and tools.count("jawa/set_draft") == 1, "the unable colonist stands aside: %s" % tools
    game = Floor(refuse_work=("Construction",))
    try:
        RS.V._colonist(_context(game), 1, 2)
    except RS.V.ExpectationFailed as exc:
        assert str(exc).startswith("UNMEASURED"), exc
        assert [t for t, _ in game.calls].count("jawa/spawn_pawn") == RS.V.COLONIST_TRIES
    else:
        raise AssertionError("a colonist who cannot construct was staged as a worker")


def test_each_start_clears_the_study_records():
    """A finished project force-completes the study of each thing it requires (ResearchManager), and every run's staging
    is in the saved range before any read: sc_study_opens_first_project read the smelter studied 3 of 3 at its start
    (rehearsal 2026-12-11). A start clears the study records as it clears research."""
    game = Floor()
    RS.V._start(_context(game), "sc_test")
    tools = [(tool, a.get("mode") or a.get("action")) for tool, a in game.calls]
    assert ("jawa/study_record", "reset_all") in tools, tools
    assert tools.index(("jawa/study_record", "reset_all")) > tools.index(("jawa/research_bulk", "reset_all")), tools

    class Refuses(Floor):
        def call(self, tool, **kw):
            if tool == "jawa/study_record":
                return {"success": False, "message": "A study reset refuses a campaign."}
            return Floor.call(self, tool, **kw)
    try:
        RS.V._start(_context(Refuses()), "sc_test")
    except RS.V.ExpectationFailed as exc:
        assert str(exc).startswith("UNMEASURED"), exc
    else:
        raise AssertionError("a start whose study reset was refused went on")


def test_a_build_that_destroys_a_placed_thing_fails_the_staging():
    class Crowd(Floor):
        def call(self, tool, **kw):
            out = Floor.call(self, tool, **kw)
            if tool == "jawa/build_batch" and kw["ops"].startswith("B:"):
                return dict(out, displaced=[{"destroyed": "A", "x": 10, "z": 10}])
            return out
    t = _context(Crowd())
    RS.V._build(t, "A", 10, 10)
    try:
        RS.V._build(t, "B", 10, 12)
    except RS.V.ExpectationFailed as exc:
        assert "destroyed what the scene had placed" in str(exc), exc
    else:
        raise AssertionError("a build that destroyed a staged machine passed")


def test_a_downed_pawn_is_named_not_cast():
    class Lying(FakeRange):
        def _look(self, tool, **args):
            if tool == "jawa/list_pawns" and "rect" in args:
                return {"success": True, "pawns": [{"id": "Pawn_1"}, {"id": "Pawn_2", "downed": True}]}
            return FakeRange._look(self, tool, **args)
    row = {}
    assert RS._pin(Lying(), [0, 0, 10, 10], row) == ["Pawn_1"]
    assert row["not_cast"] == [{"id": "Pawn_2", "x": None, "z": None, "downed": True, "dead": None}], row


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
        if tool == "jawa/list_things":
            return {"success": True, "things": []}
        if tool == "jawa/static_call" and args.get("method") == "Placement":
            defs = [line.split(" | wrecked ", 1)[1].split(" | ", 1)[0]
                    for line in self.answer("Machines", "").splitlines()]
            return {"success": True, "result": "\n".join("PLACE %s | where ruin" % d
                                                          for d in defs + [RS.V.COMPONENT])}
        if tool == "jawa/world_tile_map_generate":
            self.maps.append({"mapId": len(self.maps) + 10, "tile": args["tile"]})
            self.calls.append((tool, args))
            return {"success": True}
        if tool == "jawa/settlement_remove":
            self.dropped.append(args["tile"])
            self.maps = [m for m in self.maps if m["tile"] != args["tile"]]
            return {"success": True}
        if tool == "jawa/world_mutators_get":
            return {"success": True, "tiles": [{"tile": 100 + i, "mutators": "AncientRuins" if i % 2 else ""} for i in range(2 * max(RS.V.RUIN_MAPS, RS.V.ORDINARY_MAPS))]}
        if tool == "jawa/tile_settleable":
            return {"success": True, "tiles": [{"tile": int(x), "settleable": True} for x in args["tiles"].split(",")]}
        return FakeRange._look(self, tool, **args)


def test_world_map_runs_start_off_the_range_and_drop_only_their_maps():
    staged = json.loads(json.dumps(RS.stage(WorldFake(), _bay("wrecks_in_the_world"))))
    assert all(row["skipped"] == "start placed in the read" for row in staged["runs"].values()), staged["runs"]
    game = WorldFake()
    seen, generated, loaded_at_start = [], [], []
    real = game._look

    def look(tool, **args):
        if tool == "jawa/static_call" and args.get("method") == "Loaded":
            seen.append(game.current)
            generated.append([])
            loaded_at_start.append({m["mapId"] for m in game.maps})
        if tool == "jawa/world_tile_map_generate":
            generated[-1].append(args["tile"])
        return real(tool, **args)
    game._look = look
    readings = RS.read(game, staged)
    assert set(readings) == set(RS.bars("wrecks_in_the_world")), sorted(readings)
    assert seen[:2] == [0, 0], "the placement runs did not start on the green room: maps %s" % seen
    assert {m["mapId"] for m in game.maps} == {0, 1} and game.current == 1, (game.maps, game.current)
    assert [len(tiles) for tiles in generated[:2]] == [RS.V.RUIN_MAPS, RS.V.ORDINARY_MAPS], generated
    assert loaded_at_start == [{0, 1}] * len(RS.SCENES["wrecks_in_the_world"]), loaded_at_start
    assert sorted(game.dropped) == sorted(tile for tiles in generated for tile in tiles), (game.dropped, generated)


def test_the_planted_row_is_the_first_of_its_line_on_the_shared_map():
    """PlantLighterWrecked plants the first spawned Kludged machine of the control row's line on the map. On the range every
    bay of ancient_factory_floor shares one map, and the plant took another run's Kludged alloy forge (57906, not the
    control row's 58370: ArchSmall rehearsal 2026-12-13 21:24 PST). sc_three_looks_rows is staged before every other run
    of its scene; the layout of the sub-bays and the order of the reads do not move."""
    name = "ancient_factory_floor"
    order, original = [], RS.M.stage_chain

    def recording(V, session, chain, *args, **kw):
        order.append(chain)
        return original(V, session, chain, *args, **kw)

    RS.M.stage_chain = recording
    try:
        staged = RS.stage(TwentyLines(), _bay(name))
    finally:
        RS.M.stage_chain = original
    assert order and order[0] == "scene_three_looks_rows", order
    cells, _ = RS.layout(name)
    bay = _bay(name)
    assert [run for run, _ in cells] == list(RS.SCENES[name]), "the layout keeps the scene's order"
    assert {run: staged["runs"][run]["rect"] for run, _ in cells} == {run: RS._sub_rect(bay, c) for run, c in cells}
    # The range is one map for every scene, and scene_range stages the scenes in range.json's order: staged first in its
    # own scene only, the plant still took a Kludged alloy forge that smelter_comes_home had staged before it (57906, not
    # the control row's 58220: ArchSmall rehearsal 2026-12-14 00:26 PST). Its scene is staged first on the range.
    first = json.loads((VERSION / "range.json").read_text())["scenes"][0]["name"]
    assert set(RS.STAGE_FIRST) <= set(RS.SCENES[first]), "range.json stages %s first, not the scene of %s" % (first, RS.STAGE_FIRST)


def test_planted_row_keeps_its_read_order():
    from unittest.mock import patch

    import live_plan

    name = "ancient_factory_floor"
    plan = live_plan.parse((VERSION / "live_plan.md").read_text(encoding="utf-8"))["scenarios"]
    expected = [RS.chain_of(run) for row in plan if row["name"] == name for run in row["runs"]]
    staged = RS.stage(TwentyLines(), _bay(name))
    with patch.object(RS.M, "read_chain", return_value={"components": [], "maps_made": False}) as reader:
        RS.read(FakeRange(), staged)
    actual = [call.args[2]["chain"] for call in reader.call_args_list]
    assert actual == expected, (actual, expected)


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
