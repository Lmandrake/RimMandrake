#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-07-one-decider/records_stand_alone_boundary.md.

Runs against temporary fixtures only. Never touches live state.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ITEM = "RIMMANDRAKE_UNIT_RECORDS_STAND_ALONE_FIXTURE"
NOW = 1796709500

BASE_RESULT = [
    f"RESULT: {ITEM}",
    "STATUS: DONE",
    "SUMMARY: Component records pass fixed-list and binding-language checks at each writer.",
    "LANDED: 1234567abcdef",
    "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_records_stand_alone.py | RED at before the change | GREEN at 1234567",
    "UNIT: src/RimMandrake/rimflow/selftest_records_stand_alone.py::t_fixed_list_field_rejects_coined_value | fixed list rejects coined values | RED FIRST: yes",
    "STAYS GREEN: src/RimMandrake/rimflow/selftest_records_stand_alone.py::t_no_reader_refuses_for_language_fault | readers never refuse",
    "PROMISE PAGE: design/specs/2026-12-07-one-decider/records_stand_alone_boundary.md | 8",
    "CHANGED: src/RimMandrake/rimflow/job_result.py | Added shared binding-language record checks",
    "SWITCH: none",
    "LIVE: none",
    "NOT SEEN LIVE: live Work Desktop receipt poll | READ IT WITH: python3 src/RimMandrake/rimflow/selftest_records_stand_alone.py",
    "UNTESTED: none",
    "DIFFERENT FROM THE TICKET: none",
    "FRESH READ: SEALED 1234567abcdef",
    "IF IT BREAKS: job_result.py check rejects valid NOT READ lines | LOOK AT: src/RimMandrake/rimflow/job_result.py",
    "NEXT: none",
]

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def t_fixed_list_field_rejects_coined_value():
    import job_result as JR

    # result / DONE.md: coined STATUS, FRESH READ, RED FIRST
    bad_result = "\n".join(
        "STATUS: ALMOST" if ln.startswith("STATUS:") else
        "FRESH READ: looked good" if ln.startswith("FRESH READ:") else
        "UNIT: a.py::t_x | checks enum | RED FIRST: maybe" if ln.startswith("UNIT:") else ln
        for ln in BASE_RESULT
    )
    errs = "\n".join(JR.check_text(bad_result))
    check("STATUS" in errs and "DONE" in errs and "LEFT OPEN" in errs and "BLOCKED" in errs,
          f"result STATUS coined error missing allowed values: {errs!r}")
    check("FRESH READ" in errs and "SEALED" in errs and "NOT RUN:" in errs,
          f"result FRESH READ coined error missing allowed starts: {errs!r}")
    check("UNIT" in errs and "RED FIRST" in errs,
          f"result UNIT RED FIRST coined error missing repair: {errs!r}")
    check(JR.check_text("\n".join(BASE_RESULT)) == [], "valid result must stay green")

    # handoff: coined writer, kind, outcome, reason, about prefix
    errs_h = "\n".join(JR.check_record("handoff", {
        "writer": "made_up_writer", "kind": "made_up_kind", "outcome": "sorta_ok",
        "reason": "made_up_reason", "about": "mystery:1", "ticket": "none",
    }))
    for field in ("writer", "kind", "outcome", "reason", "about"):
        check(field in errs_h.lower(), f"handoff coined {field} not reported: {errs_h!r}")
    ok_h = JR.check_record("handoff", {
        "writer": "whole_jobs", "kind": "job ended: done", "outcome": "done",
        "reason": "-", "about": "run:rm-gemini-job-1", "ticket": "none",
    })
    check(ok_h == [], f"valid handoff must stay green, got {ok_h!r}")

    # end record: coined outcome and ended_by
    errs_e = "\n".join(JR.check_record("end", {
        "writer": "detached_helper", "kind": "run ended: success", "outcome": "goodish",
        "reason": "-", "about": "run:rm-detached-1", "ticket": "none",
        "evidence": "run:rm-detached-1; ended by: cosmic_ray; LEFT OPEN: maybe",
    }))
    check("outcome" in errs_e.lower() and "ended by" in errs_e.lower() and "left open" in errs_e.lower(),
          f"end record coined values not reported: {errs_e!r}")

    # status_line: coined decision/state fails; live list_dispatch decisions and work_router statuses stay green
    errs_s = "\n".join(JR.check_record("status_line", {
        "item": ITEM, "lane": "codex_lane", "status": "floating", "why": "The job is queued on Archmagi.",
    }))
    check("floating" in errs_s and "queued" in errs_s and "sent" in errs_s,
          f"status_line coined state missing allowed list: {errs_s!r}")
    for decision in ("climb_tried", "climb_waits", "pool_wait"):
        errs_ld = JR.check_record("status_line", {
            "item": ITEM, "lane": "list_dispatch", "status": decision, "why": "The lane waits for the route.",
        })
        check(errs_ld == [], f"live list_dispatch decision {decision!r} must stay green, got {errs_ld!r}")
    for status in ("launching", "ended", "recorded live", "reported", "whole_returned", "built", "refused", "judging"):
        errs_wr = JR.check_record("status_line", {
            "item": ITEM, "lane": "work_router", "status": status, "why": "The router tracks the run.",
        })
        check(errs_wr == [], f"live work_router status {status!r} must stay green, got {errs_wr!r}")

    # wait_reason: coined kind
    errs_w = "\n".join(JR.check_record("wait_reason", {
        "item": ITEM, "kind": "whim", "reason": "The job waits for ArchSmall.",
    }))
    check("whim" in errs_w and "date" in errs_w and "block" in errs_w,
          f"wait_reason coined kind missing allowed list: {errs_w!r}")


