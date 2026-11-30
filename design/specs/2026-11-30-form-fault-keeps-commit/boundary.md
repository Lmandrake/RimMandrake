# BOUNDARY: a fault of form at the door keeps the commit; a mechanical one is repaired and lands

Code: `src/RimMandrake/Utils/publish.py` (`Refuse.reds`, `FORM_CHECKS`, `MECHANICAL`, `form_only`,
`_door_with_form_repair`, the refusal in `_publish`). Tests: `src/RimMandrake/Utils/selftest_publish_form_lint_keeps_commit.py`.

Item: `RIMMANDRAKE_KEEP_COMMIT_ON_FORM_LINT_REPAIR_MECHANICAL_ONES`. Evidence: form lints, untested promises and stale
generated files were 164 of at least 337 refusals in 7 days, and 169 refusals took the run's commit off HEAD
(`design/specs/2026-11-29-one-control-store/census.md` table 4). Rule: `CLAUDE.md` §A fault of form is repaired where
it is found.

## ACCEPTS

- **a-red-door-check.** A red whole-tree or pipeline check, named by its path, with its output. The polish door is not
  one: its refusal takes the commit off HEAD, as before (`selftest_polish_door.py`).
- **the-form-list.** `FORM_CHECKS`: the form lints, `boundary_check.py` and the two stale-file checks, by file name. `MECHANICAL`: a check name and its repair, `repair(top, output) -> [changed paths]`.

## DOES NOT SURVIVE

- **a-form-lint-not-on-the-list.** A new form lint that nobody adds to `FORM_CHECKS` refuses as a behaviour test does,
  and undoes the commit.
- **a-mixed-refusal.** One behaviour red beside form reds undoes the commit, as before.
- **a-hand-edited-view.** `VIEW_EDITED` is not repaired: the fact must be appended to the ledger first.

## PROMISES (each one is owed a test of the same name)

- **a-form-red-keeps-the-commit.** When every red is in `FORM_CHECKS`, the refusal names each check and its fix, says
  "a fault of form", and the run's commit stays on HEAD. The next publish checks it again before it lands.
- **a-behaviour-red-still-undoes-the-commit.** A red that is not a fault of form takes the run's commit off HEAD
  (`RIMMANDRAKE_UNDO_REFUSED_PUBLISH_COMMIT_NEXT_RUN_LANDED_IT`).
- **a-mechanical-form-red-is-repaired-and-lands.** When every red has a `MECHANICAL` repair, the door runs each repair,
  commits the changed paths as one `form repair` commit, prints `FORM REPAIRED`, checks the whole change once more on a
  new landing tree, and lands.
- **a-repair-that-does-not-clear-the-red-keeps-the-commit.** A repair that changes nothing, or a red after the second
  check, refuses with the commit kept.
- **the-ledger-view-repair-reads-only-stale-or-missing-views.** `stale_view_mods` takes the mods of `VIEW_STALE` and
  `VIEW_MISSING` findings of `selftest_modledger_tree.py`, never of `VIEW_EDITED`.
- **every-form-check-is-on-a-door-list.** Every name in `FORM_CHECKS` is a check of a door list.

## OFFLINE SIMULATION: no

The door is tested end to end on a throwaway bare repo and two clones. Plain tests decide each promise.
