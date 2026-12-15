#!/usr/bin/env python3
"""Selftest: validation._home_cells_near, the caravan's home cell (sc_caravan_wreck_home). No game, no bridge.

The danger it guards: the range walls every bay shut, so an install blueprint placed in the run's own bay at the map's edge
stood 48 hours with the wreck unreached (rehearsal ArchBig 2026-12-12). The caravan's crew enters at the map's edge, so the home
cell must be one the crew can walk to: a cell 4..12 cells from the crew toward the map's centre whose own reach test (the
bridge's jawa/reach_edge, asked from that very cell) says it reaches the map's edge. A cell the bridge answers for another
origin, or answers False, or does not answer, is never a home cell.

Cases (each also shown red on a planted fault in a copy of validation.py, below):
  asks_the_ring     one reach_edge call of 800 cells, the first of them exactly the cells 4..12 steps from the crew
  nearest_first     the answer keeps the nearest reachable cell first
  only_reachable    a cell the bridge says cannot reach the edge is dropped
  only_answered     an omitted nearer candidate is dropped from a partial reach_edge reply
  only_own_origin   a row whose `from` is another cell than its own is dropped
  toward_centre     of the reachable cells along a diagonal, the nearest comes first wherever the crew stands
  tie_to_centre     of two reachable cells as near, the one nearer the map's centre comes first
  outside_no_build_edge  no cell within 10 of the map's edge is asked (RimWorld builds nothing there)
  beyond_edge_and_bays  a crew home at (5, 205) beside the walled bays finds a cell out on the open ground: the strip
                    between the bays and the edge lies in the no-build edge (ArchSmall rehearsals 2026-12-14)
  beyond_the_first_ask  a crew home at (471, 9) whose first 800 cells all lie in walled bays asks the next 800, and on,
                    until a cell reaches the edge (rehearsal ArchBig 2026-12-15: UNMEASURED "no cell beside the crew")
  caravan_installs_on_open_ground  the arriving caravan orders installation of its carried wreck at the reachable grid cell
  caravan_retries  a refused blueprint sends the same carried loom to the next reachable cell
  nothing_is_empty  an unanswered map_info or reach_edge gives [] and never raises; an unanswered reach_edge is asked once
Run: python3 src/RimMandrake/WreckedMachines/selftest_wm_home_cell.py
"""
import os
import sys
import tempfile
from contextlib import contextmanager
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import selftest_wm_scenes as WS  # noqa: E402


class Fake(object):
    """A session whose bridge answers map_info and reach_edge from tables; every call is kept."""

    def __init__(self, size=(500, 500), reach=None, info=True, edge=True, wrong_from=(), omitted=()):
        self.size, self.reach, self.info, self.edge, self.wrong_from = size, reach, info, edge, set(wrong_from)
        self.omitted = set(omitted)
        self.calls = []

    def bridge_call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": self.size[0], "sizeZ": self.size[1]} if self.info else None
        if tool == "jawa/reach_edge":
            if not self.edge:
                return None
            rows = []
            for c in args["cells"].split(";"):
                x, z = [int(n) for n in c.split(",")]
                if (x, z) in self.omitted:
                    continue
                frm = {"x": x + 1, "z": z} if (x, z) in self.wrong_from else {"x": x, "z": z}
                rows.append({"x": x, "z": z, "from": frm, "canReachEdge": (x, z) in self.reach})
            return {"success": True, "cells": rows}
        raise AssertionError("an unexpected bridge call: " + tool)


