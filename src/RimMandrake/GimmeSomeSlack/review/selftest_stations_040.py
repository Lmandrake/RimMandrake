#!/usr/bin/env python3
"""Station 49 must detect live cells on the wrong strip even when the total matches."""
from contextlib import redirect_stdout
from io import StringIO

import stations_040 as station


class Bridge:
    width = 250

    def __init__(self, live, missing=None):
        self.live = live
        self.missing = missing

    def ap(self, cmd):
        if cmd == "shockfloor":
            return {"success": True, "liveCells": len(self.live)}
        return {}

    def call(self, tool, **kwargs):
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": self.width}
        if tool == "jawa/map_comp_read":
            cells = ", ".join(f"[{z * self.width + x}, RM_ShockFloor]" for x, z in sorted(self.live)[:12])
            suffix = f" ({len(self.live)} total)" if len(self.live) > 12 else ""
            return {"success": True, "values": {"shockFloorCells": f"[{cells}]{suffix}"}}
        if tool == "jawa/list_things":
            return {"success": True, "isCompleteList": True,
                    "things": [{"x": x, "z": z} for x, z in north | south if (x, z) != self.missing]}
        return {}


north = {(station.FX + 3 + i, station.LIVE_ROW) for i in range(station.FLOOR)}
south = {(station.FX + 3 + i, station.DEAD_ROW) for i in range(station.FLOOR)}


def verdict(bridge):
    station.rows.clear()
    with redirect_stdout(StringIO()):
        station.read(bridge)
    return station.rows[0][1]


if __name__ == "__main__":
    assert verdict(Bridge(south)) == "FAIL", "the reversed strips must fail"
    assert verdict(Bridge(north)) == "PASS", "the staged strips must pass"
    assert verdict(Bridge(north | {(1, 1)})) == "PASS", "a live cell outside the station must not count"
    assert verdict(Bridge(north, missing=min(south))) == "FAIL", "a missing dead tile must fail"
    assert verdict(Bridge(north | {(1, 1), (2, 1), (3, 1)})) == "COULD NOT LOOK", "a partial contact list cannot pass"
    print("PASS station 49")
