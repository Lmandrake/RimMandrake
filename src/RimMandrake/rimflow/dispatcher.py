#!/usr/bin/env python3
"""dispatcher.py — RimFlow v3.0, the Dispatcher: a PROGRAM, not an AI (design/RimMandrake/dispatcher_design_2026-10-26.md
§2, §3, §6 item 1; item RIMFLOW_V3_BUILD_DISPATCHER_FIRST). It decides nothing: it follows its schedule file.

Every tick (the metronome's dispatch phase) it, for each seat in the schedule:
  1. OBSERVES the seat's window: `claude agents --json` (status idle/busy, session id). If that command fails the
     whole tick is UNMEASURED and nothing is done (never act on a blind instrument).
  2. WAKES a stalled window — idle for `stall_after_s`, and its queue has work (`rimflow next --peek` in the seat's
     clone) — by RINGING its doorbell (doorbell.py, an asyncRewake Stop hook): it writes inbox/<SEAT>.json with the
     hand-off message. The message tells the window to run `rimflow next`, which takes the item under a LEASE (the
     2026-10 lease redesign, lease.py: "doing" is a 45 min lease the window renews, never a sticky claim).
  3. VERIFIES: the doorbell moves the inbox file to consumed/ (delivered), then the seat's own ledger shard gains a
     lease take / claim / start after the ring (the hand-off happened). Not consumed in `verify_s` -> withdrawn and
     retried, up to `max_retries`, then an ALARM and a cooldown. Consumed but no hand-off in `handoff_s` -> recorded
     as WOKE_NO_HANDOFF (partial) and rung again on the bounded `no_handoff.rering_s` backoff; `escalate_after` of them
     in a row (each ring was sent because the queue had work) raise an idle_full_queue alarm and a line in the
     Conductor's log (FOUNDRY_IDLE_REWIRE_PARKS_ON_LANE_WAITS). A ring the seat ANSWERED in its ledger without taking
     new work (a note, a block, an implemented...) is WOKE_ANSWERED instead: same backoff, but its escalation is
     seat_declined, which sends the Conductor to the queue, not the window (FOUNDRY_RINGS_FIX_ANSWERED_READS_NO_HANDOFF).
  4. RECOVERS a dead window — its session (found by its `--name`, never by cwd) gone from `claude agents` for
     `dead_after_s` — by resuming that session in the background in the seat's clone with the seat launcher's own
     line (`recover_argv`, default `claude_bounded.sh --bg --resume <session> --dangerously-skip-permissions --name …
     --model … --remote-control …`), then checks that SAME session reappears.
  5. RECORDS: every action to state/journal.jsonl; verified hand-offs, give-ups and recoveries as `rimflow note`s by
     seat DISPATCHER (note-only, model.DISPATCHER_VERBS), committed and pushed with the RUNNER's publisher
     (ledger_publish.publish, given the DISPATCHER shard).

It never calls the bridge, `./game` or a deploy itself. The owner's presence at the machine is NOT an input
(owner 2026-10-30: "I really, really need you to strip "when I come back to the machine" as an event for anything
changing. It's causing so many problems and I don't need it."): no idle probe, no hold, no "owner present" line; a
ticket that needs the game is rung like any other, and the bridge lock (`rimflow bridge take`) decides who drives.

Caps/budgets (schedule "caps"): wakes per seat per hour and per day, wakes per day overall, a cooldown after a
give-up, raises of a dead window on raise_ladder.py's ladder (life note, 2/8 min backoff, stop at life 4 in 24 h or 7
deaths in 7 days, login/quota gated per model; it replaced the flat recovers_per_seat_day cap), and a PAUSE file
(state/PAUSE) that stops everything. §3's roles are listed in the
schedule; role_launch.py starts an enabled role that has its launch keys on its clock slots (daily or
weekday-qualified, "Wed 09:00"), each as its own transient systemd unit, so the run outlives this oneshot
tick, gated by its off switch, the ops_watch reading and its token caps; an enabled role without
launch keys is an alarm.

ACCOUNT FIRST (account_pick.py; item DISPATCHER_BUILD_PICK_ACCOUNT_FIRST): before it releases work that spends a
Claude session — a role launch, a ring, a recover — the tick picks the account by the schedule's `account_pick` rule
from the ops_watch reading, once per tick and only when something is about to be released. KEEP releases the work
(the launch's ledger note names the account); SWITCH holds the kinds listed under `hold` and alarms with the account
to switch to (recommend only: a switch is `./acct switch`); UNMEASURED keeps the current account
and alarms; HOLD (the machine is on a lent account under its limit and nothing else is fit) holds the `hold` kinds and
alarms once per hold, again every HOLD_ALARM_EVERY_S. The pick reads ops_watch with the schedule's `ops_stale_s`.
Each change of the pick is a ledger note on `ledger_item` (default the alarm item).

Ledger notes and their publish run under the ledger writers' ingest.lock (the RUNNER ingest commits/pulls/pushes in the same
dispatch clone). A side effect that raises never skips the state save (the caps live there); an unreadable state
file stops the tick instead of resetting the caps.

Dry-run is the DEFAULT. Without --apply it rings nobody, recovers nothing, writes no ledger, and keeps its own
bookkeeping under state/dry/ only, so a dry week shows what it would have done.

Reused, not copied: ledger_publish.publish (commit +
pull --rebase + ledger lint + push of one shard), lease.py's leases via `rimflow next`.

    dispatcher.py tick [--apply] [--schedule PATH] [--json]
    dispatcher.py status [--schedule PATH]
Names no host or account.
"""
import effort as EF  # the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import argparse
import contextlib
import datetime
import fcntl
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
if os.path.dirname(HERE) not in sys.path:
    sys.path.append(os.path.dirname(HERE))          # src/RimMandrake, for contracts (stdlib-only modules)
from contracts import blind_core as BC, compat as CC, jsonl as CJ  # noqa: E402
import session_match as SM  # noqa: E402
import doorbell  # noqa: E402
import driver_lock  # noqa: E402  (this machine's boot id)
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402  the one append that loses no record on a Windows drive
import role_launch as RL  # noqa: E402
import act_record as AR  # noqa: E402  (the record a role run owes, read at its end)
import role_clones  # noqa: E402
import seat_restart as SR  # noqa: E402
import login_watch as LW  # noqa: E402
import raise_ladder as RLD  # noqa: E402
import signal_watch as SW  # noqa: E402
import incident as IN  # noqa: E402
import account_pick as AP  # noqa: E402
import helper_budget as HB  # noqa: E402

DEFAULT_SCHEDULE = os.path.join(HERE, "dispatcher_schedule.json")
_DEFAULT_SCHEDULE_REAL = os.path.realpath(DEFAULT_SCHEDULE)
_SCHED_SOURCE = "src/RimMandrake/rimflow/dispatcher_schedule.json"
SHARD_REL = os.path.join("infrastructure", "state", "ledger", "events", "DISPATCHER.jsonl")
OPEN_STATES = ("proposed", "ready", "doing", "built", "validated")   # model.OPEN_STATES (selftest pins them equal)
HANDOFF = ("claim", "start")            # plus a lease event with action take

# The keys dispatcher_schedule.json must carry (SCHEDULE_HARDEN_FAIL_CLOSED_NO_DEFAULTS): load_schedule refuses one that
# is missing, never fills a number in. The values live in the JSON only.
REQUIRED_KEYS = ("tick_s", "stall_after_s", "verify_s", "handoff_s", "max_retries", "cooldown_s", "dead_after_s",
                 "recover_verify_s", "ledger_notes", "publish", "tick_budget_s", "caps")
REQUIRED_CAPS = ("wakes_per_seat_hour", "wakes_per_seat_day", "wakes_per_day")
# tick_budget_s: rm-dispatcher.service is a oneshot with TimeoutStartSec=600; past this budget a tick writes no more
# ledger notes and kills its publish, so systemd never SIGTERMs it mid-tick (review round R, A).
# Inside a metronome beat (its dispatch phase, OPS_METRONOME_MIGRATE_CLOCKS_FENCED) the tick is killed at
# METRONOME_DEADLINE, far inside tick_budget_s (live ticks measured p95 21 s, max 97 s against the phase's 20 s): it
# starts no act once BEAT_ACT_RESERVE_S remain (the acts not started are given back, as a killed tick's are, and the
# next beat decides them again) and kills its notes and publish BEAT_END_RESERVE_S before the kill, for the state save.
OLD_TIMER = "rm-dispatcher.timer"        # the clock the metronome's dispatch phase replaces (metronome_phases.json owns)
PHASE = "dispatch"
EXIT_FENCED = 3
BEAT_ACT_RESERVE_S = 6.0
BEAT_END_RESERVE_S = 2.0
# Only acts whose give-back is exact are deferred (unreleased/RL.unlaunch); every other kind (alarms whose carry decide()
# already popped, incidents, seat restarts) still runs, as before, with its notes bounded by the deadline (review gen29 #1)
BEAT_DEFERRABLE = ("ring", "recover", "withdraw", "login_switch", "login_rescue", "login_poke", "role_launch")
BEAT_STARVED_AFTER = 5        # beats in a row that deferred: an alarm, and the dead-man's last_ok_tick stops (review #2)
# Every step of a beat's tick has a hard end (RIMMANDRAKE_FIT_DISPATCH_TICK_IN_ITS_BEAT: 25 of 639 beats killed at 20 s,
# most before any act was journalled): observing and deciding end at the act reserve (no act could start after it),
# execute and the helper budget BEAT_HARD_RESERVE_S before the kill, so the state save and the exit fit. A step past
# its end is cut by SIGALRM (StepCut), given back as a killed tick gives back, and journalled `step_cut` by name.
BEAT_HARD_RESERVE_S = 1.5
BEAT_BUDGET_MIN_S = 1.0       # the helper budget (~0.25 s measured) starts only with this much left before its end
# notes and publish end this much earlier still, so a publish killed at its deadline (11 s, every beat from
# 2026-11-14 15:14Z) leaves the helper budget its slot: 4 beats in a row were cut there before this reserve
BEAT_BUDGET_RESERVE_S = 1.5
# A ledger note is a `rimflow note` child (replay + queue render: 6.0 s and 9.2 s measured 2026-11-16) and the publish a
# git commit, rebase and push. In a beat a note starts only when its measured cost (st["beat_costs"], a running mean of
# the beat's own readings; unmeasured counts 0, so the first note runs and is measured) fits before the notes' deadline,
# and its child is killed at that deadline; after a publish the beat starved (skipped or killed), notes also leave the
# publish its measured cost, so it runs (RIMMANDRAKE_FIT_DISPATCH_TICK_IN_ITS_BEAT: 90 step_cut and 60 of ~170
# publishes skipped or killed in 24 h, 2026-11-16)
COST_WEIGHT = 0.3             # the weight of a new reading in the running mean
STEPS_FILE = "tick_steps.jsonl"   # one line per beat's tick: seconds per step, for measuring which step is slow
STEPS_MAX_BYTES = 2 * 1024 * 1024


class Fenced(Exception):
    """The metronome generation this tick acts for is no longer the live one: it starts nothing more."""


class StepCut(BaseException):
    """A tick step ran past its end inside the beat. BaseException: the steps' `except Exception` must not swallow it."""

    def __init__(self, step):
        BaseException.__init__(self, step)
        self.step = step


@contextlib.contextmanager
def step_limit(step, until):
    """Bound one tick step at `until` (epoch): SIGALRM raises StepCut(step) in it. None = unbounded (outside a beat);
    an end already passed cuts the step before it starts."""
    if until is None:
        yield
        return
    left = until - time.time()
    if left <= 0:
        raise StepCut(step)

    def cut(signum, frame):
        raise StepCut(step)
    prev = signal.signal(signal.SIGALRM, cut)
    signal.setitimer(signal.ITIMER_REAL, left)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, prev)


def cut_where(e, keep=5):
    """The innermost frames of our own code a StepCut was raised in ("module.function > ..."), so a cut says which part
    of the step was slow; frames of the standard library and of step_limit itself are left out."""
    import traceback
    try:
        fr = [f for f in traceback.extract_tb(e.__traceback__) if f.filename.startswith(SRC_ROOT)
              and f.name not in ("cut", "step_limit")]
    except Exception:  # noqa: BLE001 - a measurement must never fail the tick
        return None
    return " > ".join("%s.%s" % (os.path.splitext(os.path.basename(f.filename))[0], f.name) for f in fr[-keep:]) or None


SRC_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def record_steps(root, rec):
    """Append one tick's step timings to STEPS_FILE (rolled to .1 past STEPS_MAX_BYTES). Never raises."""
    p = os.path.join(root, STEPS_FILE)
    try:
        if os.path.exists(p) and os.path.getsize(p) > STEPS_MAX_BYTES:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:  # noqa: BLE001 - a measurement must never fail the tick
        pass


def beat_deadline():
    """The metronome's kill time for this tick (METRONOME_DEADLINE, epoch), or None outside a beat."""
    try:
        t = float(os.environ.get("METRONOME_DEADLINE") or "nan")
    except ValueError:
        return None
    return t if t == t and t not in (float("inf"), float("-inf")) else None


# Raises of a dead window are bounded by raise_ladder.py (OPS_RAISE_REWIRE_WITH_DEATH_LADDER), not a per-day cap.
RAISE_OBS_NONE = {"ending": lambda seat, sess, cfg: ("window_gone", "unknown"), "progress": lambda seat, cfg: None,
                  "mem": lambda: (None, "no memory reading"), "model_ok": None, "resets": lambda: {},
                  "old_alive": lambda pid: False}
# The seat windows' own launch line (src/RimMandrake/Utils/install_wt_seat_profiles.py LAUNCH: `claude_bounded.sh
# --dangerously-skip-permissions --name '<label>' --model <m> --remote-control '<label>'`, AGENT_SEAT exported, cwd =
# the clone), plus `--bg --resume <id>`. Through claude_bounded.sh, never bare claude: the wrapper puts the session in
# its own memory-capped systemd scope (the 2026-08-14 whole-VM OOM) and so OUT of this oneshot unit's cgroup, which
# systemd kills when the tick exits.
# {effort} is the one table's level for {model} (rimflow/effort.py: a named window its own level, else a Fable window low, an Opus or Sonnet window high),
# filled in by recover().
DEFAULT_RECOVER = ["{clone}/src/RimMandrake/Utils/claude_bounded.sh", "--bg", "--resume", "{session_id}",
                   "--dangerously-skip-permissions", "--name", "{name}", "--model", "{model}",
                   "--effort", "{effort}", "--remote-control", "{name}", "{message}"]


# ---------------------------------------------------------------- schedule and state

class ScheduleInvalid(Exception):
    pass


def dump(obj, path):
    """Write JSON atomically and synced before the rename (a machine crash seconds after an unsynced write left a
    state file unreadable, 2026-12-25). The temp name is per thread: two writers sharing one lose it to each other."""
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=str)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def load_schedule(path=None):
    raw_path = path or DEFAULT_SCHEDULE
    p = settings_path(raw_path)
    with open(p, encoding="utf-8") as f:
        sch = json.load(f)
    if not isinstance(sch, dict):
        raise ScheduleInvalid("%s is not a JSON object" % p)
    if path is None or os.path.realpath(str(raw_path)) == _DEFAULT_SCHEDULE_REAL:
        import control_settings as CS
        sch = CS.overlay_step("role-schedule", sch, source=_SCHED_SOURCE)
        # each role's caps, run lengths, run times and alarm-run limits (step role-caps): the role rows stay in git
        sch = CS.overlay_step("role-caps", sch, source=_SCHED_SOURCE)
        names = [name for name in CS.DECLARATIONS if name.startswith("role_schedule.seat_restart.bench.backstop_quiet_")]
        for name, value in CS.read_snapshot(names).items():
            sch["seat_restart"]["seats"]["BENCH"][name.rsplit(".", 1)[1]] = value
        sch = CS.overlay_step("seat-window-models", sch, source=_SCHED_SOURCE)
        import role_models as RM
        sch = RM.overlay_schedule(sch)     # each scheduled role's model and effort (./pipe model <role>)
    missing = [k for k in REQUIRED_KEYS if k not in sch]
    caps = sch.get("caps")
    if isinstance(caps, dict):
        missing += ["caps.%s" % k for k in REQUIRED_CAPS if k not in caps]
    elif "caps" in sch:
        missing.append("caps (not an object)")
    if missing:
        raise ScheduleInvalid("%s is missing required key(s): %s" % (p, ", ".join(missing)))
    return sch


def state_root(apply):
    root = doorbell.state_dir()
    return root if apply else os.path.join(root, "dry")


class StateUnreadable(Exception):
    pass


def load_state(root):
    p = os.path.join(root, "state.json")
    st = doorbell._read_json(p)
    if st is None:
        if os.path.exists(p):
            # Fail closed: a torn/unreadable state would silently reset every cap and pending ring.
            raise StateUnreadable("%s exists but is unreadable" % p)
        # Missing state with live runs on the registry is not a fresh start: deleting state.json must not reset
        # run tracking and caps while a role still runs (review r3 #2) -> supervise the registry, decide nothing.
        n = _registry_live(root)
        if n:
            raise StateUnreadable("%s is missing but the run registry has %d live run(s)" % (p, n))
        st = {}
    st.setdefault("seats", {})
    st.setdefault("wakes", [])          # [{seat, at}] for the caps
    st.setdefault("recovers", [])
    st.setdefault("alarms", {})         # kind -> last epoch (rate limit)
    return st


def journal(root, rec):
    os.makedirs(root, exist_ok=True)
    shared_append.append(os.path.join(root, "journal.jsonl"), json.dumps(rec, sort_keys=True) + "\n")


# ---------------------------------------------------------------- observation (tests replace these)

def claude_exe():
    return os.environ.get("RM_DISPATCHER_CLAUDE") or shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")


def sessions_ok(data):
    """A `claude agents --json` reading: a list whose every entry is an object (review dispatcher-full #5)."""
    return CC.sessions_ok(data)


