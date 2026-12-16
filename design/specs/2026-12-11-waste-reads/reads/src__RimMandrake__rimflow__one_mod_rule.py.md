# Whole waste read: one_mod_rule.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 174.
Read all 74 lines (4,193 bytes) at origin/main `1048418a1b267cab7098484fef68b5e1245869cd` on
2026-12-16 by a detached waste worker (w7) on the Work Desktop. Source SHA256:
`f89b96984265fe0efff7029237f8023eb4d4ef8066050083ec0e41a031f6a7e8`.

## Before the read

The newest clean record for this file is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1418`,
dated 2026-12-05, before the rule date; no reads/ report existed. The read was owed. The source's newest
commit was `4899c5a099` (propagate unreadable advancing snapshots on SteveDesktop).

## Recurring callers

- `control.blocking_run` (`src/RimMandrake/rimflow/control.py:911`), on every admit, start check and `blocked`
  read; also `control.py:1240` (`blocked_with_order`, judge_beside's look) and `control.py:2937` (admit with an
  ordered fix). Each calls `not_advancing` on the caller's open connection. The queue's static timer chain is
  `rm-clone-return.timer` -> `detached_helper.py` -> `control.py` -> this file.
- `testq.pending_refusals` (`src/RimMandrake/Utils/testq/testq.py:807`) -> `hold_refusal` -> `advancing_refusal`
  -> `pipeline_admit.advancing_refusal` -> `advancing_why`, once per pending job on each admission pass, live
  queue only (`advancing_applies`).

## Measurements

Taken on a control store restored from `infrastructure/state/control/acts.jsonl` (1,207 acts replayed; advancing
list of 12 mods; local store, not a copy), 200 calls each, `time.perf_counter`:

- `advancing_why` (opens and closes its own read connection): 0.910 ms per call for an advancing mod,
  0.861 ms for another.
- `not_advancing` on a shared connection (the `control.blocking_run` path): 0.022 ms per call.
- Import: `python3 -X importtime` gives 1.174 ms cumulative for the module (it defers `control` imports).

## Findings

- **Per-job connection open in `advancing_why`, wasteful, polish.** The test queue's admission loop calls
  `advancing_why` once per pending job, each opening one SQLite connection: ~0.9 ms per job measured. At pending-queue
  sizes of tens of jobs per pass this is tens of milliseconds per pass; no fix is worth the touch (Test 1).
  A shared-connection variant would save ~0.87 ms per job.
- **Two copies of the spec-mods walk, duplicate code, polish.** `game_mods` repeats the body of
  `control.spec_mods` (`control.py:759`) line for line (mod then mods, key form, drop empty and `none`, dedupe in
  order). Both give the same answer for every input; this is not two deciders of different answers, so it is not
  a `duplicate-decider` Problem. Calling `C.spec_mods(spec)` would remove 5 lines; not done (polish only).
- **Dead code:** none. `game_mods`, `not_advancing`, `advancing_why`, `ADVANCING_LIFT` and `NOT_GAME_WORK` each
  have a reader (grep over `src` for each name, excluding selftests: control.py, pipeline_admit.py, list_dispatch.py
  comments, this file).
- **Unbounded growth:** none. The module writes nothing.
- **Stale requirement:** none found. The ruling of 2026-12-02 is still read through `mod_pipeline.advancing`;
  the SteveDesktop copy branch (`on_copy`) serves a live machine.

## Tests

`python3 src/RimMandrake/rimflow/selftest_one_mod_rule.py`: rc 0, 0 failures, before the read; no code changed,
so no after-run is owed.

## NOT READ

The SteveDesktop copy branch (`control_snapshot.snapshot_advancing`) was not run: the Mac is not on a copy
(COULD NOT LOOK at its per-call cost). Live pending-queue sizes and admission-pass cadence were not measured,
so the daily cost of the per-job connection open is COULD NOT LOOK. No fix, so no fresh read.
