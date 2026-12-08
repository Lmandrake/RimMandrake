#!/usr/bin/env python3
"""selftest_screenshot_timeout_names_render_state.py - a screenshot that times out on RimWorld 1.7 comes back from
rimbridge_client with the window's render state and the named reason it draws no frames
(RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH). No socket: RimBridge._request is replaced per case.

The instance: Steve1 and Steve2 answered rimworld/screenshot_cell_rect 'Timed out waiting for RimWorld to finish writing
the screenshot file' in 39 FlowWorks/Pyrelands rows (2026-12-05..07), each recorded COULD NOT LOOK with no cause. On 1.7
(Waylith) a window that does not present (minimized, session locked, console display off, cloaked) runs the game update
but renders nothing, and a screenshot is written only from a rendered frame. jawa/render_state reads which.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="st_selftest_shot_render_state_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["TMPDIR"] = tempfile.tempdir = _TMP
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(_TMP, "bridge_calls.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = ""
os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(_TMP, "no_driver_lock.json")   # a real holder must not redden this
os.environ.pop("RIMBRIDGE_CALL_DEADLINE", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rimbridge_client as C  # noqa: E402

FAILS = []
SENT = []
TIMEOUT = {"success": False, "message": "Timed out waiting for RimWorld to finish writing the screenshot file.",
           "expectedPath": "D:\\x\\Screenshots\\a.png"}
# the existing companion read (JawaBenchRenderGuard.cs, jawa/render_state action=read)
LOCKED = {"success": True, "action": "read", "waylith": True, "shouldPresent": False, "isOccluded": True,
          "surfaceWidth": 1280, "surfaceHeight": 720, "windowState": "Normal", "displayOff": False, "sessionLocked": True,
          "readError": None, "guard": {"installed": True, "on": True}}
DARK = dict(LOCKED, sessionLocked=False, displayOff=True, guard={"installed": True, "on": False})
MINI = dict(LOCKED, sessionLocked=False, windowState="Minimized", surfaceWidth=0, surfaceHeight=0)
CLOAK = dict(LOCKED, sessionLocked=False)
SHOWN = dict(LOCKED, shouldPresent=True, isOccluded=False, sessionLocked=False)


def check(ok, msg, detail=""):
    print("%-5s %s%s" % ("ok" if ok else "FAIL", msg, ("  -- %s" % detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(msg)


def run(tool, shot_reply, state_reply):
    """One screenshot call through RimBridge.call; jawa/render_state answers state_reply (an Exception is raised).
    -> (the reply dict, the tool names sent)."""
    b = C.RimBridge(token="t", timeout=30.0)
    sent = []

    def req(method, p=None):
        name = (p or {}).get("name")
        sent.append(name)
        SENT.append((name, (p or {}).get("arguments")))
        if name == "jawa/render_state":
            if isinstance(state_reply, Exception):
                raise state_reply
            return {"content": [{"type": "text", "text": json.dumps(state_reply)}]}
        return {"content": [{"type": "text", "text": json.dumps(shot_reply)}]}
    b._request = req
    b.check_params = lambda tool, params: []
    return C._reply_dict(b.call(tool, {"x": 1, "z": 1, "width": 4, "height": 4}, check=False))[0], sent


r, sent = run("rimworld/screenshot_cell_rect", TIMEOUT, LOCKED)
check(isinstance(r.get("renderState"), dict) and r["renderState"].get("sessionLocked") is True,
      "a 1.7 screenshot timeout carries the window's render state", r)
check(("jawa/render_state", {"action": "read"}) in SENT, "the read asks jawa/render_state for action=read", SENT)
check("session locked" in str(r.get("message")) and "draws no frames" in str(r.get("message")),
      "the message names why the window draws no frames", r.get("message"))
check(r.get("success") is False, "the reply stays a failure (a named cause is not a capture)", r.get("success"))

r, _ = run("rimworld/take_screenshot", TIMEOUT, LOCKED)
check("session locked" in str(r.get("message")), "rimworld/take_screenshot gets the same diagnosis", r.get("message"))

for state, word in ((DARK, "console display off, render guard off"), (MINI, "minimized"),
                    (CLOAK, "cause unread")):
    r, _ = run("rimworld/screenshot_cell_rect", TIMEOUT, state)
    check(word in str(r.get("message")), "the message names '%s'" % word, r.get("message"))

r, _ = run("rimworld/screenshot_cell_rect", TIMEOUT, SHOWN)
check("presents frames" in str(r.get("message")) and r.get("renderState", {}).get("shouldPresent") is True,
      "foil: a window that presents says so: the cause is not occlusion", r.get("message"))

r, _ = run("rimworld/screenshot_cell_rect", TIMEOUT, {"success": False, "message": "Unknown tool jawa/render_state"})
check("render state unread" in str(r.get("message")) and "Unknown tool" in str(r.get("message")),
      "foil: a companion without jawa/render_state: the message says the state is unread, and why", r.get("message"))

r, _ = run("rimworld/screenshot_cell_rect", TIMEOUT, C.RimBridgeError("jawa/render_state failed: boom"))
check("render state unread" in str(r.get("message")) and r.get("success") is False,
      "foil: a render_state call that raises leaves the original failure, marked unread", r.get("message"))

ok_shot = {"success": True, "path": "D:\\x\\a.png"}
r, sent = run("rimworld/screenshot_cell_rect", ok_shot, LOCKED)
check(r == ok_shot and "jawa/render_state" not in sent, "a capture that succeeded is untouched and costs no extra call",
      (r, sent))
other = {"success": False, "message": "No current map."}
r, sent = run("rimworld/screenshot_cell_rect", other, LOCKED)
check(r == other and "jawa/render_state" not in sent, "another screenshot failure is untouched", (r, sent))

print("PASS" if not FAILS else "FAIL: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
