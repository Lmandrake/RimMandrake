# The long-play bars: a draft of the Conductor's ruling on each

Item: `RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED`. Written 2026-11-29 1:19 AM PST by a BENCH helper, for the
Conductor to sign. This page is a draft. No bar, test table or check was edited. A cut of a bar's words is a looser bar,
and a looser bar is the Conductor's act.

The rule: `design/RimMandrake/standing_rulings.md` §Season-long play is play testing, and §A passing bar is an
experience. The list of the bars: `design/specs/2026-11-24-oversized-scenes/long_play_bars.md`. The long play that the cuts take out of
the ten `tree.json` bars is on `design/RimMandrake/play_testing_list.md` already (Graffiti `walk_lived_in` through the
Graffiti line). The season of the 20 cleanse bars is the Designer's rule that the same ruling replaced.

## What was read

- Each of the 30 bars was read once, where it lives now: the leaf `experience` in `design/concepts/<Mod>/tree.json` (10)
  and the bar `says` in `design/concepts/<Mod>/cleanse/bars.json` (20) [measured, 2026-11-29].
- None is gone, and none has changed since `long_play_bars.md` was written: the outcome check
  `python3 design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py` read FAIL 30 of 30 before this draft [measured]. So no bar is `already done`.
- The deciders of the four locked mods were read from each `version/test_table.md`.

## The verdicts

30 bars: 30 `cut`, 0 `delete`, 0 `kept`. Each bar keeps an experience that a short staged scene or an offline model of
the mechanism can decide, so no bar is only long play. The three bars that `long_play_bars.md` classed "nothing but long
play" (Contagion `walk_red_lid`, Graffiti `stories_not_tax` and `walk_lived_in`) are cuts too. In each, the events are
staged or compressed already, or the claim is a bound of a mechanism, and the long-play part is only the "lived-in" colony
or the three weeks.

The machine-readable form of each verdict (the old text, the new text, the file and the field) is
`design/specs/2026-11-24-oversized-scenes/long_play_rulings_draft.json`. The tool that applies it is `design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py`.

