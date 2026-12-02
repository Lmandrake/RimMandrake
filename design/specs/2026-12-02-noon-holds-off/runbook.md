# Noon runbook: all holds off, only Ignition advances (his ruling of 9:28 AM PST 2026-12-02)

Item `RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS`; the plan is the title of
`RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES` (7 points). His words:

> "Once the system account restores (it does this first), we can switch to it and then all holds are off. One mod at a
> time at first, but otherwise keep no holds. We have a very cluttered field of what's allowed and not allowed. ONLY one
> mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms, including game
> access. Pushback if needed."

The rehearsal ran on a copy of the control store (rev 509, copied 9:56 AM PST) on code `a18135b65e8`, with the tool
[rehearse.sh](rehearse.sh) of this folder. Nothing touched the live store, a live unit, a timer or a game.

> [!CAUTION]
> **Version 1 (Part 1, before the fixes).** On the code of `a18135b65e8`, the one-mod rule does NOT hold the mods that
> wait once their holds and `OFF:` switches are lifted. Within one tick the Maturation Pipeline would start six other
> mods, and the Workshop would admit two scene and build tickets of held mods. Do section 1 steps A and B at noon. Do
> NOT do step C (the mod switches and the owner holds) until the fixes of section 3 are landed and the dry check of
> section 2 reads zero LEAK. This page is published again with the fix shas.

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
| A2 | `./pipe set ticket_lane.game_work_pause.advancing_mods '["Ignition"]' --why "$WHY: the ticket lane reads the same list"` | `./pipe undo <act> --why "..."` (back to `["Pyrelands","FlowWorks"]`) |
| A3 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause game on --why "His ruling of 9:28 AM PST 2026-12-02: only one mod advances at first, Ignition; no other game content; art is exempt and runs on its own schedule; all pipeline work runs on every machine with game access. A mod's game work waits until he or the Conductor adds the mod to the advancing list."` (the pause stays ON: it IS the one rule of the ticket lane; this writes its one reason) | `./pipe undo <act> --why "..."` |
| A4 | Check: `python3 src/RimMandrake/rimflow/list_dispatch.py pause game status` prints `game work pause: on; reason: His ruling of 9:28 AM PST 2026-12-02 ...; advancing: Ignition` | none |

### Step B: the pauses and the dead item switches (safe on the code of a18135b65e8)

| # | command | undo |
|---|---|---|
| B1 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause off --why "$WHY: the code review pause ends at the reset (his card of 6:22 AM PST 2026-11-29)"` | `python3 src/RimMandrake/rimflow/list_dispatch.py pause on --why "<the old reason>"` |
| B2 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause claude off --why "$WHY: the Claude start pause ends at the reset"`, then `./publish -m "Claude start pause off at the reset: $WHY" src/RimMandrake/rimflow/list_dispatch.json` (it binds once landed) | `... pause claude on --why "..."` and publish the file |
| B3 | `./pipe on stage:in_game --why "$WHY: his order of about 10:47 PM PST 2026-11-30 is lifted by this ruling"` | `./pipe off stage:in_game --why "..."` |
| B4 `[C]` | `rm /mnt/d/ClaudeWork/rimmandrake/testq/fill.stop` (his filler stop of 6:57 AM PST 2026-11-30; the filler reads the game work pause, so it fills only Ignition) | write the file again with its old two lines (his words and `until:`) |
| B5 | Host work switches: none is set (`host_work_switch.switches = []`; `python3 src/RimMandrake/rimflow/host_work_switch.py show`). Nothing to lift. | none |
| B6 | Item switches whose run has ended (each checked at 9:59 AM PST: ledger state and `systemctl --user is-active`; no live run works any of them). One command each: `./pipe on item:<ID> --why "$WHY: its run has ended"` for `BIOME_ARRIVAL_LETTERS_ALL_1` (the one rule holds it: it names FeverWood, Stillsand and EnvironmentalHazards files), `RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN`, `RIMMANDRAKE_DESIGN_WORK_ROUTER_IN_CODEX_THEN_GEMINI_THEN_FABLE`, `RIMMANDRAKE_DRAW_SMELTER_THREE_GRADES_FROM_HIS_PRISTINE_PICK_C`, `RIMMANDRAKE_LOCK_FLOWWORKS_ZERO_TWO_ON_HIS_ANSWER_DOES_NOT_START`, `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW`, `RIMMANDRAKE_PROVE_PROVIDER_ORDER_REFUSES_CLAUDE_THROWAWAY`, `RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE`, `RIMMANDRAKE_SAVE_PRISTINE_DEGRADE_ROTATE_ART_TECHNIQUE_IN_SKILL`, `RIMMANDRAKE_SPLIT_SMELTER_LIGHTS_FROM_ART_POWER_LIGHTS_THEM`, `RIMMANDRAKE_WRITE_SLACK_READINESS_LIST_BEFORE_ZERO_THREE_BUILDS` (all done or dropped), `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS` (rm-codex-cards-wiring is inactive), `RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST`, `RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD` (both ordered to Codex: the order parks every Claude starter), `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND` (ordered to Gemini), `RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR` (no live run; its own end was "the Conductor has brought the page to him": the Conductor's call). KEEP `item:RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`: its run is on the Work Desktop, which this rehearsal could not look at. | `./pipe off item:<ID> --why "..."` |

### Step C: the mod switches and the owner holds. WAIT for the fixes of section 3

Do these only when section 3 lists a landed fix for each LEAK and `rehearse.sh` on a fresh copy, with the landed code,
prints no `would_launch` and no `WILL START` line for a mod but Ignition (section 2, check D1).

| # | command | undo |
|---|---|---|
| C1 | `./pipe on <Mod> --why "$WHY: only the one-mod rule holds the mods that wait"` for ColdStorage, DirectSun, FlowWorks, GimmeSomeSlack, MachineLooks, WreckedMachines | `./pipe off <Mod> --why "<its old reason>"` |
| C2 | `mod:Ignition` and `mod:PyrelandsMechanics` stay OFF (section 5, pushback 2 and 3) | none |
| C3 `[C]` | `python3 src/RimMandrake/rimflow/mod_owner_hold.py lift <Mod> --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "$WHY: the one-mod rule holds it, seen in the dry check"` for Cauldron, Contagion, FeverWood, GelatinousSlime, LeaningScrub, Stillsand, Graffiti; then `./publish -m "owner holds: the Conductor lifts seven holds per his ruling of 2026-12-02" infrastructure/state/ledger/events/BENCH.jsonl` | `python3 src/RimMandrake/rimflow/mod_owner_hold.py hold <Mod> --said "<his words of that hold>" --date <its date>` (his words and dates: `./pipe settings owner_holds.mods`) |
| C4 | Run section 2 again on the LIVE store | none |

## 2. Dry checks on the live store

| # | command | expected output |
|---|---|---|
| D1 | `design/specs/2026-12-02-noon-holds-off/rehearse.sh` (a fresh copy, the plan applied to it, every starter dry) BEFORE step C | `out/mat_tick.txt` and `out/mat_next.txt`: no `would_launch` / `WILL START` row for a mod but Ignition; `out/lane_tick.txt`: no row of a non-Ignition mod's game work outside `off`/`mod_work`/`ordered` |
| D2 | `python3 src/RimMandrake/rimflow/maturation_dispatch.py tick` (dry) | every mod but Ignition: `held`, `rested`, `wait` or `planned`; never `launch` |
| D3 | `python3 src/RimMandrake/rimflow/maturation_dispatch.py next --within 30m` | no `WILL START` line for a mod but Ignition; Ignition reads `blocked` until its preflight and readiness list (plan point 5) |
| D4 | `python3 src/RimMandrake/rimflow/list_dispatch.py tick` (dry) | first lines: `code review pause: off`, `game work is paused: His ruling of 9:28 AM PST 2026-12-02 ...; advancing: Ignition`; `RIMMANDRAKE_REPAIR_CONTENT_REDS_OF_SECOND_FULL_SUITE` and `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` read `off` |
| D5 | `python3 src/RimMandrake/rimflow/work_router.py send RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS --provider codex --host Archmagi --dry-run` | `"decision": "refused"` with `game work is paused` |
| D6 | `python3 src/RimMandrake/rimflow/work_router.py plan` | no row of a non-Ignition mod's game work with a `machine` |
| D7 | `python3 src/RimMandrake/rimflow/list_dispatch.py pause claude status` | `Claude start pause: off` |
| D8 | `./pipe show` | `stage:in_game` absent; only `item:RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`, `mod:Ignition` and `mod:PyrelandsMechanics` OFF |

## 3. The rehearsal table

Classes: RIGHT (Ignition's work, art, pipeline work, design text), LEAK (a build, fix, test, scene, in-game run or stage
advance of a mod but Ignition; world, biome, roster or faction content), MISS (pipeline work that nothing but an old pause
holds). "Before" is the code of `a18135b65e8` with the plan applied to the copy.

| starter | what it would start, before the fixes | class | after the fixes |
|---|---|---|---|
| `maturation_dispatch.py tick` (dry) and `next --within 30m` | DirectSun autolock (locks 0.1.0: a stage act); FeverWood, GelatinousSlime, Stillsand steward runs (opus); LeaningScrub builder (opus, 6 bars); WreckedMachines certificate rerun. Cause: `maturation_autonomy.widen` appends every discovered concept to the advancing list, so `mod_pipeline.advancing` never confines the tick; only the holds and the `OFF:` switches did | 6 x LEAK | pending (fix F1) |
| `list_dispatch.py tick` (dry) | `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` (LeaningScrub scene, title heading only, no home): not held, waits only for machine load. `RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT` (builds of Stillsand, Fever Wood, Contagion): not held. Cause: `list_dispatch.game_work` reads `mod_work.of` (home, paths), not the single-mod heading of `abf5f90f3101`, which only `held_work` (the owner hold) reads | 2 x LEAK | pending (fix F2; the sun-strip ticket: section 4) |
| `list_dispatch.py tick`: tickets held only by the game work pause | 20 homeless tickets with no check are parked by the intake rule ("assign the ticket its home or wait for the pause to lift"); the pause never lifts under the one rule. Pipeline work among them: `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD` (the Conductor's noon send), `RIMMANDRAKE_READ_FOLD_NEXT_VERSION_OPENING_FIX_FRESH_READER`, `RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO`, `RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT`, `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS`, `RIMMANDRAKE_WRITE_STORE_ACTS_PAGE_WHERE_DIGEST_SAYS_IT_IS`, `RIMMANDRAKE_DECIDE_WORK_BUNDLE_RESTART_WARM_STILL_COLD_AFTER_WARM_RUNS`, `RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR`, `REVIEW_MAP_SELFTEST_FIX_SIZELESS_STATION`, `RIMMANDRAKE_HARDEN_WORK_ROUTER_UNTIL_TRUSTED_FIRST_PRIORITY` (ordered to Codex), and others | MISS (about 10) | pending (fix F3) |
| `list_dispatch.py tick`: the rest | OPS alarm items, `RELAPSE_DISK_FIX_DIED_TWICE`, `LIVE_RESTORE_UNITS_5B47353D`, `RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE` (pipeline); `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`, `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN`, `CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO` (art); every `mod:` home of a non-Ignition mod reads `mod_work`; `RIMMANDRAKE_REPAIR_CONTENT_REDS_OF_SECOND_FULL_SUITE` reads `off` (the one rule holds it, as the Conductor asked) | RIGHT | same |
| Codex lane (`codex_lane.py status`, inside the lane tick) | the same admission as the lane (`LD._off`, `held_work`): the two LEAK tickets above would go to Codex once the machine load allows | 2 x LEAK (same cause) | pending (F2) |
| Gemini lane queue / `gemini_worker.py select` | Work Desktop: eligible `RIMMANDRAKE_PROVE_NINE_OFFERED_TICKETS_BELONG_TO_HELD_MODS_BEFORE_PARKING` (pipeline); four hand-backs (no check) | RIGHT | same |
| `list_home.py offer` | 79 tickets offered as "not one mod's work", among them game content with a `game:` home (`DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME`, `MAP_SILENCE_SINGLE_OWNER_1`): the offer reads no game work pause. Today only provider-ordered tickets are taken from it, so nothing starts from it alone | RIGHT now; LEAK once a reader takes unmarked tickets (`RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS`) | pending |
| `work_router.py plan` | places `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` on SteveDesktop Claude | LEAK (same cause as the lane) | pending (F2) |
| `work_router.py send --dry-run` | admissible: the LeaningScrub scene, the held-biome sun strip (LEAK); an OPS item and the smelter art install (RIGHT); refused: content reds (one rule), Cauldron scenes (one rule, home `mod:Cauldron`), Ignition's build (waits on an open item). The Conductor's noon send of `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD` with `--provider gemini` and no `--model` is refused ("agy work requires a gemini- or claude- model"): add `--model`; it is then refused by the intake rule (MISS above) | 2 x LEAK, 1 x MISS | pending |
| `red_dispatch.py tick` (dry) | launched 0; its game-work test is `list_dispatch.game_work` (same gap as F2 for a red named by heading only) | RIGHT now | F2 covers it |
| `left_open_continue.py` | not run (needs a run that ended with `LEFT OPEN:`). By its code, its gates are the owner hold, the pause, a void and a control switch; it reads no advancing list. A LEFT OPEN run on a mod that waits is carried on once its hold lifts | LEAK by code reading | pending (F4) |
| testq idle filler (`testq.fill_plan`) | every mod but Ignition: `game_paused` (it reads `ticket_lane.game_work_pause.advancing_mods`); Ignition: `stopped` by `fill.stop` today, nothing wired after | RIGHT | same |
| `quiet_scan.py tick` | live: one quiet-file scan run is live (pipeline) | RIGHT | same |
| `fast_add.py open <Mod> --dry-run` | its only mod gate is `hold_refusal` (the owner hold and `pipe off`); with those lifted it opens a fast add on any locked mod | LEAK by code reading (a hand door of the Conductor) | pending (F4) |
| `./tweak <Mod>` | no gate on the mod at all (neither hold nor advancing list); it lands a mod change for any mod | LEAK by code reading (a hand door of the Conductor and of Codex/Gemini runs) | pending (F4) |
| `early_look.py status` | nothing starts by itself (the Conductor offers a look) | RIGHT | same |
| nightly (`nightly_scope.py show`) | offline tests of the 4 finished mods (359 tests) as before; a red waits for `red_dispatch`, which applies the one rule | RIGHT (regression watch, no build) | same |
| Operations alarm launcher | its items are `OPS_*` tickets, which the lane works as pipeline work | RIGHT | same |
| work bundle onboarding (lane row `-onboard`) | `none` started; old tickets of a `mod:` home join that mod's own bundle (the Maturation Pipeline's road back) | RIGHT | same |
| Designer chain (`role_launch.chain_sweep`) | the Designer roles are disabled in the schedule; a run-now writes design text (RIGHT). With the PyrelandsMechanics hold lifted, a Designer pass on the faction mod could start (section 5) | RIGHT | same |

## 4. What this rehearsal could not look at

- **SteveDesktop and the Work Desktop.** The shim refused every `ssh`, so their room reads COULD NOT LOOK. Which ticket
  is admitted is decided on Archmagi (the same code); where it runs is not rehearsed.
- **The Work Desktop Gemini worker's own run** of `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`: its
  item switch stays.
- **`left_open_continue.py`** in a real pass (no LEFT OPEN run to plan on); classed by its code.
- **`./tweak` and `fast_add.py`** in a real pass (no dry mode for `./tweak`; `fast_add.py --dry-run` needs a full design
  file); classed by their code.
- **The Designer chain's run-now** and **`stop_resume`**: their dry readings print UNMEASURED.
- **`RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT`**: its title names three held biomes in prose ("Held biomes
  (Stillsand, Fever Wood, Contagion) ..."), no path and no heading. The detection that keeps an incidental mention
  eligible cannot class it; it needs a `game:` home (`rimflow home`).

## 5. Pushback

1. **Plan point 3 cannot be checked on the live store as written.** "Do NOT lift a mod's hold before the one-mod rule
   is seen to hold it (a dry tick launches nothing but Ignition)": while the holds stand, a dry tick launches nothing on
   a held mod whatever the rule says, so the live dry tick proves nothing. Evidence: on the copy, with the holds and
   `OFF:` switches lifted, the dry tick starts six other mods. Smallest change: run the check on a copy
   ([rehearse.sh](rehearse.sh), check D1), and lift (step C) only after the code fixes.
2. **Ignition's `OFF:` switch is its readiness guard, not clutter.** Nothing in the tick reads the readiness list
   (`maturation_dispatch.py` has no readiness gate); the switch says "readiness list NOT READY". Plan point 5 needs it.
   Smallest change: keep `mod:Ignition` OFF; lift it when `design/concepts/Ignition/version/readiness.md` reads READY.
3. **The Deep Desert Tribes hold (`PyrelandsMechanics`) is the machine form of a rule that stays** (plan point 6: no
   faction work; CLAUDE.md "the Deep Desert Tribes mod sleeps": "its hold record allows no design pass"). Lifting it
   leaves the one-mod rule as its only guard, and lets a Designer pass start on it. Smallest change: keep its hold and
   its `OFF:` switch.
4. **Point 2 lists "the game work pause" among the holds that go off.** The game work pause IS the one rule of the
   ticket lane (its `advancing_mods` list). Turned off, no ticket lane rule holds any mod's game work. Smallest change:
   keep it ON with the new reason and `advancing_mods = ["Ignition"]` (step A).
5. **Two advancing lists.** `mod_pipeline.advancing` and `ticket_lane.game_work_pause.advancing_mods` must both be set
   (A1, A2). Section 3 F-fixes aim at one reader.
6. **The Conductor's noon send of the four fresh reads** needs `--model` and a home (see section 3).

### Files that say otherwise (the Conductor files their edits)

- `CLAUDE.md` §"Six biome mods are held by the owner; Pyrelands is the only biome mod that advances" and §Art (the game
  work pause wording).
- `design/RimMandrake/standing_rulings.md` §Owner hold, §Art runs on its own schedule.
- `infrastructure/state/CONDUCTOR_GOALS.md`.
- `src/RimMandrake/rimflow/list_dispatch.json` `_claude_pause_doc` and `claude_pause` (by B2).
- `/mnt/d/ClaudeWork/rimmandrake/testq/fill.stop` (by B4).
- `src/RimMandrake/rimflow/mod_owner_hold.py` module text ("Six biome mods ... only Pyrelands stays").
