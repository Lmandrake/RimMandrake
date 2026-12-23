#!/usr/bin/env python3
"""The two Conductor wake commands share one compact view. The full context remains available on demand."""

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_wake_reads_once_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(TMP, "claude")
os.environ["AGENT_SEAT"] = "BENCH"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import handoff  # noqa: E402
import doorbell  # noqa: E402
import owed  # noqa: E402
import seat_restart as SR  # noqa: E402
import wake_words as WW  # noqa: E402

RESULTS = []
LOG = os.path.join(TMP, "conductor_log.md")
CLONE = os.path.join(TMP, "clone")
OLD_TX = os.path.join(TMP, "old.jsonl")
LAST = "LAST_REPLY_MARK the old window said this"
OWED = "OWED_MARK an owed act"
TAIL = "LOG_TAIL_MARK a log line"


def check(ok, what, got=None):
    RESULTS.append((bool(ok), what, got))


def fixture():
    os.makedirs(os.path.join(CLONE, WW.SHARDS), exist_ok=True)
    for shard in ("OWNER", "BENCH"):
        open(os.path.join(CLONE, WW.SHARDS, shard + ".jsonl"), "w").close()
    with open(LOG, "w") as f:
        f.write("an old line\n" + TAIL + "\n")
    with open(OLD_TX, "w") as f:
        f.write(json.dumps({"type": "user", "timestamp": "2026-11-26T02:00:00Z", "message": {"content": "hi"}}) + "\n")
    os.makedirs(SR.restart_dir(), exist_ok=True)


@contextlib.contextmanager
def window(session):
    """This process is the Conductor window `session`; every reader outside the wake's own text is a fixture."""
    sch = {"seat_restart": {"enabled": True, "seats": {"BENCH": {"kind": "conductor", "seat_log": LOG}}},
           "seats": {"BENCH": {"session_name": "CONDUCTOR", "clone": CLONE}}}
    saved = {}

    def put(mod, name, val):
        saved[(mod, name)] = getattr(mod, name)
        setattr(mod, name, val)
    put(SR, "_schedule", lambda: sch)
    put(doorbell, "claude_ancestor", lambda *a, **k: 4242)
    put(SR, "session_file", lambda pid: {"sessionId": session, "name": "CONDUCTOR", "entrypoint": "cli"})
    put(SR, "transcript_for", lambda me, cfg: os.path.join(TMP, session + ".jsonl"))
    put(SR, "last_dead_window", lambda cfg, me=None: (OLD_TX, LAST))
    put(SR, "last_assistant_text", lambda *a, **k: LAST)
    put(SR, "hard_stop_reason", lambda: None)
    put(SR, "_compact_owed", lambda seat: [OWED])
    put(SR, "_wake_direct", lambda seat: [])     # the open direct lines read the live ledger: selftest_open_direct_lines.py
    put(SR, "_wake_said_lines", lambda full=True: [])
    put(SR, "_live_jobs", lambda: ["LIVE_JOB_MARK"])
    put(handoff, "_seat_restart", lambda: SR)
    put(handoff, "seat", lambda: "BENCH")
    put(handoff, "previous_handoff", lambda **kw: (None, None))
    put(handoff, "ledger_state_line", lambda **kw: "")
    put(owed, "wake_lines", lambda repo, *a, **k: ["", owed.WAKE_HEAD, OWED])
    put(WW, "read_holds", lambda: ({}, None))
    for quiet in ("_wake_conductor", "_wake_helpers", "_wake_receipts", "_wake_designer_turns"):
        put(SR, quiet, lambda *a, **k: None)
    try:
        yield
    finally:
        for (mod, name), val in saved.items():
            setattr(mod, name, val)


def run(fn, **ns):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fn(argparse.Namespace(**ns))
    return out.getvalue()


def counts(text):
    return {"log tail": text.count(TAIL), "owed list": text.count(OWED), "last reply": text.count(LAST)}


def restart_wake(full=False):
    return run(SR.cmd_wake, seat="BENCH", lines=40, gen=None, again=False, full=full)


def handoff_wake():
    with contextlib.redirect_stdout(io.StringIO()) as out:
        handoff.wake()
    return out.getvalue()


