# LeaningScrub: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

LeaningScrub entered the pipeline on the owner's word: "Could we do steps 1 and 2 using GPT for the remaining Biomes? That
would be a LOT of user interaction that I could help with today too." (OWNER, 2026-11-15 ~4:30 PM PST), with his
correction "I think we DO want a Designer that can run on CODEX." (~4:40 PM PST). Item
RIMMANDRAKE_ADMIT_LEANINGSCRUB_DESIGNER_ON_CODEX_FIRST_PROOF.

## The mod as it stands

- **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-13 12:52 AM PST).
- **Stage now:** Stage 6, in-game acceptance, since 2026-12-13 12:52 AM PST (`version/stage_record.json`).
- **Current work:** Designer Stage 3 rework completed against OWNER:1794835478275153823, pending launcher acceptance of this run's result. Gate A, scenes/floor and showcase structure pass; no implementation or play is certified.
- **Next:** fresh Stage 4 exam of the rewritten artifacts, then coverage/Lock. Prior exam is historical. Owner first-touch certification remains owed.
- **Mod:** src/RimMandrake/LeaningScrub, the RM_LeaningScrub biome in the composed package. No Design Version is locked or handed off.
- **Current bar:** six validated families; sweetline healing included, technology and calling-pyre next version, settings/reload universal floor, no legacy save preservation.
- **Open criterion work:** g12 with the neutral fixer. g1–g11 have design correction claims. The UNTESTED judge verdict stays advisory; unchecked=[].
- **Live look:** existing home/routes/ordered-expedition offer remains unexecuted. Designer holds no bridge and makes no game/restart/deploy action.

## History

- 2026-11-15, BENCH: ranked 3rd of 25 biome mods by measurement (review clean 85/129, testq 3/5 jobs done with 49 PASS
  and 0 FAIL rows, selftests 10/10 green; `D:\ClaudeWork\rimmandrake\conductor\next_biome_mod_20261115.md`). Seeded at
  the Designer (`designer_stage.py init --runner codex --draft`, `maturation.py seed`).

## Stage 3 — rm-role-designercodex-1794799806

Wrote sheet/tree/plan/scenes/floor and supporting source/setting/audit contracts. Gate A, showcase set and stage check pass; result.json is done for this run only.70 leaves,81 planned scenes,7 showcases and7 remainder checks cover71 required units; two absent cuts retain an explicit check. Five proof-contract build items filed without queue priority. No live acceptance, exam, signature or lock inferred. No bridge, game, restart, deployment, mod-code or art action. See write_checks_03.json and record.stage_3. Launcher alone closes/advances the stage.

## Stage 3 retry — rm-role-designercodex-1794806809

The launcher rejected the previous result with 20 reported root-reference errors. The earlier local check passed, and the launcher rejection remains the recorded outcome for that attempt.

This retry checked each reported leaf/root pair against BENCH and Dispatcher. Both checkouts now expose the same eight DRAFT observations at north-star hash 787d3f37799dd51480095df641fcbb8fa8c2c8c9c0083fd261b8b0a666c377e5. All 70 leaves resolve, and each checkout rejects an intentionally missing root. Full result validation passes against both. All 95 primary source hashes match the previous source audit.

Gate A passes, the showcase set is accepted, and designer_stage.py check reports that this run's result.json would be accepted. The existing design remains the submitted Stage 3 product. Current gameplay acceptance, exam, signature and owner first-touch certification remain pending. Per-rejection evidence is in write_checks_03.json. The launcher owns stage closure.

## Stage 4 — rm-role-designercodex-1794815494

The frozen tree and sheet passed the independent Claude Opus exam, 18/18 with zero core false accepts. Six Challenger cases joined twelve Examiner cases before freezing. Two fresh Readers and a fresh Control received only their allowed documents and scenario text. The Control missed the non-raid-weight case after removal of raid_weight and its rule. Raw JSON, session UUIDs, briefs, frozen scenarios and per-reader verdicts are retained under exam_runs. All five helpers were charged580949 weighted tokens, exceeding the500000 run allowance by80949. The task cap retains budget.

