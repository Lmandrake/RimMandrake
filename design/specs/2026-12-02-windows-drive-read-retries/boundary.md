# Windows drive read retries

Code: shared retry in `src/RimMandrake/rimflow/enomem_read.py`,
Dispatcher state in `src/RimMandrake/rimflow/doorbell.py`, `src/RimMandrake/rimflow/maturation_dispatch.py`
and `src/RimMandrake/rimflow/list_dispatch.py`, Designer sweep in `src/RimMandrake/rimflow/role_launch.py`
and `src/RimMandrake/rimflow/designer_stage.py`, detached records in `src/RimMandrake/rimflow/detached_helper.py`
and `src/RimMandrake/rimflow/maturation_read_cache.py`, Dispatcher journal in
`src/RimMandrake/rimflow/maturation_autonomy.py` and `src/RimMandrake/Utils/restart_reconcile.py`,
and Operations state and journal in `src/RimMandrake/Utils/ops_watch.py`.

## ACCEPTS

A read with no external side effects. A buffered file read starts on a new stream each time.
A journal scan starts with an empty result each time or retries an unbuffered read in place.

## LIMITS

Three retries per read, after 0.5, 1 and 2 seconds. The waits let short 9p allocation failures
clear, as in the 2026-12-02 Designer sweep incident. The cap lets an ongoing allocation failure
reach the caller instead of keeping that read in a loop. An uninterrupted read has no wait.

## DOES NOT SURVIVE

An allocation failure that lasts through every attempt. Each caller keeps its own unreadable-file
result, such as a refused state, an unreadable detached record or a blind sweep.

## PROMISES

- **dispatcher-state-recovers:** A transient ENOMEM when opening or reading the dispatcher state
  returns its recorded state. Lasting ENOMEM and malformed JSON keep the existing failure policy.
- **dispatcher-journal-recovers:** A transient ENOMEM during a journal read yields the recorded
  entries once each, including an entry already seen when a buffered read fails.
- **concept-sweep-recovers-without-an-alarm:** The sweep reads past transient ENOMEM and clears
  any blind-tick count. If its reads stay blind, the first blind tick is silent, the second
  alarms once and a successful sweep resets the count.
- **detached-records-recover:** ENOMEM on a record-folder listing or on a record read can recover
  within the call. A persistently unreadable record still reaches the caller's unreadable path.
