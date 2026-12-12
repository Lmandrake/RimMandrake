# Easy-spot stop delivery

Code: `src/RimMandrake/rimflow/control.py`, `src/RimMandrake/rimflow/run_host.py`.
Tests: `src/RimMandrake/rimflow/selftest_easy_spot_stop_reaches_run.py`.
Host job tests: `src/RimMandrake/rimflow/selftest_stop_reaches_codex_host_job.py`.
Item: `RIMMANDRAKE_DELIVER_EASY_SPOT_STOP_TWO_RUNS_NEVER_SAW_IT`.
Host job item: `RIMMANDRAKE_FIX_PIPE_STOP_MISSES_CODEX_JOB_ON_STEVEDESKTOP`.

## ACCEPTS

- A writing stop for a unit name, including Codex host, lane and whole jobs and Gemini whole jobs.
  The unit may be registered only in the other host's control store.
- Existing stop rows, including a row with no run ID from a stop written on the wrong host.

## DOES NOT SURVIVE

- An unreachable host or a control store that cannot be read. A failed stop relay reports that it could not deliver.
  An unreadable run cannot prove an end.
- A run that makes no more tool calls cannot receive the hook message. An easy-spot order asks the run to write its
  checkpoint and end its turn.

## PROMISES

- **a-writing-stop-reaches-the-codex-host-job.** A named writing stop on Archmagi reaches a job registered only
  on SteveDesktop. The real host hook delivers the reason and item and records receipt. No unbound local stop row
  claims delivery. Both writing modes preserve the end instruction, deadline and idempotency key; `unit:` and
  `.service` names reach the same job.
- **a-local-job-keeps-its-stop-local.** A job registered locally receives its stop without a peer stop.
- **an-unreachable-host-reports-failure-without-a-stranded-order.** A transport failure reports delivery unknown
  without writing an unbound local order. A retry with the same key after recovery delivers the order.
- **a-missing-job-reports-failure-without-an-order.** A unit absent from both stores reports failure and creates
  no stop row.
- **a-remote-stop-reaches-the-next-tool-call.** An Archmagi stop for a detached unit with no record there reaches the
  SteveDesktop store. The next PostToolUse hook gives the unit the stop order, names its item and asks it to write
  where it is. The host store records that the hook saw the order.
- **an-ended-run-reports-an-unseen-order.** `pipe show --all` reports “the run ended before it saw the order” for a
  writing stop with no hook receipt when the run has ended. A stop booked after the run's end reads as ended.
  An old row on the wrong host also reads as ended when the unit has an end receipt on its own host.
- **a-state-reading-hides-an-order-on-an-ended-run.** `pipe show` (also read by `./now` and the state block of the
  run-end wake) prints a stop order only while the order can still act: the run is live, or its end is not yet known.
  An order on an ended run stays in the store and leaves the printed state. One line `stop orders kept, not shown: N on
  ended runs (./pipe show --all prints each)` says how many; no such line prints when N is 0. A store with many ended
  orders and one live order prints one `stop order` line.
- **a-warn-order-on-a-run-ended-elsewhere-reads-as-ended.** A `warn` order with no run ID, whose detached unit has an
  end receipt on another host, reads as ended (counted, not shown), not `pending (seen not yet)`. The end receipt is read
  for `warn` orders as for the other modes. A `warn` order whose unit shows no end stays on the reading.
- **a-relay-with-no-run-fails.** When both stores lack the detached unit, the command reports that there is no run
  and returns failure.
- **a-reason-starting-with-dashes-reaches-the-host.** A reason beginning with `--` arrives as the reason text and
  the hook hands it to the run.

## Work plan

Offline simulation: yes. Two temporary control stores and the real stop and hook commands decide host delivery.
The tests replace SSH and the escalation timer launcher; they start no model, game or systemd unit.

1. Read both hosts' control rows for the reported units and trace the tool hook and stop command.
2. Reproduce the missed relay and the stale status against the current code with two isolated control stores. Use
   the real hook command so the test checks the handoff text and receipt without starting a model.
3. Relay writing stops to the host that can book them. Read terminal run receipts when displaying unseen orders.
4. Run the control and host checks, obtain one independent read, publish the finished change and record its SHA.

## Incident evidence

Archmagi recorded `ct_000570` without a run ID. SteveDesktop recorded the matching run and its end, with no stop
row. When Archmagi could not find a detached run locally, the command inserted an unbound order and counted it
as local work. That skipped the relay. The pushed JSON copy carries settings, holds and switches. The hook reads
the host's SQLite store, which holds the host's run and stop rows.

For FlowWorks, `ct_000500` reached the hook. The report-card retry `ct_000501` arrived about eight seconds after
the run's end and booked a new pending row. The end receipt could not settle that later row.

The two-store fixture reproduced the silent hook and the stale pending status on the original code.
