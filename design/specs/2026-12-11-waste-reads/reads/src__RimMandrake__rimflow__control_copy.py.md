# Whole waste read: control_copy.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 288.
Read all 207 lines (9,833 bytes) at origin/main `ace5b05e4c898a7000c4c4cb1872bbe0de5d9028` on
2026-12-16 by detached waste worker w8 on the Work Desktop. Source SHA256:
`60b0661fd9e59b509a50a84eb3b4d196b112ef411d16567e57f0fbbe82ceac53`.

## Before the read

The older record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:233` (2026-12-03, same
SHA256 as now). No reads/ report and no clean record dated after 2026-12-11 covered this file. The newest source
commit is `b12c523af6` (2026-12-03). This read neither clears the flag nor declares the component CLEAN.

## Callers

The queue entry shows no timer chain (`timer_chain: []`). The callers are imports:
`src/RimMandrake/rimflow/gemini_worker.py` (`_read_git_control_state` calls `view(read_tree())` once per control
read; the Gemini model lookup calls `read_tree` once on fallback), and the CLI `control_copy.py check`.
`infrastructure/stevedesktop/worker.py` and `designer_stage.py` only use the same word, not this module.
The cadence of the Gemini worker on this machine was not measured.

## Measured findings

- **Whole acts file parsed on every read, polish, listed.** `_top_rev` runs `json.loads` on every line of
  `acts.jsonl` to check that line n holds revision n. Measured here: 1,207 lines (1,242,723 bytes), 5.6 ms per
  `_top_rev`, 9.4 ms per whole `read_tree` (mean of 20). The snapshot itself parses in 0.12 ms. The acts file grew
  1,207 lines since 2026-11-19 (about 45 per day), so the cost grows linearly and stays near 10 ms per read for
  months. The whole-file check is the guard that the flag's repair added (an incorrect interior revision is refused),
  so a cheaper check would change what the check reads. No fix: under 10 ms on a per-job read path is not significant.
- `read_commit` against origin/main took 444 ms for two `git show` calls: within the `GIT_S = 30` budget, whose
  danger and evidence are stated in the file.

No wasteful loop, growth with no bound in this module's own state, dead code, two deciders of one fact, or gone
requirement was found. `number`, `live` and `switch_rows` are used by `gemini_worker.py`, so they are not dead.
`view` filters live switches by its own clock, which is the stated promise (control_snapshot.py:166 cites it).

## Tests

`python3 src/RimMandrake/rimflow/selftest_control_copy.py`: PASS before (no code changed, so no after run).

## NOT READ

The Gemini worker's real call rate on any machine; the snapshot export side (`control_acts_export.py`); the size
growth of `snapshot.json` (51,725 bytes now). No fix, so no fresh read is owed.
