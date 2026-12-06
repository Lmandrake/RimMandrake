# Gimme Some Slack: next version (after 0.1.0)

Divergent work: anything that shifts or extends the 0.1.0 vision (`../vision.md`). Each entry is a pre-written ticket with its acceptance test, who proposed it, when, and why it was not taken now. **Protected: append-only for agents; removing an entry is his call.** Nothing here changes a 0.1.0 bar.

*Empty at entry on 2026-11-13: no open judge gap sorted as next version.*

## Re-judge coverage under a calibrated brief when the next version opens

- **What:** this mod's coverage signature was made before the coverage brief read CALIBRATED (`coverage_judge.unproven_signatures` flags it; flagged, never voided). When its next Design Version opens, its coverage is judged again by a coverage brief that reads CALIBRATED at that time.
- **Who, when, why not now:** owner, by question card 2026-11-16 11:36 PM PST (point 19), picked "Leave them, re-judge at next version": "two of the three are already in live in-game visits, which find real failures better than a paper re-read. Buys: no spend or delay now; each gets a tested judge when its next Design Version opens." Filed by RIMMANDRAKE_LAND_JUDGE_PROMPT_CALLS_FOUR_ANSWERED_BY_CARD.
- **Acceptance test:** `python3 src/RimMandrake/rimflow/refusal_contract.py calibrate --no-run` reads `coverage_judge` CALIBRATED, and `python3 -c "import sys; sys.path.insert(0, 'src/RimMandrake/rimflow'); import coverage_judge as C; print([u['concept'] for u in C.unproven_signatures('.')])"` no longer lists `design/concepts/GimmeSomeSlack`.

## Proper icons for the four looks, in every mod's look menu

- **What:** every menu that offers Scrapper, Industrial, Modern and Futuristic shows one proper icon per look, the same in every mod, from one shared piece (`src/RimMandrake/_Shared/StyleIcons/`). Ticket: `RIMMANDRAKE_WIRE_STYLE_ICONS_INTO_EVERY_LOOK_MENU` (the list of menus is there); the icon art is ordered on `RIMMANDRAKE_DESIGN_HOME_FOR_VANILLA_ELECTRICAL_ART`.
- **Who, when, why not now:** owner, his walk of 2026-11-20 (*"the "change style" really needs some proper icons to represent the different options (true on ALL mods that use our style switches)"*); new scope across mods, so next version by his card of 2026-11-20 ("the new scope as the next version"). Filed by RIMMANDRAKE_SORT_SLACK_WALK_INTO_PATCH_AND_NEXT_VERSION.
- **Acceptance test:** an offline selftest reads every look menu in Gimme Some Slack and FlowWorks as taking its icons from the shared piece (red today: no such piece); a live capture shows four distinct icons in each menu.

## The battery in the four looks

- **What:** the vanilla Battery takes the four looks and follows its run unless given its own, as the standing lamp does (`ConduitStyles.LampDefs`, "Restyle this lamp"). Ticket: `RIMMANDRAKE_STYLE_SLACK_BATTERY_LIKE_THE_LAMP`; the art is ordered on `RIMMANDRAKE_DESIGN_HOME_FOR_VANILLA_ELECTRICAL_ART`.
- **Who, when, why not now:** owner, his walk of 2026-11-20 (*"Go ahead and commission different looks for the battery at this time for the various styles too, like we did for the lamp already."*); a new styled thing, so next version by his card of 2026-11-20. The art commission itself runs now on the other item.
- **Acceptance test:** `ConduitStyles.KeysFor("Battery").Count == 4` in the mod's selftest (red today: no battery keys); live, a battery draws its run's look after a restyle.

## Delete the review stations nobody reads

- **What:** delete review stations 5, 8, 9, 11, 17, 18, 19, 23, 27 and 30 (proposed; each checked once more first) and the stale "KNOWN GAP" lines of stations 1-4. Ticket: `RIMMANDRAKE_CUT_SLACK_REVIEW_STATIONS_NOBODY_READS`; the station table is in `design/RimMandrake/validation_holding/gss_walk_20261120.md`.
- **Who, when, why not now:** owner, his walk of 2026-11-20 (*"We should just delete stations we don't actually use for review, so we don't keep reviewing it or excusing it"*); the review map of 0.1.0 is passed and nothing deleted now would be read again before the next walk.
- **Acceptance test:** `human_review.py --plan` lists none of the deleted titles (red today: 31 stations); `selftest_human_review.py` passes.

## 0.2.0 opened, 2026-11-23: what it took from this list

