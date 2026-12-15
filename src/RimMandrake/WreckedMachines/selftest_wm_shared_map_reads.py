#!/usr/bin/env python3
"""Selftest: two reads of smelter_comes_home that the quiet range's shared map broke. No game, no bridge.

The dangers it guards (ArchBig rehearsal 2026-12-13, the scene's bar repair_on_the_machine read FAIL):
  - On the range every bay of a scene shares one map. sc_repair_needs_ground took the FIRST carried form (MinifiedThing) on
    the map-wide list, which was the carried smelter that sc_uninstall_during_repair, read earlier in the same scene, had
    left in its own bay; the install of that never came, and the run read FAIL. validation._carried_forms reads only the
    run's own site, and no chain of the scene lists carried forms map-wide.
  - sc_repair_cancelled waited for one repair's stage, then for the next: the second could reach 'working' and finish while
    the first was still awaited, and it then read 'REPAIR none' (UNMEASURED). validation._cancel_at_stages watches every
    awaited repair at each read, and a stage never seen names each wreck's last line and level.

Cases (each also shown red on a planted fault in a copy of validation.py, below):
  carried_own_site     _carried_forms asks list_things for MinifiedThing in the run's _site rect
  no_map_wide_carried  the chains of the scene that uninstall list no carried form map-wide
  carries_own_pair     the carry-home chain installs its own smelter and cell when neither row names the inner thing
  installs_own_wreck   the ground-repair chain orders the install of its own carried wreck on a shared map
  reinstalls_own_cell  the uninstall-during-repair chain orders its own carried power cell on a shared map
  race_caught          a second repair that works and finishes before the first is delivered is cancelled while working
  both_at_stage        each repair is cancelled once, at its own stage, in the order the stages came
  scene_cancels_both   the repair scene itself sends the cancel orders at those stages
  scene_cancels_both   the scene cancels each repair at its stage, and the steel the finished fourth repair used is counted
                       (it read 120 short with nothing held, ArchSmall rehearsal 2026-12-14)
  scene_counts_what_the_fourth_holds  a fourth repair under way counts the steel delivered to it
  never_names_level    a stage never seen raises UNMEASURED naming the wreck, its last line and its level
  cell_from_crate      with no cell among the sampled generators, the security crate is read up to CELL_PASSES passes and a
                       pass that gives the cell adds it; a crate that never gives it adds nothing
  sample_halves_on_timeout  a call that passes the bridge's window is asked again in halves, down to one run; a trader
                       too slow for one run is UNMEASURED
  sample_in_batches    _sample asks a generator's runs in calls of GENERATOR_BATCH (200 runs of Orbital_Empire in one call
                       passed the bridge's 60 s window, ArchSmall 2026-12-13) and sums each def's rows over the calls
Run: python3 src/RimMandrake/WreckedMachines/selftest_wm_shared_map_reads.py
"""
import inspect
import os
import sys
import tempfile
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import selftest_wm_scenes as WS  # noqa: E402

CHAINS = ("scene_carry_wreck_home", "scene_uninstall_during_repair", "scene_repair_needs_ground")