| mod | bar | the sentence now (quoted) | verdict | the new sentence (quoted) | looser, and what decides after |
|---|---|---|---|---|---|
| Contagion | `walk_red_lid` (tree.json) | "The player walks a lived-in Contagion colony through a Bloom day, a natural Burn with a dash, a Repulsor Burn and a gestation, and the sky and the body tell one story." | cut | "On a prepared Contagion colony the player sees a Bloom day, a natural Burn with a dash, a Repulsor Burn and a gestation, and the sky and the body tell one story." | Yes, a little, on a draft bar (held, not locked): a prepared save stands in for a colony grown by play. Decides after: the leaf's scenario (scripted save, reload and compare; `sc_walk_natural_burn_dash`; a Repulsor Burn and a birth in two orders). "One story" stays his look at his walk. |
| Graffiti | `stories_not_tax` (tree.json) | "Across three in-game weeks of an ordinary colony, the player sees graffiti make occasional stories, never a permanent mood tax or a stream of messages." | cut | "In an ordinary colony, graffiti makes occasional stories, never a permanent mood tax or a stream of messages: however many marks stand, the mood they give a colonist stays bounded, and Graffiti letters stay rare." Also in the leaf's `scenario`: "A lived-in colony of six on ordinary walls, three in-game weeks at top speed with no forcing." becomes "Offline: the shipped mark-thought and message-limiter code run against a fake clock over many in-game days with marks added daily; live: sc_rereads shows a viewer's thought refreshes at most once per day.". | Yes, on a locked bar (held). Lost: the emergent proof that three weeks of an unforced colony do not become a tax. Undo: `git revert` of the apply commit, and `sc_lived_in_soak` back as the decider. Decides after: a new offline case on the shipped thought-stacking and message-limiter code against a fake clock (none exists today: a builder writes it red-first when Graffiti advances), with `sc_rereads` as support. `sc_lived_in_soak` leaves the deciders; its claim is already on the play testing list. |
| Graffiti | `walk_lived_in` (tree.json) | "The player walks a lived-in colony: a spree, recreation tagging, a raid's exit tags and a trader visit, and sees the wall tell the colony's story." | cut | "On a prepared colony save with marks on its walls, the player sees a spree, recreation tagging, a raid's exit tags and a trader visit, and sees the wall tell the colony's story." Also in the leaf's `scenario`: "Load a lived-in save made mid-way through three in-game weeks;" becomes "Load a prepared save whose walls already hold marks of each kind;". | Yes, a little, on a locked bar (held). Lost: a save grown by three weeks of play. Undo: `git revert` of the apply commit. Decides after: `sc_walk` (`scene_walk_lived_in`) unchanged, on a prepared save; `LOOK_STAGE8` stays a support. |
| Pyrelands | `walk_season_on_the_pyre` (tree.json) | "The player plays a fresh Pyrelands colony through about two weeks on the full list: watches the burn line cross, picks scorch-fruit from the scar, sows on a fresh burn and on watered ash, shelters with a furnace-beast through an ash fall, saves mid-way while the front is walking, reloads, and finds the front, the scars, their bonuses and the fruit exactly as they were. Through it a colonist next to fire steps away from fire, and an urgently hungry colonist eats before fire duty, so none takes a burn standing in fire and none starves fighting it." | cut | "The player plays a fresh Pyrelands colony: watches the burn line cross, picks scorch-fruit from the scar, sows on a fresh burn and on watered ash, shelters with a furnace-beast through an ash fall, saves while the front is walking, reloads, and finds the front, the scars, their bonuses and the fruit exactly as they were. A colonist next to fire steps away from fire, and an urgently hungry colonist eats before fire duty, so none takes a burn standing in fire and none starves fighting it." Also in the leaf's `scenario`: "Fresh map on his full list;" becomes "Fresh map on the small list;". | Yes in words, no in proof, on a locked bar (0.2.0): no test has decided the two weeks since 2026-11-24. Lost: the promise that two weeks on the full list hold together. Undo: `git revert` of the apply commit. Decides after: `sc_reload_keeps_the_burn` and `sc_fire_sense`, as today; `LOOK_STAGE8` a support. The edit re-runs the Cold Reader exam once (0.2.0 `work_no_bar` names it). |
| FlowWorks | `walk_moat_season` (tree.json) | "The player, playing a colony through a season on the full list, does the moat sequence, saves mid-way, reloads, and finds the moat, the pond, the swimmers and the prisoners exactly as they were; the hoses, pipes, bridges and fields keep working alongside it." | cut | "The player does the moat sequence, saves mid-way, reloads, and finds the moat, the pond, the swimmers and the prisoners exactly as they were; the hoses, pipes, bridges and fields keep working alongside it." Also in the leaf's `scenario`: "Build the flagship map on his full list;" becomes "Build the flagship map on the small list;". | Yes in words, on a locked bar (0.1.0). Lost: a season of play and the full list. Undo: `git revert` of the apply commit. Decides after: `sc_walk` (`concept_scenes.py`), as today, on the small list; `LOOK_STAGE8` a support. |
| GimmeSomeSlack | `walk_scavenger_base` (tree.json) | "The player plays a scavenger colony on his full list for about a week: wires a workshop with floor cords into strips, strings overhead lines to a far mast, a raid kills a mast and cuts a floor line, a colonist re-strings it, saves mid-way with a wire down, reloads, and finds the cords still telling the truth about the grid." | cut | "The player wires a scavenger workshop with floor cords into strips and strings overhead lines to a far mast; a charge kills a mast and cuts a floor line, a colonist re-strings it, the player saves with a wire down, reloads, and finds the cords still telling the truth about the grid." Also in the leaf's `scenario`: "Fresh colony on his full list;" becomes "Fresh colony on the small list;"; "let a raid or a charge cut" becomes "let a charge cut". | Yes, on a locked bar (0.2.0). Lost: a week of play on the full list, a raid as the cause of the cut, and `LOOK_STAGE8` as a decider. Undo: `git revert` of the apply commit and of the test-table change. Decides after: `sc_save_reload_wire_down`; `LOOK_STAGE8` moves to support, and the bar proves at stage 6, not 8 (a test-table change, below). |
| PyrelandsMechanics | `walk_tribes_season` (tree.json) | "The player sends a colonist to pick in the scar of a rite party and is warned off, saves while the party is harvesting, reloads, and finds the party, its lord, its scar and its carried fruit exactly as they were; the party then walks off with the fruit. In ordinary play a rite party comes on its own, lights the grass and picks behind the front." | cut | "The player sends a colonist to pick in the scar of a rite party and is warned off, saves while the party is harvesting, reloads, and finds the party, its lord, its scar and its carried fruit exactly as they were; the party then walks off with the fruit." | Yes, on a draft bar (held, not started). Lost: the promise that a rite party comes unforced; nothing decided it. Decides after: the forced-rite scenes of the leaf (save mid-harvest, `sc_walk_scar_warning`, `sc_rite_second_order`). The claim is already on the play testing list. |
| Cauldron | `cauldron_walk` (tree.json) | "The player can resume midway through Cauldron work, repeat the core action and perform the main actions in a second order without losing protection, grove binding, vent state, health, stored fluids or completed discovery. Returning still offers dependable work and risky expeditions." | cut | "The player can resume midway through Cauldron work, repeat the core action and perform the main actions in a second order without losing protection, grove binding, vent state, health, stored fluids or completed discovery. After the reload the same dependable work and risky expeditions are still on offer." | Yes, a little, on a draft bar (held, no version). Lost: the reading "returning stays worth it over time". Decides after: `resume_walk` and `resume_walk_second_order` (after the reload the jobs and expeditions still start). |
| GelatinousSlime | `repeat_walk` (tree.json) | "At ordinary play zoom, the player can resume a mid-journey save, repeat the chosen-gene rescue and carry on with a prepared colony. The body stays useful and its costs stay legible through a different order of the main actions." | cut | "At ordinary play zoom, the player can resume a mid-journey save and repeat the chosen-gene rescue with a fresh dose. After the reload the body keeps its gains, and its gains and costs stay legible through a different order of the main actions." | Yes, a little, on a draft bar (held, no version). Lost: "carry on with a prepared colony" and "stays useful" over time. Decides after: `walk_reload_repeat`, `repeat_with_fresh_dose`, `production_and_expedition_order`. |
| Stillsand | `stillsand_walk` (tree.json) | "The tester can carry out the expedition and resupply loop, reload a save made midway and repeat the core action, then complete the main actions in a second order without losing work, discoveries or persistent consequences." | cut | "The tester can go out on one expedition and resupply, reload a save made midway and repeat the core action, then complete the main actions in a second order without losing work, discoveries or persistent consequences." | No against what the scenes stage (one expedition and resupply); yes against the reading "the loop played whole". Draft bar (held, no version). Decides after: `walk_accept`, `emptied_cave_stays_empty`, `workshop_before_or_after_cave`. |
| Abyss | `B8` (cleanse/bars.json) | "Across a complete season of ordinary full-map play the colony can keep warm lit work, farms and fishing usable amid recurring Dark, native predation and grain wear, with nearby danger returning as Unveiling closes, without runaway residue, emptied native life, stalled work or cascading errors after reload or reordered work." | cut | "With the complete Abyss running on a full map, the colony can keep warm lit work, farms and fishing usable amid recurring Dark, native predation and grain wear, with nearby danger returning as Unveiling closes, without runaway residue, emptied native life, stalled work or cascading errors after reload or reordered work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| BlueDesert | `B8` (cleanse/bars.json) | "Across a season on a full Blue Desert map, a working colony can repeatedly discover, clear, extract and cold-store resources while weather and native life continue, a local ignition remains understandable, and reloading or reversing the work order causes neither runaway destruction nor a dead or stalled biome." | cut | "On a full Blue Desert map with the complete biome running, a working colony can repeatedly discover, clear, extract and cold-store resources while weather and native life continue, a local ignition remains understandable, and reloading or reversing the work order causes neither runaway destruction nor a dead or stalled biome." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Cauldron | `whole` (cleanse/bars.json) | "Through a season of the complete Cauldron, prepared settlers keep useful forestry, food, drinking water and chemical work going amid recurring warned blooms, visible gas blasts that fling loose goods and dangerous expeditions, and resume the same livelihood after saving, reloading and reordering the work without runaway gas, ecological collapse, stalled work or an error storm." | cut | "With the complete Cauldron running, prepared settlers keep useful forestry, food, drinking water and chemical work going amid recurring warned blooms, visible gas blasts that fling loose goods and dangerous expeditions, and resume the same livelihood after saving, reloading and reordering the work without runaway gas, ecological collapse, stalled work or an error storm." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Contagion | `season` (cleanse/bars.json) | "Through a season of ordinary colony life in the Contagion, the player repeatedly reads the red storm and its warning, shelters or makes a costly useful crossing, manages changed bodies and returns for tissue while native births and readable deaths continue without a flood, an emptied valley, a stalled cycle or an error storm." | cut | "In the Contagion with its complete cycle running, the player repeatedly reads the red storm and its warning, shelters or makes a costly useful crossing, manages changed bodies and returns for tissue while native births and readable deaths continue without a flood, an emptied valley, a stalled cycle or an error storm." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| CrackedLands | `B8` (cleanse/bars.json) | "Across a season with the complete default biome running, players experience dry work, an escapable chime warning, a dangerous bank-to-bank flood and a useful wet return that dries again, with the cycle continuing coherently after reload and changed task order." | cut | "With the complete default biome running, players experience dry work, an escapable chime warning, a dangerous bank-to-bank flood and a useful wet return that dries again, with the cycle continuing coherently after reload and changed task order." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| FeverWood | `whole` (cleanse/bars.json) | "Over a season the complete colony keeps working its branch home and gathering local food while readable water interruptions leave opportunities to rescue or fight back, and a mid-consequence reload and reordered work preserve the consequences without drowning routine life in attacks, emptying the land or stalling work." | cut | "With the complete FeverWood running, the colony keeps working its branch home and gathering local food while readable water interruptions leave opportunities to rescue or fight back, and a mid-consequence reload and reordered work preserve the consequences without drowning routine life in attacks, emptying the land or stalling work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| GelatinousSlime | `whole` (cleanse/bars.json) | "Across a season on a full Slime map, the colony can keep working among renewing native life while managing absorption, failed fields, the feeding giant and receding slime rain, and can resume that routine after reload and a changed order of work." | cut | "On a full Slime map with the complete mod running, the colony can keep working among renewing native life while managing absorption, failed fields, the feeding giant and receding slime rain, and can resume that routine after reload and a changed order of work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| LanternDeeps | `B8` (cleanse/bars.json) | "Across a season of exploration, work, study and return, the complete inhabited cave keeps its light choices, living pasture, readable crystal responses and usable routes through a reload and a changed action order, without unbounded arrivals, unintended loss of native life, stalled warnings or repeated errors." | cut | "Through exploration, work, study and return, the complete inhabited cave keeps its light choices, living pasture, readable crystal responses and usable routes through a reload and a changed action order, without unbounded arrivals, unintended loss of native life, stalled warnings or repeated errors." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| LongShade | `B8` (cleanse/bars.json) | "Across a season with the complete default biome running, the player keeps making and using shelter among feeding wildlife, with understandable heat and ambush losses, while reload and reordered work preserve that cycle without a population flood, stripped habitat, stalled jobs or recurring errors." | cut | "With the complete default biome running, the player keeps making and using shelter among feeding wildlife, with understandable heat and ambush losses, while reload and reordered work preserve that cycle without a population flood, stripped habitat, stalled jobs or recurring errors." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Miasma | `B9` (cleanse/bars.json) | "With the complete default Miasma running across a season and its nursery cycle, the colony sees recurring changed shores, recoverable life and consequential rescues through reload and reordered work, without ecological engulfment, permanent barren collapse, stalled duties or recurring errors." | cut | "With the complete default Miasma running through its nursery cycle, the colony sees recurring changed shores, recoverable life and consequential rescues through reload and reordered work, without ecological engulfment, permanent barren collapse, stalled duties or recurring errors." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| RustCathedral | `B7` (cleanse/bars.json) | "Across a full-map season with the complete shipped biome active, a colony can repeat the route, salvage, disturbance, withdrawal and repayment cycle after a midway reload and changed action order without losing readable choices to a flood, a barren map, a stall or an error storm." | cut | "On a full map with the complete shipped biome active, a colony can repeat the route, salvage, disturbance, withdrawal and repayment cycle after a midway reload and changed action order without losing readable choices to a flood, a barren map, a stall or an error storm." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| SleepingIce | `B8` (cleanse/bars.json) | "Across a season a supplied camp can salvage, protect its warmth and finish ordinary work between readable breaches, with the same consequences after reloading and changing the order of its preparations." | cut | "With the complete biome running, a supplied camp can salvage, protect its warmth and finish ordinary work between readable breaches, with the same consequences after reloading and changing the order of its preparations." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Stillsand | `B_WHOLE` (cleanse/bars.json) | "With the complete first version running through a season on a full Stillsand map, the player can repeat exposed crossings, secure and use a cave, and provision a further undertaking while the desert and its ordinary life persist through a midway reload and a changed order of the main actions." | cut | "With the complete first version running on a full Stillsand map, the player can repeat exposed crossings, secure and use a cave, and provision a further undertaking while the desert and its ordinary life persist through a midway reload and a changed order of the main actions." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| TerminalBiomes | `B8` (cleanse/bars.json) | "Through a full-map season of sea visits, foraging, bank work, rescue and return travel, the crew keeps recognising each habitat and finding native life, with reachable Twilight gardens under aging wells and ordinary foragers choosing the banks in calm as the current alternates between work and warned danger without a flood of hazards, an emptied floor, stalled travel or recurring errors." | cut | "Through sea visits, foraging, bank work, rescue and return travel on a full map, the crew keeps recognising each habitat and finding native life, with reachable Twilight gardens under aging wells and ordinary foragers choosing the banks in calm as the current alternates between work and warned danger without a flood of hazards, an emptied floor, stalled travel or recurring errors." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| TheForge | `B8` (cleanse/bars.json) | "Across a full-map Forge season at shipped defaults, colonists repeatedly shelter, gather and build from the mountain’s temporary opportunities among functioning native life and foundry remains, including a mid-cycle reload and a changed order of work, without runaway destruction, lifeless ground, stalled cycles or an error storm." | cut | "On a full Forge map at shipped defaults, colonists repeatedly shelter, gather and build from the mountain’s temporary opportunities among functioning native life and foundry remains, including a mid-cycle reload and a changed order of work, without runaway destruction, lifeless ground, stalled cycles or an error storm." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| TheRot | `B7` (cleanse/bars.json) | "Over a season in the complete Rot, a colony can keep using fungal shelter, harvest and storage while the forest and its native food web renew, with understandable losses and workable routes through weather changes, a reload and reordered colony work." | cut | "In the complete Rot, a colony can keep using fungal shelter, harvest and storage while the forest and its native food web renew, with understandable losses and workable routes through weather changes, a reload and reordered colony work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Warscar | `W9` (cleanse/bars.json) | "Over a natural season with the complete shipped Warscar running, a colony can shelter, scavenge and follow a complete dust cycle while the native battlefield and food web endure and salvagers carry its mental cost, through reload and a changed order of work." | cut | "With the complete shipped Warscar running, a colony can shelter, scavenge and follow a complete dust cycle while the native battlefield and food web endure and salvagers carry its mental cost, through reload and a changed order of work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Wastes | `B8` (cleanse/bars.json) | "Across a season of the complete Wastes, settlers can maintain an occupied refuge and undertake salvage among surviving native life while ash and recovering roots change the outside ground, without the map becoming uniformly lethal, harmless, stalled or overwhelmed by errors, including after a mid-season reload and reordered work." | cut | "In the complete Wastes, settlers can maintain an occupied refuge and undertake salvage among surviving native life while ash and recovering roots change the outside ground, without the map becoming uniformly lethal, harmless, stalled or overwhelmed by errors, including after a midway reload and reordered work." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| Webwork | `B8` (cleanse/bars.json) | "Across a season on a full Webwork map with all retained mechanics running, the colony can keep a clearing, take treasure and encounter living web predators without the map becoming a predator flood, an emptied jungle, a stalled cycle or an error storm, including saved reload and reordered actions." | cut | "On a full Webwork map with all retained mechanics running, the colony can keep a clearing, take treasure and encounter living web predators without the map becoming a predator flood, an emptied jungle, a stalled cycle or an error storm, including saved reload and reordered actions." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |
| WeepingStones | `B9` (cleanse/bars.json) | "Across a season on a full map the colony lives among dry stone and native plant clusters and animals at water, repeatedly farms food, reads and remedies a troubled pen, and resumes after saving without runaway stock, bare habitat, stalled work or repeated errors." | cut | "On a full map the colony lives among dry stone and native plant clusters and animals at water, repeatedly farms food, reads and remedies a troubled pen, and resumes after saving without runaway stock, bare habitat, stalled work or repeated errors." | Yes, on a proposal bar (not locked; held mod). Lost: a live run of a whole season. Decides after: the bar's own `sees` instrument, offline part (the whole-map model runs the mechanisms over their own time: no flood, no emptied life, no stall), and one staged scene on a composed map with time set ahead: a midway save and reload and a second order of the work. |

