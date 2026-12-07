# BOUNDARY: later-stage deferral at the blind and in-game exits (maturation.py read_exit, read_ingame_exit, ingame_debts, briefs), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation.py`. **This page covers only how a stage exit hands work that only a later
stage can decide to that later stage**: `later_stage_problem`, `exit_block` (`problems_later_stage`), `read_exit`,
`ingame_debts`, `his_walk_check_deferred`, `ingame_exit_block` (`his_walk`, `his_walk_owed`), `read_ingame_exit`,
`walk_deferred_items`, `walk_brief_deferred_why`, `render_walk_brief`, `read_walk_brief`, `blind_brief_text` and
`ingame_brief_text`.

Item `RIMMANDRAKE_FIX_BLIND_EXIT_COUNTS_LATER_STAGE_PROBLEM_AS_OPEN`. Owner ruling of 2026-12-06
(`design/RimMandrake/standing_rulings.md` §The Conductor advances past gates on evidence; a later test phase never holds
a stage back): a thing that only a later stage can decide never holds an earlier stage back; the stage hands it to the
later stage as owed work, and the earlier stage's exit reads met for it. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_later_stage_exit.py`.

## ACCEPTS (the only inputs these parts are built for)

- **a-blind-later-stage-problem.** A `lane2/faults.json` Problem that is not FIXED, classed `Problem_stage6` (or
  `Problem` with `decided_at: "6"`), naming at least one bar in `version/test_table.json` whose every bar proves outside
  `OFFLINE_PROVES` (`2`, `4-5`), naming no offline check, carrying a valid open rimflow `item` on the ledger, and
  carrying `plant` when `against` is `check` or `scene`.
- **a-blind-exit-block.** `SUMMARY.md` `## Exit` with `offline_bars`, `problems_open`, `exit_met` and optional
  `problems_later_stage` (an integer, checked against the count of valid later-stage Problems when present).
- **an-in-game-his-walk-row.** A Stage-6 `rows.jsonl` row classed `HIS_WALK` (or `decided_at: "8"`) on a check whose
  every decided bar in `version/test_table.json` proves at Stage 8 (`proves_at: "8"`), carrying a valid open rimflow
  `item` (or `owner`) on the ledger, with no unfixed earlier MOD FAIL, and claimed `his_walk` or `unmeasured` in
  `ingame_rows` (with optional `his_walk_owed` count in `## Exit`).

## DOES NOT SURVIVE (not handled)

- **a-plant-not-matching-the-fault.** `read_exit` checks that `plant` is non-empty when `against` is `check` or `scene`.
  It cannot verify offline whether the plant actually turns the live scene red.
- **an-item-closed-for-the-wrong-reason.** `read_ingame_exit` checks that a handed-over blind item is closed on the
  ledger. It cannot prove the close reason matched the plant without the Stage 6 rows.

## PROMISES (each one is owed a test of the same name)

- **blind-later-stage-problem-with-open-item-reads-met.** A blind cycle whose only open Problems are `Problem_stage6`
  (every bar proving past `OFFLINE_PROVES`, named open ledger item, and `plant` for check/scene) reads `met` on
  `read_exit`, records `problems_later_stage`, and refuses a mismatched `problems_later_stage` count in the Exit block.
- **blind-later-stage-problem-without-open-item-reads-not-met.** A `Problem_stage6` with no `item`, a malformed `item`,
  an unfiled `item`, a closed or dropped `item`, or `against: scene`/`check` with no `plant` reads `not_met`.
- **blind-offline-decidable-problem-reads-not-met.** A `Problem_stage6` naming any bar that proves offline (`2` or
  `4-5`), no bar, an unknown bar, or an offline check reads `not_met`; a plain open `Problem` with no later-stage mark
  still reads `not_met`.
- **ingame-stage-owes-blind-later-stage-item.** `ingame_debts` and `ingame_brief_text` carry the blind cycle's
  later-stage Problem, its item, its plant and its Stage-6 checks; `read_ingame_exit` reads `not_met` while that item
  remains open on the ledger and `met` once it is closed.
- **ingame-his-walk-bar-with-open-item-reads-met.** A Stage-6 visit where a check deciding only Stage-8 (`proves_at: 8`)
  bars is classed `HIS_WALK` with a named open item reads `met` on `read_ingame_exit`, leaves no undecided bar, and is
  carried into `render_walk_brief` and checked by `read_walk_brief`.
- **ingame-his-walk-without-item-or-on-stage6-bar-reads-not-met.** A `HIS_WALK` row with no open ledger item, on a check
  deciding any non-Stage-8 bar or no bar, with an unfixed earlier MOD FAIL, or claimed `pass` in the Exit block reads
  `not_met`.
- **briefs-carry-later-stage-class-and-exit-block.** `blind_brief_text` documents `Problem_stage6`, `decided_at`,
  `item`, `plant` and `problems_later_stage`; `ingame_brief_text` documents `HIS_WALK`, `decided_at`, `item` and
  `his_walk` in `ingame_rows`.

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
