# Whole waste read: new_machinery_review.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 151.
Read all 173 lines (7,198 bytes) at origin/main `a9c50188556c29eb5c4cb518a54a826fb5073968` on
2026-12-16 at about 09:08 PST, by detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`46526178f3497436d2221ff5f2455d0258b253c6b8737275df1e0bc4db2a2256`.

## Before the read

The file exists on origin/main. Its newest commit is `1e4be6a2229a6c1989920fb885460cb225a6ae57` (2026-12-02).
The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1233` (2026-12-02), which is
before the rule date, so the read is owed. No reads/ report covered this file. The code_review flag shards
contain no record for this path.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
`codex_lane.py` → this module. Importers: `list_dispatch.py`, `work_router.py`, `codex_lane.py` (module import)
and `selftest_gemini_lane.py`. On the recurring paths, the callers use only `is_review`, `parse_title` and `PREFIX`.
These are pure string operations. `is_review` measured at 0.12 µs per call over 100,000 calls.
`brief_text` runs only when a blind-review ticket is launched (`list_dispatch.brief_text`, the Codex lane's
`gemini-review` hand). The ledger shards hold 59 occurrences of the review-title prefix in total, so this is a
rare launch path. `additions`/`read_additions` run only from the manual `file` command. A repo search found no
script or timer that calls it.

## Findings

- **`boundaries()` parses every boundary page for each brief: wasteful, listed (not significant).** Each
  `brief_text` call globs `design/specs/**/boundary.md` and calls `CRS.code_files` on every page:
  538 calls, measured with a counting wrapper, for a 2-path brief. Three runs took 0.659 s (cold), 0.177 s and 0.247 s.
  The cost falls on a rare launch path, below a second, next to a model run of minutes. A cache would
  add retained state that the measured saving does not justify. No fix was made.
- **Dead argument: polish, listed.** `file --maker` (line 153) is parsed and never read. It is hidden by
  `argparse.SUPPRESS` and kept as a compatibility command. A caller that still passes it would break if it were
  removed, and the read did not measure whether one exists, so it stays.
- **Stale comment in a caller: rot, polish, listed.** The comment at `src/RimMandrake/rimflow/codex_lane.py:64` names
  `new_machinery_review.file_review` as the writer of the `holds` check. No `file_review` function exists in
  this module. That file has its own queue position, so this read did not edit it.

No duplicate decider, unbounded growth or retired requirement met the method's evidence bar. `parse_title`
and `is_review` are the single deciders of the review-title form; `list_dispatch.py:3381` reuses `NMR.PREFIX`.

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_new_machinery_review.py`: ALL PASS (7), rc=0.

## NOT READ

The read did not measure how often the `rm-clone-return` timer reaches `codex_lane.py` and launches a review hand
(no systemd on macOS: COULD NOT LOOK). The `holds` and `read_additions` paths delegate to `fresh_reader.py`,
which was not read here. The file subcommand's git calls were not timed against a real commit set.
No daily savings are claimed.