Fresh Claude CLI UUID identities exposed an unsupported identity format in the validator. Filed RIMMANDRAKE_ACCEPT_EXAM_SESSIONS_UUIDS_ARE_IDENTITIES, observed two regression failures, and repaired the identity parser with all stage selftests passing. Exam criteria and identity-reuse rejection remain enforced. Live acceptance, coverage, owner first-touch and Lock remain pending. Launcher alone closes and advances this run.

## Stage 2 owner answer — rm-role-designercodex-1794838582

Read OWNER:1794835478275153823 and answered a_root_validation_2 with its exact amendments. Preserved delegated sentence approval. Corrected canonical bar for owner validation before Stage 3 rework; retained all twelve advisory gaps and unchecked=[]. Next-version technology and calling-pyre filed. Settings/current-schema reload remain floor duties, save preservation is out, and sweetline healing is a new explicit obligation. No derived artifact, game or bridge action. Launcher alone closes/advances.

## Stage 3 rework — rm-role-designercodex-1794840775

Bound the official tree to the corrected validated canonical root, preserving delegated sentence and first-showing provenance. Rewrote all derived scope, filed sweetline health and full advisory corrections in the existing five proof/product items, and retained next-version built characterization/removal checks. Catalog: 64 leaves including three instruments and one walk; 82 planned scenes (71 acceptance, five interactions, six explorations); six showcases plus eleven remainder checks account for all 72 required inventory units. All 23 floor lines remain applicable, with no exception. coverage_fixes.json claims g1–g11 and retains g12 routing; original twelve gaps and unchecked=[] are untouched. New exam, signature, actual play and owner certification remain pending. See write_checks_03_rework.json and source_audit_03_rework.json. result.json is for this run only; the launcher alone advances it.

## Stage 4 fresh exam — rm-role-designercodex-1794843033

The corrected validated six-family tree/sheet passed the independent Claude Opus Cold Reader exam: 18/18, zero core false accepts. Twelve fresh Examiner scenarios and six Challenger scenarios were frozen before either Reader. Both full Readers matched every case. The program-created control removed raid_weight and every statement of its rule; the Control accepted the non-raid spillover case that the full Readers rejected. Five actual session UUIDs, exact prompts, raw JSON, parsed verdicts, hashes and charges are retained in design/concepts/LeaningScrub/exam_runs/rm-role-designercodex-1794843033. Helpers consumed 468259 weighted tokens, fully charged. The prior exam/control are archived there as historical evidence. No main design inputs changed; delegated approval, corrected owner bar, advisory gaps and neutral g12 routing are preserved. This is a contract readability exam only. Live acceptance, coverage signature, owner first-touch certification and Lock remain pending. The launcher alone closes/advances.

### 2026-11-16 9:00 AM PST, version change: UNMEASURED to 0.1.0 (by BENCH)

- Why: delegated: steward: the stage record was seeded 2026-11-15 before the 0.1.0 lock and reads version UNMEASURED; opening 0.1.0 (VERSION.json, locked 2026-11-16 by the pipeline per RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME); first version of a new mod, no ordering contest
- The UNMEASURED record (at Designer (Stage 1)) is kept as `version/stage_record_UNMEASURED.json`.
- Was, "Stage now": none
- Record: `version/stage_record.json`.

### 2026-11-16 9:21 AM PST, stage change: Preflight (Stage 2) to Offline build (Stage 3) (by BENCH)

- Why: delegated: steward: Stage 2 preflight run (design/concepts/LeaningScrub/version/pilot_throwaway/preflight_leaningscrub_stage2.py, 18 checks, 10.7 s, verdict refuse with 1 refusal); planted-fault run refused 18 of 18
- Checks passed: order, by, version, hold, preflight_record, steward_confirms.
- Steward confirms: Read version/preflight.json (18 checks: 17 pass, C16 refuse 1), test_table.json (123 bars = locked_bars.json, every bar with a decider, pairs read from coverage_verdict parts and scenes.json requirement/exercises/coverage_rest; 82 scene entries, 81 absent = Stage 3 work under SCRUB_PROVE_*), bars.md (9 locked files, every blob equal at lock commit 06e9b621f6), the held row (owner_look_defects_2026-11-12 row 26 placed on biome_cast). The one refusal, C16 T_WILDLIFE_ZERO_PATHS row Z5 (RM_PyrelandsGiants.cs changed since review), is offline-build work (re-read and re-pin), filed RIMMANDRAKE_REREAD_SCRUB_PINS_AFTER_PYRELANDS_GIANTS_MOVED; not a spec fault. 10 game reasons (exploration/interaction scenes) were written by the table maker from each scene's kind, marked why_game_by, for the Stage 4 challenger to judge.
- Was, "Stage now": - **Stage now:** Stage 2, preflight, since 2026-11-16 9:00 AM PST (`version/stage_record.json`).
- Was, "Waiting on": none
- Record: `version/stage_record.json`.

