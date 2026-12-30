#!/usr/bin/env python3
"""game_wait.py - take any free game, or queue for one: `game_lock.py claim --any` and `game_lock.py wait`.

    game_lock.py claim --any [--list full|tier|headless] [--machine archmagi|stevedesktop] --for "<what>" [--seat S]
    game_lock.py wait   <Game>|--any [same flags] [--poll S] [--far-poll S]

`claim --any` takes the first free game of ArchBig, ArchSmall, Steve1 to Steve4 that can run the caller's mod
list, on either machine, and says which. `wait` does the same but queues the caller when none is free, first come
first served, and returns the moment a game is free and claimed for the caller. It has no time limit and the caller
writes no loop. The queue is a directory of ticket files beside each game's lock (`<lock>.queue/`), one ticket per
local game that the waiter wants, written by the wait process and live while that process lives; a waiter that is gone is
skipped, never waited for. Its place is kept PLACE_GRACE_S for the next wait of the same job (job_key) as `<ticket>.kept`:
that wait takes the old ticket's id, so it stands where the old one stood. A wait that claims a game drops every
place still kept for its job in this machine's queues (drop_places). A wait that ends with no game says NOT YOURS on
its last line. `game_lock.claim` refuses a fresh take of a game that a live ticket waits for (exit 75, "QUEUED"), unless the
claim is the waiter's own, or `--force`, or a `take-back` of a given-back game.

Order of choice for a small-list caller: this machine's games, then the other machine's, ArchBig last (the one game
that holds the full list). `--list full` offers ArchBig only. `--list headless` offers this machine's headless games, which
draw no pictures (game_names.HEADLESS); no other list has them. A game of the other machine is reached over ssh through
that machine's own `game_lock.py`, so its own queue and its own closure of the machine apply there.

Exit codes are game_lock's: 0 claimed, 75 every wanted game held (claim --any), or this job took another game meanwhile
(wait), 128+n the wait was ended by signal n (143 TERM; no claim is left), 3 his hold, 4 every wanted game's companion
old (companion_guard.py; never waited for), 2 could not look.
Page: design/specs/2026-12-14-queued-game-wait/boundary.md. Tests: selftest_game_wait.py.
"""
import json
import os
import signal
import subprocess
import sys
import time
from itertools import groupby

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from . import driver_lock, game_names
except ImportError:
    import driver_lock  # noqa: E402
    import game_names  # noqa: E402

FULL_LIST_GAMES = ("ArchBig",)      # the game of the full mod list (game_names.GAMES); the others hold tier lists
POLL_S = 2.0                        # this machine's locks are read in ~40 ms (boundary page); a freed game is taken in 2 s
FAR_POLL_S = 20.0                   # one ssh reads and claims the other machine's games; measured 0.34 s per call
# budget: danger=a hung ssh stalls the wait loop, so this machine's freed game would go untaken; measured 0.34 s per call;
# budget: ends no work: a timed-out call reads COULD NOT LOOK for the far games and the loop goes on
FAR_CALL_TIMEOUT_S = 60
KEPT = ".kept"
BEAT_S = 600.0                      # a line on stderr that the wait still goes on (a caller's output stays alive)
# budget: danger=a place kept for ever would put a job that went away hours ago in front of every waiter when it came back
# budget: ends no work: an absent waiter blocks nobody, and past it the job joins at the back. Evidence: HanSolo's lock
# history to 2026-12-22 16:00 PST, both machines: 57 waits armed again after a 124 or 143 end, 13 after more than 10 min,
# the longest 3047 s (Contagion, Steve2); 10 min sent each of those 13 to the back. A job that gets a game drops its other
# kept places on this machine (drop_places), so an hour never puts a run that has had its turn first again.
PLACE_GRACE_S = 3600.0
# budget: danger=a waiter at the front whose claim reads COULD NOT LOOK or OLD COMPANION holds up all behind it on a free game;
# budget: evidence=100 min on Steve3, 2026-12-22; its place is kept; longest=1s (a lock caught mid-write, WRITING_WAIT_S)
BLIND_END_S = 60.0
FAR = {"archmagi": ("ARCHMAGI_WSL", "mandrake@archmagi-wsl", "~/rm/bench"),
       "stevedesktop": ("STEVE_WSL", "mandrake@stevedesktop-wsl", "~/rm/runner")}
