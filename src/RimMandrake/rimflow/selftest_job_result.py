#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-07-one-decider/job_result_boundary.md.

Runs against temporary files/ledgers/journals only. Never touches live state.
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

TOOL = os.path.join(HERE, "job_result.py")
ITEM = "RIMMANDRAKE_UNIT_JOB_RESULT_FIXTURE"
NOW = 1796696893

BASE_LINES = [
    f"RESULT: {ITEM}",
    "STATUS: DONE",
    "SUMMARY: Jobs check their result template and end steps read fields without refusing.",
    "LANDED: 1234567abcdef",
    "ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_accept_job_result.py | RED at before the change | GREEN at 1234567",
    "UNIT: src/RimMandrake/rimflow/selftest_job_result.py::t_check_names_every_missing_key | names every missing key | RED FIRST: yes",
    "STAYS GREEN: src/RimMandrake/rimflow/selftest_job_result.py::t_check_accepts_none_as_a_value | none values stay green",
    "PROMISE PAGE: design/specs/2026-12-07-one-decider/job_result_boundary.md | 6",
    "CHANGED: src/RimMandrake/rimflow/job_result.py | Added check and read acts",
    "SWITCH: none",
    "LIVE: none",
    "NOT SEEN LIVE: live detached run | READ IT WITH: python3 src/RimMandrake/rimflow/selftest_detached_end_record.py",
    "UNTESTED: none",
    "DIFFERENT FROM THE TICKET: none",
    "FRESH READ: NOT RUN: unit fixture",
    "IF IT BREAKS: check fails on valid none | LOOK AT: src/RimMandrake/rimflow/job_result.py",
    "NEXT: none",
]

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)
        print("FAIL:", msg)


