#!/usr/bin/env python3
"""selftest_hand_queue.py -- a hand launch refused for machine load or full slots is queued, and the dispatcher starts it.

Page: design/specs/2026-12-15-hand-launch-queue/boundary.md (line RIMMANDRAKE_ROUTER_DISPATCHER_FORM_ERROR_A_HAND_LAUNCH).
On 2026-12-15 four hand launches of the Conductor were refused with "wait for a Claude host with room: SteveDesktop: no
free Claude slots; Archmagi: 1.27 per CPU (load 17.73, 14 CPUs) is at or over the machine's line of 17.5" and dropped,
so the Conductor retried by hand. Each case runs the real `detached_helper.main(["launch", ...])` with the router, the
load reader, the ledger reader and launch() stood in, and the real `hand_queue.drain` with its runner calling that main
in this process: no clone, no unit, no model run, no systemd. The Conductor log is a temp file.

    python3 src/RimMandrake/rimflow/selftest_hand_queue.py      exit 0: every check passes
"""
import atexit
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_hand_queue_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_HAND_QUEUE_DIR"] = os.path.join(TMP, "hand_queue")
os.environ.pop("RM_HAND_QUEUE_ENTRY", None)
os.environ.pop("RM_ROLE_UNIT", None)
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import hand_queue as HQ  # noqa: E402

FAILS = []
REAL_WAIT = ("wait for a Claude host with room: SteveDesktop: no free Claude slots; Archmagi: 1.27 per CPU (load 17.73, "
             "14 CPUs) is at or over the machine's line of 17.5 (1.25 per core)")    # the 2026-12-15 text, whole
SLOTS_ONLY = "wait for a Claude host with room: SteveDesktop: no free Claude slots; Archmagi: no free Claude slots"
ACCOUNT = "wait for a Claude host with room on its plan account"
PAUSED = "Archmagi: Claude starts paused (the owner's pause); SteveDesktop: Claude starts paused (the owner's pause)"
LOW = {"load1": 1.0, "load5": 1.0, "load15": 1.0, "cores": 14}
HIGH = {"load1": 40.0, "load5": 40.0, "load15": 30.0, "cores": 14}


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


class World:
    """The stood-in machine: the router's answer, the load reading, and the starts launch() was asked for."""

    def __init__(self):
        self.route_why = None       # None: the hold is over to Archmagi; text: it refuses with that text
        self.load = LOW
        self.asked = 0
        self.starts = []
        self.drainer = True
        self.limit_reader = lambda: (None, [], 0.0)

    def hold(self):
        """-> the launcher's own hold with the wait or the refusal that the test states, or None (the real load line)."""
        self.asked += 1
        return ("REFUSED: " + self.route_why, "", {}) if self.route_why else None


W = World()


def reset():
    W.__init__()
    for d in (os.environ["RM_HAND_QUEUE_DIR"],):
        if os.path.isdir(d):
            for f in os.listdir(d):
                os.remove(os.path.join(d, f))
    if os.path.exists(os.environ["RM_CONDUCTOR_LOG"]):
        os.remove(os.environ["RM_CONDUCTOR_LOG"])


def cli(argv, env_extra=None, own=None):
    """The real detached_helper.main(argv) in the stood-in world -> (rc, printed text). own: a launch() that main takes
    for its own, so the caller's checks run."""
    saved = (DH.launch, DH.LOAD_READER, DH.hand_load_hold, DH.launch_on_host, DH.PARK_READER, DH.CLAUDE_LIMIT_READER,
             HQ.DRAINER_CHECK)
    DH.launch = lambda *a, **k: W.starts.append((a, k)) or (0, "DETACHED rm-detached-bench-%s-1 started" % a[1].lower())
    if own:
        DH.launch = DH.OWN_LAUNCH = own     # _checked puts OWN_LAUNCH back
    DH.LOAD_READER = lambda: dict(W.load)
    load_hold, on_host = DH.hand_load_hold, DH.launch_on_host
    DH.hand_load_hold = lambda args: W.hold() or load_hold(args)

    def host(args, brief, env, **k):
        held = W.hold()
        if not held:
            return on_host(args, brief, env, **k)
        args.host_refusal = held[0]
        return 2
    DH.launch_on_host = host
    DH.PARK_READER = lambda: {}
    DH.CLAUDE_LIMIT_READER = W.limit_reader
    HQ.DRAINER_CHECK = lambda: (W.drainer, "the stood-in drainer" if W.drainer else "no drainer timer runs here")
    keep = {k: os.environ.get(k) for k in (env_extra or {})}
    os.environ.update(env_extra or {})
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try:
                rc = DH.main(list(argv))
            except SystemExit as e:
                rc = e.code
    finally:
        (DH.launch, DH.LOAD_READER, DH.hand_load_hold, DH.launch_on_host, DH.PARK_READER, DH.CLAUDE_LIMIT_READER,
         HQ.DRAINER_CHECK) = saved
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return rc, buf.getvalue()


def launch_argv(item, brief="the job", extra=()):
    return ["launch", "--seat", "BENCH", "--item", item, "--brief", brief, "--budget-usd", "0"] + list(extra)


def runner(argv, env=None, **k):
    """hand_queue.drain's runner: `python3 <detached_helper.py> launch ...` run as the real main in this process."""
    i = next(n for n, a in enumerate(argv) if a.endswith("detached_helper.py"))
    rc, out = cli(argv[i + 1:], {k2: v for k2, v in (env or {}).items() if k2 in HQ.REPLAY_KEYS + (HQ.ENTRY_ENV,)})
    return type("R", (), {"returncode": rc, "stdout": out, "stderr": ""})()


def log_text():
    p = os.environ["RM_CONDUCTOR_LOG"]
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def t_a_capacity_refused_hand_launch_is_queued():
    for name, why in (("the 2026-12-15 text (slots and load)", REAL_WAIT), ("full slots alone", SLOTS_ONLY)):
        reset()
        W.route_why = why
        rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD", "build the thing"))
        q = HQ.entries()
        check(rc == HQ.QUEUED_RC and not W.starts and len(q) == 1 and q[0]["item"] == "SOME_ITEM_TO_BUILD"
              and text.startswith("QUEUED:") and why in text and q[0]["id"] in text,
              "queued: %s -> exit %d, nothing started, one entry named in the output (rc %s, %d starts, %d entries, %r)"
              % (name, HQ.QUEUED_RC, rc, len(W.starts), len(q), text[:240]))
        if q:
            brief = open(q[0]["brief_file"], encoding="utf-8").read()
            check(brief == "build the thing" and "--brief" not in q[0]["argv"] and "--brief-file" in q[0]["argv"],
                  "queued: the entry keeps the brief whole in its own file and its argv names that file (%r)"
                  % (q[0]["argv"],))


