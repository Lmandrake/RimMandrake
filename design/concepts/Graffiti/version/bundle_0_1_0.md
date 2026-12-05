# Graffiti 0.1.0: the one bundle

Item `RIMMANDRAKE_PREPARE_GRAFFITI_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE`. Written 2026-12-04 at about 11:40 PM PST by a
BENCH helper that did not write Graffiti's code, at origin/main `4704ab390b`. Each of the 51 open ledger items that names
Graffiti was read against the code of now (the reading of each is in its row). The owner's card of 10:52 PM PST
2026-12-04 (Second mod → "Graffiti, one bundled worker") gives every KEEP ticket below to one worker.

Count: **20 KEEP**, **21 DROP**, **4 NEXT VERSION**, and 6 items that name Graffiti but are not Graffiti 0.1.0 work.

The pages beside this list:

- `build_state.md`: one row for each locked bar (the mod-built census).
- `readiness.md`: each pipeline component from here to his walk, with the open pipeline tickets on its path.
- `live_plan.md`: the dense live scenarios. It names checks that the bundle builds (steps 2 and 3).
- `read_keys_plan.md`: the scene module and the C# files and members of each check after the re-key (step 2).

## The order for one worker

The order follows the report cards: the build, then the offline tests, then the blind challenge exit, then the live plan.
A step names the files that it changes. Steps that change the same files are one run.

