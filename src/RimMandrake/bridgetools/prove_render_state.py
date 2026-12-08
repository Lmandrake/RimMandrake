"""prove_render_state.py - live test of RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH, both ways.

On RimWorld 1.7 (Waylith) a screenshot is written only from a rendered frame, and a window that does not present
(minimized, session locked, console display off, cloaked) renders nothing. On a loaded throwaway game, paused:
  1. jawa/render_state reads presenting=true, and rimworld/screenshot_cell_rect writes its file (the control);
  2. the game window is minimized WITHOUT activation (ShowWindow SW_SHOWMINNOACTIVE, by the pid render_state gives);
     jawa/render_state reads presenting=false with reason 'minimized', and rimworld/screenshot_cell_rect, called through
     rimbridge_client, fails with a message that names 'minimized' (the planted fault: the cause is named, not void);
  3. the window is shown again without activation (SW_SHOWNOACTIVATE); render_state reads presenting=true again and a
     capture writes its file.
The window is never focused and never made fullscreen. Kind A: one valid run decides.
Exit 0 green, 1 red, 2 the stage could not be set.
Run with Windows python, the game picked by RM_GAME_INSTANCE:
  python.exe src\\RimMandrake\\bridgetools\\prove_render_state.py
"""
import ctypes
import ctypes.wintypes as W
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "Utils"))
import rimbridge_client as rb  # noqa: E402

h, p, t = rb.resolve_endpoint()
S = rb.RimBridge(host=h, port=p, token=t, timeout=180.0)
S.connect()
U = ctypes.windll.user32
SW_SHOWMINNOACTIVE, SW_SHOWNOACTIVATE = 7, 4


def call(tool, **kw):
    try:
        return rb._reply_dict(S.call(tool, kw))[0] or {}
    except rb.RimBridgeError as e:
        return {"success": False, "error": str(e)}


def stage_fail(what, r):
    print("STAGE %s: %s" % (what, str(r)[:400]))
    sys.exit(2)


ok = True


def check(name, good, detail):
    global ok
    ok &= bool(good)
    print("%-4s %-62s %s" % ("PASS" if good else "FAIL", name, str(detail)[:400]))


def windows_of(pid):
    found = []
    proto = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)

    def each(hwnd, _):
        owner = W.DWORD()
        U.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and U.IsWindowVisible(hwnd) and not U.GetWindow(hwnd, 4):   # GW_OWNER: a top window
            found.append(hwnd)
        return True
    U.EnumWindows(proto(each), 0)
    return found


def shot(name):
    r = call("rimworld/screenshot_cell_rect", x=100, z=100, width=12, height=12, fileName=name)
    path = r.get("path")
    return r, bool(r.get("success") is True and path and os.path.isfile(path) and os.path.getsize(path) > 0)


def wait_state(want, limit=20.0):
    until, rs = time.time() + limit, {}
    while time.time() < until:
        rs = call("jawa/render_state")
        if rs.get("presenting") is want:
            return rs
        time.sleep(0.5)
    return rs


_until = time.time() + 900          # the deadline guards a game that never finishes its map (measured load ~60 s)
while (call("rimworld/get_ui_state") or {}).get("programState") != "Playing" and time.time() < _until:
    time.sleep(3)
if call("jawa/map_info").get("mapId") is None:
    stage_fail("no current map", call("jawa/map_info"))
call("jawa/set_game_speed", speed="Paused")

rs = call("jawa/render_state")
if rs.get("success") is not True or rs.get("engine") != "waylith" or not rs.get("pid"):
    stage_fail("jawa/render_state on a 1.7 game", rs)
wins = windows_of(int(rs["pid"]))
if len(wins) != 1:
    stage_fail("one top window of pid %s" % rs["pid"], wins)
hwnd = wins[0]
check("control: render_state reads presenting", rs.get("presenting") is True and not rs.get("reasons"), rs)
r, wrote = shot("render_state_control")
check("control: a capture writes its file", wrote, r)

U.ShowWindow(hwnd, SW_SHOWMINNOACTIVE)
try:
    rs = wait_state(False)
    check("minimized: render_state reads presenting=false, reason minimized",
          rs.get("presenting") is False and "minimized" in (rs.get("reasons") or []), rs)
    r, wrote = shot("render_state_minimized")
    msg = str(r.get("message") or r.get("error"))
    check("minimized: the capture fails and names 'minimized' (not a bare timeout)",
          not wrote and "minimized" in msg and "draws no frames" in msg, msg)
finally:
    U.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
rs = wait_state(True)
check("restored: render_state reads presenting again", rs.get("presenting") is True, rs)
r, wrote = shot("render_state_restored")
check("restored: a capture writes its file", wrote, r)
print("GREEN" if ok else "RED")
sys.exit(0 if ok else 1)
