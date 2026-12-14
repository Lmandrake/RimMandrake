#!/usr/bin/env python3
"""Refuse a destructive bridge call (go_to_main_menu) while ANOTHER client process is mid-run.

MAP_DROP_DIAGNOSE_MENU_MIDRUN_GHOST: a site build's go_to_main_menu dropped the game under a proof run whose
step_game_ticks was in flight (two clients, one game). The evidence is the bridge call log written by
rimbridge_client (`start`/`end` rows with pid, cid, t). Refuse when a foreign pid has a call with no end row yet
(young enough to be plausible) or one that ended within WINDOW_S (10 s). Override: env
RM_ALLOW_CONCURRENT_BRIDGE=1. Log missing/unreadable => allow (WSL has no log; never block on blindness).
BRIDGEGUARD_FIX_DEAD_PID_STILL_BLOCKS: an unended start whose writer process is provably gone (pid dead, or pid
reused: its recorded pid_start differs) is a crashed client, not a live call, and no longer refuses. A writer this
process cannot check (another OS, no pid) stays presumed alive.
GAMEENV_FIX_HARNESS_09849AF1_ITEMS_WAIT: one driver that runs its calls as a SEQUENCE of processes (Relentless's live
lane: a one-shot jawa/running_mods health read, then live_site.py) is not two clients. Its process exports LINEAGE_ENV
(export_lineage, carried to python.exe children through WSLENV); rimbridge_client writes it on each start row, and a
row carrying the caller's own non-empty lineage is the caller's own, like its own pid.
LIVETIER_PREFLIGHT_FIX_TRIPS_OWN_GUARD: a read-only call (mutating False on its start row) that ended, from a writer now
provably gone, no longer counts inside the window: a one-shot ping or jawa/running_mods from another lineage (a Relentless
tick's admission read during a round) has changed nothing and can drive nothing. A mutating, unmarked or live writer's
call still counts."""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import calendar
import json
import os
import time

WINDOW_S = 10           # a foreign call that ENDED within this many seconds still counts as active
UNENDED_S = 900          # an unended start older than this is a dead client, not a live call
TAIL_BYTES = 400000
LINEAGE_ENV = "RM_BRIDGE_LINEAGE"   # one sequential driver's token, shared by every process it starts


class ConcurrentBridgeClient(RuntimeError):
    pass


def default_log():
    p = os.environ.get("RIMBRIDGE_EVIDENCE_LOG")
    if p is not None:
        return p
    return rm_win("scratch", "bridge_calls.jsonl") if os.name == "nt" else ""


def export_lineage(token=None, env=None):
    """Make this process and every child (a python.exe one too, via WSLENV) one driver lineage; keeps an existing
    token, so a nested driver stays in its parent's lineage. -> the token."""
    env = os.environ if env is None else env
    if not env.get(LINEAGE_ENV):
        import uuid
        env[LINEAGE_ENV] = token or uuid.uuid4().hex[:12]
    names = [n for n in (env.get("WSLENV") or "").split(":") if n]
    if not any(n.split("/")[0] == LINEAGE_ENV for n in names):
        env["WSLENV"] = ":".join(names + [LINEAGE_ENV])
    return env[LINEAGE_ENV]


