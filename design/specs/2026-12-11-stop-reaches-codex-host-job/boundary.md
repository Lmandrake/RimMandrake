# Writing stops reach host jobs

Code: `src/RimMandrake/rimflow/control.py`.
Tests: `src/RimMandrake/rimflow/selftest_stop_reaches_codex_host_job.py`.
Item: `RIMMANDRAKE_FIX_PIPE_STOP_MISSES_CODEX_JOB_ON_STEVEDESKTOP`.

## ACCEPTS

- A writing stop for a unit name, including Codex host, lane and whole jobs and Gemini whole jobs.
  The unit may be registered only in the other host's control store.
- The existing SSH stop relay from `src/RimMandrake/rimflow/run_host.py`.

## DOES NOT SURVIVE

- An unreachable host or an unreadable control store. The relay reports failure rather than claiming delivery.
- A job that makes no further hook calls. A writing stop reaches the next hook call; the relay cannot make a job obey.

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

## Work plan

Offline simulation: yes. Two temporary control stores and the real stop and hook commands decide host delivery.
The tests replace SSH and the escalation timer launcher; they start no model, game or systemd unit.

1. Reproduce the missed relay with a job registered only in SteveDesktop's store.
2. Book writing stops only for registered runs. Use a local admission as evidence of local ownership for jobs without detached records.
3. Check both writing modes, local delivery, missing jobs and unreachable hosts with recovery.
4. Publish the change, obtain an independent fresh read, and close the ticket with the passing acceptance command.
