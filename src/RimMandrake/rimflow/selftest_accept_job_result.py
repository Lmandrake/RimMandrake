#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END.

Runs the real job_result.py CLI and the real end steps (whole_jobs.record_end,
detached_helper.write_end_record) against temporary fixtures (temp ledger,
temp hand-off journal, temp Conductor log, temp job folders). Never touches
live state.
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
ITEM = "RIMMANDRAKE_ACCEPT_JOB_RESULT_FIXTURE"
NOW = 1796696893

COMPLETE_LINES = [
    f"RESULT: {ITEM}",
    "STATUS: DONE",
    "SUMMARY: Jobs check their own result against the template before ending and end steps read fields without refusing.",
    "LANDED: 1234567abcdef",
    "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | RED at before the change | GREEN at 1234567",
    "UNIT: src/RimMandrake/rimflow/selftest_job_result.py::t_check_names_every_missing_key | check names every missing key | RED FIRST: yes",
    "STAYS GREEN: src/RimMandrake/rimflow/selftest_job_result.py::t_check_accepts_none_as_a_value | complete file with none values stays green",
    "PROMISE PAGE: design/specs/2026-12-07-one-decider/job_result_boundary.md | 6",
    "CHANGED: src/RimMandrake/rimflow/job_result.py | Added check and read CLI for result_template.md",
    "SWITCH: none",
    "LIVE: python3 src/RimMandrake/rimflow/job_result.py check RESULT.md | OK | 2026-12-07 18:30 PST",
    "NOT SEEN LIVE: detached_helper.finish on a live systemd unit | READ IT WITH: python3 src/RimMandrake/rimflow/selftest_detached_end_record.py",
    "UNTESTED: non-UTF-8 paths on Windows mount",
    "DIFFERENT FROM THE TICKET: none",
    "FRESH READ: SEALED 1234567abcdef",
    "IF IT BREAKS: job_result.py check rejects valid none values | LOOK AT: src/RimMandrake/rimflow/job_result.py check_text",
    "IF IT BREAKS: end step fails to write hand-off record on prose result | LOOK AT: src/RimMandrake/rimflow/whole_jobs.py record_end",
    "NEXT: none",
]

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


_ORIGIN = {}


def _origin_fixture():
    """-> (clone, sha): a clone whose origin (a local bare repo) holds one commit, so a LANDED sha reads landed."""
    if not _ORIGIN:
        import atexit
        import shutil
        tmp = tempfile.mkdtemp(prefix="accept_job_result_origin_")
        atexit.register(shutil.rmtree, tmp, True)
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        origin, clone = os.path.join(tmp, "origin.git"), os.path.join(tmp, "clone")
        for cwd, args in ((tmp, ["init", "-q", "--bare", "-b", "main", origin]), (tmp, ["clone", "-q", origin, clone]),
                          (clone, ["checkout", "-q", "-B", "main"]),
                          (clone, ["commit", "-q", "--allow-empty", "-m", "landed"]),
                          (clone, ["push", "-q", "origin", "main"])):
            subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=clone, capture_output=True, text=True,
                             check=True).stdout.strip()
        _ORIGIN.update(clone=clone, sha=sha)
    return _ORIGIN["clone"], _ORIGIN["sha"]


def run_cli(*args):
    if args and args[0] == "check":         # a check reads LANDED against the fixture's origin/main
        clone, sha = _origin_fixture()
        path = Path(args[1])
        path.write_text(path.read_text(encoding="utf-8").replace("LANDED: 1234567abcdef", f"LANDED: {sha}"),
                        encoding="utf-8")
        args = (*args, "--repo", clone)
    return subprocess.run(
        [sys.executable, TOOL, *args],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )


def write_lines(directory, name, lines):
    path = Path(directory) / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def complete_result_passes():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_complete_") as tmp:
        path = write_lines(tmp, "RESULT.md", COMPLETE_LINES)
        res = run_cli("check", str(path))
        check(res.returncode == 0, f"complete_result_passes: expected exit 0, got {res.returncode}: {res.stdout}{res.stderr}")
        read_res = run_cli("read", str(path))
        check(read_res.returncode == 0, f"complete_result_passes: read exit {read_res.returncode}: {read_res.stderr}")
        data = json.loads(read_res.stdout) if read_res.returncode == 0 else {}
        check(data.get("RESULT") == ITEM, f"complete_result_passes: RESULT={data.get('RESULT')!r}")
        check(data.get("STATUS") == "DONE", f"complete_result_passes: STATUS={data.get('STATUS')!r}")
        check(isinstance(data.get("IF IT BREAKS"), list) and len(data["IF IT BREAKS"]) == 2,
              f"complete_result_passes: IF IT BREAKS={data.get('IF IT BREAKS')!r}")


def missing_untested_line_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_untested_") as tmp:
        lines = [ln for ln in COMPLETE_LINES if not ln.startswith("UNTESTED:")]
        path = write_lines(tmp, "RESULT.md", lines)
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(res.returncode == 1, f"missing_untested_line_is_named: expected exit 1, got {res.returncode}: {out}")
        check("UNTESTED" in out, f"missing_untested_line_is_named: output must name UNTESTED: {out!r}")
        check("UNTESTED:" in out or "add" in out.lower() or "repair" in out.lower(),
              f"missing_untested_line_is_named: output must give repair: {out!r}")


def green_without_red_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_nored_") as tmp:
        lines = [
            "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | GREEN at 1234567"
            if ln.startswith("ACCEPTANCE:") else ln
            for ln in COMPLETE_LINES
        ]
        path = write_lines(tmp, "RESULT.md", lines)
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(res.returncode == 1, f"green_without_red_is_named: expected exit 1, got {res.returncode}: {out}")
        check("ACCEPTANCE" in out and "RED" in out.upper(),
              f"green_without_red_is_named: output must name ACCEPTANCE and RED repair: {out!r}")


def status_outside_the_three_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_status_") as tmp:
        lines = [
            "STATUS: MOSTLY DONE" if ln.startswith("STATUS:") else ln
            for ln in COMPLETE_LINES
        ]
        path = write_lines(tmp, "RESULT.md", lines)
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(res.returncode == 1, f"status_outside_the_three_is_named: expected exit 1, got {res.returncode}: {out}")
        check("STATUS" in out and all(s in out for s in ("DONE", "LEFT OPEN", "BLOCKED")),
              f"status_outside_the_three_is_named: output must name STATUS and valid values: {out!r}")