Appended by the Designer run `RIMMANDRAKE_OPEN_SLACK_NEXT_VERSION_SO_THREE_MODS_ADVANCE_TONIGHT` (Evidence-for-Ask, the
obvious reading; no entry above is removed). The 0.2.0 scope is `../VERSION.json`; its bars are `../locked_bars.json`.

- **Re-judge coverage under a calibrated brief:** due now; work of 0.2.0 (item
  `RIMMANDRAKE_JUDGE_SLACK_COVERAGE_AGAIN_UNDER_CALIBRATED_BRIEF`), not a bar.
- **Proper icons for the four looks:** in 0.2.0, bar `look_menu_icons`. The icon art is kept in the art store; the FlowWorks
  half is `RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO`.
- **The battery in the four looks:** NOT in 0.2.0. The design pass he ordered on his walk of 2026-11-20 (*"design and
  decide and advise"*) put the battery in a new mod, Machine Looks
  (`design/specs/2026-11-20-vanilla-electrical-art-home/design.md`, Decision), after this entry was written. The entry
  stays here until he moves it; its ticket `RIMMANDRAKE_STYLE_SLACK_BATTERY_LIKE_THE_LAMP` names the new home.
- **Delete the review stations nobody reads:** in 0.2.0 as work (item `RIMMANDRAKE_CUT_SLACK_REVIEW_STATIONS_NOBODY_READS`),
  not a bar: it changes the review map, not what a player sees.
- Taken from his walk of 2026-11-22 and his words of the same day: bar `restyle_whole_line` (his "GSS needs "change
  everything on this line""). The reach menu (this item, all connected, all on map) and Gust as the default sway were
  built and checked in 0.1.1 (`c3633a8f30`, `e851961457`), so they are not 0.2.0 scope.
- Taken from the 2026-11-20 design pass: bar `wall_lamp_takes_looks`.


## 0.2.0 close-out, 2026-11-24: what his order took from this list

Appended by `RIMMANDRAKE_CLOSE_SLACK_VERSION_ALL_REAL_WORK_ONE_RUN_ONE_CONTEXT` (no entry above is removed).

- **The battery in the four looks:** in 0.2.0 by his order of 2026-11-24, bar `battery_takes_looks` (built in 8c13ce0390). It is in
  Gimme Some Slack, not in Machine Looks.
- **Delete the review stations nobody reads:** not done. The stale "KNOWN GAP" line of stations 1-4 is deleted from the generator;
  the ten stations stay, and the ticket is dropped (the 0.2.0 walk uses a staged save that the generator did not rebuild).
- **Re-judge coverage under a calibrated brief:** not done; the ticket is dropped (paperwork, nothing a player sees).
- Taken from his words of 2026-11-24: bar `ship_to_ground_wire_snaps`.

## A ship-to-ground wire that snaps at take-off

- **What:** when a gravship takes off with a wire strung from the ship to the ground, the wire snaps (a visible break, its
  material left where it broke) in place of today's take-down: the mod takes the wire down, coils it and shows one message
  (`design/specs/2026-11-23-costly-test-acts/one_page.md` §Your wire that breaks at take-off, measured by code read).
- **Who, when, why not now:** the costly-test-acts study of 2026-11-24 (item
  `RIMMANDRAKE_CENSUS_COSTLY_TEST_ACTS_REPEATED_HE_SAW_SHIP_FLY`) put it to the Conductor as a change to the mod. Ruled next
  version on 2026-11-25 (the Conductor's brief, delegated): 0.2.0 has passed, and a new behaviour is Divergent.
- **Acceptance test:** live, a ship flown with a strung ground wire leaves a broken wire on the ground and no coil message;
  offline, the mod's selftest finds no take-down call on the take-off path for a ship-to-ground span.

## One flight for both keep-wires switch values, proven offline

- **What:** the gravship checks fly one ship once, and an offline selftest proves the keep-wires switch guard for the value
  that flight does not use (the mod reads the switch once for all wires at take-off, so one flight has one switch value).
  Today two flights serve the two values (one_page.md §The gravship).
- **Who, when, why not now:** the same study; ruled next version on 2026-11-25 (the Conductor's brief, delegated): the
  0.2.0 verdicts stand until a change touches them, so the saving comes only at the next visit.
- **Acceptance test:** the mod's test table holds one flight row, and an offline row for the other switch value that is
  red on a planted guard fault and green on the build.

## Patch 0.2.1: power cords go into pipe devices at a corner, on a diagonal

- **What:** the cord-entry contract (`Source/Core/CordEntry.cs`, `Source/CordEntryExtension.cs`): a device of any mod may
  declare where a cord enters it; a `Corners` device takes its cord at a corner of its footprint on a diagonal, a conduit
  run under it included, never through a pipe port. FlowWorks' pump, pumping stations and liquid works declare `Corners`
  (guarded by MayRequire). Item `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE`; built at `ac9d96bf60` and
  `b1c4092b41`.
- **Who, when, why a patch:** owner, his FlowWorks walk of 2026-11-29 2:18 PM PST (*"I've told you this before. The
  electric cables need to go into pipe devices like pumps that take pipe connections in all directions from
  diagonals..."*, `OWNER:1795990737436647888`); his yes to the mixed-mod rule at about 2:59 PM PST
  (`OWNER:1795993180778967302`), whose text names this fix as patch 0.2.1 of Gimme Some Slack. 0.2.0 has passed.
- **Proposed bar (a plain sentence):** a power cord goes into a pipe device such as a pump at a corner, on a diagonal,
  never through a pipe port. His look: a Gimme Some Slack station on a joint walk with FlowWorks.
- **Acceptance test:** `python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py` (green 13/13; red 13 on
  the base); `selftest_gimmesomeslack.py` corner checks (red on the parent, green 5930/5930); live
  `live_probes/cord_entry_pump_live.py` (MOD FAILURE on the first build, SUCCESS on `b1c4092b41`; evidence
  `../evidence/cord_entry_live_20261129/`).

## 0.3.0 opened, 2026-11-30: what his answer took from this list

Appended by the Designer run `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW` on his scope answer
(`OWNER:1796104415515303327`, about 9:53 PM PST 2026-11-30: *"EVERYTHING listed there, let's get it all in a small version
increment."*). No entry above is removed. The 0.3.0 scope is `../VERSION.json`; its bars are `../locked_bars.json`.

- **Patch 0.2.1, power cords into pipe devices at a corner:** in 0.3.0, bar `cord_enters_pipe_device_at_corner` (built at
  `ac9d96bf60`, `b1c4092b41`). No 0.2.1 opens: his answer put everything in one increment.
- **One flight for both keep-wires switch values, proven offline:** in 0.3.0 as work that adds no bar (row
  `T_KEEP_WIRES_OFF_OFFLINE`; the gravship checks fly once after it is green both ways).
- **A ship-to-ground wire that snaps at take-off:** not 0.3.0 work. It was built and passed in 0.2.0 (bar
  `ship_to_ground_wire_snaps`); the scope page dropped it as built.
- **Proper icons, the battery in the four looks:** built and passed in 0.2.0; the scope page dropped them as built.
- **Delete the review stations nobody reads, re-judge coverage under a calibrated brief:** not 0.3.0 work; the 0.2.0
  close-out dropped both (above), and the scope page keeps them dropped. The blind round of 0.3.0 judges the new and changed
  checks with the brief that reads CALIBRATED then.
- New from the scope page: bars `launch_names_wires_that_snap`, `launch_warning_forgets_unlinked_wire`,
  `launch_warning_switch_off`, `fallen_wire_curves_onto_ground`, `shock_switch_plain`, `every_switch_off_vanilla_power`.

## From his walk of 0.3.0, 2026-12-01: entries for the next version

His words are whole on the ledger, as two OWNER notes of 2026-12-01 on
`RIMMANDRAKE_STAGE_SLACK_ZERO_THREE_WALK_NOW_SITTING_TRIAL`. Each entry below quotes the part that made it. None of these
is 0.3.0 work: "These are next version changes."

### "Safely retract wires": a colonist takes a broken wire back to its pole

- His words: "a power pole with broken wires should have the colonist right-click action to "safely retract wires" back
  to the pole (simply unlink). If you don't have this, and two poles are too far from each other to link, there's no way
  to fix the dangerous sparking wire."
- Two cases that he met on the walk. At station 43 a mast between two poles was gone, the two poles stood too far apart
  to re-string, and nothing could clear the live wire on the ground. After the gravship landed: "poles correctly showed
  some broken links but they could not be cured via unlink or anything else. The suggested "safely retract cables" option
  here would clear this up too."
- Pictures: `D:\ClaudeWork\rimmandrake\showings\walk_stage_GimmeSomeSlack_20261201_074821\his_look_station43_pole_inserted_old_wires_left.png`
  and `his_look_station42_landed_poles_broken_links.png` in the same folder.

### Link, unlink and retract are colonist jobs that take time

- His words: "I also think we need to change the "link wires" to a job a colonist must achieve, just like the "safely
  retract" as well as unlink. Laying conduit takes time, so should changing pole wire."
- Today only re-string is a colonist job. Link and unlink act at once from the gizmo.

### Shocking electrified defenses

- His words: "Shocking electrified defenses, essentially a "grid" of broken cable ends you can lay out like a floor to zap
  people passing over it."

### What a zap does, and to whom: a design pass

- His words: "better determination of what "zapping" does to you. Who gets stunned? Hurt? Manhunter/psychotic/enraged?
  Animals, droids, mechanoids, humanoids. None of these should be slick, these are crude inventions as part of GSS. Do a
  design pass to expand this idea out to add more fun."
- Also from the walk, as a note and no change: he took a charged conduit apart, and the next remaining link zapped the
  colonist. "This forces players to not work on "live wires," and... I think that's ok. But definitely a settings switch."
  The switch exists ("Live wires can shock") and he passed it. "Wow, I really see the use of Switches now in electrical
  setups with shocks included."

### A live wire in a conductive liquid zaps at a distance (with FlowWorks)

- His words: "connection with FlowWorks: make sure all flowworks fluids have Conductivity as a property alongside their
  color, viscosity, mass, opacity. Then ensure leaving a live wire sitting in conductive liquid can zap at a distance, and
  that this is displayed. Cut the power, George!"
- Two mods. Gimme Some Slack is the acting mod: the zap is its code, and it owns the contract (`standing_rulings.md` §A
  need that crosses two mods). FlowWorks declares the conductivity of each liquid in its own defs; its entry is on
  `design/concepts/FlowWorks/version/next_version/README.md`.

## 0.4.0 opened, 2026-12-06: what his answer took from this list

Appended by the Designer run `RIMMANDRAKE_OPEN_SLACK_ZERO_FOUR_ALL_FIVE_WALK_ASKS` on his card answer
(`OWNER:1796542560437770675`, about 11:35 PM PST 2026-12-05: picked **All five in one version**; also stamped on the
item as `OWNER:1796542766556515062`). No entry above is removed. The 0.4.0 scope is `../VERSION.json` and
`scope_proposal_0.4.0.md`; its bars are `../locked_bars.json`.

- **"Safely retract wires":** in 0.4.0, bar `retract_broken_wires_job` (instant unlink of broken wires whose partner is
  gone landed 2026-12-01 in `6fba205541f` and `5f050785db2`; 0.4.0 adds the dedicated button and makes it a colonist job
  with its shock exemption).
- **Link, unlink and retract as colonist jobs that take time:** in 0.4.0, bars `link_is_colonist_job`,
  `unlink_is_colonist_job`, and the switch in `new_switches_plain_default_on` (build-time auto-link stays part of pole
  construction, decided by Evidence-for-Ask).
- **Shocking electrified defenses (shock floor):** in 0.4.0, bars `shock_floor_laid_like_floor` and
  `shock_floor_zaps_crossers` (tested with one hostile or animal, never a raid); `shock_floor_zaps_colonists_too` waits
  on his taste decision 1.
- **What a zap does, and to whom (design pass):** in 0.4.0, bars `zap_reads_the_body` and `zap_tells_the_player`;
  `zapped_wild_animal_may_turn` and `zapped_machine_stun_only` / `zapped_machine_burnt` wait on his taste decisions 2
  and 3.
- **A live wire in a conductive liquid zaps at a distance:** in 0.4.0, bars `live_wire_electrifies_liquid`,
  `electrified_liquid_shown_and_cut`, and `liquid_conducts_by_its_nature`. Gimme Some Slack owns the conductivity
  contract with its default (`IsWater && extinguishesFire` -> `Water`, else `None`), so 0.4.0 builds, tests and passes
  on vanilla water, vanilla sea and non-conducting spilled fuel without waiting for FlowWorks' next version. FlowWorks'
  matching entry is on `design/concepts/FlowWorks/version/next_version/README.md`.
- **Ignition conversion (Conductor's scope decision):** live-wire fuel ignition routes through Ignition's `IgnitionLaw`
  when Ignition is loaded (no new bar; `live_wire_lights_fuel` gains a fixture case); overhead wire sway reads
  Ignition's `Wind` contract (bar `wires_lean_with_ignition_wind`).
- **Mod Settings:** plain on/off switches, default on, for wire jobs, shock floors and electrified liquid (bar
  `new_switches_plain_default_on`).
- **Work that adds no bar:** span ribbon 1.7 UV cut, Modern live cut end per colour, Industrial pole painted stubs
  erased, two close-out findings in files 0.4.0 changes (`RM_MapComponent_Aerial.cs` link queue, `CompAerialAnchor.cs`
  `launchSnapped`), and hand-read `exercises.json` lists replacing the 24 derived rows.