def t_check_names_every_missing_key():
    import job_result as JR

    dropped = {"LANDED", "UNTESTED", "SWITCH", "NEXT", "IF IT BREAKS"}
    text = "\n".join(ln for ln in BASE_LINES if ln.split(":", 1)[0] not in dropped) + "\n"
    errors = JR.check_text(text)
    joined = "\n".join(errors)
    check(len(errors) >= len(dropped), f"expected >= {len(dropped)} errors, got {errors!r}")
    for key in sorted(dropped):
        matching = [err for err in errors if key in err]
        check(bool(matching), f"missing key {key!r} not named in errors: {joined!r}")
        check(any(f"{key}:" in err and "add a line" in err.lower() for err in matching),
              f"missing key {key!r} error lacks repair: {matching!r}")
    # Correct case stays green
    complete_text = "\n".join(BASE_LINES) + "\n"
    check(JR.check_text(complete_text) == [], "complete fixture must stay green")

    # CLI `check` must report every missing key with its repair and exit 1 (not stop at the first)
    with tempfile.TemporaryDirectory(prefix="unit_job_result_cli_check_") as tmp:
        root = Path(tmp)
        missing_path = root / "missing.md"
        missing_path.write_text(text, encoding="utf-8")
        res = subprocess.run([sys.executable, TOOL, "check", str(missing_path)],
                             capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        check(res.returncode == 1, f"CLI check(missing) expected exit 1, got {res.returncode}: {res.stdout}{res.stderr}")
        out_lines = [ln for ln in res.stdout.splitlines() if ln.strip()]
        for key in sorted(dropped):
            check(any(key in ln and f"{key}:" in ln and "add a line" in ln.lower() for ln in out_lines),
                  f"CLI check(missing) omitted key {key!r} or repair: {res.stdout!r}")

        complete_path = root / "complete.md"
        clone, landed = _landed_fixture(str(root))      # the LANDED sha must be on a real origin/main
        complete_path.write_text(complete_text.replace("LANDED: 1234567abcdef", f"LANDED: {landed}"), encoding="utf-8")
        ok_res = subprocess.run([sys.executable, TOOL, "check", str(complete_path), "--repo", clone],
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
        check(ok_res.returncode == 0,
              f"CLI check(complete) expected exit 0, got {ok_res.returncode}: {ok_res.stdout}{ok_res.stderr}")


def t_done_acceptance_requires_green_sha():
    import job_result as JR

    for green in ("GREEN at unknown", "GREEN at 1234567 unknown"):
        lines = [line.replace("GREEN at 1234567", green) for line in BASE_LINES]
        errors = JR.check_text("\n".join(lines))
        check(any(error.startswith("MALFORMED ACCEPTANCE") for error in errors),
              f"DONE must reject {green!r}, got {errors!r}")

    for status in ("LEFT OPEN", "BLOCKED"):
        lines = [line.replace("STATUS: DONE", f"STATUS: {status}")
                 .replace(" | GREEN at 1234567", "")
                 .replace("NEXT: none", "NEXT: Re-run acceptance")
                 for line in BASE_LINES]
        errors = JR.check_text("\n".join(lines))
        check(errors == [], f"{status} may omit GREEN, got {errors!r}")


def t_check_accepts_none_as_a_value():
    import job_result as JR

    none_keys = {
        "LANDED", "UNIT", "STAYS GREEN", "PROMISE PAGE", "CHANGED",
        "SWITCH", "LIVE", "NOT SEEN LIVE", "UNTESTED",
        "DIFFERENT FROM THE TICKET", "IF IT BREAKS", "NEXT",
    }
    lines = []
    for ln in BASE_LINES:
        key = ln.split(":", 1)[0]
        lines.append(f"{key}: none" if key in none_keys else ln)
    errors = JR.check_text("\n".join(lines) + "\n")
    check(errors == [], f"expected none values to pass check, got errors: {errors!r}")


def t_read_never_raises_on_bad_input():
    import job_result as JR

    with tempfile.TemporaryDirectory(prefix="unit_job_result_bad_") as tmp:
        root = Path(tmp)
        missing = root / "does_not_exist.md"
        binary = root / "binary.bin"
        binary.write_bytes(b"\xff\xfe\x00\x01\x80not utf8 at all\nRESULT\x00broken")
        empty = root / "empty.md"
        empty.write_text("", encoding="utf-8")
        bad_json = root / "bad.json"
        bad_json.write_text("{not valid json", encoding="utf-8")

        for bad_path in (None, "", 123, str(missing), str(root), str(binary), str(empty), str(bad_json)):
            got = JR.read_file(bad_path)
            check(isinstance(got, dict) and set(got.keys()) == set(JR.KEYS),
                  f"read_file({bad_path!r}) did not return full dict: {got!r}")

        for bad_text in (None, 42, b"\xff\x00", "", "just plain prose\nno keys here", "{bad json"):
            got = JR.read_text(bad_text)
            check(isinstance(got, dict) and set(got.keys()) == set(JR.KEYS),
                  f"read_text({bad_text!r}) did not return full dict: {got!r}")

        # CLI read must exit 0 with valid JSON even on missing/binary files
        for p in (str(missing), str(binary)):
            res = subprocess.run([sys.executable, TOOL, "read", p], capture_output=True, text=True,
                                 stdin=subprocess.DEVNULL, timeout=30)
            check(res.returncode == 0, f"CLI read({p}) exited {res.returncode}: {res.stderr}")
            parsed = json.loads(res.stdout) if res.returncode == 0 else None
            check(isinstance(parsed, dict) and set(parsed.keys()) == set(JR.KEYS),
                  f"CLI read({p}) bad JSON: {res.stdout!r}")


def t_read_marks_absent_field_could_not_look():
    import job_result as JR

    partial = f"RESULT: {ITEM}\nSTATUS: DONE\nUNTESTED:\n"
    got = JR.read_text(partial)
    check(got["RESULT"] == ITEM, f"present RESULT mismatch: {got['RESULT']!r}")
    check(got["STATUS"] == "DONE", f"present STATUS mismatch: {got['STATUS']!r}")
    for key in JR.KEYS:
        if key in ("RESULT", "STATUS"):
            continue
        check(got[key] == JR.COULD_NOT_LOOK,
              f"absent/empty key {key!r} must be {JR.COULD_NOT_LOOK!r}, got {got[key]!r}")


def t_end_step_never_refuses_on_template():
    import detached_helper as DH
    import handoff_record as HR
    import job_result as JR
    import model as LM
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory(prefix="unit_job_result_end_") as tmp:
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
            "title": "Unit fixture", "kind": "task", "for": "BENCH",
        }) + "\n", encoding="utf-8")

        malformed = root / "RESULT.md"
        malformed.write_text("STATUS: BOGUS\nACCEPTANCE: green only\n", encoding="utf-8")
        good = root / "GOOD_RESULT.md"
        good.write_text("\n".join(BASE_LINES) + "\n", encoding="utf-8")

        with patch.multiple(LM, EVENTS=str(ledger), ITEMS=str(root / "items"), CLOSED=str(root / "items/closed")), \
                patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                patch.object(WJ, "request", side_effect=AssertionError("local template fixture used SSH")), \
                patch.dict(os.environ, RIMFLOW_LEDGER=str(ledger), RIMFLOW_ITEMS=str(root / "items"),
                           RM_HANDOFF_JOURNAL=str(journal), RM_HANDOFF_WRITERS=str(writers),
                           RM_CONDUCTOR_LOG=str(log), RM_DISPATCHER_STATE=str(root), RM_UNDER_SELFTEST="1"):
            # whole_jobs.record_end on malformed template
            ended = WJ.record_end(
                ITEM,
                {"unit": "rm-codex-job-badtpl", "host": WJ.ARCH, "request": {"provider": "codex"}},
                {"outcome": "done", "state": "whole_returned", "result_path": str(malformed)},
                {}, NOW, path=log,
            )
            form = ended["handoff"].get("result_form", "")
            check(form.startswith("RESULT FORM: ") and "fault" in form and "MALFORMED STATUS" in form,
                  f"whole_jobs.record_end missed the malformed status: {form!r}")
            recs = [r for r in HR.state(HR.read_events(journal)).values()
                    if r.get("about") == "run:rm-codex-job-badtpl"]
            check(len(recs) == 1, f"whole_jobs.record_end refused malformed template: {recs}")
            if recs:
                parsed = JR.parse_evidence(recs[0].get("evidence") or "")
                check(parsed.get("STATUS") == "BOGUS" and parsed.get("UNTESTED") == JR.COULD_NOT_LOOK,
                      f"whole_jobs.record_end evidence mismatch: {parsed!r}")

            # whole_jobs.record_end on complete template
            good_end = WJ.record_end(
                ITEM,
                {"unit": "rm-codex-job-goodtpl", "host": WJ.ARCH, "request": {"provider": "codex"}},
                {"outcome": "done", "state": "whole_returned", "result_path": str(good)},
                {}, NOW, path=log,
            )
            good_form = good_end["handoff"].get("result_form", "")
            check(good_form.startswith("RESULT FORM: OK ("), f"complete whole-job result: {good_form!r}")
            good_recs = [r for r in HR.state(HR.read_events(journal)).values()
                         if r.get("about") == "run:rm-codex-job-goodtpl"]
            check(len(good_recs) == 1, f"whole_jobs.record_end missing good record: {good_recs}")
            if good_recs:
                parsed = JR.parse_evidence(good_recs[0].get("evidence") or "")
                check(parsed.get("RESULT") == ITEM and parsed.get("LANDED") == "1234567abcdef",
                      f"whole_jobs.record_end good evidence mismatch: {parsed!r}")

            # detached_helper.write_end_record on malformed template
            raw = DH.end_raw(
                {"unit": "rm-detached-bench-badtpl-1", "item": ITEM},
                "success (exited 0)",
                {"state": "open", "notes": [], "rest": {}},
                [], False, False, None, "none", "malformed prose", NOW,
            )
            drec, step = DH.write_end_record(raw, HR.parse_iso(LM.stamp(NOW)), result_path=str(malformed))
            check(drec is not None, f"detached_helper.write_end_record refused malformed template: {step}")
            if drec is not None:
                parsed = JR.parse_evidence(drec.get("evidence") or "")
                check(parsed.get("STATUS") == "BOGUS" and parsed.get("RESULT") == JR.COULD_NOT_LOOK,
                      f"detached_helper.write_end_record evidence mismatch: {parsed!r}")

            # Ensure ended dict also kept its handoff evidence
            check("result_fields:" in (ended.get("handoff") or {}).get("evidence", ""),
                  f"ended['handoff']['evidence'] missing result_fields: {ended!r}")