FAR_ENV_FILE = "infrastructure/stevedesktop/testcentre_env.sh"


def _gl():
    try:
        from . import game_lock
    except ImportError:
        import game_lock
    return game_lock


# --- the queue: ticket files beside a game's lock -----------------------------------------------------------------
def queue_dir(lock_path):
    return lock_path + driver_lock.QUEUE_SUFFIX


def _alive(rec):
    """A ticket is live while its wait process lives (same pid and start). A process that cannot be inspected is not
    live: the cost of that mistake is one lost place in a line, never a held game."""
    try:
        return driver_lock.process_alive(rec.get("identity") or {}) is True
    except Exception:       # noqa: BLE001
        return False


def _env_s(name, default):
    """A selftest's shorter period."""
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        return default


def place_grace_s():
    return _env_s("RM_PLACE_GRACE_S", PLACE_GRACE_S)


def job_key():
    """-> what makes two waits the same job: RM_GAME_JOB (HanSolo's door: the run's label), else the launched run's unit, else
    the claude/codex window or RM_DRIVER_PID that the claim is for; None for a bare shell, whose places are not kept."""
    named = os.environ.get("RM_GAME_JOB") or os.environ.get("RM_ROLE_UNIT")
    if named:
        return named
    me = driver_lock.my_identity()
    pid = me.get("pid")
    if pid == os.getpid() or not (os.environ.get("RM_DRIVER_PID") or driver_lock._comm(pid) in ("claude", "codex")):
        return None
    return "%s:%s:%s" % (pid, me.get("start"), me.get("boot_id"))


def _read_ticket(path):
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        return rec if isinstance(rec, dict) else None
    except (OSError, ValueError):
        return None


def live_tickets(lock_path):
    """-> [(ticket id, record)] of the live waiters for the game whose lock is `lock_path`, first come first. A ticket
    whose process is gone becomes a kept place here (a ticket with no job is removed). A game with no queue directory has none."""
    if not lock_path:
        return []
    d = queue_dir(lock_path)
    try:
        every = os.listdir(d)
    except OSError:
        return []
    out = []
    for n in sorted(n for n in every if n.endswith(".json") and not n.startswith(".")):
        p = os.path.join(d, n)
        rec = _read_ticket(p)
        if rec is not None and _alive(rec):
            out.append((n[:-5], rec))
        elif rec is not None:
            _set_aside(p, rec)
    if any(n.endswith(KEPT) for n in every):
        kept_places(lock_path)           # drops the ones past their grace
    return out


def _set_aside(p, rec):
    """The ticket file `p` whose waiter is gone -> a kept place, `<id>.kept`, whose mtime is when the waiter left. The name
    ends otherwise than a ticket's, so waiters of the code before 2026-12-22 neither obey it nor delete it."""
    try:
        if rec.get("job"):
            os.utime(p, (time.time(), time.time()))
            os.replace(p, p[:-5] + KEPT)
        else:
            os.unlink(p)
    except OSError:
        pass


def kept_places(lock_path):
    """-> [(ticket id, record, when its waiter left)], first come first. One past its grace, or whose ticket is live again, is
    removed here."""
    d = queue_dir(lock_path)
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    out, dropped = [], False
    for n in names:
        if not n.endswith(KEPT) or n.startswith("."):
            continue
        p = os.path.join(d, n)
        rec = _read_ticket(p)
        try:
            left = os.stat(p).st_mtime
            if time.time() - left > place_grace_s() or n[:-len(KEPT)] + ".json" in names:
                os.unlink(p)
                dropped = True
                continue
        except OSError:
            continue
        if rec is None:         # could not read it this once (a full machine's drive said ENOMEM, 2026-12-22): not a dropped place
            continue
        out.append((n[:-len(KEPT)], rec, left))
    if dropped:
        _drop_if_empty(d)
    return out


def take_place(lock_path, job):
    """-> (ticket id, record) of the first place kept for `job`, now this caller's alone, or None."""
    if not job or not lock_path:
        return None
    live_tickets(lock_path)              # a killed waiter's ticket becomes a kept place first
    for tid, rec, _left in kept_places(lock_path):
        if rec.get("job") == job:
            try:
                os.unlink(os.path.join(queue_dir(lock_path), tid + KEPT))     # one of two callers wins the unlink
            except OSError:
                continue
            return tid, rec
    return None


