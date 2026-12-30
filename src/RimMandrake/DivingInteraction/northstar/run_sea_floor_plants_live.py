"""Does each of the four sea floors grow the plants of its sea? One fresh map for each floor, counted kind by kind.

    python3 src/RimMandrake/DivingInteraction/northstar/run_sea_floor_plants_live.py [--seas RM_TheChill,...] [--size 250]
            [--ticks 10000] [--regrow 10000] [--path land|bare] [--out <json>]

Run it in the environment of a claimed game (`game_instance.py env <Game>`), with RimMandrake: Baroque Biomes loaded.
It starts a debug game when no map is open.

--path land (default) prepares the tile the way a real world does: the surface tile is painted as the sea, the seabed layer
  derives the floor tile from it (RM_SeabedLayerUtility.EnsureLayer), then the map of that floor tile is made by its own
  site object, which picks the generator. Only the ship is missing.
--path bare sets the floor biome on a floor tile that lies under land and makes the map: the floor tile keeps the temperature
  of the land above it, as in a save whose layer was mirrored before the sea was painted.

--ticks N lets the map run and counts again. --regrow N then clears every plant, lets the map run and counts what came back.

Exit 0: every floor grew plants of its sea's list, at least half as many as the engine's own spawner wants there (and with
--regrow, some came back). Exit 1: a floor did not; the FAULT line says which. Exit 2: could not look (no bridge, no map, a refused call): that is no finding.
"""
import argparse
import collections
import json
import os
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SRC, "Utils"))

LAYER = "RM_SeabedLayer"
UTIL = "RimMandrake.DivingInteraction.RM_SeabedLayerUtility"
# sea biome -> the temperature its surface tile is painted with (each floor takes its own constant temperature)
SEAS = {"RM_TheScald": 95.0, "RM_GreySea": 14.0, "RM_TwilightSea": 10.0, "RM_TheChill": -110.0}


class CouldNotLook(Exception):
    pass


def floor_of(sea):
    return "RM_SeabedFloor_" + sea[3:]


def roster(sea):
    """The sea's own wildPlants, from its def in this repo: {defName: commonality}."""
    path = os.path.join(SRC, "TerminalBiomes", "Defs", "BiomeDefs", sea + ".xml")
    for b in ET.parse(path).getroot().iter("BiomeDef"):
        if b.findtext("defName") == sea:
            return {e.tag: float(e.text) for e in b.find("wildPlants") if isinstance(e.tag, str)}
    raise CouldNotLook("no BiomeDef %s in %s" % (sea, path))


def connect():
    from rimbridge_client import RimBridge, RimBridgeError, resolve_endpoint
    try:
        return RimBridge(*resolve_endpoint()).connect()
    except RimBridgeError as e:
        raise CouldNotLook(e) from e


def call(rb, tool, **p):
    r = rb.call(tool, p)
    if not isinstance(r, dict):
        raise CouldNotLook("%s returned an unexpected reply: %.400r" % (tool, r))
    if r.get("success") is False:
        raise CouldNotLook("%s refused: %.400s" % (tool, r.get("message")))
    return r


def ensure_game():
    with connect() as rb:
        if rb.call("jawa/map_info", {}).get("success") is not False:
            return
        rb.call("rimworld/start_debug_game_ready", {"timeoutMs": 280000, "readiness": "mapData", "pauseIfNeeded": True})
    for _ in range(60):
        time.sleep(3)  # wait-for: the debug game to have a map (polled just below)
        try:
            with connect() as rb:
                if rb.call("jawa/map_info", {}).get("success") is not False:
                    return
        except Exception as e:  # noqa: BLE001 - the bridge drops a connection while the game loads a map
            print("waiting for the map: %s" % e, file=sys.stderr)
    raise CouldNotLook("the debug game opened no map in 180 s")


def free_tile(rb, first=1000):
    for tile in range(first, first + 20000, 37):
        p = {"tile": tile, "sizeX": 50, "sizeZ": 50, "dryRun": True}
        d = rb.call("jawa/world_tile_map_generate", dict(p, layer=LAYER))
        s = rb.call("jawa/world_tile_map_generate", p)
        if all(r.get("success") and not r.get("wasAlreadyGenerated") for r in (d, s)):
            return tile
    raise CouldNotLook("no free tile")


def make_floor(rb, sea, size, path, tile):
    p = {"tile": tile, "layer": LAYER, "sizeX": size, "sizeZ": size, "_rimBridgeTimeoutMs": 600000}
    if path == "land":
        call(rb, "jawa/world_tile_set", tiles=str(tile), biome=sea, temperature=SEAS[sea], rainfall=0.0, elevation=-350.0,
             hilliness="1", swampiness=0.0)
        call(rb, "jawa/world_tile_cache_reset", tiles=str(tile))
        call(rb, "jawa/static_call", type=UTIL, method="EnsureLayer", args="true")
    else:
        p["biome"] = floor_of(sea)
    g = call(rb, "jawa/world_tile_map_generate", **p)
    if g.get("biome") != floor_of(sea) or g.get("wasAlreadyGenerated"):
        raise CouldNotLook("the map of tile %s is %s (already there: %s), not a fresh %s"
                           % (tile, g.get("biome"), g.get("wasAlreadyGenerated"), floor_of(sea)))
    call(rb, "jawa/set_current_map", mapId=g.get("mapId", g["mapIndex"]))
    return g