class CaravanArrival(Fake):
    session = object()
    anchor = (200, 200)

    def __init__(self, refuse_first=False):
        super().__init__(size=(492, 492), reach={(4, 205), (9, 209), (16, 298)})
        if refuse_first:
            self.reach.add((12, 205))
        self.tile = 1

    @contextmanager
    def component(self, name):
        yield

    def _guard(self):
        return True

    def _record(self, *a):
        pass

    @staticmethod
    def advance_until(n, until, probes=None):
        """validation._until's clock (the uninstall's one run): its condition comes true at once."""
        return {"hit": True, "executed": 1, "why": "hit", "track": []}

    def bridge_call(self, tool, **args):
        if tool == "jawa/map_info":
            return dict(super().bridge_call(tool, **args), tile=self.tile)
        if tool == "jawa/reach_edge":
            return super().bridge_call(tool, **args)
        self.calls.append((tool, args))
        if tool == "jawa/list_things":
            return {"things": [{"id": "CarriedLoom" if self.tile == 2 else "InstalledLoom"}]}
        if tool == "jawa/list_pawns":
            return {"pawns": [{"id": "Pawn249", "x": 5, "z": 205}]}
        if tool == "jawa/set_current_map":
            return {"loadedMaps": [{"tile": 1, "mapId": 1}]}
        if tool == "jawa/spawn_pawn":
            return {"pawns": [{"id": "Muffalo"}]}
        if tool == "jawa/caravan_mass":
            return {"over": True}
        if tool == "jawa/wild_spawner_block":
            return {"blocked": True}
        if tool == "jawa/install_blueprint":
            return {"success": (args["x"], args["z"]) != (12, 205)}
        if tool in ("jawa/destroy_bulk", "jawa/caravan_form_load", "jawa/safe_advance"):
            return {"success": True}
        raise AssertionError("an unexpected caravan call: " + tool)

    def wait_ticks(self, ticks):
        pass


def caravan_install_orders(mod, refuse_first=False):
    game = CaravanArrival(refuse_first)
    machines = {"autoloom": {"wrecked": "RM_WM_Autoloom_Wrecked"}}
    with patch.multiple(mod, _start=lambda *a: machines, _floor=lambda *a: None,
                        _gen_map=lambda t, **kw: setattr(t, "tile", 2),
                        _go_to_tile=lambda t, tile: setattr(t, "tile", tile),
                        _build=lambda *a, **kw: "Loom", _colonist=lambda t, x, z, **kw: "Pawn%d" % x,
                        _level=lambda *a: "Wrecked", _designate=lambda *a: None, _job=lambda *a: "",
                        _hold_after_load=lambda t: None):   # the storyteller hold: read back by the chain itself
        mod.scene_caravan_wreck_home(game)
    return [(a["thing"], a["x"], a["z"]) for tool, a in game.calls if tool == "jawa/install_blueprint"]


