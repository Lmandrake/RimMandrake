# Noon runbook: all holds off, only Ignition advances (his ruling of 9:28 AM PST 2026-12-02)

Item `RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS`; the plan is the title of
`RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES` (7 points). His words:

> "Once the system account restores (it does this first), we can switch to it and then all holds are off. One mod at a
> time at first, but otherwise keep no holds. We have a very cluttered field of what's allowed and not allowed. ONLY one
> mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms, including game
> access. Pushback if needed."

The first rehearsal (Version 1, `e944c68ccc`) ran on a copy of rev 509 on code `a18135b65e8`. After all code fixes
landed (`98798bc23308`, `4ea796005bcb`, `1da09ea44868`), the second rehearsal ran on a fresh copy of rev 552 on code
`1da09ea44868` with [rehearse.sh](rehearse.sh). Nothing touched the live store, a live unit, a timer or a game.

> [!IMPORTANT]
> **Version 2 (Part 2 complete, fixes landed).** On code `1da09ea44868`, all code leaks (F1, F2, F4, F5, `list_home.py
> offer`) and the homeless pipeline intake miss (F3) are closed and proved by `selftest_one_mod_rule.py` and the fresh
> rehearsal: the Maturation tick launches nothing for any waiting mod (`DirectSun`, `FeverWood`, `GelatinousSlime`,
> `LeaningScrub`, `Stillsand`, `WreckedMachines` all read `held / not_advancing`; `maturation_dispatch.py next
> --within 30m` prints `NOTHING WILL START`), the Workshop lane holds heading-only and `fix:<Mod>` tickets, `list_home.py
> offer` parks `game:` homes and `fix:<Mod>` tickets, homeless pipeline tickets are unblocked, and `left_open_continue.py`,
> `fast_add.py` and `./tweak` enforce `mod_pipeline.advancing` (art exempt).
> **Step C is RELEASED** after Step A (including Step A5, assigning `game:`/`mod:` homes to the three prose-only
> homeless game tickets listed in section 4) and check D1. Keep `mod:Ignition` OFF until its readiness list reads READY
> (pushback 2), and keep `PyrelandsMechanics` held and OFF (pushback 3).

## 1. The live commands, in order

Run them from the Conductor window in the seat clone. Each write prints its act id and its undo. `[C]` marks a command
that only the Conductor window may run (a hold lift, or an act that his five acts or the `lost:`/`undo:` rule covers).
Flag for every act: `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` is the helper's flag; the Conductor logs his
own acts with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` where the tool takes a flag.

Let `WHY="his ruling of 9:28 AM PST 2026-12-02 (only Ignition advances; all pipeline work runs); RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES"`.

### Step 0: before anything

| # | command | undo |
|---|---|---|
| 0.1 | `python3 src/RimMandrake/rimflow/control.py hook` (no stop order) and `./pipe show` (save the output: it is the before state) | none |
| 0.2 | Plan point 1 (the account switch) as the plan item says; it is not in this runbook | as the plan item says |

### Step A: the one-mod rule first (nothing is lifted yet)

| # | command | undo |
|---|---|---|
| A1 | `./pipe set mod_pipeline.advancing '["Ignition"]' --why "$WHY: the one advancing list"` | `./pipe undo <act> --why "..."` (back to `["Pyrelands","ExplosiveKnockback","FlowWorks","GimmeSomeSlack","Graffiti","Contagion"]`) |
| A2 | `./pipe set ticket_lane.game_work_pause.advancing_mods '["Ignition"]' --why "$WHY: the ticket lane reads the same list (kept alongside A1 per pushback 5)"` | `./pipe undo <act> --why "..."` (back to `["Pyrelands","FlowWorks"]`) |
| A3 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause game on --why "His ruling of 9:28 AM PST 2026-12-02: only one mod advances at first, Ignition; no other game content; art is exempt and runs on its own schedule; all pipeline work runs on every machine with game access. A mod's game work waits until he or the Conductor adds the mod to the advancing list."` (the pause stays ON: it IS the one rule of the ticket lane; this writes its one reason) | `./pipe undo <act> --why "..."` |
| A4 | Check: `python3 src/RimMandrake/rimflow/list_dispatch.py pause game status` prints `game work pause: on; reason: His ruling of 9:28 AM PST 2026-12-02 ...; advancing: Ignition` | none |
| A5 | Home the three prose-only homeless game tickets that carry no path and no single-mod heading (section 4): `rimflow home RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT --home game:direct-sun --group content --flag "LOOKS CURRENT" --reason "held-biome sun field cleanup"` and `rimflow home RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO --home game:world-ores --group content --flag "LOOKS CURRENT" --reason "live ore map check (Stillsand/asteroid)"` and `rimflow home RIMMANDRAKE_PIN_MACHINE_RATES_A_TENFOLD_STILL_PASSES --home game:machines --group content --flag "LOOKS CURRENT" --reason "RM_LiquidStills.xml machine rate polish"`, then `./publish -m "home three prose-only game tickets for the one-mod rule" infrastructure/state/ledger/events/BENCH.jsonl` | `rimflow home <ID> --home unplaced --group unplaced --flag "CANNOT TELL" --reason "undo"` |

