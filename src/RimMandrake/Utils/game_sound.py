#!/usr/bin/env python3
"""game_sound.py - the volumes of one running game, set and read back through the bridge. The hands of launch_behind.py.

    python.exe game_sound.py read|on|off        the game that this environment names (game_instance.env)
    python.exe game_sound.py front PID [S]      wait up to S seconds until a window of PID is the foreground window

launch_behind.py decides when a game may be heard (shown, silence, follow) and is the only caller. This file runs in
Windows Python: the bridge listens on the Windows loopback, and the foreground window is a Windows reading.

The volumes are Verse.Prefs' own (jawa/static_call on set_VolumeMaster and its sisters). A setter applies at once and writes no
file: Prefs.xml keeps its 0, so a game that dies in a walk starts silent. Music is 0 in both states.
The last line of stdout is one JSON object: {"ok", "mode", "before", "after", "why"}, or {"front": "FRONT|NOT YET|GONE"}.
Exit 0 the volumes read back as asked (or FRONT), 1 they do not, 2 could not look.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

NAMES = ("Master", "Game", "Music", "Ambient", "UI")
MASTER_ON = 0.8         # the game's own default (PrefsData.volumeMaster)


def wanted(mode, have):
    """-> [(volume, value)] in the order to set them. Music goes to 0 before the master opens, and the master closes
    first. A game, ambient or UI volume that is above 0 is his own choice in the options and stays."""
    if mode == "off":
        todo = [("Master", 0.0), ("Music", 0.0)]
    elif mode == "on":
        todo = [("Music", 0.0)] + [(n, 1.0) for n in ("Game", "Ambient", "UI") if have[n] <= 0]
        todo += [("Master", MASTER_ON)] if have["Master"] <= 0 else []
    else:
        todo = []
    return [(n, v) for n, v in todo if have[n] != v]


def as_asked(mode, now):
    """Do the volumes read back as `mode` asks? A read asks nothing."""
    if mode == "read":
        return True
    if now["Music"] != 0:
        return False
    return now["Master"] == 0 if mode == "off" else all(now[n] > 0 for n in NAMES if n != "Music")


def drive(mode, call):
    """call(method, args) -> the reply of one static call on Verse.Prefs. -> the JSON object of this file's last line."""
    def read_volume(n):
        r = call("get_Volume" + n, "")
        if not (isinstance(r, dict) and r.get("success")):
            raise ValueError("Prefs.Volume%s does not read: %s" % (n, (r or {}).get("error") or r))
        return float(str(r["result"]).replace(",", "."))

    def read():
        return {n: read_volume(n) for n in NAMES}

    before = read()
    said = []
    for n, v in wanted(mode, before):
        if mode == "on" and n == "Master" and read_volume("Music") != 0:
            said.append("VolumeMusic did not read back as 0")
            break
        r = call("set_Volume" + n, "%g" % v)
        if not (isinstance(r, dict) and r.get("success")):
            said.append("Volume%s not set: %s" % (n, (r or {}).get("error") or r))
            if mode == "on":
                break           # a music that did not close must not meet an open master
    after = read()
    return {"ok": as_asked(mode, after), "mode": mode, "before": before, "after": after, "why": "; ".join(said)}


def on_bridge(mode):
    import rimbridge_client as C
    host, port, token = C.resolve_endpoint()[:3]
    with C.RimBridge(host, port, token) as rb:
        return drive(mode, lambda method, args: C._reply_dict(rb.call(
            "jawa/static_call", {"type": "Verse.Prefs", "method": method, "args": args}))[0])


def front(pid, seconds):
    """-> FRONT as soon as the foreground window is of process `pid`, GONE when that process has ended, else NOT YET."""
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    k.OpenProcess.restype = wintypes.HANDLE
    k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    proc = k.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
    if not proc:
        return "GONE"
    end = time.time() + seconds
    while True:
        got = wintypes.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(got))
        if got.value == pid:
            return "FRONT"
        if k.WaitForSingleObject(proc, 0) == 0:
            return "GONE"
        if time.time() >= end:
            return "NOT YET"
        time.sleep(0.25)


def main(argv):
    if len(argv) >= 2 and argv[0] == "front":
        got = front(int(argv[1]), float(argv[2]) if len(argv) > 2 else 0)
        print(json.dumps({"front": got}))
        return 0 if got == "FRONT" else 1
    if len(argv) != 1 or argv[0] not in ("read", "on", "off"):
        sys.stderr.write(__doc__)
        return 2
    try:
        doc = on_bridge(argv[0])
    except Exception as e:      # noqa: BLE001 - every cause ends in the one line that the caller reads
        print(json.dumps({"ok": False, "mode": argv[0], "why": "COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)}))
        return 2
    print(json.dumps(doc))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
