#!/usr/bin/env python3
"""selftest_job_result.py — unit tests for each promise of design/specs/2026-12-07-one-decider/job_result_boundary.md.

Ticket: RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END.
Runs the real job_result.py, whole_jobs.record_end, and detached_helper.write_end_record against
temporary files and temporary hand-off state. Never touches live state.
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

FULL_TEMPLATE = """\
RESULT: RIMMANDRAKE_UNIT_TEST_ITEM
STATUS: DONE
SUMMARY: Built the result template checker and wired both end steps.
LANDED: 1234567890
ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | RED at before the change | GREEN at 1234567890
UNIT: src/RimMandrake/rimflow/selftest_job_result.py::t_check_names_every_missing_key | missing keys are named | RED FIRST: yes
STAYS GREEN: src/RimMandrake/rimflow/selftest_job_result.py::t_check_accepts_none_as_a_value | none values stay green
PROMISE PAGE: design/specs/2026-12-07-one-decider/job_result_boundary.md | 6
CHANGED: src/RimMandrake/rimflow/job_result.py | added check and read commands
SWITCH: none
LIVE: none
NOT SEEN LIVE: real run on Archmagi | READ IT WITH: python3 src/RimMandrake/rimflow/handoff_record.py inbox Conductor
UNTESTED: none
DIFFERENT FROM THE TICKET: none
FRESH READ: SEALED 1234567890
IF IT BREAKS: end record lacks fields | LOOK AT: src/RimMandrake/rimflow/whole_jobs.py record_end
NEXT: none
"""


def check(name, ok, got=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:500],)))
    if not ok:
        FAILS.append(name)


def t_check_names_every_missing_key():
    import job_result as JR

    # Empty input must report EVERY template key with a repair
    problems = JR.check_text("")
    joined = "\n".join(problems)
    missing_reported = [k for k in JR.TEMPLATE_KEYS if k in joined]
    check(
        "empty input names all %d missing keys" % len(JR.TEMPLATE_KEYS),
        len(missing_reported) == len(JR.TEMPLATE_KEYS),
        (len(missing_reported), set(JR.TEMPLATE_KEYS) - set(missing_reported)),
    )

    # Removing two specific keys reports both keys and their repairs, and nothing else
    dropped = {"UNTESTED", "SWITCH", "NEXT"}
    partial = "\n".join(
        ln for ln in FULL_TEMPLATE.splitlines() if not any(ln.startswith(k + ":") for k in dropped)
    ) + "\n"
    problems2 = JR.check_text(partial)
    joined2 = "\n".join(problems2)
    check(
        "partial input names each dropped key with repair",
        len(problems2) == 3 and all((k + ":") in joined2 for k in dropped),
        problems2,
    )

    # Correct input stays green
    check("full template has zero problems", JR.check_text(FULL_TEMPLATE) == [], JR.check_text(FULL_TEMPLATE))


def t_check_accepts_none_as_a_value():
    import job_result as JR

    all_none = """\
