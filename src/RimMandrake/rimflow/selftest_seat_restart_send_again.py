#!/usr/bin/env python3
"""selftest_seat_restart_send_again.py — B4 'send it again' line on the Conductor's goodbye wake
(CONDUCTOR_PROMPT_WIRE_SEND_IT_AGAIN_LINE; design/RimMandrake/conductor_briefing_2026-10-28.md B4).

  S1 a real goodbye-restart wake prints SAY FIRST + the exact B4 line, before his recovered messages
  S2 the line is printed even when the old transcript is unreadable (the UNMEASURED path)
  S3 NEGATIVE: no restart record, or an aborted restart (nobody was killed), prints no such line
  S4 cmd_wake's Conductor branch reaches _wake_conductor (the line is on the wake path, not dead code)
All in a temp dir; no window is killed or launched.
"""
import contextlib
import io
import inspect
import json
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_send_again_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_SAID_REPO"] = TMP
os.environ["RM_SAID_SPOOL"] = os.path.join(TMP, "spool.jsonl")
os.environ["RM_SEAT_LOG_DIR"] = os.path.join(TMP, "seat_log")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import seat_restart as SR  # noqa: E402

FAILS = []
LINE = "If you wrote in the last few minutes and I do not answer it, send it again."
CFG = {"kind": "conductor", "grace_s": 120, "goodbye_quiet_s": 600}


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def _tx(name, recs):
    p = os.path.join(TMP, name + ".jsonl")
    with open(p, "w") as f:
        f.write("\n".join(json.dumps(r) for r in recs) + "\n")
    return p


def _u(ts, text):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": text},
            "origin": {"kind": "human"}, "promptSource": "typed"}


def _wake(rec, root):
    os.makedirs(os.path.join(root, "restart"), exist_ok=True)
    out = io.StringIO()
    real = SR.transcript_for
    try:
        SR.transcript_for = lambda me, cfg: "/tx/" + me["sessionId"]
        with contextlib.redirect_stdout(out):
            SR._wake_conductor("BENCH", CFG, rec, root=root, me={"sessionId": "fresh"})
    finally:
        SR.transcript_for = real
    return out.getvalue()


def test_s1_line_on_real_wake():
    old = _tx("s1_old", [_u("1970-01-12T13:45:00Z", "goodbye")])
    off = os.path.getsize(old)
    with open(old, "a") as f:
        f.write(json.dumps(_u("1970-01-12T13:46:00Z", "LATE_MESSAGE_H1")) + "\n")
    rec = {"seat": "BENCH", "session_id": "sid-old", "killed_at": 1e6, "req_ts": 1e6, "gen": "g1",
           "tx_path": old, "tx_offset": off}
    SR.write_killed("BENCH", rec)
    try:
        with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": CFG},
                            hard_stop_reason=lambda: None, _wake_words=lambda *args: None,
                            _wake_direct=lambda seat: [], _compact_owed=lambda seat: [], _live_jobs=lambda: []), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen="g1", again=False, full=False))
        got = out.getvalue()
    finally:
        os.unlink(SR.killed_path("BENCH"))
    check(LINE in got and "SAY FIRST" in got, "S1 a goodbye wake prints the B4 line (%r)" % got[:300])
    check(SR.SEND_IT_AGAIN == LINE, "S1 the constant is the B4 text word for word")
    check(0 <= got.find("SAY FIRST") < got.find(LINE) < got.find("LATE_MESSAGE_H1"),
          "S1 the line comes before his recovered messages")


def test_s2_line_when_unreadable():
    rec = {"seat": "BENCH", "session_id": "sid-old", "killed_at": 1e6, "req_ts": 1e6, "gen": "g2",
           "tx_path": os.path.join(TMP, "missing.jsonl"), "tx_offset": 10}
    got = _wake(rec, os.path.join(TMP, "s2"))
    check("UNMEASURED" in got and LINE in got, "S2 the line is said even when the old transcript is unreadable (%r)" % got[:300])


def test_s3_negative_no_restart():
    got = _wake({}, os.path.join(TMP, "s3a"))
    check(LINE not in got and "no restart record" in got, "S3 no restart record: no line (%r)" % got[:200])
    got = _wake({"seat": "BENCH", "gen": "g3", "aborted": "held by a helper"}, os.path.join(TMP, "s3b"))
    check(LINE not in got and "ABORTED" in got, "S3 an aborted restart: no line (%r)" % got[:200])


def test_s4_on_the_wake_path():
    src = inspect.getsource(SR.cmd_wake)
    check('cfg.get("kind") == "conductor"' in src and "_wake_conductor(" in src,
          "S4 cmd_wake's Conductor branch calls _wake_conductor")
    check("SAY_FIRST" in inspect.getsource(SR._wake_conductor), "S4 _wake_conductor prints SAY_FIRST")


