#!/usr/bin/env python3
"""selftest_provision.py - a staged scene or walk is provisioned by its tool, unless it says why not (provision.py).

The danger: WreckedMachines review 005 (WM5-1, 2026-12-20): the walk's Jawas had nothing to drink, all dehydrated by
morning, one in a psychotic break. Red before the fix: a staged map with thirsty colonists and no stock reads SHORT.
Green after: provide() leaves meals and water on free cells near them and every need full. The opt-out stays bare and
says why. Offline: an in-memory game answering the bridge tools provision.py calls. Also the wiring: scene.open runs the
provision phase by default and passes the opt-out; walk_stage._stage provisions and refuses a short map."""
import contextlib
import glob
import io
import json
import os
import sys
import xml.etree.ElementTree as ET
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import provision as P  # noqa: E402

FAILS = []


def made_from_stuff():
    """-> the defNames of our ThingDefs that are made from stuff (stuffCategories, own or inherited), read from the XML."""
    named, things = {}, []
    for f in glob.glob(os.path.join(HERE, "..", "..", "**", "Defs", "**", "*.xml"), recursive=True):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for d in root.findall("ThingDef"):
            if d.get("Name"):
                named[d.get("Name")] = d
            if d.findtext("defName"):
                things.append(d)

    def stuffed(d, seen=()):
        if d.find("stuffCategories") is not None:
            return True
        up = d.get("ParentName")
        return up in named and up not in seen and stuffed(named[up], seen + (up,))
    return {d.findtext("defName") for d in things if stuffed(d)}


STUFFED = made_from_stuff()


def check(name, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else ": %s" % detail))
    if not ok:
        FAILS.append(name)


class Game(object):
    """A 40x40 map: soil, a pond (water) east of the crew, a wall row north, a 3x3 machine at (20,16) whose list_things
    row gives its centre only. Pawns stand at (20,20), (21,20), (22,21)."""

    def __init__(self, thirst=True, pawns=3):
        self.size = 40
        self.terrain = {(x, z): "Soil" for x in range(self.size) for z in range(self.size)}
        for x in range(24, 30):
            for z in range(18, 24):
                self.terrain[(x, z)] = "WaterShallow"
        self.things = [{"id": "Wall%d" % x, "def": "Wall", "x": x, "z": 25, "stackCount": 1, "kind": "building"} for x in range(14, 26)]
        self.things.append({"id": "Machine1", "def": "RM_Kludge", "x": 20, "z": 16, "stackCount": 1, "kind": "building"})
        self.things.append({"id": "Plant1", "def": "Plant_Grass", "x": 19, "z": 20, "stackCount": 1, "kind": "plant"})
        self.pawns = []
        for i, (x, z) in enumerate([(20, 20), (21, 20), (22, 21)][:pawns]):
            needs = {"Food": 0.3, "Rest": 0.5, "Joy": 0.4, "Mood": 0.5}
            if thirst:
                needs[P.THIRST] = 0.1
            self.pawns.append({"id": "Jawa%d" % i, "x": x, "z": z, "needs": needs})
        self.log, self.defs, self.serial = [], {P.MEAL, P.WATER, "Wall"}, 0
        self.fail = set()
        self.errors = []                # the game's "MakeThing error" lines: a thing made from stuff, spawned without it

    def call(self, tool, **kw):
        self.log.append((tool, kw))
        if tool in self.fail:
            return {"success": False, "message": "planted failure"}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": [{"id": p["id"], "x": p["x"], "z": p["z"], "isPlayer": True, "dead": False,
                                                "spawned": True, "intelligence": "Humanlike"} for p in self.pawns]}
        if tool == "jawa/pawn_need":
            p = next(p for p in self.pawns if p["id"] == kw["pawn"])
            if kw.get("action") == "need":
                p["needs"][kw["need"]] = float(kw["level"])
            return {"success": True, "needs": [{"need": k, "pct": v} for k, v in p["needs"].items()]}
        if tool == "jawa/get_def":
            return {"success": kw["defName"] in self.defs}
        if tool == "jawa/get_terrain_batch":
            x0, z0, w, h = [int(v) for v in kw["rects"].split(",")]
            ops = ["%s:%d,%d,1,1" % (self.terrain[(x, z)], x, z) for z in range(z0, z0 + h) for x in range(x0, x0 + w)
                   if (x, z) in self.terrain]
            return {"success": True, "ops": ";".join(ops)}
        if tool == "jawa/list_things":
            rows = self.things
            if kw.get("defName"):
                want = {d.lower() for d in kw["defName"].split(",")}
                rows = [t for t in rows if t["def"].lower() in want]
            if kw.get("rect"):
                x0, z0, w, h = [int(v) for v in kw["rect"].split(",")]
                rows = [t for t in rows if x0 <= t["x"] < x0 + w and z0 <= t["z"] < z0 + h]
            g = kw.get("group")
            if g:
                kind = {"HaulableEver": "item", "Plant": "plant", "Filth": "filth"}[g]
                rows = [t for t in rows if t["kind"] == kind]
            return {"success": True, "isCompleteList": True, "countMatched": len(rows), "things": [dict(t) for t in rows]}
        if tool == "jawa/spawn_batch":
            for op in kw["ops"].split(";"):
                d, rest = op.split(":")
                x, z, n = [int(v) for v in rest.split(",")]
                if d in STUFFED and not kw.get("stuff"):
                    self.errors.append("MakeThing error: %s is madeFromStuff but stuff=null" % d)
                self.serial += 1
                self.things.append({"id": "%s%d" % (d, self.serial), "def": d, "x": x, "z": z, "stackCount": n, "kind": "item"})
            return {"success": True}
        raise AssertionError("an unexpected tool: %s" % tool)

    def spawned(self):
        return [t for t in self.things if t["def"] in (P.MEAL, P.WATER)]


