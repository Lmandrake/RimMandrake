# Timer job cost lines, boundary 0.1.0

Code: `src/RimMandrake/Utils/timer_cost.py`, the timer cost point in
`src/RimMandrake/Utils/ops_watch.py` and its rule in `src/RimMandrake/Utils/ops_watch_rules.json`.
Test: `src/RimMandrake/Utils/selftest_timer_cost.py`.
Item: RIMMANDRAKE_BUILD_THE_COST_LINE_FOR_EACH_TIMER_JOB_RECORD.

Each service exit hook reads its own systemd unit and cgroup before systemd discards the counters.
Wall time covers activation through the exit hook, including pre-start commands and cleanup before the hook.
CPU seconds and peak memory bytes cover the whole service cgroup, including children. The hook's small cost
up to the counter read is included. Records carry the host, boot, invocation, service result and stated line.
The shipped line uses the service's TimeoutStartUSec and MemoryMax; infinity means no stated limit.
A service can state a cost line with Environment='RM_TIMER_COST_LINE={"wall_s":60,"cpu_s":30,"peak_memory_bytes":104857600}' .
Only supplied members override the unit's line. No CPU limit is invented for a service that states none.
A strictly larger reading breaches; equality passes. This monitor never kills a job or changes its exit status.
Enforced by: `src/RimMandrake/Utils/timer_cost.py`.

Records live in ~/.local/state/rimmandrake/timer_cost/runs.sqlite3 (RM_TIMER_COST_DIR overrides for tests).
The indexed SQLite store preserves each invocation, without reading the entire history at each exit or sense pass.
A breach stays pending through later good runs until `timer_cost.py acknowledge SERVICE` acknowledges it.
Operations reads local pending breaches and the configured remote hosts through the existing load-watch host doors
as timers.cost_over_line and raises OPS_TIMER_COST_OVER_LINE. Scratch Operations passes never contact a remote host.
The alarm names the service, observed values, stated lines, and the acknowledgement command.
Installation uses `ops_clocks.py install` for the four shipped cost drop-ins. Prefix drop-ins cover rm-* and
testq-* services; account-plan and timer-guard have exact drop-ins. Non-timer services are ignored.
Enforced by: `src/RimMandrake/Utils/selftest_timer_cost.py` and `src/RimMandrake/Utils/ops_watch.py`.

Offline simulation: yes. Real temporary cgroup-shaped files and SQLite stores decide recording and alarms;
systemctl output is stood in. A temporary systemd service can decide the real exit hook separately.

## ACCEPTS

- Linux cgroup v2, user systemd with InvocationID, TriggeredBy, CPUUsageNSec and MemoryPeak properties.
- Project services activated by timers, including failed runs. A service with several ExecStart commands is one run.
- Numeric positive optional line members, null to leave a metric without a limit.

## DOES NOT SURVIVE

- A killed exit hook, full disk, absent cgroup counters and absent systemd counters, or systemd unavailable.
  The hook prints the failure; it does not turn it into a measured zero or fail the job.
- A service with no activation (a skipped condition), or a non-project timer, has no record.
- A job still running has no final cost record. The exit recorder leaves running jobs to systemd hang guards.

## PROMISES

- **records-each-run.** Distinct invocations retain wall seconds, total CPU seconds, cgroup peak bytes, result and line;
  repeated delivery of one invocation records it once, and non-timer services write nothing.
- **own-line-decides.** Every metric strictly above its own stated line creates a pending breach. Equal and lower
  readings and metrics with no line do not breach. One job's line never decides another job.
- **kernel-ceiling-touch-is-not-a-breach.** A peak within 1% above a line taken from the service's MemoryMax, on a run
  that ended `success`, is not a breach (reclaimable page cache peaks a few KB past the ceiling; the danger the line
  guards is an OOM kill). An OOM-killed run, a clear overshoot, and a line the service states in RM_TIMER_COST_LINE
  stay exact. Evidence: rm-ops-census 2026-12-16, peak 2147672064 on MemoryMax=2G, result success.
- **breaches-reach-operations.** A breach remains visible after a later good run, reaches the Operations alarm rule,
  and acknowledgement clears only the named service's pending breaches.
- **missing-is-not-zero.** Missing counters fail the reading, while genuine zero CPU is recorded as zero.
- **hooks-cover-timer-jobs.** The shipped drop-ins enable CPU and memory accounting and call the exit recorder;
  their prefixes cover every shipped timer's service, including an explicit Unit= target.

- **fleet-breaches-reach-operations.** A live Operations reading includes each configured remote host's pending
  breaches and host name; a scratch reading sends no ssh. An unreadable host is named rather than counted as clear.

## LIFE CYCLES

A timer invocation exits -> immutable run row and, when over line, pending breach.
Pending breach -> acknowledged by the service acknowledgement command. Later good runs retain pending breaches.

## LIMITS

The cost lines are the job's existing hang and memory guards, with their dangers and evidence in its service file.
Optional cost lines are explicit service declarations; no fleet-wide performance threshold is added.
