"""prove_render_state.py - live test of RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH, both ways.

On RimWorld 1.7 (Waylith) a screenshot is written only from a rendered frame, and a window that does not present
renders nothing; rimworld/screenshot_cell_rect then answers 'Timed out waiting for RimWorld to finish writing the
screenshot file'. rimbridge_client adds the window's render state (jawa/render_state action=read) and the named reason.
On a loaded throwaway game, paused:
  1. control: jawa/render_state reads shouldPresent=true, and a capture writes its file;
  2. planted fault: the render guard off and a simulated console display off (jawa/render_state action=off, then
     simulate_display_off: the Win32Window.UpdateOcclusion path, no physical monitor change); the capture fails and
     its message names 'console display off, render guard off';
  3. the display-off state is cleared and the guard is turned back on; a capture writes its file again.
Kind A: one valid run decides. Exit 0 green, 1 red, 2 the stage could not be set.
Run with Windows python, the game picked by RM_GAME_INSTANCE:
  python.exe src\\RimMandrake\\bridgetools\\prove_render_state.py
"""
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "Utils"))
import rimbridge_client as rb  # noqa: E402

h, p, t = rb.resolve_endpoint()
S = rb.RimBridge(host=h, port=p, token=t, timeout=180.0)
S.connect()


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
    print("%-4s %-62s %s" % ("PASS" if good else "FAIL", name, str(detail)[:500]))


def shot(name):
    r = call("rimworld/screenshot_cell_rect", x=100, z=100, width=12, height=12, fileName=name)
    path = r.get("path")
    return r, bool(r.get("success") is True and path and os.path.isfile(path) and os.path.getsize(path) > 0)


_until = time.time() + 900          # the deadline guards a game that never finishes its map (measured load ~60 s)
while (call("rimworld/get_ui_state") or {}).get("programState") != "Playing" and time.time() < _until:
    time.sleep(3)
if call("jawa/map_info").get("mapId") is None:
    stage_fail("no current map", call("jawa/map_info"))
call("jawa/set_game_speed", speed="Paused")

rs = call("jawa/render_state", action="read")
if rs.get("success") is not True or rs.get("waylith") is not True:
    stage_fail("jawa/render_state read on a 1.7 game", rs)
check("control: render_state reads shouldPresent", rs.get("shouldPresent") is True, rs)
r, wrote = shot("render_state_control")
check("control: a capture writes its file", wrote, r)

try:
    off = call("jawa/render_state", action="off")
    dark = call("jawa/render_state", action="simulate_display_off")
    if dark.get("shouldPresent") is not False:
        stage_fail("plant a display-off occlusion", (off, dark))
    r, wrote = shot("render_state_display_off")
    msg = str(r.get("message") or r.get("error"))
    check("display off: the capture fails and names its cause (not a bare timeout)",
          r.get("success") is False and not wrote
          and "console display off, render guard off" in msg and "draws no frames" in msg, msg)
    check("display off: the reply carries the render state",
          (r.get("renderState") or {}).get("displayOff") is True, r.get("renderState"))
finally:
    call("jawa/render_state", action="clear_display_off")
    back = call("jawa/render_state", action="on")
check("cleared: render_state reads shouldPresent again", back.get("shouldPresent") is True, back)
time.sleep(1)
r, wrote = shot("render_state_restored")
check("cleared: a capture writes its file", wrote, r)
print("GREEN" if ok else "RED")
sys.exit(0 if ok else 1)
