"""Build Slack's retained bays at walk_stage.json's planned coordinates, on a fresh disposable map."""
from copy import deepcopy
import json
from pathlib import Path
import sys

GSS = Path(__file__).resolve().parents[1]
UTILS = GSS.parent / "Utils"
sys.path[:0] = [str(GSS), str(GSS / "northstar"), str(UTILS)]
import human_review as H
import stations_030 as T
import station_048_rejoin as R
import stations_040 as F
import walk_stage as W
import scene_rows as L

FIELDS = {
    39: ("GX", "GZ", "G_RECT", "SHIP_POLE", "SHIP_PARTNER", "SHIP_CUT", "GROUND", "GROUND_CUT"),
    43: ("AX", "AZ", "M1", "M2", "M3", "WALL", "F_RECT", "LIVE_RECT"),
    47: ("PX", "PZ", "P_RECT"),
    48: ("X0", "Z0", "A", "B", "C", "BATTERY", "RECT"),
}
BASE = {n: {key: deepcopy(getattr(R if n == 48 else T, key)) for key in keys} for n, keys in FIELDS.items()}


def configure(cfg):
    """Relocate existing recipes from their source rectangles; repeat calls never accumulate offsets."""
    F.configure_walk(cfg["stations"])
    for station in cfg["stations"]:
        n = station["source_number"]
        if n == 33:
            L.SITE = tuple(station["rect"])
            L.SC0 = (L.SITE[0] + 2, L.SITE[1] + 2)
        if n not in FIELDS:
            continue
        dx = station["rect"][0] - station["source_rect"][0]
        dz = station["rect"][1] - station["source_rect"][1]
        module = R if n == 48 else T
        for key, value in BASE[n].items():
            if isinstance(value, int):
                value += dz if key in ("GZ", "AZ", "PZ", "Z0") else dx
            elif isinstance(value, list):
                value = [(x + dx, z + dz) for x, z in value]
            else:
                value = (value[0] + dx, value[1] + dz, *value[2:])
            setattr(module, key, value)


MAP_SIZE = 250
CLEAR_STRIP_H = 25


def _clear_strip_rects(size=MAP_SIZE, strip_h=CLEAR_STRIP_H):
    return ["0,%d,%d,%d" % (z, size, min(strip_h, size - z)) for z in range(0, size, strip_h)]