def count_plants(rb):
    r = call(rb, "jawa/list_things", group="Plant", limit=200000)
    rows = r.get("things") or []
    if r.get("countMatched") not in (None, len(rows)):
        raise CouldNotLook("the plant list was cut: %d rows of %s" % (len(rows), r.get("countMatched")))
    return collections.Counter(t["def"] for t in rows)


SPAWNER = "wildPlantSpawner."
MAP_MEMBERS = ("Biome.plantDensity", SPAWNER + "CurrentPlantDensityFactor", SPAWNER + "CurrentWholeMapNumDesiredPlants",
               SPAWNER + "HaveAnyPlantsWhichIgnoreFertility", "TileInfo.temperature", "TileInfo.MinTemperature",
               "TileInfo.MaxTemperature", "mapTemperature.OutdoorTemp")


def read_map(rb):
    """What the engine's own plant spawner says of this map, read off any thing that stands on it."""
    r = call(rb, "jawa/list_things", limit=1)
    if not r.get("things"):
        raise CouldNotLook("no thing on the map to read it from")
    row = call(rb, "jawa/thing_read", thingIds=r["things"][0]["id"],
               members=",".join("Map." + m for m in MAP_MEMBERS))["rows"][0]
    return {k[4:]: v for k, v in row["values"].items()}


def read_floor(rb, sea, size, path, tile, ticks, regrow):
    g = make_floor(rb, sea, size, path, tile)
    listed = roster(sea)
    got = count_plants(rb)
    out = {"sea": sea, "floor": g["biome"], "tile": tile, "path": path, "size": size, "generator": g.get("mapGenerator"),
           "mapId": g.get("mapId"), "engine": read_map(rb),
           "plants": sum(got.values()), "share_of_cells": round(sum(got.values()) / float(size * size), 4),
           "listed": {k: got.get(k, 0) for k in sorted(listed, key=listed.get, reverse=True)},
           "unlisted": {k: n for k, n in got.items() if k not in listed}}
    if ticks:
        out["after_ticks"] = run_and_count(rb, ticks, listed)
    if regrow:
        call(rb, "jawa/clear_area", rect="0,0,%d,%d" % (size, size), dryRun=False)
        if count_plants(rb):
            raise CouldNotLook("the clearing left plants on %s" % g["biome"])
        out["regrown"] = run_and_count(rb, regrow, listed)
    return out


def run_and_count(rb, ticks, listed):
    # an animal that dies of the heat of a floor is no reason to stop: only the loss of the colony is
    call(rb, "jawa/safe_advance", ticks=ticks, stopOn="colony_loss")
    got = count_plants(rb)
    return {"ticks": ticks, "plants": sum(got.values()), "listed": {k: got.get(k, 0) for k in sorted(listed)}}


def faults(row, min_kinds=1):
    """The check. A floor map is at fault when it holds fewer than min_kinds kinds of its sea's list, or less than half of the
    plants that the engine's spawner wants on it, or when nothing came back after a clearing."""
    name, kinds = row["floor"], [k for k, n in row["listed"].items() if n]
    listed, wanted = sum(row["listed"].values()), float(row["engine"]["wildPlantSpawner.CurrentWholeMapNumDesiredPlants"])
    bad = []
    if len(kinds) < min_kinds:
        bad.append("%s grew %d of the %d kinds of its sea's list (%d plants in all)"
                   % (name, len(kinds), len(row["listed"]), row["plants"]))
    if listed < wanted / 2:
        bad.append("%s holds %d plants of its sea where %d are wanted" % (name, listed, wanted))
    if "regrown" in row and not sum(row["regrown"]["listed"].values()):
        bad.append("%s grew nothing back in %d ticks after a clearing" % (name, row["regrown"]["ticks"]))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seas", default=",".join(SEAS))
    ap.add_argument("--size", type=int, default=250)
    ap.add_argument("--ticks", type=int, default=0)
    ap.add_argument("--regrow", type=int, default=0)
    ap.add_argument("--path", choices=("land", "bare"), default="land")
    ap.add_argument("--min-kinds", type=int, default=1)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rows, bad = [], []
    try:
        ensure_game()
        with connect() as rb:
            for sea in a.seas.split(","):
                row = read_floor(rb, sea, a.size, a.path, free_tile(rb), a.ticks, a.regrow)
                rows.append(row)
                bad += faults(row, a.min_kinds)
                print(json.dumps(row, indent=1), flush=True)
    except (CouldNotLook, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    finally:
        if a.out:
            with open(a.out, "w") as f:
                json.dump(rows, f, indent=1)
    print("\n".join(["FAULT: " + b for b in bad]) or "OK: every floor grew plants of its sea")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
