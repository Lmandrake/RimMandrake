# MACBENCH_HANDOFF_202612031934 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202609290416`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
`src/RimMandrake/rimflow/control_snapshot.py` was missing from the Work Desktop checkout again. The file on main is the scan-safe version (plain `python3 -c` over ssh, no base64 since `67b40e7c00`); restore it with `git checkout --` and do not push the deletion, because about 10 live modules import it. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- The Gemini worker on the Work Desktop is STOPPED on his order (2026-12-03): `launchctl bootout` of `com.mandrake.rimmandrake-gemini-worker`, and its stuck `agy --print` session (PID 8986, 15 h on a closed ticket) killed. The plist is still in `~/Library/LaunchAgents/`, so the worker loads again at his next login unless the plist is removed.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `GEMINI_WORKER_WORK_DESKTOP` — stopped by his order, plist left in place; NEXT: restart with `infrastructure/agents/gemini_worker/install_launchd.sh` when he says, or delete the plist if he wants it to stay off across a login

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- On the Work Desktop, `handoff.py` refuses with no seat set; run it as `HANDOFF_SEAT=MACBENCH` (see: this repo's `infrastructure/state/handoffs/MACBENCH_*`).
- `control_snapshot.py` can vanish from the Work Desktop checkout (see: `infrastructure/agents/gemini_worker/CHANNEL_TO_ARCHMAGI.md` Step 4).

## Commits

```
471641c574 ledger: RIMMANDRAKE_FIND_MASK_WEAR_SILENTLY_FAILS_ON_IGNITION_SMALL_LIST home
c1451456c0 RIMMANDRAKE_FIND_MASK_WEAR_SILENTLY_FAILS_ON_IGNITION_SMALL_LIST: s.act.job refuses a Wear of a SHIP-cut apparel (CUT_APPAREL) Second time this trap cost a mod (FlowWorks Apparel_PackJump 2026-11-25, Ignition Apparel_GasMask today); the lesson alone did not stop it. t_a_wear_of_a_cut_apparel_is_refused red before, green after; promise on the scene library page and act.md; lesson merged.
7afcbe5fc0 RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST: the live card waits for the build, the offline cards and a landed live plan New live_plan.py (version/live_plan.md: matrix of locked bars against the smallest set of dense scenarios, PASS/FAIL readings before the run); report_cards live-gate; live-row refuses a run the gate refuses; the tick holds the move into in_game (live_plan_owed). Builder/fixer/holder/driver brief texts: no live test beside a change; fixers run none.
0ab6361b3e ledger: RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST note
0b21006ad6 ledger: RIMMANDRAKE_ENACT_BUILD_FINISHES_THEN_OFFLINE_THEN_DENSE_LIVE_PLAN_BEFORE_ANY_LIVE_TEST claim
12bf1276b0 ledger: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES Conductor answer (the branch waits per mod; nothing lands now)
44f2a3486a ledger: RIMMANDRAKE_FIX_COULD_NOT_LOOK_LINT_TEN_NEW_SITES_OVERNIGHT claim
7c31c40635 ledger: RIMMANDRAKE_STOP_ACCOUNT_PLAN_DOUBLE_SWITCH_FIVE_SEQUENCES_SIM_FOUND claim
b896fe4655 ledger: RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL shape
8cb229cee5 ledger: ops_watch alarm(s) note:WRAPUP_DEBRIS:wrapup.debris_standing
138c1fdf4b ledger: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES clone bundled
b5400297c9 ledger: detached run on RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES ended
fc69fe7b52 RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES: bundle state, group 1 left open
d66f509a75 ledger: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES note
f3f34d337d ledger: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES block
378f04ef41 RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL: diagonal front/back redraw method and its tries diagonal_front_back.py: level the kept east, turn it into a layout guide, edit with [east, guide], fit at the largest lint-passing size; facing_regen LONG BODY hint; facings skill section; daemon swimmer stamp turned diagonal. Tries on four capped long-bodied sets (art_eval diag_longbody_20261203_a-d): Iliss and CrimsonOpee north ACCEPT; Blarth swim and Klorslug_j REGEN for canon gaps of his kept east only. Nothing installed.
b3b99b07d3 polish: art judge brief C1 diagonal sentence split to under 25 words (guiding_prose repair of 5cc9a93ca4)
3b49cc4711 ledger: RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS clone bundled
f1a87b3031 ledger: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES shape
48f0789e89 ledger: detached run on RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS ended
... 57467 more: git log --oneline dc2bd6fe76..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