def free_text_end_still_routes():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import model as LM
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory(prefix="accept_job_result_route_") as tmp:
        root = Path(tmp)
        ledger = root / "ledger.jsonl"
        journal = root / "handoffs.jsonl"
        writers = root / HR.WRITERS_FILE
        log = root / "conductor.log"
        job_dir = root / "job_prose"
        job_dir.mkdir()
        prose_file = job_dir / "RESULT.md"
        prose_file.write_text("I fixed the thing and ran some checks. Looks good to me!\n", encoding="utf-8")

        table = HR.load_routes()
        writers.write_text(json.dumps({
            "writers": {w: {"state": "live", "since": HR.iso(HR.utcnow()), "why": "test", "by": "selftest"}
                        for w in table["writers"]},
            "last": {},
        }), encoding="utf-8")

        ledger.write_text(json.dumps({
            "event": "file", "id": ITEM, "seat": "BENCH", "ts": LM.stamp(NOW),
            "title": "Fixture ticket", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")

        with patch.multiple(LM, EVENTS=str(ledger), ITEMS=str(root / "items"), CLOSED=str(root / "items/closed")), \
                patch.dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                           RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers),
                           RM_CONDUCTOR_LOG=str(log), RM_DISPATCHER_STATE=str(root), RM_UNDER_SELFTEST="1"):
            # 1) Baseline expected receiver for whole_jobs on an open ticket, done outcome
            expected_wj_to, _, _ = HR.route({
                "writer": "whole_jobs", "ticket": ITEM, "ticket_state": "open",
                "about": "run:rm-gemini-job-prose", "kind": "job ended: done",
                "outcome": "done", "reason": "-",
            }, table)

            rec = {"unit": "rm-gemini-job-prose", "host": WJ.ARCH, "job": str(job_dir),
                   "request": {"provider": "gemini", "model": "gemini-4-neon-high", "effort": "high"}}
            result = {"outcome": "done", "state": "whole_returned", "result_path": str(job_dir)}
            WJ.record_end(ITEM, rec, result, {}, NOW, path=log)

            wj_records = [r for r in HR.state(HR.read_events(journal)).values()
                          if r.get("writer") == "whole_jobs" and r.get("about") == "run:rm-gemini-job-prose"]
            check(len(wj_records) == 1, f"free_text_end_still_routes (whole_jobs): expected 1 record, got {wj_records}")
            if wj_records:
                wrec = wj_records[0]
                check(wrec["to"] == expected_wj_to,
                      f"free_text_end_still_routes (whole_jobs): routed to {wrec['to']!r}, expected {expected_wj_to!r}")
                check(JR.EVIDENCE_PREFIX in (wrec.get("evidence") or ""),
                      f"free_text_end_still_routes (whole_jobs): evidence missing {JR.EVIDENCE_PREFIX!r}")
                fields = JR.parse_evidence(wrec.get("evidence") or "")
                check(isinstance(fields, dict) and set(fields.keys()) == set(JR.KEYS),
                      f"free_text_end_still_routes (whole_jobs): missing fields in evidence: {fields!r}")
                check(fields and all(v == JR.COULD_NOT_LOOK for v in fields.values()),
                      f"free_text_end_still_routes (whole_jobs): plain prose fields must read COULD NOT LOOK: {fields!r}")

            # 2) Detached helper end step on plain prose
            raw = DH.end_raw(
                {"unit": "rm-detached-bench-prose-1", "item": ITEM},
                "success (exited 0)",
                {"state": "open", "notes": [], "rest": {}},
                [], False, False, None, "none",
                "I fixed it in prose.", NOW,
            )
            expected_dh_to, _, _ = HR.route(raw, table)
            end_rec, step = DH.write_end_record(raw, HR.parse_iso(LM.stamp(NOW)), result_path=str(prose_file))
            check(end_rec is not None, f"free_text_end_still_routes (detached): record not written: {step}")
            if end_rec is not None:
                check(end_rec["to"] == expected_dh_to,
                      f"free_text_end_still_routes (detached): routed to {end_rec['to']!r}, expected {expected_dh_to!r}")
                check(JR.EVIDENCE_PREFIX in (end_rec.get("evidence") or ""),
                      f"free_text_end_still_routes (detached): evidence missing {JR.EVIDENCE_PREFIX!r}")
                fields = JR.parse_evidence(end_rec.get("evidence") or "")
                check(isinstance(fields, dict) and set(fields.keys()) == set(JR.KEYS),
                      f"free_text_end_still_routes (detached): missing fields in evidence: {fields!r}")
                check(fields and all(v == JR.COULD_NOT_LOOK for v in fields.values()),
                      f"free_text_end_still_routes (detached): plain prose fields must read COULD NOT LOOK: {fields!r}")

            # 3) Prompts/footers tell runs to use result_template.md and run job_result.py check
            prompt = WJ.job_prompt({"item": ITEM, "title": "T", "effect": "cmd:true", "brief": "B", "provider": "gemini"})
            for name, instructions, result_path in (
                ("whole_jobs.job_prompt", prompt, "{job}/RESULT.md"),
                ("detached_helper.FOOTER", DH.FOOTER, "Transient/RESULT.md"),
                ("detached_helper.DIRECT_FOOTER", DH.DIRECT_FOOTER, "Transient/RESULT.md"),
            ):
                words = " ".join(instructions.split())
                check("Write your final result in the form of `design/specs/2026-12-07-one-decider/"
                      f"result_template.md` as `{result_path}`" in words,
                      f"{name} must tell the job to write {result_path} using the result template")
                check("Before you end, check it with "
                      f"`python3 src/RimMandrake/rimflow/job_result.py check {result_path}`" in words,
                      f"{name} must tell the job to check {result_path} before ending")


def coined_status_value_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_coined_") as tmp:
        lines = [
            "FRESH READ: looked fine" if ln.startswith("FRESH READ:") else ln
            for ln in COMPLETE_LINES
        ]
        path = write_lines(tmp, "RESULT.md", lines)
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(res.returncode == 1, f"coined_status_value_is_named: expected exit 1, got {res.returncode}: {out}")
        check("FRESH READ" in out and "SEALED" in out and "NOT RUN:" in out,
              f"coined_status_value_is_named: output must name FRESH READ and two allowed starts: {out!r}")


def pronoun_without_subject_is_named():
    with tempfile.TemporaryDirectory(prefix="accept_job_result_pronoun_") as tmp:
        lines = [
            "IF IT BREAKS: it fails there | LOOK AT: src/RimMandrake/rimflow/job_result.py"
            if ln.startswith("IF IT BREAKS: job_result") else ln
            for ln in COMPLETE_LINES
        ]
        path = write_lines(tmp, "RESULT.md", lines)
        res = run_cli("check", str(path))
        out = (res.stdout or "") + (res.stderr or "")
        check(res.returncode == 1, f"pronoun_without_subject_is_named: expected exit 1, got {res.returncode}: {out}")
        check("pronoun" in out.lower() and "repair" in out.lower(),
              f"pronoun_without_subject_is_named: output must report guiding_prose pronoun fault and repair: {out!r}")


def not_read_keeps_its_cause():
    import job_result as JR

    with tempfile.TemporaryDirectory(prefix="accept_job_result_notread_") as tmp:
        lines = [
            "LANDED: NOT READ: the clone is behind origin" if ln.startswith("LANDED:") else ln
            for ln in COMPLETE_LINES
        ]
        path = write_lines(tmp, "RESULT.md", lines)
        chk = run_cli("check", str(path))
        check(chk.returncode == 0, f"not_read_keeps_its_cause: NOT READ with plain cause must pass check: {chk.stdout}{chk.stderr}")
        read_res = run_cli("read", "--classify", str(path))
        check(read_res.returncode == 0, f"not_read_keeps_its_cause: read --classify exited {read_res.returncode}: {read_res.stderr}")
        data = json.loads(read_res.stdout) if read_res.returncode == 0 else {}
        landed = data.get("LANDED") or {}
        check(landed.get("class") == "not-read" and landed.get("cause") == "the clone is behind origin",
              f"not_read_keeps_its_cause: expected not-read + cause, got {landed!r}")
        legacy = JR.classify_reading("COULD NOT LOOK")
        check(legacy.get("class") == "not-read", f"not_read_keeps_its_cause: COULD NOT LOOK must share not-read class: {legacy!r}")


def main():
    for fn in (
        complete_result_passes,
        missing_untested_line_is_named,
        green_without_red_is_named,
        free_text_end_still_routes,
        status_outside_the_three_is_named,
        coined_status_value_is_named,
        pronoun_without_subject_is_named,
        not_read_keeps_its_cause,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            FAILS.append(f"{fn.__name__} raised {type(exc).__name__}: {exc}")
            print(f"FAIL: {fn.__name__} raised {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if FAILS else 'ALL PASS'} (selftest_accept_job_result.py): {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
