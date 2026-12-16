# Whole waste read: mod_built.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 34.
The detached waste worker w6 read all 902 lines (43,424 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617`
on 2026-12-16, on the Work Desktop (macOS). Source SHA256 before the repair:
`67d4e07c0fd79a7025742c81a935df9c9e38f89cdc7d4618f180639ef560f711`; after:
`48869e4da105def4f2793d5153670f79a1e2d790702ca07f7263dc98a656078d`.

## Before the read

The source matched origin/main. Its newest commit was `5624888db5b2c60117e834083912e76367cc1451`. No `reads/` report
and no clean `code_review` record dated after 2026-12-11 covered the file. The older evidence is the flags at
`infrastructure/state/code_review/flags/BENCH.jsonl:289` and `:294` (2026-12-04). This read does not clear those flags,
and it does not declare the component CLEAN.

## Recurring callers

- `maturation_dispatch.py` (`rm-maturation-dispatch.timer`, `OnUnitActiveSec=60s`): `gather` calls `offline_card_open`
  for each mod at `pre_human` with a certificate table. This calls `report_cards.mod_built`, which calls
  `mod_built.read` once. At this sha ExplosiveKnockback is the one mod in that state.
- `report_cards.py` (`read_states`, `live_gate`, `reread_met`), `maturation.py` (the Stage 3 exit clause `mod_built`),
  `judge_beside.py` (the look gate, `code_changes_at`, `page_not_older_than_code`), `visit_fix_reads.py`,
  `rerun_relation.py`, `small_list.py` (`code_homes`). The queue's timer chain is `rm-clone-return.timer` →
  `detached_helper.py` → `report_cards.py` → this file.
- The systemd timers are not on this machine. Whether the timers are enabled and how often a branch runs: NOT MEASURED.

## Measured findings

All counts come from wrapping `Tree._git` and `subprocess` on the real repository at the sha above. No model, game or
bridge was used.

- **One rev-parse process for each judge-loop record, wasteful, fixed.** `_resolve_commit` started one
  `git rev-parse --verify` for each `mod_fault` repair and each candidate PASS verdict in `verdicts.jsonl`. It had no
  memo, so one sha was asked up to 4 times. Measured: DirectSun, 18 rev-parse processes for one read (17 from records);
  ExplosiveKnockback, 5 (4 from records), on each Dispatch tick that reads it at `pre_human`. The function now asks
  `<sha>^{commit}` of the view's existing `git cat-file --batch-check` once for each name (`Tree.commit_of`).
  After the fix: 1 rev-parse for each read (the view's own revision). `t_a_commit_is_resolved_in_the_batch_reader`
  started 16 processes on the old code (FAIL) and 0 on the new code (PASS). In both cases the answers were the same as
  `rev-parse` gives for full, short and upper-case commit shas, a tree sha, an absent sha, `HEAD`, `""` and `None`.
- **A sub-folder listed again after its home was listed, wasteful, fixed.** `_read` lists each home (`files(home)`),
  then `test_projects` lists `<home>/Source` again with a separate `git ls-tree`. Measured: DirectSun, 14 ls-tree
  processes before and 7 after (it has seven homes); ExplosiveKnockback and every single-home mod, 2 before and 1 after.
  `Tree.files` now filters a sub-folder of a listed folder out of that listing. A glob or pathspec-magic character
  still asks git. `t_a_listed_folder_is_not_listed_again` started 7 processes on the old code (FAIL) and 1 on the new
  code (PASS). Paths and their order were the same as `git ls-tree` gives.

Wall time for one read on this Mac: DirectSun 1.7–2.4 s before and 1.1–1.6 s after; ExplosiveKnockback 0.41–0.54 s
before and 0.32–0.34 s after [measured, a few runs each, no load control]. No daily saving is claimed, because the
tick cadence on the Linux host was not measured here.

## Preserved results

`mod_built.read` returned the same dictionary on the old and new code for all ten mods that have a `build_state.md`
(DirectSun, ExplosiveKnockback, FlowWorks, GimmeSomeSlack, Ignition, Graffiti, LeaningScrub, Pyrelands,
UtilityCreatures, WreckedMachines): 6 BUILT and 4 NOT BUILT at this sha. The two new promises are on
`design/specs/2026-12-03-mod-built-check/boundary.md`.

## Tests before and after

- `python3 src/RimMandrake/rimflow/selftest_mod_built.py`: 24 of 24 before. After, 26 of 26; each of the two new tests
  failed on the old code first.
- `selftest_visit_fix_reads.py`: OK after. `selftest_report_cards.py`: PASS, 0 failed, after.
- `selftest_rerun_relation.py`: exit 1 with `OSError: [Errno 30] Read-only file system: '/mnt'` on the new code and in
  the same way on the old code. This failure is pre-existing on macOS and is not caused by this change.

## Other categories and unknowns

- `_sealed_judge_validation` reads and parses the whole of `verdicts.jsonl` on each stale-page read (DirectSun: 29
  records). The file grows by one record for each look. Its growth rate and its size on the live host: NOT MEASURED.
  This is listed and not fixed: history is not deleted.
- `report_cards.mod_built` loads the maturation record when the caller gives none. `offline_card_open` took 3.9–7.5 s
  while `mod_built.read` took ≤ 1.2 s of that time. The rest is outside this file and NOT READ.
- No dead code, duplicate decider or retired requirement met the evidence bar. `mod_folder` has no caller in the
  repository (grep), but it is public API used by name. Listed as polish.
- `words_anywhere` runs one `git grep` over `src/*.cs` and `src/*.xml` only when RM_ words are missing from the mod's
  own code (Ignition: 1). It is needed by the promise; not waste.
- NOT READ: the Linux timer cadence, enabled units, and `/proc` process counts on the live host (macOS has no systemd and
  no `/proc`: COULD NOT LOOK).