### 2026-11-16 9:52 AM PST, offline build: four scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_MANY_BARS_LEFT wrote `scene_arm_food`, `scene_arm_regrowth`, `scene_bloom` and `scene_cuts` in `src/RimMandrake/LeaningScrub/validation.py` (each with designer_stage scene-begin, a recovery save reloaded in finally, and its controls), proved against the fake game in `selftest_leaningscrub.py` (138/138 healthy, 17 new breaks each red on its own component), all UNRUN in game until Stage 6; bars not runnable 123 to 115. `sc_acoustic_payload` and `sc_native_cast` are not written: see the item's LEFT OPEN note.

### 2026-11-16 10:10 AM PST, offline build: ten scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_MANY_LEFT wrote `scene_native_cast`, `scene_pyre_beliefs`, `scene_pyre_ritual`, `scene_acoustic_payload`, `scene_concealment`, `scene_cane_fuel`, `scene_colony_walk`, `scene_floor_runtime`, `scene_settings` and `scene_floor_persistence` in `src/RimMandrake/LeaningScrub/validation.py`, each with a pure checker the scene also shows refusing injected readings; watched red against the fake game before its behaviour was modelled, then green in `selftest_leaningscrub.py` (180/180 healthy, 147 breaks each red on its own component). All UNRUN in game until Stage 6. The settings census found `shirrelGlideEnabled` missing from the suite's DEFAULTS (added from the source). Dead cane's premium credit and heat bonus are not built in C# (`RM_DeadVenomvine_Fuel.xml` only admits it to the wood filter), so `sc_cane_fuel` is expected red at Stage 6. Bars not runnable 115 -> 104.

### 2026-11-16 10:47 AM PST, offline build: six scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_BARS_LEFT wrote `scene_crown`, `scene_cruststar`, `scene_creep`, `scene_removed_save_preservation`, `scene_floor_payload` and `scene_floor_recovery` in `src/RimMandrake/LeaningScrub/validation.py`, each with a pure checker the scene also shows refusing injected readings; watched red against the fake game before its behaviour was modelled (27 components not PASS), then green in `selftest_leaningscrub.py` (211/211 healthy, 163 breaks each red on its own component). All UNRUN in game until Stage 6; `sc_crown` launches flyers and runs only with the owner present. Expected red at Stage 6: `sc_cruststar` (grazing is not built in C#), `sc_removed_save_preservation` (the RM_DefAliasDef aliases and the hidden `RM_Faction_CombHolds` still ship), `floor_payload` text (`RM_SweetlineWool` still promises bark-wardens: RIMMANDRAKE_STRIP_SCRUB_TEXT_WARDENS_CUT_BUT_STILL_SLEEPING). The floor_recovery probe found `_setting` restoring DEFAULTS instead of the captured value; it now restores the value it found. Not driven live (in the scene docstrings): an Explosive Growth soak pass, a smothered emitter, a sown neighbour. A fresh Opus review (9 findings) was folded in: vanilla's "Mature." inspect line read as full growth, creep controls counted map-wide and UNMEASURED until the on arm reaches the test emitters, crown arrivals ordered, no owner hold for a crown scene that never ran, the recovery restore unguarded and a restored-but-open recovery refused, Source/Kernel scanned, and the log window judged only between its own sentinels (drain_log keeps no cursor); `_setting` warns when it captures an off-default value. Still open from it: the creep guards are not read back after placing (a guard that failed to place reads as a taken cell, a false FAIL), and aliases added under Patches/ are not scanned. Bars not runnable 104 -> 95.

