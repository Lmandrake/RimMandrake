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
    for session, first, second in (("W-restart", restart_wake, handoff_wake),
                                    ("W-handoff", handoff_wake, restart_wake)):
        with window(session):
            a, b = first(), second()
        check(counts(a) == {"log tail": 0, "owed list": 1, "last reply": 0} and "LIVE_JOB_MARK" in a,
              "first wake prints the compact context", a)
        check(OWED not in b and "LIVE_JOB_MARK" not in b and "wake --seat BENCH --full" in b,
              "second wake only points to the full command", b)


def t_cut_words_print_once():
    """RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE: on 2026-12-04 the window f1f1cbb7 ran the restart
    wake and handoff.py --wake in one call. His words overflowed the byte budget, so no stamp was written, and the
    second wake printed the same cut words again (about 8,000 characters twice)."""
    blocks = ["WORD_MARK %d " % i + "x" * 600 for i in range(30)]
    with window("W-cut"), patch.object(WW.Wake, "word_blocks", lambda self: blocks):
        a, b = restart_wake(), handoff_wake()
    check("WORD_MARK 0" in a and "More entries" in a, "the first wake prints the words that fit and says more exist", a)
    check("WORD_MARK" not in b and "wake --seat BENCH --full" in b and "seat_restart.py words --seat BENCH" in b,
          "the second wake prints no cut words again, and names the full wake and the words command", b)
    with window("W-cut-other"), patch.object(WW.Wake, "word_blocks", lambda self: blocks):
        c = restart_wake()
    check("WORD_MARK 0" in c, "another window still gets the words", c)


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


def guarded(t):
    try:
        t()
    except Exception as e:  # noqa: BLE001 - a test that raises is a failed promise, named
        check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))


def main():
    fixture()
    guarded(t_short_wakes_print_once_in_either_order)
    guarded(t_cut_words_print_once)
    guarded(t_full_context_is_available_after_the_short_wake)
    guarded(t_full_wake_prints_the_handoff_after_either_short_wake)
    guarded(t_full_context_uses_the_requested_seat)
    for ok, what, got in RESULTS:
        print(("PASS " if ok else "FAIL ") + what)
        if not ok and got is not None:
            print("   got: %s" % str(got)[:1500])
    bad = sum(1 for ok, _, _ in RESULTS if not ok)
    print("%s: %d of %d failed" % ("FAIL" if bad else "ALL PASS", bad, len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
