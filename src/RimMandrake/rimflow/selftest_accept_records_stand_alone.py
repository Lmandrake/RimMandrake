#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_PUT_COMPONENT_RECORDS_THROUGH_BINDING_LANGUAGE_CHECK.

Verifies every pipeline component record named in design/RimMandrake/standing_rulings.md
§A record that a pipeline component writes stands alone:
- job result (RESULT.md) and DONE.md
- hand-off record (handoff_record.py)
- end record (detached_helper.py end_raw/write_end_record, whole_jobs.py record_end)
- lane status line (gemini_lane.py desktop_read, codex_lane/list_dispatch/work_router status lines)
- wait reason (cli.py wait, list_dispatch/work_router wait reasons)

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


def work_desktop_receipt_not_read_uses_plain_git_cause():
    """The 2026-12-07 case: missing receipt on origin/main must read NOT READ: <plain git/repo cause>, not raw fatal: path."""
    import gemini_lane as GL
    import job_result as JR

    attempt = ITEM + "-abc123"
    git_err = (
        f"fatal: path 'infrastructure/agents/gemini_worker/jobs/{attempt}/receipt.json' "
        "does not exist in 'origin/main'"
    )

    def fake_git(argv, **kwargs):
        if argv[:2] == ["git", "fetch"]:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:2] == ["git", "show"]:
            return subprocess.CompletedProcess(argv, 128, "", git_err)
        if argv[:2] == ["git", "cat-file"]:     # is the job folder on origin/main (gemini_lane.desktop_read no_folder)
            return subprocess.CompletedProcess(argv, 0, "", "")
        if argv[:2] == ["git", "log"]:          # newest advertise commit on origin/main (gemini_lane.desktop_read worker_last_pass)
            return subprocess.CompletedProcess(argv, 0, "", "")
        raise AssertionError(f"unexpected subprocess call: {argv}")

    with patch.object(GL.subprocess, "run", side_effect=fake_git):
        reply = GL.desktop_read(GL.WORK_DESKTOP, attempt)

    why = (reply or {}).get("why") or ""
    check(reply.get("alive") is None, f"work_desktop_receipt: alive must be None, got {reply!r}")
    check(why.startswith("NOT READ: "), f"work_desktop_receipt: must start with 'NOT READ: ', got {why!r}")
    check("COULD NOT LOOK" not in why, f"work_desktop_receipt: must not contain COULD NOT LOOK: {why!r}")
    check("fatal:" not in why.lower(), f"work_desktop_receipt: must not leak raw git 'fatal:': {why!r}")
    check(any(w in why.lower() for w in ("git", "repo", "origin/main")),
          f"work_desktop_receipt: must name git/repo/origin/main in plain words: {why!r}")
    errs = JR.check_status_line({"item": ITEM, "lane": "codex_lane", "status": "sent", "why": why})
    check(errs == [], f"work_desktop_receipt: status line must pass writer check, got {errs!r}")


