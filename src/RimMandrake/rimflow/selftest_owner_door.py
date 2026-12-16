#!/usr/bin/env python3
"""selftest_owner_door.py: the owner's message door and its three readers
(RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT; page design/specs/2026-12-03-owner-message-door/boundary.md).

Each check carries the name of the promise it decides. Every state folder is a temporary one, so no check reads or
writes his real inbox.

    selftest_owner_door.py              the checks on this tree's code. Exit 0 pass, 1 fail
    selftest_owner_door.py --mutants    each planted fault must turn the checks red, and the unmutated overlay
                                        (a symlink copy of this tree) must pass
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REL = os.path.relpath(HERE, REPO)          # src/RimMandrake/rimflow
FAILS = []
WORDS = "  Stop the Ignition walk NOW.\nSecond line: 取消 — don't touch ArchBig!  "


def _real_ledger_dir():
    return os.path.realpath(os.path.join(REPO, "infrastructure", "state", "ledger"))


def assert_temp_ledger_root(env=None):
    """Fail loudly if RIMFLOW_LEDGER is unset or resolves into the real repo ledger."""
    env = os.environ if env is None else env
    led = (env.get("RIMFLOW_LEDGER") or "").strip()
    real = _real_ledger_dir()
    if not led:
        raise RuntimeError("selftest_owner_door: RIMFLOW_LEDGER is unset (would reach the real ledger %s)" % real)
    resolved = os.path.realpath(led)
    if resolved == real or resolved.startswith(real + os.sep):
        raise RuntimeError("selftest_owner_door: RIMFLOW_LEDGER points at the real ledger (%s -> %s)" % (led, resolved))
    return led


def check(ok, name, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, (": " + str(detail)) if (detail and not ok) else ""))
    if not ok:
        FAILS.append(name)


def fresh_state():
    d = tempfile.mkdtemp(prefix="owner_door_test_")
    os.environ["RM_UNDER_SELFTEST"] = "1"
    os.environ["RM_DISPATCHER_STATE"] = d
    os.environ.pop("RM_OWNER_DOOR_DIR", None)
    os.environ["RM_CONDUCTOR_LOG"] = os.path.join(d, "conductor_log.md")
    os.environ["RIMFLOW_LEDGER"] = os.path.join(d, "ledger", "events.jsonl")
    os.environ["RIMFLOW_ITEMS"] = os.path.join(d, "items")
    assert_temp_ledger_root()
    return d


def fake_date(argv, **kw):
    return subprocess.CompletedProcess(argv, 0, stdout="2026-12-03 09:41:07 PST\n", stderr="")


def t_one_command_one_line():
    """say and ./door write one line: the time from date, who, the words byte for byte."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # one-command-one-line
    st = fresh_state()
    rec = OD.say(WORDS, date=fake_date, spawn=False)
    rows, torn = OD.lines()
    check(len(rows) == 1 and torn == 0 and rows[0]["words"] == WORDS and rows[0]["at"] == "2026-12-03 09:41:07 PST"
          and rows[0]["who"] == "OWNER" and rows[0]["id"] == rec["id"],
          "one-command-one-line", repr(rows))
    r = subprocess.run([sys.executable, os.path.join(HERE, "owner_door.py"), "say", "--no-ledger", "-"],
                       input=WORDS, capture_output=True, text=True, env=dict(os.environ), timeout=60)
    rows, _ = OD.lines()
    check(r.returncode == 0 and len(rows) == 2 and rows[1]["words"] == WORDS and rows[1]["id"] in r.stdout,
          "one-command-one-line (the command, words on stdin)", r.stdout + r.stderr)



