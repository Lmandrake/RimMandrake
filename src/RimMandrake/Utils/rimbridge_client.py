#!/usr/bin/env python3
"""
rimbridge_client.py - talk to a LIVE RimWorld through the RimBridgeServer GABP bridge.

*** THIS DRIVES A RUNNING GAME. THERE IS NO UNDO. ***
=====================================================
Every call goes straight into the RimWorld process that is on screen right now.
A colony that took twenty minutes to load can be wrecked by one careless call.
This module deliberately does NOT enforce read-only - it cannot, because the
bridge decides what a tool does, not us - so the discipline is yours:

  SAFE   rimbridge/ping, get_bridge_status, list_capabilities, list_logs,
         rimworld/get_game_info, list_*, get_* (never the *_debug_action* discovery tools: see below)
  NEVER  rimworld/execute_debug_action, spawn_thing, save_game, load_game,
         set_*, rimbridge/run_lua, run_script - these mutate or destroy state

Searching for and DESCRIBING a debug action is free. EXECUTING one is not.

READ-ONLY IS NOT THE SAME AS HARMLESS
=====================================
2026-08-10: `rimworld/list_debug_action_roots` and `rimworld/search_debug_actions`
killed a live 562-mod colony. Neither tool changes game state - both build
RimWorld's debug node graph on the main thread, and on a load order this size
that build never returned. Unity stopped pumping, Windows raised AppHangB1, and
the process was terminated ~4 minutes later; 23 minutes of load time went with
it. There was no exception in Player.log, just silence.

So: on a heavily modded install, treat the four `*_debug_action*` discovery
tools as dangerous, not as reads. If you must call them, save the game first,
give them a multi-minute timeout, and expect that a timeout means the game is
already gone rather than merely slow. Everything else in the safe list above
returned in 7-15ms on that same install.

WHY THIS EXISTS
===============
The bridge is only reachable while the game is up, and the token changes on
every launch, so anything hardcoded is stale within one restart. This module
scrapes the live token out of Player.log so a session never starts with a
paste-the-token step that silently uses last launch's value and then fails with
a bare "Invalid authentication token".

WIRE FORMAT (derived from the shipped assemblies, not guessed)
==============================================================
Transport is raw TCP on 127.0.0.1 with LSP-style header framing. Everything
below was read out of the metadata/#US heaps of the DLLs RimWorld actually
loaded, at
  <Workshop>/294100/3727949765/1.6/Assemblies/{Lib.GAB.dll, Gabp.Runtime.dll}

  * Lib.GAB.dll #US heap: "Content-Length: {0}", "Content-Type: application/json",
    "\r\n\r\n"  ->  headers, blank line, then a UTF-8 JSON body of exactly
    Content-Length bytes. Reader prefix literal is "Content-Length:".
  * Gabp.Runtime.dll custom-attribute blob (JsonProperty names, in declaration
    order): v, id, type, method, params, result, error  ->  the request/response
    envelope. Events use: v, id, type, channel, seq, payload.
  * Lib.GAB.dll #US heap: "gabp/1" (envelope v), "request"/"response"/"event"
    (envelope type), and the method names "session/hello", "tools/list",
    "tools/call", "events/subscribe", "events/unsubscribe", "attention/current",
    "attention/ack".
  * Gabp.Runtime.dll blob, session/hello params: token, bridgeVersion, platform,
    launchId, clientInfo{name, version, author}. Welcome result: agentId, app,
    capabilities, schemaVersion, serverInfo{name, version}.
  * tools/call params: {name, arguments}. tools/list result: {tools:[...]}.
  * Server rejects anything before the handshake with "Session not established.
    Send session/hello first." and a bad token with "Invalid authentication
    token" (Lib.GAB.dll #US heap).

Tool names are canonical GABP form ^[a-z][a-z0-9_-]*(/[a-z][a-z0-9_-]*)+$ -
"rimworld/get_game_info", never the dotted MCP adapter spelling
"rimworld.get_game_info". Lib.GAB rejects the dotted form outright.

USAGE
=====
    python rimbridge_client.py --list-tools
    python rimbridge_client.py --call rimbridge/get_bridge_status
    python rimbridge_client.py --call jawa/map_info

    from rimbridge_client import RimBridge, discover_from_log
    host, port, token = discover_from_log()
    with RimBridge(host, port, token) as rb:
        print(rb.call("rimbridge/ping"))

Host/port/token resolve in this order: CLI flag, then environment
(RIMBRIDGE_HOST / GABP_SERVER_PORT / GABP_TOKEN - the same names Lib.GAB reads),
then the newest pair scraped from Player.log, then the built-in defaults.

Dependency-free: Python 3.8+ stdlib only. Keep it that way.
"""

import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_MODULE_PATH = _rm_pl.Path(__file__).resolve()
_RIMFLOW_DIR = str(_MODULE_PATH.parents[1] / "rimflow")
_rm_sys.path.insert(0, str(_MODULE_PATH.parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import argparse
import calendar
import functools
import hashlib
import ipaddress
import json
import os
import re
import socket
import sys
import time
import uuid

import load_policy  # noqa: E402  (Utils/ is on sys.path above: the ONE deadline policy)
import shared_append  # noqa: E402  (the append of every bridge log: several programs write them, and each has a bound)
import time_budget  # noqa: E402  (the one home of the call limit: BRIDGE_CALL_S)

__all__ = ["RimBridge", "RimBridgeError", "discover_from_log", "DEFAULT_PLAYER_LOG"]

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5174
LIVE_GAME_PORTS = (DEFAULT_PORT, DEFAULT_PORT + 1) + tuple(   # ArchBig, ArchSmall and the games on Nomad (game_instance.port)
    range(DEFAULT_PORT + 9, DEFAULT_PORT + 26))
DEFAULT_TOKEN = ""
# A call waits for its answer up to time_budget.BRIDGE_CALL_S (a frozen game with an open socket). A game that is GONE is
# found sooner by a reading, not by that limit: after this many seconds with no byte the client asks the process list
# whether the game that owns its port still runs (RimBridge._peer_alive); a socket the game closed already ends the read.
# budget: danger=a probe of the process list on every read; ends no work: a slice with no byte asks "is the game there?"
LIVENESS_SLICE_S = 15.0

# RM_GAME_LOGDIR names this machine's Player.log folder (game_paths, GAME_PATHS_REWIRE_ONE_ENV_PER_MACHINE); when it
# is set it is the ONLY place looked, so a stale log of another Windows user never hands out a dead token
# (RIMBRIDGE_LOGDIR_FIX_ENV_VAR_IGNORED). Unset keeps the old default and the WSL fallback below.
# A named game (RM_GAME_INSTANCE=b, game_instance.py) is the same: its own log only, and with no endpoint in that log and
# none in the environment, its own port and token. It must never fall through to 5174, which is game a's bridge.
NAMED_GAME = os.environ.get("RM_GAME_INSTANCE", "").strip().lower() not in ("", "a")
LOGDIR_FROM_ENV = NAMED_GAME or bool(os.environ.get("RM_GAME_LOGDIR", "").strip())
def newer_player_log(base):
    """The newer of base/Player.log and base/Logs/Player.log: RimWorld 1.7 (Waylith) writes its log in a Logs folder
    (ArchBig, 1.7.5028, 2026-12-03), 1.6 in base itself; a missing one never wins. Where log_route made Logs.a (game a's
    own folder beside a Logs junction), Logs.a is read and the junction never is: during another game's start the
    junction points at that game's log (design/specs/2026-12-04-one-log-per-game/boundary.md)."""
    best, when = os.path.join(base, "Player.log"), None
    sub = "Logs.a" if os.path.isdir(os.path.join(base, "Logs.a")) else "Logs"
    for p in (os.path.join(base, "Player.log"), os.path.join(base, sub, "Player.log")):
        try:
            t = os.path.getmtime(p)
        except OSError:
            continue
        if when is None or t > when:
            best, when = p, t
    return best


if LOGDIR_FROM_ENV:
    from game_paths import PLAYER_LOG as DEFAULT_PLAYER_LOG  # noqa: E402
else:
    DEFAULT_PLAYER_LOG = newer_player_log(os.path.join(
        os.path.expanduser("~"), "AppData", "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios"))

# Under WSL, expanduser("~") is /home/<user>, so DEFAULT_PLAYER_LOG points at a
# Linux path that will never exist and discovery silently finds nothing. The
# symptom is "no bridge token in Player.log - is RimWorld up?" while the token
# is sitting in the real log and the game is running perfectly.
#
# ⚠️ Finding the log does NOT make WSL work. RimBridge binds Windows loopback
# and WSL2 is NAT-mode, so the socket is refused regardless. The fallback exists
# so the error you get is the TRUE one (connection refused, wrong interpreter)
# instead of a false one that sends you looking at the game. Reported by a retired seat,
# 2026-08-12, after it cost them the hunt twice.
WSL = sys.platform.startswith("linux") and os.path.isdir("/mnt/c")
# The words that open connect()'s error when WSL has no route to the bridge: a caller that must tell COULD NOT LOOK
# from a real reading (modcheck's restart decision) matches on this one constant.
WSL_NO_ROUTE = "cannot reach the bridge from WSL"

# ADHOC_BRIDGE_CALL_LOG_1: every session (connect -> close) appends one row here so
# northstar_driver/bridge_utilization.py can count ad-hoc python.exe scripts as ACTIVE
# bridge time. The row counts the session's calls per tool ("tools"), so bridge_tool_census.py can name the tools nobody
# called since a date, hand calls and scene.py sessions included (bridge review 2026-12-13, fable/REPORT.md candidate 1);
# a session still open when its process exits writes its row then, marked "unclosed". Outside git (a program reads it). RIMBRIDGE_SESSION_LOG overrides; "" disables.
# The default is resolved only when the variable is unset: a .get() default runs eagerly, so a caller that set it
# (a selftest with "") still died on RmDataRootUnset with no data root configured.
SESSION_LOG = (os.environ["RIMBRIDGE_SESSION_LOG"] if "RIMBRIDGE_SESSION_LOG" in os.environ
               else rm_win("scratch", "bridge_sessions.jsonl") if os.name == "nt"
               else rm_str("scratch", "bridge_sessions.jsonl"))
# budget: danger=a log that grows without end fills the work disk; ends no work: past it the file moves to .1, so the log
# holds at most about twice this. The busiest day measured wrote 40 MB (161,346 rows, 2026-12-25), so .1 alone holds 16
# days at that rate: more than the two counted weeks that bridge_tool_census.py reads.
SESSION_MAX_BYTES = 640 * 1024 * 1024


def _log_session(started, calls, client, tools=None, unclosed=False):
    """Best effort: a logging failure must never break a bridge script."""
    if not SESSION_LOG or started is None:
        return
    try:
        row = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "seconds": round(time.time() - started, 3), "calls": calls, "client": client,
               "script": os.path.basename(sys.argv[0]) if sys.argv else "", "tools": dict(tools or {})}
        if unclosed:
            row["unclosed"] = True
        shared_append.append_rolled(SESSION_LOG, json.dumps(row) + "\n", SESSION_MAX_BYTES)
    except Exception:
        pass


# BRIDGE_CALL_EVIDENCE_WIRE_LOST_REPLY_UNKNOWN (2026-10-10): EVERY tools/call through this client - runners and
# ad-hoc scripts alike - appends a `start` row before sending and an `end` row after (ok / error / lost /
# INDETERMINATE) to a bounded JSONL. A MUTATING call (anything failing looks_read_only) also leaves an in-flight
# marker that is removed only when the bridge ANSWERS. If the reply is lost (timeout, closed socket, crash) the marker
# stays as INDETERMINATE and every later mutating call - the retry included - raises IndeterminateError until
# `python rimbridge_client.py --reconcile` records what actually happened (read the game with read-only calls
# first). Before refusing, call() runs reconcile_auto(), which settles as "moot" only what cannot matter (the game
# process is gone; a dead writer's repeat-safe tool), then reconcile_read(), which asks the bridge's operation journal
# about a dead writer's call on the game still up. If the intent row cannot be written, the mutation is refused; a
# read only warns.
# Default on Windows only: the bridge is reachable only from python.exe (WSL2 is NAT-mode, so a WSL call dies at
# connect, before any tools/call), and a WSL selftest faking a lost reply must never leave a REAL marker behind.
EVIDENCE_LOG = (os.environ["RIMBRIDGE_EVIDENCE_LOG"] if "RIMBRIDGE_EVIDENCE_LOG" in os.environ   # lazy: SESSION_LOG
                else rm_win("scratch", "bridge_calls.jsonl") if os.name == "nt" else "")
EVIDENCE_MAX_BYTES = 20 * 1024 * 1024
_RUN_ID = uuid.uuid4().hex[:12]
_ACTIVE = set()                       # cids in flight in THIS process
# BRIDGE_CLIENT_HARDEN_FOUR_ROUGH_EDGES: cid -> marker record of a mutation whose outcome went UNKNOWN in THIS process
# but whose INDETERMINATE marker could not be written. The disk marker still reads "in-flight" under a live pid, which
# outstanding_indeterminate() skips, so without this set a live process could retry it. Fails closed until reconciled.
_UNRESOLVED = {}


# speed_20261112 step 2c: what a run spent, per tool, and the habits that make proofs slow. Printed to stderr at exit
# (RM_BRIDGE_SPLIT=0 silences it): a time split (load / ticks / reads / other), a warning for any tool called more than
# CALLS_WARN times, and one for every rimworld/step_game_ticks of more than STEP_WARN_TICKS that reached the game.
CALLS_WARN, STEP_WARN_TICKS = 50, 60
_TOOL_STATS = {}          # tool -> [calls, ms]
_LONG_STEPS = []          # ticks of each long step_game_ticks actually sent
_T_START = time.time()
_LOAD_TOOLS = ("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game", "rimworld/start_debug_game_ready",
               "rimworld/go_to_main_menu", "rimworld/save_game")
_TICK_TOOLS = ("rimworld/step_game_ticks", "jawa/safe_advance")
# the tools after which site_watch takes the quiet reading (site_watch.LOAD_TOOLS + CLOCK_TOOLS + REALTIME_TOOLS; the
# selftest holds them equal, so the hook costs one tuple test on every other call)
_SITE_TRIGGERS = frozenset(("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game",
                            "rimworld/start_debug_game_ready", "rimworld/step_game_ticks", "jawa/step_game_ticks",
                            "jawa/safe_advance", "jawa/run_until", "jawa/scene_slice", "jawa/time_set_ticks",
                            "rimworld/pause_game", "rimworld/set_time_speed", "jawa/set_game_speed"))


def _note_call(tool, params, ms, read_only):
    st = _TOOL_STATS.setdefault(tool, [0, 0, "read" if read_only else "other"])
    st[0] += 1
    st[1] += ms
    if tool == "rimworld/step_game_ticks":
        try:
            n = int((params or {}).get("ticks") or 1)
        except (TypeError, ValueError):
            n = 0
        if n > STEP_WARN_TICKS:
            _LONG_STEPS.append(n)


_TELEMETRY = [None]      # the scene_telemetry module, imported at the first call; False when it cannot be imported


def _telemetry(tool, params, client, t0, out, exc):
    """Hand one call to the scene's telemetry record. Never raises: telemetry never breaks a bridge call."""
    try:
        if _TELEMETRY[0] is None:
            try:
                import scene_telemetry
                _TELEMETRY[0] = scene_telemetry
            except Exception:  # noqa: BLE001
                _TELEMETRY[0] = False
        if _TELEMETRY[0]:
            try:
                read_only = client.looks_read_only(tool, params)
            except Exception:  # noqa: BLE001
                read_only = False
            _TELEMETRY[0].note(tool, params, read_only, t0, time.time(), out=out, exc=exc, client=client)
    except Exception:  # noqa: BLE001
        pass


def _split_cats():
    """-> ({load, ticks, reads, other: ms}, wall seconds of this process so far)."""
    cat = {"load": 0, "ticks": 0, "reads": 0, "other": 0}
    for tool, (n, ms, kind) in _TOOL_STATS.items():
        k = "load" if tool in _LOAD_TOOLS else "ticks" if tool in _TICK_TOOLS else "reads" if kind == "read" else "other"
        cat[k] += ms
    return cat, time.time() - _T_START


# The split record (design/specs/2026-12-14-bridge-split-record/boundary.md): the exit report above went to stderr only, so
# a week's live wall could not be split (live_test_time_2026-12-14.md: 25% of 328 run-hours read "live, no split printed").
# One row per process that called the bridge. RIMBRIDGE_SPLIT_LOG overrides the path; "" turns the record off.
# budget: danger=a log that grows without end fills the data disk; ends no work: past it the file moves to .1 (one rotation)
SPLIT_MAX_BYTES = 20 * 1024 * 1024


def _split_log():
    if "RIMBRIDGE_SPLIT_LOG" in os.environ:
        return os.environ["RIMBRIDGE_SPLIT_LOG"]
    return rm_win("scratch", "bridge_split.jsonl") if os.name == "nt" else rm_str("scratch", "bridge_split.jsonl")


def write_split_row():
    """Append this process's split as one JSON row. Best effort: never raises, and writes nothing for a process with no call."""
    try:
        if not _TOOL_STATS:
            return
        script = os.path.basename(sys.argv[0]) if sys.argv else ""
        if "RIMBRIDGE_SPLIT_LOG" not in os.environ and script.startswith("selftest"):
            return                      # a selftest's calls are played by a fake: they would read as a live process
        path = _split_log()
        if not path:
            return
        cat, wall = _split_cats()
        inside = sum(cat.values()) / 1000.0
        top = sorted(_TOOL_STATS.items(), key=lambda kv: -kv[1][1])[:8]
        row = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "started": time.strftime(
                   "%Y-%m-%dT%H:%M:%SZ", time.gmtime(_T_START)),
               "script": os.path.basename(sys.argv[0]) if sys.argv else "", "argv": [a[:80] for a in sys.argv[1:7]],
               "game": os.environ.get("RM_GAME_INSTANCE"), "unit": os.environ.get("RM_DETACHED_UNIT"),
               "wall": round(wall, 3), "load": round(cat["load"] / 1000.0, 3), "ticks": round(cat["ticks"] / 1000.0, 3),
               "reads": round(cat["reads"] / 1000.0, 3), "other": round(cat["other"] / 1000.0, 3),
               "outside": round(max(0.0, wall - inside), 3), "calls": sum(v[0] for v in _TOOL_STATS.values()),
               "top": [[tool, n, round(ms / 1000.0, 3)] for tool, (n, ms, _k) in top]}
        shared_append.append_rolled(path, json.dumps(row) + "\n", SPLIT_MAX_BYTES)
    except Exception:  # noqa: BLE001 - a record is never a crash at exit
        pass


