#!/usr/bin/env python3
"""Live proof of the next-station posts of a walk map (JawaBenchStationPosts.cs), by mouse clicks on a game that draws pictures.

  a-post-at-every-sign   the sign he stands at has a post "Next", and "Back" from S1 on; no post covers a sign or a creature or the
                         edge of the screen, at every station.
  one-click-goes-on      a left click on "Next" takes the camera to the next station, round from the board over every station to the
                         board again; its sign stands whole on the screen; one picture after each click.
  back-goes-back         a left click on "Back" goes one station back.
  keys-do-the-same       the two keys of the board go on and back, also from a place far from every post.
  the-scene-is-untouched the game is paused: after every click the same thing is selected, the clock, and every colonist's place,
                         job, queue and draft are as they were; a right click on a post gives no order, while the same right click on
                         open ground does (so the reading can see an order).

The click is a window message at the place that the game's own mouse was moved to (the way of prove_world_settlements_live.py), so the
mouse of the machine stands still. --os-click: the first click is made with the machine's own mouse (system_click.py); only on a
machine where nobody sits. The caller holds the game; the save is a COPY of a walk save, loaded here (--save), and never written.
    python3 src/RimMandrake/bridgetools/prove_station_posts.py --game Steve3 --save <copy> --pictures <folder> [--os-click]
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
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
MOUSE = "UnityEngine.InputSystem.InputSystem"
# window messages: a press by the input system comes after the frame gave out its input; the middle button is held meanwhile, because
# the game parks its mouse at -1,-1 on a release with no other button down while the real mouse is elsewhere. The right button stays down
# until the scene is read: the menu of orders that it opens closes when the parked mouse is far from it
SEND = r"""
import ctypes, ctypes.wintypes as W, sys, time
u = ctypes.windll.user32; ctypes.windll.shcore.SetProcessDpiAwareness(2)
pid, what, x, y = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
found = []
def each(h, _):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); r = W.RECT(); u.GetClientRect(h, ctypes.byref(r))
    if p.value == pid and u.IsWindowVisible(h) and r.right > 300: found.append(h)
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)(each), 0)
if not found: sys.exit("no window")
if what == "where":
    p = W.POINT(x, y); u.ClientToScreen(found[0], ctypes.byref(p)); u.ShowWindow(found[0], 9); u.SetForegroundWindow(found[0]); time.sleep(.5)
    at = u.WindowFromPoint(p); print(p.x, p.y, int(u.GetAncestor(at, 2) == found[0]))
elif what == "key":
    scan = u.MapVirtualKeyW(x, 0)
    u.PostMessageW(found[0], 0x100, x, 1 | scan << 16); time.sleep(.1); u.PostMessageW(found[0], 0x101, x, 0xC0000001 | scan << 16)
else:
    for m, w in {"left": ((0x207, 0x10), (0x201, 0x11), (0x202, 0x10), (0x208, 0)), "right": ((0x204, 2),), "right up": ((0x205, 0),)}[what]: u.PostMessageW(found[0], m, w, (y << 16) | x); time.sleep(.1)
