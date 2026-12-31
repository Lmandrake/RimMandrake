#!/usr/bin/env python3
"""game_lock.py - who drives each game (ArchBig, ArchSmall). One record per game; a fast, token-free query, claim and release.

The one record of "who drives game X" is that game's process-keyed driver lock (driver_lock.py): ArchBig's (letter a)
is `<data root>/scratch/DRIVER_LOCK.json`, a named game's is `<instances root>/<letter>/DRIVER_LOCK.json`. A game is
typed by its name in any letter case (ArchBig, ArchSmall; on SteveDesktop Steve1, Steve2) or by its old letter or bridge
key; it is shown by its name (game_names.py, the one map). Every door
(`rimflow bridge who|take|release`, `./bridge`, host_guard, game_instance, the tick, `./pipe show`) reads or writes it
through this module. The ledger's bridge events are history written after the fact; nothing decides from them.

A holder is a PROCESS (pid + start time + boot). When it is gone, the game is free at once. A take made the old way
(`rimflow bridge take`, `host_guard.py take|run`) writes the same file in the same shape, so this module sees it, and
an old-style release frees it.

    game_lock.py query   [ArchBig|ArchSmall|all] [--json]     who drives it, since when, for what; or FREE
    game_lock.py claim   ArchBig|ArchSmall --for "<what>" [--seat S] [--force WHY] [--despite-hold WHY]
                         [--with-owner "<his words>"]   (also on run: his sitting passes the pipe hold)
                         [--despite-old-companion WHY]  (also on run, wait, --any: take a game whose companion is old)
    game_lock.py claim   --any [--list full|tier] [--machine archmagi|stevedesktop] --for "<what>"   the first free game
                         of the six that can run the caller's list, on either machine; says which
    game_lock.py wait    <Game>|--any --for "<what>" [--list ..] [--machine ..]   queue first come first served; returns
                         once a game is free and claimed for the caller; no time limit (page 2026-12-14-queued-game-wait).
                         A wait that ends with no game says NOT YOURS last and keeps its place for the same job's next wait
    game_lock.py release ArchBig|ArchSmall [--force WHY]      release what this process tree holds
    game_lock.py run     ArchBig|ArchSmall --for "<what>" [--seat S] [--despite-hold WHY] -- CMD [ARGS...]  hold for CMD's life
    game_lock.py keep    <Game> --walk --attempt <walk id> --for "<what>"   a walk of the user stands on it (or is staged there): no run
                         takes it, held or not, until `--unkeep` with the same id or 12 h
    game_lock.py run     <Game> --seat OWNER --hand-over ... -- CMD   his walk takes over the hold of the caller (its set-up) in one
                         write, with no moment in which the game is free (page 2026-12-14-game-kept-for-its-run)
    game_lock.py mine    ArchBig|ArchSmall              0 this process drives it, 1 it does not, 2 could not look
    game_lock.py more-time <Game> --min <N> --why "<what is left>"   the holder of a hold past the time of its --for words
                         ("about 50 min") states a new one (page design/specs/2026-12-23-hold-past-its-time/boundary.md)
    game_lock.py give-back <Game> --mod <Mod> --why "<the offline batch>"   release this run's hold, kept for <Mod>
    game_lock.py take-back <Game> --mod <Mod> --for "<the rerun>"           take it again for <Mod>
                         (page design/specs/2026-12-13-held-game-use/boundary.md)

`run` aims CMD at the game it holds: a shell that names another game (or none, for ArchSmall) gets that game's
environment (game_instance.env: RM_GAME_INSTANCE, its lock, bridge port and token) for CMD.

Exit codes keep four answers apart (every verb):
    0   free (query) / done (claim, release; run: CMD's own exit code)
    75  held by someone else (query: held by anyone, this process tree included)
    3   his hold stops it: his OWNER hold, or `./pipe off game:<g>`
    4   the game's JawaBench companion is old or missing (claim, run, wait; companion_guard.py, with its REPAIR line;
        `--despite-old-companion "<why>"` passes it; page design/specs/2026-12-16-old-companion-claim-guard/boundary.md)
    2   could not look, with the cause (an unreadable lock or control store, no lock path). Never free, never held.
`query all` exits 2 when any game could not be looked at, else 0; each game's own answer is on its line.

Page: design/specs/2026-11-21-one-game-lock/boundary.md. Tests: selftest_game_lock.py.
"""
import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:                                    # imported as rimflow.game_lock (cli.py): one copy of driver_lock, not two
    from . import driver_lock
except ImportError:
    import driver_lock  # noqa: E402
try:
    from . import game_names
except ImportError:
    import game_names  # noqa: E402


def _wait():
    """game_wait, imported when a game has a queue or a verb of it runs: a query of a game nobody waits for imports nothing."""
    try:
        from . import game_wait
    except ImportError:
        import game_wait
    return game_wait


def _host_guard():
    try:
        from . import host_guard
    except ImportError:
        import host_guard
    return host_guard

EX_FREE, EX_HELD, EX_HIS, EX_BLIND = 0, 75, 3, 2
EX_OLD = 4                              # companion_guard.EX_OLD: the game's companion is old or missing


class Blind(Exception):
    """A lock that could not be looked at (exit 2's cause), raised by a reader that has no "could not look" return."""
GAME_A = "a"                            # today's game: Steam's install, his
GEN_ENV = "RM_HOST_GUARD_GEN"           # a holder's children drive under its take (host_guard.export_take)
GAME_ENV = "RM_HOST_GUARD_GAME"         # ... of THIS game: generations are counted per game's lock, so two games can
                                        # share a number; `mine` requires the game too when it is given
REMOTE_GAMES = game_names.keys_on("stevedesktop")   # bridge keys of Steve1 to Steve4: read on Guardian, never here
# budget: danger=a lock read in mid write is empty for milliseconds; ends no work: the reading says: could not look
WRITING_WAIT_S = 1.0                    # danger: a lock read mid-write is empty for milliseconds (driver_lock
                                        # WRITING_GRACE_S); past this the answer is "could not look", never a guess


# --- where each game's record lives -------------------------------------------------------------------------------
def games():
    import game_instance
    return game_instance.instances()


def check_game(g):
    """A game as typed (ArchBig, archsmall, b, game:b, archmagi.b) -> its letter on this machine. An unknown name, or a
    game of another machine, raises ValueError naming it (game_names.letter); nothing typed is today's game."""
    return game_names.letter("a" if g is None or not str(g).strip() else g)


def current_game():
    return (os.environ.get("RM_GAME_INSTANCE") or "a").strip().lower() or "a"


def lock_path(g):
    """-> game g's lock file, or None (no record can be looked at here). The same file every old door writes:
    game a's is driver_lock's (RIMFLOW_DRIVER_LOCK pins the lock of the game this shell names, host_guard.instance_env),
    a named game's is game_instance.lock_path (under RM_INSTANCES_ROOT). A redirected test ledger never reaches a live
    lock: under RIMFLOW_LEDGER game a needs RIMFLOW_DRIVER_LOCK and a named game needs RM_INSTANCES_ROOT."""
    g = check_game(g)
    env = os.environ.get("RIMFLOW_DRIVER_LOCK")
    if env is not None and g == current_game():
        return env or None
    test = bool(os.environ.get("RIMFLOW_LEDGER"))
    if g == "a":
        if test:                        # a test ledger whose RIMFLOW_DRIVER_LOCK names another game: no live a
            return None
        return driver_lock.DEFAULT if os.path.isdir(os.path.dirname(driver_lock.DEFAULT)) else None
    if test and not os.environ.get("RM_INSTANCES_ROOT"):
        return None
    import game_instance
    return game_instance.lock_path(g)


def game_of_lock(path):
    """-> the letter of the game whose lock file is `path`, or None (no game has it, or none could be looked at)."""
    try:
        want = os.path.abspath(path)
        for g in games():
            lp = lock_path(g)
            if lp and os.path.abspath(lp) == want:
                return check_game(g)
    except Exception:       # noqa: BLE001
        return None
    return None


# --- the process tree ---------------------------------------------------------------------------------------------
def lock_job(cur):
    """-> the job a lock was taken for (its `job`), or None."""
    return (cur or {}).get("job") or None


def is_jobs(cur, job):
    """Lock `cur` was taken for `job`: its `job` field, or, on a lock written before that field, its purpose, which
    HanSolo's door begins with "<job> - "."""
    if not cur or not job:
        return False
    return lock_job(cur) == job if lock_job(cur) else (cur.get("purpose") or "").startswith(job + " - ")


