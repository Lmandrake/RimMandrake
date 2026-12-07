# GimmeSomeSlack 0.4.0 — blind challenge, cycle 1 (judge-1796606538)

## Start time
2026-12-07T01:25:11Z (UTC), written before any input was opened.

## Lane 1
Blind, from the 17 in-scope bar texts (record.json inventory `what` fields), the shipped settings (`AerialSettings.cs`), the
defs and patches, and the kernel `Source/Aerial/AerialMath.cs`, compiled with the shipped `FallenUnkink.cs` polish and the
Verse-free Core so the fallen wire is the drawn one (`FallenPolishHooked=True`). Command:
`python3 design/concepts/GimmeSomeSlack/version/blind_challenge/cycle_1/lane1/run_lane1.py` (`--kernel <file>` swaps a staged file).

Rows [measured]: 45 = 24 PASS, 1 FAIL, 4 INFO, 16 UNSETTLED (all `not_kernel`; every bar in scope proves at stage 6 or later
per the brief: 0 offline bars in scope).

- FAIL `L1_WIREJOB_UNLINK_CREATES_NO_POWER` (unlink_is_colonist_job): `AerialMath.OrderUnlink(Cut, wireWorkIsJob=true)` returns
  `Unlinking`, a state that `SpanCarriesPower` and `SpanIsPhysicallyUp` read true: a cut wire ordered down would bridge its two
  nets again and hang strung until a colonist takes it down. Whether a caller reaches it is lane 2's question.
- INFO: a pole with id 0 never exempts its retracting colonist; along-span wind leaves a wire still; at sway strength >= 1.5 the
  lean plus shiver can swing a wire's middle above its chord; the shipped polish is hooked.
- Harness repairs made before the commit (my instrument, not the mod): the settings-placement row first matched the Scribe
  line; the wind end-swap compare was 2 % per component over a 30 s window that is not a whole number of periods (now
  direction cos >= 0.98 and magnitude within 0.85-1.18); the shock-cell compare used a 0.002-cell raster that missed
  0.003-cell corner cuts (now an exact split, slivers under 0.01 cell free either way); the blocked-ground row counted 0.04-cell
  nicks of a wall edge (now fails past 0.15 cell in; worst seen 0.073); the "rise above the chord" bound was mine, not the bar's
  (now INFO).

## Lane 2 reruns
(pending)

## Planted
(pending)

## Faults
(pending)

## Fixes
(pending)

## Steward's decisions enacted
(pending)

## Tests edited
(pending)

## Unsettled
(pending)

## Exit
(pending)

## Owed
(pending)