def split_report():
    """-> the lines the exit report prints ([] when no call was made)."""
    if not _TOOL_STATS:
        return []
    cat, wall = _split_cats()
    inside = sum(cat.values()) / 1000.0
    out = ["[bridge split] %.1f s wall: load %.1f / ticks %.1f / reads %.1f / other %.1f / outside calls %.1f s"
           % (wall, cat["load"] / 1000.0, cat["ticks"] / 1000.0, cat["reads"] / 1000.0, cat["other"] / 1000.0,
              max(0.0, wall - inside))]
    for tool, (n, ms, _) in sorted(_TOOL_STATS.items(), key=lambda kv: -kv[1][0]):
        if n > CALLS_WARN:
            out.append("[bridge split] WARN %d calls of %s (%.1f s): batch them" % (n, tool, ms / 1000.0))
    if _LONG_STEPS:
        out.append("[bridge split] WARN %d rimworld/step_game_ticks call(s) over %d ticks reached the game (%d ticks, one "
                   "per frame): use tickburst_step.advance" % (len(_LONG_STEPS), STEP_WARN_TICKS, sum(_LONG_STEPS)))
    return out


def _split_at_exit():
    write_split_row()
    if os.environ.get("RM_BRIDGE_SPLIT", "").strip() == "0":
        return
    try:
        for line in split_report():
            print(line, file=sys.stderr)
    except Exception:  # noqa: BLE001 - a report is never a crash at exit
        pass


import atexit  # noqa: E402
import weakref  # noqa: E402
atexit.register(_split_at_exit)

_OPEN_SESSIONS = weakref.WeakSet()   # sessions connected and not yet closed, so each writes its row once at the latest


def _sessions_at_exit():
    for b in list(_OPEN_SESSIONS):
        try:
            b._session_end(unclosed=True)
        except Exception:  # noqa: BLE001 - a log row is never a crash at exit
            pass


atexit.register(_sessions_at_exit)


def _settings_debt(tool, params, out, sock):
    """AGENT_WRAPUP_ENFORCE_ASKING_NEVER_WORKED: every answered local game's write goes on the wrap-up's debt register
    (wrapup_debt.settings_write: a change owes, a write back to the original pays), so no caller has to remember to.
    Never raises; a tool that is not a settings writer costs one tuple test."""
    if tool not in _SETTING_TOOLS:
        return
    try:
        import game_instance
        import wrapup_debt
        host, port = sock.getpeername()[:2]
        index = port - game_instance.BASE_PORT
        if _local_host(host) and 0 <= index < 26:
            wrapup_debt.settings_write(tool, params, out, game=chr(ord("a") + index))
    except Exception:  # noqa: BLE001  the register never breaks a bridge call
        pass


_SETTING_TOOLS = ("jawa/mod_settings_field", "jawa/mod_settings_fields", "jawa/debug_settings", "jawa/difficulty_tune")   # = wrapup_debt.SETTING_TOOLS


LOAD_READY_TOOL = "rimworld/load_game_ready"
# the bridge's screenshot tools and the reply that means no rendered frame came (_explain_shot_timeout)
SHOT_TOOLS = ("rimworld/screenshot_cell_rect", "rimworld/take_screenshot")
SHOT_TIMEOUT_TEXT = "Timed out waiting for RimWorld to finish writing the screenshot file"
LOAD_READY_WAIT_ENV = "RIMBRIDGE_LOAD_READY_WAIT_S"
# budget: danger=a game that never reads Playing holds the caller after a load reply (live r8: stuck over 3 min); never reached
# budget: in the 14 days to 2026-11-24; no record of its run
LOAD_READY_WAIT_S = 180.0     # live r8: the stuck state lasted >3 min; a healthy load reads Playing within seconds of the reply
LOAD_READY_POLL_S = 3.0


def _reply_dict(out):
    """-> (the reply as a dict, True when it came wrapped as MCP content[0].text JSON). Unparseable -> (out, False)."""
    if isinstance(out, dict) and out.get("content"):
        try:
            return json.loads(out["content"][0]["text"]), True
        except Exception:  # noqa: BLE001
            return out, False
    return out, False


def _no_frame_reasons(rs):
    """The named reasons a jawa/render_state read gives for a window that does not present (Win32Window.UpdateOcclusion:
    IsIconic || SessionLocked || DisplayOff || IsCloakedByShell; a zero surface also stops frames). The read has no
    cloak field, so an occluded window with none of the others reads 'occluded, cause unread (a shell cloak?)'."""
    out = []
    if "minimi" in str(rs.get("windowState") or "").lower():
        out.append("minimized")
    if rs.get("sessionLocked") is True:
        out.append("session locked")
    if rs.get("displayOff") is True:
        guard = rs.get("guard") if isinstance(rs.get("guard"), dict) else {}
        out.append("console display off, render guard %s" % ("on" if guard.get("on") else "off"))
    if rs.get("surfaceWidth") == 0 or rs.get("surfaceHeight") == 0:
        out.append("window surface has zero size")
    return out or ["occluded, cause unread (a shell cloak?)"]


def _rewrap(out, d, wrapped):
    if not wrapped:
        return d
    w = dict(out)
    w["content"] = [dict(out["content"][0], text=json.dumps(d))] + list(out["content"][1:])
    return w


def _program_state(gi):
    """programState from a get_game_info / get_ui_state reply: nested under `state` (get_game_info) or top-level."""
    if not isinstance(gi, dict):
        return None
    st = gi.get("state")
    if isinstance(st, dict) and st.get("programState"):
        return st.get("programState")
    return gi.get("programState")


class IndeterminateError(RuntimeError):
    """A previous mutating call's outcome is unknown; refusing further mutations until reconciled."""


def _ev_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _inflight_dir():
    return os.path.join(os.path.dirname(EVIDENCE_LOG) or ".", "bridge_inflight")


def _evidence(row, required=False):
    """Append one row; roll past EVIDENCE_MAX_BYTES. required=True raises OSError instead of swallowing it."""
    if not EVIDENCE_LOG:
        return
    try:
        shared_append.append_rolled(EVIDENCE_LOG, json.dumps(row, sort_keys=True) + "\n", EVIDENCE_MAX_BYTES)
    except OSError:
        if required:
            raise
        print("[rimbridge_client] evidence row NOT written to %s" % EVIDENCE_LOG, file=sys.stderr)


# BRIDGE_STALL_DIAGNOSTIC_1: a call that blocked this long names, on its `end` row, the stall dumps the companion's
# watchdog wrote meanwhile (stall_<session>_NN.json in the game's JawaBench\tps record dir: phase stack, tick bucket
# and its pawns' jobs, main-thread CPU). MUST equal JawaBenchStallDump.DumpSeconds (selftest_bridge_stall_client.py).
# budget: danger=a stalled call with no pointer to its stall dump; ends no work: the call's end row names the dumps
STALL_DUMP_SECONDS = 60.0


def _stall_dir():
    if os.environ.get("RIMBRIDGE_STALL_DIR"):
        return os.environ["RIMBRIDGE_STALL_DIR"]
    try:
        from game_paths import LOCALLOW
        return os.path.join(LOCALLOW, "JawaBench", "tps")
    except Exception:  # noqa: BLE001 - no game paths on this machine: the row says so
        return ""


def _stall_fields(t0, now=None):
    """{} for a call under STALL_DUMP_SECONDS; else the dumps written since it started (or why there are none)."""
    now = time.time() if now is None else now
    if now - t0 < STALL_DUMP_SECONDS:
        return {}
    d = _stall_dir()
    out = {"stall_dir": d, "stall_dumps": []}
    try:
        names = [n for n in os.listdir(d) if n.startswith("stall_") and n.endswith(".json")]
        # 2 s of slack for clock rounding; a dump written before the call began belongs to an earlier stall
        out["stall_dumps"] = sorted(n for n in names if os.path.getmtime(os.path.join(d, n)) >= t0 - 2)
        if not out["stall_dumps"]:
            out["stall_note"] = ("no stall dump since the call began: the main thread kept beating (the call itself was "
                                 "slow, or the watchdog is off), or the dir is not the game's")
    except OSError as ex:
        out["stall_note"] = "stall dir unreadable: %s" % ex
    return out


def _inflight_write(rec):
    if not EVIDENCE_LOG:
        return
    os.makedirs(_inflight_dir(), exist_ok=True)
    p = os.path.join(_inflight_dir(), "%s.json" % rec["cid"])
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    os.replace(tmp, p)


def _inflight_clear(cid):
    # Windows refuses to delete a file another process holds open, and every concurrent client's
    # outstanding_indeterminate() opens every marker: one failed remove strands a marker that turns UNKNOWN once this
    # process exits and refuses every later mutating call (pass 8, 2026-10-13). Retry briefly.
    if not EVIDENCE_LOG:
        return
    p = os.path.join(_inflight_dir(), "%s.json" % cid)
    for i in range(20):
        try:
            os.remove(p)
            return
        except (FileNotFoundError, NotADirectoryError):
            return
        except OSError:
            time.sleep(0.05 * (i + 1))


def _proc_start(pid):
    """A process's creation identity (Windows creation FILETIME; Linux /proc starttime ticks), or None when this OS
    or process cannot say. With the pid it names ONE process: a reused pid has another start."""
    try:
        pid = int(pid)
        if os.name == "nt":
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)                           # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            try:
                t = [ctypes.c_ulonglong() for _ in range(4)]               # creation, exit, kernel, user FILETIMEs
                if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
                    return None
                return int(t[0].value)
            finally:
                k.CloseHandle(h)
        with open("/proc/%d/stat" % pid, encoding="ascii", errors="replace") as fh:
            stat = fh.read()
        return int(stat.rsplit(")", 1)[1].split()[19])                     # field 22, after comm's last ')'
    except (OSError, ValueError, IndexError, AttributeError):
        return None


def _pid_alive(pid, start=None):
    """Is the process that wrote a marker still running? `start` is its recorded _proc_start: a live pid whose start
    differs is a REUSED pid, and the writer is gone (BRIDGE_CLIENT_HARDEN_FOUR_ROUGH_EDGES). An unreadable start on a
    live pid keeps the pid-only answer (alive): a sibling's genuine in-flight call must not read as orphaned."""
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        if code.value != 259:                                             # STILL_ACTIVE
            return False
    else:
        try:
            os.kill(int(pid), 0)
        except (OSError, ValueError):
            return False
    if start is None:
        return True
    now = _proc_start(pid)
    return now is None or now == start


