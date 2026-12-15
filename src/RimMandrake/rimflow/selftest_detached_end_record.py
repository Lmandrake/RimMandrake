#!/usr/bin/env python3
"""selftest_detached_end_record.py - the end of EVERY detached run files one hand-off record, from facts.

Item RIMMANDRAKE_FIND_WHY_THE_END_OF_A_DETACHED_RUN_STILL. Page: design/specs/2026-12-06-pipeline-integration/boundary.md
(§END OF A DETACHED RUN). It runs the REAL `detached_helper.finish` on fake run ends, with the writer `detached_helper`
live in a temporary writer state file, a temporary journal and a temporary Conductor log, and reads the record the end
wrote and the receiver the table picked. Never touches the live journal, log or ledger.
"""
import json
import os
import sys
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_detached_helper as T  # noqa: E402  (its fixtures: a temp state dir, log, journal and clone)

DH, TMP, T0 = T.DH, T.TMP, T.T0
import handoff_record as HR  # noqa: E402

OK_ENV = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}
FAILS = T.FAILS
check = T.check
WRITERS = os.path.join(TMP, HR.WRITERS_FILE)


def set_writer(state):
    t = HR.load_routes()
    with open(WRITERS, "w", encoding="utf-8") as f:
        json.dump({"writers": {w: {"state": state if w == "detached_helper" else t["writers"][w],
                                   "since": HR.iso(HR.utcnow()), "why": "test", "by": "selftest"}
                               for w in t["writers"]}, "last": {}}, f)


def runner_for(dirty="", ahead="0"):
    """A fake runner for finish: the clone's git answers (`dirty`: porcelain text; `ahead`: commits ahead)."""
    calls = []

    def run(argv, **kw):
        calls.append(list(argv))
        if argv[:3] == ["git", "rev-list", "--count"]:
            return T.R(0, ahead)
        if argv[:3] == ["git", "status", "--porcelain"]:
            return T.R(0, dirty if "infrastructure" not in " ".join(argv) else "")
        return T.R(0, "PUBLISHED abcdef1234567")
    return calls, run


def end(case, state="done", closer=True, notes=(), env=None, report="Fixed it. PUBLISHED abc.", dirty="", ahead="0",
        item_reader="auto", refusals=(), direct=False, result_json=None, rec_over=None, sha="5ec4452d7b", item=None):
    """Run the real finish on one fake end. -> (record in the journal or None, log text, wakes, unit, finish steps)."""
    item = item or "RIMMANDRAKE_FAKE_END_" + case.upper()
    T.KNOWN.add(item)
    unit, _ = T.det_clone(item, status="running", path=T.CLONE)
    if report is not None or result_json is not None:
        with open(os.path.join(TMP, unit + ".out"), "w") as f:
            json.dump(result_json if result_json is not None else
                      {"result": report, "usage": {"input_tokens": 1, "output_tokens": 1}}, f)
    if rec_over or direct:
        r = DH.read_record(unit)
        r.update(rec_over or {})
        if direct:
            r["direct"] = True
        DH.write_record(r)
    open(os.environ["RM_CONDUCTOR_LOG"], "w").close()
    wakes = []

    def reader(clone, it):
        return {"state": state, "notes": list(notes), "rest": {"unit": unit if closer else "someone-else", "sha": sha}}
    _, run = runner_for(dirty, ahead)
    old = DH.filing_refusal_lines
    DH.filing_refusal_lines = lambda u: list(refusals)
    try:
        rc, text = DH.finish(unit, now=T0 + 900, env=OK_ENV if env is None else env, runner=run,
                             item_reader=reader if item_reader == "auto" else item_reader,
                             waker=lambda *a: wakes.append(a) or "woke")
    finally:
        DH.filing_refusal_lines = old
    with open(os.environ["RM_CONDUCTOR_LOG"]) as f:
        log = f.read()
    recs = [r for r in HR.state(HR.read_events()).values() if "run:" + unit in str(r.get("evidence"))]
    return (recs[0] if recs else None), log, wakes, unit, DH.read_record(unit).get("steps")