def t_one_command_one_line_edges():
    """Fresh-read cases: a message that starts with a dash, a U+2028 inside the words, stdin kept byte for byte."""
    import owner_door as OD
    fresh_state()
    door = os.path.join(HERE, "..", "..", "..", "door")
    r = subprocess.run([door, "--help"], capture_output=True, text=True, env=dict(os.environ), timeout=60)
    rows, _ = OD.lines()
    check(r.returncode == 0 and len(rows) == 1 and rows[0]["words"] == "--help",
          "one-command-one-line (./door takes words that start with a dash)", r.stdout + r.stderr)
    odd = "line one\u2028still line one\r\nand a CRLF\n"
    OD.say(odd, date=fake_date, spawn=False)
    rows, torn = OD.lines()
    check(torn == 0 and rows[-1]["words"] == odd and any(x["words"] == odd for x in OD.unread()),
          "one-command-one-line (a U+2028 in his words keeps the line)", (torn, rows[-1:]))
    r = subprocess.run([sys.executable, os.path.join(HERE, "owner_door.py"), "say", "--no-ledger", "-"],
                       input=odd.encode("utf-8"), capture_output=True, env=dict(os.environ), timeout=60)
    rows, torn = OD.lines()
    check(r.returncode == 0 and torn == 0 and len(rows) == 3 and rows[-1]["words"] == odd,
          "one-command-one-line (stdin is kept byte for byte, its newlines too)", (torn, len(rows), rows[-1:]))


def t_shown_at_the_ended_turn():
    """The Stop waiter delivers door lines with no run end, before any run end, once per session."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # the-words-whole + shown-at-the-ended-turn: the Stop waiter delivers door lines with no run end pending
    st = fresh_state()
    long_words = WORDS + (" word" * 5000)
    OD.say(long_words, date=fake_date, spawn=False)
    code, txt = RW.wait("SESS1", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=5)
    check(code == 2 and long_words in txt, "shown-at-the-ended-turn", "code %r" % code)
    check(long_words in txt and txt.count(long_words) == 1, "the-words-whole")
    # read-only-after-a-turn-printed-it: shown, not read, until that session's next Stop
    check(len(OD.unread()) == 1, "read-only-after-a-turn-printed-it (shown is not read)")
    code2, _ = RW.wait("SESS1", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=0)
    check(code2 == 0, "shown-at-the-ended-turn (never shown twice to one session)", "code %r" % code2)
    OD.ack_shown("session:OTHER")
    check(len(OD.unread()) == 1, "read-only-after-a-turn-printed-it (another session's Stop reads nothing)")
    OD.ack_shown(RW.door_key("SESS1"))
    check(len(OD.unread()) == 0, "read-only-after-a-turn-printed-it (the same session's next Stop reads it)")

    # a run end and a door line together: the door's words come first
    st = fresh_state()
    OD.say("first his words", date=fake_date, spawn=False)
    res = os.path.join(st, "u1.out.json")
    with open(res, "w") as f:
        json.dump({"result": "RUN REPORT TEXT"}, f)
    os.makedirs(os.path.join(st, "run_end_wake", "pending"), exist_ok=True)
    with open(os.path.join(st, "run_end_wake", "pending", "u1.json"), "w") as f:
        json.dump({"unit": "u1", "state": "success", "result": res, "at": 1}, f)
    code, txt = RW.wait("S2", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=5,
                        state=lambda: "STATE BLOCK")
    check(code == 2 and "first his words" in txt and "RUN REPORT TEXT" in txt
          and txt.index("first his words") < txt.index("RUN REPORT TEXT"),
          "shown-at-the-ended-turn (before any run end)", txt[:300])



def t_no_line_lost_at_a_restart():
    """A line shown to a window that died stays unread, and the next wake prints it."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # no-line-lost-at-a-restart: shown to a window that dies before its Stop stays unread, and the next wake prints it
    st = fresh_state()
    OD.say(WORDS, date=fake_date, spawn=False)
    RW.wait("DEAD", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=5)
    check(len(OD.unread()) == 1, "no-line-lost-at-a-restart (unread after the window died)")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_door("BENCH", session_id="NEWWIN")
    check(WORDS in out.getvalue(), "no-line-lost-at-a-restart (the next wake prints it)", out.getvalue()[:200])
    OD.ack_shown(RW.door_key("NEWWIN"))
    check(len(OD.unread()) == 0, "no-line-lost-at-a-restart (read after the new window's Stop)")



