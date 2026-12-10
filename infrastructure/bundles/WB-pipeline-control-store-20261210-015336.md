# WB-pipeline-control-store-20261210-015336

Member: RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS (home pipeline:control-store). This bundle carries on
from infrastructure/bundles/WB-item-RIMMANDRAKE-SETTLE-CODEX-LINE-STEVEN-GUARD-VERSION-CONFLICTS-20261209-223314.md
(parts, landed commits and the two waiting acts are recorded there).

## State
- The tip-check pointer (Archmagi ~/rm/tip-check/pointer.json) sat at 3e43d6b3bf0a, held by three reds that were not
  this item's: selftest_report_cards (00d8599edd role caps; fixed b9d97f884f by another run), selftest_settings_legacy_readers
  (fixed 051f29e39b88), selftest_control_settings (green on origin/main 52806d39ff). This run's duplicate report_cards fix
  was dropped (./sync --superseded).
- Commit B (design/specs/2026-12-09-tunables-census/lane_flags_commit_b.patch) applies to origin/main 52806d39ff; its
  three tests are green there (selftest_list_dispatch, selftest_settings_legacy_readers, selftest_control_settings).
- The gate for commit B is concrete: SteveDesktop readers read ~/.local/state/rimmandrake/control/snapshot.json
  (control_snapshot.use_snapshot). At rev 877 that copy carries no ticket_lane.claude_pause.* or
  ticket_lane.codex_lane.{whole_first,gemini,climb} rows. Those rows arrive only when the sender runs code at or past
  670bef5af02d (it sends undeclared rows), that is when the tip-check pointer descends from 670bef5af02d.

## Done 2026-12-09 7:05 PM PST: pointer cc612119a386; lend written (ct_000878, rev 878); the SteveDesktop copy carries the lane-flags rows and steven lent; commit B published (this commit)

## Was NEXT
1. On Archmagi: `./acct account lend steven --why "..."`.
2. On SteveDesktop: the snapshot copy carries the lane-flags rows and account_plan.accounts.steven.lent.
3. Apply and publish commit B with the patch file deleted; close the item with that sha.