| step | tickets (KEEP) | what changes | files |
|---|---|---|---|
| 1 | `RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED` (the Graffiti half only) | Apply the Conductor's signed cuts of `stories_not_tax` and `walk_lived_in` (text in `design/specs/2026-11-24-oversized-scenes/long_play_rulings_draft.md`) with the recipe of `locked_mods_recipe.md` beside it, **without** `designer_stage.py repin` (the recipe's recommendation for Graffiti). The Gimme Some Slack half keeps its dated wait (the Conductor's call of 10:30 PM PST 2026-11-30). | `design/concepts/Graffiti/tree.json`, `design/concepts/Graffiti/version/bars.md` (re-pin), `design/concepts/Graffiti/journal.md`, `design/concepts/Graffiti/version/polish.md` (the `risk:` line that the recipe names) |
| 2 | none (mod work; the card's "re-keyed first") | Re-key the checks by `read_keys_plan.md`: split `validation.py` into one scene module for each scenario, write `version/exercises.json`, and narrow each live row of `test_table.json` to its module and its C# parts. Remove `T_SHIP_CHECK`, `sc_breach_toggle` and `P_A9` as that page says, each with a `record:` line on `polish.md`. | `src/RimMandrake/Graffiti/validation.py` (becomes the shared harness), new `src/RimMandrake/Graffiti/scenes/*.py`, `design/concepts/Graffiti/version/test_table.json`, `design/concepts/Graffiti/version/exercises.json` (new), `design/concepts/Graffiti/scenes.json` |
| 3 | `RIMMANDRAKE_SHRINK_GRAFFITI_SCENES_SIX_RAIDS_THREE_WEEKS`, `RIMMANDRAKE_PROBE_GRAFFITI_BREACH_PICK_HOOK_NEVER_READ_LIVE`, `RIMMANDRAKE_PAINT_GRAFFITI_ROOFED_TWIN_RANDOM_ENEMY_WONT_DO`, `RIMMANDRAKE_HOLD_SOONER_RETURN_WHEN_MODE_FLIPS_MID_CLAIM`, `RIMMANDRAKE_RESET_GRAFFITI_MESSAGE_COUNTERS_EACH_GAME` | The seven replacements of table.md section 3 (`design/specs/2026-11-24-oversized-scenes/table.md`), none of which sends a raid: `sc_mood_returns_to_zero` and `sc_message_counts` (offline, a fake clock over the shipped message limiter) for `sc_lived_in_soak`; `sc_marks_survive_reload` and `sc_visit_orders` for `sc_walk`; `sc_pressure_points_read` for `sc_raider_pressure`; `sc_breach_pick_read` for `sc_breach_bias_raid`; `sc_exit_tag_held_pawn` for `sc_raid_exit`; `sc_reread_clock` for `sc_rereads`; `sc_fight_giver` for `sc_fights`. The names that table.md does not give are this page's; each carries `split_from`. `sc_raid_retaken` and `sc_weathered_raid_mark` keep their ids and lose their raid: they start from the marks that `sc_exit_tag_held_pawn` leaves, and their rows lose `stages_raid`. The breach probe reads `FindBuildingToBreach` with the bias on and off. The roofed-twin probe paints the same faction's mark under a roof at the same tick. The Sooner switch schedules the return no earlier than the switch plus the delay. `GraffitiSocial.messagesSent` and `messagesKept` are static and nothing resets them (read 2026-12-04); only the probes read them (`RM_GraffitiSocialProof`), so a scene's message count carries over from an earlier game in the same process: reset them at a new game and at a load, with the offline test `T_MSG_COUNTERS_RESET` red first. | `design/concepts/Graffiti/scenes.json`, `design/concepts/Graffiti/version/test_table.json`, the scene modules of step 2, `src/RimMandrake/Graffiti/Source/RM_GraffitiProof.cs`, `src/RimMandrake/Graffiti/Source/RaiderPressure.cs`, `src/RimMandrake/Graffiti/Source/GraffitiSocial.cs`, `src/RimMandrake/Utils/selftest_graffiti_message_counters.py` (new), the `sc_message_counts` offline test (new) |
| 4 | `RIMMANDRAKE_PROBE_GRAFFITI_CLEAN_BREAK_GATE_FORCE_SKIPS_IT`, `RIMMANDRAKE_PROBE_GRAFFITI_IDEO_REMOVAL_NO_TOOL_DELETES_ONE`, `RIMMANDRAKE_PROVE_GRAFFITI_MARKS_RELOAD_AFTER_IDEO_LOST`, `RIMMANDRAKE_PROBE_GRAFFITI_MARK_VARIANT_SAVED_BUT_UNREAD`, `RIMMANDRAKE_PROBE_GRAFFITI_POOL_PICK_UNREADABLE_AT_A_CELL` | The four missing probes, in one DLL build with step 3's probes. Each ticket's acceptance test is a static read of the probe and of its scene; each still fails today (`MISSING TOOL` raised at `validation.py` lines 1455, 1708/2593, 1760, 2509/2534/2598, read 2026-12-04). `H1_IDEO_RELOAD` is built; the probe is its missing start. `Filth_Mark.ExposeData` still saves `makerIdeo` by `Scribe_References.Look` with no guard (line 299): expect the live row to read red first, then fix in the batch after the live pass. | `src/RimMandrake/Graffiti/Source/RM_GraffitiProof.cs`, `src/RimMandrake/Graffiti/Source/RM_GraffitiSocialProof.cs`, `src/RimMandrake/Graffiti/Source/RM_GraffitiStage.cs`, the scene modules of step 2, `src/RimMandrake/Graffiti/Assemblies/RimMandrakeGraffiti.dll` and its `.srchash` |
| 5 | `GRAFFITI_SIGILMATS_FIX_OFF_THREAD_FIRST_GAME`, `RIMMANDRAKE_SETTLE_TRIBUTE_RIVAL_BAND_NEW_IN_CYCLE_TWO`, `RIMMANDRAKE_CHECK_GRAFFITI_SITE_SETTINGS_SIX_OF_EIGHT`, and one fault with no ticket (mod work, kept here) | Four faults that ordinary play reaches. The fault with no ticket, found by this census: `JobGiver_AnswerMark.TryGiveJob` refuses a drafted pawn, but nothing in `Source/` reads a pawn's allowed area (no `InAllowedArea`, `IsForbidden` or area restriction, read 2026-12-04), so a colonist penned by an area walks out to confront a painter; `sc_fights` (bar `fights_reasons`) expects restricted pawns to stay. Fix it with the area read in the giver, red first in the fight scene's restricted run. `Filth_Mark.RebuildSigilMats` still sets `sigilMatsBuilt = true` before it builds the materials, with no main-thread check (line 541): the first new game after a launch can draw a sigil without its frame. The tribute: `RM_GraffitiKernel` gives `Scoffs` only at an opinion of the subject at or below `HatedOpinion` (-30), so an enemy between the mod's own `EnemyOpinion` (-15) and -29 takes no reaction (lane 1 row `L1_TRIBUTE_RIVAL_BAND`, UNSETTLED; it holds the blind cycle 2 exit). Recommended settlement, logged as delegated: an enemy of the subject is the mod's own enemy line, so `Scoffs` starts at `EnemyOpinion`; a fuzz case red first, and the live tribute scene stages a viewer at -20 (a vanilla rival). The site preflight `northstar_site.DEFAULTS` checks 9 of the 11 scribed settings: `socialEnabled` and `socialMessagesEnabled` are missing (read 2026-12-04; the ticket's test counts 8 and must count the scribed set). | `src/RimMandrake/Graffiti/Source/Filth_Mark.cs`, `src/RimMandrake/Graffiti/Source/JobDrivers_AnswerMark.cs`, `src/RimMandrake/Graffiti/Source/Kernel/RM_GraffitiKernel.cs`, `src/RimMandrake/Graffiti/Source/SelfTest/GraffitiFuzz.cs`, `src/RimMandrake/Graffiti/northstar_site.py`, `design/concepts/Graffiti/version/blind_challenge/cycle_2/lane1/lane1_rows.jsonl` (the settled row, written by a reader of the fix) |
| 6 | `RIMMANDRAKE_SCRIPT_GRAFFITI_CORRIDOR_WALK_AND_WALL_LOSS_SCENES` (the corridor only), `RIMMANDRAKE_SCRIPT_GRAFFITI_VARIETY_JUDGE_CAPTURE_TINTS_UNSEEN`, `RIMMANDRAKE_SCRIPT_GRAFFITI_GAP_SCENES_TWENTY_FOUR_IN_ONE` (what is left) | `scene_spree_corridor` does not exist, though the test table runs it (`scene_wall_loss` and `scene_walk_lived_in` do; `sc_walk` leaves in step 3). `spree_variety` still gates on `variety_three_defs`: its acceptance test reads FAIL. The gap-scene ticket's presence test passes, but four parts of its spec are not in the scripts: the meme-gate sub-case of A3 (`sc_sigil`), the controls of A4 (`sc_going_over`, a second cell) and A5 (`sc_hostile_thought`, the colonist's own tag), and the planted signage texture of `gallery`. Read each part against `scenes.json` before the work. | the scene modules of step 2, `src/RimMandrake/Graffiti/graffiti_v1_live_proof.py` (or the module that takes its clauses) |
| 7 | none | Add RimWorld 1.7 to `About/About.xml` `supportedVersions` (it names 1.6 only) and build the DLL. The owner ruled 1.7 for every game; Graffiti has never loaded on 1.7 [guess ~90%: no record names it]. | `src/RimMandrake/Graffiti/About/About.xml`, the DLL and `.srchash` |
| 8 | none (the blind challenge exit) | Make the exit of Stages 4 and 5 readable: the settled lane-1 row (step 5); a red run seen for each deciding offline test that has none (`T_SIGIL_COVERAGE`, `T_RAID_TAG_BUILT_WALL_ONLY`, `T_SETTINGS_SCREENS`, `T_UGLINESS_OFFLINE`, `T_WEATHER_OFFLINE`; `maturation.py red-seen`); a run on this build of each changed test; an empty-game adapter for the clauses that leave `graffiti_v1_live_proof.py` (step 2 moves them into scene modules). `maturation.py next Graffiti` names each. The Conductor's hold line on stage 4+5 in `journal.md` is the Conductor's to release. | `design/concepts/Graffiti/version/test_table.json` (runs), the red-seen records |
| 9 | `RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL`, `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS` | At the live pass, not before. The far-side fix is on main (68f199064a); `sc_wall_closeup`'s control "a paint order on a cell whose north wall came down" is its live reading (`P_A9` folds into it in step 2). The quiet kills: a colonist who dies in any scenario makes that run UNRESOLVED (a 0-damage Kill was seen twice in the retired suite, cause unknown); a hunt opens on the first sighting. No offline work. | none before the live pass |
| 10 | `GRAFFITI_PUNK_ART_REVIEW_1` | At his walk. The gallery grid (every mark def and variant, from `sc_gallery`) becomes a walk station in `walk_stage.json`, after an art judge that did not make the art passes it (art runs on its own schedule). | `design/concepts/Graffiti/version/walk_stage.json` |

After step 8 the live plan is checked (`live_plan.py check Graffiti`), then the live pass runs it whole, with no change to
the mod inside the pass. The fixes found in the pass are one batch after it.

## DROP (each with its reason; dropped in this run)

| item | reason |
|---|---|
| `GRAFFITIWALK_DRAIN_BAR_TO_UNTIL` | It moves the pre-lock north-star bar `mark_actually_appears` to Lightspeed. No locked bar has that id; `mark_appears` is decided by `sc_spree_wall` in the 0.1.0 test table. |
| `GRAFFITI_DESIGNATOR_MARK_CHOICE_1` | Built 2026-10-09. Its live criterion is the locked bar `player_orders`, which `sc_player_orders` decides ("painted 3, matched 3, pending 0"). The bar asks for no reload of the orders. |
| `GRAFFITI_NORTHSTAR_BRIDGE_TOOLS_1` | The tools of the retired north-star trial, validated 2026-10-08. No 0.1.0 check waits on it. |
| `GRAFFITI_NORTHSTAR_GREEN_FULL_1` | Full-list testing is retired until the integration phase (root CLAUDE.md, "Mod development runs on small lists"). |
| `GRAFFITI_NORTHSTAR_GREEN_MINIMAL_1` | The retired north-star GREEN and sheet-review route. The Maturation Pipeline's cards decide 0.1.0. |
| `GRAFFITI_SIGIL_FRAMES_ART_1` | Built 2026-10-11 (O1). Its own text folds H1 into `GRAFFITI_PUNK_ART_REVIEW_1`, which stays (step 10). |
| `GRAFFITI_V1_LIVE_PROOF_1` | Its clauses A2 to A7 are the 0.1.0 checks `sc_raid_exit`, `sc_sigil`, `sc_going_over`, `sc_hostile_thought`, `sc_scrub_protection` and `sc_player_orders`; the live pass decides them. Its block names an instrument of a retired era. |
| `GRAFFITI_WALLFACE_BUILD_NO_NEW_THING_CLASS` | Built 2026-10-23. A3 is `sc_wall_closeup` (bar `sits_on_wall`) plus `sc_settings`' wall side after a reload; A4 is his walk. |
| `RIMMANDRAKE_CLAIM_GRAFFITI_MUST_SHOWS_TWELVE_LEFT_BARE` | The refusal it repairs no longer stops a run of chosen chains (`modcheck/runner.refusal`, `targeted`, item `RIMMANDRAKE_RUN_TARGETED_CHECKS_PAST_UNBUILT_MUST_SHOW_LINES`), and each of the twelve lines has its own check in the 0.1.0 test table. The full-suite north-star floor is a retired route. [read, not run] |
| `RIMMANDRAKE_CLAMP_GRAFFITI_PUSH_ON_LOAD_NAN_REACHES_RAIDS` | Not worth the touch: only a hand-edited settings file reaches it (the slider is 1.1 to 3). One line on `polish.md`. |
| `RIMMANDRAKE_EXTEND_GRAFFITI_FUZZ_RULES_ONLY_LANE_ONE_SAW` | Not worth the touch: `T_FUZZ` supports these bars and decides none; their deciders are live scenes. One line on `polish.md`. |
| `RIMMANDRAKE_FINISH_GRAFFITI_AGAINST_TREE_BUILT_BEFORE_IT` | The umbrella of the pre-card era. The report cards of 0.1.0 hold its criteria, and its build items are sorted on this page. |
| `RIMMANDRAKE_KEEP_WEATHERED_SCRAWL_UGLIER_THAN_FRESH_TALLY` | Polish by the blind judge's own class: the bar names no age, and the picture weathers with the stat. One line on `polish.md`. |
| `RIMMANDRAKE_LIFT_GRAFFITI_HOLD_HIS_TOKEN_RESET_HAS_PASSED` | Done: the Conductor lifted the hold by act ct_000630 at 11:15:11 PM PST 2026-12-04 (`mod_owner_hold.held('Graffiti')` reads None). |
| `RIMMANDRAKE_MEND_GRAFFITI_SHIPCHECK_STALE_LABEL_BLIND_BUNDLE` | `T_SHIP_CHECK` decides no bar (it only supports three), so it leaves the test table in step 2. The ship gate is next read at publication, the owner's act. One line on `polish.md` names its two wrong clauses. |
| `RIMMANDRAKE_MEND_GRAFFITI_VARIETY_SCENE_JUDGE_SEES_NO_CAPTURE` | Done: its acceptance test `variety_scene_judge_capture.py` reads PASS on main (2026-12-04). |
| `RIMMANDRAKE_REVIEW_GRAFFITI_SOURCE_THIRTY_SEVEN_FILES_DIRTY` | Its method is void by the ruling of 2026-11-19 (code is clean when its promises are tested); the mod's locked bars and test table are its page. |
| `RIMMANDRAKE_SCRIPT_GRAFFITI_SOAK_PER_COLONIST_SUM_HID_ONE` | `sc_lived_in_soak` leaves the deciders (step 1's cut and step 3's replacement). |
| `RIMMANDRAKE_SEAL_GRAFFITI_SHIP_CHECK_FROM_THE_DEPLOYED_INSTALL` | `T_SHIP_CHECK` leaves the test table in step 2, so no offline row reads the deployed install. |
| `RIMMANDRAKE_SEED_GRAFFITI_INTO_MATURATION_ADVANCED_BUT_UNLISTED` | Done: Graffiti has its concept folder and Design Version 0.1.0, locked 2026-11-15 (`version/VERSION.json`). |
| `RIMMANDRAKE_WALK_GRAFFITI_LIVED_IN_WALL_WEEKS_NOT_MINUTES` | Done: the agent's walk landed at `acfb9d8b10` (2026-11-15). After step 1's cut, `walk_lived_in` needs a prepared save, not a grown one. |

## NEXT VERSION (stay open; no 0.1.0 work)

| item | why not 0.1.0 |
|---|---|
| `GRAFFITI_STARWARS_RESKIN_NOT_ONE_TERRAN_TAG` | The second loop of the Graffiti series, a Star Wars layer; it follows Graffiti. |
| `SACRED_GRAFFITI_FINISH_NINE_GODS_WAIT_TURN` | The third loop, Utinni's Sacred Graffiti; it follows the second. |
| `GRAFFITI_TEMPER_RETHINK_RACES_BRING_TRAITS` | A revisit when new race traits arrive. |
| `LUMINOUS_GRAFFITI_BUILD_SHIMMER_THAT_STAYS` | Luminous Pigments' work after Graffiti lands; "permanent" must be weighed against `paint_dies_with_wall`. |

## Items that name Graffiti but are not Graffiti 0.1.0 work

| item | whose |
|---|---|
| `GRAFFITI_IMPERIAL_FIRST_SCRIPT_1` | GraffitiImperial's (`src/RimStarWars/GraffitiImperial/`); its home by the name rule was wrong and is moved to `mod:GraffitiImperial` in this run. |
| `LOOK_SITTING_BUILD_ONE_SAVE` | A look save of five subjects from 2026-10-31; Graffiti's station there is replaced by Graffiti's own walk. Left to its owner. |
| `RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS` | The Conductor's act that launches this bundle. |
| `RIMMANDRAKE_REVIEW_PREPARED_GRAFFITI_ADVERSARIALLY_PREDICT_FAILURES` | The Conductor's adversary run on these pages; it holds a BLOCKS row in `readiness.md`. |
| `RIMMANDRAKE_DECIDE_SIX_CALLS_LEFT_BY_MORNING_RUN_REPORTS` | The Conductor's list; its call (1) is answered by act ct_000630. |
| `RIMMANDRAKE_PREPARE_GRAFFITI_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE` | This page's own item. |

The open lines of `version/polish.md` and `version/gaps_sorted.md` were read too: the vandal art line is art (its own
schedule, not this bundle); the one gap row is `RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL` (step 9).
