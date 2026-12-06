# WreckedMachines 0.1.0 pipeline readiness

Read 2026-12-05 between 3:00 PM and 4:30 PM PST, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_WRECKEDMACHINES_BY_HAND_BEFORE_IT_ADVANCES` on SteveDesktop (no build of the mod, no deploy, no
game). This page covers the route from where WreckedMachines stands (Stage 3, the offline build, parked OFF by pipe)
through the builder's run, the blind round, the live plan, in-game acceptance, the walk brief and his walk. The form is
Graffiti's (`design/concepts/Graffiti/version/readiness.md`). The mod's own work is in `bundle_0_1_0.md`; this page reads
the pipeline that carries it.

## Verdict

**NOT READY** (2026-12-05 4:30 PM PST). Two rows read BLOCKS, and neither lies on the next stage:

1. The judge briefs read UNTESTED (`refusal_contract.status`: `blind_round`, `live_game`, `code_fix`,
   `repaired_check`, `art` and `walk_brief`). A refusal of a blind or live judge does not send work back. It BLOCKS at
   the blind exit (Stages 4 and 5) and at Stage 6. Ticket: `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET`.
2. The attack on in-game acceptance has not reported. It BLOCKS at Stage 6. Ticket:
   `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT`.

The next stage is the builder's own Stage 3 work: the 10 rows of `build_state.md` that are not built
(`bundle_0_1_0.md` steps 1 to 6). No open pipeline ticket BLOCKS that work. So the reading is the same as Graffiti's: the
builder may build now; the blind exit waits for row 1 and the live card waits for rows 1 and 2. That reading is the
Conductor's to confirm.

The smallest acts that clear the route, in order:

1. The Conductor switches the mod on: `./pipe on WreckedMachines --per-ruling
   RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "..."`. Its first run is the builder's Stage 3 run on
   `bundle_0_1_0.md`.
2. The calibration run brings `blind_round` and `live_game` back to CALIBRATED, before the blind exit.
3. `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT` reads before the live card opens.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe and the one-mod order | `src/RimMandrake/rimflow/mod_owner_hold.json` does not name the mod. `./pipe why WreckedMachines` (4:05 PM PST): "BLOCKED OFF by pipe (act ct_000300 at 2026-11-27 04:43:29 PM PST) ... it parks here so that FlowWorks is the one advancing mod". `../journal.md` holds no Conductor hold line. | Not a ticket: the Conductor's act (`RIMMANDRAKE_SWITCH_ON_WRECKED_MACHINES_PARKED_AT_STAGE_THREE`). |
| Offline build card: `mod_built` | Before this pass there was no `build_state.md`, so `maturation.py next WreckedMachines` refused `mod_built` on "build_state.md is absent". This pass wrote it (a run that did not write the code). On a probe commit, `mod_built.py check` reads NOT BUILT with 10 faults, each one a `not built` row: no fault of form, of `where`, of the DLL's `.srchash`, of Defs, of About or of bar coverage. Rows: built 18, partial 9, not built 10, UNREAD 1. | Looked. NOT BUILT is the builder's work list (`bundle_0_1_0.md` steps 1 to 3). By its boundary page the tick reads it as build work and launches the builder. |
| Offline build card: `judge_certificate` | Before this pass the certificate was stale on every bar whose decider's file was edited on 2026-12-02 (the path edits of `76761dccfc`), and four red proofs keyed on the old file versions. This pass recorded the four red proofs again (`T_ONBOARDED_SET`, `T_ONBOARDING_COMPLETE`, `T_SALVAGE_RULE`, `sc_text_names_no_setting`, each with its patch under `evidence/patches/`) and ran `maturation.py certificate WreckedMachines --run`. | Looked: OK on the published build. Any later edit inside `src/RimMandrake/WreckedMachines` makes the checks that read the whole folder stale again; `certificate --run` repairs that with no tokens. |
| Offline tests | `Source/selftest_onboard.py` crashed (`ModuleNotFoundError: selftest_wm_onboarding_table`), filed as `RIMMANDRAKE_REPAIR_WRECKED_MACHINES_ONBOARD_SELFTEST_MODULE_GONE`. Fixed by this pass, test first: CRASH before, GREEN after. `T_ONBOARDING_COMPLETE` reads FAIL in a clone with no media (the PNGs are absent); it is green in a full clone. | Looked. Fixed. |
| Declarations and delta reruns | Measured with the real `rerun_relation.relate` (`design/specs/2026-12-05-wreckedmachines-readiness/replay_wreckedmachines.py`, reading `replay_today.json`). Every one of the 9 real fixes of 2026-11-27, and every one of 12 planted one-statement fixes in the hub files, sends back **27 of 27 live checks**, and 32 to 39 of 43 checks overall (median 37 for the real fixes, 34 for the planted ones). The cause: each live row declares `validation.py` and the whole mod folder. A narrower trial declaration (`validation.py`, the proof members each scene calls, `Defs/`, `Patches/`) still sent back 27 of 27 for the hubs, and it related 0 of 27 for a change to the study comp, the repair jobs, the salvage rule or `Proof.Loaded`, which those scenes do exercise: a stale PASS. | Looked. Keep the whole-folder declaration: it is honest here, and the narrow one is unsafe. The lever is order: every mod change before the counted live pass, as one batch (`bundle_0_1_0.md` step 7, `CLAUDE.md` §The test is built with the item). |
| Blind challenge (Stages 4 and 5) | A first version has only new bars, so the round covers every check. `refusal_contract.status` reads UNTESTED for all six judge families. | **BLOCKS** at the blind exit: `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET`. |
| Live plan and live gate | Before this pass there was no `live_plan.md`. This pass wrote it: three scenarios (`smelter_comes_home`, `ancient_factory_floor`, `switches_off`) run the 27 live checks and decide the 30 locked bars; 15 bars are decided offline in part or whole. `live_plan.py check WreckedMachines` reads OK; it reads landed once this page's commit is on origin. The parser could not read a bar decided by two offline checks (`offline: A, offline: B` read as one entry); this pass fixed `live_plan.py`, test first (`t_a_bar_may_name_two_offline_checks`). | Looked. Repaired. |
| Raids in tests | `raid_pause.py show`: PAUSED. No WreckedMachines row carries `stages_raid`, and no scene stages a raid. | Looked. NOT ON PATH. |
| His early look of 2026-11-30 | `early_look.json` holds his words of 2026-11-30 and no `faults` list, so `early_look.findings_lines` gives them to the builder as one open fault. The next counted in-game pass waits for `early_look.py resolve`. Read against the code: the level names are fixed; "upside down" is open; the smelter art waits on its install. | Looked. On the builder's path, not a pipeline ticket: `bundle_0_1_0.md` step 4. |
| Art | `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT` is open. The textures are in the folder that every live check reads, so an install after a live pass makes every live check stale. | RARE for the route: the art lane may install it now; it must land before the counted pass (`bundle_0_1_0.md` step 5). |
| In-game acceptance (Stage 6) | The attack on the stage (the adversary, the Codex review, the simulation, the mutation run) is read by `RIMMANDRAKE_READ_FOUR_GRILL_RESULTS_AGAINST_EACH_OTHER_THEN_BRING_HIM_THE_ROOT`, which is proposed. `certify to="in_game"` reads OK on this build. | **BLOCKS** at Stage 6. |
| Game version and games | The pipeline tests each mod's current Design Version on a RimWorld 1.6 game (ArchSmall and Steve2, `design/specs/2026-12-03-rimworld-1-7-move/strategy.md` item 6). The mod's 1.7 probe passed (probe 7, `probe_results.md`). `small_list.py check` on SteveDesktop refuses `wreckedmachines_solo`: 7 of its mods are not installed here (`petetimessix.researchreinvented`, `vanillaexpanded.vbrewe`, `vanillaexpanded.vcooke`, `vanillaexpanded.gravship`, `vanillaracesexpanded.genie`, `vanillaexpanded.vchemfuele`, `vanillaexpanded.vgeneticse`). So Steve2 cannot take the live pass. ArchBig ran the list on 2026-11-27. Whether ArchSmall holds the 7 mods today: UNMEASURED. | NOT ON PATH for Stage 3. Before Stage 6: read `small_list.py check` on ArchSmall, or install the 7 mods on Steve2. |
| Harness hazard | `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN`: one silent stop of a Refurbished smelter seen in 56000 ticks on 2026-11-29, cause unknown. | RARE: one sighting. The kind C hunt runs beside `sc_levels_do_their_work` (`bundle_0_1_0.md` step 8). |
| Walk brief and his walk | There is no `version/walk_stage.json` yet. | Looked. The builder writes the walk map after Stage 6. Only the owner passes the walk. |

Other open items read for this pass, all NOT ON PATH: `RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC` and
`RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION` (later design), `RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM`
(another mod's scatter wrecks), `RIMMANDRAKE_REPAIR_THREE_CONTENT_REDS_WITHOUT_WRECKED_MACHINES` (a full suite without
this mod). The tickets that this pass closed or dropped are listed in `bundle_0_1_0.md`.

## A saving that waits for the next version

`sc_cannery_tier` runs on its own tier, `wreckedmachines_cannery`, as `plan.md` says. That tier is a subset of
`wreckedmachines_solo`, which has held Vanilla Cooking Expanded since 2026-11-27. On the solo list the scene would share
the load of `ancient_factory_floor` and save one cold load. `plan.md` and `floor.json` are locked inputs of 0.1.0
(`bars.md`), so this pass did not change them. The change goes on the next version's list.