class Fake(object):
    """A chain session: the mod's proof type answers Repair and Level from a timeline of game ticks; every call is kept."""

    def __init__(self, timeline=None, anchor=(200, 100)):
        self.anchor, self.timeline, self.tick, self.calls = anchor, timeline or {}, 0, []

    def _guard(self):
        return True

    def wait_ticks(self, n):
        self.tick += n

    def _record(self, *a):
        pass

    def _holds(self, node, start):
        """validation._until's condition on this timeline: a thing is gone once its level differs from the run's start,
        rec.phase 2 is the word 'working', rec.delivered[0] > 0 is any delivery; any other probe reads true."""
        if "any" in node or "all" in node:
            kids = [self._holds(k, start) for k in node.get("any") or node.get("all")]
            return any(kids) if "any" in node else all(kids)
        probe, op, want = node["cmp"]
        wid = str(probe.get("thing") or probe.get("of", "")).replace("thing:", "")
        word, delivered, level = self.phase(wid)
        gone = level != start.get(wid, level)
        if probe["p"] == "thing.exists":
            return (not gone) == want
        if probe["p"] == "value.state":
            return ("gone" if gone else "ok") == want
        if probe["p"] == "value" and probe["path"].endswith(".phase"):
            return {"ordered": 1, "working": 2}.get(word, 0) == want
        if probe["p"] == "value" and probe["path"].endswith(".delivered[0]"):
            return bool(delivered)
        return True

    def advance_until(self, n, until, probes=None):
        """One clock run on the timeline: it ends on the first timeline tick (or each 50 ticks) where `until` holds."""
        t0 = self.tick
        start = {w: self.phase(w)[2] for w in self.timeline}
        for tick in range(t0 + 50, t0 + n + 1, 50):
            self.tick = tick
            if self._holds(until, start):
                return {"hit": True, "executed": tick - t0, "why": "hit", "track": []}
        self.tick = t0 + n
        return {"hit": False, "executed": n, "why": "limit", "track": []}

    def phase(self, wid):
        """-> (phase word, delivered, level) of wid now: the last timeline row at or before this tick."""
        rows = [r for r in self.timeline.get(wid, ()) if r[0] <= self.tick]
        return rows[-1][1:] if rows else ("ordered", "", "Wrecked")

    def bridge_call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "jawa/list_things":
            return {"success": True, "things": []}
        if tool == "jawa/static_call":
            word, delivered, level = self.phase(args.get("args"))
            if args.get("method") == "Repair":
                return {"success": True, "result": "REPAIR %s | next Kludged | delivered %s | work 0/100" % (word, delivered)}
            if args.get("method") == "Level":
                return {"success": True, "result": "LEVEL %s" % level}
        raise AssertionError("an unexpected bridge call: %s %s" % (tool, args))


class SharedMap(Fake):
    session = object()

    @contextmanager
    def component(self, name):
        self.component_name = name
        yield

    def _guard(self):
        return self.component_name in ('start_repair_needs_ground', 'carried_onto_factory_floor')

    def bridge_call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == 'jawa/list_things':
            if args.get('defName') == 'MinifiedThing':
                own = dict(id='OwnWreck', label='Wrecked smelter')
                foreign = dict(id='OtherBayWreck', label='Wrecked smelter')
                return {'things': [own] if args.get('rect') == '170,70,60,60' else [foreign, own]}
            return {'things': [dict(id='InstalledSmelter', defName='RM_WM_Smelter', **{'def': 'RM_WM_Smelter'})]}
        if tool in ('jawa/research_finish_project', 'jawa/install_blueprint'):
            return {'success': True}
        raise AssertionError('unexpected shared-map call: %s %s' % (tool, args))


class CarryMap(SharedMap):
    def _guard(self):
        return self.component_name in ("start_carry_wreck_home", "colonist_carries_each_wreck_home")

    def bridge_call(self, tool, **args):
        if tool == "jawa/get_terrain_batch":
            return {"distinctTerrains": ["WoodPlankFloor"]}
        if tool == "jawa/list_things" and args.get("defName") == "MinifiedThing":
            self.calls.append((tool, args))
            own = {"id": self.carried}
            foreign = {"id": "OtherBayWreck"}
            return {"things": [own] if args.get("rect") == "170,70,60,60" else [foreign, own]}
        return super().bridge_call(tool, **args)


def carry_home_installs(mod):
    game = CarryMap()
    game._current = SimpleNamespace(detail="")
    machines = {"smelter": {"wrecked": "SmelterDef"}, "powercell": {"wrecked": "CellDef"}}

    def uninstall(t, designation, wid):
        t.carried = {"SmelterDef": "OwnSmelter", "CellDef": "OwnCell"}[wid]

    with patch.multiple(mod, _start=lambda *a: machines, _build=lambda t, d, *a, **kw: d,
                        _floor=lambda *a: None, _colonist=lambda *a: "Pawn", _designate=uninstall,
                        _facing=lambda *a: "south", _level=lambda *a: "Wrecked"):
        mod.scene_carry_wreck_home(game)
    return [args["thing"] for tool, args in game.calls if tool == "jawa/install_blueprint"]


