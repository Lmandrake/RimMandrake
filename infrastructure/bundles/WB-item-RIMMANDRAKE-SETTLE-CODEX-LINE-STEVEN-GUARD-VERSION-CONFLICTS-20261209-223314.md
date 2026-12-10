# WB-item-RIMMANDRAKE-SETTLE-CODEX-LINE-STEVEN-GUARD-VERSION-CONFLICTS-20261209-223314

Member: RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS (home pipeline:control-store; split of 4 parts).
State: LEFT OPEN. Two acts wait on the tip-check pointer (below).

## Parts and state
- game-version-reads-the-props-file: LANDED 14b3ec8ae80b. deploy_def_guard.py and art/gametex.py read
  game_version.expected(). Test: selftest_deploy_def_guard.py game_version_cases (red 28/30 on base, green).
- codex-leave-line-one-home-the-account-plan: LANDED 14b3ec8ae80b. agent_runner.quota_gate asks
  account_plan.meter_answer(points=) (AtLine); role_launch.codex_stop reads at_line; dispatcher_schedule.json
  codex_stop_week_left_pct deleted. Test: selftest_codex_runner.py (red 5 errors on base, green).
- steven-protection-one-home-the-account-plan: CODE LANDED 14b3ec8ae80b (account_plan.accounts `lent`,
  `./acct account lend|unlend`; slot_allocator.lent_accounts declaration retired). LIVE ACT OWED: the lend write.
  Until it runs, Steven reads as owned; his line still holds through account_plan.steps (steven.T30, the schedule step).
- lane-flags-claude-pause-and-codex-lane-in-the-store: declarations LANDED 14b3ec8ae80b; rows MIGRATED on Archmagi
  (store act ct_000876, rev 876). Readers move + file keys deleted: commit B, saved as
  design/specs/2026-12-09-tunables-census/lane_flags_commit_b.patch (tests green; test red 3/3 on base). NOT LANDED.
- polish: 897727ca54df. Fresh read of 14b3ec8ae80b: Gemini, sealed; deploy_def_guard repair 86c37bda80a8 (the reader's).

## Why the last two acts wait
The snapshot sender (Archmagi rm-control-snapshot, dispatch clone) runs the tip-check pointer's code. Until the pointer
descends from 14b3ec8ae80b, an old sender refuses an account_plan.accounts row with `lent` (stops every copy), and it
does not send the lane-flags rows, so commit B would stop SteveDesktop tip-code helpers (work_bundle, list_shape,
list_home call list_dispatch.load_cfg) with SettingMissing. The pointer sat at 3e43d6b3bf0a, held by a tip red
(selftest_settings_legacy_readers: the seat-window-models fallbacks in dispatcher.py and seat_model.py, upstream
604cc59001). 670bef5af02d (RIMMANDRAKE_SEND_UNDECLARED_STORE_ROWS_PAST_OLD_SENDER) makes the sender carry every row once
the pointer passes it.

## NEXT (when `ssh archmagi-wsl cat ~/rm/tip-check/pointer.json` names a sha that descends from 14b3ec8ae80b)
1. On Archmagi, in a clone or export at origin/main: `./acct account lend steven --why "RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS: Steven's protection lives in the account plan"`.
2. In a fresh helper clone: `git apply design/specs/2026-12-09-tunables-census/lane_flags_commit_b.patch`, run
   selftest_list_dispatch, selftest_control_settings, selftest_settings_legacy_readers, then ./publish those five
   paths and delete the patch file in the same commit.
3. Close the item with that sha.