LIMIT = {"n": 3, "until": "2027-01-06T12:00:00-08:00"}
BEFORE, AFTER = 1799000000.0, 1799300000.0      # Jan 3 and Jan 6 7:33 PM PST 2027


def _slots(live, limit=LIMIT, now=BEFORE):
    """The stood-in limit: the store's value, the live runs and the clock. -> the call that puts the real one back."""
    saved, W.limit_reader = W.limit_reader, lambda: (limit, list(live), now)

    def back():
        W.limit_reader = saved
    return back


def t_a_launch_over_the_limit_of_claude_runs_waits_in_the_queue():
    for name, extra in (("a hand launch", ()), ("a program's launch", ("--by-program", "tip_check")),
                        ("a launch for a host", ("--host", "stevedesktop"))):
        reset()
        back = _slots(["run-a", "run-b", "run-c"])
        try:
            rc, out = cli(launch_argv("ITEM_FOUR", extra=extra))
            check(rc == HQ.QUEUED_RC and not W.starts and [e["item"] for e in HQ.entries()] == ["ITEM_FOUR"],
                  "3 live of 3: %s waits in the queue and nothing starts (exit %s, %s)" % (name, rc, out[-200:]))
            check(all(w in out for w in ("run-a", "run-b", "run-c", "detached.claude_at_once", LIMIT["until"])),
                  "the wait names the live runs, the setting and its end")
            HQ.drain(runner=runner)
            check(not W.starts and len(HQ.entries()) == 1, "%s: a drain at the limit keeps the entry" % name)
        finally:
            back()
    reset()
    back = _slots(["run-a", "run-b", "run-c"])
    try:
        cli(launch_argv("ITEM_FOUR", extra=("--by-program", "tip_check")))
    finally:
        back()
    back = _slots(["run-a", "run-b"])
    try:
        HQ.drain(runner=runner)
        check(len(W.starts) == 1 and not HQ.entries(), "a run ends: the drain starts the program's launch that waited")
    finally:
        back()


def t_under_the_limit_or_past_its_end_a_launch_starts():
    for name, args in (("2 live of 3", (["a", "b"],)), ("past its end", (["a", "b", "c", "d"], LIMIT, AFTER)),
                       ("no row in the store", (["a", "b", "c", "d"], None))):
        reset()
        back = _slots(*args)
        try:
            rc, out = cli(launch_argv("ITEM_GO"))
            check(rc == 0 and len(W.starts) == 1 and not HQ.entries(), "%s: the launch starts (exit %s)" % (name, rc))
        finally:
            back()


def t_a_limit_that_cannot_be_read_is_said_and_the_launch_goes_on():
    def broken():
        raise OSError("the folder is gone")
    for name, read in (("the reader fails", broken), ("its end is no time", lambda: ({"n": 3, "until": "soon"}, list("abcd"), BEFORE))):
        reset()
        saved, W.limit_reader = W.limit_reader, read
        try:
            rc, out = cli(launch_argv("ITEM_BLIND"))
            check(rc == 0 and len(W.starts) == 1 and "COULD NOT LOOK" in out, "%s: said, and the launch starts (%s)" % (name, out[-160:]))
        finally:
            W.limit_reader = saved


def t_a_store_with_no_row_for_the_limit_is_said():
    """No reader falls back to a default: a missing row is a limit that cannot be read, said, and the launch goes on."""
    import control_settings as CS

    def missing(name, *a, **k):
        raise CS.SettingMissing("no row for " + name)
    saved = CS.setting, DH.CLAUDE_LIMIT_READER, DH.launch
    CS.setting, DH.CLAUDE_LIMIT_READER, DH.launch = missing, None, DH.OWN_LAUNCH
    try:
        held, note = DH.claude_slots_hold()
    finally:
        CS.setting, DH.CLAUDE_LIMIT_READER, DH.launch = saved
    check(held is None and "COULD NOT LOOK" in (note or "") and "SettingMissing" in (note or ""),
          "no row: nothing is held and it is said (%r, %r)" % (held, note))


def t_the_live_claude_runs_are_counted_from_the_run_records():
    recs = [{"unit": "here", "status": "running"}, {"unit": "there", "status": "launching", "host": "h"},
            {"unit": "gone", "status": "running"}, {"unit": "ended", "status": "finished"}]
    saved = DH.all_records, DH.live_status
    DH.all_records = lambda root=None, **k: iter(recs)
    DH.live_status = lambda rec, **k: "dead" if rec["unit"] == "gone" else rec["status"]
    try:
        check(DH.live_claude_runs() == ["here", "there"], "runs here and on a host count; an ended and a dead one do not")
    finally:
        DH.all_records, DH.live_status = saved


def t_the_load_hold_is_queued():
    reset()
    W.load = HIGH
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD"))
    q = HQ.entries()
    check(rc == HQ.QUEUED_RC and not W.starts and len(q) == 1 and "HELD: the load on" in text,
          "load hold: this machine's own load hold queues the launch (rc %s, %d entries, %r)" % (rc, len(q), text[:200]))


def t_other_refusals_are_not_queued():
    for name, why in (("the account line", ACCOUNT), ("a pause", PAUSED), ("a blind boundary",
                                                                         "blind boundary: judge route cannot reuse a maker session")):
        reset()
        W.route_why = why
        rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD"))
        check(rc == 2 and not HQ.entries() and text.startswith("REFUSED:"),
              "not queued: %s stays a refusal (rc %s, %d entries, %r)" % (name, rc, len(HQ.entries()), text[:160]))


