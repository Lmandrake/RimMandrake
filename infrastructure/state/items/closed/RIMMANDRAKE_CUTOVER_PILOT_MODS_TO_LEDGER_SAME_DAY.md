# RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY

Plan step 4 (`design/plans/2026-11-15-holder-pipeline-fusion-build.md`; spec `design/specs/2026-11-15-holder-pipeline-fusion.md` §3.2 and §3.8 step 4). After a mod's shadow views have agreed with its old files
(compare every dispatcher tick for a few days, and a judge who did not write the backfill reads the packet against the
old files), archive its hand-written stores read-only with their provenance and redirect or refuse every writer to them,
on the same day for that mod. Spec §4.10: "A ledger plus old files still written is store number 18."

## spec

- Shadow compare at every dispatcher tick (`modledger_backfill.compare`), its result recorded; cutover per mod only when
  it agrees, or each disagreement is a named, explained difference (the Explosive Knockback compare at 872a7657e2: the
  journal says every in-game scene is UNRUN against 112 backfilled live rows; stage.json's `stage` is the Designer's inner
  step 5, a homonym; stage.json's blocked_on still names a refusal the lock lifted; 16 FIXED blind faults carry no judge verdict).
- `journal.md` and `version/stage_record.json` become generated views or move to `archive_pre_ledger/` read-only. `stage.json` is not in this cutover (DESIGN DECISION 2026-11-18 on this item): it stays the Designer stage machine's own state store and the mod ledger reads it, built by RIMMANDRAKE_KEEP_STAGE_JSON_DESIGNERS_LEDGER_READS_HOMONYM_NAMED.
- Every module writing those two (measured 2026-11-18: maturation_autonomy.py, maturation_rescue.py, Utils/maturation_now.py)
  writes through `modledger append` instead, or is refused.

## verify

Acceptance test: `python3 src/RimMandrake/rimflow/acceptance/modledger_cutover_accept.py ExplosiveKnockback GimmeSomeSlack FlowWorks`
— expected `PASS 10/10` once `stage.json` leaves the test's list (it was 13/13 with it). Watched failing at filing on 6a171f08f2: `FAIL 12 of 13` (every old store hand-written; 8
candidate writers outside modledger; only Explosive Knockback's ledger lint passed).

## criteria

- the acceptance test passes; the pipeline door tests stay green; nothing old is deleted (archived with provenance).

## What the card said

<!-- answered 2026-11-30T00:49:45Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** Asked Sun Nov 29, 4:23 PM PST. SteveDesktop's fast work disk is 79 GB, with 26 GB free (measured just now). After Wednesday's account reset, SteveDesktop is meant to go from 2 ticket runs at a time to 6, and each run needs its own copy of the repo (1.6 to 5 GB). The two biggest users of the disk are three 'check trees' (15 GB; a check tree is a ready copy of the repo in which a publish runs its checks, so three publishes can check at the same time) and the repo store (14 GB in 126 pack files, never repacked). You ordered on Nov 25 that all of this stays on the fast disk. (Hard to read? Type STE, Binding or Both for a rewrite.) How should SteveDesktop get room for six runs?
**Picked:** One check tree, and repack (Recommended)
**Its description:** Why: it frees the most room at no hardware cost. Buys: 10 GB measured, plus what the repack of the store gives (not measured yet). Costs: publishes on SteveDesktop run their checks one at a time, so a publish waits longer when several runs end together. Recommended: most room for the least loss.
**Other options:** Repack the store only · Stay at two runs · A bigger fast disk

**Question:** This is from the one-week study that I opened for you this morning. A half-finished job would move the stage records of three mods (ExplosiveKnockback, Gimme Some Slack, FlowWorks) out of the files that the pipeline writes today and into a newer per-mod ledger. The study measured three things: no stop of the week came from the old files; the new ledger copy is behind them (the two agree on 4 of 8 readings for each mod); and to finish means to rewire the store that every stage move writes. There are only two courses, because a pause is what we have now. Should we finish this move or drop it?
**His words:** Rather than dropping it can be put it behind finishing those three mods to pipeline finish stages?
**Other options:** Drop it (Recommended) · Finish it

**Question:** The same study proposes one test that has not run. A helper would lose a run's result on purpose, in a scratch area and never on a real mod, at three points: the launch, the result and the stage move. The test shows whether the pipeline then repeats a stage move or loses a result. That kind of failure happened for real this week: 23 SteveDesktop runs succeeded, Archmagi read 'no result', and it ran them again. Both causes were repaired. The cost is one helper run of 5 to 15 million weighted tokens (an estimate, about 50% sure). The system account is spending faster than it can keep up until Wednesday. When should this test run, if at all?
**Picked:** After Wednesday's reset (Recommended)
**Its description:** Why: learn whether the repairs hold without taking tokens from the Pyrelands walk and the FlowWorks art. Costs: three more days in which a repeat of the fault would be found only on a real mod. Recommended: the answer is worth having, and nothing needs it this week.
**Other options:** Now · Do not run it

**Owed by this card** (the close names where each was done or filed): needs it this week