# budget: danger=a hung `claude agents` holds the Dispatcher's tick; never reached in the 14 days to 2026-11-24; no record of
# budget: its run
def observe_agents(timeout=60):
    """-> {"state": MEASURED, "sessions": [...]} or {"state": UNMEASURED, "why": ...}."""
    try:
        r = subprocess.run([claude_exe(), "agents", "--json"], capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            return {"state": "UNMEASURED", "why": "claude agents exit %d: %s" % (r.returncode, r.stderr.strip())}
        data = json.loads(r.stdout)
        if not sessions_ok(data):
            return {"state": "UNMEASURED", "why": "claude agents --json is not a list of session objects"}
        return {"state": "MEASURED", "sessions": data}
    except Exception as e:  # noqa: BLE001 - every failure is UNMEASURED
        return {"state": "UNMEASURED", "why": "%s: %s" % (type(e).__name__, str(e))}


def peek_ticket(clone, seat, timeout=300):  # budget: class=rimflow
    """-> {"id", "needs"} of the seat's next item per `rimflow next --peek` in its clone, {} when its queue is empty,
    None when unreadable."""
    cli = os.path.join(clone, "src", "RimMandrake", "rimflow", "cli.py")
    try:
        r = subprocess.run([sys.executable, cli, "next", "--seat", seat, "--peek"],
                           cwd=clone, capture_output=True,
                           text=True, timeout=timeout, env=dict(os.environ, RIMFLOW_SEAT=seat),
                           stdin=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        return None
    if r.returncode:
        return None
    return parse_peek(r.stdout)


def parse_peek(out):
    """The first item line of `rimflow next --peek`: `<ID>   <state>  row …  needs <x>  target …`. Pure (tested).
    A `ROUTE rm-testpilot <ID>: <why>` line for that item adds "pilot": <why> (testpilot_route, the Test Pilot rule)."""
    lines = (out or "").splitlines()
    for line in lines:
        parts = line.split()
        if len(parts) >= 2 and parts[0].isupper() and "_" in parts[0] and not parts[0].endswith(":") \
                and parts[1] in OPEN_STATES:
            needs = None
            if "needs" in parts:
                i = parts.index("needs")
                needs = parts[i + 1] if i + 1 < len(parts) else None
            ticket = {"id": parts[0], "needs": needs if needs not in ("-", None) else None}
            mark = "ROUTE rm-testpilot %s: " % parts[0]
            for route in lines:
                if route.startswith(mark):
                    ticket["pilot"] = route[len(mark):].strip()
            return ticket
    return {}


def seat_events_since(clone, seat, since_iso, on_skip=None):
    """Events the seat wrote to its own shard (on disk in its clone, before any push) strictly after since_iso."""
    p = os.path.join(clone, "infrastructure", "state", "ledger", "events", "%s.jsonl" % seat)
    out = []
    try:
        # contracts.jsonl: a line that is not a JSON object, has a non-string ts, or holds bytes that are not UTF-8 is
        # skipped; before contracts each of those three crashed the whole tick (AttributeError/TypeError/UnicodeError).
        # Bytes, split the way text mode splits (universal newlines), each line decoded strictly: a damaged line is
        # skipped whole -- decoding with replacement instead ACCEPTED an event whose id or seat held U+FFFD (contracts
        # commissioning 2026-10-28, 918 of 100000).
        with open(p, "rb") as f:
            data = f.read()
        for raw in data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n"):
            try:
                line = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            r = CJ.decode(line)
            if not r.ok:
                continue
            if not CC.ledger_event_usable(r.value):
                if on_skip is not None and isinstance(r.value, dict):   # an object with a bad ts: say so, never count it
                    on_skip({"seat": seat, "id": r.value.get("id"), "ts": repr(r.value.get("ts"))[:80]})
                continue
            ev = r.value
            # BENCH's shard holds lines written as CONDUCTOR (SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP); no process has
            # written the retired tick's seat name since 2026-11-13, and this reads a recent window only
            if (ev.get("seat") == seat or (seat == "BENCH" and ev.get("seat") == "CONDUCTOR")) \
                    and CC.ledger_ts(ev) > since_iso:
                out.append(ev)
    except FileNotFoundError:   # any other read error raises into the seat's guard: an unreadable shard is not a silent seat
        pass
    return out


def event_digest(ev):
    """Identity for a ring's ledger cursor, independent of shard order and JSON key order."""
    return hashlib.sha256(json.dumps(ev, sort_keys=True).encode()).hexdigest()


def consumed_ring(root, seat, ring_id):
    for p in glob.glob(os.path.join(root, "consumed", "%s-*.json" % seat)):
        rec = doorbell._read_json(p) or {}
        if rec.get("ring_id") == ring_id:
            return rec
    return None


def pid_alive(pid):
    return bool(pid) and doorbell._alive(int(pid))


# ---------------------------------------------------------------- the core

def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def find_session(sessions, cfg):
    """The seat's window BY NAME only. Every seat is launched with `--name 'AGENT <SEAT>'`
    (install_wt_seat_profiles.py: the name is what makes a seat addressable). No cwd fallback: an owner window, a
    remote-control session or HESTIA/EMERGENCY can sit in a seat's clone, and adopting one would remember ITS session
    id for a `--dangerously-skip-permissions` resume."""
    names = SM.names_of(cfg)            # session_name + session_aliases (BENCH: CONDUCTOR, then AGENT BENCH)
    for s in sessions:
        if names and SM.name_matches(s.get("name"), names):
            return s
    return None


def handoff_seen(events):
    for ev in events:
        if ev.get("event") in HANDOFF or (ev.get("event") == "lease" and ev.get("action") == "take"):
            return ev
    return None


# FOUNDRY_RINGS_FIX_ANSWERED_READS_NO_HANDOFF: of FOUNDRY's 24 woke_no_handoff (2026-10-28..31), 23 were answered in
# seconds and 21 wrote ledger events (lane results read, a held item finished, a decline under the trial-prep order, as
# the ring's own text asks); only the 10-30 06:02 "Login expired" ring was a dead window. A lease renew is not an answer
# and neither is a bare `seat`/`bridge` event. A ring answered by nothing but talk stays silent, so a seat that says
# "nothing for me to do until they finish" without a note is still idle_full_queue.
ANSWERED = ("note", "block", "unblock", "raise", "implemented", "verify", "reconcile", "close", "file")


def answer_seen(events):
    """The seat's latest ledger event that answers a ring without a hand-off, or None."""
    found = [ev for ev in events if ev.get("event") in ANSWERED]
    return found[-1] if found else None


NH_DEFAULTS = {"rering_s": [300, 900, 1800], "escalate_after": 3, "escalate_item": None,
               "conductor_log": "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"}


def conductor_log_path(sch):
    """-> the Conductor log's path (no_handoff.conductor_log), or None when the block does not validate: a reader of the
    path (act_record) then reads UNREAD, and no run record or tick breaks on it."""
    try:
        return no_handoff_rule(sch).get("conductor_log")
    except (ValueError, TypeError, AttributeError):
        return None


def no_handoff_rule(sch):
    """The schedule's `no_handoff` block over NH_DEFAULTS, validated (FOUNDRY_IDLE_REWIRE_PARKS_ON_LANE_WAITS).
    rering_s: the wait before the next ring after the 1st, 2nd, ... consecutive woke_no_handoff; the last entry
    bounds it. escalate_after: that many consecutive ones raise an idle_full_queue alarm (0 = never). A malformed
    block raises: one_seat turns that into a decide alarm for the seat instead of guessing a number."""
    rule = dict(NH_DEFAULTS)
    rule.update({k: v for k, v in (sch.get("no_handoff") or {}).items() if not k.startswith("_")})
    steps = rule["rering_s"]
    if not isinstance(steps, list) or not steps or not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in steps):
        raise ValueError("no_handoff.rering_s must be a non-empty list of positive seconds: %r" % (steps,))
    n = rule["escalate_after"]
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("no_handoff.escalate_after must be an integer >= 0: %r" % (n,))
    return rule


def rering_after(rule, streak):
    """Seconds to wait after the streak-th consecutive woke_no_handoff: rering_s[streak-1], capped at the last."""
    steps = rule["rering_s"]
    return int(steps[min(max(int(streak), 1), len(steps)) - 1])


def caps_ok(st, sch, seat, now):
    c = sch["caps"]
    mine = [w for w in st["wakes"] if w["seat"] == seat]
    if sum(1 for w in mine if now - w["at"] < 3600) >= c["wakes_per_seat_hour"]:
        return False, "cap: %d wakes/hour for %s" % (c["wakes_per_seat_hour"], seat)
    if sum(1 for w in mine if now - w["at"] < 86400) >= c["wakes_per_seat_day"]:
        return False, "cap: %d wakes/day for %s" % (c["wakes_per_seat_day"], seat)
    if sum(1 for w in st["wakes"] if now - w["at"] < 86400) >= c["wakes_per_day"]:
        return False, "cap: %d wakes/day overall" % c["wakes_per_day"]
    return True, ""


def message(seat, cfg, ticket, ring_id):
    lines = ["[RimFlow Dispatcher — a program, not a person; ring %s]" % ring_id,
             "Seat %s: you are idle and your queue has work. Run `python3 src/RimMandrake/rimflow/cli.py next "
             "--seat %s`, which gives you the item under a lease, and work it; renew the lease every 10 min "
             "(`rimflow renew`). The peeked next item is %s." % (seat, seat, ticket.get("id")),
             "If you are mid-task, finish it first; if the queue is wrong, say so on the item with `rimflow note`.",
             *(["TEST PILOT, not another code-and-retest cycle: %s on %s. Run `rimflow pilot %s` and spawn the "
                "rm-testpilot agent it prints." % (ticket["pilot"], ticket.get("id"), ticket.get("id"))]
               if ticket.get("pilot") else []),
             # FOUNDRY_IDLE_REWIRE_PARKS_ON_LANE_WAITS: 2026-10-29 FOUNDRY answered rings with "nothing for me to do
             # until they finish" (SteveDesktop lane jobs) while 798 items waited
             "Waiting on a lane job, a test result or a helper is NOT idle: claim the next workable item now and read "
             "those results between items. Never answer this ring without a claim unless `rimflow next` gives you "
             "nothing workable; then say why in a `rimflow note` on %s. An unclaimed ring is rung again within "
             "minutes, and repeated ones are escalated to the Conductor." % ticket.get("id"),
             "Before you end the turn on it, ledger-only work too: commit your shard "
             "infrastructure/state/ledger/events/%s.jsonl by explicit path and run ./publish; events left in your "
             "clone are invisible to every other seat." % seat]
    if cfg.get("extra"):
        lines.append(cfg["extra"])
    return "\n".join(lines)


def incident_step(sch, st, obs, now, act, gate=None):
    """OP3: one pass of the told ledger (incident.py). Before PAUSE returns: an outage does not stop climbing the chain
    because the work is paused. Its Operations rung joins the alarm keys the role launcher reads, so an outage's first
    run is the one alarm run, under that path's gap and daily limits."""
    reader = obs.get("incident")
    if not reader or not (sch.get("incident") or {}).get("enabled"):
        return
    failed = st.pop("incident_failed", None)
    if failed:
        act(do="alarm", kind="incident:write", note=True, conductor_log=True, why=failed,
            raise_first="The incident ledger could not be written.")
    rows = reader["rows"]()
    if rows is None:
        act(do="alarm", kind="incident:ledger", note=True, conductor_log=True, why="told.jsonl does not read: no incident moved",
            raise_first="The incident ledger is torn.")
        return
    cursor = (st.get("incident") or {}).get("cursor", 0)
    handoffs = reader["handoffs"]() if reader.get("handoffs") else None
    res = IN.step(reader["table"](), rows, reader["status"](), now, cursor=cursor if cursor <= len(rows) else 0,
                  events=reader.get("events"), standing=st.get("standing"), handoffs=handoffs)
    hold = None
    # an incident doorbell is a ring: the login and account gates hold it like the Dispatcher's own (review E #3)
    if gate and any(r.get("how") == "doorbell" for r in list(res["rings"]) + list((st.get("incident") or {}).get("held") or [])):
        go, pk = gate("ring")
        hold = None if go else (pk.get("why") or "held by the ring gate")
    act(do="incident", ring_hold=hold, **{k: res[k] for k in ("rows", "rings", "cursor", "snapshot")})
    roles = obs.get("roles")
    if roles and res["keys"]:
        base = roles["ops"]

        def ops():
            s = base()
            if isinstance(s, dict) and isinstance(s.get("alarms"), dict) and "_alarm_state" not in s["alarms"]:
                s = dict(s, alarms=dict(s["alarms"], **{k: {"state": "OPEN", "for": "Operations"} for k in res["keys"]}))
            return s
        roles["ops"] = ops


ALARM_SEVERITY = ("idle", "sane", "distressed", "emergency")     # as ops_watch's ranges classes, least to worst


def alarm_worse(sch, st, a):
    """ALARM_REPEAT_FIX_BREAK_ON_WORSE: why this repeat breaks the alarm_every_s limit, or None. It breaks when the
    action's severity rose, or its impact passed the step the schedule states for its kind (alarm_worse rows, first
    match wins) past what was last told. A kind told before it carried a metric takes today's as its baseline."""
    kind = a["kind"]
    told = (st.get("alarm_told") or {}).get(kind)
    if not isinstance(told, dict):
        if a.get("severity") is not None or a.get("impact") is not None:
            st.setdefault("alarm_told", {})[kind] = {"severity": a.get("severity"), "impact": a.get("impact")}
        return None
    said = []
    sev, was = a.get("severity"), told.get("severity")
    if sev in ALARM_SEVERITY and was in ALARM_SEVERITY and ALARM_SEVERITY.index(sev) > ALARM_SEVERITY.index(was):
        said.append("severity %s -> %s" % (was, sev))
    rows = sch.get("alarm_worse") if isinstance(sch.get("alarm_worse"), list) else []
    step = next((r for r in rows if isinstance(r, dict) and fnmatch.fnmatchcase(kind, str(r.get("match")))), None)
    v, base = a.get("impact"), told.get("impact")
    if step and isinstance(v, (int, float)) and isinstance(base, (int, float)):
        factor, add = step.get("factor"), step.get("add")
        if not (isinstance(factor, (int, float)) and factor > 1) and not (isinstance(add, (int, float)) and add > 0):
            a["worse_bad"] = "alarm_worse row for %s states no step" % step.get("match")     # journalled: off, said aloud
        elif (add and v >= base + add) or (factor and base > 0 and v >= base * factor):
            said.append("impact %.4g -> %.4g, the stated step is %s" % (base, v, "x%g" % factor if factor else "+%g" % add))
    return "; ".join(said) or None


def launch_failed_action(a, out, back, at):
    """Pure. The alarm for a launch that did not start. A role clone holding a stranded commit (role_launch's
    `STRANDED:` refusal) is the role NOT RUNNING until someone lands it: one fixed kind, role:<name>:not_running, told
    to the Conductor with a RAISE FIRST line, rate-limited per kind like every alarm, so a refusal each tick is one alarm,
    not one per launch (RIMMANDRAKE_LAND_STRANDED_ROLE_COMMIT_OPERATIONS_DEAD_FOUR_HOURS: 3 silent refusals in 4 h)."""
    tail = "its slot/event stays due and is retried" if back else "the run stays tracked in case it started"
    if str(out).startswith(role_clones.STRANDED):
        return dict(do="alarm", kind="role:%s:not_running" % a["role"], at=at, note=True, conductor_log=True,
                    ticket=a.get("ticket"), role=a["role"],
                    raise_first="%s is NOT RUNNING: its role clone holds an unpublished commit; the alarm names the "
                                "one line that lands it." % a["role"],
                    why="role %s launch REFUSED (unit %s): %s; %s" % (a["role"], a["unit"], out, tail))
    return dict(do="alarm", kind="role:%s:launch_failed" % a["role"], at=at, note=True,
                ticket=a.get("ticket"), role=a["role"],
                why="role %s launch FAILED (unit %s): %s; %s" % (a["role"], a["unit"], out, tail))


def signal_alarm(sch, st, kind, why, now):
    """An alarm that fired joins the incident ledger. One that cannot still went its own roads; the next tick says so."""
    try:
        IN.signal(sch, kind, why, now)
    except Exception as e:  # noqa: BLE001
        st["incident_failed"] = "signal of %s lost: %s: %s" % (kind, type(e).__name__, str(e))


def incident_run(sch, st, role, mode, why, now, ids=None, model=None, revisit=False, escalation_of=None):
    """One run the chain asks for, inside the shared per-hour budget. -> what happened. `ids`: the incidents this run
    answers; an Operations run for them covers the next scheduled slot when it is due soon (role_launch.covered_slot,
    cover_window_s), so the daily cap is asked for one run, not two, and a refusal on it is read back by denied_runs.
    `model`: the model this run must launch on whatever the role's model_by_mode says (the daily deep read: opus).
    `revisit`: every incident it answers is a revisit, so it launches on model_by_mode["revisit"] (role_launch.job_model;
    owner's card 2026-11-19, "Sonnet for follow-ups only"). `escalation_of`: the Sonnet run this run continues
    (escalation_pass); the launched unit carries it as RM_ROLE_CONTINUATION, so its own escalation asks nothing."""
    if model is not None and model not in RL.MODELS_OK:
        raise ValueError("incident_run model %r: one of %s" % (model, ", ".join(RL.MODELS_OK)))
    ist = st.setdefault("incident", {})
    runs = [t for t in ist.get("runs") or [] if now - t < 3600]
    limit = IN.load_table()["policy"]["runs_per_hour"]
    rs = st.setdefault("roles", {}).setdefault(role, {})
    if rs.get("run_now"):
        return "a run of %s is already asked for" % role
    if len(runs) >= limit:
        return "held: %d runs this hour, the budget" % len(runs)
    rs["run_now"] = RL.run_now_request(sch, {"role": role, "by": "DISPATCHER", "why": why, "mode": mode}, now)
    if role == "Operations":
        rs["run_now"]["covers_slot"] = True
        rs["run_now"]["ids"] = list(ids or [])
    if model:
        rs["run_now"]["model"] = model
    if revisit:
        rs["run_now"]["revisit"] = True
    if escalation_of:
        rs["run_now"]["escalation_of"] = escalation_of
    ist["runs"] = runs + [now]
    return "%s run asked for" % role


def _refused_last(st, role, seen_key):
    """-> the role's last run_now if the Dispatcher asked it and the launcher REFUSED it and no tick has read it, else
    None. An expired ask is not a refusal: the ladder's own clock moves it."""
    ist = st.setdefault("incident", {})
    last = ((st.get("roles") or {}).get(role) or {}).get("run_now_last") or {}
    if (last.get("by") != "DISPATCHER" or not str(last.get("outcome", "")).startswith("refused")
            or last.get("outcome") == "refused: expired" or ist.get(seen_key) == last.get("decided")):
        return None
    ist[seen_key] = last.get("decided")
    return last


def conductor_problem(sch):
    """-> why no Conductor run can be asked (the role is gone or off in the schedule), or None."""
    cfg = next((r for r in (sch or {}).get("roles") or [] if isinstance(r, dict) and r.get("name") == "Conductor"), None)
    if cfg is None:
        return "no Conductor role in the schedule"
    if not cfg.get("enabled", True):
        return "the Conductor role is off in the schedule"
    return None


def _to_owner(incs, ids, now, plan):
    moved = []
    for iid in ids or []:
        inc = incs.get(iid)
        if inc and inc.get("state") == "open" and inc.get("rung", 0) < IN.OWNER_RUNG:
            f = dict(rung=IN.OWNER_RUNG, rung_t=now, acked_t=None, ack_by=None, recover_by=None, recover_by_t=None, plan=plan)
            IN.append([dict(f, ev="escalated", id=iid, at=iso(now), t=now, was_acked=False, ack_due=None, ack_due_t=None)])
            moved.append(iid)
    return moved


def conductor_hand(sch, st, ids, text, now):
    """Ask the Conductor ONE quick run for incidents a refused Operations run named. -> what happened. Its run_now
    carries the ids, so its own refusal is read back by denied_runs and goes on to him. A pending Conductor run takes
    the ids into its ask; one held by the hour budget waits in held and is asked next tick, never dropped."""
    rs = st.setdefault("roles", {}).setdefault("Conductor", {})
    if rs.get("run_now"):
        req = rs["run_now"]
        req["ids"] = sorted(set(req.get("ids") or []) | set(ids))
        req["why"] = (req.get("why", "") + " | " + text)
        return "the pending Conductor run takes %s" % ", ".join(ids)
    res = incident_run(sch, st, "Conductor", "quick", text, now)
    if res.startswith("held"):
        st["incident"].setdefault("held", []).append({"how": "denied_hand", "id": ids[0], "ids": list(ids), "text": text})
    elif rs.get("run_now"):
        rs["run_now"]["ids"] = list(ids)
    return res


def denied_runs(sch, st, root, now, do_conductor):
    """A run the incidents asked of Operations that the launcher REFUSED is not a silent end, and it is not his phone
    either: the Conductor gets it first, as a quick run naming the incidents (their rung and ladder clock stand). They
    go on to the owner rung now only when the Conductor is dead (its role off) or its handed run is refused too
    (OPS_REFUSAL_REWIRE_TO_CONDUCTOR, operations_metronome_strategy_2026-11-02.md section 5: a cap-refused run moved
    plan-20261101164253, a mechanical plan-list cause, straight to his phone)."""
    ist = st.setdefault("incident", {})
    was = {k: ist[k] for k in ("denied_seen", "denied_seen_conductor") if k in ist}
    ops = _refused_last(st, "Operations", "denied_seen")
    cond = _refused_last(st, "Conductor", "denied_seen_conductor")
    if not (ops or (cond and cond.get("ids"))):
        return None

    def give_back():
        for k in ("denied_seen", "denied_seen_conductor"):
            ist.pop(k, None)
        ist.update(was)
    try:
        rows = IN.read_rows()
        if rows is None:
            # unread is not handled: give the seen marks back so the next tick reads the refusal again (review E #2)
            give_back()
            return "denied run not read: told.jsonl torn"
        return _denied_hand(sch, st, ops, cond, IN.fold(rows)[0], now, do_conductor)
    except BaseException:     # a beat's StepCut too: the tick saves state after it
        # a hand-off that raised (the Conductor log unavailable) is not handled either: the next tick reads the same
        # refusal again, never the advanced mark that lost it (DENIED_REFUSAL_LOST_WHEN_LOG_FAILS)
        give_back()
        raise


def _denied_hand(sch, st, ops, cond, incs, now, do_conductor):
    said = []
    if cond and cond.get("ids"):
        moved = _to_owner(incs, cond["ids"], now, "Operations run refused, and the Conductor run %s too; moved to him now"
                          % cond["outcome"])
        do_conductor(sch, {"kind": "incident:denied", "why": "Conductor run for %s %s" % (", ".join(cond["ids"]),
                     cond["outcome"]), "raise_first": "An incident run was denied twice."}, now)
        said.append("Conductor run denied (%s): %s to the owner rung" % (cond["outcome"], ", ".join(moved) or "none open"))
    if ops:
        live = [i for i in ops.get("ids") or [] if (incs.get(i) or {}).get("state") == "open"
                and (incs.get(i) or {}).get("rung", 0) < IN.OWNER_RUNG]
        dead = conductor_problem(sch)
        denied_why = "Operations run for %s %s" % (", ".join(ops.get("ids") or []) or "incidents", ops["outcome"])
        do_conductor(sch, {"kind": "incident:denied", "why": denied_why, "raise_first": "An incident run was denied."}, now)
        clog = (sch.get("no_handoff") or {}).get("conductor_log")
        for iid in live:
            IN.write_launch_refused(iid, ops["outcome"], text=denied_why, now=now, conductor_log=clog)
        if dead:
            moved = _to_owner(incs, live, now, "Operations run %s and %s; moved to him now" % (ops["outcome"], dead))
            said.append("Operations run denied (%s), %s: %s to the owner rung" % (ops["outcome"], dead,
                                                                                 ", ".join(moved) or "none open"))
        elif live:
            text = ("INCIDENTS %s: the Operations run for them was %s, so they come to you first, not to him. Take them "
                    "in order (rimflow incidents): fixed, say so; else rimflow ack <id> --plan \"<next>\"; and if one "
                    "must reach him, rimflow incident-line <id> \"<line>\"." % (", ".join(live), ops["outcome"]))
            IN.append([dict(ev="handed", id=i, at=iso(now), t=now, handed="Operations run %s; handed to the Conductor"
                            % ops["outcome"]) for i in live])
            said.append("Operations run denied (%s): %s to the Conductor first; %s" % (
                ops["outcome"], ", ".join(live), conductor_hand(sch, st, live, text, now)))
        else:
            said.append("Operations run denied (%s): none open" % ops["outcome"])
    return "; ".join(said)


def ledger_structural(r, run=subprocess.run):
    """A tamed incident's structural item (incident.structural_ring), as RUNNER (DISPATCHER only notes; the testq
    ingest publishes the RUNNER shard): spawn it, or note it when the name already stands (a later taming of the same
    cause), then the acks as a note, then raise it so relentless takes it first. -> (ok, output)."""
    cli = os.path.join(HERE, "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="RUNNER", CLAUDE_PROJECT_DIR=REPO,
               RM_FILING_PROGRAM="dispatcher.ledger_structural")    # filing_gate.py: a program files it

    def rf(*args):
        p = run([sys.executable, cli, *args, "--seat", "RUNNER"], cwd=REPO, env=env, capture_output=True, text=True,
                timeout=300, stdin=subprocess.DEVNULL)  # budget: class=rimflow
        return p.returncode == 0, ((p.stdout or "") + (p.stderr or "")).strip()
    ok, out = rf("spawn", "--from", r["from"], "--for", "BENCH", "--needs", "offline", "--kind", "bug", "--name", r["item"],
                 "--title", r["title"], "--why", "incident ladder (deterministic, no AI): %s tamed" % r["id"])
    ok2, out2 = rf("note", r["item"], "--text", r["text"])
    if not (ok or ok2):
        return False, "spawn: %s; note: %s" % (out, out2)
    rf("raise", r["item"], "--reason", "a tamed incident's fix keeps dying: structural work before another read")
    return True, "filed" if ok else "noted (already filed)"


def _incident_rings(a, sch, st, now, do_conductor, do_file, held, said, fresh, bells):
    """incident_execute's pass over this pass's rings and the held ones: doorbells are collected in `bells` (rung after,
    one per seat), fresh runs in `fresh`; the rest act here. Mutates ist["held"], said, fresh, bells."""
    ist = st["incident"]
    for r in held + a["rings"]:
        if r["how"] == "doorbell":
            pending = (st.get("seats", {}).get(r["seat"]) or {}).get("ring")
            if a.get("ring_hold"):
                ist["held"].append(r)           # the login/account gate holds rings: asked again next pass
                said.append("%s: doorbell held: %s" % (r["id"], a["ring_hold"]))
                continue
            if pending and not pending.get("consumed_at"):
                ist["held"].append(r)           # one inbox file per seat: this ring waits, the Dispatcher's stays
                continue
            bells.setdefault(r["seat"], []).append(r)     # rung below: one inbox file per seat, one ring per pass
        elif r["how"] == "quick_run":
            if not r.get("logged"):     # a held run is asked again each pass; its Conductor log line is written once
                do_conductor(sch, {"kind": "incident:" + r["id"], "why": r["text"], "raise_first": "An incident is unacked."}, now)
                r["logged"] = True
            res = incident_run(sch, st, "Conductor", "quick", r["text"], now)
            said.append(res)
            if res.startswith("held"):
                ist["held"].append(r)           # a held run is asked again, never dropped
        elif r["how"] == "denied_hand":
            said.append(conductor_hand(sch, st, r["ids"], r["text"], now))
            continue
        elif r["how"] == "structural":
            if do_file is None:
                said.append("%s: structural %s waits for the ingest lock" % (r["id"], r["item"]))
                continue
            ok, out = do_file(dict(r, **{"from": IN.load_table()["policy"].get("structural_from")}))
            if ok:
                IN.append([{"ev": "structural_filed", "id": r["id"], "at": iso(now), "t": now, "structural_filed": r["item"]}])
            said.append("%s: structural %s %s" % (r["id"], r["item"], out if ok else "FAILED: " + out))
            continue
        elif r["how"] == "fresh_run":
            fresh.append(r)                     # every fresh-run ring of this pass is ONE Operations run
        said.append("%s: %s" % (r["id"], r["how"]))


def incident_execute(a, sch, st, root, now, do_ring, do_conductor, do_file=None):
    """The writes of one incident pass. Rows first: a ring the ledger does not hold would ring again. do_file: the
    structural-item filer, None while the tick holds no ingest.lock (the ring comes back next pass)."""
    ist = st.setdefault("incident", {})
    IN.append(a["rows"]) if a["rows"] else None
    for row in a["rows"] or ():
        if row.get("ev") in ("closed", "acked") and row.get("id"):
            IN.settle_unacked(row["id"], "incident %s" % row["ev"], now=now)
    ist["cursor"] = a["cursor"]     # the rows it read: a signal landing behind ours is still ahead of it
    said = []
    denied = denied_runs(sch, st, root, now, do_conductor)
    if denied:
        said.append(denied)
    held, ist["held"] = ist.get("held") or [], []
    fresh, bells = [], {}
    try:
        _incident_rings(a, sch, st, now, do_conductor, do_file, held, said, fresh, bells)
    except BaseException:
        # the bells collected so far were not rung: held, so the next pass rings them (their rows already landed)
        ist["held"].extend(r for rs in bells.values() for r in rs)
        raise
    for seat, rs in bells.items():
        # every bell of this pass for one seat is ONE ring carrying each text: a second write of the same inbox file
        # destroyed the first; it is addressed to the seat window's session when known, so a `claude -p` child that
        # re-armed the seat's doorbell leaves it (INCIDENT_BELLS_ONE_RING_PER_SEAT_SESSION; one_seat refuses that stranger)
        text = rs[0]["text"] if len(rs) == 1 else "\n\n".join("[%s] %s" % (r["id"], r["text"]) for r in rs)
        rid = "inc-%s-%d" % ("+".join(r["id"] for r in rs), int(now))
        ss = st.get("seats", {}).get(seat) or {}
        sid = ss.get("session_id") if ss.get("session_t") == now else None   # stale (PAUSE skipped the refresh): unaddressed
        do_ring(root, seat, rid, text, sid) if sid else do_ring(root, seat, rid, text)
    if fresh:
        for r in fresh:
            if not r.get("revisit") and not r.get("handoff_written"):
                IN.write_unacked(r, now=now)
                r["handoff_written"] = True
        ids = [r["id"] for r in fresh]
        if len(fresh) == 1:
            text = fresh[0]["text"]
        elif all(r.get("revisit") for r in fresh):
            text = ("INCIDENTS %s at his rung, revisits due together: one run, take them in order (rimflow incidents): fixed, "
                    "say so; else rimflow ack <id> --plan \"<next>\"; and rimflow incident-line <id> \"<line>\" for each. "
                    "First: %s" % (", ".join(ids), fresh[0]["text"]))
        else:
            text = ("INCIDENTS %s all reach him next: one run, take them in order (rimflow incidents); write his line for each "
                    "(rimflow incident-line <id> \"<line>\"). First: %s" % (", ".join(ids), fresh[0]["text"]))
        deep = any(r.get("deep") for r in fresh)
        if deep:        # the daily deep read (incident.step): it stays on Opus (owner's card 2026-11-19)
            text = "DAILY DEEP READ (on Opus) of every open incident at his rung. " + text
        # revisits only: a follow-up, on model_by_mode["revisit"] (Sonnet); one first look in the batch keeps it on Opus
        revisit = not deep and all(r.get("revisit") for r in fresh)
        if revisit:
            text += (" If something here is fishy beyond what you can settle, hand it on: rimflow ops-escalate --what "
                     "\"<what is fishy>\" --incident <id> (one Opus run continues from your notes).")
        res = incident_run(sch, st, "Operations", "run", text, now, ids, model="opus" if deep else None, revisit=revisit)
        said.append(res)
        if res.startswith("held") or "already asked" in res:
            ist["held"].extend(fresh)           # asked again next tick, as one run
    esc = escalation_pass(sch, st, root, now)
    said.append(esc) if esc else None
    IN.write_snapshot(a["snapshot"])
    a["snapshot"] = None
    return "; ".join(said) or "stamped"


OPS_DECISION_ITEM = "RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM"
OPS_DECISION_RX = re.compile(
    r"^\s*OPS\s+DECISION\s*:?\s+(OP-[A-Za-z0-9_-]+)\b(?:\s*\([^)]*\))?\s*(?:[:—–-]+\s*)?(.*)$",
    re.I | re.S,
)
OPS_DECISION_ACT_RX = re.compile(
    r"(?:^|(?:[.;,:\n—–]|--)\s*(?:and\s+|but\s+)?)(?:YES|ACCEPTED|APPROVED|ADOPTED)\b",
    re.I,
)
# budget: danger=an expired historical OPS DECISION from weeks ago would spuriously wake Operations on cold state;
# budget: ends no work: decisions older than 24 h are not woken by the watcher
OPS_DECISION_MAX_AGE_S = 24 * 3600
# budget: danger=re-queueing a cap-refused OPS DECISION every 60 s tick spams run_now_last without lifting the cap;
# budget: ends no work: waits 600 s between retries of a non-expired refusal while keeping the decision queued
OPS_DECISION_RETRY_S = 600


def _iso_epoch(ts):
    try:
        dt = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _ops_decision_files(base):
    """-> ([paths], None) or (None, err). Lists shard_dir directly so EACCES/EIO is surfaced, never swallowed."""
    import model
    files = [base] if os.path.exists(base) else []
    d = model.shard_dir(base)
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".jsonl"))
    except FileNotFoundError:
        names = []
    except OSError as e:
        return None, "%s: %s" % (d, e)
    files.extend(os.path.join(d, n) for n in names)
    return files, None


