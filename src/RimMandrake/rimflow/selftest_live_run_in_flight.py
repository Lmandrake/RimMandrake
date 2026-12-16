#!/usr/bin/env python3
"""selftest: a timer whose run is still in flight is alive, inside that run's own systemd timeout (live_line.check).

A oneshot service under OnUnitInactiveSec cannot fire again while its run lasts, so "last firing N s old" grows through
a long run of a unit that is working. Instance (BENCH_WIRE_BACKSTOP_STILL_ON_GOODBYE, 2026-12-06T00:33Z): the deadman
read "last firing of rm-metronome.timer is 812 s old (max 600)" while beat 31696's dispatch phase ran 757 s (its limit
1000 s) and the beat ended exit 0 at 16:32:13 PST; the ring reopened two items and launched their fixers. The same ring
hit rm-dispatcher.timer on 2026-11-04 (623 s, max 600). Page: design/specs/2026-12-06-live-line-run-in-flight/boundary.md.

Second instance (RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE, 2026-12-10T12:48:26Z): the deadman read
"last firing of rm-maturation-page.timer is 22820 s old (max 21600)" on Archmagi while the pipeline started
rm-maturation-page.service on change about once a minute; each run restarts the timer's OnUnitInactiveSec countdown,
so the timer never fired, and the line held only when a sweep met a run in flight.

Third instance (RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT, 2026-12-16T10:18:30Z): rm-publish-watchdog
started rm-door-reads-refresh.service on demand at 00:53:22 PST, rm-door-reads-refresh.timer elapsed at 00:58:02 PST
(280 s after start), the run finished Result=success at 02:13:33 PST (4814 s inside TimeoutStartSec=7h), and
OnUnitInactiveSec=5min armed the next firing for 02:18:33 PST. Strike 1 (02:03:11) failed while the run was in flight
because start < fired - 5; strike 2 (02:18:11, 278 s after exit, 22 s before the next firing) failed with "last firing
of rm-door-reads-refresh.timer is 4809 s old (max 3600)".

    python3 src/RimMandrake/rimflow/selftest_live_run_in_flight.py [--at <sha>]

--at <sha> runs the same cases on live_line.py as it stood at that commit (the class guard's replay of the instance:
`--at 911670796ca5~1` is the code that rang, and goes red).
"""
import importlib.util
import json
import os
import shutil
import subprocess as SP
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_line as L  # noqa: E402

FAILS = []
NOW = 1_796_517_201          # 2026-12-06T00:33:21Z, the ring
FIRED = NOW - 812            # beat 31696 began 16:19:33 PST


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def sysd(svc=None, timer="rm-metronome.timer", fired=FIRED, err=None, failed_prop=None):
    """A fake systemctl. `svc` = the props of the service the timer triggers ({} = dead). `err` raises, `failed_prop` exits nonzero."""
    svc = dict({"SubState": "dead", "ActiveState": "inactive"}, **(svc or {}))
    seen = []

    def run(argv, **kw):
        seen.append(argv)
        verb, unit = argv[2], argv[-1]
        if verb in ("is-enabled", "is-active"):
            ok = unit == "rm-metronome.timer" or unit == timer
            out = ("enabled" if verb == "is-enabled" else "active") if ok else "inactive"
            return SP.CompletedProcess(argv, 0, out, "")
        prop = argv[argv.index("-P") + 1]
        if err and prop in err:
            raise OSError("ssh: connection refused")
        if unit.endswith(".timer"):
            out = {"LastTriggerUSec": "@%d" % fired, "Triggers": unit[:-6] + ".service"}.get(prop, "")
        else:
            out = str(svc.get(prop, ""))
        return SP.CompletedProcess(argv, int(prop == failed_prop), out, "")
    run.seen = seen
    return run


def running(start=FIRED + 1, timeout="1h", sub="start"):
    return {"SubState": sub, "ActiveState": "activating", "ExecMainStartTimestamp": "@%d" % start,
            "TimeoutStartUSec": timeout}


LINE = "unit=rm-metronome.timer max_age=10m"


