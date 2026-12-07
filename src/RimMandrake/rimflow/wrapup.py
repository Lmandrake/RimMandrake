#!/usr/bin/env python3
"""wrapup.py — the deterministic wrap-up that runs after EVERY agent finishes (AGENT_WRAPUP_ENFORCE_ASKING_NEVER_WORKED).

Owner, 2026-11-04: "asking an agent to do something will NEVER assure it gets done, so there will be debris that piles
up if it leaves a trace. ... We need a deterministic check that ALWAYS happens after the agent finishes to ensure that
any wrap-up occurs. Period."

WHERE IT RUNS (no agent has to remember anything):
  unit      every launched run: role_launch.launch_argv (Relentless workers, checkers, helpers and every role run) and
            detached_helper.launch_argv put `-p ExecStopPost=... wrapup.py unit ...` on the systemd unit, so systemd
            runs it however the run ends: clean exit, kill, RuntimeMaxSec, a stop by the supervisor.
  session   a Claude Code window's end: .claude/hooks/wrapup_hook.py on SessionEnd. Skipped inside a launched unit
            (RM_ROLE_UNIT set): that unit's ExecStopPost is the one wrap-up for it.
  subagent  an in-window helper's end: the same hook on SubagentStop. Report-only: the window goes on, so it holds
            the seat's bridge and claims; what is the helper's own is the clones it worked in.

WHAT IT CENSUSES (one row each; act = cleaned | filed | carried | covered | ok | unmeasured):
  bridge    game a's driver lock (game_lock.py) held live by this agent's holder from this agent's clone. A unit or
            a session that left it held is RELEASED (`rimflow bridge release` run in that clone); a release that fails,
            a subagent's hold, or one we cannot attribute is filed. His OWNER hold is never touched.
  debt      forced game settings and staged scenes: a tool that forces a setting or stages a scene calls owe() (or
            `wrapup.py owe`) and paid() when it restores; whatever this agent still owes at its end is filed with its
            undo. `owner_key()` names the agent: the unit, else the Claude session, else the process.
  clone     uncommitted, untracked or unpushed work in the clones the agent ran in. A Relentless worker's clone is
            carried (the next worker of that item continues it; the supervisor and the pool alarm own it after);
            so is a SEAT clone (SEAT_CLONES_DEFAULT, env RM_WRAPUP_SEAT_CLONES): every window of the seat shares it;
            anyone else's is filed.
  claims    (session) items this session claimed or started (its own `session`-stamped events; an unstamped line
            falls back to the seat, less the Relentless supervisor's starts) that are still `doing` and last taken by
            it: the supervisor shares the seat key, so a seat match alone blames the window for the robot's work.
            A filed claim stops standing while another live window works in a seat clone that the session ran in (a
            seat restart's next window carries the seat's claims: claim_carried_by_seat).
  tmp       (unit) the run's own TMPDIR: covered by run_tmp.sweep (each Relentless tick); a unit is still stopping when
            ExecStopPost runs, so run_tmp refuses to drop it here.

FILED means: written to <dir>/open/<key>.json. ops_watch's `wrapup` family re-measures every open row (standing() below)
and the target `wrapup.debris_standing > 0` files ONE fixed alarm item (OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP), reopened on a
repeat. A row stops standing when its debris is gone (clone clean and pushed or removed, bridge no longer that hold,
item no longer doing, debt paid or owed to a game process that has since exited: void_debt); `wrapup.py sweep` moves
fully cleared files to resolved/ and pays void debts. Every wrap-up appends one
line to <dir>/runs.jsonl, an error included: the wrap-up itself never fails silently and never fails its unit.

    wrapup.py unit --unit U --seat S --clone C [--holder H] [--carried]
    wrapup.py owe --kind setting|scene --what TEXT [--undo TEXT] [--owner KEY]    -> prints the token
    wrapup.py paid TOKEN
    wrapup.py list | sweep | resolve KEY --why TEXT
    wrapup.py restore [--probe]     (python.exe, bridge held) replay this game's owed setting plans, then sweep;
                                    `rimflow bridge release` runs it before a seat gives back its own hold

State dir: RM_WRAPUP_DIR (default D:\\ClaudeWork\\rimmandrake\\wrapup). Names no host or account.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
import game_instance  # noqa: E402

DEFAULT_DIR = "/mnt/d/ClaudeWork/rimmandrake/wrapup"
GIT_TIMEOUT_S = 30
STANDING = ("filed",)


DEFAULT_DIR_WINDOWS = "D:\\ClaudeWork\\rimmandrake\\wrapup"     # a python.exe harness (validation_v2 --live) owes too
# WRAPUP_SEAT_CLONE_SILENCE_FALSE_ROWS: two debris classes no ending agent owns (40 false rows, 2026-11-04):
#  - a SEAT clone is shared by every window of its seat and lives on; its dirt is the seat's work in flight, carried;
#  - an item the Relentless supervisor started (relentless.py ledger_start writes this why, under the BENCH key it
#    shares with the Conductor) is carried by the supervisor, whichever window's session happened to span it.
SEAT_CLONES_DEFAULT = "/home/mandrake/rm/bench"     # = mirror.SEAT_CLONES
TICK_START_WHY = "relentless supervisor takes the item"     # READ ONLY: the why of the retired build tick's starts (old events)
DEBT_AGE_S = 6 * 3600       # a debt older than this stands whoever owes it: an owner no wrap-up can name still shows
# RELAPSE_WRAPUP_FIX_DIED_TWICE: every relapse of the wrap-up alarm (2026-11-05/06) was setting debts owed to a game
# process that had since exited, voided by hand each time. Every debt is in-process state: DebugSettings, the loaded
# game's difficulty, a ModSettings static (jawa/mod_settings_field never calls WriteSettings), a staged scene on a
# disposable map. So a debt owed before the game's last launch died with that process. Unity rotates Player.log to
# Player-prev.log for game a; game_instance.launch saves Player.log.prev for named games. Both keep the mtime.
# VOID_MARGIN_S: the log's mtime is the Windows clock, a debt's `at` often WSL's, which lags after a sleep; a debt must
# predate the relaunch by this much to be void (one owed by the running game inside the lag must still stand).
VOID_MARGIN_S = 300
# The two paths = Utils/game_paths.PREV_LOG (not imported: its import scans the dump root).
PREV_LOG_WSL = "/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/Player-prev.log"
PREV_LOG_WIN = "C:\\Users\\Mandrake\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios\\Player-prev.log"


# WRAPUP_DEBRIS_FIX_BLAMES_THE_WHOLE_HOUSE: role_launch.stoppost_handoff hands these on with `systemd-run -E NAME`, and
# systemd 259 sets an UNSET name to '' (measured 2026-11-06), never skips it. RM_WRAPUP_SEAT_CLONES='' read as "no seat
# clones" filed /home/mandrake/rm/bench as every role unit's debris. An empty one is dropped before anything reads it.
# = role_launch.HANDOFF_ENV
HANDOFF_ENV = ("PATH", "AGENT_SEAT", "RIMFLOW_SEAT", "RIMFLOW_BRIDGE_SEAT", "RM_ROLE_UNIT",
               "RM_WRAPUP_DIR", "RM_WRAPUP_SEAT_CLONES", "RM_UNDER_SELFTEST", "RM_DATA_ROOT")


def scrub_handoff_env(env=None):
    """Drop every HANDOFF_ENV name set to '' (an unset one, through systemd-run -E). -> the names dropped."""
    env = os.environ if env is None else env
    gone = [k for k in HANDOFF_ENV if k in env and env[k] == ""]
    for k in gone:
        del env[k]
    return gone


def _is_selftest():
    return bool(os.environ.get("RM_UNDER_SELFTEST")
                or os.path.basename(sys.argv[0] if sys.argv else "").startswith("selftest"))


def state_dir():
    if os.environ.get("RM_WRAPUP_DIR"):
        return os.environ["RM_WRAPUP_DIR"]
    if _is_selftest():
        # (a selftest run by hand, not through run_selftests.py, is a selftest too: 35 false debts on the live
        # register, 2026-11-25, RIMMANDRAKE_FENCE_DIRECT_SELFTEST_DEBTS_OFF_LIVE_REGISTER)
        # a selftest drives the stagers against fakes: its debts (some left on purpose by a failing-restore case)
        # go to its own TMPDIR, never the live register the alarm reads
        return os.path.join(tempfile.gettempdir(), "rm_wrapup_selftest")
    return DEFAULT_DIR_WINDOWS if os.name == "nt" else DEFAULT_DIR


def _p(*parts):
    return os.path.join(state_dir(), *parts)


def _now():
    return time.time()


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _write_json(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(body, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _append(path, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def safe_key(s):
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in str(s))[:120]  # cut-ok: a filename


# ---------------------------------------------------------------- debts (forced settings, staged scenes)

def owner_key(env=None):
    """The agent a debt belongs to: its launched unit, else its Claude session, else this process."""
    env = os.environ if env is None else env
    if env.get("RM_ROLE_UNIT"):
        return "unit:" + env["RM_ROLE_UNIT"]
    if env.get("CLAUDE_CODE_SESSION_ID"):
        return "session:" + env["CLAUDE_CODE_SESSION_ID"]
    return "pid:%d" % os.getpid()


def owe(kind, what, undo=None, owner=None, extra=None, game=None):
    """Record a change to the selected game (default: current game) -> token for paid().
    `extra` adds fields (the bridge door's `key` and `orig`). Best effort for the caller: a register that cannot be
    written prints and returns None, never raises."""
    tok = "%s-%s" % (time.strftime("%Y%m%dT%H%M%S", time.gmtime()), uuid.uuid4().hex[:8])
    body = dict(extra or {})
    body.update({"token": tok, "kind": kind, "what": what, "undo": undo, "owner": owner or owner_key(),
                 "at": _iso(_now()), "ns": time.time_ns(), "cwd": os.getcwd()})
    try:
        g = game_instance.check_name(game) if game is not None else game_instance.current()
        body["game"] = g
        if kind == "scene" and "lock_gen" not in body:
            _, gen = World().game_claimed(g)
            if gen is not None:
                body["lock_gen"] = gen
        _write_json(_p("debts", tok + ".json"), body)
    except (OSError, game_instance.InstanceError) as e:
        sys.stderr.write("wrapup: could not record debt %r: %s\n" % (what, e))
        return None
    return tok


def paid(token):
    """The debt is undone. -> True when it was on the register (owed, or filed and keyed: see run())."""
    if not token:
        return False
    hit = False
    for where in (_p("debts"), _p("debts", "filed")):
        try:
            os.remove(os.path.join(where, safe_key(token) + ".json"))
            hit = True
        except OSError:
            pass
    return hit


def amend(token, extra):
    """Update an open debt's fields (a SettingsTransaction's plan grows with every value it forces). -> True when found."""
    for where in (_p("debts"), _p("debts", "filed")):
        f = os.path.join(where, safe_key(token or "") + ".json")
        d = _read_json(f) if token else None
        if isinstance(d, dict):
            d.update(extra or {})
            try:
                _write_json(f, d)
                return True
            except OSError as e:
                sys.stderr.write("wrapup: could not amend debt %s: %s\n" % (token, e))
    return False


def _held(row):
    """A filed debt row whose debt stays on the register (debts/filed/) until something pays it: the door's keyed
    debts, and any debt with a restore plan (wrapup.restore replays it). The rest stand until resolved."""
    return bool(row.get("token") and (row.get("keyed") or row.get("plan")))


def _debt_game(debt):
    return debt.get("game", "a")               # legacy debts belong to ArchBig


def debts_keyed(key, game=None):
    """Open debts carrying this `key` on the selected game (default: current game), whoever owes them."""
    game = game if game is not None else game_instance.current()
    out = []
    for f in sorted(glob.glob(_p("debts", "*.json")) + glob.glob(_p("debts", "filed", "*.json"))):
        d = _read_json(f)
        if isinstance(d, dict) and d.get("key") == key and _debt_game(d) == game:
            out.append(d)
    return out


def debts_of(owner):
    out = []
    for f in sorted(glob.glob(_p("debts", "*.json"))):
        d = _read_json(f)
        if isinstance(d, dict) and d.get("owner") == owner:
            out.append(d)
    return out


# ---------------------------------------------------------------- whose clone is it (OPS_WRAPUP_SKIP_CLONES_OF_LIVE_
# FLEET_RUN): a clone's dot-sibling lock, the one live-owner fact a cwd scan cannot see

def clone_lock_path(clone):
    """-> the lock file beside this clone: <dir>/.<name>.lock. = designer_cleanse.mod_lock, which locks
    `<pool>/clones/.cleanse-<Mod>.lock` beside the clone `<pool>/clones/cleanse-<Mod>` (selftest L10 reads that path
    out of designer_cleanse and compares). A clone with no such file is simply not owned this way (state "none")."""
    d, name = os.path.split(os.path.normpath(os.path.abspath(clone)))
    return os.path.join(d, "." + name + ".lock")


def lock_holder(text, dev, ino):
    """-> the pid holding a lock on this (dev, ino) in /proc/locks `text`, -1 when the kernel names no pid for it, or
    None when nothing in the text does. MEASURED on linux 6.x (docker python:3.12-slim, 2026-11-17):

        10: FLOCK  ADVISORY  WRITE 1 00:2a:2637126 0 EOF         <- the holder, pid 1
        10: -> FLOCK  ADVISORY  WRITE 7 00:2a:2637126 0 EOF      <- a process BLOCKED waiting, not a holder
        3: OFDLCK ADVISORY  WRITE -1 00:2a:2637189 0 EOF         <- an open file description: pid -1

    Field 5 is the file as MAJ:MIN:INO, major and minor in %02x. The line disappears the moment its holder exits or
    dies, so a fleet that has ended frees its clone with no cleanup of any kind. FLOCK, POSIX and OFDLCK all count:
    each is a live owner. A `-> ` waiter never does: it would clear a clone whose only claimant is still queueing for
    it, and whose debris nobody is working on. It is tested by name (L9)."""
    want = "%02x:%02x:%d" % (os.major(dev), os.minor(dev), ino)
    for line in text.splitlines():
        f = line.split()
        if len(f) < 6 or f[1] == "->":           # a blocked waiter: its fields shift, and it holds nothing
            continue
        if f[5] != want:
            continue
        try:
            return int(f[4])
        except ValueError:
            return -1                            # a holder whose pid field we cannot read is still a holder
    return None


def clone_owner_state(world, clone):
    """-> (state, why) with "could not look" as its own answer: "live" | "free" | "none" | "unmeasured". A raise from
    clone_owner becomes "unmeasured", never "free": a row is never cleared on ignorance."""
    try:
        state, why = world.clone_owner(clone)
    except Exception as e:  # noqa: BLE001
        return "unmeasured", "unmeasured: could not read who owns %s (%s: %s)" % (clone, type(e).__name__, e)
    return state, why


# ---------------------------------------------------------------- the real world, behind one seam (tests replace it)

class World(object):
    def git(self, clone, *args):
        """-> (rc, stdout); rc None when git could not be run."""
        try:
            r = subprocess.run(["git", "-C", clone] + list(args), capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                               stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout
        except (OSError, subprocess.SubprocessError):
            return None, ""

    def game_a_hold(self):
        """-> game a's live holder {holder, clone, purpose, ...} from its driver lock (model.game_a_lock_record), or
        None. A lock that could not be looked at raises: the census files it, never reads it as free."""
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import model
        return model.game_a_lock_record()

    def release_bridge(self, clone, holder):
        cli = os.path.join(clone, "src", "RimMandrake", "rimflow", "cli.py")
        if not os.path.isfile(cli):
            return False, "no rimflow in %s" % clone
        env = dict(os.environ, RIMFLOW_BRIDGE_SEAT=holder)
        try:
            r = subprocess.run([sys.executable, cli, "bridge", "release"], cwd=clone, env=env, capture_output=True,
                               text=True, timeout=120, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError) as e:
            return False, "%s: %s" % (type(e).__name__, e)
        return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()

    def doing_claims(self, seat, since, session=None):
        """-> [(item, ts)] this session's (else `seat`'s) claims/starts at or after `since`, still doing; raises when
        unreadable. See claims_of."""
        if getattr(self, "_ledger", None) is None:   # once per World: standing() asks once a row (3 s each, 2026-11-22)
            sys.path.insert(0, HERE)
            import model  # noqa: E402  (lazy: the unit path must not pay for the ledger)
            evs = model.read()
            w = model.replay(evs)
            self._ledger = (evs, {i: getattr(it, "state", None) for i, it in w.items.items()})
        evs, states = self._ledger
        return claims_of(evs, states, seat, since, session)

    def exists(self, path):
        return os.path.isdir(path)

    def clone_in_use(self, clone):
        """Is a live process working in this clone (its cwd inside it)? A later run of the same item reuses the
        clone, and its work in flight is not debris. Raises when /proc cannot be read (never clear on ignorance)."""
        root = os.path.realpath(clone)
        if not os.path.isdir("/proc/self"):
            raise OSError("no /proc")
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                cwd = os.readlink("/proc/%s/cwd" % pid)
            except OSError:
                continue                        # another user's process, or gone
            if cwd == root or cwd.startswith(root + os.sep):
                return True
        return False

    def clone_owner(self, clone):
        """-> (state, why) on the clone's own lock (clone_lock_path): "live" a process holds it, "free" the lock file
        is there and nobody holds it, "none" there is no such lock file. Raises when /proc/locks cannot be read:
        "could not look" is never "nobody holds it" (clone_owner_state turns a raise into "unmeasured").

        OPS_WRAPUP_SKIP_CLONES_OF_LIVE_FLEET_RUN: clone_in_use asks whether a process has its CWD in the clone, and a
        designer_cleanse fleet does not. Its unit runs with WorkingDirectory=ROOT, it hands cwd=clone to an author or
        reviewer only inside a phase, and its blind sort runs in a mkdtemp; between phases the run owns the clone with
        nothing standing in it. The lock IS the live-owner fact, and the kernel drops it when its holder exits or dies.

        The window is one MOD's run (designer_cleanse.one holds mod_lock around it), NOT the fleet's whole life, on
        purpose: a fleet lives hours over 23 mods, and a clone whose own mod has finished with a stray file in it is
        real debris nobody is coming back to (Effects.release keeps such a clone exactly because `changed()` is not
        empty). The incident's own rows are of that second kind [measured: filed 09:39Z, read 09:51Z, while Greentide's
        phases ran 09:03:50Z-09:23:00Z], so they still stand here. Widening to the fleet would hide them for 8 h."""
        lk = clone_lock_path(clone)
        try:
            st = os.stat(lk)
        except FileNotFoundError:
            return "none", "no lock file %s beside the clone" % lk
        except OSError as e:
            raise OSError("cannot stat %s: %s" % (lk, e))   # a path we cannot read is not a free one
        if not os.path.exists("/proc/locks"):
            raise OSError("no /proc/locks")
        with open("/proc/locks", encoding="utf-8", errors="replace") as f:
            pid = lock_holder(f.read(), st.st_dev, st.st_ino)
        if pid is None:
            return "free", "%s is there and no live process holds it" % lk
        if pid < 0:
            return "live", "an open file description holds %s (the kernel reports no pid for it)" % lk
        return "live", "pid %d holds %s: its run, review or fleet is live" % (pid, lk)

    def seat_window_live(self, clone, not_session):
        """Does a live Claude window other than `not_session` work in this clone? Reads the windows' own records
        (<CLAUDE_CONFIG_DIR or ~/.claude>/sessions/<pid>.json: pid, sessionId, cwd, procStart) and counts one only
        while its pid runs with the same start time (a reused pid is not it). Raises when the folder or /proc cannot
        be read: "could not look" is never "no window"."""
        home = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
        folder = os.path.join(home, "sessions")
        names = os.listdir(folder)              # raises when absent: could not look
        if not os.path.isdir("/proc/self"):
            raise OSError("no /proc")
        root = os.path.realpath(clone)
        for name in names:
            if not name.endswith(".json"):
                continue
            s = _read_json(os.path.join(folder, name))
            if not isinstance(s, dict) or s.get("sessionId") == not_session:
                continue
            cwd = os.path.realpath(str(s.get("cwd") or "/nonexistent"))
            if cwd != root and not cwd.startswith(root + os.sep):
                continue
            try:
                with open("/proc/%d/stat" % int(s.get("pid")), encoding="utf-8") as f:
                    ticks = f.read().rsplit(")", 1)[1].split()[19]
            except (OSError, TypeError, ValueError, IndexError):
                continue                        # not running (or not ours to read)
            if str(s.get("procStart") or "") == ticks:
                return True
        return False

    def owner_alive(self, debt):
        """RIMMANDRAKE_HOLD_WRAPUP_RESTORE_OFF_A_LIVE_OWNERS_DEBT: is the process that owes this debt still running?
        Only a `pid:N` owner is read (a unit or session owner -> None, unread). True when that process runs and was
        started before the debt was written; False when it does not run, or a later process took its pid. Read on the
        OS that wrote the debt: python.exe owes with a Windows pid and replays under python.exe, WSL with a Linux one.
        -> True | False | None"""
        own = str(debt.get("owner") or "")
        if not own.startswith("pid:"):
            return None
        try:
            pid = int(own[4:])
            at = _parse_iso(debt.get("at"))
        except (TypeError, ValueError):
            return None
        started = _process_started(pid)
        if started is None:
            return None
        if started is False:
            return False
        return bool(at is None or started <= at + 1.0)

    def game_relaunched(self, game="a"):
        """-> epoch seconds the previous process of this game last wrote its log (or the current 1.7 process started),
        or None when unmeasured. RM_WRAPUP_PREV_LOG overrides the local first game's file ('' = unmeasured)."""
        try:
            if game == "a":
                p = os.environ.get("RM_WRAPUP_PREV_LOG")
                if p is not None:
                    return _file_mtime(p) if p else None
                # A named game's shell may have replaced RM_GAME_LOGDIR with its instance directory.
                logdir = os.environ.get("RM_GAME_A_LOGDIR", "").strip()
                if not logdir:
                    shell_logdir = os.environ.get("RM_GAME_LOGDIR", "").strip()
                    if shell_logdir and (game_instance.current() == "a" or not game_instance._under_root(shell_logdir)):
                        logdir = shell_logdir
                prev_default = PREV_LOG_WIN if os.name == "nt" else PREV_LOG_WSL
                base = game_instance._native(logdir) if logdir else os.path.dirname(prev_default)
                prev_16 = os.path.join(base, "Player-prev.log") if logdir else prev_default
                sub = "Logs.a" if os.path.isdir(os.path.join(base, "Logs.a")) else "Logs"
                times = [_file_mtime(prev_16),
                         _file_mtime(os.path.join(base, sub, "Player-prev.log")),
                         _waylith_started(os.path.join(base, sub, "Player.log"))]
            else:
                g = game_instance.check_name(game)
                d = game_instance.data_dir(g)
                times = [_file_mtime(game_instance.log_path(g) + ".prev"),
                         _file_mtime(os.path.join(d, "Logs", "Player-prev.log")),
                         _waylith_started(os.path.join(d, "Logs", "Player.log"))]
            times = [t for t in times if t is not None]
            return max(times) if times else None
        except (OSError, game_instance.InstanceError):
            return None

    def game_claimed(self, game="a"):
        """-> (epoch_s_or_None, generation_or_None) for the latest driver-lock claim of `game`, or (None, None) when
        absent or unreadable. Reads DRIVER_LOCK.json (`acquired`, `generation`) when held; when released (lock file
        absent), reads DRIVER_LOCK.json.gen (its positive integer generation and mtime, written only by
        driver_lock._create on each new claim). An unreadable lock returns (None, None): never clear on ignorance."""
        try:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import driver_lock
            import game_lock
            g = game_lock.check_game(game)
            if _is_selftest():
                env_lock = os.environ.get("RIMFLOW_DRIVER_LOCK")
                has_env_lock = env_lock is not None and g == game_lock.current_game()
                if g == "a" and not has_env_lock:
                    return None, None
                if g != "a" and not has_env_lock and not os.environ.get("RM_INSTANCES_ROOT"):
                    return None, None
            path = game_lock.lock_path(g)
        except Exception:  # noqa: BLE001
            return None, None
        if not path:
            return None, None
        cur, problem = driver_lock._read(path)
        if problem:
            return None, None
        if cur is not None:
            try:
                at = _parse_iso(cur.get("acquired"))
            except (TypeError, ValueError):
                at = None
            gen = cur.get("generation")
            gen = int(gen) if isinstance(gen, int) and not isinstance(gen, bool) and gen > 0 else None
            return at, gen
        gp = driver_lock._gen_path(path)
        try:
            with open(gp, "rb") as fh:
                st = os.fstat(fh.fileno())
                raw = fh.read(64).decode("ascii", "replace").strip()
            gen = int(raw)
            if gen <= 0:
                return None, None
            return st.st_mtime, gen
        except (OSError, ValueError):
            return None, None


