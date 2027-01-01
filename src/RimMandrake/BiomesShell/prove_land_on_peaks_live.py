#!/usr/bin/env python3
"""Live proof: a gravship lands on the impassable peaks. Page: design/specs/2026-12-31-land-on-peaks/boundary.md.

  refused-when-off       with the switch off, the pilot console refuses every impassable tile of our planet, with the game's own words.
  every-peak-is-open     with the switch on, no impassable tile is refused for its ground.
  the-peak-stays         the switch changes no tile: the same tiles are impassable, on the world and in the save, after a landing too.
  a-ship-lands           a real ship flies to an impassable Contagion tile, a mountainous Contagion tile and a mountainous Forge tile, and the player's
                         own landing tool takes the place that the map keeps for it.
  the-map-has-room       beside the ship each of those maps has open ground: a square of 30 x 30 cells at least, with no roof, deep lava or deep water.

It loads a copy of a save of our planet with the ship of the clan (made by --make-from: the same save with the home settlement moved beside the peaks, because the
nearest peak is farther than the four small thrusters of the ship reach). About 2 minutes on a headless game. With --pictures it needs a game that draws.
On the small list of the world map (modset_builder.py --tier worldmap) the engine does not hold the whole hull, so the ship cannot start. Before the game starts,
copy design/specs/2026-12-31-land-on-peaks/whole_ship_test_patch.xml to the Patches folder of its Biomes mod, and delete it after. A game on another machine
reads its saves only at its start: make the copy of the save before that.
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "land on peaks proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_land_on_peaks_live.py --game <game> --make-from world/ASHKARR_KILN_SMALL_2026-12-31.rws
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS, HERE]

SETTINGS, FIELD = "RimMandrake.Biomes.RM_BiomesSettings", "landOnPeaks"
SAVE = "land_on_peaks_proof"
HOME = 17011                        # the tile of the player's settlement in the KILN_SMALL save
START = 14329                       # a free land tile, 5 tiles from the three tiles of PLACES
PLACES = (("contagion_impassable", 2033), ("contagion_mountainous", 19482), ("forge_mountainous", 19480))
IMPASSABLE = 5                      # Hilliness.Impassable
REFUSED = "impassable"              # in the game's own refusal (CannotLandImpassableMountains)
LOAD_S = 600                        # danger: a save that never loads holds the command. The longest measured load is 40 s.
FLY_S = 600                         # danger: a flight that never ends holds the command. The longest measured flight and new map take about 40 s.
STRIP = 50                          # rows of the map in one answer
BIG = 30                            # cells: the side of a square of open ground, beside the ship, that a clan can use


def near_save(src, dst, tile):
    """The same save with the player's settlement on another tile."""
    text = open(src, encoding="utf-8-sig").read()
    text, a = re.subn(r"<startingTile>%d,0<" % HOME, "<startingTile>%d,0<" % tile, text)
    text, b = re.subn(r"(<def>Settlement</def>\s*<tile>)%d,0<" % HOME, r"\g<1>%d,0<" % tile, text)
    if (a, b) != (1, 1):
        raise SystemExit("the save does not hold one start and one settlement on tile %d: %d, %d" % (HOME, a, b))
    with open(dst, "w", encoding="utf-8") as fh:
        fh.write(text)


def spread(ops):
    """{(x, z): name} of a batch answer 'Name:x,z,w,h;...'."""
    out = {}
    for op in ops.split(";"):
        name, _, at = op.rpartition(":")
        if at:
            x, z, w, h = (list(map(int, at.split(","))) + [1, 1])[:4]
            for i in range(w):
                for j in range(h):
                    out[x + i, z + j] = name
    return out


