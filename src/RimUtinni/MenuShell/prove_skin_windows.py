#!/usr/bin/env python3
r"""prove_skin_windows.py: pictures of a dozen windows with the interface skin on and off, and the time of a frame.

Run from this folder with the Windows Python of the machine, under the hold and the environment of one game
(game_instance.py env <Game>), with the Menu Shell in the mod list:

    python.exe prove_skin_windows.py --tag NAME [--scale 0.75] [--off] [--only trade,bills] [--frames]

--off takes the same windows with the game's own look (the before picture) and switches the skin on again at the end.
--scale sets the interface scale for the run and puts the old one back. --frames measures the time of a frame with the
skin on and off in turn, twelve times each, with the frame limit away, over an open window; it needs no picture. The
processor time of a frame stands beside it: a limit of the screen that stays would hide a slower frame, never its work.
Each picture goes to the game's Screenshots folder as skin_<tag>_<name>.png. One row for each window: PASS when the window
was open, UNMEASURED with the cause when it did not open. Exit 0 all rows passed, 3 a window could not be looked at.
It changes a map: it starts a quick test map when none is loaded. Never run it in a game that holds work.
"""
import argparse
import ctypes
import json
import os
import re
import statistics
import sys
import time
from ctypes import wintypes

sys.path.insert(0, os.path.join("..", "..", "RimMandrake", "Utils"))
ROWS = []
NAMES = ["menu", "options", "settings", "map", "inspect", "gear", "architect", "work", "assign", "research", "bills", "trade", "letter", "menu_of_orders",
         "droids", "ideos", "history"]
# What stands on the window stack when the window is open. Danger guarded: a call that says "done" and opened nothing
# (the orders menu, 2026-12-31) passes as a picture of the empty map.
WANTED = {"options": "Dialog_Options", "settings": "Dialog_ModSettings", "inspect": "MainTabWindow_Inspect", "gear": "MainTabWindow_Inspect",
          "bills": "MainTabWindow_Inspect", "architect": "MainTabWindow_Architect", "work": "MainTabWindow_Work", "assign": "MainTabWindow_Assign",
          "research": "MainTabWindow_Research", "trade": "Dialog_Trade", "letter": "Dialog_NodeTree", "menu_of_orders": "FloatMenu",
          "droids": "MainTabWindow_Droids", "ideos": "MainTabWindow_Ideos", "history": "MainTabWindow_History"}


def row(name, result, **ev):
    ROWS.append((name, result))
    print("%s %s  %s" % (result, name, json.dumps(ev, default=str)[:400]), flush=True)


