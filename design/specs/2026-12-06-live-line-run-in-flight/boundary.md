# BOUNDARY: a timer's run in flight is alive (`live_line.check`), Design Version 0.3.0

Code: `src/RimMandrake/rimflow/live_line.py` (`_in_flight`, `_recently_finished`, `_on_demand_run`, `_span_s`, `SPAN_S`, `SPAN_RX`, `FINISHED_SUBSTATES` and the age branch of
`check` that calls them). Item: `BENCH_WIRE_BACKSTOP_STILL_ON_GOODBYE`. Why: a oneshot service under
`OnUnitInactiveSec` cannot fire again while its run lasts, so a promise `unit=<timer> max_age=N` read "N s old" during
a long run of a unit that worked. On 2026-12-06T00:33Z the deadman read "last firing of rm-metronome.timer is 812 s old
(max 600)" while beat 31696's dispatch phase ran 757 s inside its 1000 s limit; the beat ended exit 0, and the ring
reopened two items and launched their fixers. The same ring hit rm-dispatcher.timer on 2026-11-04 (623 s, max 600).
Version 0.2.0 (item `RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE`): a service that something else
also starts restarts the timer's countdown at the end of each run. On 2026-12-10T12:48:26Z the deadman read "last firing
of rm-maturation-page.timer is 22820 s old (max 21600)" on Archmagi while the pipeline built the page about once a minute
(`maturation_dispatch.py` and `control.py` start rm-maturation-page.service on change); the line held only when a sweep
met a run in flight.
Version 0.3.0 (item `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`): a long run (longer than `max_age`,
inside its finite `TimeoutStartUSec`) that started on demand before the timer's `OnUnitInactiveSec` elapsed merged with
the timer firing and then finished `Result=success` into a 5-minute cooldown. On 2026-12-16 on Archmagi,
`rm-publish-watchdog.service` started `rm-door-reads-refresh.service` at 00:53:22 PST, `rm-door-reads-refresh.timer`
elapsed at 00:58:02 PST (`LastTriggerUSec` 280 s after start), the run finished `Result=success` at 02:13:33 PST
(4814 s wall time inside `TimeoutStartSec=7h`), and `OnUnitInactiveSec=5min` armed the next firing for 02:18:33 PST.
The 02:03:11 sweep failed strike 1 because `_in_flight` rejected `start < fired - 5`; the 02:18:11 sweep (278 s after
exit, 22 s before the next firing) failed strike 2 ("last firing of rm-door-reads-refresh.timer is 4809 s old (max
3600)") because the run was no longer in flight and neither `LastTriggerUSec` nor `ExecMainStartTimestamp` reflected
`ExecMainExitTimestamp`.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_live_run_in_flight.py`. This page covers only
these parts of the file.

## ACCEPTS (the only inputs this is built for)

- **a-timer-that-triggers-one-service.** A `.timer` whose `Triggers` names a `.service` (the first one is read).
- **systemd-spans.** `TimeoutStartUSec` in systemd's span form (`1h`, `1min 30s`, `500ms`, `infinity`).

## DOES NOT SURVIVE (not promised)

- **a-run-that-hangs-inside-its-timeout.** A run that hangs reads alive until its `TimeoutStartUSec` ends it (rm-metronome:
  1 h; its phases are also cut at their own limits). The age promise then names the timeout. A promise that must see a
  hang sooner names a `reading=` that the run writes as it works.
- **a-timer-that-triggers-several-services.** Only the first service in `Triggers` is read.
- **a-run-on-demand-that-did-no-work.** A run started on demand that ends success counts as a firing, whatever it did.
  A promise that must see the work itself names a `reading=` that the run writes.

## PROMISES (each one is owed a test of the same name)

- **a-run-in-flight-within-its-timeout-is-alive.** A run in flight (`SubState` `start` or `running`) with a valid
  `ExecMainStartTimestamp` (not in the future by over 300 s), inside its finite `TimeoutStartUSec`, makes the age
  promise hold.
- **a-dead-service-is-judged-as-before.** No run in flight and no recent successful exit: the age is judged as before, in the old words.
- **a-run-past-its-timeout-is-broken.** A run older than its timeout is broken, and the reason says the timeout.
- **a-run-with-no-finite-timeout-is-judged-as-before.** `infinity`, empty or unreadable: nothing is excused.
- **a-run-in-flight-started-before-firing-counts-within-its-timeout.** A run in flight begun before the timer's last
  firing (an on-demand start merged with a timer elapse) holds while `now - ExecMainStartTimestamp <= TimeoutStartUSec`,
  and fails with the timeout tail once past it.
- **a-run-started-before-the-commit-excuses-nothing.** Neither an in-flight run nor a recently finished run whose
  `ExecMainStartTimestamp` predates `not_before` excuses a stale firing.
- **a-simple-service-that-runs-counts.** SubState `running` (Type=simple) is a run in flight.
- **an-unreadable-service-is-judged-as-before.** A systemctl call that fails excuses nothing.
- **a-reading-is-never-excused.** A line with `reading=` is judged by the reading's age alone.
- **an-owned-timer-reads-the-metronome-run.** A timer that a metronome phase owns reads rm-metronome.service's run.
- **a-finished-run-started-on-demand-counts-as-a-firing.** The service's last run, ended (`SubState` `dead` or `exited`)
  with `Result` `success` and begun after the timer's last firing, stands as the firing; the reason then names that run.
- **a-failed-run-on-demand-proves-nothing.** A last run whose `Result` is not `success` leaves the firing as it was.
- **a-stale-run-on-demand-is-broken.** The newest run older than max_age is broken, and the reason names the service.
- **a-long-run-that-just-finished-holds-through-cooldown.** A finished run (`SubState` `dead` or `exited`) with
  `Result` `success`, valid `0 < ExecMainStartTimestamp <= ExecMainExitTimestamp`, `ExecMainExitTimestamp >= mt`, not
  dated over 300 s in the future, and `now - ExecMainExitTimestamp <= max_age_s` holds while the timer waits out
  `OnUnitInactiveSec`.
- **a-failed-or-stale-finished-run-excuses-nothing.** A finished run with `Result` not `success`, missing/unreadable/future
  exit timestamp, exit before the firing, or exit older than `max_age_s` leaves the firing broken.
- **an-unreadable-substate-is-not-a-finished-run.** An empty or `"error ..."` `SubState` excuses nothing in
  `_on_demand_run` or `_recently_finished`.
- **systemd-spans-read.** `_span_s` reads systemd's span forms to seconds, and `infinity`, empty or unknown to None.

## Offline simulation: yes

The test drives the real `check` against a fake `systemctl` (the runner argument), at the instance's own clock. The
fake answers `show -P <prop>` as `systemctl --user show --timestamp=unix` does; one live probe on 2026-12-06 read a real
beat in flight (`_in_flight -> True`, ExecMainStartTimestamp equal to LastTriggerUSec, TimeoutStartUSec `1h`). A live read on 2026-12-10 at 05:24 PST from SteveDesktop (`host=archmagi`), between two page
builds, gave `_on_demand_run -> (1796908714, ...)` with the timer's firing 24699 s old, and `check -> None`. A live read
on 2026-12-16 at 02:41 PST on Archmagi during `rm-door-reads-refresh.timer`'s real 5-minute cooldown (service ended
`Result=success` at 02:40:46 PST after 1331 s) gave `check('unit=rm-door-reads-refresh.timer max_age=10m') -> 'last run
of rm-door-reads-refresh.service ... is 1351 s old (max 600)'` on the old code and `None` on v0.3.0.