def t_a_programs_launch_is_not_queued():
    reset()
    W.route_why = REAL_WAIT
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD", extra=["--by-program", "upkeep"]))
    check(rc == 2 and not HQ.entries(), "program: a fresh --by-program launch keeps its refusal; its program retries (rc %s)" % rc)
    for name, extra, host_answers in (
            ("local wait", ["--by-program", "tip_check"], None),
            ("host load hold", ["--by-program", "tip_check", "--host", "Guardian"], [(2, HOST_HELD), (0, "")])):
        reset()
        back = _slots(["run-a", "run-b", "run-c"])
        try:
            rc, _ = cli(launch_argv("PROGRAM_ITEM_QUEUED", extra=extra))
            check(rc == HQ.QUEUED_RC and len(HQ.entries()) == 1,
                  "program replay (%s): queued at the Claude run limit (rc %s, %d entries)" % (name, rc, len(HQ.entries())))
        finally:
            back()
        back = _slots(["run-a", "run-b"])
        undo = _host_world(list(host_answers), []) if host_answers else (lambda: None)
        try:
            if not host_answers:
                W.route_why = REAL_WAIT
            HQ.drain(runner=runner)
            check(len(HQ.entries()) == 1 and not W.starts and "DROPPED" not in log_text(),
                  "program replay (%s): a load or slot wait on replay keeps the entry queued (%d entries, %r)"
                  % (name, len(HQ.entries()), log_text()[-200:]))
            W.route_why = None
            HQ.drain(runner=runner)
            check(len(W.starts) == 1 and not HQ.entries(),
                  "program replay (%s): starts once room returns (%d starts, %d entries)" % (name, len(W.starts), len(HQ.entries())))
        finally:
            undo()
            back()


def t_a_continuation_is_not_held_at_the_limit_of_claude_runs():
    """Finish-step continuations (left_open_continue.py) call detached_helper.launch directly and are not held at n live runs."""
    reset()
    started = []
    saved = (DH.CLAUDE_LIMIT_READER, DH.origin_gate, DH.hold_until_returned, DH._launch_locked, DH.clone_lock,
             DH.drop_clone_lock, DH.clone_dest)
    DH.CLAUDE_LIMIT_READER = lambda: (LIMIT, ["run-a", "run-b", "run-c"], BEFORE)
    DH.origin_gate = lambda *a, **k: None
    DH.hold_until_returned = lambda *a, **k: None
    DH.clone_lock = lambda dest: contextlib.nullcontext()
    DH.drop_clone_lock = lambda dest: None
    DH.clone_dest = lambda name, full: os.path.join(TMP, "clones", name)
    DH._launch_locked = lambda seat, item, brief, *a, **k: started.append(item) or (
        0, "DETACHED rm-detached-bench-%s-2 started" % item.lower())
    try:
        held, _ = DH.claude_slots_hold()
        check(bool(held), "continuation sanity: the Claude run limit stands and holds a new launch (%r)" % (held,))
        rc, out = DH.OWN_LAUNCH(
            "BENCH", "ITEM_CONT", "carry on", "sonnet", "none", 0.0,
            runner=lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})(),
            known={"ITEM_CONT"}, events_dir=TMP,
            extra={"continued_from": "run-a", "continue_root": "run-a", "continue_n": 1})
        check(rc == 0 and started == ["ITEM_CONT"] and not HQ.entries(),
              "continuation: a finish-step continuation starts at n live runs and is not queued (rc %s, %r, %r)"
              % (rc, started, out[-200:]))
    finally:
        (DH.CLAUDE_LIMIT_READER, DH.origin_gate, DH.hold_until_returned, DH._launch_locked, DH.clone_lock,
         DH.drop_clone_lock, DH.clone_dest) = saved


def t_no_drainer_no_queue():
    reset()
    W.route_why = REAL_WAIT
    W.drainer = False
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD"))
    check(rc == 2 and not HQ.entries() and "no drainer" in text,
          "no drainer: on a machine where no tick drains the queue the refusal stands and says why (rc %s, %r)"
          % (rc, text[-200:]))


def t_a_queued_launch_starts_when_the_load_drops():
    reset()
    W.route_why = REAL_WAIT
    cli(launch_argv("SOME_ITEM_TO_BUILD", "build the thing", ["--model", "opus"]),
        {"RIMFLOW_SEAT": "BENCH", "AGENT_SEAT": "BENCH"})
    check(len(HQ.entries()) == 1, "drain: one launch queued (%d)" % len(HQ.entries()))
    out = HQ.drain(runner=runner)
    check(len(HQ.entries()) == 1 and not W.starts and "STARTED" not in log_text(),
          "drain: while the router still waits the entry stays and nothing starts (%d entries, %r)" % (
              len(HQ.entries()), out[-200:]))
    W.route_why = None          # the load reading drops: the hold is over
    envs = []

    def seen(argv, env=None, **k):
        envs.append(dict(env or {}))
        return runner(argv, env=env, **k)
    tick_env = {"RM_ROLE_UNIT": "rm-list-dispatch.service", "RIMFLOW_SEAT": "RUNNER",
                "AGENT_SEAT": "RUNNER"}
    saved_env = {k: os.environ.get(k) for k in tick_env}
    os.environ.update(tick_env)     # the tick's own environment (its service file sets RM_ROLE_UNIT)
    try:
        out = HQ.drain(runner=seen)
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    got_env = envs[0] if envs else {}
    check(envs and "RM_ROLE_UNIT" not in got_env and got_env.get(HQ.ENTRY_ENV)
          and got_env.get("RIMFLOW_SEAT") == "BENCH" and got_env.get("AGENT_SEAT") == "BENCH",
          "drain: the replay carries the launcher's principal env, not the tick's unit (the Conductor's launch stays his) "
          "(%r)" % ({k: v for k, v in got_env.items() if k in HQ.REPLAY_KEYS + (HQ.ENTRY_ENV,)},))
    log = log_text()
    check(len(W.starts) == 1 and not HQ.entries() and log.count("QUEUED LAUNCH STARTED") == 1
          and "SOME_ITEM_TO_BUILD" in log,
          "drain: once the host has room the entry starts, leaves the queue, and writes one Conductor log line "
          "(%d starts, %d entries, %r)" % (len(W.starts), len(HQ.entries()), log[-300:]))
    if W.starts:
        a, k = W.starts[0]
        check(a[2] == "build the thing" and a[3] == "opus",
              "drain: the started run carries the queued brief and model (%r)" % (a[2:4],))
    HQ.drain(runner=runner)
    check(len(W.starts) == 1 and log_text().count("QUEUED LAUNCH STARTED") == 1,
          "drain: a second drain starts nothing more and writes no second line")