def t_first_in_the_wake():
    """cmd_wake prints the door before anything else; none prints nothing; unreadable says so."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # first-in-the-wake: the door's words before anything else of cmd_wake
    st = fresh_state()
    OD.say(WORDS, date=fake_date, spawn=False)
    saved = (SR._read_schedule, SR._compact_conductor_wake)
    SR._read_schedule = lambda: (print("SCHEDULE READ") or ({}, None))
    SR._compact_conductor_wake = lambda *a, **k: (print("COMPACT WAKE") or 0)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            SR.cmd_wake(type("A", (), {"seat": "BENCH", "full": False, "lines": 5, "gen": None})())
    finally:
        SR._read_schedule, SR._compact_conductor_wake = saved
    o = out.getvalue()
    check(WORDS in o and "SCHEDULE READ" in o and o.index(WORDS) < o.index("SCHEDULE READ"), "first-in-the-wake", o[:300])
    st = fresh_state()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_door("BENCH", session_id="X")
    check(out.getvalue() == "", "first-in-the-wake (none unread prints nothing)", out.getvalue())
    os.environ["RM_OWNER_DOOR_DIR"] = os.path.join(st, "a-file")
    with open(os.environ["RM_OWNER_DOOR_DIR"], "w") as f:
        f.write("not a folder")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_door("BENCH", session_id="X")
    check("COULD NOT LOOK" in out.getvalue(), "first-in-the-wake (could not look is said)", out.getvalue())
    os.environ.pop("RM_OWNER_DOOR_DIR", None)



def t_the_quick_run_carries_them():
    """The Conductor role's launch message carries the lines and the ack --log command."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # the-quick-run-carries-them
    st = fresh_state()
    a = OD.say(WORDS, date=fake_date, spawn=False)
    import role_launch as RL
    role = {"name": "Conductor", "instructions": "src/RimMandrake/rimflow/roles/conductor_cards/scheduled_check.md", "seat": "BENCH",
            "clone": st}
    msg = RL.prompt(role, "quick", "08:00 quick check", {}, None, None, None, "rm-role-conductor-1")
    check(WORDS in msg and ("owner_door.py ack --ids %s --by rm-role-conductor-1 --log" % a["id"]) in msg,
          "the-quick-run-carries-them", msg[-600:])
    other = RL.prompt(dict(role, name="Operations"), "quick", "t", {}, None, None, None, "u")
    check(WORDS not in other, "the-quick-run-carries-them (only the Conductor's run)")
    check(len(OD.unread()) == 1, "read-only-after-a-turn-printed-it (a launch message marks nothing)")
    r = subprocess.run([sys.executable, os.path.join(HERE, "owner_door.py"), "ack", "--ids", a["id"], "--by",
                        "rm-role-conductor-1", "--log"], capture_output=True, text=True, env=dict(os.environ), timeout=60)
    with open(os.environ["RM_CONDUCTOR_LOG"], encoding="utf-8") as f:
        log = f.read()
    check(r.returncode == 0 and WORDS in log and len(OD.unread()) == 0,
          "the-quick-run-carries-them (ack writes the log and reads it)", r.stdout + r.stderr)



def t_his_words_on_the_ledger_once():
    """OWNER lines go on the ledger once; a failure is kept and retried; only the live door."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # his-words-on-the-ledger-once
    st = fresh_state()
    calls = []

    def fake_cli(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="PUBLISHED abc1234  (x)\n", stderr="")
    o1 = OD.say(WORDS, date=fake_date, spawn=False)
    OD.say("a seat's line", who="BENCH", date=fake_date, spawn=False)
    OD.ledger_pass(run=fake_cli)
    OD.ledger_pass(run=fake_cli)
    said = [c[c.index("--owner-said") + 1] for c in calls if "--owner-said" in c]
    check(len(calls) == 1 and said == [WORDS] and OD.LEDGER_ITEM in calls[0], "his-words-on-the-ledger-once",
          repr(calls)[:300])

    def failing_cli(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="refused: something")
    st = fresh_state()
    OD.say(WORDS, date=fake_date, spawn=False)
    OD.ledger_pass(run=failing_cli)
    calls.clear()
    OD.ledger_pass(run=fake_cli)
    marks = OD.marks()
    check(any(m.get("ev") == "ledger_fail" and "refused" in (m.get("out") or "") for m in marks) and len(calls) == 1,
          "his-words-on-the-ledger-once (a failure is kept and tried again)")

    # only the live door writes the real ledger: a door on another folder (a test, a try from a shell) never does
    from unittest.mock import patch
    st = fresh_state()
    assert_temp_ledger_root()
    OD.say(WORDS, date=fake_date, spawn=False)
    sub_calls = []

    def sub_sentinel(*a, **k):
        sub_calls.append(a)
        return subprocess.CompletedProcess(a[0] if a else [], 1, stdout="", stderr="sentinel")

    with patch.object(OD.subprocess, "run", side_effect=sub_sentinel), \
         patch.object(OD.subprocess, "Popen", side_effect=sub_sentinel):
        done = OD.ledger_pass()
        spawned = OD.spawn_ledger_if_owed()
    check(done == [] and not sub_calls and not OD.marks() and OD.ledger_owed() and not spawned,
          "his-words-on-the-ledger-once (only the live door writes the real ledger)",
          (done, len(sub_calls), OD.marks(), spawned))



def t_a_test_process_reads_no_real_door():
    """A test process is refused the real inbox, and its readers stay silent."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    # a test process never touches his real inbox
    os.environ.pop("RM_DISPATCHER_STATE", None)
    os.environ["RM_UNDER_SELFTEST"] = "1"
    try:
        OD.say("x", date=fake_date, spawn=False)
        refused = False
    except OSError:
        refused = True
    check(refused, "a test process is refused the real inbox")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_door("BENCH", session_id="X")
    check(out.getvalue() == "" and RW._door_take("X") == "" and not RW._door_waiting("X"),
          "a test process reads no real door (silent)", out.getvalue())
    fresh_state()