def t_a_run_end_that_closed_its_ticket_files_a_record_and_tells_nobody():
    r, log, wakes, unit, _ = end("landed")
    check(r is not None and r["kind"] == "run ended: success" and r["outcome"] == "done", "landed: a record of the end (%s)" % r)
    check(r and r["to"] == "nobody" and r["ticket_state"] == "done", "landed: a closed ticket routes to nobody (%s)" % (r or {}).get("to"))
    check(r and "landed: 5ec4452d7b" in r["evidence"] and "closed by " + unit in r["evidence"],
          "landed: the record names the commit and who closed the ticket (%s)" % (r or {}).get("evidence"))
    check("DETACHED RUN ENDED" not in log and not wakes, "landed: no log line and no wake (%r, %r)" % (log[-80:], wakes))


def t_a_clone_with_unlanded_work_is_named_in_the_record():
    r, log, wakes, unit, _ = end("unlanded", dirty=" M src/x.py\n?? src/y.py", ahead="2")
    check(r is not None and "2 commit(s) ahead of origin/main, 2 changed file(s)" in r["evidence"] and T.CLONE in r["evidence"],
          "unlanded: the evidence names the clone and what it holds (%s)" % (r or {}).get("evidence"))
    check(r["to"] == "nobody", "unlanded: the clone return step reads the clone; the record routes to nobody (%s)" % r["to"])
    r, *_ = end("landedclean", dirty=" M infrastructure/state/ledger/events/BENCH.jsonl")
    check("unlanded work: none" in r["evidence"], "unlanded: a ledger shard that finish publishes is not unlanded work")


def t_a_run_that_exits_with_an_error_goes_to_the_work_lane_not_the_conductor():
    r, log, wakes, *_ = end("failed", state="open", env={"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"})
    check(r is not None and r["outcome"] == "failed" and r["to"] == "list_dispatch" and "ended by: the run itself (it failed)" in r["evidence"],
          "failed: an exit code goes to list_dispatch (%s)" % ((r or {}).get("kind"), ))
    check("DETACHED RUN ENDED" not in log and not wakes, "failed: the Conductor is not told (%r)" % log[-80:])


def t_a_run_left_open_goes_to_its_continuation_not_the_conductor():
    note = {"event": "note", "id": "RIMMANDRAKE_FAKE_END_LEFTOPEN", "ts": DH.iso(T0 + 60), "text": "LEFT OPEN: the live scene is UNRUN"}
    r, log, wakes, *_ = end("leftopen", state="claimed", notes=[note])
    check(r is not None and r["kind"] == "run ended: work set down (LEFT OPEN)" and r["to"] == "nobody" and "LEFT OPEN: yes" in r["evidence"],
          "left open: the record says LEFT OPEN and routes to nobody (%s)" % (r or {}).get("kind"))
    check(not wakes and "DETACHED RUN ENDED" not in log, "left open: no log line and no wake")


