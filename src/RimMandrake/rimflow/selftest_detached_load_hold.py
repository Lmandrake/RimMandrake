#!/usr/bin/env python3
"""selftest_detached_load_hold.py -- a hand launch holds while its machine is at or over its load line.

Page: design/specs/2026-11-29-machine-load-watch/boundary.md (item
RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP). Each case runs the real
`detached_helper.main(["launch", ...])` with the load reader (detached_helper.LOAD_READER) and launch() stood in: no
clone, no unit, no model run, no ssh. The loads are set from the shipped line (list_dispatch.json
machine_load_per_core), so a new line moves no case."""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_detached_load_hold_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import machine_line as ML  # noqa: E402
import run_host  # noqa: E402
import hand_queue as HQ  # noqa: E402

# the hold is tested here on a machine where no tick drains the hand queue, so a held launch stays a refusal (exit 2);
# where a drain runs, the held launch is queued instead (selftest_hand_queue.py, design/specs/2026-12-15-hand-launch-queue)
HQ.DRAINER_CHECK = lambda: (False, "no drainer in this selftest")

FAILS = []
FIXTURE = Path(__file__).resolve().parent / "fixtures/settings/rimflow/list_dispatch.json"
PER = float(ML.lane_cfg(FIXTURE)["machine_load_per_core"])
LINE = PER * 14


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def reading(l1, l5, l15=0.5, cores=14):
    return lambda: {"load1": float(l1), "load5": float(l5), "load15": float(l15), "cores": cores}


def cli(extra, reader):
    """main(['launch', ...] + extra) with launch() and the load reader stood in -> (rc, text, [launch kwargs])."""
    calls = []
    real_launch, real_reader = DH.launch, DH.LOAD_READER
    DH.launch = lambda *a, **k: calls.append(k) or (0, "DETACHED stub")
    DH.LOAD_READER = reader
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try:
                rc = DH.main(["launch", "--seat", "BENCH", "--item", "SOME_ITEM_TO_BUILD", "--brief", "b",
                              "--budget-usd", "0"] + extra)
            except SystemExit as e:
                rc = e.code
    finally:
        DH.launch, DH.LOAD_READER = real_launch, real_reader
    return rc, buf.getvalue(), calls


def t_a_hand_launch_over_the_line_is_held_with_its_path_to_pass():
    for name, rd in (("the 5 minute load", reading(1, LINE + 3)), ("the 1 minute load", reading(LINE + 3, 1)),
                     ("exactly the line", reading(LINE, 1))):
        rc, text, calls = cli([], rd)
        check(rc == 2 and not calls and text.startswith("HELD:") and ("%g" % LINE) in text
              and all(path in text for path in ("later", "--host", "--despite-load")),
              "held: %s at or over the line of %g holds the hand launch and names all paths to pass (rc %s, %d starts, %r)"
              % (name, LINE, rc, len(calls), text[:200]))


def t_a_named_reason_starts_it_and_the_record_keeps_it():
    rd = reading(LINE + 4, LINE + 5)
    rc, text, calls = cli(["--despite-load", "a broken publish blocks every run"], rd)
    ex = (calls[0].get("extra") or {}) if calls else {}
    check(rc == 0 and len(calls) == 1 and ex.get("despite_load") == "a broken publish blocks every run"
          and ex.get("load_at_launch") == rd() and "--despite-load" in text,
          "reason: --despite-load WHY starts it; the record fields carry WHY and the reading (rc %s, %r, %r)"
          % (rc, ex, text[-200:]))
    rc, text, calls = cli(["--despite-load", "  "], reading(LINE + 5, LINE + 5))
    check(rc == 2 and not calls, "reason: a blank reason is no reason: still held (rc %s)" % rc)


def t_the_load_note_waits_for_no_publish():
    """The launch writes the note and starts no publish. That the run's next ledger landing carries the note to
    origin/main is shown by selftest_detached_helper.t_a_despite_load_launch_notes_the_item_in_the_ledger."""
    calls = []

    def runner(argv, **kw):
        calls.append(argv)
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    rec = {"unit": "rm-stub", "item": "SOME_ITEM_TO_BUILD", "seat": "BENCH", "despite_load": "a broken publish",
           "load_at_launch": reading(LINE + 4, LINE + 5)()}
    warn = DH.record_despite_load_note(rec, "rm-stub", TMP, None, runner)
    check(warn is None and len(calls) == 1 and calls[0][2:4] == ["note", "SOME_ITEM_TO_BUILD"]
          and "--publish" not in calls[0] and "a broken publish" in " ".join(calls[0]),
          "note: the launch writes one note and waits for no publish of it (%r, %r)" % (warn, calls))


def t_a_programs_launch_is_never_held():
    rc, text, calls = cli(["--by-program", "list_dispatch"], reading(LINE + 20, LINE + 20))
    check(rc == 0 and len(calls) == 1 and "HELD" not in text,
          "program: a --by-program launch starts at a load over the line (rc %s, %r)" % (rc, text[:160]))


