# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261214-001224 state

Worker run 1, 2026-12-13 (detached, SteveDesktop clone RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3.det). One member.

## Done
| member | outcome | commit / reading |
|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_C29B92B3 | REAL, fixed in the guard | `selftest_pipeline_control.py` red (2 failures: `walk_look.py:294 _malformed_limit uses judge.malformed_limit (coverage_malformed) WITHOUT the store`) on 3c2fb2dfe6. `walk_look._malformed_limit` bounds re-asks of one judge part (`asks <= limit`); it counts no malformed coverage verdict, so a `cov-bad` grant must not reach it. Same case as the existing `refusal_contract.submit` exemption: both now sit in one `SHARED_SETTING` table keyed on (file, function, setting), and each body must still read `CS.setting(<setting>)`. Green after: PASS, 0 failures. |

## Next, in order
Fresh read of `src/RimMandrake/rimflow/selftest_pipeline_control.py`, then close with the published sha.
