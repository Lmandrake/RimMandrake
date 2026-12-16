# Whole waste read: pre_design_concepts.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 121.
Read all 257 lines (12,020 bytes) at origin/main `4f846acc93797b03e70a5f36b9804da85ceae70c` on
2026-12-16 at about 08:40 PST, on the Work Desktop (macOS), by detached waste worker w9. Source SHA256:
`bcbd15c07c7027a08f33167021bfed3593d2f5bcfabc15eba214a17d3525e492`.

## Before the read

`git pull --rebase` succeeded and the source matched origin/main. The source's newest commit was
`f8546cee1b56f1619d3c12f0c22724e4caaf183c`. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-05, cleanCount 2). That record is older than
2026-12-11, so the read was still owed. No reads/ report covered the file. The queue row marks the file not flagged.

## Recurring callers

- `rm-crystallize.timer` (`OnCalendar=*-*-* 05:40:00`, once a day) runs `crystallize_weekly.py tick --apply`.
  `concepts_card` there calls `sweep` once for each tick.
- `rm-maturation-page.timer` (`OnUnitInactiveSec=15min`) runs `maturation_now.py`. `gather` calls
  `read_concepts` once for each page build, and `read_concepts` calls `read_store` once.
- The queue's static chain `rm-clone-return.timer` → `detached_helper.py` → `brief_commands.py` → `maturation.py` →
  `maturation_now.py` also reaches `read_store`.
- `list`, `check`, `due` and `offered` are hand commands: polish class by the method.

## Measurements

Taken in this clone against the live store `design/pre_design_concepts/` (13 entries, 11 concept files, 252 KB on
disk). The measuring script wraps `builtins.open` and counts calls, and `time.perf_counter` gives the wall time.

- `read_store`: 11 opens, 11 unique paths (each concept file read once), 4.49 ms, 6 waiting and 5 gone, 0 faults.
- `sweep --apply`, first run of the ISO week (writes the card line): 14 opens (11 concept files, the reading
  `last_sweep.json`, `log.md` and the `.tmp` file), 2.04 ms, 482 bytes appended to `log.md`.
- `sweep --apply`, second run in the same week: 13 opens, 8.35 ms, act `none: the card line of 2026W51 is written`.
  The store is still read whole, but the reading holds `count` and `why` for each run.
- `python3 -X importtime`: 13.1 ms cumulative import, 1.6 ms of that for `time_budget`.
- `conductor_dir` starts one `python3 agent_storage.py` subprocess only for the `sweep` CLI verb. The daily tick
  passes its own conductor folder and does not call `conductor_dir`.

## Findings

No significant finding. Each item below has its count; none is a Problem.

- **Store read whole on a same-week sweep, wasteful, polish.** On the six of every seven daily ticks with the card
  line already written, `sweep` still parses 11 files (8.35 ms, measured). The reading records the count and the cause
  of an unreadable store on each tick, so the read is part of the answer. The cost is a few ms a day.
- **Concept bodies held in memory, wasteful, polish.** `parse` keeps each file's whole text in `body`: 217,754 bytes
  for one `read_store`. The only reader of `body` is `selftest_pre_design_concepts.py:92`. The memory is released when
  the call ends, once for each 15-minute page build. Dropping the field would change what the selftest reads, so no
  fix was made.
- **Growth with no bound: none.** `sweep` appends to `<conductor>/log.md` at most once for each ISO week (482 bytes
  measured) and never reads `log.md`. `last_sweep.json` is replaced whole on each run. `## Offers` grows by one line for
  each hand `offered` call. Nothing is both appended on a timer and read whole.
- **Dead code: none found.** Each function has a caller: `parse`, `is_concept_file`, `read_store`, `due`, `line_of`,
  `find`, `set_offered`, `conductor_dir`, `sweep` and `main` (found with grep over `src`). The loop
  `for f in ("Added",)` has one member, and that is a style point only.
- **Two deciders of one fact: none found.** `main` strips a blank `--answer` and refuses it, and `set_offered` does
  the same with `ValueError`. Both give the same answer for every input, so this is a guard, not a second decider.
- **Stale requirement: none found.**

## Tests

Before and after (no code changed): `python3 src/RimMandrake/Utils/selftest_pre_design_concepts.py` gave `ALL 6 PASS`
(rc 0). `python3 src/RimMandrake/Utils/selftest_crystallize_weekly.py` gave `PASS` (rc 0).

## NOT READ

- The live timers on SteveDesktop: COULD NOT LOOK from macOS (no systemd). Whether they are enabled and how often they
  fire were not measured; the cadences above are read from the unit files.
- The real conductor `log.md` and `last_sweep.json` under the agent storage root on the Linux host were not measured.
  The 482 bytes for each week come from a temp folder.
- `maturation_now.py` and `crystallize_weekly.py` themselves are outside this read; each has its own queue entry.
