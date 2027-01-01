#!/usr/bin/env python3
"""prove_painted_planet_live.py --game NAME --planet <the game's Mods/PaintedPlanet/Planet/planet.txt> [--reload]: does the debug colony that runs in this
game stand on the painted planet? It reads every tile, land, town and asteroid of the running game and compares each with the planet of the mod.
--reload: it also saves the game, loads that save and compares again. The caller holds the game; the save it makes is PaintedPlanetProof.
--busy set, a restart of the game, --busy check: a newer planet must leave the towns that the player or a quest has something at. `set` (in a debug
colony) opens the map of two towns, takes a trade request, saves PaintedPlanetBusy and writes into --planet a newer planet that drops one of the two,
renames the other and holds no other town. `check` (in the restarted game) loads the save, reads what stayed and puts the planet file back.
Exit: 0 the same, 1 a difference (each kind with its first tiles), 3 the game did not answer."""
import argparse
import collections
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "Utils", "maptable"), os.path.join(HERE, "..", "Utils")]
import game as G  # noqa: E402
import planet as P  # noqa: E402

# danger: a load that never ends holds the command. A load of a walk save takes under 60 s.
LOAD_S = 900
# a save keeps the temperature in tenths and the swamp and the pollution in steps: after a load they differ by less than this
ROUNDED = {4: 0.06, 6: 0.003, 7: 0.0001}


def read(path):
    rows = collections.defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for line in f:
            kind, _, rest = line.rstrip("\n").partition("|")
            rows[kind].append(rest)
    return rows


def parts(tiles):
    """The lands as sets of tiles: the game gives each land a number of its own."""
    lands = collections.defaultdict(set)
    for t in tiles:
        lands[t.region].add(t.id)
    return lands


def compare(g, want):
    """-> ([difference], {what: count})"""
    n = g.call("jawa/world_info_get")["tilesCount"]
    if n != len(want["tile"]):
        return ["the planet has %d tiles, Ash'karr has %d" % (n, len(want["tile"]))], {}
    places = g.places()
    own = {p["tile"] for p in places if p.get("layer") != "Orbit" and "Player" in str(p.get("faction"))}
    have = {}
    for a in range(0, n, 2000):
        for line in g.call("jawa/world_state_get", range="%d-%d" % (a, min(n, a + 2000) - 1))["lines"]:
            t = P.Tile.parse(line)
            have[t.id] = t
    wanted = [P.Tile.parse(x) for x in want["tile"]]
    bad = collections.defaultdict(list)
    for w in wanted:
        if w.id in own:
            continue
        a, b = w.line().split("|")[:-1], have[w.id].line().split("|")[:-1]
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y and not (i in ROUNDED and abs(float(x) - float(y)) <= ROUNDED[i]):
                bad["field %d" % i].append("%d: %s, in the game %s" % (w.id, x, y))
    if {frozenset(s - own) for s in parts(wanted).values()} != {frozenset(s - own) for s in parts(have.values()).values()}:
        bad["lands"].append("the lands hold other tiles")
    towns = {int(x.split("|")[0]) for x in want["town"]}
    there = {p["tile"] for p in places if p.get("def") == "Settlement" and p.get("layer") == "Surface" and p["tile"] not in own}
    for what, odd in (("missing", towns - own - there), ("not on Ash'karr", there - towns)):
        bad["towns"] += ["%s: %d" % (what, t) for t in sorted(odd)]
    stations = [p["name"] for p in places if "ettlement" in str(p.get("def")) and p.get("layer") == "Orbit"]
    if stations:
        bad["stations in orbit, which Ash'karr has not"] += stations
    rock_rows = [(int(f[0]), urllib.parse.unquote(f[1])) for f in (x.split("|") for x in want["rock"])]
    rock_defs = sorted({d for _, d in rock_rows})
    loaded = ({d["defName"] for d in g.call("jawa/get_defs", defs=";".join("WorldObjectDef/" + d for d in rock_defs), fields="defName", limit=max(len(rock_defs), 1))["defs"] if d.get("found")}
              if rock_defs else set())
    rocks = {(t, d) for t, d in rock_rows if d in loaded}
    own_orbit = {p["tile"] for p in places if p.get("layer") == "Orbit" and "Player" in str(p.get("faction"))}
    in_orbit = {(p["tile"], p.get("def")) for p in places if p.get("layer") == "Orbit" and p["tile"] not in own_orbit and "ettlement" not in str(p.get("def"))}
    if rock_rows and not rocks:
        bad["asteroids"].append("none of the planet's asteroid defs are loaded in the game")
    for what, odd in (("missing", {(t, d) for t, d in rocks if t not in own_orbit} - in_orbit), ("not on Ash'karr", in_orbit - rocks)):
        bad["asteroids"] += ["%s: %d (%s)" % (what, t, d) for t, d in sorted(odd)]
    names = sorted(urllib.parse.unquote(x.split("|")[2]) for x in want["region"])
    if sorted(r["name"] for r in g.regions()) != names:
        bad["names of the lands"].append("the game has %d, Ash'karr %d" % (len(g.regions()), len(names)))
    counts = {"tiles": n, "the player's own tiles": len(own), "towns": len(towns & there), "lands": len(g.regions()), "asteroids": len(rocks & in_orbit)}
    return ["%s: %d, the first: %s" % (k, len(v), v[:3]) for k, v in sorted(bad.items()) if v], counts


BUSY_SAVE, WARMER = "PaintedPlanetBusy", 7.0


def towns_of(g):
    """{tile: row} of the towns on the ground that are not the player's."""
    return {p["tile"]: p for p in g.places() if p.get("def") == "Settlement" and p.get("layer") == "Surface" and "Player" not in str(p.get("faction"))}


