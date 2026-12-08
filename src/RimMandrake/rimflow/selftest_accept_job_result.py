#!/usr/bin/env python3
"""selftest_accept_job_result.py — acceptance tests for job_result.py and the end-step wiring.

Ticket: RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END
Spec: design/specs/2026-12-07-one-decider/tickets.md, result_template.md, job_result_boundary.md.

Runs the real job_result.py CLI, whole_jobs.job_prompt / record_end, and detached_helper.FOOTER /
write_end_record against temporary files, a temporary hand-off journal, and a temporary Conductor log.
Never touches live state. Exits 0 when every scenario passes and 1 otherwise.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
TOOL = os.path.join(HERE, "job_result.py")

FAILS = []

COMPLETE_RESULT = """\
RESULT: RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END
STATUS: DONE
SUMMARY: Jobs check their own end results with job_result.py and end steps attach parsed fields to hand-off evidence.
LANDED: abc1234567
ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | RED at before the change | GREEN at abc1234567
UNIT: src/RimMandrake/rimflow/selftest_job_result.py::t_check_names_every_missing_key | check names every missing key | RED FIRST: yes
STAYS GREEN: src/RimMandrake/rimflow/selftest_job_result.py::t_check_accepts_none_as_a_value | none values pass check
PROMISE PAGE: design/specs/2026-12-07-one-decider/job_result_boundary.md | 6
CHANGED: src/RimMandrake/rimflow/job_result.py | added check and read commands for result_template.md
SWITCH: none
LIVE: none
NOT SEEN LIVE: live whole-job and detached runs using the updated footer | READ IT WITH: python3 src/RimMandrake/rimflow/handoff_record.py inbox Conductor
UNTESTED: real systemd finish hook invoking write_end_record on Archmagi
DIFFERENT FROM THE TICKET: none
FRESH READ: NOT RUN: outer worker runs the blind fresh read before publish
IF IT BREAKS: end step drops result fields | LOOK AT: src/RimMandrake/rimflow/whole_jobs.py record_end
IF IT BREAKS: detached footer fails STE lint | LOOK AT: src/RimMandrake/rimflow/selftest_footer_prose.py
NEXT: none
"""


def check(name, ok, got=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:500],)))
    if not ok:
        FAILS.append(name)


def run_cli(*args):
    return subprocess.run(
        [sys.executable, TOOL, *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )


def complete_result_passes():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_") as tmp:
        path = Path(tmp) / "RESULT.md"
        path.write_text(COMPLETE_RESULT, encoding="utf-8")
        res = run_cli("check", str(path))
        check("complete_result_passes: check exits 0", res.returncode == 0, (res.returncode, res.stdout, res.stderr))
        read_res = run_cli("read", str(path))
        check("complete_result_passes: read exits 0", read_res.returncode == 0, (read_res.returncode, read_res.stderr))
        data = json.loads(read_res.stdout) if read_res.returncode == 0 else {}
        check(
            "complete_result_passes: read parses RESULT, STATUS and repeated IF IT BREAKS",
            data.get("RESULT") == "RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END"
            and data.get("STATUS") == "DONE"
            and isinstance(data.get("IF IT BREAKS"), list)
            and len(data.get("IF IT BREAKS")) == 2,
            data,
        )


def missing_untested_line_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_") as tmp:
        lines = [ln for ln in COMPLETE_RESULT.splitlines() if not ln.startswith("UNTESTED:")]
        path = Path(tmp) / "RESULT.md"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(
            "missing_untested_line_is_named: exits 1 and names UNTESTED with repair",
            res.returncode == 1 and "UNTESTED" in out and "UNTESTED:" in out,
            (res.returncode, out),
        )


def green_without_red_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_") as tmp:
        bad = COMPLETE_RESULT.replace(
            "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | RED at before the change | GREEN at abc1234567",
            "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | GREEN at abc1234567",
        )
        path = Path(tmp) / "RESULT.md"
        path.write_text(bad, encoding="utf-8")
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(
            "green_without_red_is_named: exits 1 and names ACCEPTANCE and RED with repair",
            res.returncode == 1 and "ACCEPTANCE" in out and "RED" in out,
            (res.returncode, out),
        )


def status_outside_the_three_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_") as tmp:
        bad = COMPLETE_RESULT.replace("STATUS: DONE", "STATUS: MOSTLY DONE", 1)
        path = Path(tmp) / "RESULT.md"
        path.write_text(bad, encoding="utf-8")
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(
            "status_outside_the_three_is_named: exits 1 and names STATUS and allowed values",
            res.returncode == 1
            and "STATUS" in out
            and "MOSTLY DONE" in out
            and all(s in out for s in ("DONE", "LEFT OPEN", "BLOCKED")),
            (res.returncode, out),
        )


def free_text_end_still_routes():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import model as LM
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory(prefix="accept_job_result_end_") as tmp:
        journal = os.path.join(tmp, "handoffs.jsonl")
        log = os.path.join(tmp, "conductor.log")
        state_dir = os.path.join(tmp, "state")
        ledger_file = os.path.join(tmp, "ledger", "events.jsonl")
        os.makedirs(state_dir, exist_ok=True)
        os.makedirs(os.path.dirname(ledger_file), exist_ok=True)
        Path(ledger_file).write_text("", encoding="utf-8")
        old_env = {
            k: os.environ.get(k)
            for k in ("RM_HANDOFF_JOURNAL", "RM_CONDUCTOR_LOG", "RM_DISPATCHER_STATE", "RIMFLOW_LEDGER")
        }
        old_events = LM.EVENTS
        os.environ["RM_HANDOFF_JOURNAL"] = journal
        os.environ["RM_CONDUCTOR_LOG"] = log
        os.environ["RM_DISPATCHER_STATE"] = state_dir
        os.environ["RIMFLOW_LEDGER"] = ledger_file
        try:
            # 1. Whole job end step with plain prose RESULT.md
            job_dir = Path(tmp) / "whole_job"
            job_dir.mkdir()
            (job_dir / "RESULT.md").write_text("I finished the work and everything looks great.\n", encoding="utf-8")
            rec = {
                "unit": "rm-codex-job-accept-prose",
                "host": WJ.ARCH,
                "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"},
            }
            ended = WJ.record_end(
                "RIMMANDRAKE_FAKE_ACCEPT_PROSE",
                rec,
                {"outcome": "done", "state": "whole_returned", "why": "ok", "result_path": str(job_dir)},
                {"result": "success", "ended_at": 1_800_000_000.0},
                1_800_000_000.0,
                path=log,
            )
            whole_recs = [r for r in HR.state(HR.read_events(journal)).values() if r.get("about") == "run:rm-codex-job-accept-prose"]
            journal_ev = whole_recs[0].get("evidence", "") if whole_recs else ""
            fields = JR.evidence_fields(journal_ev)
            check(
                "free_text_end_still_routes: whole_jobs.record_end writes handoff with COULD NOT LOOK fields",
                bool(whole_recs)
                and JR.EVIDENCE_PREFIX in journal_ev
                and fields.get("STATUS") == JR.COULD_NOT_LOOK
                and fields.get("UNTESTED") == JR.COULD_NOT_LOOK
                and all(fields.get(k) == JR.COULD_NOT_LOOK for k in JR.TEMPLATE_KEYS),
                (whole_recs, fields),
            )
            # Route stays the same as an end with no template (same receiver as HR.route on that record)
            table = HR.load_routes()
            expected_to, _, _ = HR.route(whole_recs[0], table) if whole_recs else (None, None, None)
            check(
                "free_text_end_still_routes: whole_jobs handoff routes to the same receiver",
                bool(whole_recs) and whole_recs[0].get("to") == expected_to and expected_to is not None,
                (whole_recs[0].get("to") if whole_recs else None, expected_to),
            )

            # 2. Detached end step (write_end_record) with plain prose file
            prose_file = Path(tmp) / "detached_prose.txt"
            prose_file.write_text("Done fixing the bug, committed and published.\n", encoding="utf-8")
            raw_base = {
                "writer": "detached_helper",
                "ticket": "none",
                "ticket_state": "none",
                "about": "run:rm-detached-accept-prose-1",
                "kind": "direct line run ended",
                "outcome": "info",
                "reason": "-",
                "evidence": "run:rm-detached-accept-prose-1; exit: success (exited 0)",
                "text": "DETACHED RUN ENDED: run:rm-detached-accept-prose-1",
                "at": DH.iso(1_800_000_000.0),
            }
            before_to, _, _ = HR.route(dict(raw_base, try_count=1, **{"try": 1}), table)
            det_rec, step = DH.write_end_record(dict(raw_base), 1_800_000_000.0, result_file=str(prose_file))
            det_fields = JR.evidence_fields((det_rec or {}).get("evidence", ""))
            check(
                "free_text_end_still_routes: detached_helper.write_end_record writes record with COULD NOT LOOK fields and same receiver",
                det_rec is not None
                and JR.EVIDENCE_PREFIX in (det_rec.get("evidence") or "")
                and det_rec.get("to") == before_to
                and all(det_fields.get(k) == JR.COULD_NOT_LOOK for k in JR.TEMPLATE_KEYS),
                (det_rec, before_to, det_fields, step),
            )

            # 3. Prompts and footers instruct runs to use result_template.md and job_result.py check
            packet = {"item": "RIMMANDRAKE_X", "title": "Test", "effect": "cmd:true", "brief": "Do work.", "provider": "codex"}
            wp = WJ.job_prompt(packet)
            check(
                "free_text_end_still_routes: whole_jobs.job_prompt mentions result_template.md and job_result.py check",
                "result_template.md" in wp and "job_result.py check" in wp,
                wp,
            )
            check(
                "free_text_end_still_routes: detached_helper.FOOTER and DIRECT_FOOTER mention result_template.md and job_result.py check",
                "result_template.md" in DH.FOOTER
                and "job_result.py check" in DH.FOOTER
                and "result_template.md" in DH.DIRECT_FOOTER
                and "job_result.py check" in DH.DIRECT_FOOTER,
                (DH.FOOTER[-400:], DH.DIRECT_FOOTER[-400:]),
            )
        finally:
            LM.EVENTS = old_events
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def main():
    for scenario in (
        complete_result_passes,
        missing_untested_line_is_named,
        green_without_red_is_named,
        free_text_end_still_routes,
        status_outside_the_three_is_named,
    ):
        try:
            scenario()
        except Exception as exc:  # noqa: BLE001
            check(scenario.__name__, False, "%s: %s" % (type(exc).__name__, exc))
    print("%s (selftest_accept_job_result.py): %d failure(s)" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