### Step B: the pauses and the dead item switches

| # | command | undo |
|---|---|---|
| B1 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause off --why "$WHY: the code review pause ends at the reset (his card of 6:22 AM PST 2026-11-29)"` | `python3 src/RimMandrake/rimflow/list_dispatch.py pause on --why "<the old reason>"` |
| B2 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause claude off --why "$WHY: the Claude start pause ends at the reset"`, then `./publish -m "Claude start pause off at the reset: $WHY" src/RimMandrake/rimflow/list_dispatch.json` (it binds once landed) | `... pause claude on --why "..."` and publish the file |
| B3 | `./pipe on stage:in_game --why "$WHY: his order of about 10:47 PM PST 2026-11-30 is lifted by this ruling"` | `./pipe off stage:in_game --why "..."` |
| B4 `[C]` | `rm /mnt/d/ClaudeWork/rimmandrake/testq/fill.stop` (his filler stop of 6:57 AM PST 2026-11-30; the filler reads the game work pause, so it fills only Ignition) | write the file again with its old two lines (his words and `until:`) |
| B5 | Host work switches: none is set (`host_work_switch.switches = []`; `python3 src/RimMandrake/rimflow/host_work_switch.py show`). Nothing to lift. | none |
| B6 | Item switches whose run has ended (each checked against ledger state and `systemctl --user is-active`; no live run works any of them). One command each: `./pipe on item:<ID> --why "$WHY: its run has ended"` for `BIOME_ARRIVAL_LETTERS_ALL_1` (the one rule holds it: it names FeverWood, Stillsand and EnvironmentalHazards files), `RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN`, `RIMMANDRAKE_DESIGN_WORK_ROUTER_IN_CODEX_THEN_GEMINI_THEN_FABLE`, `RIMMANDRAKE_DRAW_SMELTER_THREE_GRADES_FROM_HIS_PRISTINE_PICK_C`, `RIMMANDRAKE_LOCK_FLOWWORKS_ZERO_TWO_ON_HIS_ANSWER_DOES_NOT_START`, `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW`, `RIMMANDRAKE_PROVE_PROVIDER_ORDER_REFUSES_CLAUDE_THROWAWAY`, `RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE`, `RIMMANDRAKE_SAVE_PRISTINE_DEGRADE_ROTATE_ART_TECHNIQUE_IN_SKILL`, `RIMMANDRAKE_SPLIT_SMELTER_LIGHTS_FROM_ART_POWER_LIGHTS_THEM`, `RIMMANDRAKE_WRITE_SLACK_READINESS_LIST_BEFORE_ZERO_THREE_BUILDS` (all done or dropped), `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS` (rm-codex-cards-wiring is inactive), `RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST`, `RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD` (both ordered to Codex: the order parks every Claude starter), `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND` (ordered to Gemini), `RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR` (no live run; the Conductor's call). KEEP any `item:` switch whose live run is still working (including Work Desktop Gemini session switches and `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`). | `./pipe off item:<ID> --why "..."` |

### Step C: the mod switches and the owner holds (RELEASED on code `1da09ea44868`)

Run after Step A (including A5), after the dispatch clone has synced past `1da09ea44868`, and after check D1 confirms
zero `would_launch` / `WILL START` lines for any mod but Ignition.

| # | command | undo |
|---|---|---|
| C1 | `./pipe on <Mod> --why "$WHY: only the one-mod rule holds the mods that wait"` for ColdStorage, DirectSun, FlowWorks, GimmeSomeSlack, MachineLooks, WreckedMachines | `./pipe off <Mod> --why "<its old reason>"` |
| C2 | `mod:Ignition` and `mod:PyrelandsMechanics` stay OFF (section 5, pushbacks 2 and 3) | none |
| C3 `[C]` | `python3 src/RimMandrake/rimflow/mod_owner_hold.py lift <Mod> --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "$WHY: the one-mod rule holds it, seen in the dry check"` for Cauldron, Contagion, FeverWood, GelatinousSlime, LeaningScrub, Stillsand, Graffiti; then `./publish -m "owner holds: the Conductor lifts seven holds per his ruling of 2026-12-02" infrastructure/state/ledger/events/BENCH.jsonl` | `python3 src/RimMandrake/rimflow/mod_owner_hold.py hold <Mod> --said "<his words of that hold>" --date <its date>` (his words and dates: `./pipe settings owner_holds.mods`) |
| C4 | Run section 2 again on the LIVE store | none |

## 2. Dry checks on the live store

| # | command | expected output |
|---|---|---|
| D1 | `design/specs/2026-12-02-noon-holds-off/rehearse.sh` (a fresh copy, the plan applied to it, every starter dry) BEFORE step C | `out/mat_tick.txt` and `out/mat_next.txt`: no `would_launch` / `WILL START` row for a mod but Ignition (`DirectSun`, `FeverWood`, `GelatinousSlime`, `LeaningScrub`, `Stillsand`, `WreckedMachines` all read `not_advancing`); `out/lane_tick.txt`: no row of a non-Ignition mod's game work outside `off`/`mod_work`/`ordered` |
| D2 | `python3 src/RimMandrake/rimflow/maturation_dispatch.py tick` (dry) | every mod but Ignition: `held` (`not_advancing`), `rested`, `wait` or `planned`; never `launch` / `would_launch` |
| D3 | `python3 src/RimMandrake/rimflow/maturation_dispatch.py next --within 30m` | no `WILL START` line for a mod but Ignition (`NOTHING WILL START` while Ignition waits on preflight/live fix) |
| D4 | `python3 src/RimMandrake/rimflow/list_dispatch.py tick` (dry) | first lines: `code review pause: off`, `game work is paused: His ruling of 9:28 AM PST 2026-12-02 ...; advancing: Ignition`; `RIMMANDRAKE_REPAIR_CONTENT_REDS_OF_SECOND_FULL_SUITE`, `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS`, `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` and `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE` all read `off` |
| D5 | `python3 src/RimMandrake/rimflow/work_router.py send RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS --provider codex --host Archmagi --dry-run` (and same for `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` and `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE`) | `"decision": "refused"` with `game work is paused` naming `LeaningScrub`, `WreckedMachines`, `fix:GimmeSomeSlack` |
| D6 | `python3 src/RimMandrake/rimflow/work_router.py plan` | no row of a non-Ignition mod's game work with a `machine` (and after A5, none in `rows` at all) |
| D7 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause claude status` | `Claude start pause: off` |
| D8 | `./pipe show` | `stage:in_game` absent; `mod:Ignition` and `mod:PyrelandsMechanics` OFF; only active-run `item:` switches OFF |

## 3. The rehearsal table

Classes: RIGHT (Ignition's work, art, pipeline work, design text), LEAK (a build, fix, test, scene, in-game run or stage
advance of a mod but Ignition; world, biome, roster or faction content), MISS (pipeline work that nothing but an old pause
holds). "Before" is code `a18135b65e8` (rev 509 copy). "After" is code `1da09ea44868` (rev 552 copy, `rehearse.sh` run at
3:10 PM PST 2026-12-02).

| starter | what it would start, before the fixes | class (before) | after the fixes |
|---|---|---|---|
| `maturation_dispatch.py tick` (dry) and `next --within 30m` | DirectSun autolock (locks 0.1.0: a stage act); FeverWood, GelatinousSlime, Stillsand steward runs (opus); LeaningScrub builder (opus, 6 bars); WreckedMachines certificate rerun. Cause: `maturation_autonomy.widen` appends every discovered concept to the advancing list, so `mod_pipeline.advancing` never confines the tick; only the holds and `OFF:` switches did | 6 x LEAK | **RIGHT** — fixed at `98798bc23308` (F1: `maturation_dispatch.one_mod_gate` + `maturation_autonomy.widen` slot priority guard + `mod_next`/`tick_sweep` `not_advancing` class). Rehearsal: all 6 read `held / not_advancing`, `launched 0`, `next --within 30m` prints `NOTHING WILL START` |
| `list_dispatch.py tick` (dry): non-Ignition game tickets | `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` (LeaningScrub heading, no home), `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` (`Wrecked Machines:` spaced heading, no home), `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE` (`fix:GimmeSomeSlack` home), and `RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT` (prose only) | 4 x LEAK | **RIGHT (code)** — fixed at `98798bc23308` (F2: `mod_work.heading_mod` in `list_dispatch.game_work`), `4ea796005bcb` (spaced CamelCase headings), and `1da09ea44868` (F5: `fix:<Mod>` home in `game_work`). Rehearsal: LeaningScrub, WreckedMachines and GimmeSomeSlack tickets all read `off` (`31 ticket(s) held`). Three prose-only homeless tickets (`STRIP_HELD_BIOMES`, `PROVE_DOONIUM_PHRIKITE`, `PIN_MACHINE_RATES`) need `rimflow home` (step A5, section 4) |
| `list_dispatch.py tick`: homeless pipeline tickets (the MISS) | ~20 homeless tickets with no check parked by `intake_pause` ("assign the ticket its home or wait for the pause to lift"); under the one rule the pause never lifts. Pipeline work among them: `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD`, `RIMMANDRAKE_READ_FOLD_NEXT_VERSION_OPENING_FIX_FRESH_READER`, `RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO`, `RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT`, `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS`, `RIMMANDRAKE_WRITE_STORE_ACTS_PAGE_WHERE_DIGEST_SAYS_IT_IS`, `RIMMANDRAKE_DECIDE_WORK_BUNDLE_RESTART_WARM_STILL_COLD_AFTER_WARM_RUNS`, `REVIEW_MAP_SELFTEST_FIX_SIZELESS_STATION`, `RIMMANDRAKE_HARDEN_WORK_ROUTER_UNTIL_TRUSTED_FIRST_PRIORITY` (ordered to Codex), and others | MISS (~10+) | **RIGHT** — fixed at `4ea796005bcb` (F3: `intake_pause` delegates to `game_work`, holding homeless tickets only when game work or unreadable; `selftest_list_dispatch.py` and `selftest_workshop_intake.py` updated). Rehearsal: zero pipeline tickets held by the game work pause; all listed pipeline tickets read eligible (`machine_load`, `bundle_live`, or `ordered`) |
| `list_dispatch.py tick`: the rest | OPS alarm items, `LIVE_RESTORE_UNITS_5B47353D` (pipeline); `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`, `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN`, `CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO`, `RIMMANDRAKE_HEAL_FRAMED_TERRAINS_GRID_AT_EVERY_REPEAT` (art); `RIMMANDRAKE_LAND_IGNITION_HEAD_START_BRANCH_WITH_WINDOWS_BUILD_FIRST` (Ignition); every `mod:` home of a non-Ignition mod reads `mod_work`; `RIMMANDRAKE_REPAIR_CONTENT_REDS_OF_SECOND_FULL_SUITE` reads `off` | RIGHT | **RIGHT** (unchanged; art and Ignition pass) |
| Codex lane (`codex_lane.py status`, inside the lane tick) | same admission as the lane (`LD._off`, `held_work`): LeaningScrub and `fix:GimmeSomeSlack` tickets could go to Codex once load allowed | LEAK (same cause) | **RIGHT** — covered by `98798bc23308`, `4ea796005bcb`, `1da09ea44868` (`LD._off` refuses them) |
| Gemini lane queue / `gemini_worker.py select` | Work Desktop: eligible pipeline ticket and hand-backs | RIGHT | **NOT REHEARSED ON ARCHMAGI** (`gemini_worker.py` now requires the Work Desktop door/docker or fresh git replay; fails closed with `ControlReplicaError` on Archmagi; Work Desktop reads `list_home.py offer` once its branch lands) |
| `list_home.py offer` | 79 tickets offered as "not one mod's work", including `game:` homes (`DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME`, `MAP_SILENCE_SINGLE_OWNER_1`) and `fix:GimmeSomeSlack`: `offer` read no game work pause | RIGHT then; LEAK for unmarked pickup | **RIGHT** — fixed at `4ea796005bcb` (`list_home.offer` reads game work pause + `LD.game_work`) and `1da09ea44868` (`fix:<Mod>`). Rehearsal: offered count dropped to 65; `DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME`, `MAP_SILENCE_SINGLE_OWNER_1`, and `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE` all parked (`game work is paused`); art and pipeline tickets stay offered |
| `work_router.py plan` | placed `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` on SteveDesktop Claude | LEAK | **RIGHT** — fixed at `98798bc23308`, `4ea796005bcb`, `1da09ea44868`. Rehearsal: LeaningScrub gone; zero non-Ignition mod rows with a `machine` (only prose-only `STRIP_HELD_BIOMES` remains until step A5) |
| `work_router.py send --dry-run` | admitted LeaningScrub scene and held-biome sun strip (LEAK); refused homeless pipeline review by intake rule (MISS) | 2 x LEAK, 1 x MISS | **RIGHT** — fixed at `98798bc23308`, `4ea796005bcb`, `1da09ea44868`. Rehearsal: `SHRINK_LEANINGSCRUB`, `HUNT_REFURBISHED_SMELTER`, `DECLARE_CORD_ENTRY_SLACK`, `REPAIR_CONTENT_REDS` all `"decision": "refused"` (`game work is paused`); homeless pipeline `SLIM_FILING_CLAIM_AND_CLOSE_GATES` and art `INSTALL_APPROVED_SMELTER_ART` both `"decision": "admissible"` |
| `red_dispatch.py tick` (dry) | `list_dispatch.game_work` on the red's tests; the rehearsal of 5:57 AM PST 2026-12-03 (Archmagi) read `would_launch` for the nightly reds of ExplosiveKnockback and FlowWorks: the build cop named their tests only in the alarm's `spec` (`must-fail: … --only <path>`) and nothing in `noted`, so the red read as no mod's | LEAK (rehearsal) | **RIGHT** — item `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND`: `red_alarms` also reads the spec's `--only` paths, so the game work pause holds the fixer of a waiting mod's red |
| `left_open_continue.py` | gates were owner hold, pause, void and control switch; read no advancing list | LEAK by code reading | **RIGHT** — fixed at `4ea796005bcb` (F4: `_not_advancing` gate in `GATES` and `gate_why`, naming `./pipe set mod_pipeline.advancing`; non-mod/art runs pass). Proved in `selftest_one_mod_rule.py` |
| testq idle filler (`testq.fill_plan`) | every mod but Ignition: `game_paused` (reads `ticket_lane.game_work_pause.advancing_mods`); Ignition stopped by `fill.stop` | RIGHT | **RIGHT** (unchanged; keep step A2 aligned with A1 per pushback 5) |
| `quiet_scan.py tick` | live pipeline scan | RIGHT | **RIGHT** (unchanged) |
| `fast_add.py open <Mod> --dry-run` | only mod gate was `hold_refusal`; with holds lifted it opened a fast add on any locked mod | LEAK by code reading | **RIGHT** — fixed at `4ea796005bcb` (F4: `advancing_refusal` in `open_fast_add`, naming `./pipe set mod_pipeline.advancing`). Proved in `selftest_one_mod_rule.py` |
| `./tweak <Mod>` (`tweak.py`) | checked `C.blocking` and live runs, read no advancing list | LEAK by code reading | **RIGHT** — fixed at `4ea796005bcb` (F4: `_advancing_in_conn` in `control_read`, enforced in `require_idle` and `fence`; `art_only=True` stays past the rule). Proved in `selftest_one_mod_rule.py` and `selftest_tweak.py` |
| `early_look.py status` | nothing starts by itself (Conductor offers a look) | RIGHT | **RIGHT** (unchanged) |
| `stop_resume.py` (classify, sweep, resume) | the Work Desktop's blind read (`infrastructure/agents/outside_review/noon_one_mod_rule/00_read.md`): a run of a waiting mod that a fleet stop killed is resumed once its hold and `OFF:` switch lift; it read only `control.blocked` | LEAK (blind read) | **RIGHT** — item `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND`: the one reader `one_mod_rule.not_advancing` inside `control.blocking_run` (admit, the start check, `blocked`) refuses a waiting mod's game work; the resume carries the run's `RM_CONTROL_MOD` and recorded `game_mods` into the admission spec (`detached_helper.control_spec`) |
| `testq.py submit`, testq admission of pending jobs, `pipeline_admit.live_mod` | submit read only the owner hold; a pending job was never re-read; `live_mod` fell back to every discovered concept | LEAK (blind read) | **RIGHT** — same item: `hold_refusal` (submit, fault rerun) and `held_fill` read the one-mod rule; admission re-reads each pending job (`pending_refusals`); `live_mod` reads only the advancing list |
| `gemini_worker.py` selection (`refusal_reason`) | `fix:<Mod>` homes, tickets naming several waiting mods' files and spaced headings passed | LEAK (blind read) | **RIGHT** — same item: `refusal_reason` reads the lane's `list_dispatch.work_mods` against the advancing list |
| `judge_beside.py` look, `detached_helper.py` hand launch, `work_bundle.py` `./pipe bundle mod:<Mod>` | read only switches (`control.blocked`) | LEAK (blind read) | **RIGHT** — same item: the one reader in `control.blocking_run` refuses them (judge_beside.py unchanged: its calibration hash stands); a hand launch records its ticket's `game_mods` (`hand_game_mods`) |
| nightly (`nightly_scope.py show`) | offline tests of finished mods; reds wait for `red_dispatch` (applies one rule) | RIGHT | **RIGHT** (unchanged) |
| Operations alarm launcher | `OPS_*` tickets (pipeline work) | RIGHT | **RIGHT** (unchanged) |
| work bundle onboarding (lane row `-onboard`) | `none` started; old `mod:` tickets join their mod's own bundle | RIGHT | **RIGHT** (unchanged) |
| Designer chain (`role_launch.chain_sweep`) | disabled in schedule; run-now writes design text (RIGHT); keep `PyrelandsMechanics` hold so no Designer pass starts on it | RIGHT | **RIGHT** (keep `PyrelandsMechanics` hold per pushback 3) |

## 4. What this rehearsal could not look at

- **SteveDesktop and the Work Desktop.** The shim refused every `ssh`, so their room reads COULD NOT LOOK. Which ticket
  is admitted is decided on Archmagi (the same code); where it runs is not rehearsed.
- **`gemini_worker.py select` on Archmagi.** After Work Desktop door/git-replay changes landed, `gemini_worker.py select`
  requires docker (door) or a fresh git-replayed control store and fails closed on Archmagi (`ControlReplicaError`). Its
  ticket eligibility reads `list_home.py offer`, which WAS rehearsed and fixed at `4ea796005bcb` + `1da09ea44868`.
- **The Work Desktop Gemini worker's active session switches** (`RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`
  and any live Work Desktop `item:` switches): keep while those sessions run.
- **`left_open_continue.py`, `fast_add.py`, and `./tweak`** in a live end-to-end pass: proved by offline unit tests on
  a temp control store in `src/RimMandrake/rimflow/selftest_one_mod_rule.py` and `selftest_tweak.py`, not by starting a
  live unit or tweak checkout.
- **The Designer chain's run-now**: its dry reading prints UNMEASURED. `stop_resume` has no dry mode; its relaunch meets
  the one reader at admission (`selftest_one_mod_rule.py`, `t_a_resumed_run_of_a_waiting_mod_meets_the_one_read`).
- **Three prose-only homeless game-content tickets** whose titles carry no home, no repo path inside a mod, and no
  single-mod heading (the rule that keeps incidental mod mentions eligible cannot class them from prose alone; give them
  `game:` homes in Step A5):
  1. `RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT` ("Held biomes (Stillsand, Fever Wood, Contagion) ...")
  2. `RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO` ("Live: doonium ore ... RM_Stillsand map ...")
  3. `RIMMANDRAKE_PIN_MACHINE_RATES_A_TENFOLD_STILL_PASSES` ("Polish: inv_converters: planted DEF_STILL_RATE_TENFOLD (RM_LiquidStills.xml ...)")

## 5. Pushback

1. **Plan point 3 cannot be checked on the live store as written.** "Do NOT lift a mod's hold before the one-mod rule
   is seen to hold it (a dry tick launches nothing but Ignition)": while the holds stand, a dry tick launches nothing on
   a held mod whatever the rule says, so the live dry tick proves nothing. Evidence: on the copy before `98798bc23308`,
   with the holds and `OFF:` switches lifted, the dry tick started six other mods; on the copy after `1da09ea44868`, it
   starts zero. Smallest change: run the check on a copy ([rehearse.sh](rehearse.sh), check D1) before Step C.
2. **Ignition's `OFF:` switch is its readiness guard, not clutter.** Nothing in the tick reads the readiness list
   (`maturation_dispatch.py` has no readiness gate); the switch says "readiness list NOT READY". Plan point 5 needs it.
   Smallest change: keep `mod:Ignition` OFF; lift it when `design/concepts/Ignition/version/readiness.md` reads READY.
3. **The Deep Desert Tribes hold (`PyrelandsMechanics`) is the machine form of a rule that stays** (plan point 6: no
   faction work; CLAUDE.md "the Deep Desert Tribes mod sleeps": "its hold record allows no design pass"). Lifting it
   leaves the one-mod rule as its only guard, and lets a Designer pass start on it. Smallest change: keep its hold and
   its `OFF:` switch.
4. **Point 2 lists "the game work pause" among the holds that go off.** The game work pause IS the one rule of the
   ticket lane. Turned off, no ticket lane rule holds any mod's game work. Smallest change: keep it ON with the new
   reason (Step A3).
5. **Two advancing lists (`mod_pipeline.advancing` and `ticket_lane.game_work_pause.advancing_mods`) remain for now
   (test-2 evidence).** Pointing `list_dispatch._game_pause_setting` at `control.advancing_mods()` turned
   `src/RimMandrake/rimflow/selftest_control_settings.py:703` red (`assert LD._game_pause_setting() ==
   LD._file_game_pause_setting(fixture_file)`), and `selftest_control_settings.py`, `control_settings.py`, and
   `design/specs/2026-11-29-one-control-store/boundary.md` are held by live job `b51da2b6` in
   `infrastructure/agents/gemini_worker/hands_off.txt`. Smallest change now: set both in Steps A1 and A2; once job
   `b51da2b6` lands, switch `list_dispatch._game_pause_setting` to `control.advancing_mods()` and update
   `selftest_control_settings.py:703`.
6. **The Conductor's noon send of fresh reads.** `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD` has since
   closed; for any future `work_router.py send --provider gemini`, pass `--model`, and homeless pipeline tickets are no
   longer held by `intake_pause` (`4ea796005bcb`).

### Files that say otherwise (the Conductor files their edits)

- `CLAUDE.md` §"Six biome mods are held by the owner; Pyrelands is the only biome mod that advances" and §Art (the game
  work pause wording).
- `design/RimMandrake/standing_rulings.md` §Owner hold, §Art runs on its own schedule.
- `infrastructure/state/CONDUCTOR_GOALS.md`.
- `src/RimMandrake/rimflow/list_dispatch.json` `_claude_pause_doc` and `claude_pause` (by B2).
- `/mnt/d/ClaudeWork/rimmandrake/testq/fill.stop` (by B4).
- `src/RimMandrake/rimflow/mod_owner_hold.py` module text ("Six biome mods ... only Pyrelands stays").
