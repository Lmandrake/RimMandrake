#!/usr/bin/env python3
"""idle_stop.py - a SteveDesktop game that no job has used for IDLE_STOP_S is stopped, for the memory (owner, 2026-11-25:
"If you're not running the live game, kill them for the memory and simplicity."). The worker's load starts it again when
the next job comes. Page: design/specs/2026-11-25-steve-idle-game-stop/boundary.md. No AI.

The stop is the game's own `rw_game.sh down`, which refuses while a holder (the bridge lock, a host guard) uses the game.

A game over SWOLLEN_GB of private memory is not given the 30 min: size_step stops it as soon as nobody holds it, and writes
QHOME/steve_game_sizes.json, from which ops_watch reads steve.game_private_max_gb (the alarm for a swollen game that a run
still holds; a held game is never ended here).
"""
import json
import os
import subprocess
import time

import schema as S

# budget: danger=a shorter time makes the next job pay one cold start (262 s, J20261125T200030Z-271675.a1, 2026-11-25);
# budget: evidence=18 of 458 gaps between jobs in the 7 days to 2026-11-25 were longer than 30 min (testq done records);
# budget: ends no work: an idle game with no job running or pending is stopped, and the next job starts it
IDLE_STOP_S = 30 * 60
# budget: danger=a `down` refused every minute while a helper drives the game; ends no work: the stop is asked again
RETRY_S = 30 * 60
# budget: danger=one swollen game takes the memory of the others (Steve1 at 23.9 GB private, Windows 22.6 GB free, 2026-12-14);
# budget: evidence=a normal game holds 3.3 to 3.8 GB (2026-12-13, 2026-12-22); four games at 16 GB, the 28 GB WSL and 15 GB for
# budget: the rest fill 107 of 128 GB, three at 23.9 GB would not fit beside a fourth; ends no work: only a game nobody holds is stopped
SWOLLEN_GB = 16.0
SIZE_CLONE = "~/rm/dispatch"  # rm-verified-pointer keeps it current; a lane runner stands still while no job runs
SIZE_EVERY_S = 5 * 60       # the 2026-12-14 session grew about 0.4 GB a minute: 2 GB between two looks


def state_path(T, host):
    return T.q("%s_idle.json" % host)


def stamp(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def down_cmd(T, host):
    """The shell line that stops HOST's game on SteveDesktop (Steve2, Steve3: its own clone and instance, as
    remote_cmd)."""
    runner, pre = T.game_runner(host)
    return "cd %s && %sinfrastructure/stevedesktop/rw_game.sh down" % (runner, pre)


def ssh_run(T, cmd):
    import time_budget
    try:
        r = subprocess.run(T.SSH + [T.SSH_TARGET, cmd], capture_output=True, text=True, timeout=time_budget.CALL_S)
    except subprocess.TimeoutExpired:
        return None, "ssh timed out"
    return r.returncode, (r.stdout + r.stderr).strip()


def sizes_path(T):
    return T.q("steve_game_sizes.json")


def size_step(T, now=None, run=None):
    """Each SIZE_EVERY_S: read every Guardian game's private memory there, in one call, and stop a swollen game nobody
    holds. -> the record written, or None between two looks. A look that failed is written with its cause, never as 0."""
    now = time.time() if now is None else now
    last = T.read_json(sizes_path(T)) or {}
    if last.get("at") and 0 <= now - S.parse_ts(last["at"]) < SIZE_EVERY_S:
        return None
    rec = {"at": stamp(now), "limit_gb": SWOLLEN_GB}
    try:
        rc, text = (run or ssh_run)(T, "cd %s && python3 src/RimMandrake/Utils/game_instance.py sizes --over %g --stop-free "
                                       "--seat RUNNER" % (SIZE_CLONE, SWOLLEN_GB))
        try:
            rec["games"] = json.loads((text or "").strip().splitlines()[-1])["games"]
        except (ValueError, IndexError, KeyError, TypeError):
            rec["error"] = "exit %s: %s" % (rc, (text or "no answer")[-300:])
        for g in rec.get("games") or []:
            if g.get("act") in ("stopped", "stop failed"):
                T.log("GAME %s swollen at %.1f GB private (over %g) and held by nobody: %s; the next holder starts it"
                      % (g["game"], g["private_gb"], SWOLLEN_GB, g["act"]))
    except Exception as e:  # noqa: BLE001 - the size look must never stop dispatch
        rec["error"] = "%s: %s" % (type(e).__name__, e)
    S.dump(rec, sizes_path(T))
    return rec


def step(T, now=None, run=None):
    """One tick: -> {host: what was done}. Never raises into the tick (a failure is logged and returned)."""
    now = time.time() if now is None else now
    run = run or ssh_run
    out = {}
    try:
        busy_all = any(T.ready(j, now) for j in T.records("pending"))
        for host in T.STEVE_HOSTS:
            path = state_path(T, host)
            st = T.read_json(path) or {}
            if busy_all or T.lane_running(host):
                if st:
                    os.remove(path)
                out[host] = "in use"
                continue
            if not st.get("since"):
                S.dump({"since": stamp(now)}, path)
                out[host] = "idle from now"
                continue
            idle = now - S.parse_ts(st["since"])
            if idle < IDLE_STOP_S:
                out[host] = "idle %d s" % idle
                continue
            if st.get("refused_at") and now - S.parse_ts(st["refused_at"]) < RETRY_S:
                out[host] = "refused, waits"
                continue
            rc, text = run(T, down_cmd(T, host))
            name = T.GAME_NAMES.get(host, host)
            if rc == 0:
                S.dump({"since": stamp(now)}, path)        # a new idle clock: a game started again is asked again
                if "already stopped" not in (text or ""):
                    T.log("GAME %s idle %d min with no job: stopped for the memory (%s); the next job starts it"
                          % (name, idle // 60, (text or "")[-120:]))
                out[host] = "stopped"
            else:
                S.dump(dict(st, refused_at=stamp(now), why=(text or "")[-300:]), path)
                T.log("GAME %s idle %d min with no job: not stopped (exit %s: %s); asked again in %d min"
                      % (name, idle // 60, rc, (text or "")[-200:], RETRY_S // 60))
                out[host] = "refused"
    except Exception as e:  # noqa: BLE001 - the idle stop must never stop dispatch
        T.log("idle stop failed: %s: %s" % (type(e).__name__, e))
        out["error"] = "%s: %s" % (type(e).__name__, e)
    return out