def t_first_come_first_served():
    reset()
    W.route_why = REAL_WAIT
    for item in ("FIRST_ITEM_QUEUED", "SECOND_ITEM_QUEUED"):
        cli(launch_argv(item))
    order = []
    real = runner

    def seen(argv, env=None, **k):
        order.append(argv[argv.index("--item") + 1])
        return real(argv, env=env, **k)
    HQ.drain(runner=seen)
    check(order == ["FIRST_ITEM_QUEUED"], "fifo: while the oldest waits, no later entry is tried (%r)" % order)
    W.route_why = None
    order.clear()
    HQ.drain(runner=seen)
    started = [a[1] for a, k in W.starts]
    check(started == ["FIRST_ITEM_QUEUED", "SECOND_ITEM_QUEUED"] and not HQ.entries(),
          "fifo: with room, they start oldest first (%r)" % started)


def t_a_wait_for_one_machine_holds_only_its_own_line():
    """2026-12-24: the oldest entry was pinned to Guardian, whose slots were full, and two later launches that Archmagi
    could take waited behind it."""
    pinned_full = "pinned machine SteveDesktop is closed: Guardian: no free Claude slots"
    reset()
    W.route_why = REAL_WAIT
    cli(launch_argv("FIRST_PINNED_TO_GUARDIAN", extra=["--host", "Guardian"]))
    cli(launch_argv("SECOND_PINNED_TO_GUARDIAN", extra=["--host=SteveDesktop"]))
    cli(launch_argv("THIRD_PINNED_TO_ARCHMAGI", extra=["--host", "Archmagi"]))
    cli(launch_argv("FOURTH_FOR_ANY_MACHINE"))
    cli(launch_argv("FIFTH_FOR_ANY_MACHINE"))
    check(len(HQ.entries()) == 5, "pinned: five launches queued (%d)" % len(HQ.entries()))
    order = []

    def seen(argv, env=None, **k):
        item = argv[argv.index("--item") + 1]
        order.append(item)
        W.route_why = pinned_full if "GUARDIAN" in item else any_why
        return runner(argv, env=env, **k)
    any_why = None
    out = HQ.drain(runner=seen)
    want_started = ["THIRD_PINNED_TO_ARCHMAGI", "FOURTH_FOR_ANY_MACHINE", "FIFTH_FOR_ANY_MACHINE"]
    check(order == ["FIRST_PINNED_TO_GUARDIAN"] + want_started
          and [a[1] for a, k in W.starts] == want_started
          and [e["item"] for e in HQ.entries()] == ["FIRST_PINNED_TO_GUARDIAN", "SECOND_PINNED_TO_GUARDIAN"],
          "pinned: a full Guardian holds only the launches pinned to Guardian, oldest first (tried %r, %r)" % (order, out))
    # an entry that any machine could take still holds each later one (pinned or unpinned): no machine had room for it
    any_why = W.route_why = REAL_WAIT
    cli(launch_argv("SIXTH_FOR_ANY_MACHINE"))
    cli(launch_argv("SEVENTH_FOR_ANY_MACHINE"))
    cli(launch_argv("EIGHTH_PINNED_TO_ARCHMAGI", extra=["--host", "Archmagi"]))
    order.clear()
    HQ.drain(runner=seen)
    check(order == ["FIRST_PINNED_TO_GUARDIAN", "SIXTH_FOR_ANY_MACHINE"],
          "pinned: an unpinned entry that waits holds each later entry (tried %r)" % order)


def t_a_refusal_of_another_kind_drops_the_entry_with_a_line():
    reset()
    W.route_why = REAL_WAIT
    cli(launch_argv("FIRST_ITEM_QUEUED"))
    cli(launch_argv("SECOND_ITEM_QUEUED"))
    W.route_why = ACCOUNT           # the account reached its line meanwhile: no longer a wait for room
    HQ.drain(runner=runner)
    log = log_text()
    check(not HQ.entries() and log.count("QUEUED LAUNCH DROPPED") == 2 and ACCOUNT in log and not W.starts,
          "drop: a refusal that is not load or slots drops the entry, one Conductor log line each (%d left, %r)"
          % (len(HQ.entries()), log[-300:]))


def t_one_entry_per_item():
    reset()
    W.route_why = REAL_WAIT
    cli(launch_argv("SOME_ITEM_TO_BUILD", "first brief"))
    first = HQ.entries()
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD", "second brief"))
    q = HQ.entries()
    check(len(q) == 1 and first and q[0]["queued_at"] == first[0]["queued_at"]
          and open(q[0]["brief_file"], encoding="utf-8").read() == "second brief" and "replaces" in text,
          "one per item: a second launch of a queued item replaces its entry and keeps its place (%d, %r)"
          % (len(q), text[:200]))
    W.route_why = None
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD", "by hand", ["--despite-load", "it must start now"]))
    check(rc == 0 and not HQ.entries(),
          "one per item: a hand launch of the item that starts takes its entry out of the queue (rc %s, %d)"
          % (rc, len(HQ.entries())))
    W.route_why = REAL_WAIT
    cli(launch_argv("REMOTE_ITEM_TO_BUILD", "queued brief"))
    check(len(HQ.entries()) == 1, "one per item: remote item queued before host start (%d)" % len(HQ.entries()))
    W.route_why = None
    remote_starts = []
    saved_host = DH.launch_on_host
    DH.launch_on_host = lambda a, b, e, *x, **k: remote_starts.append((a.host, a.item)) or 0
    try:
        rc, text = cli(launch_argv("REMOTE_ITEM_TO_BUILD", "by host", ["--host", "SteveDesktop"]))
    finally:
        DH.launch_on_host = saved_host
    check(rc == 0 and remote_starts == [("SteveDesktop", "REMOTE_ITEM_TO_BUILD")] and not HQ.entries(),
          "one per item: a hand launch of the item that starts on another host takes its entry out of the queue "
          "(rc %s, starts %r, %d left)" % (rc, remote_starts, len(HQ.entries())))


