# Whole waste read: work_starters.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 200.
Read all 734 lines (42,442 bytes) at origin/main `9a5fac5a89e4e50311341f3953c5a418ff35fce8` on 2026-12-16
(origin/main `b040665065` at landing time; neither file changed between them). Source SHA256 before the
repair: `bdb320af5b2211442e987d6f7ff1a2958c0ac591086d16ea82468b0dd5e6a58c`. Detached waste worker w10, BENCH seat, Work Desktop (macOS).

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:285`, dated 2026-12-01. That is before the 2026-12-11 rule date, so this read was owed.
The later flags at `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:46` and
`flags/BENCH.jsonl:476` (2026-12-06) remain debt. This waste read neither clears them nor declares the file CLEAN.

## Recurring callers

- **Landing path.** `./publish` runs `rimflow/selftest_control_settings.py` (60 s budget) when a landing touches one of its
  inputs. Those inputs include `src/RimMandrake/rimflow/*.py` (an fnmatch glob that crosses `/`), so almost every rimflow
  landing runs it. Its starter test runs `selftest_work_starters_census.py` whole, and that selftest builds one full
  `Graph` and runs the census eight times on overlays.
- `rimflow/codex_starters.py` imports `Graph` for its own census, and `selftest_codex_starters.py` runs it.
- No `.timer` or `.service` file in `src/RimMandrake/Utils/systemd` or `infrastructure/` names either census
  (grep, 0 hits). `census`, `show` and `starts` are also person-run verbs.

## Measured findings

All runs were on this Mac under a load average of about 15. Wall times are noisy, so the CPU figures are `time.process_time`.

- **Each parsed file read from disk twice, wasteful, fixed.** `start_calls` read each file's text to test the
  start hints, and `Graph.mod` then read the same file again to parse it. In one census, 2,002 `open` calls hit 1,482 files,
  and 520 files (every parsed one) were read twice. Two changes fix it. `Graph.text` returns a parsed module's held
  source, and `start_calls` hands the text it read to `Graph.mod(rel, src)`. After the repair the census makes 1,482
  reads and reads 0 files twice. `t_each_file_is_read_from_disk_once` failed on the old code (40 of 40 sampled files read
  more than once) and passes on the new. The saving is small: 520 rereads cost 0.11 s.
- **A module's whole source split again for each function, wasteful, fixed.** `_named_in` called
  `ast.get_source_segment` for each function that a loader names. That call splits the whole module source into lines
  on every call, which made 2,024 calls over 216 modules (90 calls for the largest module). Those calls cost 2.04 s CPU of a
  12.4–12.8 s census. Now `Mod.lines()` splits each module once, with the same line-end rule (`\r\n`, `\r`, `\n` only).
  `_segment` then slices the module's lines as `get_source_segment` does. The same 2,024 segments now cost 0.10 s.
  `t_a_module_source_is_split_once_for_its_names` failed on the old code (no single split exists) and passes on the new.
  It also checks that the names found equal those from `get_source_segment` on a probe with a form feed, a class
  method and a multi-line expression.
- **Result.** Whole census CPU: old 12.43 / 12.79 / 12.64 s, new 10.38 / 11.35 / 11.00 s (three runs each, alternating).
  On the real tree, old and new produce the same 0 faults, the same 2,024 name sets and the same 6,338 edge sets.

## Listed, not fixed

- **Peak memory, wasteful, listed.** `/usr/bin/time -l python3 work_starters.py census` peaked at about 1.03 GB RSS
  (1,035,419,648 bytes before, 1,064,828,928 after; the difference is noise and the held lines). The graph keeps the AST of all 520
  parsed modules for the whole run, because `reach` and `start_calls` revisit them. A smaller peak needs a different graph
  design, for example edges kept and trees dropped after each module, and the overlay and `share=` rules of the selftest
  depend on the held trees. That is not a small fix, so this read does not make it. Its daily cost on the landing path
  is not measured: NOT READ.
- **Start-hint prefilter, polish.** 349 of the 1,482 files hold a hint, and 205 of them hold only the word `launch`, so
  about 59% of the parses that the prefilter allows answer only that word. Narrowing the hint changes what the check
  reads, so this read reports it and makes no change.

## Other categories

- Growth with no bound: none. The census writes nothing.
- Dead code: none found. `show` and `starts` are documented verbs. The `share=` path is used by both selftests.
  `_target` has three call sites.
- Two deciders of one fact: none found. The selftest's `start_calls` cache wraps the real function and decides nothing itself.
- A requirement that is gone: none found. Every NOT_STARTERS entry is checked live by the census itself, which goes red when an entry is stale.

## Tests

- `python3 src/RimMandrake/rimflow/selftest_work_starters_census.py`: before 7/7 PASS, with the two new tests on the
  old code 7/9 (both new tests FAIL), after 9/9 PASS.
- `python3 src/RimMandrake/rimflow/selftest_codex_starters.py`: after, 0 FAIL.
- `python3 src/RimMandrake/rimflow/selftest_start_check.py`: after, 9 of 9 pass.
- `selftest_control_settings.py` was not run whole here. It runs at `./publish` for these inputs.

## NOT READ

- The landing path's real frequency, and so the daily seconds saved: not measured.
- Linux/Archmagi timing: COULD NOT LOOK from this Mac. The figures above are macOS only.
- The census's blind spots (dynamic dispatch, getattr) were not re-audited. They are stated on the page and are outside a waste read.
