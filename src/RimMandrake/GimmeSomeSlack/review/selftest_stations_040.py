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


north = {(station.FX + 5 + i, station.LIVE_ROW) for i in range(station.FLOOR)}
south = {(station.FX + 5 + i, station.DEAD_ROW) for i in range(station.FLOOR)}


def verdict(bridge):
    station.rows.clear()
    with redirect_stdout(StringIO()):
        station.read(bridge)
    return station.rows[0][1]


def check_water_staging():
    class RecordingBridge:
        def __init__(self):
            self.calls = []
            self.cuts = []

        def call(self, tool, **kwargs):
            self.calls.append((tool, kwargs))
            if tool == "jawa/list_things":
                return {"isCompleteList": kwargs.get("rect") == station.rect_s(station.W_RECT), "things": []}
            return {"success": True}

        def ap(self, command):
            if command.startswith("cut:"):
                self.cuts.append(frozenset(map(int, command[4:].split(","))))
            return {"anchors": [
                {"x": station.WX + dx, "z": z, "id": i}
                for i, (dx, z) in enumerate(
                    ((3, station.POND_Z), (10, station.POND_Z), (3, station.SEA_Z), (10, station.SEA_Z)), 1)
            ]}

        def ticks(self, count):
            pass

    bridge = RecordingBridge()
    with redirect_stdout(StringIO()):
        station.stage(bridge)
    ops = [(tool, op) for tool, args in bridge.calls for op in args.get("ops", "").split(";")]
    switches = {op for tool, op in ops if tool == "jawa/build_batch" and op.startswith("PowerSwitch:")}
    assert switches == {f"PowerSwitch:{station.WX + 2},{z},0" for z in (station.POND_Z, station.SEA_Z)}, switches
    water = {op for tool, op in ops if tool == "jawa/set_terrain_batch" and op.startswith("Water")}
    assert water == {
        f"WaterShallow:{station.WX + 5},{station.POND_Z - 2},16,5",
        f"WaterOceanShallow:{station.WX + 5},{station.SEA_Z - 2},13,5",
        f"WaterOceanDeep:{station.WX + 18},{station.SEA_Z - 2},5,5",
    }, water
    sand = {op for tool, op in ops if tool == "jawa/set_terrain_batch" and op.startswith("Sand:")}
    assert sand == {f"Sand:{station.WX + 4},{station.SEA_Z - 3},20,7"}, sand
    assert len(bridge.cuts) == 2 and set(bridge.cuts) == {frozenset((1, 2)), frozenset((3, 4))}, (
        f"Station 8 must cut both the pond and sea spans (got {bridge.cuts})"
    )


def check_station9_smoke_settled():
    class RecordingBridge:
        def __init__(self):
            self.events = []

        def call(self, tool, **kwargs):
            if tool == "jawa/list_things":
                return {"isCompleteList": kwargs.get("rect") == station.rect_s(station.J_RECT), "things": []}
            return {"success": True}

        def ap(self, command):
            self.events.append(("ap", command))
            return {"anchors": [
                {"x": x, "z": z, "id": i} for i, (x, z) in enumerate(station.RETRACT_MASTS, 1)
            ]}

        def ticks(self, count):
            self.events.append(("ticks", count))

    bridge = RecordingBridge()
    with redirect_stdout(StringIO()):
        station.stage(bridge)
    cut_idx = next((i for i, (kind, command) in enumerate(bridge.events)
                    if kind == "ap" and command in ("cut:1,2", "cut:2,1")), None)
    assert cut_idx is not None, "Station 9 must cut the span between its retraction masts"
    post_cut_ticks = sum(v for k, v in bridge.events[cut_idx + 1:] if k == "ticks")
    assert post_cut_ticks >= 200, f"Station 9 must advance >=200 ticks after cut so explosion smoke clears (got {post_cut_ticks})"