_WAYLITH_STARTED_RE = re.compile(
    r"^Started:\s*(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:\.\d+)?\s*(?:Z|([+-])(\d{2}):?(\d{2}))\b"
)


def _file_mtime(path):
    """Regular file mtime via open+fstat (a directory raises IsADirectoryError -> None)."""
    try:
        with open(path, "rb") as fh:
            return os.fstat(fh.fileno()).st_mtime
    except OSError:
        return None


def _waylith_started(path):
    """Read RimWorld 1.7 (Waylith) `Started: YYYY-MM-DD HH:MM:SS.fff ±HH:MM` from Player.log -> UTC epoch or None."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(512).decode("utf-8", "replace")
    except OSError:
        return None
    import calendar
    for line in head.splitlines()[:8]:
        m = _WAYLITH_STARTED_RE.match(line.strip())
        if not m:
            continue
        ymd, hms, sign, oh, om = m.groups()
        try:
            t = float(calendar.timegm(time.strptime("%sT%s" % (ymd, hms), "%Y-%m-%dT%H:%M:%S")))
        except ValueError:
            return None
        if sign:
            off = int(oh) * 3600 + int(om) * 60
            t += -off if sign == "+" else off
        return t
    return None


def own_event(e, seat, session=None):
    """Is this claim/start the ending session's own? (WRAPUP_CLAIMS_FIX_ROBOT_BLAMED_ON_WINDOW) A `session`-stamped
    event (cli._stamp_session) is its writer's alone: it is ours only when it names this session. An unstamped one (a
    line from before the stamp, a Relentless process, a role run) is never another Claude window's by its stamp, so it
    falls back to the legacy rule: our seat, not a role run, not the Relentless supervisor's start."""
    if session and e.get("session"):
        return e["session"] == session
    return (e.get("seat") == seat and not e.get("role_unit")
            and (e.get("why") or "") != TICK_START_WHY)