## What the cuts leave for others, outside the bar sentences

These are not verdicts. Each is a change that a verdict makes due. The owner of each is named.

- **Gimme Some Slack test table.** `LOOK_STAGE8` leaves the deciders of `walk_scavenger_base` and becomes a support. The
  bar then proves at stage 6, not 8. Owner: the Conductor (a decider removed is part of the looser bar), then the next
  GSS builder updates `version/test_table.json`.
- **Graffiti test table.** `sc_lived_in_soak` leaves the deciders of `stories_not_tax`. A new offline case decides the bar:
  the shipped thought-stacking and message-limiter code against a fake clock, red first on a planted fault. Owner: the
  Graffiti builder when Graffiti advances (Graffiti is held).
- **The rest of each leaf** (`oracle_proposed`, `tier_reason`, `tier_proposed`) still names a week, a long run or the full
  list in Graffiti `stories_not_tax`, Pyrelands, FlowWorks and Gimme Some Slack. These fields do not decide a bar. Owner:
  the mod's next builder, in the same commit as its next `tree.json` change (one Cold Reader re-run, not two).
- **The cleanse proposals.** In the 20 cleanse bars, `range`, `sees` and `tests.reject` still name a 15-day season or a
  full season. The check reads only `says`. Owner: the Designer, at that mod's next cleanse touch (design text on a held
  mod is allowed).