def t_a_run_in_flight_within_its_timeout_is_alive(tmp):
    got = L.check(LINE, now=NOW, runner=sysd(running()))
    check(got is None, "a-run-in-flight-within-its-timeout-is-alive: the 812 s beat that ended exit 0 holds (got %r)"
          % got)
    got = L.check(LINE, now=NOW, runner=sysd(running(start=FIRED - 5)))
    check(got is None, "a-run-in-flight-within-its-timeout-is-alive: a run begun 5 s before firing holds (got %r)"
          % got)


def t_a_dead_service_is_judged_as_before(tmp):
    got = L.check(LINE, now=NOW, runner=sysd({}))
    check(bool(got) and "812 s old (max 600)" in got, "a-dead-service-is-judged-as-before: no run in flight, 812 s is "
                                                      "broken in the old words (got %r)" % got)


def t_a_run_past_its_timeout_is_broken(tmp):
    got = L.check(LINE, now=NOW, runner=sysd(running(timeout="10min")))
    check(bool(got) and "812 s old" in got and "timeout" in got,
          "a-run-past-its-timeout-is-broken: a run older than its 600 s TimeoutStartUSec is broken, and says the "
          "timeout (got %r)" % got)


def t_a_run_with_no_finite_timeout_is_judged_as_before(tmp):
    for t in ("infinity", "", "error OSError"):
        got = L.check(LINE, now=NOW, runner=sysd(running(timeout=t)))
        check(bool(got) and "812 s old" in got, "a-run-with-no-finite-timeout-is-judged-as-before: TimeoutStartUSec "
                                                "%r excuses nothing (got %r)" % (t, got))