def t_short_wakes_print_once_in_either_order():
    word = "OWNER_WORD_MARK keep the short wake readable"
    for session, first, second in (("W-restart", restart_wake, handoff_wake),
                                    ("W-handoff", handoff_wake, restart_wake)):
        with window(session), patch.object(WW.Wake, "word_blocks", return_value=[word]):
            a, b = first(), second()
        check(counts(a) == {"log tail": 0, "owed list": 1, "last reply": 0} and "LIVE_JOB_MARK" in a,
              "first wake prints the compact context", a)
        check(OWED not in b and "LIVE_JOB_MARK" not in b and "wake --seat BENCH --full" in b,
              "second wake only points to the full command", b)
        check(a.count(word) == 1 and word not in b,
              f"{first.__name__} first: only the first short wake prints the owner's words exactly once", (a, b))


def t_cut_words_print_once():
    """RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE: on 2026-12-04 the window f1f1cbb7 ran the restart
    wake and handoff.py --wake in one call. His words overflowed the byte budget, so no stamp was written, and the
    second wake printed the same cut words again (about 8,000 characters twice)."""
    blocks = ["WORD_MARK %d " % i + "x" * 600 for i in range(30)]
    with window("W-cut"), patch.object(WW.Wake, "word_blocks", lambda self, short=False: blocks):
        a, b = restart_wake(), handoff_wake()
    check("WORD_MARK 0" in a and "More entries" in a, "the first wake prints the words that fit and says more exist", a)
    check("WORD_MARK" not in b and "wake --seat BENCH --full" in b and "seat_restart.py words --seat BENCH" in b,
          "the second wake prints no cut words again, and names the full wake and the words command", b)
    with window("W-cut-other"), patch.object(WW.Wake, "word_blocks", lambda self, short=False: blocks):
        c = restart_wake()
    check("WORD_MARK 0" in c, "another window still gets the words", c)


def _wake_of_his(messages, session, words=("WORD_MARK",), **patches):
    """One short wake of a window that a context restart made: `messages` are what he typed to the old window."""
    real = _REAL_WAKE_CONDUCTOR
    d = os.path.join(TMP, session)
    os.makedirs(d, exist_ok=True)
    old = os.path.join(d, "old.jsonl")
    with open(old, "w", encoding="utf-8") as f:
        for n, text in enumerate(messages):
            f.write(json.dumps({"type": "user", "origin": {"kind": "human"}, "promptSource": "typed", "uuid": "u%d" % n,
                                "timestamp": "2026-12-22T17:0%d:00Z" % n, "message": {"role": "user", "content": text}}) + "\n")
    rec = {"seat": "BENCH", "gen": "g-his", "session_id": "old", "tx_path": old, "tx_offset": 0,
           "killed_at": 1797958894.0, "ticket": SR.CONTEXT_TICKET}
    with window(session), patch.object(SR, "_wake_conductor", real), patch.object(SR, "_rewrite_own_killed", return_value=True), \
            patch.object(SR, "_read_json", return_value=rec), patch.object(SR, "answered", return_value=False), \
            patch.object(WW.Wake, "word_blocks", lambda self, short=False: list(words)), (
                patch.multiple(SR, **patches) if patches else contextlib.nullcontext()):
        return restart_wake()


_REAL_WAKE_CONDUCTOR = SR._wake_conductor


def t_his_unanswered_messages_are_whole_in_the_short_wake():
    """The page has a byte budget. His messages to the old window stand outside it: none is cut and none is left for the
    full wake. A message too long for one command's output goes to a file that the page orders read."""
    long_one = "FIRST_START " + "word " * 1800 + "FIRST_END"          # 9,000 characters: past WAKE_BYTES alone
    out = _wake_of_his([long_one, "SECOND_MESSAGE stop the run"], "W-his-long")
    check(long_one in out and "SECOND_MESSAGE stop the run" in out, "each message is whole past the page's budget", out)
    check(OWED in out and "LIVE JOBS: LIVE_JOB_MARK 1" in out, "the count lines still print beside his long message", out)
    huge = "HUGE_START " + "word " * 8000 + "HUGE_END"
    out = _wake_of_his([huge, "SECOND_MESSAGE stop the run"], "W-his-huge")
    path = next((w for line in out.splitlines() if line.startswith("READ THIS FILE WHOLE NOW") for w in line.split()
                 if w.startswith("/")), None)
    check(path and huge in open(path, encoding="utf-8").read() and "SECOND_MESSAGE stop the run" in out
          and len(out) < 30000, "a message past one command's output is whole in the file the page names", out[:600])
    with patch.object(SR, "_his_message_file", return_value=None):
        check(huge in _wake_of_his([huge], "W-his-nofile"), "a file that cannot be written: the message itself prints")