def t_free_text_passes_guiding_prose_at_writer():
    import job_result as JR

    bad_phrases = [
        ("it fails there", "pronoun"),
        ("you should rerun the check", "should"),
        ("give the item to the belt", "retired-name"),
    ]
    for phrase, expected_kind in bad_phrases:
        faults = JR.check_free_text(phrase, label="IF IT BREAKS")
        joined = "\n".join(faults).lower()
        check(expected_kind in joined and "repair" in joined,
              f"check_free_text({phrase!r}) must report {expected_kind} with repair, got {faults!r}")

    good_phrases = [
        "The clone is behind origin/main.",
        "ArchSmall holds the live game lock until the test finishes.",
        "job_result.py check rejects invalid status values.",
    ]
    for phrase in good_phrases:
        faults = JR.check_free_text(phrase, label="SUMMARY")
        check(faults == [], f"check_free_text({phrase!r}) must stay green, got {faults!r}")


def t_failed_reading_writes_not_read_with_plain_cause():
    import job_result as JR

    git_raw = "fatal: path 'infrastructure/agents/gemini_worker/jobs/x/receipt.json' does not exist in 'origin/main'"
    formatted = JR.not_read(git_raw)
    check(formatted.startswith("NOT READ: "), f"not_read must start with 'NOT READ: ': {formatted!r}")
    check("fatal:" not in formatted.lower(), f"not_read must remove raw git 'fatal:': {formatted!r}")
    check("origin/main" in formatted and "receipt.json" in formatted,
          f"not_read must keep repo ref and path in plain words: {formatted!r}")

    # Empty cause raises ValueError
    raised = False
    try:
        JR.not_read("   ")
    except ValueError:
        raised = True
    check(raised, "not_read('   ') must raise ValueError")

    # Writer check rejects bare NOT READ: and legacy COULD NOT LOOK
    check(bool(JR.check_not_read_text("LANDED", "NOT READ:")), "empty NOT READ: must fail writer check")
    check(bool(JR.check_not_read_text("LANDED", "COULD NOT LOOK")), "legacy COULD NOT LOOK must fail writer check")
    check(bool(JR.check_not_read_text("LANDED", "COULD NOT LOOK: git failed")),
          "legacy COULD NOT LOOK: cause must fail writer check")
    check(JR.check_not_read_text("LANDED", "NOT READ: the clone is behind origin") == [],
          "valid NOT READ: <plain cause> must pass writer check")
    # Quoted COULD NOT LOOK inside a sentence on NOT_READ_ALLOWED_KEYS stays green, while leading COULD NOT LOOK
    # and COULD NOT LOOK anywhere in SUMMARY fail check_text.
    quoted_ok = "\n".join(
        "CHANGED: src/RimMandrake/rimflow/job_result.py | Allows quoted `COULD NOT LOOK` inside a sentence"
        if ln.startswith("CHANGED:") else ln for ln in BASE_RESULT
    )
    check(JR.check_text(quoted_ok) == [], f"quoted COULD NOT LOOK on CHANGED must stay green: {JR.check_text(quoted_ok)!r}")
    lead_bad = "\n".join(
        "CHANGED: COULD NOT LOOK: git diff failed" if ln.startswith("CHANGED:") else ln for ln in BASE_RESULT
    )
    check(any("COULD NOT LOOK" in e for e in JR.check_text(lead_bad)),
          f"leading COULD NOT LOOK on CHANGED must fail check_text: {JR.check_text(lead_bad)!r}")
    summary_bad = "\n".join(
        "SUMMARY: The reader returned COULD NOT LOOK on the missing file." if ln.startswith("SUMMARY:") else ln
        for ln in BASE_RESULT
    )
    check(any("COULD NOT LOOK" in e for e in JR.check_text(summary_bad)),
          f"COULD NOT LOOK in SUMMARY must fail check_text: {JR.check_text(summary_bad)!r}")


