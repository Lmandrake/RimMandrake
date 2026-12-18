#!/usr/bin/env python3
"""game_ready.py - get a playable game from any state: `debug` (fresh debug colony) or `load <saveName>`.

Does: reads rimworld/get_ui_state; a loaded game (programState Playing) is sent to the main menu and waited on until
Entry; then rimworld/start_debug_game_ready (debug) or rimworld/load_game_ready (load) and a wait until Playing.
Success prints one JSON line {ok, from_state, steps[], seconds}; any failure prints `FAIL: <step>: <reason> (last state X)`
and exits 1. Runs under Windows Python (the bridge binds Windows loopback). The bridge is injectable: run(call, argv).
Page: design/specs/2026-12-17-game-ready-overlay/boundary.md
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

POLL_S = 2.0
MENU_WAIT_S = 120.0       # live_site.menu_site waits 120 s for Entry after go_to_main_menu
MOD_HINT_RE = re.compile(r"(?=.*\bmods?\b)(?=.*(missing|compat|mismatch|not loaded|version))", re.I | re.S)
MOD_HINT = "retry with --ignore-mod-compat (bridge param ignoreModCompatibility:true)"


class Fail(Exception):
    pass


def unwrap(r):
    """A tool reply -> dict: an MCP-style {"content":[{"text": json}]} envelope is opened (as live_site.reply does)."""
    if isinstance(r, dict) and isinstance(r.get("content"), list) and r["content"]:
        try:
            r = json.loads(r["content"][0].get("text") or "")
        except (ValueError, AttributeError, TypeError):
            return {}
    return r if isinstance(r, dict) else {}


def _refusal(d):
    if d.get("success") is False or d.get("ok") is False or d.get("error"):
        return str(d.get("message") or d.get("error") or d)
    return None


def _state(call):
    d = unwrap(call("rimworld/get_ui_state", {}))
    return d.get("programState") or "unknown"


def _poll(call, want, budget, sleep, clock):
    end = clock() + budget
    last = "unknown"
    while True:
        try:
            last = _state(call)
        except Exception as e:  # noqa: BLE001 - the connection may drop while a map generates
            last = "unreadable (%s)" % e
        if last == want:
            return last, True
        if clock() >= end:
            return last, False
        sleep(POLL_S)


def _go(call, mode, a, sleep, clock):
    steps = []
    t0 = clock()
    try:
        start = _state(call)
    except Exception as e:  # noqa: BLE001
        raise Fail("get_ui_state: %s (last state unknown)" % e)
    steps.append("get_ui_state=%s" % start)
    if start == "Playing":
        try:
            call("rimworld/go_to_main_menu", {})
        except Exception as e:  # noqa: BLE001
            raise Fail("go_to_main_menu: %s (last state %s)" % (e, start))
        steps.append("go_to_main_menu")
        last, ok = _poll(call, "Entry", MENU_WAIT_S, sleep, clock)
        if not ok:
            raise Fail("wait Entry: never reached the main menu in %ds (last state %s)" % (MENU_WAIT_S, last))
        steps.append("Entry")
    budget = a.timeout
    if mode == "debug":
        tool = "rimworld/start_debug_game_ready"
        params = {"timeoutMs": int(budget * 1000), "readiness": "mapData", "pauseIfNeeded": True}
    else:
        tool = "rimworld/load_game_ready"
        params = {"saveName": a.save, "timeoutMs": int(budget * 1000)}
        if a.ignore_mod_compat:
            params["ignoreModCompatibility"] = True
    try:
        d = unwrap(call(tool, params))
        why = _refusal(d)
    except Exception as e:  # noqa: BLE001 - a map generating may drop the connection; the poll below decides
        d, why = {}, None
        steps.append("%s ended: %s" % (tool, e))
    if why:
        hint = ""
        if mode == "load" and MOD_HINT_RE.search(why) and not a.ignore_mod_compat:
            hint = " -- " + MOD_HINT
        raise Fail("%s refused: %s (last state %s)%s" % (tool, why, _state_safe(call), hint))
    steps.append(tool)
    last, ok = _poll(call, "Playing", budget, sleep, clock)
    if not ok:
        raise Fail("wait Playing: not Playing in %ds after %s (last state %s)" % (budget, tool, last))
    steps.append("Playing")
    return {"ok": True, "from_state": start, "steps": steps, "seconds": round(clock() - t0, 1)}


def _state_safe(call):
    try:
        return _state(call)
    except Exception:  # noqa: BLE001
        return "unknown"


def run(call, argv, sleep=time.sleep, clock=time.time, out=None):
    """Returns the exit code. `call(tool, params)` is the injectable bridge."""
    out = out or sys.stdout
    p = argparse.ArgumentParser(prog="game_ready.py")
    sub = p.add_subparsers(dest="mode", required=True)
    d = sub.add_parser("debug")
    d.add_argument("--timeout", type=float, default=900.0)
    ld = sub.add_parser("load")
    ld.add_argument("save")
    ld.add_argument("--ignore-mod-compat", action="store_true")
    ld.add_argument("--timeout", type=float, default=900.0)
    a = p.parse_args(argv)
    try:
        res = _go(call, a.mode, a, sleep, clock)
    except Fail as f:
        print("FAIL: %s" % f, file=out)
        return 1
    print(json.dumps(res), file=out)
    return 0


def main():
    import rimbridge_client as rc
    host, port, token = rc.resolve_endpoint(None, None, None, None)
    if not token:
        print("FAIL: connect: no bridge token (last state unknown)")
        return 1
    with rc.RimBridge(host, port, token) as rb:
        return run(rb.call, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
