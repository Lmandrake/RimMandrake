#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_PUT_COMPONENT_RECORDS_THROUGH_BINDING_LANGUAGE_CHECK.

Verifies every pipeline component record named in design/RimMandrake/standing_rulings.md
§A record that a pipeline component writes stands alone:
- job result (RESULT.md) and DONE.md
- hand-off record (handoff_record.py)
- end record (detached_helper.py end_raw/write_end_record)
- wait reason (cli.py wait)

Runs real code against temporary fixtures only. Never touches live state.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.pop("RM_BRIEF", None)     # a worker's own brief names Truestore pages, which this fixture's result does not answer
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

TOOL = os.path.join(HERE, "job_result.py")
HANDOFF_TOOL = os.path.join(HERE, "handoff_record.py")
ITEM = "RIMMANDRAKE_ACCEPT_RECORDS_STAND_ALONE_FIXTURE"
NOW = 1796709500

VALID_DONE_LINES = [
    f"RESULT: {ITEM}",
    "STATUS: DONE",
    "SUMMARY: Component records pass fixed-list and binding-language checks at each writer without blocking readers.",
    "LANDED: 1234567abcdef",
    "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_records_stand_alone.py | RED at before the change | GREEN at 1234567",
    "UNIT: src/RimMandrake/rimflow/selftest_records_stand_alone.py::t_fixed_list_field_rejects_coined_value | fixed list rejects coined values | RED FIRST: yes",
    "STAYS GREEN: src/RimMandrake/rimflow/selftest_records_stand_alone.py::t_no_reader_refuses_for_language_fault | readers never refuse prose with faults",
    "PROMISE PAGE: design/specs/2026-12-07-one-decider/records_stand_alone_boundary.md | 8",
    "CHANGED: src/RimMandrake/rimflow/job_result.py | Added shared record binding-language and fixed-list checks",
    "SWITCH: none",
    "LIVE: none",
    "NOT SEEN LIVE: live Work Desktop receipt poll | READ IT WITH: python3 src/RimMandrake/rimflow/selftest_accept_records_stand_alone.py",
    "UNTESTED: non-UTF-8 paths on Windows mount",
    "DIFFERENT FROM THE TICKET: none",
    "FRESH READ: SEALED 1234567abcdef",
    "IF IT BREAKS: job_result.py check rejects valid NOT READ causes | LOOK AT: src/RimMandrake/rimflow/job_result.py check_not_read_text",
    "IF IT BREAKS: desktop_read prints raw git fatal lines on status | LOOK AT: src/RimMandrake/rimflow/gemini_lane.py desktop_read",
    "NEXT: none",
]

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def run_cli(tool, *args):
    if tool == TOOL and args and args[0] == "check":    # job_result.py check reads LANDED against a fixture origin/main
        from selftest_accept_job_result import _origin_fixture
        clone, sha = _origin_fixture()
        path = Path(args[1])
        path.write_text(path.read_text(encoding="utf-8").replace("LANDED: 1234567abcdef", f"LANDED: {sha}"),
                        encoding="utf-8")
        args = (*args, "--repo", clone)
    return subprocess.run(
        [sys.executable, tool, *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )


def handoff_record_checked_at_writer_never_refused_at_reader():
    """Hand-off record writer check enforces fixed lists + guiding_prose + NOT READ; write/inbox never refuse language faults."""
    import handoff_record as HR

    good = {
        "writer": "whole_jobs",
        "ticket": "none",
        "about": "run:rm-gemini-job-1",
        "kind": "job ended: done",
        "outcome": "done",
        "reason": "-",
        "next_act": "Check the landed commit on origin/main.",
        "evidence": "run:rm-gemini-job-1; ended by: done; check: NOT READ: the test fixture was absent",
        "text": "Whole job rm-gemini-job-1 finished on Archmagi.",
    }
    res_ok = run_cli(HANDOFF_TOOL, "check", "--json", json.dumps(good))
    check(res_ok.returncode == 0, f"handoff check valid must exit 0, got {res_ok.returncode}: {res_ok.stdout}{res_ok.stderr}")

    bad = dict(good, outcome="mostly_done", next_act="It should check the belt.",
               evidence="run:rm-gemini-job-1; check: COULD NOT LOOK")
    res_bad = run_cli(HANDOFF_TOOL, "check", "--json", json.dumps(bad))
    out = (res_bad.stdout or "") + (res_bad.stderr or "")
    check(res_bad.returncode == 1, f"handoff check bad must exit 1, got {res_bad.returncode}: {out}")
    check("outcome" in out.lower() and "done" in out and "failed" in out,
          f"handoff check must name coined outcome and allowed list: {out!r}")
    check("pronoun" in out.lower() or "should" in out.lower() or "retired-name" in out.lower(),
          f"handoff check must report guiding_prose faults: {out!r}")
    check("NOT READ:" in out, f"handoff check must report COULD NOT LOOK -> NOT READ: repair: {out!r}")

    # Reader / handoff_record.write NEVER refuses for a language fault (only notes it)
    with tempfile.TemporaryDirectory(prefix="accept_records_handoff_") as tmp:
        root = Path(tmp)
        journal = root / "handoffs.jsonl"
        writers = root / HR.WRITERS_FILE
        table = HR.load_routes()
        writers.write_text(json.dumps({
            "writers": {w: {"state": "live", "since": "2026-12-01T00:00:00Z", "why": "test", "by": "selftest"}
                        for w in table["writers"]},
            "last": {},
        }), encoding="utf-8")
        lang_fault_rec = dict(good, next_act="It should check the belt.")
        with patch.dict(os.environ, RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers)):
            written, what = HR.write(lang_fault_rec, path=str(journal), table=table)
            check(written is not None and what == "new", f"handoff_record.write refused language fault: {written!r}")
            events = HR.read_events(str(journal))
            check(len(events) == 1, f"handoff_record.read_events failed on language-fault record: {events!r}")
            notes = events[0].get("notes") or []
            check(any("binding-language" in str(n).lower() or "pronoun" in str(n).lower() or "should" in str(n).lower()
                      for n in notes),
                  f"handoff_record.write must note the language fault without refusing: {notes!r}")