class Game:
    def __init__(self, tag):
        import rimbridge_client as rb
        host, port, token = rb.resolve_endpoint()
        self.s = rb.RimBridge(host=host, port=port, token=token, timeout=300.0)
        self.s.connect()
        self.tag = tag

    def call(self, tool, **p):
        r = self.s.call(tool, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        return r if isinstance(r, dict) else {"result": r}

    def static(self, type_, method, args=None):
        p = {"type": type_, "method": method}
        if args is not None:
            p["args"] = args
        return self.call("jawa/static_call", **p)

    def proof(self, args="read"):
        text = str(self.static("RimUtinni.MenuShell.SkinReach", "Proof", args).get("result") or "")
        return dict(re.findall(r"(\w+)=(\S+)", text))

    def windows(self):
        r = self.call("jawa/window_list_close", action="list")
        return [str(w.get("type") or w.get("typeName") or w) for w in (r.get("windows") or [])]

    def close_all(self):
        open_ = self.windows()
        if any("MainTabWindow" in w and "Inspect" not in w for w in open_):
            self.call("rimworld/close_main_tab")
        for w in open_:
            if not re.search(r"Immediate|MainTabWindow", w):
                self.call("jawa/window_list_close", action="close", typeName=w.split(".")[-1], closeAll=True)
        self.call("rimworld/clear_selection")

    def shot(self, name):
        self.static("Verse.Messages", "Clear")
        time.sleep(0.6)
        self.call("jawa/take_screenshot", fileName="skin_%s_%s" % (self.tag, name))
        time.sleep(0.6)


def stage(g):
    """People, a bench with bills and a trader beside the middle of a quick test map. -> what the windows need."""
    have = {}
    info = g.call("jawa/map_info")
    if not info.get("success"):
        r = g.call("rimworld/start_debug_game_ready", readiness="visual", timeoutMs=300000)
        if not r.get("success"):
            return {"error": "no quick test map: %s" % str(r)[:200]}
        info = g.call("jawa/map_info")
    g.call("rimworld/pause_game", pause=True)
    size = info.get("size") or {}
    cx, cz = int(size.get("x", 250)) // 2, int(size.get("z", 250)) // 2
    g.call("jawa/clear_area", rect="%d,%d,%d,%d" % (cx - 10, cz - 10, 21, 21), dryRun=False)
    people = []
    known = g.call("rimworld/list_colonists")
    people = [p.get("pawnId") or p.get("id") for p in (known.get("colonists") or known.get("pawns") or [])][:6]
    for i in range(len(people), 6):
        r = g.call("jawa/spawn_pawn", kindDef="Colonist", x=cx - 6 + 2 * i, z=cz - 4, faction="player", count=1)
        people += [p.get("id") for p in (r.get("pawns") or []) if p.get("id")]
    have["people"] = people
    g.call("jawa/build_batch", ops="TableMachining:%d,%d" % (cx, cz + 4), stuff="Steel", faction="player")
    found = g.call("jawa/list_things", defName="TableMachining").get("things") or []
    have["bench"] = (found[0].get("id") or found[0].get("thingId")) if found else None
    for recipe, mode in (("Make_Gun_Revolver", "forever"), ("Make_Gun_BoltActionRifle", "targetcount"), ("Make_Apparel_FlakVest", "repeatcount"),
                         ("Make_Gun_PumpShotgun", "repeatcount")):
        if have["bench"]:
            g.call("jawa/bill_add", giverId=have["bench"], recipe=recipe, repeatMode=mode)
    have["centre"] = (cx, cz)
    g.call("rimworld/jump_camera_to_cell", x=cx, z=cz)
    return have


def open_window(g, name, have):
    """Opens one window. -> None, or why it did not open."""
    def ok(r):
        return None if r.get("success") else str(r)[:200]

    def tab(d):
        return ok(g.call("rimworld/open_main_tab", mainTabId=d))

    def inspect_tab(short):
        tabs = g.call("rimworld/list_inspect_tabs").get("tabs") or []
        found = [t["inspectTabId"] for t in tabs if t.get("shortType") == short]
        return ok(g.call("rimworld/open_inspect_tab", inspectTabId=found[0])) if found else "no %s among %s" % (short, [t.get("shortType") for t in tabs])
    people, (cx, cz) = have.get("people") or [None], have.get("centre") or (0, 0)
    if name == "map":
        return None
    if name == "options":
        return ok(g.call("rimworld/open_window_by_type", windowType="RimWorld.Dialog_Options"))
    if name == "settings":
        return ok(g.call("rimworld/open_mod_settings", modId="mandrake.rut.menushell"))
    if name in ("inspect", "gear"):
        why = ok(g.call("jawa/select_things", ids=people[0]))
        if why is None and name == "gear":
            why = inspect_tab("ITab_Pawn_Gear")
        return why
    if name == "bills":
        why = ok(g.call("jawa/select_things", ids=have.get("bench")))
        return why or inspect_tab("ITab_Bills")
    if name == "trade":
        return open_trade(g, have)
    if name == "letter":
        g.call("jawa/send_letter", label="Raiders sighted", text="Six raiders of the Blind Eye come from the north on speeders.\n\nThey carry ion "
               "pistols and two heavy blasters. They will reach the sandcrawler before dusk.", letterDef="ThreatBig")
        letters = [x for x in g.call("rimworld/list_letters").get("letters") or [] if "Raiders sighted" in str(x)]
        return ok(g.call("rimworld/open_letter", letterId=letters[-1].get("letterId") or letters[-1].get("id"))) if letters else "no such letter in the stack"
    if name == "menu_of_orders":
        g.call("jawa/select_things", ids=people[0])
        return ok(g.call("rimworld/open_context_menu", x=cx - 2, z=cz, button="right"))
    return tab({"architect": "Architect", "work": "Work", "assign": "Assign", "research": "Research", "droids": "RSW_DW_Droids", "ideos": "Ideos",
                "history": "History"}[name])


def not_open(g, name, why):
    """-> why the window `name` is not open, or None; `why` is what open_window answered. The map wants no window."""
    if why is None and name in WANTED:
        open_ = g.windows()
        if not any(WANTED[name] in w for w in open_):
            why = "no %s among the open windows %s" % (WANTED[name], open_)
    return why


def open_trade(g, have):
    cx, cz = have["centre"]
    r = g.call("jawa/spawn_pawn", kindDef="Villager", x=cx + 6, z=cz, faction="OutlanderCivil", count=1)
    trader = ((r.get("pawns") or [{}])[0]).get("id")
    if not trader:
        return "no trader: %s" % str(r)[:160]
    made = g.static("RimMandrake.StarWars.Droidworks.DroidworksProofs", "MakeTrader", trader)
    if not str(made.get("result")).startswith("OK"):
        return "no trader's goods: %s" % str(made)[:160]
    g.call("jawa/spawn_batch", ops="Silver:%d,%d,500;MealSimple:%d,%d,20;WoodLog:%d,%d,75" % (cx - 2, cz, cx - 3, cz, cx - 4, cz))
    for who in have["people"]:
        told = g.call("jawa/ordered_job", pawnId=who, jobDef="TradeWithPawn", targetAId=trader, waitTicks=0)
        g.call("rimworld/set_time_speed", speed="Normal")
        for _ in range(16):                                  # the walk is a few cells: 8 s, then the next colonist
            time.sleep(0.5)
            if any("Dialog_Trade" in w for w in g.windows()):
                return None
        g.call("rimworld/pause_game", pause=True)
    return "no colonist opened the trade: %s" % str(told)[:200]


def frames(g):
    """The time of a frame in ms with the skin on and off in turn. The frame limit is away, and both are put back."""
    unity = "UnityEngine."

    def read(type_, method):
        return float(re.sub(r"[^0-9.eE+-]", "", str(g.static(unity + type_, method).get("result"))))
    vsync, target = read("QualitySettings", "get_vSyncCount"), read("Application", "get_targetFrameRate")
    g.static(unity + "QualitySettings", "set_vSyncCount", "0")
    g.static(unity + "Application", "set_targetFrameRate", "-1")
    got = {"on": [], "off": []}
    work = {"on": [], "off": []}
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    game = kernel.OpenProcess(0x1000, False, int(float(re.sub(r"[^0-9]", "", str(g.static("System.Environment", "get_ProcessId").get("result"))))))

    def spent():
        """The processor time of the game so far in ms, all its threads."""
        t = [wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(wintypes.HANDLE(game), *map(ctypes.byref, t)):
            raise OSError("the game's processor time could not be read")
        return sum((x.dwHighDateTime << 32) + x.dwLowDateTime for x in t[2:]) / 1e4
    try:
        for i in range(24):
            look = ("on", "off")[(i + i // 2) % 2]      # on off off on: a slow drift of the machine falls on both
            g.proof(look)
            time.sleep(0.15)
            f0, t0 = read("Time", "get_frameCount"), read("Time", "get_realtimeSinceStartup")
            c0 = spent()
            time.sleep(0.8)
            c1 = spent()
            f1, t1 = read("Time", "get_frameCount"), read("Time", "get_realtimeSinceStartup")
            got[look].append(1000.0 * (t1 - t0) / (f1 - f0))
            work[look].append((c1 - c0) / (f1 - f0))
    finally:
        g.proof("on")
        g.static(unity + "QualitySettings", "set_vSyncCount", str(int(vsync)))
        g.static(unity + "Application", "set_targetFrameRate", str(int(target)))
    return got, work


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--scale", type=float)
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--frames", action="store_true")
    a = ap.parse_args()
    g = Game(a.tag)
    names = [n for n in a.only.split(",") if n] or ([] if a.frames else NAMES)
    was = str(g.static("Verse.Prefs", "get_UIScale").get("result"))
    if a.scale:
        g.static("Verse.Prefs", "set_UIScale", str(a.scale))
    g.proof("off" if a.off else "on")
    try:
        if "menu" in names:
            names.remove("menu")
            if not g.call("jawa/map_info").get("success"):
                g.close_all()
                g.shot("menu")
                row("menu", "PASS")
        have = stage(g)
        if have.get("error"):
            row("stage", "UNMEASURED", cause=have["error"])
            return 3
        for n in names:
            g.close_all()
            why = open_window(g, n, have)
            time.sleep(0.3)
            why = not_open(g, n, why)
            g.shot(n)
            row(n, "UNMEASURED" if why else "PASS", **({"cause": why} if why else {}))
        if a.frames:
            for where in ("map", "research"):
                g.close_all()
                why = open_window(g, where, have)
                time.sleep(0.3)
                why = not_open(g, where, why)
                kinds = ("frame_time_", "processor_time_of_a_frame_")
                if why:      # a time of the bare map must not pass as the time of this window
                    for what in kinds:
                        row(what + where, "UNMEASURED", cause=why)
                    continue
                for what, got in zip(kinds, frames(g)):
                    pairs = sorted(x - y for x, y in zip(got["on"], got["off"]))      # neighbours in time: the machine's drift falls out
                    row(what + where, "PASS", on_ms=round(statistics.median(got["on"]), 2), off_ms=round(statistics.median(got["off"]), 2),
                        more_ms_median_of_pairs=round(statistics.median(pairs), 2),
                        middle_half_of_pairs=[round(pairs[len(pairs) // 4], 2), round(pairs[-1 - len(pairs) // 4], 2)], pairs=len(pairs))
        g.close_all()
    finally:
        g.proof("on")
        if a.scale:
            g.static("Verse.Prefs", "set_UIScale", was)
    print("interface scale was %s, this run %s; %d rows, %d passed" % (was, a.scale or was, len(ROWS), sum(r == "PASS" for _n, r in ROWS)))
    return 0 if ROWS and all(r == "PASS" for _n, r in ROWS) else 3


if __name__ == "__main__":
    sys.exit(main())