def t_repeated_key_reads_as_a_list():
    import job_result as JR

    text = "\n".join([
        f"RESULT: {ITEM}",
        "STATUS: DONE",
        "UNIT: a.py::t_one | first promise | RED FIRST: yes",
        "UNIT: a.py::t_two | second promise | RED FIRST: yes",
        "CHANGED: src/a.py | first change",
        "CHANGED: src/b.py | second change",
        "CHANGED: src/c.py | third change",
        "IF IT BREAKS: symptom one | LOOK AT: file_a.py",
        "IF IT BREAKS: symptom two | LOOK AT: file_b.py",
        "NEXT: step one",
        "NEXT: step two",
    ]) + "\n"
    got = JR.read_text(text)
    check(got["RESULT"] == ITEM and isinstance(got["RESULT"], str),
          f"single key must read as str: {got['RESULT']!r}")
    check(got["UNIT"] == [
        "a.py::t_one | first promise | RED FIRST: yes",
        "a.py::t_two | second promise | RED FIRST: yes",
    ], f"repeated UNIT mismatch: {got['UNIT']!r}")
    check(got["CHANGED"] == [
        "src/a.py | first change",
        "src/b.py | second change",
        "src/c.py | third change",
    ], f"repeated CHANGED mismatch: {got['CHANGED']!r}")
    check(got["IF IT BREAKS"] == [
        "symptom one | LOOK AT: file_a.py",
        "symptom two | LOOK AT: file_b.py",
    ], f"repeated IF IT BREAKS mismatch: {got['IF IT BREAKS']!r}")
    check(got["NEXT"] == ["step one", "step two"], f"repeated NEXT mismatch: {got['NEXT']!r}")

    with tempfile.TemporaryDirectory(prefix="unit_job_result_repeated_") as tmp:
        path = Path(tmp) / "RESULT.md"
        path.write_text(text, encoding="utf-8")
        res = subprocess.run([sys.executable, TOOL, "read", str(path)], capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=30)
        check(res.returncode == 0, f"CLI read repeated keys exited {res.returncode}: {res.stderr}")
        check(json.loads(res.stdout) == got, f"CLI read changed repeated fields: {res.stdout!r}")


