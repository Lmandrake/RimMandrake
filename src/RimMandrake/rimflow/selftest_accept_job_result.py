#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END.

Runs the real job_result.py CLI and detached_helper.write_end_record against temporary fixtures (temp ledger,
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


def detached_end_fixture(root, **overrides):
    import handoff_record as HR

    journal = root / "handoffs.jsonl"
    writers = root / HR.WRITERS_FILE
    writers.write_text(json.dumps({
        "writers": {"detached_helper": {"state": "live", "since": "2026-12-01T00:00:00Z",
                                        "why": "test", "by": "selftest"}},
        "last": {},
    }), encoding="utf-8")
    raw = dict(writer="detached_helper", ticket="none", about="run:rm-detached-bench-fixture",
               kind="run ended: success", outcome="done", reason="-", at="2026-12-07T18:30:00Z",
               next_act="Read the run result.", evidence="run:rm-detached-bench-fixture",
               text="The fixture run ended.")
    raw.update(overrides)
    return raw, journal, writers


def prose_result_still_writes_detached_end():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR

    with tempfile.TemporaryDirectory(prefix="accept_job_result_end_") as tmp:
        raw, journal, writers = detached_end_fixture(Path(tmp))
        with patch.dict(os.environ, RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers)):
            record, step = DH.write_end_record(raw, NOW, result_text="The run left a prose report.")
        events = HR.read_events(str(journal))
        check(record is not None and len(events) == 1, f"prose result must write one detached end record: {step}")
        evidence = events[0].get("evidence", "") if events else ""
        fields = evidence.partition(JR.EVIDENCE_PREFIX)[2]
        check(bool(fields) and json.loads(fields)["STATUS"] == "COULD NOT LOOK",
              f"prose result must retain the unread status in evidence: {evidence!r}")


def main():
    for fn in (
        complete_result_passes,
        missing_untested_line_is_named,
        green_without_red_is_named,
        status_outside_the_three_is_named,
        coined_status_value_is_named,
        pronoun_without_subject_is_named,
        not_read_keeps_its_cause,
        prose_result_still_writes_detached_end,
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