RESULT: RIMMANDRAKE_UNIT_NONE_ITEM
STATUS: LEFT OPEN
SUMMARY: Set down after offline check; live check remains.
LANDED: none
ACCEPTANCE: none
UNIT: none
STAYS GREEN: none
PROMISE PAGE: none
CHANGED: none
SWITCH: none
LIVE: none
NOT SEEN LIVE: none
UNTESTED: none
DIFFERENT FROM THE TICKET: none
FRESH READ: none
IF IT BREAKS: none
NEXT: none
"""
    check("none accepted for every optional-content key", JR.check_text(all_none) == [], JR.check_text(all_none))

    # RESULT, STATUS, and SUMMARY must NOT accept none
    for key in ("RESULT", "STATUS", "SUMMARY"):
        bad_lines = []
        for ln in all_none.splitlines():
            if ln.startswith(key + ":"):
                bad_lines.append(key + ": none")
            else:
                bad_lines.append(ln)
        probs = JR.check_text("\n".join(bad_lines) + "\n")
        check(
            "%s: none is refused" % key,
            bool(probs) and any(key in p for p in probs),
            probs,
        )


def t_read_never_raises_on_bad_input():
    import job_result as JR

    with tempfile.TemporaryDirectory(prefix="unit_job_result_bad_") as tmp:
        missing = os.path.join(tmp, "does_not_exist.md")
        binary = Path(tmp) / "garbage.bin"
        binary.write_bytes(b"\xff\xfe\x00\x80\x81not utf-8 at all\x00")
        bad_json = Path(tmp) / "broken.json"
        bad_json.write_text("{not valid json", encoding="utf-8")
        empty = Path(tmp) / "empty.md"
        empty.write_text("", encoding="utf-8")

        for label, arg in (
            ("missing path", missing),
            ("directory path", tmp),
            ("None path", None),
            ("binary garbage", str(binary)),
            ("malformed json", str(bad_json)),
            ("empty file", str(empty)),
        ):
            got = JR.read_file(arg)
            check(
                "read_file(%s) returns dict without raising" % label,
                isinstance(got, dict) and set(got.keys()) == set(JR.TEMPLATE_KEYS),
                got,
            )

        check(
            "read_text(None) returns dict without raising",
            isinstance(JR.read_text(None), dict) and set(JR.read_text(None).keys()) == set(JR.TEMPLATE_KEYS),
        )

        # CLI `read` on missing and binary files exits 0 and prints valid JSON
        for label, path in (("missing", missing), ("binary", str(binary)), ("bad_json", str(bad_json))):
            res = subprocess.run(
                [sys.executable, TOOL, "read", path],
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                timeout=30,
            )
            parsed = json.loads(res.stdout) if res.returncode == 0 and res.stdout.strip() else None
            check(
                "CLI read on %s exits 0 with valid JSON" % label,
                res.returncode == 0 and isinstance(parsed, dict) and parsed.get("STATUS") == JR.COULD_NOT_LOOK,
                (res.returncode, res.stdout[:200], res.stderr[:200]),
            )


def t_read_marks_absent_field_could_not_look():
    import job_result as JR

    partial = "RESULT: RIMMANDRAKE_PARTIAL\nSTATUS: BLOCKED\nUNTESTED:\n"
    got = JR.read_text(partial)
    check("present keys read their values", got["RESULT"] == "RIMMANDRAKE_PARTIAL" and got["STATUS"] == "BLOCKED", got)
    check("empty-value key reads COULD NOT LOOK", got["UNTESTED"] == JR.COULD_NOT_LOOK, got["UNTESTED"])
    absent = [k for k in JR.TEMPLATE_KEYS if k not in ("RESULT", "STATUS")]
    check(
        "every absent key reads COULD NOT LOOK",
        all(got[k] == JR.COULD_NOT_LOOK for k in absent),
        {k: got[k] for k in absent if got[k] != JR.COULD_NOT_LOOK},
    )

    # Also verify JSON wrapper extraction (e.g., Claude .out.json with {"result": "..."})
    with tempfile.TemporaryDirectory(prefix="unit_job_result_json_") as tmp:
        out_json = Path(tmp) / "unit.out.json"
        out_json.write_text(json.dumps({"result": "RESULT: RIMMANDRAKE_FROM_JSON\nSTATUS: DONE\n"}), encoding="utf-8")
        jgot = JR.read_file(str(out_json))
        check(
            "read_file extracts template from Claude output JSON and marks absent keys COULD NOT LOOK",
            jgot["RESULT"] == "RIMMANDRAKE_FROM_JSON"
            and jgot["STATUS"] == "DONE"
            and jgot["SUMMARY"] == JR.COULD_NOT_LOOK,
            jgot,
        )


def t_end_step_never_refuses_on_template():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import list_dispatch as LD
    import model as LM
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory(prefix="unit_job_result_end_") as tmp:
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
        old_repo = LD.REPO
        os.environ["RM_HANDOFF_JOURNAL"] = journal
        os.environ["RM_CONDUCTOR_LOG"] = log
        os.environ["RM_DISPATCHER_STATE"] = state_dir
        os.environ["RIMFLOW_LEDGER"] = ledger_file
        try:
            # Whole job with COMPLETE template -> fields appear in both returned handoff and persisted journal record
            good_dir = Path(tmp) / "good_job"
            good_dir.mkdir()
            (good_dir / "RESULT.md").write_text(FULL_TEMPLATE, encoding="utf-8")
            rec_good = {
                "unit": "rm-codex-job-unit-good",
                "host": WJ.ARCH,
                "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"},
            }
            ended_good = WJ.record_end(
                "RIMMANDRAKE_UNIT_GOOD",
                rec_good,
                {"outcome": "done", "state": "whole_returned", "why": "ok", "result_path": str(good_dir)},
                {"result": "success", "ended_at": 1_800_000_000.0},
                1_800_000_000.0,
                path=log,
            )
            f_good = JR.evidence_fields((ended_good.get("handoff") or {}).get("evidence", ""))
            check(
                "whole_jobs.record_end attaches parsed fields from RESULT.md",
                f_good.get("STATUS") == "DONE" and f_good.get("LANDED") == "1234567890",
                f_good,
            )

            # Whole job with repo-relative result_path (Work Desktop Gemini job) resolved against LD.REPO even when cwd differs
            fake_repo = Path(tmp) / "fake_repo"
            rel_done = Path("infrastructure/agents/gemini_worker/jobs/attempt-rel/DONE.md")
            (fake_repo / rel_done).parent.mkdir(parents=True, exist_ok=True)
            (fake_repo / rel_done).write_text(FULL_TEMPLATE, encoding="utf-8")
            LD.REPO = str(fake_repo)
            rec_rel = {
                "unit": "rm-gemini-job-unit-rel",
                "host": WJ.WORK_DESKTOP,
                "request": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high"},
            }
            ended_rel = WJ.record_end(
                "RIMMANDRAKE_UNIT_REL",
                rec_rel,
                {"outcome": "done", "state": "whole_returned", "why": "ok", "result_path": str(rel_done)},
                {"result": "success", "ended_at": 1_800_000_000.0},
                1_800_000_000.0,
                path=log,
            )
            LD.REPO = old_repo
            f_rel = JR.evidence_fields((ended_rel.get("handoff") or {}).get("evidence", ""))
            check(
                "whole_jobs.record_end resolves repo-relative result_path against LD.REPO",
                f_rel.get("STATUS") == "DONE" and f_rel.get("LANDED") == "1234567890",
                f_rel,
            )

            # Whole job with missing/malformed result -> never refuses, fields are COULD NOT LOOK
            rec_bad = {
                "unit": "rm-codex-job-unit-missing",
                "host": WJ.ARCH,
                "request": {"provider": "codex", "model": "gpt-6.1-sol", "effort": "high"},
            }
            ended_bad = WJ.record_end(
                "RIMMANDRAKE_UNIT_MISSING",
                rec_bad,
                {"outcome": "done", "state": "whole_returned", "why": "ok", "result_path": os.path.join(tmp, "absent")},
                {"result": "success", "ended_at": 1_800_000_000.0},
                1_800_000_000.0,
                path=log,
            )
            f_bad = JR.evidence_fields((ended_bad.get("handoff") or {}).get("evidence", ""))
            check(
                "whole_jobs.record_end never refuses on missing result and records COULD NOT LOOK",
                all(f_bad.get(k) == JR.COULD_NOT_LOOK for k in JR.TEMPLATE_KEYS),
                f_bad,
            )

            # Verify persisted journal records for whole_jobs.record_end carry result_fields in their written evidence
            by_about = {r.get("about"): r for r in HR.state(HR.read_events(journal)).values()}
            j_good = JR.evidence_fields((by_about.get("run:rm-codex-job-unit-good") or {}).get("evidence", ""))
            j_rel = JR.evidence_fields((by_about.get("run:rm-gemini-job-unit-rel") or {}).get("evidence", ""))
            j_bad = JR.evidence_fields((by_about.get("run:rm-codex-job-unit-missing") or {}).get("evidence", ""))
            check(
                "whole_jobs.record_end persists parsed result_fields in the handoff journal",
                j_good.get("STATUS") == "DONE"
                and j_good.get("LANDED") == "1234567890"
                and j_rel.get("STATUS") == "DONE"
                and all(j_bad.get(k) == JR.COULD_NOT_LOOK for k in JR.TEMPLATE_KEYS),
                (j_good, j_rel, j_bad),
            )

            # Detached write_end_record with malformed/missing result -> never refuses, writes record
            raw = {
                "writer": "detached_helper",
                "ticket": "none",
                "ticket_state": "none",
                "about": "run:rm-detached-unit-bad-1",
                "kind": "run ended: success",
                "outcome": "done",
                "reason": "-",
                "evidence": "run:rm-detached-unit-bad-1; exit: success (exited 0)",
                "text": "DETACHED RUN ENDED: run:rm-detached-unit-bad-1",
                "at": DH.iso(1_800_000_000.0),
            }
            det_rec, step = DH.write_end_record(dict(raw), 1_800_000_000.0, result_file=os.path.join(tmp, "nope.md"))
            f_det = JR.evidence_fields((det_rec or {}).get("evidence", ""))
            check(
                "detached_helper.write_end_record never refuses on absent result",
                det_rec is not None and all(f_det.get(k) == JR.COULD_NOT_LOOK for k in JR.TEMPLATE_KEYS),
                (det_rec, f_det, step),
            )

            # Detached write_end_record with complete RESULT.md -> preserves parsed fields in evidence
            good_md = Path(tmp) / "det_RESULT.md"
            good_md.write_text(FULL_TEMPLATE, encoding="utf-8")
            raw2 = dict(raw, about="run:rm-detached-unit-good-2", evidence="run:rm-detached-unit-good-2; exit: success (exited 0)")
            det_rec2, step2 = DH.write_end_record(raw2, 1_800_000_000.0, result_file=str(good_md))
            f_det2 = JR.evidence_fields((det_rec2 or {}).get("evidence", ""))
            check(
                "detached_helper.write_end_record attaches parsed fields from complete RESULT.md",
                det_rec2 is not None and f_det2.get("RESULT") == "RIMMANDRAKE_UNIT_TEST_ITEM" and f_det2.get("STATUS") == "DONE",
                (det_rec2, f_det2, step2),
            )

            # Detached finish reads Transient/RESULT.md in the clone and writes parsed result_fields into the journal
            fin_clone = Path(tmp) / "fin_clone"
            (fin_clone / "Transient").mkdir(parents=True)
            (fin_clone / "Transient" / "RESULT.md").write_text(FULL_TEMPLATE, encoding="utf-8")
            fin_unit = "rm-detached-bench-unit-fin-1800000001"
            fin_out = Path(tmp) / (fin_unit + ".out.json")
            fin_err = Path(tmp) / (fin_unit + ".err")
            fin_out.write_text(json.dumps({"result": "Plain summary without template.", "usage": {"input_tokens": 5, "output_tokens": 5}}), encoding="utf-8")
            fin_err.write_text("", encoding="utf-8")
            DH.write_record(
                {
                    "unit": fin_unit,
                    "item": "RIMMANDRAKE_UNIT_TEST_ITEM",
                    "seat": "BENCH",
                    "model": "sonnet",
                    "clone": str(fin_clone),
                    "out": str(fin_out),
                    "err": str(fin_err),
                    "at": 1_800_000_000.0,
                    "status": "running",
                }
            )

            class _R:
                def __init__(self, rc=0, stdout=""):
                    self.returncode, self.stdout, self.stderr = rc, stdout, ""

            def _fake_runner(argv, **_kw):
                if argv[:2] == ["systemctl", "--user"]:
                    return _R(1, "Unit not found.")
                if argv[:1] == ["./publish"]:
                    return _R(0, "PUBLISHED 1234567890")
                if argv[:2] == ["git", "rev-list"]:
                    return _R(0, "0\n")
                return _R(0, "")

            frc, ftxt = DH.finish(
                fin_unit,
                now=1_800_000_120.0,
                env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"},
                runner=_fake_runner,
                log_path=log,
                item_reader=lambda _c, _i: {"state": "done", "notes": [], "rest": {"unit": fin_unit, "sha": "1234567890"}},
                waker=lambda *a: "posted",
            )
            by_about_after = {r.get("about"): r for r in HR.state(HR.read_events(journal)).values()}
            f_fin = JR.evidence_fields((by_about_after.get("run:" + fin_unit) or {}).get("evidence", ""))
            check(
                "detached_helper.finish reads Transient/RESULT.md and writes parsed result_fields into journal",
                frc == 0 and f_fin.get("RESULT") == "RIMMANDRAKE_UNIT_TEST_ITEM" and f_fin.get("STATUS") == "DONE",
                (frc, f_fin, ftxt[-300:]),
            )

            # Verify handoff journal holds all end records cleanly
            events = HR.read_events(journal)
            check("handoff journal recorded all end records", len(events) >= 6, len(events))
        finally:
            LD.REPO = old_repo
            LM.EVENTS = old_events
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def t_repeated_key_reads_as_a_list():
    import job_result as JR

    text = (
        "RESULT: RIMMANDRAKE_REPEAT_ITEM\n"
        "STATUS: DONE\n"
        "CHANGED: src/a.py | added a\n"
        "CHANGED: src/b.py | updated b\n"
        "UNIT: t.py::t_one | first promise | RED FIRST: yes\n"
        "UNIT: t.py::t_two | second promise | RED FIRST: yes\n"
        "UNIT: t.py::t_three | third promise | RED FIRST: no, existed before\n"
        "NEXT: none\n"
    )
    got = JR.read_text(text)
    check("single key reads as a string", got["RESULT"] == "RIMMANDRAKE_REPEAT_ITEM" and got["NEXT"] == "none", got)
    check(
        "repeated CHANGED reads as list in order",
        got["CHANGED"] == ["src/a.py | added a", "src/b.py | updated b"],
        got["CHANGED"],
    )
    check(
        "repeated UNIT reads as list of 3 in order",
        isinstance(got["UNIT"], list) and len(got["UNIT"]) == 3 and got["UNIT"][0].startswith("t.py::t_one"),
        got["UNIT"],
    )


def main():
    for fn in (
        t_check_names_every_missing_key,
        t_check_accepts_none_as_a_value,
        t_read_never_raises_on_bad_input,
        t_read_marks_absent_field_could_not_look,
        t_end_step_never_refuses_on_template,
        t_repeated_key_reads_as_a_list,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            check(fn.__name__, False, "%s: %s" % (type(exc).__name__, exc))
    print("%s (selftest_job_result.py): %d failure(s)" % ("FAIL" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