if __name__ == "__main__":
    assert verdict(Bridge(south)) == "FAIL", "the reversed strips must fail"
    assert verdict(Bridge(north)) == "PASS", "the staged strips must pass"
    assert verdict(Bridge(north | {(1, 1)})) == "PASS", "a live cell outside the station must not count"
    assert verdict(Bridge(north, missing=min(south))) == "FAIL", "a missing dead tile must fail"
    assert verdict(Bridge(north | {(1, 1), (2, 1), (3, 1)})) == "COULD NOT LOOK", "a partial contact list cannot pass"
    # Walk Run 2 & 3 staging checks (Stations 3, 4, 8, 9)
    import json, os, sys
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.abspath(os.path.join(here, "..", "..", "..", ".."))
    ws = json.load(open(os.path.join(repo, "design", "concepts", "GimmeSomeSlack", "version", "walk_stage.json"), encoding="utf-8"))
    s3 = next(s for s in ws["stations"] if s["name"] == "wall_lamps_four_looks")
    assert s3["rect"][3] <= 16 and s3["source_rect"][3] <= 16, f"Station 3 height must trim empty bare dirt: {s3['rect']}"
    save_src = open(os.path.join(here, "walk_save.py"), encoding="utf-8").read()
    assert "north_wall_hidden" in save_src and "east_wall_hidden" in save_src, "walk_save.py must feed Station 3 north/east wall lamps via wall HiddenConduit"
    assert "(x + 25, z + 6)" not in save_src.split("east_wall_hidden")[1].split("\n")[0], (
        "walk_save.py must not put HiddenConduit in open dirt at (x + 25, z + 6); visible PowerConduit must reach the vertical wall"
    )
    # Walk Run 4 Station 3 checks: unfog before calm, remove lone off-wall StandingLamp from walk Station 3,
    # and refresh/recharge Station 3 batteries at the end so no red starburst / NeedsPower bolt appears.
    unfog_pos = save_src.find('"unfog"')
    calm_pos = save_src.find("review.calm()")
    assert unfog_pos != -1 and calm_pos != -1 and unfog_pos < calm_pos, (
        "walk_save.py must unfog the map BEFORE review.calm() so unfogged pawns/hostiles are cleared"
    )
    assert "stand" in save_src and "wipeExisting=True" in save_src, (
        "walk_save.py must remove the lone off-wall StandingLamp on Station 3 and refresh Station 3 batteries before pausing"
    )
    sys.path.insert(0, os.path.join(here, "..", "northstar"))
    import scene_rows
    lay = scene_rows.wall_lamp_layout()
    stand_x = lay["stand"][0]
    wall_lamp_xs = [c[0] for c in lay["each"]] + [lay["button"][0][0], lay["follow"][0]]
    assert all(abs(stand_x - wx) >= 2 for wx in wall_lamp_xs), (
        f"Station 3 standing lamp x={stand_x} must stay >=2 cells from wall lamps {wall_lamp_xs} so junction boxes never butt together"
    )
    st040_src = open(os.path.join(here, "stations_040.py"), encoding="utf-8").read()
    assert "Battery:%d,%d,1;PowerConduit:%d,%d,0;PowerConduit:%d,%d,0;PowerSwitch:%d,%d,0" in st040_src, (
        "stations_040.py must stage aligned horizontal Battery + 2-cell conduit gap before PowerSwitch on Station 49"
    )
    assert "FX + 4, DEAD_ROW" in st040_src and "FX + 5 + i" in st040_src, (
        "stations_040.py must flick FX+4 and place shock floor at FX+5..FX+14"
    )
    st030_src = open(os.path.join(here, "stations_030.py"), encoding="utf-8").read()
    assert "range(x0 + 1, x0 + 13)" in st030_src and "range(x0 + 1, x0 + 17)" not in st030_src, "stage_pump must end conduit before Heater (no loose sparking end)"
    # Walk Run 5 staging & LOOK-line checks (Stations 1, 2, 3, 5, 6, 7, 8, 9)
    assert "clearundestroyable" in save_src, (
        "walk_save.py must clear undestroyable natural buildings (SteamGeyser) during map reset so no stray steam puff appears"
    )
    assert "T.GROUND = (" in save_src and "T.GROUND_CUT = (" in save_src, (
        "walk_save.py must offset Station 2 north poles off vertical so Industrial spans do not paint straight down the pole shaft"
    )
    assert "R.A = (" in save_src and "R.B = (" in save_src and "R.C = (" in save_src, (
        "walk_save.py must stagger Station 5 poles onto a diagonal so the three Scrapper strands separate cleanly across insulators"
    )
    assert "z + 8" in save_src and "x + 24, z + 7" in save_src, (
        "walk_save.py must feed Station 3 north-wall lamps through in-wall PowerConduit connected at (x+24, z+7) so no drop cords plug into diffusers"
    )
    assert "jump_camera" in save_src and "F.WX" in save_src, (
        "walk_save.py must frame Station 8 (W_RECT) before pausing so LiquidCrackle populates the full sea reach past x=168"
    )
    by_name = {s["name"]: s for s in ws["stations"]}
    assert "olive" in by_name["shock_floor_zaps_crossers"]["look"].lower() and "cream" in by_name["shock_floor_zaps_crossers"]["look"].lower(), (
        "Station 7 LOOK line must accurately describe Strand_ScrapTaped's olive-green and cream-yellow stretches"
    )
    for st_name in ("fallen_wire_curves_onto_ground", "live_wire_electrifies_water", "wire_work_is_a_colonist_job"):
        assert "foot" in by_name[st_name]["look"].lower(), (
            f"Station {st_name} LOOK line must note the 2026-11-08 pole foot-join ruling"
        )
    assert "frayed" in by_name["ground_cords_modern"]["look"].lower(), (
        "Station 1 LOOK line must note the unsparking frayed copper tip on the dead cut blue cord"
    )
    check_water_staging()
    check_station9_smoke_settled()
    print("PASS station 49 + walk run 2/3/5 staging")
