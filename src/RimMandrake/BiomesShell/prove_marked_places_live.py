#!/usr/bin/env python3
"""Live proof and pictures of the marked places. Page: design/specs/2026-12-30-marked-places/boundary.md.

  known-by-rule          on the planet of the plan, the places that the game knows on day one are those of the plan's own column `shown`.
  unknown-tells-nothing  each unknown place shows no name, no mark in the text of its tile, no mutator and no painted piece; each known one shows all.
  flight-finds           a real flight of a real ship finds each place within the flight distance of its way, and no other; one letter names them.
  caravan-finds          a caravan finds each place within the standing distance, and no other.
  left-full-stays-known  the clan makes a map at a place with goods and leaves them there: the place stays known.
  stripped-is-spent      the clan takes all goods and leaves: the place is spent, its text says so, its name stays, and its store does not come back.
  survives-a-save        a save and a load bring back each found and each spent place.
  show-all               the switch shows each place and loses no find.

It loads a copy of our planet, puts the marks and the names of the plan (called_out_tiles.csv) on it in memory, and writes one new save (--as).
The pictures need a game that draws: before the flight, after the flight, the letter, and after the strip. About 5 minutes.
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "marked places proof (about 10 min)" -- \\
        python3 src/RimMandrake/BiomesShell/prove_marked_places_live.py --game <game> --save <name> --as <new name> --pictures <folder>
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no save, a ship that cannot fly).
"""
import argparse
import csv
import json
import math
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
UTILS = os.path.join(RM, "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS, os.path.join(RM, "bridgetools"), os.path.join(RM, "EnvironmentalHazards"), HERE]

PLAN = os.path.join(os.path.dirname(os.path.dirname(RM)), "design", "specs", "2026-12-30-marks-and-landforms")
PLACES, STOCK, SETTINGS = ("RimMandrake.Biomes." + n for n in ("RM_KnownPlaces", "RM_PlaceStock", "RM_BiomesSettings"))
OWN = {"Uplink": "RM_Landmark_Uplink", "Junk field": "RM_Landmark_JunkField", "Rich lode": "RM_Landmark_RichLode", "Giant bones": "RM_Landmark_GiantBones",
       "Old harbor": "RM_Landmark_IslandHarbor"}       # where the plan names no landmark
HOP = (6.0, 9.5)          # tiles: the small ship of the proof reaches 10
LOAD_S = 600              # danger: a save that never loads holds the command. The longest measured load is 40 s.
FLIGHT_STEPS = 400        # danger: a ship that never arrives holds the command. A hop of 10 tiles takes 29 steps of 30 ticks.


def angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b)))))


def from_way(p, a, b):
    """The nearest that the way from a to b comes to p, in degrees."""
    import numpy as np
    n = np.cross(a, b)
    n = n / np.linalg.norm(n)
    q = p - (p @ n) * n
    q = q / np.linalg.norm(q)
    return angle(p, q) if angle(a, q) + angle(q, b) <= angle(a, b) + 1e-6 else min(angle(p, a), angle(p, b))


def came_back(shows):
    """The giving mutators of a vault that the tile still has, from the answer of `Shows`: its field `really` is the landmark, then the mutators."""
    really = shows.split(" | ")[-2].split()
    return sorted(set(",".join(really[2:]).split(",")) & {"AncientWarehouse", "Stockpile"})


def launch_goal(goals, check, no_target):
    """The first target that the ship would launch to; `no_target` is what the proof reads as UNMEASURED."""
    goal = next((t for t in goals[:40] if check(t).get("wouldLaunch")), None)
    if goal is None:
        raise no_target("no target that the ship would launch to")
    return goal


