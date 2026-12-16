#!/usr/bin/env python3
"""Selftest of the Gates parts that landed after the first cut (design/specs/2026-12-01-slender-pipeline/gates/boundary.md;
item RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS):

- a run that ends success and closed its own ticket writes no Conductor log line, posts no wake and is not relayed from
  another host; a failure, LEFT OPEN, an item that another run closed, and an unreadable report still report;
- a launched run's claim prints no renew instruction (it never renews; the lanes hold its item while it runs);
- the blind judge brief asks for the attempt and its result, never "three theories".

Offline simulation: yes. finish() runs on records, result files and a fake ledger reader in a temporary state folder;
the claim's lease lines are printed from cli._print_lease; nothing touches the live ledger, log or a game.

    python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/rimflow/selftest_quiet_self_close.py
"""
import contextlib
import functools
import io
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_SAVED = {k: os.environ.get(k) for k in ("RM_DISPATCHER_STATE", "RM_CONDUCTOR_LOG", "RM_ROLE_UNIT")}
TMP = tempfile.mkdtemp(prefix="selftest_quiet_self_close_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
sys.path.insert(0, HERE)
from acceptance import steve_ends_in_conductor_log_accept as SteveAccept  # noqa: E402
import detached_helper as DH  # noqa: E402
import handoff_record as HR  # noqa: E402
import run_end_wake as RW  # noqa: E402
import run_host as RH  # noqa: E402

RESULTS = []
T0 = 1_800_000_000.0
STATE = os.environ["RM_DISPATCHER_STATE"]
CLONE = os.path.join(TMP, "clone")
os.makedirs(CLONE)
OK_ENV = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}
FAIL_ENV = {"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"}


def check(ok, what):
    RESULTS.append((bool(ok), what))


class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def runner(argv, **kw):
    return R(0, "PUBLISHED abcdef1234567" if argv[:1] == ["./publish"] else "")


def log_count():
    p = os.environ["RM_CONDUCTOR_LOG"]
    return open(p).read().count("DETACHED RUN ENDED") if os.path.exists(p) else 0


def arm():
    RW.doorbell._write_json_atomic(RW.armed_path(STATE), {"pid": 1, "window_pid": 4242, "session_id": "S"})
    d = os.path.join(RW.wake_dir(STATE), "pending")
    for n in (os.listdir(d) if os.path.isdir(d) else []):
        os.remove(os.path.join(d, n))


def pending():
    d = os.path.join(RW.wake_dir(STATE), "pending")
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def end(unit, item_state, closer, env=OK_ENV, text="Closed it; sha abc123.", result=True):
    """Finish one run of the Conductor's seat with a live window. -> (rc, text, wakes, log lines added, record)."""
    arm()
    out = os.path.join(TMP, unit + ".out.json")
    if result:
        with open(out, "w") as f:
            json.dump({"result": text, "usage": {"input_tokens": 10, "output_tokens": 5}}, f)
    DH.write_record({"unit": unit, "item": "SOME_ITEM", "seat": "BENCH", "model": "opus", "clone": CLONE, "out": out,
                     "err": out[:-len(".out.json")] + ".err", "at": T0, "status": "running"})
    before = log_count()
    live = functools.partial(RW.post, root=STATE, alive=lambda pid: pid == 4242)
    got = {"state": item_state, "notes": [], "rest": {"unit": closer}}
    # SOME_ITEM is in no ledger, so the real ledger_state answers None after a whole live replay; the seam answers it
    no_ledger = functools.partial(HR.shadow_write, state_of=lambda iid: None)
    with patch.object(HR, "shadow_write", no_ledger):
        rc, said = DH.finish(unit, now=T0 + 600, env=env, runner=runner, item_reader=lambda c, i: dict(got),
                             waker=live)
    return rc, said, pending(), log_count() - before, DH.read_record(unit)


def t_a_run_that_closed_its_own_ticket_reports_nothing():
    u = "rm-detached-bench-quiet-a-1800000001"
    rc, said, wakes, lines, rec = end(u, "done", u)
    check(rc == 0 and wakes == [] and lines == 0 and rec.get("quiet_end") and not rec.get("conductor_text"),
          "a-run-that-closed-its-own-ticket-reports-nothing: no wake, no log line, no relay text (%s)" % said[-200:])


def t_an_end_reads_no_live_ledger():
    # waste read 286 (2026-12-16): the failure case's end record asked handoff_record.ledger_state about the made-up
    # SOME_ITEM, which replayed the whole live ledger (119,311 events, 63 MB; 3.2 s of a 4.1 s profiled run)
    import model as LM
    calls = []
    real = LM.read

    def count(*a, **k):
        calls.append(1)
        return []
    LM.read = count
    try:
        end("rm-detached-bench-quiet-g-1800000007", "done", "rm-detached-bench-quiet-g-1800000007", env=FAIL_ENV)
    finally:
        LM.read = real
    check(not calls, "an-end-reads-no-live-ledger: a selftest run end replays the live ledger %d times" % len(calls))


def t_an_item_another_run_closed_still_reports():
    rc, said, wakes, lines, rec = end("rm-detached-bench-quiet-b-1800000002", "done", "rm-some-other-run")
    check(len(wakes) == 1 and lines == 1 and not rec.get("quiet_end"),
          "an-item-another-run-closed-still-reports: one wake and one log line (%d, %d)" % (len(wakes), lines))