def t_readers_treat_not_read_and_could_not_look_as_same_class():
    import job_result as JR

    cases = [
        ("NOT READ: the clone is behind origin", "not-read", "the clone is behind origin"),
        ("COULD NOT LOOK", "not-read", ""),
        ("COULD NOT LOOK: git fetch timed out", "not-read", "git fetch timed out"),
        ("COULD NOT LOOK (no final message)", "not-read", "no final message"),
        ("1234567abcdef", "value", None),
    ]
    for raw, exp_class, exp_cause in cases:
        got = JR.classify_reading(raw)
        check(got["class"] == exp_class, f"classify_reading({raw!r}) class={got['class']!r}, expected {exp_class!r}")
        if exp_class == "not-read":
            check(got["cause"] == exp_cause, f"classify_reading({raw!r}) cause={got['cause']!r}, expected {exp_cause!r}")
            check(JR.is_not_read(raw) is True, f"is_not_read({raw!r}) must be True")
            check(JR.not_read_cause(raw) == exp_cause, f"not_read_cause({raw!r}) mismatch")
        else:
            check(JR.is_not_read(raw) is False, f"is_not_read({raw!r}) must be False")


def t_no_reader_refuses_for_language_fault():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import left_open_continue as LOC
    import model as LM

    # 1) job_result.read_text never refuses language faults or legacy COULD NOT LOOK
    ugly = "RESULT: RIMMANDRAKE_X\nSTATUS: BOGUS\nSUMMARY: It should go to the belt.\nLANDED: COULD NOT LOOK\n"
    parsed = JR.read_text(ugly)
    check(parsed["SUMMARY"] == "It should go to the belt.", f"read_text dropped summary: {parsed!r}")
    check(JR.classify_reading(parsed["LANDED"])["class"] == "not-read", "read_text LANDED must classify as not-read")

    # 2) handoff_record.write + read_events + inbox never refuse a language fault
    with tempfile.TemporaryDirectory(prefix="unit_records_norefuse_") as tmp:
        root = Path(tmp)
        journal = root / "handoffs.jsonl"
        writers = root / HR.WRITERS_FILE
        table = HR.load_routes()
        writers.write_text(json.dumps({
            "writers": {w: {"state": "live", "since": "2026-12-01T00:00:00Z", "why": "test", "by": "selftest"}
                        for w in table["writers"]},
            "last": {},
        }), encoding="utf-8")
        with patch.dict(os.environ, RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers)):
            rec, what = HR.write({
                "writer": "whole_jobs", "ticket": "none", "about": "run:rm-test-1",
                "kind": "job ended: failed", "outcome": "failed", "reason": "fix-unknown",
                "next_act": "It should fix the belt.",
                "evidence": "run:rm-test-1; check: COULD NOT LOOK",
            }, path=str(journal), table=table)
            check(rec is not None and what == "new", f"handoff_record.write refused language fault: {rec!r}")
            box = HR.inbox(rec["to"], path=str(journal), table=table)
            check(any(r["key"] == rec["key"] for r in box), f"inbox dropped language-fault record: {box!r}")

        # 3) detached_helper.write_end_record never refuses a result with language faults
        raw = DH.end_raw(
            {"unit": "rm-detached-bench-noref-1", "item": ITEM},
            "success (exited 0)",
            {"state": "open", "notes": [], "rest": {}},
            [], False, False, None, "none", "It should work on the belt.", NOW,
        )
        ledger = root / "ledger.jsonl"
        ledger.write_text(json.dumps({
            "event": "file", "id": ITEM, "seat": "BENCH", "ts": LM.stamp(NOW),
            "title": "Fixture", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")
        with patch.multiple(LM, EVENTS=str(ledger), ITEMS=str(root / "items"), CLOSED=str(root / "items/closed")), \
                patch.dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                           RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers)):
            drec, step = DH.write_end_record(raw, HR.parse_iso(LM.stamp(NOW)), result_text=ugly)
            check(drec is not None, f"write_end_record refused language-fault result: {step}")

    # 4) left_open_continue.end_facts never refuses either NOT READ: or COULD NOT LOOK
    for ev in (
        "run:u1; ended by: done; route: gemini; check: NOT READ: the clone is behind origin",
        "run:u2; ended by: done; route: gemini; check: COULD NOT LOOK: git failed",
    ):
        facts = LOC.end_facts(ev)
        sig, _ = LOC.end_signature(facts)
        check(sig is None, f"end_signature must not fail on {ev!r}, got {sig!r}")


def t_work_desktop_receipt_not_read_names_plain_git_cause():
    import gemini_lane as GL
    import job_result as JR

    attempt = ITEM + "-desk1"

    def fake_missing(argv, **kwargs):
        if argv[:2] == ["git", "fetch"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        return subprocess.CompletedProcess(
            argv, 128, "",
            f"fatal: path 'infrastructure/agents/gemini_worker/jobs/{attempt}/receipt.json' does not exist in 'origin/main'",
        )

    with patch.object(GL.subprocess, "run", side_effect=fake_missing):
        r1 = GL.desktop_read(GL.WORK_DESKTOP, attempt)
    check(r1["alive"] is None and r1["why"].startswith("NOT READ: ") and "fatal:" not in r1["why"].lower()
          and "origin/main" in r1["why"] and "COULD NOT LOOK" not in r1["why"],
          f"missing receipt why must be plain NOT READ: {r1!r}")
    check(JR.check_status_line({"item": ITEM, "lane": "codex_lane", "status": "sent", "why": r1["why"]}) == [],
          f"missing receipt status line must pass check_status_line: {r1!r}")

    def fake_fetch_fail(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 128, "", "fatal: could not read from remote repository.")

    with patch.object(GL.subprocess, "run", side_effect=fake_fetch_fail):
        r2 = GL.desktop_read(GL.WORK_DESKTOP, attempt)
    check(r2["alive"] is None and r2["why"].startswith("NOT READ: ") and "fatal:" not in r2["why"].lower()
          and "COULD NOT LOOK" not in r2["why"],
          f"fetch failure why must be plain NOT READ: {r2!r}")
    check(JR.check_status_line({"item": ITEM, "lane": "codex_lane", "status": "sent", "why": r2["why"]}) == [],
          f"fetch failure status line must pass check_status_line: {r2!r}")


def t_end_records_stand_alone_without_pronoun_or_could_not_look():
    import detached_helper as DH
    import job_result as JR

    raw_blind = DH.end_raw(
        {"unit": "rm-detached-bench-u1", "item": ITEM},
        "success (exited 0)",
        None,
        [], False, False, None, "none", None, NOW,
    )
    ev = raw_blind["evidence"]
    check("its last words" not in ev and "run last words" in ev, f"end_raw must name run last words: {ev!r}")
    check("COULD NOT LOOK" not in ev and "NOT READ:" in ev, f"end_raw must use NOT READ: <cause>: {ev!r}")
    check(JR.check_end_record(raw_blind) == [], f"end_raw blind must pass check_end_record: {JR.check_end_record(raw_blind)!r}")

    raw_closed = DH.end_raw(
        {"unit": "rm-detached-bench-u2", "item": ITEM},
        "success (exited 0)",
        {"state": "done", "notes": [], "rest": {"sha": "abcdef1"}},
        [], False, False, None, "none", "Ticket closed at abcdef1.", NOW,
    )
    ev2 = raw_closed["evidence"]
    check("COULD NOT LOOK" not in ev2 and "NOT READ:" in ev2, f"end_raw missing closer must use NOT READ: {ev2!r}")
    check(JR.check_end_record(raw_closed) == [], f"end_raw closed must pass check_end_record: {JR.check_end_record(raw_closed)!r}")


def t_done_md_prompts_and_writer_check_enforce_template():
    import gemini_worker as GW
    import job_result as JR
    import whole_jobs as WJ

    p1 = WJ.job_prompt({"item": ITEM, "title": "T", "effect": "cmd:true", "brief": "B", "provider": "gemini"})
    check("result_template.md" in p1 and "job_result.py check" in p1 and "DONE.md" in p1,
          f"whole_jobs.job_prompt missing DONE.md check guidance: {p1!r}")

    p2 = GW.build_whole_job_prompt(
        {"rel_dir": "infrastructure/agents/gemini_worker/jobs/sample", "prompt_text": "Work the ticket."},
        "/tmp/fake-repo",
    )
    check("result_template.md" in p2 and "job_result.py check" in p2 and "DONE.md" in p2,
          f"gemini_worker.build_whole_job_prompt missing DONE.md check guidance: {p2!r}")

    with tempfile.TemporaryDirectory(prefix="unit_done_md_") as tmp:
        done = Path(tmp) / "DONE.md"
        done.write_text("\n".join(BASE_RESULT) + "\n", encoding="utf-8")
        check(JR.check_file(str(done)) == [], f"valid DONE.md must pass check_file: {JR.check_file(str(done))!r}")
        bad = Path(tmp) / "BAD_DONE.md"
        bad.write_text("\n".join(
            "SUMMARY: It works now." if ln.startswith("SUMMARY:") else ln for ln in BASE_RESULT
        ) + "\n", encoding="utf-8")
        errs = JR.check_file(str(bad))
        check(any("pronoun" in e.lower() for e in errs), f"DONE.md pronoun must fail check_file: {errs!r}")


def main():
    for fn in (
        t_fixed_list_field_rejects_coined_value,
        t_free_text_passes_guiding_prose_at_writer,
        t_failed_reading_writes_not_read_with_plain_cause,
        t_readers_treat_not_read_and_could_not_look_as_same_class,
        t_no_reader_refuses_for_language_fault,
        t_work_desktop_receipt_not_read_names_plain_git_cause,
        t_end_records_stand_alone_without_pronoun_or_could_not_look,
        t_done_md_prompts_and_writer_check_enforce_template,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            FAILS.append(f"{fn.__name__} raised {type(exc).__name__}: {exc}")
            print(f"FAIL: {fn.__name__} raised {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if FAILS else 'ALL PASS'} (selftest_records_stand_alone.py): {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