def claims_of(evs, states, seat, since, session=None):
    """-> [(item, ts)] this session's own claims/starts (own_event) at or after `since`, still doing, whose LATEST
    claim/start is also its own: an item the supervisor (or another window) took after us is carried by its taker,
    and one we parked with `rimflow wait` after it is a deliberate park, not debris."""
    out, last, parked = {}, {}, set()
    for e in evs:
        if e.get("event") == "wait" and e.get("id"):
            parked.add(e["id"])
        if e.get("event") not in ("claim", "start") or not e.get("id"):
            continue
        parked.discard(e["id"])
        last[e["id"]] = e
        if not own_event(e, seat, session):
            continue
        ts = e.get("ts") or ""
        if ts >= _iso(since):
            out[e["id"]] = ts
    return sorted((i, t) for i, t in out.items()
                  if states.get(i) == "doing" and own_event(last[i], seat, session) and i not in parked)


# ---------------------------------------------------------------- the census

def seat_clones(env=None):
    env = os.environ if env is None else env
    raw = env.get("RM_WRAPUP_SEAT_CLONES") or SEAT_CLONES_DEFAULT     # '' = unset (scrub_handoff_env)
    return [os.path.realpath(x) for x in raw.split(os.pathsep) if x]


def is_seat_clone(clone, env=None):
    return bool(clone) and os.path.realpath(clone) in seat_clones(env)


