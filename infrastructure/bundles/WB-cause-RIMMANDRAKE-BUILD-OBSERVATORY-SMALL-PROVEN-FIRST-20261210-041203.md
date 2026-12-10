# WB-cause-RIMMANDRAKE-BUILD-OBSERVATORY-SMALL-PROVEN-FIRST-20261210-041203

System: cause:RIMMANDRAKE_BUILD_OBSERVATORY_SMALL_PROVEN_FIRST. Worker: detached BENCH run, 2026-12-09 (PST).

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_PROVE_OBS_REPORT_ON_A_KEPT_GSS_RESULT | REAL (no kept full-live GSS result had a bridge_run still in the bridge call log) | done: live proof_all.py run 62848a8003cc on ArchBig, result kept beside proof_all.py, obs_report line 1 `required checks proven: 0 of 189` joined by bridge_run | close 85afb439f9 at 32cd5261ee |

Fixed without a ticket: RM_ShockFloor used `placingDraggableDimensions`, a field that RimWorld 1.7 does not have. The fix is
`drawStyleCategory Floors`, at 4d41f53bff. The live run's P2 row found the fault: the XML error that Player.log writes on every load.
Untested live: the next GSS load must show no RM_ShockFloor XML error, and the shock floor's designator must offer the Floors
drag styles. GSS live plan scenario `shock_and_liquid_yard` (sc_shock_floor_live) decides it.

Evidence: design/RimMandrake/bridge_validation_observatory/obs_report_62848a8003cc.md,
src/RimMandrake/GimmeSomeSlack/northstar/proof_all_20261209T203434.json.

State: all members have an outcome. Bundle done.