def t_a_system_kill_goes_to_the_void_lane():
    r, log, wakes, *_ = end("killed", state="open", env={"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "TERM"})
    check(r is not None and r["reason"] == "killed-system" and r["to"] == "list_dispatch" and "ended by: the system" in r["evidence"],
          "system kill: killed-system to list_dispatch (%s)" % ((r or {}).get("reason"), ))
    r, *_ = end("stopped", state="open", rec_over={"result": "killed: killed by pipe stop", "finish_owed": True, "ended": T0 + 800})
    check(r is not None and r["reason"] == "killed-by-stop" and "ended by: a person" in r["evidence"],
          "person stop: killed-by-stop (%s)" % ((r or {}).get("evidence"), ))


def t_a_spend_stop_is_told_apart_from_a_failure():
    r, log, wakes, *_ = end("capped", state="open", env=OK_ENV, result_json={"stopped_by": "spend_watchdog", "result": "x"})
    check(r is not None and r["kind"] == "a stopped run resumed or parked" and "ended by: the spend stop" in r["evidence"],
          "spend stop: its own kind and its cause (%s)" % ((r or {}).get("evidence"), ))


def t_an_end_with_no_final_message_still_gets_a_correct_record():
    """The planted fault: no result file at all, no parsable prose. The facts alone give the record."""
    r, log, wakes, *_ = end("noprose", state="open", report=None)
    check(r is not None and r["kind"] == "run ended: success" and r["to"] == "nobody"
          and "NOT READ: no final message was written" in r["evidence"],
          "no prose: an open ticket after a clean exit goes to nobody (no program reads a list_effect inbox, handoff_routes.json), the words say NOT READ (%s)" % ((r or {}).get("evidence"), ))
    r, *_ = end("garbage", state="open", report="LEFT OPEN: OWED: nonsense for him")
    check(r is not None and r["kind"] == "run ended: success" and r["to"] == "nobody",
          "prose: a clean exit with no ledger notes stays a success (%s)" % ((r or {}).get("kind"), ))


def t_a_filing_refusal_left_unanswered_reaches_the_conductor_by_the_table():
    r, log, wakes, *_ = end("refusal", state="done", refusals=["filing refused (exit 6): RIMMANDRAKE_X_Y_Z"])
    check(r is not None and r["reason"] == "filing-refused" and r["to"] == "Conductor",
          "refusal: no program answers it, so the Conductor (%s)" % ((r or {}).get("to"), ))
    check("DETACHED RUN ENDED" in log, "refusal: a record to the Conductor keeps the old line (%r)" % log[-120:])


def t_a_direct_line_end_reaches_the_conductor():
    r, log, wakes, *_ = end("direct", state="done", direct=True)
    check(r is not None and r["kind"] == "direct line run ended" and r["to"] == "Conductor" and "DETACHED RUN ENDED" in log,
          "direct: the end goes to the Conductor (%s)" % ((r or {}).get("to"), ))


def t_each_run_end_log_line_matches_its_record_in_the_daily_assessment():
    """The real finish used different text for its record and log; assess falsely put the writer back in shadow."""
    cases = (
        ("censusdirectkill", "live", dict(direct=True, state="open", report=None,
            rec_over={"result": "killed: killed by pipe stop --kill (ct_test): duplicate",
                      "finish_owed": True, "ended": T0 + 800})),
        ("censusrefusal", "live", dict(state="done", refusals=["filing refused (exit 6): RIMMANDRAKE_X_Y_Z"])),
        ("censusshadow", "shadow", dict(state="open", env={"SERVICE_RESULT": "exit-code",
                                                            "EXIT_CODE": "exited", "EXIT_STATUS": "1"})),
    )
    measure = HR._measure()
    now = HR.dt.datetime.fromtimestamp(T0 + 901, HR.dt.timezone.utc)
    try:
        for case, writer_state, kwargs in cases:
            set_writer(writer_state)
            r, log, wakes, unit, _ = end(case, **kwargs)
            check(r and r["text"] == log.strip().split(" — ", 1)[1],
                  "%s: the record text is the actual finish log line" % case)
            with patch.dict(measure.SRC, conductor_log=os.environ["RM_CONDUCTOR_LOG"]):
                lines = HR.conductor_lines(now - HR.dt.timedelta(hours=1), now, M=measure, tagged=True)
            c = HR.census(now=now, lines=lines)["detached_helper"]
            # measure.py assigns success lines to the run-end program, even when a filing refusal kept the line.
            check(len(lines) == (0 if case == "censusrefusal" else 1)
                  and c["old"] == c["matched"] == len(lines) and not c["unmatched"],
                  "%s: census matches the actual finish log line (%s)" % (case, c))
            verdict, why = HR.assess_one(dict(c, writer="detached_helper"), HR.load_routes()["switch_rule"], now,
                                        lambda _: (True, "test"))
            check(verdict not in ("back", "hold"), "%s: assessment does not invent a missing record (%s: %s)"
                  % (case, verdict, why))
            records = [e for e in HR.read_events() if e.get("ev") in ("record", "repeat")
                       and e.get("about") == "run:" + unit]
            check(len(records) == 1 and records[0]["ev"] == "record",
                  "%s: exactly one run-end record, no second record to match the line" % case)
            check(r and "ended by:" in r["evidence"] and "unlanded work:" in r["evidence"] and wakes,
                  "%s: the structured facts and required wake survive" % case)
            if lines:
                changed = [dict(lines[0], first=lines[0]["first"] + " no matching record")]
                missing = HR.census(now=now, lines=changed)["detached_helper"]
                check(missing["matched"] == 0 and len(missing["unmatched"]) == 1,
                      "%s: a line without its own record still fails census" % case)
    finally:
        set_writer("live")


def t_a_ticket_that_could_not_be_read_is_could_not_look_and_still_routed():
    r, log, wakes, *_ = end("blind", item_reader=lambda c, i: None)
    check(r is not None and r["reason"] == "no-result" and r["to"] == "run_end_class"
          and "ticket RIMMANDRAKE_FAKE_END_BLIND: NOT READ: the ledger item could not be read" in r["evidence"],
          "blind: the record says NOT READ and goes to the program that reads again (%s)" % ((r or {}).get("evidence"), ))


def t_a_record_the_form_would_refuse_is_repaired_and_written():
    orig = HR.load_routes

    def table():
        t = orig()
        t["kinds"] = [k for k in t["kinds"] if k != "run ended: success"]      # the form now refuses this kind
        return t
    HR.load_routes = table
    try:
        r, log, wakes, *_ = end("refused", state="done")
    finally:
        HR.load_routes = orig
    check(r is not None and r["kind"] == "run ended: outcome unknown (no exit read)" and "COULD NOT FILE AS GIVEN" in r["evidence"]
          and r["to"] == "run_end_class", "refused form: the end is still written, with the refusal named (%s)" % ((r or {}).get("evidence"), ))


def t_switching_the_writer_back_to_shadow_brings_the_old_line_and_wake_back():
    set_writer("shadow")
    try:
        r, log, wakes, *_ = end("shadow", state="open", env={"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"})
        check("DETACHED RUN ENDED" in log and wakes, "shadow: the old line and the wake are back (%r, %r)" % (log[-80:], wakes))
    finally:
        set_writer("live")


def t_a_run_end_is_written_once():
    r, _, _, unit, _ = end("once", state="done")
    # Replay an owed finish with its hand-off already in the journal.
    run_record = DH.read_record(unit)
    run_record["finish_owed"] = True
    DH.write_record(run_record)
    _, run = runner_for()
    rc, text = DH.finish(unit, now=T0 + 900, env=OK_ENV, runner=run,
                         item_reader=lambda *_: {"state": "done", "notes": [],
                                                 "rest": {"unit": unit, "sha": "5ec4452d7b"}},
                         waker=lambda *_: "woke")
    check(rc == 0 and text.startswith("FINISHED "), "once: the owed finish ran (%s)" % text)
    events = [e["ev"] for e in HR.read_events() if e["ev"] in ("record", "repeat")
              and (e.get("key") == r["key"] or str(e.get("evidence", "")).startswith("run:" + unit + ";"))]
    check(events == ["record"], "once: exactly one end record and no repeat (%r)" % events)



def t_the_end_step_checks_the_result_form_and_says_it():
    """job_result_boundary.md end_step_checks_the_result_form: the launcher runs the template check at the joint. A run
    whose last message breaks the template has a RESULT FORM fault line on its record, its steps and the Conductor line;
    a run with no template line reads NOT READ; the end is never refused."""
    r, log, wakes, unit, steps = end("formfault", state="done", direct=True,
                                     report="RESULT: RIMMANDRAKE_X\nSTATUS: FINISHED\nSUMMARY: The page lists the modules.")
    form = DH.read_record(unit).get("result_form") or ""
    check(form.startswith("RESULT FORM: ") and "fault" in form and "MALFORMED STATUS" in form,
          "form fault: the record carries the fault line (%r)" % form)
    check(form in (steps or []) and form in log, "form fault: the steps and the Conductor line carry it (%r)" % log[-300:])
    check(r is not None, "form fault: the end record is still written (%s)" % r)
    _, _, _, unit2, _ = end("formnone", state="done", direct=True, report="Fixed it. PUBLISHED abc.")
    form2 = DH.read_record(unit2).get("result_form") or ""
    check(form2.startswith("RESULT FORM: NOT READ: "), "no template: NOT READ, never OK (%r)" % form2)


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]


def main():
    set_writer("live")
    for t in TESTS:
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%s (selftest_detached_end_record.py): %d failure(s)" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
