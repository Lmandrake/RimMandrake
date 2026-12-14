# BOUNDARY: a detached run that an account switch kills is carried on at once, Design Version 0.1.0

Code: `detached_helper.stop_resume_may_carry`, `detached_helper.kick_stop_resume`, the carry-on line of
`detached_helper.finish`, the kick and the bundle note of `detached_helper.return_clone`, all in
`src/RimMandrake/rimflow/detached_helper.py`; the first gate of `stop_resume.classify` in
`src/RimMandrake/rimflow/stop_resume.py`. Item `RIMMANDRAKE_FIX_ACCOUNT_SWITCH_KILLED_RUNS_GET_NO_CONTINUATION`, written
2026-12-05. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_account_kill_carry_on.py`.

Why: at 6:33 PM PST on 2026-12-04 the account switch off the system account killed two BENCH runs on Archmagi (exit 143,
empty result and stderr). Their return steps bundled the unpublished work at 6:35 and 6:36 PM. `stop_resume.py`, which
resumes such runs with the same session or brief, model and budget and names the bundle, was kicked only by the account
plan's pass every 5 minutes. Its 6:35 PM pass came before the first return was done. Every line about the two ends said
only "killed: no result JSON" and "NEXT: restore it from that bundle". So the Conductor relaunched both by hand at 6:37
and 6:38 PM, and the 6:40 PM sweep marked them "already relaunched". The relaunch itself was already built; it was late
and nothing said it would come.

## ACCEPTS (the only inputs this is built for)

- **a-run-record.** A detached run's record as `detached_helper` writes it: `result` (from `outcome` or `mark_killed`),
  `out` and `err` paths, `clone`, `status`.
- **the-account-plan-log.** The plan's `log.jsonl` and claude-account's `log.jsonl`, as `stop_resume.stop_events` reads
  them.

## DOES NOT SURVIVE (not promised)

- **a-switch-logged-after-the-return.** `claude-account use` logs the switch after its fleet relaunch, up to 600 s after
  the kill. A return step that ends before that line finds no stop: its kick owes nothing, and its step line says so.
  The account plan's next pass kicks the sweep, as before.
- **a-sweep-already-running.** The sweep has one fixed unit name. A kick while another sweep runs starts none; that sweep
  took its scan at its start, so the plan's next pass resumes the run.
- **a-kill-by-another-hand.** A kill that names no `pipe stop` (a hand `kill`, `systemctl stop`) reads as a signal kill.
  It is carried on only when it falls on a logged account switch or fleet stop, as before.

## PROMISES (each one is owed a test of the same name)

- **finish-says-an-account-kill-is-carried-on.** The item note and the Conductor's line of a run killed with no result
  JSON, not by `pipe stop --kill` and not by a machine restart, say that `stop_resume.py` carries it on once its clone is
  returned, and "Do not relaunch it by hand". Red on the base: both said only "killed: no result JSON".
- **finish-promises-nothing-for-a-pipe-stop-kill.** A run that `pipe stop --kill` killed (its result names the stop), or
  a run that wrote its result, gets no carry-on line.
- **the-return-of-an-account-kill-starts-its-carry-on.** The return step of such a killed run, once the clone is given
  back (`returned` and `bundle` written), kicks `stop_resume` for that run once and keeps the kick's answer as a return
  step. Its bundle note says that `stop_resume` names the bundle, not "NEXT: restore it". A kept clone kicks nothing.
  Under the account plan's HOLD the kick starts nothing and says so. Red on the base: the return took no kick.
- **no-return-kick-for-a-pipe-stop-kill-or-a-success.** The return step of a `pipe stop --kill` run, or of a run that
  wrote its result, kicks nothing.
- **stop-resume-carries-an-account-kill-on-with-its-bundle.** A sweep after a logged switch relaunches the killed run
  once, with the same model, budget, time limit and env, and a brief that names its bundle. The env goes without
  `RM_PICKED_ACCOUNT`: the pick named the account that the stop ended, and the relaunch binds the account that is live. Green on the base: this was
  already built (`selftest_stop_resume.py` case A).
- **stop-resume-never-carries-a-pipe-stop-kill.** A run that `pipe stop --kill` killed within the window of a logged
  switch is never relaunched by the sweep, and the scan owes it nothing. Red on the base: the sweep relaunched it.

## PROMISES of 2026-12-14 (the account end's stop, obeyed or escalated)

Line `RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN`. Code added: `detached_helper.outcome` (a signal after
a complete result), `stop_resume.own_stop`, `control.ACCOUNT_END_KILL`, the `kick` act of
`account_plan_machines.REMOTE_STEP`, `stop_resume.tick_book_units`. Tests: each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_account_kill_carry_on.py`. The tick's side is on
`design/specs/2026-12-13-tick-carries-stopped-visit-on/boundary.md` (a-driver-the-account-end-killed-is-carried-on).

- **an-end-killed-after-its-result-is-a-success.** A run whose result JSON is complete (`subtype` success, not
  `is_error`) and whose process a signal then stopped (exit 143 or 137, or systemd's killed or dumped) ended success:
  `outcome` reads `success (exited 143)` and keeps `signal_after_result` on the record, so its finish reads its item and
  plans its continuation as for any end, and `stop_resume` never carries it. A kill with no result, an exit 1 and an
  error result are not success. Red on the base: DirectSun's driver `...1797232618` (2026-12-14 10:16 AM PST) obeyed the
  stop order, wrote `LEFT OPEN: STOPPED`, ended its turn, was stopped by the switch, and read `exit-code (exited 143)`:
  no plan, and `left_open_continue.plan`, `stop_resume.classify` and the tick's carry step each passed it.
- **an-account-end-kill-is-its-own-stop.** A run whose result names the account end's stop order
  (`control.ACCOUNT_END_KILL`, written by `control.kill_words` when that stop escalated to a kill) is on that stop at
  its own end: `stop_resume` carries it on with no logged switch inside `BEFORE_S` of its end. A `pipe stop --kill`
  still is not. Red on the base: a switch logged 33 min after the kill owed it nothing.
- **each-pass-sweeps-the-other-machine-s-killed-runs.** The pass's kick on a listed machine runs `stop_resume.kick`
  there as well as `left_open_continue.kick_waiting`, each with that machine's notice folder. Red on the base: only
  `kick_waiting` ran, and a run the account end killed there was kicked once, at its return, while no account had
  headroom (parked), then by nothing.

- **stop-resume-leaves-the-tick-s-own-runs-to-the-tick.** `stop_resume` skips a killed run that the Maturation tick's
  books on this machine name (`<state>/maturation/state.json`, the `ingame_auto` and `blind_auto` entries and the kills
  they carry: `tick_book_units`), because the tick retries it (`maturation_dispatch.retriable`); a unit that the file
  names only in prose is no entry. Red on the base: the skip read only the stage records, which have named no driver or
  judge unit since the books moved, so `stop_resume` and the tick's retry could both relaunch one killed driver.

## Offline simulation: yes

The test is the shipped code against a fake clock, a temp record dir, a temp plan log and fake runner, evictor, kicker
and launch. A live reading comes at the next account switch: `stop_resume.jsonl` on the host shows a `resumed` row
for each killed run within seconds of its return.
