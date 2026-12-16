# Whole waste read: visit_fix_reads.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 108.
Read all 317 lines (14,713 bytes) at origin/main `6f16b51568f9e709d66fec0795db9f530305519e` on
2026-12-16, on the Work Desktop (macOS) by detached worker w10. Source SHA256 before the repair:
`34af63449c0a150f0674c680ba3365d730734806c690e242c4470531c22d9655`; after:
`bc80ab2b4568a21fedec187509b6bf8919b79b8cf8c9aac4c39151fb9dfa22e9`.

## Before the read

The queue's older record is `infrastructure/state/code_review/flags/BENCH.jsonl:620` (2026-12-10, a flag).
No `reads/` report and no clean record after 2026-12-11 covered the file. The source's newest commit was
`1576da78ba13a0b975f64a3cee9ff4645f1222ee`. The historical flag stays as debt; this read does not clear it.

## Callers

- `maturation.py` row writer (line 8236) calls `start_enqueue` whenever a visit row carries `mod_fix`/`mod_fixes`;
  that starts a `drain` transient service per row write (`launch_helper`). `sync` drains every visit of a mod.
- `maturation.py` `tag-pass` (line 6334) calls `paperwork` once per pass-tag landing.
- `report_cards.py::mod_built` (line 320) calls `defer_census` on every card build.
- `fresh_reader.py` (line 88) calls `brief` per reader prompt; `work_router.py:790` recognises the `holds` effect.
- Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `fresh_reader.py`
  → this file (static may-run path; enabled state not measurable here: no systemd on macOS, COULD NOT LOOK).

## Measured findings

- **Whole-ledger replay before knowing any job is owed, wasteful, fixed.** `enqueue` read and replayed the whole
  ledger (`model.replay(model.read())`) before calling `offers`. On this clone the ledger held 119,003 events:
  read 0.48 s, replay 1.01 s. Of the 44 live visit rows with a recorded fix (3,021 rows in 10 mods), 43 sit in visits
  whose `offers` returns nothing (by commit: 42 duplicates, 23 already sound, 1 shown in the sitting, 1 owed).
  So every drain the row writer starts for those visits paid the replay for nothing. `enqueue` now calls `offers`
  first and returns `[]` when it is empty. Measured with the old module from git and the new one on live visits
  (Pyrelands 1, ExplosiveKnockback 2, Graffiti 1): 1.46 / 1.17 / 1.17 s before, 0.01 / 0.00 / 0.00 s after, both
  returning `[]`. Test `test_no_owed_job_reads_no_ledger` (promise `no_owed_job_reads_no_ledger`, added to
  `design/specs/2026-12-10-visit-fix-reads/boundary.md`) failed on the old code (ledger read with no owed job) and
  passes on the new. When jobs are owed, the behaviour is unchanged.

## Listed, not fixed

- **Repeated directory listing in `paperwork`, polish.** `M.visit_numbers` runs three times per call (lines 220,
  229, 244); one call costs 0.046–0.087 ms on the ten live mods. Not significant.
- **`paperwork` cost on the landing path, measured, not waste.** 0.36–2.03 s per mod across the ten live mods; the
  time is in `landed_at_walk` git logs, `changed_paths` (at most 1 `git diff-tree` per mod measured) and `mod_built.read`,
  each answering a distinct question. No duplicated decider found.
- **Tracked lock and log files, listed.** Seven `.fix_read_enqueue*` / `fix_read_enqueue.log` files are tracked in
  git under `design/concepts/{Pyrelands,ExplosiveKnockback}/version/in_game/visit_*` (committed 2026-12-10 and
  2026-12-13 with visit records); `Pyrelands visit_1/.fix_read_enqueue.pending` is a stale tracked request token.
  Whether they should be gitignored touches mod visit records; not changed here.

No dead code, second decider or retired requirement met the evidence bar. `defer_census` re-reads each visit's
rows.jsonl per card build (small files; not measured per build). Growth of `fix_reviews.jsonl` (largest 7,811 bytes)
and `fix_read_enqueue.log` (largest 1,433 bytes) is append-only with no bound; at the measured sizes this is not waste.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_visit_fix_reads.py` 6 of 6 OK. After: 7 of 7 OK;
`selftest_batch_fix.py` 22 of 22; `boundary_check.py` 7 of 7 promises covered.

## NOT READ

The `drain` transient service, `launch_helper` and the systemd timer path were not run (macOS: no systemd; COULD NOT
LOOK). `complete`, `holds` and `brief` were read but not timed. No game or bridge was touched.