def t_the_words_whole():
    """Every reader prints the words byte for byte: the Stop waiter, the wake and the quick run."""
    import owner_door as OD
    import run_end_wake as RW
    import seat_restart as SR
    import role_launch as RL
    st = fresh_state()
    long_words = WORDS + (" word" * 5000)
    OD.say(long_words, date=fake_date, spawn=False)
    _, txt = RW.wait("W1", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=5)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_door("BENCH", session_id="W2")
    msg = RL.prompt({"name": "Conductor", "instructions": "x.md", "seat": "BENCH", "clone": st}, "quick", "t", {},
                    None, None, None, "u")
    check(all(t.count(long_words) == 1 for t in (txt, out.getvalue(), msg)), "the-words-whole")


def t_read_only_after_a_turn_printed_it():
    """Showing marks a line shown, never read; only that session's next Stop, or ack, reads it."""
    import owner_door as OD
    import run_end_wake as RW
    st = fresh_state()
    OD.say(WORDS, date=fake_date, spawn=False)
    RW.wait("R1", 4242, root=st, me=99, alive=lambda pid: True, sleep=lambda s: None, max_wait=5)
    check(len(OD.unread()) == 1, "read-only-after-a-turn-printed-it (shown is not read)")
    OD.ack_shown("session:OTHER")
    check(len(OD.unread()) == 1, "read-only-after-a-turn-printed-it (another session's Stop reads nothing)")
    OD.ack_shown(RW.door_key("R1"))
    check(len(OD.unread()) == 0, "read-only-after-a-turn-printed-it (the same session's next Stop reads it)")
    # every Conductor Stop runs ack_shown: the marks answer it alone, read once (waste read 91 measured 1 inbox + 2 marks)
    import builtins
    OD.say("second", date=fake_date, spawn=False)
    OD.take_for(RW.door_key("R1"))
    opened, real = [], builtins.open

    def counting(path, mode="r", *a, **k):
        if "r" in mode:
            opened.append(os.path.basename(str(path)))
        return real(path, mode, *a, **k)
    builtins.open = counting
    try:
        ids = OD.ack_shown(RW.door_key("R1"))
    finally:
        builtins.open = real
    got = sorted(x for x in opened if x.endswith(".jsonl"))
    check(len(ids) == 1 and got == ["marks.jsonl"] and not OD.unread(),
          "read-only-after-a-turn-printed-it (a Stop reads the marks once and the inbox not at all)", got)




