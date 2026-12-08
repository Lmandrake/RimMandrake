# FlowWorks 0.2.0 pipeline readiness

Read 2026-12-08 between 2:10 PM and 3:05 PM PST against origin/main `55e2b338c85` to `a79da69385`, by the BENCH helper of
item `RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN` (Opus session on the Work Desktop; reruns on
Archmagi; no model tokens, no build, no deploy, no game). It replaces the reading of 2026-12-05 4:20 PM PST (git holds
it). FlowWorks has since run its build, its blind round and in-game visit 1, and is on the road back to the Offline
build (since 2026-12-07 9:02 AM PST). It is OFF by pipe (act `ct_000782`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-08 3:05 PM PST) for the pipeline: no row reads BLOCKS and every component was looked at. The
certificate was bookkeeping only, and the zero-token rerun cleared it: `maturation.py certificate FlowWorks --run`
reran 122 tests and then 25 more after the media fix below. The certificate reads **OK** (78 bars), landed at
`fa9c475ad27`. Three judge briefs on the later path (`live_game`, `repaired_check`, `walk_brief`) still read CALIBRATED with "a calibration is due": a rerun does not clear that, and it is RARE (row below), not a block. 

The mod's own next step waits on two things. Neither is a pipeline fault, and both are mod work on the road back:

1. `RIMMANDRAKE_WATCH_FLOWWORKS_MOAT_WALKER_STOOD_ON_LEAF_ANCHOR` is open and BLOCKED on the user's and the Conductor's
   decision ("read, do not fix; change no mod code and no bar"). `maturation.py next` refuses `road_back_items` on it.
2. `mod_built` reads NOT BUILT: `version/build_state.md` (last changed in `622530b98f`) is older than the mod's own
   source change `4f448bc657` (visit 1, "the five stage-6 live proofs read the staged map"). A run that did not write
   that code reads the change against the rows.

Real defect in FlowWorks content, from mod work after the 2026-12-05 reading: `Utils/selftest_hose_replay.py` FAILs on
current bytes, rerun on Archmagi at `fa9c475ad27`: "HoseRelay.cs(440,51): error CS0103: The name 'ReelCoverGrid' does
not exist". `4935dd786b` (authored 2026-12-05 6:06 PM PST) made `HoseRelay.cs` call `ReelCoverGrid` but did not add
`Hose/ReelCoverGrid.cs` to `Source/Replay/Replay.Sources.props`. The mod DLL and SelfTest projects compile it (both
csproj list it). So the break is in the offline hose replay harness only, and no FlowWorks bar decider reads it. Class:
RARE for this route (a perf harness, not a gate). The fix is one `<Compile Include>` line on the mod's next run
(`polish.md` line 277).

Trap measured in this reading: the first rerun read 14 tests red (art and hose port checks) because the clone was slim
and held no PNGs. With the mod's media checked out, all are green.

## Why this reading differs from the READY of 2026-12-05

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| 122 offline stamps stale (cert REFUSED 58 of 78) | the mod's own Source, changed by its 2026-12-07 visit-1 repairs (`4f448bc657`, `895dafde23`, `271d320d4c`, `f9573fb055`, `de5165db87` and others) and by `9be3901dc1` (2026-12-08, a test bridge fake) | those commits | BOOKKEEPING: the stamps were of the build before visit 1; rerun green |
| `mod_built` NOT BUILT | `4f448bc657` (mod source) | `4f448bc657` | Mod work on the road back, not a pipeline fault |
| Road back open item | the moat walker sighting of visit 1 | ledger | Mod work held for his decision |
| `selftest_hose_replay` | `4935dd786b` (mod source) | `4935dd786b` | REAL DEFECT, RARE |
| `selftest_gravship_rotation_audit`, `selftest_mayrequire_folded` (2:05 AM PST full pass) | mod content (fountain buildings name a fixed direction; the scanner finds 0 FlowWorks guards) | on `polish.md` line 277 | Mod content findings, RARE: not FlowWorks deciders |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, advancing | OFF by pipe, act `ct_000782`, his pause; in `mod_pipeline.advancing`. | Not a ticket: his pause. |
| Offline certificate | Before: REFUSED 58 of 78. After two `--run` passes: OK (78 bars; 96 decider rows grandfathered for red proof). Read again on origin/main `a79da69385`: OK. | Looked. Green. |
| Road back | `maturation.py next`: refused `road_back_items` (the moat item above). | Looked. Waits on his and the Conductor's decision. |
| Offline build card, `mod_built` | Card open; NOT BUILT, 1 fault (above); 80 rows built. | Looked. Mod work. |
| Blind challenge, in-game acceptance cards | Both complete (moved on 2026-12-06 and 2026-12-07). | Looked. |
| Code review status | `check` on `FlowWorksDebugActions.cs`: exit 3, "locked bars green 21 of 80, UNRUN 59" (in-game bars after the road back). | Looked. Not a gate on the offline build. |
| Judge calibration on the later path | `live_game`, `repaired_check`, `walk_brief` CALIBRATED with "a calibration is due". | RARE. |
| Games and list | `Utils/small_list.py` rc 0 (OFF LIST notes only). Locks ArchBig and ArchSmall FREE (1:50 PM PST). | NOT ON PATH for Stage 3. |
| Walk brief and his walk | No completion. | NOT ON PATH now. |

Open items read (43 name or title matches): design and next-version items (dig interface, waves, pit soils, shove into
pit, natural water as pits, tide mark), held art and outside-review reads, Conductor acts, other mods' items (Cracked
Lands, Forge cycle, UtilityCreatures, settings kit), harness items (`RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS`,
`RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS`: RARE, the visit's repairs) and the moat item above.
None is a pipeline fault that BLOCKS this route.

The pipeline flaw that let the stamps go stale while the mod was parked is filed as `RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS` (filed 3:08 PM PST, landed with this list).
