# Whole waste read: exam_retake.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 45.
Read all 674 lines (37,073 bytes) at origin/main `d881bd0b0c2ccbb1bc5e1a22617c243153054dba` on 2026-12-16,
by detached waste worker w5 on the Work Desktop. Source SHA256 before the repair:
`899530c0f738bd930f7626859bc1645253d18e3644332b1e3947713df7ac3b59`; after:
`62a7708cdb9babcd226f7bdd79f196ae56242ceea2fb381a87952045d6b8da76`.

## Before the read

The source's newest commit was `643757b069fb8a30e412c12792fc7f4b994621b6`. The only clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1250`, 2026-12-02, before the rule date; no `reads/`
report or later standard-scan finding covered this file. The file is not flagged.

## Recurring callers

- `designer_stage.exam_errors` calls `carry_errors` on every exam gate. `maturation_autonomy.exam_gate` calls
  `exam_errors` for a stage-5 concept from `_route` (the lane check at `maturation_autonomy.py:2019` and
  `:2850`), on the dispatch path; `coverage_judge.py:1848` and `designer_stage.py:2121` (`check`) call it too.
  17 concepts stood at stage 5 at this read; 10 hold carried answers (359 carries in all).
- `designer_stage.py:3200` calls `record` once per stage-5 close; `plan` and `carry` are run by a Designer run
  as the retake step `maturation_autonomy.RETAKE_STEP` names. These are launch-paced, not timer-paced.
- The queue's static timer chain is `rm-clone-return.timer` → `detached_helper.py` → `form_fault.py` →
  `maturation_autonomy.py` → this file. Enabled timers and real firing counts were not measured (macOS, no systemd).

## Measured findings

- **Double read of the tree and sheet in the gate's carry check, wasteful, fixed.** `carry_errors` computed
  `units(d)` and then `legacy_shared(d)` unconditionally: two parses of tree.json and two of sheet.md on every gate
  call over a carrying exam, although the schema-2 hash is needed only by a carry that does not hold the current
  shared hash. Measured by counting `CT.load` and `CT.parse_sheet` calls on the real concepts:
  ExplosiveKnockback (154 carries) and Contagion (20) read each file 2 times before and 1 time after; one timing
  each, 9.4 → 6.6 ms and 6.0 → 3.4 ms. Pyrelands and DirectSun, whose carries are stale, still read twice (the
  legacy hash is then needed), as before. The legacy hash is now computed lazily, at most once. Old and new
  `carry_errors` gave equal error lists on all 18 concepts with an exam.json. New check
  `A10: the carry check reads the tree and the sheet once` failed on the old code (2 and 2) and passes on the new.

## Listed, not fixed

- **Schema-2 carry hash: no current record uses it, stale-requirement candidate, listed.** Of the 359 carried
  answers on disk, 0 hold the schema-2 shared hash where it differs from the current one (measured per concept).
  The Pyrelands read map is still schema 2, so `plan`'s schema-2 path (`_schema2_shared`, `_exam_tree_from_git`)
  has a live input. Removing the legacy branch of `carry_errors` would change what the gate reads, so it is not a
  small fix; it is left for a decision once Pyrelands' map is re-recorded.
- **`carry` calls `DS.inputs` twice for one answer, wasteful, polish.** `now_in = {k: DS.inputs(d, st, repo)[k] for
  k in ("tree", "sheet")}` computes every input, including the owner feed, once per key: 2 calls where 1 answers
  (one `DS.inputs` measured at 161.6 ms on ExplosiveKnockback, 69.6 ms on Pyrelands). `carry` is run by hand by a
  Designer run, a few times per repair, so this is polish by the method. `carry` and `_schema2_shared` also repeat
  `units(d)` after `plan` has computed it (one extra parse each, manual path, polish).

## Other categories

- Dead code: every function has a caller (a source search counted callers for all 23 names); none found.
- Duplicate decider: `carry_errors` and `plan` both judge whether a carry stands, but `plan` decides the retake
  and `carry_errors` re-checks it as the gate, by design (module docstring); no input where they disagree was found.
- Growth: `exam_reads.json`, `exam_retake_plan.json` and `exam.json` are rewritten whole, never appended; no
  unbounded growth.

## Tests

Before and after: `python3 src/RimMandrake/rimflow/acceptance/exam_retake_map_accept.py` (45 of 45 before;
46 of 46 after, the new A10 included; A10 failed alone on the old code) and
`python3 src/RimMandrake/rimflow/selftest_judge_gates_designer_close.py` (PASS both times).

## NOT READ

The firing rate of the dispatch path that reaches `exam_gate` on this machine's or the Linux host's timers
(COULD NOT LOOK: no systemd on macOS). No daily saving is claimed. `designer_stage.exam_errors` around the carry
check was not read as part of this file.