def check_clone(world, clone, carried):
    """One row for a clone: dirty / untracked / unpushed work, or ok. A seat clone is always carried."""
    if is_seat_clone(clone):
        return {"kind": "clone", "what": clone, "act": "carried",
                "why": "the shared seat clone: its state is the seat's work in flight, not this agent's debris"}
    import role_clones
    if role_clones.is_role_clone(clone):
        return {"kind": "clone", "what": clone, "act": "carried",
                "why": "a role's own long-lived clone: role_clones.py land publishes what it can at the unit's end, and "
                       "ops_watch's disk.seat_dirt alarms on the rest after an hour"}
    if not world.exists(clone):
        return {"kind": "clone", "what": clone, "act": "ok", "why": "gone"}
    rc, top = world.git(clone, "rev-parse", "--show-toplevel")
    if rc != 0:
        return {"kind": "clone", "what": clone, "act": "ok", "why": "not a git clone"}
    rc1, dirty = world.git(clone, "status", "--porcelain", "--untracked-files=normal")
    rc2, ahead = world.git(clone, "rev-list", "--count", "@{upstream}..HEAD")
    if rc2 != 0:
        rc2, ahead = world.git(clone, "rev-list", "--count", "origin/main..HEAD")
    if rc1 != 0:        # doubt files: a clone we cannot read may hold anything
        return {"kind": "clone", "what": clone, "act": "carried" if carried else "filed", "why": "git status failed"}
    # an untracked conversations/ export is regenerable from the transcript on disk (relentless POOL_NOISE): not debris
    # likewise a direct-child queue/<name>.md: a rimflow projection regenerated on every call (a nested path stays work)
    lines = [ln for ln in dirty.splitlines() if ln.strip() and not ln.startswith("?? conversations/")
             and not re.fullmatch(r"\?\? infrastructure/state/queue/[^/]+\.md", ln.rstrip())]
    n_ahead = int((ahead or "0").strip() or 0) if rc2 == 0 else None
    if not lines and n_ahead == 0:
        return {"kind": "clone", "what": clone, "act": "ok", "why": "clean and pushed"}
    why = "%d uncommitted/untracked path(s)%s, %s unpushed commit(s)" % (
        len(lines), (" e.g. " + ", ".join(ln[3:] for ln in lines[:3])) if lines else "",
        "an unmeasured number of" if n_ahead is None else n_ahead)
    return {"kind": "clone", "what": clone, "act": "carried" if carried else "filed", "why": why}