def t_the_mod_ticks_own_launch_is_a_programs_launch():
    # 2026-11-29: the Maturation tick's local steward and fixer launches (maturation_autonomy.launch_brief, no --host)
    # carried no --by-program, so the hand hold refused Pyrelands's road-back fixer at 14.9 on 14 cores after the
    # tick's own load gate had placed it (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_NINE)
    os.environ.setdefault("MATURATION_BRIEF_DIR", os.path.join(TMP, "briefs"))
    import maturation_autonomy as MA
    local = None
    for host in (None, "SteveDesktop"):
        seen = []
        MA.launch_brief("SOME_ITEM_TO_BUILD", "b", "sonnet", 1000, runner=lambda argv, **k: seen.append(argv) or
                        type("R", (), {"returncode": 0, "stdout": "DETACHED stub", "stderr": ""})(), host=host)
        argv = seen[0] if seen else []
        check(argv[argv.index("--by-program") + 1:][:1] == ["maturation"] if "--by-program" in argv else False,
              "tick: the mod tick's launch (host %s) names --by-program maturation (%r)" % (host, argv[2:]))
        local = argv if host is None else local
    rc, text, calls = cli_argv((local or [None, None, "launch"])[2:], reading(LINE + 20, LINE + 20))
    check(rc == 0 and len(calls) == 1 and "HELD" not in text,
          "tick: the mod tick's local launch starts at a load over the line (rc %s, %r)" % (rc, text[:200]))


def cli_argv(argv, reader):
    """main(argv) with launch() and the load reader stood in -> (rc, text, [launch kwargs])."""
    calls = []
    real_launch, real_reader = DH.launch, DH.LOAD_READER
    DH.launch = lambda *a, **k: calls.append(k) or (0, "DETACHED stub")
    DH.LOAD_READER = reader
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try:
                rc = DH.main(argv)
            except SystemExit as e:
                rc = e.code
    finally:
        DH.launch, DH.LOAD_READER = real_launch, real_reader
    return rc, buf.getvalue(), calls


def t_under_the_line_a_hand_launch_starts():
    rc, text, calls = cli([], reading(LINE - 1, LINE - 1))
    check(rc == 0 and len(calls) == 1 and "NOTE: the hand launch" not in text and "HELD" not in text
          and not (calls[0].get("extra") or {}).get("despite_load"),
          "under: a hand launch under the line starts with no note (rc %s, %r)" % (rc, text[:160]))
    real_reader, real_launch = DH.LOAD_READER, DH.launch
    DH.LOAD_READER, DH.launch = None, (lambda *a, **k: (0, "stub"))
    try:
        got = DH.hand_load_hold(type("A", (), {"by_program": None, "despite_load": None})())
    finally:
        DH.LOAD_READER, DH.launch = real_reader, real_launch
    check(got == (None, None, {}), "under: with no stand-in reader, a test's stand-in launch() reads no machine (%r)"
          % (got,))


def t_a_load_that_cannot_be_read_is_said_and_the_launch_goes_on():
    rc, text, calls = cli([], lambda: {"could_not_look": "no /proc/loadavg"})
    check(rc == 0 and len(calls) == 1 and "did not look" in text and "no /proc/loadavg" in text,
          "blind: an unreadable load starts the launch and says so (rc %s, %r)" % (rc, text[-200:]))
    rc, text, calls = cli([], reading(LINE + 9, LINE + 9, cores=0))
    check(rc == 0 and len(calls) == 1 and "did not look" in text,
          "blind: an unreadable core count starts the launch and says so (rc %s, %r)" % (rc, text[-200:]))


def t_a_host_launch_carries_the_reason_to_the_host():
    facts = {k: "x" for k in run_host.FACTS}
    facts.update(reachable=True, account="a", picked_account="a", push=True, launcher=True,
                 clone=run_host.clone_of("SOME_ITEM_TO_BUILD"))
    pl = run_host.plan("SteveDesktop", "SOME_ITEM_TO_BUILD", "/dev/null", facts, budget=0,
                       despite_load="the host must start it now")
    cmd = " ".join(pl.get("argv") or [])
    check(pl["verdict"] == "REMOTE" and "--despite-load" in cmd and "the host must start it now" in cmd,
          "host: plan puts --despite-load WHY on the host's launch (%s, %r)" % (pl["verdict"], cmd[-240:]))
    pl = run_host.plan("SteveDesktop", "SOME_ITEM_TO_BUILD", "/dev/null", facts, budget=0)
    check("--despite-load" not in " ".join(pl.get("argv") or []), "host: no reason, no flag on the host's launch")
    seen = {}
    real_plan = run_host.plan
    run_host.plan = lambda *a, **k: seen.update(k) or {"verdict": "REFUSED", "why": "stub", "argv": []}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            DH.launch_on_host(
                type("A", (), {"host": "SteveDesktop", "item": "SOME_ITEM_TO_BUILD", "model": "sonnet",
                               "budget_usd": 0, "seat": "BENCH", "next_act_owner": None, "effort": None,
                               "by_program": None, "despite_load": "why there"})(),
                "b", {}, reader=lambda *a: facts, origin=lambda item: None)     # a fixture item, filed nowhere
    finally:
        run_host.plan = real_plan
    check(seen.get("despite_load") == "why there", "host: launch_on_host hands --despite-load to plan (%r)" % seen)


def main():
    t_a_hand_launch_over_the_line_is_held_with_its_path_to_pass()
    t_a_named_reason_starts_it_and_the_record_keeps_it()
    t_the_load_note_waits_for_no_publish()
    t_a_programs_launch_is_never_held()
    t_the_mod_ticks_own_launch_is_a_programs_launch()
    t_under_the_line_a_hand_launch_starts()
    t_a_load_that_cannot_be_read_is_said_and_the_launch_goes_on()
    t_a_host_launch_carries_the_reason_to_the_host()
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