def t_a_run_cannot_speak_as_him():
    """On his real door a line as OWNER needs a terminal or a relaying window; a test door takes any caller."""
    import owner_door as OD
    no = OD.refuse_as_owner("OWNER", None, live=True, terminal=False)
    check(bool(no) and "./publish" in no and "rimflow note" in no,
          "a-run-cannot-speak-as-him (no terminal, no relay, his real door: refused)")
    check(OD.refuse_as_owner("OWNER", None, live=True, terminal=True) is None,
          "a-run-cannot-speak-as-him (he types in a terminal: written)")
    check(OD.refuse_as_owner("OWNER", "MESSENGER", live=True, terminal=False) is None,
          "a-run-cannot-speak-as-him (the messenger window relays: written)")
    check(OD.refuse_as_owner("OPERATIONS", None, live=True, terminal=False) is None,
          "a-run-cannot-speak-as-him (a line under another name: written)")
    check(OD.refuse_as_owner("OWNER", None, live=False, terminal=False) is None,
          "a-run-cannot-speak-as-him (a test door: written)")

    # Exercise `owner_door.py say` end to end on a temp folder, simulating is_live()=True and non-tty stdio.
    fresh_state()
    saved_live, saved_stdin = OD.is_live, sys.stdin
    try:
        OD.is_live = lambda root=None: True
        sys.stdin = io.StringIO()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = OD.main(["say", "--no-ledger", "some", "paths"])
        rows, _ = OD.lines()
        check(rc == 2 and len(rows) == 0 and "./publish" in err.getvalue() and "rimflow note" in err.getvalue(),
              "a-run-cannot-speak-as-him (say command refuses exit 2, writes nothing, names ./publish and rimflow note)",
              (rc, len(rows), err.getvalue()))

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = OD.main(["say", "--no-ledger", "--via", "MESSENGER", "relayed", "words"])
        rows, _ = OD.lines()
        check(rc == 0 and len(rows) == 1 and rows[0]["words"] == "relayed words" and rows[0].get("via") == "MESSENGER",
              "a-run-cannot-speak-as-him (say command with --via writes)", (rc, rows, err.getvalue()))

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = OD.main(["say", "--no-ledger", "--who", "OPERATIONS", "seat", "line"])
        rows, _ = OD.lines()
        check(rc == 0 and len(rows) == 2 and rows[1]["who"] == "OPERATIONS" and rows[1]["words"] == "seat line",
              "a-run-cannot-speak-as-him (say command under another --who writes)", (rc, rows, err.getvalue()))
    finally:
        OD.is_live, sys.stdin = saved_live, saved_stdin

    # On a non-live (test) door, say writes as OWNER even with non-tty stdio and no --via.
    saved_stdin = sys.stdin
    try:
        sys.stdin = io.StringIO()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = OD.main(["say", "--no-ledger", "test", "door", "line"])
    finally:
        sys.stdin = saved_stdin
    rows, _ = OD.lines()
    check(rc == 0 and len(rows) == 3 and rows[2]["words"] == "test door line",
          "a-run-cannot-speak-as-him (say command on a test door writes)", (rc, rows, err.getvalue()))