def outstanding_indeterminate():
    """In-flight markers whose outcome is unknown: marked INDETERMINATE, or left by a process that is gone."""
    out = []
    if not EVIDENCE_LOG:
        return out
    seen = set()
    try:
        names = sorted(os.listdir(_inflight_dir()))
    except (FileNotFoundError, NotADirectoryError):
        names = []                                   # never made (or a file in its path): no marker can be in it
    except OSError as ex:
        # p1.F3 (RIMMANDRAKE_FAIL_CLIENT_CLOSED_ON_UNREADABLE): an unlistable directory hid every marker in it. It reads
        # as one marker of unknown outcome, so a mutation refuses and --reconcile names the directory and the error.
        names = []
        why = "the in-flight marker directory could not be listed (%s: %s)" % (type(ex).__name__, ex)
        rec = {"cid": "bridge_inflight", "tool": "(every marker in %s)" % _inflight_dir(), "status": "UNREADABLE marker",
               "error": why, "left_why": why}
        out.append(rec)
        seen.add(rec["cid"])
    for n in names:
        if not n.endswith(".json"):
            continue
        try:
            with open(os.path.join(_inflight_dir(), n), encoding="utf-8") as fh:
                rec = json.load(fh)
        except (OSError, ValueError):
            rec = {"cid": n[:-5], "status": "UNREADABLE marker"}
        if rec.get("cid") in _ACTIVE:
            continue
        if rec.get("cid") in _UNRESOLVED or rec.get("status") == "INDETERMINATE" \
                or rec.get("status") == "UNREADABLE marker" \
                or (rec.get("os") in (None, os.name)
                    and not _pid_alive(rec.get("pid") or 0, rec.get("pid_start"))):
            out.append(rec)
            seen.add(rec.get("cid"))
    # a marker this process failed to mark INDETERMINATE counts even if its file is gone or unreadable
    out.extend(r for c, r in sorted(_UNRESOLVED.items()) if c not in seen)
    return out


def _mark_indeterminate(start, error):
    """Mark a mutation's outcome UNKNOWN on disk; when that write fails, remember it in this process (_UNRESOLVED) so
    a retry here is still refused (the disk marker reads "in-flight" under our live pid, which nothing else blocks)."""
    rec = dict(start, status="INDETERMINATE", error=error)
    try:
        _inflight_write(rec)
    except OSError as ex:
        _UNRESOLVED[start["cid"]] = dict(rec, marker_write_failed=str(ex))
        print("[rimbridge_client] INDETERMINATE marker for %s NOT written (%s): refusing mutations in this process "
              "until reconciled" % (start["cid"], ex), file=sys.stderr)


def reconcile_resolve(cid, verdict, note):
    """Record what a reconcile found (applied / not-applied / partial) and clear the marker. Touches no game."""
    _evidence({"ev": "reconciled", "cid": cid, "as": verdict, "note": note, "t": _ev_now(), "pid": os.getpid()},
              required=True)
    _inflight_clear(cid)
    _UNRESOLVED.pop(cid, None)


# BRIDGE_PENDINGCALL_RECONCILE_INDETERMINATE: nothing ran the reconcile, so one lost reply (b7164851922b4797
# jawa/safe_advance from prove_sandswim.py, 2026-11-04T02:14Z) refused every later live proof (PIT_LIP A1-A3, 02:22)
# until a human resolved it an hour later. reconcile_auto() settles, as "moot", only the markers whose answer cannot
# matter, reading nothing but the OS process table and the marker itself (no bridge call, no game write):
#   1 the game process the call went to is gone: no RimWorld runs, or the one running started after the call;
#   2 its writer process is gone AND the tool is REPEAT_SAFE: applying it again changes nothing a caller relied on.
# Everything else (a live writer, an unreadable marker, a non-repeat-safe tool in the same game, a marker this
# process failed to write) still refuses, and --reconcile lists it for a human-read verdict.
REPEAT_SAFE_TOOLS = {
    "rimworld/pause_game": "sets the pause flag to a value: a second set is the same state",
    "rimworld/set_time_speed": "sets the speed to a value: a second set is the same state",
    "jawa/weather_set": "sets the weather to a value: a second set is the same state",
    "jawa/safe_advance": "advances the clock: a later caller reads the clock it finds, it never relied on this one",
}
# RimWorld 1.6 runs as RimWorldWin64.exe, 1.7 (Waylith) as RimWorld.exe: a running RimWorld is either
# (game_instance.GAME_EXES; selftest_rimbridge_game_starts_both_exes.py)
GAME_PROCESSES = ("RimWorldWin64.exe", "RimWorld.exe")
GAME_PROCESS = " or ".join(GAME_PROCESSES)
_FILETIME_EPOCH = 116444736000000000           # 1601-01-01 to 1970-01-01, in 100 ns ticks
GAME_START_SLACK_S = 2.0                       # marker `t` is whole seconds; the game's start is exact


def _iso_epoch(t):
    try:
        return calendar.timegm(time.strptime(t, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None


def game_starts():
    """Start times (epoch s) of every running RimWorld, [] when none runs, None when this OS cannot say. Windows only:
    the markers and the game both live there; from WSL the answer is None (never [] - that would read as 'gone')."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PE(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        snap = k.CreateToolhelp32Snapshot(0x2, 0)                      # TH32CS_SNAPPROCESS
        if not snap or snap == wintypes.HANDLE(-1).value:
            return None
        out = []
        try:
            e = PE()
            e.dwSize = ctypes.sizeof(PE)
            ok = k.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                if e.szExeFile.lower() in (x.lower() for x in GAME_PROCESSES):
                    ft = _proc_start(e.th32ProcessID)
                    if ft is None:
                        return None                                    # a game we cannot date: say nothing
                    out.append((ft - _FILETIME_EPOCH) / 1e7)
                ok = k.Process32NextW(snap, ctypes.byref(e))
        finally:
            k.CloseHandle(snap)
        return out
    except (OSError, AttributeError, ValueError):
        return None


def _moot_why(rec, starts):
    """Why this marker's outcome cannot matter any more, or None when it still might."""
    cid = rec.get("cid")
    if cid in _ACTIVE or cid in _UNRESOLVED or rec.get("status") == "UNREADABLE marker":
        return None
    t = _iso_epoch(rec.get("t"))
    endpoint = rec.get("endpoint")
    local = not endpoint or _local_host(endpoint.rpartition(":")[0])
    if local and starts is not None and t is not None:
        if not starts:
            return "the game process it went to is gone: no %s runs" % GAME_PROCESS
        if all(s > t + GAME_START_SLACK_S for s in starts):
            return ("the game process it went to is gone: the running %s started %s, after the call"
                    % (GAME_PROCESS, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(max(starts)))))
    tool = rec.get("tool")
    if tool in REPEAT_SAFE_TOOLS and rec.get("os") in (None, os.name) \
            and not _pid_alive(rec.get("pid") or 0, rec.get("pid_start")):
        return "its writer (pid %s, %s) is gone and %s is repeat-safe: %s" % (
            rec.get("pid"), rec.get("script"), tool, REPEAT_SAFE_TOOLS[tool])
    return None


def reconcile_auto(starts=None):
    """Settle every outstanding marker whose outcome cannot matter (see REPEAT_SAFE_TOOLS); return (settled, left).
    Read-only towards the game. `starts` overrides game_starts() (tests)."""
    pend = outstanding_indeterminate()
    if not pend:
        return [], []
    if starts is None:
        starts = game_starts()
    settled, left = [], []
    for rec in pend:
        why = _moot_why(rec, starts)
        if why is None:
            left.append(rec)
            continue
        try:
            reconcile_resolve(rec["cid"], "moot", "auto-reconcile (%s %s): %s" % (rec.get("tool"), rec.get("t"), why))
        except OSError as ex:
            print("[rimbridge_client] auto-reconcile of %s NOT recorded (%s)" % (rec.get("cid"), ex), file=sys.stderr)
            left.append(rec)
            continue
        print("[rimbridge_client] auto-reconciled %s %s as moot: %s" % (rec.get("cid"), rec.get("tool"), why),
              file=sys.stderr)
        settled.append(dict(rec, moot=why))
    return settled, left


# BRIDGE_RECONCILE_WIRE_CLOSED_NOT_CURED: reconcile_auto() reads no game, so a dead writer's non-repeat-safe call on the
# game still up stayed UNKNOWN until the next game restart: 9 of 40 Relentless live runs died so on 2026-11-06 (b14b956722714bdc
# rimworld/step_game_ticks, glow_tank_live.py, refused every proof from 12:27Z until a restart settled it at 13:12Z).
# reconcile_read() asks the game: rimbridge/list_operations is the bridge's own journal of what it ran (Immediate, so it
# answers while the main thread is busy; per game process; newest first; 1000 operations). Only a marker whose writer is
# dead is read for: nobody is left to retry it, the later caller is a new proof that reads the state it finds. A live
# writer may still retry, so it refuses, and so does anything the read cannot prove:
#   an operation begun since the call is still running -> refuse: it may yet apply
#   the call's operation ended                          -> record what the bridge says (journal_verdict)
#   nothing begun since the call runs, and no row for it -> "moot": it never arrived. Only when the read reaches back to
#                                                           the call (fewer rows than the ring holds, or the oldest row is
#                                                           older); a full ring that starts after it -> refuse, UNMEASURED
#   the marker names another endpoint than the one read  -> refuse: another game's journal cannot answer for it
#   no answer, or a reply this code cannot parse         -> refuse (--journal-probe proves the parser on the live bridge)
JOURNAL_TOOL = "rimbridge/list_operations"
JOURNAL_LIMIT = 1000                           # the journal's own size: a smaller read could miss a running operation
# budget: danger=a hung journal read holds every mutating call; never reached in the 14 days to 2026-11-24; no record of its run
JOURNAL_READ_TIMEOUT_S = 10.0
JOURNAL_SKIP = ("rimbridge.core/diagnostics/",)    # journal reads and status pings, this one among them, run all the time
OP_LIVE = ("Pending", "Running")
OP_ENDED = ("Completed", "Failed", "TimedOut", "Cancelled")
# The live journal writes Status as this enum's number (RimBridgeServer.Contracts.OperationStatus, read from the DLL 2026-11-06:
# Pending=0 Running=1 Completed=2 Failed=3 TimedOut=4 Cancelled=5). The first wiring read names only, so every real reply
# was "not readable" and the reconcile settled nothing (--journal-probe exit 1). A number off this list still refuses.
OP_STATUS_ENUM = OP_LIVE + OP_ENDED
_ISO_EXACT = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)$")


def _iso_exact(t):
    """Epoch seconds of a DateTimeOffset as the bridge writes it, None when it is anything else."""
    m = _ISO_EXACT.match(t) if isinstance(t, str) else None
    base = _iso_epoch(m.group(1) + "Z") if m else None
    if base is None:
        return None
    zone = m.group(3)
    off = 0 if zone == "Z" else (1 if zone[0] == "+" else -1) * (int(zone[1:3]) * 3600 + int(zone[4:6]) * 60)
    return base + float(m.group(2) or 0) - off


def _op_status(status):
    """The status name for the bridge's enum number or name, None for anything else."""
    if type(status) is int:                     # not bool, whose True would read as Running
        return OP_STATUS_ENUM[status] if 0 <= status < len(OP_STATUS_ENUM) else None
    return status if isinstance(status, str) and status in OP_STATUS_ENUM else None


def _journal_op(row):
    """One journal row, or None when it is not the shape this code reads."""
    if not isinstance(row, dict):
        return None
    status, started = _op_status(row.get("Status")), _iso_exact(row.get("StartedAtUtc"))
    capability = row.get("CapabilityId")
    if status is None or started is None or not isinstance(capability, str) or not capability:
        return None
    meta = row.get("Metadata")
    requested = meta.get("requestedId") if isinstance(meta, dict) else None
    return {"id": row.get("OperationId"), "capability": capability, "status": status,
            "success": row.get("Success") is True, "started": started,
            "requested": requested if isinstance(requested, str) and requested else None}


def _journal_is_call(op, tool):
    """Is this row a run of `tool`? The row's requestedId is the tool name the client sent. The capability's last segment
    is only a stand-in for a row without one: the bridge renames some (jawa/flowworks_excavation_drive runs as
    .../flow-works-excavation-drive, jawa/debug_settings as .../debug-settings-tool), and a miss here would call a call
    that ran "moot"."""
    if op["requested"]:
        return op["requested"] == tool
    return op["capability"].endswith("/" + str(tool).rsplit("/", 1)[-1].replace("_", "-"))


def journal_read(client):
    """The bridge's operation journal as parsed rows, newest first. Read-only. ValueError when the reply is not readable
    (one unreadable row spoils it: a row skipped here could be the one still running)."""
    full = client.timeout
    client._set_call_timeout(min(full, JOURNAL_READ_TIMEOUT_S))
    try:
        out = client.call(JOURNAL_TOOL, {"limit": JOURNAL_LIMIT, "includeResults": False}, check=False)
    finally:
        client._set_call_timeout(full)
    d = _reply_dict(out)[0]
    rows = d.get("operations") if isinstance(d, dict) else None
    if not isinstance(rows, list):
        raise ValueError("%s reply has no operations list: %s" % (JOURNAL_TOOL, str(out)))
    ops = [_journal_op(r) for r in rows]
    if None in ops:
        raise ValueError("%s row not readable: %s" % (JOURNAL_TOOL, str(rows[ops.index(None)])))
    return ops


def journal_verdict(op):
    """What an ended operation's row says about the call: its reconcile verdict."""
    if op["status"] == "Completed":
        return "applied" if op["success"] else "not-applied"
    # TimedOut: the bridge stopped waiting, not the work; Failed and Cancelled may have stopped partway
    return "partial"


def _same_endpoint(a, b):
    """Do two "host:port" endpoints name one game? The port must match; the hosts match as text or as this machine."""
    ha, _, pa = str(a).rpartition(":")
    hb, _, pb = str(b).rpartition(":")
    return pa == pb and (ha.lower() == hb.lower() or (_local_host(ha) and _local_host(hb)))