def _read_ops_decisions(base, now, cursors):
    """Incremental scan of ledger shards for newly appended actionable OPS DECISION notes on OPS_DECISION_ITEM.
    Tracks [inode, byte_offset] per existing file so steady-state ticks read zero bytes and deleted shards are pruned.
    -> ([(ev_t, key, decision_id, text)], new_cursors, None) or (None, None, why) on unreadable dir/file."""
    files, err = _ops_decision_files(base)
    if files is None:
        return None, None, err
    item_b = OPS_DECISION_ITEM.encode("ascii")
    old_cursors = cursors or {}
    new_cursors = {}
    out = []
    for path in files:
        try:
            st_p = os.stat(path)
        except FileNotFoundError:
            continue
        except OSError as e:
            return None, None, "%s: %s" % (path, e)
        prev = old_cursors.get(path)
        if (isinstance(prev, list) and len(prev) == 2
                and prev[0] == st_p.st_ino and prev[1] == st_p.st_size):
            new_cursors[path] = prev
            continue
        try:
            with open(path, "rb") as fh:
                st_f = os.fstat(fh.fileno())
                off = prev[1] if (isinstance(prev, list) and len(prev) == 2
                                  and prev[0] == st_f.st_ino and 0 <= prev[1] <= st_f.st_size) else 0
                if off < st_f.st_size:
                    fh.seek(off)
                    for raw in fh:
                        if not raw.endswith(b"\n"):
                            break
                        off += len(raw)
                        if item_b not in raw or b"ops" not in raw.lower() or b"decision" not in raw.lower():
                            continue
                        try:
                            ev = json.loads(raw.decode("utf-8"))
                        except (UnicodeDecodeError, ValueError):
                            continue
                        if not isinstance(ev, dict) or ev.get("event") != "note" or ev.get("id") != OPS_DECISION_ITEM:
                            continue
                        if str(ev.get("role_unit") or "").startswith("rm-role-operations-"):
                            continue
                        text = str(ev.get("text") or "")
                        m = OPS_DECISION_RX.match(text)
                        if not m:
                            continue
                        did, body = m.group(1).upper(), m.group(2)
                        if not OPS_DECISION_ACT_RX.search(body):
                            continue
                        ev_t = _iso_epoch(ev.get("ts"))
                        if ev_t is None or now - ev_t < -300 or now - ev_t > OPS_DECISION_MAX_AGE_S:
                            continue
                        tsn = ev.get("tsn")
                        key = (str(tsn) if tsn is not None
                               else "%s|%s|%s" % (did, ev.get("ts") or "",
                                                  hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]))
                        out.append((ev_t, key, did, text))
                new_cursors[path] = [st_f.st_ino, off]
        except FileNotFoundError:
            continue
        except OSError as e:
            return None, None, "%s: %s" % (path, e)
    out.sort(key=lambda x: (x[0], x[1]))
    return out, new_cursors, None


def ops_decision_pass(sch, st, now, ledger_path=None):
    """Wake one full Operations run_now for each new actionable OPS DECISION note on OPS_DECISION_ITEM
    (RIMMANDRAKE_WAKE_OPERATIONS_ON_OPS_DECISION_YES_WENT_UNRUN). Runs before decide_roles so Operations launches on
    the same tick, independent of incident.enabled / told.jsonl; reconciles pending before reading shards, marks seen
    only after a launched run finishes (or has no running unit), and retries refused/expired asks without dropping."""
    ops_cfg = next((r for r in (sch or {}).get("roles") or () if isinstance(r, dict) and r.get("name") == "Operations"),
                   None)
    if not ops_cfg or not ops_cfg.get("enabled"):
        return None
    if RL.run_now_cap(ops_cfg, "run") is None:
        return None
    import model
    import test_process
    base = ledger_path or model._events_path()
    real_base = os.path.realpath(base)
    real_live_dir = os.path.realpath(model.REAL_LEDGER)
    if ((test_process.under_test() or os.environ.get(test_process.DOOR_MARK))
            and (real_base == os.path.realpath(model.DEFAULT_EVENTS)
                 or real_base == real_live_dir
                 or real_base.startswith(real_live_dir + os.sep))):
        return None

    prev_od = st.get("ops_decisions") or {}
    prev_cursors = prev_od.get("cursors") or {}
    pending = prev_od.get("pending")
    queue = list(prev_od.get("queue") or [])
    seen = dict(prev_od.get("seen") or {})

    rs = (st.get("roles") or {}).get("Operations") or {}
    pending_changed = False
    if pending:
        pkey, pat = pending.get("key"), pending.get("at")
        cur_req = rs.get("run_now") or {}
        last_req = rs.get("run_now_last") or {}
        if cur_req.get("ops_decision_key") == pkey and cur_req.get("at") == pat:
            pass
        elif last_req.get("ops_decision_key") == pkey and last_req.get("at") == pat:
            outcome = str(last_req.get("outcome") or "")
            unit = last_req.get("unit")
            running_unit = (rs.get("running") or {}).get("unit")
            if outcome == "launched":
                if unit and running_unit == unit:
                    pass  # still running: wait in case launch_back restores run_now
                else:
                    seen[pkey] = pending.get("ev_t", now)
                    queue = [q for q in queue if q.get("key") != pkey]
                    pending = None
                    pending_changed = True
            elif outcome.startswith("refused"):
                retry_at = now if outcome == "refused: expired" else now + OPS_DECISION_RETRY_S
                for q in queue:
                    if q.get("key") == pkey:
                        q["retry_at"] = retry_at
                pending = None
                pending_changed = True
            else:
                for q in queue:
                    if q.get("key") == pkey:
                        q["retry_at"] = now + OPS_DECISION_RETRY_S
                pending = None
                pending_changed = True
        else:
            pending = None
            pending_changed = True

    def persist(cursors_val):
        od = st.setdefault("ops_decisions", {})
        od["cursors"] = cursors_val
        od["queue"] = queue
        od["seen"] = seen
        if pending:
            od["pending"] = pending
        else:
            od.pop("pending", None)

    rows, new_cursors, err = _read_ops_decisions(base, now, prev_cursors)
    if rows is None:
        if pending_changed:
            persist(prev_cursors)
        return "ops decision ledger unreadable: %s" % err
    if not rows and not pending and not queue and not pending_changed and new_cursors == prev_cursors:
        return None

    qkeys = {q.get("key") for q in queue}
    for ev_t, key, did, text in rows:
        if key not in seen and key not in qkeys:
            queue.append({"key": key, "did": did, "ev_t": ev_t, "text": text, "retry_at": 0})
            qkeys.add(key)

    pkey_live = pending.get("key") if pending else None
    queue = [q for q in queue if q.get("key") == pkey_live or now - q.get("ev_t", 0) <= OPS_DECISION_MAX_AGE_S]
    seen = {k: t for k, t in seen.items() if now - t <= 2 * OPS_DECISION_MAX_AGE_S}
    queue.sort(key=lambda q: (q.get("ev_t", 0), q.get("key", "")))

    said, new_req = None, None
    if not pending and queue:
        due = next((q for q in queue if q.get("retry_at", 0) <= now), None)
        if due is not None:
            if rs.get("run_now"):
                said = "ops decision %s waits: a run of Operations is already asked for" % due["did"]
            else:
                summary = " ".join(due["text"].split())[:240]  # cut-ok: summary in run_now why; full note is on rimflow show
                why = ("OPS DECISION %s on %s: carry out the Conductor's decision (%s). Read `rimflow show %s` and "
                       "apply `deciding-and-superseding`." % (due["did"], OPS_DECISION_ITEM, summary, OPS_DECISION_ITEM))
                new_req = RL.run_now_request(sch, {"role": "Operations", "by": "OPS_DECISION", "why": why, "mode": "run"}, now)
                new_req["ops_decision_key"] = due["key"]
                pending = {"key": due["key"], "did": due["did"], "at": now, "ev_t": due["ev_t"]}
                said = "ops decision %s: Operations run asked for" % due["did"]

    # Persist ops_decisions before publishing run_now so a StepCut cannot leave an untracked run_now.
    persist(new_cursors)
    if new_req is not None:
        st.setdefault("roles", {}).setdefault("Operations", {})["run_now"] = new_req
    return said


def escalation_pass(sch, st, root, now, rows=None):
    """The new rows of escalations.jsonl (ops_escalate.record) since the last pass. -> what happened, or None.
    A row from a Sonnet run that is not a continuation asks ONE Opus run continuing from that run's notes
    (ops_escalate.due); every other row asks nothing and is said. A row the per-hour budget or a run already asked
    holds stays unread, so the next pass asks it again. A torn file moves nothing and is said."""
    import ops_escalate as OE
    rows = OE.read_rows() if rows is None else rows
    if rows is None:
        return "escalations.jsonl does not read: no escalation moved"
    ist = st.setdefault("incident", {})
    cur = ist.get("esc_cursor", 0)
    cur = cur if cur <= len(rows) else 0
    done = set(ist.get("esc_done") or [])
    said = []
    for row in rows[cur:]:
        go, why = OE.due(row, done)
        if go:
            notes = os.path.join(root, "roles", row["unit"] + ".json.last.txt")
            res = incident_run(sch, st, "Operations", "run", OE.continuation_text(row, notes), now,
                               [row["incident"]] if row.get("incident") else [], model="opus",
                               escalation_of=row["unit"])
            if res.startswith("held") or "already asked" in res:
                said.append("escalation of %s waits: %s" % (row["unit"], res))
                break                           # read again next pass, in order
            done.add(row["unit"])
            said.append("escalation of %s: %s" % (row["unit"], res))
        else:
            said.append("escalation of %s asks no run: %s" % (row.get("unit"), why))
        cur += 1
    ist["esc_cursor"], ist["esc_done"] = cur, sorted(done)
    return "; ".join(said) or None


