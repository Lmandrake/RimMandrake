#!/usr/bin/env python3
"""selftest_stage_xenotype_grid.py - the species grid reads every page of a big area. No game."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_xenotype_grid as G  # noqa: E402

PAGE = 247      # what the live tool returned for 825 cells, Steve4, 2026-12-25


class Bridge:
    calls = 0

    def call(self, tool, params=None, check=True):
        self.calls += 1
        p = params
        every = [{"x": p["x"] + i % p["width"], "z": p["z"] + i // p["width"], "walkable": True} for i in range(p["width"] * p["height"])]
        at = p.get("offset", 0)
        page = {"offset": at, "returned": len(every[at:at + PAGE]), "total": len(every)}
        if at + PAGE < len(every):
            page["nextOffset"] = at + PAGE
        return {"success": True, "cells": every[at:at + PAGE], "page": page}


def main():
    bad = 0
    b = Bridge()
    st = G.Stage(b, verbose=False)
    for name, good in (("every cell of an open area is read, page by page", len(st.open_cells(10, 20, 33, 25)) == 825),
                       ("a small area takes one call", len(st.open_cells(0, 0, 5, 5)) == 25 and b.calls == 5),
                       ("twelve races on open ground all get a cell", None not in st.grid_cells(70, 70, 12, 8, 4))):
        print("PASS" if good else "FAIL", name)
        bad += not good
    print("selftest_stage_xenotype_grid: %d failed" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