def drop_places(job):
    """A job that got a game gives up every place kept for it in this machine's queues: it has had its turn."""
    if not job:
        return
    gl = _gl()
    for _name, _k, m, letter in game_names.ALL:
        if m != game_names.machine():
            continue
        try:
            path = gl.lock_path(letter)
        except Exception:       # noqa: BLE001  (a game with no lock path has no queue)
            continue
        while path and take_place(path, job):
            pass
        if path:
            _drop_if_empty(queue_dir(path))


def waiting(lock_path):
    """-> the records of the runs that wait for the game, first come first; reads only. A ticket whose process cannot be seen
    from here (Windows Python looks at WSL) counts: live_tickets would set its place aside."""
    try:
        names = sorted(n for n in os.listdir(queue_dir(lock_path)) if n.endswith(".json") and not n.startswith("."))
    except OSError:
        return []
    recs = [_read_ticket(os.path.join(queue_dir(lock_path), n)) for n in names]
    return [r for r in recs if r and driver_lock.process_alive(r.get("identity") or {}) is not False]


def ahead(lock_path, mine=None):
    """-> the record of the first live ticket that stands before `mine` (every live ticket, when `mine` is None), or None.
    A waiter that may not take this game now (`refused` on its ticket, `wait` keeps it true) stands before nobody."""
    for tid, rec in live_tickets(lock_path):
        if mine is not None and tid >= mine:
            return None
        if tid != mine and not rec.get("refused"):
            return dict(rec, id=tid)
    return None


def _ticket_id():
    return "%020d-%d" % (time.time_ns(), os.getpid())


def enqueue(lock_path, tid, rec):
    d = queue_dir(lock_path)
    for _try in (1, 2):          # the last waiter to leave removes the empty directory: a ticket written then retries once
        os.makedirs(d, exist_ok=True)
        tmp = os.path.join(d, ".%s.tmp" % tid)
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(rec, f)
            os.replace(tmp, os.path.join(d, tid + ".json"))
            return
        except FileNotFoundError:
            if _try == 2:
                raise


def leave(lock_path, tid, keep=None):
    """Take ticket `tid` out of the queue; `keep`: its record, whose place is kept for its job's next wait."""
    d = queue_dir(lock_path)
    p = os.path.join(d, tid + ".json")
    if keep and keep.get("job"):
        if not os.path.isfile(p):        # removed from outside while the wait went on: the place is still this job's
            enqueue(lock_path, tid, keep)
        _set_aside(p, keep)
        return
    try:
        os.unlink(p)
    except OSError:
        pass
    _drop_if_empty(d)


def _drop_if_empty(d):
    try:
        os.rmdir(d)              # only an empty directory goes: a query of a game nobody waits for then reads nothing
    except OSError:
        pass


# --- which games a caller may take --------------------------------------------------------------------------------
def resolve(text):
    """A game as typed (any of the five names, a key, a letter of this machine) -> (name, machine, letter)."""
    k = game_names.key(text) if not (len(str(text).strip()) == 1 and str(text).strip().isalpha()) else \
        "%s.%s" % (game_names.machine(), str(text).strip().lower())
    k = game_names._norm_key(k)
    for n, kk, m, letter in game_names.ALL:
        if kk == k:
            return n, m, letter
    raise game_names.GameNameError("no game %r (games: %s)" % (text, game_names.known()))


def wanted(list_kind="tier", machine=None, only=None):
    """-> [(name, machine, letter)] a caller may take, in order of choice: this machine's tier games, the other
    machine's, then the full-list game. `only` names one game (a `wait <Game>`)."""
    if only:
        return [resolve(only)]
    here = game_names.machine()
    if list_kind == "headless":
        gl = _gl()
        return [(n, m, l) for n, _k, m, l in game_names.HEADLESS if m == here == (machine or here) and gl.headless_ready(l)]
    rows = [(n, m, l) for n, _k, m, l in game_names.GAMES if not machine or m == machine]
    if list_kind == "full":
        return [r for r in rows if r[0] in FULL_LIST_GAMES]
    rest = sorted((r for r in rows if r[0] not in FULL_LIST_GAMES), key=lambda r: r[1] != here)   # stable
    return rest + [r for r in rows if r[0] in FULL_LIST_GAMES]


