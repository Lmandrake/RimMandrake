# BOUNDARY: a seat window's claims after its session ends

Code: `src/RimMandrake/rimflow/wrapup.py` (`row_standing` and `row_in_flight` for a filed `claims` row,
`claim_carried_by_seat`, `World.seat_window_live`).
Tests are in `src/RimMandrake/rimflow/selftest_wrapup_seat_window_carries_claims.py`.

Why: a seat restart (`seat_restart.py`) ends the Conductor window's session and opens the next window in the same seat
clone at once. The SessionEnd wrap-up files the ended session's still-doing claims. Before this page, such a row stood
for as long as the item was doing, though the seat's next window carries the item (OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB,
2026-11-30T09:06Z: the night-order claim of session bef5718e).

## ACCEPTS

- A filed `claims` row in an open session record whose `clones` list names the clones that the session ran in.
- The seat clones of `seat_clones()` (`RM_WRAPUP_SEAT_CLONES`, else `SEAT_CLONES_DEFAULT`).
- The windows' own records `<CLAUDE_CONFIG_DIR or ~/.claude>/sessions/<pid>.json` (`pid`, `sessionId`, `cwd`,
  `procStart`) and `/proc/<pid>/stat`.

## DOES NOT SURVIVE

- A live window of another seat that works in this seat clone carries the claim too. One seat clone serves one seat.
- A Claude release that stops writing `procStart` (or writes another clock): no window reads as live, and the claim
  stands. That direction is safe: the alarm rings, it never hides debris.

## PROMISES

- **seat-window-carries-its-seats-claims.** While another live Claude window works in a seat clone that the ended
  session ran in, a filed claim that is still doing and still the session's own does not stand. The claim is in flight:
  `sweep` keeps its record, so the claim stands again if that window also ends. A claim whose item left `doing` neither
  stands nor is in flight, and `sweep` resolves the record.
- **a-claim-stands-without-a-live-seat-window.** With no live window of another session in a seat clone of the
  record, the claim stands. It also stands when the window reading raises, and when the ended session ran in no seat clone.
- **only-a-live-window-in-the-seat-clone-counts.** `World.seat_window_live` counts a window only when its record names
  another session, its `cwd` is the seat clone or inside it, and its pid runs with the same start time (`procStart`
  equals field 22 of `/proc/<pid>/stat`). A missing `sessions` folder raises: "could not look" is never "no window".
