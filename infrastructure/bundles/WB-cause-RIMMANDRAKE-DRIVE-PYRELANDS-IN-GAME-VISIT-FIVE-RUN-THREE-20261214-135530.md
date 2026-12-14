# WB-cause-RIMMANDRAKE-DRIVE-PYRELANDS-IN-GAME-VISIT-FIVE-RUN-THREE-20261214-135530 (Ignition, cause RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_FIVE_RUN_THREE)

Detached BENCH run, item RIMMANDRAKE_SHIELD_IGNITION_EYES_UNDER_SEALED_HELMET. Started 2026-12-14 5:58 AM PST. Restarts: 0.

## Members and outcomes

| member | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_SHIELD_IGNITION_EYES_UNDER_SEALED_HELMET | REAL | fixed: Breathing.cs ReadGear reads eye cover through RM_BreathingRule.GroupHoldsEyes (Eyes or FullHead) and NativeGearEyeProtection (native seal 0.95, cover 0.5); case game_rules/sealed_full_head_gear_protects_the_eyes red 46/47 then green 47/47; selftest_ignition.py 11/11; RED SEEN T_KERNEL_AND_CENSUS; fresh read 751f6e2753: no finding on the change (it repaired an unrelated tar-smoke test gap, 6b4055c014) | 751f6e2753 |

## Not tested
- Live: the masked pawn's eyeProtection and RM_EyeSting against the bare pawn's in Pyrelands sc_smoke_weather_chokes or Ignition sc_breathing (routed part of the split, who=review; resumes at the next in-game visit).