def decide(sch, st, obs, now, apply, out=None):
    """-> actions. Mutates st (the seat bookkeeping). Pure except for the lazy calls in obs (peek(seat),
    events(seat, since), consumed(seat, ring_id), armed(seat), alive(pid)) so a selftest can drive every path.
    out: the list to append to (tick passes its own, so a decide killed part-way still leaves the caller every
    action it already recorded in st: night review N3)."""
    actions = out if out is not None else []

    def act(**kw):
        kw.setdefault("at", iso(now))
        actions.append(kw)

    # Runs already launched are supervised FIRST, whatever ends this tick early (PAUSE, a blind `claude agents`, a
    # disabled role): a launched role stays tracked and time-limited no matter what (review round Q 1).
    role_busy = None
    if obs.get("roles"):
        try:
            role_busy = RL.supervise_roles(sch, st, obs["roles"], now, act)
        except Exception as e:  # noqa: BLE001 - supervision guards per role; this is the last net (review V, V3)
            # every role with a run on record counts as busy: nothing is launched over a run nobody could check
            role_busy = {n for n, rs in (st.get("roles") or {}).items() if isinstance(rs, dict) and rs.get("runs")}
            act(do="alarm", kind="role:supervise", note=True, why="supervise_roles raised %s: %s; roles with runs on "
                "record are held as busy this tick" % (type(e).__name__, str(e)))
    gate = login_gate(sch, st, obs, now, act, account_gate(sch, st, obs, now, act))
    carried = st.pop("alarm_carry", None)       # a raised tick could only journal: said here, by the next tick
    if carried:
        act(do="alarm", kind="tick:raised", note=True, conductor_log=True, why=carried,
            raise_first="A Dispatcher tick raised: read the journal.")
    carried = st.pop("alarm_carry_unreserved", None)    # given back already; said here so the next tick's ledger has it
    if carried:
        act(do="alarm", kind="tick:given_back", note=True, conductor_log=True, why=carried,
            raise_first="A launch was decided and never ran; its slot is back.")
    try:
        SW.step(sch, st, obs, now, act, iso, SR._ts)
    except Exception as e:  # noqa: BLE001 - never stops the tick, and alarms
        act(do="alarm", kind="signal:watch", note=True, conductor_log=True,
            why="signal watch raised %s: %s" % (type(e).__name__, str(e)))
    try:
        incident_step(sch, st, obs, now, act, gate)
    except Exception as e:  # noqa: BLE001 - never stops the tick, and alarms
        act(do="alarm", kind="incident:step", note=True, conductor_log=True, raise_first="The incident ledger is not running.",
            why="incident step raised %s: %s" % (type(e).__name__, str(e)))
    if obs.get("paused"):
        act(do="skip", why="PAUSE file present: %s" % obs["paused"])
        for seat, ss in sorted(st["seats"].items()):     # a ring already in an inbox would still wake its window
            if ss.get("ring") and not ss["ring"].get("consumed_at"):
                act(do="withdraw", seat=seat, ring_id=ss["ring"]["ring_id"], pending=ss.pop("ring"))
        return actions
    long_helper_alarms(sch, obs, now, act, st)
    helper_lost_alarms(sch, obs, act, st, now)
    # a seat switched off, or its waking switched off, keeps no deliverable ring in its inbox (review dispatcher-full
    # #8), decided BEFORE the agents gate like PAUSE above: a blind `claude agents` must not leave it ringing (review
    # r2 #6). A ring the doorbell already took stays pending and is verified (one_seat)
    # a seat removed from the schedule counts as switched off: its waiting ring is withdrawn too (night review N5)
    gone = {s: {"enabled": False, "removed": True} for s in st["seats"] if s not in (sch.get("seats") or {})}
    for seat, cfg in sorted(dict(gone, **(sch.get("seats") or {})).items()):
        try:
            if cfg.get("enabled", True) and cfg.get("wake", True):
                continue
            old = (st["seats"].get(seat) or {}).get("ring")
            if old and old.get("consumed_at") and cfg.get("removed"):
                # delivered, but a removed seat is not verified (no clone to read): dropped, said once
                st["seats"][seat].pop("ring")
                act(do="skip", seat=seat, ring_id=old["ring_id"], why="seat %s removed from the schedule: its "
                    "delivered ring %s is no longer verified" % (seat, old["ring_id"]))
            elif old and not old.get("consumed_at"):
                act(do="withdraw", seat=seat, ring_id=old["ring_id"], pending=st["seats"][seat].pop("ring"),
                    why="seat %s %s: its waiting ring is withdrawn" % (
                        seat, "removed from the schedule" if cfg.get("removed") else
                        "disabled" if not cfg.get("enabled", True) else "wake off"))
        except Exception as e:  # noqa: BLE001 - one malformed seat never stops the others
            act(do="alarm", kind="decide:" + seat, seat=seat, note=True,
                why="seat %s switch-off withdrawal NOT decided: %s: %s" % (seat, type(e).__name__, str(e)))
    agents = obs["agents"]
    if agents.get("state") == "MEASURED" and not sessions_ok(agents.get("sessions")):
        # a list of non-objects is not a reading (review dispatcher-full #5): blind, so nothing is done for the seats
        agents = {"state": "UNMEASURED", "why": "claude agents --json has a session that is not an object"}
    if agents.get("state") != "MEASURED":
        act(do="skip", why="claude agents UNMEASURED (%s): no action on a blind instrument" % agents.get("why"))
        return actions
    if obs.get("roles"):          # role_launch.py: enabled roles with launch keys run on their clock; others alarm
        try:
            dec = ops_decision_pass(sch, st, now)
        except Exception as e:  # noqa: BLE001 - never stops decide_roles
            dec = "ops decision ledger unreadable: %s: %s" % (type(e).__name__, e)
        if dec and dec.startswith("ops decision ledger unreadable:"):
            act(do="alarm", kind="decide:ops_decision", note=True, conductor_log=True,
                raise_first="The OPS DECISION watcher could not read the ledger.", why=dec)
        elif dec:
            act(do="ops_decision", why=dec)
        RL.decide_roles(sch, st, roles_obs_for(obs["roles"], apply), now, act, busy=role_busy, gate=gate)
    else:
        for role in sch.get("roles") or []:
            if isinstance(role, dict) and role.get("enabled"):
                act(do="alarm", kind="role:" + role.get("name", "?"), note=True, conductor_log=True,
                    raise_first="Role runs are not being launched.", why="role %s is enabled but this tick has no role observer" % role.get("name"))
    if obs.get("seat_restart"):        # seat_restart.py: a fresh window per ticket (off unless seat_restart.enabled)
        try:
            SR.decide(sch, st, obs, now, sr_apply(sch, apply), act)
        except Exception as e:  # noqa: BLE001
            act(do="alarm", kind="restart:decide", note=True,
                why="seat restart NOT decided: %s: %s" % (type(e).__name__, str(e)))
    lr = RLD.rule(sch)
    ro = dict(RAISE_OBS_NONE, **(obs.get("raise") or {}))
    try:
        fixes = ro["resets"]() or {}
    except Exception:  # noqa: BLE001 - an unreadable reset folder resets nothing
        fixes = {}

    def ladder_tend(seat, ss):
        """A named fix newer than the last clears the seat's ladder; 6 h of healthy running clears the 24 h count."""
        rec = (st.get("lives") or {}).get(seat)
        if fixes.get(seat) and RLD.apply_fix(RLD.register(st, seat), fixes[seat]):
            act(do="ladder_reset", seat=seat, note=True, why="%s's raise ladder reset by named fix %s" % (seat, fixes[seat]["fix"]))
        elif rec and RLD.healthy(rec, ss.get("alive_since"), now, lr):
            act(do="ladder_reset", seat=seat, why="%s's 24 h raise count reset: %s" % (seat, rec["day_reset_why"]))

    fleet_stop_cache = {}

    def fleet_stop_now():
        if "v" not in fleet_stop_cache:
            raw = obs.get("fleet_stop")
            try:
                v = raw() if callable(raw) else raw
            except Exception:  # noqa: BLE001 - unreadable plan log never suppresses a real dead-seat alarm
                v = None
            fleet_stop_cache["v"] = v if isinstance(v, dict) else None
        return fleet_stop_cache["v"]

    def one_seat(seat, cfg):
        enabled = cfg.get("enabled", True)
        if not enabled and not (st["seats"].get(seat) or {}).get("ring"):
            return
        # a disabled seat with a ring in flight (the doorbell took it: the unconsumed ones were withdrawn above)
        # still has it verified, then does nothing else (review r2 #6)
        ss = st["seats"].setdefault(seat, {})
        sess = find_session(agents["sessions"], cfg)
        if sess:     # learned before any early return (pending ring, cooldown, restart, recover): a later recover
            ss["session_id"] = sess.get("sessionId") or ss.get("session_id")   # resumes the CURRENT session (night review N1)
            if sess.get("sessionId"):
                ss["session_t"] = now        # an incident bell trusts the session only when learned this tick
            ss["last_sess"] = {k: sess[k] for k in ("pid", "sessionId", "cwd") if sess.get(k)}   # read at its death
            ss.setdefault("alive_since", now)
            ss.pop("death_logged", None)
        else:
            ss.pop("alive_since", None)
        ladder_tend(seat, ss)
        status = (sess or {}).get("status") or (sess or {}).get("state")
        pend = ss.get("ring")
        # ---- a ring in flight: verify it
        if pend:
            if status != "idle":
                ss.pop("idle_since", None)       # busy time is not stall time
            rec = obs["consumed"](seat, pend["ring_id"])
            if rec and not pend.get("consumed_at"):
                pend["consumed_at"] = rec.get("consumed_at") or now
            if pend.get("consumed_at"):
                second = pend["rung_iso"]
                before = pend.get("same_second_before")
                cutoff = second if before is None else iso(pend["rung_at"] - 1)
                events = obs["events"](seat, cutoff)       # one snapshot for both hand-off and answer
                if before is not None:
                    events = [ev for ev in events if CC.ledger_ts(ev) > second or
                              (CC.ledger_ts(ev) == second and event_digest(ev) not in before)]
                ev = handoff_seen(events)
                if ev:
                    act(do="verified", seat=seat, ring_id=pend["ring_id"], ticket=ev.get("id") or pend.get("ticket"),
                        evidence="%s %s at %s" % (ev.get("event"), ev.get("action") or "", ev.get("ts")),
                        note=True)
                    ss.pop("ring")
                    ss["attempt"] = 0
                    ss["last_verified"] = now
                    ss.pop("nh_streak", None)        # a hand-off ends the no-hand-off streak and any give-up's wait
                    ss.pop("cooldown_until", None)
                    ss.pop("nh_until", None)
                    ss.pop("nh_tickets", None)
                elif now - pend["rung_at"] >= sch["handoff_s"]:
                    # FOUNDRY_IDLE_REWIRE_PARKS_ON_LANE_WAITS: this used to wait the full cooldown_s (3600) before the
                    # next ring, so an idle seat with a full queue sat ~70 min per cycle (handoff_s + cooldown_s +
                    # tick). Now a bounded backoff (no_handoff.rering_s), and an escalation after escalate_after
                    # consecutive no-hand-off rings (each ring was sent only because its queue had work).
                    rule = no_handoff_rule(sch)
                    streak = int(ss.get("nh_streak") or 0) + 1
                    wait = rering_after(rule, streak)
                    ans = answer_seen(events)
                    said = ""
                    if ans:
                        said = "%s on %s: %s" % (ans.get("event"), ans.get("id"),
                                                 " ".join(str(ans.get("text") or "").split()))
                        act(do="woke_answered", seat=seat, ring_id=pend["ring_id"], ticket=pend.get("ticket"), note=True,
                            why="%s answered the ring without taking new work (%s); re-ring in %d s (streak %d)"
                                % (seat, said, wait, streak))
                    else:
                        act(do="woke_no_handoff", seat=seat, ring_id=pend["ring_id"], ticket=pend.get("ticket"),
                            why="doorbell consumed but no lease/claim/start by %s in %d s; re-ring in %d s (no-hand-off "
                                "streak %d)" % (seat, sch["handoff_s"], wait, streak),
                            note=True)
                    ss.pop("ring")
                    ss["attempt"] = 0
                    ss["nh_streak"] = streak
                    ss["nh_tickets"] = sorted(set(ss.get("nh_tickets") or []) | {pend.get("ticket")} - {None})
                    ss["cooldown_until"] = ss["nh_until"] = now + wait
                    n = rule["escalate_after"]
                    if n and streak >= n and ans:
                        act(do="alarm", kind="seat_declined:" + seat, seat=seat, note=True, conductor_log=True, impact=streak,
                            ticket=rule.get("escalate_item") or sch.get("alarm_item"),
                            raise_first="%s is answering and takes no work." % seat,
                            why="%s is awake and answering, but %d rings in a row took no new work (peeked %s; last "
                                "answer: %s). Conductor: look at the queue and the seat's orders, not its window" % (
                                    seat, streak, pend.get("ticket"), said))
                    elif n and streak >= n:
                        act(do="alarm", kind="idle_full_queue:" + seat, seat=seat, note=True, conductor_log=True, impact=streak,
                            ticket=rule.get("escalate_item") or sch.get("alarm_item"),
                            why="%s is idle with work waiting: %d consecutive rings ended woke_no_handoff (last ring "
                                "%s, peeked %s, and it wrote nothing to the ledger); the Dispatcher keeps re-ringing every <= %d s, but the seat is not "
                                "taking work - Conductor: look at its window" % (
                                    seat, streak, pend["ring_id"], pend.get("ticket"), max(rule["rering_s"])))
                return
            if now - pend["rung_at"] >= sch["verify_s"]:
                act(do="withdraw", seat=seat, ring_id=pend["ring_id"], pending=dict(pend))
                ss.pop("ring")
                if pend["attempt"] >= sch["max_retries"] + 1:
                    act(do="alarm", kind="undelivered:" + seat, seat=seat, ticket=pend.get("ticket"), note=True,
                        why="%d rings to %s never consumed: its doorbell is not running" % (pend["attempt"], seat))
                    ss["cooldown_until"] = now + sch["cooldown_s"]
                    ss["attempt"] = 0
                else:
                    ss["attempt"] = pend["attempt"]
            return
        if not enabled:
            return
        if SR.in_flight(st, seat, sch):     # seat_restart owns this window until its restart ends: no ring, no recover
            return
        # ---- recovery in flight: verify it
        rv = ss.get("recover")
        if rv:
            if sess and (not rv.get("session_id") or sess.get("sessionId") == rv["session_id"]):
                act(do="recovered", seat=seat, session=sess.get("sessionId"), note=True,
                    why="session back after recover at %s" % iso(rv["at"]))
                ss.pop("recover")
                ss.pop("dead_since", None)
            elif now - rv["at"] >= sch["recover_verify_s"]:
                act(do="alarm", kind="recover:" + seat, seat=seat, note=True,
                    why="recover of %s did not bring a session back in %d s: %s" % (seat, sch["recover_verify_s"],
                                                                                    rv.get("out", "")))
                ss.pop("recover")
                # the raise never brought it back: a death on the register, charged to that raise; the ladder decides
                # the next one (no flat cooldown: the ladder's backoff is the wait)
                RLD.record_death(RLD.register(st, seat), now, "raise_failed", "unknown", cfg.get("model") or "sonnet", lr)
            return
        peeked = None
        if ss.get("cooldown_until", 0) > now:
            if status != "idle":
                ss.pop("idle_since", None)       # busy time is not stall time, in a backoff too
            # The re-ring backoff waits out a seat that declined THESE tickets, not new work: measured 10-29..30, 3 of
            # 11 backoffs (about 2.1 of 7.85 h) sat on a different, takeable top item (FOUNDRY_RINGS_FIX_BACKOFF_HIDES_NEW_WORK).
            # Only that backoff: a give-up or failed-recover cooldown holds. It stands until a ring really goes out.
            tried = ss.get("nh_tickets")
            if not (tried and ss.get("nh_until") == ss["cooldown_until"] and status == "idle" and cfg.get("wake", True)):
                return
            peeked = obs["peek"](seat)
            if not peeked or peeked["id"] in tried:
                return
        # ---- dead window
        if not sess:
            ss.pop("idle_since", None)
            stop = fleet_stop_now()
            if stop:
                ss.pop("dead_since", None)
                act(do="hold", seat=seat,
                    why="%s has no window during planned fleet stop (account_plan fleet-stop at %s%s)" % (
                        seat, stop.get("at") or "?", ": " + stop["why"] if stop.get("why") else ""))
                return
            ss.setdefault("dead_since", now)
            if now - ss["dead_since"] < sch["dead_after_s"]:
                return
            rec = RLD.register(st, seat)
            if not ss.get("death_logged"):    # one line per death on the register, whether or not raises are on
                ending, cause = ro["ending"](seat, ss.get("last_sess"), cfg)
                RLD.record_death(rec, ss["dead_since"], ending, cause, cfg.get("model") or "sonnet", lr)   # the register; the
                ss["death_logged"] = True     # raise (or the stop alarm) quotes it, so no extra journal line per death
            if not cfg.get("recover_dead"):
                act(do="alarm", kind="dead:" + seat, seat=seat, note=True, conductor_log=True, impact=now - ss["dead_since"],
                    raise_first="%s has no window." % seat, why="%s has had no session for %d s (recovery off)"
                    % (seat, now - ss["dead_since"]))
                return
            if not ss.get("session_id"):
                act(do="alarm", kind="dead:" + seat, seat=seat, note=True, conductor_log=True,
                    raise_first="%s has no window." % seat, why="%s is dead and no session id was ever seen" % seat)
                return
            v = RLD.decide(rec, now, lr, model_ok=ro.get("model_ok"),
                           old_alive=ro["old_alive"]((ss.get("last_sess") or {}).get("pid")), mem=ro["mem"]())
            if v["verdict"] == "stop":
                act(do="alarm", kind="ladder:" + seat, seat=seat, note=True, conductor_log=True, impact=v["life"] - 1,
                    ticket=sch.get("alarm_item"), raise_first="%s is dead and its raise ladder stopped." % seat,
                    why="%s: no more raises (%s). Fix the cause, then `python3 src/RimMandrake/rimflow/raise_ladder.py "
                        "reset --seat %s --fix <ITEM>`" % (seat, v["why"], seat))
                return
            if v["verdict"] == "gated" and v.get("new"):
                act(do="alarm", kind="raise_gate:" + seat, seat=seat, note=True, conductor_log=True,
                    raise_first="%s died on its login or quota and waits for the account check." % seat, why=v["why"])
            if v["verdict"] != "raise":
                if ss.get("ladder_said") != v["why"]:     # once per reason, not once a tick
                    act(do="hold", seat=seat, why="raise %s: %s" % (v["verdict"], v["why"]))
                    ss["ladder_said"] = v["why"]
                return
            go, pk = gate("recover")
            if not go:
                act(do="hold", seat=seat, why="recover held for the account switch: %s" % pk["why"])
                return
            ss.pop("ladder_said", None)
            note = RLD.life_note(seat, v["life"], v["last"], ro["progress"](seat, cfg))
            msg = ("[RimFlow Dispatcher] Your window was found dead and resumed in the background. %s Run "
                   "`python3 src/RimMandrake/rimflow/cli.py next --seat %s` and continue." % (note, seat))
            rid = RLD.record_raise(rec, seat, now, v["life"])
            act(do="recover", seat=seat, session_id=ss["session_id"], message=msg, account=pk.get("account"),
                raise_id=rid, life=v["life"])
            st["recovers"].append({"seat": seat, "at": now})
            if apply:
                ss["recover"] = {"at": now, "session_id": ss["session_id"], "raise_id": rid}
            else:
                ss["cooldown_until"] = now + sch["cooldown_s"]   # dry: say it once per cooldown, not every tick
            return
        ss.pop("dead_since", None)
        if status != "idle":
            ss.pop("idle_since", None)
            return
        ss.setdefault("idle_since", now)
        if now - ss["idle_since"] < sch["stall_after_s"] or not cfg.get("wake", True):
            return
        # ---- stalled: can it be woken, is there work, may it be woken now
        rh = SR.ring_hold(st, seat, sch, now)   # a pending restart: a ring would start a ticket in the dying window
        if rh:
            return
        armed = obs["armed"](seat)
        if not armed or not obs["alive"](armed.get("pid")):
            act(do="alarm", kind="unwakeable:" + seat, seat=seat, note=True, conductor_log=True,
                raise_first="%s cannot be woken: no doorbell." % seat,
                why="%s is idle but no doorbell is armed (install doorbell.py as its Stop hook; a turn that ended "
                    "on an API error, such as an expired login, never ran that hook, so look at the window)" % seat)
            return
        if armed.get("session_id") and sess.get("sessionId") and armed["session_id"] != sess["sessionId"]:
            act(do="alarm", kind="unwakeable:" + seat, seat=seat, note=True, conductor_log=True,
                raise_first="%s cannot be woken: its doorbell is another session's." % seat,
                why="%s's armed doorbell is session %s, not the window's %s (a `claude -p` child or second window "
                    "with AGENT_SEAT re-armed it): not ringing a stranger" % (seat, armed["session_id"],
                                                                               sess["sessionId"]))
            return
        ticket = peeked or obs["peek"](seat)
        if ticket is None:
            act(do="alarm", kind="peek:" + seat, seat=seat, note=True, conductor_log=True,
                raise_first="%s cannot read its queue." % seat, why="rimflow next --peek failed in %s" % cfg.get("clone"))
            return
        if not ticket:
            ss.pop("nh_streak", None)  # no work waiting: an idle window is correct, nothing to escalate
            ss.pop("nh_tickets", None)
            return                     # empty queue: an idle window is correct
        ok, why = caps_ok(st, sch, seat, now)
        if not ok:
            act(do="alarm", kind="cap:" + seat, seat=seat, note=True, conductor_log=True, why=why,
                raise_first="%s is out of wakes." % seat)
            return
        go, pk = gate("ring")
        if not go:
            act(do="hold", seat=seat, ticket=ticket["id"], why="ring held for the account switch: %s" % pk["why"])
            return
        attempt = ss.get("attempt", 0) + 1
        ring_id = "%s-%d-%d" % (seat, int(now), attempt)
        act(do="ring", seat=seat, ring_id=ring_id, ticket=ticket["id"], attempt=attempt,
            session_id=sess.get("sessionId"), message=message(seat, cfg, ticket, ring_id),
            account=pk.get("account"), idle_since=ss.get("idle_since"),
            backoff={k: ss[k] for k in ("cooldown_until", "nh_until") if k in ss})
        st["wakes"].append({"seat": seat, "at": now})
        ss.pop("cooldown_until", None)
        ss.pop("nh_until", None)
        if apply:
            ss["ring"] = {"ring_id": ring_id, "rung_at": now, "rung_iso": iso(now), "ticket": ticket["id"],
                          "attempt": attempt}
        ss["idle_since"] = now           # the next wake waits a full stall window again

    for seat, cfg in sorted((sch.get("seats") or {}).items()):
        # one seat's malformed session or state alarms and skips THAT seat; the other seats and the supervision and
        # launch actions already decided still execute (review dispatcher-full #5)
        try:
            one_seat(seat, cfg)
        except Exception as e:  # noqa: BLE001
            act(do="alarm", kind="decide:" + seat, seat=seat, note=True,
                why="seat %s NOT decided this tick: %s: %s" % (seat, type(e).__name__, str(e)))

    # prune the cap windows
    st["wakes"] = [w for w in st["wakes"] if now - w["at"] < 86400]
    st["recovers"] = [r for r in st["recovers"] if now - r["at"] < 86400]
    for rec in (st.get("lives") or {}).values():
        RLD.prune(rec, now, lr)
    return actions


HOLD_ALARM_EVERY_S = 6 * 3600


def login_gate(sch, st, obs, now, act, gate):
    """login_watch's step (LOGIN_LOSS_FIX_DEAD_SIGNALS). While the login is dead nothing is released: every release
    would die on the same error and spend a daily limit. Its failure never stops the tick, and alarms."""
    try:
        hold = LW.step(sch, st, obs, now, act, iso)
    except Exception as e:  # noqa: BLE001
        act(do="alarm", kind="login:watch", note=True, conductor_log=True,
            why="login watch raised %s: %s; a dead login would go unseen" % (type(e).__name__, str(e)),
            raise_first="The login watch is broken.")
        return gate
    return (lambda kind: (False, {"why": hold})) if hold else gate


def account_gate(sch, st, obs, now, act):
    """-> gate(kind) -> (go, pick). The pick is made once per tick, on the first release that asks (so a tick with
    nothing to release reads nothing). No `account_pick` block, or enabled false, or no role observer: always go.
    Acts: an `account_pick` record each tick it is made (a ledger note only when its key changed), and an alarm on
    SWITCH (the account to switch to), on UNMEASURED (kept, never guessed), and on HOLD (on a lent account under its
    limit with nothing else fit: the `hold` kinds wait; one alarm per hold, again every HOLD_ALARM_EVERY_S)."""
    rule = sch.get("account_pick") or {}
    ro = obs.get("roles")
    cache = {}

    def gate(kind):
        if not rule.get("enabled") or not ro:
            return True, {}
        if "p" not in cache:
            bad = AP.validate(rule)
            if bad:
                p = {"state": "UNMEASURED", "account": None, "to": None, "hold": False, "key": "INVALID",
                     "why": "account_pick rule unusable, nothing held: " + "; ".join(bad)}
            else:
                current = ro["account"]()
                lent, allowance = ro["lent"]() if ro.get("lent") else AP.load_lent(rule)
                # one staleness line for the pick and the role gates: the schedule's (review T, F10)
                eff = dict(rule, ops_stale_s=sch["ops_stale_s"]) if "ops_stale_s" in sch else rule
                if lent is not None:     # the last lent set read: N1 holds on it while the plan is unreadable
                    st["account_lent_known"] = sorted(AP.lent_set(lent))
                p = AP.pick(eff, ro["ops"](), current, lent, allowance, now, st.get("account_lent_known"))
            cache["p"] = p
            prev = (st.get("account_pick") or {}).get("key")
            changed = prev != p["key"]
            act(do="account_pick", state=p["state"], account=p["account"], to=p.get("to"), note=changed,
                ticket=rule.get("ledger_item") or sch.get("alarm_item"),
                why="%s%s" % (p["why"], (" (was: %s)" % prev) if changed and prev else ""))
            st["account_pick"] = {"key": p["key"], "at": iso(now)}
            if p["state"] == "SWITCH":
                act(do="alarm", kind="account:switch:%s" % p["to"], note=True,
                    ticket=rule.get("ledger_item") or sch.get("alarm_item"),
                    why="point new runs at account %s before more work is released (`./acct switch %s --now`; no login "
                        "moves; held: %s): %s" % (
                            p["to"], p["to"], ", ".join(rule.get("hold") or []) or "nothing", p["why"]))
            elif p["state"] == "UNMEASURED":
                act(do="alarm", kind="account:unmeasured%s" % (":held" if p.get("hold") else ""), note=True,
                    ticket=rule.get("ledger_item") or sch.get("alarm_item"), why=p["why"])
            elif p["state"] == "HOLD":
                # on a lent account under its limit, nothing else fit: the work waits (DISPATCHER_FIX_LENT_HOLD_ALARM).
                # One alarm per hold, repeated at most every HOLD_ALARM_EVERY_S while it lasts.
                last = st.get("account_hold_alarm") or {}
                if last.get("key") != p["key"] or now - (last.get("at") or 0) >= HOLD_ALARM_EVERY_S:
                    act(do="alarm", kind="account:hold:%s" % p["account"], note=True,
                        ticket=rule.get("ledger_item") or sch.get("alarm_item"),
                        why="work held: the machine is on lent account %s, under its limit, and no other account is "
                            "fit (held: %s): %s" % (p["account"], ", ".join(rule.get("hold") or []) or "nothing",
                                                     p["why"]))
                    st["account_hold_alarm"] = {"key": p["key"], "at": now}
            if p["state"] != "HOLD":
                st.pop("account_hold_alarm", None)
        p = cache["p"]
        return not (p.get("hold") and kind in (rule.get("hold") or [])), p

    return gate