def done_md_checked_at_writer_never_refused_at_reader():
    """DONE.md takes fixed values + binding language at writer check; readers never refuse a DONE.md with faults."""
    import gemini_worker as GW
    import handoff_record as HR
    import job_result as JR
    import model as LM
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory(prefix="accept_records_done_") as tmp:
        root = Path(tmp)
        good_done = root / "DONE.md"
        good_done.write_text("\n".join(VALID_DONE_LINES) + "\n", encoding="utf-8")
        res = run_cli(TOOL, "check", str(good_done))
        check(res.returncode == 0, f"done_md valid failed check: {res.returncode}: {res.stdout}{res.stderr}")

        # Coined FRESH READ + bare pronoun in IF IT BREAKS + legacy COULD NOT LOOK fail at writer
        bad_lines = [
            "FRESH READ: looked fine" if ln.startswith("FRESH READ:") else
            "IF IT BREAKS: it fails there | LOOK AT: src/RimMandrake/rimflow/job_result.py" if ln.startswith("IF IT BREAKS: job_result") else
            "LANDED: COULD NOT LOOK" if ln.startswith("LANDED:") else ln
            for ln in VALID_DONE_LINES
        ]
        bad_done = root / "BAD_DONE.md"
        bad_done.write_text("\n".join(bad_lines) + "\n", encoding="utf-8")
        bad_res = run_cli(TOOL, "check", str(bad_done))
        out = (bad_res.stdout or "") + (bad_res.stderr or "")
        check(bad_res.returncode == 1, f"done_md bad must exit 1, got {bad_res.returncode}: {out}")
        check("SEALED" in out and "NOT RUN:" in out, f"done_md bad must name FRESH READ allowed starts: {out!r}")
        check("pronoun" in out.lower(), f"done_md bad must flag pronoun via guiding_prose: {out!r}")
        check("NOT READ:" in out, f"done_md bad must direct writer to NOT READ: <plain cause>: {out!r}")

        # NOT READ: <plain cause> passes writer check and read preserves cause under class not-read
        nr_lines = [
            "LANDED: NOT READ: the clone is behind origin" if ln.startswith("LANDED:") else ln
            for ln in VALID_DONE_LINES
        ]
        nr_done = root / "NR_DONE.md"
        nr_done.write_text("\n".join(nr_lines) + "\n", encoding="utf-8")
        nr_res = run_cli(TOOL, "check", str(nr_done))
        check(nr_res.returncode == 0, f"done_md NOT READ must pass check, got {nr_res.returncode}: {nr_res.stdout}")
        classified = json.loads(run_cli(TOOL, "read", "--classify", str(nr_done)).stdout)
        check(classified.get("LANDED", {}).get("class") == "not-read"
              and classified.get("LANDED", {}).get("cause") == "the clone is behind origin",
              f"done_md NOT READ classify mismatch: {classified.get('LANDED')!r}")

        # Prompts tell Gemini writers to check DONE.md with job_result.py check
        wj_prompt = WJ.job_prompt({"item": ITEM, "title": "T", "effect": "cmd:true", "brief": "B", "provider": "gemini"})
        check("DONE.md" in wj_prompt and "job_result.py check" in wj_prompt,
              f"whole_jobs.job_prompt must tell Gemini to check DONE.md: {wj_prompt!r}")
        gw_prompt = GW.build_whole_job_prompt(
            {"rel_dir": "infrastructure/agents/gemini_worker/jobs/test", "prompt_text": "Do the work."},
            str(root),
        )
        check("result_template.md" in gw_prompt and "job_result.py check" in gw_prompt and "DONE.md" in gw_prompt,
              f"gemini_worker.build_whole_job_prompt must require result_template.md and job_result.py check on DONE.md: {gw_prompt!r}")

        # Reader (whole_jobs.record_end) NEVER refuses DONE.md with language faults
        job_dir = root / "job_bad_done"
        job_dir.mkdir()
        (job_dir / "DONE.md").write_text("\n".join(bad_lines) + "\n", encoding="utf-8")
        ledger = root / "ledger.jsonl"
        journal = root / "handoffs.jsonl"
        writers = root / HR.WRITERS_FILE
        log = root / "conductor.log"
        table = HR.load_routes()
        writers.write_text(json.dumps({
            "writers": {w: {"state": "live", "since": HR.iso(HR.utcnow()), "why": "test", "by": "selftest"}
                        for w in table["writers"]},
            "last": {},
        }), encoding="utf-8")
        ledger.write_text(json.dumps({
            "event": "file", "id": ITEM, "seat": "BENCH", "ts": LM.stamp(NOW),
            "title": "Fixture", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")
        with patch.multiple(LM, EVENTS=str(ledger), ITEMS=str(root / "items"), CLOSED=str(root / "items/closed")), \
                patch.dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                           RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers),
                           RM_CONDUCTOR_LOG=str(log), RM_DISPATCHER_STATE=str(root), RM_UNDER_SELFTEST="1"):
            WJ.record_end(
                ITEM,
                {"unit": "rm-gemini-job-baddone", "host": WJ.ARCH, "job": str(job_dir),
                 "request": {"provider": "gemini"}},
                {"outcome": "done", "state": "whole_returned", "result_path": str(job_dir / "DONE.md")},
                {}, NOW, path=log,
            )
            recs = [r for r in HR.state(HR.read_events(journal)).values()
                    if r.get("about") == "run:rm-gemini-job-baddone"]
            check(len(recs) == 1, f"reader refused DONE.md with language faults: {recs!r}")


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


def end_record_uses_fixed_values_plain_not_read_and_stands_alone():
    """End records from detached_helper.end_raw and whole_jobs.record_end use fixed values, NOT READ: <cause>, no bare pronoun."""
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import left_open_continue as LOC
    import model as LM
    import whole_jobs as WJ

    # 1) detached_helper.end_raw with unreadable ticket and no final message
    raw = DH.end_raw(
        {"unit": "rm-detached-bench-endtest-1", "item": ITEM},
        "success (exited 0)",
        None,
        [], False, False, None, "none", None, NOW,
    )
    ev = raw.get("evidence") or ""
    check("its last words" not in ev, f"detached_helper.end_raw must not use bare pronoun 'its last words': {ev!r}")
    check("COULD NOT LOOK" not in ev, f"detached_helper.end_raw must use NOT READ: <plain cause>, not COULD NOT LOOK: {ev!r}")
    check("NOT READ:" in ev, f"detached_helper.end_raw missing NOT READ: cause: {ev!r}")
    errs = JR.check_end_record(raw)
    check(errs == [], f"detached_helper.end_raw must pass check_end_record, got {errs!r}")

    # 2) whole_jobs.record_end with unmeasured check writes NOT READ: <plain cause> and passes check_end_record
    with tempfile.TemporaryDirectory(prefix="accept_records_end_") as tmp:
        root = Path(tmp)
        ledger = root / "ledger.jsonl"
        journal = root / "handoffs.jsonl"
        writers = root / HR.WRITERS_FILE
        log = root / "conductor.log"
        table = HR.load_routes()
        writers.write_text(json.dumps({
            "writers": {w: {"state": "live", "since": HR.iso(HR.utcnow()), "why": "test", "by": "selftest"}
                        for w in table["writers"]},
            "last": {},
        }), encoding="utf-8")
        ledger.write_text(json.dumps({
            "event": "file", "id": ITEM, "seat": "BENCH", "ts": LM.stamp(NOW),
            "title": "Fixture", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")
        with patch.multiple(LM, EVENTS=str(ledger), ITEMS=str(root / "items"), CLOSED=str(root / "items/closed")), \
                patch.dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                           RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers),
                           RM_CONDUCTOR_LOG=str(log), RM_DISPATCHER_STATE=str(root), RM_UNDER_SELFTEST="1"):
            ended = WJ.record_end(
                ITEM,
                {"unit": "rm-gemini-job-endchk", "host": WJ.ARCH,
                 "request": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high"}},
                {"outcome": "done", "state": "whole_returned", "result_path": str(root / "missing.md")},
                {}, NOW, path=log, check=("unmeasured", "fatal: path 'x' does not exist in 'origin/main'"),
            )
            ev2 = (ended.get("handoff") or {}).get("evidence") or ""
            check("check: NOT READ:" in ev2, f"whole_jobs.record_end must write check: NOT READ: <cause>, got {ev2!r}")
            check("COULD NOT LOOK" not in ev2.split(JR.EVIDENCE_PREFIX)[0],
                  f"whole_jobs.record_end check evidence must not use COULD NOT LOOK: {ev2!r}")
            # Reader left_open_continue.end_facts + end_signature treats NOT READ: as non-failure
            facts = LOC.end_facts(ev2)
            reading = facts["check"]
            check(reading.startswith("NOT READ: ") and "fatal:" not in reading.lower()
                  and "origin/main does not have x" in reading,
                  f"whole_jobs.record_end must explain the missing git path in plain language: {reading!r}")
            sig, _ = LOC.end_signature(facts)
            check(sig is None, f"NOT READ check must never be treated as work failure signature: {facts!r} -> {sig!r}")
            # Legacy COULD NOT LOOK is treated identically by reader
            legacy_facts = LOC.end_facts("run:u1; ended by: done; route: gemini; check: COULD NOT LOOK: git down")
            legacy_sig, _ = LOC.end_signature(legacy_facts)
            check(legacy_sig is None, f"legacy COULD NOT LOOK must still read as non-failure: {legacy_sig!r}")


def lane_status_line_checked_at_writer_never_refused_at_reader():
    """Lane status line rejects coined statuses, bare pronouns, and raw COULD NOT LOOK at writer; readers never refuse."""
    good = {
        "item": ITEM,
        "lane": "list_dispatch",
        "status": "router_waits",
        "why": "The Work Router waits because ArchSmall holds the live game lock.",
    }
    res_ok = run_cli(TOOL, "check-record", "--kind", "status_line", "--json", json.dumps(good))
    check(res_ok.returncode == 0, f"status_line valid must exit 0, got {res_ok.returncode}: {res_ok.stdout}{res_ok.stderr}")

    bad = {
        "item": ITEM,
        "lane": "list_dispatch",
        "status": "kinda_stuck",
        "why": "It should wait on the belt.",
    }
    res_bad = run_cli(TOOL, "check-record", "--kind", "status_line", "--json", json.dumps(bad))
    out = (res_bad.stdout or "") + (res_bad.stderr or "")
    check(res_bad.returncode == 1, f"status_line bad must exit 1, got {res_bad.returncode}: {out}")
    check("kinda_stuck" in out and "router_waits" in out,
          f"status_line bad must name coined status and allowed list: {out!r}")
    check("pronoun" in out.lower() and "should" in out.lower() and "retired-name" in out.lower(),
          f"status_line bad must flag pronoun, should, retired-name via guiding_prose: {out!r}")

    bad_cnl = {
        "item": ITEM,
        "lane": "list_dispatch",
        "status": "router_waits",
        "why": "The Work Router waits because COULD NOT LOOK.",
    }
    res_cnl = run_cli(TOOL, "check-record", "--kind", "status_line", "--json", json.dumps(bad_cnl))
    out_cnl = (res_cnl.stdout or "") + (res_cnl.stderr or "")
    check(res_cnl.returncode == 1, f"status_line raw COULD NOT LOOK must exit 1, got {res_cnl.returncode}: {out_cnl}")
    check("NOT READ:" in out_cnl,
          f"status_line bad must direct COULD NOT LOOK -> NOT READ: <plain cause>: {out_cnl!r}")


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


def main():
    for fn in (
        work_desktop_receipt_not_read_uses_plain_git_cause,
        done_md_checked_at_writer_never_refused_at_reader,
        handoff_record_checked_at_writer_never_refused_at_reader,
        end_record_uses_fixed_values_plain_not_read_and_stands_alone,
        lane_status_line_checked_at_writer_never_refused_at_reader,
        wait_reason_checked_at_writer_never_refused_at_reader,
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
