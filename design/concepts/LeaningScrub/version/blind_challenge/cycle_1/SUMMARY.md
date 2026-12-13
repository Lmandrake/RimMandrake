# LeaningScrub 0.1.0 — blind challenge, cycle 1

## Start time
2026-12-13T06:39:21Z (UTC), before any input was opened.

## Lane 1
Recorded blind (inputs: tree.json, sheet.md, plan.md, bars.md, VERSION.json, RM_LeaningScrubMod.cs, Defs/, the named
kernels). One departure from the input list: to place the INFO row E_FIXTURE_DEFS_SHIPPED I grepped `Source/*.cs`
(game code, not tests) for "bank". Command: `python3 lane1/run_lane1.py` (rows `lane1/lane1_rows.jsonl`).

- 126 rows: 29 PASS, 2 FAIL, 3 INFO, 92 UNSETTLED (91 `not_kernel` rows for game-side bars; 1 offline-bar row owed to
  lane 2) [measured].
- FAIL `R_GAPPED_SAMPLING_REFUSED` (route_observer): offences() accepts an agreeing trace and reference whose sampled
  cells skip interior cells (shrunk: cells (0,0),(-1,0),(-3,0)); the bar's false pass "Only endpoints hide the
  dangerous middle".
- FAIL `W_ISOLATED_ENDPOINT_AFTER_GAP` (witness_observer): after a witnessed act, an isolated unlinked trace of the
  same maker 196 cells away keeps the target and refreshes the pursuit (plan.md:89 "one isolated endpoint after a gap
  cannot").
- UNSETTLED `E_OBSERVER_ACCOUNTANT_NOT_IN_KERNEL` (economy_observer): the accountant is not in economy_fixture.py.
- INFO: witness pursuit drops at 601 not 600 ticks; the economy fixture names a def `RM_SweetlineFeltBank` that ships
  nowhere; the builder entry for the witness decider.

## Lane 2 reruns
(not started)

## Planted
(not started)

## Faults
(not started)

## Fixes
(not started)

## Steward's decisions enacted
(not opened yet: sealed until lane 1 is committed)

## Tests edited
(none yet)

## Unsettled
(not started)

## Exit
(not yet written)

## Owed
(not started)
