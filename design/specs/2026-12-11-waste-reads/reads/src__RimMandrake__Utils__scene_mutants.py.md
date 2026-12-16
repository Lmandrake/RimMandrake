# Whole waste read: scene_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 59.
Read all 550 lines (29,823 bytes) at origin/main `3c34dfd7f871333441e307fd62b8bc708c8850df` on
2026-12-16 by a detached waste worker (w4) on the Work Desktop (macOS). Source SHA256:
`ec072322b440087aba45bef5680cdb18016213ac01fa9b8f272b8c19d23568b3`. Newest source commit:
`1fade91ea3f19e4493e0b44ea689df22fe445372` (2026-12-03).

## Before the read

The newest clean record was `infrastructure/state/code_review/BENCH.jsonl:5555`, 2026-11-28. The flag
at `infrastructure/state/code_review/flags/BENCH.jsonl:226` (2026-12-03, same SHA256 as the source read)
is still debt. No reads/ report or clean record after 2026-12-11 covered this file. This historical waste
read does not clear the flag and does not declare the component CLEAN.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` →
`detached_helper.py` → `scene.py` → `scene_mutants.py`. Measured: `detached_helper.py` names `scene.py`
only in help text (line 194), and importing `detached_helper` loads neither `scene` nor `scene_mutants`.
So no timer reaches this file. The single caller is `scene.py both-ways <script>` (`scene.py:1811`), which
a builder or a person starts by hand and which needs a live game. `selftest_scene_identity_ignores_ledger.py`
patches the module in tests. The `lint`, `draw` and `history` subcommands have no caller in `src/` or
`infrastructure/` other than the selftest.
Use measured: the only mod with a `mutants.json` is ExplosiveKnockback (3 live setting mutants). Its
`scene_runs.jsonl` has 229 lines (118,166 bytes) and 3 `both_ways` records, the newest from 2026-11-25.

## Findings

- **Whole-ledger read per both-ways run, polish (not significant).** `run_live` reads the mod's whole
  `scene_runs.jsonl` once (`SV.read`) to find the two receipts. Measured on ExplosiveKnockback: 229 lines in
  1.47 ms. Reading the list and linting it took 0.80 ms; `bar_history` plus `killed_proven` took 0.04 ms.
  This happens once per hand-started live run, and that run's game loads cost minutes. Not a timer, landing,
  launch or store loop.
- **`_side` keeps every trace of a run in memory, polish.** `_side` parses each `trace_*.jsonl` of a run folder
  in full, but it uses only the judged trace's rows and each other trace's opening record. The extra memory
  grows with the number of `s.run` requests in one run. Run folders are on the Windows game hosts: their
  sizes are COULD NOT LOOK from this Mac. A hand-run path, so polish whatever the size.
- **Two deciders of a script's mod, listed (rare input).** `_mod_of` accepts only `design/concepts/<Mod>/` and
  `src/RimMandrake/<Mod>/`. `scene.py`'s input pathspecs accept all of `SOURCE_TIERS` (RimMandrake,
  RimStarWars, RimUtinni, SPLIT_Phase3). Measured: `_mod_of` refuses `src/RimStarWars/ColdStorage/scenes/x.py`
  and `src/RimUtinni/PawnFlavor/scenes/x.py` with NOT_A_MOD_SCENE. Today no `scenes/*.py` exists under
  RimStarWars, RimUtinni or SPLIT_Phase3 (0 files; 75 under RimMandrake), so no call site gives this input.
  Not fixed. If a scene ever lands in another tier, the fix is to read `scene.SOURCE_TIERS` in `_mod_of`.
- **Lint accepts a patch mutant that `run_live` refuses, not rot.** `run_live` refuses `patch_off` with
  PATCH_SWITCH_NOT_WIRED. This is the documented open state (`design/specs/2026-11-23-bridge-v2/boundary.md`
  §THE PATCH SWITCH and line 778), not a requirement that is gone. No current list has a patch mutant
  (measured: 0 of 3).

No dead code was found: every module-level name is used inside the file or by its selftest. No growth
without a bound: the module appends one line per both-ways run through `scene_verdicts._append`, and
retention is that ledger's question (queue position 75). No retired requirement was found.

## Tests

No code changed. Both selftests pass on unchanged origin/main:
`python3 src/RimMandrake/Utils/selftest_scene_mutants.py` (17 of 17 checks passed) and
`python3 src/RimMandrake/Utils/selftest_scene_identity_ignores_ledger.py` (9 tests OK).

## NOT READ

`scene.py`, `scene_compare.py` and `scene_verdicts.py` were read only at the lines this module calls
(each has its own queue entry). No live both-ways run was made: that needs a game and the bridge, and no
bridge hold was taken. Run-folder and trace sizes on the game hosts: COULD NOT LOOK from macOS.
No daily savings are claimed.
