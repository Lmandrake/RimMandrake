# Whole waste read: conductor_measure.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 272.
Read all 265 lines (11,990 bytes) at origin/main `956716fea0f0afe160a236901030c160a512e579` on
2026-12-16 (11:05 PST), by detached waste worker w9 on the Work Desktop. Source SHA256:
`cc8c7110b869a070a90ba1e675417dcbc49a93874337e452d924a31dfd9fc9e9`; newest source commit
`8ffdbc2ded05d7aec16c20c788a0773118e5353c`.

## Before the read

`git pull --rebase` succeeded; the file exists. No `reads/` report covered it. The older review record is the
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:397` (2026-12-05, Pacific day bounds); that flag
remains debt and this historical waste read neither clears it nor declares the component CLEAN. No clean record
dated after 2026-12-11 names this source (the 2026-12-05 `OUTSIDE_REVIEWER.jsonl:2537` record is for its
pipeline_files membership JSON).

## Recurring callers

None. The queue's static timer chain is empty, and a search of `src/`, `infrastructure/agents/`, `skills/`,
`.claude/` and `src/RimMandrake/rimflow/roles/` for `conductor_measure` found only: the selftest
`selftest_pipeline_stops.py` (import and two subprocess runs), a pointer line in the docstring of
`pipeline_stops.py:10`, its test-map JSON, its pipeline_files JSON and its boundary page
`design/specs/2026-12-04-pipeline-stops/boundary.md`. It is a by-hand measurement command; by the method,
waste here is polish, not a Problem.

## Findings

- **Store reads, no finding.** Counted in source: `kinds`/`needs` read the Conductor log once (`_read_log`) and
  parse it once; `windows` opens each transcript once, skips files whose mtime is before `--since`, and keeps
  only per-window scalars plus the timestamp and context lists of the range. No subprocess per item; no value
  recomputed in a loop beyond `SR._queued_as_user` per record, which is per-record work.
- **Whole log held in memory, polish.** `_read_log` holds the whole log as a list of lines before parsing
  (`readlines`), where streaming the file into `entries` would hold one line. Not on any timer/landing/launch/loop
  path, so polish. Log size: COULD NOT LOOK (the default `/mnt/d/ClaudeWork/rimmandrake/conductor/log.md` is a WSL
  path; this Mac has no `/mnt/d`).
- **Unused per-subcommand arguments, polish.** Every subcommand gets both `--log` and `--dir`; `windows` never
  reads `--log` and `kinds`/`needs` never read `--dir` (source: `main` loop over the three names). Harmless help
  noise; no caller passes them, so not dead code of consequence.
- **Growth with no bound: none.** The program writes nothing.
- **Duplicate decider: none found.** Human-input classification is delegated to `seat_restart`
  (`_queued_as_user`, `_is_input`, `_is_human_input`, `peer_names`), not re-implemented.
- **Stale requirement: none proven.** The default log and transcript paths are WSL/Linux paths
  (`/mnt/d/...`, `~/.claude/projects/-home-mandrake-rm-bench`); both are env-overridable and the Linux bench is
  still a live seat host per the job handoff, so no retirement line was found to quote.

No code changed.

## Tests

`python3 src/RimMandrake/rimflow/selftest_pipeline_stops.py`: ALL PASS (rc 0) on this Mac at the read sha. No
fix, so no after-run was owed.

## NOT READ

The real Conductor log and real Conductor window transcripts (not present on this Mac): sizes, run time and peak
memory of a real `windows` run are COULD NOT LOOK. `seat_restart.py` internals were read only for `peer_names`.