def t_distinct_direct_launches_keep_both_briefs():
    reset()
    jobs = [("Build A", "first brief"), ("Build-A", "second brief")]
    for direct, brief in jobs:
        HQ.put(["launch", "--direct", direct, "--brief", brief], brief, None, direct, REAL_WAIT, now=1000)
    kept = []
    for entry in HQ.entries():
        with open(entry["brief_file"], encoding="utf-8") as fh:
            kept.append((entry["direct"], fh.read()))
    check(sorted(kept) == sorted(jobs),
          "distinct direct lines with the same slug and millisecond keep both briefs (%r)" % kept)


def t_replay_failure_keeps_the_queue_and_stops_the_drain():
    for failure in (subprocess.TimeoutExpired, OSError):
        reset()
        W.route_why = REAL_WAIT
        items = ["FIRST_ITEM_QUEUED", "SECOND_ITEM_QUEUED"]
        for item in items:
            cli(launch_argv(item))
        tried = []

        def fail(argv, **kwargs):
            tried.append(argv[argv.index("--item") + 1])
            if failure is subprocess.TimeoutExpired:
                raise failure(argv, kwargs["timeout"])
            raise failure("could not start the replay")

        HQ.drain(runner=fail)
        kept = [entry["item"] for entry in HQ.entries()]
        check(tried == items[:1] and kept == items,
              "%s stops at the oldest and keeps both launches (tried %r, kept %r)" % (failure.__name__, tried, kept))
        W.route_why = None
        HQ.drain(runner=runner)
        started = [a[1] for a, k in W.starts]
        check(started == items and not HQ.entries(),
              "after %s the next drain retries the oldest launch first (%r)" % (failure.__name__, started))


def t_a_relaunch_from_the_queue_adds_no_entry():
    reset()
    W.route_why = REAL_WAIT
    rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD"), {HQ.ENTRY_ENV: "hq-stand-in"})
    check(rc == HQ.QUEUED_RC and not HQ.entries(),
          "relaunch: a launch run from the queue that still waits says so (exit %d) and writes no new entry (rc %s, %d)"
          % (HQ.QUEUED_RC, rc, len(HQ.entries())))


def t_capacity_reading():
    yes = [REAL_WAIT, SLOTS_ONLY, "REFUSED: " + REAL_WAIT,
           "pinned machine Archmagi is closed: Archmagi: 1.30 per CPU (load 18.2, 14 CPUs) is at or over the machine's line",
           "HELD: the load on archmagi (1 min 40.0) is at or over its line of 17.5"]
    no = [ACCOUNT, PAUSED, "", None, "router returned no route",
          "wait for a Claude host with room: Archmagi: account a is at its line (3% left <= 5% line)"]
    check(all(HQ.capacity_wait(t) for t in yes) and not any(HQ.capacity_wait(t) for t in no),
          "reading: load and slot waits read as capacity; account, pause and other refusals do not (%r / %r)" % (
              [HQ.capacity_wait(t) for t in yes], [HQ.capacity_wait(t) for t in no]))


HOST_HELD = ("HELD: the load on Guardian (1.34 per CPU (load 24.06, 18 CPUs); averages 1 min 24.1, 5 min 21.0, 15 min 19.0) "
             "is at or over its line of 22.5 (1.25 per core, ticket_lane.machine_load_per_core), and a hand launch "
             "waits while it is.\nNOTE: not queued: no dispatcher drains the hand queue on this machine")


def _host_world(answers, opened):
    """Stand-ins for a --host launch: the host's launcher answers with each of `answers` in turn (rc, text), and each
    call that would write the direct line in the ledger is kept in `opened`. -> an undo function."""
    import run_host
    saved = (DH.DIRECT_OPENER, DH.DIRECT_KNOWN, DH._launch_on_host, DH.origin_gate, DH.item_held)
    saved_rh = (run_host.plan, run_host.read_facts, run_host.record, DH.write_record)
    real = DH._launch_on_host

    def opener(argv):
        opened.append(list(argv))
        n = sum(1 for a in opened if a[1] == "open")
        iid = argv[2] if argv[1] == "mark" else "OPENED_DIRECT_LINE" + ("_%d" % n if n > 1 else "")
        return 0, "direct line %s (mine): the job\n  close it in one line: x\nPUBLISHED 384a39d (BENCH.jsonl)" % iid

    def host(args, brief, env, runner, reader, extra=None):
        rc, text = answers.pop(0)
        if rc == 0:
            W.starts.append(((None, args.item, brief), {}))
            text = "DETACHED rm-detached-bench-x-1 started"
        return real(args, brief, env, lambda *a, **k: type("R", (), {"returncode": rc, "stdout": text, "stderr": ""})(),
                    lambda *a, **k: {"account": None}, extra=extra)
    DH.DIRECT_OPENER, DH.DIRECT_KNOWN, DH._launch_on_host = opener, (lambda: {"A_FILED_TICKET"}), host
    DH.origin_gate = DH.item_held = lambda *a, **k: None
    run_host.plan = lambda *a, **k: {"verdict": "REMOTE", "why": "launch on Guardian", "argv": ["ssh"]}
    run_host.read_facts = lambda *a, **k: {}
    run_host.record = lambda host_, item, unit, *a, **k: {"unit": unit, "item": item, "host": host_, "at": 1}
    DH.write_record = lambda rec, *a, **k: None

    def undo():
        (DH.DIRECT_OPENER, DH.DIRECT_KNOWN, DH._launch_on_host, DH.origin_gate, DH.item_held) = saved
        (run_host.plan, run_host.read_facts, run_host.record, DH.write_record) = saved_rh
    return undo


def _conductor(argv, env=None, own=None):
    import principal
    keep = principal.conductor_window
    principal.conductor_window = lambda *a, **k: (True, "the stood-in Conductor window")
    try:
        return cli(argv, env, own)
    finally:
        principal.conductor_window = keep