def check_bridge(world, ctx):
    sh = world.game_a_hold()
    if not sh:
        return {"kind": "bridge", "what": "ArchBig's lock", "act": "ok", "why": "free"}
    holder, clone = sh.get("holder"), sh.get("clone")
    if holder == "OWNER" or holder != ctx["holder"] or clone not in ctx["clones"]:
        return {"kind": "bridge", "what": "ArchBig's lock", "act": "ok",
                "why": "held by %s from %s: not this agent's" % (holder, clone)}
    what = "%s hold from %s (for: %s)" % (holder, clone, sh.get("purpose") or "?")
    if ctx["kind"] == "subagent" or ctx.get("report_only"):
        return {"kind": "bridge", "what": what, "act": "filed",
                "why": "the agent ended with the hold while its window goes on (a helper, or /clear): not released"}
    ok, out = world.release_bridge(clone, holder)
    return {"kind": "bridge", "what": what, "act": "cleaned" if ok else "filed",
            "why": ("released at the agent's end: " if ok else "release failed: ") + out}


def census(world, ctx):
    rows = []
    try:
        rows.append(check_bridge(world, ctx))
    except Exception as e:  # noqa: BLE001  one check's failure is a row, never the wrap-up's end
        rows.append({"kind": "bridge", "what": "ArchBig's lock", "act": "filed",     # doubt files
                     "why": "the bridge check failed: %s: %s" % (type(e).__name__, e)})
    for d in debts_of(ctx["owner"]):
        row = {"kind": "debt", "what": "%s: %s" % (d.get("kind"), d.get("what")), "act": "filed",
               "why": "still owed at the agent's end; undo: %s" % (d.get("undo") or "none recorded"),
               "token": d.get("token"), "keyed": bool(d.get("key")), "plan": bool(d.get("plan")),
               "at": d.get("at"), "game": _debt_game(d), "debt_kind": d.get("kind")}
        if d.get("lock_gen") is not None:
            row["lock_gen"] = d["lock_gen"]
        rows.append(row)
    for c in ctx["clones"]:
        rows.append(check_clone(world, c, ctx.get("carried", False)))
    if ctx["kind"] == "session" and ctx.get("seat"):
        if ctx.get("since") is None:
            rows.append({"kind": "claims", "what": ctx["seat"], "act": "unmeasured", "why": "session start unknown"})
        else:
            try:
                for item, ts in world.doing_claims(ctx["seat"], ctx["since"], ctx.get("key")):
                    rows.append({"kind": "claims", "what": item, "act": "filed",
                                 "why": "claimed/started %s by %s in this session, still doing" % (ts, ctx["seat"])})
            except Exception as e:  # noqa: BLE001
                rows.append({"kind": "claims", "what": ctx["seat"], "act": "unmeasured",
                             "why": "ledger: %s: %s" % (type(e).__name__, e)})
    if ctx["kind"] == "unit":
        rows.append({"kind": "tmp", "what": ctx["key"], "act": "covered",
                     "why": "run_tmp.sweep removes the run's TMPDIR once the unit is gone"})
    return rows


def run(world, ctx):
    """Census, clean, file. -> the runs.jsonl row. Never raises."""
    t = _now()
    try:
        rows = census(world, ctx)
        err = None
    except Exception as e:  # noqa: BLE001
        rows, err = [{"kind": "wrapup", "what": ctx.get("key"), "act": "filed",
                      "why": "the wrap-up itself failed: %s: %s" % (type(e).__name__, e)}], True
    filed = [r for r in rows if r["act"] in STANDING]
    rec = {"at": _iso(t), "kind": ctx["kind"], "key": ctx["key"], "seat": ctx.get("seat"), "owner": ctx["owner"],
           "clones": ctx["clones"], "rows": rows, "filed": len(filed)}
    try:
        if filed:
            _write_json(_p("open", safe_key("%s-%s" % (ctx["kind"], ctx["key"])) + ".json"),
                        dict(rec, ctx={k: v for k, v in ctx.items() if k != "clones"}))
            for r in filed:                     # a filed debt moves off the register: the open file now holds it
                if _held(r):
                    # the bridge door's debt stays findable by key (debts/filed/), so a later write back to the
                    # original pays it and the row stops standing; a restore must never owe the reverse change
                    n = safe_key(r["token"]) + ".json"
                    os.makedirs(_p("debts", "filed"), exist_ok=True)
                    try:
                        os.replace(_p("debts", n), _p("debts", "filed", n))
                    except OSError:
                        pass
                elif r.get("token"):
                    paid(r["token"])
        _append(_p("runs.jsonl"), rec if not err else dict(rec, error=True))
    except OSError as e:
        sys.stderr.write("wrapup: could not write the record: %s\n" % e)
    return rec


# ---------------------------------------------------------------- re-measure what is filed (ops_watch, sweep)

def _is_scene_debt(debt):
    """Is this registered debt or filed debt row of kind `scene`?"""
    if not isinstance(debt, dict):
        return False
    if debt.get("kind") == "scene":
        return True
    if debt.get("kind") == "debt":
        if debt.get("debt_kind"):
            return debt.get("debt_kind") == "scene"
        return str(debt.get("what") or "").startswith("scene: ")
    return False


def scene_superseded(world, debt, fallback_at=None):
    """RIMMANDRAKE_PAY_SCENE_DEBT_WHEN_ITS_GAME_RELOADS: -> reason string when a `scene` debt (a staged review map)
    is superseded by a later driver-lock claim of its game, else None. Non-scene debts (setting, other) always return
    None: forced settings survive a save reload until the game restarts (void_debt) or wrapup.restore puts them back."""
    if not _is_scene_debt(debt):
        return None
    at = debt.get("at") or fallback_at
    g = _debt_game(debt)
    try:
        claimed_at, cur_gen = world.game_claimed(g)
    except Exception:  # noqa: BLE001  unmeasured: the debt stands
        return None
    if claimed_at is None and cur_gen is None:
        return None
    debt_gen = debt.get("lock_gen")
    if (isinstance(debt_gen, int) and not isinstance(debt_gen, bool) and debt_gen > 0
            and isinstance(cur_gen, int) and not isinstance(cur_gen, bool) and cur_gen > 0):
        if cur_gen > debt_gen:
            when = " at %s" % _iso(claimed_at) if claimed_at is not None else ""
            return "later claim of game %s (gen %d > %d%s)" % (g, cur_gen, debt_gen, when)
        if cur_gen == debt_gen:
            return None                         # same claim that owed the scene: never clear on clock skew
    if claimed_at is None or not at:
        return None
    if str(at) < _iso(claimed_at - VOID_MARGIN_S):
        return "later claim of game %s at %s" % (g, _iso(claimed_at))
    return None


def void_debt(world, debt, fallback_at=None):
    """-> the relaunch time (ISO) when the debt died with its game's exited process, else None."""
    at = debt.get("at") or fallback_at
    try:
        t = world.game_relaunched(_debt_game(debt))
    except Exception:  # noqa: BLE001  unmeasured: the debt stands
        return None
    if t is None or not at:
        return None
    rel = _iso(t)
    return rel if str(at) < _iso(t - VOID_MARGIN_S) else None


def row_standing(world, row, rec):
    """Is this filed row's debris still there?"""
    k = row.get("kind")
    if k == "debt" and (void_debt(world, row, rec.get("at")) or scene_superseded(world, row, rec.get("at"))):
        return False                            # owed to an exited game process or a superseded staged scene
    if k == "clone":
        if check_clone(world, row["what"], False)["act"] not in ("filed", "unmeasured"):
            return False
        if clone_owner_state(world, row["what"])[0] == "live":
            return False        # a live fleet owns it and will write there again: in flight, not debris
        try:
            return not world.clone_in_use(row["what"])  # a later run working in it: in flight, not debris
        except Exception:  # noqa: BLE001  unreadable: still standing
            return True
    if k == "bridge":
        try:
            sh = world.game_a_hold()
        except Exception:  # noqa: BLE001  unreadable: still standing (never clear on ignorance)
            return True
        ctx = rec.get("ctx") or {}
        return bool(sh) and sh.get("holder") == ctx.get("holder") and sh.get("clone") in (rec.get("clones") or [])
    if k == "claims":
        try:
            if not _claim_still_ours(world, row, rec):
                return False
        except Exception:  # noqa: BLE001  unreadable: still standing (never clear on ignorance)
            return True
        return not claim_carried_by_seat(world, rec)
    if k == "debt" and _held(row):             # a door or planned debt: until a write puts it back (paid(), restore)
        return os.path.exists(_p("debts", "filed", safe_key(row.get("token")) + ".json"))
    return True                                 # other debts, wrapup error: until someone resolves it