def switched_off_again(call, load, places, name):
    """Called in the game with every place shown: the places that are known after the switch is off again."""
    call("rimworld/save_game", saveName=name)      # the proof's own save: a find that the switch lost is not in it
    load(name)
    return places()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--save", required=True)
    a.add_argument("--as", dest="new", required=True, help="the name of the save that the proof writes")
    a.add_argument("--pictures", help="a folder for the five pictures; leave it out on a game that draws none")
    a = a.parse_args()
    if a.new == a.save:
        a.error("--as must not be the name of --save: the proof never writes over it")
    import numpy as np
    import game as G
    import prove_arrival_letter as Ship
    import worldgeom
    G.use_game(a.game)
    rows, folder = [], os.path.abspath(a.pictures) if a.pictures else None
    if folder:
        os.makedirs(os.path.join(folder, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-22s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=folder and os.path.join(folder, "dump")) as g:
            def ask(method, *args, type=PLACES):
                more = {"args": "|".join(map(str, args))} if args else {}
                return str(g.call("jawa/static_call", type=type, method=method, **more)["result"])

            def raw(tool, **params):
                """The answer as it is: the scripts of the ship read a refusal themselves."""
                g.pump.stdin.write(json.dumps({"tool": tool, "params": params}) + "\n")
                g.pump.stdin.flush()
                r = g._answer()
                return r.get("result") or r

            def said():
                return dict(re.findall(r"(\w+)=(\S+)", ask("Info").split(" | ")[0]))

            def places():
                return {int(r[0]): r for r in (l.split("\t") for l in ask("List").splitlines())}      # tile, state, why, kinds, title

            def ticks(n):
                """Advance in short steps: the save's old home map can make one tick slow, and a call has 60 seconds."""
                while n > 0:
                    step = min(n, 60)
                    g.call("jawa/safe_advance", ticks=step, budgetTicks=step, timeException=True, timeoutMs=50000,
                           stopOn="colony_loss")
                    n -= step

            def letters():
                return [l for l in g.call("rimworld/list_letters")["letters"] if l["letterDef"] == "RM_FoundPlacesLetter"]

            def picture(name):
                if folder:
                    g.picture(os.path.join(folder, name))

            def with_windows(name):
                """A picture with the window or the pane that stands open: Game.picture closes them first."""
                if not folder:
                    return
                time.sleep(1)   # wait-for: the window is drawn
                shot = G.unix(g.call("jawa/take_screenshot", fileName="marked_places_%d" % int(time.time()))["filePath"])
                end = time.time() + G.SHOT_S
                while not os.path.exists(shot) and time.time() < end:
                    time.sleep(0.5)     # wait-for: the picture lands
                time.sleep(1)   # wait-for: the picture is written whole
                shutil.move(shot, os.path.join(folder, name))

            before = {f: g.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=f)["value"]
                      for f in ("placesShowAll", "placesSigns", "placesFlightReach", "placesStandReach")}

            def switch(**fields):
                for f, v in fields.items():
                    # restore-check: ok the try below ends in switch(**before) on every path
                    g.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=f, value=str(v))

            def load(name, show_all=False):
                g.to_menu()
                switch(placesShowAll=show_all, placesSigns=True, placesFlightReach=5, placesStandReach=3)      # at the menu: in a loaded game the bridge writes no setting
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

            def stamp():
                """The marks of the plan and no other, in memory: what the last paint of the planet will do."""
                with open(os.path.join(PLAN, "table.csv"), encoding="utf-8") as fh:
                    marks = {(r["type"], r["kind"]) for r in csv.DictReader(fh) if r["class"] == "CALLED OUT"}
                plan = {}
                with open(os.path.join(PLAN, "called_out_tiles.csv"), encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        plan.setdefault(int(r["tile"]), []).append(r)
                tiles = g.tiles(sorted(set(places()) | set(plan)))
                for i, t in tiles.items():
                    t.mutators = [m for m in t.mutators if ("mutator", m) not in marks]
                    if i in plan or t.landmark and ("landmark", t.landmark[0]) in marks:
                        t.landmark = None
                    for r in plan.get(i, []):
                        t.mutators += [m for m in r["mutators"].split(";") if m not in t.mutators]
                        if t.landmark is None or r["landmark"]:
                            t.landmark = (r["landmark"] or OWN[r["idea"]], r["name"], False)
                g.call("jawa/world_state_put", lines="\n".join(t.line() for t in tiles.values()))      # no file: a game may run on another machine
                ask("Refresh")
                return plan

            def far(p, q):
                return angle(V[p], V[q]) / wide

            def found_now(was):
                now = places()
                return now, {t for t in now if now[t][1] != was[t][1]}

            def make(tile):
                m = g.call("jawa/world_tile_map_generate", tile=tile, sizeX=250, sizeZ=250, _rimBridgeTimeoutMs=600000)
                g.call("jawa/set_current_map", mapId=m["mapId"])
                for k in range(3):
                    g.call("jawa/spawn_pawn", kindDef="Colonist", x=120 + k, z=120, faction="player")
                return m["mapId"]

            def leave(map_id):
                """The same call by which the game ends a map that the clan has left."""
                g.call("jawa/set_current_map", mapId=map_id)
                g.call("jawa/map_drop", notifyPlayer=False)

            try:
                load(a.save)
                plan = stamp()
                info, day_one = said(), places()
                wide = float(info["tileWidth"])
                n = g.call("jawa/world_info_get")["tilesCount"]
                V = np.asarray(worldgeom.Geometry(n).vec, float)
                print(ask("Info"), flush=True)

                # ---- the rules, against the file of the plan, which its own program wrote
                want = {t: "Known" if any(r["shown"] != "found" for r in rs) else "Unknown" for t, rs in plan.items()}
                odd = {t for t in set(want) | set(day_one) if want.get(t) != day_one.get(t, [0, 0])[1]}
                row("known-by-rule", "%d places, %s known on day one; %d differ from the plan %s" % (len(day_one), info["known"], len(odd), sorted(odd)[:5]), not odd)
                names = {t for t in day_one if plan.get(t) and plan[t][0]["name"] not in day_one[t][4]}
                row("known-by-rule", "%d places without the name of the plan" % len(names), not names)

                tells, silent = [], []
                for t, r in day_one.items():
                    name, mutators, pane, really, drawn = [x.strip() for x in ask("Shows", t).split(" | ")]
                    marks = {m for q in plan.get(t, []) for m in q["mutators"].split(";")} - {"Bay"}      # a bay is a shape of the coast, not a mark
                    shows = [name != "none", bool(marks & set(mutators.split(","))), "Marked place" in pane or plan[t][0]["name"] in pane, drawn == "drawn=True"]
                    if r[1] == "Unknown" and any(shows):
                        tells.append((t, shows))
                    if r[1] == "Known" and not all(shows):
                        silent.append((t, shows))
                row("unknown-tells-nothing", "%s unknown places, %d of them tell something %s" % (info["unknown"], len(tells), tells[:3]), not tells)
                row("unknown-tells-nothing", "%s known places, %d of them do not tell all %s" % (info["known"], len(silent), silent[:3]), not silent)

                # ---- a colony with a small ship, and a flight
                first_home = next(m["tile"] for m in g.call("jawa/fixed_sun")["maps"])
                full = {o["tile"] for o in g.places() if o["layer"] == "Surface"}
                near = [int(i) for i in np.argsort(-(V @ V[first_home]))[:1200]]
                tiles = g.tiles(near)
                free = [i for i in near if i not in full and i not in day_one and tiles[i].elev > 0 and tiles[i].hills in (1, 2)]
                unknown = [t for t in day_one if day_one[t][1] == "Unknown"]
                home = next(i for i in free if tiles[i].hills == 1 and far(i, first_home) > 2.5 and not tiles[i].roads)
                make(home)
                g.call("rimworld/jump_camera_to_cell", x=125, z=125)
                Ship.build_ship(raw)
                Ship.ready_to_fly(raw)
                base = places()
                unknown = [t for t in unknown if base[t][1] == "Unknown"]      # the clan stands here too

                def way(t):
                    d = {u: from_way(V[u], V[home], V[t]) / wide for u in unknown}
                    return {u for u in d if d[u] <= 5}, {u for u in d if 5 < d[u] <= 7}
                goals = sorted((t for t in free if HOP[0] <= far(t, home) <= HOP[1] and all(abs(from_way(V[u], V[home], V[t]) / wide - 5) > 0.05 for u in unknown)),
                               key=lambda t: (len(way(t)[0]), len(way(t)[1])), reverse=True)
                goal = launch_goal(goals, lambda t: raw("jawa/gravship_launch_check", targetTile=t), G.GameSays)
                hit, close = way(goal)
                g.look(home, 230, select=False)
                picture("1_before_the_flight.png")
                told = len(letters())
                flew = raw("jawa/gravship_launch", targetTile=goal, dryRun=False, skipCutscene=True)
                if not flew.get("launched"):
                    raise G.GameSays("the ship did not leave: %s" % str(flew)[:300])
                counts = []
                for _ in range(FLIGHT_STEPS):
                    raw("rimworld/step_game_ticks", ticks=30)
                    s = said()
                    counts.append((int(s["found"]), len(letters()) - told))
                    if raw("jawa/gravship_status").get("landingConfirmationPending"):
                        break
                raw("jawa/gravship_land")
                ticks(300)
                now, came = found_now(base)
                row("flight-finds", "a hop of %.1f tiles: found %s; the way passes %s; %d more within 7 tiles stay unknown" % (far(goal, home), sorted(came), sorted(hit), len(close)),
                    came == hit and len(hit) > 0 if hit else None)
                row("flight-finds", "found while in the air: %s, letters then: %d" % (sorted({c[0] for c in counts}), counts[-1][1]), len({c[0] for c in counts}) > 1 and counts[-1][1] == 0)
                new = letters()[told:]
                titles = [now[t][4] for t in hit]
                choices = [c["text"] for c in new[0]["choices"]] if new else []
                row("flight-finds", "%d letter: %s; choices %s" % (len(new), new[0]["label"] if new else "", choices), len(new) == 1 and all(t in new[0]["text"] for t in titles) and len(choices) == len(hit) + 1)
                g.look(home, 230, select=False)
                picture("2_after_the_flight.png")
                if new:
                    g.call("rimworld/open_letter", letterId=new[0]["id"])
                    with_windows("3_the_letter.png")
                    g.call("jawa/window_list_close", action="close", typeName="Dialog_NodeTree")

                # ---- a caravan
                at_home = int(raw("jawa/gravship_status")["engines"][0]["tile"])
                g.call("jawa/set_current_map", mapId=raw("jawa/gravship_status")["engines"][0]["mapId"])
                unknown = [t for t in now if now[t][1] == "Unknown"]
                start = next(i for i in free if far(i, at_home) > 4 and sum(far(i, u) <= 2.9 for u in unknown) >= 1 and not any(2.9 < far(i, u) < 3.1 for u in unknown))
                hit = {u for u in unknown if far(start, u) <= 3}
                walker = g.call("rimworld/list_colonists", currentMapOnly=True)["colonists"][0]
                g.call("jawa/caravan_create", pawns=str(walker.get("pawnId") or walker.get("id") or walker["name"]), startTile=start)
                ticks(600)
                after, came = found_now(now)
                row("caravan-finds", "a caravan at %.1f tiles from the nearest finds %s, the standing distance holds %s" % (min(far(start, u) for u in hit), sorted(came), sorted(hit)), came == hit)

                # ---- a place that is left full, and one that is stripped
                vaults = [t for t in after if after[t][1] == "Unknown" and "RM_Mark_OldVault" == after[t][3] and any("AncientWarehouse" in r["mutators"] for r in plan[t])]
                vaults.sort(key=lambda t: far(t, at_home))
                left, bare = vaults[:2]
                m = make(left)
                ticks(300)
                stock = ask("Stock", type=STOCK).split("\n")[0]
                leave(m)
                state = places()[left]
                row("left-full-stays-known", "%s: %s; then %s" % (state[4], stock.split(" | ")[1], state[1]), stock.startswith("spent=False") and state[1] == "Known")
                m = make(bare)
                ticks(300)
                full_stock = ask("Stock", type=STOCK).split("\n")[0]
                size = g.call("jawa/map_info")
                everything = "0,0,%d,%d" % (size["sizeX"], size["sizeZ"])
                g.call("jawa/destroy_batch", rects=everything, categories="Item,Building")      # the buildings too: a sealed crate holds goods
                stock = ask("Stock", type=STOCK).split("\n")[0]
                leave(m)
                state, shows = places()[bare], ask("Shows", bare)
                row("stripped-is-spent", "%s: %s, then %s; then %s" % (state[4], full_stock.split(" | ")[1], stock.split(" | ")[1], state[1]),
                    full_stock.startswith("spent=False") and stock.startswith("spent=True") and state[1] == "Spent")
                row("stripped-is-spent", shows, "stripped it bare" in shows.split(" | ")[2].split(" / ")[1] and plan[bare][0]["name"] in shows and not came_back(shows) and "drawn=True" in shows)
                for o in g.places():        # the camp of the proof stands on the place; the game takes a camp away with its map
                    if o["layer"] == "Surface" and o["tile"] == bare:
                        g.call("jawa/world_objects_remove", ids=str(o["id"]))
                g.look(bare, 170, select=True)
                with_windows("4_after_the_strip.png")

                # ---- the save, and the switch
                keep = places()
                g.call("rimworld/save_game", saveName=a.new)
                load(a.new)
                back = places()
                row("survives-a-save", "%d places after the load; %s" % (len(back), {s: sum(r[1] == s for r in back.values()) for s in ("Unknown", "Known", "Spent")}), back == keep)
                load(a.new, show_all=True)
                s, back = said(), places()
                row("show-all", "unknown %s, spent %s" % (s["unknown"], s["spent"]), s["unknown"] == "0" and all(r[1] == "Spent" if keep[t][1] == "Spent" else r[1] == "Known" for t, r in back.items()))
                g.look(home, 480, select=False)
                picture("5_every_place_shown.png")
                row("show-all", "a save with every place shown, switched off again: the same places are unknown", switched_off_again(g.call, load, places, a.new) == keep)
            finally:
                g.to_menu()
                switch(**before)
    except (G.GameSays, Ship.Unmeasured) as e:
        row("the game", str(e), None)
    word = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows else "PASS"
    print("RESULT: %s (%d rows)" % (word, len(rows)))
    return {"PASS": 0, "FAIL": 1, "UNMEASURED": 2}[word]


if __name__ == "__main__":
    sys.exit(main())
