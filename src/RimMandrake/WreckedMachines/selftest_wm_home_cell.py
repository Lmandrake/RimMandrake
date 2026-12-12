#!/usr/bin/env python3
"""Selftest: validation._home_cells_near, the caravan's home cell (sc_caravan_wreck_home). No game, no bridge.

The danger it guards: the range walls every bay shut, so an install blueprint placed in the run's own bay at the map's edge
stood 48 hours with the wreck unreached (rehearsal ArchBig 2026-12-12). The caravan's crew enters at the map's edge, so the home
cell must be one the crew can walk to: a cell 4..12 cells from the crew toward the map's centre whose own reach test (the
bridge's jawa/reach_edge, asked from that very cell) says it reaches the map's edge. A cell the bridge answers for another
origin, or answers False, or does not answer, is never a home cell.

Cases (each also shown red on a planted fault in a copy of validation.py, below):
  asks_the_ring     one reach_edge call naming exactly the cells 4..12 steps from the crew along the diagonal toward the centre
  nearest_first     the answer keeps the nearest reachable cell first
  only_reachable    a cell the bridge says cannot reach the edge is dropped
  only_own_origin   a row whose `from` is another cell than its own is dropped
  toward_centre     a crew right of / below the centre steps left / down, and a crew left of / above it steps right / up
  nothing_is_empty  an unanswered map_info or reach_edge gives [] and never raises
Run: python3 src/RimMandrake/WreckedMachines/selftest_wm_home_cell.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import selftest_wm_scenes as WS  # noqa: E402


class Fake(object):
    """A session whose bridge answers map_info and reach_edge from tables; every call is kept."""

    def __init__(self, size=(500, 500), reach=None, info=True, edge=True, wrong_from=()):
        self.size, self.reach, self.info, self.edge, self.wrong_from = size, reach, info, edge, set(wrong_from)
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
                frm = {"x": x + 1, "z": z} if (x, z) in self.wrong_from else {"x": x, "z": z}
                rows.append({"x": x, "z": z, "from": frm, "canReachEdge": (x, z) in self.reach})
            return {"success": True, "cells": rows}
        raise AssertionError("an unexpected bridge call: " + tool)


def checks(mod):
    """[(name, ok, reading)] of every case against the module `mod`."""
    out = []
    near = mod._home_cells_near

    t = Fake(reach={(104, 104), (106, 106), (112, 112)})
    got = near(t, (100, 100))
    sent = [a["cells"] for tool, a in t.calls if tool == "jawa/reach_edge"]
    want_ring = ";".join("%d,%d" % (100 + d, 100 + d) for d in range(4, 13))
    out.append(("asks_the_ring", sent == [want_ring], "sent %s" % sent))
    out.append(("nearest_first", got == [(104, 104), (106, 106), (112, 112)], "got %s" % got))

    t = Fake(reach={(104, 104), (105, 105)})
    out.append(("only_reachable", near(t, (100, 100)) == [(104, 104), (105, 105)], "got %s" % near(t, (100, 100))))

    t = Fake(reach={(104, 104), (105, 105)}, wrong_from={(104, 104)})
    got = near(t, (100, 100))
    out.append(("only_own_origin", got == [(105, 105)], "got %s" % got))

    t = Fake(size=(200, 200), reach={(195 - d, 195 - d) for d in range(4, 13)})      # centre (100,100); crew at 195: steps down
    got = near(t, (195, 195))
    out.append(("toward_centre_down", bool(got) and got[0] == (191, 191), "got %s" % got[:2]))
    t = Fake(size=(200, 200), reach={(5 + d, 5 + d) for d in range(4, 13)})           # crew at 5: steps up
    got = near(t, (5, 5))
    out.append(("toward_centre_up", bool(got) and got[0] == (9, 9), "got %s" % got[:2]))
    t = Fake(size=(200, 200), reach={(195 - d, 5 + d) for d in range(4, 13)})         # right of the centre, below it
    got = near(t, (195, 5))
    out.append(("toward_centre_mixed", bool(got) and got[0] == (191, 9), "got %s" % got[:2]))

    try:
        ti = Fake(reach={(100 - d, 100 - d) for d in range(4, 13)}, info=False)
        a = near(ti, (100, 100))
        b = near(Fake(reach={(100 + d, 100 + d) for d in range(4, 13)}, edge=False), (100, 100))
        edge_calls = [tool for tool, _ in ti.calls if tool == "jawa/reach_edge"]
        out.append(("nothing_is_empty", a == [] and not edge_calls and b == [],
                    "got %s (reach_edge calls %d) and %s" % (a, len(edge_calls), b)))
    except Exception as exc:  # noqa: BLE001
        out.append(("nothing_is_empty", False, "raised %s: %s" % (type(exc).__name__, exc)))
    return out


PLANTS = [
    ("the reach answer is not read", 'row.get("canReachEdge") is True', 'True'),
    ("another origin's answer is taken", ' and row.get("from") == {"x": row.get("x"), "z": row.get("z")}', ''),
    ("the ring starts at the crew's feet", "for d in range(4, reach + 1)", "for d in range(0, reach + 1)"),
    ("the ring steps away from the centre", "sx = 1 if cx > at[0] else -1", "sx = -1 if cx > at[0] else 1"),
    ("the ring is cut short", "for d in range(4, reach + 1)", "for d in range(4, 6)"),
    ("an unanswered map_info still queries reach_edge",
     '    if not info.get("sizeX") or not info.get("sizeZ"):\n        return []\n', ''),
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
        print("%s  plant %-40s red on %s" % ("PASS" if red else "FAIL", label, red or "nothing"))
        bad += 0 if red else 1
    print("selftest_wm_home_cell: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