### 2026-11-16 11:42 AM PST, offline build: seven scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINETY_FIVE_BARS_LEFT wrote `scene_fire_bias`, `scene_ix_fire_accountability` (owner_review hold), `scene_dripping`, `scene_felt_comfort`, `scene_home_routes`, `scene_ix_route_growth` (live, UNRUN in game until Stage 6) and `scene_economy_observer` (offline; `python3 src/RimMandrake/LeaningScrub/validation.py scene_economy_observer` runs it, 2 PASS) in `src/RimMandrake/LeaningScrub/validation.py`. Each keeps its verdict in a pure checker that a row shows refusing injected readings, and the observer was watched red under four mutations. `selftest_leaningscrub.py`: 239/239 healthy, 176 breaks each red on its own component (13 new). A fresh Opus review (12 findings) was folded in: fires lit at size 1.5 (vanilla spreads only above 1); the accountability field read alone; a sub-threshold unrelated fire; bystanders 9 cells off the fuel; route A's zone counted as storage; a walled site so A and B are the only corridors; geometry mirrored to the wind; research and invasion preconditions UNMEASURED when absent; harvester Plants 20; removed felt destroyed before the read; the observer given accrue, transfer and pay-debit events. Expected red at Stage 6: maker pursuit (no witness service in C#); developed-ground rows, because Walking's destination test (`RM_VenomvineForms.cs` Walk: no plant, no edifice, CanEverPlantAt) does not exclude zoned or roofed soil the way creep's NaturalFree does. Live UNMEASURED until an instrument exists: `sc_dripping`'s second harvest (no bridge tool sets an existing plant's growth in place; growDays 12) and its clean-start arm (`LSCRUB_DRIP_STARTUP`, a fresh launch). Bars not runnable 95 -> 86.

### 2026-11-16 12:12 PM PST, offline build: five scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_EIGHTY_SIX_BARS_LEFT wrote `scene_gale_drawing` and `scene_fuzzviper` (owner_review hold), `scene_stamping`, `scene_maker` and `scene_floor_visual` in `src/RimMandrake/LeaningScrub/validation.py`, all live and UNRUN in game until Stage 6 (`bridge: src/RimMandrake/LeaningScrub/validation.py scene_<name>`); the selftest's fake game gained their behaviours and 18 breaks (268 components healthy, 194 breaks each red only where named). Bars not runnable 86 -> 78. Expected red at Stage 6: `stamping_base_binding` (no franchise-free stamper ships), `scene_maker` (the witness/trail kernel and shared evidence store are unbuilt), `scene_fuzzviper` (the run-wall ambush is a STUB). `scene_floor_visual`'s blind read and art-eval rows need a judge's files (`LSCRUB_BLIND_READ`, `LSCRUB_ART_EVAL`), and the Gale's isolated material-loader arms need a fixture hook that does not exist.

### 2026-11-16 1:20 PM PST, offline build: five scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_SEVENTY_EIGHT_BARS_LEFT wrote `scene_gale_exposure`, `scene_working_wind`, `scene_raid_weight` (reads weights only, never fires a raid), `scene_hollow` (owner_review hold) and `scene_hoard` in `src/RimMandrake/LeaningScrub/validation.py`, all live and UNRUN in game until Stage 6 (`bridge: src/RimMandrake/LeaningScrub/validation.py scene_<name>`); the selftest's fake game gained their behaviours (307 components healthy, 220 breaks each red only where named). Bars not runnable 78 -> 70. Expected UNMEASURED at Stage 6 until a reader exists: `raid_weight_gale_only` and `raid_nonraid_unchanged` (no bridge tool reads `ChanceFactorNow`), `exposure_live_capacity_reduced` (`jawa/pawn_health` reports no Hearing/Talking level), `hollow_crawl_job` (the mod ships no crawl job). Both code files DIRTY until reviewed.

### 2026-11-16 2:12 PM PST, offline build: five scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_SEVENTY_BARS_LEFT wrote `scene_wind_plain` and `scene_lee_reveal` and `scene_island_land` (owner_review holds), `scene_ordered_travel` and `scene_lure` in `src/RimMandrake/LeaningScrub/validation.py`, all live and UNRUN in game until Stage 6 (`bridge: src/RimMandrake/LeaningScrub/validation.py scene_<name>`); a fresh Opus review's eight findings were fixed before landing (lee read only after the 60-tick ripple pass catches up, exits walked from the start itself, lure eats counted per fruit thing). The selftest's fake game gained their behaviours (341 components healthy, 247 breaks each red only where named). Bars not runnable 70 -> 59. Stage 6 runner sets `LSCRUB_WIND_TILES=a,b` and `LSCRUB_ISLAND_TILES=a,b,c`; expected UNMEASURED until a reader exists: `windplain_live_wind` (`LSCRUB_WIND_HOOK`, no tool reads `WindManager.WindSpeed`) and `island_start_clear_exits_walkable` (`LSCRUB_ISLAND_START_HOOK`, `PlayerStartSpot` is never saved). Both code files DIRTY until reviewed.