def t_a_hosts_own_load_hold_keeps_the_queued_launch():
    """2026-12-26T02:40:51Z: the drain's second start opened its direct line, Guardian's own launcher then held it at
    Guardian's load line with exit 2, and the drain dropped it as a refusal that room does not end."""
    direct = ["launch", "--seat", "BENCH", "--direct", "Guardian draws art", "--brief", "draw", "--budget-usd", "0",
              "--host", "Guardian"]

    def drained(argv, env=None, **k):
        i = next(n for n, a in enumerate(argv) if a.endswith("detached_helper.py"))
        rc, out = _conductor(argv[i + 1:], {k2: v for k2, v in (env or {}).items() if k2.startswith("RM_HAND_QUEUE_")
                                            and k2 != "RM_HAND_QUEUE_DIR"})
        return type("R", (), {"returncode": rc, "stdout": out, "stderr": ""})()
    for name, extra, line, writes in (("a new line", [], "OPENED_DIRECT_LINE", "open"),
                                      ("a filed ticket", ["--item", "A_FILED_TICKET"], "A_FILED_TICKET", "mark")):
        reset()
        opened = []
        undo = _host_world([(2, HOST_HELD), (2, HOST_HELD), (0, "")], opened)
        try:
            W.route_why = REAL_WAIT
            _conductor(direct + extra)
            W.route_why = None
            out = HQ.drain(runner=drained)
            check(len(HQ.entries()) == 1 and "DROPPED" not in log_text() and not W.starts and "HELD: the load on Guardian" in out,
                  "host hold, %s: the entry waits for Guardian's room (%d entries, %r)" % (name, len(HQ.entries()), out[-300:]))
            HQ.drain(runner=drained)
            HQ.drain(runner=drained)
        finally:
            undo()
        check([a[1] for a, k in W.starts] == [line] and not HQ.entries() and [a[1] for a in opened] == [writes],
              "host hold, %s: the later start uses the line of the first try; the ledger is written once (%r, %r)"
              % (name, [a[1] for a, k in W.starts], opened))


def t_a_hand_launch_held_by_its_host_is_queued():
    reset()
    opened = []
    undo = _host_world([(2, HOST_HELD)], opened)
    try:
        rc, text = _conductor(["launch", "--seat", "BENCH", "--direct", "Guardian draws art", "--brief", "draw", "--budget-usd",
                               "0", "--host", "Guardian"])
        q = HQ.entries()
        check(rc == HQ.QUEUED_RC and len(q) == 1 and q[0].get("line") == "OPENED_DIRECT_LINE" and "QUEUED:" in text,
              "host hold: the first try by hand is queued with its open line (rc %s, %r)" % (rc, q))
        undo()
        undo = _host_world([(0, "")], opened)
        rc, text = _conductor(["launch", "--seat", "BENCH", "--direct", "Guardian draws art", "--brief", "draw", "--budget-usd",
                               "0", "--host", "Guardian", "--despite-load", "now"])
        check(rc == 0 and len(opened) == 1 and [a[1] for a, k in W.starts] == ["OPENED_DIRECT_LINE"] and not HQ.entries(),
              "host hold: the same job started by hand uses the queued launch's line and takes its entry out (rc %s, %r, %r)"
              % (rc, opened, HQ.entries()))
        undo()
        reset()
        undo = _host_world([(2, "REFUSED: ONE LIVE RUN PER ITEM: rm-x is live")], opened)
        rc, text = cli(launch_argv("SOME_ITEM_TO_BUILD", extra=["--host", "Guardian"]))
        check(rc == 2 and not HQ.entries(), "host refusal of another kind is not queued (rc %s, %d)" % (rc, len(HQ.entries())))
    finally:
        undo()


def t_a_line_closed_while_its_launch_waits_is_not_started():
    """The queued launch's line is closed (job done, or withdrawn) while the launch waits for its host's room."""
    argv = ["launch", "--seat", "BENCH", "--direct", "Guardian draws art", "--brief", "draw", "--budget-usd", "0",
            "--host", "Guardian"]
    states = {}

    def with_items(a, env=None):
        """cli() with the ledger's items read from `states`."""
        keep = DH._read_once
        DH._read_once = lambda reader: (lambda: {i: type("It", (), {"state": s})() for i, s in states.items()})
        try:
            return _conductor(a, env)
        finally:
            DH._read_once = keep

    def drained(a, env=None, **k):
        i = next(n for n, x in enumerate(a) if x.endswith("detached_helper.py"))
        rc, out = with_items(a[i + 1:], {HQ.ENTRY_ENV: env[HQ.ENTRY_ENV]})
        return type("R", (), {"returncode": rc, "stdout": out, "stderr": ""})()
    for case in ("the drain", "a hand launch", "a hand launch that waits again"):
        reset()
        states.clear()
        opened = []
        undo = _host_world([(2, HOST_HELD), (0, "")], opened)
        try:
            with_items(argv)
            check([e.get("line") for e in HQ.entries()] == ["OPENED_DIRECT_LINE"], "closed line, %s: sanity: queued" % case)
            states["OPENED_DIRECT_LINE"] = "done"
            if case == "the drain":
                HQ.drain(runner=drained)
                log = log_text()
                check(not W.starts and not HQ.entries() and "DROPPED" in log and "OPENED_DIRECT_LINE is done" in log,
                      "closed line: the drain starts nothing on it and drops the entry with its cause (%r, %r)" % (W.starts, log[-300:]))
                continue
            if case.endswith("again"):
                W.route_why = REAL_WAIT
                with_items(argv)
                check("OPENED_DIRECT_LINE" not in [e.get("line") for e in HQ.entries()] and HQ.entries(), "closed line: a new order of the job that waits "
                      "keeps no closed line (%r)" % [e.get("line") for e in HQ.entries()])
                W.route_why = None
                HQ.drain(runner=drained)
            else:
                with_items(argv)
            check([a[1] for a, k in W.starts] == ["OPENED_DIRECT_LINE_2"] and len(opened) == 2 and not HQ.entries(),
                  "closed line, %s: a new order of the same job opens a new line (%r, %r)" % (case, W.starts, opened))
        finally:
            undo()


def t_the_drop_line_names_the_refusal():
    reset()
    W.route_why = REAL_WAIT
    cli(launch_argv("SOME_ITEM_TO_BUILD"))
    said = "WARNING: a\ndirect line X (mine): j\n  close it in one line: c\nPUBLISHED 38 (s)\nREMOTE: launch\nREFUSED: the pool is shut"
    HQ.drain(runner=lambda *a, **k: type("R", (), {"returncode": 2, "stdout": said, "stderr": ""})())
    log = log_text()
    check("QUEUED LAUNCH DROPPED" in log and "REFUSED: the pool is shut" in log
          and "WARNING: a" not in log and "direct line X" not in log and not HQ.entries(),
          "drop: the line in the Conductor log names the refusal, not the launch's first lines (%r)" % log[-300:])