def aged_debts(now=None, world=None):
    """Debts on the register older than DEBT_AGE_S, whatever their owner: a python.exe harness whose owner key no
    wrap-up matches (its environment did not cross), or an agent whose wrap-up never ran. A debt owed to a game
    process that has since exited is not one (void_debt; sweep pays it). -> [debt]"""
    now = _now() if now is None else now
    cut = _iso(now - DEBT_AGE_S)
    out = []
    for f in sorted(glob.glob(_p("debts", "*.json"))):
        d = _read_json(f)
        if not isinstance(d, dict):
            d = None                            # unreadable or not an object: stands as unreadable
        if d is not None and world is not None and (void_debt(world, d) or scene_superseded(world, d)):
            continue
        if d is None or str(d.get("at") or "") < cut:
            out.append(d or {"token": os.path.basename(f)[:-5], "what": "unreadable debt file"})
    return out


def pay_void_debts(world):
    """Move every registered debt owed to an exited game process, or scene debt superseded by a later claim of its
    game, to resolved/ (the record) and off the register. -> how many."""
    n = 0
    for f in sorted(glob.glob(_p("debts", "*.json")) + glob.glob(_p("debts", "filed", "*.json"))):
        d = _read_json(f)
        if not isinstance(d, dict):
            continue
        rel = void_debt(world, d)
        if rel:
            log = "Player-prev.log" if _debt_game(d) == "a" else "Player.log.prev"
            why = "void: owed at %s to a game process that exited by %s (%s)" % (d.get("at"), rel, log)
        else:
            why_scene = scene_superseded(world, d)
            if not why_scene:
                continue
            why = "paid: scene debt owed at %s superseded by %s" % (d.get("at"), why_scene)
        d["resolved"] = {"at": _iso(_now()), "why": why}
        _write_json(_p("resolved", "debt-" + os.path.basename(f)), d)
        try:
            os.remove(f)
            n += 1
        except OSError:
            pass
    return n


def _claim_still_ours(world, row, rec):
    """Is the filed claim's item still doing and last taken by the record's session (or seat)? Raises when unread."""
    sess = rec.get("key") if rec.get("kind") == "session" else None
    return any(i == row["what"] for i, _ in world.doing_claims(rec.get("seat"), 0, sess))


def claim_carried_by_seat(world, rec):
    """OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB: a seat window's claims belong to its seat, like the seat clone's dirt
    (check_clone). When a session that ran in a seat clone ends (a seat restart, /clear) and another live Claude window
    works in that seat clone, that window carries the seat's claims: in flight, not debris. A window that ended for
    good leaves no live window there, and its claims stand. An unread window reading is not carried."""
    if rec.get("kind") != "session":
        return False
    for clone in rec.get("clones") or []:
        if not is_seat_clone(clone):
            continue
        try:
            if world.seat_window_live(os.path.realpath(clone), rec.get("key")):
                return True
        except Exception:  # noqa: BLE001  could not look: not carried (never clear on ignorance)
            return False
    return False


def row_in_flight(world, row, rec=None):
    """A filed clone row whose dirt is still there while a live run owns the clone (its lock, or a process with its cwd
    inside): not standing, and NOT cleared either. RIMMANDRAKE_KEEP_IN_FLIGHT_DEBRIS_OPEN_SWEEP_BURIED_IT:
    sweep read such a record as "every filed row cleared" and resolved it, so the dirt the run left behind never
    stood again. An unreadable reading is not in flight (row_standing already keeps that row standing).
    A filed claims row that the seat's live next window carries (claim_carried_by_seat) is in flight the same way."""
    if row.get("kind") == "claims" and row.get("act") in STANDING and rec is not None:
        try:
            return _claim_still_ours(world, row, rec) and claim_carried_by_seat(world, rec)
        except Exception:  # noqa: BLE001
            return False
    if row.get("kind") != "clone" or row.get("act") not in STANDING:
        return False
    if check_clone(world, row["what"], False)["act"] not in ("filed", "unmeasured"):
        return False
    if clone_owner_state(world, row["what"])[0] == "live":
        return True
    try:
        return bool(world.clone_in_use(row["what"]))
    except Exception:  # noqa: BLE001
        return False


def standing(world=None, now=None):
    """-> [(path, rec, [standing rows])] for every open file, plus one pseudo-file for the aged debts."""
    world = world or World()
    out = []
    old = aged_debts(now, world)
    if old:
        out.append((_p("debts", "aged.json"), {}, [{"kind": "debt", "what": "%s: %s" % (d.get("kind"), d.get("what")),
                                                    "act": "filed", "why": "owed over %d h by %s; undo: %s" % (
                                                        DEBT_AGE_S // 3600, d.get("owner"), d.get("undo") or "none"),
                                                    "token": d.get("token")} for d in old]))
    for f in sorted(glob.glob(_p("open", "*.json"))):
        rec = _read_json(f)
        if not rec:
            out.append((f, {}, [{"kind": "wrapup", "what": f, "act": "filed", "why": "unreadable open file"}]))
            continue
        rows = [r for r in rec.get("rows", []) if r.get("act") in STANDING and row_standing(world, r, rec)]
        out.append((f, rec, rows))
    return out


def sweep(world=None):
    """Move every open file whose rows have all cleared to resolved/, and pay every debt owed to an exited game
    process. -> (cleared, still open)."""
    world = world or World()
    cleared, left = 0, 0
    for f, rec, rows in standing(world):
        if not rec:                             # the aged debts: cleared only by paid() or `wrapup.py paid`
            left += bool(rows)
            continue
        if rows or any(row_in_flight(world, r, rec) for r in rec.get("rows", [])):
            left += 1                           # standing, or in flight: a run that ends dirty must stand again
            continue
        _resolve(f, "every filed row cleared on re-measure")
        cleared += 1
    cleared += pay_void_debts(world)
    return cleared, left


def _resolve(path, why):
    rec = _read_json(path) or {}
    rec["resolved"] = {"at": _iso(_now()), "why": why}
    _write_json(_p("resolved", os.path.basename(path)), rec)
    for r in rec.get("rows") or []:             # a resolved door debt leaves debts/filed/: the door forgets the key
        if _held(r):
            paid(r["token"])
    os.remove(path)


# ---------------------------------------------------------------- restore: replay what is owed, at a bridge hold

def _parse_iso(t):
    """ISO 'YYYY-MM-DDTHH:MM:SSZ' -> epoch seconds, or None."""
    if not t:
        return None
    import calendar
    return float(calendar.timegm(time.strptime(str(t)[:19], "%Y-%m-%dT%H:%M:%S")))


def _process_started(pid):
    """-> epoch seconds process `pid` started, False when no such process runs, None when unreadable."""
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            h = k.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False if ctypes.get_last_error() == 87 else None   # 87: no such process
            try:
                code = wintypes.DWORD()
                if not k.GetExitCodeProcess(h, ctypes.byref(code)):
                    return None
                if code.value != 259:                        # STILL_ACTIVE
                    return False
                c, e, kk, u = (wintypes.FILETIME() for _ in range(4))
                if not k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kk), ctypes.byref(u)):
                    return None
                ft = (c.dwHighDateTime << 32) | c.dwLowDateTime
                return ft / 1e7 - 11644473600.0
            finally:
                k.CloseHandle(h)
        except Exception:  # noqa: BLE001
            return None
    try:
        with open("/proc/%d/stat" % pid) as f:
            ticks = int(f.read().rsplit(")", 1)[1].split()[19])
        with open("/proc/stat") as f:
            btime = next(int(x.split()[1]) for x in f if x.startswith("btime"))
        return btime + ticks / float(os.sysconf("SC_CLK_TCK"))
    except FileNotFoundError:
        return False
    except Exception:  # noqa: BLE001
        return None