### 2026-11-16 3:23 PM PST, offline build: five scene entries (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FIFTY_NINE_BARS_LEFT wrote `scene_rearing`, `scene_quench` and `scene_pillowmoss` (owner_review holds), `scene_proximity_hatch` and `scene_ribbon_route` in `src/RimMandrake/LeaningScrub/validation.py`, all live and UNRUN in game until Stage 6 (`bridge: src/RimMandrake/LeaningScrub/validation.py scene_<name>`); a fresh Opus review's four findings were fixed before landing (pillowmoss edge read one cell past the moss and its edge/dry rows UNMEASURED without fog wetness, ribbon gap UNMEASURED when the whip neither hunted nor moved, off-canopy concealment UNMEASURED when that whip left the read area). The selftest's fake game gained their behaviours (371 components healthy, 272 breaks each red only where named) and a `# selftest-timeout: 600` tag (it CRASHed at the 240 s default). Bars not runnable 59 -> 52. Stage 6 runner sets `LSCRUB_MESSAGE_HOOK`, `LSCRUB_REVEAL_HOOK`, `LSCRUB_PILLOWMOSS_HOOK`; expected UNMEASURED until a reader exists: `rearing_gale_masks_alert` (no Messages reader), `rearing_reveals_concealed` (no tool reads InvisibilityComp), every pillowmoss behaviour row (condensation is a STUB, no wetness reader), hatch near/control rows unless `mandrake.rm.proximityhatch` runs; ribbon route/gap/readable/hunt rows red until canopy confinement ships (STUB in RM_LeaningScrubFauna.xml). Both code files DIRTY until reviewed.

### 2026-12-11 5:36 PM PST, offline six-bar check batch (Codex)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FIFTYTHREE_BARS_LEFT_RUN_TWO built sc_rollbug (rollbug/carrion), sc_ruins/sc_camps deferred read-only characterization, sc_route_observer and sc_scent. New scripted observation tests pass; route instrument reads 1,357 cases. All 14 runnable offline table commands pass after restoring the full checkout. Bars not runnable: 52 -> 45 (six assigned plus shared upwind_scent). Live gate remains closed on unfinished whole-mod build/challenge; no live pass or game-unavailability claim. Independent census records all locked bars/contracts/plan effects. Sealed read repaired scent-range discrimination, expired route permission, carried-corpse completion, payout counts and characterization reads, with red-first regressions. Table-maker now runs offline scene entries and retains current certified runs; version/evidence holds commands and planted-fault proofs.

- 2026-12-11 7:31 PM PST — RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FORTYSIX_BARS_LEFT built isolated captured-observation entries sc_shedding, sc_shokka and sc_shirrel_flight for six locked bars (fd4e88f71815), with sealed visual-look contracts, 14 instrument tests, 240 valid generated arms and 1417 malformed-channel cases. Fresh reader repaired stationary-prey acceptance and the capture-tampering test (cd12677567c); planted wrong-world faults turn three tests red, then all 14 pass. Table coverage moves 45 -> 39 bars not runnable. Lossless gzip evidence and its preflight reader are built/tested (a72efcff3be1); existing textures were hydrated to run the older art checks. Live pass remains gated by the incomplete build and blind card; no game was driven, no flight was tested, and no UNRUN was invented.

### 2026-12-11 8:16 PM PST, assigned Stage 3 offline checks (BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FORTY_BARS_LEFT built five captured-observation entries for Stall wait, Stall predation/concealment, Sleeper and Smother claim; synthetic healthy/corrupt packets verify the instruments, not the mod. Range and two dense later-pass scenarios are in version/evidence/stall_forms_range.md and stall_forms_live.md. Independent census reconciles Source and preserves unbuilt product gaps. All 16 runnable offline commands pass on current input hashes; bars not runnable 39 -> 32 (shared stall_wait also resolves). Code e084790c1b80 and fresh-reader repair 25b3b18b7fd3 are landed. No live pass or UNRUN assertion: the whole-version build/challenge gate is closed.