def t_a_run_in_flight_started_before_firing_counts_within_its_timeout(tmp):
    # 2026-12-16 strike 1: watchdog started refresh at 00:53:22, timer elapsed at 00:58:02 (280 s later), sweep 02:03:11
    svc = running(start=REFRESH_START, timeout="7h")
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP1, runner=sysd(svc, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(got is None, "a-run-in-flight-started-before-firing-counts-within-its-timeout: merged on-demand run in "
                       "flight holds inside its 7h timeout (got %r)" % got)
    # A run begun 3600 s before firing with a 1h timeout is past its timeout (4412 > 3600), so it fails with timeout.
    got = L.check(LINE, now=NOW, runner=sysd(running(start=FIRED - 3600, timeout="1h")))
    check(bool(got) and "812 s old (max 600)" in got and "timeout" in got,
          "a-run-in-flight-started-before-firing-counts-within-its-timeout: run begun before firing past its timeout "
          "is broken and names the timeout (got %r)" % got)
    # A bogus future start timestamp excuses nothing.
    got = L.check(LINE, now=NOW, runner=sysd(running(start=NOW + 400, timeout="1h")))
    check(bool(got) and "812 s old (max 600)" in got,
          "a-run-in-flight-started-before-firing-counts-within-its-timeout: future start timestamp excuses nothing "
          "(got %r)" % got)


def t_a_run_started_before_the_commit_excuses_nothing(tmp):
    # Commit landed after the run started (not_before > start), timer elapsed after commit: old run cannot prove commit.
    nb = REFRESH_START + 100
    svc_run = running(start=REFRESH_START, timeout="7h")
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP1, not_before=nb,
                  runner=sysd(svc_run, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "3909 s old (max 3600)" in got,
          "a-run-started-before-the-commit-excuses-nothing: in-flight run started before commit excuses nothing "
          "(got %r)" % got)
    svc_done = finished(REFRESH_START, exited=REFRESH_EXIT)
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2, not_before=nb,
                  runner=sysd(svc_done, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "4809 s old (max 3600)" in got,
          "a-run-started-before-the-commit-excuses-nothing: finished run started before commit excuses nothing "
          "(got %r)" % got)
    # Commit landed before the run started (not_before <= start): both in-flight and cooldown runs still hold.
    nb_ok = REFRESH_START - 100
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP1, not_before=nb_ok,
                  runner=sysd(svc_run, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(got is None,
          "a-run-started-before-the-commit-excuses-nothing: in-flight run started after commit holds (got %r)" % got)
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2, not_before=nb_ok,
                  runner=sysd(svc_done, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(got is None,
          "a-run-started-before-the-commit-excuses-nothing: finished run started after commit holds (got %r)" % got)


def t_a_simple_service_that_runs_counts(tmp):
    got = L.check(LINE, now=NOW, runner=sysd(running(sub="running")))
    check(got is None, "a-simple-service-that-runs-counts: SubState 'running' is in flight (got %r)" % got)


def t_an_unreadable_service_is_judged_as_before(tmp):
    got = L.check(LINE, now=NOW, runner=sysd(running(), err={"SubState"}))
    check(bool(got) and "812 s old" in got, "an-unreadable-service-is-judged-as-before: a systemctl that fails "
                                            "excuses nothing (got %r)" % got)


def t_a_failed_service_query_cannot_prove_a_run(tmp):
    run = sysd(running(), failed_prop="TimeoutStartUSec")
    got = L.check(LINE, now=NOW, runner=run)
    check(bool(got) and "812 s old (max 600)" in got,
          "a failed TimeoutStartUSec query with plausible stdout excuses nothing (got %r)" % got)


def t_a_reading_is_never_excused(tmp):
    reading = os.path.join(tmp, "out.json")
    with open(reading, "w") as f:
        f.write("{}")
    os.utime(reading, (NOW - 3000, NOW - 3000))
    got = L.check("unit=rm-metronome.timer reading=%s max_age=10m" % reading, now=NOW, runner=sysd(running()))
    check(bool(got) and "reading" in got and "old" in got, "a-reading-is-never-excused: a stale reading is broken "
                                                           "while a run is in flight (got %r)" % got)


def t_an_owned_timer_reads_the_metronome_run(tmp):
    table = os.path.join(tmp, "phases.json")
    with open(table, "w") as f:
        json.dump({"phases": {"dispatch": {"owns": ["rm-dispatcher.timer"]}}}, f)
    run = sysd(running())
    got = L.check("unit=rm-dispatcher.timer max_age=10m", now=NOW, runner=run, phases=table)
    asked = [a[-1] for a in run.seen if a[2] == "show"]
    check(got is None and "rm-metronome.service" in asked and "rm-dispatcher.service" not in asked,
          "an-owned-timer-reads-the-metronome-run: the metronome's beat in flight holds the owned timer (got %r, "
          "asked %r)" % (got, asked))


def t_systemd_spans_read(tmp):
    span = getattr(L, "_span_s", None)
    if span is None:
        check(False, "systemd-spans-read: live_line has no _span_s")
        return
    for text, want in (("1h", 3600), ("15min", 900), ("1min 30s", 90), ("500ms", 0.5), ("2d 3h", 183600),
                       ("1w", 604800), ("infinity", None), ("", None), ("soon", None)):
        got = span(text)
        check(got == want, "systemd-spans-read: %r -> %r (got %r)" % (text, want, got))


PAGE_NOW = 1_796_906_906        # 2026-12-10T12:48:26Z, the ring on rm-maturation-page.timer
PAGE_FIRED = PAGE_NOW - 22820   # the timer's last firing, 2026-12-09 22:28 PST
PAGE_LINE = "unit=rm-maturation-page.timer max_age=6h"

REFRESH_TIMER = "rm-door-reads-refresh.timer"
REFRESH_LINE = "unit=rm-door-reads-refresh.timer max_age=1h"
REFRESH_START = 1_797_411_202   # 2026-12-16 00:53:22 PST (on-demand start by publish_watchdog)
REFRESH_FIRED = 1_797_411_482   # 2026-12-16 00:58:02 PST (OnUnitInactiveSec=5min elapse)
REFRESH_SWEEP1 = 1_797_415_391  # 2026-12-16 02:03:11 PST (in-flight sweep, 3909 s after fired)
REFRESH_EXIT = 1_797_416_013    # 2026-12-16 02:13:33 PST (finished Result=success after 4814 s)
REFRESH_SWEEP2 = 1_797_416_291  # 2026-12-16 02:18:11 PST (cooldown sweep, 4809 s after fired, 278 s after exit)


def finished(start, result="success", exited=None, sub="dead"):
    svc = {"SubState": sub, "ActiveState": "inactive", "ExecMainStartTimestamp": "@%d" % start,
           "Result": result, "TimeoutStartUSec": "30min"}
    if exited is not None:
        svc["ExecMainExitTimestamp"] = "@%d" % exited
    return svc


def t_a_finished_run_started_on_demand_counts_as_a_firing(tmp):
    for sub in ("dead", "exited"):
        got = L.check(PAGE_LINE, now=PAGE_NOW,
                      runner=sysd(finished(PAGE_NOW - 60, sub=sub), timer="rm-maturation-page.timer",
                                  fired=PAGE_FIRED))
        check(got is None, "a-finished-run-started-on-demand-counts-as-a-firing: a page build begun 60 s ago, ended "
                           "success (SubState=%r), holds the 22820 s old timer (got %r)" % (sub, got))
    for sub in ("start", "running"):
        svc = dict(running(start=PAGE_NOW - 60, timeout="30s", sub=sub), Result="success")
        got = L.check(PAGE_LINE, now=PAGE_NOW, runner=sysd(svc, timer="rm-maturation-page.timer", fired=PAGE_FIRED))
        check(bool(got) and "22820 s old" in got and "timeout" in got,
              "a-finished-run-started-on-demand-counts-as-a-firing: in-flight SubState=%r with prior Result=success "
              "is not a finished on-demand run (got %r)" % (sub, got))
    got = L.check(PAGE_LINE, now=PAGE_NOW, runner=sysd(finished(PAGE_FIRED), timer="rm-maturation-page.timer",
                                                       fired=PAGE_FIRED))
    check(bool(got) and "last firing of rm-maturation-page.timer" in got,
          "a-finished-run-started-on-demand-counts-as-a-firing: a run begun at the firing is not an on-demand run "
          "(got %r)" % got)
    got = L.check(PAGE_LINE, now=PAGE_NOW, runner=sysd(finished(PAGE_NOW - 22000), timer="rm-maturation-page.timer",
                                                       fired=PAGE_NOW - 60))
    check(got is None, "a-finished-run-started-on-demand-counts-as-a-firing: an older finished run begun before "
                       "the firing does not replace a fresh firing (got %r)" % got)


def t_a_failed_run_on_demand_proves_nothing(tmp):
    got = L.check(PAGE_LINE, now=PAGE_NOW, runner=sysd(finished(PAGE_NOW - 60, "exit-code"),
                                                       timer="rm-maturation-page.timer", fired=PAGE_FIRED))
    check(bool(got) and "22820 s old (max 21600)" in got, "a-failed-run-on-demand-proves-nothing: a run that ended "
                                                          "exit-code leaves the old words (got %r)" % got)


def t_a_stale_run_on_demand_is_broken(tmp):
    got = L.check(PAGE_LINE, now=PAGE_NOW, runner=sysd(finished(PAGE_NOW - 22000), timer="rm-maturation-page.timer",
                                                       fired=PAGE_FIRED - 10000))
    check(bool(got) and "22000 s old (max 21600)" in got and "rm-maturation-page.service" in got,
          "a-stale-run-on-demand-is-broken: the newest run, 22000 s old, is broken and named (got %r)" % got)


def t_a_long_run_that_just_finished_holds_through_cooldown(tmp):
    # 2026-12-16 strike 2: merged on-demand run exited 278 s before the sweep, timer fires in 22 s.
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(got is None, "a-long-run-that-just-finished-holds-through-cooldown: 2026-12-16 cooldown 278 s after "
                       "Result=success holds (got %r)" % got)
    # Normal timer-started long run (no on-demand start) also holds through cooldown, including RemainAfterExit ('exited').
    for sub in ("dead", "exited"):
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                      runner=sysd(finished(REFRESH_FIRED + 1, exited=REFRESH_EXIT, sub=sub),
                                  timer=REFRESH_TIMER, fired=REFRESH_FIRED))
        check(got is None, "a-long-run-that-just-finished-holds-through-cooldown: timer-started run SubState=%r "
                           "holds (got %r)" % (sub, got))
    # On-demand long run where the timer never fired during it also holds through cooldown.
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT),
                              timer=REFRESH_TIMER, fired=REFRESH_START - 3100))
    check(got is None, "a-long-run-that-just-finished-holds-through-cooldown: pure on-demand long run holds after "
                       "recent success exit (got %r)" % got)