def t_selftest_never_reaches_real_ledger():
    """The selftest binds a temp ledger root, fails loudly if pointed at the real ledger, and owner_door refuses a test
    ledger write to the real ledger even if is_live() is True."""
    import owner_door as OD
    from unittest.mock import patch
    os.environ.pop("RM_UNDER_SELFTEST", None)
    st = fresh_state()
    real_ledger = os.path.realpath(os.path.join(REPO, "infrastructure", "state", "ledger"))
    led = os.environ.get("RIMFLOW_LEDGER") or ""
    items = os.environ.get("RIMFLOW_ITEMS") or ""
    check(bool(led) and os.path.realpath(led).startswith(os.path.realpath(st) + os.sep)
          and not os.path.realpath(led).startswith(real_ledger + os.sep),
          "selftest-temp-ledger-root (fresh_state binds RIMFLOW_LEDGER under temp root)", (led, st))
    check(bool(items) and os.path.realpath(items).startswith(os.path.realpath(st) + os.sep),
          "selftest-temp-ledger-root (fresh_state binds RIMFLOW_ITEMS under temp root)", (items, st))
    check(os.environ.get("RM_UNDER_SELFTEST") == "1",
          "selftest-temp-ledger-root (fresh_state sets RM_UNDER_SELFTEST=1)", os.environ.get("RM_UNDER_SELFTEST"))

    sym = os.path.join(st, "sym_ledger")
    os.symlink(real_ledger, sym)
    guard_fn = globals().get("assert_temp_ledger_root")
    if guard_fn is None:
        check(False, "selftest-temp-ledger-root (assert_temp_ledger_root exists and fails loudly on real ledger)",
              "missing assert_temp_ledger_root")
    else:
        for label, bad_env in (
            ("unset", {}),
            ("real path", {"RIMFLOW_LEDGER": os.path.join(real_ledger, "events.jsonl")}),
            ("symlink to real", {"RIMFLOW_LEDGER": os.path.join(sym, "events.jsonl")}),
        ):
            try:
                guard_fn(bad_env)
                raised = False
            except RuntimeError:
                raised = True
            check(raised, "selftest-temp-ledger-root (fails loudly on %s)" % label)
        check(guard_fn({"RIMFLOW_LEDGER": led}) == led,
              "selftest-temp-ledger-root (stays green on temp ledger path)")

    # Even if is_live() is True (or its guard is bypassed), owner_door must refuse to invoke cli.py against the real
    # ledger under a test process. Patch subprocess so a red run on old code never spawns real cli.py.
    OD.say(WORDS, date=fake_date, spawn=False)
    calls = []

    def sentinel(*a, **k):
        calls.append(a)
        return subprocess.CompletedProcess(a[0] if a else [], 1, stdout="", stderr="sentinel")

    saved_led = os.environ.get("RIMFLOW_LEDGER")
    saved_mark = os.environ.get("RM_UNDER_SELFTEST")
    os.environ["RM_UNDER_SELFTEST"] = "1"
    try:
        with patch.object(OD, "is_live", return_value=True), \
             patch.object(OD.subprocess, "run", side_effect=sentinel), \
             patch.object(OD.subprocess, "Popen", side_effect=sentinel):
            for label, bad_led in (
                ("unset", None),
                ("real path", os.path.join(real_ledger, "events.jsonl")),
                ("symlink to real", os.path.join(sym, "events.jsonl")),
            ):
                calls.clear()
                if bad_led is None:
                    os.environ.pop("RIMFLOW_LEDGER", None)
                else:
                    os.environ["RIMFLOW_LEDGER"] = bad_led
                try:
                    OD.ledger_pass()
                    lp_refused = False
                except OSError:
                    lp_refused = True
                try:
                    OD.spawn_ledger()
                    sp_refused = False
                except OSError:
                    sp_refused = True
                check(lp_refused and sp_refused and not calls,
                      "selftest-temp-ledger-root (owner_door refuses real ledger write under test even if live: %s)" % label,
                      (lp_refused, sp_refused, len(calls)))
    finally:
        if saved_led is None:
            os.environ.pop("RIMFLOW_LEDGER", None)
        else:
            os.environ["RIMFLOW_LEDGER"] = saved_led
        if saved_mark is None:
            os.environ.pop("RM_UNDER_SELFTEST", None)
        else:
            os.environ["RM_UNDER_SELFTEST"] = saved_mark
    # STAYS GREEN: non-test process on real ledger is not refused by _guard_ledger
    guard_ledger = getattr(OD, "_guard_ledger", None)
    if guard_ledger is None:
        check(False, "selftest-temp-ledger-root (owner_door._guard_ledger exists)", "missing _guard_ledger")
    else:
        import test_process as TP
        saved_led = os.environ.pop("RIMFLOW_LEDGER", None)
        try:
            with patch.object(TP, "under_test", return_value=False):
                guard_ledger()
            prod_ok = True
        except OSError:
            prod_ok = False
        finally:
            if saved_led is not None:
                os.environ["RIMFLOW_LEDGER"] = saved_led
        check(prod_ok, "selftest-temp-ledger-root (stays green for non-test production process)")


def overlay(name, text):
    """-> a temp tree that mirrors this repo by symlinks, with rimflow/<name> a real file holding `text`. Each
    module's own HERE and REPO then point into the overlay, so the mutant runs with all its neighbours."""
    root = tempfile.mkdtemp(prefix="owner_door_mut_")
    parts = REL.split(os.sep)
    real, fake = REPO, root
    for depth in range(len(parts) + 1):
        keep = parts[depth] if depth < len(parts) else name
        for e in os.listdir(real):
            if e != keep:
                os.symlink(os.path.join(real, e), os.path.join(fake, e))
        if depth < len(parts):
            real, fake = os.path.join(real, keep), os.path.join(fake, keep)
            os.mkdir(fake)
    with open(os.path.join(fake, name), "w", encoding="utf-8") as f:
        f.write(text)
    return root


