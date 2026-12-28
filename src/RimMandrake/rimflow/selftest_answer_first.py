#!/usr/bin/env python3
"""selftest_answer_first.py — the answer-first measure (step 3 of the Conductor rebuild). Synthetic transcripts in a
temp dir. Page: design/specs/2026-12-04-conductor-review/boundary_answer_first.md.
  first     time to the first assistant text after his message, apart from the time to the ended turn
  machine   a ring, a task notification, a peer seat and an sdk prompt are not his messages
  queued    a message he typed while a turn ran is measured from its own time
  none      a message with no answer is counted as such, never a time; no message at all says so; a missing folder
            reads COULD NOT LOOK
  day       the report keeps only messages of the asked Pacific day
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import answer_first as AF  # noqa: E402

FAILS = []
T = "2026-12-04T20:00:%02dZ"   # 12:00 PM PST


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def ts(minute, sec=0):
    return "2026-12-04T20:%02d:%02dZ" % (minute, sec)


def human(at, text, **kw):
    r = {"type": "user", "timestamp": at, "promptSource": "typed", "origin": {"kind": "human"},
         "message": {"role": "user", "content": text}}
    r.update(kw)
    return r


def tool_use(at):
    return {"type": "assistant", "timestamp": at, "message": {"stop_reason": "tool_use",
            "content": [{"type": "tool_use", "name": "Bash", "input": {}}]}}


def text(at, words, end=False):
    return {"type": "assistant", "timestamp": at, "message": {"stop_reason": "end_turn" if end else None,
            "content": [{"type": "text", "text": words}]}}


def write(recs):
    d = tempfile.mkdtemp(prefix="answer-first-")
    p = os.path.join(d, "w.jsonl")
    with open(p, "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    return d, p


def t_first_line_apart_from_the_finished_work():
    sidechain = dict(text(ts(0, 30), "Sidechain text"), isSidechain=True)
    _, p = write([human(ts(0), "status?"), sidechain, tool_use(ts(1)), text(ts(2), "Partial: two runs live; checking."),
                  tool_use(ts(5)), text(ts(9), "Done.", end=True)])
    rows, bad = AF.measure(p)
    check(len(rows) == 1 and rows[0]["first_s"] == 120 and rows[0]["done_s"] == 540 and bad == 0,
          "first: first line at 2 min, finished at 9 min (%s)" % rows)


def t_machine_input_is_not_his():
    _, p = write([human(ts(0), "<task-notification>run ended</task-notification>", promptSource="system",
                        origin={"kind": "task-notification"}),
                  human(ts(1), "[RimFlow ring] x", promptSource="sdk", origin={}),
                  human(ts(2), '<cross-session-message from-name="AGENT FOUNDRY">hi</cross-session-message>',
                        origin={"kind": "peer", "name": "AGENT FOUNDRY"}),
                  text(ts(3), "ok", end=True)])
    rows, _ = AF.measure(p, peers=["AGENT FOUNDRY", "CONDUCTOR"])
    check(rows == [], "machine: no ring, notification, sdk prompt or seat peer is counted (%s)" % rows)


def t_queued_message_is_timed_from_its_own_time():
    q = {"type": "attachment", "timestamp": ts(3), "attachment": {"type": "queued_command", "commandMode": "prompt",
         "origin": {"kind": "human"}, "prompt": "and the art run?"}}
    _, p = write([human(ts(0), "go"), tool_use(ts(1)), q, tool_use(ts(4)), text(ts(6), "Art run: live.", end=True)])
    rows, _ = AF.measure(p)
    check(len(rows) == 2 and rows[1]["first_s"] == 180 and rows[0]["first_s"] == 360,
          "queued: measured from its own time, 3 min (%s)" % [(r["words"], r["first_s"]) for r in rows])


def t_no_answer_is_never_a_time():
    _, p = write([human(ts(0), "are you there?"), tool_use(ts(1))])
    rows, _ = AF.measure(p)
    check(rows and rows[0]["first_s"] is None and rows[0]["done_s"] is None, "none: no answer is None (%s)" % rows)
    line = AF.line(rows, "x", "src")
    check("none with an answer" in line and "0.0 min" not in line, "none: the line says no answer (%s)" % line)
    check("no typed message of his (looked" in AF.line([], "x", "src"), "none: no message says so")
    check("COULD NOT LOOK" in AF.report("2026-12-04", "/nonexistent/af", peers=[]), "none: a missing folder reads COULD NOT LOOK")


    d, _ = write([human(ts(0), "are you there?"), text(ts(2), "", end=True)])
    report = AF.report("2026-12-04", d, peers=[])
    check("none with an answer" in report and "finished work median 2.0 min" in report,
          "none: an ended turn with no text still contributes to the finished-work median (%s)" % report)


def t_report_keeps_the_pacific_day():
    d, _ = write([human("2026-12-04T07:30:00Z", "late last night"), text("2026-12-04T07:31:00Z", "yes", end=True),
                  human(ts(0), "noon"), text(ts(1), "noon answer", end=True)])
    line = AF.report("2026-12-04", d, peers=[])
    check("1 typed message(s)" in line and "median 1.0 min" in line, "day: only the message of 12-04 PST counts (%s)" % line)
    line = AF.report("2026-12-03", d, peers=[])
    check("1 typed message(s)" in line, "day: 07:30Z on 12-04 is 11:30 PM PST on 12-03 (%s)" % line)


def t_digest_line_reaches_the_page():
    """Part 2 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET: the answer-first line is
    in his daily digest, through the digest's closed page (contracts.blind), for the Pacific day before the digest."""
    import datetime as dt
    sys.path.insert(0, os.path.join(HERE, ".."))
    from contracts import blind as BL
    d, _ = write([human(ts(0), "status?"), text(ts(0, 30), "Two runs live.", end=True),
                  human(ts(10), "and the art?"), text(ts(13), "Art run live.", end=True)])
    f = AF.digest_fields("2026-12-04", d, peers=[])
    check(f.get("state") == "measured" and f.get("messages") == 2 and f.get("first_median_s") == 105
          and f.get("over_one_min") == 1 and f.get("no_answer") == 0,
          "digest: the closed fields of the day (%s)" % f)
    cut = dt.datetime(2026, 12, 5, 16, 0, tzinfo=dt.timezone.utc)
    text_ = BL.render_digest(BL.project_digest("2026-12-05", None, cut, [], {}, None, None, None, answer=f))
    sec = text_.split("## Answer first")[-1][:400] if "## Answer first" in text_ else ""
    check("2026-12-04" in sec and "2 typed message" in sec and "median 105 s" in sec and "over one minute 1" in sec
          and "not answered 0." in sec, "digest: the page carries the line (%s)" % sec)
    partial = {"state": "measured", "messages": 3}
    text_ = BL.render_digest(BL.project_digest("2026-12-05", None, cut, [], {}, answer=partial))
    sec = text_.split("## Answer first")[-1]
    check("3 typed message" in sec and "not answered UNMEASURED." in sec,
          "digest: a missing unanswered count stays UNMEASURED (%s)" % sec)
    text_ = BL.render_digest(BL.project_digest("2026-12-05", None, cut, [], {}, None, None, None, answer=None))
    sec = text_.split("## Answer first")[-1][:300] if "## Answer first" in text_ else ""
    check("UNMEASURED" in sec, "digest: an unread measure reads UNMEASURED on the page (%s)" % sec)
    e, _ = write([text(ts(0), "no message of his")])
    f = AF.digest_fields("2026-12-04", e, peers=[])
    text_ = BL.render_digest(BL.project_digest("2026-12-05", None, cut, [], {}, None, None, None, answer=f))
    sec = text_.split("## Answer first")[-1][:300] if "## Answer first" in text_ else ""
    check(f.get("state") == "measured" and f.get("messages") == 0 and "no typed message" in sec,
          "digest: no message of his is a measured zero, never UNMEASURED (%s %s)" % (f, sec))
    check(AF.digest_fields("2026-12-04", "/nonexistent/af", peers=[]) == {"state": "unmeasured"},
          "digest: a missing folder is UNMEASURED")
    check(AF.digest_day("2026-12-05") == "2026-12-04", "digest: the line is for the Pacific day before the digest")