"""
VK = {"Equals": 0xBB, "Minus": 0xBD, "F5": 0x74, "F6": 0x75, "F7": 0x76, "F8": 0x77, "Keypad7": 0x67, "Keypad9": 0x69}


def over(a, b):
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def post_faults(p):
    """What the posts drawn now cover that they must not."""
    bad = []
    for d in p["drawn"]:
        name = "S%d's post to S%d" % (d["from"], d["to"])
        bad += ["%s covers the sign of S%d" % (name, s["number"]) for s in p["signs"] if over(d, s)]
        bad += ["%s covers a creature" % name for c in p["creatures"] if over(d, c)]
        if d["x"] < 0 or d["y"] < 0 or d["x"] + d["w"] > p["screen"]["w"] or d["y"] + d["h"] > p["screen"]["h"]:
            bad.append("%s hangs over the edge" % name)
    return bad


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--save", help="the copy of a walk save to load first; without it, the map that stands there")
    a.add_argument("--os-click", action="store_true")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(out, exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-22s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=out) as g:
            if a.save:
                g.call("rimworld/load_game_ready", saveName=a.save, timeoutMs=300000, ignoreModCompatibility=True)
                time.sleep(3)   # wait-for: the first frame reads the signs of the save
            g.call("rimworld/pause_game", pause=True)
            pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()

            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(map(str, args))} if args else {}))["result"])

            def posts():
                r = g.call("jawa/review_label", action="list")
                if r.get("postsError") or not r.get("posts"):
                    raise G.GameSays("the posts are off: %s" % (r.get("postsError") or "this companion has none"))
                if r["posts"].get("drawn") is None:
                    raise G.GameSays("no frame drew the map: is the window hidden, or is the planet in view?")
                return r["posts"]

            def send(what, x, y=0):
                r = subprocess.run(["python.exe", "-c", SEND, pid, what, str(x), str(y)], capture_output=True, text=True, cwd="/mnt/c")
                if r.returncode:
                    raise G.GameSays("the window could not be reached: %s" % (r.stderr or r.stdout)[-200:])
                return r.stdout.split()

            high = int(ask("UnityEngine.Screen", "get_height"))

            def press(button, x, y):
                ask(MOUSE, "QueueMouseMove", "%s,%s" % (x, high - y))
                time.sleep(0.3)   # wait-for: a frame sees the mouse
                send(button, x, y)
                time.sleep(0.5)   # wait-for: a frame hears the button, the next one draws the new place

            def shot(name):
                src = G.unix(g.call("jawa/take_screenshot", fileName="posts_%d" % int(time.time() * 1000))["filePath"])
                end, size = time.time() + 60, -1
                while time.time() < end:
                    now = os.path.getsize(src) if os.path.exists(src) else -1
                    if now > 0 and now == size:
                        os.replace(src, os.path.join(out, name + ".png")) if os.stat(src).st_dev == os.stat(out).st_dev else __import__("shutil").move(src, os.path.join(out, name + ".png"))
                        return
                    size = now
                    time.sleep(0.25)
                raise G.GameSays("no picture landed at %s" % src)

            def scene():
                """All that a click could change: what is selected, the clock, and each creature's place, job, targets, queued jobs and
                reservations; who is drafted; which windows are open (a right click on ground can answer with a menu of orders)."""
                site = g.call("jawa/site_state")
                windows = [w.get("type") for w in g.call("rimworld/get_ui_state").get("windows") or []
                           if w.get("type") != "Verse.ImmediateWindow"]   # a tooltip under the moved mouse is one of those
                return json.dumps({"windows": windows, "selected": g.call("jawa/select_things", action="get")["selectedIds"], "tick": site["ticksGame"],
                                   "reservations": site["reservations"], "creatures": site["pawns"],
                                   "colonists": g.call("rimworld/list_colonists", currentMapOnly=True)["colonists"]}, sort_keys=True)

            def same(was):
                now = scene()
                a, b = json.loads(was), json.loads(now)
                return now == was, "; changed: " + ", ".join(k for k in a if a[k] != b[k]) if now != was else ""

            p = posts()
            stops = p["stops"]
            row("stops", "%d stops: %s; keys: %s" % (len(stops), " ".join("S%d" % s["number"] if s["number"] else "board" for s in stops), p["keysText"]),
                len(stops) > 1 and bool(p["keysText"]))
            cols = g.call("rimworld/list_colonists", currentMapOnly=True).get("colonists") or []
            pawn = None
            if cols:
                pawn = cols[0]["pawnId"].replace("Thing_", "", 1)
                g.call("jawa/set_draft", pawnId=pawn, drafted=True)
                g.call("jawa/select_things", ids=pawn)
            g.call("rimworld/jump_camera_to_cell", x=stops[0]["x"], z=stops[0]["z"])
            time.sleep(1)   # wait-for: the camera stands and a frame is drawn
            was, at, missing, wrong, cover, far = scene(), stops[0]["number"], [], [], [], []
            shot("00_start")
            for i in range(len(stops)):
                p = posts()
                post = [d for d in p["drawn"] if d["from"] == at and d["next"]]
                want = stops[(i + 1) % len(stops)]["number"]
                if not post:
                    missing.append("S%d" % at)
                    send("key", VK[p["nextKey"]])
                    time.sleep(0.5)
                elif i == 0 and a.os_click:
                    ask(MOUSE, "QueueMouseMove", "-1,-1")
                    sx, sy, mine = send("where", post[0]["px"], post[0]["py"])
                    if mine != "1":
                        raise G.GameSays("another window stands over the post at %s,%s: no click made" % (sx, sy))
                    subprocess.run([sys.executable, os.path.join(UTILS, "system_click.py"), sx, sy], check=True, capture_output=True)
                    time.sleep(1)
                else:
                    press("left", post[0]["px"], post[0]["py"])
                p = posts()
                go = p["lastGo"] or {}
                if p["at"] != want or not go or abs(go["x"] - p["camera"]["x"]) > 0.6 or abs(go["z"] - p["camera"]["z"]) > 0.6:
                    wrong.append("from S%d: at S%s, wanted S%d, camera %s, meant %s" % (at, p["at"], want, p["camera"], go))
                sign = [s for s in p["signs"] if s["number"] == want]
                if not sign or sign[0]["x"] < 0 or sign[0]["y"] < 0 or sign[0]["x"] + sign[0]["w"] > p["screen"]["w"] or sign[0]["y"] + sign[0]["h"] > p["screen"]["h"]:
                    far.append("S%d %s" % (want, sign))
                cover += post_faults(p)
                print("           -> S%d: cell %.0f px, whole %s, scene %s" % (want, go.get("cellPx", 0), go.get("whole"), go.get("scene")), flush=True)
                shot("%02d_S%d" % (i + 1, want))
                at = want
            row("one-click-goes-on", "%d clicks; %s" % (len(stops), wrong or "each at the next station"), not wrong)
            row("one-click-goes-on", "the whole sign stands on the screen; not so: %s" % (far or "none"), not far)
            row("a-post-at-every-sign", "without: %s; covered: %s" % (missing or "none", sorted(set(cover)) or "nothing"), not missing and not cover)

            press("left", *[(d["px"], d["py"]) for d in posts()["drawn"] if d["from"] == at and d["next"]][0])
            press("left", *[(d["px"], d["py"]) for d in posts()["drawn"] if d["from"] == stops[1]["number"] and d["next"]][0])
            two = posts()["at"]
            press("left", *[(d["px"], d["py"]) for d in posts()["drawn"] if d["from"] == two and not d["next"]][0])
            row("back-goes-back", "from S%s to S%s" % (two, posts()["at"]), two == stops[2]["number"] and posts()["at"] == stops[1]["number"])
            shot("90_back")
            p = posts()
            went = []
            for key in ("nextKey", "nextKey", "backKey"):
                send("key", VK[p[key]])
                time.sleep(0.6)   # wait-for: a frame hears the key
                went.append(posts()["at"])
            row("keys-do-the-same", "%s %s: S%s, S%s, back S%s" % (p["nextKey"], p["backKey"], *went),
                went == [stops[2]["number"], stops[3 % len(stops)]["number"], stops[2]["number"]])
            ok, why = same(was)
            row("the-scene-is-untouched", "paused, after %d clicks and keys, %s selected%s" % (len(stops) + 6, pawn, why), ok)
            if pawn:
                p = posts()
                here = [d for d in p["drawn"] if d["from"] == p["at"]]
                press("right", here[0]["px"], here[0]["py"])
                ok, why = same(was)
                send("right up", here[0]["px"], here[0]["py"])
                row("the-scene-is-untouched", "a right click on a post, with %s drafted and selected%s" % (pawn, why), ok)
                # the control: the same right click on the ground is an order, for the first colonist who is free to walk
                seen = None
                shot("91_after")
                for c in cols[:15]:
                    pawn = c["pawnId"].replace("Thing_", "", 1)
                    g.call("jawa/set_draft", pawnId=pawn, drafted=True)
                    g.call("jawa/select_things", ids=pawn)
                    g.call("rimworld/jump_camera_to_cell", x=c["position"]["x"], z=c["position"]["z"])
                    time.sleep(1)   # wait-for: the camera stands and a frame is drawn
                    was = scene()
                    x, y = int(ask("UnityEngine.Screen", "get_width")) // 2 + 90, high // 2 + 90
                    press("right", x, y)
                    ok, why = same(was)
                    shot("92_control")
                    send("right up", x, y)
                    if not ok:
                        seen = "%s%s" % (pawn, why)
                        break
                row("the-scene-is-untouched", "the same right click on the ground is seen as an order: %s" % (seen or "by nobody"), True if seen else None)
            else:
                row("the-scene-is-untouched", "no colonist on this map: a pawn's orders were not looked at", None)
            ask(MOUSE, "QueueMouseMove", "-1,-1")
    except G.GameSays as error:
        row("the game", str(error), None)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
