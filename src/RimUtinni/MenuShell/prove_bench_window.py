#!/usr/bin/env python3
"""prove_bench_window.py: the bench window in a running game, with real clicks.

    python3 src/RimUtinni/MenuShell/prove_bench_window.py --game Steve2 --pictures <folder> [--do acts,benches,scales,many,surgery,switch] [--red]

Run on the machine of the game, by the holder of the game (game_lock.py), with the Menu Shell deployed and a list that is not
headless. It changes a map: it starts a quick test map when none is loaded. Never in a game that holds work.
A click is a window message at the place that the game's own mouse was moved to (bridgetools/prove_station_posts.py), so the mouse of
the machine stands still and no window takes the focus. Where a key stands comes from BenchSpots; what a click did is read from the
fields of the bill in the game, never from what the window believes.
--red: the acts with the game's own window (switch off): each act must fail. One row for each act: PASS, FAIL, UNMEASURED with the cause.
Exit 0 all passed, 1 a FAIL, 2 something could not be looked at.
"""
import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "..", "RimMandrake", "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
MOUSE = "UnityEngine.InputSystem.InputSystem"
SPOTS = "RimUtinni.MenuShell.BenchSpots"
HAND = r"""
import ctypes, ctypes.wintypes as W, sys, time
u = ctypes.windll.user32; ctypes.windll.shcore.SetProcessDpiAwareness(2)
pid = int(sys.argv[1]); found = []
def each(h, _):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); r = W.RECT(); u.GetClientRect(h, ctypes.byref(r))
    if p.value == pid and u.IsWindowVisible(h) and r.right > 300: found.append(h)
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)(each), 0)
print("ready" if found else "no window", flush=True)
# the middle button is held from the first press to "free": on a release with no other button down the game parks its mouse at -1,-1, and a
# menu that it just opened closes, and a thing let go lands nowhere
D = {"hold": ((0x207, 0x10),), "down": ((0x201, 0x11),), "move": ((0x200, 0x11),), "up": ((0x202, 0x10),), "click": ((0x201, 0x11), (0x202, 0x10)), "free": ((0x208, 0),)}
k = ctypes.windll.kernel32; k.OpenProcess.restype = W.HANDLE; h = k.OpenProcess(0x1000, False, pid); ft = [W.FILETIME() for _ in range(4)]
for line in sys.stdin:
    what, x, y = line.split(); x = int(x); y = int(y)
    if what == "cpu":    # the time that all threads of the game worked, in ms
        k.GetProcessTimes(W.HANDLE(h), *[ctypes.byref(f) for f in ft])
        print(sum((f.dwHighDateTime << 32 | f.dwLowDateTime) for f in ft[2:]) / 10000.0, flush=True); continue
    if what == "key":
        scan = u.MapVirtualKeyW(x, 0)
        u.PostMessageW(found[0], 0x100, x, 1 | scan << 16); time.sleep(.06); u.PostMessageW(found[0], 0x101, x, 0xC0000001 | scan << 16)
    else:
        for m, w in D[what]: u.PostMessageW(found[0], m, w, (y << 16) | x); time.sleep(.08)
    print("ok", flush=True)
"""
ROWS = []
# the benches of the pictures: what stands, and its bills (recipe, mode, number). Found by what a list has, so a missing mod drops its bench.
BENCHES = [
    ("droid", "RSW_DW_ReassemblyHarness", None, [("RSW_DW_AssembleDroid", "repeatcount", 2), ("RSW_DW_ShopRebuild", "forever", 1)]),
    ("machining", "TableMachining", None, [("Make_Gun_Revolver", "targetcount", 4), ("Make_Gun_BoltActionRifle", "repeatcount", 1), ("Make_Apparel_FlakVest", "forever", 1), ("Make_Gun_PumpShotgun", "targetcount", 2),
                                           ("Make_Gun_MachinePistol", "repeatcount", 10)]),
    ("tailor", "ElectricTailoringBench", None, [("Make_Apparel_Duster", "targetcount", 6), ("Make_Apparel_BasicShirt", "forever", 1), ("Make_Apparel_Pants", "repeatcount", 3), ("Make_Apparel_Parka", "repeatcount", 2)]),
    ("stove", "ElectricStove", None, [("CookMealSimple", "targetcount", 20), ("CookMealFine", "forever", 1), ("Make_Pemmican", "repeatcount", 5)]),
    ("butcher", "TableButcher", "Steel", [("ButcherCorpseFlesh", "forever", 1)]),
    ("smelter", "ElectricSmelter", None, [("ExtractMetalFromSlag", "forever", 1), ("SmeltWeapon", "forever", 1), ("SmeltApparel", "repeatcount", 4)]),
    ("drugs", "DrugLab", None, [("Make_Flake", "targetcount", 10), ("Make_Yayo", "repeatcount", 2), ("Make_Penoxycyline", "targetcount", 8)]),
]
PARTS = [("Make_RSW_DW_Part_Leg_Primitive", "targetcount", 4), ("Make_RSW_DW_Part_Servo_Primitive", "repeatcount", 3), ("Make_RSW_DW_Part_PowerCell_Primitive", "forever", 1), ("Make_RSW_DW_RestrainingBoltItem", "repeatcount", 2),
         ("Make_RSW_DW_Part_Sensor_Primitive", "targetcount", 2)]
