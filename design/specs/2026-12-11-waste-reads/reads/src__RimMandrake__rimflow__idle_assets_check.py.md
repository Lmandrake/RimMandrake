# Whole waste read: idle_assets_check.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 50.
Read all 753 lines (34,858 bytes) at origin/main `107ae32d05f4e789e6eb7abe4e46c813ccbf0578` on 2026-12-16,
by detached waste worker w8 on the Work Desktop (macOS). Source SHA256 before the fix:
`43121b8b50ab4a58f2cb17365370ed40006123eac7859a9fad98a0cbd6ea8006`; after:
`929ec8a9656545a1083e1e60b1840a360ef556490744d9316d323eff5ac7e1cb`.

## Before the read

The older record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:464` (2026-12-06). No reads/
report and no clean code_review record for this source dated after 2026-12-11 existed. The flag remains debt; this
historical waste read neither clears the flag nor declares the component CLEAN. The source's newest commit was
`1d6e8cef28` (2026-12-15).

## Recurring callers

- `src/RimMandrake/Utils/systemd/rm-idle-assets.timer` → `rm-idle-assets.service` → `idle_assets_check.py tick`,
  every 30 minutes: the whole `read_sources` + `findings` path runs on every firing.
- The queue's static chain `rm-clone-return.timer` → `detached_helper.py` → `run_end_wake.py` names this file;
  `run_end_wake.py` only names it in comments and text, it imports nothing from it.
- `seat_restart.py wake` (`_wake_idle`) calls `wake_line`, which reads only `state.json`.

## Measured findings

- **Repeated git processes for readiness lists, wasteful, fixed.** Each control-off mod's `readiness` answer goes
  through `pipe_off_end.check` → `newest_readiness`, which starts one `git status` and one `git log` for every list
  file of a mod with two or more lists. On the live store of this clone (13 control-off mods), one reading started
  20 git processes; `list_dispatch.readiness_texts` already primes these times with one status and one log
  (`pipe_off_end.prime_git_times`). `read_sources` now primes the lists of every control-off mod the same way. One
  live reading here: 20 → 4 git processes, 2.84 s → 1.90 s wall, and identical verdict lines (SHA256 prefix
  `8c8e4832dda4da9e`, 10 lines, the load line excluded because it moves between runs). The new test
  `t_readiness_git_times_are_read_once_per_reading` (three mods, two committed lists each) failed on the old code
  with 12 git processes and passes on the new with 2, with the same three answers. Its promise is on the page
  `design/specs/2026-12-05-idle-assets-wake/boundary.md` (`boundary_check.py`: 13 of 13 covered).
  At 48 firings a day this is about 768 fewer git processes a day on a store like this one [guess ~70%: the
  timer runs on Archmagi, whose count of control-off mods with several lists was not read].

## Polish, not fixed

- `_ticket_is_mod_build` and `_is_stage_build_ticket` each build the same mod-title regex; they decide different
  facts, so this is repeated code, not two deciders of one fact.
- `_whole_jobs` filters to running rows and `_parse_whole_jobs` filters them again; a pass over a few rows.

No growth finding: `state.json` keeps one entry per current finding (cleared when absent from a reading whose
sources were all read) and one last reading. No dead code, retired requirement or second decider met the evidence bar.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_idle_assets_check.py` ALL PASS (16). After: ALL PASS (17).
`python3 src/RimMandrake/rimflow/selftest_pipe_off_end.py` ALL PASS (12) after.

## NOT READ

- `lane`, `maturation` and `whole_jobs` sources read Blind on macOS (Linux paths, and whole jobs use Archmagi or
  SteveDesktop): their reader cost on the timer's host is COULD NOT LOOK. The `world` reader (the ledger, 1.42 s
  here) is shared work that `fleet_mods.ledger` owns and was not audited in this read.
- No systemd on this machine: the timer's enabled state and its measured run time on Archmagi are COULD NOT LOOK.
- The `end_check` `cmd:` path's command cost was not measured (no live off carried a `cmd:` end).