- **The Cold Reader exam.** A change of `tree.json` voids the mod's Cold Reader exam
  (`design/concepts/Pyrelands/version/polish.md`). Pyrelands 0.2.0 names this edit in `VERSION.json` `work_no_bar`.

## Lines for the Conductor

- **The full list.** The cuts also take "on the full list" out of the Pyrelands, FlowWorks and Gimme Some Slack sentences,
  and "on his full list" out of their scenarios. The ruling of 2026-11-24 (§Mod development runs on small lists) says that
  no test asks for the full list, so those words could not be passed either. This is a second looser part of the same three
  bars. If you want it ruled apart, drop the scenario lines from the JSON before you apply.
- **Raids.** The Gimme Some Slack cut changes "a raid kills a mast" to "a charge kills a mast", by the raid pause
  (§The cheapest test that decides the bar). Graffiti `walk_lived_in` keeps "a raid's exit tags": Graffiti's own function
  includes raiders' marks, so the scene keeps its raid and waits on `raid_pause.py show`. The FlowWorks scenario still says
  "save while raiders swim", while the raid proof moved to FlowWorks 0.2.0 on 2026-11-24. That is outside the long-play
  cut and is not drafted here.
- **The PyrelandsMechanics hold.** The Deep Desert Tribes mod sleeps ("We are not ready to do faction work yet. The tribes
  sleep until we start faction work much later.", `src/RimMandrake/rimflow/mod_owner_hold.json`, 2026-11-26). Its hold
  record allows no design pass. The cut deletes one sentence that a standing rule already voids, and it starts no faction
  work. Recommendation: apply it now. If you class it as a design pass, it waits, and the outcome check of this item stays
  red on that one bar until the tribes wake.
- **Bar ids.** `walk_season_on_the_pyre`, `walk_moat_season`, `walk_tribes_season` and Contagion's `season` keep their ids.
  An id is not a sentence, and a rename touches every reference. Recommendation: keep them.

## How to apply

Each block is one mod. The first line is a dry run: it names each change and writes nothing. `--apply` writes. Each
replacement is exact text in the raw file, so each file keeps its own format. A replacement applies only when its old
text stands once in the file and inside the named field. If one replacement of a mod does not apply, no file of that mod is
written (exit 1, each fault named). A ruling that stands already reads `already applied`. Exit 2: could not look.

Tested on a copy of `design/concepts` [measured, 2026-11-29]: the dry run of all 25 mods read 25 WOULD APPLY, exit 0.
`--apply all` changed 29 files and 35 lines, and the outcome check then read PASS 30 of 30. A second `--apply all` read
`already applied` 37 times, exit 0. With Graffiti's sentence reworded first, Graffiti was refused, its file untouched, and
Pyrelands in the same call applied (exit 1). With a cleanse file removed, exit 2.

After the last block, run the outcome check. It exits 0 when no bar asks for long play:

```
python3 design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py
```

### Contagion

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Contagion
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Contagion
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Contagion walk_red_lid, season: long-play words cut (the Conductor's ruling)" design/concepts/Contagion/tree.json design/concepts/Contagion/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Contagion walk_red_lid, season cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser draft bars walk_red_lid and cleanse season (held): a prepared save for a lived-in colony; no live season run; lost: a colony grown by play and a live season run; undo: git revert of the apply commit" --publish
```
### Graffiti

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Graffiti
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Graffiti
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Graffiti stories_not_tax, walk_lived_in: long-play words cut (the Conductor's ruling)" design/concepts/Graffiti/tree.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Graffiti stories_not_tax, walk_lived_in cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser bars stories_not_tax and walk_lived_in (locked 0.1.0, held); lost: three weeks of an unforced colony as the proof of no tax, and a save grown by three weeks; undo: git revert of the apply commit, sc_lived_in_soak back as decider" --publish
```
### Pyrelands

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Pyrelands
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Pyrelands
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Pyrelands walk_season_on_the_pyre: long-play words cut (the Conductor's ruling)" design/concepts/Pyrelands/tree.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Pyrelands walk_season_on_the_pyre cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser bar walk_season_on_the_pyre (locked 0.2.0): the two weeks on the full list go; lost: the words two weeks on the full list, which no test decided since 2026-11-24; undo: git revert of the apply commit" --publish
```
### FlowWorks

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py FlowWorks
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply FlowWorks
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: FlowWorks walk_moat_season: long-play words cut (the Conductor's ruling)" design/concepts/FlowWorks/tree.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: FlowWorks walk_moat_season cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser bar walk_moat_season (locked 0.1.0): a season of play and the full list go; lost: a season of play on the full list; undo: git revert of the apply commit" --publish
```
### GimmeSomeSlack

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py GimmeSomeSlack
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply GimmeSomeSlack
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: GimmeSomeSlack walk_scavenger_base: long-play words cut (the Conductor's ruling)" design/concepts/GimmeSomeSlack/tree.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: GimmeSomeSlack walk_scavenger_base cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser bar walk_scavenger_base (locked 0.2.0): a week on the full list and a raid go; lost: a week of play on the full list and a raid as the cause of the cut; undo: git revert of the apply commit" --publish
```
### PyrelandsMechanics

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py PyrelandsMechanics
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply PyrelandsMechanics
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: PyrelandsMechanics walk_tribes_season: long-play words cut (the Conductor's ruling)" design/concepts/PyrelandsMechanics/tree.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: PyrelandsMechanics walk_tribes_season cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser draft bar walk_tribes_season (held): the unforced rite party goes to the play testing list; lost: a promise that nothing decided; undo: git revert of the apply commit" --publish
```
### Cauldron

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Cauldron
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Cauldron
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Cauldron cauldron_walk, whole: long-play words cut (the Conductor's ruling)" design/concepts/Cauldron/tree.json design/concepts/Cauldron/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Cauldron cauldron_walk, whole cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser draft bars cauldron_walk and cleanse whole (held); lost: returning stays worth it over time, and a live season run; undo: git revert of the apply commit" --publish
```
### GelatinousSlime

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py GelatinousSlime
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply GelatinousSlime
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: GelatinousSlime repeat_walk, whole: long-play words cut (the Conductor's ruling)" design/concepts/GelatinousSlime/tree.json design/concepts/GelatinousSlime/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: GelatinousSlime repeat_walk, whole cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser draft bars repeat_walk and cleanse whole (held); lost: carry on with a prepared colony, the body stays useful over time, and a live season run; undo: git revert of the apply commit" --publish
```
### Stillsand

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Stillsand
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Stillsand
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Stillsand stillsand_walk, B_WHOLE: long-play words cut (the Conductor's ruling)" design/concepts/Stillsand/tree.json design/concepts/Stillsand/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Stillsand stillsand_walk, B_WHOLE cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser draft bars stillsand_walk and cleanse B_WHOLE (held); lost: the loop played whole, and a live season run; undo: git revert of the apply commit" --publish
```
### Abyss

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Abyss
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Abyss
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Abyss B8: long-play words cut (the Conductor's ruling)" design/concepts/Abyss/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Abyss B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### BlueDesert

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py BlueDesert
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply BlueDesert
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: BlueDesert B8: long-play words cut (the Conductor's ruling)" design/concepts/BlueDesert/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: BlueDesert B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### CrackedLands

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py CrackedLands
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply CrackedLands
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: CrackedLands B8: long-play words cut (the Conductor's ruling)" design/concepts/CrackedLands/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: CrackedLands B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### FeverWood

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py FeverWood
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply FeverWood
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: FeverWood whole: long-play words cut (the Conductor's ruling)" design/concepts/FeverWood/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: FeverWood whole cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar whole (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### LanternDeeps

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py LanternDeeps
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply LanternDeeps
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: LanternDeeps B8: long-play words cut (the Conductor's ruling)" design/concepts/LanternDeeps/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: LanternDeeps B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### LongShade

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py LongShade
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply LongShade
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: LongShade B8: long-play words cut (the Conductor's ruling)" design/concepts/LongShade/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: LongShade B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### Miasma

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Miasma
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Miasma
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Miasma B9: long-play words cut (the Conductor's ruling)" design/concepts/Miasma/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Miasma B9 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B9 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### RustCathedral

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py RustCathedral
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply RustCathedral
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: RustCathedral B7: long-play words cut (the Conductor's ruling)" design/concepts/RustCathedral/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: RustCathedral B7 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B7 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### SleepingIce

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py SleepingIce
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply SleepingIce
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: SleepingIce B8: long-play words cut (the Conductor's ruling)" design/concepts/SleepingIce/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: SleepingIce B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### TerminalBiomes

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py TerminalBiomes
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply TerminalBiomes
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: TerminalBiomes B8: long-play words cut (the Conductor's ruling)" design/concepts/TerminalBiomes/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: TerminalBiomes B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### TheForge

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py TheForge
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply TheForge
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: TheForge B8: long-play words cut (the Conductor's ruling)" design/concepts/TheForge/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: TheForge B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### TheRot

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py TheRot
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply TheRot
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: TheRot B7: long-play words cut (the Conductor's ruling)" design/concepts/TheRot/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: TheRot B7 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B7 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### Warscar

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Warscar
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Warscar
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Warscar W9: long-play words cut (the Conductor's ruling)" design/concepts/Warscar/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Warscar W9 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar W9 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### Wastes

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Wastes
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Wastes
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Wastes B8: long-play words cut (the Conductor's ruling)" design/concepts/Wastes/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Wastes B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### Webwork

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Webwork
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Webwork
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: Webwork B8: long-play words cut (the Conductor's ruling)" design/concepts/Webwork/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: Webwork B8 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B8 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
### WeepingStones

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py WeepingStones
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply WeepingStones
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: WeepingStones B9: long-play words cut (the Conductor's ruling)" design/concepts/WeepingStones/cleanse/bars.json
python3 src/RimMandrake/rimflow/cli.py note RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED --text "ruled: WeepingStones B9 cut, at <sha>" --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "looser cleanse proposal bar B9 (held, not locked): no live season run; lost: a live run of a whole season; undo: git revert of the apply commit" --publish
```
