#!/usr/bin/env python3
"""Live proof of the settlements of the world map, and their pictures. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.

  every-settlement-is-drawn    the mod says that it draws, and counts as many settlements as the bridge does.
  the-game-finds-the-picture   for each settlement in view the game's own search under a mouse on our picture finds that settlement, first or
                               right behind an asteroid that stands before it (the next click goes on to it).
  seals-apart                  no two seals touch and none hangs over the rim. From afar one seal stands for its neighbours: only what is seen is asked.
  signs-beside-the-seals       no sign of a marked place lies on a seal.
  switch-gives-the-icons-back  off: another picture; on again: the first picture, with the clock held.
  hide-button                  the game's own button that hides the settlements takes the seals away with the camera still, and brings them back.
  hover-names, click-selects   the real mouse on a seal and on a town: the hologram names it, and a click selects its tile. Only with --mouse.
  cost                         time of a frame with the whole planet in view, on and off in turn, and what our drawing takes on the processor.

It needs a game with pictures and our planet loaded. It writes nothing to the planet. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "settlements proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_settlements_live.py --game <game> --pictures <folder> [--mouse] [--only pictures|checks|cost]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import os
import re
import subprocess
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_sea_looks_live import STILL, change  # noqa: E402

OURS, SEA = "RimMandrake.Biomes.RM_WorldSettlements", "RimMandrake.Biomes.RM_WorldSeaLooks"
# picture: middle tile, height, the tile whose hologram stands there (a name of the settlement, or None)
VIEWS = {
    "close_forest": (16899, 128, "The Claim Jump"), "close_forest_plain": (16899, 128, None), "close_sand": (11559, 128, "The Long Camp"),
    "close_palace": (3638, 128, "Gorga the Immense's Palace"), "close_palace_plain": (3638, 128, None), "close_empire": (135, 128, None),
    "close_dusk": (11779, 128, "The Fuel Works"), "close_dark": (8735, 128, "The Cracking Station"), "close_dark_plain": (8735, 128, None),
    "close_ice": (17901, 128, "Cold Stores"), "close_own": (17011, 128, None), "close_own_hover": (17011, 128, "Colony"),
    "near_day": (16882, 160, None), "blend_day": (16882, 184, None), "blend_day_2": (16882, 192, None), "middle_day": (16882, 235, "Toll Rock"),
    "blend_dusk": (8727, 188, None), "middle_dusk": (8727, 218, None), "middle_sand": (17011, 260, "Colony"), "middle_dark": (9077, 260, "Coldfire"), "middle_ice": (17901, 300, "Cold Stores"),
    "globe_day": (11909, 620, None), "globe_day_hover": (11909, 620, "Hollow Hive"), "globe_edge": (20791, 620, None), "globe_dark": (8735, 620, "Vent Nine"),
    "globe_own": (17011, 620, None), "globe_far": (17011, 1000, "The Long Camp"),
}
FIND = ((11909, 620), (20791, 620), (17011, 1000), (16882, 260), (16882, 187), (16899, 128), (17011, 128))
MOUSE = "UnityEngine.InputSystem.InputSystem"   # the door behind the game's own window; the mouse of the machine stands still
CLICK = r"""
import ctypes, ctypes.wintypes as W, sys, time
u = ctypes.windll.user32; ctypes.windll.shcore.SetProcessDpiAwareness(2)
pid, x, y = (int(float(v)) for v in sys.argv[1:4])
found = []
def each(h, _):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); r = W.RECT(); u.GetClientRect(h, ctypes.byref(r))
    if p.value == pid and u.IsWindowVisible(h) and r.right > 300: found.append(h)
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)(each), 0)
if not found: sys.exit("no window")
for m, w in ((0x207, 0x10), (0x201, 0x11), (0x202, 0x10), (0x208, 0)): u.PostMessageW(found[0], m, w, (y << 16) | x); time.sleep(.1)
"""   # a press by the door comes after the frame gave out its input, so the click is a message to the window; the middle button is held,
#        because the game parks its mouse at -1,-1 on a release with no other button down while the real mouse is elsewhere


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--mouse", action="store_true")
    a.add_argument("--only", choices=("pictures", "checks", "mouse", "cost"))
    a.add_argument("--views", default="", help="only these pictures, with commas")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-28s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(args)} if args else {}))["result"])

            def ours(what, value=""):
                return ask(OURS, "Switch", what, value)

            def look(tile, height):
                g.look(tile, height, select=False)
                time.sleep(1.6)   # wait-for: the camera stops

            def unselect():
                try:
                    g.call("jawa/world_selection", select=0)   # -1 only reads
                except G.GameSays:
                    pass

            unselect()
            wide, high = (int(ask("UnityEngine.Screen", "get_" + k)) for k in ("width", "height"))
            here = [p for p in g.places() if p.get("isSettlement") and p.get("hasFaction") and p.get("layer") != "Orbit"]
            tile_of = {p["label"]: p["tile"] for p in here}
            look(17011, 620)
            time.sleep(4)   # wait-for: the planet is drawn for the first time
            info, end = ask(OURS, "Info"), time.time() + 60
            while "towns=0 " in info and time.time() < end:   # a slow machine draws it later
                time.sleep(1)   # wait-for: the next frame that draws the planet
                info = ask(OURS, "Info")
            print(info, flush=True)
            n = re.search(r"towns=(\d+)", info)
            row("every-settlement-is-drawn", "%s of %d settlements; %s" % (n and n[1], len(here), "drawing" if "drawing=True" in info else "NOT drawing"),
                bool(n) and int(n[1]) == len(here) > 0 and "drawing=True" in info)
            ask(SEA, "Switch", "clock", "40")
            try:
                if a.only in (None, "pictures"):
                    for name, (tile, height, over) in VIEWS.items():
                        if a.views and name not in a.views.split(","):
                            continue
                        if over and over not in tile_of:
                            print("no settlement %s on this planet" % over)
                            continue
                        ours("hover", str(tile_of[over]) if over else "")
                        look(tile, height)
                        g.picture(os.path.join(out, name + ".png"))
                        print("picture", name, flush=True)
                    ours("hover")
                if a.only in (None, "checks"):
                    signs = [0, 0]
                    for tile, height in FIND:
                        look(tile, height)
                        lost, seen = [], 0
                        for name, t in tile_of.items():
                            at = dict(re.findall(r"(\w+)=([-\d.]+)", ours("where", str(t))))
                            if float(at.get("near", 0)) < 0.99 or max(float(at["seal"]), float(at["town"])) < 0.5 or not (20 < float(at["x"]) < wide - 20 and 20 < float(at["y"]) < high - 20):   # not on the picture
                                continue
                            said = ours("find", str(t)).split(" | ")
                            seen += 1
                            if said[1:] != [said[0]] * 2:
                                lost.append(" / ".join(said))
                        row("the-game-finds-the-picture", "tile %d height %d: %d settlements, lost: %s" % (tile, height, seen, "; ".join(lost) or "none"), seen > 0 and not lost if seen else None)
                        crowd = ask(OURS, "Crowd")
                        row("seals-apart", "tile %d height %d: %s" % (tile, height, crowd), " touch=0 over=0 " in crowd)
                        signs = [a + int(b) for a, b in zip(signs, re.search(r"signs=(\d+) covered=(\d+)", crowd).groups())]
                    row("signs-beside-the-seals", "%d signs of marked places in %d views, %d on a seal" % (signs[0], len(FIND), signs[1]), signs[1] == 0 if signs[0] else None)
                    look(11909, 620)
                    on = g.picture(os.path.join(out, "switch_on.png"))
                    ours("on", "false")
                    time.sleep(1.5)   # wait-for: the game builds its own icons
                    off = g.picture(os.path.join(out, "switch_off.png"))
                    look(16899, 128)
                    g.picture(os.path.join(out, "switch_off_close.png"))
                    look(11909, 620)
                    ours("on", "true")
                    time.sleep(1.5)   # wait-for: ours are placed again
                    again = g.picture(os.path.join(out, "switch_on_again.png"))
                    row("switch-gives-the-icons-back", "off changes the picture by %.2f, on again by %.2f" % (change(on, off, 0.6), change(on, again, 0.6)),
                        change(on, off, 0.6) > 0.5 and change(on, again, 0.6) <= STILL)

                    def seals():
                        time.sleep(1)   # wait-for: a frame places the seals
                        return int(re.search(r"seals shown=(\d+)", ask(OURS, "Info"))[1])
                    before, was = seals(), ours("bases", "false")
                    try:
                        hidden = seals()
                        g.picture(os.path.join(out, "hide_button.png"))
                        ours("bases", "true")
                        back = seals()
                    finally:
                        ours("bases", was)
                    row("hide-button", "seals shown: %d, hidden %d, back %d" % (before, hidden, back), hidden < before == back if was == "true" else None)
                if a.mouse and a.only in (None, "checks") or a.only == "mouse":
                    pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", a.game], capture_output=True, text=True).stdout.strip()
                    for name, tile, height in ((None, 11909, 620), ("The Claim Jump", 16899, 128), ("Colony", 17011, 260)):
                        if name is None:   # from afar one seal stands for several: the one nearest to the middle of the picture
                            look(tile, height)
                            stand = {int(t) for t in re.findall(r" (\d+)(?:own)?:", ask(OURS, "Standing"))}
                            spot = {n: dict(re.findall(r"(\w+)=([-\d.]+)", ours("where", str(t)))) for n, t in tile_of.items() if t in stand}
                            name = min(spot, key=lambda n: abs(float(spot[n]["x"]) - wide / 2) + abs(float(spot[n]["y"]) - high / 2), default="no seal in view")
                        if name not in tile_of:
                            row("click-selects", "%s: no such settlement" % name, None)
                            continue
                        unselect()
                        look(tile, height)
                        at = dict(re.findall(r"(\w+)=([-\d.]+)", ours("where", str(tile_of[name]))))
                        spot = "%s,%s" % (at["x"], high - float(at["y"]))   # the game counts from the bottom
                        ask(MOUSE, "QueueMouseMove", spot)
                        time.sleep(0.5)   # wait-for: the hologram opens
                        heard = re.search(r"under the mouse=(.*?) processor", ask(OURS, "Info"))[1]
                        g.picture(os.path.join(out, "mouse_%d.png" % height))
                        row("hover-names", "%s at height %d: %s" % (name, height, heard), heard == name)
                        said = subprocess.run(["python.exe", "-c", CLICK, pid, at["x"], at["y"]], capture_output=True, text=True, cwd="/mnt/c")
                        time.sleep(0.3)   # wait-for: a frame hears the button
                        got = [o["label"] for o in g.call("jawa/world_selection").get("objects", ())]
                        g.picture(os.path.join(out, "click_%d.png" % height))
                        row("click-selects", "%s at height %d: selected %s" % (name, height, got), got == [name] if said.returncode == 0 else None)
                    ask(MOUSE, "QueueMouseMove", "-1,-1")
                    unselect()
                if a.only in (None, "cost"):
                    look(17011, 620)
                    ask(SEA, "Switch", "clock", "-1")
                    was = ask("UnityEngine.QualitySettings", "get_vSyncCount"), ask("UnityEngine.Application", "get_targetFrameRate")
                    ask("Waylith.EngineWindow", "SetVSyncMode", "Off")
                    ask("UnityEngine.Application", "set_targetFrameRate", "1000")
                    try:
                        def frame():
                            n0, t0 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                            time.sleep(6)   # wait-for: enough frames to count
                            n1, t1 = int(ask("UnityEngine.Time", "get_frameCount")), time.perf_counter()
                            return (t1 - t0) * 1000 / max(1, n1 - n0)
                        got = {"true": [], "false": []}
                        for _ in range(5):
                            for v in ("false", "true"):
                                ours("on", v)
                                time.sleep(1)   # wait-for: the switch acts
                                got[v].append(frame())
                        print("ms for a frame, off: %s | on: %s" % tuple(" ".join("%.2f" % x for x in got[v]) for v in ("false", "true")))
                        d = statistics.median(got["true"]) - statistics.median(got["false"])
                        cpu = re.search(r"processor=([\d.]+)", ask(OURS, "Info"))[1]
                        row("cost", "whole planet in view: %.2f ms for a frame without, %.2f ms with (%+.2f ms) in a window of %dx%d; our drawing takes %s ms on the processor"
                            % (statistics.median(got["false"]), statistics.median(got["true"]), d, wide, high, cpu),
                            True if d < 0.5 else None if max(got["false"]) - min(got["false"]) > d else False)   # frames without ours that differ by more than that: other games on this machine
                    finally:
                        ask("Waylith.EngineWindow", "SetVSyncMode", "Off" if was[0] == "0" else "VSync")
                        ask("UnityEngine.Application", "set_targetFrameRate", was[1])
            finally:
                for call in ((OURS, "Switch", "hover", ""), (OURS, "Switch", "on", "true"), (SEA, "Switch", "clock", "-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except G.GameSays as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