def _tree():
    """-> [(pid, start)] for this process and its ancestors (WSL/Linux), nearest first. The walk stops below a session
    manager (driver_lock.is_session_manager): it is an ancestor of every process, so a hold that recorded it as holder (an orphaned caller's
    parent, 2026-12-15 Archmagi pid 292) would read 'held by this process tree' to every run on the machine."""
    out, p = [], os.getpid()
    for _ in range(64):
        if not p or p <= 1 or driver_lock.is_session_manager(driver_lock._comm(p)):
            break
        out.append((p, driver_lock._proc_start(p)))
        p = driver_lock._ppid(p)
    return out


def in_my_tree(ident, cur=None):
    """The holder is this process, one of its ancestors (same pid, same start, same boot), or the process this one takes
    for (driver_lock.my_identity: the nearest claude/codex ancestor, or RM_DRIVER_PID). A hold whose holder is a session
    manager (systemd --user, WSL's relay: an orphaned caller's parent) is in no tree; the run that took it still owns it by
    its unit (lock `cur`'s role_unit == this run's RM_ROLE_UNIT) or its job (RM_GAME_JOB), so it can release what it took."""
    if not ident:
        return False
    same_owner = driver_lock.same_process(ident, driver_lock.my_identity())
    if same_owner or os.name == "nt":
        return same_owner
    if isinstance(ident.get("pid"), int) and driver_lock.is_session_manager(driver_lock._comm(ident["pid"])):
        unit = os.environ.get("RM_ROLE_UNIT")
        return (bool(unit) and bool(cur) and cur.get("role_unit") == unit) or is_jobs(cur, os.environ.get("RM_GAME_JOB"))
    if (ident.get("host") or "").lower() not in ("", driver_lock._local_host()) or ident.get("platform") != "wsl":
        return False
    if ident.get("boot_id") and ident["boot_id"] != driver_lock.current_boot_id():
        return False
    st = ident.get("start")
    return any(pid == ident.get("pid") and s is not None and st is not None and abs(s - st) < 0.05
               for pid, s in _tree())


def inherited_take(cur, g):
    """This process inherited the take of lock `cur` of game g: RM_HOST_GUARD_GEN is the lock's generation, and
    RM_HOST_GUARD_GAME, when set, names g (generations count per game). A python.exe -> wsl.exe hop and a waitalive.py
    job (its own session) are outside the holder's tree and carry the take this way."""
    gen = os.environ.get(GEN_ENV)
    game = (os.environ.get(GAME_ENV) or "").strip().lower()
    return bool(gen) and cur is not None and str(cur.get("generation")) == gen and (not game or game == g)


# --- reading ------------------------------------------------------------------------------------------------------
def _alive_fast(cur):
    """driver_lock._alive without its slow branch: a Windows holder seen from WSL would cost a PowerShell probe
    (about 1 s, up to 30 s), so a query lets its heartbeat decide, as driver_lock does for any holder it cannot
    inspect. A claim judges it fully (driver_lock.acquire)."""
    ident = cur.get("identity") or {}
    if ident.get("platform") == "nt" and os.name != "nt":
        age = driver_lock._heartbeat_age(cur)
        alive = age is not None and age < driver_lock.STALE_HEARTBEAT_S
        return alive, "Windows pid %s, not inspected from WSL; heartbeat %s" % (
            ident.get("pid"), "%d s old" % age if age is not None else "absent")
    return driver_lock._alive(cur)


def _read_lock(path):
    """-> (cur or None, problem or None), waiting out a lock caught mid-write."""
    deadline = time.time() + WRITING_WAIT_S
    while True:
        cur, problem = driver_lock._read(path)
        if problem != "WRITING" or time.time() > deadline:
            return cur, ("UNREADABLE (still being written after %.0f s)" % WRITING_WAIT_S
                         if problem == "WRITING" else problem)
        time.sleep(0.05)


def _pipe_hold_wsl(g):
    """Windows Python reads the WSL-local store through its own distro."""
    from time_budget import CALL_S

    distro = driver_lock._wsl_distro()
    cmd = ["wsl.exe"] + (["-d", distro] if distro else [])
    script = (
        "import json,sys; sys.path.insert(0,sys.argv[1]); "
        "from game_lock import pipe_hold; print(json.dumps(pipe_hold(sys.argv[2])))"
    )
    try:
        # WSL stores its SQLite WAL on ext4. Open it from Linux, even when this script is on D:.
        if HERE.lower().startswith(driver_lock._UNC):
            directory = "/" + HERE[2:].split("\\", 2)[2].replace("\\", "/")
        else:
            directory = subprocess.run([*cmd, "--exec", "wslpath", "-u", HERE], capture_output=True,
                                       text=True, check=True, timeout=CALL_S).stdout.strip()
        started = subprocess.run([*cmd, "--exec", "python3", "-c", script, directory, g], capture_output=True,
                                 text=True, check=True, timeout=CALL_S)
        why, cause = json.loads(started.stdout)
        return why, cause
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return None, "could not read the WSL control store: %s" % e


def pipe_hold(g):
    """-> (why or None, cause or None) for the game's live pipe switch."""
    if os.name == "nt" and not os.environ.get("RM_CONTROL_DB"):
        return _pipe_hold_wsl(g)
    try:
        import control
    except Exception as e:  # an import that fails is an unreadable instrument
        return None, "the control store's code could not load: %s: %s" % (type(e).__name__, e)
    try:
        path = control.db_path()
        os.stat(path)
        return control.game_held(g, p=path), None
    except FileNotFoundError:
        return None, None
    except (OSError, control.Unreadable) as e:
        return None, "the control store could not be read, so pipe off game:%s cannot be ruled out: %s" % (g, e)