def _door():
    import wrapup_debt
    return wrapup_debt


def restore(call, world=None):
    """WRAPUP_SETTINGS_DEBT_RESTORE_TIDY_ELF: put back every setting the register still owes to the RUNNING game, then
    sweep. Run with the bridge held, before a seat releases its own hold (`rimflow bridge release`, through
    restore_at_release; the retired Relentless tick ran it from relentless_live.run), so the
    debts that outlived their owners (a killed proof, a script that calmed the site and never restored it) are paid by
    construction instead of waiting for a relaunch or a hand. `call(tool, params) -> reply dict`.
    Newest debt first: two transactions stacked on one field restore the oldest one's pre-run value last.
    A void debt (owed to an exited game) is never replayed: sweep pays it. A debt with no plan is left, named.
    -> {"restored": [token], "failed": [(token, why)], "left": [(token, why)], "void": n, "swept": [cleared, open]}"""
    world = world or World()
    game = game_instance.current()
    D = _door()
    out = {"restored": [], "failed": [], "left": [], "void": 0}
    debts = []
    for f in glob.glob(_p("debts", "*.json")) + glob.glob(_p("debts", "filed", "*.json")):
        d = _read_json(f)
        if isinstance(d, dict) and d.get("kind") == "setting" and d.get("token") and _debt_game(d) == game:
            debts.append(d)
    # exact plans first, newest first; then the plans that CHECK a forced value is gone (a legacy debt kept no
    # pre-value), so every exact write has run before a check is asked
    # the token's time is to the second: `ns` breaks a tie inside one second (two stacked transactions), else token
    debts.sort(key=lambda d: (d["token"][:15], d.get("ns") or 0, d["token"]), reverse=True)
    debts.sort(key=lambda d: any(st.get("not") for st in D.plan_of(d)))
    D.RESTORING[0] += 1                         # the door pays what these writes put back and owes nothing
    try:
        for d in debts:
            if void_debt(world, d):
                out["void"] += 1
                continue
            try:
                alive = world.owner_alive(d)
            except Exception:  # noqa: BLE001  unread: replayed as before
                alive = None
            if alive:
                # its owner is still running and restores it at its own teardown: a replay now forces the game back
                # under a live run (sc_garden 2026-11-23: converterRateMultiplier 4.1 -> 1 mid-window)
                out["left"].append((d["token"], "in flight: its owner %s is still running" % d.get("owner")))
                continue
            plan = D.plan_of(d)
            if not plan:
                out["left"].append((d["token"], "no restore plan: %s" % (d.get("undo") or "no undo")))
                continue
            why = None
            for st in plan:
                try:
                    why = D.step_ok(st, call(st["tool"], dict(st.get("params") or {})))
                except Exception as e:  # noqa: BLE001  one debt's failure never stops the rest
                    why = "%s raised %s: %s" % (st.get("tool"), type(e).__name__, str(e))
                if why:
                    break
            if why:
                out["failed"].append((d["token"], why))
            elif d.get("unplanned"):                # its values are back, but a cleanup no step undoes still owes
                out["left"].append((d["token"], "replayed, but no step undoes %s" % ", ".join(d["unplanned"])))
            else:
                paid(d["token"])
                out["restored"].append(d["token"])
    finally:
        D.RESTORING[0] -= 1
    out["swept"] = list(sweep(world))
    _append(_p("runs.jsonl"), {"at": _iso(_now()), "kind": "restore", "key": owner_key(),
                               "restored": out["restored"], "failed": out["failed"], "left": out["left"],
                               "void": out["void"], "swept": out["swept"]})
    return out


# under the 120 s the wrap-up's own World.release_bridge gives `rimflow bridge release`: wslpath (10) + this (90)
RESTORE_AT_RELEASE_S = 90
WINDOWS_DIRS = ("/mnt/c/WINDOWS/system32", "/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0")


def owed_plans(world=None, game=None):
    """-> tokens of this game's planned, non-void setting debts. Read on this side: no bridge."""
    world = world or World()
    game = game or game_instance.current()
    D = _door()
    out = []
    for f in glob.glob(_p("debts", "*.json")) + glob.glob(_p("debts", "filed", "*.json")):
        d = _read_json(f)
        if (isinstance(d, dict) and d.get("kind") == "setting" and d.get("token") and _debt_game(d) == game
                and D.plan_of(d) and not void_debt(world, d)):
            out.append(d["token"])
    return out


def restore_at_release(runner=subprocess.run, world=None, timeout=None, env=None, game=None):
    """RIMMANDRAKE_WIRE_WRAPUP_RESTORE_ORPHANED_BY_RETIRED_TICK: `rimflow bridge release` calls this while the releasing
    seat still holds the bridge, so a setting a run forced and still owes goes back at the end of every hold (the retired
    Relentless tick did it from relentless_live.run; nothing did after). Spawns `python.exe wrapup.py restore` (the one
    interpreter here that reaches the bridge) only when a planned debt is owed to the released game. `game` is the
    release's selected game, defaulting to the child environment's game. Never raises; never a verdict on the release.
    -> (exit, line): exit None = not run or timed out, the line says which."""
    env = dict(os.environ if env is None else env)
    if env.get("RM_UNDER_SELFTEST") and runner is subprocess.run:
        return None, "not run: under a selftest"
    if env.get("RIMFLOW_LEDGER") and not env.get("RM_WRAPUP_DIR"):
        # a release on a throwaway ledger: its hold is a fixture, but python.exe would replay the REAL register onto the
        # real game (RIMMANDRAKE_HOLD_WRAPUP_RESTORE_OFF_A_LIVE_OWNERS_DEBT: ./publish's selftest_conductor_acts.py did)
        return None, "not run: a throwaway ledger (RIMFLOW_LEDGER) never replays the real register"
    try:
        ambient_game = game_instance.check_name(env.get(game_instance.INSTANCE_ENV, "").strip() or "a")
        game = game_instance.check_name(game) if game is not None else ambient_game
        toks = owed_plans(world, game)
    except Exception as e:  # noqa: BLE001  unreadable register: say so, the release goes on
        return None, "UNMEASURED: the debt register could not be read: %s: %s" % (type(e).__name__, str(e))
    if not toks:
        return None, "not run: no planned setting debt is owed"
    if game != ambient_game:
        # The old game's endpoint and guard overrides must not follow an explicit release of another game.
        for k in ("GABP_SERVER_PORT", "GABP_TOKEN", "RIMBRIDGE_HOST", "RM_GAME_LOGDIR", "RM_GAME_USERDATA",
                  "RIMFLOW_DRIVER_LOCK", "RM_HOST_GUARD_GEN"):
            env.pop(k, None)
        if game == "a" and env.get("RM_GAME_A_LOGDIR"):
            env["RM_GAME_LOGDIR"] = env["RM_GAME_A_LOGDIR"]
    env[game_instance.INSTANCE_ENV] = game
    wslenv = [k for k in env.get("WSLENV", "").split(":") if k]
    names = {k.split("/", 1)[0] for k in wslenv}
    for entry in ("RM_GAME_INSTANCE", "RM_GAME_LOGDIR/p", "RM_INSTANCES_ROOT/p", "RM_DATA_ROOT/p", "RM_WRAPUP_DIR/p",
                  "RM_WRAPUP_PREV_LOG/p"):
        name = entry.split("/", 1)[0]
        if name in env and name not in names:
            wslenv.append(entry)
    env["WSLENV"] = ":".join(wslenv)
    script, timeout = os.path.join(HERE, "wrapup.py"), timeout or RESTORE_AT_RELEASE_S
    have = [d for d in (env.get("PATH") or "").split(os.pathsep) if d]
    env["PATH"] = os.pathsep.join(have + [d for d in WINDOWS_DIRS + tuple(sorted(glob.glob(
        "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps"))) if d not in have and os.path.isdir(d)])
    try:
        r = runner(["wslpath", "-w", script], capture_output=True, text=True, timeout=10)
        path = (r.stdout or "").strip() or script
        r = runner(["python.exe", path, "restore"], capture_output=True, text=True, timeout=timeout,
                   stdin=subprocess.DEVNULL, env=env)
    except subprocess.TimeoutExpired:
        return None, "timed out after %ds (%d debt(s) owed)" % (timeout, len(toks))
    except Exception as e:  # noqa: BLE001
        return None, "could not run: %s: %s" % (type(e).__name__, str(e))
    lines = [x for x in ((r.stdout or "") + "\n" + (r.stderr or "")).splitlines() if x.strip()]
    return r.returncode, (lines[0] if lines else "exit %d, no output" % r.returncode)


