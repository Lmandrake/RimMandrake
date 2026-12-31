#!/usr/bin/env python3
"""control: the ONE control store of every launch, and `pipe`, its one-line command surface.

Item RIMMANDRAKE_BUILD_PIPELINE_CONTROL_ONE_LINERS_NO_BUILD_PROCESS; design
design/specs/2026-11-18-pipeline-control-surface/03-merged.md (option M: SQLite, a library, no daemon).

The owner, 2026-11-18 ~10:40 AM PST: "This should be a one-line bash command, ok? Build that immediately. No more wasting
time and tokens on trivial pipeline commanding. ... Individual items should be trivially switchable on and off."
~11:02 AM PST: "we are going to have. System that is instantly responsive by the time we are done here. This is not
beyond our technology to achieve."
By card, 2026-11-18 (asked 11:04 AM PST, answered by 11:25 AM PST): a void run's spend does not count toward the stage
ceiling; stopping is three explicit commands: "Stop work immediately and write where you are." "Stop work at the next
easy spot and write where you are." "STOP NOW without write." (the at-easy-spot one is the default, but "we shouldn't
rely on defaults. The agent should be precise in its instruction and use the right option.") ~11:28 AM PST: "there
should even be an option just to force kill the agent, period. Not just send it a nudge to die swiftly."

The store is one SQLite file (WAL) on ext4, outside every clone: ~/.local/state/rimmandrake/control/control.db
(RM_CONTROL_DB overrides; a selftest process that names none gets its own empty file). Control state never needs a
publish, a clone or git: an act binds the moment its transaction commits, because every launch reads the store at the
moment of launch (admit) and again when the unit itself starts (its ExecCondition, the `condition` verb).

  switches      one row per (scope, layer). scope: all | mod:<M> | item:<ID> | family:<F> | role:<R> |
                game:<G> (one game: an in-game run's spec names its game) | art:<A> (a kind of drawing: ARTS).
                layer: control (`pipe off`, `pipe stop`) or owner (his hold, imported
                from mod_owner_hold.json with his words). Any live row on one of a run's scopes refuses it. `pipe on`
                lifts the control row only: his owner row stays (`mod_owner_hold.py lift` lifts it, with his words or as the
                Conductor's lift, CONDUCTOR_LIFT).
  runs          every admitted launch: the unit name fixed BEFORE systemd-run, family, mod, item, stage, role, model.
                state: admitted -> started (its ExecCondition passed) -> ended | killed; or cancelled (a `pipe off`
                committed first), refused (the condition found it no longer authorised), fail_launch (systemd-run said
                no), abandoned (reconcile: it never started and its launcher is gone).
  voids         one row per voided run; voiding twice changes nothing.
  stops         a stop order for a live run (`pipe stop --write-now | --at-easy-spot`), delivered INTO the running agent
                by its Claude Code PostToolUse hook (`hook` verb: one indexed lookup, silent when there is none).
  acts          the append-only audit: id, revision, who, UTC and Pacific time, why, his words, before, after.

The pause ordering contract (critique 2 of 02-gpt.md): `pipe off` commits a new revision AND cancels every
admitted-but-unstarted run in its scope in ONE transaction; every unit launch_unit starts carries
`ExecCondition=control.py condition <run>`, which in one transaction either marks the run started (still admitted, no
switch blocks it) or marks it refused. So after `pipe off` returns, nothing that had not
already passed its condition can begin; one that had is reported live, and `pipe stop` stops it.

An unreadable, missing, corrupt or locked store: admit refuses everything (CONTROL UNREADABLE: <cause>), the condition
skips the unit, `pipe show` prints `CONTROL UNREADABLE: <cause>` (never "nothing is off"), and `pipe doctor` names the
fix. `pipe init` is the only thing that creates the production store. `pipe stop <unit> --kill` still kills by
unit name when the store cannot be read (emergency stopping never waits on it).

  pipe on|off <all|Mod|item|family:F|role:R|game:G|art:A> --why ... [--owner-said ...]
                         game:ArchBig holds one game (any game name, any case; game:a still works): no run starts
                         on it; in-game runs go to the other game
  pipe stop <scope|unit> --write-now|--at-easy-spot|--kill --why ... [--deadline 5m]
  pipe show [Mod] [--json]   pipe why <Mod>   pipe log [-n N]
  pipe void <run> --why ...
  pipe settings [name]   pipe set <name> <value> --why ... [--rev N]
  pipe undo <act> --why ...
  pipe model <conductor|messenger> <model> [effort] [--effort <lvl>] --why ...   seat window model/effort (applies at next restart, no publish)
  pipe init   pipe doctor
Exit codes: 0 done, 2 refused, 3 could not look (the store is unreadable), 4 failed (an error that is neither).
Every write prints at most 3 lines (before -> after; act id + revision; the undo command). Selftest: selftest_control.py.
"""
import datetime as dt
import difflib
import json
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def settings_path(path):
    """-> path, or its frozen fixture in a test process. Imported on the first call: game_lock's query imports this
    module and must load nothing more (selftest_game_lock query work)."""
    if __package__:
        from .settings_source import settings_path as _settings_path
    else:
        from settings_source import settings_path as _settings_path
    return _settings_path(path)


sys.path.insert(0, HERE) if HERE not in sys.path else None
import probe_result as P  # noqa: E402  a read of systemd or a cgroup answers value, empty or could-not-look
import pinned_py as _pinned_py  # noqa: E402  (the one interpreter name)
SCHEMA_VERSION = 1
DEFAULT_DB = os.path.join(os.path.expanduser("~"), ".local", "state", "rimmandrake", "control", "control.db")
OK, REFUSED, UNREADABLE, FAILED = 0, 2, 3, 4
LAUNCH_REFUSED_RC = 75              # the rc launch_unit returns for a refused launch (systemd-run was never called)
LAUNCH_EXEC_ABSENT_RC = 76          # ... when an executable the unit names is absent here (systemd-run was never called)
LAUNCH_EXEC_FAILED_RC = 77          # ... when the unit's start check never ran (systemd failed it at EXEC): nothing ran
LAYERS = ("control", "owner")
FAMILIES = {                        # the launch families of the re-measure (02m-remeasure.md) and later, plus the test probe
    "detached": "detached_helper.launch (rm-detached-*): builders, stewards, fixers, holders, judges",
    "role": "role_launch.launch (rm-role-*): the Dispatcher's scheduled roles",
    "stop_resume": "stop_resume.py sweep unit",
    "left_open_continue": "left_open_continue.py run unit (<run>-continue): a run that ended with work left",
    "result_form_repair": "result_form_repair.py run unit (<run>-form): a run whose RESULT was faulty in form, resumed once for the form",
    "probe": "selftest probes (rm-probe-*)",
    "job_watch": "job_watch.py tick (rm-job-watch): ends a run's long sleep, starts a stopped art queue, moves a starved HanSolo run to a free game (rm-job-watch-move-*), tells the Conductor of other waste",
    "follow_through": "follow_through.py tick (rm-follow-through): files and launches the week's fresh follow-through audit reader",
    "game_watch": "game_watch_tick.py tick (rm-game-watch): stops a local game whose broken episode is old enough; launches nothing",
    "idle_play": "idle_play/fill.py tick (rm-idle-play): long plays of the finished mods on idle headless games, zero tokens",
    "chronicle_scan": "chronicle/tools/full_scan.py run (rm-chronicle-scan): the chronicle's full scan, Gemini and GPT readers",
}
ARTS = ("vanilla",)                 # art:vanilla: every drawing that repaints the base game's own art (Utils/artpipe/vanilla_hold.py)
STOP_MODES = ("write_now", "at_easy_spot", "kill")
# what a writing stop leaves behind: "continue" (the default) carries the run on in a fresh run once the cause of the
# stop is gone (its scope switch lifted, the account gate open to a new run: left_open_continue); "end" ends the work
# for good. A kill is never carried on (RIMMANDRAKE_CONTINUE_A_RUN_THE_CONDUCTOR_STOPPED_VOIDED_MEANS_NO_CARRY_ON)
STOP_THEN = ("continue", "end")
DEFAULT_STOP_MODE = "at_easy_spot"  # his default (card 2026-11-18); `pipe` always prints which mode it used
# Measured (control.db stops, 19 write_now orders to 2026-11-26): order to note at most 408 s; 3 of 6 in the 7 days to
# 2026-11-26 were killed at 300 s, 2 of them inside one long command (stuck-items study part 8). A shorter --deadline
# on one order is still the orderer's to give.
# budget: danger=a run that is told to write now never stops; evidence=3 of 15 write_now stops reached it and were escalated;
# budget: longest=599s (control.db stops, 14 days to 2026-11-24); stays=the owner's stop, and the deadline is part of the stop
# budget: he orders
WRITE_NOW_DEADLINE_S = 6000
# budget: danger=a run on an account at its line spends past the line while it writes; evidence=the account end's own
# budget: stop (account_plan.stop_grace_s, account_plan_machines stop) kept 300 s when pipe stop's deadline rose;
# budget: longest=599s (control.db stops, 14 days to 2026-11-24); stays=the account's leave line, his limit
ACCOUNT_STOP_DEADLINE_S = 300
# budget: danger=a process that does not die, or a locked store, holds a kill; its reach leaves no record; no record of its run
KILL_WAIT_S = 1.0
# budget: danger=a process that does not die, or a locked store, holds a kill; its reach leaves no record; no record of its run
KILL_STORE_WAIT_S = 0.2           # a unit kill tries the store this long, then kills without it
ESCALATE_SLACK_S = 2.0              # a deadline timer may fire this early against the wall clock
UNM = "UNMEASURED"
LIVE_STATES = ("admitted", "started")
NEVER_RAN = ("fail_launch", "refused")    # its unit ended without its payload (a cancelled or abandoned one may still start: fenced)
SETTINGS_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
  name TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL, rev INTEGER NOT NULL, act TEXT NOT NULL REFERENCES acts(id))
"""
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS acts (id TEXT PRIMARY KEY, rev INTEGER NOT NULL UNIQUE, ts REAL NOT NULL, at TEXT,
  at_pacific TEXT, who TEXT, kind TEXT NOT NULL, scope TEXT, before TEXT, after TEXT, why TEXT NOT NULL, owner_said TEXT,
  per_ruling TEXT, idem TEXT UNIQUE, undoes TEXT, by_card TEXT);
CREATE TABLE IF NOT EXISTS switches (scope TEXT NOT NULL, layer TEXT NOT NULL, why TEXT NOT NULL, said TEXT, date TEXT,
  until REAL, act TEXT, at_pacific TEXT, who TEXT, extra TEXT, PRIMARY KEY (scope, layer));
CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, unit TEXT NOT NULL UNIQUE, family TEXT NOT NULL, mod TEXT,
  item TEXT, stage TEXT, role TEXT, model TEXT, state TEXT NOT NULL, rev INTEGER, admitted_at REAL, started_at REAL,
  ended_at REAL, result TEXT, why TEXT, pid INTEGER, host TEXT, spec TEXT, pid_identity TEXT);
CREATE TABLE IF NOT EXISTS voids (run TEXT PRIMARY KEY, mod TEXT, act TEXT, why TEXT, owner_said TEXT, at REAL);
CREATE TABLE IF NOT EXISTS refusals (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, unit TEXT, family TEXT, mod TEXT,
  why TEXT);
CREATE TABLE IF NOT EXISTS stops (id INTEGER PRIMARY KEY AUTOINCREMENT, unit TEXT NOT NULL, run TEXT, mode TEXT NOT NULL,
  act TEXT, why TEXT, at REAL, deadline REAL, state TEXT NOT NULL, seen_at REAL, seen_n INTEGER DEFAULT 0,
  ended_at REAL, said TEXT);
CREATE INDEX IF NOT EXISTS runs_state ON runs (state);
CREATE INDEX IF NOT EXISTS stops_unit ON stops (unit, state);
""" + SETTINGS_SCHEMA + ";"


class Unreadable(Exception):
    """The store cannot be consulted: nothing launches on it ("could not look", never "nothing is off")."""


class Refused(Exception):
    pass


# ---------------------------------------------------------------- the store

_TEST_DB_INIT_LOCK = threading.Lock()


def _cleanup_test_db(owner_pid, d, p):
    if os.getpid() != owner_pid:
        return
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            os.unlink(p + suffix)
        except OSError:
            pass
    try:
        os.rmdir(d)
    except OSError:
        pass


def db_path():
    """RM_CONTROL_DB, else (a test process: RM_UNDER_SELFTEST, or a test that pointed the owner hold at its own file) a
    store of its own, initialised and seeded before sharing, so a test never reads or writes the live one; else the live
    store."""
    p = os.environ.get("RM_CONTROL_DB")
    if p:
        return p
    if test_process():
        import atexit
        import tempfile

        with _TEST_DB_INIT_LOCK:
            p = os.environ.get("RM_CONTROL_DB")
            if p:
                return p
            d = tempfile.mkdtemp(prefix="rm-control-selftest-")
            p = os.path.join(d, "control.db")
            owner_pid = os.getpid()
            try:
                init(p, seed_owner_holds=True)
            except BaseException:
                _cleanup_test_db(owner_pid, d, p)
                raise
            atexit.register(_cleanup_test_db, owner_pid, d, p)
            os.environ["RM_CONTROL_DB"] = p     # share with parallel readers and children only after seeding
            return p
    return DEFAULT_DB


def test_process():
    """True in a test: a test process (test_process.under_test, the one definition), a test that pointed the owner hold
    at its own file, or a process whose dispatcher state is not the live one. A test never reaches the live store."""
    sys.path.insert(0, HERE) if HERE not in sys.path else None
    import test_process as _tp
    if _tp.under_test() or os.environ.get("RM_OWNER_HOLD_FILE"):
        return True
    st = os.environ.get("RM_DISPATCHER_STATE")
    if st:
        try:
            sys.path.insert(0, HERE) if HERE not in sys.path else None
            import doorbell
            return os.path.abspath(st) != os.path.abspath(doorbell.DEFAULT_STATE)
        except Exception:       # noqa: BLE001  cannot tell: treat it as a test (never write the live store blind)
            return True
    return False


def is_live(p=None):
    return os.path.realpath(p or db_path()) == os.path.realpath(DEFAULT_DB)


def _err(e):
    s = str(e)
    if "locked" in s or "busy" in s:
        return "locked (another writer holds it past the timeout): %s" % s
    if "not a database" in s or "malformed" in s or "corrupt" in s:
        return "corrupt: %s" % s
    if "disk" in s and ("full" in s or "I/O" in s):
        return "disk: %s" % s
    return "%s: %s" % (type(e).__name__, s)


# budget: danger=a locked store holds its caller; its reach leaves no record; no record of its run
def connect(p=None, timeout=3.0, *, read_only=False):
    """-> an open connection to an initialised store. Raises Unreadable (with its cause) on anything else."""
    p = p or db_path()
    if not os.path.exists(p):
        raise Unreadable("not initialised: %s does not exist (create it with `pipe init`)" % p)
    if not os.access(p, os.R_OK if read_only else os.R_OK | os.W_OK):
        raise Unreadable("permission denied on %s" % p)
    try:
        if read_only:
            from pathlib import Path

            p = Path(p).absolute().as_uri() + "?mode=ro"
        c = sqlite3.connect(p, timeout=timeout, isolation_level=None, uri=read_only)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=%d" % int(timeout * 1000))
        row = c.execute("SELECT v FROM meta WHERE k='schema'").fetchone()
    except sqlite3.Error as e:
        raise Unreadable("%s: %s" % (p, _err(e)))
    if not row or row[0] != str(SCHEMA_VERSION):
        c.close()
        raise Unreadable("%s: schema %s, this code reads %d" % (p, row[0] if row else "absent", SCHEMA_VERSION))
    return c


def init(p=None, *, seed_settings=None, seed_owner_holds=False):
    """Create the store (idempotent). -> path. In test processes (never on the live store), seeds migrated settings
    from the frozen fixture directory unless seed_settings=False or RM_CONTROL_UNSEEDED=1."""
    p = p or db_path()
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    # budget: danger=a locked store holds its caller; its reach leaves no record; no record of its run
    c = sqlite3.connect(p, timeout=5, isolation_level=None)
    try:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.execute("INSERT OR IGNORE INTO meta VALUES ('schema', ?)", (str(SCHEMA_VERSION),))
        c.execute("INSERT OR IGNORE INTO meta VALUES ('rev', '0')")
        c.execute("INSERT OR IGNORE INTO meta VALUES ('initialised', ?)", (pac(time.time()),))
    finally:
        c.close()
    if seed_settings is None:
        seed_settings = test_process() and not is_live(p) and os.environ.get("RM_CONTROL_UNSEEDED") != "1"
    if seed_settings and not is_live(p):
        import control_settings as S
        S.seed_fixture_store(p, seed_owner_holds=seed_owner_holds)
    return p


class txn:
    """BEGIN IMMEDIATE ... COMMIT on a fresh connection: every write is one serialised transaction."""

    # budget: danger=a locked store holds its caller; its reach leaves no record; no record of its run
    def __init__(self, p=None, timeout=3.0):
        self.p, self.timeout = p, timeout

    def __enter__(self):
        self.c = connect(self.p, self.timeout)
        try:
            self.c.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as e:
            self.c.close()
            raise Unreadable("%s: %s" % (self.p or db_path(), _err(e)))
        return self.c

    def __exit__(self, et, ev, tb):
        try:
            if et is None:
                try:
                    self.c.execute("COMMIT")
                except sqlite3.Error as e:
                    self.c.execute("ROLLBACK")
                    raise Unreadable("commit failed: %s" % _err(e))
            else:
                self.c.execute("ROLLBACK")
        finally:
            self.c.close()
        if isinstance(ev, sqlite3.Error):
            raise Unreadable(_err(ev))
        return False


# budget: danger=a locked store holds its caller; its reach leaves no record; no record of its run
def read(p=None, timeout=1.5):
    """A connection for reads (WAL: a reader never waits on a writer)."""
    p = p or db_path()
    return connect(p, timeout, read_only=not os.access(p, os.W_OK))


def _q(sql, args=(), p=None, one=False):
    c = read(p)
    try:
        cur = c.execute(sql, args)
        r = cur.fetchone() if one else cur.fetchall()
        return (dict(r) if r else None) if one else [dict(x) for x in r]
    except sqlite3.Error as e:
        raise Unreadable(_err(e))
    finally:
        c.close()


def who():
    seat = (os.environ.get("AGENT_SEAT") or os.environ.get("RIMFLOW_SEAT") or os.environ.get("USER") or "?").strip()
    return "%s@%s" % (seat, socket.gethostname())


def pac(t):
    try:
        from zoneinfo import ZoneInfo
        z = ZoneInfo("America/Los_Angeles")
    except Exception:       # noqa: BLE001  no tz database: say so rather than print UTC as Pacific
        return UNM
    return dt.datetime.fromtimestamp(t, z).strftime("%Y-%m-%d %I:%M:%S %p %Z")


def utc(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rev(c):
    return int(c.execute("SELECT v FROM meta WHERE k='rev'").fetchone()[0])


def _act(c, kind, scope, before, after, why, owner_said=None, per_ruling=None, idem=None, undoes=None, now=None,
         *, by_card=None):
    """Write one act inside the caller's transaction (bumps the revision). -> the act row as a dict."""
    if not (isinstance(why, str) and why.strip()):
        raise Refused("--why is required")
    now = time.time() if now is None else now
    r = rev(c) + 1
    c.execute("UPDATE meta SET v=? WHERE k='rev'", (str(r),))
    aid = "ct_%06d" % r
    row = {"id": aid, "rev": r, "ts": now, "at": utc(now), "at_pacific": pac(now), "who": who(), "kind": kind,
           "scope": scope, "before": json.dumps(before, sort_keys=True, default=str),
           "after": json.dumps(after, sort_keys=True, default=str), "why": why.strip(), "owner_said": owner_said,
           "per_ruling": per_ruling, "idem": idem, "undoes": undoes}
    if by_card is not None:
        if not any(col["name"] == "by_card" for col in c.execute("PRAGMA table_info(acts)")):
            c.execute("ALTER TABLE acts ADD COLUMN by_card TEXT")
        row["by_card"] = by_card
    c.execute("INSERT INTO acts (%s) VALUES (%s)" % (",".join(row), ",".join("?" * len(row))), list(row.values()))
    return row


def _idem_hit(c, idem):
    if not idem:
        return None
    r = c.execute("SELECT * FROM acts WHERE idem=?", (idem,)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------- scopes and switches

def key(name):
    return os.path.basename(os.path.normpath(str(name or "")))


def concepts_dir():
    return os.environ.get("RM_CONTROL_CONCEPTS") or os.path.join(REPO, "design", "concepts")


def known_mods():
    """-> every concept folder of this tree. RM_CONTROL_MODS="A,B" names them for a test."""
    env = os.environ.get("RM_CONTROL_MODS")
    if env is not None:
        return [m for m in env.split(",") if m]
    d = concepts_dir()
    try:
        return sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)) and not x.startswith(("_", ".")))
    except OSError:
        return []


def mod_folders():
    """-> the mods with a shipping folder (src/RimMandrake|RimStarWars|RimUtinni/<Mod>/About/About.xml), seeded or
    not. RM_CONTROL_MOD_FOLDERS="A,B" names them for a test."""
    env = os.environ.get("RM_CONTROL_MOD_FOLDERS")
    if env is not None:
        return [m for m in env.split(",") if m]
    out = []
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        d = os.path.join(REPO, "src", tier)
        try:
            out += sorted(x for x in os.listdir(d) if os.path.isfile(os.path.join(d, x, "About", "About.xml")))
        except OSError:
            pass
    return out


def scope_of(t, strict=True, unseeded=False):
    """'all' | 'Mod' | 'mod:M' | 'item:ID' | a RIMMANDRAKE_/RIMMASTER_ id | 'family:F' | a family name |
    'role:R' -> the canonical scope. Raises Refused with the nearest names. unseeded: a mod with a shipping folder
    and no place in the pipeline yet is a mod too (`pipe off|on`: an admitted mod is switched off before its seed;
    RIMMANDRAKE_HOLD_NEW_CONCEPT_DISABLED_DESIGNER_CHAINS)."""
    t = str(t or "").strip()
    if t == "all":
        return "all"
    kind, _, name = t.partition(":")
    if not name:
        kind, name = None, t
    if kind == "unit" or (kind is None and name.startswith("rm-")):
        # a run's unit, as `pipe stop` takes it: `on`/`off` accept every scope `stop` does
        # (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT: `pipe on unit:<u>` was "no scope kind")
        return "unit:" + (name[:-len(".service")] if name.endswith(".service") else name)
    if kind == "item" or (kind is None and (name.startswith("RIMMANDRAKE_") or name.startswith("RIMMASTER_"))):
        return "item:" + name
    if kind == "family" or (kind is None and name in FAMILIES):
        if name not in FAMILIES:
            raise Refused("no launch family %r; families: %s" % (name, ", ".join(FAMILIES)))
        return "family:" + name
    if kind == "role":
        return "role:" + name
    if kind == "game":
        import game_names               # ArchBig, archsmall, b, archmagi.b -> the store's key, game:<letter>
        try:
            return "game:" + game_names.letter(name)
        except game_names.GameNameError as e:
            raise Refused(str(e))
    if kind == "art":
        if name not in ARTS:
            raise Refused("no kind of drawing %r; kinds: %s" % (name, ", ".join(ARTS)))
        return "art:" + name
    if kind not in (None, "mod"):
        raise Refused("no scope kind %r (all, mod:, item:, family:, role:, game:, unit:, art:)" % kind)
    m = key(name)
    if strict:
        mods = known_mods()
        folders = mod_folders() if unseeded else []
        if m not in mods and m not in folders:
            near = difflib.get_close_matches(m, mods + [f for f in folders if f not in mods], 4, .3)
            raise Refused("no mod %r in the pipeline; nearest: %s" % (m, ", ".join(near) or ", ".join(mods[:6])))
    return "mod:" + m