def t_check_rejects_coined_fixed_list_values():
    import job_result as JR

    for bad_line, key, expect in (
        ("STATUS: PARTIAL", "STATUS", ("DONE", "LEFT OPEN", "BLOCKED")),
        ("FRESH READ: looked fine", "FRESH READ", ("SEALED", "NOT RUN:")),
        ("UNIT: a.py::t_x | checks thing | RED FIRST: sorta", "UNIT", ("RED FIRST", "yes", "no,")),
    ):
        lines = [bad_line if ln.startswith(key + ":") else ln for ln in BASE_LINES]
        errors = "\n".join(JR.check_text("\n".join(lines)))
        check(key in errors and all(tok in errors for tok in expect),
              f"coined {bad_line!r} must fail naming {expect}: {errors!r}")


def t_check_runs_guiding_prose_on_free_text():
    import job_result as JR

    lines = [
        "IF IT BREAKS: it fails there | LOOK AT: src/RimMandrake/rimflow/job_result.py"
        if ln.startswith("IF IT BREAKS:") else ln
        for ln in BASE_LINES
    ]
    errors = "\n".join(JR.check_text("\n".join(lines)))
    check("pronoun" in errors.lower() and "repair" in errors.lower(),
          f"pronoun in IF IT BREAKS must fail via guiding_prose: {errors!r}")
    check(JR.check_text("\n".join(BASE_LINES)) == [], "clean BASE_LINES must stay green")