def test_compact_wake_orders_whole_words_owed_and_jobs_under_8_kib():
    words = "his exact words \n" + "é" * 2500 + " END OF WORDS"
    very_long = "longer than the screen " + "世界" * 5000
    section = ["== HIS WORDS", "- one\n" + words, "- two\n" + very_long]
    ww = SimpleNamespace(repeat=None, _his_words=lambda: section, _homeless=lambda: [],
                         first=lambda: [], sections=lambda: section, word_blocks=lambda **k: section, stamp=lambda: None)
    with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": CFG},
                        hard_stop_reason=lambda: None, _wake_words=lambda *args: ww,
                        _read_json=lambda path: {}, _wake_owed=lambda: print("OWED " + "x" * 6000)), \
            patch.object(SR, "_compact_owed", return_value=["OWED 8", "OLDEST_ITEM"], create=True), \
            patch.object(SR, "_wake_direct", return_value=[], create=True), \
            patch.object(SR, "_wake_said_lines", return_value=[]), patch.object(SR, "_wake_records", return_value=[]), \
            patch.object(SR, "_wake_conductor_log_lines", return_value=("== CONDUCTOR LOG (0 line(s))", [], None)), \
            patch.object(SR, "_live_jobs", return_value=["Archmagi rm-detached-one", "Guardian rm-role-two"], create=True), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen=None, again=False, full=False))
    printed = out.getvalue()
    check(len(printed.encode("utf-8")) <= 8192, "Conductor wake stays within 8192 UTF-8 bytes")
    check(words in printed and very_long not in printed and "longer than the screen" not in printed,
          "owner words are printed only in whole messages")
    check(0 <= printed.find(words) < printed.find("OWED 8") < printed.find("OLDEST_ITEM") <
          printed.find("LIVE JOBS: Archmagi 1, Guardian 1"), "owner words, owed counts and live job counts are in order")
    check("wake --seat BENCH --full" in printed, "wake names the full view command")


def test_wake_does_not_mark_words_shown_if_output_fails():
    stamps = []
    ww = SimpleNamespace(repeat=None, word_blocks=lambda **k: ["owner words"], stamp=lambda: stamps.append(True))

    class BrokenOutput(io.StringIO):
        def write(self, text):
            raise BrokenPipeError("the reader went away")

    with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": CFG},
                        hard_stop_reason=lambda: None, _wake_words=lambda *args: ww,
                        _read_json=lambda path: {}, _wake_direct=lambda seat: [], _compact_owed=lambda seat: [], _live_jobs=lambda: []), \
            contextlib.redirect_stdout(BrokenOutput()):
        try:
            SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen=None, again=False, full=False))
        except BrokenPipeError:
            pass
    check(not stamps, "a wake whose output was lost leaves the owner's words due")


def test_owner_words_cannot_be_displaced_by_live_jobs():
    word = "The owner ordered a stop."
    ww = SimpleNamespace(repeat=None, word_blocks=lambda **k: [word], stamp=lambda: None)
    jobs = ["Archmagi rm-detached-%03d " % n + "x" * 100 for n in range(100)] + ["Guardian: live jobs could not be read"]
    with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": CFG},
                        hard_stop_reason=lambda: None, _wake_words=lambda *args: ww,
                        _read_json=lambda path: {}, _wake_direct=lambda seat: [], _compact_owed=lambda seat: ["OWED 1"],
                        _live_jobs=lambda: jobs), contextlib.redirect_stdout(io.StringIO()) as out:
        SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen=None, again=False, full=False))
    printed = out.getvalue()
    check(printed.startswith(word) and "OWED 1" in printed and "x" * 100 not in printed,
          "the owner words and counts survive a large live job list")
    check("LIVE JOBS: Archmagi 100; Guardian: live jobs could not be read" in printed,
          "live jobs are one count for each machine, and an unread machine is named, never counted as none")
    check(len(printed.encode("utf-8")) <= 8192, "the overflow still obeys the byte budget")


def test_compact_goodbye_keeps_send_again():
    old = _tx("goodbye_full", [_u("1970-01-12T13:45:00Z", "goodbye")])
    SR.write_killed("BENCH", {"seat": "BENCH", "gen": "g1", "tx_path": old,
                             "tx_offset": os.path.getsize(old), "killed_at": 1e6})
    word = "a" * (SR.WAKE_BYTES - 220)
    ww = SimpleNamespace(repeat=None, word_blocks=lambda **k: [word], stamp=lambda: None)
    try:
        with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": CFG},
                            hard_stop_reason=lambda: None, _wake_words=lambda *args: ww,
                            _wake_direct=lambda seat: [], _compact_owed=lambda seat: ["OWED 1"], _live_jobs=lambda: []), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen="g1", again=False, full=False))
        check(LINE in out.getvalue() and len(out.getvalue().encode("utf-8")) <= 8192,
              "the bounded goodbye wake keeps the send-again line")
    finally:
        os.unlink(SR.killed_path("BENCH"))


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