def wait_reason_checked_at_writer_never_refused_at_reader():
    """Wait reason rejects coined wait kind, bare pronouns, and raw COULD NOT LOOK at writer; cli.py wait notes without refusing."""
    import cli
    import model as LM

    good = {
        "item": ITEM,
        "kind": "date",
        "until": "2027-01-15T00:00:00Z",
        "reason": "The ticket waits until the weekly Codex reset opens capacity.",
    }
    res_ok = run_cli(TOOL, "check-record", "--kind", "wait_reason", "--json", json.dumps(good))
    check(res_ok.returncode == 0, f"wait_reason valid must exit 0, got {res_ok.returncode}: {res_ok.stdout}{res_ok.stderr}")

    bad = {
        "item": ITEM,
        "kind": "vibes",
        "until": "2027-01-15T00:00:00Z",
        "reason": "It should wait because COULD NOT LOOK.",
    }
    res_bad = run_cli(TOOL, "check-record", "--kind", "wait_reason", "--json", json.dumps(bad))
    out = (res_bad.stdout or "") + (res_bad.stderr or "")
    check(res_bad.returncode == 1, f"wait_reason bad must exit 1, got {res_bad.returncode}: {out}")
    check("vibes" in out and "date" in out and "block" in out,
          f"wait_reason bad must name coined kind and allowed list: {out!r}")
    check("pronoun" in out.lower() and "should" in out.lower(),
          f"wait_reason bad must flag pronoun and should via guiding_prose: {out!r}")
    check("NOT READ:" in out, f"wait_reason bad must direct COULD NOT LOOK -> NOT READ: <plain cause>: {out!r}")

    # cli.py wait notes binding-language faults on the reason without refusing the wait
    with tempfile.TemporaryDirectory(prefix="accept_records_wait_") as tmp:
        root = Path(tmp)
        ledger = root / "ledger.jsonl"
        ledger.write_text(json.dumps({
            "event": "file", "id": ITEM, "seat": "BENCH", "ts": LM.stamp(NOW),
            "title": "Wait fixture", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")
        env = dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                   RIMFLOW_SEAT="BENCH", RM_UNDER_SELFTEST="1")
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "cli.py"), "wait", ITEM,
             "--until", "2027-12-31", "--reason", "It should wait for the belt."],
            capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=30,
        )
        combined = (r.stdout or "") + (r.stderr or "")
        check(r.returncode == 0, f"rimflow wait must not refuse for language fault, got rc {r.returncode}: {combined}")
        check(f"wait {ITEM} until" in combined, f"rimflow wait did not record wait: {combined!r}")
        check("BINDING LANGUAGE" in combined.upper() or "pronoun" in combined.lower(),
              f"rimflow wait must note binding-language faults with repair: {combined!r}")


def result_files_report_language_fault_and_stay_readable():
    with tempfile.TemporaryDirectory(prefix="accept_records_result_") as tmp:
        for name in ("RESULT.md", "DONE.md"):
            lines = ["SUMMARY: It should wait for the belt." if line.startswith("SUMMARY:") else line
                     for line in VALID_DONE_LINES]
            path = Path(tmp) / name
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            checked = run_cli(TOOL, "check", str(path))
            output = checked.stdout + checked.stderr
            check(checked.returncode == 1 and "SUMMARY" in output and "pronoun" in output.lower(),
                  f"{name}: writer must name the summary language fault: {output!r}")
            read = run_cli(TOOL, "read", str(path))
            fields = json.loads(read.stdout) if read.returncode == 0 else {}
            check(fields.get("SUMMARY") == "It should wait for the belt.",
                  f"{name}: reader must keep the summary: {read.stdout}{read.stderr}")


def detached_end_reports_language_fault_and_stays_readable():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    from selftest_accept_job_result import detached_end_fixture

    with tempfile.TemporaryDirectory(prefix="accept_records_end_") as tmp:
        raw, journal, writers = detached_end_fixture(Path(tmp), next_act="It should wait for the belt.")
        faults = JR.check_end_record(raw)
        check(any("next_act" in fault and "pronoun" in fault.lower() for fault in faults),
              f"end writer check must name the next_act language fault: {faults!r}")
        with patch.dict(os.environ, RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers)):
            record, step = DH.write_end_record(raw, NOW)
        events = HR.read_events(str(journal))
        check(record is not None and len(events) == 1, f"language fault must leave a readable end record: {step}")
        notes = events[0].get("notes", []) if events else []
        check(any("next_act" in note and "[should]" in note for note in notes), f"end record must retain the language fault: {notes!r}")


def main():
    for fn in (
        handoff_record_checked_at_writer_never_refused_at_reader,
        wait_reason_checked_at_writer_never_refused_at_reader,
        result_files_report_language_fault_and_stay_readable,
        detached_end_reports_language_fault_and_stays_readable,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            FAILS.append(f"{fn.__name__} raised {type(exc).__name__}: {exc}")
            print(f"FAIL: {fn.__name__} raised {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if FAILS else 'ALL PASS'} (selftest_accept_records_stand_alone.py): {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