# --- the other machine --------------------------------------------------------------------------------------------
def _far_cmd(machine, tail):
    import shlex
    envvar, target, clone = FAR[machine]
    clone = os.environ.get("RM_FAR_CLONE_%s" % machine.upper()) or clone
    cd = ("~/" + shlex.quote(clone[2:])) if clone.startswith("~/") else shlex.quote(clone)
    # SteveDesktop's environment file names its instances and its install, as host_guard.remote_argv does. Sourced on
    # SteveDesktop only: on Archmagi it pointed ArchBig at /mnt/d/SteamLibrary and its lock path at None, so a far claim
    # of ArchBig read COULD NOT LOOK (measured 2026-12-16, design/specs/2026-12-16-old-companion-claim-guard/boundary.md)
    if machine == "stevedesktop":
        cmd = "cd %s && if test -f %s; then unset RM_INSTANCES_ROOT; . %s; fi; %s" % (cd, FAR_ENV_FILE, FAR_ENV_FILE, tail)
    else:
        cmd = "cd %s && %s" % (cd, tail)
    prefix = os.environ.get("RM_FAR_SSH")
    if prefix:                           # tests: a stub that runs the command in a far box instead of ssh
        return shlex.split(prefix) + [machine, cmd]
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "LogLevel=ERROR",
            os.environ.get(envvar) or target, cmd]