def squares(free, w, h, side):
    """How many side x side squares of free cells the map holds, and how many of them side by side."""
    best, corners = {}, []
    for z in range(h):
        for x in range(w):
            if (x, z) in free:
                best[x, z] = 1 + min(best.get((x - 1, z), 0), best.get((x, z - 1), 0), best.get((x - 1, z - 1), 0))
                if best[x, z] >= side:
                    corners.append((x, z))
    apart = []
    for x, z in corners:
        if all(abs(x - u) >= side or abs(z - v) >= side for u, v in apart):
            apart.append((x, z))
    return max(best.values(), default=0), len(apart)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--make-from", help="a save of our planet with a ship; its copy is written as %s.rws and loaded" % SAVE)
    a.add_argument("--start", type=int, default=START, help="the free land tile beside the peaks where the copy starts")
    a.add_argument("--only", choices=[n for n, _ in PLACES], help="one of: %s" % ", ".join(n for n, _ in PLACES))
    a.add_argument("--tile", type=int, help="with --only: another tile of the same kind")
    a.add_argument("--rules-only", action="store_true", help="read the console's rule and fly nowhere")
    a.add_argument("--no-switch", action="store_true", help="the game has the build before the switch: read its rule only")
    a.add_argument("--pictures", help="a folder: a picture of each landing goes there")
    a = a.parse_args()
    if a.tile and not a.only:
        raise SystemExit("--tile needs --only")
    import game as G
    G.use_game(a.game)
    import game_paths
    if a.make_from:
        near_save(a.make_from, os.path.join(str(game_paths.SAVES), SAVE + ".rws"), a.start)
    rows = []

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-20s %s" % (rows[-1], promise, said), flush=True)

    with G.Game() as g:
        def switch(on):
            if not a.no_switch:
                # restore-check: ok the try below ends in switch(before) on every path
                g.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=FIELD, value=str(on))

        def load():
            g.to_menu()
            g.call("rimworld/load_game", saveName=SAVE)
            end = time.time() + LOAD_S
            while True:
                try:
                    if g.call("rimworld/get_game_info")["status"] == "game_loaded" and g.call("jawa/gravship_status")["state"]["programState"] == "Playing":
                        break           # a busy machine says game_loaded while the map is still being set up
                except G.GameSays:      # between the menu and the game the bridge has no answer to give
                    pass
                if time.time() > end:
                    raise G.GameSays("the save did not load in %d s" % LOAD_S)
                time.sleep(1)   # wait-for: the save is loaded
            time.sleep(3)   # wait-for: the mods finish the work they put off to the first frames

        def planet_now():
            """Every tile of the running planet."""
            import planet
            n, rows_ = g.call("jawa/world_info_get")["tilesCount"], []
            for at in range(0, n, 2000):        # the most that one answer holds
                rows_ += g.call("jawa/world_state_get", range="%d-%d" % (at, min(n, at + 2000) - 1))["lines"]
            return [planet.Tile.parse(l) for l in rows_]

        def verdicts(tiles):
            return {t: g.call("jawa/gravship_launch_check", targetTile=t) for t in tiles}

        def stopped(said):
            return [t for t, r in said.items() if any(REFUSED in str(x).lower() for x in r["reasons"])]

        before = None if a.no_switch else g.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=FIELD)["value"]
        try:
            switch(False)       # at the main menu
            load()
            tiles = planet_now()
            print(json.dumps(g.call("jawa/gravship_status"), default=str)[:900])
            high = [t.id for t in tiles if t.hills == IMPASSABLE]
            off = verdicts(high)
            row("refused-when-off", "%d impassable tiles, %d refused for it: %s" % (len(high), len(stopped(off)), off[high[0]]["reasons"] if high else ""),
                len(high) > 0 and len(stopped(off)) == len(high))
            if a.no_switch:
                return rows
            g.to_menu()
            switch(True)
            load()
            on = verdicts(high)
            row("every-peak-is-open", "%d of %d refused for it; a peak in reach: %s" % (len(stopped(on)), len(high), {k: on[PLACES[0][1]].get(k) for k in ("wouldLaunch", "reasons", "distance", "maxDistance", "fuelCost", "fuelAboard")}),
                not stopped(on))
            row("the-peak-stays", "impassable tiles with the switch on: %d" % len(high), [t.id for t in planet_now() if t.hills == IMPASSABLE] == high)
            if a.rules_only:
                return rows
            for i, (name, tile) in enumerate(PLACES):
                if a.only in (None, name):
                    if i:
                        load()
                    fly(g, G, a, row, name, a.tile or tile)
        finally:
            g.to_menu()
            if before is not None:
                switch(before)
    return rows