def mutants():
    """-> 0 when the unmutated overlay passes and each planted fault fails."""
    plants = [
        ("owner_door.py", '"words": words,', '"words": " ".join(words.split()),', "the words are joined"),
        ("owner_door.py", " and m.get(\"to\") == to}", "}", "a Stop reads lines shown to another session"),
        ("owner_door.py", "LEDGERED_EVS = (\"ledger\",)", "LEDGERED_EVS = ()", "the ledger is written twice"),
        ("owner_door.py", "ev=\"shown\"", "ev=\"read\"", "showing marks a line read"),
        ("owner_door.py", "or via or not live or terminal:", "or via or not live or True:", "a run speaks as him"),
        ("owner_door.py", "if no:\n                print(\"refused: %s\" % no, file=sys.stderr)\n                return 2",
         "if False:\n                return 2", "say skips refuse_as_owner"),
        ("run_end_wake.py", "runs or door", "runs", "the Stop waiter needs a run end to deliver the door"),
        ("seat_restart.py", "    _wake_door(seat)\n    sch, bad", "    sch, bad", "the wake prints no door line"),
        ("role_launch.py", "lines += _door_lines(role, unit)", "pass", "the quick run carries no door line"),
        ("owner_door.py", "if run is None and not is_live(root):", "if False:", "a test door writes the real ledger"),
        ("owner_door.py", "if under_test() and _ledger_is_real():", "if False:", "a test process writes the real ledger"),
        ("owner_door.py", "return resolved == real or resolved.startswith(real + os.sep)", "return False",
         "explicit real RIMFLOW_LEDGER slips past test guard"),
        ("seat_restart.py", "    _wake_door(seat)\n    sch, bad = _read_schedule()",
         "    sch, bad = _read_schedule()\n    _wake_door(seat)", "the door comes after the schedule line"),
    ]
    bad = 0
    for src, old, new, why in [("owner_door.py", "", "", "unmutated")] + plants:
        text = open(os.path.join(HERE, src), encoding="utf-8").read()
        if old and old not in text:
            print("FAIL  MUTANT NOT PLANTED (its text is gone): %s: %s" % (src, why))
            bad += 1
            continue
        root = overlay(src, text.replace(old, new, 1) if old else text)
        mut_tmp = tempfile.mkdtemp(prefix="owner_door_mut_state_")
        env = dict(os.environ, RM_UNDER_SELFTEST="1", RM_DISPATCHER_STATE=mut_tmp,
                   RM_CONDUCTOR_LOG=os.path.join(mut_tmp, "conductor_log.md"),
                   RIMFLOW_LEDGER=os.path.join(mut_tmp, "ledger", "events.jsonl"),
                   RIMFLOW_ITEMS=os.path.join(mut_tmp, "items"))
        env.pop("RM_OWNER_DOOR_DIR", None)
        assert_temp_ledger_root(env)
        try:
            r = subprocess.run([sys.executable, os.path.join(root, REL, os.path.basename(__file__))],
                               capture_output=True, text=True, env=env, timeout=600)
        finally:
            shutil.rmtree(root, ignore_errors=True)
            shutil.rmtree(mut_tmp, ignore_errors=True)
        ok = (r.returncode == 0) == (not old)
        print("%s  mutant %s: %s (exit %d)" % ("PASS" if ok else "FAIL", src, why, r.returncode))
        if not ok and not old:
            print(r.stdout[-1500:] + r.stderr[-1500:])
        bad += 0 if ok else 1
    return 1 if bad else 0


def main(argv):
    if os.environ.get("RIMFLOW_LEDGER"):
        assert_temp_ledger_root()
    if "--mutants" in argv:
        return mutants()
    os.environ["RM_UNDER_SELFTEST"] = "1"
    sys.path.insert(0, HERE)
    for t in (t_one_command_one_line, t_one_command_one_line_edges, t_the_words_whole, t_shown_at_the_ended_turn, t_read_only_after_a_turn_printed_it, t_a_run_cannot_speak_as_him,
              t_no_line_lost_at_a_restart, t_first_in_the_wake, t_the_quick_run_carries_them,
              t_his_words_on_the_ledger_once, t_a_test_process_reads_no_real_door,
              t_selftest_never_reaches_real_ledger):
        t()
    fresh_state()
    print("%d failed" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