def t_the_count_lines_print_whatever_is_cut():
    """A count line names a list and its command; a list that hid one would read as nothing to do."""
    said = ["== HIS WORDS STILL OPEN: 90 (cmd said list)"] + ["  UNBOUND S%03d %s" % (n, "u" * 100) for n in range(90)]
    owed_l = ["OWED 40 (cmd queue)"] + ["  STOP, you decide: %d %s" % (n, "s" * 100) for n in range(40)]
    direct = ["OPEN DIRECT LINES (87) (cmd queue)"]
    logs = ["LOG_LINE %d %s" % (n, "l" * 300) for n in range(40)]
    out = _wake_of_his(["his short message"], "W-counts", _wake_said_lines=lambda full=True: said,
                       _compact_owed=lambda seat: owed_l, _wake_direct=lambda seat: direct,
                       _wake_conductor_log_lines=lambda *a: ("== CONDUCTOR LOG (40 line(s))", logs, None),
                       _wake_records=lambda n=5: ["== YOUR RECORDS"] + ["r" * 390] * 5)
    for head in (said[0], owed_l[0], direct[0], "== CONDUCTOR LOG (40", "== LIVE JOBS: LIVE_JOB_MARK 1", "WORD_MARK",
                 "his short message", "More entries in the full wake."):
        check(head in out, "the page keeps its line `%s` beside long lists" % head[:40], out)
    check(len(out.encode("utf-8")) <= SR.WAKE_BYTES, "the page stays in its budget (%d bytes)" % len(out.encode("utf-8")))
    out = _wake_of_his(["his short message"], "W-counts-words", words=["w" * 20] * 400, _wake_said_lines=lambda full=True: said,
                       _compact_owed=lambda seat: owed_l, _wake_direct=lambda seat: direct,
                       _wake_conductor_log_lines=lambda *a: ("== CONDUCTOR LOG (40 line(s))", logs, None),
                       _wake_records=lambda n=5: [])
    check(all(h in out for h in (said[0], owed_l[0], direct[0], "== CONDUCTOR LOG (40", "== LIVE JOBS: LIVE_JOB_MARK 1")),
          "a long list of his recorded words hides no count line", out)
    few = _wake_of_his(["his short message"], "W-few", _wake_said_lines=lambda full=True: said[:3],
                       _compact_owed=lambda seat: owed_l[:3], _wake_records=lambda n=5: [])
    check(all(x in few for x in said[1:3] + owed_l[1:3]) and "More entries" not in few,
          "a short list prints each act line and says nothing was cut", few)


def t_a_dead_windows_receipts_are_in_the_short_wake():
    """2026-12-23: the short wake left the receipts out, so three requested resets each left a receipt nobody acked, and
    each one raised an alarm and a model run for a check that the new window had already started again."""
    import helper_receipts as HR
    sid = "dead0001-0000-4000-8000-000000000001"
    at = {"timestamp": "2026-12-23T23:34:00Z"}
    recs = [dict(at, type="assistant", message={"role": "assistant", "stop_reason": "tool_use", "content": [
                {"type": "tool_use", "id": "tu1", "name": "Bash",
                 "input": {"command": "sleep 9000; EVENING_CHECK " + "x" * 400, "run_in_background": True}}]}),
            dict(at, type="user", message={"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "tu1", "content":
                 "Command running in background with ID: bgev1. Output is being written to: /t/tasks/bgev1.output."}]}),
            dict(at, type="assistant", message={"role": "assistant", "stop_reason": "end_turn",
                                                "content": [{"type": "text", "text": "ok"}]})]
    tx = SR.transcript_path(CLONE, sid)
    os.makedirs(os.path.dirname(tx), exist_ok=True)
    with open(tx, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in recs))
    killed = SR.killed_path("BENCH")
    SR._write_json(killed, {"seat": "BENCH", "gen": "g-rcpt", "session_id": sid, "tx_path": tx, "tx_offset": 0,
                            "killed_at": 1798068922.0, "ticket": SR.CONTEXT_TICKET})
    os.makedirs(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "sessions"), exist_ok=True)     # no window is alive
    try:
        with window("W-receipt"):
            out = restart_wake()
        line = next((x for x in out.splitlines() if "bgev1" in x), "")
        check("RECEIPTS of dead windows, not acked: 1." in out and "helper_receipts.py ack --seat BENCH" in out,
              "the short wake counts the open receipt and gives the ack command", out)
        check("NO READER" in line and "EVENING_CHECK" in line and "dead0001" in line and len(line) <= HR.SHORT_CHARS,
              "the short wake names the lost background command in one cut line", line)
        with window("W-receipt-tight"), patch.object(SR, "WAKE_BYTES", 900):
            tight = restart_wake()
        check("RECEIPTS of dead windows, not acked: 1." in tight, "a full page keeps the receipts' count line", tight)
        HR.ack("BENCH", "dead0001")
        with window("W-receipt-acked"):
            after = restart_wake()
        check("RECEIPTS" not in after, "an acked receipt is not in the next wake", after)
        with window("W-receipt-blind"), patch.object(HR, "open_receipts", side_effect=OSError("disk")):
            blind = restart_wake()
        check("RECEIPTS UNMEASURED" in blind and OWED in blind, "receipts that cannot be read are said; the wake goes on", blind)
    finally:
        os.remove(killed)
        os.remove(tx)