def t_provisioned_by_default():
    g = Game()
    before = P.stock(g.call)
    check("red_a_bare_staged_map_reads_short", before["state"] == P.SHORT and before["short"].get(P.WATER) and before["short"].get(P.MEAL),
          before)
    rep = P.provide(g.call)
    check("green_after_provide_the_map_reads_provisioned", rep["state"] == P.PROVISIONED, rep)
    want = {P.MEAL: 42, P.WATER: 105}
    have = P.on_map(g.call, [P.MEAL, P.WATER])
    check("green_holds_seven_days_of_meals_and_water", have[P.MEAL] >= want[P.MEAL] and have[P.WATER] >= want[P.WATER], "have %s, want %s" % (have, want))
    check("green_every_need_full", all(p["needs"][k] == 1.0 for p in g.pawns for k in ("Food", P.THIRST, "Rest", "Joy")), g.pawns)
    check("the_scenes_own_needs_untouched", all(p["needs"]["Mood"] == 0.5 for p in g.pawns), g.pawns)


def t_placed_where_a_pawn_can_take_it():
    probe = Game()
    P.provide(probe.call)
    # a plant and an item on two cells the tool takes when they are empty: only the occupancy rule keeps stacks off them
    plant, item = [(t["x"], t["z"]) for t in probe.spawned()][:2]
    g = Game()
    next(t for t in g.things if t["id"] == "Plant1").update(x=plant[0], z=plant[1])
    g.things.append({"id": "Item1", "def": "Steel", "x": item[0], "z": item[1], "stackCount": 10, "kind": "item"})
    P.provide(g.call)
    cells = [(t["x"], t["z"]) for t in g.spawned()]
    check("stacks_were_placed", bool(cells), cells)
    check("one_stack_per_cell", len(cells) == len(set(cells)), cells)
    check("no_stack_on_water", all(not P.BLOCKING_TERRAIN.search(g.terrain[c]) for c in cells), cells)
    blocked = {(t["x"] + dx, t["z"] + dz) for t in g.things if t["kind"] == "building" for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    check("no_stack_in_or_beside_a_building", not (set(cells) & blocked), sorted(set(cells) & blocked))
    check("no_stack_on_a_plant", plant not in cells, [plant, cells])
    check("no_stack_on_an_item", item not in cells, [item, cells])
    sent = [kw for t, kw in g.log if t == "jawa/spawn_batch"]
    check("the_bottles_name_their_material", sent and all(kw.get("stuff") == P.BOTTLE_STUFF for kw in sent), sent)
    check("stacks_within_the_stack_limit", all(t["stackCount"] <= P.STACK[t["def"]] for t in g.spawned()), g.spawned())
    near = max(abs(x - 21) + abs(z - 20) for x, z in cells) if cells else None
    check("stacks_lie_near_the_crew", near is not None and near <= 12, near)


def t_a_staged_row_stays_clear():
    """The Jawa walk of 2026-12-31 on ArchBig: four rows of Jawas to look at, and 112 crates and bottles lay on the third row
    (the colonists' middle), under and between the Jawas that the user had to judge."""
    g = Game()
    g.size = 110
    g.terrain = {(x, z): "Sand" for x in range(g.size) for z in range(g.size)}
    g.things = []
    need = dict(g.pawns[0]["needs"])
    g.pawns = [{"id": "Row%d_%d" % (r, i), "x": 32 + 4 * i, "z": 40 + 7 * r, "needs": dict(need)} for r in range(4) for i in range(10)]
    rep = P.provide(g.call)
    cells = [(t["x"], t["z"]) for t in g.spawned()]
    near = [c for c in cells if any(abs(c[0] - p["x"]) <= 4 and abs(c[1] - p["z"]) <= 4 for p in g.pawns)]
    check("a_staged_row_is_provisioned", rep["state"] == P.PROVISIONED and len(cells) > 80, rep)
    check("no_stack_on_or_between_the_people_of_a_row", not near, near[:8])
    far = max(min(max(abs(c[0] - p["x"]), abs(c[1] - p["z"])) for p in g.pawns) for c in cells) if cells else None
    check("the_stacks_lie_beside_the_rows", far is not None and far <= 24, far)
    # a narrow place: no cell is far enough from the crew, so the food lies near them all the same
    g = Game()
    g.terrain = {(x, z): "Soil" for x in range(17, 25) for z in range(18, 24)}
    rep = P.provide(g.call)
    check("a_narrow_place_still_gets_its_food", rep["state"] == P.PROVISIONED, rep)


def t_a_stuffed_thing_names_its_stuff():
    """The walk of 2026-12-28 on ArchBig logged 67 "MakeThing error" lines: a bottle spawned with no material."""
    check("the_water_bottle_reads_as_made_from_stuff", P.WATER in STUFFED and P.MEAL not in STUFFED, sorted(STUFFED)[:20])
    g = Game()
    P.provide(g.call)
    check("provision_never_spawns_a_stuffed_thing_without_stuff", g.spawned() and not g.errors, g.errors[:3])
    from scenes import scenarios, scenelib
    puts = []

    class Fake(object):
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def put(self, defName, dx, dz, n=None, stuff=None, rot=None):
            puts.append((defName, stuff))

        def find(self, defName):
            return {"id": defName}

        def inspect(self, tid):
            return ""

        def colonist(self, dx, dz):
            return "Colonist1"

        def power_on(self, *a):
            return {}

        def order(self, *a, **kw):
            return {}

    output = io.StringIO()
    with patch.object(scenelib, "Scene", Fake), patch.object(scenelib, "run", lambda *a, **kw: None), \
            patch.object(scenelib, "setting", lambda *a, **kw: contextlib.nullcontext()), \
            contextlib.redirect_stdout(output):
        scenarios.glow_tank_fed()
    results = [json.loads(line)["result"] for line in output.getvalue().splitlines()]
    check("glow_tank_evidence_has_an_unmeasured_result", results == ["UNMEASURED"] * 3, results)
    bottles = [(d, st) for d, st in puts if d in STUFFED]
    check("a_scene_never_puts_a_stuffed_thing_without_stuff", bottles and all(st for _, st in bottles), bottles)


def t_idempotent():
    g = Game()
    P.provide(g.call)
    n = len(g.spawned())
    rep = P.provide(g.call)
    check("a_second_provide_spawns_nothing", rep["state"] == P.PROVISIONED and len(g.spawned()) == n
          and not any(t == "jawa/spawn_batch" for t, _ in g.log[-20:]), rep)


def t_opt_out_is_stated():
    g = Game()
    rep = P.provide(g.call, off="tests the thirst need falling to dehydration")
    check("opt_out_reads_off_with_its_why", rep["state"] == P.OFF and "dehydration" in rep["why"], rep)
    check("opt_out_touches_nothing", g.log == [] and not g.spawned(), g.log)
    check("opt_out_map_still_reads_short", P.stock(g.call)["state"] == P.SHORT)
    try:
        P.provide(g.call, off="  ")
        check("an_opt_out_with_no_reason_is_refused", False, "accepted")
    except ValueError:
        check("an_opt_out_with_no_reason_is_refused", True)


def t_no_thirst_no_water():
    g = Game(thirst=False)
    rep = P.provide(g.call)
    check("without_flowworks_thirst_only_meals", rep["state"] == P.PROVISIONED and P.WATER not in rep["want"]
          and not any(t["def"] == P.WATER for t in g.spawned()), rep)


def t_four_answers():
    g = Game()
    g.fail.add("jawa/list_pawns")
    rep = P.provide(g.call)
    check("an_unread_pawn_list_is_could_not_look", rep["state"] == P.COULD_NOT_LOOK and P.exit_code(rep) == 2, rep)
    g = Game(pawns=1)
    g.call("jawa/spawn_batch", ops="%s:20,19,10;%s:21,19,4" % (P.MEAL, P.MEAL))

    def missing_needs(tool, **kw):
        if tool == "jawa/pawn_need" and kw["action"] == "list":
            return {}
        return g.call(tool, **kw)

    rep = P.provide(missing_needs)
    check("a_missing_pawn_needs_list_is_could_not_look", rep["state"] == P.COULD_NOT_LOOK and P.exit_code(rep) == 2, rep)
    g = Game()
    g.defs.discard(P.WATER)
    rep = P.provide(g.call)
    check("thirst_without_the_water_def_is_could_not_look", rep["state"] == P.COULD_NOT_LOOK and P.WATER in rep["why"], rep)
    g = Game(pawns=0)
    check("no_colonists_is_its_own_answer", P.provide(g.call)["state"] == P.NO_COLONISTS)


def t_scene_open_provisions():
    import scene
    steps = []

    def fake(call, days=P.DAYS, off=None):
        steps.append(("provision", off))
        return {"state": P.OFF if off else P.PROVISIONED, "why": off, "colonists": 1, "want": {}, "have": {}, "did": []}

    class S:
        _call = None
        _provision = scene.Session._provision

        def __init__(self, *args, **kwargs):
            pass

        def _receipt(self, operation):
            return scene.Receipt(operation, None)

        def _finish(self, rec, **kwargs):
            return rec

        def _lock(self, *args):
            pass

        _identify = _load = _settle = _lock

        def _calm(self, *args):
            steps.append("calm")

        def _arm(self, *args):
            steps.append("arm")

        def _put_back(self):
            return []

    with patch.object(scene, "_world", return_value=None), \
            patch.object(scene, "_game_key", return_value=("Fixture", "fixture", "F")), \
            patch.object(scene, "Session", S), patch.object(P, "provide", fake):
        for needs, name, reason in (
            ({}, "scene_open_provisions_when_needs_say_nothing", None),
            ({"provision": "off: tests hunger"}, "scene_open_passes_the_opt_out_with_its_why", "tests hunger"),
        ):
            steps.clear()
            opened = scene.open("Fixture", needs=needs).opened
            phases = [p["phase"] for p in opened if p["state"] == "done"]
            check(name, steps == ["calm", ("provision", reason), "arm"], steps)
            check("scene_phases_name_provision_before_arm",
                  phases[-3:] == ["calm", "provision", "arm"], phases)
    for state, rep in ((P.SHORT, {"state": P.SHORT, "colonists": 1, "want": {P.MEAL: 14}, "have": {P.MEAL: 0}, "did": []}),
                       (P.COULD_NOT_LOOK, {"state": P.COULD_NOT_LOOK, "why": "planted read failure", "did": []})):
        rec2, p2 = scene.Receipt("scene.open", None), {"did": []}
        with patch.object(P, "provide", lambda call, days=P.DAYS, off=None, _r=rep: _r):
            S()._provision(p2, None, rec2)
        check("scene_open_%s_is_could_not_look" % state.lower(),
              P.line(rep) in rec2.could_not_look and not p2["did"],
              {"could_not_look": rec2.could_not_look, "did": p2["did"]})
    for bad in (False, "off:", "no", 3):
        try:
            scene._provision_off(bad)
            check("scene_refuses_provision_%r" % (bad,), False, "accepted")
        except scene.Refused:
            check("scene_refuses_provision_%r" % (bad,), True)


def t_walk_stage_provisions_and_refuses_short():
    import walk_stage as W
    g = Game()
    calls = []

    class Done(Exception):
        pass

    def call(tool, **kw):
        calls.append(tool)
        if tool == "rimworld/pause_game":
            raise Done()
        if tool in ("jawa/list_pawns", "jawa/pawn_need", "jawa/get_def", "jawa/get_terrain_batch", "jawa/spawn_batch"):
            return g.call(tool, **kw)
        if tool == "jawa/list_things" and not kw.get("defName") and not kw.get("group") and kw.get("limit") == 1:
            return {"success": True, "countMatched": 3}
        if tool == "jawa/list_things":
            return g.call(tool, **kw)
        if tool == "jawa/companion_handshake":
            return {"game": {"programState": "Playing", "save": "WALK"}}
        if tool == "jawa/first_exception":
            return {"state": "NONE_SEEN", "window": {}}
        if tool == "jawa/kill_hostiles":
            return {"success": True, "killed": 0}
        return {"success": True}
    job = {"action": "load", "save": "WALK", "mod": "M", "stations": [{"name": "a", "rect": [0, 0, 5, 5]}]}
    res, steps, reached = {}, [], False
    try:
        W._stage(job, call, res, lambda n, w: steps.append((n, w)))
    except Done:
        reached = True
    except W._Done:
        pass
    check("walk_stage_provisions_its_crew",
          reached and res.get("ok") is not False and (res.get("provision") or {}).get("state") == P.PROVISIONED and g.spawned(), res)
    g2 = Game()
    g2.fail.add("jawa/spawn_batch")
    g, res = g2, {}
    try:
        W._stage(job, call, res, lambda n, w: None)
    except (Done, W._Done):
        pass
    check("walk_stage_refuses_a_short_crew",
          res.get("ok") is False and res.get("step") == "provision" and (res.get("provision") or {}).get("state") == P.SHORT, res)
    g3 = Game()
    g3.fail.add("jawa/pawn_need")
    g, res = g3, {}
    try:
        W._stage(job, call, res, lambda n, w: None)
    except (Done, W._Done):
        pass
    check("walk_stage_refuses_could_not_look_provision",
          res.get("ok") is False and res.get("step") == "provision" and res.get("blind") is True
          and (res.get("provision") or {}).get("state") == P.COULD_NOT_LOOK, res)
    g, res, reached = Game(), {}, False
    try:
        W._stage(dict(job, provision="off: shows the crew going thirsty"), call, res, lambda n, w: None)
    except Done:
        reached = True
    except W._Done:
        pass
    check("walk_stage_honours_the_opt_out",
          reached and res.get("ok") is not False and (res.get("provision") or {}).get("state") == P.OFF and not g.spawned(), res)


def main():
    for fn in (t_provisioned_by_default, t_idempotent, t_placed_where_a_pawn_can_take_it, t_opt_out_is_stated,
               t_four_answers, t_no_thirst_no_water, t_scene_open_provisions, t_walk_stage_provisions_and_refuses_short, t_a_stuffed_thing_names_its_stuff,
               t_a_staged_row_stays_clear):
        fn()
    print("%d failed" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
