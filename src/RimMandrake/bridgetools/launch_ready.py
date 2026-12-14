#!/usr/bin/env python3
"""launch_ready.py - launch RimWorld once through Steam and report READY only on a CURRENT-process receipt.

LAUNCHER_READY_HARDEN_OLD_LOG_LINES_LIE (2026-10-10). The old launch_and_wait.sh grepped Player.log for the
GABP marker after "seeing the log truncate"; it could print "log truncated" when nothing truncated, accept the
previous run's marker, and its exit code was wrong both ways ("TIMEOUT after 273s" on a load that came up at
1005 s). This replaces it. launch_and_wait.sh is now a thin wrapper around this file.

READY requires ALL of, in order:
  1. every pre-existing RimWorldWin64 OF THIS GAME (game_instance.py; another game on the machine is not ours to touch)
     killed by PID (not image name) and seen gone                                       else KILL_FAILED
  2. the old Player.log MOVED to an archive (so no old line can be read again)           else LOG_NOT_ROTATED
  3. exactly one new process whose start time is after the launch                       else LAUNCH_NO_PROCESS /
                                                                                              DUPLICATE_PROCESS
     (a closed Steam is NOT a no-process case: steam:// revives it and the game starts; LAUNCH_NO_PROCESS means
     nothing came in launch_to_process_s, and a game arriving in late_arrival_watch_s after that is killed by PID
     so the verdict stays true, else LATE_PROCESS_ALIVE)
  4. a 'Bridge token:' line (a named game's port line) in a Player.log written after the launch, while that process
     stays alive                                                                         else PROCESS_EXITED /
                                                                                              DEADLINE_ALIVE
  5. the bridge port's LISTENING socket is owned by that PID                              else LISTENER_NOT_OURS /
                                                                                              LISTENER_UNKNOWN (no pid read)
  6. rimbridge/ping answers through python.exe with this run's token                    else DISPATCHER_SILENT
  7. an audit of THIS run's log: 'Resetting mods config' -> MODS_RESET; the ModsConfig after load holding only
     ludeon.* -> CORE_ONLY. The first exception is recorded in the receipt, never fatal by itself.

Deadlines come from load_policy.json (one policy, shared with belt_watchdog). Past the warn threshold it says so
once; past the deadline it ends the ATTEMPT with DEADLINE_ALIVE and leaves the process running - a clock is not
evidence of a hang (stall verdicts belong to belt_watchdog's evidence).

    python3 src/RimMandrake/bridgetools/launch_ready.py              # launch, wait, print one verdict line
    python3 src/RimMandrake/bridgetools/launch_ready.py --no-kill    # refuse (ALREADY_RUNNING) if a game is up

Exit 0 READY; 1 any failure; 2 DEADLINE_ALIVE (process still running, not ready). The receipt JSON is written to
D:\\ClaudeWork\\rimmandrake\\scratch\\launch_receipts\\ and its path printed. DO NOT run this without holding the bridge.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path.insert(0, UTILS)
import game_instance  # noqa: E402

SLACK_S = 5.0                       # WSL vs Windows clock skew allowance for start-time / mtime comparisons
POLL_S = 2.0
TOKEN_RE = re.compile(r"\[RimBridge\]\s*Bridge token:\s*([0-9A-Za-z._\-]+)")
PORT_RE = re.compile(r"\[RimBridge\].*?on port\s+(\d+)")
EXC_RE = re.compile(r"^[^\s].*?(?:Exception|Could not resolve|Error while).*$", re.M)
RESET_MARK = "Resetting mods config"
FAIL_EXIT = {"READY": 0, "DEADLINE_ALIVE": 2}
SCRATCH = rm_str("scratch")


def exit_code(r):
    return FAIL_EXIT.get(r["verdict"], 1)


def _token(text):
    m = None
    for m in TOKEN_RE.finditer(text or ""):
        pass
    if m:
        return m.group(1)
    if game_instance.PORT_LINE in (text or ""):     # env mode logs no token line: the token is the one the game was given
        return os.environ.get("GABP_TOKEN") or (
            game_instance.read_token() if game_instance.current() != game_instance.DEFAULT else None)
    return None


def _port(text):
    m = None
    for m in PORT_RE.finditer(text or ""):
        pass
    return int(m.group(1)) if m else None


def _first_exception(text):
    m = EXC_RE.search(text or "")
    return m.group(0)[:300] if m else None


def run(env, pol, kill_existing=True, log=print):
    # LAUNCHREADY_FIX_TIMEOUT_KILLS_RECEIPT: a hung powershell/taskkill/cmd (subprocess.TimeoutExpired), a failed
    # log move or an unparsable process line used to escape as a traceback - no verdict line, no receipt, and the
    # steps already taken (a kill, a launch) were lost. Any exception is now the verdict LAUNCHER_ERROR (exit 1)
    # with the steps so far kept. It is never READY and never retried here: the process may be up.
    r = {"verdict": None, "policy": pol.get("name"), "steps": []}
    try:
        return _run(env, pol, kill_existing, log, r)
    except Exception as e:  # noqa: BLE001 - every escape becomes a recorded verdict
        r["verdict"] = "LAUNCHER_ERROR"
        r["why"] = "%s: %s (after steps %s)" % (type(e).__name__, str(e)[:300], [s[1] for s in r["steps"]])
        log("launch_ready: LAUNCHER_ERROR - %s" % r["why"])
        return r


def _observe_processes(env):
    try:
        return env.list_game_procs()
    except game_instance.Blind:
        return None


def _new_processes(procs, since):
    return [p for p in procs if p["start"] is not None and p["start"] >= since - SLACK_S]


def _run(env, pol, kill_existing, log, r):
    def done(verdict, why=""):
        r["verdict"] = verdict
        r["why"] = why
        log("launch_ready: %s%s" % (verdict, (" - " + why) if why else ""))
        return r

    def step(s):
        r["steps"].append([round(env.now(), 1), s])

    # 1. pre-existing game: kill by PID, wait for it to be gone
    old = env.list_game_procs()
    if old:
        if not kill_existing:
            return done("ALREADY_RUNNING", "pids %s; rerun without --no-kill to replace it" % [p["pid"] for p in old])
        for p in old:
            env.kill_pid(p["pid"])
        step("killed %s" % [p["pid"] for p in old])
        t_k = env.now()
        while True:
            remaining = _observe_processes(env)
            if remaining == []:
                break
            if env.now() - t_k > pol["kill_existing_grace_s"]:
                if remaining is None:
                    return done("LAUNCHER_ERROR", "could not confirm the old process exited")
                return done("KILL_FAILED", "pids %s survived %ds" % (
                    [p["pid"] for p in remaining], pol["kill_existing_grace_s"]))
            env.sleep(POLL_S)

    # 2. archive the old log so no old line can ever be read as this run's
    r["archived_log"] = env.archive_log()
    text, _mt = env.read_log()
    if text is not None:
        return done("LOG_NOT_ROTATED", "Player.log still present after archive -> %s" % r["archived_log"])
    step("archived log")

    # 3. launch once, find exactly one new process
    t0 = env.now()
    cutoff = t0 + pol["launch_to_process_s"]
    r["launched_at"] = t0
    env.launch()
    step("launched")
    proc = None
    while proc is None:
        observed = _observe_processes(env)
        new = _new_processes(observed or [], t0)
        if new and all(p["start"] > cutoff for p in new):
            return _no_process(env, pol, t0, r, done, step)
        if len(new) > 1:
            return done("DUPLICATE_PROCESS", "pids %s" % [p["pid"] for p in new])
        if new:
            proc = new[0]
            break
        if env.now() > cutoff:
            if observed is None or any(p["start"] is None for p in observed):
                return done("LAUNCHER_ERROR", "could not identify the newly launched process")
            return _no_process(env, pol, t0, r, done, step)
        env.sleep(POLL_S)
    r["pid"], r["proc_start"] = proc["pid"], proc["start"]
    step("process %s" % proc["pid"])

    # 4. token line from THIS run while THIS process lives
    r["warned"] = False
    token = text = None
    while True:
        procs = _observe_processes(env)
        mine = [p for p in procs or [] if p["pid"] == proc["pid"]]
        others = [p for p in procs or [] if p["pid"] != proc["pid"]]
        if procs is not None and (not mine or (
                mine[0]["start"] is not None and abs(mine[0]["start"] - proc["start"]) >= 1)):
            return done("PROCESS_EXITED", "pid %s gone %ds after launch" % (proc["pid"], env.now() - t0))
        if others:
            return done("DUPLICATE_PROCESS", "pids %s alongside %s" % ([p["pid"] for p in others], proc["pid"]))
        text, mtime = env.read_log()
        if text is not None and mtime is not None and mtime >= t0 - SLACK_S:
            if RESET_MARK in text:
                r["first_exception"] = _first_exception(text)
                return done("MODS_RESET", "this run's log says '%s' - RimWorld fell back to a reduced list; read "
                            "the FIRST exception: %s" % (RESET_MARK, r["first_exception"]))
            token = _token(text)
            if token and mine and mine[0]["start"] is not None:
                break
        el = env.now() - proc["start"]
        if el > pol["process_to_bridge_warn_s"] and not r["warned"]:
            r["warned"] = True
            log("launch_ready: WARN no bridge token %ds after process start (warn threshold %ds): investigate "
                "with belt_watchdog; nothing is killed" % (el, pol["process_to_bridge_warn_s"]))
        if el > pol["process_to_bridge_deadline_s"]:
            r["first_exception"] = _first_exception(text)
            if not mine or mine[0]["start"] is None:
                return done("LAUNCHER_ERROR", "could not read pid %s while waiting for the bridge" % proc["pid"])
            return done("DEADLINE_ALIVE", "deadline exceeded: no bridge token after %ds (absolute limit %ds); game "
                        "process ALIVE (pid %s); attempt ended, process LEFT RUNNING - run belt_watchdog for evidence "
                        "before any kill" % (el, pol["process_to_bridge_deadline_s"], proc["pid"]))
        env.sleep(POLL_S)
    r["token_seen"] = token
    r["port"] = _port(text) or game_instance.port()
    step("token")

    # 5 and 6 share one readiness budget. A transient listener read is not proof of a foreign listener.
    t_d = env.now()
    while True:
        owner = env.listener_pid(r["port"])
        r["listener_pid"] = owner
        if owner is not None and owner != proc["pid"]:
            return done("LISTENER_NOT_OURS", "port %s listener pid %s, game pid %s" % (r["port"], owner, proc["pid"]))
        if owner == proc["pid"]:
            break
        if env.now() - t_d > pol["bridge_to_dispatcher_s"]:
            return done("LISTENER_UNKNOWN", "could not look: no listener pid could be read on port %s" % r["port"])
        env.sleep(POLL_S)

    while True:
        ps = _observe_processes(env)
        if ps is not None and not any(p["pid"] == proc["pid"] for p in ps):
            return done("PROCESS_EXITED", "pid %s exited before the bridge answered" % proc["pid"])
        ok, detail = env.ping(r["port"], token)
        if ok:
            break
        if env.now() - t_d > pol["bridge_to_dispatcher_s"]:
            return done("DISPATCHER_SILENT", "rimbridge/ping: %s" % detail)
        env.sleep(POLL_S)
    step("ping")

    # 7. audit this run's log and the list the game actually started with
    text, _mt = env.read_log()
    r["first_exception"] = _first_exception(text)
    if text and RESET_MARK in text:
        return done("MODS_RESET", "this run's log says '%s'" % RESET_MARK)
    active = env.active_mods()
    r["active_count"] = None if active is None else len(active)
    if active is not None and active and all(a.lower().startswith("ludeon.") for a in active):
        return done("CORE_ONLY", "ModsConfig holds only %s - the full list was reset" % active)
    return done("READY", "pid %s, port %s, %s active mods, %ds from launch%s" % (
        proc["pid"], r["port"], r["active_count"], env.now() - t0,
        "; first exception: %s" % r["first_exception"][:120] if r["first_exception"] else ""))


def _no_process(env, pol, t0, r, done, step):
    """LAUNCH_NO_PROCESS, made true and kept true (LAUNCHREADY_FIX_CRITERION_STEAM_REVIVES).

    The Steam launch was sent and no game came up in launch_to_process_s. The URL may still deliver one later (a
    steam:// launch REVIVES a closed Steam, which then starts the game; an update or a dialog delays it). A game
    arriving after the verdict is ours and orphaned: the caller was told there is none. So keep watching for
    late_arrival_watch_s and kill by PID any game started after the launch; the verdict stays LAUNCH_NO_PROCESS with
    the pids in late_pids_killed. One that survives kill_existing_grace_s is LATE_PROCESS_ALIVE (exit 1). A game
    arriving after the watch is beyond this launcher; the receipt says how long it watched."""
    why = ("no RimWorldWin64 started within %ds of the Steam launch (update, dialog, or launch rejected)"
           % pol["launch_to_process_s"])
    r["late_pids_killed"] = []
    r["late_watch_s"] = pol["late_arrival_watch_s"]
    t_w = env.now()
    while env.now() - t_w <= pol["late_arrival_watch_s"]:
        observed = _observe_processes(env)
        late = _new_processes(observed or [], t0)
        if late:
            for p in late:
                env.kill_pid(p["pid"])
            pids = [p["pid"] for p in late]
            r["late_pids_killed"] += [x for x in pids if x not in r["late_pids_killed"]]
            step("late game %s killed" % pids)
            t_k = env.now()
            while True:
                observed = _observe_processes(env)
                survivors = [p["pid"] for p in observed or [] if p["pid"] in pids]
                if observed is not None and not survivors:
                    break
                if env.now() - t_k > pol["kill_existing_grace_s"]:
                    if observed is None:
                        return done("LAUNCHER_ERROR", "could not confirm the late process exited")
                    return done("LATE_PROCESS_ALIVE", "%s; late game pid(s) %s survived kill for %ds" %
                                (why, survivors, pol["kill_existing_grace_s"]))
                env.sleep(POLL_S)
        env.sleep(POLL_S)
    if r["late_pids_killed"]:
        why += "; late game pid(s) %s killed (arrived after the window)" % r["late_pids_killed"]
    return done("LAUNCH_NO_PROCESS", why + "; watched %ds more for a late arrival" % pol["late_arrival_watch_s"])


# ---------------------------------------------------------------------------------------------- the real world

def _ps(cmd, timeout=60):
    exe = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    p = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd],
                       capture_output=True, text=True, timeout=timeout, check=True)
    return p.stdout.replace("\r", "")


class RealEnv:
    def __init__(self):
        import game_paths
        self.log_path = game_paths.PLAYER_LOG
        self.modsconfig = game_paths.MODS_CONFIG
        self.archive_dir = os.path.join(SCRATCH, "playerlog_archive", game_instance.current())
        self.wall_offset = time.time() - time.monotonic()

    def now(self):
        return time.monotonic()

    def sleep(self, s):
        time.sleep(s)

    def list_game_procs(self):
        return [dict(p, start=None if p["start"] is None else p["start"] - self.wall_offset)
                for p in game_instance.procs()]

    def kill_pid(self, pid):
        rc, out = game_instance.stop(pid, force=True, purpose="launch_ready replaces the old process")
        if rc:
            raise RuntimeError(out)

    def archive_log(self):
        if not os.path.exists(self.log_path):
            return None
        os.makedirs(self.archive_dir, exist_ok=True)
        dst = os.path.join(self.archive_dir, "Player.%s.log" % time.strftime("%Y%m%dT%H%M%S"))
        shutil.move(self.log_path, dst)
        return dst

    def launch(self):
        if game_instance.current() != game_instance.DEFAULT:    # Steam's launch can only ever start game a
            rc, out = game_instance.launch()
            if rc != 0:
                raise RuntimeError(out)
            return
        # game a: through Steam, or directly when Steam answers WaitingPrevProcess beside another game
        # (RIMMANDRAKE_LAUNCH_BOTH_GAMES_STEAM_REFUSES_A_BESIDE_B); the wait for the process stays this launcher's
        held = game_instance.hold_refusal(game_instance.DEFAULT)
        if held:
            raise game_instance.Refused(held)
        why = game_instance.bridge_refusal(game_instance.DEFAULT, "launch_ready")
        if why:
            raise game_instance.Refused(why)
        game_instance.fire_a()

    def read_log(self):
        try:
            mt = os.path.getmtime(self.log_path)
            with open(self.log_path, encoding="utf-8", errors="replace") as fh:
                return fh.read(), mt - self.wall_offset
        except OSError:
            return None, None

    def listener_pid(self, port):
        try:
            out = _ps("Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue | "
                      "Select-Object -ExpandProperty OwningProcess" % int(port)).split()
            owners = {int(pid) for pid in out}
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return next(iter(owners)) if len(owners) == 1 else None

    def ping(self, port, token):
        try:
            p = subprocess.run(["python.exe", "rimbridge_client.py", "--port", str(port), "--token", token,
                                "--timeout", "20", "--call", "rimbridge/ping"], cwd=UTILS, capture_output=True,
                               text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
        return p.returncode == 0, (p.stdout + p.stderr).strip()[-200:]

    def active_mods(self):
        import xml.etree.ElementTree as ET
        try:
            am = ET.parse(self.modsconfig).getroot().find("activeMods")
            return [li.text.strip() for li in am.findall("li") if li.text]
        except (OSError, ET.ParseError, AttributeError):
            return None


def main(argv=None):
    import argparse
    import load_policy
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-kill", action="store_true", help="refuse if a game is already running")
    ap.add_argument("--profile", choices=("full", "minimal"), help="override the profile chosen from ModsConfig")
    a = ap.parse_args(argv)
    pol_all = load_policy.load()
    n = load_policy.active_count_from_modsconfig()
    name = a.profile or load_policy.profile_name(n, pol_all)
    pol = dict(pol_all["profiles"][name], name=name)
    print("launch_ready: profile %s (%s active mods in ModsConfig): warn %ds, deadline %ds, no kill on deadline"
          % (name, n, pol["process_to_bridge_warn_s"], pol["process_to_bridge_deadline_s"]))
    r = run(RealEnv(), pol, kill_existing=not a.no_kill)
    try:
        d = os.path.join(SCRATCH, "launch_receipts")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "launch_%s.json" % time.strftime("%Y%m%dT%H%M%S"))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(r, fh, indent=1)
        print("launch_ready: receipt %s" % path)
    except OSError as e:
        print("launch_ready: receipt NOT written: %s" % e)
    return exit_code(r)


if __name__ == "__main__":
    sys.exit(main())