def t_full_wake_holds_what_the_short_page_counts():
    """The short page gives counts. The full wake prints each list: his open words, the records, the live jobs."""
    seen = []

    def said(full=True):
        seen.append(full)
        return ["SAID_WHOLE_LIST"] if full else ["SAID_COUNT"]
    with window("W-full-lists"), patch.multiple(SR, _wake_said_lines=said, _wake_records=lambda n=5: ["RECORD_MARK"]):
        short, full = restart_wake(), restart_wake(full=True)
    check("SAID_COUNT" in short and "SAID_WHOLE_LIST" not in short and "RECORD_MARK" in short, "the short page counts", short)
    check("SAID_WHOLE_LIST" in full and "RECORD_MARK" in full and "LIVE_JOB_MARK" in full,
          "the full wake prints his open words, the records and each live job", full)


def t_full_context_is_available_after_the_short_wake():
    with window("W-full"):
        restart_wake()
        first = restart_wake(full=True)
        again = run(SR.cmd_last_reply, seat="BENCH", again=True, lines=40)
    for text in (first, again):
        check(all(n == 1 for n in counts(text).values()), "the full command shows the log, owed list and last reply", text)


def t_full_wake_prints_the_handoff_after_either_short_wake():
    name = "handoff.md"
    marker = "HANDOFF_BODY_MARK carry this decision into the next window"
    with open(os.path.join(TMP, name), "w", encoding="utf-8") as f:
        f.write("## Carry forward\n" + marker + "\n")
    for short in (restart_wake, handoff_wake):
        with window("W-handoff-body-" + short.__name__), patch.object(handoff, "HANDOFFS", TMP), \
                patch.object(handoff, "previous_handoff", return_value=(name, None)):
            short()
            full = restart_wake(full=True)
        check(full.count(marker) == 1, "full wake prints the committed handoff after " + short.__name__, full)


def t_full_context_uses_the_requested_seat():
    with window("W-explicit"), patch.object(handoff, "seat", return_value="OTHER"), \
            patch.object(handoff, "previous_handoff", return_value=(None, None)) as pick:
        text = restart_wake(full=True)
    check("no committed handoff for BENCH" in text and pick.call_args.kwargs.get("seat_name") == "BENCH",
          "the full BENCH wake reads BENCH's handoff from another seat's shell", text)