def t_read_classifies_not_read_and_could_not_look_equally():
    import job_result as JR

    got = JR.read_text("LANDED: NOT READ: the clone is behind origin\nLIVE: COULD NOT LOOK: no game running\n")
    c_landed = JR.classify_reading(got["LANDED"])
    c_live = JR.classify_reading(got["LIVE"])
    c_absent = JR.classify_reading(got["UNTESTED"])
    check(c_landed["class"] == "not-read" and c_landed["cause"] == "the clone is behind origin",
          f"NOT READ classify mismatch: {c_landed!r}")
    check(c_live["class"] == "not-read" and c_live["cause"] == "no game running",
          f"COULD NOT LOOK with cause classify mismatch: {c_live!r}")
    check(c_absent["class"] == "not-read" and c_absent["cause"] == "",
          f"absent COULD NOT LOOK classify mismatch: {c_absent!r}")


def t_missing_or_empty_repair_omits_none_when_forbidden():
    import job_result as JR

    # STATUS: DONE forbids ACCEPTANCE: none -> missing/empty repair must not suggest `ACCEPTANCE: none`
    missing_acc = "\n".join(ln for ln in BASE_LINES if not ln.startswith("ACCEPTANCE:"))
    errs = [e for e in JR.check_text(missing_acc) if "ACCEPTANCE" in e]
    check(errs and all("none" not in e.lower() for e in errs),
          f"DONE missing ACCEPTANCE repair must omit none: {errs!r}")
    empty_acc = "\n".join("ACCEPTANCE:" if ln.startswith("ACCEPTANCE:") else ln for ln in BASE_LINES)
    errs_e = [e for e in JR.check_text(empty_acc) if "ACCEPTANCE" in e]
    check(errs_e and all("none" not in e.lower() for e in errs_e),
          f"DONE empty ACCEPTANCE repair must omit none: {errs_e!r}")

    # STATUS: LEFT OPEN / BLOCKED forbids NEXT: none -> missing/empty repair must not suggest `NEXT: none`
    for st in ("LEFT OPEN", "BLOCKED"):
        missing_next = "\n".join(
            f"STATUS: {st}" if ln.startswith("STATUS:") else ln
            for ln in BASE_LINES if not ln.startswith("NEXT:")
        )
        en = [e for e in JR.check_text(missing_next) if "NEXT" in e]
        check(en and all("none" not in e.lower() for e in en),
              f"{st} missing NEXT repair must omit none: {en!r}")
        empty_next = "\n".join(
            f"STATUS: {st}" if ln.startswith("STATUS:") else ("NEXT:" if ln.startswith("NEXT:") else ln)
            for ln in BASE_LINES
        )
        ene = [e for e in JR.check_text(empty_next) if "NEXT" in e]
        check(ene and all("none" not in e.lower() for e in ene),
              f"{st} empty NEXT repair must omit none: {ene!r}")


def t_green_reading_may_carry_a_parenthetical_note():
    """Real record 51f76076 wrote `GREEN at <40-hex sha> (1.103 s; ...)` and the check refused a green reading with a sha."""
    import job_result as JR

    sha = "ff2253a7900d970967620aaf04a017fb00d11fe1"
    lines = [line.replace("GREEN at 1234567", f"GREEN at {sha} (1.103 s under the 15 s budget; 1.4 s in run_selftests.py)")
             for line in BASE_LINES]
    errors = JR.check_text("\n".join(lines))
    check(not any(e.startswith("MALFORMED ACCEPTANCE") for e in errors),
          f"a sha followed by a parenthetical note is a green reading, got {errors!r}")