def t_a_failed_or_stale_finished_run_excuses_nothing(tmp):
    # Failed run (exit-code or timeout) never excuses cooldown.
    for res in ("exit-code", "timeout", ""):
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                      runner=sysd(finished(REFRESH_START, result=res, exited=REFRESH_EXIT),
                                  timer=REFRESH_TIMER, fired=REFRESH_FIRED))
        check(bool(got) and "4809 s old (max 3600)" in got,
              "a-failed-or-stale-finished-run-excuses-nothing: Result=%r excuses nothing (got %r)" % (res, got))
    # Exit older than max_age_s (3601 s after exit) is broken.
    got = L.check(REFRESH_LINE, now=REFRESH_EXIT + 3601,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "old (max 3600)" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: exit 3601 s old is broken (got %r)" % got)
    # Exit BEFORE the timer's firing excuses nothing (the firing itself produced no finished run).
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_FIRED - 500, exited=REFRESH_FIRED - 10),
                              timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "4809 s old (max 3600)" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: exit before firing excuses nothing (got %r)" % got)
    # Exit dated over 300 s in the future excuses nothing.
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_SWEEP2 + 400),
                              timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "4809 s old (max 3600)" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: future exit timestamp excuses nothing (got %r)" % got)
    # Missing or unreadable ExecMainExitTimestamp excuses nothing.
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED,
                              failed_prop="ExecMainExitTimestamp"))
    check(bool(got) and "4809 s old (max 3600)" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: failed ExecMainExitTimestamp query excuses nothing "
          "(got %r)" % got)
    # Non-finished SubStates (stop-post or in-flight start/running with prior Result=success and exit) never excuse cooldown.
    for sub in ("stop-post", "start", "running"):
        svc = dict(finished(REFRESH_START, exited=REFRESH_EXIT, sub=sub), TimeoutStartUSec="infinity")
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2, runner=sysd(svc, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
        check(bool(got) and "4809 s old (max 3600)" in got,
              "a-failed-or-stale-finished-run-excuses-nothing: non-finished SubState=%r excuses nothing (got %r)"
              % (sub, got))
    for sub in ("start", "running"):
        svc = dict(finished(REFRESH_START, exited=REFRESH_EXIT, sub=sub), TimeoutStartUSec="30min")
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2, runner=sysd(svc, timer=REFRESH_TIMER, fired=REFRESH_FIRED))
        check(bool(got) and "4809 s old (max 3600)" in got and "timeout" in got,
              "a-failed-or-stale-finished-run-excuses-nothing: timed-out SubState=%r with prior exit is broken with "
              "timeout (got %r)" % (sub, got))
    # Zero or unreadable ExecMainStartTimestamp excuses nothing (with or without not_before), nor does start > exited.
    got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                  runner=sysd(finished(0, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "4809 s old (max 3600)" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: zero ExecMainStartTimestamp excuses nothing (got %r)" % got)
    for nb in (0, REFRESH_START + 100):
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2, not_before=nb,
                      runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER,
                                  fired=REFRESH_FIRED, failed_prop="ExecMainStartTimestamp"))
        check(bool(got) and "4809 s old (max 3600)" in got,
              "a-failed-or-stale-finished-run-excuses-nothing: failed ExecMainStartTimestamp (not_before=%r) excuses "
              "nothing (got %r)" % (nb, got))
    rf = getattr(L, "_recently_finished", None)
    if rf is not None:
        got_rf = rf(REFRESH_TIMER, REFRESH_FIRED, REFRESH_SWEEP2, 3600,
                    sysd(finished(REFRESH_EXIT + 10, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED))
        check(not got_rf,
              "a-failed-or-stale-finished-run-excuses-nothing: start > exited excuses nothing (got %r)" % got_rf)
    # Stale reading= line is still never excused by a recent exit.
    reading = os.path.join(tmp, "out_done.json")
    with open(reading, "w") as f:
        f.write("{}")
    os.utime(reading, (REFRESH_SWEEP2 - 4000, REFRESH_SWEEP2 - 4000))
    got = L.check("unit=%s reading=%s max_age=1h" % (REFRESH_TIMER, reading), now=REFRESH_SWEEP2,
                  runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER, fired=REFRESH_FIRED))
    check(bool(got) and "reading" in got and "old" in got,
          "a-failed-or-stale-finished-run-excuses-nothing: reading= line is never excused by recent exit (got %r)"
          % got)