def t_wake_prints_conductor_log_lines_since_goodbye():
    """RIMMANDRAKE_SEAT_RESTART_PY_WAKE_PRINT_EVERY_CONDUCTOR_LOG: wake prints every Conductor log line since the old
    window's goodbye matching the watched tags (excluding restart:BENCH), clipped via fulltext.clip with a count; none
    prints a zero count; unreadable prints COULD NOT LOOK; restart prompt orders acting on them before ending."""
    import datetime
    import install_wt_seat_profiles as W
    goodbye_ts = datetime.datetime(2026, 12, 5, 22, 30, 0, tzinfo=datetime.timezone.utc).timestamp()
    rec = {"gen": "g-log", "session_id": "old-sess", "input_ts": goodbye_ts, "killed_at": goodbye_ts + 5,
           "aborted": "test"}
    long_msg = "X" * 700
    flog = os.path.join(TMP, "wake_conductor_log.md")
    with open(flog, "w", encoding="utf-8") as f:
        f.write(
            "2026-12-05T20:00:00Z — NEEDS CONDUCTOR (old): BEFORE_GOODBYE_LINE\n"
            "2026-12-05T23:05:00Z — NEEDS CONDUCTOR (door): AFTER_GOODBYE_LINE " + long_msg + "\n"
            "2026-12-05T23:06:00Z — DETACHED RUN ENDED: rm-detached-x ended success\n"
            "2026-12-05T23:07:00Z — DISPATCHER ESCALATION (restart:BENCH): IGNORE_SELF_RESTART\n"
        )
        f.write("2026-12-05T23:08:00Z — DISPATCHER ESCALATION (worker): WORKER_ALERT\n"
                "2026-12-05T23:09:00Z — HUNT OPENED: HUNT_ALERT\n"
                "2026-12-05T23:10:00Z — SHORT OF X OF Y: SHORT_ALERT\n"
                "2026-12-05T23:11:00Z — LONG ON ONE CHECK: LONG_ALERT\n"
                "2026-12-05T23:12:00Z — CEILING SPENT: CEILING_ALERT\n")
    markers = ("AFTER_GOODBYE_LINE", "rm-detached-x", "WORKER_ALERT", "HUNT_ALERT",
               "SHORT_ALERT", "LONG_ALERT", "CEILING_ALERT")
    saved_log = os.environ.get("RM_CONDUCTOR_LOG")
    os.environ["RM_CONDUCTOR_LOG"] = flog
    try:
        with window("W-log-with-lines"), patch.object(SR, "_read_json", return_value=rec):
            out = restart_wake()
        check("CONDUCTOR LOG (7 line(s)" in out and all(marker in out for marker in markers)
              and "BEFORE_GOODBYE_LINE" not in out and "IGNORE_SELF_RESTART" not in out
              and "(+" in out and flog in out,
              "wake prints all seven watched tags after goodbye (clipped, excluding pre-goodbye and restart:BENCH)", out)

        # Full wake also prints the matching Conductor log lines since goodbye
        with window("W-log-full"), patch.object(SR, "_read_json", return_value=rec):
            out_full = restart_wake(full=True)
        check("CONDUCTOR LOG (7 line(s)" in out_full and all(marker in out_full for marker in markers)
              and "BEFORE_GOODBYE_LINE" not in out_full and "IGNORE_SELF_RESTART" not in out_full,
              "full wake prints matching Conductor log lines since goodbye", out_full)

        # When WAKE_BYTES drops a log line, log_cursor.json is NOT advanced past EOF so the standing watcher delivers it
        import run_end_wake as RW
        cpath = RW.log_cursor_path()
        if os.path.exists(cpath):
            os.remove(cpath)
        with window("W-log-overflow"), patch.object(SR, "_read_json", return_value=rec), \
                patch.object(SR, "WAKE_BYTES", 450):
            restart_wake()
        check(not os.path.exists(cpath),
              "compact wake does not advance log_cursor.json when WAKE_BYTES drops log lines",
              os.path.exists(cpath))

        # Fixture with no matching lines after goodbye -> prints 0 line(s)
        with open(flog, "w", encoding="utf-8") as f:
            f.write("2026-12-05T20:00:00Z — NEEDS CONDUCTOR (old): ONLY_BEFORE\nplain chatter\n")
        with window("W-log-empty"), patch.object(SR, "_read_json", return_value=rec):
            out0 = restart_wake()
        check("CONDUCTOR LOG (0 line(s)" in out0 and "ONLY_BEFORE" not in out0,
              "wake prints a zero count when no Conductor log lines arrived after goodbye", out0)

        # Unreadable / missing log -> COULD NOT LOOK, never 0 line(s)
        os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "missing_dir", "no_log.md")
        with window("W-log-missing"), patch.object(SR, "_read_json", return_value=rec):
            out_err = restart_wake()
        check("CONDUCTOR LOG: COULD NOT LOOK" in out_err and "0 line(s)" not in out_err,
              "unreadable Conductor log prints COULD NOT LOOK, never a zero count", out_err)
    finally:
        if saved_log is None:
            os.environ.pop("RM_CONDUCTOR_LOG", None)
        else:
            os.environ["RM_CONDUCTOR_LOG"] = saved_log

    for label, text in (("CONDUCTOR_PROMPT", SR.CONDUCTOR_PROMPT), ("WAKE_PROMPT[BENCH]", W.WAKE_PROMPT["BENCH"])):
        check("Conductor log" in text and "act on" in text,
              f"{label} tells the fresh window to act on Conductor log lines before ending", text)