### 2026-12-11 9:39 PM PST, assigned Stage 3 ecology checks (Codex)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_THIRTYTHREE_BARS_LEFT built isolated captured-observation readers for Strangler, Sweetline landmark/canopy, Sweetline felt bank and Surrik (four deciders, six assigned bars). Eleven offline instrument tests cover 1568 generated valid arms, corrupted/missing channels, packet provenance, sealed identity and integer/geometry challenges. Independent census preserves current product gaps. The exact later-pass commands and two overlapping scenarios are in version/evidence/ecology_checks/live.md. No live pass or unavailable-game UNRUN is asserted while the whole-version gate is closed. Table-maker regeneration and planted-fault proofs accompany the landed evidence; no bar, version or stage was changed.

- Ecology batch evidence: readers and timeout/output repair landed in 62a51ffee557; the sealed bank-credit/payout repair and distinct target-preference regression landed in 216b8a8bc628. The legacy suite passes in 552.64 seconds; all 17 existing runnable offline commands pass. Bars not runnable fall 32 -> 24 (six assigned plus shared tree_landmark/tree_bank). The whole-version witness check, 34 census build faults and live gate remain open for their assigned later work.

- 2026-12-11 10:45 PM PST — RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_TWENTYFIVE_BARS_LEFT built Sworn, Sweetline shed/scratch/healing/traces and Tanglefuzz captured-observation readers offline (67677a20187c), with independent census e7c7131f659f and sealed healing-control repair 5f4add414dfe and subprocess-control test repair 1c1369866321. Seventeen instrument tests cover 2025 generated arms and 1927 omitted channels; all 18 runnable offline table commands are green on current inputs, and the current instrument test has a recorded planted-fault red. The table-maker fixture also checks all six command registrations without running live readers. Bars not runnable: 24 -> 13 through five shared aliases. Exact later-pass commands and two overlapping collection scenarios are in version/evidence/six_checks/live.md. No live pass or unavailable-game UNRUN is claimed: the whole-version build has 34 faults, witness_observer remains missing, and the blind/live-plan gate is closed. No bar, version or stage changed.

- 2026-12-11 11:32 PM PST — RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FOURTEEN_BARS_LEFT built isolated Twitcher and Thornhold quill/den observation readers for all five assigned bars (06f66cb6f33d), with sealed unreadable-clock/table-wiring repair 53bb21f19c96 and table-maker fixture repair 49295eef6786. Thirteen instrument tests pass; all 19 runnable offline commands are green, with a current planted recovery-fault red recorded. Bars not runnable: 13 -> 8. Range and one dense overlapping collection lane are in version/evidence/thorns_range.md and thorns_live.md. No live run or unavailable-game UNRUN is claimed: 34 whole-mod build faults, witness_observer and the blind/live-plan gate remain open. Maker reads CLEAN; whole-mod code review still has unrun live bars. No bar, Design Version or stage changed.

- 2026-12-12 01:08 AM PST — RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_NINE_BARS_LEFT built isolated contact/Walking/Weeper observation readers for four assigned bars (22396f976d8b, absent-component repair 76b47e1c0c90), with eighteen offline instrument tests, per-form matrix, production onset/budget checks, sealed-look contracts and one dense later-pass lane in version/evidence/vines/live.md. Planted ignored-violation fault reads red; all twenty runnable offline commands are green on current hashes. Bars not runnable: 8 -> 4. Source/Defs, census, locked bars, Design Version and stage are unchanged. No live pass or unavailable-game UNRUN is claimed while whole-version build/blind/live-plan gates remain closed. Sealed routing regression ae70d8a31beb and a red-first master-off barrier reader repair retain the independent shared contact service. Float32 metadata is accepted while exact free/block threshold witnesses remain mandatory. Sealed Weeper ordering repair 3314e5e8da46 and snapshot-credit pipeline fix f88375615759 accompany the final evidence.

