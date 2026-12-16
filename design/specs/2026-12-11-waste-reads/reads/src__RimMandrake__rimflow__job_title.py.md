# Whole waste read: job_title.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 167.
Read all 116 lines of `src/RimMandrake/rimflow/job_title.py` at origin/main
`ed92c4245b4f9bf170927268e17d3dfe3dc3eca4` on 2026-12-16 (Work Desktop, detached worker w5).
Source SHA256: `d7c1b3968ec6e68a8da7461a798082b65bf3d053919b5bdc9e9f32f05f25d7f2`.

## Before the read

No reads/ report covered this file. The only code_review record is the flag
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-04, same sha256: "The trailing hyphen took long
folder prefixes over the 60-character boundary."); no clean record of this source path is dated after 2026-12-11,
so the read was owed. The flag stays as it is; this read does not clear it. Newest source commit: `c5f6c391f1`.

## Recurring callers

39 call sites outside the file and its selftest use `title_args`, `folder_prefix`, `title` or the `name` verb
(grep over `src`, `.claude`, `chronicle`). Timer-reachable callers: `role_launch.py` and `detached_helper.py`
import it at module level (`import job_title as JT`); each call happens once per model job start, not per timer tick.
No systemd/timer unit names the file directly.

## Measured findings

- **Repair path walks the whole stack with source context, polish.** `_caller` calls `inspect.stack()`, which reads
  source lines for every frame. Measured on this Mac (200 and 50 calls, stderr captured): a good title costs
  1.1 µs per call; a repaired title costs 358–517 µs at shallow depth and 6,604 µs with 30 extra frames.
  The path runs only when a caller passes a bad title, once per model job start; a model job takes seconds to
  minutes, so the cost is below 0.1% of the launch. Not on a per-tick path: not significant. A smaller form
  (`inspect.stack(0)` or `sys._getframe` walk) would cut it; not made, because it saves nothing that matters.
- **Wasteful work, growth, dead code, two deciders, gone requirement:** none found. The module holds no state and
  writes nothing except one stderr NOTE line per repair. `faults` is the one decider of the title rule;
  `launch_permissions.py` `title_scan` checks that callers use the door and does not redecide the rule.
  Every public function (`words`, `faults`, `repair`, `title`, `title_args`, `folder_prefix`, `main`) has a caller.
  `FOLDER_MAX` names its danger (255-byte name component) in place.

## Tests

`python3 src/RimMandrake/rimflow/selftest_job_title.py`: GREEN, 0 failed (before; no code changed, so no after run).

## Not read

How often the repair path fires in live launches: NOT READ (no `job_title: NOTE` line found under `Transient/`
on this Mac; journald stderr of Linux units is not reachable from macOS, so COULD NOT LOOK, not zero).
The callers' own code was not read beyond their import and call lines.