def fly(g, G, a, row, name, tile):
    """One real flight from the start map to a tile, its landing, and what the new map is like."""
    ship = g.call("jawa/gravship_status")["engines"][0]
    print("%s: %s" % (name, {k: ship[k] for k in ("thingId", "fuel", "maxFuel", "rangeTiles", "cooldownTicksLeft", "missingComponents", "substructureCells")}))
    tank = g.call("jawa/inspect_string", defName="ChemfuelTank")["things"][0]
    g.call("jawa/thing_refuel", thingId=tank["id"], amount=250)
    crew = [g.call("jawa/spawn_pawn", kindDef="Colonist", x=186 + d, z=57, faction="player") for d in (-1, 0, 1)]
    print("crew of %d" % len(crew))
    g.call("rimworld/step_game_ticks", ticks=600)       # the tank, the thrusters and the engine read each other on a rare tick
    go = g.call("jawa/gravship_launch", targetTile=tile, dryRun=False, skipCutscene=True)
    print("launched %s: distance %s, fuel %s" % (go["launched"], go["distance"], go["fuelCost"]))
    end, t0 = time.time() + FLY_S, time.time()
    while True:
        st = g.call("jawa/gravship_status")
        print("  flight: %s" % {k: st[k] for k in ("cutsceneInProgress", "travelling", "landingConfirmationPending")}, flush=True)
        if st["landingConfirmationPending"]:
            break
        if time.time() > end:
            raise G.GameSays("no landing after %d s: %s" % (FLY_S, json.dumps(st)[:400]))
        try:
            g.call("rimworld/step_game_ticks", ticks=250)
        except G.GameSays:      # the ship leaves or arrives inside the step: the maps change under it. The status above decides
            time.sleep(1)       # wait-for: the maps finish changing, before the status is read again
    mark = st["landingMarker"]
    print("arrived after %.0f s: %s" % (time.time() - t0, mark))
    g.call("jawa/set_current_map", mapId=mark["mapId"])
    info = g.call("jawa/map_info")
    print(json.dumps(info, default=str)[:900])
    check = g.call("jawa/gravship_landing_check", x=mark["x"], z=mark["z"])["verdict"]
    print("the place that the map keeps: %s" % json.dumps(check)[:500])

    w, h = info["sizeX"], info["sizeZ"]
    strips = ["0,%d,%d,%d" % (z, w, min(STRIP, h - z)) for z in range(0, h, STRIP)]
    roof, ground = {}, {}
    for strip in strips:
        roof.update(spread(g.call("jawa/get_roof_batch", rects=strip)["ops"]))
        ground.update(spread(g.call("jawa/get_terrain_batch", rects=strip)["ops"]))
    print("read %d roof cells and %d ground cells of %d" % (len(roof), len(ground), w * h))
    kinds = {}
    for t in ground.values():
        kinds[t] = kinds.get(t, 0) + 1
    print("ground: %s" % sorted(kinds.items(), key=lambda k: -k[1])[:14])
    # the player's own tool, over the map: every 24 cells, as the ship stands
    west, east, south, north = mark["x"] - check["minX"], check["maxX"] - mark["x"], mark["z"] - check["minZ"], check["maxZ"] - mark["z"]
    tries, good, why = 0, [], {}
    for x in range(west + 11, w - east - 11, 24):
        for z in range(south + 11, h - north - 11, 24):
            v = g.call("jawa/gravship_landing_check", x=x, z=z, maxCells=1)["verdict"]
            tries += 1
            if v["accepted"]:
                good.append((x, z))
            else:
                for k, n in v["reasons"].items():
                    why[k] = why.get(k, 0) + n
    print("refused cells by reason over %d tries: %s" % (tries, why))
    # room beside the ship: open to the sky, no deep lava or deep water, and outside the box of the ship
    open_ = {(x, z) for (x, z), r in roof.items() if r == "None" and not ground[x, z].endswith("Deep")
             and not (check["minX"] <= x <= check["maxX"] and check["minZ"] <= z <= check["maxZ"])}
    side, big = squares(open_, w, h, BIG)
    row("the-map-has-room", "%s: the player's tool takes %d of %d other places; beside the ship %.0f %% of the map is open ground, the largest open square is %d cells, squares of %d side by side: %d"
        % (name, len(good), tries, 100.0 * len(open_) / (w * h), side, BIG, big), side >= BIG)
    land = g.call("jawa/gravship_land")
    g.call("rimworld/step_game_ticks", ticks=10)        # the game remembers its search for the engine for one tick, and the landing asked before the ship stood
    after = g.call("jawa/gravship_status")
    here = after["engines"][0] if after["engines"] else {}
    row("a-ship-lands", "%s: tile %d, hilliness %s, at %s; the player's tool: %s; the engine stands on tile %s" % (
        name, tile, info["tileInfo"]["hilliness"], land["landedAt"], "takes it" if land["playerWouldAccept"] else land["playerVerdict"], here.get("tile")),
        bool(land["playerWouldAccept"]) and here.get("tile") == tile and not after["landingConfirmationPending"])
    g.call("rimworld/step_game_ticks", ticks=2500)      # an hour of play: the map, its weather and its creatures do nothing that ends the visit
    alive = [c["name"] for c in g.call("jawa/colonists_every_map")["colonists"] if not c["dead"]]
    later = g.call("jawa/gravship_status")["engines"]
    row("a-ship-lands", "%s: after an hour of play %d people live, and the ship stands: %s" % (name, len(alive), {k: later[0][k] for k in ("tile", "substructureCells", "fuel")} if later else "no engine"),
        bool(alive) and bool(later) and later[0]["tile"] == tile and later[0]["substructureCells"] == ship["substructureCells"])
    print("weather: %s" % json.dumps(g.call("jawa/weather_get"), default=str)[:400])
    if a.pictures:
        os.makedirs(a.pictures, exist_ok=True)
        g.call("rimworld/jump_camera_to_cell", x=land["landedAt"]["x"], z=land["landedAt"]["z"])
        for zoom, word in ((60, "far"), (30, "near")):
            g.call("rimworld/set_camera_zoom", rootSize=zoom)
            time.sleep(2)       # wait-for: the camera comes to rest
            shot = g.call("jawa/take_screenshot", fileName="land_on_peaks_%s_%s" % (name, word))["filePath"]
            path = G.unix(shot)
            end = time.time() + G.SHOT_S
            while not (os.path.exists(path) and os.path.getsize(path)):
                if time.time() > end:
                    raise G.GameSays("no picture came: %s" % path)
                time.sleep(0.5)     # wait-for: the game writes the picture file
            time.sleep(1)       # wait-for: the picture is written to its end
            shutil.copy(path, os.path.join(a.pictures, os.path.basename(path)))


if __name__ == "__main__":
    try:
        said = main()
    except Exception as e:      # the game's own words: nothing more was measured. A fault of this script goes on up
        if type(e).__name__ != "GameSays":
            raise
        print("UNMEASURED the game: %s" % e)
        sys.exit(2)
    word = "FAIL" if "FAIL" in said else "UNMEASURED" if "UNMEASURED" in said or not said else "PASS"
    print("RESULT: %s (%d rows)" % (word, len(said)))
    sys.exit({"PASS": 0, "FAIL": 1, "UNMEASURED": 2}[word])