def t_quoted_could_not_look_in_free_text_is_not_a_failed_reading():
    """Real records 7c57c9dc, 1928df96 and f72e86c7 quote a tool's output or a test name that contains COULD NOT LOOK
    in the middle of a sentence; only a field value that starts with it is a failed reading written the old way."""
    import job_result as JR

    quoted = {
        "UNIT": "src/RimMandrake/rimflow/selftest_job_result.py::t_read_marks_absent_field_could_not_look | "
                "an absent field reads COULD NOT LOOK in the output of read | RED FIRST: yes",
        "LIVE": "./acct status | DEMAND expiring: agy COULD NOT LOOK; codex 0 pts | 2026-12-07 18:49 PST",
        "IF IT BREAKS": "./acct status shows COULD NOT LOOK for DEMAND | LOOK AT: src/RimMandrake/Utils/account_plan.py",
        "DIFFERENT FROM THE TICKET": "account_plan.py rejects gemini as an account name and prints COULD NOT LOOK; the job used agy",
    }
    lines = [f"{ln.split(':', 1)[0]}: {quoted[ln.split(':', 1)[0]]}" if ln.split(":", 1)[0] in quoted else ln
             for ln in BASE_LINES]
    errors = JR.check_text("\n".join(lines))
    check(errors == [],
          f"a quoted COULD NOT LOOK inside a sentence must not read as a failed reading, got {errors!r}")
    for lead in ("LANDED: COULD NOT LOOK", "LANDED: COULD NOT LOOK: the clone is behind origin"):
        lines = [lead if ln.startswith("LANDED:") else ln for ln in BASE_LINES]
        errors = JR.check_text("\n".join(lines))
        check(any("COULD NOT LOOK" in e for e in errors),
              f"a field value that starts with COULD NOT LOOK must stay refused: {lead!r} gave {errors!r}")


# ---- LANDED against origin/main (landed_sha_* promises) -------------------------------------------------------------

def _git(cwd, *args, msg_env=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    r = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def _commit(clone, name, text, message):
    Path(clone, name).write_text(text, encoding="utf-8")
    _git(clone, "add", name)
    _git(clone, "commit", "-q", "-m", message)
    return _git(clone, "rev-parse", "HEAD")


def _landed_fixture(tmp):
    """-> clone with origin (a local bare repo) holding base and change S; S's sha."""
    origin, clone = os.path.join(tmp, "origin.git"), os.path.join(tmp, "clone")
    _git(tmp, "init", "-q", "--bare", "-b", "main", origin)
    _git(tmp, "clone", "-q", origin, clone)
    _git(clone, "checkout", "-q", "-B", "main")
    _commit(clone, "a.txt", "base\n", "base")
    sha = _commit(clone, "b.txt", "change\n", "the change")
    _git(clone, "push", "-q", "origin", "main")
    return clone, sha


def _eject(clone, sha, *, trailer_only=False):
    """A tip-check eject of `sha` as tip_eject.message writes it, pushed to origin."""
    _git(clone, "revert", "--no-edit", "--no-commit", sha)
    message = f"Tip check ejects {sha[:12]}: selftest_x.py red: FAIL\n\n"
    if not trailer_only:
        message += f"This reverts commit {sha} (the change).\n\n"
    _git(clone, "commit", "-q", "-m", message + f"Tip-check-ejects: {sha}\n")
    rev = _git(clone, "rev-parse", "HEAD")
    _git(clone, "push", "-q", "origin", "main")
    return rev


def _check_landed_cli(clone, sha):
    with tempfile.TemporaryDirectory(prefix="jr_landed_res_") as tmp:
        path = Path(tmp) / "RESULT.md"
        path.write_text("\n".join(f"LANDED: {sha}" if ln.startswith("LANDED:") else ln for ln in BASE_LINES) + "\n",
                        encoding="utf-8")
        r = subprocess.run([sys.executable, TOOL, "check", str(path), "--repo", clone], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def t_landed_sha_absent_from_origin_main_fails():
    with tempfile.TemporaryDirectory(prefix="jr_landed_absent_") as tmp:
        clone, sha = _landed_fixture(tmp)
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 0 and "OK" in out, f"a sha on origin/main must pass: rc={rc} {out!r}")
        local = _commit(clone, "c.txt", "unpublished\n", "never pushed")
        rc, out = _check_landed_cli(clone, local)
        check(rc == 1 and "NOT LANDED" in out and local[:10] in out and "./publish" in out,
              f"a sha that origin/main lacks must fail naming the sha and ./publish: rc={rc} {out!r}")
        rc, out = _check_landed_cli(clone, "deadbeefdeadbeef")
        check(rc == 1 and "NOT LANDED" in out and "deadbeefdeadbeef" in out,
              f"a sha that no commit has must fail: rc={rc} {out!r}")


def t_landed_sha_ejected_on_origin_main_fails():
    with tempfile.TemporaryDirectory(prefix="jr_landed_eject_") as tmp:
        clone, sha = _landed_fixture(tmp)
        rev = _eject(clone, sha)
        rc, out = _check_landed_cli(clone, sha[:10])
        check(rc == 1 and "NOT LANDED" in out and sha[:10] in out and rev[:10] in out
              and f"./publish --restore-ejected {rev}" in out,
              f"an ejected sha must fail naming the sha, the revert and --restore-ejected: rc={rc} {out!r}")
        _git(clone, "commit", "-q", "--allow-empty", "-m", "a later unrelated commit")
        _git(clone, "push", "-q", "origin", "main")
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 1 and rev[:10] in out, f"an unrelated later commit must not restore an eject: rc={rc} {out!r}")
    with tempfile.TemporaryDirectory(prefix="jr_landed_trailer_") as tmp:
        clone, sha = _landed_fixture(tmp)
        rev = _eject(clone, sha, trailer_only=True)
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 1 and "NOT LANDED" in out and sha[:10] in out
              and f"./publish --restore-ejected {rev}" in out,
              f"the eject trailer alone must identify the ejection and repair: rc={rc} {out!r}")
    with tempfile.TemporaryDirectory(prefix="jr_landed_revert_") as tmp:
        clone, sha = _landed_fixture(tmp)
        _git(clone, "revert", "--no-edit", sha)
        _git(clone, "push", "-q", "origin", "main")
        rev = _git(clone, "rev-parse", "HEAD")
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 1 and rev[:10] in out and "revert the revert" in out,
              f"a plain git revert must fail naming the revert: rc={rc} {out!r}")