def run_scopes(spec):
    """The scopes a run lives in: a live switch on any of them refuses it."""
    out = ["all", "family:" + str(spec.get("family"))]
    if spec.get("unit"):                # `pipe off unit:<u>` keeps a unit that reuses its name from running again
        u = str(spec["unit"])
        out.append("unit:" + (u[:-len(".service")] if u.endswith(".service") else u))
    if spec.get("mod"):
        out.append("mod:" + key(spec["mod"]))
    for m in spec.get("mods") or []:    # a fleet over several mods: any one held or off refuses it
        out.append("mod:" + key(m))
    if spec.get("item"):
        out.append("item:" + spec["item"])
    if spec.get("role"):
        out.append("role:" + spec["role"])
    if spec.get("game"):                # the game an in-game run drives: `pipe off game:a` keeps every run off it
        import game_names               # a spec naming ArchSmall lives in the store's scope game:b
        try:
            out.append("game:" + game_names.letter(spec["game"]))
        except game_names.GameNameError:
            out.append("game:" + str(spec["game"]).strip().lower())     # unknown: its own scope, never another game's
    if spec.get("art"):
        out.append("art:" + spec["art"])
    return out


def game_held(game, p=None, now=None):
    """-> why game `game` is held (a live `pipe off game:<g>` switch), or None. Raises Unreadable when the store cannot
    be read, so a reader can never take "could not look" for "not held". The per-game hold: the owner walks game a, and
    every run that can use game b goes there (RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_FOLDER_SHARED_WITH_FIRST; his words,
    2026-11-20 3:40 PM PST: "You should not have been waiting for the game. there are two games")."""
    import game_names
    g = game_names.letter("a" if game is None or not str(game).strip() else game)
    c = read(p)
    try:
        rows = blocking(c, ["game:" + g], now)
    except sqlite3.Error as e:
        raise Unreadable(_err(e))
    finally:
        c.close()
    return describe(rows[0]) if rows else None


def game_holds(p=None, now=None):
    """-> {game: why} for every live game switch. Raises Unreadable."""
    return {r["scope"][5:]: describe(r) for r in switches(p, now) if r["scope"].startswith("game:")}


def _live(row, now):
    return row["until"] is None or now < float(row["until"])


# The scopes that SteveDesktop's own store keeps for its own runs and games (a stop at an easy spot, `pipe off unit:`,
# `pipe off game:`): they bind there beside Archmagi's copy. A `game:` letter is machine-local (`game:a` on Archmagi
# is ArchBig; on SteveDesktop it is Steve1), so Archmagi's copy's `game:` switches never bind on SteveDesktop
# (HARNESS_REPAIR_CAUSE_4847DE7F, 2026-12-11: `pipe off game:ArchBig` act ct_000944 refused Steve1's `rw_game.sh down`).
# Every other switch there (his holds; mod, all, family and role offs) is the copy's. 2026-12-05: SteveDesktop's
# store kept his Graffiti hold (ct_000030) after the Conductor lifted it on Archmagi (ct_000630), and the launcher and
# the fresh reader there refused Graffiti work for it.
LOCAL_SCOPES = ("item:", "unit:", "game:")
MACHINE_ONLY_SCOPES = ("game:",)


def on_copy(c):
    """-> True when `c` is this machine's own store and the switches and settings here are Archmagi's copy's
    (SteveDesktop: control_snapshot.use_snapshot). A checkout without control_snapshot reads its own store unless
    RM_CONTROL_SNAPSHOT explicitly requests a snapshot copy; an unreadable host probe or broken control_snapshot
    import raises Unreadable.
    The first test is a cheap superset of use_snapshot (its RM_CONTROL_SNAPSHOT, or a host that control_snapshot.
    is_stevedesktop could call SteveDesktop), so a query elsewhere never imports control_snapshot: that import (control_settings,
    tempfile, hashlib and their imports) took game_lock's query from about 850 to 20642 line events against its limit of
    10000 (selftest_game_lock, 2026-12-06)."""
    snap_env = os.environ.get("RM_CONTROL_SNAPSHOT")
    if not snap_env:
        raw_host = os.environ.get("RM_HOST")
        if raw_host is None:
            try:
                raw_host = socket.gethostname()
            except OSError as e:
                raise Unreadable("could not determine host for control snapshot: %s" % e) from e
            if not isinstance(raw_host, str) or not raw_host.strip():
                raise Unreadable("could not determine host for control snapshot: blank hostname")
        if "steve" not in raw_host.strip().lower():
            return False
    snap = None
    try:
        import control_snapshot as snap
    except ModuleNotFoundError as e:
        if e.name != "control_snapshot":
            raise Unreadable("control_snapshot import failed: %s" % e) from e
    except ImportError as e:
        raise Unreadable("control_snapshot import failed: %s" % e) from e
    if snap is None:
        if snap_env:
            raise Unreadable("RM_CONTROL_SNAPSHOT is set but control_snapshot module is unavailable")
        return False
    if not snap.use_snapshot():
        return False
    f = next((r[2] for r in c.execute("PRAGMA database_list").fetchall() if r[1] == "main"), None)
    return bool(f) and os.path.realpath(f) == os.path.realpath(db_path())


def blocking(c, scopes, now=None):
    """-> the live switch rows on any of `scopes` (owner first, then control; the narrowest scope last). On SteveDesktop
    the rows are those of Archmagi's copy (excluding machine-local scopes such as `game:`, whose letters name Archmagi's
    games, not SteveDesktop's), and the local store's own scopes (LOCAL_SCOPES); a copy that cannot be read raises
    Unreadable when any requested scope reads the copy, never falls back to the local store."""
    now = time.time() if now is None else now
    q = "SELECT * FROM switches WHERE scope IN (%s)" % ",".join("?" * len(scopes))
    rows = [r for r in c.execute(q, scopes).fetchall() if _live(r, now)]
    if on_copy(c):
        local_rows = [r for r in rows if r["layer"] != "owner" and str(r["scope"]).startswith(LOCAL_SCOPES)]
        copy_scopes = [s for s in scopes if not str(s).startswith(MACHINE_ONLY_SCOPES)]
        if copy_scopes:
            sw, _, why = _switches_of_copy(now)
            if sw is None:
                raise Unreadable("Archmagi's copy of the switches: %s" % why)
            copy_rows = [r for r in sw if r["scope"] in copy_scopes]
            have = {(r["scope"], r["layer"]) for r in copy_rows}
            rows = copy_rows + [r for r in local_rows if (r["scope"], r["layer"]) not in have]
        else:
            rows = local_rows
    return sorted(rows, key=lambda r: (0 if r["layer"] == "owner" else 1, scopes.index(r["scope"])))


def _extra(r):
    try:
        return json.loads(r["extra"]) if r["extra"] else {}
    except (ValueError, TypeError):
        return {}


# The Conductor's pass of a broad off (item RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO): a hand launch
# was refused by `all` off (2026-11-29 12:03 PM PST), so the Conductor switched `all` on, launched and switched it off;
# in those two gaps the ticket lane started two runs his order had stopped. A launch spec that carries `despite_off`
# (the Conductor's WHY: `detached_helper.py launch --despite-off`) passes the control-layer off of `all` and of its own
# family, and no switch moves. His owner hold, the one-mod rule and every narrow off (a mod, a game, an item, a unit, a
# role) still refuse it. A launched run (RM_ROLE_UNIT set) that gives it is refused at admission.
def despite_off_passes(r, spec):
    """-> True when switch row `r` is a control off of `all` or of the run's own family and `spec` carries the
    Conductor's despite_off WHY. Pure."""
    why = (spec or {}).get("despite_off")
    return (isinstance(why, str) and bool(why.strip()) and r["layer"] == "control"
            and r["scope"] in ("all", "family:%s" % (spec or {}).get("family")))


# The ordered fix (item RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD): the owner ordered a two-line
# FlowWorks guard landed now while `pipe off FlowWorks` (act ct_000395) stood, and the launcher and the fresh
# reader each refused it (2026-12-05). A spec that carries `ordered_fix` ({why, by, per_ruling|owner_said}: the
# Conductor window's or the owner's order, from `detached_helper.py launch --ordered-fix`, or a hand gate's --ordered)
# passes the control-layer off of the mods it names, of `all` and of its own family, and the one-mod rule. His owner
# hold and every narrow off (an item, a unit, a game, a role) still refuse it. Each pass is an act of kind
# ordered_fix that names who ordered it, why and what it passed. Rules: root CLAUDE.md §A fault of form is repaired
# where it is found, "His word and the Conductor's act are not refused".
HAND_ORDER = "detached_helper.py launch --ordered-fix \"<why>\" (the Conductor window or the owner)"


def valid_order(order):
    """-> True when `order` is an ordered fix: a dict with a WHY. Pure."""
    return isinstance(order, dict) and isinstance(order.get("why"), str) and bool(order["why"].strip())


def spec_mods(spec):
    """-> the mods a spec names (mod, then mods), key form, in order. Pure."""
    out = []
    for m in [(spec or {}).get("mod")] + list((spec or {}).get("mods") or []):
        k = key(m) if m else ""
        if k and k.lower() != "none" and k not in out:
            out.append(k)
    return out


def _said(r):
    """-> his words on switch row `r` (a `pipe off --owner-said` of his), or "". Pure."""
    try:
        return str(r["said"] or "").strip()
    except (KeyError, IndexError, TypeError):
        return ""


def ordered_fix_passes(r, spec):
    """-> True when switch row `r` is a control off of `all`, of the run's own family or of one of the spec's mods, and
    `spec` carries an ordered fix. A standing hold never passes. A launch order (`auto`: the Conductor window's hand launch carried no --ordered-fix,
    so its launch is the order; gate_order) never passes a stop that carries his words. Pure."""
    order = (spec or {}).get("ordered_fix")
    import temporary_stop
    if not valid_order(order) or r["layer"] != "control" or temporary_stop.kind(r) == "standing":
        return False
    if order.get("auto") and _said(r):
        return False
    scope = str(r["scope"])
    return (scope in ("all", "family:%s" % (spec or {}).get("family"))
            or (scope.startswith("mod:") and scope[4:] in spec_mods(spec)))


# The path to pass that a refusal owes when an ordered fix would pass it. On 2026-12-05 the launcher refused two fixes
# that the owner had ordered and named only how to switch the mod on; the flag stood in no refusal and on no card.
ORDER_PATH = (" A fix that the owner or the Conductor window orders passes this stop, and the stop stays: "
              "detached_helper.py launch --ordered-fix \"<why>\" (from the Conductor window: "
              "fresh_reader.py read --ordered \"<why>\").")


def order_path(r, spec):
    """-> ORDER_PATH when an ordered fix would pass switch row `r` for the run `spec` (a control off of `all`, of the
    run's family or of one of its mods, or the one-mod rule's row) and the spec carries no order; else "". A refusal
    that no order passes (his owner hold, a narrow off) names no such path. Pure."""
    spec = dict(spec or {})
    if valid_order(spec.get("ordered_fix")):
        return ""
    if r["layer"] == "rule":
        return ORDER_PATH
    return ORDER_PATH if ordered_fix_passes(r, dict(spec, ordered_fix={"why": "probe", "by": "probe"})) else ""


# A run that acts on a held game for the hold's own purpose (the walk card holds the game with `pipe off game:<g>`, stages
# the walk with walk_stage.py --despite-hold WHY, then orders a fresh judge beside it; the judge's look was refused by that
# hold with no way past, 2026-12-11). A spec that names a game and carries `despite_hold` (a WHY) passes the control-layer
# off of that game's scope only, as game_lock's --despite-hold does. His owner layer and every other switch still refuse.
def despite_hold_passes(r, spec):
    """-> True when switch row `r` is the control-layer off of the spec's own game and `spec` carries a despite_hold
    WHY. Pure."""
    spec = spec or {}
    why = spec.get("despite_hold")
    if not (isinstance(why, str) and why.strip() and spec.get("game") and r["layer"] == "control"):
        return False
    scopes = [x for x in run_scopes({"game": spec["game"]}) if x.startswith("game:")]
    return r["scope"] in scopes


def provider_scoped(r):
    """-> True when switch row `r` holds one model provider only (`pipe off ... --provider codex`). A gate that decides
    whether a piece of work may run at all (the fresh reader) never reads such a row as a stop of
    its own: the provider's own door refuses that provider's calls (codex_art_only.py), and the work goes on another
    provider. Reading it as a full stop made `fresh_reader.py read` refuse every read under the art-only Codex stop
    (2026-12-20). Pure."""
    return _extra(r).get("provider") in ("claude", "codex", "gemini")


def run_provider(spec):
    """The model provider for a launch or preflight. A Claude model through agy still uses Claude."""
    model = str(spec.get("model") or "").strip().lower()
    if model.startswith("claude-") or model in ("sonnet", "opus", "fable", "haiku"):
        return "claude"
    if model.startswith("gemini-"):
        return "gemini"
    if model.startswith("gpt-") or model == "codex":
        return "codex"
    provider = spec.get("provider") or {"codex_lane": "codex", "gemini_lane": "gemini"}.get(spec.get("family"))
    return "gemini" if provider == "agy" else provider or "claude"


# A provider stop that names kinds it lets through (`pipe off all --provider codex --except-kind art`: his order of
# 2026-12-20, S20261221T065703Z-a67b, Codex is for art generation only). A job carries its kind: JOB_KINDS. The kind of
# a launch spec is its `work` (art | design | pipeline) or, for the Codex door's direct callers, the kind the caller
# declares (codex_art_only.kind_of); a job that declares none is `other` and the stop holds it.
JOB_KINDS = ("art", "audio", "design", "pipeline", "other")


def spec_kind(spec):
    """-> the kind of a job: its `work` when that is a kind, else `other`. Pure."""
    w = str((spec or {}).get("kind") or (spec or {}).get("work") or "").strip().lower()
    return w if w in JOB_KINDS else "other"


def except_kind_passes(r, spec):
    """-> True when provider-stop row `r` names the kind of `spec` among the kinds it lets through. A launch named art whose
    item asks for a judgement makes no picture and does not pass (codex_art_only.judging). Pure."""
    kinds = _extra(r).get("except_kind")
    kind = spec_kind(spec)
    if kind == "art":
        import codex_art_only
        if codex_art_only.judging((spec or {}).get("item")):
            kind = "other"
    return isinstance(kinds, list) and kind in kinds


def run_passes(r, spec):
    """-> True when an allowance of the run lets it through switch row `r` (the Conductor's despite_off, an ordered fix, or a despite_hold on its own game). Pure."""
    provider = _extra(r).get("provider")
    return ((r["layer"] == "control" and provider in ("claude", "codex", "gemini")
             and (provider != run_provider(spec) or except_kind_passes(r, spec)))
            or despite_off_passes(r, spec) or ordered_fix_passes(r, spec) or despite_hold_passes(r, spec))


def blocking_run(c, spec, now=None):
    """-> blocking() over a run's scopes, less the rows that an allowance of the run lets it through (run_passes)."""
    return [r for r in blocking(c, run_scopes(spec), now) if not run_passes(r, spec)]


def own_unit(env=None):
    """-> the unit this process runs in (RM_DETACHED_UNIT, then RM_ROLE_UNIT, `.service` dropped), or None."""
    env = os.environ if env is None else env
    u = (env.get("RM_DETACHED_UNIT") or env.get("RM_ROLE_UNIT") or "").strip()
    return (u[:-len(".service")] if u.endswith(".service") else u) or None


def gate_order(c, mods, hand=None, env=None, own_fix=False):
    """-> the ordered fix that lets a gate (the fresh reader) pass a control off of `mods`, or None.
    A launched run's order is read from its own admitted spec in the store (a run never gives itself one): it covers
    the mods that spec names. A spec with no ordered_fix but a `launch_order` (the Conductor window's or the owner's hand
    launch, detached_helper.launch_order) gives the same order marked `auto`: it never passes a stop with his words
    (ordered_fix_passes). A principal's (the Conductor window's, the owner's) `hand` WHY covers `mods`. Raises
    Refused when a launched run or another seat gives `hand`, with the path to pass. `own_fix`: the gate reads the
    run's own landed fix (the fresh reader): an order whose spec and brief name no mod covers `mods`,
    so a direct line whose brief names no repo path gets its fix read (line
    RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E)."""
    import principal
    env = os.environ if env is None else env
    mods = [key(m) for m in mods or [] if m]
    if hand is not None and str(hand).strip():
        by = principal.who(env=env)
        if by is None:
            raise Refused("an ordered fix is the Conductor window's or the owner's: %s gives none here; the order "
                          "travels with the launch: %s" % (own_unit(env) or "this seat", HAND_ORDER))
        return {"why": str(hand).strip(), "by": by, "mods": mods, "unit": None}
    unit, order, covered = _own_order(c, env, mods)
    if own_fix and order and not covered:
        covered = list(mods)
    if not valid_order(order) or not mods or any(m not in covered for m in mods):
        return None
    return dict(order, mods=covered, unit=unit)


def _own_order(c, env, mods=()):
    """-> (unit, the order of this run's admitted spec or None, the mods it covers). A spec that cannot be read
    raises Unreadable: the gate stops and says so, never "no order"."""
    unit = own_unit(env)
    if not unit:
        return None, None, []
    row = c.execute("SELECT spec FROM runs WHERE unit=? AND state IN (%s) ORDER BY admitted_at DESC LIMIT 1"
                    % ",".join("?" * len(LIVE_STATES)), (unit,) + tuple(LIVE_STATES)).fetchone()
    try:
        spec = json.loads(row["spec"]) if row else {}
    except (TypeError, ValueError) as e:
        raise Unreadable("the admitted spec of run %s cannot be read (%s)" % (unit, e)) from e
    order = spec.get("ordered_fix")
    if not valid_order(order) and valid_order(spec.get("launch_order")):
        # the Conductor window's hand launch with no --ordered-fix: the launch itself is the order, for the gates inside
        # the run only (admission, the start check and a later off never read `launch_order`). Two runs on 2026-12-15
        # (Pyrelands, LeaningScrub) ended FRESH READ: NOT RUN for want of the flag. Item
        # RIMMANDRAKE_A_WORKER_THE_CONDUCTOR_WINDOW_LAUNCHES_ON_A_PIPE
        order = dict(spec["launch_order"], auto=True)
    # the mods the spec names, and the mods whose files the launch's brief names (the order's own `mods`, written by
    # detached_helper.brief_off_note): a direct line names no mod in its spec, so its order covered nothing and its
    # fresh read was refused (rm-detached-bench-rimmandrake-repair-shorten-and-check-eve-1797319071, 2026-12-14)
    covered = spec_mods(spec)
    if valid_order(order):
        named = order.get("mods")
        if named is None and env.get("RM_BRIEF"):
            named = _brief_order_mods(env["RM_BRIEF"], mods)
        covered += [k for k in (key(m) for m in named or [] if m) if k and k not in covered]
    return unit, (order if valid_order(order) else None), covered


