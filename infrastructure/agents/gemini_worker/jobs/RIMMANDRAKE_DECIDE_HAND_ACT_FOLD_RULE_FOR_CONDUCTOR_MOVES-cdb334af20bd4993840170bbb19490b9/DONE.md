# RIMMANDRAKE_DECIDE_HAND_ACT_FOLD_RULE_FOR_CONDUCTOR_MOVES — Done

## Decision (grounded in standing owner rulings)

The owner's 2026-11-15 ruling (`RIMMANDRAKE_RECORD_HAND_ACTS_TICK_ONLY_SAW_ITS_OWN`, `design/RimMandrake/pipeline_interventions_census_2026-11-15.md`) tracks hand acts so that pipeline-gap fixes are built into the pipeline itself rather than worked around by hand. Subsequent owner rulings grant the Conductor standing authority for calls outside the owner's five acts and prohibit pipeline gates from re-judging or delaying direct/Conductor acts:

- 2026-11-15 card (`RIMMANDRAKE_RELEASE_STAGE_CEILING_PER_MOD_ONLY_GLOBAL_KNOB`, census lines 55 & 92): Conductor ceiling releases cannot be built into the pipeline and are already audited in the daily digest.
- 2026-11-19 (`RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`): everything outside the five acts is open to the Conductor with a stated reason (`conductor_acts.MIN_WORDS = 4`).
- 2026-12-05 (`Known work is done directly`): direct-line / Conductor acts replace pipeline ceremony; no pipeline gate delays or re-judges them.
- 2026-12-06 (`RIMMANDRAKE_ENACT_CONDUCTOR_ADVANCES_PAST_GATES_LATER_PHASE_NEVER_HOLDS`): the Conductor advances mods past stage gates on evidence.

### Fold rule implemented

In `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/src/RimMandrake/rimflow/maturation_hands.py` (`_fold_conductor_acts`):

- **Auto-folds once by itself:** an open `hand_move` (outside owner-gated transitions), `hand_close`, or `ceiling_release` whose actor (`by` / `seat`) is `CONDUCTOR`, `BENCH`, or `OWNER` AND that carries either:
  - a substantive reason (`>= 4` words, matching `conductor_acts.MIN_WORDS`, or a rimflow standing-authority prefix `direct line` / `delegated: conductor act`), OR
  - recorded authority (`confirmed.owner_said` / `confirmed.conductor_decision` on `hand_move`, or ledger `perRuling` / `ownerSaid` / `byCard` on `hand_close`, including backfilled `conductor_decision_fix` / `authority_fix` on previously recorded acts).
- **Never auto-folds (stays open and alarms at 24 h):**
  - Owner-gated `hand_move` transitions (`his_walk -> ...`, `... -> passed`, `... at passed -> ...`) without owner evidence — these remain strictly governed by `_fold_his_walk` / `_fold_his_words` (`by OWNER` off `his_walk`, `confirmed.owner_said`, or `confirmed.scope_answer`).
  - Pipeline-gap and workaround acts: `hand_run`, `tick_gap`, `clear`, `settings_edit`, `manual`, and `coverage_release` (which records no `by` actor in `stage.json`).
  - Non-Conductor actors (e.g., `DISPATCH`, `BUILD`) and terse/unreasoned Conductor acts (`< 4` words with no authority prefix or recorded authority).

## Files modified (uncommitted in working tree for outer worker landing)

- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/src/RimMandrake/rimflow/maturation_hands.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/src/RimMandrake/rimflow/selftest_maturation_hands.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/src/RimMandrake/rimflow/selftest_failed_before_reads.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/src/RimMandrake/rimflow/acceptance/lint_reads_failed_before_breaks_accept.py`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/design/specs/2026-11-19-failed-before-reads/boundary.md`

## Job output files

- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/infrastructure/agents/gemini_worker/jobs/RIMMANDRAKE_DECIDE_HAND_ACT_FOLD_RULE_FOR_CONDUCTOR_MOVES-cdb334af20bd4993840170bbb19490b9/progress.md`
- `/Users/mandrake/ClaudeWork/gemini_worker/slots/slot-1/repo/infrastructure/agents/gemini_worker/jobs/RIMMANDRAKE_DECIDE_HAND_ACT_FOLD_RULE_FOR_CONDUCTOR_MOVES-cdb334af20bd4993840170bbb19490b9/DONE.md`

## Verification (measured)

- **Red before implementation:**
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_maturation_hands.py --only conductor_acts` -> exit 1 (`3 FAIL`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_failed_before_reads.py --only t_conductor_reasoned_act_folds_by_itself` -> exit 1 (`FAILED 3`).
- **Green after implementation:**
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_maturation_hands.py` -> exit 0 (`all PASS`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_failed_before_reads.py` -> exit 0 (`PASS selftest_failed_before_reads`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/acceptance/lint_reads_failed_before_breaks_accept.py` -> exit 0 (`RESULT: 10 of 10 planted faults caught`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_never_refuse_conductor.py` -> exit 0 (`PASS: 0 failure(s)`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_visit_share.py` -> exit 0 (`ALL PASS`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_walk_owes_checks.py` -> exit 0 (`0 of 25 tests failed`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Utils/boundary_check.py design/specs/2026-11-19-failed-before-reads/boundary.md --tests src/RimMandrake/rimflow/selftest_failed_before_reads.py` -> exit 0 (`promises covered 10 of 10`).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Utils/code_review_status.py check src/RimMandrake/rimflow/maturation_hands.py` -> exit 0 (`CLEAN`, 10/10, 11/11, 8/8 promises covered).
  - `RM_UNDER_SELFTEST=1 python3 src/RimMandrake/Utils/could_not_look_lint.py src/RimMandrake/rimflow/maturation_hands.py` -> 0 new findings in `maturation_hands.py` (all 31 reported `NEW` entries are pre-existing in untouched files).
  - Replay against all 11 real 2026-12-06 `stage_record.json` moves across advancing mods -> 11 of 11 folded (4 scope-answer openings + 1 walk pass via `_fold_his_words`; all 6 Conductor moves via `_fold_conductor_acts`).
- **Narrow acceptance check command for Archmagi:** `cmd:python3 src/RimMandrake/rimflow/selftest_maturation_hands.py --only conductor_acts`
- **No ledger writes, commits, pushes, or `./publish` run** (left clean in working tree per Work Desktop worker rules).
