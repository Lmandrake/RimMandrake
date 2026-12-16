# Owed pipeline waste reads

Queue construction: `RIMMANDRAKE_BUILD_THE_QUEUE_OF_OWED_WASTE_READS_FOR_PIPELINE`.
Open read backlog: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.
The ordered records are in [queue.json](queue.json), measured at origin/main `d0c6f27930fb8ff8ab201e7f091208d981e87b30`.

The census contains 450 existing pipeline source files with a clean review or flag dated before
2026-12-11 in America/Los_Angeles. Of these, 85 have a later read and 365 still owe the waste-and-rot
read. The queue retains 174 flagged files; 187 entries have static timer reachability evidence.
Each entry holds its byte and line counts, the older review's shard and line, its flag state, and its timer chain.

## Scope and order

Pipeline membership comes from the checked-in `pipeline_tests.d/pipeline_files` globs. Source includes Python,
shell, PowerShell, C# and extensionless scripts, including the root `acct`, `door`, `pipe` and `tweak` commands. Rule prose,
configuration, generated records and data are outside this code-read queue. Deleted files incur no read.
A clean read after the rule date settles this one historical read even if the source later changed. A later flag
alone does not settle it. The completed records also include the whole standard scans and the measured whole reads
of `ops_watch.py` and `list_dispatch.py`; each cites its evidence. A scan marked incomplete is not completion.

The JSON positions put maturation.py first if its historical read is still owed, then timer-reachable files first,
then larger files first by bytes, with path as the tie breaker. Timer chains are static may-run paths from checked-in
`.timer` and `.service` files through imports and script references, including metronome phase commands.
Timer chains identify a possible recurring caller. Enabled timers and executed branches were not measured.

## maturation.py

The later evidence changes the original first-read instruction. The December 12 standard scan reports a whole
9,335-line read of `src/RimMandrake/rimflow/maturation.py`:
[whole-read record](../2026-12-12-standard-scan/findings/src__RimMandrake__rimflow__maturation.py.json).
The scan prompt requires the whole program and the waste-and-rot method. This read is in the completed list,
so the old dispatcher-worker wait creates no remaining read. `maturation_dispatch.py` also has a whole scan.

## Use of the dated queue

The open read backlog carries the outstanding work. A reader first runs the stop hook and checks current origin/main, newer review evidence and file ownership.
The next read takes the first still-owed entry whose file has no live worker. The date-stamped
queue grants no file lock. A whole read records its result and any measured findings on the backlog line. A FLAG
from the older review does not exclude this one waste read. The review method remains
`src/RimMandrake/rimflow/roles/code_review.md`. No review process or timer was installed by queue construction.
Enforcement: none, this is a dated work record; existing stop, ownership and review commands govern each read.

## Verification

The job's acceptance check failed before `queue.json` existed. The acceptance check reconstructed the source cohort from the
recorded git revision and checked every row, completion record, flag, timer chain, size and position. Four corrupt
queues were rejected: losing flagged debt, reversing priority, inventing a completion and duplicating a read.
The check leaves completed whole reads out, including maturation.py, and preserves the remaining flagged reads.
Only queue records and ledger entries changed; pipeline source and runtime configuration did not change.