def far_claims(machine, games, purpose, seat, ident, with_owner=None, despite=None, despite_companion=None):
    """Claim, in order, the first free of `games` (names on `machine`) through that machine's own game_lock.py.
    -> [{game, ok, code, line}] one per game tried; the last has ok True when one was taken. Games that could not be
    looked at (ssh failed, no answer) carry code 2: never free."""
    import shlex
    flags = ""
    if with_owner:
        flags += " --with-owner %s" % shlex.quote(with_owner)
    if despite:
        flags += " --despite-hold %s" % shlex.quote(despite)
    if despite_companion:
        flags += " --despite-old-companion %s" % shlex.quote(despite_companion)
    one = ("python3 src/RimMandrake/rimflow/game_lock.py claim %%s --for %s --seat %s --identity-json %s --json%s"
           % (shlex.quote(purpose), shlex.quote(seat), shlex.quote(json.dumps(ident)), flags))
    tail = "for g in %s; do " % " ".join(shlex.quote(g) for g in games) + (one % '"$g"') + \
           "; if [ $? -eq 0 ]; then break; fi; done; true"
    try:
        p = subprocess.run(_far_cmd(machine, tail), capture_output=True, text=True, timeout=FAR_CALL_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        cause = "ssh to %s gave no answer in %d s" % (game_names.show_machine(machine), FAR_CALL_TIMEOUT_S)
        return [dict(game=g, ok=False, code=2, line="%s: COULD NOT LOOK: %s" % (g, cause)) for g in games]
    except OSError as e:
        return [dict(game=g, ok=False, code=2, line="%s: COULD NOT LOOK: %s" % (g, e)) for g in games]
    out = []
    for ln in p.stdout.splitlines():
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if isinstance(d, dict) and "ok" in d:
            out.append(d)
    if not out:
        cause = (p.stderr or p.stdout or "no answer").strip().splitlines()[-1:] or ["no answer"]
        return [dict(game=g, ok=False, code=2, line="%s: COULD NOT LOOK: %s (ssh exit %s)" % (g, cause[0][:200], p.returncode))  # cut-ok: terminal display
                for g in games]
    for g, d in zip(games, out):         # the far side answers by letter, in the order asked
        d["game"] = g
    return out


# --- one pass over the wanted games -------------------------------------------------------------------------------
def _local_attempt(gl, row, purpose, seat, despite, with_owner, tid, companion=False, despite_companion=None):
    name, _m, letter = row
    r = gl.claim(letter, purpose, seat=seat, despite=despite, with_owner=with_owner, ticket=tid,
                 companion=companion, despite_companion=despite_companion)
    return dict(game=name, machine=game_names.machine(), ok=r["ok"], code=r["code"], line=r["line"],
                generation=r.get("generation"), reentrant=r.get("reentrant"))


def attempt(rows, purpose, seat, despite=None, with_owner=None, tid=None, far=True, ident=None,
            companion=False, despite_companion=None):
    """One pass: claim the first wanted game that is free. -> (taken or None, [every game's answer]).
    tid: this caller's ticket id per local game name ({name: id}).
    companion: a local game whose JawaBench companion is not current is refused (game_lock.claim); a far game's own
    game_lock.py checks it always."""
    gl = _gl()
    here = game_names.machine()
    tried = []
    # Keep ArchBig last even on Archmagi, with one ssh call for the intervening tier games.
    for machine, games in groupby(rows, key=lambda row: row[1]):
        if machine == here:
            for row in games:
                a = _local_attempt(gl, row, purpose, seat, despite, with_owner, (tid or {}).get(row[0]), companion,
                                   despite_companion)
                tried.append(a)
                if a["ok"]:
                    return a, tried
        elif far:
            names = [row[0] for row in games]
            for a in far_claims(machine, names, purpose, seat, ident or driver_lock.my_identity(),
                                with_owner=with_owner, despite=despite, despite_companion=despite_companion):
                a = dict(a, machine=machine)
                tried.append(a)
                if a.get("ok"):
                    a["line"] = ("%s (on %s): %s; the lock lives there on your identity and lives on its heartbeat (45 min): "
                                 "refresh it with `python3 src/RimMandrake/rimflow/game_lock.py claim %s --for \"...\"`, "
                                 "release it with `python3 src/RimMandrake/rimflow/game_lock.py release %s` (both from here)"
                                 % (a["game"], game_names.show_machine(machine), a.get("line", "CLAIMED"), a["game"], a["game"]))
                    return a, tried
    return None, tried


def refusal_code(tried):
    """-> 75 when any wanted game is held, else 3 when his hold stops a game, else 4 when a game's companion is old,
    else 2 (could not look, or none wanted)."""
    codes = [a.get("code") for a in tried]
    if 75 in codes:
        return 75
    if 3 in codes:
        return 3
    if 4 in codes:
        return 4
    return 2


def _summary(tried):
    return "\n".join("  " + str(a.get("line")) for a in tried) if tried else "  no game matches the list and machine asked for"


# --- the verbs ------------------------------------------------------------------------------------------------------
def claim_any(purpose, seat=None, list_kind="tier", machine=None, despite=None, with_owner=None,
              identity=None, companion=False, despite_companion=None):
    """`claim --any`. -> {ok, code, game, machine, line}."""
    gl = _gl()
    seat = (seat or gl.default_seat()).upper()
    rows = wanted(list_kind, machine)
    got, tried = attempt(rows, purpose, seat, despite, with_owner, ident=identity, companion=companion,
                         despite_companion=despite_companion)
    if got:
        return dict(got, tried=tried)
    code = refusal_code(tried)
    word = {75: "EVERY WANTED GAME IS HELD", 3: "HIS HOLD", 4: "OLD COMPANION", 2: "COULD NOT LOOK"}[code]
    return dict(ok=False, code=code, game=None, machine=None, tried=tried,
                line="%s (list %s%s):\n%s" % (word, list_kind, ", " + machine if machine else "", _summary(tried)))


def _identity_of_waiter():
    import host_guard
    return host_guard.self_identity()


class _Stopped(Exception):
    """A signal ended the wait while it slept."""


def _held_by_job(gl, job, but):
    """-> {game name: its lock} of this machine's games, `but` those named, that a live hold of `job` drives."""
    out = {}
    for name, _k, m, letter in game_names.ALL:
        if m != game_names.machine() or name in but:
            continue
        try:
            path = gl.lock_path(letter)
            cur, problem = driver_lock._read(path) if path else (None, None)
            if cur and not problem and gl.is_jobs(cur, job) and gl._alive_fast(cur)[0]:
                out[name] = cur
        except Exception:       # noqa: BLE001  (a game that cannot be looked at is not known to be this job's)
            continue
    return out


def _release_unwanted(gl, got):
    """Give back a claim that landed in the moment the wait was stopped. -> the release's line, or None when released."""
    here = got["machine"] == game_names.machine()
    if here:
        r = gl.release(game_names.letter(got["game"]))
        return None if r["ok"] else r["line"]
    try:        # far_verb ends its own ssh at FAR_CALL_TIMEOUT_S and says so; twice that only guards a hung child
        p = subprocess.run([sys.executable, os.path.join(HERE, "game_lock.py"), "release", got["game"]], capture_output=True,
                           text=True, timeout=2 * FAR_CALL_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError) as e:
        return "COULD NOT LOOK: %s" % e
    return None if p.returncode == 0 else (p.stdout + p.stderr).strip()


def wait(purpose, seat=None, only=None, list_kind="tier", machine=None, despite=None, with_owner=None,
         poll_s=POLL_S, far_poll_s=FAR_POLL_S, say=None, identity=None, companion=False, despite_companion=None):
    """`wait`. Queues, then claims the first wanted game that is free for this caller, the moment one is. No time limit:
    the wait ends with a claim; with nothing it can look at (at the first look, or for BLIND_END_S); when this job
    (RM_GAME_JOB) takes another game of this machine meanwhile; or with a signal. Each end without a claim says NOT YOURS
    last and, but for the third, keeps the place for the same job's next wait."""
    gl = _gl()
    say = say or (lambda s: (sys.stderr.write(s + "\n"), sys.stderr.flush()))
    seat = (seat or gl.default_seat()).upper()
    try:
        rows = wanted(list_kind, machine, only)
    except (ValueError, game_names.GameNameError) as e:
        return dict(ok=False, code=gl.EX_BLIND, game=None, machine=None, line="REFUSED: %s" % e)
    if not rows:
        return dict(ok=False, code=gl.EX_BLIND, game=None, machine=None,
                    line="COULD NOT LOOK: no game matches the list and machine asked for")
    here = game_names.machine()
    job, named_job = job_key(), os.environ.get("RM_GAME_JOB")
    rec = {"identity": _identity_of_waiter(), "seat": seat, "purpose": purpose, "mod": os.environ.get("RM_CONTROL_MOD"),
           "job": job, "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "games": [r[0] for r in rows]}
    paths, tids, recs = {}, {}, {}
    for name, m, letter in rows:
        if m == here:
            try:
                paths[name] = gl.lock_path(letter)
            except Exception:       # noqa: BLE001  (a game with no lock path is read COULD NOT LOOK by the claim)
                paths[name] = None
    paths = {n: p for n, p in paths.items() if p}
    all_local = all(m == here for _n, m, _l in rows)
    names = ", ".join(r[0] for r in rows)
    state = {"signal": None, "asleep": False, "granted": False}

    def stop(signum, _frame):       # `timeout` signals its child and then its group: the first one counts, the rest are
        first_one = state["signal"] is None     # ignored, so the clean-up below is never cut short
        state["signal"] = state["signal"] or signum
        if first_one and state["asleep"]:
            raise _Stopped()

    def ahead_of(name):
        return sum(1 for t, _r in live_tickets(paths[name]) if t < tids[name])

    def no_grant(code, why, keep=True, tried=(), detail=""):
        """The answer of a wait that claims nothing; its last line says so and why, and where the place stands."""
        places = []
        for name in list(tids):
            n = ahead_of(name)
            leave(paths[name], tids.pop(name), keep=recs[name] if keep else None)
            places.append("%s, %d ahead" % (name, n))
        if not keep:
            tail = "It left the queue."
        elif not places:
            tail = "It had no place in a queue of this machine."
        elif not job:
            tail = "Its place is not kept: a bare shell has no job name (set RM_GAME_JOB)."
        else:
            tail = "Your place in the queue (%s) is kept until %s for %s: arm the same wait again now." % (
                "; ".join(places), time.strftime("%H:%M %Z", time.localtime(time.time() + place_grace_s())), job)
        return dict(ok=False, code=code, game=None, machine=None, tried=list(tried),
                    line="%s%s: NOT YOURS. This wait claimed nothing: %s. %s" % (detail, names, why, tail))

    olds = {s: signal.signal(s, stop) for s in {signal.SIGTERM, signal.SIGINT, getattr(signal, "SIGHUP", signal.SIGTERM)}}
    started = time.time()
    try:
        for name, p in paths.items():
            os.makedirs(os.path.dirname(p), exist_ok=True)
            back = take_place(p, job)
            tids[name], recs[name] = back[0] if back else _ticket_id(), dict(rec, since=back[1].get("since")) if back else rec
            enqueue(p, tids[name], recs[name])
            if back:
                say("YOUR PLACE WAS KEPT: %s, %d ahead of you" % (name, ahead_of(name)))
        had = {n: c.get("generation") for n, c in _held_by_job(gl, named_job, paths).items()} if named_job else {}
        next_far, last_beat, last_ahead, first, blind_since = 0.0, time.time(), None, True, None
        while True:
            took = _held_by_job(gl, named_job, paths) if named_job else {}
            new = [n for n, c in took.items() if had.get(n) != c.get("generation")]
            if new and not state["signal"]:
                return no_grant(gl.EX_HELD, "%s took %s meanwhile (to hold both, arm this wait again)" % (
                    named_job, ", ".join(new)), keep=False)
            had = {n: c.get("generation") for n, c in took.items()}
            for name, p in paths.items():   # a ticket removed from outside is written again under its own id: its place
                if not os.path.isfile(os.path.join(queue_dir(p), tids[name] + ".json")):   # in line stays its own
                    enqueue(p, tids[name], recs[name])
                    say("TICKET WRITTEN AGAIN for %s: it was removed while this wait went on" % name)
            do_far = time.time() >= next_far
            got, tried = attempt(rows, purpose, seat, despite, with_owner, tids, far=do_far, ident=identity,
                                 companion=companion, despite_companion=despite_companion)
            if do_far:
                next_far = time.time() + far_poll_s
            kept_claim = got and state["signal"] and not got.get("reentrant") and _release_unwanted(gl, got)
            if got and (not state["signal"] or got.get("reentrant") or kept_claim):
                if kept_claim:
                    got["line"] += "\nThis wait was stopped as it claimed, and the game could not be given back (%s): it is " \
                                   "YOURS; release it" % kept_claim
                state["granted"] = True
                try:
                    drop_places(job)
                except Exception:   # noqa: BLE001  a place left behind lapses at its grace; the claim stands
                    pass
                got["waited_s"] = round(time.time() - started)
                got["tried"] = [dict(t) for t in tried if t is not got]   # never the answer itself (--json)
                return got
            if state["signal"]:
                raise _Stopped()
            for a in tried:     # an old companion never frees by itself: those behind may pass until its REPAIR
                name = a.get("game")
                mine = _read_ticket(os.path.join(queue_dir(paths[name]), tids[name] + ".json")) if name in tids else None
                if mine:
                    why = "OLD COMPANION" if a.get("code") == gl.EX_OLD else None
                    if mine.get("refused") != why:
                        enqueue(paths[name], tids[name], dict(recs[name], refused=why) if why else recs[name])
            code = refusal_code(tried)
            blind = bool(tried) and all(a.get("code") in (gl.EX_BLIND, gl.EX_OLD) for a in tried)
            blind_since = (blind_since or time.time()) if blind and all_local else None
            if blind and (first or (blind_since and time.time() - blind_since >= _env_s("RM_BLIND_END_S", BLIND_END_S))):
                # nothing here frees by itself: a game that cannot be looked at, or whose companion is old (its REPAIR)
                old = any(a.get("code") == gl.EX_OLD for a in tried)
                word = "OLD COMPANION" if old else "COULD NOT LOOK"
                return no_grant(gl.EX_OLD if old else gl.EX_BLIND, word, tried=tried,
                                detail="%s (nothing to wait for):\n%s\n" % (word, _summary(tried)))
            n_ahead = min([ahead_of(n) for n in paths] or [0])
            if first or n_ahead != last_ahead or time.time() - last_beat >= BEAT_S:
                say("QUEUED for %s; %d ahead of you; %d min so far. Each game now:\n%s" % (
                    names, max(n_ahead, 0), (time.time() - started) // 60, _summary(tried)))
                last_beat, last_ahead = time.time(), n_ahead
            first = False
            state["asleep"] = True
            if state["signal"]:             # it came between the look above and this line
                raise _Stopped()
            time.sleep(poll_s)
            state["asleep"] = False
    except _Stopped:
        state["asleep"] = False
        return no_grant(128 + state["signal"], "it was ended by signal %d after %d min" % (
            state["signal"], (time.time() - started) // 60))
    finally:
        for name in list(tids):
            leave(paths[name], tids.pop(name))
        for s, h in olds.items():           # a wait that was stopped, or has its game, stays deaf: a (second) signal would
            signal.signal(s, signal.SIG_IGN if state["signal"] or state["granted"] else h)     # cut its last line off
