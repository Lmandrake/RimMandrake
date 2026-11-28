# RIMMANDRAKE_RUN_OWED_VISIT_BEFORE_OLD_TICKETS_WAITED_DAY

## spec

A mod at Stage 6 (in-game acceptance) with a visit owed runs that visit before old-ticket work. Brief:
`D:\ClaudeWork\rimmandrake\conductor\briefs\visit_before_old_tickets_20261128.md` (lines 1 to 6 of "The rule that you
build"). Census that measured the fault: `design/concepts/FlowWorks/version/why_still_0_1_0_2026-11-28.md`.

1. The visit goes first: while a visit is owed and no on-path run is owed or live, the ticket lane starts no off-path
   ticket of that mod, and the tick starts the visit when the runs that change the mod's files have ended.
2. Off-path work may ride along while an on-path fix is open; never after the last one closes.
3. Off-path work returns after the walk of the locked version.
4. A waiting ticket shows a state of its own with its reason (`list_dispatch.py status`, the page).
5. A run that can change the mod's files is live on the mod; a run declared read-only at launch is not.
6. The page names its unit: the visit is the headline; helper launches are split by job.

## verify

Offline selftests on fake ledger, stage record and clock; red on the parent, green on the fix; two planted faults seen
red. Then a read-only replay of the 2026-11-27/28 FlowWorks records, and a read of the live status after `./publish`.

## criteria

- The acceptance tests of the brief pass, each seen red on the present code first.
- The replay time of visit 14 and the live readings are written on this item.

## refs

file: src/RimMandrake/rimflow/maturation_dispatch.py
file: src/RimMandrake/rimflow/list_dispatch.py
file: src/RimMandrake/Utils/maturation_now.py
