# WB-pipeline-read-other-20261129-075110 (pipeline:read-other): state

All three members done in one context, no restart.

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_READ_FIX_CFFDCDF2A8_WITH_FRESH_EYES | FireEcologyHook.cs, RM_FireEcoKernel.cs read once: nothing significant; READ-CLEAN. Checked: Patch_FilthMaker_NoAshOnAsh's parameter names match FilthMaker.CanMakeFilth(IntVec3 cell, Map map, ThingDef filthDef, ...) (RimSage), VanillaAshRefused is pinned by PyrelandsFuzz's exhaustive table. One nit to polish.md (FireCatchesProbe.Burn summary omits stamps=) | 2b704cc82e (polish line), fa38094df1 (review record) |
| RIMMANDRAKE_READ_FIX_AA2C8A6C08_WITH_FRESH_EYES | selftest_pyrelands_venom_staging.py read once: nothing significant; READ-CLEAN. 52/52 PASS on the real code; a planted "any hediff is the bite" in _bite_until alone stays green because each row's own `_bite_wounds(born, row)` guard still reads UNMEASURED (correct outcome); planted in the row guards too: 4 checks FAIL | fa38094df1 |
| RIMMANDRAKE_READ_FIX_65A0698693_WITH_FRESH_EYES | test gap fixed, not flagged: the maker check only matched a `command='...'` literal, so a DRIVER constant reverted to `validation.py --live` passed (seen green on the planted maker). maker_seeds now reads every string constant (ast, docstrings and comments excluded); self-planted cases red before, green after; real maker green, planted DRIVER revert FAIL. test_table.json: 50 bars == locked_bars, every decides/supports resolves, every live command is the northstar driver or an existing standalone script; READ-CLEAN | 93c675d544 (test), fa38094df1 (review record) |

No live pass: no change touches an in-game check (one offline selftest edited).