def has_map(g, tile):
    return g.call("jawa/world_tile_map_generate", tile=tile, dryRun=True)["wasAlreadyGenerated"]


def warmth(g, ids):
    return {i: float(t.line().split("|")[4]) for i, t in g.tiles(ids).items()}


def newer(lines, towns, renamed):
    """The planet without its towns but `renamed`, which has another name there; each tile of a town is warmer; another key."""
    out = []
    for line in lines:
        f = line.split("|")
        if f[0] == "key":
            f[1] += "-newer"
        elif f[0] == "tile" and int(f[1]) in towns:
            f[5] = "%.1f" % (float(f[5]) + WARMER)
        elif f[0] == "town":
            if int(f[1]) != renamed:
                continue
            f[3] = "Renamed%20by%20the%20newer%20planet"
        out.append("|".join(f))
    return out


def busy_set(g, planet, record):
    g.call("jawa/set_game_speed", speed="Paused")       # a town's map with nobody of the player on it leaves at a tick
    towns = towns_of(g)
    dropped, renamed = sorted(towns)[:2]
    for tile in (dropped, renamed):
        g.call("jawa/world_tile_map_generate", tile=tile, _rimBridgeTimeoutMs=600000)
    g.call("jawa/fire_quest", questDef="TradeRequest", accept=True)
    towns = towns_of(g)
    before = {"dropped": dropped, "renamed": renamed, "towns": {str(t): [p["name"], p["faction"]] for t, p in towns.items()},
              "warmth": {str(t): v for t, v in warmth(g, list(towns)).items()}}
    g.call("rimworld/save_game", saveName=BUSY_SAVE)
    with open(planet, encoding="utf-8") as f:
        text = f.read()
    before["planet"] = text
    with open(record, "w", encoding="utf-8") as f:
        json.dump(before, f)
    with open(planet, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(newer(text.split("\n"), set(towns), renamed)))
    print("set: %d towns, the maps of tiles %d and %d, a trade request; restart the game, then --busy check" % (len(towns), dropped, renamed))
    return 0


def busy_check(g, planet, record):
    with open(record, encoding="utf-8") as f:
        before = json.load(f)
    try:
        g.call("rimworld/load_game_ready", saveName=BUSY_SAVE, timeoutMs=LOAD_S * 1000)
        g.call("jawa/set_game_speed", speed="Paused")
        towns, was = towns_of(g), {int(t): v for t, v in before["towns"].items()}
        warm = warmth(g, list(was))
        as_before = lambda t: abs(warm[t] - before["warmth"][str(t)]) <= ROUNDED[4]
        bad = []
        for what, tile in (("the town with a map that the newer planet drops", before["dropped"]), ("the town with a map that the newer planet renames", before["renamed"])):
            if tile not in towns:
                bad.append("%s is gone (tile %d)" % (what, tile))
                continue
            if [towns[tile]["name"], towns[tile]["faction"]] != was[tile]:
                bad.append("%s is now %s of %s, was %s" % (what, towns[tile]["name"], towns[tile]["faction"], was[tile]))
            if not has_map(g, tile):
                bad.append("%s has lost its map" % what)
            if not as_before(tile):
                bad.append("%s has another tile under it" % what)
        asked = set(towns) - {before["dropped"], before["renamed"]}
        if len(asked) != 1:
            bad.append("one town must stay for the trade request, %d stay beside the two with a map: %s" % (len(asked), sorted(asked)[:5]))
        for tile in asked:
            if [towns[tile]["name"], towns[tile]["faction"]] != was.get(tile) or not as_before(tile):
                bad.append("the town of the trade request changed, or its tile (tile %d)" % tile)
        gone = set(was) - set(towns)
        if not gone or any(abs(warm[t] - before["warmth"][str(t)] - WARMER) > ROUNDED[4] for t in gone - {before["dropped"], before["renamed"]}):
            bad.append("the newer planet is not on the tiles of the %d towns that went" % len(gone))
        print("a newer planet: %s; %d towns before, %d after" % ("THE BUSY TOWNS STAY" if not bad else "NOT KEPT", len(was), len(towns)))
        for d in bad:
            print("  " + d)
        return 1 if bad else 0
    finally:
        with open(planet, "w", encoding="utf-8", newline="\n") as f:
            f.write(before["planet"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True)
    ap.add_argument("--planet", required=True)
    ap.add_argument("--reload", action="store_true")
    ap.add_argument("--busy", choices=("set", "check"))
    a = ap.parse_args()
    want = read(a.planet)
    G.use_game(a.game)
    bad = 0
    try:
        with G.Game() as g:
            if a.busy:
                return {"set": busy_set, "check": busy_check}[a.busy](g, a.planet, os.path.join(G.store("rimmandrake", "painted_busy"), a.game + ".json"))
            for step in ["as it was made"] + (["saved and loaded"] if a.reload else []):
                if step != "as it was made":
                    g.call("rimworld/save_game", saveName="PaintedPlanetProof")
                    g.call("rimworld/load_game_ready", saveName="PaintedPlanetProof", timeoutMs=LOAD_S * 1000)
                diffs, counts = compare(g, want)
                print("%s: %s; %s" % (step, "THE PAINTED PLANET" if not diffs else "NOT THE SAME", ", ".join("%s %s" % kv for kv in counts.items())))
                for d in diffs:
                    print("  " + d)
                bad += bool(diffs)
    except G.GameSays as e:
        print("the game did not answer: %s" % e, file=sys.stderr)
        return 3
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
