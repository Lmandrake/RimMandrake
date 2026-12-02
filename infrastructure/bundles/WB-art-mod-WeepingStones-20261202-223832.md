# WB-art-mod-WeepingStones-20261202-223832

Unit: art:mod:WeepingStones. Seat BENCH. Clone RIMMANDRAKE_RESEAT_MURRIN_FACINGS_BATCH_ACCEPT_DROPPED_IT.det.
His words (about 2:36 PM PST 2026-12-02, OWNER notes 2026-12-02T22:33Z on each member): "I accept the redrawn art examples in all cases."
The Conductor read them as his act 2 (replacement of kept pictures) for each case put to him by then.

| member | class | outcome |
|---|---|---|
| RIMMANDRAKE_RESEAT_MURRIN_FACINGS_BATCH_ACCEPT_DROPPED_IT | REAL: install his pick fb2-r1 | installed at 5b1b2881: south a72c4108 / north 5d78aaa1, east kept; list_shape holds rc=0; facing_scale_lint ok |
| RIMMANDRAKE_RESEAT_VHAKK_NORTH_SMALLEST_OF_SIXTEEN_HOPS | REAL: install his pick fb2-r3 | installed at 5b1b2881: south 65254584 / north b7aa11b8, east kept; list_shape holds rc=0; facing_scale_lint ok |

Red run (2026-12-02, before install): list_shape holds FAILS rc=1 for both (facing_scale_lint truth FLAG 0.164 Murrin, 0.035 Vhakk).
Green run (after install): list_shape holds HOLDS rc=0 for both; the note-1 lint acceptance test of each reads ['ok'].
Splits re-shaped (6656af99, db81e500): the owner route "his pick of the front and back" is now a check that the installed bytes are his pick.
Each texPath serves all three life stages of its race, so one slot per facing covers every life stage.
Live pass: texture-only change; no in-game check reads these slots; not deployed to a game (rides the next composed Biomes deploy).
Offline model: defs and art only, no decision logic, so no generator. No code changed, so no polish and no fresh reader.
Logs: D:\ClaudeWork\scratch\wb_weeping_223832\.