HEAP = [("Steel", 75), ("Steel", 75), ("ComponentIndustrial", 50), ("WoodLog", 75), ("RSW_DW_Part_Leg_Primitive", 1), ("RSW_DW_Part_Leg_Primitive", 1), ("RSW_DW_Part_Sensor_Primitive", 1), ("RSW_DW_Part_Sensor_Primitive", 1)]


def row(name, ok, said=""):
    r = "PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED"
    ROWS.append((r, name))
    print("%-10s %-34s %s" % (r, name, str(said)[:300]), flush=True)


class Bench:
    def __init__(self, g, G, game, out):
        self.g, self.G, self.out = g, G, out
        pid = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "pid", game], capture_output=True, text=True).stdout.strip()
        self.hand = subprocess.Popen(["python.exe", "-c", HAND, pid], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd="/mnt/c")
        if self.hand.stdout.readline().strip() != "ready":
            raise G.GameSays("the game has no window on the screen")
        self.high = int(self.static("UnityEngine.Screen", "get_height"))
        self.wide = int(self.static("UnityEngine.Screen", "get_width"))
        self.benches, self.held = {}, False

    def call(self, tool, **p):
        return self.g.call(tool, **p)

    def static(self, type_, method, args=None):
        return str(self.call("jawa/static_call", type=type_, method=method, **({} if args is None else {"args": str(args)}))["result"])

    def switch(self, on):
        self.call("jawa/mod_settings_field", typeName="RimUtinni.MenuShell.MenuShellSettings", action="set", field="benchWindow", value=str(on).lower())  # restore-check: ok main puts the value of before back in its finally

    # ---- the window says where its keys are, the game says what its bills are
    def read(self):
        t = self.static(SPOTS, "Read", "read")
        v = {"spots": {}, "bill": {}, "game": {}, "others": {}}
        for line in t.replace("\r", "").split("\n"):
            k, _, x = line.partition("=")
            if k.startswith("spot "):
                v["spots"][k[5:]] = [float(n) for n in x.split(",")]
            elif k.startswith("bill "):
                v["bill"][int(k[5:])] = x.split("|")
            elif k.startswith("game "):
                v["game"][int(k[5:])] = dict(f.partition(":")[::2] for f in x.split(";"))
            elif k.startswith("others "):
                v["others"][k[7:]] = x
            elif k:
                v[k] = x
        return v

    # ---- the hand
    def _do(self, what, x, y=0):
        self.hand.stdin.write("%s %d %d\n" % (what, x, y))
        self.hand.stdin.flush()
        self.hand.stdout.readline()

    def cpu(self):
        self.hand.stdin.write("cpu 0 0\n")
        self.hand.stdin.flush()
        return float(self.hand.stdout.readline())

    def hold(self, x, y):
        if not self.held:
            self._do("hold", x, y)
            self.held = True

    def over(self, x, y):
        self.static(MOUSE, "QueueMouseMove", "%d,%d" % (x, self.high - y))
        time.sleep(0.15)   # wait-for: a frame sees the mouse

    def at(self, spot, fx=0.5, fy=0.5):
        s = self.read()["spots"].get(spot)
        if s is None:
            raise LookupError("no key %s on the screen" % spot)
        return int(s[0] + s[2] * fx), int(s[1] + s[3] * fy)

    def press(self, spot, fx=0.5, fy=0.5):
        self.press_at(*self.at(spot, fx, fy))

    def press_at(self, x, y):
        self.static("Verse.Messages", "Clear")    # a message of the game lies over every window and takes the click
        self.over(x, y)
        self.hold(x, y)
        self._do("click", x, y)
        time.sleep(0.45)   # wait-for: the board of the window is read four times a second

    def drag(self, a, b):
        self.over(*a)
        self.hold(*a)
        self._do("down", *a)
        for i in range(1, 9):
            x, y = int(a[0] + (b[0] - a[0]) * i / 8), int(a[1] + (b[1] - a[1]) * i / 8)
            self.static(MOUSE, "QueueMouseMove", "%d,%d" % (x, self.high - y))
            self._do("move", x, y)
            time.sleep(0.05)
        self._do("up", *b)
        time.sleep(0.45)

    def type(self, text):
        for c in text:
            self.static(SPOTS, "Type", "_" if c == " " else c)
            time.sleep(0.05)
        time.sleep(0.4)

    def away(self):
        if self.held:
            self._do("free", self.wide - 3, 3)
            self.held = False
        self.over(self.wide - 3, 3)

    def labels(self, window=""):
        found, offset = [], 0
        while offset is not None:
            r = self.call("rimworld/get_ui_layout", **({"offset": offset} if offset else {}))
            for f in r.get("surfaces") or []:
                if window in str(f.get("type")):
                    found += [(e["label"], e["screenRect"]) for e in f["elements"] if e.get("label") and (e.get("kind") == "label" or not window)]
            offset = (r.get("page") or {}).get("nextOffset")
        return found

    def menu(self):
        """The rows of the open menu: [(label, rect)]."""
        return self.labels("FloatMenu")

    def windows(self):
        return [str(w.get("type") or w.get("typeName") or w) for w in self.call("jawa/window_list_close", action="list").get("windows") or []]

    # ---- pictures
    def shot(self, name, crop=None):
        self.static("Verse.Messages", "Clear")
        time.sleep(0.25)   # wait-for: a frame without the game's messages
        src = self.G.unix(self.call("jawa/take_screenshot", fileName="bench_%d" % int(time.time() * 1000))["filePath"])
        end, size = time.time() + 60, -1    # danger: a picture that never lands holds the run
        while time.time() < end:
            now = os.path.getsize(src) if os.path.exists(src) else -1
            if now > 0 and now == size:
                break
            size = now
            time.sleep(0.2)
        else:
            raise self.G.GameSays("no picture landed at %s" % src)
        to = os.path.join(self.out, name + ".png")
        if crop:
            from PIL import Image
            im = Image.open(src).convert("RGB")
            im.crop((max(0, int(crop[0])), max(0, int(crop[1])), min(im.width, int(crop[2])), min(im.height, int(crop[3])))).save(to)
            os.remove(src)
        else:
            shutil.move(src, to)
        return to

    def crop(self, v):
        """The window with its housing and wires."""
        x, y, w, h = [float(n) for n in v["window"].split(",")]
        k = float(v["screen"].split(",")[2])
        wide = x + w + 39 * k <= self.wide and y >= 38 * k      # room for the larger wires (skin.xml, wiresWideBy)
        return x - 22 * k, y - (40 if wide else 24) * k, x + w + (41 if wide else 33) * k, y + h + 22 * k

    # ---- the stage
    def stage(self, benches=BENCHES):
        try:
            info = self.call("jawa/map_info")
        except self.G.GameSays:
            self.call("rimworld/start_debug_game_ready", readiness="visual", timeoutMs=300000)
            info = self.call("jawa/map_info")
        self.call("rimworld/pause_game", pause=True)
        size = info.get("size") or {}
        cx, cz = int(size.get("x", 250)) // 2, int(size.get("z", 250)) // 2
        self.centre = (cx, cz)
        self.call("jawa/clear_area", rect="%d,%d,%d,%d" % (cx - 20, cz - 14, 41, 29), dryRun=False)
        self.call("jawa/research_bulk", mode="finish_all")
        self.call("jawa/debug_settings", action="set", field="unlimitedPower", value=True)
        people = self.call("rimworld/list_colonists").get("colonists") or []
        able, came = [], 0
        while len(able) < 2:      # the quick map of a small list starts with nobody; some can never craft
            for p in people:
                p = p["pawnId"].replace("Thing_", "", 1)
                try:
                    for skill in ("Crafting", "Cooking", "Intellectual"):
                        if p not in able:
                            self.call("jawa/set_pawn_skill", pawn=p, skill=skill, level=12)
                    able += [p] if p not in able else []
                except self.G.GameSays:
                    pass
            if came > 12:
                raise self.G.GameSays("no colonist came who can work at every bench")
            if len(able) < 2:
                self.call("jawa/spawn_pawn", kindDef="Colonist", x=cx - 6 + came, z=cz - 8, faction="player", count=1)
                came += 1
                people = self.call("rimworld/list_colonists").get("colonists") or []
        self.people = able
        self.call("jawa/set_pawn_identity", pawn=able[0], nick="Griz")
        have = self.call("jawa/get_defs", defs=";".join("ThingDef/" + b[1] for b in benches), fields="label", limit=100)["defs"]
        have = {d["defName"] for d in have if d.get("found")}
        for z in (cz - 7, cz - 1):    # a grid: a bench takes power from a line within six cells
            self.call("jawa/build_batch", ops=";".join("PowerConduit:%d,%d" % (x, z) for x in range(cx - 18, cx + 19)), faction="player")
        for i, (key, thing, stuff, bills) in enumerate(benches):
            if thing not in have:
                print("           no %s in this list: no %s" % (thing, key), flush=True)
                continue
            x, z = cx - 15 + (i % 4) * 9, cz - 5 + (i // 4) * 9
            self.call("jawa/build_batch", ops="%s:%d,%d" % (thing, x, z), faction="player", **({"stuff": stuff} if stuff else {}))
            found = [t for t in self.call("jawa/list_things", defName=thing)["things"]]
            self.benches[key] = found[-1].get("id") or found[-1].get("thingId")
            for recipe, mode, n in bills:
                try:
                    self.call("jawa/bill_add", giverId=self.benches[key], recipe=recipe, repeatMode=mode, **{"targetCount" if mode == "targetcount" else "repeatCount": n})
                except self.G.GameSays as e:
                    print("           %s" % str(e)[:160], flush=True)
        self.call("jawa/spawn_batch", ops=";".join("%s:%d,%d,75" % (d, cx - 16 + 2 * n, cz + 11) for n, d in enumerate(("Steel", "ComponentIndustrial", "Cloth", "WoodLog", "RawPotatoes", "PsychoidLeaves"))))
        self.call("rimworld/jump_camera_to_cell", x=cx, z=cz)
        self.run(4)      # the grid comes up

    def run(self, seconds):
        self.call("rimworld/pause_game", pause=False)
        self.call("rimworld/set_time_speed", speed="Fast")
        time.sleep(seconds)
        self.call("rimworld/pause_game", pause=True)

    def open(self, key, tab="ITab_Bills", thing=None):
        self.close_dialogs()
        self.call("jawa/select_things", ids=thing or self.benches[key])
        tabs = self.call("rimworld/list_inspect_tabs").get("tabs") or []
        found = [t["inspectTabId"] for t in tabs if t.get("shortType") == tab]
        if not found:
            raise LookupError("no %s among %s" % (tab, [t.get("shortType") for t in tabs]))
        self.call("rimworld/open_inspect_tab", inspectTabId=found[0])
        self.static(SPOTS, "Read", "on")
        time.sleep(0.5)

    def close_dialogs(self):
        for w in self.windows():
            if not re.search(r"Immediate|MainTabWindow|BenchWindow", w):
                self.call("jawa/window_list_close", action="close", typeName=w.split(".")[-1], closeAll=True)

    def clear_bills(self, key):
        for _ in range(self.call("jawa/bill_list", thingId=self.benches[key])["billCount"]):
            self.call("jawa/bill_remove", thingId=self.benches[key], billIndex=0, confirmRemove=True)

    def fill(self, key, bills):
        self.clear_bills(key)
        for recipe, mode, n in bills:
            self.call("jawa/bill_add", giverId=self.benches[key], recipe=recipe, repeatMode=mode, **{"targetCount" if mode == "targetcount" else "repeatCount": n})


def act(b, name, press, told):
    """One act: press, then `told(before, after)` decides by the fields of the game."""
    try:
        was = b.read()
        press(was)
        now = b.read()
        ok, said = told(was["game"], now["game"])
        row(name, bool(ok), said)
    except LookupError as e:
        row(name, False, e)
    except b.G.GameSays as e:
        row(name, None, e)


def field(i, f, want=None):
    def told(was, now):
        a, z = was.get(i, {}).get(f), now.get(i, {}).get(f)
        return (z != a if want is None else want(a, z) if callable(want) else z == want), "%s: %s -> %s" % (f, a, z)
    return told


def order(was, now):
    return [was[i]["recipe"] for i in sorted(was)], [now[i]["recipe"] for i in sorted(now)]


def acts(b):
    """Each act of the game's own window, by a real click in ours."""
    b.fill("machining", BENCHES[1][3])
    b.open("machining")
    v = b.read()
    row("the window opens", v.get("open") == "True", {k: v.get(k) for k in ("open", "bench", "bills", "tabs", "window")})
    n = lambda f: (lambda a, z: int(z) == int(a) + f)
    act(b, "plus, a bill with a target", lambda _: b.press("row0.plus"), field(0, "target", n(1)))
    act(b, "minus, a bill with a target", lambda _: b.press("row0.minus"), field(0, "target", n(-1)))
    act(b, "plus, a counted bill", lambda _: b.press("row1.plus"), field(1, "count", n(1)))
    act(b, "the lamp pauses", lambda _: b.press("row2.lamp"), field(2, "suspended", "True"))
    act(b, "the lamp lets it go on", lambda _: b.press("row2.lamp"), field(2, "suspended", "False"))
    act(b, "remove", lambda _: b.press("row4.remove"), lambda a, z: (len(z) == len(a) - 1, "%d -> %d bills" % (len(a), len(z))))
    b.press("row0.details")
    act(b, "down in the order", lambda _: b.press("down"), lambda a, z: (order(a, z)[1][:2] == order(a, z)[0][:2][::-1], order(a, z)[1]))
    act(b, "up in the order", lambda _: b.press("up"), lambda a, z: (order(a, z)[1][:2] == order(a, z)[0][:2][::-1], order(a, z)[1]))
    act(b, "order by drag", lambda _: b.drag(b.at("row0.row", 0.06, 0.5), b.at("row2.row", 0.06, 0.8)),
        lambda a, z: (order(a, z)[1] == order(a, z)[0][1:3] + order(a, z)[0][:1] + order(a, z)[0][3:], "%s -> %s" % order(a, z)))
    b.fill("machining", BENCHES[1][3])
    b.open("machining")
    b.press("row0.details")
    act(b, "look within", lambda _: b.drag(b.at("radius", 0.97), b.at("radius", 0.3)), field(0, "radius", lambda a, z: 20 < int(z) < 45))
    act(b, "look everywhere again", lambda _: b.drag(b.at("radius", 0.3), b.at("radius", 1.0)), field(0, "radius", "999"))
    b.press("row0.details")
    act(b, "its name by the keyboard", lambda _: (b.press("name", 0.9), b.type("RED")), field(0, "name", lambda a, z: z.lower() == (a + "red").lower()))
    act(b, "copy, then paste", lambda _: (b.press("copy"), b.press("paste")), lambda a, z: (len(z) == len(a) + 1 and z[len(a)]["recipe"] == a[0]["recipe"] and z[len(a)]["target"] == a[0]["target"], "%d -> %d" % (len(a), len(z))))
    b.press("row0.details")

    def choose(spot, word, scroll=0):
        b.press(spot)
        rows = [m for m in b.menu() if word.lower() in m[0].lower()]
        if not rows:
            raise LookupError("no %s in the menu %s" % (word, [m[0] for m in b.menu()][:12]))
        r, k = rows[0][1], float(b.read()["screen"].split(",")[2])
        b.press_at(int((r["x"] + min(60, r["width"] / 2)) * k), int((r["y"] + r["height"] / 2) * k))
    act(b, "a chosen worker", lambda v: choose("whoOne", "("), field(0, "pawn", lambda a, z: z not in ("", None)))
    act(b, "anyone again", lambda _: b.press("whoAny"), field(0, "pawn", ""))
    act(b, "the repeat mode by the rule", lambda _: choose("row0.rule", "forever"), field(0, "mode", "Forever"))
    act(b, "plus leaves forever", lambda _: b.press("row0.plus"), field(0, "mode", "RepeatCount"))
    act(b, "the repeat mode back to a target", lambda _: choose("row0.rule", "until"), field(0, "mode", "TargetCount"))
    for name, spot, fx, told in (("skill range", "skill", 0.3, field(0, "skill")), ("pause when satisfied", "pause", 0.1, field(0, "pause", "True")), ("unpause at", "unpause", 0.25, field(0, "unpause")),
                                 ("count the equipped", "equipped", 0.1, field(0, "equipped", "True")), ("condition counted", "hp", 0.3, field(0, "hp")), ("quality counted", "quality", 0.4, field(0, "quality"))):
        act(b, name, lambda _, s=spot, f=fx: (reach(b, s), b.press(s, f)), told)
    act(b, "where the product goes", lambda _: (reach(b, "where"), choose("where", "floor")), field(0, "store", "DropOnFloor"))
    # the filter: a bill whose parts are a choice
    b.open("tailor")
    b.press("row0.details")
    act(b, "what it is made of", lambda _: b.press("take0", 0.1) if "take0" in b.read()["spots"] else b.press("filter", 0.25, 0.05), field(0, "allowed"))
    # add
    before = b.read()
    b.press("add")
    v = b.read()
    row("Add a bill opens the list", v.get("picker") == "True", sorted(s for s in v["spots"] if s.startswith(("pick.", "later.")))[:6])
    b.shot("add_a_bill")
    act(b, "the search line", lambda _: b.type("TUQUE"), lambda a, z: (len([s for s in b.read()["spots"] if s.startswith("pick.")]) in (1, 2), [s for s in b.read()["spots"] if s.startswith("pick.")]))
    act(b, "a press on a recipe adds it", lambda _: b.press("pick.0", 0.4), lambda a, z: (len(z) == len(a) + 1 and "Tuque" in z[len(a)]["recipe"], z.get(len(a), {}).get("recipe")))
    b.close_dialogs()
    for t in b.read()["tabs"].split(","):
        b.press("tab." + t)
        v = b.read()
        row("tab " + t, v.get("tab") == t and v.get("errors") == "0", v.get("tab"))
        b.shot("tab_" + t)
    b.press("tab.bills")
    v = b.read()
    x, y, w, h = [float(n) for n in v["window"].split(",")]
    b.drag((int(x + w * 0.6), int(y + 24)), (int(x + w * 0.6) - 20, int(y + 24) - 12))
    x2, y2 = [float(n) for n in b.read()["window"].split(",")][:2]
    row("the window moves by its head", -24 <= x2 - x <= -14 and -16 <= y2 - y <= -7, "%s,%s -> %s,%s" % (x, y, x2, y2))
    b.drag((int(x2 + w * 0.6), int(y2 + 24)), (5, 5))
    v = b.read()
    c = b.crop(v)
    row("and never off the screen", c[0] >= -2 and c[1] >= -1, [round(n) for n in c])
    b.press("x")
    v = b.read()
    time.sleep(0.5)
    row("the cross closes window and tab", b.read().get("open") == "False", v.get("open"))


def reach(b, spot):
    """Turns the wheel of the panel until a setting stands inside it. The wheel is not one of the acts: the bridge moves the view."""
    v = b.read()
    box, s = v["spots"].get("panel"), v["spots"].get(spot)
    if not box or not s:
        raise LookupError("no setting %s in the panel" % spot)
    for _ in range(3):
        if box[1] + 4 <= s[1] and s[1] + s[3] <= box[1] + box[3] - 4:
            return
        k = float(v["screen"].split(",")[2])
        b.static("RimUtinni.MenuShell.BenchSpots", "Roll", int((s[1] - box[1] - box[3] / 2) / k))
        time.sleep(0.2)
        v = b.read()
        s = v["spots"][spot]


def benches(b, tag="now"):
    """Each bench in our window, and the same bench in the game's own."""
    size = b.wide, b.high
    screen(b, 1600, 1200)
    for key in b.benches:
        for on, name in ((True, "after"), (False, "before")):
            b.switch(on)
            b.open(key)
            b.away()
            time.sleep(0.5)
            v = b.read()
            b.shot("whole_%s_%s" % (name, key))
            if on:
                bad = v.get("open") != "True" or v.get("errors") != "0"
                row("bench " + key, not bad, {k: v.get(k) for k in ("bench", "bills", "tabs", "worker", "errors")})
                if not bad:
                    b.shot("after_" + key, b.crop(v))
            else:
                k = float(v["screen"].split(",")[2])
                top = b.high - (35 + 165 + 30 + 480 + 22) * k
                b.shot("before_" + key, (0, top, 444 * k, b.high - (35 + 165) * k))
    b.switch(True)
    screen(b, *size)


def screen(b, w, h):
    try:
        b.static("Waylith.EngineWindow", "SetResolution", "%d|%d|true" % (w, h))
    except b.G.GameSays:  # the other engine build that our games run: this method takes the two sizes only
        b.static("Waylith.EngineWindow", "SetResolution", "%d|%d" % (w, h))
    time.sleep(1.5)
    b.wide, b.high = (int(b.static("UnityEngine.Screen", m)) for m in ("get_width", "get_height"))


def scales(b):
    """Each scale on a screen that the game allows for it: 1024 x 768 points are the least."""
    was, size = b.static("Verse.Prefs", "get_UIScale"), (b.wide, b.high)
    screen(b, 1600, 1200)
    try:
        for scale in (0.75, 1.0, 1.25, 1.5):
            b.static("Verse.Prefs", "set_UIScale", scale)
            time.sleep(0.6)
            b.open("machining")
            b.away()
            time.sleep(0.5)
            v = b.read()
            if v.get("open") != "True":
                row("scale %s" % scale, False, "the window is not open")
                continue
            x0, y0, x1, y1 = b.crop(v)
            k = float(v["screen"].split(",")[2])
            out = [s for s, r in v["spots"].items() if not s.startswith(("row", "take", "who", "name", "mode", "count", "target", "where", "radius", "skill", "equipped", "pause", "hp", "quality", "allowed", "tainted", "unpause", "othersDialog", "othersRow"))
                   and (r[0] < 0 or r[1] < 0 or r[0] + r[2] > b.wide or r[1] + r[3] > b.high)]
            t = 2 * k + 1       # the crop takes two points around the housing
            row("scale %s stands on the screen" % scale, x0 >= -t and y0 >= -t and x1 <= b.wide + t and y1 <= b.high - 35 * k + t and not out, "%s of %dx%d; off the screen: %s" % ([round(n) for n in (x0, y0, x1, y1)], b.wide, b.high, out))
            b.shot("scale_%s" % scale)
    finally:
        b.static("Verse.Prefs", "set_UIScale", was)
        screen(b, *size)


MANY = ["Make_Gun_Revolver", "Make_Gun_BoltActionRifle", "Make_Apparel_FlakVest", "Make_Gun_PumpShotgun", "Make_Gun_MachinePistol"]


def middle(b):
    """The window in the middle of the screen: the act before may have left it in a corner."""
    v = b.read()
    x, y, w, h = [float(n) for n in v["window"].split(",")]
    b.drag((int(x + w * 0.6), int(y + 24)), (int(b.wide / 2 + w * 0.1), int(b.high * 0.42 - h / 2 + 24)))


def worker(b):
    """A bench as in the picture that was picked: Griz makes droid parts, one bill is half done, one is full, one is paused."""
    size = b.wide, b.high
    screen(b, 1600, 1200)
    c, key = b.centre, "parts"
    b.call("jawa/build_batch", ops="FabricationBench:%d,%d" % (c[0] + 12, c[1] - 9), faction="player")
    b.benches[key] = b.call("jawa/list_things", defName="FabricationBench")["things"][-1]["id"]
    b.fill(key, PARTS)
    for x in (11, 13):       # the game counts what stands in a store
        b.call("jawa/build_batch", ops="Shelf:%d,%d" % (c[0] + x, c[1] - 12), faction="player", stuff="Steel")
    b.call("jawa/spawn_batch", ops=";".join("%s:%d,%d,%d" % (d, c[0] + 7 + n, c[1] - 12, k) for n, (d, k) in enumerate(HEAP)))
    b.open(key)
    b.press("row3.lamp")
    b.away()
    b.run(2)
    b.call("jawa/do_bill_now", pawnId=b.people[0], billGiverId=b.benches[key], workGiverDef="DoBillsFabricationBench")
    for _ in range(12):
        b.run(1.5)
        b.open(key)
        v = b.read()
        if b.benches[key] and "Griz" in v.get("worker", ""):
            break
    middle(b)
    b.press("row1.details")
    b.press("copy")
    b.away()
    v = b.read()
    row("who works there", "Griz" in v.get("worker", ""), v.get("worker"))
    print(b.shot("first_bench", b.crop(v)))
    screen(b, *size)


def many(b):
    """Fifteen bills: the room, the time of a frame, the stillness."""
    b.fill("machining", [(MANY[i % 5], ("targetcount", "repeatcount", "forever")[i % 3], i + 1) for i in range(15)])
    b.open("machining")
    b.away()
    time.sleep(0.5)
    v = b.read()
    row("fifteen bills", v.get("bills") == "15", v.get("bills"))
    b.shot("fifteen")
    act(b, "no sixteenth", lambda _: b.press("add"), lambda a, z: (b.read().get("picker") == "False" and len(z) == 15, b.read().get("picker")))
    b.away()
    # the game draws no more frames than the screen shows, so the length of a frame says nothing: the work of its process does
    frames = lambda: int(b.static("UnityEngine.Time", "get_frameCount"))
    got, own = {True: [], False: []}, []
    for i in range(24):
        on = (i + i // 2) % 2 == 0      # on off off on: a slow drift of the machine falls on both
        b.switch(on)
        time.sleep(0.4)
        b.static(SPOTS, "Read", "time")
        f0, c0 = frames(), b.cpu()
        time.sleep(1.5)
        f1, c1 = frames(), b.cpu()
        got[on].append((c1 - c0) / (f1 - f0))
        if on:
            own.append(float(b.read()["ms_a_frame"]))
    b.switch(True)
    ours, theirs = statistics.median(got[True]), statistics.median(got[False])
    row("the work of a frame", ours - theirs < 0.5, "the game with our window %.2f ms, with its own %.2f ms (all threads; spread %.2f and %.2f); our window itself %.3f ms" % (
        ours, theirs, statistics.pstdev(got[True]), statistics.pstdev(got[False]), statistics.median(own)))
    time.sleep(0.5)
    from PIL import Image, ImageChops
    v = b.read()
    pics = [Image.open(b.shot("still_%d" % i, b.crop(v))) for i in range(6)]
    moved = [max(x[1] for x in ImageChops.difference(pics[0], p).getextrema()) for p in pics[1:]]
    row("nothing flickers", max(moved) == 0, "largest change of a pixel in six pictures: %s" % moved)
    b.fill("machining", BENCHES[1][3])


def surgery(b):
    who = b.people[0]
    b.open(None, "ITab_Pawn_Health", who)
    tab = [r for t, r in b.labels() if t == "Operations"]
    if tab:
        k = float(b.read()["screen"].split(",")[2])
        b.press_at(int((tab[0]["x"] + tab[0]["width"] / 2) * k), int((tab[0]["y"] + tab[0]["height"] / 2) * k))
    b.press("small.add")
    act(b, "an operation is added", lambda _: b.press("pick.0", 0.4), lambda a, z: (b.call("jawa/bill_list", thingId=who)["billCount"] == 1, b.call("jawa/bill_list", thingId=who)["billCount"]))
    b.close_dialogs()
    b.away()
    b.shot("surgery")
    v = b.read()
    wide = v["spots"].get("small0.name", [0, 0, 0, 0])[2]
    row("the operation says its name", wide > 110, "%d pixels for the name" % wide)
    row("the operations of a patient", "small.add" in v["spots"] and v.get("errors") == "0", sorted(s for s in v["spots"] if s.startswith("small"))[:8])


def switch(b):
    """The switch itself, off and on again."""
    b.switch(False)
    b.open("machining")
    v = b.read()
    row("off: the game's own window", v.get("open") == "False" and not v["spots"], v.get("open"))
    b.switch(True)
    time.sleep(0.6)
    row("on: ours comes back at once", b.read().get("open") == "True", b.read().get("open"))


def settings(b):
    """The switch in Mod Settings, pressed twice."""
    get = lambda: str(b.call("jawa/mod_settings_field", typeName="RimUtinni.MenuShell.MenuShellSettings", action="get", field="benchWindow"))
    now = lambda: bool(re.search(r"'(value|after|current)': (True|'[Tt]rue')", get()))
    b.switch(True)
    b.call("rimworld/open_mod_settings", modId="mandrake.rut.menushell")
    time.sleep(0.6)
    at = [r for t, r in b.labels() if "bench" in t.lower()]
    if not at:
        raise LookupError("no switch with the word bench in Mod Settings")
    k = float(b.read()["screen"].split(",")[2])
    seen = [now()]
    for _ in range(2):
        b.press_at(int((at[0]["x"] + 40) * k), int((at[0]["y"] + at[0]["height"] / 2) * k))
        seen.append(now())
    b.away()
    b.shot("mod_settings")
    b.close_dialogs()
    row("the switch in Mod Settings", seen == [True, False, True], seen)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--do", default="acts,benches,scales,many,surgery,switch")
    a.add_argument("--red", action="store_true")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    os.makedirs(a.pictures, exist_ok=True)
    try:
        with G.Game(folder=a.pictures) as g:
            b = Bench(g, G, a.game, os.path.abspath(a.pictures))
            prior = "True" in str(b.call("jawa/mod_settings_field", typeName="RimUtinni.MenuShell.MenuShellSettings", action="get", field="benchWindow").get("value"))
            put = b.switch
            try:
                b.stage()
                b.switch(not a.red)
                if a.red:
                    b.switch = lambda on: None
                for what in a.do.split(","):
                    try:
                        globals()[what](b)
                    except (G.GameSays, LookupError) as e:
                        row(what, False if isinstance(e, LookupError) else None, e)
                b.static(SPOTS, "Read", "off")
            finally:
                put(prior)
    except G.GameSays as e:
        row("the game", None, e)
    bad = [r for r, _ in ROWS if r != "PASS"]
    print("%d rows, %d passed, %d failed, %d not measured" % (len(ROWS), len(ROWS) - len(bad), bad.count("FAIL"), bad.count("UNMEASURED")))
    return 1 if "FAIL" in bad else 2 if bad or not ROWS else 0


if __name__ == "__main__":
    sys.exit(main())