- 2026-12-12 01:47 AM PST — RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FIVE_BARS_LEFT built isolated sc_wind_audio, sc_vaporator and sc_witness_observer entries offline (720d28e2cbc6; audio-manifest seal binding f8ea4f00f761; sealed repair 897203754e79), with 13 instrument tests, 922 witness cases and planted-fault reds for sc_witness_observer/T_WIND_WITNESS_CHECKS. All 22 offline commands pass on current inputs; bars not runnable 4 -> 0; maturation next passes runnable coverage and judge_certificate. Independent census 37bc4006d83a retains 32 unbuilt production effects. The live collection contract is version/evidence/wind_witness/live.md; no game or live pass was taken, no unavailable-game UNRUN claimed, and no bar, Design Version or stage changed.

### 2026-12-12 03:17 AM PST, offline implementation batch (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT built the missing route, shared witness/property, native ecology/finite-arm, sweetline healing, smother/fuel, saved form-display and hazard-control mechanisms; moved thunderstep to its native dependency set; removed Scrub preservation and repaired affected faction/rehome guards. The main offline harness reads 365/365 healthy components with 270 planted breaks caught after joining the colony driver; its dedicated protocol adds 127 cases and 15 native replay adversaries; per-mechanism generated checks and red-seen records are beside the table. Runnable-bar gaps remain 0 of 123 before and after. The joined colony-walk driver now stages and reads original native job/record/resource identities; the independent delta census and production saved-range bindings remain in this same build run; no live acceptance, Design Version or stage change is claimed.

### 2026-12-12 7:14 AM PST, stage change: Offline build (Stage 3) to Blind challenge, tests first (Stages 4 and 5) (by RUNNER)

- Why: Offline build complete: every exit test passes, read beside the live builder run rm-codex-job-5303f4f700834e13824cc6f4aef78fb3, which goes on
- Checks passed: order, by, version, hold, every_bar_has_a_check_that_runs, game_side_build, mod_built, table_version, one_round, judge_certificate.
- Steward confirms: the program's reading of the exit on c27d02c917f0: every exit test passes, read beside the live builder run rm-codex-job-5303f4f700834e13824cc6f4aef78fb3, which goes on
- Card: offline_build
- Card by: program
- Card commit: c27d02c917f0ff1f4da1f5673426322a885405a6
- Blind cycle 1 of this visit (1 in all).
- Was, "Stage now": - **Stage now:** Stage 3, offline build, since 2026-11-16 9:21 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-11-16 9:21 AM PST).
- Record: `version/stage_record.json`.

### 2026-12-12 08:34 AM PST, native saved-range observation boundary (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT added shipped weather, Stall, home-route, all-map flight, vine, ecology, fire and property observation exports. Actual rebuilt DLLs expose 27 callable methods; the compiled read-only callback guard checks 351 methods without initializing Unity. Original witness loopbacks now remain in the bounded trail (1177 producer cases); Ribbon inspect text reads the same canopy gate as its route decision. Native walk observation preserves decisions and random draws in 196 cases. All checks are offline instrumentation evidence; saved-range family integration, the refreshed table/red certificates and the gated live pass remain in this same run. No locked bar or Design Version changed.

### 2026-12-12 10:18 AM PST, native observation fidelity and decision seams (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT added original pre-damage capture identity, exact finite numeric JSON, actual production timing/retention and Sweetline observation exports. Forms reject unrepresentable deadlines before effects; the shipped Crown decision is runnable offline and its actual compiled callers are checked. The offline ranges include terminal capture replacement, every IEEE exponent/sign region, 2460137 timing cases and 2251 Crown decisions plus eight caller links. Actual game acceptance, refreshed table/red certificates, independent census and the landed live plan remain in this builder run; no bar, Design Version or stage changed.

### 2026-12-12 11:46 AM PST, saved-family offline protocols (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT built native saved-family protocols for weather, home, ecology, fire, Stall/Sleeper, Sweetline and loaded persistence. All 26 affected offline commands pass; the main harness reads 365 healthy components and catches 271 planted breaks. Original saved branches retain measured stage metadata, the actual first colony walk is timed before reload, and the prior-save addition precedes fresh map staging. Final table/red certificates, native integrations and gated live acceptance remain in this run; no locked bar, Design Version or stage was changed. Evidence: version/evidence/range_build/summary.json.