def _checked(argv, items=("A_FILED_TICKET",), faults="", env=None, gate=None, calls=None, on_origin=()):
    """cli() from the Conductor window with the caller's checks on (they are off for a stand-in launch): the ledger holds
    `items`, origin/main holds `on_origin` beside them, the prose check returns `faults`. gate: origin_gate's stand-in."""
    calls = {} if calls is None else calls
    saved = (DH.OWN_LAUNCH, DH._read_once, DH.prose_before, DH.prose_after, DH.origin_gate, DH.origin_check, W.hold)
    calls.update(prose=0, gate=[], routed=0)

    def before(brief, item):
        calls["prose"] += 1
        return None, faults

    def gated(item, **k):
        calls["gate"].append(item)
        return gate(item) if gate else None

    def hold():
        calls["routed"] += 1
        return saved[6]()
    DH._read_once = lambda reader: (lambda: {i: None for i in items})
    DH.prose_before, DH.prose_after = before, (lambda b, i, r=None: faults and "NOTE after the start: " + faults)
    DH.origin_gate = gated
    DH.origin_check = lambda item, **k: None if item in on_origin else "refused: %s is not on origin/main" % item
    W.hold = hold
    starts = lambda *a, **k: W.starts.append((a, k)) or (0, "DETACHED rm-x-1 started")
    try:
        return _conductor(argv, env, own=starts)
    finally:
        (DH.OWN_LAUNCH, DH._read_once, DH.prose_before, DH.prose_after, DH.origin_gate, DH.origin_check, W.hold) = saved


PROSE = "GUIDING PROSE: RETURNED BEFORE THE START: 1 fault(s) in 3 new sentence(s) of the brief."


def t_a_fault_the_caller_can_repair_is_named_before_the_wait_for_room():
    """2026-12-26T03:12Z, 03:22Z and 04:22Z: three launches were queued for load, and only their start read the ledger
    and the brief, so each was dropped after the user had been told that it waited."""
    nocap = [a for a in launch_argv("A_FILED_TICKET") if a not in ("--budget-usd", "0")]
    for name, argv, kw, want_rc, words in (
            ("prose", launch_argv("A_FILED_TICKET"), {"faults": PROSE}, 5, PROSE),
            ("an item that is not in the ledger", launch_argv("NO_SUCH_TICKET"), {}, 2, "is not a ledger item"),
            ("no spend cap", nocap, {}, 2, "a spend cap is required"),
            ("--resume on another host", launch_argv("A_FILED_TICKET", extra=["--resume", "s1", "--host", "Guardian"]), {}, 2,
             "cannot run with --host")):
        reset()
        W.route_why = REAL_WAIT
        calls = {}
        rc, text = _checked(argv, calls=calls, **kw)
        check(rc == want_rc and words in text and not HQ.entries() and not W.starts and not calls["routed"],
              "caller's fault: %s is named at once, before the check for room (rc %s, %d queued, routed %d, %r)"
              % (name, rc, len(HQ.entries()), calls["routed"], text[-200:]))
    reset()
    rc, text = _checked(launch_argv("NO_SUCH_TICKET"), faults=PROSE)
    check(rc == 2 and PROSE in text and "is not a ledger item" in text, "caller's fault: two faults are named in one answer (rc %s)" % rc)
    reset()
    rc, text = _checked(launch_argv("FILED_ELSEWHERE"), on_origin=("FILED_ELSEWHERE",))
    check(rc == 0 and len(W.starts) == 1, "caller's fault: an item on origin/main that this clone lacks is no fault (rc %s, %r)" % (rc, text[-200:]))
    reset()
    W.route_why = REAL_WAIT
    rc, text = _checked(launch_argv("A_FILED_TICKET"))
    check(rc == HQ.QUEUED_RC and len(HQ.entries()) == 1, "caller's fault: a launch with none is queued (rc %s)" % rc)
    reset()
    W.route_why = REAL_WAIT
    rc, text = _checked(["launch", "--seat", "BENCH", "--direct", "a job", "--brief", "b", "--budget-usd", "0"], faults=PROSE)
    check(rc == HQ.QUEUED_RC and PROSE in text and "nothing held" in text and len(HQ.entries()) == 1,
          "caller's fault: a direct line's prose faults print as notes and the launch is queued (rc %s, %r)" % (rc, text[-300:]))


def t_a_queued_items_filing_is_on_origin():
    """The drain runs in another clone than the caller's. A filing that stood only in the caller's clone read "is not a
    ledger item" there (2026-12-26T03:12Z)."""
    for name, argv in (("an item", launch_argv("A_FILED_TICKET")),
                       ("a filed ticket taken as a direct line", ["launch", "--seat", "BENCH", "--direct", "a job", "--item",
                                                                  "A_FILED_TICKET", "--brief", "b", "--budget-usd", "0"])):
        reset()
        W.route_why = REAL_WAIT
        calls = {}
        rc, text = _checked(argv, calls=calls)
        check(rc == HQ.QUEUED_RC and calls["gate"] == ["A_FILED_TICKET"],
              "origin: %s that waits is put on origin/main first (rc %s, %r)" % (name, rc, calls["gate"]))
        reset()
        W.route_why = REAL_WAIT
        rc, text = _checked(argv, gate=lambda i: "refused: %s is not on origin/main; to pass, run: x" % i)
        check(rc == 2 and not HQ.entries() and "is not on origin/main" in text,
              "origin: %s that cannot be put there is refused at once and not queued (rc %s, %r)" % (name, rc, text[-200:]))
    reset()
    W.route_why = REAL_WAIT
    calls = {}
    rc, text = _checked(["launch", "--seat", "BENCH", "--direct", "a job", "--item", "A_NEW_LINE", "--brief", "b", "--budget-usd",
                         "0"], calls=calls)
    check(rc == HQ.QUEUED_RC and not calls["gate"], "origin: a direct line that is not filed yet asks for no filing (rc %s, %r)"
          % (rc, calls["gate"]))