# ---------------------------------------------------------------- side effects

def ring(root, seat, ring_id, msg, session_id=None):
    doorbell._write_json_atomic(doorbell.inbox_path(seat, root),
                                {"seat": seat, "ring_id": ring_id, "message": msg, "rung_at": time.time(),
                                 "session_id": session_id})


WITHDRAW_OUTCOMES = ("withdrawn", "consumed", "absent", "failed")


def withdraw(root, seat, ring_id, consumed=None):
    """Take ring `ring_id` back out of the seat's inbox. -> {"outcome", "ring_id", "why"[, "consumed_at"]}, the
    outcome decided by evidence about THIS ring id, never by which call failed (review r2 #4):
      withdrawn  it is in withdrawn/ now (this call or an earlier one moved it): nothing deliverable;
      consumed   a doorbell took it (consumed/<seat>-*.json holds this ring id): it WAS delivered, keep verifying;
      absent     not in the inbox, not consumed, not withdrawn (never written): nothing deliverable;
      failed     it may still be in the inbox (unreadable inbox, a rename that failed with it still there, or no
                 evidence either way): deliverable, so the caller keeps it pending, retries and alarms."""
    consumed = consumed or consumed_ring
    src = doorbell.inbox_path(seat, root)
    dst_dir = os.path.join(root, "withdrawn")
    dst = os.path.join(dst_dir, "%s.json" % ring_id)

    def taken(why):
        rec = consumed(root, seat, ring_id)
        if rec:
            return {"outcome": "consumed", "ring_id": ring_id, "consumed_at": rec.get("consumed_at"),
                    "why": why + "; the doorbell consumed it"}
        return None

    try:
        with open(src, encoding="utf-8") as f:
            rec = json.load(f)
        here = isinstance(rec, dict) and rec.get("ring_id") == ring_id
    except FileNotFoundError:
        here = False
    except (OSError, ValueError) as e:
        return taken("inbox unreadable") or {"outcome": "failed", "ring_id": ring_id,
                                             "why": "inbox unreadable (%s): it may still be deliverable"
                                             % type(e).__name__}
    if not here:
        if os.path.exists(dst):
            return {"outcome": "withdrawn", "ring_id": ring_id, "why": "already withdrawn"}
        return taken("not in the inbox") or {"outcome": "absent", "ring_id": ring_id,
                                             "why": "not in the inbox, never consumed: nothing to withdraw"}
    try:
        os.makedirs(dst_dir, exist_ok=True)
        os.rename(src, dst)
        return {"outcome": "withdrawn", "ring_id": ring_id, "why": "moved to withdrawn/"}
    except OSError as e:
        got = taken("rename %s" % type(e).__name__)
        if got:
            return got
        try:
            with open(src, encoding="utf-8") as f:
                still = (json.load(f) or {}).get("ring_id") == ring_id
        except FileNotFoundError:
            still = False
        except (OSError, ValueError, AttributeError):
            still = True
        if not still and os.path.exists(dst):
            return {"outcome": "withdrawn", "ring_id": ring_id, "why": "withdrawn by a concurrent call"}
        return {"outcome": "failed", "ring_id": ring_id,
                "why": "rename %s: %s; %s" % (type(e).__name__, str(e),
                                             "still in the inbox" if still else "gone without a consumed record")}


def withdraw_reading(res):
    """A withdraw result as {"outcome", ...}; anything not one of WITHDRAW_OUTCOMES is "unknown" (state untouched)."""
    if isinstance(res, dict) and res.get("outcome") in WITHDRAW_OUTCOMES:
        return res
    return {"outcome": "unknown", "why": str(res)}


def sr_apply(sch, apply):
    """seat_restart.dry true keeps the restart path dry under a live --apply timer: the request is read, held and
    "would SIGTERM" is journalled in the live journal; nothing is consumed, killed or launched (golive §10 step 2)."""
    return bool(apply) and (sch.get("seat_restart") or {}).get("dry") is not True


def recover(cfg, session_id, msg, runner=subprocess.run):
    seat = str(cfg.get("seat") or "")
    model = cfg.get("model") or "sonnet"
    effort_lvl = None
    window = seat.lower() if seat.lower() in EF.WINDOWS else None
    import seat_model as SEAT_M
    if SEAT_M.seat_for_schedule_key(seat) is not None:
        stored = SEAT_M.read_seat(seat)
        model = stored["model"]
        effort_lvl = stored["effort"]
    eff = EF.level(model, lvl=effort_lvl, window=window)
    template, line = list(cfg.get("recover_argv") or DEFAULT_RECOVER), ""
    import account_route
    import detached_helper as DH
    why, _account = account_route.resume_elsewhere(DH.find_transcript(session_id))
    if why and "--resume" in template:      # Claude Code refuses it: the window starts fresh from its seat's notes
        line = DH.FRESH_LINE % (session_id, why) + "\n"
        i = template.index("--resume")
        del template[i:i + 2]
        msg = ("%s\nThis is a FRESH session, not a resume (%s). Read the newest handoff of your seat in "
               "infrastructure/state/handoffs/ first." % (
                   msg.replace("found dead and resumed in the background", "found dead and started again"), why))
    argv = [a.format(claude=claude_exe(), clone=cfg["clone"], session_id=session_id, name=cfg.get("session_name") or "",
                     model=model, effort=eff, message=msg)
            for a in template]
    env = claude_env(cfg["seat"])
    try:
        # budget: danger=a hung recovery command holds the Dispatcher's tick; never reached in the 14 days to 2026-11-24; no
        # budget: record of its run
        r = runner(argv, cwd=cfg["clone"], env=env, capture_output=True, text=True, timeout=120,
                   stdin=subprocess.DEVNULL)
        return r.returncode == 0, line + ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as e:  # noqa: BLE001
        return False, "%s%s: %s" % (line, type(e).__name__, str(e))


def claude_env(seat):
    """The seat env for claude_bounded.sh, with claude's own directory on PATH: the systemd user manager's PATH (the
    timer's) has no ~/.local/bin, and claude_bounded exits 127 without it (proved 2026-10-27, role_launch proof)."""
    env = dict(os.environ, AGENT_SEAT=seat, RIMFLOW_SEAT=seat)
    d = os.path.dirname(claude_exe())
    if d and d not in env.get("PATH", "").split(":"):
        env["PATH"] = d + ":" + env.get("PATH", "/usr/bin:/bin")
    return env