def t_digest_reads_the_previous_day():
    from pathlib import Path
    from unittest.mock import patch
    import delegated_digest as digest

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        records = [
            human(ts(0), "previous day"), text(ts(1), "answer", end=True),
            human("2026-12-05T20:00:00Z", "digest day"),
            human("2026-12-05T20:01:00Z", "another message"),
            text("2026-12-05T20:02:00Z", "answer", end=True),
        ]
        transcript = folder / "session.jsonl"
        transcript.write_text("".join(json.dumps(r) + "\n" for r in records))
        args = digest.parser().parse_args([
            "--date", "2026-12-05", "--cut", "2026-12-05T16:00:00Z", "--dry-run",
            "--out-dir", tmp, "--state", str(folder / "state.json"),
        ])
        read_fields = AF.digest_fields
        with patch.object(digest, "_load_ledger", return_value=([], None, None)), \
                patch.object(digest, "gather", return_value={}), \
                patch.object(AF, "digest_fields", side_effect=lambda day: read_fields(day, tmp, peers=[])):
            rc = digest.run(args)
        page = (folder / "delegated_digest_2026-12-05.md").read_text()
        section = page.partition("## Answer first")[2].split("## ", 1)[0]
        check(rc == 0 and "2026-12-04" in section and "1 typed message" in section and "median 60 s" in section,
              "digest assembly reads and shows the preceding Pacific day (%s)" % section)


def main():
    for fn in (t_digest_reads_the_previous_day,
               t_first_line_apart_from_the_finished_work,
               t_machine_input_is_not_his,
               t_queued_message_is_timed_from_its_own_time,
               t_no_answer_is_never_a_time,
               t_report_keeps_the_pacific_day,
               t_digest_line_reaches_the_page):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