def checks(mod):
    """[(name, ok, reading)] of every case against the module `mod`."""
    out = []
    near = mod._home_cells_near

    t = Fake(reach={(104, 104), (106, 106), (112, 112)})
    got = near(t, (100, 100))
    sent = [a["cells"] for tool, a in t.calls if tool == "jawa/reach_edge"]
    asked = [tuple(int(n) for n in c.split(",")) for c in sent[0].split(";")] if len(sent) == 1 else []
    want = {(x, z) for x in range(88, 113) for z in range(88, 113) if max(abs(x - 100), abs(z - 100)) >= 4}
    out.append(("asks_the_ring", len(sent) == 1 and set(asked[:len(want)]) == want and len(asked) == 800
                and max(abs(asked[0][0] - 100), abs(asked[0][1] - 100)) == 4, "sent %d calls, %d cells" % (len(sent), len(asked))))
    out.append(("nearest_first", got == [(104, 104), (106, 106), (112, 112)], "got %s" % got))

    t = Fake(reach={(104, 104), (105, 105)})
    out.append(("only_reachable", near(t, (100, 100)) == [(104, 104), (105, 105)], "got %s" % near(t, (100, 100))))

    t = Fake(reach={(105, 105)}, omitted={(104, 104)})
    got = near(t, (100, 100))
    out.append(("only_answered", got == [(105, 105)], "got %s" % got[:3]))

    t = Fake(reach={(104, 104), (105, 105)}, wrong_from={(104, 104)})
    got = near(t, (100, 100))
    out.append(("only_own_origin", got == [(105, 105)], "got %s" % got))

    t = Fake(size=(200, 200), reach={(195 - d, 195 - d) for d in range(4, 13)})      # centre (100,100); crew at 195: steps down
    got = near(t, (195, 195))
    out.append(("toward_centre_down", bool(got) and got[0] == (189, 189), "got %s" % got[:2]))   # x, z < 190: no-build edge
    t = Fake(size=(200, 200), reach={(5 + d, 5 + d) for d in range(4, 13)})           # crew at 5: steps up
    got = near(t, (5, 5))
    out.append(("toward_centre_up", bool(got) and got[0] == (10, 10), "got %s" % got[:2]))
    t = Fake(size=(200, 200), reach={(195 - d, 5 + d) for d in range(4, 13)})         # right of the centre, below it
    got = near(t, (195, 5))
    out.append(("toward_centre_mixed", bool(got) and got[0] == (189, 11), "got %s" % got[:2]))

    t = Fake(reach={(104, 100), (96, 100)})                                          # as near; centre (250, 250)
    got = near(t, (100, 100))
    out.append(("tie_to_centre", got == [(104, 100), (96, 100)], "got %s" % got))

    t = Fake(size=(200, 200), reach={(12, 12)})
    near(t, (5, 5))
    asked = [c for tool, a in t.calls if tool == "jawa/reach_edge" for c in a["cells"].split(";")]
    off = [c for c in asked if min(int(n) for n in c.split(",")) < 10 or max(int(n) for n in c.split(",")) >= 190]
    out.append(("outside_no_build_edge", bool(asked) and not off, "in the no-build edge %s" % off[:3]))

    # home at (5, 205) beside the walled bays: the strip lies in the no-build edge; the first reachable buildable cell is
    # out on the open ground (a grid cell), and the strip's cells are never asked
    t = Fake(size=(492, 492), reach={(4, 205), (9, 209), (16, 298)})
    got = near(t, (5, 205))
    out.append(("beyond_edge_and_bays", got == [(16, 298)], "got %s" % got[:3]))

    # home at (471, 9) on the range of 2026-12-15 (ArchBig): its bays fill the south of the build area from x 10 to 482,
    # so the first 800 cells asked all lie in walled bays; the only cell that reaches the edge is far north, beyond them
    t = Fake(size=(492, 492), reach={(478, 238)})
    got = near(t, (471, 9))
    asks = len([1 for tool, _ in t.calls if tool == "jawa/reach_edge"])
    out.append(("beyond_the_first_ask", got == [(478, 238)] and asks > 1, "got %s in %d reach_edge calls" % (got[:3], asks)))

    orders = caravan_install_orders(mod)
    out.append(("caravan_installs_on_open_ground", orders == [("CarriedLoom", 16, 298)], "ordered %s" % orders))

    try:
        orders = caravan_install_orders(mod, refuse_first=True)
        expected = [("CarriedLoom", 12, 205), ("CarriedLoom", 16, 298)]
        out.append(("caravan_retries", orders == expected, "ordered %s" % orders))
    except mod.ExpectationFailed as exc:
        out.append(("caravan_retries", False, str(exc)))

    try:
        ti = Fake(reach={(100 - d, 100 - d) for d in range(4, 13)}, info=False)
        a = near(ti, (100, 100))
        tb = Fake(reach={(100 + d, 100 + d) for d in range(4, 13)}, edge=False)
        b = near(tb, (100, 100))
        edge_calls = [tool for tool, _ in ti.calls if tool == "jawa/reach_edge"]
        asked_b = len([tool for tool, _ in tb.calls if tool == "jawa/reach_edge"])
        out.append(("nothing_is_empty", a == [] and not edge_calls and b == [] and asked_b == 1,
                    "got %s (reach_edge calls %d) and %s (unanswered reach_edge asked %d times)" % (a, len(edge_calls), b, asked_b)))
    except Exception as exc:  # noqa: BLE001
        out.append(("nothing_is_empty", False, "raised %s: %s" % (type(exc).__name__, exc)))
    return out