def _tx(records):
    fd, p = tempfile.mkstemp(suffix=".jsonl", dir=TMP)
    with os.fdopen(fd, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    return p


def _say(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def _his(text):
    return {"type": "user", "origin": {"kind": "human"}, "promptSource": "typed", "timestamp": "2026-12-11T03:28:43Z",
            "message": {"content": text}}


def _ring(text):
    return {"type": "user", "origin": {"kind": "task-notification"}, "promptSource": "system",
            "message": {"content": "<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n" + text}}


def _last_reply(path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        SR._wake_last_reply({"tx_path": path, "session_id": "old", "killed_at": 1797000000, "source": "backstop"})
    return out.getvalue()


def t_his_reply_shows_when_a_machine_reply_covers_it():
    """MEASURED in window C (2026-12-05..12, design/specs/2026-12-04-conductor-review/remeasure_week.md): in 34 of 50
    Conductor restarts the old window's last reply answered a machine event (a run-end wake, a prod) and covered its
    reply to his last message. On 2026-12-10 8:38 PM PST he asked a fresh window "what your response was when I sent a
    very large message to you tonight": the wake had shown the run-end reply."""
    mine = "Your large message, answered:\n- the 50-second order is gone"
    out = _last_reply(_tx([_his("a very large message"), _say("working on it"), _say(mine),
                           {"type": "queue-operation", "operation": "enqueue", "content": "<task-notification>x"},
                           _ring("[RimFlow] 1 detached run(s) ended (run_end_wake.py)"),
                           _say("This run's result is the judge-pin fix.")]))
    check(mine in out and "working on it" in out and "REPLY TO HIS LAST MESSAGE" in out and "a very large message" in out,
          "a reply to him covered by a machine reply is shown whole (each of its texts), with the head of his message", out)
    check("judge-pin" in out and out.find("judge-pin") < out.find("Do not copy it") < out.find(mine)
          < out.find("Copy it whole"), "the machine's last reply still shows, marked not to copy; his reply is the copy", out)
    out = _last_reply(_tx([_his("q"), _say(mine)]))
    check(mine in out and "REPLY TO HIS LAST MESSAGE" not in out, "no second block when his reply is the last reply", out)
    out = _last_reply(_tx([_ring("[RimFlow] ring"), _say("a machine reply")]))
    check("REPLY TO HIS LAST MESSAGE" not in out, "no message of his: one block", out)
    out = _last_reply(_tx([_his("q"), _ring("[RimFlow] ring"), _say("a machine reply")]))
    check("REPLY TO HIS LAST MESSAGE" not in out, "no reply to him before the machine came: one block", out)
    with patch.object(SR, "reply_to_his_last", side_effect=RuntimeError("boom")):
        out = _last_reply(_tx([_his("q"), _say(mine), _ring("[RimFlow] ring"), _say("a machine reply")]))
    check("a machine reply" in out and "Copy it whole" in out and "REPLY TO HIS LAST MESSAGE" not in out,
          "a failure of the read leaves the last reply alone, as before", out)


def guarded(t):
    try:
        t()
    except Exception as e:  # noqa: BLE001 - a test that raises is a failed promise, named
        check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))


def main():
    fixture()
    guarded(t_short_wakes_print_once_in_either_order)
    guarded(t_cut_words_print_once)
    guarded(t_his_unanswered_messages_are_whole_in_the_short_wake)
    guarded(t_the_count_lines_print_whatever_is_cut)
    guarded(t_a_dead_windows_receipts_are_in_the_short_wake)
    guarded(t_full_wake_holds_what_the_short_page_counts)
    guarded(t_full_context_is_available_after_the_short_wake)
    guarded(t_full_wake_prints_the_handoff_after_either_short_wake)
    guarded(t_full_context_uses_the_requested_seat)
    guarded(t_wake_prints_conductor_log_lines_since_goodbye)
    guarded(t_his_reply_shows_when_a_machine_reply_covers_it)
    for ok, what, got in RESULTS:
        print(("PASS " if ok else "FAIL ") + what)
        if not ok and got is not None:
            print("   got: %s" % str(got)[:1500])
    bad = sum(1 for ok, _, _ in RESULTS if not ok)
    print("%s: %d of %d failed" % ("FAIL" if bad else "ALL PASS", bad, len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