def _brief_order_mods(brief_path, mods):
    """-> the mods the launcher's brief names, read as brief_off_note reads them at launch (its paths, and each of
    `mods` named in prose), for an order launched with no `mods`: a launch before the brief was read for its mods'
    names (RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE, 11:45 PST 2026-12-15) left an order that covers
    nothing, as the LeaningScrub run launched at 11:35 PST found (RIMMANDRAKE_CENSUS_LEANINGSCRUB_WALK_FIXES_THEN_RERUN_TWO).
    An unreadable brief names none."""
    import detached_helper as DH
    try:
        with open(brief_path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    return DH.brief_mods(text) + [key(m) for m in mods or () if m and DH._names_mod(text, key(m))]


def order_gap(c, mods, env=None):
    """-> one line for a gate's refusal when this run carries an order that does not cover `mods`, else "". Three
    ordered runs on 2026-12-15 read the gate's "an ordered fix passes this stop: launch with --ordered-fix" and
    reported they had been launched with none, while their order stood on their spec covering no mod
    (RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE)."""
    env = os.environ if env is None else env
    unit, order, covered = _own_order(c, env, mods)
    missing = [m for m in (key(x) for x in mods or [] if x) if m not in covered]
    if not order or not missing:
        return ""
    return (" This run (%s) carries %s (%s: %s) that covers %s, not %s: the launch takes the order's mods from the "
            "brief's paths and names. Path to pass: the Conductor window runs fresh_reader.py read --ordered \"<why>\" "
            "for this fix." % (
                unit, "a launch order" if order.get("auto") else "an ordered fix", order.get("by"), order.get("why"),
                ", ".join(covered) if covered else "no mod", ", ".join(missing)))


def _order_act(c, order, gate, passed, subject, now=None, **after):
    """Write one act of kind ordered_fix inside the caller's transaction: who ordered it, why, and what it passed."""
    return _act(c, "ordered_fix", subject, {"passed": passed},
                dict({"gate": gate, "by": order.get("by"), "unit": order.get("unit"), "mods": order.get("mods")},
                     **({"launch_order": True} if order.get("auto") else {}), **after),
                order["why"], owner_said=order.get("owner_said"), per_ruling=order.get("per_ruling"), now=now)


def record_order_pass(order, gate, passed, subject, p=None, now=None, c=None):
    """Record a gate's pass of `passed` (scopes or rule texts) by `order`: one ordered_fix act on `subject`. On the
    caller's transaction `c` when given. -> the act."""
    if c is not None:
        return _order_act(c, order, gate, passed, subject, now)
    with txn(p) as c2:
        return _order_act(c2, order, gate, passed, subject, now)


def describe(r):
    import game_names                   # a game's scope reads by its name (game:ArchBig); the store keeps game:a
    sc = game_names.show_scope(r["scope"])
    if r["layer"] == "owner":
        return "HELD BY OWNER (%s, %s): %s" % (sc, r["date"] or "?", r["said"] or r["why"])
    if r["until"] and _extra(r).get("temporary_stop"):     # a Temporary Stop: its age-out, read with no tz database
        left = float(r["until"]) - time.time()             # (game_lock's query imports no zoneinfo: its line budget)
        until = " TEMPORARY STOP, ages out in %s" % ("%d h" % (left // 3600) if left >= 3600 else "%d min" % (left // 60))
    else:
        until = " until %s" % pac(r["until"]) if r["until"] else ""
    ok = ""
    if _extra(r).get("provider"):
        ok += "; provider=%s" % _extra(r)["provider"]
        if _extra(r).get("except_kind"):
            ok += ", except kind %s" % "/".join(_extra(r)["except_kind"])
    return "OFF (%s, act %s at %s%s%s): %s" % (sc, r["act"], r["at_pacific"], until, ok, r["why"])


def _in_scope(r, scope):
    try:
        spec = json.loads(r["spec"] or "{}") or dict(r)
    except ValueError:
        spec = dict(r)
    return scope == "unit:" + r["unit"] or scope in run_scopes(spec)


def _cancel_in_scope(c, scope, why, now, keep=None):
    """Cancel every admitted (unstarted) run in `scope`, releasing its reservations. keep(spec) -> True keeps one. -> [unit]."""
    out = []
    for r in c.execute("SELECT * FROM runs WHERE state='admitted'").fetchall():
        if _in_scope(r, scope) and not (keep and keep(json.loads(r["spec"] or "{}"))):
            c.execute("UPDATE runs SET state='cancelled', ended_at=?, why=? WHERE id=?", (now, why, r["id"]))
            out.append(r["unit"])
    return out


def _withdraw_stops(c, rows, now):
    """Withdraw the stop orders in `rows` that their run has not yet obeyed. -> (withdrawn, obeyed): a pending order
    (not yet delivered) is withdrawn silently; a delivered one ('seen') becomes 'withdrawn_owed', and the run's hook
    tells it once that the order is withdrawn; an order whose run already ended ('done', 'escalated') is obeyed and is
    listed, never revived. Item RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_SEVEN_REFUSALS_ONE_NIGHT."""
    withdrawn, obeyed = [], []
    for r in rows:
        r = dict(r)
        if r["state"] in ("pending", "seen"):
            c.execute("UPDATE stops SET state=?, ended_at=? WHERE id=? AND state=?",
                      ("withdrawn" if r["state"] == "pending" else "withdrawn_owed", now, r["id"], r["state"]))
            withdrawn.append(r)
        elif r["state"] in ("done", "escalated"):
            obeyed.append(r)
    return withdrawn, obeyed


def _stop_rows_in(c, scope):
    """The stop orders a `pipe on <scope>` lifts: a unit's own, or those of a stop act on exactly that scope."""
    if scope.startswith("unit:"):
        return c.execute("SELECT * FROM stops WHERE unit=?", (scope[5:],)).fetchall()
    return c.execute("SELECT s.* FROM stops s JOIN acts a ON a.id=s.act WHERE a.kind='stop' AND a.scope=?",
                     (scope,)).fetchall()


def switch(scope, off, why, layer="control", until=None, said=None, owner_said=None, per_ruling=None, idem=None,
           p=None, now=None, date=None, extra=None, *, expect_act=None):
    """Write one switch. off=True: the row is written and every unstarted run in scope is cancelled, in ONE
    transaction. off=False: remove the row of that layer, or skip if expect_act names a different act. -> dict."""
    now = time.time() if now is None else now
    if layer not in LAYERS:
        raise Refused("no layer %r" % layer)
    if layer == "owner" and not (said or owner_said):
        raise Refused("his hold carries his words (--owner-said)")
    if extra and "provider" in extra and extra["provider"] not in ("claude", "codex", "gemini"):
        raise Refused("switch provider must be claude, codex or gemini")
    if extra and "except_kind" in extra:
        kinds = extra["except_kind"]
        if not (extra.get("provider") and isinstance(kinds, list) and kinds
                and all(isinstance(k, str) and k in JOB_KINDS for k in kinds)):
            raise Refused("--except-kind needs --provider and names kinds from %s" % ", ".join(JOB_KINDS))
    try:
        res = _switch(scope, off, why, layer, until, said, owner_said, per_ruling, idem, p, now, date, extra,
                      expect_act)
        if res.get("act") and not res.get("replayed"):
            import control_snapshot as SNAP
            SNAP.notify_act(p)
        if not off and scope.startswith("game:") and p is None and not res.get("changed_since_read"):
            res["guard"] = _guard_resume(scope[5:])
        elif off and scope.startswith("game:") and p is None and not res.get("changed_since_read"):
            res["guard"] = _guard_pause(scope[5:])
        return res
    finally:
        if scope == "all":      # the containment permit follows the all-switch from every caller, not only `pipe`
            permit_sync(p=p, now=now)


def _guard_resume(game):
    """`pipe on game:<g>` lifted a switch: the launch guard, which went OFF for his walk, comes back for that game
    (launch_behind.resume: it reads the game's hold again and leaves the guard off while any hold stays). Best effort,
    never raises: a pipe act never fails on the guard. -> the line to show."""
    try:
        utils = os.path.join(HERE, "..", "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import launch_behind
        return launch_behind.resume(game)["line"]
    except Exception as e:      # noqa: BLE001
        return "guard: COULD NOT RESUME (%s: %s)" % (type(e).__name__, e)


def _guard_pause(game):
    """`pipe off game:<g>` held a game for his look: pause every live launch guard at once (walk.md: a held game has no
    background launch guard). Best effort, never raises: a pipe act never fails on the guard. -> the line to show."""
    try:
        utils = os.path.join(HERE, "..", "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import launch_behind
        return launch_behind.pause(game)["line"]
    except Exception as e:      # noqa: BLE001
        return "guard: COULD NOT PAUSE (%s: %s)" % (type(e).__name__, e)


def _switch(scope, off, why, layer, until, said, owner_said, per_ruling, idem, p, now, date, extra, expect_act):
    with txn(p) as c:
        hit = _idem_hit(c, idem)
        if hit:
            return {"act": hit, "replayed": True, "cancelled": [], "before": None, "still": [], "had": True}
        old = c.execute("SELECT * FROM switches WHERE scope=? AND layer=?", (scope, layer)).fetchone()
        if expect_act is not None and (old is None or old["act"] != expect_act):
            return {"act": None, "changed_since_read": True}
        before = "OFF" if old and _live(old, now) else "ON"
        cancelled = []
        missing = []
        if off:
            if layer == "control":      # a Temporary Stop or a standing hold, never unclassed (temporary_stop.py)
                import temporary_stop as TS
                until, extra, missing = TS.repair(scope, why, said or owner_said, until, extra, now)
            # the act carries every field of the row it writes, so a restore from the acts file rebuilds the row
            row_said, row_date, row_extra = said or owner_said, date or utc(now)[:10], json.dumps(extra) if extra else None
            a = _act(c, "off" if layer == "control" else "hold", scope, dict(old) if old else None,
                     {"layer": layer, "why": why, "until": until, "said": row_said, "date": row_date,
                      "extra": row_extra}, why, owner_said, per_ruling, idem, now=now)
            c.execute("INSERT OR REPLACE INTO switches (scope, layer, why, said, date, until, act, at_pacific, who, "
                      "extra) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (scope, layer, why.strip(), row_said, row_date, until, a["id"],
                       a["at_pacific"], a["who"], row_extra))
            row = c.execute("SELECT * FROM switches WHERE scope=? AND layer=?", (scope, layer)).fetchone()
            cancelled = _cancel_in_scope(c, scope, why, now, keep=lambda sp: run_passes(row, sp))
        else:
            if layer == "control" or old:
                stop_scope = ("hold:" + scope.removeprefix("mod:")) if layer == "owner" else scope
                pend = [r for r in _stop_rows_in(c, stop_scope) if r["state"] in ("pending", "seen")]
                if pend:
                    a = _act(c, "on" if layer == "control" else "lift", scope, dict(old) if old else None,
                             {"withdrawn": [r["id"] for r in pend]}, why, owner_said, per_ruling, idem, now=now)
                    wd, _ = _withdraw_stops(c, pend, now)
                    if old:
                        c.execute("DELETE FROM switches WHERE scope=? AND layer=?", (scope, layer))
                    still = [describe(r) for r in blocking(c, [scope], now)]
                    return {"act": a, "before": before, "cancelled": [], "still": still, "replayed": False,
                            "had": True, "withdrawn": wd}
            if not old:
                still = [describe(r) for r in blocking(c, [scope], now)]
                return {"act": None, "before": "ON" if not still else "OFF", "cancelled": [], "still": still,
                        "replayed": False, "had": False}
            a = _act(c, "on" if layer == "control" else "lift", scope, dict(old), None, why, owner_said, per_ruling,
                     idem, now=now)
            c.execute("DELETE FROM switches WHERE scope=? AND layer=?", (scope, layer))
        still = [describe(r) for r in blocking(c, [scope], now)]
        return {"act": a, "before": before, "cancelled": cancelled, "still": still, "replayed": False,
                "had": bool(old), "replaced": dict(old) if off and old and _live(old, now) else None,
                "missing": missing, "temporary_stop": (extra or {}).get("temporary_stop") if off else None}


def switches(p=None, now=None):
    """-> every live switch row. Raises Unreadable."""
    now = time.time() if now is None else now
    return [r for r in _q("SELECT * FROM switches ORDER BY scope, layer", p=p) if _live(r, now)]


def blocked(spec, p=None, now=None):
    """-> why a run with this spec would be refused by a switch now, or None. Raises Unreadable."""
    c = read(p)
    try:
        rows = blocking_run(c, spec, now)
    except sqlite3.Error as e:
        raise Unreadable(_err(e))
    finally:
        c.close()
    return (rows[0]["why"] if rows[0]["layer"] == "rule" else describe(rows[0])) if rows else None


def mod_holds(p=None, now=None):
    """-> {mod: hold-shaped row} for every live switch on a mod scope (mod_owner_hold.load merges it, so every hold
    reader honours it). His owner rows carry his words and date; `pipe off <Mod>` rows read control=True."""
    out = {}
    for s in switches(p, now):
        if not s["scope"].startswith("mod:"):
            continue
        m = s["scope"][4:]
        if s["layer"] == "owner":
            row = {"mod": m, "date": s["date"] or "", "said": s["said"] or s["why"], "store": True, "act": s["act"]}
            try:
                row.update(json.loads(s["extra"]) if s["extra"] else {})
            except ValueError:
                pass
            out[m] = row
        else:
            out.setdefault(m, {"mod": m, "date": (s["date"] or ""), "said": s["why"], "control": True,
                               "act": s["act"], "at_pacific": s["at_pacific"], "until": s["until"]})
    return out


def heartbeat(name, p=None):
    """The live store was read just now by `name` (the tick): touch <store dir>/<name>, the reading the item's --live
    promise and the deadman check. A test store writes none. Never raises."""
    p = p or db_path()
    if not is_live(p):
        return None
    f = os.path.join(os.path.dirname(os.path.abspath(p)), name)
    try:
        with open(f, "w", encoding="ascii") as fh:
            fh.write("%s\n" % utc(time.time()))
        return f
    except OSError:
        return None


SAID_BINDING_KEY = "said_binding"   # the one switch of the binding of his words (said.py hooks, wake); absent = ON


def said_binding(c=None, p=None):
    """-> {"on": bool, "who", "at", "why", "set": bool}: the switch of the binding of his words, read from this
    host's store. No row means ON (shipped state), set=False. Raises Unreadable when the store cannot be read."""
    own = c is None
    if own:
        c = read(p)
    try:
        row = c.execute("SELECT v FROM meta WHERE k=?", (SAID_BINDING_KEY,)).fetchone()
    except sqlite3.Error as e:
        raise Unreadable(_err(e))
    finally:
        if own:
            c.close()
    if row is None:
        return {"on": True, "who": "", "at": "", "why": "shipped state", "set": False}
    try:
        d = json.loads(row[0])
        return {"on": bool(d["on"]), "who": str(d.get("who", "")), "at": str(d.get("at", "")),
                "why": str(d.get("why", "")), "set": True}
    except (ValueError, KeyError, TypeError) as e:
        raise Unreadable("meta %s holds %r: %s" % (SAID_BINDING_KEY, row[0], e))


def set_said_binding(on, why, p=None, now=None):
    """Switch the binding of his words ON or OFF in this host's store, with one audit act. -> the new said_binding()."""
    now = time.time() if now is None else now
    why = (why or "").strip() or "no reason given"
    with txn(p) as c:
        before = said_binding(c)
        val = {"on": bool(on), "who": who(), "at": pac(now), "why": why}
        _act(c, "note", SAID_BINDING_KEY, {"on": before["on"]}, {"on": bool(on)}, why, now=now)
        c.execute("INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", (SAID_BINDING_KEY, json.dumps(val)))
    return said_binding(p=p)


def said_binding_line(s):
    return "binding of his words: %s (set by %s at %s: %s)" % (
        "ON" if s["on"] else "OFF", s["who"] or "nobody (shipped state)", s["at"] or "-", s["why"])


# The Conductor may lift his hold too (owner, by card 2026-11-19: "yes... but Conductor should also be able to lift a
# Hold. We work together, don't use me as a bottleneck alone."): cited by this item id, with the Conductor's reason.
CONDUCTOR_LIFT = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE"


def lift_owner(mod, said=None, date=None, p=None, now=None, held_said=None, per_ruling=None, why=None):
    """Lift his hold on `mod` in the store, and remember the lifted (mod, date), so the file mirror's row stops holding
    at once. The authority is his words (`said`) or the Conductor's lift (`per_ruling` CONDUCTOR_LIFT and its `why`,
    recorded as the Conductor's act: no owner_said), never both, never neither. -> the store row lifted, or None when
    the store held no row for it."""
    his = isinstance(said, str) and bool(said.strip())
    cond = (per_ruling or "").strip() == CONDUCTOR_LIFT and isinstance(why, str) and bool(why.strip())
    if his == bool(per_ruling):
        raise Refused("lifting his hold takes his words (--said) or the Conductor's lift (--per-ruling %s --why "
                      "\"...\"), one of them" % CONDUCTOR_LIFT)
    if not his and not cond:
        raise Refused("the Conductor's lift cites --per-ruling %s and carries --why" % CONDUCTOR_LIFT)
    now = time.time() if now is None else now
    with txn(p) as c:
        old = c.execute("SELECT * FROM switches WHERE scope=? AND layer='owner'", ("mod:" + key(mod),)).fetchone()
        d = date or (old["date"] if old else "") or ""
        w = held_said if held_said is not None else (old["said"] if old else "") or ""
        if his:
            text, kw = "his hold lifted: %s" % said.strip(), {"owner_said": said.strip()}
        else:
            text, kw = "the Conductor lifted his hold: %s" % why.strip(), {"per_ruling": CONDUCTOR_LIFT}
        _act(c, "lift", "mod:" + key(mod), dict(old) if old else None, {"lifted": [key(mod), d, w]}, text,
             now=now, **kw)
        c.execute("DELETE FROM switches WHERE scope=? AND layer='owner'", ("mod:" + key(mod),))
        out = dict(old) if old else None
    import control_snapshot as SNAP
    SNAP.notify_act(p)
    return out


def lifted_owner(p=None):
    """-> {(mod, date, his words)} of his holds lifted through the store: a file row that is exactly one of them stops
    holding at once; a new hold (other words or another day) holds."""
    out = set()
    for a in _q("SELECT after FROM acts WHERE kind='lift' ORDER BY rev", p=p):
        try:
            m, d, w = json.loads(a["after"])["lifted"]
            out.add((m, d, w))
        except (ValueError, KeyError, TypeError):
            continue
    return out


def owner_lifts(p=None):
    """-> [(mod, date, his held words, his lifting words, the Conductor's reason)] of every lift of his hold through
    the store, oldest first: the mirror's `lifted` record (mod_owner_hold.mirror). His lift has the Conductor's reason
    None; the Conductor's lift has his lifting words ""."""
    out = []
    for a in _q("SELECT after, owner_said, per_ruling, why FROM acts WHERE kind='lift' ORDER BY rev", p=p):
        try:
            m, d, w = json.loads(a["after"])["lifted"]
        except (ValueError, KeyError, TypeError):
            continue
        cw = None
        if a["per_ruling"] == CONDUCTOR_LIFT and not a["owner_said"]:
            cw = (a["why"] or "").split(": ", 1)[-1]
        out.append((m, d, w, a["owner_said"] or "", cw))
    return out


def import_owner(holds, p=None, now=None):
    """Learn every row of his hold file the store lacks (mod_owner_hold.mirror before it
    writes): a row of a hold he lifted is not learned, and a mod the store already holds keeps the store's row (the
    store is the writer; the file is its mirror). Never removes a hold. -> lines."""
    import hashlib
    now = time.time() if now is None else now
    out = []
    lifted, held = lifted_owner(p), mod_holds(p, now)
    for m, h in sorted(holds.items()):
        if (m, h.get("date") or "", h["said"]) in lifted:   # a stale mirror row of a hold he lifted never holds again
            out.append("owner hold %s already lifted: not imported" % m)
            continue
        if held.get(m, {}).get("store"):
            out.append("owner hold %s already imported" % m)
            continue
        # the key carries his words: a new hold after a lift, same mod and day, is a new hold (round-four claim 10)
        r = switch("mod:" + m, True, "his hold (mod_owner_hold.json): " + h["said"], layer="owner", said=h["said"],
                   date=h.get("date"), idem="import:owner:%s:%s:%s" % (m, h.get("date"), hashlib.sha1(
                       h["said"].encode("utf-8")).hexdigest()[:12]), p=p, now=now, per_ruling="mod_owner_hold.json",
                   extra={k: v for k, v in h.items() if k == "design_allowed"} or None)
        out.append("owner hold %s %s" % (m, "already imported" if r["replayed"] else "imported (%s)" % r["act"]["id"]))
    return out


def hold_owner(mod, said, date=None, p=None, now=None, extra=None):
    """Write his hold on `mod` into the store, with his words (the one writer of his hold; mod_owner_hold.py hold, then
    its mirror). The same words held again while the hold stands change nothing; after a lift they hold again.
    -> switch()'s dict."""
    if not (isinstance(said, str) and said.strip()):
        raise Refused("his hold carries his words (--said)")
    now = time.time() if now is None else now
    d = date or utc(now)[:10]
    import hashlib
    idem = "hold:owner:%s:%s:%s" % (key(mod), d, hashlib.sha1(said.strip().encode("utf-8")).hexdigest()[:12])
    # the key replays only a hold that still stands: after a lift the same words, the same day, hold again
    cur = _q("SELECT said, date FROM switches WHERE scope=? AND layer='owner'", ("mod:" + key(mod),), p=p, one=True)
    if not (cur and cur["said"] == said.strip() and cur["date"] == d) and _q(
            "SELECT id FROM acts WHERE idem=?", (idem,), p=p, one=True):
        idem = None
    return switch("mod:" + key(mod), True, "his hold: " + said.strip(), layer="owner", said=said.strip(),
                  owner_said=said.strip(), date=d, extra=extra, p=p, now=now, idem=idem)


# ---------------------------------------------------------------- voids

def void(run, why, mod=None, owner_said=None, per_ruling=None, idem=None, p=None, now=None):
    """Void one run, exactly once: its result counts for nothing and it is not carried on. -> dict."""
    now = time.time() if now is None else now
    with txn(p) as c:
        old = c.execute("SELECT * FROM voids WHERE run=?", (run,)).fetchone()
        if old:
            a = c.execute("SELECT * FROM acts WHERE id=?", (old["act"],)).fetchone()
            return {"replayed": True, "act": dict(a) if a else {"id": old["act"], "rev": "?"},
                    "mod": old["mod"]}
        rr = c.execute("SELECT * FROM runs WHERE id=? OR unit=?", (run, run)).fetchone()
        rids = {run} | ({rr["id"], rr["unit"]} if rr else set())
        mod = key(mod) if mod else (rr["mod"] if rr else None)
        a = _act(c, "void", "run:" + run, None, {"void": True}, why, owner_said, per_ruling, idem, now=now)
        for x in rids:
            c.execute("INSERT OR IGNORE INTO voids VALUES (?,?,?,?,?,?)", (x, mod, a["id"], why.strip(), owner_said,
                                                                           now))
        return {"replayed": False, "act": a, "mod": mod, "unit": rr["unit"] if rr else run}


def voided(runs=None, p=None):
    """-> the set of voided runs, by run id and by unit name (of `runs`, when given). A stop books its void under the run
    id, and a reader asks by the unit: both names answer. Raises Unreadable."""
    rows = _q("SELECT v.run, r.unit FROM voids v LEFT JOIN runs r ON r.id = v.run", p=p)
    allv = {x for r in rows for x in (r["run"], r["unit"]) if x}
    return allv if runs is None else allv & set(runs)


def carry_stop(unit, p=None):
    """-> the stop that voided `unit` and leaves it to be carried on ({act, mode, scope, then, why}), or None. Yes only
    when EVERY void of the unit (by unit or run id) comes from a writing stop act (at_easy_spot or write_now) that does not end the work
    (stop_then). A kill, a hand void (`pipe void`) or a stop with --end is None: that
    run stays void and is not carried on. No void at all is None too. Raises Unreadable."""
    rr = _q("SELECT id FROM runs WHERE unit=? OR id=?", (unit, unit), p=p, one=True)
    ids = sorted({unit, "run_" + unit} | ({rr["id"]} if rr else set()))
    acts = {r["act"] for r in _q("SELECT act FROM voids WHERE run IN (%s)" % ",".join("?" * len(ids)), ids, p=p)}
    out = None
    for aid in sorted(acts):
        a = _q("SELECT * FROM acts WHERE id=?", (aid,), p=p, one=True)
        a = dict(a) if a else None
        if not a or a["kind"] != "stop":
            return None
        try:
            mode = json.loads(a["after"] or "{}").get("mode")
        except (TypeError, ValueError, AttributeError) as e:
            raise Unreadable("act %s: its after is not a JSON object (%s: %s)" % (aid, type(e).__name__, e))
        if mode not in ("at_easy_spot", "write_now") or stop_then(a) != "continue":
            return None
        out = {"act": a["id"], "mode": mode, "scope": a["scope"], "then": "continue", "why": a["why"]}
    return out


# ---------------------------------------------------------------- models and undo
def cmd_model(o):
    sys.path.insert(0, HERE) if HERE not in sys.path else None
    import role_models as RM
    import seat_model as SEAT_M
    if o.mod is None:
        return RM.listing_lines()
    seat = SEAT_M.resolve_seat_arg(o.mod)
    role = RM.resolve(o.mod) if seat is None else None
    if role is not None:
        if o.effort_pos is not None and o.effort_flag is not None:
            raise Refused("pipe model: give effort either as the third argument or --effort, not both")
        effort_val = o.effort_pos if o.effort_pos is not None else o.effort_flag
        if o.model is None and effort_val is None:
            return [RM.show_line(role)]
        if not (isinstance(o.why, str) and o.why.strip()):
            raise Refused("--why is required")
        res = RM.set_role(role, model_name=o.model, lvl=effort_val, why=o.why, owner_said=o.owner_said,
                          per_ruling=o.per_ruling, by_card=getattr(o, "by_card", None), idem=o.idem)
        return RM.format_write_lines(res)
    if seat is not None:
        if o.effort_pos is not None and o.effort_flag is not None:
            raise Refused("pipe model: give effort either as the third argument or --effort, not both")
        effort_val = o.effort_pos if o.effort_pos is not None else o.effort_flag
        if o.model is None and effort_val is None:
            return [SEAT_M.format_show_line(seat)]
        if not (isinstance(o.why, str) and o.why.strip()):
            raise Refused("--why is required")
        res = SEAT_M.set_seat(seat, model=o.model, effort=effort_val, why=o.why,
                              owner_said=o.owner_said, per_ruling=o.per_ruling,
                              by_card=getattr(o, "by_card", None), idem=o.idem)
        return SEAT_M.format_write_lines(res)
    raise Refused("pipe model takes a role or a seat window, not %r (./pipe model lists them)" % o.mod)


def undo(act_id, why, owner_said=None, per_ruling=None, p=None, now=None, *, by_card=None):
    """`pipe undo <act>`: a compensating act (critique 16). A setting goes back to its value before; an OFF is lifted only while it is still the switch's
    own act. Refused, naming why, when a later act depends on it, when it was already undone, or for an act no undo
    inverts (void, import, hold: their own commands). A stop is withdrawn while its run has not obeyed it; an obeyed one
    says so and names the resume command; his stop (--owner-said) is withdrawn only by his word. -> {"ok", "why", "act",
    "line", "after"}."""
    now = time.time() if now is None else now
    r = _undo(act_id, why, owner_said, per_ruling, p, now, by_card=by_card)
    if r["ok"] and r["act"]["scope"] == "all":   # the permit follows an undone all-switch too (permit-never-ghosts)
        permit_sync(p=p, now=now)
    for unit, order in r.pop("timers", ()):   # after withdrawal commits, even an already-fired timer sees it
        warning = _disarm_escalation(unit, order)
        if warning:
            r["line"] += "; " + warning
    if r.get("ok"):
        import control_snapshot as SNAP
        SNAP.notify_act(p)
    return r


def _shown(scope):
    """A scope as a printed line names it: a game's by its name (game:ArchSmall), any other as it is."""
    import game_names
    return game_names.show_scope(scope)


def _undo(act_id, why, owner_said, per_ruling, p, now, *, by_card=None):
    no = lambda w: {"ok": False, "why": w, "act": None, "line": "NOT undone: " + w, "after": None}
    with txn(p) as c:
        a = c.execute("SELECT * FROM acts WHERE id=?", (act_id,)).fetchone()
        if not a:
            ids = [r[0] for r in c.execute("SELECT id FROM acts ORDER BY rev DESC LIMIT 200").fetchall()]
            return no("no act %r in the store; nearest: %s (pipe log)" % (
                act_id, ", ".join(difflib.get_close_matches(act_id, ids, n=3, cutoff=0.3)) or "none"))
        a = dict(a)
        prior = c.execute("SELECT id FROM acts WHERE undoes=?", (act_id,)).fetchone()
        if prior:
            return no("%s is already undone (by %s)" % (act_id, prior[0]))
        if a["scope"] == "settings" and a["kind"] in ("set", "undo"):
            import control_settings as S
            try:
                u = S.undo_in_transaction(c, a, why, owner_said=owner_said, by_card=by_card,
                                          per_ruling=per_ruling, now=now)
            except Refused as e:
                return no(str(e))
            return {"ok": True, "why": None, "act": u, "after": json.loads(u["after"]), "line": S.write_lines(u)[0]}
        if by_card is not None:
            return no("--by-card is supported for settings acts")
        if a["kind"] == "off":
            sw = c.execute("SELECT * FROM switches WHERE scope=? AND layer='control'", (a["scope"],)).fetchone()
            if not sw or sw["act"] != act_id:
                return no("%s OFF is no longer the switch's own act (now %s): `pipe on %s` lifts the current one" % (
                    act_id, sw["act"] if sw else "no switch", _shown(a["scope"])))
            prior = json.loads(a["before"] or "null")     # the switch row this off replaced (before-is-read)
            if not (isinstance(prior, dict) and prior.get("layer") == "control" and prior.get("scope") == a["scope"]):
                prior = None
            u = _act(c, "undo", a["scope"], dict(sw), prior, why, owner_said, per_ruling, undoes=act_id, now=now)
            if prior is None:
                c.execute("DELETE FROM switches WHERE scope=? AND layer='control'", (a["scope"],))
                return {"ok": True, "why": None, "act": u, "after": "ON", "line": "%s: OFF %s undone (ON)" % (
                    _shown(a["scope"]), act_id)}
            cols = [r[1] for r in c.execute("PRAGMA table_info(switches)").fetchall()]
            c.execute("INSERT OR REPLACE INTO switches (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))),
                      [prior.get(k) for k in cols])
            after = "OFF" if _live(prior, now) else "ON"
            return {"ok": True, "why": None, "act": u, "after": after, "line": "%s: OFF %s undone; the OFF it replaced "
                    "is back, %s (%s)%s" % (_shown(a["scope"]), act_id, prior.get("act") or "no act", str(prior.get("why"))[:60],
                                            "" if after == "OFF" else ", lapsed at its until: ON")}
        if a["kind"] == "stop":     # withdrawn while its run has not obeyed it (RIMMANDRAKE_NEVER_REFUSE_THE_CONDUCTOR_...)
            if a.get("owner_said") and not owner_said:
                return no("%s is his stop (--owner-said): it binds; only his word withdraws it" % act_id)
            rows = c.execute("SELECT * FROM stops WHERE act=?", (act_id,)).fetchall()
            sw = None if a["scope"].startswith("unit:") else c.execute(
                "SELECT * FROM switches WHERE scope=? AND layer='control'", (a["scope"],)).fetchone()
            sw = sw if sw and sw["act"] == act_id else None
            live = [r for r in rows if r["state"] in ("pending", "seen")]
            if not live and not sw:
                ended = [dict(r) for r in rows if r["state"] in ("done", "escalated")]
                return no("%s was already obeyed (%s): nothing is left to withdraw. Resume the work: `python3 "
                          "src/RimMandrake/rimflow/detached_helper.py launch <ITEM> --resume <its session>` "
                          "(`detached_helper.py list` names the session)" % (
                              act_id, ", ".join("%s %s" % (r["unit"], r["state"]) for r in ended) or "no order is live"))
            u = _act(c, "undo", a["scope"], {"undoes": act_id}, {"withdrawn": [r["id"] for r in live],
                                                                 "switch_lifted": bool(sw)},
                     why, owner_said, per_ruling, undoes=act_id, now=now)
            wd, ob = _withdraw_stops(c, live, now)
            if sw:
                prior = json.loads(a["before"] or "null")
                if isinstance(prior, dict) and prior.get("layer") == "control" and prior.get("scope") == a["scope"]:
                    cols = [r[1] for r in c.execute("PRAGMA table_info(switches)").fetchall()]
                    c.execute("INSERT OR REPLACE INTO switches (%s) VALUES (%s)" % (",".join(cols), ",".join(
                        "?" * len(cols))), [prior.get(k) for k in cols])
                else:
                    c.execute("DELETE FROM switches WHERE scope=? AND layer='control'", (a["scope"],))
            told = [r["unit"] for r in wd if r["state"] == "seen"]
            voided = [r["unit"] for r in wd if c.execute("SELECT 1 FROM voids WHERE run=?", (r["run"],)).fetchone()]
            return {"ok": True, "why": None, "act": u, "after": "withdrawn",
                    "timers": [(r["unit"], r["id"]) for r in wd if r["deadline"] is not None],
                    "line": "%s: stop %s withdrawn: %s%s%s%s" % (
                a["scope"], act_id, ", ".join(r["unit"] for r in wd) or "no order was live",
                "; new starts allowed again" if sw else "",
                "; %s already read it and is told on its next tool call that it is withdrawn" % ", ".join(told)
                if told else "",
                "; each run for %s remains VOID and needs a fresh run for a counted result" % ", ".join(voided)
                if voided else "")}
        return no("a %s act is not inverted by undo: use its own command (pipe on/off, pipe model, "
                  "mod_owner_hold.py lift)" % a["kind"])


# ---------------------------------------------------------------- the acts file and the containment permit
def export_acts(path, p=None):
    """Write every act, in revision order, as one JSON line each to `path` (replaced whole, atomically): the store's
    audit as a file a belt can commit. -> count."""
    rows = _q("SELECT * FROM acts ORDER BY rev", (), p)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            # Adding card provenance must preserve the bytes of acts already published.
            if r.get("by_card") is None:
                r.pop("by_card", None)
            f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    return len(rows)


# ---------------------------------------------------------------- admission and the launch primitive

PERMIT_NAME = "permit"


def permit_path(p=None):
    return os.path.join(os.path.dirname(os.path.abspath(p or db_path())), PERMIT_NAME)


def permit_sync(permit=None, p=None, now=None):
    """The containment permit: present while the store reads and no live `all` switch blocks; removed otherwise (an
    unreadable store is closed). -> line."""
    permit = permit or permit_path(p)
    now = time.time() if now is None else now
    try:
        c = read(p)
        try:
            # a provider-scoped `all` stop (`pipe off all --provider codex`) closes only that provider's door, never the
            # permit: read as a full stop it blocked every Claude launch on both machines (2026-12-21).
            rows = [x for x in blocking(c, ["all"], now) if not provider_scoped(x)]
            r = rev(c)
        finally:
            c.close()
        why = describe(rows[0]) if rows else None
    except (Unreadable, sqlite3.Error) as e:
        why, r = "CONTROL UNREADABLE: %s" % e, None
    if why:
        try:
            os.unlink(permit)
        except FileNotFoundError:
            pass
        return "permit removed (%s): %s" % (permit, why)
    os.makedirs(os.path.dirname(permit), exist_ok=True)
    with open(permit + ".tmp", "w", encoding="utf-8") as f:
        f.write("rev %s at %s\n" % (r, pac(now)))
    os.replace(permit + ".tmp", permit)
    return "permit written (%s, rev %s)" % (permit, r)


def admit(spec, p=None, now=None):
    """The one admission point. In ONE transaction: refuse on any live switch in the run's scopes, on a unit already
    admitted, or on any account without enough; else reserve every resource and write the run (state admitted) with
    its launch intent. A caller may give spec["settings"] as the names and values its launch decision used.
    Admission verifies them in the same transaction. -> {"ok", "run", "why", "rev"}.
    A refusal consumes nothing. Raises Unreadable."""
    now = time.time() if now is None else now
    spec = dict(spec)
    if spec.get("family") not in FAMILIES or not spec.get("unit"):
        raise Refused("a launch spec names its family (%s) and its unit: %r" % (", ".join(FAMILIES), spec))
    if spec.get("mod"):
        spec["mod"] = key(spec["mod"])
    try:
        out = _admit(spec, now, p)
    except Unreadable as e:
        if not spec.get("settings"):
            raise
        import control_settings as S
        if isinstance(e, S.SettingUnreadable):
            raise
        names = ", ".join(spec["settings"])
        raise S.SettingUnreadable(f"{names}: {e}") from e
    if out.get("ok") and spec.get("despite_off_act"):  # the pass is an act: the snapshot carries it like a switch
        out["despite_off_act"] = spec["despite_off_act"]
        import control_snapshot as SNAP
        SNAP.notify_act(p)
    return out


def _admit(spec, now, p):
    with txn(p) as c:
        why = None
        if spec.get("settings"):
            import control_settings as S
            why = S.admission_refusal(c, spec["settings"])
        if not why and spec.get("despite_off") and (os.environ.get("RM_ROLE_UNIT") or "").strip():
            why = ("despite_off is the Conductor window's: a launched run (RM_ROLE_UNIT=%s) never passes an off"
                   % os.environ["RM_ROLE_UNIT"].strip())
        if not why and spec.get("ordered_fix") is not None and (os.environ.get("RM_ROLE_UNIT") or "").strip():
            why = ("an ordered fix is the Conductor window's or the owner's: a launched run (RM_ROLE_UNIT=%s) never "
                   "gives one; path to pass: %s" % (os.environ["RM_ROLE_UNIT"].strip(), HAND_ORDER))
        if not why:
            rows = blocking_run(c, spec, now)
            why = describe(rows[0]) + order_path(rows[0], spec) if rows else None
        rid = "run_%s" % spec["unit"]
        replaced = None
        if not why:
            old = c.execute("SELECT * FROM runs WHERE unit=?", (spec["unit"],)).fetchone()
            mine = old is not None and old["state"] == "admitted" and old["host"] == socket.gethostname() and (
                old["pid"] == os.getpid() or not _holder_alive(dict(old)))
            again = spec.get("reuse_name") and old is not None and old["state"] not in LIVE_STATES
            if old and (old["state"] in NEVER_RAN or mine or again):
                # that name never ran a payload, or its admission is this process's own earlier try (or a dead
                # launcher's) whose unit never reached its start check: it may be admitted again, under a run id of
                # its own, so the earlier try's unit (which carries the old id) finds no admission at its start check,
                # and every failed attempt is its own fault (round-two claim 1); a launcher that reuses one name for
                # every run (reuse_name) takes it again once the earlier run is over
                n = old["id"].rsplit("~", 1)[1] if "~" in old["id"] else "1"
                rid = "%s~%d" % (rid, (int(n) if n.isdigit() else 1) + 1)
                replaced = old["id"]    # replaced only once every check below passes (round-three claim 1)
            elif old:
                why = ("DUPLICATE: unit %s is already admitted (state %s): an ambiguous start is investigated, never "
                       "relaunched under the same name" % (spec["unit"], old["state"]))
        if why:
            c.execute("INSERT INTO refusals (at, unit, family, mod, why) VALUES (?,?,?,?,?)",
                      (now, spec["unit"], spec["family"], spec.get("mod"), why))
            c.execute("DELETE FROM refusals WHERE id <= (SELECT MAX(id) FROM refusals) - 2000")
            return {"ok": False, "run": None, "why": why, "rev": rev(c)}
        if replaced:
            c.execute("DELETE FROM runs WHERE id=?", (replaced,))
        passed = [x for x in blocking(c, run_scopes(spec), now) if despite_off_passes(x, spec)]
        if passed:      # the pass is a control act of its own, in the digest like every act; no switch moves
            a = _act(c, "despite_off", "unit:" + spec["unit"], {"passed": [{"scope": x["scope"], "act": x["act"]}
                                                                          for x in passed]},
                     {"admitted": rid}, spec["despite_off"], now=now)
            spec["despite_off_act"] = a["id"]
        if valid_order(spec.get("ordered_fix")):
            passed = [x["scope"] for x in blocking(c, run_scopes(spec), now) if ordered_fix_passes(x, spec)]
            if passed:  # the pass is a control act of its own: who ordered it, why, and what it passed
                order = dict(spec["ordered_fix"], mods=spec_mods(spec), unit=spec["unit"])
                a = _order_act(c, order, "launch", passed, "unit:" + spec["unit"], now, admitted=rid)
                spec["ordered_fix_act"] = a["id"]
        r = rev(c)
        identity = _pid_identity(os.getpid())
        c.execute("INSERT INTO runs (id, unit, family, mod, item, stage, role, model, state, rev, admitted_at, pid, host, "
                  "spec, pid_identity) VALUES (?,?,?,?,?,?,?,?, 'admitted', ?,?,?,?,?,?)",
                  (rid, spec["unit"], spec["family"], spec.get("mod"), spec.get("item"), spec.get("stage"),
                   spec.get("role"), spec.get("model"), r, now, os.getpid(), socket.gethostname(),
                   json.dumps(spec, sort_keys=True, default=str), identity.value if identity.ok else None))
        return {"ok": True, "run": rid, "why": None, "rev": r}


def condition(run, p=None, now=None):
    """The unit's ExecCondition: -> (exit code, line). 0 = start (marked started, in one transaction with the check);
    1 = REFUSED (cancelled, already started once, or a switch or launch setting now blocks it: reservations released);
    2 = the store cannot be read (skipped: fail closed). systemd skips the unit on any of 1-254."""
    now = time.time() if now is None else now
    try:
        with txn(p) as c:
            r = c.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
            if not r:
                return 1, "REFUSED %s: no admission for this run" % run
            if r["state"] != "admitted":
                return 1, "REFUSED %s: its intent is %s (%s), not admitted" % (run, r["state"], r["why"] or "-")
            spec = json.loads(r["spec"] or "{}")
            why = None
            if spec.get("settings"):
                import control_settings as S
                try:
                    why = S.admission_refusal(c, spec["settings"])
                except Refused as e:
                    why = str(e)
            if not why:
                rows = blocking_run(c, spec, now)
                if rows:
                    why = describe(rows[0])
            if why:
                c.execute("UPDATE runs SET state='refused', ended_at=?, why=? WHERE id=?", (now, why, run))
                return 1, "REFUSED %s at start: %s" % (run, why)
            c.execute("UPDATE runs SET state='started', started_at=? WHERE id=?", (now, run))
            return 0, "START %s (rev %d)" % (run, rev(c))
    except Unreadable as e:
        return 2, "CONTROL UNREADABLE: %s (unit skipped)" % e


def ended(run, result=None, p=None, now=None):
    """The unit's ExecStopPost: the run ends; a reservation nobody settled is released as a system fault (no result is
    never a charge); its stop order, if any, is done. -> line."""
    now = time.time() if now is None else now
    result = result or "%s/%s/%s" % (os.environ.get("SERVICE_RESULT", "?"), os.environ.get("EXIT_CODE", "?"),
                                     os.environ.get("EXIT_STATUS", "?"))
    with txn(p) as c:
        r = c.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        if not r:
            return "no run %s" % run
        if r["state"] == "started":
            c.execute("UPDATE runs SET state='ended', ended_at=?, result=? WHERE id=?", (now, result, run))
        elif r["state"] == "admitted":  # its start check never passed (the store unreadable there): it never ran
            c.execute("UPDATE runs SET state='refused', ended_at=?, result=?, why=? WHERE id=?",
                      (now, result, "its unit ended before its start check passed (unreadable store, or never run)",
                       run))
        c.execute("UPDATE stops SET state='done', ended_at=? WHERE run=? AND state IN ('pending','seen')", (now, run))
    return "ENDED %s %s" % (run, result)


def run_state(run, p=None):
    return _q("SELECT * FROM runs WHERE id=? OR unit=?", (run, run), p, one=True)


def _mark(run, state, why, p=None, now=None, fault=False, frm=("admitted",)):
    """frm -> state (fail_launch / abandoned / killed), releasing its reservations. -> True if it moved."""
    now = time.time() if now is None else now
    with txn(p) as c:
        n = c.execute("UPDATE runs SET state=?, ended_at=?, why=? WHERE id=? AND state IN (%s)" % ",".join("?" * len(frm)),
                      (state, now, why, run) + tuple(frm)).rowcount
        if n:   # a run that reached a terminal state owes no stop order (an escalation then finds nothing to do)
            c.execute("UPDATE stops SET state='done', ended_at=? WHERE run=? AND state IN ('pending','seen')", (now, run))
    return bool(n)


class Launch(subprocess.CompletedProcess):
    """systemd-run's CompletedProcess, plus .refused (True: control refused it; systemd-run never ran, or the unit's
    condition skipped it), .unreadable, .run (the control run id) and .why."""
    refused = False
    unreadable = False
    run = None
    why = None


def _launch_failure(argv, rc, why, run=None):
    """A launch that failed, not a refusal: the caller records launch_failed and the Conductor hears it at once."""
    r = Launch(argv, rc, "", "LAUNCH FAILED: %s" % why)
    r.why, r.run = why, run
    return r


EXEC_PREFIXES = "-+@!:|"        # systemd's Exec line prefixes (ignore failure, full privilege, argv0, no expansion, ...)


def unit_executables(full):
    """-> the absolute executables a systemd-run line makes systemd exec: each Exec*= property's first word and the
    payload's first word. A relative word (`true`, `python3`) is systemd's PATH search and is not read here."""
    import shlex
    words = list(full)
    j = words.index("--") if "--" in words else len(words)
    out = []
    for i, w in enumerate(words[:j]):
        prop = words[i + 1] if w == "-p" and i + 1 < j else w[len("--property="):] if w.startswith("--property=") else ""
        name, eq, val = prop.partition("=")
        if eq and name.startswith("Exec") and val.strip():
            try:
                first = shlex.split(val.lstrip(EXEC_PREFIXES))[:1]
            except ValueError:
                first = []
            out += first
    if j + 1 < len(words):
        out.append(words[j + 1])
    return [x for x in dict.fromkeys(out) if x.startswith("/")]


def absent_executables(full):
    """-> the absolute executables of a systemd-run line that are absent here. The pinned interpreter is provisioned
    first when it is among them and a candidate fits (pinned_py.ensure): SteveDesktop, 2026-12-19, every unit that ran
    it failed at EXEC for 4.5 h (RIMMANDRAKE_PROVISION_PINNED_PY_ON_EVERY_HOST_AND_REFUSE_ABSENT)."""
    gone = [x for x in unit_executables(full) if not _pinned_py.present(x)]
    if _pinned_py.PINNED_PY in gone:
        _pinned_py.ensure()
        gone = [x for x in gone if not _pinned_py.present(x)]
    return gone


EXEC_FAILED_RX = re.compile(r"Failed at step EXEC spawning (.+?): (.+)$", re.M)


def exec_failure(unit, runner=subprocess.run, wait_s=0.0, sleep=time.sleep):
    """-> the journal's EXEC failure line of a unit ("<path>: <error>"), or "" when it names none (or cannot be read).
    wait_s: how long to keep reading for the line (journald writes it a moment after systemd-run returns)."""
    u = unit if unit.endswith((".service", ".timer", ".scope")) else unit + ".service"
    end = time.monotonic() + wait_s
    utils = os.path.abspath(os.path.join(HERE, "..", "Utils"))
    sys.path.insert(0, utils) if utils not in sys.path else None
    import time_budget
    while True:
        try:
            r = runner(["journalctl", "--user", "-u", u, "-o", "cat", "--no-pager", "-n", "200"], capture_output=True,
                       text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
            m = EXEC_FAILED_RX.search(getattr(r, "stdout", "") or "")
            if m:
                return "%s: %s" % (m.group(1), m.group(2).strip())
        except (OSError, subprocess.SubprocessError):
            pass
        if time.monotonic() >= end:
            return ""
        sleep(0.1)


def _refusal(argv, why, unreadable=False, run=None):
    text = ("CONTROL UNREADABLE: %s" if unreadable else "REFUSED by control: %s") % why
    r = Launch(argv, LAUNCH_REFUSED_RC, "", text)
    r.refused, r.unreadable, r.why, r.run = True, unreadable, why, run
    return r


RECEIPT_TAG = "rm-control"     # the journal tag of every hook line (journalctl --user -t rm-control)


def _hook_quiet():
    """A hook (condition / ended / escalate) writes NOTHING to fd 1 or 2: in a unit they are its StandardOutput=file:,
    which systemd reopens at offset 0 for every Exec* step, so a printed receipt overwrote the head of a role's result
    JSON and a run that succeeded read as failed (RIMMANDRAKE_MOVE_END_RECEIPT_OFF_RESULT_FILE_ROLES_FAILED; the same
    trap as wrapup.py's, 2026-11-04). Both fds go to /dev/null, a traceback included; the line goes to the journal."""
    null = os.open(os.devnull, os.O_WRONLY)
    sys.stdout.flush()
    sys.stderr.flush()
    os.dup2(null, 1)
    os.dup2(null, 2)
    os.close(null)


def _receipt(line):
    """The hook's line, to the journal only (the store already holds the state). Never raises."""
    try:
        # budget: danger=a hung journal holds the hook of a live run; its reach leaves no record; no record of its run
        subprocess.run(["systemd-cat", "-t", RECEIPT_TAG], input=line + "\n", text=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass


def hook_script(clone=None):
    """-> the control.py a run's hooks run: its own clone's when it has one (it lives until the run's return, after
    claude and the ExecStopPost receipts), else this one. A continuation launches from the previous run's clone, which
    that run's return deletes: a hook naming the launcher's file is dead for the whole new run."""
    own = clone and os.path.join(os.path.abspath(clone), "src", "RimMandrake", "rimflow", "control.py")
    return own if own and os.path.isfile(own) else os.path.abspath(__file__)


def hook_cmd(verb, run, p, clone=None):
    """-> one command line, each word quoted (systemd and sh both read single quotes): a path with a space stays one
    argument (round-three claim 10). A path with `$` in it is outside the page (plain-paths): systemd would expand it.
    It runs the first control.py that still exists when systemd runs it: the run's clone's, the launcher's, then the
    seat clones' (detached_helper's resolver). Either clone may be returned before the end receipt, and a receipt that
    cannot start leaves its run `started` for good (RIMMANDRAKE_END_GHOST_RUNS_STORE_SAYS_STARTED_SYSTEMD_GONE).
    The start check (`condition`) runs the launcher's control.py first, the code that admitted the run: systemd runs it
    before ExecStart, so before a role clone's ./sync, and a stale clone's copy refused every admitted run whose switch
    grammar it did not know, for good (22 Designer starts on DirectSun, 2026-11-28:
    RIMMANDRAKE_FIX_ROLE_START_CHECK_RUNS_STALE_CLONE_CODE). systemd-run waits for the unit's start job, so the
    launcher's file is still on disk then; the clone and seat clones stay as its fallbacks."""
    import shlex
    import detached_helper as DH
    import wrapup
    rel = os.path.join("src", "RimMandrake", "rimflow", "control.py")
    own = [os.path.join(os.path.abspath(clone), rel)] if clone else []
    mine = [os.path.abspath(__file__)]
    cands = (mine + own if verb == "condition" else own + mine) + [os.path.join(c, rel) for c in wrapup.seat_clones()]
    words = DH.stop_resolver(cands, [verb, run, "--db", os.path.abspath(p)])
    if any("$" in x for x in words):
        raise Refused("plain-paths: a clone or store path has no $ in it: %s" % " ".join(words))
    return " ".join(shlex.quote(x) for x in words)


_REAL_RUN = subprocess.run      # launch_unit: a test that replaced subprocess.run brought its own runner


def launch_unit(args, spec, runner=None, p=None, clone=None, **kw):
    """THE launch primitive: every `systemd-run` that starts pipeline work goes through here (selftest_control
    enumerates the call sites; an unrouted one fails it). `args` are systemd-run's arguments: its options, `--`, then
    the payload; the unit's name is spec["unit"], a field, and control puts `--unit` last among the options, so the
    name systemd runs is the one control records. args are never read. admit(spec) first; a refusal returns a Launch
    with .refused (rc LAUNCH_REFUSED_RC) and never runs systemd-run. An admitted run's unit carries ExecCondition (the
    start-time re-check) and ExecStopPost (its end receipt). After systemd-run returns, the run's state decides: refused
    or cancelled at start -> .refused, never "running". -> Launch. Raises what the runner raises (a timeout leaves the
    run admitted for reconcile: an ambiguous start is investigated, never relaunched under the same name)."""
    if runner is None and subprocess.run is _REAL_RUN and spec.get("family") != "probe" and test_process():
        return _refusal(list(args), "a test process starts no real pipeline unit (family %s): a test passes runner=, "
                                    "replaces subprocess.run, or launches a throwaway unit in the probe family"
                        % spec.get("family"))
    runner = runner or subprocess.run
    p = p or db_path()
    args = list(args)
    if args and os.path.basename(str(args[0])) == "systemd-run":
        return _refusal(args, "launch-through-one-door: a launch passes systemd-run's arguments and names its unit "
                              "in spec['unit']; control runs systemd-run")
    if "--" not in args:
        return _refusal(args, "launch-through-one-door: the payload follows `--` in a launch's arguments")
    try:
        cond = hook_cmd("condition", "run", p, clone)      # plain-paths, refused before anything is admitted
    except Refused as e:
        return _refusal(args, str(e))
    j = args.index("--")
    gone = absent_executables(["systemd-run"] + args[:j] + ["-p", "ExecCondition=" + cond] + args[j:])
    if gone:    # systemd would fail the unit at EXEC (status 203) and the start check would skip it, unseen
        return _launch_failure(args, LAUNCH_EXEC_ABSENT_RC, "; ".join(
            _pinned_py.absent_why(x) for x in gone))
    try:
        adm = admit(spec, p)
    except Unreadable as e:
        return _refusal(args, str(e), unreadable=True)
    except Refused as e:
        return _refusal(args, str(e))
    if not adm["ok"]:
        return _refusal(args, adm["why"])
    rid = adm["run"]
    permit_sync(p=p)    # admitted means `all` is on: a timed all-off that lapsed by itself left no permit behind
    # a unit a test launches is a test: its start check and end receipt run under systemd, outside the test's process
    # tree, and unmarked they read this machine's live state (SteveDesktop: Archmagi's copy of the switches) for the
    # test's store (selftest_control t_a_unit_a_test_launches_carries_the_test_mark)
    mark = ["--setenv", "RM_UNDER_SELFTEST=1"] if test_process() else []
    full = ["systemd-run"] + args[:j] + mark + ["--unit", spec["unit"],
                                         "-p", "ExecCondition=" + hook_cmd("condition", rid, p, clone),
                                         "-p", "ExecStopPost=-" + hook_cmd("ended", rid, p, clone)] + args[j:]
    try:
        r = runner(full, **kw)
    except OSError as e:
        _mark(rid, "fail_launch", "systemd-run could not start: %s" % e, p, fault=True)
        raise
    try:    # the runner's own result, marked (a caller's fake runner may return any object)
        out = r
        out.refused, out.unreadable, out.why, out.run = False, False, None, rid
    except AttributeError:
        out = Launch(getattr(r, "args", full), r.returncode, getattr(r, "stdout", None), getattr(r, "stderr", None))
        out.run = rid
    try:
        st = run_state(rid, p)
    except Unreadable as e:
        out.why = "the run's state cannot be read after launch: %s" % e
        return out
    if st and st["state"] in ("refused", "cancelled"):
        return _refusal(args, "%s at start: %s" % (st["state"], st["why"]), run=rid)
    if st and st["state"] == "admitted" and r.returncode != 0:
        _mark(rid, "fail_launch", "systemd-run exit %d" % r.returncode, p, fault=True)
    elif (st and st["state"] == "admitted" and r.returncode == 0 and runner is _REAL_RUN
          and not any(a == "--no-block" or a.startswith(("--on-", "--timer-property", "--path-property",
                                                          "--socket-property")) for a in args[:j])):
        # systemd-run waits for the start job, so the start check has run by now: a run still `admitted` was never
        # started. A start check that failed at EXEC leaves exactly this (SteveDesktop 2026-12-19: the pinned
        # interpreter absent, the run read "killed: unknown" 6904 s later)
        # budget: danger=a journal that lags drops the EXEC path from the launch failure line (the failure is still
        # budget: said); evidence=5 transient units on SteveDesktop 2026-12-20, systemd-run start to the journal's EXEC
        # budget: line 0.15 to 0.23 s; longest=0.23s (one measured run of 5)
        said = exec_failure(spec["unit"], wait_s=3.0)
        why = ("the unit never ran: systemd failed it at EXEC (%s)" % said if said else
               "the unit never ran: its start check did not mark it started and the journal names no EXEC failure")
        _mark(rid, "fail_launch", why, p, fault=True)
        return _launch_failure(getattr(r, "args", full), LAUNCH_EXEC_FAILED_RC, why, run=rid)
    return out


def reconcile(p=None, now=None, min_age_s=300, unit_loaded=None):
    """Close admitted runs whose unit never started and whose launcher is gone: abandoned, reservations released. The
    condition fences them (an abandoned run's unit, if it ever starts, is refused). A started run whose unit systemd
    reads gone (its end receipt never ran) is ended, its stop orders done. -> [unit]."""
    now = time.time() if now is None else now
    unit_loaded = unit_loaded or _unit_loaded
    rows = _q("SELECT * FROM runs WHERE state='admitted' AND admitted_at < ?", (now - min_age_s,), p)
    out = []
    for r in rows:
        alive = r["host"] == socket.gethostname() and _holder_alive(r)
        if not alive and unit_loaded(r["unit"]) is False:
            if _mark(r["id"], "abandoned", "never started; its launcher (pid %s) is gone" % r["pid"], p, now, True):
                out.append(r["unit"])
    for r in ghosts(p, now, unit_loaded)["gone"]:
        ended(r["id"], "end receipt missed: systemd reads the unit gone (reconcile)", p, now)
        out.append(r["unit"])
    return out


def ghosts(p=None, now=None, unit_loaded=None, min_age_s=60):
    """Started runs against systemd: -> {"gone": [row] (systemd reads the unit inactive or not loaded: its end receipt
    never ran), "unreadable": [row] (systemd could not be read: left as it is, never read as ended)}."""
    now = time.time() if now is None else now
    unit_loaded = unit_loaded or _unit_loaded
    out = {"gone": [], "unreadable": []}
    for r in _q("SELECT * FROM runs WHERE state='started' AND started_at < ?", (now - min_age_s,), p):
        st = unit_loaded(r["unit"])
        if st is not True:
            out["gone" if st is False else "unreadable"].append(r)
    return out


def _unit_loaded(unit):
    """True / False, or None when systemd cannot be read (never abandon on a blind read)."""
    try:
        r = subprocess.run(["systemctl", "--user", "show", "-p", "LoadState,ActiveState", "--value", unit],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    v = r.stdout.split()
    return bool(v) and v[0] == "loaded" and (len(v) < 2 or v[1] not in ("inactive", "failed"))


# ---------------------------------------------------------------- stopping live runs (three explicit commands)

STOP_TEXT = {
    "write_now": "STOP ORDER, write now (pipe stop --write-now, act {act} at {at}, by {who}: {why}). Stop what you are "
                 "doing NOW and start no new work. Write the note on your item ({item}) now, before anything else: "
                 "`python3 src/RimMandrake/rimflow/cli.py note {item} --text \"{note_head}STOPPED (write-now): done: "
                 "...; half-done: ...; unlanded: <paths and the clone>; next: ...\" --why \"pipe stop\" --publish` "
                 "(it lands only the note's shard); then end your turn. Start no ./publish of code: what is not landed "
                 "stays in your clone, and the note names it. {then_text}At {deadline} the run is killed.",
    "at_easy_spot": "STOP ORDER, at the next easy spot (pipe stop --at-easy-spot, act {act} at {at}, by {who}: {why}). "
                    "Finish the unit of work in hand, start no other, then write where you are: commit and ./publish "
                    "what is finished; put a short handoff note on your item ({item}) with `python3 "
                    "src/RimMandrake/rimflow/cli.py note {item} --text \"{note_head}STOPPED (at-easy-spot): done: ...; "
                    "half-done: ...; next: ...\" --why \"pipe stop\"` and publish its shard; then end your turn. "
                    "{then_text}{deadline_text}",
    # the account's warning (account_end.warn_text): said once, and it ends no run
    "warn": "{why} (act {act} at {at}, by {who})",
}
STOP_THEN_TEXT = {      # (the order's last sentence, the head of the note it asks for)
    "continue": ("A fresh run carries this work on from that note once the cause of the stop is gone; do not close "
                 "the item for the stop.", "LEFT OPEN: "),
    "end": ("This stop ends the work: no run carries it on.", ""),
}


def stop_then(act):
    """-> "continue" | "end": what a stop act (an `acts` row as a dict) leaves behind. An act written before --end
    existed reads "continue", the writing modes' default."""
    try:
        v = json.loads((act or {}).get("after") or "{}").get("then")
    except (TypeError, ValueError, AttributeError):
        v = None
    return v if v in STOP_THEN else "continue"


# budget: danger=a hung systemd holds the pipeline's control; never reached in the 14 days to 2026-11-24; no record of its run
def _systemctl(args, timeout=10):
    try:
        r = subprocess.run(["systemctl", "--user"] + args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return -1, "%s: %s" % (type(e).__name__, e)


def _cgroup_pids(unit):
    """-> (the pids now in the unit's cgroup as a probe_result answer, could_not_look when systemd or the cgroup cannot
    be read; the cgroup path, "" when there is none)."""
    rc, out = _systemctl(["show", "-p", "ControlGroup", "--value", unit], 5)
    if rc != 0:     # a failed read is "could not look", never an empty cgroup (a unit that does not exist reads rc 0)
        return P.could_not_look("systemctl show failed (rc %d): %s" % (rc, out.strip())), ""
    cg = out.strip()
    if not cg:
        return P.empty(), ""
    return _procs(cg), cg


CGROUP_ROOT = "/sys/fs/cgroup"


def _procs(cg):
    """-> the pids in cgroup `cg` AND every cgroup below it (a delegated unit's processes may sit only in a child:
    round-three claim 8), read from each cgroup.procs, as a probe_result answer: empty when the cgroup is gone or holds
    none; could_not_look when any part could not be read (a cgroup that still exists without a readable cgroup.procs
    included)."""
    top = os.path.join(CGROUP_ROOT, cg.lstrip("/"))
    if not os.path.isdir(top):
        return P.empty()
    out = []
    for d, _dirs, _files in os.walk(top):
        try:
            with open(os.path.join(d, "cgroup.procs"), encoding="ascii") as f:
                out += [int(x) for x in f.read().split()]
        except FileNotFoundError:
            if os.path.isdir(d):    # it exists and cannot be read; gone meanwhile is simply empty
                return P.could_not_look("%s exists with no readable cgroup.procs" % d)
        except (OSError, ValueError) as e:
            return P.could_not_look("%s/cgroup.procs: %s" % (d, e))
    return P.value(out) if out else P.empty()


def _proc_fields(pid):
    with open("/proc/%d/stat" % pid, encoding="ascii", errors="replace") as f:
        return f.read().rsplit(")", 1)[-1].split()


def _pid_identity(pid, fields=None):
    from driver_lock import current_boot_id

    try:
        start = (fields if fields is not None else _proc_fields(pid))[19]
    except (OSError, IndexError) as e:
        return P.could_not_look("pid %d start time: %s" % (pid, e))
    boot = current_boot_id()
    return P.value(f"{boot}:{start}") if boot else P.could_not_look("the Linux boot ID is unavailable")


def _holder_alive(row):
    return bool(row["pid"]) and _alive(row["pid"], row.get("pid_identity"))


def _alive(pid, identity=None):
    try:
        fields = _proc_fields(pid)
        if fields[0] in ("Z", "X"):
            return False
        if not identity:   # rows without a recorded identity use the PID's liveness
            return True
        current = _pid_identity(pid, fields)
        return not current.ok or current.value == identity
    except (FileNotFoundError, ProcessLookupError, IndexError):
        return False
    except OSError:
        return True


def kill_units(units, wait_s=KILL_WAIT_S):
    """FORCE KILL: SIGKILL to each unit's WHOLE cgroup at once (every child included; `systemctl --user kill
    --signal=SIGKILL --kill-whom=all`), then `stop` to clear it, and verify every process that was in it is gone.
    -> [{"unit", "dead" (True/False/None: nothing was running), "ms", "survivors", "said"}]. Never raises."""
    out = []
    for u in units:
        got, cg = _cgroup_pids(u)
        pids, blind = (list(got), "") if got.ok else (None, got.cause)    # None: could not look, death UNVERIFIED
        t0 = time.monotonic()
        rc, said = _systemctl(["kill", "--signal=SIGKILL", "--kill-whom=all", u], 10)
        if pids:        # belt and braces: the pids seen in the cgroup get SIGKILL too (a unit systemd no longer lists)
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        left = list(pids or [])
        late = rc != 0 and pids is not None and bool(cg)
        while (left or late) and time.monotonic() - t0 < wait_s:
            if late:    # systemd's cgroup kill failed: a process that entered the cgroup after the snapshot is only
                now_in = _procs(cg)     # seen by reading the cgroup again (round-two claim 4)
                if not now_in.ok:
                    pids, blind = None, now_in.cause    # the reread could not look: death UNVERIFIED, never assumed
                    break
                for pid in now_in:
                    if pid not in left and _alive(pid):
                        left.append(pid)
                        pids.append(pid)    # it was in the unit: counted as one of its processes
                        try:
                            os.kill(pid, signal.SIGKILL)
                        except (ProcessLookupError, PermissionError):
                            pass
                if not [x for x in now_in if _alive(x)]:
                    late = False
            left = [x for x in left if _alive(x)]
            if left or late:
                time.sleep(0.01)
        left = [x for x in left if _alive(x)]
        if late and pids is not None:   # the cgroup never read empty inside the wait (or the kill spent the wait)
            fin = _procs(cg)
            if not fin.ok:      # could not look: UNVERIFIED, never "dead" (round-three claim 4)
                pids, blind = None, fin.cause
            else:
                for pid in fin:
                    if pid not in left and _alive(pid):
                        pids.append(pid)
                        try:
                            os.kill(pid, signal.SIGKILL)
                        except (ProcessLookupError, PermissionError):
                            pass
                left = sorted({x for x in left + list(fin) if _alive(x)})
        ms = int((time.monotonic() - t0) * 1000)
        _systemctl(["stop", "--no-block", u], 10)
        _systemctl(["reset-failed", u], 5)
        if pids is None:
            out.append({"unit": u, "dead": None, "ms": ms, "survivors": [],
                        "said": "its cgroup could not be read (%s): death UNVERIFIED" % blind})
        elif not pids:
            out.append({"unit": u, "dead": None, "ms": ms, "survivors": [], "said": "nothing was running in it"})
        else:
            out.append({"unit": u, "dead": not left, "ms": ms, "survivors": left,
                        "said": "%d process(es) killed" % len(pids) if not left else "SURVIVED: pids %s" % left})
    return out


def _live_runs(c, scope):
    return [dict(r) for r in c.execute("SELECT * FROM runs WHERE state='started' ORDER BY started_at").fetchall()
            if _in_scope(r, scope)]


def _stand_in(unit, find_scopes=False):
    """-> the row a stop uses for a unit the store cannot name (unreadable, or no run row): its claude scope
    (claude-seat-<seat>-<unit>.scope, role_launch.role_scope) is a cgroup of its own that the unit's kill misses, so a
    kill lists it from systemd by name; a listing that fails is carried as scope_err (the kill then reads UNVERIFIED)."""
    row = {"id": None, "unit": unit, "spec": "{}", "item": None, "mod": None, "family": "?"}
    if find_scopes:
        pat = "claude-seat-*-%s.scope" % unit
        rc, out = _systemctl(["list-units", "--all", "--plain", "--no-legend", "--type=scope", pat], 5)
        if rc != 0:
            row["scope_err"] = "its claude scope (%s) could not be listed (rc %d: %s): death UNVERIFIED" % (
                pat, rc, out.strip()[:80])
        else:
            found = [w for w in (ln.replace("\u25cf", " ").split() for ln in out.splitlines()) if w]
            row["spec"] = json.dumps({"extra_units": [w[0] for w in found if w[0].endswith(".scope")]})
    return row


def _extra_units(run):
    try:
        spec = json.loads(run.get("spec") or "{}")
    except ValueError:
        spec = {}
    return [x for x in spec.get("extra_units") or [] if isinstance(x, str)]


ORDER_KINDS = ("account_end", "stop")   # the account's end; a real stop of the report cards (report_cards.py)


def order_runs(units, mode, why, deadline=None, p=None, now=None, kind="account_end", scope="all"):
    """One order for each unit of `units` and nothing else: no OFF switch, no void, no reservation released, no kill
    timer (the account's end, account_end.py: the switch itself ends what is left, and a run that finishes in time keeps
    its result). Mode `warn` is the account's warning: the hook says it once and the run keeps working. `deadline` is
    only said in the order. kind "stop": a real stop that reaches a live run (his hold, a `pipe off`, a passed spend
    line: report_cards.py), classed as a stop and never the work's own end (failure_class.of_stop). `scope` isolates
    per-mod / hold / ceiling stop orders so `pipe on <Mod>` lifts that mod's pipe-off stop without clearing owner holds
    or ceiling stops across other mods. -> the act's row. Raises Unreadable / Refused."""
    now = time.time() if now is None else now
    if mode not in STOP_TEXT:
        raise Refused("no stop order %r (%s)" % (mode, ", ".join(STOP_TEXT)))
    if kind not in ORDER_KINDS:
        raise Refused("no order kind %r (%s)" % (kind, ", ".join(ORDER_KINDS)))
    units = [u[:-len(".service")] if u.endswith(".service") else u for u in units]
    with txn(p) as c:
        act = _act(c, kind, str(scope or "all"), None, {"mode": mode, "units": units, "deadline": deadline}, why, now=now)
        for u in units:
            r = c.execute("SELECT id, ended_at FROM runs WHERE unit=?", (u,)).fetchone()
            ended_at = r["ended_at"] if r else None
            c.execute("INSERT INTO stops (unit, run, mode, act, why, at, deadline, state, ended_at) "
                      "VALUES (?,?,?,?,?,?,?,?,?)", (u, r["id"] if r else None, mode, act["id"], why.strip(), now,
                                                       deadline, "pending" if ended_at is None else "done", ended_at))
    return act


def withdraw_orders(acts, why, p=None, now=None):
    """Take back the orders of order_runs that no run has obeyed. -> how many. A delivered one is said withdrawn to its
    run by the hook."""
    now = time.time() if now is None else now
    with txn(p) as c:
        rows = [r for a in acts for r in c.execute("SELECT * FROM stops WHERE act=? AND state IN ('pending','seen')",
                                                   (a,)).fetchall()]
        if not rows:
            return 0
        _act(c, "account_end", "all", {"acts": list(acts)}, {"withdrawn": [r["id"] for r in rows]}, why, now=now)
        return len(_withdraw_stops(c, rows, now)[0])


def stop(target, mode, why, deadline_s=None, owner_said=None, per_ruling=None, p=None, now=None, killer=None,
         reaper=None, escalator=None, idem=None, then="continue"):
    """`pipe stop`: block new launches on the scope at once (a control switch, every unstarted run cancelled, in one
    transaction), release the live runs' trials (void, fail_system), and per live run: write_now / at_easy_spot write a
    stop order its hook delivers; kill SIGKILLs its whole cgroup (and its claude scope) and verifies it dead. `then`
    (STOP_THEN) is booked on the act: a writing stop's run is carried on (carry_stop) unless it is "end". A unit
    kill never waits on the store: on a locked store it kills first and records the kill once the store frees. `idem`:
    a replayed key changes nothing (out["replayed"]). -> dict."""
    now = time.time() if now is None else now
    if mode not in STOP_MODES:
        raise Refused("no stop mode %r (%s)" % (mode, ", ".join(STOP_MODES)))
    if then not in STOP_THEN:
        raise Refused("no stop --then %r (%s)" % (then, ", ".join(STOP_THEN)))
    plan_after = {"mode": mode, "deadline_s": deadline_s, "then": "end" if mode == "kill" else then}
    killer = killer or kill_units
    t = str(target or "").strip()
    if t.endswith(".service"):  # `pipe stop rm-x.service` is rm-x: the run row and its claude scope (round-four claim 2)
        t = t[:-len(".service")]
    unit_target = t.startswith("unit:") or t.startswith("rm-")
    scope = ("unit:" + t[5:] if t.startswith("unit:") else "unit:" + t) if unit_target else scope_of(t)
    if deadline_s is None and mode == "write_now":
        deadline_s = WRITE_NOW_DEADLINE_S
    emergency = unit_target and mode == "kill"

    def book(c, ended_run=None):
        """The stop's store half, inside one transaction. -> (act, cancelled, runs, replayed act or None).
        `ended_run`: the id of a run this stop's own kill ended before its booking (a locked store: claim r3-2)."""
        hit = _idem_hit(c, idem)
        if hit:
            return hit, [], [], hit
        act = None
        if not unit_target:
            old = c.execute("SELECT * FROM switches WHERE scope=? AND layer='control'", (scope,)).fetchone()
            import temporary_stop as TS     # a stop's switch is a Temporary Stop (his ruling of 2026-12-15)
            row_why = "stopped (%s): %s" % (mode, why.strip())
            ts_until, ts_extra, _ = TS.repair(scope, row_why, owner_said, None, None, now)
            # the act carries the row's class, so a restore from the acts file rebuilds the row (control_settings)
            act = _act(c, "stop", scope, dict(old) if old else None,
                       dict(plan_after, switch_until=ts_until, switch_extra=json.dumps(ts_extra)), why, owner_said,
                       per_ruling, idem, now=now)
            c.execute("INSERT OR REPLACE INTO switches (scope, layer, why, said, date, until, act, at_pacific, who, "
                      "extra) VALUES (?,?,?,?,?,?,?,?,?,?)", (scope, "control", row_why, owner_said, utc(now)[:10],
                                                              ts_until, act["id"], act["at_pacific"], act["who"],
                                                              json.dumps(ts_extra)))
        # a unit target fences its admitted, unstarted run too: its start check refuses it
        cancelled = _cancel_in_scope(c, scope, "stopped: " + why, now)
        runs = _live_runs(c, scope)
        if ended_run and not any(r["id"] == ended_run for r in runs):
            e = c.execute("SELECT * FROM runs WHERE id=? AND state IN ('ended','started')", (ended_run,)).fetchone()
            runs += [dict(e)] if e else []
        if unit_target and not runs and (mode == "kill" or not cancelled):
            # a cooperative order is never written for a run just cancelled before its start: nothing would end it
            unit = scope[5:]
            done = c.execute("SELECT id, state, ended_at FROM runs WHERE unit=?", (unit,)).fetchone()
            if mode != "kill" and not done:
                # The host running the unit owns its admission and its hook's store. Let cmd_stop relay.
                return None, cancelled, [], None
            runs = [_stand_in(unit, mode == "kill")]
            if done and done["state"] not in LIVE_STATES:
                runs[0]["terminal"] = done["state"]     # its bookkeeping was its own end's or kill's: no second reap
                if mode != "kill":
                    runs[0].update(id=done["id"], ended_at=done["ended_at"] or now)
        if unit_target:
            act = _act(c, "stop", scope, None, plan_after, why, owner_said, per_ruling, idem, now=now)
        for r in runs:
            if mode != "kill" and r.get("ended_at") is not None:
                c.execute("INSERT INTO stops (unit, run, mode, act, why, at, state, ended_at) "
                          "VALUES (?,?,?,?,?,?,'done',?)", (r["unit"], r["id"], mode, act["id"], why.strip(), now,
                                                           r["ended_at"]))
                continue
            if r["id"]:     # its trials released: a stopped run is void and charges nothing (fail_system)
                c.execute("INSERT OR IGNORE INTO voids VALUES (?,?,?,?,?,?)",
                          (r["id"], r["mod"], act["id"], "stopped (%s): %s" % (mode, why.strip()), owner_said, now))
            if mode != "kill":
                r["order"] = c.execute(
                    "INSERT INTO stops (unit, run, mode, act, why, at, deadline, state) VALUES (?,?,?,?,?,?,?, "
                    "'pending')", (r["unit"], r["id"], mode, act["id"], why.strip(), now,
                                   now + deadline_s if deadline_s else None)).lastrowid
        return act, cancelled, runs, None

    store_err = None
    known = None
    if emergency:   # lock-free reads (WAL) before any side effect: a replayed key does nothing (claim r3-3), and the
        try:        # run's identity survives a locked store, so the kill is booked on THAT run (claim r3-2)
            hit = _q("SELECT * FROM acts WHERE idem=?", (idem,), p, one=True) if idem else None
            if hit:
                return {"scope": scope, "mode": mode, "act": hit, "cancelled": [], "units": [], "store": True,
                        "replayed": True}
            known = _q("SELECT * FROM runs WHERE unit=? AND state IN ('started','admitted')", (scope[5:],), p,
                       one=True)
        except Unreadable:
            pass
    try:
        with txn(p, KILL_STORE_WAIT_S if emergency else 3.0) as c:
            act, cancelled, runs, replayed = book(c)
        store = True
    except Unreadable as e:
        if not emergency:
            raise
        act, cancelled, store, replayed = None, [], False, None
        runs = [_stand_in(scope[5:], True)]
        if known:   # its family and claude scope from the store's last committed word, read without the lock
            runs = [dict(known, spec=json.dumps(dict(json.loads(known.get("spec") or "{}"), extra_units=sorted(set(
                _extra_units(known) + _extra_units(runs[0]))))), scope_err=runs[0].get("scope_err"))]
        store_err = str(e)
    out = {"scope": scope, "mode": mode, "act": act, "cancelled": cancelled, "units": [], "store": store,
           "replayed": bool(replayed)}
    if replayed:
        return out
    if not store:
        out["store_err"] = store_err
    if mode == "kill":
        res_of = {r["unit"]: _kill_checked(r, killer) for r in runs}     # after the store half, or without it
        if not store and "locked" in store_err and all(_verdict(x)[0] for x in res_of.values()):
            # the store was only busy: the kill is recorded now, with the normal wait (round-two claim 3)
            killed_some = any(x["dead"] for res in res_of.values() for x in res)
            try:
                with txn(p) as c:
                    act, cancelled, runs2, _r = book(c, known["id"] if known and killed_some else None)
                if _r:      # the same key was booked meanwhile: nothing more is written
                    out.update(act=_r, store=True, replayed=True)
                    del out["store_err"]
                    return out
                store = True
                out.update(act=act, cancelled=cancelled, store=True)
                del out["store_err"]
                first = res_of[runs[0]["unit"]]
                for r in runs2:
                    r["late"] = "; recorded after the kill (the store was locked at it)"
                    res_of.setdefault(r["unit"], first)
                runs = runs2
            except Unreadable as e:
                out["store_err"] = "%s; recording the kill after it failed too: %s" % (store_err, e)
        for r in runs:
            out["units"].append(_finish_kill(r, res_of[r["unit"]], act, why, store, p, reaper))
    else:
        for r in runs:
            if r.get("ended_at") is not None:
                out["units"].append({"unit": r["unit"], "ok": True, "said": "the run ended before it saw the order"})
                continue
            esc = (escalator or schedule_escalation)(r["unit"], deadline_s, p, r.get("order")) if deadline_s else None
            unset = bool(esc) and "NOT set" in esc
            out["units"].append({"unit": r["unit"], "ok": not unset, "said": "stop order written (%s)%s" % (
                mode, "; escalates to --kill at %s (%s)" % (pac(now + deadline_s), esc) if deadline_s else
                "; no deadline")})
    if scope == "all":      # `pipe stop all` writes an all-switch: the permit follows it (slice review 13)
        permit_sync(p=p, now=now)
    return out


def _kill_checked(r, killer):
    res = list(killer([r["unit"]] + _extra_units(r)))
    if r.get("scope_err"):
        res.append({"unit": "claude-seat-*-%s.scope" % r["unit"], "dead": None, "ms": 0, "survivors": [],
                    "said": r["scope_err"]})
    return res


def _verdict(res):
    """-> (ok, bad rows). ok: every process that was in the unit (and its claude scope) is gone; a unit with nothing
    running is fine; a cgroup that could not be read is UNVERIFIED, and a survivor is a failure."""
    bad = [x for x in res if x["dead"] is False or (x["dead"] is None and "nothing was running" not in x["said"])]
    return not bad, bad


def _finish_kill(r, res, act, why, store, p, reaper):
    """-> one killed unit's row: its run recorded killed (from ended too when the kill killed something: its own end
    receipt may land while the kill verifies, round-two claim 5) and its bookkeeping."""
    ok, _bad = _verdict(res)
    row = {"unit": r["unit"], "dead": ok and any(x["dead"] for x in res), "ms": max(x["ms"] for x in res),
           "said": "; ".join("%s: %s" % (x["unit"], x["said"]) for x in res), "ok": ok}
    if not ok:      # something survived or death is unverified: never recorded killed, the clone kept
        row["bookkeeping"] = "NOT recorded killed and its clone kept: %s" % row["said"]
        return row
    moved = not r.get("terminal")   # a stand-in is reaped as before, unless the store holds its run already ended
    if store and r.get("id"):   # only the kill that moves the run to killed reaps it (two kills: once, claim r3-5)
        moved = _mark(r["id"], "killed", "pipe stop --kill (%s): %s" % (act["id"], why), p,
                      frm=("started", "admitted") + (("ended",) if row["dead"] else ()))
    if not moved:
        row["bookkeeping"] = ("its run is already %s: its bookkeeping was that end's" % r["terminal"]) if r.get(
            "terminal") else "already recorded killed by another kill: its bookkeeping is that kill's"
    else:
        row["bookkeeping"] = (reaper or reap_detached)(r, act, why) if r.get("family") == "detached" or \
            str(r["unit"]).startswith("rm-detached-") else "no bookkeeping owed (family %s)" % r.get("family")
    row["bookkeeping"] += r.get("late", "")
    return row


def _escalation_name(unit, order):
    return "rm-control-escalate-%s%s" % (unit[-60:], "-o%d" % order if order else "")


def _disarm_escalation(unit, order):
    name = _escalation_name(unit, order) + ".timer"
    rc, out = _systemctl(["stop", name])
    if rc not in (0, 5):   # systemctl returns 5 when the timer is no longer loaded
        return "timer %s NOT disarmed (exit %d: %s)" % (name, rc, " ".join(out.split())[:80])


def schedule_escalation(unit, deadline_s, p=None, order=None, runner=subprocess.run):
    """A transient timer (bookkeeping, not pipeline work): at the deadline, `escalate` kills the run if it has not
    ended. -> line. The writer of the order may stand in a pool clone that is returned before the deadline, so the
    timer runs the first control.py that still exists: this one, then the seat clones' (detached_helper's resolver).
    The timer is named by its stop order (`order`, the stops row id), so a second deadline on one unit sets a second
    timer instead of colliding with the first (round-two claim 6). It is due at the deadline's WALL-CLOCK time, the time
    the order states (deadline-is-wall-clock): an `--on-active` timer counts monotonic time, which on this WSL2 VM falls
    behind the wall clock, and a 2-minute deadline fired 105 s late (control_agent_drill.py, 2026-11-19)."""
    import math
    name = _escalation_name(unit, order)
    due = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(math.ceil(time.time() + deadline_s)))
    import detached_helper as DH
    import wrapup
    rel = os.path.join("src", "RimMandrake", "rimflow", "control.py")
    cands = [os.path.abspath(__file__)] + [os.path.join(c, rel) for c in wrapup.seat_clones()]
    try:
        r = runner(["systemd-run", "--user", "--quiet", "--collect", "--unit", name,
                    "--on-calendar=" + due, "--timer-property=AccuracySec=1s",
                    *DH.stop_resolver(cands, ["escalate", unit, "--db", os.path.abspath(p or db_path())])],
                   # budget: danger=a hung systemd-run holds the stop; longest=1.3s (admission to start of 1057 runs,
                   # budget: control.db)
                   capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return "escalation timer NOT set (%s)" % e
    if r.returncode:
        return "escalation timer NOT set (exit %d: %s)" % (r.returncode, (r.stderr or "").strip()[:80])
    # The order commits before the timer is armed. If undo got there first, stop the newly armed timer too.
    if order and _q("SELECT id FROM stops WHERE id=? AND state LIKE 'withdrawn%'", (order,), p, one=True):
        return _disarm_escalation(unit, order) or "timer %s disarmed (order withdrawn)" % name
    return "timer %s" % name


def escalate(unit, p=None, now=None, killer=None, reaper=None):
    """The deadline of a stop order passed: kill the run if it has not ended, and say so (an act). -> line."""
    now = time.time() if now is None else now
    with txn(p) as c:
        s = c.execute("SELECT * FROM stops WHERE unit=? AND state IN ('pending','seen') AND deadline IS NOT NULL "
                      "AND deadline <= ? ORDER BY id DESC", (unit, now + ESCALATE_SLACK_S)).fetchone()
        if not s:   # a timer acts on an order whose deadline passed, never on a newer one that has none yet
            return "ESCALATE %s: nothing to do (no pending stop order's deadline has passed)" % unit
        a = _act(c, "escalate", "unit:" + unit, {"mode": s["mode"]}, {"mode": "kill"},
                 "the %s stop order's deadline passed (%s) and the run had not ended: escalated to --kill" % (
                     s["mode"], pac(s["deadline"] or now)), now=now)
        c.execute("UPDATE stops SET state='escalated', ended_at=? WHERE id=?", (now, s["id"]))
        r = c.execute("SELECT * FROM runs WHERE unit=?", (unit,)).fetchone()
    r = dict(r) if r else _stand_in(unit, True)
    res = (killer or kill_units)([unit] + _extra_units(r))
    if r.get("scope_err"):
        res = list(res) + [{"unit": "claude-seat-*-%s.scope" % unit, "dead": None, "ms": 0, "survivors": [],
                            "said": r["scope_err"]}]
    bad = [x for x in res if x["dead"] is False or (x["dead"] is None and "nothing was running" not in x["said"])]
    if bad:     # the order stays deliverable: the surviving agent's hook keeps telling it (round-three claim 9)
        try:
            with txn(p) as c:
                c.execute("UPDATE stops SET state=?, ended_at=NULL WHERE id=? AND state='escalated'",
                          (s["state"], s["id"]))
        except Unreadable as e:
            return "ESCALATION FAILED %s (%s): %s; NOT recorded killed; its order could NOT be put back (%s)" % (
                unit, a["id"], "; ".join(x["said"] for x in bad), e)
        return "ESCALATION FAILED %s (%s): %s; NOT recorded killed; its stop order stands" % (
            unit, a["id"], "; ".join(x["said"] for x in bad))
    moved = True
    if r.get("id"):     # from ended too when the kill killed something (its end receipt may land first: claim 5)
        moved = _mark(r["id"], "killed", "escalated to --kill (%s)" % a["id"], p,
                      frm=("started", "admitted") + (("ended",) if any(x["dead"] for x in res) else ()))
    book = (reaper or reap_detached)(r, a, "escalated", s["why"]) if str(unit).startswith("rm-detached-") and moved else \
        "" if moved else "(already recorded killed by another kill)"
    return "ESCALATED %s to --kill (%s): %s %s" % (unit, a["id"], "; ".join(x["said"] for x in res), book)


ACCOUNT_END_WHY = "account end on "     # the first words of the account plan's stop order (account_plan.machine_end)
ACCOUNT_END_KILL = "killed by the account end's stop order"     # kill_words of that stop; stop_resume.own_stop reads it


def kill_words(act_id, why, order_why=None):
    """-> the words of a kill for the run's record. A kill that the account end's own stop order made names the account
    end and no `pipe stop`: stop_resume.py carries that run on after the switch, as it carries a run that the switch
    itself killed (detached_helper.stop_resume_may_carry). Found 2026-12-12 on SteveDesktop: the account end's write-now
    stop escalated, two runs read "killed by pipe stop --kill" and nothing brought them back. His stop and the
    Conductor's stop keep the `pipe stop` words and are never carried on."""
    if str(order_why or "").startswith(ACCOUNT_END_WHY):
        return "%s (%s): %s" % (ACCOUNT_END_KILL, act_id, why)
    return "killed by pipe stop --kill (%s): %s" % (act_id, why)


def reap_detached(run, act, why, order_why=None):
    """A killed detached run's bookkeeping, so a relaunch needs no hand step (measured 2026-11-18 11:30 AM PST by the
    Conductor: a SIGKILL left the record `running` and the clone held, because the cgroup kill also kills the unit's
    own ExecStopPost steps). The record is marked finished/killed at once (so a relaunch waits instead of refusing),
    then a `<unit>-return` unit runs finish's ledger note and the clone's return. -> line."""
    unit = run["unit"]
    try:
        import detached_helper as DH
        msg = DH.mark_killed(unit, kill_words((act or {}).get("id", "-"), why, order_why))
    except Exception as e:      # noqa: BLE001
        return "bookkeeping FAILED: the record could not be marked killed (%s: %s); by hand: detached_helper.py " \
               "finish --unit %s; return --unit %s" % (type(e).__name__, e, unit, unit)
    if msg.startswith("no record"):
        return msg
    _systemctl(["stop", unit + "-return"], 10)
    _systemctl(["reset-failed", unit + "-return"], 5)
    py = _pinned_py.interpreter()
    rec = DH.read_record(unit) or {}
    env = ["--setenv", "RM_DISPATCHER_STATE=" + str(rec.get("state") or DH.state_dir())]
    for k in ("RIMFLOW_SEAT", "AGENT_SEAT"):
        env += ["--setenv", "%s=%s" % (k, rec.get("seat") or "BENCH")]
    for k in ("RM_DETACHED_POOL", "RM_CONDUCTOR_LOG", "RM_RUNS_ROOT", "RM_CONTROL_DB", "PATH"):
        if os.environ.get(k):
            env += ["--setenv", "%s=%s" % (k, os.environ[k])]
    env += DH.record_setenv(rec)    # the escalation timer unit carries no RM_BIG_ROOT: the record's clone says where it is
    try:
        r = subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--no-block", "--unit", unit + "-return",
                            "-p", "RuntimeMaxSec=%d" % DH.RETURN_MAX_S] + env + [py, os.path.abspath(__file__), "reap", unit],
                           # budget: danger=a hung systemd-run holds the stop; longest=1.3s (admission to start of 1057 runs,
                           # budget: control.db)
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return "%s; the finish+return unit could NOT start (%s): by hand: detached_helper.py finish --unit %s; " \
               "return --unit %s" % (msg, e, unit, unit)
    if r.returncode:
        return "%s; the finish+return unit could NOT start (exit %d: %s)" % (msg, r.returncode, (r.stderr or "")[:80])
    return "%s; %s-return runs finish + return" % (msg, unit)


def reap(unit):
    """The `<unit>-return` unit of a killed detached run: finish's note and log line, then the clone's return."""
    import detached_helper as DH
    rc1, t1 = DH.finish(unit)
    rc2, t2 = DH.return_clone(unit)
    print(t1)
    print(t2)
    return rc1 or rc2


# ---------------------------------------------------------------- the stop channel into a running agent (the hook)

def hook(p=None, unit=None, now=None, stdin=None):
    """The run's Claude Code PostToolUse hook. -> (exit code, text for the agent). One indexed lookup; silent (0, "")
    when there is no stop order, no unit, or no store (a hook never stops an agent because the store is unreadable;
    the switches and the kill still do). Exit 2 hands the text to the agent after its tool call."""
    unit = unit or os.environ.get("RM_ROLE_UNIT") or os.environ.get("RM_DETACHED_UNIT")
    if not unit:
        return 0, ""
    p = p or db_path()
    if not os.path.exists(p):
        return 0, ""
    now = time.time() if now is None else now
    try:
        # budget: danger=a locked store holds a hook of a live run; its reach leaves no record; no record of its run
        c = sqlite3.connect(p, timeout=0.5, isolation_level=None)
        try:
            c.row_factory = sqlite3.Row
            s = c.execute("SELECT * FROM stops WHERE unit=? AND state IN ('pending','seen') ORDER BY id DESC LIMIT 1",
                          (unit,)).fetchone()
            if not s:
                w = c.execute("SELECT *, EXISTS (SELECT 1 FROM voids WHERE voids.run=stops.run) AS voided "
                              "FROM stops WHERE unit=? AND state='withdrawn_owed' ORDER BY id DESC LIMIT 1",
                              (unit,)).fetchone()
                if w and c.execute("UPDATE stops SET state='withdrawn' WHERE id=? AND state='withdrawn_owed'",
                                   (w["id"],)).rowcount:
                    next_step = ("This run remains VOID. Record where you are and resume in a fresh run for a counted result."
                                 if w["voided"] else "Carry on with your work as before.")
                    return 2, ("STOP ORDER WITHDRAWN (act %s): the stop order you read earlier is taken back. %s"
                               % (w["act"], next_step))
                return 0, ""
            # a warning (mode warn) is said once and is then done; a stop order is said after each tool call
            if not c.execute("UPDATE stops SET state=CASE WHEN mode='warn' THEN 'delivered' ELSE 'seen' END, "
                             "seen_at=COALESCE(seen_at, ?), seen_n=seen_n+1, ended_at=CASE WHEN mode='warn' THEN ? "
                             "ELSE ended_at END WHERE id=? AND state IN ('pending','seen')", (now, now, s["id"])).rowcount:
                return 0, ""    # it ended between the lookup and the mark: a done order is never revived
            a = c.execute("SELECT * FROM acts WHERE id=?", (s["act"],)).fetchone()
            r = c.execute("SELECT item FROM runs WHERE unit=?", (unit,)).fetchone()
        finally:
            c.close()
    except sqlite3.Error:
        return 0, ""
    item = (r["item"] if r else None) or os.environ.get("RM_CONTROL_ITEM") or "<your item>"
    dl = s["deadline"]
    then_text, note_head = STOP_THEN_TEXT[stop_then(dict(a) if a else {})]
    text = STOP_TEXT[s["mode"]].format(act=s["act"], at=(a["at_pacific"] if a else "?"), who=(a["who"] if a else "?"),
                                       why=s["why"], item=item, deadline=pac(dl) if dl else "no deadline",
                                       deadline_text=" At %s the run is killed." % pac(dl) if dl else "",
                                       then_text=then_text + " ", note_head=note_head)
    return 2, text


def claude_settings(p=None, clone=None):
    """-> the `--settings` JSON a run's claude carries: its PostToolUse hook reads the stop channel (`hook`), from the
    run's own clone (hook_script)."""
    py = _pinned_py.interpreter()
    import shlex
    cmd = " ".join(shlex.quote(x) for x in (py, hook_script(clone), "hook", "--db", os.path.abspath(p or db_path())))
    return json.dumps({"hooks": {"PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": cmd,
                                                                              "timeout": 5}]}]}})


# ---------------------------------------------------------------- the call-site census (no launch bypasses admit)

# Files whose `systemd-run` starts no pipeline work (paths under src/RimMandrake), each with why. A pipeline launch
# passes systemd-run's arguments to launch_unit, which alone writes `systemd-run`: every other literal is a bypass.
NOT_PIPELINE = {
    "Utils/timers_guard.py": "re-arms a paused timer (no model)",
    "Utils/clone_mem_probe.py": "a memory-probe scope (no model)",
    "Utils/design_triage.py": "the web server of one review page (no model)",
    "Utils/sound/trial.py": "the web server of the sound trial's page (no model)",
    "Utils/door_cgroup.py": "a publish door check's transient cgroup scope (no model)",
    "Utils/nomad_game.py": "the keeper of one start of the test game on Nomad (no model)",
    "Utils/idle_play/fill.py": "a lane of long plays on one idle headless game (no model); its tick asks family idle_play itself",
    "Utils/run_selftests.py": "the selftest harness scope (no model)",
    "rimflow/own_cgroup.py": "a git child's own memory scope (no model)",
    "rimflow/login_watch.py": "the account login switch (no model)",
    "rimflow/seat_restart.py": "a seat restart timer (no model)",
    "rimflow/control.py": "the primitive itself, its escalation timer and its killed-run bookkeeping unit",
}
BOOKKEEPING = {
    "rimflow/upkeep.py:start_unit": "starts hand_queue.py's drain (each launch in it goes through the launch point) and "
                                    "ticket_close.py (starts no model)",
    "rimflow/detached_helper.py:return_argv": "a finished run's clone-return step (starts no model)",
    "rimflow/role_launch.py:stoppost_handoff": "a finished run's wrap-up step, an ExecStopPost (starts no model)",
    "rimflow/role_clones.py:make_in_background": "makes a missing role clone (`role_clones.py ensure`, a scratch "
                                                 "clone copy; starts no model)",
}


def _sr_list(node):
    import ast
    if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
        e = node.elts[0]
        return isinstance(e, ast.Constant) and isinstance(e.value, str) and os.path.basename(e.value) == "systemd-run"
    return False


def call_site_file(rel):
    """True when the census reads the file `rel` (relative to src/RimMandrake): a .py that is no test."""
    *dirs, f = rel.split("/")
    return (f.endswith(".py") and not (f.startswith("selftest") or f.startswith("test_") or f.endswith("_accept.py"))
            and not any(x.startswith(".") or x == "__pycache__" for x in dirs))


def sites_in(rel, text):
    """-> the call_sites rows of one file's text; [] when it does not parse. The style door reads a changed file here."""
    import ast
    import warnings
    if "systemd" not in text:   # no literal can name systemd-run: not parsed (8.3 s -> under 1 s for the tree;
        return []               # "systemd" also meets a literal split as "systemd-" "run")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    out = []

    def visit(node, fn):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(ch, ch.name)
                continue
            if _sr_list(ch):
                k = "%s:%s" % (rel, fn)
                why = ("not pipeline: " + NOT_PIPELINE[rel] if rel in NOT_PIPELINE else
                       "bookkeeping: " + BOOKKEEPING[k] if k in BOOKKEEPING else
                       "UNROUTED: starts a unit without control.launch_unit")
                out.append({"file": rel, "func": fn, "line": ch.lineno, "col": ch.col_offset,
                            "routed": not why.startswith("UNROUTED"), "why": why})
            visit(ch, fn)
    visit(tree, "<module>")
    return out


def call_sites(root=None):
    """-> [{"file", "func", "line", "col", "routed" (bool), "why"}] for every list literal whose first element is
    systemd-run in every non-test .py under `root` (src/RimMandrake). Routed only when NOT_PIPELINE or BOOKKEEPING names
    it; the selftest fails on any routed=False."""
    root = root or os.path.join(REPO, "src", "RimMandrake")
    out = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            path = os.path.join(d, f)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if not call_site_file(rel):
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except (OSError, ValueError):
                continue
            out += sites_in(rel, text)
    return out


# ---------------------------------------------------------------- reads for people

def _switches_of_copy(now):
    """-> (switch rows, rev, None) from Archmagi's pushed copy, or (None, None, cause) when the copy cannot be read or is
    stale. On SteveDesktop the copy binds (control_snapshot.use_snapshot: `pipe why`, the holds and the settings read
    it); the local store there holds its own runs, not the live switches. Item
    RIMMANDRAKE_PREPARE_MACHINELOOKS_BY_HAND_SO_THAT_IT_CAN: `pipe show` printed MachineLooks ON from the local store
    (rev 39) while `pipe why` read OFF act ct_000259 from the copy (2026-12-05)."""
    import control_snapshot as SNAP
    try:
        doc = SNAP.read_copy(now=now)
    except Exception as e:      # noqa: BLE001  SettingUnreadable or SettingMissing: the switches are UNMEASURED
        return None, None, str(e)
    rows = []
    for s in doc.get("switches") or []:
        if not isinstance(s, dict) or not _live({"until": s.get("until")}, now):
            continue
        r = {k: s.get(k) for k in ("scope", "layer", "why", "said", "date", "until", "act", "at_pacific")}
        sc = str(r["scope"] or "")
        if sc.startswith(MACHINE_ONLY_SCOPES):
            continue
        cls = {}
        try:        # the class of the row (temporary_stop.py): a Temporary Stop or a standing hold
            raw = json.loads(s.get("extra") or "{}") if not isinstance(s.get("extra"), dict) else s["extra"]
            cls = {k: raw[k] for k in ("temporary_stop", "standing", "provider", "except_kind")     # provider, except_kind: run_passes reads them
                   if isinstance(raw, dict) and raw.get(k)}
        except (ValueError, TypeError):
            pass
        r["extra"] = json.dumps(cls) if cls else None
        rows.append(r)
    return rows, doc["rev"], None


def show(mod=None, p=None, now=None, as_json=False, all_stops=False):
    """-> lines (one screen): every live switch, the live runs and the drivers of the games. A stop
    order prints only while it can still act (its run is live, or its end is not yet known); orders on ended runs are
    kept in the store and counted in one line, and `all_stops` prints each (page 2026-12-03-easy-spot-stop-delivery)."""
    now = time.time() if now is None else now
    c = read(p)
    try:
        r0 = rev(c)
        try:
            said_sw = said_binding(c)
        except Unreadable as e:
            said_sw = {"on": False, "who": "", "at": "", "why": "UNREADABLE: %s" % e, "set": True}
        sw = [dict(r) for r in c.execute("SELECT * FROM switches ORDER BY scope, layer").fetchall() if _live(r, now)]
        live =[dict(r) for r in c.execute("SELECT * FROM runs WHERE state IN ('admitted','started') ORDER BY "
                                           "admitted_at").fetchall()]
        # Legacy rows may still be pending after the run's end. Keep unseen writing orders in the display.
        stops = [dict(r) for r in c.execute(
            "SELECT s.*, r.ended_at AS run_ended_at FROM stops s LEFT JOIN runs r "
            "ON r.id=s.run OR (s.run IS NULL AND r.unit=s.unit) "
            "WHERE s.state IN ('pending','seen') OR (s.state='done' AND s.seen_at IS NULL AND s.mode!='warn') "
            "ORDER BY s.id")]
        lock = None
        try:        # WAL: a reader sees the last committed state; a writer holding the lock makes every act wait
            c.execute("PRAGMA busy_timeout=50")
            c.execute("BEGIN IMMEDIATE")
            c.execute("ROLLBACK")
        except sqlite3.Error as e:
            lock = _err(e)
    except sqlite3.Error as e:
        raise Unreadable(_err(e))
    finally:
        c.close()
    for order in stops:
        run_ended = order.pop("run_ended_at")
        if run_ended is not None and order["state"] in ("pending", "seen"):
            order.update(state="done", ended_at=run_ended)
    stops = [s for s in stops if s["state"] != "done" or (s["seen_at"] is None and s["mode"] != "warn")]
    unbound = {s["id"]: s for s in stops if s["state"] == "pending" and s["seen_at"] is None and s["run"] is None
               and s["unit"].startswith("rm-detached-")}
    if unbound and (HOST_RUNNER is not None or (not test_process() and is_live(p))):
        import run_host
        ends = run_host.peer_end_receipts({s["unit"] for s in unbound.values()}, socket.gethostname(),
                                          runner=HOST_RUNNER or subprocess.run)
        for order in unbound.values():
            if order["unit"] in ends:
                order.update(state="done", ended_at=ends[order["unit"]])
    copy_why, on_copy = None, False     # on SteveDesktop the switches are Archmagi's copy's, never the local store's
    if p is None:
        try:        # a checkout without the ssh-bearing module (the Work Desktop's) reads its own store as before
            import control_snapshot as SNAP
        except ImportError:
            SNAP = None
        local_sw = [r for r in sw if r["layer"] != "owner" and str(r["scope"]).startswith(LOCAL_SCOPES)]
        on_copy = bool(SNAP and SNAP.use_snapshot())
        if on_copy:
            sw, r0, copy_why = _switches_of_copy(now)
            have = {(r["scope"], r["layer"]) for r in (sw or ())}
            sw = list(sw or ()) + [r for r in local_sw if (r["scope"], r["layer"]) not in have]
    mods = [key(mod)] if mod else sorted({s["scope"][4:] for s in sw if s["scope"].startswith("mod:")})
    kept = [s for s in stops if s["state"] == "done"]      # an order on an ended run: kept in the store, not shown
    if not all_stops:
        stops = [s for s in stops if s["state"] != "done"]
    if as_json:
        return [json.dumps({"rev": r0, "switches": sw, "live": live, "stops": stops,
                            "said_binding": said_sw, "switches_from": "archmagi_copy" if on_copy else "store",
                            "switches_unmeasured": copy_why},
                           sort_keys=True, default=str)]
    out = ["STORE LOCKED: %s; this is the last committed state, and every launch and act waits up to 3 s then "
           "refuses (pipe doctor)" % lock] if lock else []
    glob = [s for s in sw if s["scope"] == "all"]
    if copy_why:
        out.append("control switches UNMEASURED: Archmagi's copy cannot be read (%s); this machine's own store is not "
                   "the live one" % copy_why)
    else:
        out.append("control rev %d%s: ALL %s" % (r0, " (Archmagi's copy)" if on_copy else "",
                                                 "; ".join(describe(s) for s in glob) if glob else "ON"))
    out += game_lines()
    out += closed_machine_lines(p)
    if not said_sw["on"]:
        out.append(said_binding_line(said_sw) + "  (this machine's store; `rimflow said switch on --why ...`)")
    # the two lists of his ruling of 2026-12-15 (temporary_stop.py): Temporary Stops with their four parts and time
    # left, standing holds with their rule, and UNCLASSED for a row that is neither
    import temporary_stop as TS
    if not copy_why:
        out += TS.lists([s for s in sw if s["scope"] != "all" or TS.kind(s) != "unclassed"], now)
    for m in mods:
        ms = [s for s in sw if s["scope"] == "mod:" + m]
        out.append("%-18s %s" % (m, "UNMEASURED (no readable copy)" if copy_why else TS.mod_label(ms, now) if ms else "ON"))
        if mod:
            out += ["  %s" % describe(s) for s in ms]
    lv = [r for r in live if not mod or r["mod"] == key(mod)]
    out.append("runs in flight: %s" % (", ".join("%s %s(%s)" % (r["unit"], r["state"], r["mod"] or r["family"])
                                                 for r in lv[:6]) + (" +%d" % (len(lv) - 6) if len(lv) > 6 else "")
                                       if lv else "[] (none admitted or started through control)"))
    for s in stops:
        if s["state"] == "done":
            status = "the run ended before it saw the order"
        elif s["id"] in unbound:
            status = "delivery unconfirmed (no run receipt)"
        else:
            status = "%s (seen %s)" % (s["state"], pac(s["seen_at"]) if s["seen_at"] else "not yet")
        out.append("stop order %s on %s: %s" % (s["mode"], s["unit"], status))
    if kept and not all_stops:
        out.append("stop orders kept, not shown: %d on ended runs (./pipe show --all prints each)" % len(kept))
    return out


def closed_machine_lines(p=None):
    """-> one line per machine the user closed to new launches (machine_closed.py); none when none is closed. A store that
    cannot be read is a line that says so, never nothing."""
    try:
        sys.path.insert(0, HERE) if HERE not in sys.path else None
        import machine_closed as MC
        return MC.show_lines(p)
    except Exception as e:      # noqa: BLE001
        return ["machines closed: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)]


def game_lines(short=False):
    """-> one line per game: who drives it, read from its lock at this moment (game_lock.py, the one record of who drives
    a game; RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE). No lock readable here: no line. A reading that
    fails says COULD NOT LOOK, never nothing."""
    out = []
    try:
        sys.path.insert(0, HERE) if HERE not in sys.path else None
        import game_lock as GL
        for g in GL.games():
            path = GL.lock_path(g)
            if not path:
                continue
            r = GL.query(g, pipe=False, path=path)
            out.append(("%s %s%s" % (GL.game_names.show(g), r["state"], " " + r["seat"] if r.get("seat") and r["state"] != "FREE"
                                          else "")) if short else r["line"])
    except Exception as e:      # noqa: BLE001
        out.append("games: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e))
    return out


def why(target, p=None, now=None):
    """-> one line: may a run on this mod or ticket start now, and what stops it; then the game holds and drivers."""
    now = time.time() if now is None else now
    sc = scope_of(target, strict=False)
    kind, _, name = sc.partition(":")
    spec = dict({"family": "detached"}, **({kind: name} if kind in ("mod", "item", "role", "game", "art") else {}))
    off = blocked(spec, p, now)
    try:
        gh = game_holds(p, now)
        games = " | games held: %s" % "; ".join("%s %s" % kv for kv in sorted(gh.items())) if gh else ""
    except Unreadable as e:
        games = " | game holds UNMEASURED (%s)" % e
    drivers = game_lines(short=True)
    games += " | drivers now: %s" % "; ".join(drivers) if drivers else ""
    return "%s: %s%s" % (_shown(sc), ("BLOCKED " + off) if off else "nothing stops a start", games)


def log(n=10, p=None):
    rows = _q("SELECT * FROM acts ORDER BY rev DESC LIMIT ?", (n,), p)
    if not rows:
        return ["[] no acts yet (the store at %s is initialised and empty)" % (p or db_path())]
    return ["%s r%d %s %-5s %s: %s%s [%s -> %s]" % (
        r["id"], r["rev"], r["at_pacific"], r["kind"], r["scope"], r["why"][:120],  # cut-ok: terminal display
        " (his words: %s)" % r["owner_said"][:60] if r["owner_said"] else "", _brief(r["before"]), _brief(r["after"]))
        for r in reversed(rows)]


def _brief(raw, n=60):
    """An act's stored before or after, short, for `pipe log` (before-is-read): a switch row as OFF <act> (<why>)."""
    try:
        v = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        v = raw
    if v is None:
        return "none"
    if isinstance(v, dict) and "layer" in v and "why" in v:
        return "OFF%s (%s)" % (" " + v["act"] if v.get("act") else "", str(v["why"])[:40])
    t = v if isinstance(v, str) else json.dumps(v, sort_keys=True, default=str)
    return t if len(t) <= n else t[:n - 3] + "..."


# ---------------------------------------------------------------- the command line

def _who_line(a):
    return "act %s rev %s at %s" % (a["id"], a["rev"], a.get("at_pacific"))


def _scope_to_lift(t, p=None):
    """-> the scope `pipe on` lifts. A name that main no longer knows (a retired launch family, a removed mod) still
    counts while a stop stands on it: otherwise no command could lift that stop (2026-12-28)."""
    try:
        return scope_of(t, unseeded=True)
    except Refused:
        name = str(t).strip()
        for s in switches(p):
            if s["scope"] in (name, "mod:" + name, "family:" + name):
                return s["scope"]
        raise


def cmd_switch(o, off, p=None, now=None):
    """`pipe off <target...>` writes one Temporary Stop over every target (or, with --standing, a standing hold);
    `pipe on <target>` ends it. A part not given is filled and marked in the printed template (temporary_stop.py)."""
    import temporary_stop as TS
    targets = o.target if isinstance(o.target, (list, tuple)) else [o.target]
    if not off and len(targets) > 1:
        raise Refused("pipe on takes one target")
    now = time.time() if now is None else now
    scopes = [scope_of(t, unseeded=True) if off else _scope_to_lift(t, p) for t in targets]
    extra, rec, missing = None, None, []
    if off and getattr(o, "provider", None):
        extra = {"provider": o.provider}
        if getattr(o, "except_kind", None):
            extra["except_kind"] = [k.strip() for k in o.except_kind.split(",") if k.strip()]
    elif off and getattr(o, "except_kind", None):
        raise Refused("--except-kind needs --provider (it names the kinds of that provider's jobs that the stop lets through)")
    if off and getattr(o, "end", None):     # its end condition: the upkeep pass lifts the off when it reads true
        import pipe_off_end as POE
        try:
            extra = dict(extra or {}, end=POE.parse(o.end))
        except POE.Refused as e:
            raise Refused(str(e))
    if off and getattr(o, "standing", None):
        extra = dict(extra or {}, standing={"rule": o.standing.strip()})
    elif off:
        end = (extra or {}).get("end")
        rec, missing = TS.record(scopes, what=getattr(o, "what", None), why=o.why,
                                 expected_end=getattr(o, "until", None) or (
                                     "its end condition reads true (%s)" % TS.end_text(end) if end else None),
                                 ages_out=getattr(o, "ages_out", None), owner_words=o.owner_said, now=now,
                                 stated_by="user" if o.owner_said else "conductor")
        extra = dict(extra or {}, temporary_stop=rec)
    # a `pipe` act prints at most 3 lines per target: the template rides on the first line, the defaults on the last
    head = (TS.one_line(rec, missing) if rec is not None else "RULE: %s (it never ages out)" % extra["standing"]["rule"]
            if off and extra and extra.get("standing") else None)
    tail = ("; filled by default, ask him once: %s" % ", ".join(missing)) if missing else ""
    out = []
    for i, (t, scope) in enumerate(zip(targets, scopes)):
        # one --idem key per target: a shared key made every target after the first read as a replay of it (2026-12-19:
        # a `pipe off` of 14 targets stopped only the first). One target keeps the key as given.
        idem = o.idem if not o.idem or len(targets) == 1 else "%s:%s" % (o.idem, scope)
        lines = _switch_one(o, off, t, scope, extra, p, now, idem=idem)
        if i == 0 and head and len(lines) >= 1:
            lines[0] += ": " + head
        if i == len(targets) - 1 and tail and lines:
            lines[-1] += tail
        out += lines
    return out


def _switch_one(o, off, target, scope, extra, p, now, idem=None):
    import game_names
    shown = game_names.show_scope(scope)     # game:a is the store's key; people read game:ArchBig
    r = switch(scope, off, o.why, owner_said=o.owner_said, per_ruling=o.per_ruling, idem=idem, extra=extra, p=p,
               now=now)
    if r["replayed"]:
        return ["%s: already applied as %s (idempotency key %s): nothing changed" % (shown, r["act"]["id"], idem)]
    glines = [r["guard"]] if r.get("guard") else []      # the launch guard's own line (game scopes, `pipe on`/`off`)
    if not off and not r["had"]:
        if r["still"]:
            return ["%s: no `pipe off` switch to lift; still %s" % (shown, r["still"][0][:160])] + glines  # cut-ok: terminal display
        return ["%s is already ON (the store holds no switch for it)" % shown] + glines
    if r.get("withdrawn"):
        lines0 = ["%s: stop order(s) withdrawn: %s" % (shown, ", ".join(x["unit"] for x in r["withdrawn"]))]
    else:
        lines0 = []
    after = ("STANDING HOLD" if (extra or {}).get("standing") else "TEMPORARY STOP") if off else (
        "still " + r["still"][0][:120] if r["still"] else "ON")  # cut-ok: terminal display
    lines = ["%s %s -> %s%s" % (shown, r["before"], after,
                                "; cancelled before start: %s" % ", ".join(r["cancelled"]) if r["cancelled"] else "")]
    lines += glines
    rep = r.get("replaced")
    if rep:     # the old switch's reason is gone from the store now: a later `pipe on` lifts both (2026-11-23)
        lines.append("REPLACES %s (%s, %s): %s -- a later `pipe on %s` lifts that switch too; to keep it, put it back "
                     "with its own --why" % (rep.get("act") or "-", rep.get("who") or "-", rep.get("at_pacific") or "-",
                                            str(rep.get("why") or "")[:300], target))  # cut-ok: terminal display
    if off:
        try:
            live = [x for x in _q("SELECT * FROM runs WHERE state='started'", p=p) if _in_scope(x, scope)]
        except Unreadable as e:     # could not look is never "none live" (round-four claim 12)
            live = None
            tail = "; live runs in it UNVERIFIED (%s): pipe show, then pipe stop %s if one is" % (e, target)
        if live is not None:
            tail = ("; %d run(s) live in it, untouched: stop with pipe stop %s --write-now | --at-easy-spot | --kill"
                    % (len(live), target)) if live else "; new starts only (no run is live in it)"
        lines.append(_who_line(r["act"]) + tail)
    else:
        lines.append(_who_line(r["act"]))
    lines.append("undo: pipe %s %s --why \"...\"" % ("on" if off else "off", target))
    return lines0 + lines


def remote_stop(target, mode, why, root=None, runner=subprocess.run, end=False, idem=None, options=()):
    """A unit whose detached record names a host (run_host.py) is stopped by that host's own `./pipe stop`; nothing
    here holds it. -> (code, lines), or None when the target is not such a unit."""
    t = str(target or "").strip()
    t = t[len("unit:"):] if t.startswith("unit:") else t
    t = t[:-len(".service")] if t.endswith(".service") else t
    if not t.startswith("rm-"):
        return None
    import detached_helper as DH
    import run_host
    if os.environ.get(run_host.STOP_HERE):
        return None
    rec = DH.read_record(t, root, create=False)
    if not (isinstance(rec, dict) and run_host.door(rec.get("host"))):
        return None
    host, shown = rec["host"], run_host.show(rec["host"])
    if t.startswith("rm-attempt-") and rec.get("pending_receipt"):
        # the marker of a launch cut off here while its ssh ran: the host knows the unit by the attempt key, never by this
        # marker's name (2026-12-09: the host was sent the marker's name, found nothing, and this machine printed `done`)
        known = run_host.lookup_attempt(host, rec.get("attempt"), runner=runner)
        if known.kind == "could_not_look":
            return FAILED, ["unit:%s stop on %s: COULD NOT LOOK (%s): the unit of attempt %s is not known, so nothing is "
                            "known stopped; pipe stop %s again when the host answers" % (
                                t, shown, " ".join(str(known.cause).split())[:200], rec.get("attempt"), t)]  # cut-ok: terminal display
        if known.kind == "empty":
            return OK, ["unit:%s stop on %s: WAS NOT RUNNING (looked: the host holds no run of attempt %s; a launch still "
                        "in flight there would record one, so stop again if it appears)" % (t, shown, rec.get("attempt"))]
        rec = dict(rec, unit=known.value["unit"])
    argv = run_host.stop_argv(rec, mode, why, end=end, idem=idem, options=options)
    try:
        r = runner(argv, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)  # budget: class=call
        rc, said = r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as e:  # noqa: BLE001 - could not look: the unit is not known stopped
        rc, said = None, "%s: %s" % (type(e).__name__, e)
    tail = said[-400:] or "(the host said nothing)"  # cut-ok: terminal display
    if rc is None or rc == SSH_UNREACHED:
        cause = " ".join(said.split())[:200] or ("rc %s" % rc)  # cut-ok: terminal display
        return FAILED, ["unit:%s stop on %s: COULD NOT LOOK (%s): %s is not known stopped; pipe stop %s again when the "
                        "host answers" % (t, shown, cause, rec["unit"], t), tail]
    if rc != 0:
        return FAILED, ["unit:%s stop on %s: NOT DONE (rc %s)" % (t, shown, rc), tail]
    if mode == "kill" and "nothing was running" in said and "dead in" not in said and "killed" not in said:
        # the host looked and found nothing in the unit: that is "was not running", never "stopped"
        return OK, ["unit:%s stop on %s: WAS NOT RUNNING (the host looked at %s: nothing was running in it)" % (
            t, shown, rec["unit"]), tail]
    return OK, ["unit:%s stop on %s: done" % (t, shown), tail]


HOST_RUNNER = None      # a test's stand-in for subprocess.run of the host stops; a test process with none sends none
SSH_UNREACHED = 255     # ssh lost transport, including when the reply never arrived


def host_stops(target, mode, why, end=False, runner=None, env=None, idem=None, options=()):
    """A stop of an item or a scope reaches each host: each host with a stop door (run_host.STOP_HOSTS) runs its own `./pipe
    stop <target>` (run_host.scope_stop_argv), and that host's store finds its own runs of the scope, a run that this
    machine holds no record of included. On 2026-12-01 a stop of item:RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_
    CODEX_FOR_HIS_CARD (ct_000415) said "no run live" here while that item's bundle run lived on SteveDesktop 19 more
    minutes: a bundle on a host keeps only its marker here. -> (ok, lines): one line per host, naming what its stop
    reached or that it could not look; ok is False when a host could not look or its stop failed. Nothing is sent by a
    host's own stop that a scope stop sent (run_host.STOP_HERE), nor to this machine, nor from a test process that set
    no stand-in runner."""
    import run_host
    env = os.environ if env is None else env
    if env.get(run_host.STOP_HERE):
        return True, []
    runner = runner or HOST_RUNNER
    if runner is None:
        if test_process():
            return True, []
        runner = subprocess.run
    me = run_host._norm(socket.gethostname())
    ok, lines = True, []
    for key in sorted(run_host.STOP_HOSTS):
        name = run_host.show(key)
        if key == me:
            continue
        argv = run_host.scope_stop_argv(key, target, mode, why, end=end, idem=idem, options=options)
        try:
            r = runner(argv, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)  # budget: class=call
            rc, said = r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
        except Exception as e:  # noqa: BLE001 - could not look: its runs are not known stopped
            rc, said = None, "%s: %s" % (type(e).__name__, e)
        head = " ".join((said.splitlines() or ["(the host said nothing)"])[0].split())
        if rc == 0 and said:
            lines.append("on %s: %s" % (name, head[:400]))  # cut-ok: terminal display
            continue
        ok = False
        if rc is None or rc in (0, SSH_UNREACHED):
            cause = " ".join(said.split())[:300] or ("no stop receipt" if rc == 0 else "rc %s" % rc)  # cut-ok: terminal display
            lines.append("on %s: COULD NOT LOOK (%s): its runs of %s are not known stopped; pipe stop %s again when "
                         "it answers" % (name, cause, target, target))  # cut-ok: terminal display
        else:
            lines.append("on %s: NOT DONE (rc %s): %s" % (name, rc, " ".join(said.split())[:400]))  # cut-ok: terminal display
    return ok, lines


def _unit_held_here(r):
    """A probe_result answer: value(True) when a unit stop's run is this machine's (it killed something, cancelled an
    unstarted run, or has a detached record here), value(False) when it is not, could_not_look when the record here cannot be
    read. Other units need a local admission record: a stand-in result proves no local run. A unit with no local record
    may live on a host (its kill read only a stand-in row: `nothing was running in it`, 2026-12-09), so the hosts are
    asked; they are asked too when the record could not be read, never concluding "held here"."""
    if not r["scope"].startswith("unit:"):
        return P.value(False)
    if r["cancelled"] or any(u.get("dead") for u in r["units"]):
        return P.value(True)
    unit = r["scope"][5:]
    try:
        if not unit.startswith("rm-detached-"):
            # A stand-in result (including a written order) proves no local run. Codex host and whole jobs have
            # no detached record: their admission in this store is the evidence that they run here.
            return P.value(run_state(unit) is not None)
        import detached_helper as DH
        return P.value(isinstance(DH.read_record(unit, create=False), dict))
    except Exception as e:  # noqa: BLE001 - could not look: ask the hosts too, never conclude "held here"
        return P.could_not_look("%s: %s" % (type(e).__name__, e))


def cmd_stop(o):
    import run_host

    modes = [m for m, f in (("write_now", o.write_now), ("at_easy_spot", o.at_easy_spot), ("kill", o.kill)) if f]
    if len(modes) > 1:
        raise Refused("one stop mode, not %s" % ", ".join(modes))
    mode = modes[0] if modes else DEFAULT_STOP_MODE
    named = bool(modes)
    then = "end" if getattr(o, "end", False) else "continue"
    if then == "end" and mode == "kill":
        raise Refused("--end goes with a writing stop; a --kill is never carried on anyway")
    dl = parse_dur(o.deadline) if o.deadline else None
    options = run_host.stop_options(o.deadline, o.owner_said, o.per_ruling)
    remote = remote_stop(o.target, mode, o.why, end=then == "end", idem=o.idem, options=options)
    if remote is not None:
        return remote
    r = stop(o.target, mode, o.why, deadline_s=dl, owner_said=o.owner_said, per_ruling=o.per_ruling, idem=o.idem,
             then=then)
    if r["replayed"]:
        act = r["act"]
        lines = ["%s stop: local act %s already recorded (idempotency key %s)" %
                 (act["scope"], act["id"], o.idem)]
        if act["kind"] != "stop" or act["scope"] != r["scope"]:
            return REFUSED, lines + ["use a new key for a different act or scope"]
        if not act["scope"].startswith("unit:"):
            try:
                current = next((s for s in switches() if s["scope"] == act["scope"] and s["layer"] == "control"), None)
            except Unreadable as exc:
                return UNREADABLE, lines + ["COULD NOT LOOK at the current scope stop: %s" % exc]
            if current is None or current["act"] != act["id"]:
                return OK, lines + ["the current scope has lifted or replaced this stop"]
            saved = json.loads(act["after"])
            saved_options = run_host.stop_options(saved.get("deadline_s"), act.get("owner_said"), act.get("per_ruling"))
            far_ok, far = host_stops(act["scope"], saved["mode"], act["why"], end=saved["mode"] != "kill" and saved["then"] == "end",
                                     idem=o.idem, options=saved_options)
            return (OK if far_ok else FAILED), lines + far
        return OK, lines
    bad = [u for u in r["units"] if not u.get("ok")]
    # a unit target goes on to the hosts only when no run of it lives here (a host run whose record this machine lacks)
    held = _unit_held_here(r)
    far_ok, far = (True, []) if held.kind == "value" and held.value else host_stops(
        o.target, mode, o.why, end=then == "end", idem=o.idem, options=options)
    if held.kind != "value":
        far = ["COULD NOT LOOK at this machine's record of %s (%s): the hosts were asked too" % (o.target, held.cause)] + far
    head = "%s stop %s (%s%s): %s" % (r["scope"], "--" + mode.replace("_", "-"), "named" if named else
                                      "NO MODE GIVEN: the default; always name one", "" if r["store"] else
                                      "; STORE UNREADABLE: %s" % r.get("store_err"),
                                      "; ".join("%s %s" % (u["unit"], ("dead in %d ms" % u["ms"]) if u.get("dead")
                                                           else u["said"]) for u in r["units"]) or "[] no run live")
    if far and r["scope"].startswith("unit:"):    # this machine's reading is not the answer: the hosts' lines are
        head = head.replace("nothing was running in it", "nothing was running on THIS machine (the hosts' answers follow)")
    l2 = ("%s%s" % (_who_line(r["act"]) if r["act"] else "no act written",
                    "; cancelled before start: %s" % ", ".join(r["cancelled"]) if r["cancelled"] else ""))
    if mode == "kill":
        l2 += "; " + "; ".join(u.get("bookkeeping", "") for u in r["units"])[:300]  # cut-ok: terminal display
    then_line = [] if mode == "kill" or not r["act"] else [
        "then END: no run carries the work on" if then == "end" else
        "then CARRIED ON: a fresh run picks the work up from its LEFT OPEN note once the cause is gone (--end ends it)"]
    undo_line = ["undo: pipe undo %s --why \"...\" (withdraws the order while the run has not obeyed it)" %
                 r["act"]["id"]] if r["act"] else []
    missing_run = mode != "kill" and r["act"] is None and not far
    return (FAILED if bad or not far_ok or missing_run else OK), [head[:400]] + far + [l2[:400]] + then_line + undo_line  # cut-ok: terminal display


def parse_dur(s):
    s = str(s).strip().lower()
    mult = {"s": 1, "m": 60, "h": 3600}
    try:
        v = int(float(s[:-1]) * mult[s[-1]]) if s[-1] in mult else int(float(s))
    except (ValueError, IndexError):
        raise Refused("a duration is N, Ns, Nm or Nh, got %r" % s)
    if v < 1:   # 0 would silently mean "no deadline" (round-three claim 11)
        raise Refused("a deadline is at least 1 s, got %r" % s)
    return v


def cmd_void(o):
    r = void(o.run, o.why, mod=o.mod, owner_said=o.owner_said, per_ruling=o.per_ruling, idem=o.idem)
    if r["replayed"]:
        return ["%s is already void (%s): nothing changed" % (o.run, r["act"]["id"])]
    return ["%s: void%s" % (o.run, " (mod %s)" % r["mod"] if r["mod"] else ""), _who_line(r["act"])]


def doctor():
    try:
        c = read()
        try:
            ok = c.execute("PRAGMA quick_check").fetchone()[0]
            if ok != "ok":      # a damaged store is not a healthy one (round-four claim 11)
                raise Unreadable("corrupt: quick_check says %s" % str(ok)[:200].replace("\n", " | "))  # cut-ok: exception message
            lines = ["store %s: quick_check ok, rev %d" % (db_path(), rev(c))]
            if not os.access(db_path(), os.W_OK):
                raise Unreadable("permission denied on %s" % db_path())
            c.execute("PRAGMA busy_timeout=3000")   # a held write lock is no healthy store (slice review 17)
            c.execute("BEGIN IMMEDIATE")
            c.execute("ROLLBACK")
        except sqlite3.Error as e:
            raise Unreadable(_err(e))
        finally:
            c.close()
        lines.append("reconcile: abandoned or ended %s" % (reconcile() or "[] none"))
        blind = [r["unit"] for r in ghosts()["unreadable"]]
        if blind:
            lines.append("UNREADABLE in systemd (left started): %s" % blind)
        sys.path.insert(0, HERE) if HERE not in sys.path else None
        import mod_owner_hold as OH
        try:
            lines += OH.drift()[1]
        except OH.Unreadable as e:
            lines.append("owner hold mirror: could not look (%s)" % e)
        return OK, lines
    except Unreadable as e:
        return UNREADABLE, ["CONTROL UNREADABLE: %s" % e,
                            "fix: missing -> `pipe init`; permission -> chmod u+rw; corrupt -> move it aside "
                            "(keep it) and `pipe init`; locked -> find the writer (fuser %s)" % db_path()]


COPY_WRITE_VERBS = ("on", "off", "void", "model", "undo")


def copy_write_refusal(av):
    """-> the REFUSED text when argv `av` is a write to the control store on a machine that reads only Archmagi's copy of
    it (SteveDesktop: control_snapshot.use_snapshot), else None. Danger: such a write lands in this machine's own store, no
    reader here reads that store, and the act printed a calm line while the stop stayed in force (2026-12-20,
    RIMMANDRAKE_LIFT_THE_NO_FACTION_WORK_RULE_AND_THE_HELD). The text carries the whole command to run on Archmagi.
    Reads, and the scopes this machine keeps itself (LOCAL_SCOPES), are not writes of the shared store."""
    verb = av[0] if av else None
    if verb not in COPY_WRITE_VERBS:
        return None
    import control_snapshot as SNAP
    if not SNAP.use_snapshot():
        return None
    rest = [a for a in av[1:] if not a.startswith("-")]
    if verb in ("on", "off") and rest and all(a.startswith(LOCAL_SCOPES) for a in rest[:1]):
        return None
    if verb == "model" and len(rest) < 2 and not any(a.split("=")[0] in ("--effort",) for a in av):
        return None         # `pipe model` and `pipe model <role>` only read
    import shlex
    return ("this machine reads Archmagi's copy of the control store, so `pipe %s` here changes nothing any reader sees "
            "(nothing was written). Run it on Archmagi: ssh mandrake@archmagi-wsl %s"
            % (verb, shlex.quote("cd ~/rm/bench && ./pipe " + shlex.join(av))))


def main(argv=None):
    av = list(sys.argv[1:] if argv is None else argv)
    why_not = copy_write_refusal(av)
    if why_not:
        print("pipe: REFUSED: %s" % why_not)
        return REFUSED
    if av[:1] in (["set"], ["settings"]):
        import control_settings as S
        if av[0] == "settings" or S.handles_set(av[1:]):
            return S.pipe(av)
    if av[:1] == ["hook"]:      # the run's PostToolUse hook: as fast and as quiet as possible
        db = av[av.index("--db") + 1] if "--db" in av else None
        code, text = hook(db)
        if text:
            sys.stderr.write(text + "\n")
        return code
    import argparse  # only the CLI parses arguments; game_lock imports this module for its control-store read
    ap = argparse.ArgumentParser(prog="pipe", description=__doc__.split("\n\n")[0],
                                 epilog="Typed settings: pipe settings [name] or pipe set NAME VALUE --why REASON.")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="verb", required=True)

    def w(p):
        p.add_argument("--why", required=True)
        p.add_argument("--owner-said")
        p.add_argument("--per-ruling")
        p.add_argument("--idem", help="idempotency key: a retried command with the same key changes nothing")
        return p
    for v in ("on", "off"):
        p = w(sub.add_parser(v, help="a Temporary Stop over each target: it ages out in 1 day unless --ages-out "
                                     "says otherwise; --standing for a hold under a long-standing rule" if v == "off"
                                else "end a Temporary Stop or a standing hold on the target"))
        p.add_argument("target", nargs="+" if v == "off" else None)
        if v == "off":
            p.add_argument("--provider", choices=("claude", "codex", "gemini"),
                           help="hold only this model provider; omitted holds every provider")
            p.add_argument("--except-kind", dest="except_kind",
                           help="with --provider: the job kinds the stop lets through, comma-separated from "
                                "art,design,pipeline,other (Codex is for art generation only: --provider codex "
                                "--except-kind art)")
            p.add_argument("--what", help="what it bans (default: new starts on the targets)")
            p.add_argument("--until", help="the expected end: an event, or a date (YYYY-MM-DD HH:MM Pacific) that "
                                           "reads DUE when it passes")
            p.add_argument("--ages-out", help="when it lifts no matter what: Nd|Nh|Nm or a Pacific date "
                                              "(default: 1 day from now)")
            p.add_argument("--standing", metavar="RULE", help="a standing hold under this long-standing rule, never "
                                                             "a Temporary Stop; it never ages out")
            p.add_argument("--end", help="the end condition the upkeep pass reads (pipe_off_end.py): "
                                         "closed:<ITEM> | cmd:<command>")
    p = w(sub.add_parser("stop"))
    p.add_argument("target")
    p.add_argument("--write-now", action="store_true", help="stop now, write where you are, end")
    p.add_argument("--at-easy-spot", action="store_true", help="finish the unit in hand, write where you are, end "
                                                               "(the default; name it anyway)")
    p.add_argument("--kill", action="store_true", help="FORCE KILL: SIGKILL the whole cgroup, no write")
    p.add_argument("--deadline", help="after it, a writing stop escalates to --kill (default 100m for --write-now: 10 times the longest "
                        "measured order to end)")
    p.add_argument("--end", action="store_true", help="the work ends with this writing stop: no run carries it on "
                                                      "(default: a fresh run carries it on once the cause is gone)")
    p = sub.add_parser("show")
    p.add_argument("mod", nargs="?")
    p.add_argument("--json", action="store_true", dest="json2")
    p.add_argument("--all", action="store_true", dest="all_stops", help="also print each stop order on an ended run")
    p = sub.add_parser("why")
    p.add_argument("mod")
    p = sub.add_parser("log")
    p.add_argument("-n", type=int, default=10)
    p = w(sub.add_parser("void"))
    p.add_argument("run")
    p.add_argument("--mod")
    p = sub.add_parser("model", help="every role's model and effort (no argument: the listing); a role's, a seat "
                                     "window's or a mod's builder pin")
    p.add_argument("mod", nargs="?", help="a role (role_models.py ROLES: builder, judge, gemini-lane, rm-testpilot, ...), "
                                          "a seat window (conductor, bench, messenger, or seat:<name>), or a mod name")
    p.add_argument("model", nargs="?",
                   help="for a mod: fable|opus|sonnet|default; for a role or a seat: a model of its provider, or default")
    p.add_argument("effort_pos", nargs="?", metavar="effort",
                   help="for a role or a seat window: optional effort level beside the model (low, medium, high, xhigh, "
                        "max, default, none)")
    p.add_argument("--effort", dest="effort_flag",
                   help="for a role or a seat window: effort level (low, medium, high, xhigh, max, default, none)")
    p.add_argument("--why")
    p.add_argument("--owner-said")
    p.add_argument("--by-card")
    p.add_argument("--per-ruling")
    p.add_argument("--idem", help="idempotency key: a retried command with the same key changes nothing")
    p = sub.add_parser("export")
    p.add_argument("--to", default=os.path.join(REPO, "infrastructure", "state", "control", "acts.jsonl"))
    sub.add_parser("permit")
    p = sub.add_parser("init")
    sub.add_parser("doctor")
    for v in ("condition", "ended", "escalate"):
        p = sub.add_parser(v)
        p.add_argument("run")
        p.add_argument("--db")
    p = w(sub.add_parser("undo", help="a compensating act: a setting goes back to its value before; an OFF or an "
                                      "unobeyed stop is withdrawn"))
    p.add_argument("act")
    p.add_argument("--by-card", dest="by_card")
    p = sub.add_parser("reap")
    p.add_argument("unit")
    try:
        o = ap.parse_args(av)
    except SystemExit as e:
        return REFUSED if e.code else OK
    as_json = o.json or getattr(o, "json2", False)
    code = OK
    try:
        if o.verb in ("condition", "ended", "escalate"):
            if o.db:
                os.environ["RM_CONTROL_DB"] = o.db
            _hook_quiet()
            try:
                if o.verb == "condition":
                    code, line = condition(o.run)
                else:
                    code, line = OK, ended(o.run) if o.verb == "ended" else escalate(o.run)
                    if line.startswith("ESCALATION FAILED"):
                        code = FAILED
            except Exception as e:      # noqa: BLE001  named in the journal; the fds are /dev/null now
                _receipt("%s %s: FAILED: %s: %s" % (o.verb, o.run, type(e).__name__, e))
                raise
            _receipt(line)
            return code
        if o.verb == "reap":
            return reap(o.unit)
        if o.verb == "init":
            p = init(db_path())     # a test process gets its own store here too, never the live one
            c = read(p)
            lines = ["store %s initialised (rev %d)" % (p, rev(c))]
            c.close()
        elif o.verb == "doctor":
            code, lines = doctor()
        elif o.verb in ("on", "off"):
            lines = cmd_switch(o, o.verb == "off")
        elif o.verb == "stop":
            code, lines = cmd_stop(o)
        elif o.verb == "show":
            lines = show(o.mod, as_json=as_json, all_stops=o.all_stops)
        elif o.verb == "why":
            lines = [why(o.mod)]
        elif o.verb == "log":
            lines = log(o.n)
        elif o.verb == "undo":
            r = undo(o.act, o.why, owner_said=o.owner_said, per_ruling=o.per_ruling, by_card=o.by_card)
            code, lines = OK if r["ok"] else REFUSED, [r["line"]]
        elif o.verb == "void":
            lines = cmd_void(o)
        elif o.verb == "model":
            lines = cmd_model(o)
        elif o.verb == "permit":
            lines = [permit_sync()]
        elif o.verb == "export":
            lines = ["%d act(s) exported to %s" % (export_acts(o.to), o.to)]
    except Refused as e:
        print("pipe: REFUSED: %s" % e)
        return REFUSED
    except Unreadable as e:
        print("CONTROL UNREADABLE: %s (nothing launches until it is repaired: pipe doctor)" % e)
        return UNREADABLE
    except Exception as e:      # noqa: BLE001  a failure is named, never a calm empty answer
        print("pipe: FAILED: %s: %s" % (type(e).__name__, e))
        return FAILED
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.modules.setdefault("control", sys.modules[__name__])
    sys.exit(main())