def ground_repair_install(mod):
    game = SharedMap()
    with patch.multiple(mod, _start=lambda *a: {}, _researched=lambda *a: True,
                        _finish_first=lambda *a: None, _ground_wreck=lambda *a, **k: 'Wreck',
                        _floor=lambda *a: None, _items=lambda *a: None, _colonist=lambda *a: 'Pawn',
                        _designate=lambda *a: None, _repair_order=lambda *a: (True, True, '', None)):
        mod.scene_repair_needs_ground(game)
    return [args['thing'] for tool, args in game.calls if tool == 'jawa/install_blueprint']


class UninstallMap(SharedMap):
    def _guard(self):
        return self.component_name in ("start_uninstall_during_repair", "uninstall_cancels_and_gives_back")

    def bridge_call(self, tool, **args):
        if tool == "jawa/list_things" and args.get("defName") == "MinifiedThing":
            self.calls.append((tool, args))
            own = {"id": "OwnCell", "label": "Wrecked power cell"}
            foreign = {"id": "OtherBayWreck", "label": "Wrecked smelter"}
            return {"things": [own] if args.get("rect") == "170,70,60,60" else [foreign, own]}
        if tool == "jawa/list_things" and args.get("defName") in ("Steel", "ComponentIndustrial"):
            return {"things": [{"id": "ReturnedSteel", "stackCount": 30}] if args["defName"] == "Steel" else []}
        return super().bridge_call(tool, **args)


def uninstall_repair_install(mod):
    game = UninstallMap()
    machines = {"powercell": {"wrecked": "RM_WM_PowerCell_Wrecked"}}
    with patch.multiple(mod, _start=lambda *a: machines, _finish_first=lambda *a: None,
                        _build=lambda t, d, x, z: "Cell%d" % x, _items=lambda *a: None,
                        _colonist=lambda *a: "Pawn", _give_repair=lambda *a: None,
                        _designate=lambda *a: None, _level=lambda *a: "Wrecked",
                        _proof=lambda *a: [{"delivered": "Steel:30"}],
                        _repair_order=lambda *a: (True, True, "", None)):
        mod.scene_uninstall_during_repair(game)
    return [args["thing"] for tool, args in game.calls if tool == "jawa/install_blueprint"]


class CancellationScene(Fake):
    session = object()

    def __init__(self, timeline):
        super().__init__(timeline)
        self.cancelled = []
        self._current = SimpleNamespace(detail="")

    @contextmanager
    def component(self, name):
        yield

    def phase(self, wid):
        if any(target == wid for target, _, _ in self.cancelled):
            return ("none", "", "Wrecked")
        return super().phase(wid)

    def bridge_call(self, tool, **args):
        if tool == "rimworld/execute_gizmo":
            wid = args["gizmoId"]
            self.cancelled.append((wid, self.tick, self.phase(wid)[0]))
            return {"success": True}
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": []}
        if tool == "jawa/list_things" and args.get("defName") in ("Steel", "ComponentIndustrial"):
            # 800 steel at the start; a finished control repair has used the Kludged smelter's 120 (the 120 steel that read
            # short with nothing held, ArchSmall rehearsal 2026-12-14); a control under way holds what it was delivered
            word, delivered, level = self.phase("control")
            held = sum(int(n) for n in __import__("re").findall(r"Steel:(\d+)", delivered or ""))
            n = 40 if args["defName"] == "ComponentIndustrial" else 800 - (120 if level == "Kludged" else held)
            return {"success": True, "things": [{"id": "Stack", "def": args["defName"], "stackCount": n}]}
        if tool == "jawa/static_call" and args.get("method") == "Costs":
            return {"success": True, "result": "COST smelter | step 1 | materials Steel:120 | work 3000\n"
                                               "COST smelter | step 2 | materials Steel:200,RM_WM_AncientComponent:1 | work 6000"}
        return super().bridge_call(tool, **args)