### 2026-12-12 12:40 PM PST, native grounded concealment and vine protocols (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT integrated narrow player Ripple targeting, passive original render/Hunt observations, native vine/form counters, immutable startup observations and opt-in original-ID physical progress scopes. Actual production build passes 51 export signatures and a 655-method direct-writer scan; both native API versions compile, 390 shipped progress decisions and 4612557 native targeting checks per version pass. The current maker reads all 75 offline commands green and 0 of 123 bars not runnable. Vine protocols include genuine same-build process restart, completed harvest/research/sow/craft/use chains and original native deposition/decay; their 39 tests, 22 startup controls and eight owner-collector controls are offline instruments. No game or flight ran. Final fresh capture hooks, refreshed certificates/census and the gated immutable pass remain in this run; no bar, Design Version or stage changed.

### 2026-12-12 01:18 PM PST, native fault certificates (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT recorded eight central planted-fault red runs for the shipped vine protocols, original process restart, combined Crown capacity, native progress identity, callback containment and Ripple protocols/targeting/ABI; every patch was reversed. The restored-source green logs are in version/evidence/source4_red_green. The maker now registers the saved-family capture and lifecycle checks with their actual contract inputs; final integration, table, independent census and gated live acceptance remain in this run. No game, flight, locked bar, Design Version or stage changed.

### 2026-12-12 01:33 PM PST, proof cancellation repair (by BENCH)

- RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_ONE_BARS_LEFT repaired the Source4 cancellation fault after the automated tip check reverted b3cd4dc0b6b4 in 92ab4d1da8d. A real UI-failure fixture first showed both Dripping runtime switches leaked; restoring settings scopes now cover the UI/harvest and matched lash/rearing/quench mode writes. Two further home-cap/recovery cancellation paths are repaired. The 41 vine tests and the whole proof-restoration guard pass; exact red and green evidence is under version/evidence/source4_restore_repair and version/evidence/proof_restore_range_repairs. Republication uses the official ejection/repair path; no live game or flight ran.

### Conductor interventions

- CONDUCTOR INTERVENED (stage 6, 2026-12-13 12:52 AM PST, kind decision): Blind cycle 1 of LeaningScrub 0.1.0 reads exit met on origin/main: lane 1 of 126 rows with 2 FAIL fixed at c5c5e43071, reruns PASS, 3 offline bars with 3 deciders rerun PASS; the Conductor's read of the two observer fixes (4a1325f739) found one fault, fixed at d4e4e6c80d, and a fresh Sonnet reader that made neither fix read d4e4e6c80d once and found it sound; the certificate rerun published 03df7dfbf1 and judge_certificate passes. What is left (the not_kernel rows and the planted game-side faults) only Stage 6 can decide. Source: maturation.py advance by CONDUCTOR, cycle 1.

### 2026-12-13 12:52 AM PST, stage change: Blind challenge, tests first (Stages 4 and 5) to In-game acceptance (Stage 6) (by CONDUCTOR)

- Why: delegated: stage advance on evidence; the round allowance is spent, so the Conductor decides
- Checks passed: order, by, version, hold, steward_confirms, exit_met, judge_certificate.
- Steward confirms: run rm-detached-bench-rimmandrake-judge-leaningscrub-blind-cyc-1797148518 (closed at 3f13f0e0a8), verdict read: cycle_1/SUMMARY.md exit_met true, problems_open 0; fix reviews complete with the validator run rm-detached-bench-rimmandrake-read-the-reader-s-fix-d4e4e6-1797151508 (d4e4e6c80d sound)
- Conductor decision: Blind cycle 1 of LeaningScrub 0.1.0 reads exit met on origin/main: lane 1 of 126 rows with 2 FAIL fixed at c5c5e43071, reruns PASS, 3 offline bars with 3 deciders rerun PASS; the Conductor's read of the two observer fixes (4a1325f739) found one fault, fixed at d4e4e6c80d, and a fresh Sonnet reader that made neither fix read d4e4e6c80d once and found it sound; the certificate rerun published 03df7dfbf1 and judge_certificate passes. What is left (the not_kernel rows and the planted game-side faults) only Stage 6 can decide.
- Was, "Stage now": - **Stage now:** Stages 4 and 5, the blind challenge (tests first), since 2026-12-12 7:14 AM PST (`version/stage_record.json`).
- Was, "Waiting on": - **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-12 7:14 AM PST).
- Record: `version/stage_record.json`.
