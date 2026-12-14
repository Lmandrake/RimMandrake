# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-083651 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-007f30be-1797237427, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_007F30BE | REAL | closed at 047d042eac | 047d042eac (fix), dfdeec2fb4 (fresh-reader repair) | rm-tip-check on Archmagi: ops_watch cleared 2026-12-14T09:03:31Z, selftest_game_version_guard green at origin/main 4da93d80d740 |

Group 1 (one cause): d5ee936bde moved every companion main-thread body to `ctx.OnMain` (JawaBenchMainQueue.cs). Offline
fixtures that compile companion sources with a stub context lacked the door (CS1061): the RimWorld 1.7 probe fixture of
selftest_game_version_guard.py, LiveToolsSelfTest (selftest_canonical_save_guard.py), the MapFire fixture of
selftest_pyrelands_cinderfall_extinguish.py, ArtboardCaptureSelfTest and RenderGuardSelfTest. Each now compiles the real
JawaBenchMainQueue.cs; stub contexts carry the four InvokeAsync overloads. Two further stale stubs surfaced behind the
first error and were fixed: build.version_refusal (7850c707d2) in the canonical-save guard, RectOffMap (c7e4d32d42) in
the MapFire fixture. All four runnable checks red before, green at 943065a03d.

Not covered: RenderGuardSelfTest was not built on SteveDesktop (needs 0Harmony from a RimWorld install).