def _bridge_call():
    """A call(tool, params) through the one Python door (rimbridge_client.RimBridge; python.exe on this host)."""
    import rimbridge_client as RC
    host, port, token = RC.resolve_endpoint()
    if not token:
        raise RuntimeError("no bridge token found (env GABP_TOKEN or Player.log)")
    rb = RC.RimBridge(host, port, token, timeout=60)
    rb.connect()
    return rb


PROBE_FIELD = "logRaidInfo"     # a debug flag nothing in the game's outcome reads: a proof may flip it freely


class _OwnerEnded(object):
    """A world as it is, but for one debt whose owner reads as ended."""

    def __init__(self, world, token):
        self._world, self._token = world, token

    def __getattr__(self, name):
        return getattr(self._world, name)

    def owner_alive(self, debt):
        return False if debt.get("token") == self._token else self._world.owner_alive(debt)


def probe(call, world=None):
    """The live proof of restore: force PROBE_FIELD through the door, owe a planned debt for it (as a killed
    SettingsTransaction would leave), run restore(), and read the game back. -> (exit, line): 0 restored and paid,
    1 not, 2 unmeasured."""
    try:
        r = call("jawa/debug_settings", {"action": "list"})
        was = dict((x["name"], x["value"]) for x in r["fields"]).get(PROBE_FIELD)
    except Exception as e:  # noqa: BLE001
        return 2, "UNMEASURED: debug_settings list failed: %s: %s" % (type(e).__name__, str(e))
    if not isinstance(was, bool):
        return 2, "UNMEASURED: %s is not a readable bool debug field (%r)" % (PROBE_FIELD, was)
    D = _door()
    tok = owe("setting", "restore probe forced debug %s=%s" % (PROBE_FIELD, not was),
              "set it back (the probe)", extra={"plan": [D.step("jawa/debug_settings", action="set",
                                                                 field=PROBE_FIELD, value=was)]})
    if not tok:
        return 2, "UNMEASURED: the register could not be written"
    w = call("jawa/debug_settings", {"action": "set", "field": PROBE_FIELD, "value": not was})
    if D.step_ok(D.step("jawa/debug_settings", field=PROBE_FIELD, value=not was), w):
        paid(tok)
        return 2, "UNMEASURED: the probe could not force %s: %s" % (PROBE_FIELD, str(w))
    # the debt stands for one whose owner was killed; its real owner is this very process, and restore() leaves the debt of
    # a running owner alone (Steve2, 2026-11-24: the probe read FAIL on a restore that works)
    res = restore(call, _OwnerEnded(world or World(), tok))
    now = dict((x["name"], x["value"]) for x in call("jawa/debug_settings", {"action": "list"})["fields"]).get(
        PROBE_FIELD)
    left = os.path.exists(_p("debts", safe_key(tok) + ".json"))
    if tok in res["restored"] and now == was and not left:
        return 0, "restore wrote %s back to %s and paid its debt (%d restored, %d failed, %d left)" % (
            PROBE_FIELD, was, len(res["restored"]), len(res["failed"]), len(res["left"]))
    return 1, "restore did not put %s back: now %r, was %r, debt on register %s, failed %s" % (
        PROBE_FIELD, now, was, left, res["failed"][:3])


# ---------------------------------------------------------------- entry points

def unit_ctx(unit, seat, clone, holder=None, carried=False, env=None):
    env = os.environ if env is None else env
    return {"kind": "unit", "key": unit, "seat": seat, "owner": "unit:" + unit,
            "holder": holder or env.get("RIMFLOW_BRIDGE_SEAT") or seat,
            "clones": [os.path.abspath(clone)] if clone else [], "carried": carried, "since": None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("unit")
    u.add_argument("--unit", required=True)
    u.add_argument("--seat", required=True)
    u.add_argument("--clone", required=True)
    u.add_argument("--holder")
    u.add_argument("--carried", action="store_true")
    o = sub.add_parser("owe")
    o.add_argument("--kind", required=True, choices=("setting", "scene", "other"))
    o.add_argument("--what", required=True)
    o.add_argument("--undo")
    o.add_argument("--owner")
    p = sub.add_parser("paid")
    p.add_argument("token")
    sub.add_parser("list")
    sub.add_parser("sweep")
    rs = sub.add_parser("restore", help="replay every owed setting's plan through the bridge (python.exe), then sweep")
    rs.add_argument("--probe", action="store_true", help="the live proof: force a debug flag, owe it, restore it")
    r = sub.add_parser("resolve")
    r.add_argument("key")
    r.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    scrub_handoff_env()
    if a.cmd == "unit":
        run(World(), unit_ctx(a.unit, a.seat, a.clone, a.holder, a.carried))
        # silent: ExecStopPost inherits the unit's StandardOutput=file:, which reopens at offset 0 and overwrote the
        # head of the run's result JSON (role:Operations:failed "no result file", 2026-11-04); the record is runs.jsonl
        return 0                                # ExecStopPost: never fail the unit
    if a.cmd == "owe":
        tok = owe(a.kind, a.what, a.undo, a.owner)
        print(tok or "")
        return 0 if tok else 1
    if a.cmd == "paid":
        return 0 if paid(a.token) else 1
    if a.cmd == "list":
        for f, rec, rows in standing():
            for row in rows:
                print("%s  %s  %s  %s" % (os.path.basename(f)[:-5], row["kind"], row["what"], row.get("why", "")))
        return 0
    if a.cmd == "restore":
        try:
            rb = _bridge_call()
        except Exception as e:  # noqa: BLE001
            print("UNMEASURED: no bridge: %s: %s" % (type(e).__name__, str(e)))
            return 2
        try:
            if a.probe:
                code, line = probe(rb.call)
                print(line)
                return code
            res = restore(rb.call)
        finally:
            try:
                rb.close()
            except Exception:  # noqa: BLE001
                pass
        print("wrapup restore: %d restored, %d failed, %d without a plan, %d void; sweep %d cleared, %d open" % (
            len(res["restored"]), len(res["failed"]), len(res["left"]), res["void"], res["swept"][0], res["swept"][1]))
        for tok, why in res["failed"]:
            print("  failed %s: %s" % (tok, why))
        return 1 if res["failed"] else 0
    if a.cmd == "sweep":
        c, left = sweep()
        print("wrapup sweep: %d cleared, %d still open" % (c, left))
        return 0
    if a.cmd == "resolve":
        f = _p("open", safe_key(a.key) + ".json")
        if not os.path.isfile(f):
            print("wrapup: no open record %s" % a.key, file=sys.stderr)
            return 1
        _resolve(f, a.why)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