def _ts(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def writer_alive(row):
    """False only when the start row's writer is provably gone; True when alive or not checkable from here."""
    pid = row.get("pid")
    if pid is None or row.get("os", os.name) != os.name:
        return True                                    # a Windows pid means nothing to WSL, and the reverse
    try:
        import rimbridge_client
        return bool(rimbridge_client._pid_alive(int(pid), row.get("pid_start")))
    except Exception:                                  # noqa: BLE001 -- a broken probe must not unblock a live call
        return True


def own_endpoint():
    """The "host:port" of the game this process drives, as rimbridge_client resolves it from the environment
    (RIMBRIDGE_HOST / GABP_SERVER_PORT; game b's env sets the port), else the default game's."""
    host = os.environ.get("RIMBRIDGE_HOST") or "127.0.0.1"
    port = os.environ.get("GABP_SERVER_PORT")
    if not port:
        import game_instance
        port = game_instance.port()
    return "%s:%s" % (host, port)


def _other_game(row_endpoint, endpoint):
    """True only when the row names an endpoint and it is provably another game's (fail closed otherwise)."""
    if not row_endpoint or not endpoint:
        return False
    try:
        import rimbridge_client
        return not rimbridge_client._same_endpoint(row_endpoint, endpoint)
    except Exception:                                  # noqa: BLE001 -- a broken probe must not unblock a live call
        return False


def foreign_activity(log=None, now=None, own_pid=None, window_s=WINDOW_S, alive=None, lineage=None, endpoint=None):
    """Return a description of recent foreign-pid activity, or None. lineage: the caller's driver token (default
    LINEAGE_ENV); a row carrying the same non-empty token is the caller's own. endpoint: the game the caller drives
    (default own_endpoint()); RIMMANDRAKE_SCOPE_BRIDGE_MARKER_TO_ITS_GAME_A_STOPS_B: a row whose call went to another
    game is not a second client on this one (game a's FlowWorks run refused every game-b site load, 2026-11-21)."""
    log = default_log() if log is None else log
    if not log:
        return None
    now = time.time() if now is None else now
    own_pid = os.getpid() if own_pid is None else own_pid
    alive = writer_alive if alive is None else alive
    lineage = os.environ.get(LINEAGE_ENV, "") if lineage is None else lineage
    endpoint = own_endpoint() if endpoint is None else endpoint
    lines = []
    # An active call can straddle an evidence log rotation.
    for path in (log, log + ".1"):
        try:
            with open(path, "rb") as fh:
                fh.seek(0, 2)
                fh.seek(max(0, fh.tell() - TAIL_BYTES))
                lines[:0] = fh.read().decode("utf-8", "replace").splitlines()
        except OSError:
            continue
    starts, ended = {}, {}
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict):
            continue
        if r.get("ev") == "start":
            starts[r.get("cid")] = r
        elif r.get("ev") == "end":
            try:
                ended[r.get("cid")] = _ts(r["t"])
            except (KeyError, ValueError):
                ended[r.get("cid")] = now
    for cid, r in starts.items():
        # a row with no pid is not provably the caller's own: it stays foreign and presumed alive (docstring)
        same_pid = r.get("pid") is not None and r.get("pid") == own_pid and r.get("os", os.name) == os.name
        if same_pid or (lineage and r.get("lineage") == lineage):
            continue
        if _other_game(r.get("endpoint"), endpoint):
            continue
        try:
            age = now - _ts(r["t"])
        except (KeyError, ValueError):
            continue
        # active = a call with no end row yet, or one that ended within window_s (TESTENV_GUARD_UNSTICK_BLOCKS_ITS_OWN_SEQUEL:
        # a finished client's start time is no evidence it is still driving the game)
        finished_read = r.get("mutating") is False and not alive(r)
        if (cid not in ended and age <= UNENDED_S and alive(r)) or (
                cid in ended and now - ended[cid] <= window_s and not finished_read):
            return "pid %s (%s) %s %s %ds ago%s" % (r.get("pid"), r.get("script"), r.get("tool"), r.get("t"),
                                                    age, "" if cid in ended else " [no end row: still running]")
    return None


def refuse_if_foreign_activity(what, **kw):
    if os.environ.get("RM_ALLOW_CONCURRENT_BRIDGE") == "1":
        return
    d = foreign_activity(**kw)
    if d:
        raise ConcurrentBridgeClient("refusing %s: another bridge client is active -- %s. Take the bridge "
                                     "(rimflow bridge take) or set RM_ALLOW_CONCURRENT_BRIDGE=1." % (what, d))
