# RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG

## spec

The Maturation Pipeline tick (`python3 src/RimMandrake/rimflow/maturation_dispatch.py tick`,
`rm-maturation-dispatch.timer`) runs in a cgroup with a 1 GB memory limit. Measured by the Conductor at 7:27 AM PST
2026-11-28: `src/RimMandrake/rimflow/acceptance/tick_peak_accept.py` exits 1; each of the newest 20 ticks reached
1024 MB. The earlier fix (`RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN`, ad01a96706) held
at 794 MB on 2026-11-24.

1. Measure what holds the tick's memory now, on the real state, in a dry mode. Name the top holders and what grew.
2. Fix the growth at its cause, test first. Do not raise the memory limit.
3. Close with a live promise that reads the tick's memory peak, not only the page's age.
4. Record a class guard: a test that fails on the old code when the tick's memory grows with the size of its records.

## criteria

- `tick_peak_accept.py` holds on three real ticks after the fix.
- A selftest shows that the peak does not grow with the size of the records; it is red on the present code.

## verify

Acceptance test: `python3 src/RimMandrake/rimflow/acceptance/tick_peak_accept.py` (exit 1 on 2026-11-28 7:27 AM PST,
expected exit 0 after the fix), and the new selftest of the record-size class (red before, green after).

## refs

file: src/RimMandrake/rimflow/maturation_dispatch.py
file: src/RimMandrake/rimflow/acceptance/tick_peak_accept.py
file: src/RimMandrake/Utils/ops_watch.py