def ledger_note(item, text, run=subprocess.run, timeout=300):  # budget: class=rimflow
    cli = os.path.join(HERE, "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="DISPATCHER", CLAUDE_PROJECT_DIR=REPO)
    r = run([sys.executable, cli, "note", item, "--text", text, "--seat", "DISPATCHER"], cwd=REPO, env=env,
            capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()


def stand(st, scope, keys, now):
    """Record what the reader of `scope` saw standing this tick (incident.standing_of reads it): with it a Dispatcher
    alarm's incident stays open while its source stands and closes on sustain_min once it is gone, never on silence
    alone (RELAPSE_HELPERS_FIX_DIED_TWICE). keys None: no reader (switched off), so it claims nothing and the
    event_quiet_min rule applies; keys False: the reader raised, so the reading is unknown (stale), never quiet."""
    if st is None:
        return
    if keys is None:
        (st.get("standing") or {}).pop(scope, None)
    elif keys is False:
        st.setdefault("standing", {})[scope] = {"t": None, "keys": [], "unknown_since": now}
    else:
        st.setdefault("standing", {})[scope] = {"t": now, "keys": sorted(set(keys))}


def long_helper_alarms(sch, obs, now, act, st=None):
    """CONDUCTOR_HELPERS_TUNE_TWENTY_MINUTE_WINDOW (owner, 2026-10-29: "Long standing runs beyond n hour should raise an
    alarm in conductor."): one alarm per Conductor-window helper (Agent/Task) still running after long_helper.
    alarm_after_s (3600). Start = the helper transcript's first record (obs["long_helpers"]() -> [{id, age_s}]).
    It rides the existing route: a ledger note on alarm_item and a RAISE FIRST line in no_handoff.conductor_log; the
    alarm repeats per helper every alarm_every_s. Off when long_helper.enabled is false; a failing reader alarms once."""
    cfg = sch.get("long_helper") or {}
    fn = obs.get("long_helpers")
    if not cfg.get("enabled") or not fn:
        stand(st, "long_helper", None, now)
        return
    limit = float(cfg.get("alarm_after_s", 3600))
    try:
        found = fn() or []
    except Exception as e:  # noqa: BLE001
        stand(st, "long_helper", False, now)
        act(do="alarm", kind="long_helper:reader", note=True, why="long-helper reader raised %s: %s" % (
            type(e).__name__, str(e)))
        return
    stand(st, "long_helper", ["long_helper:" + str(h["id"])[:12] for h in found if float(h.get("age_s") or 0) > limit],
          now)
    for h in found:
        if float(h.get("age_s") or 0) > limit:
            act(do="alarm", kind="long_helper:" + str(h["id"])[:12], note=True, conductor_log=True, impact=float(h["age_s"]),
                ticket=cfg.get("item") or sch.get("alarm_item"),
                raise_first="Conductor-window helper %s has run %.0f min (limit %.0f min)." % (
                    str(h["id"])[:12], h["age_s"] / 60, limit / 60),
                why="Conductor helper %s has been running %.0f min (> %.0f min): check it is not stuck or burning "
                    "context; stop it or let it finish" % (str(h["id"])[:12], h["age_s"] / 60, limit / 60))


def helper_lost_alarms(sch, obs, act, st=None, now=None):
    """HELPER_REGISTRY_BUILD_DURABLE_RECEIPTS: one alarm per open receipt of a dead window, repeating at alarm_every_s
    until `helper_receipts.py ack`. The route for the deaths no wake reads: /clear, a quit, a crash, a reboot. Off only
    when helper_receipts.enabled is false; a failing reader alarms, because silence here is the loss it exists to stop."""
    fn = obs.get("helper_receipts")
    now = time.time() if now is None else now
    if (sch.get("helper_receipts") or {}).get("enabled") is False or not fn:
        stand(st, "helper_lost", None, now)
        return
    try:
        found = fn() or []
    except Exception as e:  # noqa: BLE001
        stand(st, "helper_lost", False, now)
        act(do="alarm", kind="helper_lost:reader", note=True, why="helper-receipt reader raised %s: %s" % (
            type(e).__name__, str(e)))
        return
    stand(st, "helper_lost", ["helper_lost:" + str(r["session"])[:8] for r in found], now)
    for r in found:
        act(do="alarm", kind="helper_lost:" + str(r["session"])[:8], note=True, conductor_log=True,
            ticket=(sch.get("helper_receipts") or {}).get("item") or sch.get("alarm_item"),
            raise_first="Work lost with a dead window: " + r["line"] + ".",
            why="%s. Read: helper_receipts.py list --seat %s; then ack --seat %s %s" % (
                r["line"], r["seat"], r["seat"], str(r["session"])[:8]))


_SHADOW_DISP_RULES = (
    (r"^role:\w+:failed", "role run failed", "failed", "fix-unknown"),
    (r"^role:\w+:overbudget", "role run over budget", "alarm", "-"),
    (r"^role:\w+:overspend_day", "role over its expected day", "alarm", "-"),
    (r"^role:\w+:system_fault", "role run void (system fault)", "failed", "killed-system"),
    (r"^role:\w+:waiting_owner", "role waits on the owner", "info", "-"),
    (r"^role:", "role: other", "alarm", "-"),
    (r"^scratch:sanity:end", "scratch cleaner left dirt (end of run)", "failed", "fix-unknown"),
    (r"^scratch:sanity:start", "scratch dirt at start of run", "alarm", "-"),
    (r"^timer:", "a timer unit failed, no safe repair", "failed", "fix-unknown"),
    (r"^login:deadline", "login deadline ahead", "alarm", "-"),
    (r"^login:expired", "login dead", "failed", "owner-act"),
    (r"^login:back", "login back", "done", "-"),
    (r"^long_helper:", "Conductor helper ran long", "alarm", "-"),
    (r"^helper_lost:", "window ended, helpers or reports lost", "failed", "no-result"),
    (r"^dead:", "seat has no window", "failed", "launch-failed"),
    (r"^publish:", "ledger publish stuck", "failed", "fix-unknown"),
)


INCIDENT_ESC_KIND = "incident escalated to the Conductor"   # handoff_routes.json row incident-to-conductor


def _shadow_escalation(a, first, now):
    """-> the hand-off record beside an escalation line, or None when it could not be written."""
    import re
    k = str(a.get("kind") or "")
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import handoff_record as HR
    if k.startswith("incident:"):
        # The measurement counts every `incident:` escalation as writer `incident` (measure.py C_INC). incident.py writes
        # records only for Operations reads (write_unacked, write_launch_refused); a rung read by the Conductor
        # (quick_run, e.g. refusals-*) and the incident machinery's own alarms (denied, write, ledger, step) wrote the
        # old line alone, so the daily assessment put the writer back to shadow (2026-12-08). Their record goes to the
        # Conductor, so the old line stays while the Conductor reads the log (KEEPS_OLD_LINE).
        rest = k[len("incident:"):]
        ring = re.match(r"^[a-z_]+-\d{8,}$", rest)
        about = "incident:%s" % rest if ring else "run:incident/%s" % (rest or "?")
        return HR.shadow_write({"writer": "incident", "ticket": "none", "about": about, "kind": INCIDENT_ESC_KIND,
                                "outcome": "alarm", "reason": "-", "evidence": k, "text": first}, now=now)[0]
    if k.startswith("restart:"):
        writer = "seat_restart"
        m = re.match(r"^restart:(\w+):", k)
        about = "seat:%s" % (m.group(1) if m else (a.get("seat") or "BENCH"))
        if re.match(r"^restart:\w+:held(?:_first)?$", k) and re.search(r"background command", first):
            kind, outcome, reason = "seat restart held: background command running", "refused", "files-held"
        elif re.match(r"^restart:\w+:held(?:_first)?$", k) and re.search(r"helper\(s\) alive", first):
            kind, outcome, reason = "seat restart held: helper alive", "refused", "files-held"
        elif re.match(r"^restart:\w+:held(?:_first)?$", k) and re.search(r"quiet window", first):
            kind, outcome, reason = "seat restart held: quiet window", "refused", "files-held"
        elif re.match(r"^restart:\w+:held", k):
            kind, outcome, reason = "seat restart held: other", "refused", "files-held"
        elif re.match(r"^restart:\w+:hard_", k):
            kind, outcome, reason = "seat over the hard token line, no safe boundary", "failed", "files-held"
        else:
            kind, outcome, reason = "seat restart: other", "alarm", "-"
    else:
        writer = "dispatcher"
        role = re.match(r"^role:([^:]+)", k)      # a role outlives its ledger ticket: a close never silences it
        about = "role:%s" % role.group(1) if role else "seat:%s" % a["seat"] if a.get("seat") else "run:dispatcher"
        kind, outcome, reason = "other escalation", "alarm", "-"
        for rx, rk, oc, rs in _SHADOW_DISP_RULES:
            if re.match(rx, k):
                kind, outcome, reason = rk, oc, rs
                break
    ticket = str(a.get("ticket") or "").strip() or "none"
    return HR.shadow_write({"writer": writer, "ticket": ticket, "about": about, "kind": kind,
                            "outcome": outcome, "reason": reason, "evidence": k or writer, "text": first}, now=now)[0]


def conductor_log(sch, a, now):
    """Append one escalation line to the Conductor's log (no_handoff.conductor_log; CONDUCTOR.md: read at wake and by
    the 08:00/20:00 quick checks), so an idle seat with a full queue reaches the Conductor, not only the ledger."""
    path = no_handoff_rule(sch).get("conductor_log")
    if not path:
        return "conductor log off"
    # CONDUCTOR_LOG_FIX_FAKE_ALARMS_SINCE_1970S: a selftest process (it points RM_DISPATCHER_STATE at a temp dir) must
    # never append to the REAL Conductor log: 422 fake alarms dated 1970 / 2027-01-15 got in that way. Fail loud.
    if (os.path.abspath(path) == os.path.abspath(NH_DEFAULTS["conductor_log"])
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process (RM_DISPATCHER_STATE is "
                           "not the real state dir): point no_handoff.conductor_log at a temp path: " + path)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import conductor_log_guard
    conductor_log_guard.refuse_if_test(path)
    why = a.get("blind") or a.get("why")
    rf = a.get("raise_first") or ("%s idle with work waiting." % a.get("seat") if a.get("seat") else "Read the line above.")
    line = "\n%s — DISPATCHER ESCALATION (%s): %s\n  RAISE FIRST: %s\n" % (iso(now), a.get("kind"), why, rf)
    import handoff_record as HR
    rec = _shadow_escalation(a, "DISPATCHER ESCALATION (%s): %s  RAISE FIRST: %s" % (a.get("kind"), why, rf), now)
    if not HR.old_line_owed(rec):      # a live writer whose record a program takes (design.md §7 step 3)
        return "hand-off record %s to %s; no conductor log line" % (rec["key"], rec["to"])
    conductor_log_guard.append(path, line)
    return "conductor log appended: %s" % path


OPS_RULES = os.path.join(REPO, "src", "RimMandrake", "Utils", "ops_watch_rules.json")
_TOKEN_RX = {}


def token_rx(path=None):
    """ops_watch_rules.json token_talk.terms as one whole-word, case-insensitive regex (ops_watch.tt_regex's shape).
    Unreadable or empty -> a regex that matches EVERYTHING: a blind word list fails closed, every note on a shared
    item goes to the token-notes item (review U N2)."""
    import re
    path = settings_path(path or OPS_RULES)
    if path not in _TOKEN_RX:
        try:
            with open(path, encoding="utf-8") as f:
                terms = (json.load(f).get("token_talk") or {}).get("terms") or []
            if not terms:
                raise ValueError("token_talk.terms is empty")
            _TOKEN_RX[path] = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(terms) + r")(?![A-Za-z0-9_])", re.I)
        except Exception:  # noqa: BLE001
            _TOKEN_RX[path] = re.compile("")
    return _TOKEN_RX[path]


def agents_read(agents):
    """A reading decide() can act on: the heartbeat must not call a tick good that this same reading made blind."""
    agents = agents or {}
    return agents.get("state") == "MEASURED" and sessions_ok(agents.get("sessions"))


def blind_items(sch):
    """The ledger items a token-blind role reads: every role's ledger_item unless the role is `token_aware`."""
    return {r["ledger_item"] for r in sch.get("roles") or []
            if isinstance(r, dict) and r.get("ledger_item") and r.get("token_aware") is not True}


def route_note(sch, item, text, rx=None, blind_text=None):
    """-> (item, text) where a dispatcher note goes. On an item a token-blind role reads, an ALLOW-LIST (review
    roles r2 #1; owner 2026-10-27: every role but Operations and the Conductor is token-blind): only `blind_text`, a note the code built
    for a blind reader (role_launch.blind_note: a closed-set role, mode and unit and a FIXED outcome; never a reason,
    an error, a result subtype or any other text from outside: review dispatcher-full #2), is written there, and only when the token_talk word list, a second net, finds no term in it.
    Anything else bound for a blind item (an alarm's `why`, a run's result text, a refusal reason) goes to
    `token_notes_item` (Operations' own item) instead, naming where it was meant to go; with no token_notes_item it is
    not noted (item None: the journal holds it). The word list is no longer the gate: a phrasing it lacks ("usage
    limit reached") can no longer reach a blind item (it was the gate in review U N2). The gate is the closed type:
    blind_text must be EXACTLY a text contracts.blind_core.note_text renders from a closed record (is_note_text), so
    a caller that passes any other string as blind_text is refused too (BLINDVIEW_BUILD_CLOSED_TYPE_LEAKPROOF)."""
    if item not in blind_items(sch):
        return item, text
    if blind_text and BC.is_note_text(blind_text) and not (rx or token_rx(sch.get("token_rules"))).search(blind_text):
        return item, blind_text
    to = sch.get("token_notes_item")
    return (to, "%s [meant for %s; token values stay off it]" % (text, item)) if to else (None, text)


def publish(n):
    import ledger_publish
    if not n and not ledger_publish.unpublished(SHARD_REL):
        return None
    return ledger_publish.publish(n, shard_rel=SHARD_REL, message="ledger: DISPATCHER notes (%d)" % n)


# budget: danger=a child that does not die holds the Dispatcher's tick; its reach leaves no record; no record of its run
def publish_bounded(n, timeout, argv=None, kill_wait=10, env=None):
    """publish(n) in a child process (its own process group) killed when it outlives timeout: ledger_publish.publish's git
    calls each wait up to 300 s, and a hung push must not carry the tick past the service's 600 s. A killed
    publish leaves its commit local; the next tick's publish retries it (ledger_publish.unpublished), and a rebase it left
    half done is aborted there (review round R, A)."""
    if timeout <= 0:
        return "publish skipped: tick budget spent (the next tick retries)"
    argv = argv or [sys.executable, os.path.abspath(__file__), "publish", str(int(n))]
    p = subprocess.Popen(argv, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         stdin=subprocess.DEVNULL, start_new_session=True, env=env)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            for sig, wait in ((signal.SIGTERM, kill_wait), (signal.SIGKILL, kill_wait)):   # TERM first: git removes its locks
                try:
                    os.killpg(p.pid, sig)
                except OSError:
                    pass
                try:
                    p.communicate(timeout=wait)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            # cut or SIGTERMed while waiting out the TERM: never leave the child writing after the caller drops its lock
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            raise
        return "publish KILLED after %d s (tick budget; the commit stays local, the next tick retries)" % timeout
    except BaseException:
        # cut (StepCut) or SIGTERMed mid-wait: the child has its own session, so nothing else would ever stop it
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(p.pid, sig)
                # budget: danger=a child that does not die holds the Dispatcher's tick; its reach leaves no record; no record of
                # budget: its run
                p.wait(timeout=0.3)
                break
            except (OSError, subprocess.TimeoutExpired):
                continue
        raise
    out = (out or "").strip()
    if p.returncode:
        return "publish child exit %d: %s" % (p.returncode, out)
    return None if out == "None" else (out.splitlines() or [""])[-1]


# budget: danger=a peer that holds ingest.lock holds the tick; ends no work: the notes and the publish wait for the next beat
def git_lock(wait_s=90):
    """the ledger writers' ingest.lock: the RUNNER ingest commits, pull --rebases and pushes in this same dispatch clone. Our note
    appends (an unstaged DISPATCHER.jsonl) and our publish must not interleave with its pull --rebase, or each makes
    the other's rebase refuse. -> an open locked file, or None when it stayed busy for wait_s."""
    folder = os.environ.get("TESTQ_QUEUE", "/mnt/d/ClaudeWork/rimmandrake/testq")   # the ledger writers' one lock folder
    os.makedirs(folder, exist_ok=True)
    lk = open(os.path.join(folder, "ingest.lock"), "w")
    end = time.time() + wait_s
    while True:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lk
        except BlockingIOError:
            if time.time() >= end:
                lk.close()
                return None
            time.sleep(2)


def early_publish_due(sch, st, now):
    """A publish failing since publish_fail_since for at least half of publish_stuck_s: the beat publishes before its
    acts. Pure."""
    since = st.get("publish_fail_since")
    return isinstance(since, (int, float)) and now - since >= sch.get("publish_stuck_s", 1800) / 2.0


def beat_cost(st, what):
    """The measured seconds of a beat's note or publish (st["beat_costs"]); 0 before any reading."""
    v = (st.get("beat_costs") or {}).get(what)
    return float(v) if isinstance(v, (int, float)) and v >= 0 else 0.0


def measure_cost(st, what, seconds):
    c = st.setdefault("beat_costs", {})
    old = c.get(what)
    c[what] = round(seconds if not isinstance(old, (int, float)) else old + COST_WEIGHT * (seconds - old), 3)


def execute(actions, sch, st, root, apply, now, fx=None, persist=None, deadline=None, act_deadline=None,
            fence=None, timing=None, ring_clock=None):
    """Carry the actions out (apply) or only journal them (dry). fx overrides the side effects (selftests).
    persist() saves st durably (tick: an atomic state.json write); it runs around every role launch so a tick killed
    after systemd-run cannot forget the run and launch the role again (review round R, A). deadline (epoch, real
    clock): past it no more ledger notes, and publish is killed at it. act_deadline (a metronome beat): past it no
    act is started; the rest are given back as a killed tick's are and journalled `deferred`. fence(what) (the
    metronome's ownership fence) is asked before every act; False raises Fenced. timing (a dict): the notes' and the
    publish's seconds go into it (tick_steps.jsonl)."""
    fx = fx or {}
    began = time.time()                 # a ring's rung_at is moved by the real time spent here (the ingest.lock wait)
    # ring_clock: the live tick's clock (now is its reading), the moment a ring is written.
    timing = {} if timing is None else timing
    deadline = deadline if deadline is not None else time.time() + sch.get("tick_budget_s", 420)
    beat = act_deadline is not None
    do_persist = fx.get("persist") or persist or (lambda: None)
    do_ring, do_withdraw = fx.get("ring", ring), fx.get("withdraw", withdraw)
    # in a beat the note child is killed at the notes' deadline (a 120 s timeout ran it into the hard end: execute cut)
    do_recover, do_note, do_publish = fx.get("recover", recover), fx.get("note") or (
        (lambda item, text: ledger_note(item, text, timeout=max(0.5, deadline - time.time()))) if beat
        else (lambda item, text: ledger_note(item, text))), fx.get(
        "publish", lambda n: publish_bounded(n, deadline - time.time(), kill_wait=1 if beat else 10))
    # in a beat the ingest.lock wait ends with the time to start acts: busy is not an alarm, the notes wait a beat
    do_lock = fx.get("lock") or ((lambda: git_lock(max(0.0, min(5.0, act_deadline - time.time())))) if beat
                                 else git_lock)
    do_launch, do_stop = fx.get("role_launch", RL.launch), fx.get("role_stop", RL.stop)
    do_attach = fx.get("cause_attach", RL.cause_attach)
    do_off, do_paused = fx.get("off", RL.off_switch), fx.get("paused", paused_now)
    do_conductor = fx.get("conductor_log", conductor_log)
    wants_ledger = apply and sch.get("ledger_notes") and any(a.get("note") for a in actions)
    try:
        lk = do_lock() if (wants_ledger or (apply and sch.get("publish"))) else None
    except Exception as e:  # noqa: BLE001 - treated as busy: rings and launches do not need the lock, notes wait
        lk = None
        actions.append(dict(do="alarm", kind="tick:ingest_lock", at=iso(now), conductor_log=True,
                            why="ingest.lock could not be taken (%s: %s): no ledger notes or publish until it can" % (
                                type(e).__name__, str(e)), raise_first="Ledger notes are off."))
    ledger_ok = lk is not None
    notes = 0
    deferred = []
    def publish_step(n):
        """The beat's publish of the ledger shard (n notes written this tick; 0 retries an earlier stopped publish),
        its starvation and stuck bookkeeping and the stuck alarm."""
        t0 = time.time()
        try:
            out = do_publish(n)       # also retries an earlier publish that stopped (ledger_publish.unpublished)
        except Exception as e:  # noqa: BLE001
            out = "error: %s: %s" % (type(e).__name__, str(e))
        took = time.time() - t0
        timing["publish"] = round(took, 3)
        # starved by the beat (skipped, or killed at its deadline): the next beat's notes leave it its cost
        starved_pub = (out or "").startswith(("publish skipped: tick budget", "publish KILLED"))
        if starved_pub:
            st["publish_starved"] = True
            if (out or "").startswith("publish KILLED"):
                measure_cost(st, "publish", max(took, beat_cost(st, "publish")))
        else:
            st.pop("publish_starved", None)
            if out == "pushed" or (out or "").endswith("; pushed"):
                measure_cost(st, "publish", took)
        if out is not None:
            journal(root, {"at": iso(now), "do": "publish", "result": out})
        # the next tick retries a failed publish by itself; one that stays failed is a stuck clone. Each publish
        # the tick tried says one of these. None is nothing unpublished on the shard: the stopped commit reached
        # origin another way (the RUNNER ingest pushes in this clone), so the clone is level and not stuck
        # (RIMMANDRAKE_CLEAR_PUBLISH_STUCK_ON_LEVEL_SHARD: two kills 37 min apart rang publish-20261117143919)
        if out is None or out == "pushed" or out.endswith("; pushed"):
            st.pop("publish_fail_since", None)
        elif out:
            st.setdefault("publish_fail_since", now)
        stuck = now - st.get("publish_fail_since", now) >= sch.get("publish_stuck_s", 1800)
        # a young lock (ingest.py says "under N s: another git may be running") is traffic the next tick retries,
        # not a jam; one that persists trips publish_stuck_s (PUBLISH_ALARM_HARDEN_FRESH_LOCK_IS_TRAFFIC)
        # a publish that waited out another git's lock and then pushed is a success (RIMMANDRAKE_QUIET_LOCK_ALARM_ON_A_PUSH_THAT_WAITED)
        pushed = out == "pushed" or (out or "").endswith("; pushed")
        jam = "index.lock" in (out or "") and "another git may be running" not in out and not pushed
        if out and (jam or stuck):    # a stuck lock silently stops all publishing (review S, F3)
            key = "publish:index_lock" if jam else "publish:stuck"
            if now - st["alarms"].get(key, -1e18) >= sch.get("alarm_every_s", 6 * 3600):
                st["alarms"][key] = now
                signal_alarm(sch, st, key, "ledger publish: " + out, now)
                al = dict(do="alarm", kind=key, at=iso(now), note=True, result="raised",
                          why="ledger publish: " + out)
                al["conductor"] = do_conductor(sch, dict(al, raise_first="Ledger publishing is stuck."), now)
                # routed like every other note: never raw onto a token-blind item (night review N4)
                item, text = route_note(sch, sch.get("alarm_item"), "dispatcher alarm: " + al["why"])
                if item and ledger_ok and time.time() < deadline:
                    try:
                        ok, o2 = do_note(item, text)
                        al["ledger"] = "noted" if ok else "note failed: " + o2
                    except Exception as e:  # noqa: BLE001
                        al["ledger"] = "note failed: %s" % str(e)
                journal(root, al)

    # RIMMANDRAKE_RESERVE_PUBLISH_BEAT_STARVED_THIRD_STUCK_ALARM: a publish failing for half of publish_stuck_s goes
    # FIRST in a beat, before any act (role launches and notes spent the beat three times, 2026-11-15/16, and the
    # starved publish tripped publish:stuck). This beat's own notes then wait for the next beat's publish.
    published_early = bool(apply and ledger_ok and sch.get("publish") and beat and early_publish_due(sch, st, now))
    if published_early:
        publish_step(0)
    book_busy = False       # role_cause_attach: the cause book was busy once this tick
    try:
        for i, a in enumerate(actions):
            if apply and fence is not None and not fence("act %d (%s)" % (i, a.get("do"))):
                raise Fenced("fenced before act %d (%s): the metronome generation moved on" % (i, a.get("do")))
            if beat and a.get("do") in BEAT_DEFERRABLE and "result" not in a and time.time() >= act_deadline:
                deferred.append(a)
                continue
            res = None
            started = []      # role_launch: the run record, once it exists (a raise after that may have started it)
            stamped = False
            if a["do"] == "alarm":
                last = st["alarms"].get(a["kind"])
                # a carried alarm (carry_acts) was decided by a tick cut before it was told: its own stamp, left by that
                # tick, must not rate-limit it away
                limited = last is not None and now - last < sch.get("alarm_every_s", 6 * 3600) and not a.get("carried_from")
                worse = alarm_worse(sch, st, a) if limited else None
                if limited and not worse:
                    a["note"] = False
                    res = "repeat alarm (rate-limited)"
                else:
                    if worse:
                        a["worse"] = worse
                        a["why"] = "WORSE, inside the repeat window (%s): %s" % (worse, a.get("why"))
                    st["alarms"][a["kind"]] = now
                    stamped = True
            if a["do"] in SR.DOES:
                try:
                    if a["do"] == "restart_request" and sr_apply(sch, apply):
                        do_persist()     # pending on disk BEFORE the request file is consumed: a tick killed between them
                                         # must not forget the restart (Codex closeout review #1)
                    res = SR.execute(a, sch, st, sr_apply(sch, apply), now, fx.get("seat_restart"))
                except Exception as e:  # noqa: BLE001 - the state save must still run
                    res = "FAILED: %s: %s" % (type(e).__name__, str(e))
                    rs = (st.get("seat_restart") or {}).get(a.get("seat")) or {}
                    rs["alarm_pending"] = "seat restart %s of %s raised: %s" % (a["do"], a.get("seat"), res)
            elif apply:
                try:     # one failing side effect must not skip the rest, nor the state save that holds the caps
                    if a["do"] == "alarm" and a.get("phone") and res is None:     # not on a rate-limited repeat
                        a["phoned"] = phone_safe(fx.get("phone", LW.phone), a["phone"])
                    if a["do"] == "alarm" and a.get("conductor_log") and res is None:
                        res = do_conductor(sch, a, now)       # not when rate-limited (res already says so)
                    if a["do"] == "login_switch":
                        # PAUSE and the owner's HOLD again, now: decide() read them before the ingest.lock wait
                        block = LW.switch_block(LW.config(sch), do_paused())
                        if block:
                            res = "held at release: %s" % block
                            LW.give_back(st, a)
                        else:
                            a["released"] = True
                            res = LW.run_switch(dict(a, epoch=now), fx.get("login_switch"))
                            if res.startswith("FAILED"):
                                LW.switch_failed(st)
                            if a.get("conductor_log"):
                                res = "%s; %s" % (res, do_conductor(sch, a, now))
                    elif a["do"] == "incident":
                        try:
                            res = incident_execute(a, sch, st, root, now, fx.get("incident_ring", ring), do_conductor,
                                                   fx.get("incident_file", ledger_structural) if ledger_ok and time.time() < deadline else None)
                        except Exception as e:  # noqa: BLE001 - said by the next tick; the deadman reads incidents.json's age
                            st["incident_failed"] = res = "FAILED: %s: %s" % (type(e).__name__, str(e))
                    elif a["do"] == "unit_repair":
                        paused = do_paused()
                        if paused:
                            res = "held at release: PAUSE (%s)" % paused
                            SW.give_back(st, a)
                        else:
                            res = SW.repair(a, fx.get("unit_repair"))
                    elif a["do"] == "login_poke":
                        # never held by PAUSE: PAUSE stops the pipeline, and the Conductor window is the owner's, not
                        # the pipeline's (RIMMANDRAKE_RESCUE_STRANDED_CONDUCTOR_CLOUDFLARE_SAID_LOGIN)
                        a["released"] = True
                        try:
                            res = fx.get("login_poke", LW.poke)(a)
                        except Exception as e:  # noqa: BLE001 - said in the journal; the alarm follows poke_wait_s
                            res = "FAILED: %s: %s" % (type(e).__name__, e)
                        if a.get("phone"):
                            row = dict(a["phone"], title=a["phone"]["title"].replace(
                                "has been poked", "could not be poked (%s)" % res[:80])) if res.startswith("FAILED") else a["phone"]
                            a["phoned"] = phone_safe(fx.get("phone", LW.phone), row)
                        if a.get("conductor_log"):
                            res = "%s; %s" % (res, do_conductor(sch, a, now))
                    elif a["do"] == "login_rescue":
                        paused = do_paused()
                        if paused:
                            res = "held at release: PAUSE (%s)" % paused
                            LW.give_back(st, a)
                        else:
                            a["released"] = True
                            try:
                                res = LW.write_rescue(a)
                            except OSError as e:
                                res = "FAILED: %s" % e
                                LW.give_back(st, a, spent=True)
                    elif a["do"] == "ring":
                        # PAUSE again, now: decide() read it before the ingest.lock wait (review dispatcher-full #8)
                        paused = do_paused()
                        if paused:
                            res = "held at release: PAUSE (%s)" % paused
                            unring(st, a, now)
                        else:
                            seat = a["seat"]
                            pend = (st.get("seats", {}).get(seat) or {}).get("ring")
                            clone = ((sch.get("seats") or {}).get(seat) or {}).get("clone")
                            baseline = None
                            if clone and pend and pend.get("ring_id") == a["ring_id"]:
                                try:
                                    baseline = seat_events_since(clone, seat, iso(now - 1))
                                except OSError as e:
                                    a["handoff_cursor"] = "unreadable (%s)" % type(e).__name__
                            a["released"] = True     # from here on it may be in the inbox: never given back
                            do_ring(root, seat, a["ring_id"], a["message"], a.get("session_id"))
                            res = "rung"
                            # decide() stamped the tick's start; a lease taken in the lock wait before this write read as
                            # the ring's hand-off (RUNG_AT_STAMPED_BEFORE_LOCK_WAIT).
                            # The live tick passes its real clock (ring_clock), so observation time counts too.
                            # A simulated clock (a selftest's) moves only past a second: under rung_iso's grain.
                            at = max(now, ring_clock()) if ring_clock else now + time.time() - began
                            if pend and pend.get("ring_id") == a["ring_id"]:
                                if at > now if ring_clock else at - now >= 1:
                                    pend["rung_at"] = at
                                    pend["rung_iso"] = iso(at)
                                if baseline is not None:
                                    pend["same_second_before"] = [event_digest(ev) for ev in baseline
                                                                  if CC.ledger_ts(ev) == pend["rung_iso"]]
                    elif a["do"] == "withdraw":
                        w = withdraw_reading(do_withdraw(root, a["seat"], a["ring_id"]))
                        res = "%s: %s" % (w["outcome"], w.get("why") or "")
                        ss = st["seats"].setdefault(a["seat"], {})
                        if a.get("pending") and not ss.get("ring"):
                            if w["outcome"] == "consumed" and a["seat"] in (sch.get("seats") or {}):
                                # the doorbell took it between decide and here: it WAS delivered — keep verifying it
                                # instead of ringing a second time (review r2 #4: evidence by ring id)
                                ss["ring"] = dict(a["pending"], consumed_at=w.get("consumed_at") or now)
                                # a give-up decided on this same ring is false: delivered after all (night review N6)
                                for g in actions:
                                    if g.get("do") == "alarm" and g.get("kind") == "undelivered:" + a["seat"] \
                                            and "result" not in g:
                                        g.update(do="skip", note=False, why="give-up withdrawn: ring %s was consumed "
                                                 "after all (%s)" % (a["ring_id"], g.get("why")))
                                        if ss.get("cooldown_until") == now + sch["cooldown_s"]:
                                            ss.pop("cooldown_until")
                            elif w["outcome"] in ("failed", "unknown"):
                                # it may still wake the seat: kept pending, so the next tick withdraws it again
                                ss["ring"] = dict(a["pending"])
                                actions.append(dict(
                                    do="alarm", kind="withdraw_failed:" + a["seat"], at=iso(now), note=True,
                                    seat=a["seat"], ticket=a["pending"].get("ticket"),
                                    why="ring %s to %s NOT withdrawn (%s): kept pending, withdrawn again next tick"
                                    % (a["ring_id"], a["seat"], w.get("why") or w["outcome"])))
                    elif a["do"] == "recover":
                        # PAUSE again, now, like a ring and a launch: decide() read it before the ingest.lock wait
                        paused = do_paused()
                        if paused:
                            res = "held at release: PAUSE (%s)" % paused
                            unrecover(st, a, now)
                        else:
                            cfg = dict(sch["seats"][a["seat"]], seat=a["seat"])
                            a["released"] = True
                            ok, out = do_recover(cfg, a["session_id"], a["message"])
                            res = ("started: " if ok else "failed: ") + out
                            rv = st["seats"][a["seat"]].setdefault("recover", {"at": now})
                            rv["out"] = out
                            import detached_helper as DH
                            if DH.started_fresh(out):       # a new session: any window of the seat proves the recover
                                rv["session_id"] = None
                    elif a["do"] == "role_launch":
                        role = RL.launch_role(next(r for r in sch["roles"] if isinstance(r, dict) and r.get("name") == a["role"]), a)
                        # the off switch and PAUSE again, now: decide() read them before the ingest.lock wait
                        off = do_off(RL.wsl_path(role.get("off_file") or ""))
                        paused = do_paused()
                        if off is not None or paused or not role.get("enabled"):
                            res = "held at launch: %s" % (
                                ("PAUSE (%s)" % paused) if paused else ("off switch %s (%s)" % (
                                    role.get("off_file"), off or "no reason given")) if off is not None
                                else "role no longer enabled")
                            a["why"] = "%s — NOT LAUNCHED, %s" % (a["why"], res)
                            if a.get("blind"):     # the ledger note says what happened, never "launched" (V4);
                                # a fixed outcome only: the PAUSE/off reason stays in `why` (dispatcher-full #2)
                                a["blind"] = dict(a["blind"], outcome="held_pause" if paused else "held_off"
                                                  if off is not None else "held_disabled")
                            # the slot/event stays due: decide gave it up for a launch that did not happen (U, N6)
                            RL.unlaunch(st.setdefault("roles", {}).setdefault(a["role"], {}), a["unit"])
                        else:
                            # the role clone's prep (made if missing, levelled) runs BEFORE the run record: a beat cut
                            # in it (a fetch in role_clones.level: 2026-11-21 09:07Z, 09:35Z) is a launch that never
                            # started, given back by unreserve, never a tracked run read "no result file" later
                            # (RIMMANDRAKE_TRACE_DESIGNER_ROLE_CLONE_VANISHED_OPERATIONS_FAILS). A selftest's fake
                            # role_launch gets no real prep unless it passes its own role_prepare.
                            if "role_prepare" in fx or "role_launch" not in fx:
                                role = dict(role, _prepared=fx.get("role_prepare", RL.prepare_clone)(role))
                            refused_early = bool((role.get("_prepared") or {}).get("refused"))
                            # the run is recorded BEFORE systemd-run: a raise after the unit started (a timeout, a
                            # failed MainPID query) must not leave a launched role untracked (review round Q 4)
                            out_p, err_p = RL.run_paths(root, a["unit"])
                            runs = st.setdefault("roles", {}).setdefault(a["role"], {}).setdefault("runs", [])
                            # the scope and the marker are known before systemd-run and persisted with the run:
                            # supervise stops and verifies exactly these (review dispatcher-full #1)
                            seat = a.get("seat") or role.get("seat")
                            run = dict(out=out_p, err=err_p, scope=RL.role_scope(seat, a["unit"]), marker=a["unit"],
                                       unit=a["unit"], at=now, day=RL.day_of(now),
                                       boot=driver_lock.current_boot_id(),     # a reboot ends the run: RL.ended
                                       mode=a["mode"], budget=a["budget"], slot=a["slot"],
                                       item=a["ticket"], seat=seat, runner=role.get("runner", "claude"),
                                       run_max_s=a.get("run_max_s"), state="running", tokens=None,
                                       # the alarm items an alarm run works, for a reader of runs.json
                                       **({"seen": list(a["seen"])} if a.get("seen") else {}),
                                       # the act record it owes, read at its end (act_record.py): its kind, and for
                                       # the scheduled check the Conductor log's size now (a resume carries its first)
                                       **({"act_kind": a["act_kind"]} if a.get("act_kind") else {}),
                                       **AR.launch_marks(a.get("act_kind"), conductor_log_path(sch), a.get("log_at")),
                                       # a resume (role_launch.resume_due): its chain, so a resumed death counts on
                                       **({"resume_of": a["resume_of"], "resume_n": a.get("resume_n"),
                                           "resume_error": a.get("resume_error")}
                                          if a.get("resume_of") else {}))
                            runs.append(run)
                            started.append(run)
                            do_persist()     # on disk BEFORE systemd-run (with decide's slot mark): review round R, A
                            rs = st["roles"][a["role"]]
                            ok, out, planned = False, "launch raised", False
                            try:
                                ok, out, rec = do_launch(role, a["unit"], a["message"], root, claude_exe())
                                # a deliberate control OFF (pipe off|stop, a pause) refused it: a planned hold like
                                # the off switch above, never a failure or an alarm
                                # (RIMMANDRAKE_SEPARATE_CONTROL_OFF_FROM_LAUNCH_FAILED_180_ALARMS)
                                # a missing role clone being made (role_clones.MAKING) is the same planned hold
                                planned = not ok and (str(out).startswith("REFUSED by control:")
                                                      or str(out).startswith(role_clones.MAKING))
                                res = ("launched: " if ok else "held at launch: " if planned else "failed: ") + out
                                if ok:
                                    # the scope and marker recorded above stay authoritative
                                    run.update({k: v for k, v in (rec or {}).items() if k not in ("scope", "marker")})
                                    # kept on the run: an auth death gives it back (login_watch)
                                    run["consumed"] = rs.pop("pending_launch", None)
                                else:
                                    runs.remove(run)            # systemd-run said no: nothing started
                                    a["why"] = "%s — %s: %s" % (a["why"], "NOT LAUNCHED, held at launch" if planned
                                                                else "LAUNCH FAILED", out)
                            except Exception as e:  # noqa: BLE001 - the run stays tracked: it may have started
                                out = "%s: %s" % (type(e).__name__, str(e))
                                raise
                            finally:
                                if planned:
                                    # noted once per slot; the slot/event stays due and the next tick asks again
                                    if a.get("blind"):
                                        a["blind"] = dict(a["blind"], outcome="held_control")
                                    if rs.get("held_control_key") == a["slot"]:
                                        a["note"] = False
                                    rs["held_control_key"] = a["slot"]
                                    RL.unlaunch(rs, a["unit"])
                                elif not ok:
                                    # the note says the true outcome (review V, V4); a retry of the same job that
                                    # fails again is noted once: the journal and the rate-limited alarm keep the rest
                                    failed_before = rs.get("launch_failed_key") == a["slot"]
                                    rs["launch_failed_key"] = a["slot"]
                                    if a.get("blind"):     # fixed outcome; the error text stays in `why`
                                        a["blind"] = dict(a["blind"], outcome="launch_failed" if run not in runs
                                                          else "launch_unknown")
                                    if failed_before:
                                        a["note"] = False
                                    # a failed launch is never silent (review U, N6). systemd-run said no: the slot
                                    # or event is given back so the next tick retries it; a raise leaves the run
                                    # tracked (it may have started) and keeps the mark, so it is not launched twice.
                                    back = run not in runs and RL.unlaunch(rs, a["unit"])
                                    actions.append(launch_failed_action(a, out, back, iso(now)))
                                else:
                                    rs.pop("launch_failed_key", None)
                                    rs.pop("held_control_key", None)
                                do_persist()
                    elif a["do"] == "role_cause_attach":
                        # load-attach-save under the book's lock; a busy book keeps the attachment for the next tick.
                        # One Busy this tick owes the rest at once, and no wait outruns the tick's act/note deadline
                        left = (act_deadline if beat else deadline) - time.time() - 1.0
                        wait = min(RL.CAUSE_ATTACH_WAIT_S, left)
                        try:
                            if book_busy or wait <= 0:
                                raise RL.cause_busy()("book busy earlier this tick" if book_busy
                                                      else "no time left in the tick to wait for the book")
                            got = do_attach(a["key"], a.get("said"), a.get("at_s") if a.get("at_s") is not None
                                            else now, wait_s=wait)
                            RL.settle_cause_owed(st, a)
                            res = "attached to cause %s" % a["key"] if got else "no live cause record %s" % a["key"]
                            if not got:
                                actions.append(dict(
                                    do="alarm", kind="role:%s:cause_attach" % a.get("role"), at=iso(now), note=True,
                                    ticket=a.get("ticket"), role=a.get("role"),
                                    why="role %s: cause %s closed before its attach: alarm stands for Operations to "
                                        "file once" % (a.get("role"), a["key"])))
                        except RL.cause_busy() as e:
                            book_busy = True
                            dropped = RL.owe_cause_attach(st, a)
                            res = "deferred: %s; retried next tick%s" % (e, "; the oldest owed attach (%s) dropped"
                                                                        % dropped.get("key") if dropped else "")
                        except Exception as e:  # noqa: BLE001 - said and not retried (an unreadable book stays so)
                            res = "error: %s: %s" % (type(e).__name__, str(e))
                            RL.settle_cause_owed(st, a)
                            actions.append(dict(
                                do="alarm", kind="role:%s:cause_attach" % a.get("role"), at=iso(now), note=True,
                                ticket=a.get("ticket"), role=a.get("role"),
                                why="role %s: attach to cause %s FAILED, not retried: %s" % (
                                    a.get("role"), a["key"], res)))
                    elif a["do"] == "role_stop":
                        res = do_stop(a["unit"], a.get("scope"), seat=a.get("seat"), unit_gone=a.get("unit_gone", False),
                                      marker=a.get("marker"), force=a.get("force", False), since=a.get("since"))
                except Exception as e:  # noqa: BLE001
                    res = "error: %s: %s" % (type(e).__name__, str(e))
                    if a["do"] == "role_launch" and not started:
                        # raised before any run existed (role gone from the schedule, off/PAUSE read, run_paths):
                        # nothing can have started, so the reservation is given back and the note says so, never
                        # "launched" (review r2 #5)
                        rs = (st.get("roles") or {}).get(a.get("role"))
                        try:     # the give-back itself must not escape execute and skip the remaining actions
                            back = isinstance(rs, dict) and RL.unlaunch(rs, a.get("unit"))
                        except Exception as e2:  # noqa: BLE001
                            back = False
                            res += "; give-back raised %s" % type(e2).__name__
                        a["why"] = "%s — NOT LAUNCHED, %s" % (a.get("why") or "", res)
                        if a.get("blind"):
                            a["blind"] = dict(a["blind"], outcome="launch_failed")
                        actions.append(dict(
                            do="alarm", kind="role:%s:launch_failed" % a.get("role"), at=iso(now), note=True,
                            ticket=a.get("ticket"), role=a.get("role"),
                            why="role %s launch FAILED before its run existed (unit %s): %s; %s" % (
                                a.get("role"), a.get("unit"), res, "its slot/event stays due and is retried"
                                if back else "no reservation to give back")))
                if a.get("note") and sch.get("ledger_notes"):
                    who = (a["do"], a.get("seat") or a.get("role") or "")
                    item, text = route_note(sch, SR.note_item(a.get("ticket")) or sch.get("alarm_item"),
                                            "dispatcher %s %s: %s" % (
                        who + (a.get("evidence") or a.get("why") or a.get("ring_id") or "",)),
                        blind_text=RL.blind_note(a.get("blind")))
                    if item and item != (a.get("ticket") or sch.get("alarm_item")):
                        a["noted_on"] = item
                    if not item:
                        if a.get("ticket") or sch.get("alarm_item"):
                            a["ledger"] = "not noted: token values on a token-blind item and no token_notes_item"
                    elif not ledger_ok:
                        a["ledger"] = "not noted: ingest.lock busy (the journal holds it)"
                    elif time.time() >= deadline or (beat and deadline - time.time() < beat_cost(st, "note") + (
                            beat_cost(st, "publish") if st.get("publish_starved") else 0.0)):
                        a["ledger"] = "not noted: tick budget spent (the journal holds it)"
                    else:
                        t0 = time.time()
                        try:
                            ok, out = do_note(item, text)
                        except Exception as e:  # noqa: BLE001 - a rimflow timeout
                            ok, out = False, "%s: %s" % (type(e).__name__, str(e))
                        took = time.time() - t0
                        timing["notes"] = round(timing.get("notes", 0.0) + took, 3)
                        timing["notes_n"] = timing.get("notes_n", 0) + 1
                        if ok or not str(out).startswith("TimeoutExpired"):
                            measure_cost(st, "note", took)
                        else:           # killed at the deadline: it took at least that long
                            measure_cost(st, "note", max(took, beat_cost(st, "note")))
                        notes += ok
                        a["ledger"] = "noted" if ok else "note failed: " + out
            if stamped:      # a stamp means somebody was told: an alarm no destination took is retried next tick
                told = a.get("ledger") == "noted" or (a.get("conductor_log") and str(res).startswith("conductor log appended"))
                if not told and (a.get("ledger") or a.get("conductor_log")):
                    st["alarms"].pop(a["kind"], None) if last is None else st["alarms"].update({a["kind"]: last})
            if stamped and apply and a["kind"] in st["alarms"]:
                signal_alarm(sch, st, a["kind"], a.get("why"), now)
            if stamped and st["alarms"].get(a["kind"]) == now and (a.get("severity") is not None or a.get("impact") is not None):
                st.setdefault("alarm_told", {})[a["kind"]] = {"severity": a.get("severity"), "impact": a.get("impact")}
            if a["do"] == "incident" and not a["rows"] and not a["rings"] and res in (None, "stamped"):
                continue        # the snapshot stamp of a quiet tick is not a journal line
            a["result"] = res if apply else ("DRY: " + (res or "would %s" % a["do"]))
            journal(root, dict(a, message=None, pending=None) if a.get("message") or a.get("pending") else a)
            a["journalled"] = True      # carry_acts' proof the act was said (a raise in journal leaves it carried)
        if deferred:
            # given back exactly as a killed tick gives back (tick's except): the next beat decides them again
            back = unreleased(st, deferred, now)
            for a in deferred:
                rs = (st.get("roles") or {}).get(a.get("role")) if a.get("do") == "role_launch" else None
                if isinstance(rs, dict) and RL.unlaunch(rs, a.get("unit")):
                    back.append(a.get("unit"))
            rec = {"at": iso(now), "do": "deferred", "why": "beat deadline: %d act(s) not started (%s); given back: %s"
                   % (len(deferred), ", ".join(sorted({str(x.get("do")) for x in deferred})), ", ".join(back) or "none")}
            journal(root, rec)
            actions.append(rec)
        if apply and ledger_ok and sch.get("publish") and not published_early:
            publish_step(notes)
    finally:
        if lk is not None:
            lk.close()
    return actions


def unring(st, a, now):
    """Give back a ring decide() made that was never released (PAUSE at release, a tick that raised first): no
    pending ring to verify, no wake on the caps, the stall clock and any backoff resume where they were."""
    ss = st["seats"].setdefault(a["seat"], {})
    if (ss.get("ring") or {}).get("ring_id") == a["ring_id"]:
        ss.pop("ring")          # never written: nothing to verify, nothing in the inbox
    st["wakes"] = [w for w in st["wakes"] if not (w["seat"] == a["seat"] and w["at"] == now)]
    if a.get("idle_since") is not None:
        ss["idle_since"] = a["idle_since"]
    ss.update(a.get("backoff") or {})


def unrecover(st, a, now):
    """Give back a recover decide() made that was never started: no recover to verify, no entry on the cap."""
    ss = st["seats"].setdefault(a["seat"], {})
    if (ss.get("recover") or {}).get("at") == now:
        ss.pop("recover")
    st["recovers"] = [r for r in st["recovers"] if not (r["seat"] == a["seat"] and r["at"] == now)]
    if (st.get("lives") or {}).get(a["seat"]):
        RLD.unraise(st["lives"][a["seat"]], now)


def phone_safe(send, row):
    """A phone push never stops a release: -> what it did, for the journal."""
    try:
        return "sent" if send(row) else "not sent (off, or this key already went)"
    except Exception as e:  # noqa: BLE001
        return "FAILED: %s: %s" % (type(e).__name__, e)


# RIMMANDRAKE_TRACE_ROLE_RUN_LOST_DONE_STRANDING_NOW_CAUGHT: the observe step holds decide, and decide harvests runs
# first (supervise_roles). A step cut or a raise after a harvest kept its state effects (the run marked done, stage.json
# advanced, a chain asked) but its acts were never executed or journalled: DesignerCodex rm-role-designercodex-1794846919
# on Cauldron ended 2026-11-16T16:43Z, the 16:45:42Z tick's observe was cut, and no role_done, role_stage or chain_cap
# line was ever written. These acts record what happened, once; nothing re-derives them, so they are carried in state
# and the next tick executes them first. (A launch, ring or stop is given back instead and decided again.) Delivery is
# at least once: a tick killed after it journalled a carried act but before it saved state runs it again (a second
# journal line), which is the cheaper failure than the lost record. Nothing is trimmed: a carry that grows means every
# tick is cut, which beat_starved already alarms.
CARRY_DOES = ("role_done", "role_stage", "role_hold", "role_cause_attach")


def carry_acts(st, acts, now):
    """Keep the cut or raised tick's unexecuted harvest acts (CARRY_DOES, and role:* alarms) for the next tick. -> n."""
    mine = [a for a in acts or [] if isinstance(a, dict) and not a.get("journalled") and not a.get("carry_kept") and (
        a.get("do") in CARRY_DOES or (a.get("do") == "alarm" and str(a.get("kind") or "").startswith("role:")))]
    keep = [dict(a, carried_from=a.get("carried_from") or a.get("at") or iso(now)) for a in mine]
    for a in mine:          # a second cut in the same tick carries nothing twice
        a["carry_kept"] = True
    if keep:
        st["acts_carry"] = (st.get("acts_carry") or []) + keep
    return len(keep)


def take_carry(st):
    """The acts an earlier tick carried (carry_acts), for this tick to execute first; the state no longer holds them."""
    return [a for a in st.pop("acts_carry", None) or [] if isinstance(a, dict)]


def unsent_stops(st, acts):
    """A cut or raised tick: every role_stop supervise decided (and counted in the run's stop_tries) that never ran is
    given back, so stop_failed and the KILL escalation count only stops that were sent (2026-11-21: two cut observe
    steps counted two stops that never ran; stop_failed said "after 1 stop(s)" with none sent). -> what."""
    back = []
    for a in acts or []:
        if a.get("do") != "role_stop" or "result" in a or a.get("stop_given_back"):
            continue
        rs = (st.get("roles") or {}).get(a.get("role"))
        for run in (rs.get("runs") or []) if isinstance(rs, dict) else []:
            if isinstance(run, dict) and run.get("unit") == a.get("unit") and run.get("stop_tries"):
                run["stop_tries"] -= 1
                a["stop_given_back"] = True
                back.append("role_stop %s" % a.get("unit"))
                break
    return back


def unreleased(st, acts, now):
    """A tick that raised: give back every ring and recover decided but never released, and put back as pending every
    ring whose decided withdraw never ran (it may still be in the inbox: the next tick withdraws it). -> what."""
    back = []
    for a in acts or []:
        if a.get("do") == "withdraw" and a.get("pending") and "result" not in a:
            ss = st["seats"].setdefault(a["seat"], {})
            if not ss.get("ring"):
                ss["ring"] = dict(a["pending"])
                back.append("withdraw %s" % a["seat"])
            continue
        if a.get("do") in ("ring", "recover") and not a.get("released") and "result" not in a:
            (unring if a["do"] == "ring" else unrecover)(st, a, now)
            back.append("%s %s" % (a["do"], a["seat"]))
        elif a.get("do") in ("login_switch", "login_rescue", "login_poke") and not a.get("released") and "result" not in a:
            LW.give_back(st, a)
            back.append(a["do"])
    return back


def paused_now():
    """The PAUSE file's reason ('paused' when empty), or None."""
    p = os.path.join(doorbell.state_dir(), "PAUSE")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read().strip() or "paused"
    except OSError:
        return "paused (PAUSE unreadable)"


def window_live(name):
    """Is a standing window by this name running? -> (True|False|None, why). The seat detector the Dispatcher already
    uses (`claude agents --json`, matched by session name, find_session): no second one. None = unreadable."""
    ag = observe_agents()
    if ag.get("state") != "MEASURED":
        return None, ag.get("why", "claude agents unreadable")
    s = find_session(ag["sessions"], {"session_name": name})
    return (True, "session %s is %s" % (s.get("sessionId", "?"), s.get("status", "?"))) if s else (False, "")


def roles_obs_for(ro, apply):
    """The role observers a tick decides with: a dry tick (no --apply) moves no clone, so its idle-clone levelling
    (role_launch.level_idle_clone) syncs nothing and reads as levelled."""
    return ro if apply else dict(ro, clone_sync=lambda clone: (True, "dry tick: no ./sync of %s" % clone))


def role_obs(sch):
    return {
        "ops": lambda: RL.read_ops(RL.ops_status_path(sch)),
        "account": RL.resolve_account,
        "unit_state": RL.unit_state,
        "unit_exit": RL.unit_exit,
        "fleet_stop_for": RL.fleet_stop_for_end,
        "result": RL.read_result,
        "conductor_log": lambda: conductor_log_path(sch),
        "transcript": RL.transcript_usage,
        "off": RL.off_switch,
        "scope": RL.scope_of,
        "procs": RL.procs_of,
        "boot": driver_lock.current_boot_id,
        "lent": lambda: AP.load_lent(sch.get("account_pick") or {}),
        "window_live": window_live,
    }


TS_SKIPS_KEEP = 200     # the seen set of journalled bad-ts events is capped, never evicted (review night r6)


def _skip_journal(root, st=None):
    """on_skip hook: journal each (seat, event id, ts) ONCE. The seen set lives in state["ts_skips"] (key -> epoch),
    saved with the rest of the state, capped at TS_SKIPS_KEEP (then one overflow line per seat, state["ts_skips_full"]).
    Without st there is no memory (journals every time)."""
    def skip(rec):
        seen = st.setdefault("ts_skips", {}) if st is not None else None
        key = "%s|%s|%s" % (rec.get("seat"), rec.get("id"), rec.get("ts"))
        do = "ledger_ts_skipped"
        if seen is not None:
            if key in seen:
                return
            if len(seen) >= TS_SKIPS_KEEP:
                # full: never evict -- an evicting set cycles through a fixed backlog larger than itself and journals
                # all of it again on every scan (review night r6). One overflow line per seat, then silence.
                full = st.setdefault("ts_skips_full", [])
                if rec.get("seat") in full:
                    return
                full.append(rec.get("seat"))
                do = "ledger_ts_skipped_overflow"
            else:
                seen[key] = time.time()
        try:
            journal(root, dict(rec, do=do, at=iso(time.time()),
                               **({"note": "seen set full (%d): further bad-ts events of this seat are not journalled"
                                           % TS_SKIPS_KEEP} if do.endswith("overflow") else {})))
        except OSError:
            pass
    return skip


def long_helpers_obs(now=None):
    """The Conductor window's running helpers with their age: slot_allocator.running_helpers over the bench project,
    start = _first_ts of each helper transcript."""
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import slot_allocator as SA
    now = now or time.time()
    rules = SA.load_rules()
    out = []
    for h in SA.running_helpers([SA.projects_dir() / SA.SEAT_PROJECT["BENCH"]], now, rules):
        t0 = SA._first_ts(h["path"])
        if t0:
            out.append({"id": h["id"], "age_s": now - t0})
    return out


def helper_receipts_obs(sch):
    """Read the dead windows of every seat's clone -> [{seat, session, line}] of the open receipts."""
    import helper_receipts as HR
    out, clones = [], set()
    for seat, cfg in sorted(SR.config(sch).items()):
        clone = cfg.get("clone") or REPO
        if clone not in clones:          # a clone shared by two seats has one project and is read once
            clones.add(clone)
            HR.collect(seat, clone)
        out += [{"seat": seat, "session": r["session"], "line": HR.one_line(r)} for r in HR.open_receipts(seat)]
    HR.stamp(SR.config(sch))
    return out


def login_obs(sch):
    """login_watch's readings. account() -> (live account or None, lent accounts); neither may stop a probe."""
    cfg = LW.config(sch)
    if not cfg["enabled"]:
        return None

    def account():
        try:
            ro = role_obs(sch) or {}
            live = ro["account"]() if ro.get("account") else None
            live = live.get("account") if isinstance(live, dict) else live
            live = live or (account_route().read_route() or {}).get("account")      # a dead route login reads as none
            rule = sch.get("account_pick") or {}
            lent = AP.load_lent(rule)[0]
            return live, AP.lent_set(lent) if lent is not None else None
        except Exception:  # noqa: BLE001 - the alarm says UNMEASURED; nothing may be picked on an unknown reading
            return None, None

    def account_route():
        utils = os.path.join(os.path.dirname(HERE), "Utils")
        if utils not in sys.path:
            sys.path.append(utils)
        import account_route as AR
        return AR
    got = {}

    def stores():
        if "rows" not in got:
            got["rows"] = account_route().stores()
        return got["rows"]

    def read(store):
        ok, why = LW.probe(claude_exe(), cfg["probe_timeout_s"], store["dir"])
        if ok and store["dir"] and store["account"]:    # `auth status` reads a file: only a use shows a refused refresh
            works, cause = account_route().login_answers(store["account"])
            if works is False:
                return False, cause
        return ok, why

    def others():
        return [dict(s, account=s["account"] or "~/.claude", reading=read(s)) for s in stores() if not s["route"]]
    return {"probe": lambda: read(stores()[0]), "others": others, "account": account,
            "deadlines": lambda: LW.login_deadlines(cfg["vault_root"]),
            "host_deadlines": LW.host_login_deadlines,
            "stranded": lambda sessions: LW.stranded(sch, cfg, sessions, time.time())}


def signal_obs(sch):
    cfg = SW.config(sch)
    if not cfg["enabled"]:
        return None
    return {"units": SW.read_units, "alarms": lambda: SW.read_json(cfg, "alarms.json"),
            "flags": lambda: SW.read_json(cfg, "flags.json"), "sanity": lambda: SW.read_sanity(cfg)}


def incident_obs(sch):
    cache = {}

    def events():
        if "e" not in cache:
            try:
                cache["e"] = RL.read_ledger()["events"]
            except Exception:  # noqa: BLE001 - no reading of the items: no ack by action this tick
                cache["e"] = []
        return cache["e"]
    def handoffs():
        try:
            return IN._handoff_mod().read_events(IN.handoff_journal_path())
        except Exception:  # noqa: BLE001 - unreadable journal: do not block incident step
            return []
    return {"rows": IN.read_rows, "table": IN.load_table, "status": lambda: RL.read_ops(RL.ops_status_path(sch)),
            "events": events, "handoffs": handoffs}


def default_obs(sch, root, st=None):
    seats = sch.get("seats") or {}
    return {
        "paused": paused_now(),
        "agents": observe_agents(),
        "peek": lambda seat: peek_ticket(seats[seat]["clone"], seat),
        "events": lambda seat, since: seat_events_since(seats[seat]["clone"], seat, since, on_skip=_skip_journal(root, st)),
        "consumed": lambda seat, rid: consumed_ring(doorbell.state_dir(), seat, rid),
        "armed": lambda seat: doorbell._read_json(doorbell.armed_path(seat)),
        "alive": pid_alive,
        "long_helpers": long_helpers_obs,
        "helper_receipts": lambda: helper_receipts_obs(sch),
        "roles": role_obs(sch),
        "fleet_stop": RL.active_fleet_stop,
        "seat_restart": SR.default_obs(sch, seat_events_since) if SR.config(sch) else None,
        "login": login_obs(sch),
        "raise": dict(RLD.default_obs(sch, root), old_alive=pid_alive),
        "signals": signal_obs(sch),
        "incident": incident_obs(sch),
    }


def unreserve(st):
    """Roll back every role launch decided but never started (a pending_launch whose unit has no run on record).
    -> the units given back."""
    back = []
    for rs in (st.get("roles") or {}).values():
        p = rs.get("pending_launch") if isinstance(rs, dict) else None
        if isinstance(p, dict) and not any(r.get("unit") == p.get("unit") for r in rs.get("runs") or []):
            if RL.unlaunch(rs, p.get("unit")):
                back.append(p.get("unit"))
    return back


# ---------------------------------------------------------------- the run registry (review r2 #2)
# Every save of state.json also writes runs.json: the role runs still `running`, by role. It is what a tick
# supervises when state.json is unreadable (the runs must not go unwatched while the owner repairs the state), what
# a dry-run tick reads to say live runs are unsupervised, and what `stop-runs` stops before a rollback.

def runs_path(root):
    return os.path.join(root, "runs.json")


def running_runs(st):
    return {name: {"runs": [r for r in rs.get("runs") or [] if isinstance(r, dict) and r.get("state") == "running"]}
            for name, rs in (st.get("roles") or {}).items() if isinstance(rs, dict)}


def save(st, root):
    """state.json, then the registry. The registry write never fails the state save."""
    dump(st, os.path.join(root, "state.json"))
    try:
        dump({"roles": running_runs(st), "saved_at": time.time()}, runs_path(root))
    except Exception:  # noqa: BLE001 - the next save retries; state.json above is the authority
        pass


def _registry_live(root):
    reg = load_registry(root)
    return sum(len(rs.get("runs") or []) for rs in (reg or {}).get("roles", {}).values() if isinstance(rs, dict))


def load_registry(root):
    """-> {"roles": {...}} or None when absent or unreadable."""
    reg = doorbell._read_json(runs_path(root))
    return reg if isinstance(reg, dict) and isinstance(reg.get("roles"), dict) else None


def supervise_registry(sch, root, apply, now, obs, fx, why):
    """state.json is unreadable: nothing is decided (no wakes, no launches), but the runs on the registry are
    supervised and stopped past run_max_s exactly as a normal tick would (review r2 #2). The registry is written
    back (stop_tries); state.json is left alone for the owner. -> the actions."""
    rec = {"at": iso(now), "do": "skip", "why": "state UNREADABLE or missing with live runs, no decisions (fix it; removing it changes nothing while the registry holds live runs): %s" % why}
    reg = load_registry(root)
    if reg is None:
        rec["why"] += ("; the run registry %s is unreadable too: live runs are bounded only by their scopes' own "
                       "RuntimeMaxSec" % runs_path(root))
        journal(root, rec)
        return [rec]
    stub = {"roles": reg["roles"], "alarms": reg.get("alarms") or {}, "seats": {}, "wakes": [], "recovers": []}
    acts = [rec]

    def act(**kw):
        kw.setdefault("at", iso(now))
        acts.append(kw)
    o = (obs or {}).get("roles") if obs else None
    RL.supervise_roles(sch, stub, o or role_obs(sch), now, act)
    rec["why"] += "; supervising %d run(s) from the registry" % sum(
        len(rs.get("runs") or []) for rs in stub["roles"].values() if isinstance(rs, dict))
    try:
        execute(acts, sch, stub, root, apply, now, fx)
    finally:
        dump({"roles": running_runs(stub), "alarms": stub["alarms"], "saved_at": time.time()}, runs_path(root))
    return acts


def live_runs_alarm(now):
    """A dry-run tick: the live root's registry still has running runs -> an alarm action (nothing supervises them
    from here: `dispatcher.py stop-runs` before switching to dry-run, review r2 #2), else None."""
    reg = load_registry(state_root(True))
    n = sum(len(rs.get("runs") or []) for rs in (reg or {}).get("roles", {}).values() if isinstance(rs, dict))
    if not n:
        return None
    return {"at": iso(now), "do": "alarm", "kind": "dry:live_runs_unsupervised", "note": False,
            "why": "dry-run tick: the live state has %d role run(s) still running that NO tick supervises now; "
                   "they end at their scope's RuntimeMaxSec at the latest. Stop them: dispatcher.py stop-runs" % n}


# budget: danger=a role run that does not end holds the rollback command; never reached in the 14 days to 2026-11-24; no record
# budget: of its run
def stop_runs(sch, wait_s=120, force_after_s=60, obs=None, clock=time.time, sleep=time.sleep, stopper=None):
    """Rollback helper: stop every LIVE role run on record (state.json, else the registry) and VERIFY each ended
    (unit and scope terminal, marker scan clean: role_launch.ended). TERM first, KILL after force_after_s. Writes
    no state (the next tick records the runs' ends). -> (all_ended, lines)."""
    root = state_root(True)
    os.makedirs(root, exist_ok=True)
    # Hold the live tick.lock for the whole snapshot + verification: an apply tick mid-launch could otherwise start a
    # run after the snapshot and "ALL ENDED" would be false (review r3 #1). The lock is released on return.
    lk = open(os.path.join(root, "tick.lock"), "w")
    t_lock = clock()
    while True:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if clock() - t_lock >= sch.get("tick_budget_s", 420) + 60:
                lk.close()
                return False, ["a tick holds %s past its budget: live runs UNMEASURED; retry, or list them: "
                               "systemctl --user list-units 'claude-seat-*-rm-role-*' 'rm-role-*'"
                               % os.path.join(root, "tick.lock")]
            sleep(2)
    try:
        return _stop_runs_locked(sch, root, wait_s, force_after_s, obs, clock, sleep, stopper)
    finally:
        lk.close()


def _stop_runs_locked(sch, root, wait_s, force_after_s, obs, clock, sleep, stopper):
    roles, blind = {}, []
    try:
        roles = dict(load_state(root).get("roles") or {})
    except StateUnreadable as e:
        blind.append("state: %s" % e)
    reg = load_registry(root)
    if reg is None and os.path.exists(runs_path(root)):
        blind.append("run registry %s unreadable" % runs_path(root))
    if blind and reg is None:     # blind: never "all ended" (list the scopes by hand)
        return False, ["%s: live runs UNMEASURED; list them: systemctl --user list-units "
                       "'claude-seat-*-rm-role-*' 'rm-role-*'" % "; ".join(blind)]
    # union of state and registry (review r3 #2): a run either one still lists as running is stopped and verified
    seen, runs = set(), []
    for src in (roles, (reg or {}).get("roles") or {}):
        for n, rs in sorted(src.items()):
            if not isinstance(rs, dict):
                continue
            for r in rs.get("runs") or []:
                if isinstance(r, dict) and r.get("state", "running") == "running" and r.get("unit") not in seen:
                    seen.add(r.get("unit"))
                    runs.append((n, r))
    o = obs or role_obs(sch)
    stopper = stopper or RL.stop
    lines, t0, forced = [], clock(), False
    left = list(runs)
    while True:
        still = []
        for name, r in left:
            u = o["unit_state"](r["unit"])
            v = RL.ended(r, u, o) if u in RL.TERMINAL else u
            if v not in RL.TERMINAL:
                still.append((name, r, v))
        for name, r, v in still:
            force = clock() - t0 >= force_after_s
            forced = forced or force
            lines.append("%s %s: %s -> stop%s: %s" % (name, r["unit"], v, " FORCED" if force else "", stopper(
                r["unit"], r.get("scope"), seat=r.get("seat"), unit_gone=v.startswith("unit "),
                marker=r.get("marker"), force=force, since=r.get("at"))))
        left = [(n, r) for n, r, _ in still]
        if not left or clock() - t0 >= wait_s:
            break
        sleep(5)
    for name, r in runs:
        lines.append("%s %s: %s" % (name, r["unit"], "STILL RUNNING" if (name, r) in left else "ENDED (verified)"))
    return not left, lines


def tick(sch, apply, obs=None, now=None, fx=None, still_owner=None, beat_end=None):
    """One tick. beat_end (epoch; default METRONOME_DEADLINE) bounds it inside a metronome beat; still_owner(what) is
    the metronome's ownership fence (Fenced when it says no)."""
    beat_end = beat_deadline() if beat_end is None else beat_end
    root = state_root(apply)
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "tick.lock"), "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return [{"do": "skip", "why": "a tick is already running"}]
        ring_clock = time.time if now is None else None   # a live tick's clock also stamps each ring's write (execute)
        now = time.time() if now is None else now
        try:
            st = load_state(root)
        except StateUnreadable as e:
            return supervise_registry(sch, root, apply, now, obs, fx, e)
        acts = take_carry(st)       # an earlier cut or raised tick's harvest acts: executed first (carry_acts)
        deadline = time.time() + sch.get("tick_budget_s", 420)      # real clock: the service timeout is real time
        act_deadline = None
        if beat_end is not None:
            deadline = min(deadline, beat_end - BEAT_END_RESERVE_S - BEAT_BUDGET_RESERVE_S)
            act_deadline = beat_end - BEAT_ACT_RESERVE_S
        st.setdefault("last_ok_tick", None)   # present (null) from the first tick: the dead-man reads it, never last_tick
        hard_end = beat_end - BEAT_HARD_RESERVE_S if beat_end is not None else None
        t_start, steps, o = time.time(), {}, {}

        def timed(step, t0):
            steps[step] = round(time.time() - t0, 3)

        def cut(e):
            # a step past its end: given back as a killed tick gives back, but the tick goes on and ends by itself
            steps[e.step] = "cut"
            back = unreserve(st) + unreleased(st, acts, now) + unsent_stops(st, acts)
            kept = carry_acts(st, acts, now)
            rec = {"at": iso(now), "do": "step_cut", "step": e.step, "where": cut_where(e),
                   "why": "%s ran past its end in the beat (%.1f s before the kill) and was cut; the next beat runs it "
                          "again; given back: %s%s" % (e.step, beat_end - time.time(), ", ".join(back) or "none",
                                                       "; %d harvest act(s) carried to the next tick" % kept
                                                       if kept else "")}
            journal(root, rec)
            acts.append(rec)
        try:
            try:
                with step_limit("observe", act_deadline):     # no act could start past act_deadline anyway
                    t0 = time.time()
                    o = obs or default_obs(sch, root, st)
                    timed("obs", t0)
                    t0 = time.time()
                    decide(sch, st, o, now, apply, out=acts)
                    timed("decide", t0)
                if not apply:
                    dry = live_runs_alarm(now)
                    if dry:
                        acts.append(dry)
                t0 = time.time()
                with step_limit("execute", hard_end):
                    execute(acts, sch, st, root, apply, now, fx, persist=lambda: save(st, root), deadline=deadline,
                            act_deadline=act_deadline, fence=still_owner, timing=steps,
                            **({"ring_clock": ring_clock} if ring_clock else {}))   # a selftest double of execute keeps its signature
                timed("execute", t0)
            except StepCut as e:
                cut(e)
            # the helper budget every seat's spawn hook reads (HELPER_BUDGET_MIGRATE_INTO_DISPATCHER); never raises
            try:
                t0 = time.time()
                # started only with BEAT_BUDGET_MIN_S left before its end (an end of 0 cuts it before it starts)
                hb_end = hard_end if hard_end is None or hard_end - t0 >= BEAT_BUDGET_MIN_S else 0.0
                with step_limit("helper_budget", hb_end):
                    bud = HB.tick_step(sch, st, root, now, journal=lambda rec: (
                        journal(root, rec), apply and signal_alarm(sch, st, rec["kind"], rec["why"], now)),
                        tell=(lambda rec: (fx or {}).get("conductor_log", conductor_log)(sch, rec, now)) if apply else None)
                timed("helper_budget", t0)
                if bud:
                    acts.append(bud)
            except StepCut as e:
                cut(e)
            if apply:
                # a reservation no executed launch accounted for is given back on a tick that worked too (r2 #5)
                back = unreserve(st)
                if back:
                    rec = {"at": iso(now), "do": "alarm", "kind": "tick:unreserved",
                           "why": "launches decided but never executed, given back: %s" % ", ".join(back)}
                    journal(root, rec)
                    acts.append(rec)
                    st["alarm_carry_unreserved"] = rec["why"]
            # a tick that WORKED: no raise, and not blind (PAUSE is the owner's choice, a working tick) — review Q 11
            starved = None
            if beat_end is not None and apply:
                if any(x.get("do") in ("deferred", "step_cut") for x in acts):
                    st["beat_deferred_streak"] = st.get("beat_deferred_streak", 0) + 1
                else:
                    st.pop("beat_deferred_streak", None)
                n = st.get("beat_deferred_streak", 0)
                if n >= BEAT_STARVED_AFTER:
                    starved = ("%d beats in a row deferred acts or cut a step at the beat deadline: the tick no longer "
                               "fits its phase" % n)
                    if now - st["alarms"].get("tick:beat_starved", -1e18) >= sch.get("alarm_every_s", 6 * 3600):
                        st["alarms"]["tick:beat_starved"] = now
                        signal_alarm(sch, st, "tick:beat_starved", starved, now)
                        rec = {"at": iso(now), "do": "alarm", "kind": "tick:beat_starved", "why": starved}
                        journal(root, rec)
                        acts.append(rec)
            if (o.get("paused") or agents_read(o.get("agents"))) and not starved:
                st["last_ok_tick"] = iso(now)
        except Fenced as e:
            # not a fault: the metronome moved on. Give back what was not started; no alarm (the metronome journals it)
            back = unreserve(st) + unreleased(st, acts, now) + unsent_stops(st, acts)
            carry_acts(st, acts, now)       # a harvest's acts (and any carried ones not yet run) wait for the next tick
            journal(root, {"at": iso(now), "do": "fenced", "why": "%s; given back: %s" % (e, ", ".join(back) or "none")})
            raise
        except BaseException as e:
            # a launch decided but never executed must not stay consumed: give its slot/alarm/event back (a run that
            # reached systemd-run is in `runs` and keeps its mark). Journalled: a raised tick is never silent
            # (review dispatcher-full #5)
            back = unreserve(st)
            rings = unreleased(st, acts, now) + unsent_stops(st, acts)    # rings/recovers given back, withdraws kept pending
            carry_acts(st, acts, now)            # what a harvest already did is said by the next tick
            st["alarm_carry"] = ("tick raised %s: %s; launches given back: %s; rings/recovers/withdraws undone: %s" % (
                type(e).__name__, str(e), ", ".join(back) or "none", ", ".join(rings) or "none"))
            journal(root, {"at": iso(now), "do": "alarm", "kind": "tick:raised", "why": st["alarm_carry"]})
            raise
        finally:     # the caps and pending rings are in st: save them even when a step raised
            st["last_tick"] = iso(now)        # last ATTEMPT
            st["apply"] = apply
            save(st, root)
            if beat_end is not None:
                record_steps(root, dict(steps, at=iso(now), apply=apply, total=round(time.time() - t_start, 3),
                                        left=round(beat_end - time.time(), 3)))
    return acts


def _metronome():
    utils = os.path.join(REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import metronome
    return metronome


def old_timer_state(timer=OLD_TIMER):
    """systemctl is-active of the replaced timer: 'inactive' only when measured so; anything else blocks a wake."""
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", timer], capture_output=True, text=True, timeout=10,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return "unmeasured (%s)" % e
    return (r.stdout or "").strip() or "unmeasured (rc %s)" % r.returncode


def metronome_owner(timer=OLD_TIMER):
    """The metronome phase that owns this clock (metronome.owner_of), or None."""
    return _metronome().owner_of(timer)


def _sigterm_exit(signum, frame):
    raise SystemExit(128 + signum)


def main(argv=None):
    import ledger_index     # the ledger's reads and folds here are the machine's kept current state, equal to a
    ledger_index.share()    # whole read and fold (design/specs/2026-12-12-ledger-current-state/boundary.md)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true", help="really ring/recover/record (default: dry-run)")
    t.add_argument("--schedule")
    t.add_argument("--json", action="store_true")
    t.add_argument("--metronome-gen", type=int, help="the metronome's ownership generation (its dispatch phase)")
    s = sub.add_parser("status")
    s.add_argument("--schedule")
    s.add_argument("--apply", action="store_true", help="show the live state instead of the dry one")
    sr = sub.add_parser("stop-runs", help="rollback: stop every LIVE role run and verify it ended (exit 0 = all ended)")
    sr.add_argument("--schedule")
    sr.add_argument("--wait", type=int, default=120, help="seconds to keep stopping and checking (default 120)")
    sr.add_argument("--force-after", type=int, default=60, help="KILL from this many seconds on (default 60)")
    pb = sub.add_parser("publish", help="internal: the tick's bounded publish child (publish_bounded)")
    pb.add_argument("n", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "publish":
        print(publish(a.n))
        return 0
    # systemd stops a tick past TimeoutStartSec with SIGTERM, whose default action skips every `finally` (the state
    # save): raise instead so tick() saves what it has (review round R, A)
    signal.signal(signal.SIGTERM, _sigterm_exit)
    sch = load_schedule(a.schedule)
    if a.cmd == "status":
        print(json.dumps(load_state(state_root(a.apply)), indent=1, sort_keys=True))
        return 0
    if a.cmd == "stop-runs":
        ok, lines = stop_runs(sch, a.wait, a.force_after)
        for x in lines:
            print(x)
        print("ALL LIVE ROLE RUNS ENDED (verified)" if ok else "NOT ALL ENDED: do not switch to dry-run or disable "
              "the timer; see design/RimMandrake/dispatcher_golive_wave1.md section 7")
        return 0 if ok else 1
    still_owner = None
    if a.apply and a.metronome_gen is None:
        owner = metronome_owner()
        old = old_timer_state() if owner else None
        if owner and old != "inactive":
            # The phase owns the clock but the old timer still runs (cutover not finished, or unmeasured): two clocks.
            print("dispatcher: the metronome's %s phase owns %s, which is %s; an --apply tick without "
                  "--metronome-gen acts nothing" % (owner, OLD_TIMER, old))
            return 0
        # Owned with the old timer off: this is an on-demand wake (seat_restart's now-run and goodbye ticks start
        # rm-dispatcher.service), not a clock; tick.lock serialises it with the phase's tick.
    if a.metronome_gen is not None:
        metronome = _metronome()
        mdir = metronome.state_dir(os.environ.get("METRONOME_DIR"))

        def still_owner(what):
            ok, why = metronome.may_act(mdir, PHASE, a.metronome_gen)
            if not ok:
                print("dispatcher: fenced before %s: %s" % (what, why))
            return ok
        if not still_owner("the tick"):
            return EXIT_FENCED
    try:
        acts = tick(sch, a.apply, still_owner=still_owner)
    except Fenced as e:
        print("dispatcher: %s" % e)
        return EXIT_FENCED
    for x in acts:
        if a.json:
            print(json.dumps(dict(x, message=None) if x.get("message") else x, sort_keys=True))
        else:
            print("%s %-16s %-10s %s" % (x.get("at", ""), x["do"], x.get("seat", ""),
                                         x.get("result") or x.get("why") or x.get("ticket") or ""))
    if not acts:
        print("%s nothing to do (%s)" % (iso(time.time()), "apply" if a.apply else "dry-run"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
