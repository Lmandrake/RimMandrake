# MovingDunes: what the old tickets leave to its history

One line for each ticket that was open on 2026-12-28, written by Gemini from the ticket and its ledger history. A line is history, not a claim that the thing works now. All mods: `design/RimMandrake/ticket_history_2026-12-28.md`.

- 2026-09-26: 2026-09-26 to 2026-10-09: Built core MovingDunes sand-drift engine and burial caches on Odyssey's sandGrid; shader gate passed and later builds verified drift, pits, walls, and burial live. Commit 111152187777. `MOVING_DUNES_BUILD_1`
- 2026-10-08: 2026-10-08: Implemented owner card (2026-10-07) so sand hopping onto water banks on the shore instead of vanishing; live check passed as bar 13. Commit 01108c97cf1e. `MOVINGDUNES_WATER_BANKS_SAND_1`
- 2026-10-09: 2026-10-09: Built MovingDunes change event firing only on accepted sand-depth changes and wired Stillsand singing dunes to listen instead of guessing; passed offline verify. Commit 47353706b2c7. `DUNE_MOVED_EVENT_1`
- 2026-11-30: 2026-11-30: Reported that vanilla SandGrid.ExposeData resets totalDepth to 0 on save load, breaking MovingDunes' influx mass cap and other readers. `RIMMANDRAKE_REPAIR_DUNE_MASS_CAP_FORGETS_SAND_ON_LOAD`