def scene_cancellation(mod, timeline):
    game = CancellationScene(timeline)
    wrecks = iter(("w0", "w1", "w2", "control"))
    with patch.multiple(mod, _start=lambda *a: {}, _finish_first=lambda *a: None,
                        _ground_wreck=lambda *a, **kw: next(wrecks), _items=lambda *a: None,
                        _colonist=lambda *a: "Pawn", _give_repair=lambda *a: None,
                        _gizmos=lambda t, wid: [("Cancel repair", False, "", wid)]):
        try:
            mod.scene_repair_cancelled(game)
        except mod.ExpectationFailed as exc:
            return False, str(exc)
    expected = [("w0", 0, "ordered"), ("w2", 500, "working"), ("w1", 3000, "delivering")]
    return game.cancelled == expected, "ordered %s" % game.cancelled


def checks(mod):
    """[(name, ok, reading)] of every case against the module `mod`."""
    out = []
    t = Fake(anchor=(200, 100))
    mod._carried_forms(t)
    sent = [a for tool, a in t.calls if tool == "jawa/list_things"]
    out.append(("carried_own_site", sent == [dict(defName="MinifiedThing", rect=mod._site(t), limit=200)]
                and mod._site(t) == "170,70,60,60", "sent %s" % sent))

    wide = [name for name in CHAINS if '"MinifiedThing"' in inspect.getsource(getattr(mod, name))]
    out.append(("no_map_wide_carried", not wide, "map-wide carried forms in %s" % wide))

    pair = carry_home_installs(mod)
    out.append(("carries_own_pair", pair == ["OwnSmelter", "OwnCell"], "ordered %s" % pair))

    installed = ground_repair_install(mod)
    out.append(("installs_own_wreck", installed == ['OwnWreck'], "ordered %s" % installed))

    reinstalled = uninstall_repair_install(mod)
    out.append(("reinstalls_own_cell", reinstalled == ["OwnCell"], "ordered %s" % reinstalled))

    # w1 gets its first steel at tick 3000; w2 works 500..900 and is done (Kludged, phase none) at 1000
    timeline = {"w1": [(3000, "delivering", "Steel:30", "Wrecked")],
                "w2": [(250, "delivering", "Steel:75", "Wrecked"), (500, "working", "Steel:75", "Wrecked"),
                       (1000, "none", "", "Kludged")]}
    cancelled = []
    t = Fake(timeline)
    try:
        mod._cancel_at_stages(t, (("delivered", "w1"), ("working", "w2")),
                              lambda wid: cancelled.append((wid, t.tick, t.phase(wid)[0])))
        err = None
    except Exception as exc:  # noqa: BLE001
        err = "%s: %s" % (type(exc).__name__, exc)
    out.append(("race_caught", ("w2", 500, "working") in cancelled, "cancelled %s, raised %s" % (cancelled, err)))
    out.append(("both_at_stage", [c[0] for c in cancelled] == ["w2", "w1"] and cancelled[1][1] == 3000,
                "cancelled %s" % cancelled))

    ok, reading = scene_cancellation(mod, dict(timeline, control=[(3500, "none", "", "Kludged")]))
    out.append(("scene_cancels_both", ok, reading))
    ok, reading = scene_cancellation(mod, dict(timeline, control=[(2000, "delivering", "Steel:75", "Wrecked"),
                                                                    (50000, "none", "", "Kludged")]))
    out.append(("scene_counts_what_the_fourth_holds", ok, reading))

    t = Fake({"w9": [(0, "delivering", "", "Wrecked")]})
    try:
        mod._cancel_at_stages(t, (("working", "w9"),), lambda wid: None, ticks=200)
        msg = "returned"
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
    out.append(("never_names_level", msg.startswith("UNMEASURED") and "w9" in msg and "'working'" in msg
                and "level Wrecked" in msg and "delivering" in msg, "raised %r" % msg[:300]))

    class Sampler(Fake):
        def bridge_call(self, tool, **args):
            self.calls.append((tool, args))
            return {"success": True, "rows": [{"def": "Steel", "runsWith": args["runs"], "things": 1, "count": 10}]}

    t = Sampler()
    rows = mod._sample(t, "trader", "Orbital_Empire", runs=60)
    sizes = [a["runs"] for tool, a in t.calls]
    class Crate(Fake):
        def __init__(self, hit_on):
            Fake.__init__(self)
            self.hit_on, self.passes = hit_on, 0

        def bridge_call(self, tool, **args):
            self.calls.append((tool, args))
            if args.get("runs") and len([c for c in self.calls if c[0] == tool]) % (mod.GENERATOR_RUNS // mod.GENERATOR_BATCH) == 1:
                self.passes += 1
            rows = [{"def": "Steel", "runsWith": 1}]
            if self.passes == self.hit_on and args.get("def") == mod.CELL_SET:
                rows.append({"def": mod.ORIGINAL["powercell"], "runsWith": 1})
            return {"success": True, "rows": rows}

    hit, never = Crate(hit_on=3), Crate(hit_on=0)
    got_hit = mod._cell_from_crate(hit, {"PsychicEmanator": ["x"]})
    got_never = mod._cell_from_crate(never, {})
    out.append(("cell_from_crate", mod.ORIGINAL["powercell"] in got_hit and hit.passes == 3
                and mod.ORIGINAL["powercell"] not in got_never and never.passes == mod.CELL_PASSES,
                "hit after %d passes: %s; never: %d passes, %s" % (hit.passes, sorted(got_hit), never.passes, sorted(got_never))))

    out.append(("sample_in_batches", sizes == [25, 25, 10] and rows.get("Steel", {}).get("runsWith") == 60
                and rows["Steel"]["count"] == 30, "calls %s, rows %s" % (sizes, rows)))

    class SlowTrader(Fake):
        """A trader whose call of more than `most` runs passes the bridge's 60 s window (Orbital_Exotic, 25 runs, ArchSmall
        rehearsal 2026-12-14: the control of sc_no_handouts read UNMEASURED and three bars of the scene unread)."""

        def __init__(self, most):
            Fake.__init__(self)
            self.most = most

        def bridge_call(self, tool, **args):
            self.calls.append((tool, args))
            if len(self.calls) > 200:          # a reader that asks the same call forever: the danger is a hung read
                raise RuntimeError("asked %d times: the read never ends" % len(self.calls))
            if args["runs"] > self.most:
                return {"success": False, "message": "The operation did not finish within 60000 ms.",
                        "exception": "System.TimeoutException: The operation did not finish within 60000 ms."}
            return {"success": True, "rows": [{"def": "Steel", "runsWith": args["runs"], "things": 1, "count": 10}]}

    for most in (7, 1):
        t = SlowTrader(most=most)
        try:
            rows, err = mod._sample(t, "trader", "Orbital_Exotic", runs=60), None
        except Exception as exc:  # noqa: BLE001
            rows, err = {}, exc
        asked = [a["runs"] for tool, a in t.calls]
        out.append(("sample_halves_on_timeout", err is None and rows.get("Steel", {}).get("runsWith") == 60
                    and max(asked[-3:]) <= most, "most %d, error %r, calls %s, rows %s" % (most, err, asked, rows)))
    t = SlowTrader(most=0)
    try:
        mod._sample(t, "trader", "Orbital_Exotic", runs=60)
        msg = "returned"
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
    out.append(("sample_halves_on_timeout", msg.startswith("UNMEASURED") and 0 < len(t.calls) <= 6
                and t.calls[-1][1]["runs"] == 1,
                "a trader too slow for one run: %r after %d calls" % (msg[:160], len(t.calls))))
    return out


PLANTS = [
    ("carry_wreck_home delegates to a map-wide lookup",
     "                rows = _carried_forms(t)", "                rows = _counted_forms(t)"),
    ("carried forms read map-wide",
     'defName="MinifiedThing", rect=_site(t), limit=200', 'defName="MinifiedThing", limit=200'),
    ("repair_needs_ground lists map-wide again",
     '            mini = next((r_.get("id") for r_ in _carried_forms(t) if "Wrecked" in str(r_)), None)',
     '            mini = ((t.bridge_call("jawa/list_things", defName="MinifiedThing", limit=20) or {}).get("things") or [{}])[0].get("id")'),
    ("repair_needs_ground delegates to a map-wide lookup",
     '            mini = next((r_.get("id") for r_ in _carried_forms(t) if "Wrecked" in str(r_)), None)',
     '            mini = next((r_.get("id") for r_ in _counted_forms(t) if "Wrecked" in str(r_)), None)'),
    ("uninstall_during_repair delegates to a map-wide lookup",
     '            mini = (_carried_forms(t) or [{}])[0].get("id")',
     '            mini = (_counted_forms(t) or [{}])[0].get("id")'),
    ("the scene watches its repairs sequentially",
     '            _cancel_at_stages(t, (("delivered", st["w"][1]), ("working", st["w"][2])), cancel)',
     '            _cancel_at_stages(t, (("delivered", st["w"][1]),), cancel)\n'
     '            _cancel_at_stages(t, (("working", st["w"][2]),), cancel)'),
    ("only the first awaited repair is watched", "        for want, wid in list(left):", "        for want, wid in list(left)[:1]:"),
    ("a cancelled repair stays awaited", "                left.remove((want, wid))\n", ""),
    ("the never-seen message drops the level", "last %s, level %s", "last %s%.0s"),
    ("the crate is read once", "    for _ in range(CELL_PASSES):\n        if ORIGINAL[\"powercell\"] in out:", "    for _ in range(1):\n        if ORIGINAL[\"powercell\"] in out:"),
    ("a finished fourth repair's cost is not counted", "            if _level(t, st[\"w\"][3]) == \"Kludged\":", "            if False:"),
    ("one call asks every run", "        n = min(batch, left)", "        n = left"),
    ("a call past the window is not asked again in halves", '            if "did not finish within" in str(r) and n > 1:',
     "            if False:"),
    ("a timeout gives up before trying one run", '            if "did not finish within" in str(r) and n > 1:',
     '            if "did not finish within" in str(r) and n > 3:'),
    ("the calls' rows are not summed", "                have[k] += int(row.get(k) or 0)", "                have[k] = int(row.get(k) or 0)"),
]


def main():
    mod = WS.load()
    bad = 0
    for name, ok, reading in checks(mod):
        print("%s  %-20s %s" % ("PASS" if ok else "FAIL", name, reading))
        bad += 0 if ok else 1
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    for label, old, new in PLANTS:
        if src.count(old) != 1:
            print("FAIL  plant %-42s the planted text is not found exactly once in validation.py (%d)" % (label, src.count(old)))
            bad += 1
            continue
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "validation_planted.py")
            planted = src.replace(old, new)
            if label.endswith("delegates to a map-wide lookup"):
                planted += ('\ndef _counted_forms(t):\n'
                            '    return t.bridge_call("jawa/list_things", defName="MinifiedThing")["things"]\n')
            open(p, "w", encoding="utf-8").write(planted)
            try:
                red = [n for n, ok, _ in checks(WS.load(p)) if not ok]
            except Exception as exc:  # noqa: BLE001
                red = ["raised %s" % type(exc).__name__]
        if label == "carry_wreck_home delegates to a map-wide lookup" and red != ["carries_own_pair"]:
            red = []
        if label == "repair_needs_ground delegates to a map-wide lookup" and red != ["installs_own_wreck"]:
            red = []
        if label == "uninstall_during_repair delegates to a map-wide lookup" and red != ["reinstalls_own_cell"]:
            red = []
        if label == "the scene watches its repairs sequentially" and "scene_cancels_both" not in red:
            red = []
        print("%s  plant %-42s red on %s" % ("PASS" if red else "FAIL", label, red or "nothing"))
        bad += 0 if red else 1
    print("selftest_wm_shared_map_reads: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