def t_an_unreadable_substate_is_not_a_finished_run(tmp):
    # Polish item: empty or error SubState must not let _on_demand_run or _recently_finished treat a run as finished.
    for kw in ({"failed_prop": "SubState"}, {"err": {"SubState"}}):
        got = L.check(PAGE_LINE, now=PAGE_NOW,
                      runner=sysd(finished(PAGE_NOW - 60), timer="rm-maturation-page.timer", fired=PAGE_FIRED, **kw))
        check(bool(got) and "22820 s old (max 21600)" in got,
              "an-unreadable-substate-is-not-a-finished-run: _on_demand_run rejects %r (got %r)" % (kw, got))
        got = L.check(REFRESH_LINE, now=REFRESH_SWEEP2,
                      runner=sysd(finished(REFRESH_START, exited=REFRESH_EXIT), timer=REFRESH_TIMER,
                                  fired=REFRESH_FIRED, **kw))
        check(bool(got) and "4809 s old (max 3600)" in got,
              "an-unreadable-substate-is-not-a-finished-run: _recently_finished rejects %r (got %r)" % (kw, got))


def load_at(sha, tmp):
    """live_line.py as it stood at commit `sha`, loaded as a module from `tmp`."""
    src = SP.run(["git", "show", "%s:src/RimMandrake/rimflow/live_line.py" % sha], cwd=HERE, capture_output=True,
                 text=True, timeout=60, stdin=SP.DEVNULL)
    if src.returncode != 0:
        raise SystemExit("--at %s: git show failed: %s" % (sha, src.stderr.strip()))
    path = os.path.join(tmp, "live_line_at.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.stdout)
    spec = importlib.util.spec_from_file_location("live_line_at", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    global L
    tmp = tempfile.mkdtemp(prefix="selftest_live_run_in_flight_")
    try:
        if "--at" in sys.argv:
            L = load_at(sys.argv[sys.argv.index("--at") + 1], tmp)
        t_a_run_in_flight_within_its_timeout_is_alive(tmp)
        t_a_dead_service_is_judged_as_before(tmp)
        t_a_run_past_its_timeout_is_broken(tmp)
        t_a_run_with_no_finite_timeout_is_judged_as_before(tmp)
        t_a_run_in_flight_started_before_firing_counts_within_its_timeout(tmp)
        t_a_run_started_before_the_commit_excuses_nothing(tmp)
        t_a_simple_service_that_runs_counts(tmp)
        t_an_unreadable_service_is_judged_as_before(tmp)
        t_a_failed_service_query_cannot_prove_a_run(tmp)
        t_a_reading_is_never_excused(tmp)
        t_an_owned_timer_reads_the_metronome_run(tmp)
        t_systemd_spans_read(tmp)
        t_a_finished_run_started_on_demand_counts_as_a_firing(tmp)
        t_a_failed_run_on_demand_proves_nothing(tmp)
        t_a_stale_run_on_demand_is_broken(tmp)
        t_a_long_run_that_just_finished_holds_through_cooldown(tmp)
        t_a_failed_or_stale_finished_run_excuses_nothing(tmp)
        t_an_unreadable_substate_is_not_a_finished_run(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