def build(bridge, cfg, *, fresh=True):
    configure(cfg)
    # Station 2 (industrial_pole_wire_ends): offset the two north ground poles off vertical (dx = +/-5, dz = +10)
    # so top-down overhead spans leave the insulators on clean diagonals instead of running ruler-straight down the pole shafts.
    T.GROUND = (T.GROUND[0] + 5, T.GROUND[1])
    T.GROUND_CUT = (T.GROUND_CUT[0] - 5, T.GROUND_CUT[1])
    # Station 5 (rejoined_cut_wire_leaves_ground): stagger the three Scrapper poles onto a gentle dz=+3 diagonal so the
    # three unmatched-insulator strands separate cleanly (>0.16 cell gap) instead of merging across the crossarms.
    R.A = (R.X0, R.Z0 - 4)
    R.B = (R.X0 + 8, R.Z0 - 1)
    R.C = (R.X0 + 16, R.Z0 + 2)
    R.BATTERY = (R.X0 - 1, R.Z0 - 4)
    review = H.Review(bridge, None)
    if fresh:
        review.fresh_map()
    # Unroof the entire map BEFORE destroying buildings so despawning mountain rock walls never triggers per-cell
    # RoofCollapseCellsFinder BFS flood-fills; unfog BEFORE calm() so unfogged hostiles/fleshbeasts are wiped cleanly;
    # split the map-wide Plant/Item/Filth/Building destroy_batch into 250x25 strips (6,250 cells each) so dense random
    # quicktest maps stay well under RimBridge's 60s operation timeout.
    station_rects = ";".join("%d,%d,%d,%d" % tuple(s["rect"]) for s in cfg["stations"])
    reset_ops = [
        ("jawa/set_roof_batch", dict(ops="None:0,0,250,250")),
        ("jawa/set_fog", dict(action="unfog", rect="0,0,250,250")),
    ]
    reset_ops.extend(
        ("jawa/destroy_batch", dict(rects=rect, categories="Plant,Item,Filth,Building"))
        for rect in _clear_strip_rects()
    )
    reset_ops.extend([
        ("jawa/destroy_batch", dict(rects=station_rects, categories="All")),
        ("jawa/set_terrain_batch", dict(ops="Soil:0,0,250,250", clearOverlays=True)),
    ])
    for tool, params in reset_ops:
        result = bridge.call(tool, **params)
        if result.get("success") is False:
            raise RuntimeError("%s refused: %s" % (tool, result))
    bridge.ap("clearundestroyable")
    review.calm()
    bridge.call("jawa/destroy_batch", rects="0,0,250,250", categories="Filth")
    for station in cfg["stations"]:
        n = station["source_number"]
        if n == 3:
            recipe = next(s for s in H.station_list() if s["n"] == n)
            dx = station["rect"][0] - station["source_rect"][0]
            dz = station["rect"][1] - station["source_rect"][1]
            recipe["origin"] = (recipe["origin"][0] + dx, recipe["origin"][1] + dz)
            recipe["styled"] = [
                (k, d, "Modern_Blue" if (k == "C" and s == "Modern_Multi" and c[0] <= 11) else s, c)
                for k, d, s, c in recipe.get("styled", [])
            ]
            review.build([recipe], "StarWarsJawa")
    # The current visit still has an unmeasured wall-lamp look. Keep the existing four-look/four-facing scene,
    # removing the lone off-wall StandingLamp (stand) from the walk map so Station 3 shows only wall lamps on walls.
    lamp_rows = []
    L.wall_lamp_looks(bridge, F.V, lamp_rows, [], phase="stage")
    stand = L.wall_lamp_layout()["stand"]
    bridge.call("jawa/destroy_batch", rects="%d,%d,1,1" % stand, categories="Building")
    x, z = L.SC0
    # Rewire Station 3's north wall so all north-wall lamps take power from styled PowerConduit:Industrial hidden inside
    # the north steel wall (x+2..x+24, z+8), fed by a single clean wall-entry branch at (x+24, z+7) — eliminating vertical
    # drop cords into the overhanging glowing diffusers and cramped 1-2 cell junction spans along the floor, while keeping
    # every north-wall Industrial lamp connected to the visible Industrial floor cord for Restyle All connected.
    bridge.call("jawa/destroy_batch", rects="%d,%d,23,1" % (x + 2, z + 6), categories="Building")
    north_wall_hidden = (x + 2, z + 8, x + 24, z + 8)
    bridge.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % north_wall_hidden)
    bridge.ap("cplace:PowerConduit:Industrial:%d,%d:god" % (x + 24, z + 7))
    bridge.ap("cprocess")
    bridge.call("jawa/map_commit")
    bridge.ticks(3)
    matrix_hidden = ";".join("HiddenConduit:%d,%d,0" % (mx, z + 4) for mx in range(x + 35, x + 59))
    east_wall_hidden = ";".join("HiddenConduit:%d,%d,0" % c for c in ((x + 26, z + 6), (x + 26, z + 5), (x + 26, z + 4)))
    bridge.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (x + 2, z + 6, x + 25, z + 6))
    bridge.ap("cprocess")
    bridge.call("jawa/build_batch", ops="Battery:%d,%d,0;Battery:%d,%d,0;%s;%s" % (
        x + 1, z + 6, x + 59, z + 4, matrix_hidden, east_wall_hidden),
        faction="player", wipeExisting=False)
    bridge.call("jawa/map_commit")
    T.charge(bridge, L.SITE)
    # his walk of 2026-12-15 7:26 AM: below the north wall, a steel wall with NO conduit inside, one wall lamp of each look on it,
    # each corded from a floor cord on its own battery (the walls above hold conduit, and their lamps draw no cord: Core/WallFeed.cs)
    import wall_feed_station as WF
    if not WF.stage_bay(bridge, WF.Plan(next(tuple(s["rect"]) for s in cfg["stations"] if s["source_number"] == 33))):
        raise RuntimeError("walk staging: the no-conduit wall lamp bay did not stage: %s" % WF.rows[-1:])
    bridge.ticks(200)
    bridge.ap("defaults")
    bridge.ap("set:wireWorkIsJob=false")
    bridge.ap("set:autoLink=false")
    T.rows.clear()
    T.stage_ship(bridge)
    # Station 2 checks Industrial overhead spans meeting insulators; keep the east span linked cleanly instead of cut north over its crossarm.
    ship_pos = T.anchors(bridge)
    if T.SHIP_CUT in ship_pos and T.GROUND_CUT in ship_pos:
        bridge.ap("link:%d,%d" % (ship_pos[T.SHIP_CUT]["id"], ship_pos[T.GROUND_CUT]["id"]))
        bridge.ticks(2)
    T.stage_pump(bridge)
    T.stage_fallen(bridge)
    bridge.ap("set:wireWorkIsJob=false")
    ids, reading = R.stage(bridge)
    if ids is None:
        raise RuntimeError("rejoin bay did not stage: %s" % reading)
    # The three new bays share no historical location or sign numbering with their standalone checks.
    F.rows.clear()
    F.stage(bridge)
    # Refresh Station 3's two batteries at the end (wipeExisting=True) and top up every battery on the map so no
    # breakdown starburst or NeedsPower bolt can survive the ~1300 staging ticks of the other stations.
    bridge.call("jawa/build_batch", ops="Battery:%d,%d,0;Battery:%d,%d,0" % (x + 1, z + 6, x + 59, z + 4),
                faction="player", wipeExisting=True)
    bridge.call("jawa/map_commit")
    T.charge(bridge, (0, 0, 250, 250))
    bridge.call("jawa/destroy_bulk", filter="nonColonists", dryRun=False)
    bridge.call("jawa/destroy_batch", rects="0,0,250,250", categories="Filth")
    # Frame Station 8 (W_RECT) before pausing so RM_MapComponent_Aerial.LiquidCrackle's CurrentViewRect.ExpandedBy(2)
    # covers 100% of both the pond and the wider shallow sea reach past x=168.
    bridge.call("rimworld/jump_camera_to_cell", x=F.WX + 15, z=F.WZ + 10)
    bridge.call("rimworld/set_camera_zoom", rootSize=20)
    bridge.ticks(35)
    bridge.ap("set:autoLink=true")
    bridge.call("rimworld/set_god_mode", enabled=False)
    bridge.call("rimworld/pause_game", pause=True)
    faults = [row for row in T.rows + F.rows if row[1] != "PASS"]
    if review.notes or faults:
        raise RuntimeError("walk staging: %s" % (review.notes + faults))
    return {"stations": cfg["stations"], "groups": cfg["groups"]}


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out")
    parser.add_argument("--fresh-map", action="store_true", required=True)
    args = parser.parse_args(argv)
    result = build(F.VA.A(), W.load_config("GimmeSomeSlack"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "walk_layout.json").write_text(json.dumps(result, indent=2) + "\n")
    print("STAGED %d bays in %d topic groups" % (len(result["stations"]), len(result["groups"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
