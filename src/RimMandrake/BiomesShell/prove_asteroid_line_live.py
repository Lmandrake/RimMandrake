#!/usr/bin/env python3
"""Live proof of the line of asteroids. Page: design/specs/2026-12-30-asteroid-line/boundary.md.

  off-is-the-game           switched off, 1.5 days of play add the game's 20 asteroids anywhere, and an asteroid says nothing of a line.
  the-game-fills-the-line   switched on, the same 1.5 days add 20, each on a free place of the line or of a stray; no asteroid stands on another.
  light-of-its-place        the map of a line asteroid has one light at each hour of the day, with the sun on the horizon; a stray over the day side
                            has full light and the one over the night side none.
  quest-keeps-its-reach     the asteroid of a quest stands at most 3 orbit tiles from a colony, and on the ring for a colony under the ring.
  survives-a-save           Arrange fills each place once, a second Arrange changes nothing, and a save and a load bring back each asteroid.

It loads a disposable save of our planet again and again, and writes one new save (--as). No picture is needed: a headless game does. About 20 minutes.
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "asteroid line proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_asteroid_line_live.py --game <game> --save <name> --as <new name>
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no save, no line on this planet).
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS, HERE]
from selftest_asteroid_line import AT, REACH, WIDTH, angle, height  # noqa: E402

LINE, SETTINGS = "RimMandrake.Biomes.RM_AsteroidLine", "RimMandrake.Biomes.RM_BiomesSettings"
DAY, INTERVAL = 60000, 90000       # ticks; the game looks for missing asteroids each INTERVAL (WorldComponent_LocationGenerator)
STEP = 5000                        # ticks
LOAD_S = 600                       # danger: a save that never loads holds the command. The longest measured load is 40 s.
QUESTS = 24                        # a colony under the ring gets about half of them
NO_PLASTEEL = "MineablePlasteel,MineableComponentsIndustrial"


class Rocks(object):
    """The answer of RM_AsteroidLine.Info."""

    def __init__(self, text):
        head, *rows = [l for l in text.splitlines() if not l.startswith("moved ")]
        self.head = head.split(" line=")[0]
        said = dict(p.split("=", 1) for p in head.split() if "=" in p)
        self.line = [int(t) for t in said.get("line", "").split(",") if t]
        self.strays = [int(t) for t in said.get("strays", "").split(",") if t]
        self.places = set(self.line + self.strays)
        self.rows = [r.split(" | ") for r in rows]
        self.at = {r[1]: int(r[0].split()[0]) for r in self.rows}
        self.tiles = [int(r[0].split()[0]) for r in self.rows]
        self.text = {int(r[0].split()[0]): r[3] for r in self.rows}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--save", required=True)
    a.add_argument("--as", dest="new", required=True, help="the name of the save that the proof writes, with the asteroids in line")
    a = a.parse_args()
    if a.new == a.save:
        a.error("--as must not be the name of --save: the proof never writes over it")
    import game as G
    G.use_game(a.game)
    rows = []

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-24s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game() as g:
            def ask(method, *args):
                more = {"args": "|".join(args)} if args else {}
                return str(g.call("jawa/static_call", type=LINE, method=method, **more)["result"])

            def info():
                return Rocks(ask("Info"))

            def load(name, on=True):
                g.to_menu()
                switch(on)      # at the main menu: in a loaded game the bridge writes no setting of what may be the user's own world
                g.call("rimworld/load_game", saveName=name)
                end = time.time() + LOAD_S

                def loaded():
                    try:
                        return g.call("rimworld/get_game_info")["status"] == "game_loaded"
                    except G.GameSays:      # between the menu and the game the bridge has no answer to give
                        return False
                while not loaded():
                    if time.time() > end:
                        raise G.GameSays("the save %s did not load in %d s" % (name, LOAD_S))
                    time.sleep(2)   # wait-for: the save is loaded
                time.sleep(5)   # wait-for: the mods finish the work they put off to the first frames
                return info()

            before = g.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="asteroidLine")["value"]

            def switch(on):
                # restore-check: ok the try below ends in switch(before) on every path
                g.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="asteroidLine", value=str(on))

            def play(ticks):
                """Real play, in steps that one call of the bridge can end (it waits 60 s at most; a step takes about 15 s)."""
                for step in [STEP] * (ticks // STEP) + [ticks % STEP]:
                    if step:
                        g.call("jawa/safe_advance", ticks=step, budgetTicks=step, timeException=True, timeoutMs=55000,
                               stopOn="colony_loss")      # the colony of the copy may starve: nothing here is about it

            home = 0        # the map of the colony in the save

            def sky(tile):
                """The map of the asteroid on a tile: what the game's own sun does there over 24 hours."""
                m = g.call("jawa/world_tile_map_generate", tile=tile, layer="Orbit", suggestedMapParent="AsteroidBasic", _rimBridgeTimeoutMs=600000)
                visit(m)
                g.call("jawa/set_current_map", mapId=m["mapId"])
                time.sleep(1)   # wait-for: the game draws a frame of this map and sets its sky
                said = dict(light(tile), map=m, conditions=[c["def"] for c in g.call("jawa/weather_get")["conditions"]])
                g.call("jawa/set_current_map", mapId=home)
                return said

            def visit(m):
                """Somebody on that map: the game drops one with nobody on it, and the vacuum kills in about half a day."""
                g.call("jawa/set_current_map", mapId=m["mapId"])
                g.call("jawa/spawn_pawn", kindDef="Colonist", x=m["mapSize"]["x"] // 2, z=m["mapSize"]["z"] // 2, faction="player")
                g.call("jawa/set_current_map", mapId=home)

            def light(tile):
                return next(m for m in g.call("jawa/fixed_sun")["maps"] if m["tile"] == tile and m["mapBiome"] == "Orbit")

            try:
                old = load(a.save)
                if not old.line:
                    print("UNMEASURED: no line of asteroids on this planet: %s" % old.head)
                    return 2
                print("%s; %d places; %d asteroids in the save" % (old.head, len(old.places), len(old.rows)), flush=True)

                load(a.save, on=False)
                play(INTERVAL)
                now = info()
                new = [t for n, t in now.at.items() if n not in old.at]
                row("off-is-the-game", "%d asteroids came, %d of them on our %d places; texts of a line: %d"
                    % (len(new), sum(t in old.places for t in new), len(old.places), sum("line" in s for s in now.text.values())),
                    len(new) == 20 and sum(t in old.places for t in new) <= 5 and not any("line" in s for s in now.text.values()))

                load(a.save)
                rock = old.line[0]
                day = sky(rock)
                seen = []
                for _ in range(4):      # four hours of the day on the map of the first asteroid of the line, in real play
                    visit(day["map"])
                    play(DAY // 4)
                    seen.append(light(rock)["skyGlow"])
                play(INTERVAL - DAY)
                now = info()
                new = [t for n, t in now.at.items() if n not in old.at]
                print("asteroid map: %s" % {k: day[k] for k in ("tile", "lockedBy", "sunMoves", "sunHeight", "light", "glowMin", "glowMax", "skyGlow", "conditions")}, flush=True)
                row("light-of-its-place", "line tile %d: the sun gives %.3f to %.3f over 24 hours and stands at %.1f degrees; weather of the ground: %s"
                    % (rock, day["glowMin"], day["glowMax"], height(rock), day["conditions"] or "none"),
                    day["lockedBy"] == "planet_mod" and day["glowMin"] == day["glowMax"] and 0.55 <= day["glowMin"] <= 0.75 and not day["conditions"])
                # with an exception in the update of an earlier map the game never sets the sky of this one: it reads 0 (a save with a broken colony map does this)
                row("light-of-its-place", "line tile %d: the sky of the map at four hours is %s" % (rock, ["%.3f" % x for x in seen]),
                    None if max(seen) == 0 else max(abs(x - day["glowMin"]) for x in seen) < 0.01)
                on = [t for t in new if t in old.places]
                gaps = sorted(min(angle(AT[t], AT[u]) for u in on if u != t) for t in on) if len(set(on)) > 1 else []
                row("the-game-fills-the-line", "%d asteroids came, %d on places; the closest two stand %.0f degrees apart" % (len(new), len(on), gaps[0] if gaps else 0),
                    len(new) == 20 == len(on) and len(set(now.tiles)) == len(now.tiles) and all(now.at.get(n) == t for n, t in old.at.items()))
                row("the-game-fills-the-line", "text of the first: %s" % (now.text[on[0]] if on else "none"), bool(on) and all("line" in now.text[t] for t in on))

                load(a.save)
                for t in old.strays:
                    m = sky(t)
                    want = 1.0 if height(t) >= 30 else 0.0 if height(t) <= -12 else None
                    row("light-of-its-place", "stray %d, sun at %.0f degrees: the sun gives %.3f to %.3f, the sky is %.3f" % (t, height(t), m["glowMin"], m["glowMax"], m["skyGlow"]),
                        m["glowMin"] == m["glowMax"] and not m["conditions"] and (abs(m["glowMin"] - want) < 0.001 if want is not None else 0.6 < m["glowMin"] < 1.0))

                load(a.save)
                quest_rows(g, G, row)

                load(a.save)
                print(ask("Arrange", NO_PLASTEEL).splitlines()[0], flush=True)
                full = info()
                row("survives-a-save", "%d asteroids on %d places; the five of the save are all there: %s"
                    % (len(full.rows), len(old.places), set(old.at) <= set(full.at)), sorted(full.tiles) == sorted(old.places) and set(old.at) <= set(full.at))
                again = ask("Arrange", NO_PLASTEEL).splitlines()[0]
                row("survives-a-save", "Arrange once more: %s" % again, again == "moved 0, added 0")
                g.call("rimworld/save_game", saveName=a.new)
                back = load(a.new)
                row("survives-a-save", "%d asteroids after the load of %s, the same: %s" % (len(back.rows), a.new, sorted(back.rows) == sorted(full.rows)),
                    sorted(back.rows) == sorted(full.rows))
            finally:
                g.to_menu()
                switch(before)
    except G.GameSays as e:
        row("the game", str(e), None)
    word = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows else "PASS"
    print("RESULT: %s (%d rows)" % (word, len(rows)))
    return {"PASS": 0, "FAIL": 1, "UNMEASURED": 2}[word]


def quest_rows(g, G, row):
    """A second colony goes to a land tile under the ring; then the game's own quests of asteroids come."""
    import numpy as np
    import worldgeom
    n = g.call("jawa/world_info_get")["tilesCount"]
    V = np.asarray(worldgeom.Geometry(n).vec, float)      # x to longitude 0, where the sun stands
    orbit = np.array([[math.cos(math.radians(la)) * math.cos(math.radians(lo)), math.sin(math.radians(la)), math.cos(math.radians(la)) * math.sin(math.radians(lo))]
                      for la, lo in AT])
    taken = [o["tile"] for o in g.places() if o["layer"] == "Surface"]
    low = [int(i) for i in np.argsort(np.abs(V[:, 0])) if (V[taken] @ V[i]).max() < math.cos(math.radians(3))][:400]
    tiles = g.tiles(low)
    second = next((i for i in low if tiles[i].elev > 0 and tiles[i].hills == 1 and not tiles[i].landmark), None)
    if second is None:
        row("quest-keeps-its-reach", "no flat land tile under the ring for a second colony", None)
        return
    first = next(m["tile"] for m in g.call("jawa/fixed_sun")["maps"])
    made = g.call("jawa/world_tile_map_generate", tile=second, sizeX=100, sizeZ=100, _rimBridgeTimeoutMs=600000)
    g.call("jawa/set_current_map", mapId=made["mapId"])
    g.call("jawa/spawn_pawn", kindDef="Colonist", x=50, z=50, faction="player")
    was = g.places()
    before, full = {o["id"] for o in was}, {o["tile"] for o in was if o["layer"] == "Orbit"}
    for i in range(QUESTS):
        g.call("jawa/fire_quest", questDef=("OpportunitySite_Asteroid", "OpportunitySite_OrbitalItemStash")[i % 2], accept=True)
    new = [o for o in g.places() if o["id"] not in before and o["layer"] == "Orbit"]

    def far(o, home):       # in orbit tiles, as the game measures it
        return math.degrees(math.acos(min(1.0, float(orbit[o["tile"]] @ V[home])))) / WIDTH
    near_first = [o for o in new if far(o, first) < far(o, second)]
    near_second = [o for o in new if o not in near_first]
    most = max([min(far(o, first), far(o, second)) for o in new] or [99])
    row("quest-keeps-its-reach", "%d quests gave %d asteroids (%s), the farthest %.2f orbit tiles from its colony" % (QUESTS, len(new), ", ".join(sorted({o["def"] for o in new})), most),
        len(new) == QUESTS and most <= REACH + 0.05)
    ring = [o for o in near_second if abs(height(o["tile"])) <= WIDTH / 2]
    room = [t for t in range(len(AT)) if abs(height(t)) <= WIDTH / 2 and t not in full and 1 <= far({"tile": t}, second) <= REACH]
    row("quest-keeps-its-reach", "colony under the ring (surface tile %d): %d of its %d stand on the ring, which had %d free tiles in reach" % (second, len(ring), len(near_second), len(room)),
        None if not near_second or not room else len(ring) == min(len(near_second), len(room)))
    row("quest-keeps-its-reach", "colony of the save, %.0f degrees off the ring: its %d stand near it" % (90 - math.degrees(math.acos(V[first][0])), len(near_first)),
        all(far(o, first) <= REACH + 0.05 for o in near_first) if near_first else None)
    row("quest-keeps-its-reach", "no two asteroids on one tile", len({o["tile"] for o in g.places() if o["layer"] == "Orbit"}) == sum(o["layer"] == "Orbit" for o in g.places()))


if __name__ == "__main__":
    sys.exit(main())