def t_restored_eject_reads_landed():
    with tempfile.TemporaryDirectory(prefix="jr_landed_restore_") as tmp:
        clone, sha = _landed_fixture(tmp)
        rev = _eject(clone, sha)
        _git(clone, "revert", "--no-edit", rev)
        _git(clone, "push", "-q", "origin", "main")
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 0, f"a reverted eject must read landed: rc={rc} {out!r}")
        rev2 = _git(clone, "rev-parse", "HEAD")
        _git(clone, "revert", "--no-edit", rev2)            # the change is taken back a second time
        _git(clone, "push", "-q", "origin", "main")
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 1 and "NOT LANDED" in out, f"a revert of the restore must fail again (chain read to its end): rc={rc} {out!r}")
    with tempfile.TemporaryDirectory(prefix="jr_landed_marker_") as tmp:
        clone, sha = _landed_fixture(tmp)
        rev = _eject(clone, sha)
        _commit(clone, "b.txt", "change, repaired\n",
                f"Restore owned automatic ejection for repair\n\nPublish-restores-ejection: {rev}\n")
        _git(clone, "push", "-q", "origin", "main")
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 0, f"a --restore-ejected marker must read landed: rc={rc} {out!r}")


def t_failed_fetch_reads_could_not_look():
    with tempfile.TemporaryDirectory(prefix="jr_landed_fetch_") as tmp:
        clone, sha = _landed_fixture(tmp)
        _git(clone, "remote", "set-url", "origin", os.path.join(tmp, "no-such-origin.git"))
        rc, out = _check_landed_cli(clone, sha)
        check(rc == 3 and "NOT READ LANDED" in out and "OK" not in out,
              f"a failed fetch must read NOT READ (exit 3), never OK: rc={rc} {out!r}")
        rc, out = _check_landed_cli(tmp, sha)                # not a git clone at all
        check(rc == 3 and "NOT READ LANDED" in out, f"a folder that is no clone must read NOT READ: rc={rc} {out!r}")
    with tempfile.TemporaryDirectory(prefix="jr_landed_none_") as tmp:
        rc, out = _check_landed_cli(tmp, "none")
        check(rc == 0, f"`LANDED: none` reads no origin and stays green: rc={rc} {out!r}")


