#!/usr/bin/env python3
"""Live proof of the buttons of a walk station (JawaBenchStationButtons.cs, JawaBenchStationReset.cs), on a scene of its own.

  wrong-name-refused     a button whose debug action no loaded mod has is reported when the sign is placed; the sign stands.
  press-starts-it        one button kills the person (who carries the gold of the scene away), sets the wood on fire, destroys the steel, turns the weather (an entry of a menu) and
                         turns a setting, each at its own place with the real mouse elsewhere.
  reset-puts-it-back     after some seconds of fire the reset button: the same things, the same person alive, no fire, the floor, the
                         weather and the setting as they were.
  a-load-keeps-them      a save and a load: the same buttons on both maps, and both work.
  buttons-of-two-maps    a station on a second map: its own button and reset work there, and change nothing on the first map.
  a-click-presses        a mouse click on the sign shows the commands; a click on the first one starts it, on the second one puts it back.
                         Needs a game that draws (--no-clicks: left out and said to be UNMEASURED).

The caller holds the game. --save: a COPY of any save with a map; the proof writes one save of its own beside it (ProveButtons).
    python3 src/RimMandrake/bridgetools/prove_station_buttons.py --game Steve3 --save <copy> --at 120,120 [--pictures <folder>] [--no-clicks]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, os.path.join(UTILS, "maptable"), UTILS]
import prove_station_posts as P  # noqa: E402  the click that the game hears
TAG, OWN, HALF, SETTING = "provebuttons", "ProveButtons", 6, "unlimitedPower"
START, RESET = "Start the fire", "Reset this station"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--save", required=True)
    a.add_argument("--at", default="100,100", help="the middle of the scene (13 x 13 cells of dry open ground)")
    a.add_argument("--seconds", type=float, default=4, help="how long the fire burns before the reset, at speed 3")
    a.add_argument("--pictures", help="a folder: three pictures of the clicks")
    a.add_argument("--no-clicks", action="store_true", help="the game draws no picture, so nobody can click in it")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    rows = []

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-22s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=a.pictures or UTILS) as g:
            def label(action, **k):
                return g.call("jawa/review_label", action=action, **k)

            def answer(**k):
                """The tool's own answer, a refusal too (Game.call raises on one and keeps only its message)."""
                g.pump.stdin.write(json.dumps({"tool": "jawa/review_label", "params": k}) + "\n")
                g.pump.stdin.flush()
                r = g._answer()
                if not r["ok"]:
                    raise G.GameSays("jawa/review_label: %s" % r["error"])
                return r["result"]

            def load(name):
                g.call("rimworld/load_game_ready", saveName=name, timeoutMs=300000, ignoreModCompatibility=True)
                g.call("rimworld/pause_game", pause=True)       # at once: a plant that grows after the signs were read is new to the reset
                time.sleep(3)   # wait-for: the first frame reads the signs of the save
                if a.no_clicks and name == OWN:     # the first drawn frame reads the signs, and this game draws none
                    label("load_sidecar", saveName=OWN)

            def view(m):
                g.call("jawa/set_current_map", mapId=m)

            def scene(x, z):
                """What stands in the station's ground, and the weather and the setting."""
                rect = "%d,%d,%d,%d" % (x - HALF, z - HALF, 2 * HALF + 1, 2 * HALF + 1)
                things = g.call("jawa/list_things", rect=rect, limit=2000)
                if things.get("truncated"):
                    raise G.GameSays("more things in the scene than one answer holds")
                inside = [p for p in g.call("jawa/list_pawns")["pawns"] if abs(p["x"] - x) <= HALF and abs(p["z"] - z) <= HALF]
                return {"things": sorted([t["id"], t["def"], t["x"], t["z"], t.get("stackCount"), t.get("hitPoints")] for t in things["things"]),
                        "people": sorted([p["id"], p["x"], p["z"], p["dead"], p["downed"]] for p in inside),
                        "wounds, clothes, pack": [sorted(t["values"].items()) for t in g.call("jawa/thing_read", thingIds=",".join(p["id"] for p in inside),
                            members="health.hediffSet.hediffs.Count,apparel.WornApparelCount,inventory.innerContainer.Count")["rows"]] if inside else [],
                        "floor": g.call("jawa/get_terrain_batch", rects=rect)["ops"],
                        "weather": g.call("jawa/weather_get")["weather"]["current"],
                        "setting": [f["value"] for f in g.call("jawa/debug_settings")["fields"] if f["name"] == SETTING]}

            def other(was, now):
                return "; ".join("%s: %s" % (k, [v for v in now[k] if v not in was[k]][:3] + ["gone"] + [v for v in was[k] if v not in now[k]][:3]
                                             if isinstance(was[k], list) else "%s, was %s" % (now[k][:80], was[k][:80])) for k in was if was[k] != now[k]) or "nothing"

            def burn():
                g.call("rimworld/set_time_speed", speed="Superfast")
                time.sleep(a.seconds)   # wait-for: the fire burns and spreads
                g.call("rimworld/pause_game", pause=True)

            def hold(who):
                """Nobody walks off while the other map is tested; drafted afresh, because the game lets an idle one go after some hours."""
                for on in (False, True):
                    g.call("jawa/set_draft", pawnId=who, drafted=on)

            def build(x, z):
                """The scene -> the sign line with its two buttons."""
                g.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % (x - HALF, z - HALF, 2 * HALF + 1, 2 * HALF + 1), categories="All")
                g.call("jawa/spawn_batch", ops="WoodLog:%d,%d,60;WoodLog:%d,%d,60;Steel:%d,%d,40;Gold:%d,%d,30" % (x - 2, z, x - 1, z, x + 3, z, x + 3, z + 2))
                g.call("jawa/spawn_batch", ops=";".join("Wall:%d,%d" % (x + i, z - 4) for i in range(-3, 4)), stuff="WoodLog")
                g.call("jawa/spawn_pawn", kindDef="Colonist", x=x, z=z + 3, faction="player")
                who = [p for p in g.call("jawa/list_pawns")["pawns"] if abs(p["x"] - x) <= HALF and abs(p["z"] - z) <= HALF]
                if not who:
                    raise G.GameSays("no person stands in the scene at %d,%d" % (x, z))
                hold(who[0]["id"])
                steps = ["setting:Verse.DebugSettings.%s=True" % SETTING, "action:General/Kill@%d,%d" % (who[0]["x"], who[0]["z"]),
                         "action:General/Attach Fire@%d,%d" % (x - 2, z), "action:General/Destroy@%d,%d" % (x + 3, z),
                         "action:General/Change weather.../Rain"]
                return "%s~%s;%s~reset:%d,%d,%d,%d" % (START, "~".join(steps), RESET, x - HALF, z - HALF, x + HALF, z + HALF)

            def started(was, now):
                """What the first button was to change and did not."""
                fires = [t for t in now["things"] if t[1] == "Fire"]
                return [w for w, ok in (("the fire", fires), ("the dead", any(t[1].startswith("Corpse") for t in now["things"])),
                                        ("the steel", not any(t[1] == "Steel" for t in now["things"])), ("the weather", now["weather"] == "Rain"),
                                        ("the setting", now["setting"] == [True])) if not ok]

            def round_of(station, x, z, press=None):
                press = press or (lambda s, b: label("press", station=s, button=b))
                was = scene(x, z)
                if was["people"]:       # somebody takes the gold away before it starts
                    g.call("jawa/inventory_transfer", pawn=was["people"][0][0], mode="add", thing=[t[0] for t in was["things"] if t[1] == "Gold"][0])
                press(station, START)
                now = scene(x, z)
                less = started(was, now)
                burn()
                burnt = other(was, scene(x, z))
                said = press(station, RESET) or {}
                back = scene(x, z)
                for p in back["people"]:
                    hold(p[0])
                return less, burnt, other(was, back), said.get("notBack")

            x, z = (int(v) for v in a.at.split(","))
            load(a.save)
            one = g.call("jawa/map_info")["mapId"]
            bad = answer(action="add", tag=TAG, ops="%d|%d|S7: wrong||||||Go~action:General/Sing a song" % (x, z + 9))
            stands = [l["text"] for l in label("list")["labels"] if l["tag"] == TAG]
            row("wrong-name-refused", "%s; the sign stands: %s" % (bad["buttonsRefused"], stands), len(bad["buttonsRefused"]) == 1 and stands == ["S7: wrong"])
            label("clear", tag=TAG)

            # the walk's own signs would share the numbers
            label("clear")
            field = build(x, z)
            put = answer(action="add", tag=TAG, ops="%d|%d|>> S1 (question 1): A fire|Click this sign.|||||%s" % (x, z + 9, field))
            if put["buttonsRefused"] or put["refused"]:
                raise G.GameSays("the sign was not placed: %s" % (put["buttonsRefused"] or put["refused"]))
            less, burnt, left, gaps = round_of("S1", x, z)
            row("press-starts-it", "not started: %s; after %s s the scene had changed: %s" % (less or "nothing", a.seconds, burnt[:300]), not less)
            row("reset-puts-it-back", "different from the start: %s; the button said it could not bring back: %s" % (left[:500], gaps), left == "nothing" and not gaps)

            tile = g.call("jawa/map_info")["tile"]
            made = None
            for t in range(tile + 1, tile + 9):         # a tile beside it: one of them is land
                try:
                    made = g.call("jawa/world_tile_map_generate", tile=t, sizeX=100, sizeZ=100)
                    break
                except G.GameSays as e:
                    print("           no map on tile %d: %s" % (t, str(e)[:120]), flush=True)
            two = made["mapId"] if made else None
            if two is None:
                raise G.GameSays("no second map could be made beside tile %s" % tile)
            view(two)
            field2 = build(50, 50)
            put = answer(action="add", tag=TAG, ops="50|59|S2: The same on a second map|Click this sign.|||||%s" % field2)
            if put["buttonsRefused"] or put["refused"]:
                raise G.GameSays("the second sign was not placed: %s" % (put["buttonsRefused"] or put["refused"]))
            view(one)
            home = scene(x, z)
            view(two)
            less, burnt, left, gaps = round_of("S2", 50, 50)
            view(one)
            row("buttons-of-two-maps", "S2 on map %s: not started: %s; left different: %s; map %s changed by it: %s" % (two, less or "nothing", left[:300], one, other(home, scene(x, z))[:300]),
                not less and left == "nothing" and home == scene(x, z))

            g.call("rimworld/save_game", saveName=OWN)
            load(OWN)
            got = {m: [l.get("buttons") for l in label("list", mapId=m)["labels"]] for m in (one, two)}
            kept = got == {one: [field], two: [field2]}
            ends = []
            for m, s, cx, cz in ((one, "S1", x, z), (two, "S2", 50, 50)):
                view(m)
                label("press", station=s, button=RESET)      # the game ran for a moment between the load and the pause
                less, burnt, left, gaps = round_of(s, cx, cz)
                ends += ["%s: not started %s, left different %s" % (s, less, left[:300])] if less or left != "nothing" else []
            row("a-load-keeps-them", "the buttons came back as placed: %s; each pressed and reset: %s" % (kept, ends or "both work"), kept and not ends)

            if a.no_clicks:
                row("a-click-presses", "this game draws no picture", None)
            else:
                view(one)
                pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()

                def ask(type, method, *args):
                    return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(map(str, args))} if args else {}))["result"])

                high, wide = int(ask("UnityEngine.Screen", "get_height")), int(ask("UnityEngine.Screen", "get_width"))

                def click(ux, uy, scale):
                    px, py = int(ux * scale), int(uy * scale)
                    ask(P.MOUSE, "QueueMouseMove", "%s,%s" % (px, high - py))
                    time.sleep(0.3)   # wait-for: a frame sees the mouse
                    r = subprocess.run(["python.exe", "-c", P.SEND, pid, "left", str(px), str(py)], capture_output=True, text=True, cwd="/mnt/c")
                    if r.returncode:
                        raise G.GameSays("the window could not be reached: %s" % (r.stderr or r.stdout)[-200:])
                    time.sleep(0.7)   # wait-for: a frame hears the button

                def shot(name):
                    if a.pictures:
                        src = G.unix(g.call("jawa/take_screenshot", fileName="buttons_%d" % int(time.time() * 1000))["filePath"])
                        end, size = time.time() + G.SHOT_S, -1
                        while time.time() < end:
                            now = os.path.getsize(src) if os.path.exists(src) else -1
                            if now > 0 and now == size:
                                __import__("shutil").move(src, os.path.join(os.path.abspath(a.pictures), name + ".png"))
                                return
                            size = now
                            time.sleep(0.25)
                        raise G.GameSays("no picture landed at %s" % src)

                g.call("rimworld/jump_camera_to_cell", x=x, z=z)
                end, sign = time.time() + 20, None     # danger: a game that draws nothing holds the proof; a frame takes well under 2 s
                while sign is None and time.time() < end:
                    time.sleep(1)   # wait-for: the camera stands and a frame with the sign is drawn
                    p = label("list")["posts"]
                    sign = next((s for s in p.get("signs") or [] if s["number"] == 1), None)
                if sign is None:
                    raise G.GameSays("no frame drew the sign of S1: is the window hidden?")
                scale = wide / float(p["screen"]["w"])
                click(sign["x"] + sign["w"] / 2, sign["y"] + sign["h"] / 2, scale)
                picked = label("list")["buttons"].get("picked")
                shot("1_sign_clicked")
                place = {START: 0, RESET: 1}

                def by_mouse(_, button):
                    # where the game draws the commands beside an inspect pane: 75 wide, 5 apart, 35 + 14 above the bottom
                    click(14 + 432 + place[button] * 80 + 37, p["screen"]["h"] - 35 - 14 - 37, scale)
                    shot("2_started" if button == START else "3_reset")

                presses = label("list")["buttons"]["presses"]
                less, burnt, left, _ = round_of("S1", x, z, by_mouse)
                now = label("list")["buttons"]
                row("a-click-presses", "the click on the sign picked %s; two clicks on commands made %s presses; not started: %s; left different: %s" % (
                    picked, now["presses"] - presses, less or "nothing", left[:300]), picked == "%s:S1" % one and now["presses"] - presses == 2 and not less and left == "nothing")
                click(wide / scale / 2, 200, scale)
                row("a-click-elsewhere", "the commands are gone: picked %s" % label("list")["buttons"].get("picked"), label("list")["buttons"].get("picked") is None)
                ask(P.MOUSE, "QueueMouseMove", "-1,-1")
    except (G.GameSays, KeyError, IndexError) as e:
        row("the proof", "%s: %s" % (type(e).__name__, e), None)
    print("prove_station_buttons: %s" % ("FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"))
    return 1 if "FAIL" in rows else 2 if "UNMEASURED" in rows or not rows else 0


if __name__ == "__main__":
    sys.exit(main())
