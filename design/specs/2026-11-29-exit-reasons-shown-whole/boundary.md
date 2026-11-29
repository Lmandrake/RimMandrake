# BOUNDARY: an exit's reasons, shown with what they leave out, Design Version 0.1.0

Code: `reasons_said` in `src/RimMandrake/rimflow/maturation.py`, and its callers there and in
`src/RimMandrake/rimflow/maturation_dispatch.py` (the exit_met clause, the NEXT line of `next`, the Dispatch tick's
`exit_not_met` reason and the steward brief built from it). Item `RIMMANDRAKE_COUNT_EXIT_REASONS_PAST_THE_FIRST_THREE`.

The failure (2026-11-29): FlowWorks in-game visit 14's exit held five reasons. Every line a person or a steward read
joined only the first three (`why[:3]`) and said nothing of the other two (sc_sluice and WATER_ONE_SURFACE_LIVE, each an
earlier MOD FAIL with no `mod_fix` on its later PASS). The driver wrote in SUMMARY.md that the exit "refused only
exit_met, for this block's false and those two review lines", and the steward brief named only the two fix readers.

Offline simulation: no. The code is a pure join of a list of strings; the test calls it with real lists.

## ACCEPTS

- **a-list-of-reason-strings.** `why` is a list (or None) of strings, the exit reading's `why`, in its order.

## DOES NOT SURVIVE (not handled)

- Nothing listed.

## PROMISES (each one is owed a test of the same name in `src/RimMandrake/rimflow/selftest_exit_reasons_shown.py`)

- **reasons-past-the-first-name-their-count.** `reasons_said(why, n)` gives the first n reasons whole, and when more
  stand, says how many more and the first words of each, so no reader takes the first n for the whole list.
- **no-exit-line-cuts-its-reasons-silently.** No exit or NEXT line in `maturation.py` or `maturation_dispatch.py` joins
  an exit's `why` cut to its first three without `reasons_said`.

Later lists beside this page: `polish.md` (none yet).
