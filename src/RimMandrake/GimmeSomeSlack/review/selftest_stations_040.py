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
    # Walk Run 2 staging checks (Stations 3, 4, 8)
    import json, os
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.abspath(os.path.join(here, "..", "..", "..", ".."))
    ws = json.load(open(os.path.join(repo, "design", "concepts", "GimmeSomeSlack", "version", "walk_stage.json"), encoding="utf-8"))
    s3 = next(s for s in ws["stations"] if s["name"] == "wall_lamps_four_looks")
    assert s3["rect"][3] <= 16 and s3["source_rect"][3] <= 16, f"Station 3 height must trim empty bare dirt: {s3['rect']}"
    save_src = open(os.path.join(here, "walk_save.py"), encoding="utf-8").read()
    assert "north_wall_hidden" in save_src and "east_wall_hidden" in save_src, "walk_save.py must feed Station 3 north/east wall lamps via wall HiddenConduit"
    st030_src = open(os.path.join(here, "stations_030.py"), encoding="utf-8").read()
    assert "range(x0 + 1, x0 + 13)" in st030_src and "range(x0 + 1, x0 + 17)" not in st030_src, "stage_pump must end conduit before Heater (no loose sparking end)"
    st040_src = open(os.path.join(here, "stations_040.py"), encoding="utf-8").read()
    assert "WaterShallow:%d,%d,16,5" in st040_src and "WaterOceanShallow:%d,%d,18,5" in st040_src, "Station 8 water bands must be 5 cells tall"
    assert "WX + 1, SEA_Z, WX + 2, SEA_Z" in st040_src, "Station 8 Sea row must have PowerSwitch matching Pond row"
    print("PASS station 49 + walk run 2 staging")
