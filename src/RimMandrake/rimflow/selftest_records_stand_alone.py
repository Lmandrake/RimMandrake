#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-07-one-decider/records_stand_alone_boundary.md.

Runs against temporary fixtures only. Never touches live state.
"""
import argparse
import contextlib
import io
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
    errs_list = JR.check_text(bad_result)
    errs = "\n".join(errs_list)
    check("STATUS" in errs and "DONE" in errs and "LEFT OPEN" in errs and "BLOCKED" in errs,
          f"result STATUS coined error missing allowed values: {errs!r}")
    check("FRESH READ" in errs and "SEALED" in errs and "NOT RUN:" in errs,
          f"result FRESH READ coined error missing allowed starts: {errs!r}")
    unit_errs = [e for e in errs_list if "UNIT" in e]
    unit_joined = "\n".join(unit_errs)
    check("RED FIRST" in unit_joined and "yes" in unit_joined and "no," in unit_joined,
          f"result UNIT RED FIRST coined error missing allowed values: {unit_errs!r}")
    check(JR.check_text("\n".join(BASE_RESULT)) == [], "valid result must stay green")

    # handoff: coined writer, kind, outcome, reason, about prefix
    errs_h_list = JR.check_record("handoff", {
        "writer": "made_up_writer", "kind": "made_up_kind", "outcome": "sorta_ok",
        "reason": "made_up_reason", "about": "mystery:1", "ticket": "none",
    })
    for field, bad_val, allowed_sample in (
        ("writer", "made_up_writer", "whole_jobs"),
        ("kind", "made_up_kind", "job ended: done"),
        ("outcome", "sorta_ok", "done"),
        ("reason", "made_up_reason", "fix-unknown"),
        ("about", "mystery:1", "run"),
    ):
        matched = [e for e in errs_h_list if field in e.lower() and bad_val in e]
        check(bool(matched) and any(allowed_sample in e for e in matched),
              f"handoff coined {field} missing allowed value {allowed_sample!r}: {errs_h_list!r}")
    ok_h = JR.check_record("handoff", {
        "writer": "whole_jobs", "kind": "job ended: done", "outcome": "done",
        "reason": "-", "about": "run:rm-gemini-job-1", "ticket": "none",
    })
    check(ok_h == [], f"valid handoff must stay green, got {ok_h!r}")

    # end record: coined outcome, ended_by, and LEFT OPEN
    errs_e_list = JR.check_record("end", {
        "writer": "detached_helper", "kind": "run ended: success", "outcome": "goodish",
        "reason": "-", "about": "run:rm-detached-1", "ticket": "none",
        "evidence": "run:rm-detached-1; ended by: cosmic_ray; LEFT OPEN: maybe",
    })
    for field, bad_val, allowed_samples in (
        ("outcome", "goodish", ("done", "failed")),
        ("ended by", "cosmic_ray", ("the system", "done")),
        ("left open", "maybe", ("yes", "no")),
    ):
        matched = [e for e in errs_e_list if field in e.lower() and bad_val in e]
        check(bool(matched) and all(any(s in e for e in matched) for s in allowed_samples),
              f"end record coined {field} missing allowed values {allowed_samples!r}: {errs_e_list!r}")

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
        for field_label, bad_line in (
            ("SUMMARY", f"SUMMARY: {phrase}"),
            ("IF IT BREAKS", f"IF IT BREAKS: {phrase} | LOOK AT: src/RimMandrake/rimflow/job_result.py"),
        ):
            bad_doc = "\n".join(
                bad_line if ln.startswith(f"{field_label}:") else ln for ln in BASE_RESULT
            )
            doc_faults = JR.check_text(bad_doc)
            doc_joined = "\n".join(doc_faults).lower()
            check(expected_kind in doc_joined and "repair" in doc_joined,
                  f"check_text({field_label}, {phrase!r}) must report {expected_kind} with repair, got {doc_faults!r}")

    good_phrases = [
        "The clone is behind origin/main.",
        "ArchSmall holds the live game lock until the test finishes.",
        "job_result.py check rejects invalid status values.",
    ]
    for phrase in good_phrases:
        faults = JR.check_free_text(phrase, label="SUMMARY")
        check(faults == [], f"check_free_text({phrase!r}) must stay green, got {faults!r}")
    check(JR.check_text("\n".join(BASE_RESULT)) == [], "check_text standalone result must stay green")

    def component_records(phrase):
        return (
            ("handoff", {
                "writer": "whole_jobs", "kind": "job ended: done", "outcome": "done",
                "reason": "-", "about": "run:rm-gemini-job-1", "ticket": "none",
                "next_act": phrase,
            }),
            ("end", {
                "writer": "detached_helper", "kind": "run ended: success", "outcome": "done",
                "reason": "-", "about": "run:rm-detached-1", "ticket": "none",
                "next_act": phrase,
                "evidence": "run:rm-detached-1; ended by: done; LEFT OPEN: no",
            }),
            ("wait_reason", {
                "item": ITEM, "kind": "date", "reason": phrase,
            }),
        )

    for phrase, expected_kind in bad_phrases:
        for kind, rec in component_records(phrase):
            faults = JR.check_record(kind, rec)
            joined = "\n".join(faults).lower()
            check(expected_kind in joined and "repair" in joined,
                  f"check_record({kind!r}, {phrase!r}) must report {expected_kind} with repair, got {faults!r}")

    for kind, rec in component_records("The clone is behind origin/main."):
        faults = JR.check_record(kind, rec)
        check(faults == [], f"check_record({kind!r}) standalone text must stay green, got {faults!r}")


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
    empty_nr_result = "\n".join(
        "CHANGED: NOT READ:" if ln.startswith("CHANGED:") else ln for ln in BASE_RESULT
    )
    errs_empty_result = JR.check_text(empty_nr_result)
    check(any("NOT READ" in e for e in errs_empty_result),
          f"empty NOT READ: on CHANGED must fail check_text: {errs_empty_result!r}")
    valid_nr_result = "\n".join(
        "CHANGED: NOT READ: the clone is behind origin" if ln.startswith("CHANGED:") else ln for ln in BASE_RESULT
    )
    check(JR.check_text(valid_nr_result) == [],
          f"valid NOT READ: on CHANGED must stay green in check_text: {JR.check_text(valid_nr_result)!r}")

    # Component record checks reject mid-field COULD NOT LOOK and empty NOT READ:, while valid NOT READ: stays green.
    component_nr_cases = (
        ("handoff",
         {"writer": "whole_jobs", "kind": "job ended: done", "outcome": "done", "reason": "-",
          "about": "run:rm-gemini-job-1", "ticket": "none",
          "next_act": "Check saw COULD NOT LOOK on origin."},
         {"writer": "whole_jobs", "kind": "job ended: done", "outcome": "done", "reason": "-",
          "about": "run:rm-gemini-job-1", "ticket": "none",
          "evidence": "run:rm-gemini-job-1; check: NOT READ:"},
         {"writer": "whole_jobs", "kind": "job ended: done", "outcome": "done", "reason": "-",
          "about": "run:rm-gemini-job-1", "ticket": "none",
          "evidence": "run:rm-gemini-job-1; check: NOT READ: the clone is behind origin"}),
        ("end",
         {"writer": "detached_helper", "kind": "run ended: success", "outcome": "done", "reason": "-",
          "about": "run:rm-detached-1", "ticket": "none",
          "evidence": "run:rm-detached-1; ended by: done; check: saw COULD NOT LOOK here"},
         {"writer": "detached_helper", "kind": "run ended: success", "outcome": "done", "reason": "-",
          "about": "run:rm-detached-1", "ticket": "none",
          "evidence": "run:rm-detached-1; ended by: done; check: NOT READ:"},
         {"writer": "detached_helper", "kind": "run ended: success", "outcome": "done", "reason": "-",
          "about": "run:rm-detached-1", "ticket": "none",
          "evidence": "run:rm-detached-1; ended by: done; check: NOT READ: the clone is behind origin"}),
        ("wait_reason",
         {"item": ITEM, "kind": "date", "reason": "The ticket waits because COULD NOT LOOK on origin."},
         {"item": ITEM, "kind": "date", "reason": "NOT READ:"},
         {"item": ITEM, "kind": "date", "reason": "NOT READ: the clone is behind origin"}),
    )
    for kind, mid_cnl, empty_nr, valid_nr in component_nr_cases:
        errs_cnl = JR.check_record(kind, mid_cnl)
        check(any("COULD NOT LOOK" in e for e in errs_cnl),
              f"check_record({kind!r}) mid-field COULD NOT LOOK must fail: {errs_cnl!r}")
        errs_empty = JR.check_record(kind, empty_nr)
        check(any("NOT READ" in e for e in errs_empty),
              f"check_record({kind!r}) empty NOT READ: must fail: {errs_empty!r}")
        errs_ok = JR.check_record(kind, valid_nr)
        check(errs_ok == [], f"check_record({kind!r}) valid NOT READ: must stay green: {errs_ok!r}")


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


def main():
    for fn in (
        t_fixed_list_field_rejects_coined_value,
        t_free_text_passes_guiding_prose_at_writer,
        t_failed_reading_writes_not_read_with_plain_cause,
        t_readers_treat_not_read_and_could_not_look_as_same_class,
                 t_end_records_stand_alone_without_pronoun_or_could_not_look,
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
