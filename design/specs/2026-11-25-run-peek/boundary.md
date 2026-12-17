# BOUNDARY: the peek at what each live mod run spends its time on, and the pause at an hour on one check, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/run_peek.py`, and its one call in the applied tick of
`src/RimMandrake/rimflow/maturation_dispatch.py`. The Conductor's start of turn runs `run_peek.py show`
(`src/RimMandrake/rimflow/roles/conductor.md` §Start of turn).
Item: `RIMMANDRAKE_PEEK_AT_LIVE_MOD_RUNS_HE_SAID_IT_IS_THE_CONDUCTORS_JOB`. The owner, 2026-11-24: "If they're spending a
lot of time on one or two tests, PLEASE let's ask if it's even sensible to try that, if it needs to be deferred,
re-examined, replaced with a simpler test, or needs to be raised with me".
Version 0.2.0, line `RIMMANDRAKE_LONG_ON_ONE_CHECK_PAUSES_THE_RUN_AT_AN`: the alarm pauses the run until the Conductor
decides. On 2026-12-16 at 4:14 PM PST the alarm fired for the DirectSun walk-save rebuild (check
`sc_band_takes_heat_and_light`); no decision was recorded, and the run went on for 3 more hours until the owner ordered it
shut down. An alarm that only asks does not hold. The owner, 7:19 PM PST 2026-12-16: "Yes, do that."
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_run_peek.py`.

## ACCEPTS (the only inputs this is built for)

- **a-live-mod-run.** In the tick: each unit that the tick placed live on a mod (`facts[mod]["live_units"]`, from
  `maturation_now`'s run placement), read by its run record. In `show`: each detached run record with status
  `launching` or `running` whose mod is known: `RM_CONTROL_MOD` in its env, else the one mod whose DISPATCH shard grants
  its lease (`run_alive.mod_of`). A run with no mod is not a mod run and is not looked at.
- **a-test-table.** The mod's `design/concepts/<Mod>/version/test_table.json` in the run's clone, else in this repo. Its
  `tests` keys are the check ids.
- **a-transcript.** The run's own session transcript (`run_alive.transcript`). A tool call is an assistant `tool_use`
  line that is not a sidechain. Its time is the line's `timestamp`.

## How time is put on a check

- A tool call whose input names one or two check ids (whole words) puts the focus on those checks.
- A call that names more than two check ids, or claims or starts an item (`cli.py claim`, `cli.py start`), clears the
  focus. Such a call is bookkeeping across checks, not work on one.
- A call that names no check keeps the focus. After `LAPSE_CALLS` such calls in a row, the focus clears.
- The time from each call to the next call (to now, for the last call of a live run) goes to each check in the focus.
  The time of a long command, such as a scene run, is in the gap after that command.
- A check stops at its row. A row is a line of `design/concepts/<Mod>/version/in_game/early_rows.jsonl` or of
  `in_game/visit_<n>/rows.jsonl` in the run's clone whose `test` is the check, whose `at` is at or after the call
  that last named the check, and whose `unit`, when it has one, is the run's unit. The time after the row's `at` is
  not put on that check. A later call that names the check runs it again from that call.

A call dated before the run's `at` is skipped before this count starts (a resumed session carries older calls).

## DOES NOT SURVIVE (not promised)

- **a-check-with-no-row.** A check whose run writes no row (a mod with no `early_rows.jsonl` or visit rows, or a scene
  library run only) stops only by the lapse or by bookkeeping, as before.
- **an-unreadable-row-file.** A row file that cannot be read ends no check; the row says `rows_blind` with the cause.
- **a-check-never-named.** A run that works on a check and never writes its id in a tool call puts no time on it.
- **work-in-a-subagent.** The parent's call that waits on a subagent counts for the parent's focus. The subagent's own
  calls are not read.
- **a-call-with-no-time.** A tool call whose line holds no readable `timestamp` puts no time on any check. The row
  counts such calls as `undated_calls`.
- **a-run-on-another-host.** A run on another machine reads blind with its host. Its transcript is not on this machine.
  It is never named long, so it is never paused from here.
- **a-run-that-does-not-reach-an-easy-spot.** The stop order reaches the run at its next tool call (the run's
  PostToolUse hook). A run inside one long command sees it when the command ends. The pause sets no kill deadline.
- **a-run-with-no-item.** A run record with no item gets the stop order and no hold. The line says so.
- **go-on-for-a-run-that-no-carry-step-continues.** A run whose next act belongs to another launcher (the list lane's
  own count, a work bundle's restart, which a stop's void refuses) is not started again by `decide go-on`: the hold
  lifts, and the command says that no continuation of the run waited.

## PROMISES (each one is owed a check of the same name)

- **a-long-check-is-named.** A live mod run with `LONG_S` or more on one check is named, with the check, its minutes,
  the item, the run's last `PROGRESS:` note and its last message.
- **the-conductor-is-asked-once.** The tick writes one `LONG ON ONE CHECK:` line into the Conductor log and one Needs
  Conductor line, once for each run and check. The line asks the four questions: is the test sensible, defer it,
  re-examine it or replace it with a cheaper test, or raise it with him. A later tick does not write the same line again.
- **the-alarm-pauses-the-run.** In the same pass that writes the line, the tick sends the run a stop order at an easy
  spot through `control.stop` (the function of `pipe stop --at-easy-spot`), and writes a standing hold on the run's
  item (`item:<ID>`, `control.switch` with a standing rule, so it never ages out). The line says `PAUSED` and prints the
  decide command. A pause that could not be written says `NOT PAUSED` with its cause; the tick tries the pause again at
  each tick until it holds.
- **a-paused-run-is-not-relaunched.** While the hold stands, admission (`control.blocked`) refuses every launch of the
  item: the tick's builder or driver, the list lane's, a work bundle's continuation and `left_open_continue`'s carry
  step. Nothing lifts the hold by itself; only `run_peek.py decide` (or a hand `pipe on item:<ID>`) lifts it.
- **each-decision-does-what-it-says.** `run_peek.py decide <unit>:<check> go-on|defer|cheaper-test|end --why "..."`
  writes one Conductor record (`conductor_record.add`) and:
  `go-on`: withdraws a stop order that the run has not obeyed, lifts the hold, and kicks the continuation that waited
  for it (`left_open_continue.kick_waiting`: the session resumed under the one resume rule). The continuation's brief
  opens with the decision.
  `defer` and `cheaper-test`: as `go-on`, and the decision's order reaches the run: a live run as a warn order, a
  continuation in its first lines. `defer` sets the check aside for this run; `cheaper-test` replaces it with a cheaper
  test that decides the same bar, or its `cheaper_why`.
  `end`: voids the run by hand (`control.void`, so no stop carries it on), drops its waiting continuation, and lifts the
  hold. No run carries the work on.
- **a-second-alarm-pauses-again.** After `go-on`, `defer` or `cheaper-test`, another `LONG_S` on the same run and check
  writes a new line and pauses again. A continuation is a new run, and its own hour counts from its launch.
- **a-check-time-is-never-longer-than-the-run.** A check's time comes only from tool calls made at or after the run's
  launch (`at`). A run that resumes an older session holds that session's calls in its transcript; they put no time on
  any check. So the time of a check is at most the age of the run.
- **the-focus-lapses.** The time after `LAPSE_CALLS` calls that do not name the check is not put on that check.
- **bookkeeping-is-not-focus.** A call that names more than two checks, or claims an item, puts no time on any check.
- **a-check-ends-at-its-row.** The time after a check's row is not put on that check, so a run that passed a check
  and then waits is never long on it (2026-12-09: `LONG ON ONE CHECK` read 61 min on `sc_lake_endless`, which had
  passed in 23.6 s). A row of another run, or a row older than the call that last named the check, ends nothing. A
  later call that names the check starts its time again.
- **a-wait-is-not-a-long-check.** A run with no check in focus whose last check stopped gets `WAITS <n> min after
  <check>`, with how the check stopped (`row`, `lapse` or `bookkeeping`). The tick keeps the waits in its peek
  block and asks the Conductor nothing about them; `LONG ON ONE CHECK` is said only of a check with that much time.
- **a-blind-run-says-so.** A run whose transcript or test table cannot be read reads blind, with the cause. It is never
  a run with no long check.
- **the-tick-reads-its-own-runs.** The tick peeks only at the units of its own facts. It never lists every run record
  (2.1 s on `D:` for 1460 records, measured 2026-11-25), and a test tick never reads a real run.
- **one-run-never-stops-the-others.** A run whose look raises reads blind. The other runs are looked at.
- **the-peek-fails-quiet-in-the-tick.** A peek that raises writes `peek_error` into the tick's reading. It never costs
  the tick.
- **live-says-the-tick-runs-it.** `run_peek.py live` exits 0 only when the tick's reading holds a peek block younger
  than `FRESH_S` with no `peek_error`; 1 when it does not; 2 when the reading could not be read.
- **it-stops-only-at-its-alarm.** It launches nothing itself, kills nothing, and writes no rimflow note. Its one stop
  is the alarm's order at an easy spot; its one start is `decide`'s kick of a continuation that already waits.
- **a-transcript-is-read-line-by-line.** The peek reads a transcript one line at a time and keeps only its tool calls;
  it never holds the whole file. The tick reads each live run's transcript each minute, and a 49 MB transcript held
  whole peaked at 443 MB (tracemalloc, 2026-12-16).

## LIMITS

- `LONG_S` 3600 s: the item's title asks for a program that names a run with over an hour on one check. From 0.2.0 it
  is the point at which the run pauses for the Conductor's decision; it ends no work. Danger: a run spends hours on one
  check that a cheaper test could decide, and nobody decides (2026-12-16: 3 more hours on `sc_band_takes_heat_and_light`
  after the alarm; 2026-12-11: `sc_burn_line_walks` run 7 times at about 40 min while an offline model decided the same
  in under 2 min). Measured over 3 days of mod runs to 2026-11-25 (`LAPSE_CALLS` 10): 4 runs passed it, the largest
  `sc_barrage_perf` at 349 min in one ExplosiveKnockback visit. 169 `LONG ON ONE CHECK` lines stood in the Conductor
  log on 2026-12-16.
- `LAPSE_CALLS` 10: without a lapse, the 50 minutes of publishing after the last `sc_pawn_height` call of the FlowWorks
  visit-thirteen route run (2026-11-25) counted as work on that check (79 min against 30 min with the lapse).
- `FRESH_S` 900 s: the tick runs each 60 s. A peek block older than 15 ticks means that the tick does not run it.