def t_a_queued_launch_starts_with_its_brief_as_written():
    reset()
    W.route_why = REAL_WAIT
    _checked(launch_argv("A_FILED_TICKET", "They order it."))
    W.route_why = None
    seen = []

    def drained(argv, env=None, **k):
        i = next(n for n, a in enumerate(argv) if a.endswith("detached_helper.py"))
        rc, out = _checked(argv[i + 1:], faults=PROSE, env={HQ.ENTRY_ENV: env[HQ.ENTRY_ENV]})
        seen.append((rc, out))
        return type("R", (), {"returncode": rc, "stdout": out, "stderr": ""})()
    HQ.drain(runner=drained)
    check(len(W.starts) == 1 and W.starts[0][0][2] == "They order it." and not HQ.entries() and "DROPPED" not in log_text()
          and seen and "NOTE after the start: " + PROSE in seen[0][1],
          "as written: a queued launch with prose faults starts, its brief whole and the faults a note (%r, %r)" % (W.starts, seen))


def t_a_drop_wakes_the_conductor_window():
    """The real waiter of the window's Stop hook (run_end_wake.wait) reads the log that the drain writes."""
    import run_end_wake as REW
    reset()
    root = os.path.join(TMP, "wake")
    shutil.rmtree(root, True)
    log = os.environ["RM_CONDUCTOR_LOG"]
    open(log, "w").close()
    REW.init_log_cursor(log, root)
    W.route_why = REAL_WAIT
    cli(launch_argv("SOME_ITEM_TO_BUILD"))
    W.route_why = ACCOUNT
    HQ.drain(runner=runner)
    ticks = [0.0]

    def clock():
        ticks[0] += 1
        return ticks[0]
    code, text = REW.wait("s1", os.getpid(), root=root, clock=clock, sleep=lambda s: None, max_wait=20,
                          alive=lambda p: True, log_path=log)
    check(code == 2 and "NEEDS CONDUCTOR (hand_queue): QUEUED LAUNCH DROPPED: SOME_ITEM_TO_BUILD" in text and ACCOUNT in text,
          "drop: it wakes the Conductor window with a NEEDS CONDUCTOR line that names the refusal (%s, %r)" % (code, text[-400:]))
    W.route_why = REAL_WAIT
    cli(launch_argv("SOME_ITEM_TO_BUILD"))
    with contextlib.redirect_stdout(io.StringIO()):
        HQ.main(["drop", HQ.entries()[0]["id"], "--why", "a duplicate"])
    code, text = REW.wait("s1", os.getpid(), root=root, clock=clock, sleep=lambda s: None, max_wait=20,
                          alive=lambda p: True, log_path=log)
    check(code == 0 and "by hand: a duplicate" in log_text(), "drop: a drop by hand is logged and wakes nobody (%s, %r)" % (code, text))


def t_offline_tests_stand_in_the_claude_run_limit():
    """_checked() sets DH.launch = DH.OWN_LAUNCH, so cli() must stand in DH.CLAUDE_LIMIT_READER lest an active
    detached.claude_at_once setting and live runs hold offline tests."""
    import control_settings as CS
    reset()
    reads = []
    saved_setting, saved_live = CS.setting, DH.live_claude_runs

    def setting(name, *a, **k):
        if name == "detached.claude_at_once":
            reads.append("store")
            return {"n": 3, "until": "2099-01-06T12:00:00-08:00"}
        return saved_setting(name, *a, **k)
    CS.setting = setting
    DH.live_claude_runs = lambda *a, **k: reads.append("live") or ["live-1", "live-2", "live-3"]
    try:
        rc, text = _checked(launch_argv("FILED_ELSEWHERE"), on_origin=("FILED_ELSEWHERE",))
    finally:
        CS.setting, DH.live_claude_runs = saved_setting, saved_live
    check(rc == 0 and len(W.starts) == 1 and not HQ.entries() and not reads,
          "offline: cli() stands in CLAUDE_LIMIT_READER so an active store limit and live runs never hold _checked "
          "(rc %s, starts %d, queued %d, reads %r, %r)" % (rc, len(W.starts), len(HQ.entries()), reads, text[-200:]))


def _run(t):
    try:
        t()
    except Exception as e:  # noqa: BLE001 - a case that cannot run is a FAIL
        import traceback
        traceback.print_exc()
        check(False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))


def main():
    _run(t_a_capacity_refused_hand_launch_is_queued)
    _run(t_the_load_hold_is_queued)
    _run(t_a_launch_over_the_limit_of_claude_runs_waits_in_the_queue)
    _run(t_a_continuation_is_not_held_at_the_limit_of_claude_runs)
    _run(t_under_the_limit_or_past_its_end_a_launch_starts)
    _run(t_a_limit_that_cannot_be_read_is_said_and_the_launch_goes_on)
    _run(t_a_store_with_no_row_for_the_limit_is_said)
    _run(t_the_live_claude_runs_are_counted_from_the_run_records)
    _run(t_other_refusals_are_not_queued)
    _run(t_a_programs_launch_is_not_queued)
    _run(t_no_drainer_no_queue)
    _run(t_a_queued_launch_starts_when_the_load_drops)
    _run(t_first_come_first_served)
    _run(t_a_wait_for_one_machine_holds_only_its_own_line)
    _run(t_a_refusal_of_another_kind_drops_the_entry_with_a_line)
    _run(t_one_entry_per_item)
    _run(t_distinct_direct_launches_keep_both_briefs)
    _run(t_replay_failure_keeps_the_queue_and_stops_the_drain)
    _run(t_a_relaunch_from_the_queue_adds_no_entry)
    _run(t_capacity_reading)
    _run(t_a_hosts_own_load_hold_keeps_the_queued_launch)
    _run(t_a_hand_launch_held_by_its_host_is_queued)
    _run(t_a_line_closed_while_its_launch_waits_is_not_started)
    _run(t_the_drop_line_names_the_refusal)
    _run(t_a_fault_the_caller_can_repair_is_named_before_the_wait_for_room)
    _run(t_a_queued_items_filing_is_on_origin)
    _run(t_a_queued_launch_starts_with_its_brief_as_written)
    _run(t_a_drop_wakes_the_conductor_window)
    _run(t_offline_tests_stand_in_the_claude_run_limit)
    print("selftest_hand_queue: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