def _journal_settle(rec, ops, endpoint=None):
    """(verdict, note) for one marker against the journal of the game at `endpoint` ("host:port"), or (None, why it
    still refuses). RIMMANDRAKE_FAIL_CLIENT_CLOSED_ON_UNREADABLE: a marker the call recorded at another endpoint is not
    answered by this journal (p1.F4), and absence is "moot" only from a journal that reaches back to the call (p1.F6)."""
    if rec.get("status") == "UNREADABLE marker" and rec.get("left_why"):
        return None, rec["left_why"]                     # the in-flight directory itself could not be listed
    if rec.get("cid") in _ACTIVE or rec.get("cid") in _UNRESOLVED or rec.get("status") == "UNREADABLE marker":
        return None, "this process holds it or its marker is unreadable"
    if rec.get("os") not in (None, os.name) or _pid_alive(rec.get("pid") or 0, rec.get("pid_start")):
        return None, "its writer (pid %s, %s) is alive or on another OS and could still retry it" % (
            rec.get("pid"), rec.get("script"))
    if endpoint and rec.get("endpoint") and not _same_endpoint(rec["endpoint"], endpoint):
        return None, "its call went to %s, and this journal is %s's: another game's journal cannot answer for it" % (
            rec["endpoint"], endpoint)
    t = _iso_epoch(rec.get("t"))
    if t is None:
        return None, "its marker has no readable time"
    if not ops:
        return None, "UNMEASURED: the journal answered 0 rows, and this read itself should be one"
    precise = rec.get("sent_after")
    local = not endpoint or _local_host(endpoint.rpartition(":")[0])
    exact = local and type(precise) in (int, float) and t <= precise < t + 1
    earliest = precise if exact else t - GAME_START_SLACK_S
    since = [o for o in ops if o["started"] >= earliest and not o["capability"].startswith(JOURNAL_SKIP)]
    running = [o for o in since if o["status"] in OP_LIVE]
    if running:
        return None, "the game is still running %s (%s), begun since the call" % (running[0]["capability"], running[0]["status"])
    mine = [o for o in since if _journal_is_call(o, rec.get("tool"))]
    if mine:
        if len(mine) != 1 or not exact:
            return None, "the journal cannot distinguish this call from another invocation of %s" % rec.get("tool")
        op = mine[0]
        return journal_verdict(op), "journal read (%s %s): operation %s %s %s, success=%s, writer pid %s (%s) gone" % (
            rec.get("tool"), rec.get("t"), op["id"], op["capability"], op["status"], op["success"], rec.get("pid"), rec.get("script"))
    oldest = min(o["started"] for o in ops)
    if len(ops) >= JOURNAL_LIMIT and oldest >= earliest:
        return None, ("UNMEASURED: no operation of it among %d rows, but the journal is full and its oldest row began %s, "
                      "after the call: its row may have rolled off, so absent is not moot" % (len(ops), _ev_stamp(oldest)))
    return "moot", "journal read (%s %s): no operation of it among %d rows and none running since the call, writer pid %s (%s) gone" % (
        rec.get("tool"), rec.get("t"), len(ops), rec.get("pid"), rec.get("script"))


def reconcile_read(client):
    """Settle every outstanding marker the game's own journal can answer for; return (settled, left), each marker in
    left carrying `left_why`. Reads the game, writes nothing to it. Fails closed: no answer settles nothing."""
    pend = outstanding_indeterminate()
    if not pend:
        return [], []
    try:
        ops = journal_read(client)
    except Exception as ex:  # noqa: BLE001 - any failure of this read must end in the refusal it could have lifted, never a new crash
        why = "the bridge journal could not be read (%s: %s)" % (type(ex).__name__, str(ex))
        print("[rimbridge_client] reconcile: %s" % why, file=sys.stderr)
        return [], [dict(r, left_why=r.get("left_why") or why) for r in pend]
    settled, left = [], []
    for rec in pend:
        verdict, note = _journal_settle(rec, ops, endpoint="%s:%s" % (client.host, client.port))
        if verdict is None:
            left.append(dict(rec, left_why=note))
            continue
        try:
            reconcile_resolve(rec["cid"], verdict, note)
        except OSError as ex:
            left.append(dict(rec, left_why="the verdict could not be recorded (%s)" % ex))
            continue
        print("[rimbridge_client] reconciled %s %s as %s: %s" % (rec.get("cid"), rec.get("tool"), verdict, note), file=sys.stderr)
        settled.append(dict(rec, verdict=verdict, note=note))
    return settled, left