def t_end_step_checks_the_result_form():
    """end_step_checks_the_result_form: the launcher's end step runs the same check_text the job is told to run, and
    says the reading in one line that refuses nothing (a planted fault reads red, a complete result reads OK)."""
    import job_result as JR
    good_text = "\n".join(BASE_LINES) + "\n"
    with patch.object(JR, "_fetch") as fetch:
        ok = JR.end_reading(result_text=good_text)
        fetch.assert_not_called()
    check(ok.startswith("RESULT FORM: OK ("), f"a complete result reads OK at the end step ({ok})")
    bad = JR.end_reading(result_text=good_text.replace("STATUS: DONE", "STATUS: FINISHED"))
    check(bad.startswith("RESULT FORM: 1 fault (") and "MALFORMED STATUS" in bad and "job_result.py check" in bad,
          f"a planted coined STATUS reads one fault with its repair command ({bad})")
    with tempfile.TemporaryDirectory(prefix="unit_job_result_endform_") as tmp:
        f = Path(tmp) / "RESULT.md"
        f.write_text(good_text.replace("NEXT: none\n", ""), encoding="utf-8")
        got = JR.end_reading(result_path=str(f), result_text=good_text)
        check("MISSING NEXT" in got and str(f) in got,
              f"the result file is read before the last message, and its path is named ({got})")
    none = JR.end_reading(result_text="I fixed it.")
    check(none.startswith("RESULT FORM: NOT READ: "), f"no template line anywhere reads NOT READ, never OK ({none})")
    with patch.object(JR, "check_text", side_effect=RuntimeError("boom")):
        broke = JR.end_reading(result_text=good_text)
    check(broke.startswith("RESULT FORM: NOT READ: the check broke"), f"a broken check reads NOT READ, never raises ({broke})")


def t_a_faulty_result_form_resumes_the_run_once_for_form_only():
    """a_faulty_result_form_resumes_the_run_once_for_form_only: the form repair's own selftest runs the real finish and
    the real step on fake ends (its fixtures set a temp state dir and log at import, so it runs in its own process)."""
    test = Path(__file__).with_name("selftest_result_form_repair.py")
    # budget: danger=a hung finish fixture holds this selftest; longest=4.65s (one run, 2026-12-15)
    r = subprocess.run([sys.executable, str(test)], capture_output=True, text=True, timeout=120,
                       stdin=subprocess.DEVNULL)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
    check(r.returncode == 0 and last.startswith("ALL PASS"), f"the form repair selftest passes ({last})")


def main():
    for fn in (
        t_check_names_every_missing_key,
        t_done_acceptance_requires_green_sha,
        t_check_accepts_none_as_a_value,
        t_read_never_raises_on_bad_input,
        t_read_marks_absent_field_could_not_look,
        t_end_step_never_refuses_on_template,
        t_end_step_checks_the_result_form,
        t_a_faulty_result_form_resumes_the_run_once_for_form_only,
        t_repeated_key_reads_as_a_list,
        t_check_rejects_coined_fixed_list_values,
        t_check_runs_guiding_prose_on_free_text,
        t_read_classifies_not_read_and_could_not_look_equally,
        t_missing_or_empty_repair_omits_none_when_forbidden,
        t_green_reading_may_carry_a_parenthetical_note,
        t_quoted_could_not_look_in_free_text_is_not_a_failed_reading,
        t_landed_sha_absent_from_origin_main_fails,
        t_landed_sha_ejected_on_origin_main_fails,
        t_restored_eject_reads_landed,
        t_failed_fetch_reads_could_not_look,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            FAILS.append(f"{fn.__name__} raised {type(exc).__name__}: {exc}")
            print(f"FAIL: {fn.__name__} raised {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if FAILS else 'ALL PASS'} (selftest_job_result.py): {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