def _local(ts):
    """'2026-11-21T11:26:58Z' -> '03:26 PST' (local time), or the input when it does not parse."""
    try:
        import calendar
        t = calendar.timegm(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ"))
        return time.strftime("%H:%M %Z", time.localtime(t)), int(time.time() - t)
    except (TypeError, ValueError, OverflowError):
        return ts or "?", None


def _far_reading(g, r, fresh):
    """A game that runs on another machine (NomadH1): a free one that does not answer is UNKNOWN, never FREE; a held one
    says why it has no bridge now. Danger: a run waits on a laptop that is closed, or calls its test failed."""
    machine = game_names.runs_on(g)
    if not machine:
        return
    import nomad_game
    far = nomad_game.of(g)
    r["runs_on"] = machine
    if r["state"] == "FREE":
        ok, why = far.answers(fresh=fresh)
        if not ok:
            r.update(state="UNKNOWN", code=EX_BLIND, cause=why, away=True)
    else:
        r["link"] = far.link_words()


def query(g, pipe=True, path=None, fresh=True):
    """-> the answer for game g: {game, state, code, line, ...}. state is FREE, HELD, HIS_HOLD or UNKNOWN. fresh=False: a game
    that runs on another machine may be read from that machine's answer of the last minute (`query all`)."""
    t0 = time.perf_counter()
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001  (a data root that cannot resolve: the record cannot be looked at)
        return _done({"game": str(g), "state": "UNKNOWN", "code": EX_BLIND,
                      "cause": "no lock path: %s: %s" % (type(e).__name__, e)}, t0)
    r = {"game": g, "path": path}
    if not path:
        r.update(state="UNKNOWN", code=EX_BLIND, cause="no lock path on this machine (data root missing, or a test "
                 "ledger without RIMFLOW_DRIVER_LOCK / RM_INSTANCES_ROOT)")
        return _done(r, t0)
    hold, hold_cause = pipe_hold(g) if pipe else (None, None)
    cur, problem = _read_lock(path)
    if problem:
        r.update(state="UNKNOWN", code=EX_BLIND, cause="the lock %s is %s" % (path, problem))
        return _done(r, t0)
    if cur is not None:
        alive, how = _alive_fast(cur)
        since, age = _local(cur.get("acquired"))
        r.update(seat=cur.get("seat"), purpose=cur.get("purpose"), since=cur.get("acquired"), since_local=since,
                 held_s=age, heartbeat=cur.get("heartbeat"), generation=cur.get("generation"),
                 holder=cur.get("identity"), how=how, alive=alive, mine=bool(alive) and (in_my_tree(cur.get("identity"), cur) or inherited_take(cur, g)),
                 clone=cur.get("clone"), role_unit=cur.get("role_unit"), asked_min=driver_lock.asked_min(cur),
                 over_min=driver_lock.over_min(cur), time=driver_lock.time_text(cur))
        if cur.get("seat") == "OWNER":
            # his rule is 45 min after his last INTERACTION, which a lock cannot see: his lock, live or not, is never
            # free from here (driver_lock.owner_held is only the floor of his rule)
            r.update(state="HIS_HOLD", code=EX_HIS, owner_hold=True,
                     note="takeability not measured here; `claim` measures his rule")
        elif alive:
            r.update(state="HELD", code=EX_HELD)
        else:
            r.update(state="FREE", code=EX_FREE, note="its last holder (%s) is gone" % how)
    else:
        r.update(state="FREE", code=EX_FREE, generation=driver_lock._last_gen(path))
    _far_reading(g, r, fresh)
    if os.path.isdir(path + driver_lock.QUEUE_SUFFIX):
        W = _wait()
        waiting = W.live_tickets(path)
        if waiting:
            r["waiting"] = [{"seat": t.get("seat"), "purpose": t.get("purpose"), "since": t.get("since")} for _i, t in waiting]
        places = W.kept_places(path)
        if places:
            r["places_kept"] = [{"job": t.get("job"), "purpose": t.get("purpose"), "until": left + W.place_grace_s()}
                                for _i, t, left in places]
    kept = driver_lock.reservation(path)
    if kept and kept.get("attempt"):
        kept = driver_lock.run_keep(path, rec=kept)
    if kept and not kept["expired"]:
        r["kept_for"] = kept
        if kept.get("attempt"):
            r["kept_for_run"] = kept.get("unit") or kept["attempt"]
            r["kept_mine"] = kept["attempt"] == driver_lock.my_attempt()
            if kept.get("walk"):            # a game that his walk stands on is not free, although nobody drives it
                r["his_walk"] = kept["attempt"]
                if r["state"] == "FREE" and not r["kept_mine"]:
                    r.update(state="HIS_HOLD", code=EX_HIS)
    if hold:
        r["pipe_hold"] = hold
        if r["code"] in (EX_FREE, EX_HELD):
            r.update(code=EX_HIS, state="HIS_HOLD" if r["state"] == "FREE" else r["state"])
    if hold_cause:
        r.update(code=EX_BLIND, cause=hold_cause)
        if r["state"] == "FREE":
            r["state"] = "UNKNOWN"
    return _done(r, t0)


def query_all(pipe=True):
    """-> [query(g)] for every game of this machine, ArchBig first: what `query all` prints, and what every reader of
    "who drives the games" reads (maturation_nonmod, handoff, preflight_bridge). SteveDesktop's games are not read from here."""
    return [query(g, pipe=pipe) for g in games()]


def headless_ready(g):
    """Is the install of headless game `g` complete? `prepare` writes this file last: a game whose copy still runs is not there
    yet (SteveH2 read FREE, 2026-12-23)."""
    import game_instance
    return os.path.isfile(os.path.join(game_instance.data_dir(g), "JawaBench", "companion_profile.json"))


def query_headless(pipe=True):
    """-> [query(g)] for each headless game of this machine whose install is complete (game_names.HEADLESS), each marked
    headless. Apart from query_all: its readers pick a free game for a run, and that run may need a picture."""
    out = []
    for g in game_names.headless_on(game_names.machine()):
        if headless_ready(g):
            r = query(g, pipe=pipe, fresh=False)
            r["headless"] = True
            r["line"] += "; headless: no pictures"
            out.append(r)
    return out


def _done(r, t0):
    r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    r["line"] = line(r)
    return r


def line(r):
    g, st = r.get("game"), r.get("state")
    who = ""
    if r.get("seat"):
        held = r.get("held_s")
        who = "%s since %s%s, for: %s [%s]" % (
            r["seat"], r.get("since_local"), " (%d min)" % (held // 60) if held is not None else "",
            r.get("purpose") or "?", r.get("how"))
        if r.get("mine"):
            who += " (this process tree)"
        if st == "HELD":
            who += "; " + r["time"] if r.get("time") else ""
    n = game_names.show(g)
    if st == "UNKNOWN":
        out = "%s: COULD NOT LOOK: %s" % (n, r.get("cause"))
    elif st == "HIS_HOLD":
        parts = []
        if r.get("his_walk") and not r.get("owner_hold"):
            parts.append(driver_lock._walk_words(r["kept_for"]))
        if r.get("owner_hold"):
            parts.append("his OWNER hold, %s; %s" % (who, r.get("note")))
        elif r.get("seat"):
            parts.append("HELD by %s" % who)
        if r.get("pipe_hold"):
            parts.append("pipe off game:%s: %s" % (n, r["pipe_hold"]))
        out = "%s: HIS HOLD: %s" % (n, "; ".join(parts))
    elif st == "HELD":
        out = "%s: HELD by %s" % (n, who)
        if r.get("pipe_hold"):
            out += "; pipe off game:%s: %s" % (n, r["pipe_hold"])
    else:
        out = "%s: FREE%s" % (n, " (%s)" % r["note"] if r.get("note") else "")
    if r.get("link"):
        out += "; " + r["link"]
    if r.get("his_walk"):
        out += "" if st == "HIS_HOLD" and not r.get("owner_hold") else "; kept for %s until %s" % (
            driver_lock._keep_who(r["kept_for"]), time.strftime("%H:%M %Z", time.localtime(r["kept_for"]["until"])))
    elif r.get("kept_for", {}).get("attempt"):
        out += "; kept for %s (%s) until %s: a launch chose it for that run" % (
            driver_lock._keep_who(r["kept_for"]), r["kept_for"].get("purpose") or "-",
            time.strftime("%H:%M %Z", time.localtime(r["kept_for"]["until"])))
    elif r.get("kept_for"):
        out += "; kept for %s's visit until %s (a deploy ended there)" % (
            r["kept_for"]["mod"], time.strftime("%H:%M %Z", time.localtime(r["kept_for"]["until"])))
    if r.get("waiting"):
        out += "; %d waiting, first come first served: %s" % (len(r["waiting"]), ", ".join(
            "%s (%s)" % (w.get("seat"), w.get("purpose") or "?") for w in r["waiting"]))
    if r.get("places_kept"):
        out += "; place kept until its waiter is armed again: %s" % ", ".join("%s (place kept until %s)" % (
            p.get("purpose") or "?", time.strftime("%H:%M %Z", time.localtime(p["until"]))) for p in r["places_kept"])
    if r.get("cause") and st != "UNKNOWN":
        out += "; COULD NOT LOOK at his pipe hold: %s" % r["cause"]
    return out


# --- claim and release --------------------------------------------------------------------------------------------
def _classify(r):
    """A host_guard / driver_lock refusal -> its exit code."""
    why = r.get("why") or ""
    if (r.get("holder") or {}).get("seat") == "OWNER" or why.startswith("the OWNER") or "OWNER's lock moved" in why:
        return EX_HIS
    if "contended" in why or "UNREADABLE" in why or "WRITING" in why or not r.get("path", True):
        return EX_BLIND
    return EX_HELD


def default_seat():
    return (os.environ.get("RIMFLOW_SEAT") or "BENCH").strip().upper()


def machine_closed_text():
    """-> the user's closure of THIS machine (machine_closed.machines), or None. Only a machine that can be closed is
    asked, so a test box or Archmagi never reads the switch. A switch that cannot be read reads closed.
    The danger: a run reached a closed SteveDesktop over ssh and ran a game there through `run` (2026-12-12)."""
    import host_work_switch as HWS
    if HWS.host_key(game_names.machine()) != "stevedesktop":
        return None
    if os.name == "nt" and not os.environ.get("RM_CONTROL_DB"):
        return None        # Windows Python cannot open the WSL store; the WSL side of `run` has asked already
    try:
        import control
        import machine_closed as MC
        os.stat(control.db_path())
    except FileNotFoundError:
        return None        # no control store on this box at all (pipe_hold reads the same case as no hold)
    except Exception as e:  # noqa: BLE001
        return "this machine is closed to new launches by a switch that could not be read: %s: %s" % (type(e).__name__, e)
    here = HWS.host_key(game_names.machine())
    for m, t in MC.closed_texts().items():
        if HWS.host_key(m) == here:
            return t
    return None


def _admission(g, purpose, seat, despite, with_owner):
    hold, cause = pipe_hold(g)
    if cause:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: " + cause)
    if hold:
        despite = despite.strip() if isinstance(despite, str) and despite.strip() else None
        despite = despite or ("with the owner: %s" % with_owner if with_owner else None)
        if not despite:
            return _res(False, EX_HIS, g, "HIS HOLD: pipe off game:%s: %s (what passes: `./pipe on game:%s --why "
                        "\"...\"`)" % (game_names.show(g), hold, game_names.show(g)))
        sys.stderr.write("game_lock: %s is held (%s); acting anyway: %s\n" % (game_names.show(g), hold, despite))
    return None


def claim(g, purpose, seat=None, force=None, identity=None, path=None, despite=None, with_owner=None,
          for_mod=None, ticket=None, companion=False, despite_companion=None, hand_over=False):
    """Take game g for `identity` (default: this process tree's owner, the window or run; driver_lock.owner_pid).
    -> {ok, code, line, ...}. His rules are read, not re-invented: `pipe off game:<g>`, his OWNER hold (measured by
    host_guard's owner gate, owner_interaction). A flyer's flight is claimed like any other work (owner ruling 2026-12-19).
    with_owner: his words that he is present (a scene's `--with-owner`). His own sitting passes the pipe hold that
    guards his look, and the keep of a launch or a deploy; the words go on the lock's purpose. His
    OWNER lock, his walk that stands on the game, another live driver and an unreadable store still refuse.
    hand_over: a hold of this process tree passes to `identity` in one write (driver_lock.hand_over), so no waiter finds the
    game free between his walk's set-up and his walk. With no hold of the caller's it is a claim like any other.
    for_mod: the mod this take is for (else the run's RM_CONTROL_MOD): a game that a deploy kept for another mod's visit
    is refused (driver_lock.reserve), as a held one is.
    ticket: the id of this caller's own place in the game's wait queue (game_wait); a fresh take is refused while a live
    ticket stands before it, or before a caller with none. `force`, a take-back (for_mod) and `with_owner` pass the queue.
    companion: a fresh take is refused when the game's JawaBench companion is not the current source (companion_guard:
    exit 4 OLD or NONE, exit 2 UNREAD, each with its REPAIR line); the doors `claim`, `run`, `wait` and scene.py's open
    pass it. despite_companion: the reason to take it anyway, said on stderr."""
    seat = (seat or default_seat()).upper()
    with_owner = with_owner.strip() if isinstance(with_owner, str) and with_owner.strip() else None
    if with_owner:
        purpose = "%s [with the owner: %s]" % (purpose, with_owner)
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path: %s: %s" % (type(e).__name__, e))
    if not path:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path on this machine (data root missing, or a test "
                    "ledger without RIMFLOW_DRIVER_LOCK / RM_INSTANCES_ROOT)")
    refused = _admission(g, purpose, seat, despite, with_owner)
    if refused:
        return refused
    cur, problem = _read_lock(path)
    if problem and not force:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: the lock %s is %s (look at it, then --force \"<why>\" "
                    "breaks it, recorded)" % (path, problem))
    inherited = bool(cur) and inherited_take(cur, g)   # a waitalive.py job of the holder carries its take this way
    # a far caller (game_wait.far_claims, far_verb) names itself: its process is in no tree of this machine
    named = bool(cur) and identity is not None and driver_lock.same_process(identity, cur.get("identity"))
    if cur and (inherited or named or in_my_tree(cur.get("identity"), cur)) and driver_lock._alive(cur)[0]:
        if hand_over and identity is not None and not named:
            r = driver_lock.hand_over(path, cur["identity"], seat, purpose, identity)
            return _res(r["ok"], EX_FREE if r["ok"] else EX_BLIND, g, "HANDED OVER by %s (%s) to %s, gen %s, for: %s" % (
                cur.get("seat"), cur.get("purpose"), seat, r["generation"], purpose) if r["ok"] else
                "NOT HANDED OVER: %s; nothing changed" % r["why"], generation=r.get("generation"))
        if identity is None or driver_lock.same_process(identity, cur.get("identity")):
            driver_lock.heartbeat(path, cur["identity"])
        return _res(True, EX_FREE, g, "already held by this process tree (%s pid %s, gen %s)" % (
            cur.get("seat"), (cur.get("identity") or {}).get("pid"), cur.get("generation")),
            generation=cur.get("generation"), reentrant=True)
    closed = machine_closed_text()   # a NEW take only: a run that already holds the game is not touched
    if closed:
        return _res(False, EX_HIS, g, "HIS HOLD: " + closed)
    if not force and not for_mod and not with_owner:   # he is at the desk: his words pass the queue, not a live hold
        first = _wait().ahead(path, ticket) if os.path.isdir(path + driver_lock.QUEUE_SUFFIX) else None
        if first:
            return _res(False, EX_HELD, g, "QUEUED: %s has waited for it since %s (%s); the queue is first come first "
                        "served (`game_lock.py wait %s --for \"...\"` takes a place)%s" % (
                            first.get("seat"), _local(first.get("since"))[0], first.get("purpose") or "?",
                            game_names.show(g), "; its hold now: %s, %s" % (cur.get("purpose"), driver_lock.time_text(cur))
                            if cur and driver_lock._alive(cur)[0] else ""))
    if companion:
        despite_companion = despite_companion.strip() if isinstance(despite_companion, str) else None
        if despite_companion:
            sys.stderr.write("game_lock: %s: the companion is not checked: %s\n" % (game_names.show(g), despite_companion))
        else:
            import companion_guard
            old = companion_guard.claim_refusal(g)
            if old:
                return _res(False, old[0], g, old[1])
    if game_names.runs_on(g) and not force and not (cur and driver_lock._alive(cur)[0]):
        import nomad_game
        ok, why = nomad_game.of(g).answers()
        if not ok:
            return _res(False, EX_BLIND, g, "COULD NOT LOOK: %s; nothing claimed. Take another game (`game_lock.py query "
                        "all`)" % why)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = _host_guard().acquire(seat, purpose, force=force, identity=identity or driver_lock.my_identity(), path=path,
                              for_mod=for_mod, his_words=bool(with_owner))
    if r.get("ok"):
        return _res(True, EX_FREE, g, "CLAIMED by %s, gen %s, for: %s%s" % (
            seat, r.get("generation"), purpose, " (broke a dead or forced holder)" if r.get("broke") else ""),
            generation=r.get("generation"))
    code = _classify(r)
    word = {EX_HIS: "HIS HOLD", EX_BLIND: "COULD NOT LOOK"}.get(code, "HELD")
    said = "; " + driver_lock.time_text(r["holder"]) if code == EX_HELD and r.get("holder") else ""
    return _res(False, code, g, "%s: %s%s" % (word, r.get("why"), said), holder=r.get("holder"))


def reserve(g, mod, purpose, unit=None, path=None):
    """Keep game g for `mod`'s visit (driver_lock.reserve) while this process still holds its lock: the game that a deploy
    ended on is never free and unreserved before the visit it served. -> the record; raises when no lock path or the write
    fails (a caller that can live without it says so)."""
    path = path or lock_path(check_game(g))
    if not path:
        raise OSError("no lock path on this machine")
    return driver_lock.reserve(path, mod, purpose, unit=unit)


def keep(g, attempt, purpose, mod=None, unit=None, keeper=None, path=None, walk=False):
    """Keep game g for launch `attempt` until its run takes it (driver_lock.keep_for_run): what every launch that chose a
    game writes before its run exists. -> {ok, code, line}; never raises (a keep that cannot be written is said; the
    launch goes on as before). walk: `attempt` is a walk of the user, and the keep is driver_lock.keep_for_walk's."""
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001
        return _res(False, EX_BLIND, str(g), "NOT KEPT: no lock path: %s: %s" % (type(e).__name__, e))
    if not path:
        return _res(False, EX_BLIND, g, "NOT KEPT: no lock path on this machine")
    try:
        if walk:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ok, rec = driver_lock.keep_for_walk(path, attempt, purpose)
        else:
            ok, rec = driver_lock.keep_for_run(path, attempt, purpose, mod=mod, unit=unit, keeper=keeper)
    except OSError as e:
        return _res(False, EX_BLIND, g, "NOT KEPT: %s" % e)
    if not ok:
        return _res(False, EX_HELD, g, "NOT KEPT: %s" % rec)
    return _res(True, EX_FREE, g, "KEPT for %s until %s%s" % (
        driver_lock._keep_who(rec), time.strftime("%H:%M %Z", time.localtime(rec["until"])),
        "; the keep for %s gave way" % rec["gave_way"] if rec.get("gave_way") else ""), kept=rec)


def unkeep(g, attempt, path=None):
    """Drop game g's keep for launch `attempt` (its launch failed). -> True when one was removed; never raises."""
    try:
        path = path or lock_path(check_game(g))
        return bool(path) and driver_lock.unreserve(path, attempt=attempt)
    except Exception:  # noqa: BLE001  a keep left behind ends by itself (dead launcher, RESERVE_S)
        return False


def reservation(g, path=None):
    """-> game g's live-or-expired reservation (driver_lock.reservation) or None."""
    path = path or lock_path(check_game(g))
    return driver_lock.reservation(path) if path else None


def unreserve(g, mod=None, path=None):
    path = path or lock_path(check_game(g))
    return driver_lock.unreserve(path, mod) if path else False


def _far_stop(g):
    """Before the lock of a game that runs on another machine is free, its container and its virtual machine stop, so that
    the user's laptop has its memory back -> the words for the release's line ("" for every other game)."""
    if not game_names.runs_on(g):
        return ""
    import nomad_game
    return "; " + nomad_game.of(g).give_back()


def release(g, force=None, seat=None, path=None, identity=None):
    """Release game g when this process tree holds it, or when `identity` (a far caller's, far_verb) is its holder.
    Another live holder's lock needs --force (recorded; his OWNER hold still refuses unless his rule is measured
    takeable). A lock whose holder is gone is already free."""
    seat = (seat or default_seat()).upper()
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path: %s: %s" % (type(e).__name__, e))
    if not path:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path on this machine")
    cur, problem = _read_lock(path)
    if problem and not force:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: the lock %s is %s; nothing released" % (path, problem))
    if cur is None and not problem:
        return _res(True, EX_FREE, g, "already FREE")
    if cur is not None and (in_my_tree(cur.get("identity"), cur) or
                            (identity is not None and driver_lock.same_process(identity, cur.get("identity")))):
        far = _far_stop(g)
        r = driver_lock.release(path, cur.get("seat") or seat, cur["identity"])
        return _res(bool(r["ok"]), EX_FREE if r["ok"] else _classify(r), g,
                    "RELEASED" + far if r["ok"] else "NOT RELEASED: %s" % r["why"])
    if cur is not None and not force:
        alive, how = driver_lock._alive(cur)
        if not alive and cur.get("seat") != "OWNER":
            return _res(True, EX_FREE, g, "already FREE (its last holder, %s, is gone)" % how)
        return _res(False, EX_HIS if cur.get("seat") == "OWNER" else EX_HELD, g,
                    "NOT RELEASED: held by %s (%s), not this process tree; --force \"<why>\" cuts it, recorded" % (
                        cur.get("seat"), how), holder=cur)
    r = _host_guard().release(seat, force=force, identity=driver_lock.my_identity(), path=path, expect=cur)
    return _res(bool(r["ok"]), EX_FREE if r["ok"] else _classify(r), g,
                "RELEASED (forced: %s)%s" % (force, _far_stop(g)) if r["ok"] else "NOT RELEASED: %s" % r["why"])


# --- the give-back and the take-back (design/specs/2026-12-13-held-game-use/boundary.md) ---------------------------
# Run holds were idle 40.4 h in three days, 21.9 h of it while a run kept its game through an offline repair
# (measurement.md beside the page). A run gives the game back before an offline batch and takes it back for the rerun;
# the reservation keeps it for the run's mod meanwhile, and lapses at driver_lock.RESERVE_S for a waiting run.
GIVE_BACK = 'python3 src/RimMandrake/rimflow/game_lock.py give-back %s --mod %s --why "<the offline batch>"'
TAKE_BACK = 'python3 src/RimMandrake/rimflow/game_lock.py take-back %s --mod %s --for "<the rerun>"'


def _run_mod(mod):
    return (mod or os.environ.get("RM_CONTROL_MOD") or "").strip() or None


def give_back(g, mod=None, why=None, path=None):
    """Release this run's hold of game g and keep the game for `mod` (driver_lock.reserve) so the same run takes it back
    first. Refused while a judge look runs on it (driver_lock.look_reading), and for a hold that is not this process
    tree's. -> {ok, code, line}."""
    mod = _run_mod(mod)
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path: %s: %s" % (type(e).__name__, e))
    name = game_names.show(g)
    if not mod:
        return _res(False, EX_BLIND, g, "NOT GIVEN BACK: name the mod it is kept for (--mod <Mod>, or the run's "
                    "RM_CONTROL_MOD); nothing changed")
    if not path:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: no lock path on this machine; nothing changed")
    cur, problem = _read_lock(path)
    if problem:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: the lock %s is %s; nothing changed" % (path, problem))
    if cur is None:
        return _res(True, EX_FREE, g, "already FREE: no hold to give back; nothing reserved")
    if not in_my_tree(cur.get("identity"), cur):
        alive, how = driver_lock._alive(cur)
        if not alive and cur.get("seat") != "OWNER":
            return _res(True, EX_FREE, g, "already FREE (its last holder, %s, is gone): nothing reserved" % how)
        return _res(False, EX_HIS if cur.get("seat") == "OWNER" else EX_HELD, g,
                    "NOT GIVEN BACK: held by %s for %r, not this run; nothing changed" % (cur.get("seat"),
                                                                                       cur.get("purpose")))
    look = driver_lock.look_reading(path)
    if look:
        return _res(False, EX_HELD, g, "NOT GIVEN BACK: a judge look runs on this game (%s, scene %s, since %s); keep "
                    "the game until the judge decides; nothing changed" % (
                        look.get("mod"), look.get("scene"), time.strftime("%H:%M %Z", time.localtime(look.get("at")))))
    kept = driver_lock.reservation(path)
    other = kept if kept and not kept["expired"] and (kept.get("walk") or kept.get("mod") != mod) else None
    rec = None if other else driver_lock.reserve(path, mod, "give-back: %s" % (why or "-"),
                                                 unit=os.environ.get("RM_ROLE_UNIT"))
    if rec and rec.get("walk"):         # his walk was staged there since the look above
        other, rec = rec, None
    r = release(g, path=path)
    if not r["ok"]:
        if rec:
            driver_lock.unreserve(path, mod)
        return _res(False, r["code"], g, "NOT GIVEN BACK: %s" % r["line"].split(": ", 1)[-1])
    if other:
        return _res(True, EX_FREE, g, "GIVEN BACK: released; it stays kept for %s until %s, "
                    "so take another free game for the rerun" % (
                        driver_lock._keep_who(other), time.strftime("%H:%M %Z", time.localtime(other["until"]))))
    return _res(True, EX_FREE, g, "GIVEN BACK: released and kept for %s until %s; take it again with `%s`" % (
        mod, time.strftime("%H:%M %Z", time.localtime(rec["until"])), TAKE_BACK % (name, mod)))


def take_back(g, mod=None, purpose=None, seat=None):
    """Take game g again for `mod` after a give-back: a claim for that mod, so its reservation passes and ends. A game
    another run took after the reservation lapsed is refused as a held one is. -> {ok, code, line}."""
    mod = _run_mod(mod)
    if not mod:
        return _res(False, EX_BLIND, g, "NOT TAKEN BACK: name the mod it was kept for (--mod <Mod>, or the run's "
                    "RM_CONTROL_MOD)")
    r = claim(g, purpose or "%s: the rerun after a give-back" % mod, seat=seat, for_mod=mod)
    if not r["ok"] and r["code"] == EX_HELD:
        r["line"] += ("; the reservation lapsed or another run took the game: take another free game (`python3 "
                      "src/RimMandrake/rimflow/game_lock.py query all`), or record the checks UNRUN")
    return r


def _res(ok, code, g, text, **kw):
    d = {"ok": ok, "code": code, "game": g, "line": "%s: %s" % (game_names.show(g), text)}
    d.update(kw)
    return d


def mine(g, path=None):
    """-> (code, line): EX_FREE (0) when THIS process drives game g (the holder is in its process tree, or it inherited
    the live lock's generation through RM_HOST_GUARD_GEN, as a python.exe -> wsl.exe hop does, where the tree is cut),
    1 when it does not (the game is free, or another live driver's), EX_BLIND (2) when the lock cannot be looked at.
    An inherited generation counts only for the game RM_HOST_GUARD_GAME names, when it names one (`run` sets both).
    modcheck restarts a game onto its composed list only on 0."""
    try:
        g = check_game(g)
        path = path or lock_path(g)
    except Exception as e:  # noqa: BLE001
        return EX_BLIND, "COULD NOT LOOK: no lock path: %s: %s" % (type(e).__name__, e)
    name = game_names.show(g)
    if not path:
        return EX_BLIND, "%s: COULD NOT LOOK: no lock path on this machine" % name
    cur, problem = _read_lock(path)
    if problem:
        return EX_BLIND, "%s: COULD NOT LOOK: the lock %s is %s" % (name, path, problem)
    if cur is None:
        return 1, "%s: FREE: not this process's" % name
    alive, how = driver_lock._alive(cur)
    if not alive:
        return 1, "%s: FREE: its last holder (%s) is gone" % (name, how)
    if inherited_take(cur, g) or in_my_tree(cur.get("identity"), cur):
        return EX_FREE, "%s: MINE: held by this process for %r (gen %s)" % (name, cur.get("purpose"), cur.get("generation"))
    return 1, "%s: HELD by %s for %r: not this process's" % (name, cur.get("seat"), cur.get("purpose"))


_AIM_KEYS = ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "GABP_SERVER_PORT", "GABP_TOKEN",
             "RIMFLOW_DRIVER_LOCK")


def aim_env(g, env):
    """`env` aimed at game g, in place: when the shell names another game (RM_GAME_INSTANCE; none is ArchBig), CMD gets
    g's environment, so a command that reads it drives the game it holds (work_bundle.live_pass ran
    `run ArchSmall -- CMD` from a shell with no game env, and CMD drove ArchBig). A shell already on g is left alone."""
    g = check_game(g)
    have = (env.get("RM_GAME_INSTANCE") or "a").strip().lower() or "a"
    if have == g:
        return env
    import game_instance
    if g == "a":
        for k in _AIM_KEYS:
            env.pop(k, None)
        for name in ("RM_GAME_LOGDIR", "RM_GAME_USERDATA"):
            original = env.get(name.replace("RM_GAME_", "RM_GAME_A_"))
            if original:
                env[name] = original
        return env
    saved = os.environ.get("WSLENV")
    try:
        os.environ["WSLENV"] = env.get("WSLENV", "")
        env.update(game_instance.env(g))
    finally:
        if saved is None:
            os.environ.pop("WSLENV", None)
        else:
            os.environ["WSLENV"] = saved
    return env


def _heartbeat_every_s():
    """How often `run` renews its lock's heartbeat while CMD lives. Danger: a reader that cannot inspect the holder (another
    machine; Windows with no distro on the lock) lets the heartbeat decide, and reads a run older than
    driver_lock.STALE_HEARTBEAT_S (45 min) as FREE; modcheck and waitalive runs last up to 55 min. 10 min renews it four
    times inside that window. RM_GAME_LOCK_HEARTBEAT_S: the selftest's short period."""
    try:
        return max(0.1, float(os.environ.get("RM_GAME_LOCK_HEARTBEAT_S") or 600))
    except ValueError:
        return 600.0


def _data_root(env):
    """-> the data root CMD is to get: the caller's RM_DATA_ROOT, else this machine's (rmpaths), else None (CMD runs
    as before; a CMD that needs the root then names its own cause). Imported here only: `query` keeps its 100 ms."""
    have = (env.get("RM_DATA_ROOT") or "").strip()
    if have:
        return have
    try:
        import rmpaths
        return str(rmpaths.rm_data_root())
    except Exception:  # noqa: BLE001  (RmDataRootUnset or a helper that failed: no root to hand on)
        return None


def run(g, purpose, cmd, seat=None, force=None, with_owner=None, despite=None, companion=False,
        despite_companion=None, hand_over=False):
    """Hold game g for CMD's life: the holder is THIS process, so the lock frees when CMD ends however it ends (exit,
    crash, SIGTERM or SIGINT forwarded and then released; SIGKILL of this process: its process is gone, so the game
    reads FREE at once). Children inherit the take (RM_HOST_GUARD_GEN). -> CMD's exit code, or a refusal's.
    hand_over: this process takes the caller's hold over (claim); when CMD ends, a hold that was handed on is left alone."""
    g = check_game(g)
    me = _host_guard().self_identity()
    path = lock_path(g)
    child = None
    pending = []
    release_ours = False

    def forward(signum, _frame):
        if child is None:
            pending.append(signum)
        elif child.poll() is None:
            try:
                child.send_signal(signum)
            except OSError:
                pass

    # The lock can be seen before Popen returns. Catch signals before publishing it and forward them once CMD exists.
    signals = [signal.SIGTERM, signal.SIGINT]
    if hasattr(signal, "SIGHUP"):
        signals.append(signal.SIGHUP)
    olds = {s: signal.signal(s, forward) for s in signals}
    try:
        inherited = None
        inherited_game = os.environ.get(GAME_ENV, "").strip().lower()
        if path and os.environ.get(GEN_ENV) and inherited_game == g and not hand_over:
            cur, _p = driver_lock._read(path)
            if (cur and cur.get("seat") != "OWNER" and str(cur.get("generation")) == os.environ[GEN_ENV]
                    and driver_lock._alive(cur)[0]):
                inherited = cur.get("generation")
        if inherited is None:
            r = claim(g, purpose, seat=seat, force=force, identity=me, despite=despite, with_owner=with_owner,
                      companion=companion, despite_companion=despite_companion, hand_over=hand_over)
            if not r["ok"]:
                sys.stderr.write(r["line"] + "\n")
                return r["code"]
            gen = r.get("generation")
            release_ours = not r.get("reentrant")
            if not release_ours:
                inherited = gen
        else:
            refusal = _admission(g, purpose, (seat or default_seat()).upper(), despite, with_owner)
            if refusal:
                sys.stderr.write(refusal["line"] + "\n")
                return refusal["code"]
            gen = inherited
        env = aim_env(g, dict(os.environ))
        env[GEN_ENV] = str(gen)
        env[GAME_ENV] = check_game(g)
        # the seat crosses too: a python.exe CMD's wsl.exe children (game_instance.stop's `rimflow bridge idle`) refuse
        # a seatless call, and RIMFLOW_SEAT does not reach them unless WSLENV names it
        env["RIMFLOW_SEAT"] = env.get("RIMFLOW_SEAT") or (seat or default_seat())
        passed = [GEN_ENV, GAME_ENV, "RIMFLOW_SEAT"]
        if inherited is None and me and me.get("pid"):
            # CMD's driver-lock owner is this run (driver_lock.owner_pid reads RM_DRIVER_PID first): without it,
            # game_instance.stop's gate (`rimflow bridge idle`) compared the holder with the nearest claude ancestor and
            # refused CMD's own hold NOT TAKEABLE (RIMMANDRAKE_CLASS_DROID_AND_JAWA_GONE_IN_SHALLOW_TAR, 2026-11-25)
            env["RM_DRIVER_PID"] = str(me["pid"])
            passed.append("RM_DRIVER_PID")
        # the data root crosses too: on SteveDesktop the helpers have no RM_DATA_ROOT, Windows has none, and Windows
        # python cannot run Lodestar's helper, so every python.exe live check died RmDataRootUnset on a free Steve1
        # (RIMMANDRAKE_ROUTE_STEVEDESKTOP_BUNDLE_LIVE_PASS_LANE_UNREACHABLE, measured 2026-11-28)
        root = _data_root(env)
        if root:
            env["RM_DATA_ROOT"] = root
            passed.append("RM_DATA_ROOT/p")
        # a name CMD does not get leaves WSLENV: a python.exe CMD's wsl.exe children get each named-but-unset variable as
        # "", and an empty RIMFLOW_DRIVER_LOCK reads as "no lock path", so modcheck's owns_game() read False and never
        # restarted the game onto its list (LAUNCH_HELD_COLONIST_WARNING_1, measured 2026-11-26)
        wslenv = ":".join(w for w in env.get("WSLENV", "").split(":") if w and w.split("/")[0] in env)
        for k in passed:
            if k.split("/")[0] not in [w.split("/")[0] for w in wslenv.split(":")]:
                wslenv = (wslenv + ":" if wslenv else "") + k
        env["WSLENV"] = wslenv
        sys.stderr.write("%s: held for `%s` (gen %s%s)\n" % (game_names.show(g), " ".join(cmd), gen,
                                                                  ", inherited" if inherited is not None else ""))
        try:
            child = subprocess.Popen(cmd, env=env)
        except OSError as e:
            sys.stderr.write("%s: could not start %s: %s\n" % (game_names.show(g), cmd[0], e))
            return 127
        for signum in pending:
            forward(signum, None)
        while True:
            try:
                rc = child.wait(timeout=_heartbeat_every_s() if release_ours else None)
                break
            except subprocess.TimeoutExpired:
                try:
                    driver_lock.heartbeat(path, me)
                except Exception:  # noqa: BLE001  (a missed renewal costs only a reader that cannot inspect us)
                    pass
            except InterruptedError:
                continue
        return rc if rc >= 0 else 128 - rc
    finally:
        try:
            now = driver_lock._read(path)[0] if release_ours and path else None
            if now and not driver_lock.same_process(now.get("identity"), me):
                sys.stderr.write("%s: this hold was handed on: %s has the game, for: %s\n" % (
                    game_names.show(g), now.get("seat"), now.get("purpose")))
            elif release_ours and path:
                far = _far_stop(g)
                driver_lock.release(path, seat or default_seat(), me)
                if far:
                    sys.stderr.write("%s: RELEASED%s\n" % (game_names.show(g), far))
        finally:
            for s, h in olds.items():
                signal.signal(s, h)


# --- a hold past the time that it asked for (design/specs/2026-12-23-hold-past-its-time/boundary.md) -----------------
TOLD_SUFFIX = ".told"
# budget: danger=a script of a thousand bridge calls repeats one notice a thousand times and fills its reader's context; ends
# budget: no work: the lock's own command always says it
CLIENT_TELLS_EVERY_S = 600


def over_notice(g, path=None):
    """-> what the holder of game g reads when its hold is over the time that it asked for, else None. The caller has
    checked that it is the holder. Nothing ends or takes the hold."""
    path = path or lock_path(check_game(g))
    cur, problem = _read_lock(path) if path else (None, None)
    over = None if problem or not cur or cur.get("seat") == "OWNER" else driver_lock.over_min(cur)
    if not over or over < 1:
        return None
    n, rows = game_names.show(g), _wait().waiting(path)
    who = "; ".join("%s (since %s)" % (w.get("purpose") or "?", _local(w.get("since"))[0]) for w in rows)
    return ("%s: YOUR HOLD IS %d min OVER the %d min that it asked for. %s. Your two acts: release the game (`python3 "
            "src/RimMandrake/rimflow/game_lock.py release %s`), or state a new time (`python3 src/RimMandrake/rimflow/"
            "game_lock.py more-time %s --min <N> --why \"<what is left>\"`). Nothing ends your hold: a long test can be right."
            % (n, over, driver_lock.asked_min(cur), "%d run%s for it: %s" % (len(rows), " waits" if len(rows) == 1 else
                                                                            "s wait", who) if rows else "No run waits for it", n, n))


def _tell(g):
    said = over_notice(g)
    if said:
        sys.stderr.write(said + "\n")


def client_notice(letter):
    """over_notice for a bridge call of this process to game `letter`, at most once in CLIENT_TELLS_EVERY_S -> the words or
    None. The holder is whoever host_guard lets drive the game."""
    path = lock_path(letter)
    cur, problem = driver_lock._read(path) if path else (None, None)
    if problem or not cur or (driver_lock.over_min(cur) or 0) < 1:
        return None
    try:
        if time.time() - os.path.getmtime(path + TOLD_SUFFIX) < CLIENT_TELLS_EVERY_S:
            return None
    except OSError:
        pass
    if not driver_lock._alive(cur)[0] or _host_guard().crossing(path):
        return None
    said = over_notice(letter, path)
    if said:
        with open(path + TOLD_SUFFIX, "w", encoding="utf-8") as f:
            f.write(said)
    return said


def more_time(g, minutes, why, identity=None, path=None):
    """The holder of game g states a new time, `minutes` from now. -> {ok, code, line}."""
    g = check_game(g)
    path = path or lock_path(g)
    cur, problem = _read_lock(path) if path else (None, "no lock path on this machine")
    if problem:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: %s; nothing changed" % problem)
    if cur is None or not driver_lock._alive(cur)[0]:
        return _res(False, EX_HELD, g, "nobody holds it, so there is no time to state; claim it")
    if not (in_my_tree(cur.get("identity"), cur) or inherited_take(cur, g) or
            (identity is not None and driver_lock.same_process(identity, cur.get("identity")))):
        return _res(False, EX_HELD, g, "held by %s for %r, not this run; nothing changed" % (cur.get("seat"), cur.get("purpose")))
    ask = driver_lock.more_time(path, cur["identity"], minutes, why)
    if ask is None:
        return _res(False, EX_BLIND, g, "COULD NOT LOOK: the lock moved or stayed busy; nothing changed; ask again")
    return _res(True, EX_FREE, g, "NEW TIME: %d min from now, %d min in all, for: %s" % (minutes, ask, why), asked_min=ask)


# --- the command --------------------------------------------------------------------------------------------------
def _emit(r, as_json):
    if as_json:
        print(json.dumps(r, default=str))
    else:
        print(r["line"])


def _query_main(args):
    """`query [ArchBig|ArchSmall|all] [--json]`, parsed by hand: argparse alone costs ~15 ms of the 100 ms bound (measured)."""
    as_json = "--json" in args
    rest = [x for x in args if x != "--json"]
    if len(rest) > 1 or any(x.startswith("-") for x in rest):
        sys.stderr.write("usage: game_lock.py query [ArchBig|ArchSmall|all] [--json]\n")
        return EX_BLIND
    game = rest[0] if rest else "all"
    if game.lower() != "all":
        try:
            check_game(game)
        except ValueError as e:     # an unknown name is refused by name, never read as a default game
            sys.stderr.write("REFUSED: %s\n" % e)
            return EX_BLIND
    if game.lower() == "all":
        rs, headless = query_all(), query_headless()
        here = game_names.machine()
        far = [k for _n, k, m, _l in game_names.GAMES if m != here]
        how = ("on Guardian: ssh \"$STEVE_WSL\", then this same command in ~/rm/bench" if here == "archmagi"
               else "on Archmagi (ssh mandrake@archmagi-wsl)")
        if as_json:
            print(json.dumps({"games": rs, "headless": headless, "remote": {h: how for h in far}}, default=str))
        else:
            for r in rs + headless:
                print(r["line"])
            for r in rs + headless:
                if r.get("mine") and (r.get("over_min") or 0) > 0:
                    _tell(r["game"])
            print("Games of the other machine (%s): not read from here; %s"
                  % (", ".join(game_names.show_key(h) for h in far), how))
        # a laptop that is away is no fault of the reading: its own row says so, and the exit stays the other games'
        return EX_BLIND if any(r["code"] == EX_BLIND and not r.get("away") for r in rs + headless) else 0
    r = query(game)
    _emit(r, as_json)
    if r.get("mine") and (r.get("over_min") or 0) > 0:
        _tell(r["game"])
    return r["code"]


def far_verb(a):
    """`claim <game>`, `release <game>` or `more-time <game>` of a game of the other machine: run there by that machine's own game_lock.py,
    naming this caller's identity. Danger it guards: a far take (game_wait.far_claims) has a holder that the far machine
    sees in no process tree, so its holder could neither refresh nor release it, and the queue behind it waited on the
    45-min heartbeat (ArchSmall, 2026-12-15). -> the far exit code; COULD NOT LOOK when ssh gives no answer."""
    import shlex
    mach, _letter = game_names.elsewhere(a.game)
    args = [a.cmd, a.game, "--identity-json", json.dumps(driver_lock.my_identity())]
    if getattr(a, "seat", None):
        args += ["--seat", a.seat]
    if getattr(a, "force", None):
        args += ["--force", a.force]
    if a.json:
        args.append("--json")
    if a.cmd == "more-time":
        args += ["--min", str(a.min), "--why", a.why]
    if a.cmd == "claim":
        args += ["--for", a.purpose]
        if a.with_owner:
            args += ["--with-owner", a.with_owner]
        if a.despite:
            args += ["--despite-hold", a.despite]
        if a.despite_companion:
            args += ["--despite-old-companion", a.despite_companion]
    tail = "python3 src/RimMandrake/rimflow/game_lock.py " + " ".join(shlex.quote(x) for x in args)
    W = _wait()
    try:
        p = subprocess.run(W._far_cmd(mach, tail), capture_output=True, text=True, timeout=W.FAR_CALL_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError) as e:
        sys.stderr.write("%s (on %s): COULD NOT LOOK: %s\n" % (a.game, game_names.show_machine(mach), e))
        return EX_BLIND
    sys.stdout.write(p.stdout)
    sys.stderr.write(p.stderr)
    if p.returncode == 255 or (p.returncode and not p.stdout.strip()):
        sys.stderr.write("%s (on %s): COULD NOT LOOK: ssh exit %s\n" % (a.game, game_names.show_machine(mach), p.returncode))
        return EX_BLIND
    return p.returncode


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["query"] and "-h" not in argv and "--help" not in argv:
        return _query_main(argv[1:])
    import argparse
    ap = argparse.ArgumentParser(prog="game_lock.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("query")
    q.add_argument("game", nargs="?", default="all")
    q.add_argument("--json", action="store_true")
    m = sub.add_parser("mine")
    m.add_argument("game")
    gb = sub.add_parser("give-back", help="release this run's hold and keep the game for its mod (RESERVE_S)")
    gb.add_argument("game")
    gb.add_argument("--mod", default=None, help="the mod the game is kept for (default: RM_CONTROL_MOD)")
    gb.add_argument("--why", required=True, help="the offline batch the game is given back for")
    gb.add_argument("--json", action="store_true")
    tb = sub.add_parser("take-back", help="take a given-back game again for its mod")
    tb.add_argument("game")
    tb.add_argument("--mod", default=None, help="the mod it was kept for (default: RM_CONTROL_MOD)")
    tb.add_argument("--for", dest="purpose", required=True)
    tb.add_argument("--seat", default=None)
    tb.add_argument("--json", action="store_true")
    mt = sub.add_parser("more-time", help="the holder states a new time for its hold")
    mt.add_argument("game")
    mt.add_argument("--min", type=int, required=True, help="the minutes that it needs from now")
    mt.add_argument("--why", required=True, help="what is left to do")
    mt.add_argument("--json", action="store_true")
    mt.add_argument("--identity-json", dest="identity_json", default=None, help=argparse.SUPPRESS)
    kp = sub.add_parser("keep", help="keep a game for a launch attempt until its run takes it (a launcher's act)")
    kp.add_argument("game")
    kp.add_argument("--attempt", required=True, help="the launch attempt (the run's RM_ATTEMPT_ID)")
    kp.add_argument("--for", dest="purpose", required=True)
    kp.add_argument("--mod", default=None)
    kp.add_argument("--walk", action="store_true", help="the attempt is a walk of the user: the keep stands over every run's, "
                    "refuses every run while the walk stands there, and lasts 12 h")
    kp.add_argument("--unkeep", action="store_true", help="drop that attempt's keep (its launch failed)")
    kp.add_argument("--json", action="store_true")
    for name in ("claim", "release", "run", "wait"):
        s = sub.add_parser(name)
        s.add_argument("game", nargs="?" if name in ("claim", "wait") else None)
        s.add_argument("--json", action="store_true")
        s.add_argument("--seat", default=None, help="the seat shown on the lock (default: RIMFLOW_SEAT, else BENCH)")
        s.add_argument("--force", default=None, help="break a live or unreadable lock; the reason is recorded")
        if name in ("claim", "wait"):
            s.add_argument("--any", action="store_true", help="the first free game of the six that can run the list")
            s.add_argument("--list", dest="list_kind", choices=("full", "tier", "headless"), default="tier",
                           help="the caller's mod list: full is ArchBig only; tier (default) any game with pictures, ArchBig "
                                "last; headless is a game of this machine that draws no pictures")
            s.add_argument("--machine", type=lambda t: game_names.machine_key(t) or t, choices=game_names.MACHINES, default=None,
                           help="only this machine's games: Archmagi or Guardian (key stevedesktop)")
        if name in ("claim", "release"):
            s.add_argument("--identity-json", dest="identity_json", default=None, help=argparse.SUPPRESS)
        if name == "wait":
            s.add_argument("--poll", type=float, default=_wait().POLL_S, help="seconds between looks at this machine's games")
            s.add_argument("--far-poll", dest="far_poll", type=float, default=_wait().FAR_POLL_S,
                           help="seconds between looks at the other machine's games (one ssh)")
        if name == "run":
            s.add_argument("--hand-over", dest="hand_over", action="store_true", help="with --seat OWNER: his walk takes over the "
                           "hold of the caller's own process tree in one write")
        if name != "release":
            s.add_argument("--for", dest="purpose", required=True)
            s.add_argument("--with-owner", dest="with_owner", metavar="WORDS", default=None,
                           help="his words that he is present: passes the pipe hold; recorded on the lock")
            s.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                           help="act despite the pipe game hold")
            s.add_argument("--despite-old-companion", dest="despite_companion", metavar="WHY", default=None,
                           help="take the game although its JawaBench companion is old or missing (companion_guard.py)")
    cmd = []
    if argv[:1] == ["run"] and "--" in argv:     # everything after `--` is CMD, whatever flags it carries
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    if a.cmd == "query":
        return _query_main([a.game] + (["--json"] if a.json else []))
    if a.cmd in ("claim", "wait"):
        if bool(a.any) == bool(a.game):
            ap.error("%s takes one game or --any" % a.cmd)
        if a.any or a.cmd == "wait":
            if a.cmd == "claim":
                r = _wait().claim_any(a.purpose, seat=a.seat, list_kind=a.list_kind, machine=a.machine,
                                        despite=a.despite, with_owner=a.with_owner, companion=True,
                                        despite_companion=a.despite_companion)
            else:
                r = _wait().wait(a.purpose, seat=a.seat, only=a.game, list_kind=a.list_kind, machine=a.machine,
                                   despite=a.despite, with_owner=a.with_owner, poll_s=a.poll,
                                   far_poll_s=a.far_poll, companion=True, despite_companion=a.despite_companion)
            try:
                _emit(r, a.json)
                sys.stdout.flush()
            except OSError:     # the caller's pipe is gone: the exit code still says whether a game was claimed (the
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())      # BrokenPipe door below says 0)
            return r["code"]
    if a.cmd in ("claim", "release", "more-time") and game_names.elsewhere(a.game) and not a.identity_json:
        return far_verb(a)
    try:
        check_game(a.game)
    except ValueError as e:     # an unknown name is refused by name, never read as a default game
        sys.stderr.write("REFUSED: %s\n" % e)
        return EX_BLIND
    if a.cmd == "mine":
        code, text = mine(a.game)
        print(text)
        if code == EX_FREE:
            _tell(check_game(a.game))
        return code
    if a.cmd == "more-time":
        r = more_time(a.game, a.min, a.why, identity=json.loads(a.identity_json) if a.identity_json else None)
        _emit(r, a.json)
        return r["code"]
    if a.cmd == "claim":
        r = claim(a.game, a.purpose, seat=a.seat, force=a.force, despite=a.despite, with_owner=a.with_owner,
                  identity=json.loads(a.identity_json) if a.identity_json else None, companion=True,
                  despite_companion=a.despite_companion)
        _emit(r, a.json)
        if r.get("reentrant"):
            _tell(check_game(a.game))
        return r["code"]
    if a.cmd == "release":
        r = release(a.game, force=a.force, seat=a.seat, identity=json.loads(a.identity_json) if a.identity_json else None)
        _emit(r, a.json)
        return r["code"]
    if a.cmd == "keep":
        if a.unkeep:
            gone = unkeep(a.game, a.attempt)
            r = _res(True, EX_FREE, check_game(a.game), "UNKEPT" if gone else "no keep of that attempt")
        else:
            r = keep(a.game, a.attempt, a.purpose, mod=a.mod, walk=a.walk)
        _emit(r, a.json)
        return r["code"]
    if a.cmd in ("give-back", "take-back"):
        r = give_back(a.game, a.mod, a.why) if a.cmd == "give-back" else take_back(a.game, a.mod, a.purpose, a.seat)
        _emit(r, a.json)
        return r["code"]
    if not cmd:
        ap.error("run needs a command after --")
    if a.hand_over and (a.seat or "").upper() != "OWNER":
        ap.error("--hand-over gives a set-up's hold to a walk of the user: it needs --seat OWNER")
    return run(a.game, a.purpose, cmd, seat=a.seat, force=a.force, with_owner=a.with_owner, despite=a.despite,
               companion=True, despite_companion=a.despite_companion, hand_over=a.hand_over)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(0)