def t_a_failure_still_reports():
    u = "rm-detached-bench-quiet-c-1800000003"
    rc, said, wakes, lines, rec = end(u, "done", u, env=FAIL_ENV)
    check(len(wakes) == 1 and lines == 1 and not rec.get("quiet_end"),
          "a-failure-still-reports: a failed run that closed its ticket still wakes and logs (%d, %d)" % (len(wakes), lines))


def t_left_open_or_owed_words_still_report():
    u = "rm-detached-bench-quiet-d-1800000004"
    rc, said, wakes, lines, rec = end(u, "done", u, text="Closed it. LEFT OPEN: the live pass, no game was free.")
    check(len(wakes) == 1 and lines == 1, "left-open-or-owed-words-still-report: its last message names LEFT OPEN:")


def t_an_open_item_still_reports():
    u = "rm-detached-bench-quiet-e-1800000005"
    rc, said, wakes, lines, rec = end(u, "doing", u)
    check(len(wakes) == 1 and lines == 1, "an-open-item-still-reports: the item is open, OWED reaches the Conductor")


def t_an_unreadable_report_still_reports():
    u = "rm-detached-bench-quiet-f-1800000006"
    rc, said, wakes, lines, rec = end(u, "done", u, result=False)
    check(lines == 1 and not rec.get("quiet_end"),
          "an-unreadable-report-still-reports: no readable last message is no proof of a clean self-close")


def t_a_quiet_end_on_another_host_is_not_relayed():
    check("if r.get('quiet_end'): continue" in RH._ENDS_PY,
          "a-quiet-end-on-another-host-is-not-relayed: the host's end reader leaves out a quiet_end record")


STEVE_UNIT = "rm-detached-bench-steve-1800000010"


def steve_acceptance(quiet_end, log_text):
    log_path = os.path.join(TMP, "steve-conductor.md")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(log_text)
    record = {"unit": STEVE_UNIT, "status": "finished",
              "ended": T0 - SteveAccept.GRACE_S - 1, "quiet_end": quiet_end}
    output = io.StringIO()
    with (patch.object(SteveAccept.R, "door", return_value="SteveDesktop"),
          patch.object(SteveAccept.R, "_ssh", return_value=["ssh"]),
          patch.object(SteveAccept.subprocess, "run", return_value=R(out=json.dumps([record]))),
          patch.object(SteveAccept.time, "time", return_value=T0),
          patch.dict(os.environ, {"RM_CONDUCTOR_LOG": log_path}),
          contextlib.redirect_stdout(output)):
        rc = SteveAccept.main()
    return rc, output.getvalue()


def t_steve_log_check_leaves_out_quiet_ends():
    rc, output = steve_acceptance(True, "")
    check(rc == 0, "a quiet SteveDesktop run needs no log entry (%d, %s)" % (rc, output.strip()))
    rc, output = steve_acceptance(False, "")
    check(rc == 1 and "MISSING " + STEVE_UNIT in output,
          "a reporting SteveDesktop run needs its log entry (%d, %s)" % (rc, output.strip()))


def t_steve_log_check_matches_the_entry_unit():
    head = "2027-01-15T08:00:00Z — DETACHED RUN ENDED: "
    other = "rm-detached-bench-other-1800000011"
    log = head + other + " on OTHER_ITEM (BENCH seat): mentioned " + STEVE_UNIT + "\n"
    rc, output = steve_acceptance(False, log)
    check(rc == 1 and "MISSING " + STEVE_UNIT in output,
          "another run mentioning the SteveDesktop unit cannot count (%d, %s)" % (rc, output.strip()))
    log += head + STEVE_UNIT + " on SOME_ITEM (BENCH seat): finished\n"
    rc, output = steve_acceptance(False, log)
    check(rc == 0, "the SteveDesktop unit's own entry counts (%d, %s)" % (rc, output.strip()))


def t_a_launched_claim_prints_no_renew():
    import cli
    held = {"id": "SOME_ITEM", "token": "BENCH.pid1.abcdef12", "expires": "2026-12-03T15:47:52Z"}
    os.environ["RM_ROLE_UNIT"] = "rm-detached-bench-some-1800000009"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli._print_lease(held)
    run_text = buf.getvalue()
    os.environ.pop("RM_ROLE_UNIT")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli._print_lease(held)
    window_text = buf.getvalue()
    check("rimflow renew" not in run_text and "held for this launched run" in run_text,
          "a-launched-claim-prints-no-renew: one line that says the run holds it (%r)" % run_text.strip())
    check("rimflow renew" in window_text, "a-window-claim-keeps-its-renew-line: a window still renews")


def t_the_judge_brief_asks_for_the_attempt():
    src = open(os.path.join(HERE, "maturation.py"), encoding="utf-8").read()
    check("three theories" not in src and "the fix is unknown after a real attempt" in src,
          "the-judge-brief-asks-for-the-attempt: no three-theories clause in maturation.py")


def main():
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("t_") and callable(fn):
                try:
                    fn()
                except Exception as e:  # noqa: BLE001
                    check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    finally:
        for k, v in _SAVED.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(TMP, ignore_errors=True)
    bad = [w for ok, w in RESULTS if not ok]
    for ok, w in RESULTS:
        print("%s %s" % ("PASS" if ok else "FAIL", w))
    print("%d of %d checks pass" % (len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
