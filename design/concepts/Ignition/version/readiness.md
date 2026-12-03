# Ignition 0.1.0 pipeline readiness

Read again on 2026-12-02 5:15 PM PST against origin/main (`4a8ed51257c` and later), after Ignition's start fixes
(`8c38fe33fbef`) and the judge brief calibration (`4f7c27c26a`). The previous read was at `dcec4b3ad7`
(2026-12-02 1:38 AM PST). This list covers the first route from the Designer lock through Preflight, build, the
blind round, live acceptance, walk and a return for a failed line. It records the pipeline's ability to take those
steps. The staged map and the mod's runtime evidence are work on the later cards.

## Verdict

**READY** (2026-12-02 5:15 PM PST). No row reads BLOCKS. The one BLOCKS row of the last read cleared: the
`blind_round` and `live_game` judge briefs read `CALIBRATED` in the calibration registry
(`refusal_contract.status`, measured now; rows `infrastructure/state/judge_calibration/blind_round.json` and
`live_game.json`, written at `4f7c27c26a`. A fresh reader's repair of the calibration program at `7360296ed10`
reset the rows; a paid run on those bytes gave the same eight verdicts, and the rows were written again at
`5287ce7eac0`). The smallest act
left is the Conductor's `./pipe on Ignition --why "..."`. With the switch read as on, the dry tick decides
`Ignition launch would_launch moving: autoexit` (Preflight to Offline build, a program act), and the next tick
launches the builder.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Control hook, mod owner hold and Dispatch admission | Inputs changed since `dcec4b3ad7` (holds, pauses and caps moved into the control store; one-mod rule F1/F2 at `98798bc2330`). The dry tick now has an Ignition row: `held owner_hold`, the `pipe off` of act ct_000498. The same store switch also reads as a pipeline pause (`pipeline_pause.store_entries`). A dry tick with both readers given the switch as off for Ignition decided `launch would_launch moving: autoexit`; the one-mod gate admitted it. The off's end condition `ready:Ignition` reads `version/in_game/readiness_*.md` (`pipe_off_end.check`), which Ignition does not have, so the program never lifts it: the lift is the Conductor's `./pipe on`. | Looked. Admission rests with the Conductor. `RIMMANDRAKE_EXEMPT_REPAIR_RUNS_FROM_PIPE_OFF_STOP_DEADLOCK`: RARE (reached only while Ignition is off or held). `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND`: NOT ON PATH (its leaks let other mods run; Ignition's route is not touched). |
| Designer and Codex ledger | Inputs unchanged since `dcec4b3ad7` (`designer_stage.py` has no commit); the reading stands. | Looked. `RIMMANDRAKE_GUARD_DESIGNER_STAGE_ADVANCE_LOST_TO_A_STALE_OPEN`: RARE on a later reopen. |
| Preflight and cheap refusals | `preflight.json` and `preflight_ignition.py` landed at `8c38fe33fbef`. `maturation.py next Ignition`: exit tests passing `order, version, hold, preflight_record`; the record's step routes the 1 remaining refusal to the offline build. `selftest_ignition_start_blockers` 6/6 PASS now. | Looked. The exit passes; the tick auto-exits to Offline build once the switch is on. |
| Small list and deploy | Moving Dunes folded into `mandrake.rm.biomes` in `small_list.json` and `test_table.json` (`8c38fe33fbef`). `small_list.py check`: Ignition FAIL only for `missing mandrake_rm_ignition`, the package the builder makes (`src/RimMandrake/Ignition/` does not exist on main). | Looked. The installed-list measurement waits for the built package; the in-game card's deploy measures it. |
| Dispatch entry, caps and one builder | Inputs changed (caps into the control store at `a7d8b316399`, tick confinement at `98798bc2330`, clone sync at `055ed6b23fc`). `selftest_maturation_dispatch` and `selftest_report_cards` PASS now. Dry tick and `next --within 30m` read; the simulation above. Ignition's account: `spend_offline_build` used 0, limit 250M (the store default). | Looked. Whole-version selection does not start work, lift a hold or raise a cap. |
| Builder service and context reload | `modledger.json` names Ignition a pilot (`8c38fe33fbef`): its stage run is its holder, resumes its session, and its cap is `holder_cap` (what is left of the stage ceiling, never under `cap_tokens`). `selftest_ignition_start_blockers` t_blocker4 PASS; `selftest_report_cards` PASS. | Looked. A real first session lies ahead. `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE`: RARE. `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY`: RARE (the pilot ledger path is green on its tests). |
| Blind round, scope, certificate and judge seal | `round_scope` UNMEASURED fix at `64bc62cd66d`. `maturation.round_scope('.', 'Ignition')` now: first version, 18 of 18 bars in scope, `could_not_look` None. | Looked. |
| Refusal, fixer and fresh read in the same run | `refusal_contract.status`: `blind_round` CALIBRATED, `live_game` CALIBRATED, `code_fix` CALIBRATED, `repaired_check` CALIBRATED (each planted refuse case refused and pass case passed, Opus, `4f7c27c26a`; again on the repaired program,
`5287ce7eac0`). Commit `5f4fe4ae20` (2026-12-03, a fixer-prompt edit that no judge runs) reset all four, because the
rows hashed every code line of `judge_beside.py`; the blind-round refusal `LOOK-Ignition-blind_round-1-14ee9c` then started
no repair. Since `ccc83c00f2c` each row hashes only what `prepare` and `look` reach (`judge_beside.py::prepare,look`), and
a paid Opus run of 2026-12-03 16:38 UTC gave all eight planted cases as planted: all four read CALIBRATED on origin/main
(measured 2026-12-03 after `09ee4301081`). `selftest_live_judge_remediation`, `selftest_look_judge_calibration` and `selftest_refusal_contract` PASS now. | Looked. A sealed refusal from either brief now starts a fix and holds a card. `RIMMANDRAKE_WIRE_FIXER_AFTER_JUDGE_REFUSAL_ON_LIVE_PATH_IGNITION_WAITS`: NOT ON PATH (its code landed at `65a38e5237`; its effect check reads this row's old BLOCKS words). |
| Live acceptance, game lock and early look | `judge_look_scenes.json` and `maturation.read_exit` (`8c38fe33fbef`), build match with composed members (`64bc62cd66d`). `selftest_ignition_start_blockers` t_blocker3a/3b PASS. | Looked. Build match, game admission, performance and in-game checks must be measured on their cards. |
| Walk brief, owner walk, pass and road back | `walk_stage.deploy_args` and `save_as` (`8c38fe33fbef`, `64bc62cd66d`). `selftest_walk_stage` and t_blocker5 PASS. | Looked. Only the owner passes the walk. |

The tests of this pass ran together: `run_selftests.py --only selftest_ignition_start_blockers selftest_report_cards
selftest_maturation_dispatch selftest_walk_stage selftest_look_judge_calibration selftest_live_judge_remediation
selftest_refusal_contract`: PASS 7/7, 2026-12-02 5:10 PM PST. Other open items read for this pass:
`RIMMANDRAKE_COMPLETE_SEALED_DISPATCH_TEST_REPAIRS` (ticket-lane title holds, `abf5f90f3101`) is NOT ON PATH.
The head-start branch `outside-review/ignition-head-start` (`5f1337a275f9`, mod source under
`src/RimMandrake/Ignition/`) still waits to land (item `RIMMANDRAKE_LAND_IGNITION_HEAD_START_BRANCH_WITH_WINDOWS_BUILD_FIRST`);
it is mod work, not a pipeline fault, but a builder that starts before it lands writes the same folder.

## The previous read (dcec4b3ad7), kept for its evidence

Followed the relevant open-ledger items from the Designer, Preflight, Maturation, builder and report-card
subjects. `RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT` is NOT ON PATH after this lock:
the applicable old geothermal source ruling is accounted for in the plan. The other Codex Designer intake
items name held mods and are NOT ON PATH. The card summary and Ignition scope-menu reading items are
NOT ON PATH for build launch. This pass did not measure a real model or design-stage usage where the Codex
collaboration transport exposes no usage, Windows install state for Ignition, or gameplay.


## Publish evidence

Dispatch's automatic seed and first-version lock recorded the Stage 1 exit at `52023d840ad`. This wrote the
locked bar pins and put the stage record at Preflight. The Designer pass stopped at the gate. The calibration block that held the build at Preflight cleared at `4f7c27c26a`.

The Dispatch fix landed at `e016c9b16066`. The publish gate reproduced the missing simulator boundary-page
registration on the upstream baseline. That is a pre-existing form fault, class **RARE** for Ignition's lock,
which can publish without editing the simulator. The simulator unittest suite passed. The gate also reproduced
a mismatched Gimme Some Slack Stage 6 fixture and missing Explosive Knockback fixture records on the same
baseline. Those fixture failures are **NOT ON PATH** for Ignition's design lock. The earlier missing fixer transport now has its own production-path fixture. The calibration reading
was the remaining block; it reads CALIBRATED now (above).

The independent Dispatch read caught a stale certificate reaching the judge launcher after a finished builder.
The regression reproduced the missing-cap error and passed after Dispatch gave certificate work priority.
The same suite now checks the actual Ignition name and version in Dispatch. The pilot selection lives in the
Dispatch decision so its test uses the normal fleet settings fixture. The review service accepted a scoped
packet with the changed files, boundary and deciding test after refusing the full packet for its size.
The scoped read included Dispatch before this run noticed its existing review flag. That flag governs any
further review. The configuration's only finding was the deciding test gap. Moving the pilot selection to
the decision closes that gap without a new fleet setting.

The final Dispatch repair passed the report-card, Dispatch, autonomy and blind-round suites directly with
the publish test guard enabled. The publish receipt records those runs in place of the broad pipeline
queue. The lock receipt likewise records a direct pass of its one selected pre-design concept suite.