def _args_sha(params):
    return hashlib.sha256(json.dumps(params or {}, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def _player_log_candidates():
    """Every place Player.log might be, best first."""
    yield DEFAULT_PLAYER_LOG
    if WSL and not LOGDIR_FROM_ENV:
        import glob
        for base in sorted(glob.glob("/mnt/c/Users/*/AppData/LocalLow/"
                                     "Ludeon Studios/RimWorld by Ludeon Studios")):
            yield newer_player_log(base)

GABP_VERSION = "gabp/1"
BRIDGE_VERSION = "1.0"

# Anything not on this list is assumed to mutate the game until proven otherwise.
READ_ONLY_PREFIXES = ("list_", "get_", "search_", "find_", "compile_", "ping")
RUN_TOOLS = ("jawa/run_until", "jawa/scene_slice")
# Reads the prefixes cannot see. companion_handshake only reports the companion's profile; treated as mutating it was
# refused whenever any earlier call had an UNKNOWN outcome (testq: 4 jobs INVALID/HARNESS 10-27..10-29), so the
# harness could not even read the state it needed to reconcile.
# running_mods only lists LoadedModManager's running mods (and hashes an assembly file when asked); without this entry
# live_def_check's owner lookup was refused on every call (exit 3) and every unresolved def read UNMEASURED (2026-11-02).
# map_info, thing_graphic and thing_explain are READ ONLY by their C# [Tool] descriptions (JawaBenchMapInfoTools,
# JawaBenchNorthstarTools, JawaBenchAwarenessTools); refused here, GELATINOUSSLIME_KIT_ART_1's live proof read
# UNMEASURED (exit 3, 2026-11-03) and no live proof could read the map without --yes-i-know-this-is-live.
# texture_memory only walks Resources.FindObjectsOfTypeAll<Texture>() and the running mods' content lists ("Read only"
# in JawaBenchTextureMemoryTools); refused here, HEAVY_TEXTURES_MEASURE_REAL_VRAM's A1/A2 read UNMEASURED (exit 3, 2026-11-04).
# pawn_get, flowworks_excavation_report and flowworks_excavation_rect only read (PawnSnapshot; the excavation component's
# getters; "Never mutates anything" in JawaBenchFlowWorksPulseTools): BATCHREADS_BUILD_ROUND_TRIP_CUT's live proof compares
# them with their batch twins, which must not be refused as mutations when an earlier call is INDETERMINATE.
# The rest are the companion tools whose C# Description begins READ ONLY (scene.py's decider) and the pure reads whose
# Description begins "Read ..."; missing here, each was refused as a mutation on a driver crossing or an INDETERMINATE
# marker and the CLI exited 3 (bridge code review 2026-12-13, read-tools-refused-as-mutations).
# selftest_bridge_evidence.py fails when a READ ONLY companion tool is missing here or a name here is no companion tool.
# jawa/thing_read and jawa/comp_read are left out on purpose: they run caller-chosen getters.
READ_ONLY_TOOLS = ("jawa/companion_handshake", "jawa/site_census", "jawa/section_layers", "jawa/running_mods", "jawa/map_info", "jawa/thing_graphic",
                   "jawa/thing_explain", "jawa/texture_memory", "jawa/pawn_get", "jawa/flowworks_excavation_report",
                   "jawa/flowworks_excavation_rect",
                   "jawa/animal_trainable_visibility", "jawa/cell_draw_census", "jawa/colonists_every_map",
                   "jawa/faction_ideo_get", "jawa/flowworks_engine_state", "jawa/flowworks_pit_report",
                   "jawa/harmony_patches", "jawa/letter_list", "jawa/load_stall_probe", "jawa/pawn_render_nodes",
                   "jawa/read_paths", "jawa/research_availability", "jawa/shade_probe", "jawa/shadegrid_read",
                   "jawa/startup_types", "jawa/storyteller_comps", "jawa/texture_export", "jawa/time_clock",
                   "jawa/time_date_at", "jawa/time_perf", "jawa/type_probe",
                   "jawa/pawn_stats", "jawa/thing_stats", "jawa/room_get", "jawa/projectile_damage",
                   "jawa/manhunter_preview", "jawa/glow_at", "jawa/thing_ambient_temp", "jawa/pawn_break_thresholds",
                   "jawa/raid_catalog", "jawa/screen_cells",
                   "deepfire/glow_at",
                   "deepfire/comp_coats")
# jawa/static_call runs ANY static method, so it is mutating by default. These (type, method) pairs are reviewed getters:
# a caller that declares its call read-only (CLI --read-only-static, live_def_check._bridge(read_only_static=True)) passes
# the guard for these and only these. TIDAL_LOCK_FIX_PRESET_NAME_WAS_MISSING's readback was refused as not read-only on
# every relentless live run (RELENTLESS_LIVE_FIX_GAME_UP_NOTHING_MEASURED). Add a pair only after reading its source.
READ_ONLY_STATIC_CALLS = frozenset((
    ("AlienWorlds.PlanetTypeManager", "get_Current"),             # a property getter
    ("HarmonyLib.Harmony", "HasAnyPatches"),                      # Harmony's own query: a dictionary read
    ("Worldbuilder.World_ExposeData_Patch", "get_WorldPresetName"),   # a static property getter
    ("RimMandrake.Biomes.RM_WorldDecals", "Info"),                # builds a string from statics
    ("RimMandrake.Biomes.RM_WorldDecals", "Probe"),               # ContentFinder lookup, no cache, no build
    ("RimMandrake.Biomes.RM_BiomesSettings", "Enabled"),          # a dictionary TryGetValue
    ("RimMandrake.Patches.MetalNonFlammable", "Probe"),           # Flammability.Worker.GetValueAbstract of Wall x some stuffs
    ("RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches", "ProbeStart"),   # notes heights as things are drawn; prints the map mesh again
    ("RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches", "Probe"),        # compares what was noted; changes nothing in the colony
    ("RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches", "ProbeCost"),    # draws the map 80 times with a stopwatch; sets nothing for good
    ("RimMandrake.Pyrelands.PyrelandsMechanicsGate", "get_ShellPresent"),   # a null test on a cached delegate
    ("RimMandrake.Pyrelands.PyrelandsMechanicsGate", "get_ShellOn"),        # the delegate above, i.e. Enabled
    ("RimMandrake.Pyrelands.PyrelandsMechanicsGate", "get_On"),             # pure RM_FireEcoKernel.MechanicsOn
    ("RimMandrake.FlowWorks.Machinery.RM_LineProofs", "ProofPitWater"),     # sums WaterDlAt over a rect; EngineOf only caches
))


# Tools that block on their OWN wall budget before they answer: tool -> (parameter, its C# default, seconds per unit,
# the most the server waits whatever it is passed (None: no cap)). The call's socket timeout is raised to cover that wait
# plus connect, since a cut call leaves an UNKNOWN-outcome marker that refuses every later mutation: jawa/order_pawn
# timeoutSeconds=50 on the 30 s client lost testq J20261210T214537Z-095b45's whole sheet (HARNESS_REPAIR_CAUSE_DE655A6A).
# selftest_rimbridge_server_wait.py reads every C# [Tool] taking int timeoutSeconds/timeoutMs against this table.
# jawa/safe_advance is not here: its start wait has its own rule in _call_one.
SERVER_WAITS = {
    "jawa/order_pawn": ("timeoutSeconds", 30, 1.0, 300),        # 1..300, else Fail at once
    "jawa/pawn_flight": ("timeoutSeconds", 60, 1.0, 300),
    "jawa/pawn_use_ability": ("timeoutSeconds", 30, 1.0, 300),
    "jawa/pawn_use_verb": ("timeoutSeconds", 30, 1.0, 300),
    "jawa/prioritized_work": ("timeoutSeconds", 15, 1.0, 300),
    "jawa/ordered_job": ("timeoutSeconds", 15, 1.0, 300),
    "jawa/do_bill_now": ("timeoutSeconds", 15, 1.0, 300),
    "jawa/artboard_capture": ("timeoutMs", 15000, 0.001, 120000),   # clamped 1000..120000 server-side
    "jawa/artboard_variants": ("timeoutMs", 30000, 0.001, 120000),  # clamped 1000..120000 server-side
    "jawa/frame_burst": ("timeoutMs", 30000, 0.001, 120000),        # clamped 1000..120000 server-side
    "jawa/run_scenes": ("timeoutMs", 600000, 0.001, None),
}


def server_wait_s(tool, params):
    """-> the seconds `tool` may wait on its own wall budget before it answers, or None for a tool that does not."""
    spec = SERVER_WAITS.get(tool)
    if spec is None:
        return None
    name, default, unit, hi = spec
    v = (params or {}).get(name, default)
    if type(v) is not int or v <= 0:
        v = default
    return (v if hi is None else min(v, hi)) * unit


def read_only_static(params):
    """-> None when this jawa/static_call is a reviewed read (READ_ONLY_STATIC_CALLS), else why it is not."""
    p = params if isinstance(params, dict) else {}
    pair = (p.get("type"), p.get("method"))
    if pair == ("System.Environment", "GetEnvironmentVariable") and p.get("args") == "RM_SCENE_STATE":
        return None
    return None if pair in READ_ONLY_STATIC_CALLS else "%s.%s is not a reviewed read-only static call" % pair

# Tools the owner has RETIRED. The bridge still registers them; we refuse to be the
# thing that calls one. A doc saying "don't" is read by whoever already looked it up;
# this is read by whoever didn't.
RETIRED_TOOLS = {
    "jawa/hot_reload_defs": (
        "RETIRED by the owner on 2026-09-03 as unstable.\n"
        "  Measured on the 589-mod list: it hung the bridge ~5 minutes, then left the\n"
        "  game unable to generate ANY pawn - jawa/spawn_pawn NRE'd on Muffalo, Hare,\n"
        "  Colonist, Tribesperson and Villager alike, and vanilla's own debug spawn\n"
        "  named it: \"The given key 'RimWorld.HairDef' was not present in the\n"
        "  dictionary\". Every health flag read green throughout.\n"
        "  DO INSTEAD: deploy the XML and restart on the 19-mod minimal list - 22\n"
        "  seconds - then read the field back with jawa/get_defs.\n"
        "  Ruling: skills/rimworld-modding/SKILL.md #2.\n"
        "  Evidence: infrastructure/state/items/closed/HOT_RELOAD_DEFS_BREAKS_PAWNGEN_1.md\n"
        "  To run the sanctioned re-test (MINIMAL LIST ONLY, where a broken game costs\n"
        "  22 s): set RIMBRIDGE_ALLOW_RETIRED=jawa/hot_reload_defs in the environment."
    ),
}


def _retired(tool):
    """The refusal text for a retired tool, or None. Honours the explicit override."""
    why = RETIRED_TOOLS.get(tool)
    if why is None:
        return None
    allowed = os.environ.get("RIMBRIDGE_ALLOW_RETIRED", "")
    if tool in [t.strip() for t in allowed.split(",") if t.strip()]:
        return None
    return why


class RimBridgeError(RuntimeError):
    """A GABP-level failure: bad handshake, transport break, or tool error."""


class RimBridgeTransportError(RimBridgeError, ConnectionError):
    """A request could not complete on this connection."""


class _RequestNotSent(RimBridgeTransportError):
    """The request deadline expired before any bytes were sent."""


class RetiredToolError(RimBridgeError):
    """The tool exists on the bridge and the owner has retired it. See RETIRED_TOOLS."""


class HeadlessGameError(RimBridgeError):
    """A picture call to a headless game, which draws nothing (game_names.HEADLESS)."""


_PICTURE_TOOL = re.compile(r"screenshot|artboard")


def _hold_time_notice(port):
    """Tell the holder of the game on `port`, on stderr, that its hold is over the time that it asked for, with the runs that
    wait (game_lock.client_notice). A notice never stops a bridge call."""
    try:
        if not 0 <= port - DEFAULT_PORT < 26:
            return
        if _RIMFLOW_DIR not in sys.path:
            sys.path.append(_RIMFLOW_DIR)
        import game_lock
        said = game_lock.client_notice(chr(ord("a") + port - DEFAULT_PORT))
        if said:
            sys.stderr.write(said + "\n")
    except Exception:  # noqa: BLE001 - a lock that cannot be read has its own readers
        pass


# After a new game is up, the companion needs a moment to see that no save was loaded; until then it refuses test tools as if on a
# campaign save. Of five sites that HanSolo's scripts made on NomadH4, three failed in that gap (2026-12-24).
# budget: danger=a companion that never sees the game holds each refused call; longest=5 s (NomadH4, 2026-12-24)
NEW_GAME_S = 50.0


def _too_early(out):
    d = _reply_dict(out)[0]
    return isinstance(d, dict) and d.get("refused") is True and "has not entered this game" in str(d.get("error"))


def _far_game(port):
    """-> (name, machine) of the game on `port` whose process runs on another machine (NomadH1, Nomad), or None."""
    if _RIMFLOW_DIR not in sys.path:
        sys.path.append(_RIMFLOW_DIR)
    import game_names
    return next(((n, game_names.RUNS_ON[n]) for n, _k, _m, l in game_names.HEADLESS
                 if n in game_names.RUNS_ON and DEFAULT_PORT + ord(l) - ord("a") == port), None)


def _picture_refusal(tool, port):
    """-> why a picture call to `port` is refused, or None. Danger: a headless game has no graphics device, so the call
    gives no picture and its error does not say why (design/specs/2026-12-23-more-test-games/boundary.md)."""
    if not _PICTURE_TOOL.search(str(tool)):
        return None
    if _RIMFLOW_DIR not in sys.path:
        sys.path.append(_RIMFLOW_DIR)
    import game_names
    name, mach = next(((n, m) for n, _k, m, l in game_names.HEADLESS if DEFAULT_PORT + ord(l) - ord("a") == int(port)), (None, None))
    return name and ("%s is headless and draws no picture, so %s is not sent.\n  REPAIR: take a windowed game for the "
                     "picture bars (%s)" % (name, tool, ", ".join(game_names.names_on(mach))))


class RaidPausedError(RimBridgeError):
    """A call that stages a raid, while raid tests are paused (rimflow/raid_pause.py; owner, 2026-11-23)."""


def _raid_refusal(tool, params):
    """raid_pause's refusal text for this call, or None. A module that cannot be read refuses a call that names a raid."""
    try:
        if _RIMFLOW_DIR not in sys.path:
            sys.path.append(_RIMFLOW_DIR)
        import raid_pause
        return raid_pause.refuse_call(tool, params)
    except Exception as ex:  # noqa: BLE001
        if "raid" in str(tool) or "lord_assault" in str(tool):
            return "PAUSED: raid tests wait for the tools (and raid_pause.py could not be read: %s: %s)" % (type(ex).__name__, ex)
        return None


# MODCHECK_DRIVERS_HARDEN_OWN_TIMEOUT_MIDCALL: a process that will be hard-killed at a known time (modcheck drivers.py
# sets this to the epoch second of its subprocess timeout) gets no NEW mutating call that could still be in flight
# then: a kill mid call strands an UNKNOWN-outcome marker that refuses every later mutation of the run.
DEADLINE_ENV = "RIMBRIDGE_CALL_DEADLINE"
# budget: danger=a kill in mid call strands an UNKNOWN-outcome marker that refuses every later mutation; ends no work: a
# budget: mutation that could not finish before the caller's own kill does not start
DEADLINE_MARGIN_S = 10.0       # kept clear between a clamped call's own timeout and the kill
# budget: danger=a kill in mid call strands an UNKNOWN-outcome marker that refuses every later mutation; ends no work: a
# budget: mutation that could not finish before the caller's own kill does not start
DEADLINE_MIN_CALL_S = 30.0     # less room than this refuses the mutation (DeadlineError) instead of clamping it


class DeadlineError(RimBridgeError):
    """A mutating call refused before it started: it might not finish before RIMBRIDGE_CALL_DEADLINE."""


def _deadline_left():
    """Seconds until RIMBRIDGE_CALL_DEADLINE: None only when UNSET. A set value that is unparseable or NaN reads as
    already expired (-inf): the process may still be killed at a time it cannot read, so a mutation fails closed
    (RIMBRIDGE_DEADLINE_FIX_NAN_FAILS_OPEN -- 'nan' compared False and let every mutation run). 'inf' is no limit."""
    raw = os.environ.get(DEADLINE_ENV)
    if raw is None:
        return None
    try:
        at = float(raw)
    except ValueError:
        return float("-inf")
    if at != at:   # NaN
        return float("-inf")
    return at - time.time()


class DriverHeldError(RimBridgeError):
    """A mutating call on this machine's game while another live process holds the driver lock."""


CROSS_ENV = "RM_BRIDGE_CROSS_WHY"       # a deliberate crossing: the reason, recorded on the call's evidence row


@functools.lru_cache(maxsize=64)
def _local_host(host):
    """Is `host` this machine's game? Every spelling of loopback (any case, a trailing dot, 127/8, ::1, an IPv4-mapped
    loopback, 0.0.0.0), this machine's own name, and a name that does not resolve (it cannot be shown to be another
    machine) are; an address, or a name resolving only to addresses, off this machine is not. RIMMANDRAKE_FAIL_CLIENT_
    CLOSED_ON_UNREADABLE p1.F2: an exact-case tuple read 'LOCALHOST' as another machine and never asked the lock."""
    h = str(host or "").strip().lower().rstrip(".")
    if h.startswith("[") and h.endswith("]"):
        h = h[1:-1]
    if not h or h == "localhost" or h.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(h.split("%", 1)[0])
    except ValueError:
        ip = None
    if ip is not None:
        ip = getattr(ip, "ipv4_mapped", None) or ip
        return ip.is_loopback or ip.is_unspecified
    if h in (socket.gethostname().lower(), socket.getfqdn().lower()):
        return True
    try:
        addrs = {ai[4][0] for ai in socket.getaddrinfo(h, None)}
    except (OSError, UnicodeError):
        return True
    return not addrs or any(_local_host(a) for a in addrs)


def _driver_crossing(host):
    """The holder's refusal text if a mutation here would cross him, else None. Only this machine's game: the lock
    file is this machine's. The guard lives next door in rimflow; a guard that cannot be imported or raises is a lock
    this process cannot read, so it refuses with the error named (p1.F2; CROSS_ENV still crosses on purpose). What
    host_guard.crossing() itself decides about an unreadable lock FILE stays its own call (it errs toward allowing)."""
    if not _local_host(host):
        return None
    try:
        if _RIMFLOW_DIR not in sys.path:
            sys.path.append(_RIMFLOW_DIR)
        import host_guard
        return host_guard.crossing()
    except Exception as ex:  # noqa: BLE001 - a guard that cannot run must refuse, never allow by default
        why = "the driver lock could not be checked (%s: %s)" % (type(ex).__name__, ex)
        print("[rimbridge_client] %s: refusing mutations" % why, file=sys.stderr)
        return why


class UnknownParameterError(RimBridgeError):
    """A tool was called with an argument key its schema does not declare.

    BRIDGE_DROPS_UNKNOWN_PARAMS_1, proven live 2026-08-26: the bridge DISCARDS a
    key it does not know, silently, and runs the tool on its defaults.

        jawa/new_allowed_area {label: "CHECK_correct"}           -> label "CHECK_correct"
        jawa/new_allowed_area {name:  "CHECK_wrong", banana: 42} -> label "Area 3"   success:true
        jawa/time_clock       {zzz: "nonsense"}                  -> full correct payload

    ⛔ The server is not ours and cannot be changed. This is the CLIENT-side guard,
    and it turns each of those into a loud local failure before a byte is sent.
    """


# --------------------------------------------------------------------------
# token discovery
# --------------------------------------------------------------------------

_PORT_RE = re.compile(r"\[RimBridge\].*?on port\s+(\d+)")
_TOKEN_RE = re.compile(r"\[RimBridge\]\s*Bridge token:\s*([0-9A-Za-z._\-]+)")


def discover_from_log(path=None):
    """Scrape the NEWEST '[RimBridge] ... on port N' / 'Bridge token: X' pair.

    Returns (host, port, token); port/token are None if the log has no bridge
    lines. Last match wins on purpose - Player.log is append-only across
    restarts, so the first match is usually a dead session from hours ago.
    """
    paths = [path] if path else list(_player_log_candidates())
    port = token = None
    for candidate in paths:
        port = token = None
        try:
            with open(candidate, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if "[RimBridge]" not in line:
                        continue
                    m = _PORT_RE.search(line)
                    if m:
                        port = int(m.group(1))
                    m = _TOKEN_RE.search(line)
                    if m:
                        token = m.group(1)
        except OSError:
            continue
        if token:
            break
    if token is None and port is None:
        return DEFAULT_HOST, None, None
    return DEFAULT_HOST, port, token


def resolve_endpoint(host=None, port=None, token=None, log_path=None):
    """CLI arg > env > a named game's own > Player.log > module default, per field independently."""
    log_host = log_port = log_token = None
    if NAMED_GAME:
        import game_instance
        log_port, log_token = game_instance.port(), game_instance.read_token()
    elif host is None or port is None or token is None:
        log_host, log_port, log_token = discover_from_log(log_path)

    host = host or os.environ.get("RIMBRIDGE_HOST") or log_host or DEFAULT_HOST
    if port is None:
        env_port = os.environ.get("GABP_SERVER_PORT")
        port = int(env_port) if env_port else (log_port or DEFAULT_PORT)
    token = token or os.environ.get("GABP_TOKEN") or log_token or DEFAULT_TOKEN
    return host, int(port), token


# --------------------------------------------------------------------------
# the bridge
# --------------------------------------------------------------------------

# The companion reads these from the RAW argument dictionary at the binder, on every tool, and refuses a stale target
# (JawaBenchCompanionSafety.CheckReserved; the handshake lists them as reservedArgs). No tool declares them, so
# check_params must not refuse them (selftest_rimbridge_reserved_args.py).
RESERVED_ARGS = frozenset(("expectGameEpoch", "expectMapId", "expectCurrentMapId"))


class RimBridge:
    """One GABP session over one TCP socket.

    Not thread-safe and not meant to be: the bridge serialises onto RimWorld's
    main thread anyway, so a second concurrent caller buys nothing but
    interleaved frames.
    """

    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, token="", timeout=time_budget.BRIDGE_CALL_S,
                 # budget: danger=a port that never answers holds the connect; never reached in the 14 days to 2026-11-24; no
                 # budget: record of its run
                 connect_timeout=5.0, client_name="rimbridge_client.py"):
        self.host = host
        self.port = int(port)
        self.token = token or ""
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        self.client_name = client_name
        self.sock = None
        self.buf = bytearray()
        # tool name -> set of declared argument keys. Populated lazily on the first
        # guarded call; None until then, and a tool absent from it is UNCHECKED,
        # never "has no parameters". See _declared_params.
        self._param_index = None
        self.welcome = None
        self.events = []          # unsolicited event envelopes seen while reading
        self._session_started = None
        self._session_calls = 0
        self._session_tools = {}
        self._had_socket = False  # set when close() drops a socket: None before it = never opened, after it = closed

    # -- lifecycle ---------------------------------------------------------

    def connect(self):
        """Open the socket and complete session/hello. Raises on refusal. Under the door's flag a connect to a live game's
        port raises TEST READ LIVE STATE (rimflow/test_process.refuse_live_read); a test's own fake port passes."""
        if self.port in LIVE_GAME_PORTS:
            rimflow = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow")
            if rimflow not in sys.path:
                sys.path.insert(0, rimflow)
            import test_process
            test_process.refuse_live_read("a live game (the bridge on port %d)" % self.port)
        _hold_time_notice(self.port)
        try:
            self.sock = socket.create_connection((self.host, self.port),
                                                 timeout=self.connect_timeout)
        except OSError as ex:
            away = _far_game(self.port)
            if away:
                raise RimBridgeError(
                    "COULD NOT LOOK: no connection to %s on port %d (%s). The game runs on %s; it is not started, or %s "
                    "does not answer.\n  LOOK: python3 src/RimMandrake/Utils/nomad_game.py state" % (
                        away[0], self.port, ex, away[1], away[1])) from ex
            # Under WSL this is never "the game is down" -- RimBridge binds
            # Windows loopback and WSL2 is NAT-mode, so there is no route at
            # all. Saying "is RimWorld running?" here sends the reader to check
            # a game that is running fine. Name the real cause instead.
            if WSL:
                raise RimBridgeError(
                    WSL_NO_ROUTE + ", and no amount of "
                    "retrying will fix it.\n"
                    "  RimBridge binds Windows loopback; WSL2 is NAT-mode, so "
                    "%s:%s has no route from here.\n"
                    "  This says NOTHING about whether RimWorld is running.\n"
                    "  Re-run under Windows Python:  python.exe %s"
                    % (self.host, self.port,
                       " ".join(sys.argv) or "<your script>")) from ex
            raise RimBridgeError(
                "cannot reach the bridge at %s:%s (%s) - is RimWorld running "
                "with RimBridgeServer enabled?" % (self.host, self.port, ex)) from ex
        try:
            self.sock.settimeout(self.timeout)
            self.welcome = self._hello()
        except BaseException:
            self.close()
            raise
        self._session_begin()
        return self

    def _session_begin(self):
        """Open this connection's session row: its calls are counted, in total and per tool, until close or exit."""
        self._session_started = time.time()
        self._session_calls = 0
        self._session_tools = {}
        _OPEN_SESSIONS.add(self)

    def _session_end(self, unclosed=False):
        if self._session_started is not None:
            _log_session(self._session_started, self._session_calls, self.client_name, self._session_tools, unclosed)
            self._session_started = None
        _OPEN_SESSIONS.discard(self)

    def close(self):
        self._session_end()
        if self.sock is not None:
            self._had_socket = True
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        self.buf = bytearray()
        self.abandoned = set()
        self._param_index = None
        self._safe_advance_ok = None

    def __enter__(self):
        if self.sock is None:
            self.connect()
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    # -- framing -----------------------------------------------------------

    # BRIDGE_DEADLINES_UNIFY_ONE_ABSOLUTE_POLICY: a request's limit is ONE absolute monotonic instant
    # (load_policy.Deadline, set in _request); every blocking read gets only the time left, so an event flood or a
    # byte trickle can no longer reset a per-read timeout and stretch a call forever (GPT N04). A timeout mid-frame
    # KEEPS self.buf (parser state preserved, never re-parsed from mid-frame; the late reply is dropped as
    # abandoned). A frame that cannot be parsed (bad/negative/oversize Content-Length, runaway header, bad JSON)
    # CLOSES the connection: the stream position is unknowable, so the operation is indeterminate, never guessed.
    MAX_HEADER_BYTES = 8192
    MAX_FRAME_BYTES = 256 * 1024 * 1024

    def _send(self, envelope):
        if self.sock is None:
            if not self._had_socket:
                # a harness bug, not a bridge state: read as a dead connection it was routed as a game-lane environment
                # cause (GAMEENV_FIX_PROOFSITE_6C84B4B3_ITEMS_WAIT)
                raise RimBridgeError("bridge never connected: this RimBridge was built but never opened; call connect() "
                                     "or use `with`")
            raise RimBridgeError("bridge connection is closed (an earlier malformed frame or EOF); reconnect")
        body = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
        head = ("Content-Length: %d\r\nContent-Type: application/json\r\n\r\n"
                % len(body)).encode("ascii")
        deadline = getattr(self, "_deadline", None)
        left = deadline.remaining() if deadline is not None else self.timeout
        if deadline is not None and left <= 0:
            # Nothing of this request is on the wire: its deadline ran out before the send. A negative socket timeout
            # is a raw ValueError that escaped every RimBridgeError handler (MEASURED live on ArchSmall 2026-12-02,
            # slender proof step 7; in a pipelined call_many it left a sent request's reply unread and unabandoned).
            self._timed_out(deadline, before_send=True)
        try:
            self.sock.settimeout(left)
            self.sock.sendall(head + body)
        except OSError as ex:
            self.close()
            raise RimBridgeTransportError("bridge send failed (%s); connection closed" % ex) from ex

    def _malformed(self, why):
        snippet = self.buf[:120]  # cut-ok: a snippet of a raw protocol buffer that may be megabytes; the buffer is the full text
        self.close()
        self.buf = bytearray()
        raise RimBridgeTransportError("malformed bridge frame (%s): %r; connection closed, any call in flight is INDETERMINATE"
                             % (why, snippet))

    def _recv_raw(self):
        """Read exactly one framed JSON message. Tolerates LF-only headers."""
        while True:
            i_crlf, i_lf = self.buf.find(b"\r\n\r\n"), self.buf.find(b"\n\n")
            if i_crlf >= 0 or i_lf >= 0:
                break
            if len(self.buf) > self.MAX_HEADER_BYTES:
                self._malformed("no header end within %d bytes" % self.MAX_HEADER_BYTES)
            self._fill()
        # the EARLIER separator ends this header: a later CRLF pair belongs to the body or the next frame
        sep = b"\n\n" if i_crlf < 0 or (0 <= i_lf < i_crlf) else b"\r\n\r\n"
        head = self.buf[:i_lf if sep == b"\n\n" else i_crlf]
        length = None
        for line in head.decode("ascii", "replace").splitlines():
            if line.lower().startswith("content-length:"):
                raw = line.split(":", 1)[1].strip()
                if not raw.isdigit():
                    self._malformed("Content-Length %r" % raw)
                length = int(raw)
        if length is None:
            self._malformed("no Content-Length header")
        if length > self.MAX_FRAME_BYTES:
            self._malformed("Content-Length %d over the %d cap" % (length, self.MAX_FRAME_BYTES))
        start = len(head) + len(sep)          # self.buf is consumed only once the whole frame is here
        while len(self.buf) < start + length:
            self._fill()
        body, self.buf = self.buf[start:start + length], self.buf[start + length:]
        try:
            msg = json.loads(body.decode("utf-8"))
        except ValueError as ex:
            self._malformed("body is not UTF-8 JSON: %s" % ex)
        if not isinstance(msg, dict):
            self._malformed("JSON envelope is not an object")
        return msg

    def _fill(self):
        dl = getattr(self, "_deadline", None)
        while True:
            left = dl.remaining() if dl is not None else self.timeout
            if dl is not None and left <= 0:
                self._timed_out(dl)
            # Inside a request the read waits in slices: a slice that brings no byte asks whether the game process is
            # still there, so a dead game is found in LIVENESS_SLICE_S and not at the call limit (BRIDGE_CALL_S).
            sliced = dl is not None and left > LIVENESS_SLICE_S
            try:
                self.sock.settimeout(LIVENESS_SLICE_S if sliced else left)
                chunk = self.sock.recv(65536)
            except socket.timeout as ex:
                if sliced:
                    self._peer_gone_check()
                    continue
                if dl is not None:
                    self._timed_out(dl, ex)
                raise RimBridgeError(
                    "timed out after %ss waiting for the bridge; RimWorld may be in a "
                    "long event or the call may be frame-bound" % self.timeout) from ex
            except OSError as ex:
                self.close()
                raise RimBridgeTransportError("bridge receive failed (%s); connection closed" % ex) from ex
            break
        if not chunk:
            self.close()
            away = _far_game(self.port)
            raise RimBridgeTransportError("bridge closed the connection" + (
                ": COULD NOT LOOK, %s runs on %s and the connection to it ended; the call in flight is INDETERMINATE and no "
                "test failed by this" % away if away else ""))
        self.buf += chunk

    def _peer_alive(self):
        """The liveness reading: True/False when the process list says whether the game that owns this client's port is
        running, None (UNKNOWN: keep waiting) when it cannot say (a remote host, a port of no instance, the list did not
        answer, RIMBRIDGE_ALIVE_PROBE=off). Read-only."""
        if os.environ.get("RIMBRIDGE_ALIVE_PROBE") == "off":
            return None
        try:
            if self.host not in ("127.0.0.1", "localhost", "::1"):
                return None
            idx = self.port - DEFAULT_PORT
            if not 0 <= idx < 26:
                return None
            import game_instance
            return game_instance.running(chr(ord("a") + idx))
        except Exception:  # noqa: BLE001 - Blind, InstanceError, a missing powershell: all read UNKNOWN, never DEAD
            return None

    def _peer_gone_check(self):
        """No byte came for a slice: close and raise when the game for this port is measured gone."""
        if self._peer_alive() is False:
            self.close()
            raise RimBridgeTransportError("bridge game process gone: no game is running for %s:%s and no byte came for "
                                          "%.1f s; connection closed, any call in flight is INDETERMINATE"
                                          % (self.host, self.port, LIVENESS_SLICE_S))

    def _timed_out(self, dl, cause=None, *, before_send=False):
        """The absolute call deadline passed. The message starts 'timed out' (call() and _request key on it) and
        states whether the game process is alive; nothing is killed."""
        n_ev = len(self.events) - getattr(self, "_events_at_send", len(self.events))
        msg = ("timed out: %s (%d event(s) arrived meanwhile; RimWorld may be in a long event or the call may be "
               "frame-bound)" % (load_policy.deadline_exceeded("bridge request", dl.elapsed(), dl.limit_s,
                                                                 alive=self._alive_probe()), n_ev))
        error = _RequestNotSent if before_send else RimBridgeTransportError
        raise error(msg) from cause

    def _alive_probe(self):
        """Game liveness for a deadline message. RIMBRIDGE_ALIVE_PROBE=off reads UNKNOWN without asking (tests)."""
        if os.environ.get("RIMBRIDGE_ALIVE_PROBE") == "off":
            return None
        return load_policy.game_alive()

    def _recv_response(self, want_id):
        """Read until the response with our id arrives; park events aside."""
        while True:
            msg = self._recv_raw()
            if msg.get("type") == "event":
                self.events.append(msg)
                continue
            if msg.get("id") == want_id or want_id is None:
                return msg
            if msg.get("id") in getattr(self, "abandoned", ()):
                # The late answer to a request this client already gave up on (timed out). MEASURED live 2026-10-01:
                # FlowWorks' heavy flood ticks outran the call timeout, and the late reply then made every LATER call
                # in the run die with "unexpected response id". It belongs to nobody; drop it.
                self.abandoned.discard(msg.get("id"))
                continue
            # A response for some other id means the stream desynced.
            self.close()
            raise RimBridgeTransportError("unexpected response id %r (wanted %r)" % (msg.get("id"), want_id))

    def _request(self, method, params=None):
        rid = str(uuid.uuid4())
        # fixed now; nothing arriving later moves it (timeout None = block, as socket.settimeout(None) always did)
        self._deadline = load_policy.Deadline(self.timeout) if self.timeout is not None else None
        self._events_at_send = len(self.events)
        try:
            self._send({
                "v": GABP_VERSION,
                "id": rid,
                "type": "request",
                "method": method,
                "params": params or {},
            })
            msg = self._recv_response(rid)
        except RimBridgeError as ex:
            if str(ex).startswith("timed out") and not isinstance(ex, _RequestNotSent):
                if not hasattr(self, "abandoned"):
                    self.abandoned = set()
                self.abandoned.add(rid)
            raise
        finally:
            self._deadline = None
        err = msg.get("error")
        if err:
            raise RimBridgeError("%s failed: %s" % (
                method, err.get("message") if isinstance(err, dict) else err))
        return msg.get("result")

    # -- handshake ---------------------------------------------------------

    def _hello(self):
        params = {
            "token": self.token,
            "bridgeVersion": BRIDGE_VERSION,
            "platform": sys.platform,
            "clientInfo": {
                "name": self.client_name,
                "version": "1.0.0",
                "author": "rimworld-project",
            },
        }
        try:
            return self._request("session/hello", params)
        except RimBridgeError as ex:
            if "Invalid session/hello parameters" not in str(ex):
                raise
            # Fall back to the minimum the server documents as required.
            return self._request("session/hello", {"token": self.token})

    # -- public API --------------------------------------------------------

    def list_tools(self):
        """tools/list -> the live tool descriptors. Never mutates."""
        result = self._request("tools/list") or {}
        return result.get("tools", [])

    # --- the unknown-parameter guard --------------------------------------
    #
    # The descriptor key holding a tool's schema is not something this client can
    # know offline, and guessing one and finding nothing would make the guard pass
    # everything - the exact failure it exists to prevent. So it tries the
    # candidates in order and, when none of them yields keys, says UNCHECKED out
    # loud rather than returning a clean answer.
    _SCHEMA_KEYS = ("inputSchema", "input_schema", "parameters", "schema", "arguments")

    @staticmethod
    def _declared_params(descriptor):
        """The argument keys a tool descriptor declares, or None if UNMEASURABLE.

        ⛔ Returns None - NOT an empty set - when no schema can be found. An empty
        set would read as "this tool takes no arguments" and reject every correct
        call; None means "this client could not look", and the caller warns.
        """
        if not isinstance(descriptor, dict):
            return None
        for key in RimBridge._SCHEMA_KEYS:
            node = descriptor.get(key)
            if isinstance(node, dict):
                props = node.get("properties")
                if isinstance(props, dict):
                    # An EMPTY dict is a real, common shape (51/432 live tools,
                    # rimworld/get_game_info among them) meaning "declares zero
                    # params" - not "no schema found". The old `and props` here
                    # made every such tool read UNCHECKED, silently disabling the
                    # unknown-parameter guard on exactly the tools where a typo'd
                    # key is most likely: one that takes no real arguments at all.
                    return set(props.keys())
                if node and "properties" not in node and all(isinstance(k, str) for k in node):
                    # a bare {name: spec} map rather than a JSON-Schema object
                    return set(node.keys())
        return None

    def _param_map(self):
        if self._param_index is None:
            index = {}
            for d in self.list_tools():
                name = d.get("name") if isinstance(d, dict) else None
                if name:
                    index[name] = self._declared_params(d)
            self._param_index = index
        return self._param_index

    def check_params(self, tool, params):
        """Raise UnknownParameterError for any key the tool does not declare.

        Returns a one-line reason string when the check could NOT be made, and None
        when it passed. A caller that ignores the return value still gets the raise.
        """
        if not params:
            return None
        try:
            declared = self._param_map().get(tool, "missing")
        except Exception as exc:                      # a tools/list failure must not
            return "UNCHECKED: tools/list failed (%s)" % exc   # break the call itself
        if declared == "missing":
            return "UNCHECKED: %s is not in tools/list" % tool
        if declared is None:
            return "UNCHECKED: no readable schema on %s" % tool
        unknown = sorted(k for k in params if k not in declared and k not in RESERVED_ARGS)
        if unknown:
            raise UnknownParameterError(
                "%s does not declare %s. The bridge would DISCARD %s silently and run "
                "on its defaults, returning success. Declared: %s"
                % (tool, ", ".join(unknown),
                   "them" if len(unknown) > 1 else "it",
                   ", ".join(sorted(declared)) or "(none)"))
        return None

    def call(self, tool, params=None, check=True):
        """tools/call (see _call_one). A paused rimworld/step_game_ticks of more than tickburst_step.ONE_FRAME_MAX
        ticks is sent through tickburst_step.advance instead (many ticks per frame; RM_STEP_PATH=slow undoes it, a
        `with tickburst_step.one_tick_per_frame():` block keeps one call literal).
        After a load, a new game or a clock advance, site_watch takes the quiet reading of every map and journals it for
        this game (RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED): no route can skip it. It never raises.
        Every call, its time, its reply's tick and pause, and its failure go to the scene's telemetry record
        (scene_telemetry.note; design/specs/2026-12-15-scene-telemetry/boundary.md); a failure prints at once."""
        t0 = time.time()
        try:
            out = self._call_routed(tool, params, check)
        except BaseException as exc:
            _telemetry(tool, params, self, t0, None, exc)
            raise
        _telemetry(tool, params, self, t0, out, None)
        if tool in _SITE_TRIGGERS:
            import site_watch
            site_watch.after_call(self, tool, params, out)
        return out

    def _call_routed(self, tool, params=None, check=True):
        if tool == "rimworld/step_game_ticks":
            import tickburst_step as TS
            p = params or {}
            n = p.get("ticks")
            # Additional keys and nonpositive/special timeouts keep the literal tool's contract.
            known = {"ticks", "pauseFirst", "timeoutMs"} | RESERVED_ARGS
            timeout_ms = p.get("timeoutMs")
            if (type(p.get("ticks")) is int and TS.fast_wanted(n, p.get("pauseFirst", True))
                    and p.get("pauseFirst", True) is True and not (p.keys() - known)
                    and (timeout_ms is None or type(timeout_ms) is int and timeout_ms > 0)):
                if check:
                    unchecked = self.check_params(tool, p)
                    if unchecked:
                        print("[rimbridge_client] %s -> %s" % (tool, unchecked), file=sys.stderr)
                guard = {k: p[k] for k in RESERVED_ARGS if k in p}
                reply = None

                def gated_call(name, **args):
                    nonlocal reply
                    if args.get("action") == "status":
                        return self._call_one(name, args, check=False)
                    reply = self._call_one(name, dict(args, **guard), check=False)
                    return reply

                gate = TS._GateSession(gated_call)
                gate._safe_advance_ok = getattr(self, "_safe_advance_ok", None)
                if TS._clockgate().has_safe_advance(gate):
                    self._safe_advance_ok = gate._safe_advance_ok
                    result = TS.advance(gated_call, n, session=gate, timeout_ms=timeout_ms)
                    return _rewrap(reply, result, _reply_dict(reply)[1])
        if tool == "rimworld/list_debug_action_children" and "offset" not in (params or {}):
            return self._debug_children_all_pages(params, check)
        out = self._call_one(tool, params, check)
        t0 = time.time()
        while _too_early(out) and time.time() - t0 < NEW_GAME_S:      # the refused call never ran: it is sent again
            time.sleep(1)
            out = self._call_one(tool, params, check)
        return out

    def _debug_children_all_pages(self, params, check):
        """The server pages a debug-tree level (40 of 443 under Actions on 1.7); a caller that gives no offset gets
        every child, and the joined reply's page reads whole (selftest_debug_children_all_pages)."""
        out = self._call_one("rimworld/list_debug_action_children", params, check)
        d, wrapped = _reply_dict(out)
        if not isinstance(d, dict):
            return out
        kids = list(d.get("children") or [])
        nxt = (d.get("page") or {}).get("nextOffset")
        while type(nxt) is int and nxt > 0:
            more, _ = _reply_dict(self._call_one("rimworld/list_debug_action_children",
                                                 dict(params or {}, offset=nxt), check))
            if not isinstance(more, dict) or not more.get("children"):
                break   # the joined page keeps nextOffset, so a reader sees the read stopped short
            kids += more["children"]
            nxt = (more.get("page") or {}).get("nextOffset")
        d = dict(d, children=kids)
        if isinstance(d.get("page"), dict):
            d["page"] = dict(d["page"], returned=len(kids), nextOffset=nxt)
        return _rewrap(out, d, wrapped)

    def _call_one(self, tool, params=None, check=True):
        """tools/call. NOTHING here stops you calling a destructive tool.

        🔑 It DOES stop you calling one with a misspelled argument: `check` runs the
        unknown-parameter guard first (BRIDGE_DROPS_UNKNOWN_PARAMS_1). Pass
        check=False only when you mean to send a key the schema does not declare.
        """
        why = _retired(tool)
        if why is not None:
            raise RetiredToolError("%s is RETIRED - refusing to call it.\n  %s" % (tool, why))
        raid = _raid_refusal(tool, params)
        if raid is not None:
            raise RaidPausedError(raid)
        blind = _picture_refusal(tool, self.port)
        if blind:
            raise HeadlessGameError(blind)
        if check:
            unchecked = self.check_params(tool, params)
            if unchecked:
                print("[rimbridge_client] %s -> %s" % (tool, unchecked), file=sys.stderr)
        mutating = not self.looks_read_only(tool, params)
        crossed = None
        call_timeout = self.timeout
        server_ms = (params or {}).get("timeoutMs")
        # a tool that is not in SERVER_WAITS but is given timeoutMs (jawa/safe_advance start, rimworld/start_debug_game_ready)
        # waits that long on its own wall budget: the call covers it and then one more call limit
        waits_ms = (tool not in SERVER_WAITS and type(server_ms) is int and server_ms > 0
                    and (tool != "jawa/safe_advance" or (params or {}).get("action", "start") == "start"))
        if waits_ms and call_timeout is not None and server_ms / 1000 + self.connect_timeout > call_timeout:
            call_timeout = server_ms / 1000 + max(self.timeout, self.connect_timeout)
        wait = server_wait_s(tool, params)
        if wait is not None and call_timeout is not None:
            # a limit that would cut the tool's own wait is raised to that wait plus one more call limit for the work after it
            # (a read-back that waits on slow frames); a limit that already covers the wait and a connect is left as it was
            if wait + self.connect_timeout > call_timeout:
                call_timeout = wait + max(self.timeout, self.connect_timeout)
        if mutating:
            crossed = _driver_crossing(self.host)
            if crossed and not os.environ.get(CROSS_ENV):
                raise DriverHeldError("refusing %s: %s. Wait for `rimflow bridge who` to read free, or take the bridge; "
                                      "to cross him on purpose set %s=<why>" % (tool, crossed, CROSS_ENV))
            left = _deadline_left()
            if left is not None and (call_timeout is None or left < call_timeout + self.connect_timeout + DEADLINE_MARGIN_S):
                # TESTQ_ROWS_MEASURE_THE_UNMEASURED_THIRD: the call's timeout is CLAMPED to the room left, and only a
                # room under DEADLINE_MIN_CALL_S refuses. Refusing whenever the room was under the full timeout made
                # a driver whose kill time is within one call timeout of its start (sprinkler_live: 600 s driver,
                # 600 s calls) refuse its FIRST mutation on every testq run, and cost every driver its last ten
                # minutes (thirst_live: the settings restore refused at 1195 s of 1800). A clamped call that does
                # time out leaves the same INDETERMINATE marker the kill would have; one that answers, as most do in
                # seconds, leaves none.
                room = left - self.connect_timeout - DEADLINE_MARGIN_S
                if room < DEADLINE_MIN_CALL_S:
                    raise DeadlineError("refusing %s: %.0f s to %s (=%r), under the %.0f s minimum call room after "
                                        "%.0f s connect + %.0f s margin: a kill mid call would strand an "
                                        "UNKNOWN-outcome marker"
                                        % (tool, max(left, 0), DEADLINE_ENV, os.environ.get(DEADLINE_ENV),
                                           DEADLINE_MIN_CALL_S, self.connect_timeout, DEADLINE_MARGIN_S))
                call_timeout = room
                if waits_ms:
                    params = dict(params, timeoutMs=min(server_ms, max(1, int((room - self.connect_timeout) * 1000))))
                if wait is not None and wait > room - self.connect_timeout:
                    # the game must give up before the clamped call does, or the cut leaves the UNKNOWN marker
                    name, _default, unit, _hi = SERVER_WAITS[tool]
                    params = dict(params or {}, **{name: max(1, int((room - self.connect_timeout) / unit))})
            # RIMMANDRAKE_SCOPE_BRIDGE_MARKER_TO_ITS_GAME_A_STOPS_B: the danger is a retry applying an unknown call twice
            # on ITS game. A call to another game cannot do that, so a marker recorded at another endpoint is left for
            # its own game and refuses nothing here (game a's dead FlowWorks call stopped every game-b mutation,
            # 2026-11-21). A marker with no endpoint still refuses: fail closed.
            here = "%s:%s" % (self.host, self.port)
            ours = lambda recs: [p for p in recs if not p.get("endpoint") or _same_endpoint(p["endpoint"], here)]
            pending = ours(outstanding_indeterminate())
            if pending:
                pending = ours(reconcile_auto()[1])
            if pending:
                pending = ours(reconcile_read(self)[1])
            if pending:
                raise IndeterminateError(
                    "refusing %s: %d earlier mutating call(s) have an UNKNOWN outcome (%s). A retry could apply it "
                    "twice. Read the game with read-only calls, then record the answer:\n  python "
                    "rimbridge_client.py --reconcile [--resolve CID --as applied|not-applied|partial --note \"...\"]"
                    % (tool, len(pending), ", ".join("%s %s: %s" % (p.get("cid"), p.get("tool"), p.get("left_why"))
                                                     for p in pending[:3])))
        cid = uuid.uuid4().hex[:16]
        sent_after = time.time()
        start = {"ev": "start", "cid": cid, "run": _RUN_ID, "t": _ev_stamp(sent_after),
                 "sent_after": sent_after, "tool": tool,
                 "args_sha256": _args_sha(params), "mutating": mutating, "pid": os.getpid(), "os": os.name,
                 "pid_start": _proc_start(os.getpid()),
                 "seat": os.environ.get("RIMFLOW_SEAT") or os.environ.get("AGENT_SEAT"),
                 "lineage": os.environ.get("RM_BRIDGE_LINEAGE") or None,   # bridge_concurrency_guard.LINEAGE_ENV
                 "script": os.path.basename(sys.argv[0]) if sys.argv else "", "client": self.client_name,
                 "endpoint": "%s:%s" % (self.host, self.port)}
        if crossed:
            start["crossed_holder"] = "%s: %s" % (os.environ[CROSS_ENV], crossed)
        try:
            _evidence(start, required=mutating)
            if mutating:
                _inflight_write(dict(start, status="in-flight"))
        except OSError as ex:
            raise RimBridgeError("refusing mutating call %s: its evidence (intent) could not be recorded at %s "
                                 "(%s)" % (tool, EVIDENCE_LOG, ex))
        _ACTIVE.add(cid)
        t0 = time.time()
        self._session_calls += 1
        self._session_tools[tool] = self._session_tools.get(tool, 0) + 1
        full = self.timeout
        try:
            if call_timeout != full:
                self._set_call_timeout(call_timeout)
            out = self._request("tools/call", {"name": tool, "arguments": params or {}})
        except RimBridgeError as ex:
            answered = " failed: " in str(ex)          # the server replied with an error: outcome known
            if isinstance(ex, _RequestNotSent):
                status = "not-sent"
            else:
                status = "error" if answered else ("INDETERMINATE" if mutating else "lost")
            timed_out = "timed out" in str(ex).lower()
            # outcome/transport/timeout folded in from the retired rimdrive.obs_events (design 08 P5)
            outcome = "error" if answered else ("timeout" if timed_out else "lost")
            _evidence(dict({"ev": "end", "cid": cid, "status": status, "ms": int((time.time() - t0) * 1000),
                            "error": str(ex), "t": _ev_now(), "outcome": outcome, "timeout": timed_out,
                            "transport": "ok" if answered else outcome}, **_stall_fields(t0)))
            if mutating and status == "INDETERMINATE":
                _mark_indeterminate(start, str(ex))
                action = (params or {}).get("action")
                can_read_back = (tool in RUN_TOOLS and action == "start"
                                 or tool == "jawa/session" and action in ("open", "close", "abort"))
                if can_read_back and EVIDENCE_LOG:
                    ex.indeterminate_cid = cid
            elif mutating:
                _inflight_clear(cid)
            _ACTIVE.discard(cid)
            raise
        except BaseException as ex:
            _ACTIVE.discard(cid)                      # KeyboardInterrupt etc: marker stays, read as orphaned
            # Name the exception: a bare "client interrupted" left testq J20261026T182927Z-c2508c's set_fog death
            # (an OSError/ValueError escaping the socket read <1 s after the send, game alive) undiagnosable.
            why = "client interrupted: %s: %s" % (type(ex).__name__, str(ex))
            try:
                _evidence(dict({"ev": "end", "cid": cid, "status": "INDETERMINATE" if mutating else "lost",
                                "ms": int((time.time() - t0) * 1000), "error": why, "t": _ev_now(),
                                "outcome": "lost", "timeout": False, "transport": type(ex).__name__}, **_stall_fields(t0)))
            except Exception:  # noqa: BLE001 - evidence is best effort here; the original exception must propagate
                pass
            if mutating:
                _mark_indeterminate(start, why)
            raise
        finally:
            if call_timeout != full:
                self._set_call_timeout(full)
        # p1.F8: the success a tool answers sits inside the MCP content text; the outer dict alone read "ok" for it
        reply = _reply_dict(out)[0]
        ok_success = reply.get("success") if isinstance(reply, dict) else None
        _evidence(dict({"ev": "end", "cid": cid, "status": "ok", "ms": int((time.time() - t0) * 1000), "t": _ev_now(),
                        "success": ok_success, "outcome": "reply_fail" if ok_success is False else "ok",
                        "timeout": False, "transport": "ok"}, **_stall_fields(t0)))
        if mutating:
            _inflight_clear(cid)
        _ACTIVE.discard(cid)
        _settings_debt(tool, params, out, self.sock)
        _note_call(tool, params, int((time.time() - t0) * 1000), not mutating)
        if tool == LOAD_READY_TOOL:
            out = self._settle_load_ready(params, out)
        if tool in SHOT_TOOLS:
            out = self._explain_shot_timeout(out)
        return out

    def _explain_shot_timeout(self, out):
        """RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH: on RimWorld 1.7 (Waylith) a screenshot is written
        only from a rendered frame, and a window that does not present (minimized, session locked, console display off
        with the render guard off, cloaked by the shell) runs the game update but renders nothing, so the bridge answers
        SHOT_TIMEOUT_TEXT (JawaBenchRenderGuard.cs holds the proof). That reply gets the window's render state
        (jawa/render_state action=read) and the named reason in its message, so a run that could not look says why. The
        reply stays a failure; a render state that cannot be read is said to be unread."""
        d, wrapped = _reply_dict(out)
        if not isinstance(d, dict) or d.get("success") is not False or SHOT_TIMEOUT_TEXT not in str(d.get("message")):
            return out
        try:
            rs = _reply_dict(self._call_one("jawa/render_state", {"action": "read"}, check=False))[0]
        except RimBridgeError as ex:
            rs = {"success": False, "message": str(ex)}
        d = dict(d)
        if not isinstance(rs, dict) or rs.get("success") is not True:
            why = (rs.get("message") or rs.get("readError") or rs.get("error")) if isinstance(rs, dict) else rs
            d["message"] = "%s (render state unread: %s)" % (d.get("message"), why)
            return _rewrap(out, d, wrapped)
        d["renderState"] = rs
        if rs.get("shouldPresent") is False:
            d["message"] = "%s The game window draws no frames (%s): RimWorld 1.7 writes a screenshot only from a " \
                "rendered frame." % (d.get("message"), ", ".join(_no_frame_reasons(rs)))
        elif rs.get("shouldPresent") is True:
            d["message"] = "%s The game window presents frames: the cause is not occlusion." % d.get("message")
        else:
            d["message"] = "%s (render state: waylith=%s, shouldPresent unread)" % (d.get("message"), rs.get("waylith"))
        return _rewrap(out, d, wrapped)

    def _settle_load_ready(self, params, out, sleep=time.sleep, clock=time.monotonic):
        """BRIDGE_LOAD_FIX_READY_WHILE_INITIALIZING (live r8, 2026-10-26): the first load_game_ready after a cold launch
        answered success / game_loaded while programState stayed MapInitializing for minutes (a SmashTools
        DetachedMapComponentCache duplicate key thrown in Map.FinalizeLoading), so every later tick was refused. A success
        reply is therefore held until get_game_info reads programState Playing; one that never gets there within
        LOAD_READY_WAIT_S (env RIMBRIDGE_LOAD_READY_WAIT_S, capped by the call deadline) comes back success False with
        `stuckProgramState`. RIMMANDRAKE_WAIT_LOAD_READY_UNTIL_CURRENTMAP_SET (SteveDesktop 2026-11-12): Playing is read
        before Find.CurrentMap is set, and the first jawa/map_info then answers "No current map", so the hold also waits,
        in the same budget, for jawa/map_info to answer success; one that never does comes back success False with
        `noCurrentMap`. An explicit readiness other than "playable" (e.g. "mapData", asked for mid-load on purpose) is
        passed through untouched, as is a failure reply."""
        readiness = (params or {}).get("readiness")
        if readiness not in (None, "", "playable"):
            return out
        d, wrapped = _reply_dict(out)
        if not isinstance(d, dict) or d.get("success") is not True:
            return out
        try:
            budget = float(os.environ.get(LOAD_READY_WAIT_ENV) or LOAD_READY_WAIT_S)
        except ValueError:
            budget = LOAD_READY_WAIT_S
        left = _deadline_left()
        if left is not None:
            budget = max(0.0, min(budget, left - self.connect_timeout - DEADLINE_MARGIN_S))
        t0 = clock()
        st, err, no_map = None, None, False

        def poll(tool):
            remaining = budget - (clock() - t0)
            if remaining <= 0:
                raise RimBridgeError("load settlement deadline reached")
            full = self.timeout
            try:
                # One unresponsive read must leave room for retries while the game initializes.
                self._set_call_timeout(min(remaining, self.connect_timeout, full if full is not None else remaining))
                return _reply_dict(self.call(tool, check=False))[0]
            finally:
                self._set_call_timeout(full)

        while clock() - t0 < budget:
            try:
                gi = poll("rimworld/get_game_info")
                st = _program_state(gi)
                err = None
            except RimBridgeError as ex:          # a main thread busy finishing the load may not answer: keep waiting
                st, err = None, str(ex)
            if st == "Playing":
                try:
                    mi = poll("jawa/map_info")
                    no_map = not (isinstance(mi, dict) and mi.get("success") is True)
                    err = None if not no_map else "jawa/map_info: %s" % (
                        (mi.get("message") or mi.get("error")) if isinstance(mi, dict) else str(mi))
                except RimBridgeError as ex:      # not answered is not "no map": keep waiting, cause kept
                    no_map, err = True, "jawa/map_info: %s" % ex
                if not no_map:
                    d["programStateAfter"] = "Playing"
                    d["currentMapAfter"] = True
                    d["settledSeconds"] = round(clock() - t0, 1)
                    return _rewrap(out, d, wrapped)
            sleep(max(0.0, min(LOAD_READY_POLL_S, budget - (clock() - t0))))
        d["loadReplySuccess"] = True
        d["success"] = False
        d["stuckProgramState"] = st
        if st == "Playing" and no_map:
            d["noCurrentMap"] = True
            d["error"] = ("load_game_ready answered success and programState reads Playing, but no current map came within "
                          "%.0f s (%s; RIMMANDRAKE_WAIT_LOAD_READY_UNTIL_CURRENTMAP_SET)" % (clock() - t0, err))
            return _rewrap(out, d, wrapped)
        d["error"] = ("load_game_ready answered success but programState stayed %s for %.0f s (not Playing; %s). Read the "
                      "FIRST exception in Player.log; go_to_main_menu and load again cleared it in live r8 "
                      "(BRIDGE_LOAD_FIX_READY_WHILE_INITIALIZING)" % (st, clock() - t0, err or "get_game_info answered"))
        return _rewrap(out, d, wrapped)

    def _set_call_timeout(self, seconds):
        """This connection's per-read timeout: `self.timeout` and the open socket's (a deadline-clamped call sets it,
        then puts the full timeout back)."""
        self.timeout = seconds
        if self.sock is not None:
            self.sock.settimeout(seconds)

    def looks_read_only(self, tool, params=None):
        """Cheap heuristic only - a False here is a warning, a True is not a promise. A jawa/static_call is a read only
        when this client was told so (static_reads, the --read-only-static declaration) AND it is a reviewed pair."""
        leaf = tool.split("/", 1)[-1]
        if tool == "jawa/static_call" and getattr(self, "static_reads", False):
            return read_only_static(params) is None
        action = (params or {}).get("action")
        if (tool in RUN_TOOLS or tool == "jawa/safe_advance") and action == "status":
            return True
        if tool == "jawa/session" and action == "state":
            return True
        # quiet_site's read and status change nothing (JawaBenchQuietSiteTools: "action=read changes nothing"); site_watch's
        # fallback census reads through them after every advance and must not be refused as a mutation
        if tool == "jawa/quiet_site" and action in ("read", "status"):
            return True
        # pawn_need's 'list' (its default) only reads the needs (JawaBenchPawnTools); refused as a mutation after an
        # UNKNOWN call, Pyrelands' vitals read raised out of a chain and lost a whole testq sheet (HARNESS_REPAIR_CAUSE_DE655A6A)
        if tool == "jawa/pawn_need" and str(action or "list").strip().lower() == "list":
            return True
        return leaf.startswith(READ_ONLY_PREFIXES) or tool in READ_ONLY_TOOLS


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

_DEAD_PID_PROBE = 2 ** 22 + 12345      # no process holds it, on either OS's pid range in use here


def _ev_stamp(epoch):
    """A marker's whole-second time for this epoch, as _ev_now writes it."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _journal_probe(args):
    """Can reconcile_read see the running bridge? Read-only. 0: rows parsed, and a dead writer's marker made from a real
    ended row settles from them, naming that row's tool; 1: the reply is not what it parses or does not settle, so every
    poisoned call would silently stay refused or read moot; 2: UNMEASURED, nothing answered, or nothing to settle against
    (nothing has ended, or something is running right now)."""
    try:
        host, port, token = resolve_endpoint(args.host, args.port, args.token, args.log_path)
        if not token:
            print("UNMEASURED: no bridge token found (no game up?)")
            return 2
        rb = RimBridge(host, port, token, timeout=args.timeout)
        rb.connect()
    except (RimBridgeError, OSError) as ex:
        print("UNMEASURED: bridge not reachable: %s" % str(ex).replace("\n", " "))
        return 2
    try:
        ops = journal_read(rb)
    except ValueError as ex:
        print("journal reply not readable: %s" % str(ex).replace("\n", " "))
        return 1
    except (RimBridgeError, OSError) as ex:
        print("UNMEASURED: journal read got no answer: %s" % str(ex).replace("\n", " "))
        return 2
    finally:
        rb.close()
    if not ops:     # this very read goes in the journal, so an empty list cannot be the truth
        print("journal reply parsed to 0 rows, and this read itself should be one")
        return 1
    own = [o for o in ops if o["capability"].endswith("/list-operations") and not o["capability"].startswith(JOURNAL_SKIP)]
    if own:         # the read would count itself as "still running" and refuse every time
        print("this read's own row is not skipped: %s" % own[0]["capability"])
        return 1
    ended = [o for o in ops if o["status"] in OP_ENDED and o["requested"] and not o["capability"].startswith(JOURNAL_SKIP)]
    if not ended:
        print("UNMEASURED: %d rows parsed, but none is an ended call with a requested tool to settle against" % len(ops))
        return 2
    row = ended[0]
    marker = {"cid": "journal-probe", "tool": row["requested"], "pid": _DEAD_PID_PROBE, "os": os.name, "script": "journal-probe",
              "t": _ev_stamp(row["started"]), "sent_after": row["started"]}
    verdict, note = _journal_settle(marker, ops)   # pure: writes no marker, no verdict, nothing to the game
    if verdict is None:
        print("UNMEASURED: %d rows parsed, settle not asked: %s" % (len(ops), note))
        return 2
    if verdict == "moot":
        print("journal rows do not answer for their own call: %s" % note)
        return 1
    print("journal readable: %d rows, newest %s %s; a dead writer's %s settles as %s" % (
        len(ops), ops[0]["capability"], ops[0]["status"], row["requested"], verdict))
    return 0


def _main(argv=None):
    ap = argparse.ArgumentParser(
        description="Query a live RimWorld through the RimBridgeServer GABP bridge.")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--token")
    ap.add_argument("--log", dest="log_path", help="Player.log to scrape for port/token")
    ap.add_argument("--timeout", type=float, default=time_budget.BRIDGE_CALL_S)
    ap.add_argument("--list-tools", action="store_true")
    ap.add_argument("--call", metavar="TOOL")
    ap.add_argument("--json", dest="params", default="{}",
                    help="JSON object of tool arguments")
    ap.add_argument("--raw", action="store_true", help="dump the full envelope result")
    ap.add_argument("--yes-i-know-this-is-live", action="store_true",
                    help="required to call a tool that fails the read-only heuristic")
    ap.add_argument("--read-only-static", action="store_true",
                    help="declare a jawa/static_call a read; accepted only for READ_ONLY_STATIC_CALLS")
    ap.add_argument("--journal-probe", action="store_true",
                    help="read-only: does the running bridge's operation journal parse as the reconcile reads it")
    ap.add_argument("--reconcile", action="store_true",
                    help="list mutating calls with an UNKNOWN outcome (touches no game); with --resolve, record one")
    ap.add_argument("--auto", action="store_true",
                    help="with --reconcile: first settle as moot what cannot matter (game gone; dead writer of a "
                         "repeat-safe tool), reading only the process table")
    ap.add_argument("--resolve", metavar="CID")
    ap.add_argument("--as", dest="verdict", choices=("applied", "not-applied", "partial", "moot"))
    ap.add_argument("--note", default="")
    args = ap.parse_args(argv)

    if args.journal_probe:
        return _journal_probe(args)

    if args.reconcile:
        if args.resolve:
            if not args.verdict or not args.note:
                print("--resolve needs --as and a --note saying what you read to decide", file=sys.stderr)
                return 2
            reconcile_resolve(args.resolve, args.verdict, args.note)
            print("reconciled %s as %s" % (args.resolve, args.verdict))
            return 0
        if args.auto:
            for p in reconcile_auto()[0]:
                print("  settled %s  %s  moot: %s" % (p.get("cid"), p.get("tool"), p.get("moot")))
            if outstanding_indeterminate():
                try:
                    host, port, token = resolve_endpoint(args.host, args.port, args.token, args.log_path)
                    with RimBridge(host, port, token, timeout=args.timeout) as rb:
                        for p in reconcile_read(rb)[0]:
                            print("  settled %s  %s  %s: %s" % (p.get("cid"), p.get("tool"), p.get("verdict"), p.get("note")))
                except (RimBridgeError, OSError) as ex:
                    print("  the bridge journal was not read: %s" % ex)
        pend = outstanding_indeterminate()
        print("evidence log %s; %d mutating call(s) with UNKNOWN outcome" % (EVIDENCE_LOG, len(pend)))
        for p in pend:
            print("  %s  %s  %s  args %s  pid %s %s  %s" % (p.get("cid"), p.get("t"), p.get("tool"),
                                                         p.get("args_sha256"), p.get("pid"), p.get("script"),
                                                         p.get("error", p.get("status"))))
        return 1 if pend else 0

    host, port, token = resolve_endpoint(args.host, args.port, args.token, args.log_path)
    if not token:
        print("no bridge token found (CLI, env GABP_TOKEN, or Player.log)", file=sys.stderr)
        return 2

    if args.call:          # --list-tools beside --call is no way round the acknowledgment (BRIDGE_CLIENT_HARDEN_FOUR_ROUGH_EDGES)
        probe = RimBridge(host, port, token, timeout=args.timeout)
        try:
            params = json.loads(args.params)
        except ValueError:
            params = None
        if args.read_only_static:
            why = "--read-only-static is for jawa/static_call" if args.call != "jawa/static_call" else read_only_static(params)
            if why:
                print("REFUSING '%s': %s" % (args.call, why), file=sys.stderr)
                return 3
            probe.static_reads = True
        if not probe.looks_read_only(args.call, params) and not args.yes_i_know_this_is_live:
            print("REFUSING '%s': it does not look read-only. This drives a LIVE game.\n"
                  "Pass --yes-i-know-this-is-live if you really mean it." % args.call,
                  file=sys.stderr)
            return 3

    try:
        with RimBridge(host, port, token, timeout=args.timeout) as rb:
            if args.list_tools:
                tools = rb.list_tools()
                print(json.dumps({"count": len(tools), "tools": tools}, indent=2))
            if args.call:
                rb.static_reads = bool(args.read_only_static)
                out = rb.call(args.call, json.loads(args.params))
                print(json.dumps(out, indent=2))
                reply = _reply_dict(out)[0]
                if isinstance(reply, dict) and reply.get("success") is False:   # p1.F8: a refusal must not exit 0
                    print("bridge reply: %s answered success:false" % args.call, file=sys.stderr)
                    return 1
            if not args.list_tools and not args.call:
                print(json.dumps({"welcome": rb.welcome}, indent=2))
    except RimBridgeError as ex:
        print("bridge error: %s" % ex, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main())