PLANTS = [
    ("the caravan tries only the first reachable cell",
     "                for home_cell in _home_cells_near(t, at):",
     "                for home_cell in _home_cells_near(t, at)[:1]:"),
    ("the reach answer is not read", 'row.get("canReachEdge") is True', 'True'),
    ("an omitted cell is taken",
     "    return [c for c in cells if c in ok]",
     '    if r.get("cells"):\n        ok.update(set(cells) - {(row["x"], row["z"]) for row in r["cells"]})\n'
     "    return [c for c in cells if c in ok]"),
    ("another origin's answer is taken", ' and row.get("from") == {"x": row.get("x"), "z": row.get("z")}', ''),
    ("the ring starts at the crew's feet", "if 4 <= max(abs(x - at[0]), abs(z - at[1]))", "if 0 <= max(abs(x - at[0]), abs(z - at[1]))"),
    ("ties ignore the centre", "abs(c[0] - cx) + abs(c[1] - cz)))", "-abs(c[0] - cx) - abs(c[1] - cz)))"),
    ("the ring is cut short", "for x in range(at[0] - reach, at[0] + reach + 1)", "for x in range(at[0] - 5, at[0] + 6)"),
    ("the no-build edge is asked", " if lo_x <= x < hi_x and lo_z <= z < hi_z)", ")"),
    ("no grid beyond the ring", "    grid = {(x, z) for x in range(lo_x, hi_x, HOME_GRID_STEP)", "    grid = set() and {(x, z) for x in range(lo_x, hi_x, HOME_GRID_STEP)"),
    ("only the diagonal is asked", "for z in range(at[1] - reach, at[1] + reach + 1)\n", "for z in [at[1] + x - at[0]]\n"),
    ("the caravan installs in its fixed bay",
     "                for home_cell in _home_cells_near(t, at):",
     "                for home_cell in ((x + 12, z),):"),
    ("the caravan installs the wrong wreck",
     't.bridge_call("jawa/install_blueprint", thing=st["mini"], x=home_cell[0], z=home_cell[1])',
     't.bridge_call("jawa/install_blueprint", thing=st["w"], x=home_cell[0], z=home_cell[1])'),
    ("an unanswered reach_edge is asked again", "            return []                       # unanswered", "            pass  # unanswered"),
    ("only the first 800 are asked", "        if ok:\n            return [c for c in cells if c in ok]\n", "        return [c for c in cells if c in ok]\n"),
]


def main():
    mod = WS.load()
    bad = 0
    for name, ok, reading in checks(mod):
        print("%s  %-22s %s" % ("PASS" if ok else "FAIL", name, reading))
        bad += 0 if ok else 1
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    for label, old, new in PLANTS:
        if src.count(old) != 1:
            print("FAIL  plant %-40s the planted text is not found exactly once in validation.py (%d)" % (label, src.count(old)))
            bad += 1
            continue
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "validation_planted.py")
            open(p, "w", encoding="utf-8").write(src.replace(old, new))
            try:
                red = [n for n, ok, _ in checks(WS.load(p)) if not ok]
            except Exception as exc:  # noqa: BLE001
                red = ["raised %s" % type(exc).__name__]
        if label == "the caravan tries only the first reachable cell" and red != ["caravan_retries"]:
            red = []
        if label in ("the caravan installs in its fixed bay", "the caravan installs the wrong wreck") and red != [
                "caravan_installs_on_open_ground", "caravan_retries"]:
            red = []
        print("%s  plant %-40s red on %s" % ("PASS" if red else "FAIL", label, red or "nothing"))
        bad += 0 if red else 1
    print("selftest_wm_home_cell: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
