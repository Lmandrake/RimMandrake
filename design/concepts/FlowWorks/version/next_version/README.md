# FlowWorks: next version (after 0.1.0)

Divergent work: anything that shifts or extends the 0.1.0 vision (`../vision.md`). Each entry is a pre-written ticket with its acceptance test, who proposed it, when, and why it was not taken now. **Protected: append-only for agents; removing an entry is his call.** Nothing here changes a 0.1.0 bar.

*No open judge gap was sorted here.* The entries below are here by his word:

## RIMMANDRAKE_DESIGN_FLOWWORKS_DIG_INTERFACE_CONSOLIDATION (FlowWorks 0.2.0, owner by card 2026-11-13)
- **Decided:** owner by card 2026-11-13, 10:12 PM PST, asked where the dig interface redesign belongs: *"All in the next version"* (OWNER:1794636834064875208). The whole redesign, the 40-entry depth menu included, is Divergent; it moves no 0.1.0 bar.
- **What:** design the dig interface and consolidate the controls for dig, repair, fill in and the rest; input `design/specs/2026-11-13-flowworks-dig-interface-census.md`. The dig-speed target ("it's slow") is a question inside this design.
- **Acceptance test:** none yet, design with him (as filed).

## RIMMANDRAKE_DESIGN_MELEE_SHOVE_INTO_PIT_CONTEST_FLOWWORKS (FlowWorks 0.2.0, owner by card 2026-11-14)
- **Decided:** owner by card 2026-11-14, about 2:10 PM PST, asked when the melee shove into a pit should be designed: *"Next FlowWorks version"* (OWNER:1794694163670985006). Divergent, FlowWorks 0.2.0; it moves no 0.1.0 bar.
- **What:** one pawn shoves another into an open pit, a contest of both masses and both melee skills or dodge.
- **Who, when:** his words 2026-11-13 09:55 PST, on Explosive Knockback's card: *"Melee shove is a great idea, but it belongs in FlowWorks, not here."* Filed to the ledger that day (target v1).
- **Why not 0.1.0:** the 0.1.0 vision has no pawn-on-pawn shove; adding it extends the vision (Divergent). It was filed before versions existed; he answered now-or-next by card 2026-11-14 (next).
- **Acceptance test:** none, design not yet argued (as filed).

## Wetting, four bars moved out of 0.1.0 (FlowWorks 0.2.0, owner by card 2026-11-14)
- **Decided:** owner by card 2026-11-14, about 9:43 PM PST, asked what 0.1.0 does about wetting: *"Move wetting to 0.2.0: the wetting bars leave 0.1.0 by his word and arrive in 0.2.0 with the thin film"* (OWNER:1794721673433243094). A change to a locked version by his card; journal, Conductor interventions, 2026-11-14 10:30 PM PST.
- **Why:** his ruling of 2026-11-14 12:01 PM PST, *"ALL game wetness should now migrate to a thin film"* (held row 2026-11-14#10f, `RIMMANDRAKE_DESIGN_SPILLED_WATER_WET_GROUND_ONE_STATE`). A separate wetted state built for 0.1.0 would be work the film removes.
- **The bars, as they stood in 0.1.0** (full objects, with their tests, in `wetting_from_0.1.0.json` beside this file):
  - `inv_irrigation` (record.json inventory): ground within two squares of a filled canal is wetted (Stillsand's spilled-water technique); plants there have water and use it up; plants also drink standing flood water.
  - `canal_wets_two_squares` (tree leaf, experience): ground within two squares of a filled canal reads wetted and crops there have water; fast growth uses it up until the canal reapplies it; plants under a flood drink it down.
  - `wetting_is_not_flood` (tree leaf, experience): wetted ground is never drawn or behaving as standing water.
  - `wetness_probe` (tree leaf, instrument): a per-cell read of wetting level, cause and the water a plant drew.
  - Not moved: `d_wetting` (his words, a decision in `record.json`) and `exam.json`'s two wetting scenarios (a record of the exam taken at the lock).
- **The 0.2.0 Designer pass owes:** reconcile these bars with the thin film. `wetting_is_not_flood` ("never standing water") and a film may disagree; that is the pass's question, not settled here.
- **Build items now aimed at 0.2.0:** `FLOWWORKS_WETTING_BUILD_TWO_SQUARES_DAMP`, `FLOWWORKS_WETPROBE_BUILD_READ_THE_DAMP_FIRST` (ledger notes 2026-11-14 10:30 PM PST); both follow the design pass `RIMMANDRAKE_DESIGN_SPILLED_WATER_WET_GROUND_ONE_STATE`.
- **Acceptance test (written for 0.1.0's wording, red as intended):** `python3 src/RimMandrake/FlowWorks/selftest_stage3_owed.py --only wetting` and `--only wetness_probe`; live `python.exe src\RimMandrake\FlowWorks\northstar\concept_scenes.py --scene scene_wetting --out <json>`, UNRUN. The 0.2.0 pass rewrites them to the film.

## RIMMANDRAKE_REBUILD_SWALE_AS_SOAKING_FLOOR_NOT_FURNITURE (FlowWorks 0.2.0, owner by card 2026-11-14)
- **Decided:** owner by card 2026-11-14, about 9:47 PM PST, asked which version the swale rebuild belongs to: *"Next version, 0.2.0; 0.1.0's bars do not move"* (OWNER:1794721683744408896). Divergent; it moves no 0.1.0 bar.
- **What:** `RM_Swale` rebuilt as a floor tile that soaks water fast and turns nearby ground to fertile soil, not a Building (his look 2026-11-14, row 4: *"The Swale should be a floor-tile type that encourages rapid water absorption and transforms nearby terrain to fertile soil, not a weird metal slide-looking piece of furniture."*).
- **Why not 0.1.0:** no 0.1.0 bar names the swale; its soaking is wetness, which his thin-film ruling moves to 0.2.0.
- **Acceptance test:** on the item (offline: `RM_Swale` is a TerrainDef with a designation category and no Building ThingDef of that name; nothing references the old ThingDef; a selftest shows a swale cell soaking faster than plain soil and upgrading adjacent sand).

## The raid proof, moved out of 0.1.0 (FlowWorks 0.2.0, owner, typed 2026-11-23)
- **Decided:** owner, about 11:05 PM PST: *"Can we move the raid item in Flowworks into the next version and handle it then, so FlowWorks can pass otherwise now?"* (OWNER:1795504867390195471). The Conductor answered yes. Earlier that night he paused raid tests until better tools exist, and said of FlowWorks that testing raiders on ladders and moats *"is a real need"*.
- **lost:** FlowWorks 0.1.0 passes with no real raid ever assaulting a moat, trench, island or pit; the walker scenes show that pawns path, cross and climb, not that raider AI chooses to.
- **undo:** move the listed bars and scenes back from next_version into the 0.1.0 locked bars and test table and re-pin.
- **Bars moved** (full objects, as they stood, with their scenes, tests and file lists, in `raid_from_0.1.0.json`):
  - `moat_raid_sequence` (leaf): raiders swim the moat, are held when it drains, are taken from the rim, and the moat burns round them. The part that needs no raider stays in 0.1.0 as `moat_drains_and_burns` (`sc_moat_walkers`, `sc_hole_prison`, `sc_sluice`, `sc_toss_flame`).
  - `raiders_fetch_their_fallen` (leaf) and `inv_raider_fetch_fallen` (inventory): the rest chop a ladder and go down for their fallen, and leave them when driven off. The code is built and ships in 0.1.0; its offline test `T_FETCH_FALLEN_OFFLINE` stays in the 0.1.0 table as support of `inv_pit_access`.
  - `raiders_shelter_only_where_they_can_climb_out` (the raider clause of `trench_gives_cover` and `inv_trench_cover`): raiders shelter only in trenches they can climb out of, never in a cage-like pit. The cover stays in 0.1.0 (`sc_trench_cover_pawns`).
  - `raiders_break_a_winch_and_escape` (the raider clause of `island_bridges_trap_and_fail`): raiders trapped on the span go for a winch, break it and escape; the defence still counts. The trap, the dropped leaf and the way off stay in 0.1.0 (`sc_islands_walker`).
- **Scenes moved:** `sc_moat_raid`, `sc_trench_cover`, `sc_islands`, `sc_pit_trap_raid`, `sc_fetch_fallen`, and the showcase `pit_trap`. Their staging code and offline selftests stay in `src/RimMandrake/FlowWorks/northstar/`.
- **Open fault that comes with them:** `RIMMANDRAKE_TRACE_FLOWWORKS_HELD_RAIDER_LEFT_DRAINED_MOAT` (visit 9, seen in 1 of 3 valid runs of `sc_moat_raid`; its cause is unknown). A held pawn that climbs out of a drained moat would also break the 0.1.0 bar `ways_in_and_out`; no scene of 0.1.0 has shown it.
- **Waits for:** the test tools that can hold a raid still (`design/specs/2026-11-23-bridge-v2/`); `raid_pause.py lift`.
- **Acceptance test:** `python.exe src\RimMandrake\FlowWorks\northstar\concept_scenes.py --scene scene_moat_raid --out <json>`, and the same with `scene_trench_cover`, `scene_islands`, `scene_pit_trap_raid` and `scene_fetch_fallen`: every row PASS. While raid tests are paused each reads PAUSED.

## The test hooks go into FlowWorks (rimflow `RIMMANDRAKE_BUILD_MOD_TRACE_AND_RESET_HOOKS_BY_REFLECTION`)

- **Proposed by:** the Bridge v2 build order (`design/specs/2026-11-23-bridge-v2/06_build_order.md`, "first use in Explosive Knockback and FlowWorks when each next advances"), filed 2026-11-24 6:41 PM PST by the ticket that built the hooks.
- **What:** compile `src/RimMandrake/_Shared/TestHooks/RMTestHooks.cs` into `src/RimMandrake/FlowWorks/Source/RimMandrake_FlowWorks.csproj` (its RELEASE build too); an `[RMReset]` and an `[RMDigest]` hook over the per-scene state that the mod keeps (the builder lists each static cache, counter and pending callback first); `RMTrace.Emit` at the branches that a scene must tell apart, first in `sc_moat_raid` and the ordered rescue. Contract and rules: `design/specs/2026-11-23-bridge-v2-mod-hooks/boundary.md`.
- **Why not now:** a mod converts its scenes when it next advances, as a planned change of its next version; no current bar moves. The hooks are test apparatus: they add no bar and no player-facing behaviour. A helper's recommendation: the version in which this mod's scenes move onto the scene library. The Conductor decides the version at filing.
- **Acceptance test:** live, `jawa/mod_hooks action=list` lists the mod with build `RELEASE`, `trace` yes, a reset hook, a digest hook and no problem; `action=prove step=clean`, one scene act that dirties the state, `step=dirty` reads `digestProven` true; `action=reset` then reads `verified`. Offline: `python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/bridgetools/selftest_test_hooks.py` stays green. Red at filing: the mod's csproj does not compile `RMTestHooks.cs`.

## RIMMANDRAKE_FIND_STAR_WARS_JUMP_PACK_ELSE_MAKE_ONE_BLACKSTAR_WEARS: raiders are dressed from jump gear by capability (FlowWorks 0.2.0)

- **Decided:** owner, 2026-11-24 about 11:15 PM PST (ledger note on `RIMMANDRAKE_RULE_RAIDER_JUMP_PACKS_THE_SHIP_LIST_CUTS`): *"The jump pack should NOT be cut for FlowWorks, it was a RimStarWars decision/setting specific decision."* *"Raiders having a jump gene could also of course cross that way."* FlowWorks keeps raider jump packs and stays setting-free. The brief of the item names this a 0.2.0 change; it moves no 0.1.0 bar.
- **What is already by capability (no change):** the crossing itself. `RM_RaiderTrench.TryGetJump` takes any worn apparel with a usable `Verb_Jump` and any castable `Verb_CastAbilityJump` ability (the longjump-legs gene and its kin).
- **What changes:** the dressing patch `RM_Patch_Raid_JumpPacks` (`Source/Superdeep/RM_RaiderTrench.cs`) reads one def, `GetNamedSilentFail("Apparel_PackJump")`. The ship cut list cuts that def, so on the Star Wars setting no raider is dressed, though three Star Wars jetpacks with `Verb_Jump` load from `mandrake.rsw.armoury` (`guy762_Jetpack_light`, `guy762_Jetpack_heavy`, `guy762_Jetpack_missile`; measured in the def capture of 2026-11-24T15:48Z). The patch is to build its candidates once from `DefDatabase<ThingDef>` (apparel whose verbs hold `Verb_Jump` or a subclass; a cut def is not in the database), dress nobody when the list is empty, pick per raider with a pure `RM_RaiderTrenchMath.PickJumpGear(id, n)`, and skip a pick that the raider cannot wear without dropping something. A choice for the 0.2.0 Designer: prefer gear at or under the raiding faction's tech level.
- **Why not now:** FlowWorks 0.1.0 is in Stage 6 (in-game acceptance); a Divergent change enters the next version at Stage 1 (`design/specs/2026-11-13-maturation-pipeline.md`). The raider bars are in 0.2.0 already (the raid proof entry above).
- **Acceptance test:** `python3 src/RimMandrake/FlowWorks/owed_0_2_0_raider_jump_gear.py --dotnet`: exit 0 (the build that makes it green renames it `selftest_flowworks_raider_jump_gear.py`, so the selftest run finds it). RED today (exit 1: A1 a def named by literal, A2 no candidates from the loaded defs, A3 no empty-list return, A4 no pure pick; B owes 3 or more SelfTest cases `RaiderTrench_jump_gear_*`). Seen GREEN on a planted patch, offline, 2026-11-24. Live, UNRUN while raid tests are paused: on the FlowWorks small list plus `mandrake.rsw.armoury`, with `Apparel_PackJump` cut, a raid of an industrial-or-better faction on a map with a dug trench arrives with some raiders in a Star Wars jetpack.

## RIMMANDRAKE_DEEPEN_FLOWWORKS_PIT_LOOK_HE_SUSPECTS_READS_SHALLOW: a pit looks as deep as it is (FlowWorks 0.2.0, owner 2026-11-24)
- **Decided:** owner, 2026-11-24 (ledger note on the item, his approval of the stepped-pit and `RM_PIT_DEPTH_LADDER_AFTER` looks for 0.1.0): *"please file a ticket for the NEXT version that we need to make pits look as deep as they are... they read way too shallow compared to their actual look (I suspect). But for now both of these looks pass."* Divergent; it moves no 0.1.0 bar.
- **Measured (2026-11-25, `design/specs/2026-11-25-pit-reads-as-deep/`):** his suspicion holds. For 3x3 pits of 2 to 16 m, no drawn cue shows more than about 1.7 m: the north face is shorter than a colonist beside it at every depth (a 16 m face reads as 0.9 m), the cast shadow is 5 to 9 times shorter than the sun's, and 77 to 88% of the floor stays in view where the colonist's own scale hides it past about 4 m. The scale rests on one capture and an assumed 1.75 m person.
- **What:** design and build a pit look that reads its depth, and keeps a trapped pawn and liquid on the floor in sight. Directions in the spec's README: a true cast shadow (depth / tan of sun elevation, his Direct Sun principle) and less sky at the bottom are recommended; a taller, banded north face is the third. The art judge picks among mocks; he judges the result.
- **Proposed bar (the Designer adopts or rewrites it at Stage 1):** at default zoom by day, a player who sees a dug pit beside a standing colonist puts its depth in the right band without reading a number (shallower than the colonist, a few colonists deep, or a deep shaft), and a pawn or liquid on its floor stays in sight.
- **Acceptance test:** none, a look he judges at his walk (as filed). The instrument for before and after: `python3 design/specs/2026-11-25-pit-reads-as-deep/measure.py` (its `--check` exits 1 when the offline twin drifts from the C# build, so a changed look must update the twin to be measured).

## Caller scenario tests from the mined live bugs: fw_melee_across_lip, fw_raid_stall_reach

- **What:** two offline scenario tests of the pit melee caller `RM_PitReach` (`src/RimMandrake/FlowWorks/Source/Superdeep/RM_Patch_PitLipMelee.cs`). The scenarios run on real game types, after the pattern in `design/RimMandrake/2026-11-07-pocock-design/pilot_realtypes/`. The live record holds both as caller bugs (`design/RimMandrake/2026-11-07-pocock-design/06-mined-live-bugs.md`). The scenarios follow the owner's rule of 2026-11-23, `RIMMANDRAKE_ENACT_PIT_MELEE_REACH_EQUALS_CLIMB_SIZE_DECIDES`: melee across a pit's edge works exactly when the attacker's body could take that step.
  - `fw_melee_across_lip` (`RM_PitReach.Strikes`): a man-sized raider on a pit floor deeper than his climb limit cannot strike a pawn on the lip, and a body that could take the step can.
  - `fw_raid_stall_reach` (`RM_PitReach.WorthAttacking`): a melee raider whose only colonist is across a pit that he cannot strike across picks a reachable target or none, so the raid does not stall.
  - Dropped as stale: `fw_trapped_target_pick` (drafted archers held their fire on a pit raider until his first real attack). The 2026-11-23 reach rule replaced that behaviour. Today's code has no such gate.
- **Who, when, why not now:** the owner adopted the scenario policy by card 2026-11-08 ("Policy plus real-types pilot"; item `RIMMASTER_WEIGH_POCOCK_SKILLS_TRIAL_BEFORE_INSTALL`, `design/RimMandrake/2026-11-07-pocock-design/06-mined-live-bugs.md` §Seed set). The seed is a live-found caller bug: its fix is on the build, and no offline test reads the caller. It moves no bar of the current version. It adds a cheaper regression check beside the live scene that decides the bar today. The Conductor decides at filing whether it stays here (recommended: next version).
- **Acceptance test:** both scenarios run offline from the mod's tests. `maturation.py red-seen FlowWorks <test id>` records each one red on a planted fault in `RM_PitReach` (the depth comparison inverted), and green on the build.

## Build where the water already stands, and swim out to the work (from BRIDGES_DIG_DESIGN_THREE_WAYS_EACH)

- **What:** let a player place and build where water already stands (deep water has no vanilla affordance, so this needs our own placement rule). Builders reach such a site by swimming or from footing beside it, and the job does not thrash or drown them.
- **Who, when:** his words 2026-10-25 (BENCH ledger, BRIDGES_DIG_DESIGN_THREE_WAYS_EACH): *"Gotta think about building where it's already underwater too: we should just let that happen, it needs to happen. But need to think about people swimming out to worksites to make sure it doesn't break anything."* Ground analysis of that day: `D:\ClaudeWork\rimmandrake\design_bridges_dig_20261024\GROUND_TYPES_ANALYSIS.md` (swim risk: job thrash and drowned builders; recommends building from footing).
- **Why not 0.1.0:** no 0.1.0 bar names building in standing water. The other three areas of that design ticket were built and closed (SUSPENSION_ISLANDS_BUILD_TOWERS_COST_PLENTY, DIG_SPOIL_BUILD_GRAVEL_PAYS_ITS_WAY, PIT_DIG_FIX_SAND_SLIDES_BACK_IN, the one-drag drawbridge); this part was carried by nothing (searched 2026-11-26). It extends the vision (Divergent). The Conductor decides at filing whether it stays here (recommended: next version).
- **Proposed bar (the Designer adopts or rewrites it):** a player can order a structure built on a square of standing water; a colonist reaches it, builds it and comes back without drowning or abandoning the job.
- **Acceptance test:** none yet, design not argued (the Designer writes it with the bar).

## Ledger tickets held for 0.2.0 (Work Bundle WB-mod-FlowWorks-20261126-113858, 2026-11-26)

- **What:** each ticket below stays open in the rimflow ledger, with its own spec and history (`rimflow show <ID>`); this list is where a 0.2.0 Designer pass finds them. None moves a 0.1.0 bar.
- **Why not 0.1.0:** the FlowWorks ticket sweep of 2026-11-22 (`design/concepts/FlowWorks/ticket_sweep_2026-11-22.md`) classed each KEEP_NEXT, or the owner's own words put it in v2 (target v2 on the ledger).
  - `DIG_RIG_BUILD_BUCKET_OVER_THE_PIT`, `FOUNTAIN_SCULPTURES_DESIGN_WATER_MEETS_ART` and `SIEGE_RAID_BUILD_SHELLS_OVER_THE_PIT` no longer stay open: the three tickets are pure v2 ideas, and each is closed with its whole text in the section "Three v2 ideas moved from tickets" below (2026-11-26)
  - `DROWNING_ESCAPE_FIX_READS_DECK_ABOVE`, `INDUSTRIAL_RUINS_FIX_HIDDEN_EH_DEPENDENCY`, `REFUSED_HANDOVER_DRAIN_FIX_PUDDLE_OVERSTAYS`, `RIMMANDRAKE_REFUSE_PITS_IN_LOOSE_GROUND_EVEN_BY_BRIDGE`, `RIMMANDRAKE_SHORT_DROWNED_ELECTRONICS_LIKE_RAIN_DOES`, `WALL_SCALING_BUILD_ROPE_OVER_RAMPARTS`, `RIMMANDRAKE_DESIGN_SPILLED_WATER_WET_GROUND_ONE_STATE` (sweep KEEP_NEXT)
- **Acceptance test:** each ticket's own.
- Also held for 0.2.0 (same bundle, 2026-11-26): `RIMMANDRAKE_ANIMATE_POUR_SPILL_SHEET_ARRIVES_ALL_AT_ONCE`. The dev pour's overflow still lays its whole spill in one call (`RM_SheetMath.ResolveSpills` fills each lip square to the sheet cap, nearest first). His walk of 2026-11-25, station 75, put how liquid sheets on the ground look and flow in the next version: "NEXT VERSION we need to do a LOT of work on what all the differnt fluids look like as thin sheets on the ground, how they flow, etc." (`RIMMANDRAKE_DESIGN_FLUID_THIN_SHEETS_TAR_SHOWED_MISTY_GREY`). A spill that grows ring by ring over time belongs to that design.
- Also held for 0.2.0 (same bundle, 2026-11-26): `RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP`. Its owed criterion A3 (raiders breach a 4 m trench by fill; FAILED as MOD on 2026-10-24, r52.json, never re-run) is raider AI under a real raid: the raid proof moved to 0.2.0 by his words of 2026-11-23 (section above), and the raid pause stops its test.

## Three v2 ideas moved from tickets (FlowWorks 0.2.0, moved 2026-11-26)

Each of these three ledger tickets held only an idea: nothing built, no failure, no test. Each ticket was closed with the reason that this section keeps it, so the text of each ticket is whole here. All three are Divergent additions for FlowWorks 0.2.0. The table of the move: `design/pre_design_concepts/moved_2026-11-26.md`.

### DIG_RIG_BUILD_BUCKET_OVER_THE_PIT (v2, owner 2026-10-22)
- **Title (ledger):** "v2: a buildable dig rig (winch-and-bucket frame over a pit, operated by a colonist) that digs past the 2 m colonist cap; design start: design/RimMandrake/machine_dig_2026-10-21.md".
- **His words** (OWNER `file` event, 2026-10-22T06:06:58Z, kind build, filed target v1, for FOUNDRY): "v2 has the buildable dig rig, for Utinni it's droids and labour mechs".
- **Retarget** (OWNER, 2026-10-23T11:34:27Z, per ruling `DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL`): to v2, with the reason "owner 2026-10-22 (DEEP_DIG note tsn 1792649216327168525): 'v2 has the buildable dig rig, for Utinni it's droids and labour mechs'; the item's own title says v2 but it was filed target=v1".
- **Prose of the ticket:** the spec line is the title above. "What is left: proposed: nothing recorded as owed beyond the title." (The item file was restored 2026-11-12 from the ledger, by `RIMMANDRAKE_RECONCILE_FLOWWORKS_LEDGER_OPEN_WITHOUT_ITEM_FILE`.)
- **Owner of the ticket:** BENCH from 2026-10-23: "Please redirect those FlowWorks actions back to Bench. I want Bench owning all Flowworks from now on to prevent mutual waiting." (OWNER, 2026-10-23).
- **Sweep:** CONDUCTOR, 2026-11-23T00:46:37Z, "FlowWorks ticket sweep 2026-11-22: KEEP, FlowWorks 0.2.0 (next version; moves no 0.1.0 bar). Reading: Divergent addition, retargeted v2 by his note of 2026-10-22; not in 0.1.0 vision". Home `mod:FlowWorks`, group `pits-and-trenches` (2026-11-24).
- **Design start:** `design/RimMandrake/machine_dig_2026-10-21.md`. Related: `DEEP_DIG_BUILD_DROIDS_TAKE_THE_SHOVEL` (for Utinni, droids and labour mechs).
- **Acceptance test:** none, an idea (no test was filed with the ticket).

### FOUNTAIN_SCULPTURES_DESIGN_WATER_MEETS_ART (v2 brainstorm, owner 2026-10-23)
- **Title (ledger):** "v2 brainstorm: artistic fountain sculptures (water spewing, counterpart to fire and glow sculptures) built on overspill".
- **His words** (OWNER `file` event, 2026-10-23T12:46:56Z, whole): "Now that we're building the ability for water to flow over the ground (overspill), We can do some really neat stuff fairly cheaply! We can make fountains! Beautiful artistic sculptures with water spewing out of them, the counterpart to the fire sculptures we had already invented or the glow sculptures. That's pretty spectacular! Please document this brainstorm idea for v2 development. In the meantime, we can do a small simple version in FlowWorks itself: simple fountains that allow their water to fall out and flow over the ground. The water can be captured in a surrounding ditch then pumped back to the fountain as a proof-of-principle of the entire flow cycle as well as a neat artistic piece. Please commission that as art and as a review sheet item to watch work."
- **Retarget** (OWNER, 2026-10-23T13:12:47Z, per ruling `FOUNTAIN_SCULPTURES_DESIGN_WATER_MEETS_ART`): to v2.
- **Prose of the ticket (whole):** "spec: `design/RimMandrake/fountain_sculptures_v2_2026-10-23.md`: what exists (sheet-water overspill, FlameStatues, deepfire-lacquer glow, sprinkler spray mote, net draw, pump return), the vision and roster, mechanics, dependencies, risks and five open questions for the owner. v1 proof: `FOUNTAIN_LOOP_BUILD_PUMPS_ITS_OWN_RAIN`. NEXT: brainstorm documented 2026-10-23; NEXT: (retargeted to v2 2026-10-23) when v2 opens, put the doc's section 6 open questions to the owner as question cards."
- **Sweep:** home `mod:FlowWorks`, group `fountains` (2026-11-24); held for 0.2.0 by the Work Bundle note of 2026-11-26T14:22:40Z.
- **When this version opens:** put the five open questions of section 6 of `design/RimMandrake/fountain_sculptures_v2_2026-10-23.md` to him as question cards.
- **Acceptance test:** none, a brainstorm.

### SIEGE_RAID_BUILD_SHELLS_OVER_THE_PIT (v2, parked, owner 2026-10-31)
- **Title (ledger):** "Siege raids come to launch weapons over deep pits (parked, v2: not built)".
- **His words** (OWNER `file` event, 2026-10-31T18:19:13Z, kind build, target v2, filed through the Conductor per ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`): "Eventually siege raids will come to launch weapons over the pits to deal with it."
- **Prose of the ticket:** none (the ticket had no prose file).
- **Sweep:** home `mod:FlowWorks`, group `pits-and-trenches` (2026-11-24). It stages a raid, so its test waits for the raid pause (`raid_pause.py show`).
- **Acceptance test:** none, parked, not built.

## RIMMANDRAKE_DESIGN_FLUID_THIN_SHEETS_TAR_SHOWED_MISTY_GREY (FlowWorks 0.2.0, his walk 2026-11-25: "NEXT VERSION")
- **What:** the look and the flow of each fluid as a thin sheet on the ground. At station 75 poured tar spread as misty grey squares (picture `D:\ClaudeWork\rimmandrake\showings\FLOWWORKS_WALK3_20261125\8.png`). Folds in RIMMANDRAKE_ANIMATE_POUR_SPILL_SHEET_ARRIVES_ALL_AT_ONCE ("I wanted to watch the water bulge and move", 2026-11-12) and the thin-film wetness ruling of 2026-11-14.
- **Design draft (2026-11-27, Designer pass of work bundle WB-mod-FlowWorks-20261127-063415):** `design/specs/2026-11-27-fluid-thin-sheets/design.md`: the measured cause of the grey tar, one look source for pit and ground, pours that arrive over several pulses, per-liquid spread speed, proposed bars with their cheapest tests, and his open questions.
- **Acceptance test:** none, a design for his look (as filed); the draft proposes the 0.2.0 bars and tests.

## RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND (FlowWorks 0.2.0, his walk 2026-11-25)
- **What:** burning tar makes choking smoke that blows with the wind; gas that flows in the air with and without wind and sealed in rooms, and its effects. His words: "That's a big area likely for the next version of FlowWorks".
- **Design draft (2026-11-27, same pass):** `design/specs/2026-11-27-tar-smoke-gas-on-wind/design.md`: a FlowWorks-owned gas field beside vanilla's gas grid, one shared wind direction, one "smoke in the lungs" condition, proposed bars with their cheapest tests, and four questions for him with recommendations.
- **Acceptance test:** none, a design for his look (as filed).

## RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY (FlowWorks next version, by the Pyrelands 0.2.0 sort of 2026-11-26)
- **What:** heavy rain (black rain included) fills an open-sky tank and a dug moat or channel. His words 2026-11-13: black rain is "a rare chance to fill your moat against the fire and fill your water tanks". Today tanks fill only over the liquid net.
- **Why here:** the Pyrelands 0.2.0 sort (`design/concepts/Pyrelands/version/next_version/README.md`, entry "Black rain fills the moat and the water tanks") ruled it a water mechanic that works by its conditions, so it is FlowWorks' design work when FlowWorks opens its next version.
- **Acceptance test:** none yet, a Designer pass owes it (how much a heavy rain fills, a Mod Setting, a live look).

## Eight ledger tickets aimed at 0.2.0, listed here by the work bundle of 2026-11-28 (WB-mod-FlowWorks-20261128-020147)
- **Why listed:** each ticket names FlowWorks 0.2.0 in its own text, by his card or by the ticket sweep of 2026-11-22
  (RIMMANDRAKE_SWEEP_FLOWWORKS_TICKETS_MERGE_TO_MODERN_BUILD_THE_VALUABLE); the 0.1.0 work bundle refused each one for
  that reason and left it open on the ledger. Each ticket's text, acceptance test and merged older tickets are on the
  ledger (`rimflow show <ID>`). None moves a 0.1.0 bar.
- `RIMMANDRAKE_ADD_LIQUID_TIDE_MARK_SURFACE_REACTION_AND_BODY_UNDER_SURFACE`: parts B, C and D of the colonist-in-liquid
  look (tide mark, surface reaction, body under the surface); his card 2026-11-23, "A now, rest next".
- `RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO`: the fountain that pumps its own rain, and its art pick.
- `RIMMANDRAKE_BUILD_FLOWWORKS_THIN_FILM_WETTING_FOR_ZERO_TWO`: wetting as the thin film (the wetting entry above).
- `RIMMANDRAKE_DESIGN_FLOWWORKS_WATER_WAVES_FOR_THE_NEXT_VERSION`: waves and ripples by depth; his card 2026-11-20,
  "Colour and clarity now", waves wait for 0.2.0.
- `RIMMANDRAKE_DESIGN_PIT_FLOOR_SOILS_FOR_GROWING_RIVER_MUD_IS_RICHEST`: soil types on pit floors, so a pit can be grown in.
- `RIMMANDRAKE_PIN_FLOWWORKS_FOUR_UNWATCHED_LAWS_FOR_ZERO_TWO`: tests that pin toss range and relight, the fetch-fire
  window and key, drill power when off, and coating on colonists.
- `RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO`: the gravel pile, the geyser plume bubble, the Modern
  reel tail colour, and style icons in every look menu.
- `RIMMANDRAKE_SHOW_TANK_FILL_LEVEL_AND_LIQUID_COLOUR_ON_ITS_SIDE`: every tank shows its fill and its liquid's colour on
  its side ("a must by his words").

## Two more ledger tickets aimed at 0.2.0, listed by the restart of the same work bundle (2026-11-28)
- **Why listed:** the ticket sweep of 2026-11-22 classed each one as FlowWorks 0.2.0 (next version; moves no 0.1.0 bar),
  and the 0.1.0 work bundle WB-mod-FlowWorks-20261128-020147 refused each one for that reason and left it open on the
  ledger (`rimflow show <ID>`).
- `GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY`: a turned gravship turns 14 non-square buildings that say
  rotatable=false (8 are FlowWorks' 3x2 Desal Plant, Detox Works, Pumping Station and Tar Refinery, kludged and repaired),
  so they land in a facing the def never drew. Needs per-facing art and ports. Done when `gravship_rotation_audit.py
  --check` passes with none of them in `gravship_rotation_owed.json`.
- `RIMMANDRAKE_DESIGN_NATURAL_WATER_AS_PITS_NOT_FLAT_PONDS`: his decision of 2026-11-12, a full conversion of still
  natural water to filled pit basins with a bottom altitude map (fishing, aquatic growing and swimming kept); rivers are
  the one open point. His by-card answers on edge lakes, wet-biome lakes and drought are on the ticket. A redesign with
  him, not a 0.1.0 bar.

## A body fully under tar or another opaque liquid shows a sign (FlowWorks next version, the Conductor's call 2026-11-27)

- 0.1.0 gives a living pawn that is fully hidden under an opaque liquid a sign: a ring of froth and two bubbles over
  its spot (`RIMMANDRAKE_SIGN_WILD_ANIMAL_UNDER_TAR_HAS_NO_LABEL_TO_SHOW`, 3634353c9d). A dead body gets no sign, so
  that froth always means "something alive is under here".
- The gap: a corpse that is fully under tar shows nothing, so the player cannot find the body.
- For the next version: a sign for a hidden corpse that reads different from the living sign (a still shape or a stain,
  no froth and no bubbles). It moves no 0.1.0 bar.

## World river colours by tile and the source ramp (FlowWorks next version, refused from 0.1.0 by the same work bundle, 2026-11-28)
- `RIVER_COLORS_WIDEN_RED_BLUE_GREEN_DEATH` (merged into `RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS`):
  any colour on any world-map river tile (a per-tile override over today's biome rule in
  `src/RimMandrake/FlowWorks/Source/RiverColors/RM_RiverColors.cs`), and the source ramp of his card of 2026-10-24: red in
  the mountains, then bluish, then a quick fade to thick green, then the river dies; a ramp on/off switch in the "River
  colours" settings section.
- **Who, when:** his card of 2026-10-24: *"FlowWorks is supposed to allow world rivers to be in any color as well. We have
  need for that in some places."*
- **Why not 0.1.0:** no locked 0.1.0 bar names a river colour (`../locked_bars.json`); 0.1.0 colours a river by its tile's
  biome. A new capability extends the vision (Divergent). It moves no 0.1.0 bar.
- **Acceptance test (as filed):** an offline render of the ramp along a real Ash'karr river (the links CSV) at three zooms,
  then his look in game.

## Raiders at a deep pit: the short-ladder try and the chop that never starts (FlowWorks 0.2.0, refused from 0.1.0 by the same work bundle, 2026-11-28)
- Both come from `RIMMANDRAKE_FIX_FLOWWORKS_RAIDER_LADDERS_FOUR_FAULTS_ONE_PATH`. Its other two faults are fixed in 0.1.0
  (`LADDER_PARITY_FIX_RAIDERS_SKIP_LEANING` 8d559e4074, `FLOWWORKS_CLIMBERS_REWIRE_NAMES_THAT_LEFT` b64b4353ef).
- **Why not 0.1.0:** both serve `raiders_fetch_their_fallen` and `inv_raider_fetch_fallen`, which left 0.1.0 by his word of
  2026-11-23 (the raid proof entry above), and both live checks stage a raid, which the raid pause holds. They move no
  0.1.0 bar. The 0.1.0 decider `T_FETCH_FALLEN_OFFLINE` (`src/RimMandrake/FlowWorks/selftest_stage3_owed.py`) reads the
  call that the short try changes, so a 0.1.0 landing would also send that decider back for a red run.
- `RIMMANDRAKE_BUILD_RAIDERS_TRY_SHORT_LADDER_AT_FOUR_METRE_PIT` (his card 2026-11-21: *"Try, and fall short"*): at a 4 m
  (8 level) prison pit that holds a fallen comrade, free raiders set a portable ladder (3 m reach) on the pit's edge
  square; it lies flat (the existing short graphic and inspect line), frees nobody (`RM_LadderRules.LadderLetsOut`), and
  once it stands the slot reads blocked, so they fight and can be driven off. A 3 m pit keeps the working rescue.
  - **Built and green offline, not landed:** `short_ladder_try_for_0.2.0.patch` beside this file (`git apply` it). It adds
    the pure `RM_RaiderTrenchMath.FetchFallsShort`, a `fallShort` switch on `RM_RaiderTrench.LadderJob` (slots at any
    depth), `RM_RaiderFetchFallen.LadderFor` (used by `TryFetch` and `ProofFetchPlan`, which prints `short=`), and the C#
    case `RaiderFetch_short_ladder_attempt_at_8_levels_no_exit`. Seen 2026-11-28: red 12/13 on the parent (only that case,
    on its call-site check), green 25/25 with `--only "RaiderFetch_*,RaiderTrench_*,LadderParity_*"`; the mod DLL built
    with 0 warnings. When it lands, the `T_FETCH_FALLEN_OFFLINE` pattern for the ladder call in
    `selftest_stage3_owed.py` must follow it to `LadderFor`.
  - **Live acceptance (UNRUN, raid pause):** `concept_scenes.py` `_pit_trap(depth=8)` with the FETCH rows: a ladder job
    starts at the 4 m pit, a ladder stands at the lip, no held raider leaves the pit; `sc_fetch_fallen` (3 m) still passes.
- `RAIDER_CHOP_FIX_AXE_NEVER_LANDS` (his ladder card 2026-10-23: *"They don't carry wood, they look for something to chop
  down, get the wood, then build it. Destructive."*): the ticket's reading, "ladderless raiders hold RM_RaiderChopForLadder
  jobs for ~8000 ticks", was the instrument's misread. In r55 (`D:\ClaudeWork\rimmandrake\scratch\br1g_caps\r55.json`)
  chopSeen matched the job name anywhere in `ProofJobTrace`, which includes the dry-run `next=` decision. Raider
  Human37258 stood on its spawn square (155,125) from t+250 to t+6500 while chopSeen listed it at every 1000, and the
  nearest oak stood 9 squares west; all six raiders stood still until t+3000 or later. So the chop was decided and never
  started (or its walk never began); a slow cut (1400 work at PlantWorkSpeed 0.1 is 14000 ticks) is not shown by r55.
  - **Instrument repaired (landed with this entry):** `raid_trench_proof.py` `chop_state` counts a chop only on `job=`, a
    `next=` chop goes to `chopDecided`, and the row says "decided, never started". `selftest_raid_trench.py` read red on the
    old code and green on the repair.
  - **Owed in 0.2.0:** the first live run on the repaired instrument tells "decided, never started" from "chopping, never
    felled", then the fix. Acceptance (as filed): `raid_trench_proof.py --direct --depth 4 --trees 6`:
    `LADDER_PARITY_RAIDER_FELLS_TREE` PASS (a stump appears).

## Work bundle of his walk 5 (FlowWorks next version, his word 2026-11-29)

- **Decided:** his verdict at his walk of FlowWorks 0.1.0 of 2026-11-29, 3:15 PM PST: *"Pass with polish list. The
  polish should be a new work bundle in the next version."* (OWNER:1795994138661096993). The entries below are one work
  bundle. They come from that walk only. None moves a 0.1.0 bar: 0.1.0 has passed (tag `mod/FlowWorks/v0.1.0`).
- **This page opens nothing.** The next version opens only on his answer to the Designer's scope page
  (`scope_proposal_<version>.md` in this folder). The Designer sizes these entries there, beside the other entries of
  this README.
- **Source:** `../walk_brief/walk_5_result.md` (his words, each finding once). His pictures:
  `D:\ClaudeWork\rimmandrake\walks\flowworks_arrival_5\`; JPEG copies in
  `design/RimMandrake/validation_holding/flowworks_walk_20261129/`. Station numbers are those of the walk save
  FLOWWORKS_WALK_VISIT14_20261129.
- **Not in this bundle:** the power cord that enters a pump through a pipe face (`pasted_image_10.png`). That fault is
  Gimme Some Slack's work, under the mixed-mod rule he approved (`RIMMANDRAKE_ENACT_MIXED_MOD_RULE_ACTOR_OWNS_ITEM_DECLARES`).
- **Thick smoke** is also not a new entry. It is the entry `RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND` above. His
  question at station 84 joins it: *"I assume thick smoke is deferred to next version perhaps?"*

### Black pit frame lines: thinner, one width, nothing beside them
- **He said:** station 1: *"there are enigmatic white thin regions beside the black boundary lines that do not make
  sense and do not add to the understanding of height. Also, two black boundaries drawn beside each other in differing
  regions of height appear to sometimes "add together" in width rather than overlapping, producing confusing messages.
  Black frames should not vary in width."* Stations 37 and 14: *"I do note that we need to decrease the thickness of
  these black frame lines no matter what: they're too severe."*
- **Pictures:** `pasted_image_1.png`, `pasted_image_2.png`, `pasted_image_3.png`, `screenshot10.png`.
- **The player sees:** each pit edge drawn as one thin black line of the same width everywhere, with no white line beside
  it, and where two edges meet the line is no wider than one edge.
- **Check:** look only; a capture of station 1 judged against his words by an agent that did not draw it.

### A pit within a pit shows its wall height the same way
- **He said:** station 1: *"I would expect a 2m drop from "outside pit" to "2m pit" on the overall northern wall to
  appear visually similar to a 2m drop further within the pit itself. This is a general principle: a "pit within a pit"
  should have similar visual characteristics in terms of wall height depiction (ignoring the "darker ground shade" we are
  using for absolute pit depth of course)."* and *"On the left we see an "original height" ground surrounded by a 4m pit,
  while on the right we see a 4m further depression. The depiction of "cliff height" in both of them is totally
  unrelated, incorrectly."*
- **Pictures:** `pasted_image_4.png`, `pasted_image_5.png`, `screenshot9.png`.
- **The player sees:** the same drop draws the same wall, whether the drop starts at the surface or at a pit floor; a
  raised block in a pit and a hole cut into that pit's floor show walls of the same height for the same drop.
- **Check:** look; a capture of station 1 with a drop from the surface and an equal drop from a pit floor side by side.

### The north-south sluice holds its water up to the gate
- **He said:** station 27: *"The N/S sluice gate incorrectly does not show water behind one side of the sluice gate
  (bare dirt is present north of the sluice gate despite water presence). This one could easily have been checked by you
  with a single screenshot and this very test..."*
- **Picture:** `screenshot11.png`.
- **The player sees:** at a shut north-south sluice, the water on the wet side reaches the gate, with no strip of bare
  dirt between the water and the gate.
- **Check:** one capture of station 27 (his words: a single screenshot), plus a state read that the cell beside the
  gate on the wet side holds water.

### Fire under a bridge draws under the bridge
- **He said:** station 84: *"Fire under the bridge should not be shown on top of the bridge: that would indicate the
  bridge itself is on fire."*
- **Picture:** none.
- **The player sees:** a fire on the ground or on a liquid under a bridge draws below the bridge deck; only a fire of the
  bridge itself draws on the deck.
- **Check:** look; a capture of station 84 while the tar burns under the steel bridge.

### The east-west drawbridge: pegs only on the shores, and a look choice
- **He said:** station 31: *"E/W drawbridge looks great, but it cannot change look yet."* · *"The drawbridge graphic
  itself has a pair of planks to the left that are disconnected from the rest of the wooden planks connecting it to the
  ground. I don't really understand anything on the ground to the west of the drawbridge itself: the thin wooden planks
  are just flooring (so just let the player make flooring) and the larger planks don't seem to have any meaning at all,
  nor are they connected."* · *"On the distant shore, the ground is shown as bare grey with photo-realistic pegs. Just
  the pegs should be shown, allowing the player to make whatever flooring they desire there."*
- **Pictures:** `pasted_image_6.png`, `screenshot12.png`.
- **The player sees:** on both shores the drawbridge draws only its pegs (and the winch), over whatever floor the player
  laid; the two loose planks are gone; Choose style changes the drawbridge's look as it does for other bridges. The look
  and the lowering animation he praised stay.
- **Check:** look; an art judge against his words and his pictures; Choose style on a drawbridge offers the looks.

### Steel and heavy bridges in the four looks: an art pass with review sheets
- **He said:** station 52: *"Steel bridge railings on looks stupid: they are like wooden railroad ties on a steel
  bridge, they should be a steel fence, save for heavy bridge. The chains in the air for the steel bridge are
  ridiculously large (each link is huge), should just be steel cabling. Industrial cabling also is ridiculously large.
  Modern look seems reasonable. Futuristic should have even thinner lines and seem sleek, elegant, almost
  spider-web-like. We need another art pass with sheets for steel and heavy in the 4 styles to review these issues,
  rather than just typed comments here."*
- **Picture:** `pasted_image_9.png`.
- **The player sees:** a steel bridge with railings has a steel fence for its railings (the heavy bridge keeps its own);
  its hanging lines are thin steel cables, not big chain links, in Scrapper and in Industrial; the Futuristic look is
  sleek, with very thin lines like a web; the Modern look stays as it is.
- **Check:** taste; review sheets of the steel and the heavy bridge in the four looks for him, each picture first passed
  by an art judge that did not make it (`design/RimMandrake/art_judge_brief.md`).

### The timber bridge has no look choice
- **He said:** *"You don't need styles for wooden bridges: you don't have them for ropes, don't need them for wooden
  either."*
- **Picture:** none.
- **The player sees:** the timber bridge, like the rope bridge, offers no Choose style; it always draws the one timber
  look he praised at stations 50 and 51.
- **Check:** offline; the timber bridge's def offers no look choice, like the rope bridge's.

### Grated bridges stay; their description leads with what the grate does
- **He said:** stations 56, 57, 72 and 73: *"I don't know the difference between the grated suspension bridge and the
  suspension bridge. Why do we have both?"*, then *"I see. The grating makes sense now as an option, thanks. Its
  description should emphasize this function: it allows liquids to drain through and fire to rise up as a sort of trap,
  unlike a normal bridge."*
- **Picture:** none.
- **The player sees:** the description of each grated bridge starts by saying that liquid drains through the grate and
  fire rises through it, so it works as a trap, unlike a plate bridge.
- **Check:** offline; the first sentence of each grated bridge's description names the drain and the fire.

### Concealed pits, his new design
- **He said:** station 44: *"Concealed pits should literally look like their surrounding ground cover (i.e. concealed)
  with only minor "tells" to show how it's different (such as tarp-like ragged edges all around the edge of the region).
  You shouldn't see all of this infrastructure at all. Walking under them should just show them as transparent as
  before. I think we're using the wrong metaphor for these. It should be more similar to building a bridge: you indicate
  a region to "cover" and it is made if it is supported on all sides (unlike a bridge). I now move that concealed pits
  should move to the next version, this is too complex to hold up this pass."* Also: *"You're not even supposed to be
  able to build these without ground support on at least two of their faces, so it is an impossible construction"*.
- **Pictures:** `pasted_image_7.png`, `pasted_image_8.png`.
- **The player sees:** a concealed pit looks like the ground around it, with only small tells such as ragged tarp-like
  edges; the player marks a region to cover, as for a bridge, and the cover is built only when the region is supported
  on all sides; a colonist under it shows through the cover.
- **Check:** a Designer pass first (it replaces today's lid design); then look and a live scene of the build refusal.

### The toss-a-flame animation
- **He said:** station 84: *"We need to add an animation of "tossing a flame" as a small burning object trailing
  cinders/smoke rather than just having fire simply appear at the indicated spot. (next version)."*
- **Picture:** none.
- **The player sees:** when a colonist tosses a flame, a small burning object flies from the colonist to the spot,
  trailing cinders and smoke, and the fire starts where it lands.
- **Check:** look; a capture sequence of one toss at station 84.

## His art picks of 2026-11-29 that need new code or a new def (FlowWorks next version)

- **Decided:** his picks from the pick images of 2026-11-29 (`art_pick_images_2026-11-29.md` in this folder), typed about
  11:00 PM PST 2026-11-29 (OWNER note on `RIMMANDRAKE_ENACT_FLOWWORKS_ART_PICKS_HIS_ELSE_THE_JUDGES`). Each pick below
  has no def path that draws it today, or it changes how a thing draws. FlowWorks 0.1.0 passed, so these wait for the
  scope page. They move no 0.1.0 bar.
- **Installed now, not here:** heavy bridge Scrapper A and Industrial A, the gate menu icon B and gravel A
  (`art_picks_2026-11-29.md` in this folder, `selftest_flowworks_art_picks_1129.py`).
- **Not here:** the steel bridge railings, the sign over a body, the Modern hose reel and the Modern look of the steel
  drawbridge. `RIMMANDRAKE_REDRAW_FLOWWORKS_ART_BY_HIS_NOTES_ON_PICKS` redrew those. On 2026-11-30 he picked the sign
  A, the Modern reel C, the Modern drawbridge posts B and the Futuristic tank A3; all are installed
  (`art_redraws_2026-11-30.md`). The south railing was redrawn again with its foot on the deck edge.
- Each picture path is under `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/`.

### The timber drawbridge draws clean shores (his pick A)
- **He said:** *"Drawbridge clean shores."*
- **Picture:** `g2_options/drawbridge_Timber_A_clean_shores.png` (the scene: leaf lowered above, leaf raised below).
- **The player sees:** the timber drawbridge draws its frame, winch, leaf, lines and two pegs on the player's own
  ground. No threshold pad, no gate leaves and no grey footing are drawn.
- **What a builder must do:** stop the print of the pad (`RM_DrawbridgeArt.cs`, `art.Pad`) and of the footing
  (`DrawbridgeArtPaths.Footing`), and stop the draw of the gate leaves (`Building_DrawbridgeGate.DrawAt`). The gate
  still closes the passage while the leaf is up; only its picture goes. This is the picture of the entry "The east-west
  drawbridge: pegs only on the shores, and a look choice" above.
- **Check:** offline, the print of a timber drawbridge holds no pad, footing or gate-leaf material, and the gate still
  blocks the path while the leaf is up; then look.

### The steel drawbridge draws its look: Scrapper, Industrial and Futuristic (his pick A)
- **He said:** *"Drawbridge: All option A's shown for each 4 styles approved and preferred, though Modern option A
  should be closely examined where its gate sits wrt the bridge itself... something isn't right there. I think it's
  missing a vertical support pole?"*
- **Pictures:** `g2_options/drawbridge_Scrapper_clean.png`, `g2_options/drawbridge_Industrial_clean.png`,
  `g2_options/drawbridge_Futuristic_clean.png`. The look pictures are installed since 2026-10-22. The sheet says that
  the game never draws them, because the material's picture outranks the look.
- **The player sees:** a steel drawbridge in the Scrapper, Industrial or Futuristic look draws that look's leaf, winch,
  frame and pegs, with clean shores. The Scrapper look hauls with rope; the other looks haul with steel cable.
- **What a builder must do:** let the look's picture win over the material's picture on `RM_DrawbridgeWinch_Steel` and
  its leaf, and draw clean shores as in the entry above. The same for the Modern look: he picked its posts on
  2026-11-30, *"Steel drawbridge, modern: option B."*, and that picture is installed through the art ledger at
  `Textures/Things/Building/FlowWorks/Drawbridge/RM_DrawbridgeGate_Open_Modern_east.png` (the side-view post with a
  pulley cap). The game shows it only once the look's picture wins.
- **Check:** offline, the art resolver returns each look's own installed picture for a steel drawbridge in that look;
  then look, in each look.

### The concealed pit lid's edge tell: small stakes and a cord (his pick D)
- **He said:** *"Concealed pit lid: option D."*
- **Pictures:** `g34_raw/tell_D_stake_cord.png` (the edge strip) and `g3_options/pitlid_D_stake_cord.png` (the scene
  over soil, sand and grass).
- **The player sees:** a covered pit looks like the ground around it. Along its edge are small dark stakes and a thin
  cord over a tucked tarp edge.
- **What a builder must do:** this is the tell of the entry "Concealed pits, his new design" above. Today's lid is a
  plank-lattice building picture (`RM_PitCover_PlankLattice`). The new lid draws the ground's own terrain on its face and
  lays the strip along every border cell edge. That needs the Designer pass of that entry first.
- **Check:** look at a covered 3 x 4 region on soil, sand and grass at play zoom.

### The swale floor: mulch over dark moist loam (his pick A)
- **He said:** *"Swale: Option A."*
- **Pictures:** `g9_11_options/swale_A_mulch_loam_texture.png` (1024 px; one cell is 1/16 of it) and
  `g9_11_options/swale_A_mulch_loam.png` (six swale cells across vanilla Soil).
- **The player sees:** the swale is a floor of damp mulch over dark loam.
- **What a builder must do:** use this texture as the `texturePath` of the swale's TerrainDef when
  `RIMMANDRAKE_REBUILD_SWALE_AS_SOAKING_FLOOR_NOT_FURNITURE` (above) rebuilds the swale as a floor. Today the swale is
  a Building that draws one 1 x 1 picture. This texture tiles over 16 x 16 cells, so in that 1 x 1 picture it would
  shrink 256 cells of mulch into one cell.
- **Check:** the acceptance test of that entry; then look at a line of swale cells at play zoom.

### The tossed flame: a bundle of oil-soaked rags with a ribbon of dark smoke (his picks A and B)
- **He said:** *"Tossed flame: option A with option B smoke."*
- **Pictures:** `g34_raw/flame_A_rag_bundle.png` (the object), `g34_raw/trail_B_smoke_ribbon.png` (the trail),
  `g4_options/toss_A_rag_bundle.png` (the two together in flight).
- **The player sees:** when a colonist tosses a flame (`RM_TossFlame`), a burning bundle of rags flies to the spot with
  a ribbon of dark smoke and embers behind it, and the fire starts where it lands.
- **What a builder must do:** today the toss draws nothing in flight. Build the flying object and its trail, as in the
  entry "The toss-a-flame animation" above.
- **Check:** look; a capture sequence of one toss.

### One look icon per look in every four-looks menu: the emblems (his pick A)
- **He said:** *"Four placeholder art (icons): Option A please."*
- **Pictures:** `g5_options/icon_A_Scrapper.png`, `g5_options/icon_A_Industrial.png`, `g5_options/icon_A_Modern.png`,
  `g5_options/icon_A_Futuristic.png` (128 px each: scrap plate, hazard gear, blue pipe elbow, white hexagon).
- **The player sees:** every menu that offers the four looks shows the same emblem for each look.
- **What a builder must do:** today each look option shows its thing's own picture (`StyleDef.UIIcon`, for example in
  `PipeLook.cs`, `RM_Weir.cs` and `RM_SuspensionPatches.cs`). Add one shared piece that names the emblem of each look,
  and make each four-looks menu use it. The build-menu picture of each styled thing stays. Gimme Some Slack's menus use
  the same looks: under the rule for a need that crosses two mods, the mod whose code holds the shared piece is the home.
- **Check:** offline, each four-looks menu's options read their icon from the shared piece; then look at one menu.

### The south railing of the steel bridge draws over a pawn on the bridge
- **He said:** *"Steel bridge: fence should not "lean away" from the bridge in both directions, but "lean away" to the
  north and "lean over" to the south, like other game perspectives, and should be over walking pawns on the bridge
  (from the south only of course)."*
- **He said, on the redraw pictures** (2026-11-30, about 5:22 AM PST): *"Steel bridge: The chosen art is excellent. The
  railing is still not right. The southern railing on E/W bridges is now correctly shown to be over a crossing pawn,
  but the base of the railing should rest ON the bridge. Currently, it starts OFF the bridge and then extends upwards
  until it meets the bridge. It should start soundly on the southern edge of the bridge and then continue upwards/over
  the bridge to overlap it. So should the draw location of the Pawn. I cannot tell if this is an artifact of the art
  pre-render of whether this is impactful in the game itself. The futuristic bridge railings still do not show the
  correct depth relationship with the pawn. And the modern bridge is not shown and may need the same fix."*
- **The player sees:** the north railing leans away from the viewer. The south railing leans toward the viewer and
  draws over a pawn that walks on the bridge. The north railing never draws over a pawn. The foot of the south railing
  stands on the south edge of the deck, and the railing rises from there over the deck. A pawn on the bridge stands on
  the deck, behind the south railing.
- **What a builder must do:** draw the south edge of `Building_SuspensionRailing` at an altitude above a pawn on the
  deck, and the north edge below it. Place the south railing so that its foot is on the south deck edge, never below
  it. Do this for all four looks: Scrapper, Industrial, Modern and Futuristic. The south layers to draw (256 px a cell,
  the band's foot on the deck's south edge row, unturned) are
  `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/redraw_1130/steel_<Look>[_<pick>]_rail_south_on_deck.png`
  (`art_redraws_2026-11-30.md` beside this file). They are not installed: today's `Print` turns one edge texture.
- **The pawn hangs below the deck in the game too (measured 2026-11-30, ArchSmall, FlowWorks small list):** a colonist
  on an east-west steel bridge draws its lowest row 9 to 12 px of 60 (0.15 to 0.20 of a cell) below the deck picture's
  south edge, in all four looks. The deck picture ends 0.13 of a cell short of the cell's south edge; the pawn's body
  ends 0.05 of a cell past it. Script: `src/RimMandrake/FlowWorks/northstar/live_steel_railing_pawn_depth.py`.
- **What moves the pawn onto the deck:** a draw offset of the pawn, not the deck. While a pawn stands on a deck square
  of an east-west run, draw it 0.2 of a cell north (its `DrawPos` z), blended over the step on and off the deck so that
  it never jumps. Its foot then lies on the deck's south edge row, and the south railing covers its lower body. A wider
  deck picture cannot do it alone: a deck that filled its whole cell still leaves the foot 0.05 of a cell below it, and
  a deck drawn past its cell shows a walkable floor where none is. A north-south run needs no offset.
- **Check:** offline, the south edge's altitude is above the pawn's and the north edge's is below, and the lowest
  drawn row of the south railing is on the deck's south edge row; live, `live_steel_railing_pawn_depth.py` reads 0 to
  2 rows of the pawn below the deck's south edge in each look (today 9 to 12); then look at a pawn on an east-west
  bridge of each look.

### Neighbouring gravel piles join into one larger pile
- **He said:** *"Gravel type A is better, and we should make neighboring piles join together into a larger pile
  visually."*
- **Picture:** the installed `Textures/Things/Item/Resource/FlowWorks/RM_Gravel.png` (his pick A).
- **The player sees:** gravel stacks on cells side by side read as one larger heap, not a row of separate heaps.
- **What a builder must do:** a linked or neighbour-aware graphic for `RM_Gravel`, with pictures for the joined edges.
- **Check:** look at a 3 x 3 block of gravel stacks and at one lone stack.

### The sign over a body under tar serves a dead animal too
- **He said:** *"Sign over a body option A, though it should likely be more generic so we can use it for animals too."*
- **The player sees:** any corpse fully under tar or another opaque liquid, of a person or of an animal, shows the same
  sign.
- **He picked** (2026-11-30, about 5:25 AM PST): *"Tar body, pick A (short rounded)."*
- **Picture:** installed through the art ledger at
  `src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/UnderLiquid/RM_HiddenBodySign.png` (a new path; no code
  reads it yet).
- **What a builder must do:** the entry "A body fully under tar or another opaque liquid shows a sign" above draws its
  sign for every corpse, not only a humanlike one, with that picture.
- **Check:** offline, a dead animal and a dead colonist under tar each get the sign.

### The tank fill gauge, one kind per tank look
- **He said (about 11:20 PM PST 2026-11-29):** *"The tank fill gauge: Option b sight glass on scrapper and industrial,
  option a inset window on modern and futuristic. Futuristic needs to be redone so it does not have a meaningless
  horizontal bar that never moves (deceptive), then the inset window can be in the middle like Modern."*
- **Pictures:** the options of `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/flowworks_tank_fill_gauge.references.json`:
  the sight-glass tube (`_B`) for the Scrapper and Industrial tanks, the inset window (`_A`) for the Modern and
  Futuristic tanks. The Futuristic tank body is redrawn first, without its bar, by
  `RIMMANDRAKE_REDRAW_FUTURISTIC_TANK_NO_FAKE_BAR_WINDOW_MIDDLE`; its window then sits in the middle, as on the Modern tank.
  He picked that body on 2026-11-30: *"Futuristic tank: Option A3."* It is installed through the art ledger at
  `Textures/RimMandrake/FlowWorks/Tank/Futuristic/RM_LiquidTank.png` (plain shell, two status lights on a small plate,
  no bar). Until the gauge is drawn, the Futuristic tank shows no level at all.
- **The player sees:** each liquid tank shows how full it is, in the colour of its liquid, on the tank's side.
- **What a builder must do:** draw the gauge's level and colour from the tank's contents; today no tank shows a gauge.
- **Check:** offline, the gauge's drawn level follows the tank's fill for two liquids; then look.

### The fountain has three alternative designs
- **He said (about 11:25 PM PST 2026-11-29):** *"Accept all three options as alternatives for fountains, but make their
  basins at the same location in the graphic so they're aligned nicely."*
- **Pictures:** the tiered bowl, the spout pillar with two arcs and the cairn spring, aligned on one basin by
  `RIMMANDRAKE_ALIGN_THREE_FOUNTAIN_DESIGNS_BASINS_IN_ONE_PLACE` (its result page is
  `art_fountain_three_aligned_2026-11-29.md` beside this file).
- **He said, on the aligned pictures (2026-11-30, about 5:30 AM PST):** *"Fountain: Approved, these are all excellent
  and should be kept as valid variants for the fountain. We should do some design work to think about how we could
  animate the fountain beautifully in the game. It's something of a showpiece."* All three designs A, B and C are
  approved and kept as variants. The animation is a design that he does with the Conductor, not in this entry.
- **The player sees:** a fountain can be any of the three designs, and a change of design leaves its basin in place.
- **What a builder must do:** no fountain building exists yet; the building offers the three designs as alternatives.
  Nothing is installed until that building exists.
- **Check:** look at the three designs on one cell, one after another.

### The fountain's liquid: painted, frozen, burning, and a gauge of supply and wind
- **He said, on the painterly liquid by Codex (about 8:22 PM PST 2026-11-30):** *"So the fountain is absolutely
  amazing..."*
- **He said, on the first previews of other liquids (about 8:33 PM PST 2026-11-30):** *"For the fountain, the frozen
  one looks silly... A frozen fountain looks more like this please. [...] Chemfuel should be less viscous than water and
  lighter too. Tar looks great, including when it's burning. Though we need to improve how the fire actually looks. Even
  moreso for the chemfuel. Though I DO love how the flickering adds together at the top of the fountain currently. In
  all of them, the little trickle of water pouring out the bottom looks dorky, it should be a V shape of tapering water
  coming out and down. I wonder how they will also look at different water supply levels. It would be hilarious to have
  a massive fountain shooting up from a huge pump... and we likely want to set a "maximum head" you can choose so your
  fountain doesn't go ballistic in powerful colony networks. [...] The wind should be able to flow VERY hard: we are
  going to make wind a real presence in the fire/air mod, much stronger and more powerful than we normally encounter in
  Rimworld, and the fountain is a showpiece to help people read that without looking at a MPH meter somewhere."* His
  whole words are the owner-said text on `RIMMANDRAKE_REFINE_FOUNTAIN_ICICLES_V_OUTLET_HARD_WIND`; his picture of a
  frozen fountain is `references/frozen_fountain_his_reference_2026-11-30.png` beside this file.
- **He said, on round two (about 8:59 PM PST 2026-11-30):** *"Fountains are a pass/go. Fantastic work!"*
- **Pages:** `fountain_painterly_2026-11-30.md` (round one) and `fountain_round2_2026-11-30.md` (round two) beside
  this file. The tools that draw the previews are in `src/RimMandrake/FlowWorks/art_source/Fountain/`.
- **The player sees:**
  - each liquid in the fountain reads as itself before its colour: water, thin light chemfuel, clumping mucus, oozing tar;
  - a frozen fountain has snow on its upper surfaces, icicles below each lip and a glazed pool, and no arc of ice in the air;
  - burning chemfuel and burning tar burn as tongues of flame, and the flicker of the flames adds together at the top;
  - the front notch of the basin pours a V that tapers as it comes out and down;
  - the jet rises with the supply, so a huge pump makes a massive fountain; a "maximum head" that the player sets on
    each fountain keeps the jet at the chosen height in a powerful network;
  - the wind bends the jets and carries the spray, up to a storm that carries spray several cells: the player reads the
    strength of the wind from the fountain.
- **What a builder must do:** no fountain building exists yet. The look above is a preview tool, not game art: the
  building draws this liquid in the game (the cost of each part is in the round-two page). Maximum head is a setting on
  each fountain. The numbers of the wind levels are Codex's placeholders; the design of the fire and air mod (Ignition)
  sets the real ones, and FlowWorks reads the wind from it.
- **Known and left:** on the spout pillar (design B) the side arcs of a huge pump land outside the basin, with and
  without a maximum head; in the strongest wind the upwind arc crosses the pillar.
- **Check:** in the game, a fountain on each liquid, frozen, lit, at a trickle and on a huge pump with and without a
  maximum head, and in calm and in the strongest wind, each looked at beside a colonist.

### The hose reel in full deployment: the pipe hidden under the base, the hose paid out
- **He said (2026-11-30, about 5:25 AM PST):** *"And we likely should re-examine the art of what the Reel looks like in
  full deployment: typically a Pipe will be installed into the Reel (draws beneath it's central base, so connection is
  invisible), allowing the hose to extend outwards from the reel to the deployed location. We should re-investigate
  the art for the other Reel styles to ensure it matches, and it's worth a re-look in the FlowWorks next human walk to
  ensure they appear correctly in the game. That's either as part of its next cycle or a Polish pass we could complete
  earlier for art and tuning."*
- **His pick of the same morning:** *"For the firehose, option C."* (the Modern reel, installed; see
  `art_redraws_2026-11-30.md`).
- **The player sees:** a reel with a pipe built under it and its hose laid out: the pipe runs in under the reel's base
  and its end does not show; the hose leaves the reel's outlet and runs to where it was laid.
- **Found (composed from the art as it is, 2026-11-30; `art_redraws_2026-11-30.md`, Part 4):** Scrapper, Industrial and
  Futuristic match. Modern does not: the pipe ends at the reel's cell centre, which in the Modern picture is the open
  frame under the drum, so the pipe shows. A redraw (a solid back panel and a plinth) is on his pick image; nothing is
  installed until he picks it.
- **Check:** the walk station below.

## Stations owed to FlowWorks' next walk

- **A deployed reel of each look** (from the entry above): one reel of each look (Scrapper, Industrial, Modern,
  Futuristic) with a pipe built under it and its hose laid out about four cells, each facing west; the owner looks at
  whether the pipe's end hides under the base and the hose leaves from the outlet.
- **A pawn on an east-west steel bridge of each look** (from the entry "The south railing of the steel bridge draws
  over a pawn on the bridge"): the pawn stands on the deck and the south railing covers its lower body.

## The four works get new footprints (FlowWorks next version, his word 2026-11-29)
- **The names of the four grades (his words, about 9:22 PM PST 2026-11-30, at his look at Wrecked Machines):** *"I
  recalled that Repaired isn't what one of the levels is supposed to be called: it's Refurbished. Wrecked, Kludged,
  Refurbished, Pristine."* Each page, def, folder and label that says Repaired means the grade Refurbished. The rename
  of the files and defs is work for the builder of the next version.
- **The tar refinery's Refurbished pictures are passed by him (about 9:36 PM PST 2026-11-30):** *"Tar refinery clamps
  look good now, pass"*. The approved set is the four redrawn facings of
  `art_tar_refinery_clamps_hold_2026-11-30.md` (each clamp presses two things together; landed `0a5d7cde2240`), the
  south view included. Nothing is installed: the builder installs this set with the 2 x 4 footprint.

- **He said (about 11:30 PM PST 2026-11-29):** *"We should do some design work to decide how many cells each of these
  machines are, based on how useful they are. The pump should be VERY powerful compared to a little 1-cell pump. The Tar
  Refinery should almost certainly be around 2x4."*
- **He said (about 11:55 PM PST 2026-11-29), on the recommendations of the design page:** *"I approve your suggested
  new sizes for those machines."*
- **Design page:** `design/specs/2026-11-29-flowworks-works-footprints/one_page.md` (what each works does today, the small
  machines it replaces, and every def, C# file, picture and test that a new footprint touches, in its section 4).
- **Decided:**
  - Pumping station: 3 x 3, square, fixed facing. Repaired moves 16 times what a one-cell pump moves, Kludged 8 times.
    Reach 6.
  - Tar refinery: 2 x 4, rotatable.
  - Desalination plant: 4 x 3, rotatable.
  - Detox works: 3 x 3, square, fixed facing.
  - Wrecked, Kludged and Repaired of one works share one footprint.
- **The Conductor's call, not his words:** the converter rates stay as they are (the page's recommendation; a Kludged
  desalination plant already makes far more water than a colony drinks). He can change it at the scope review.
- **The player sees:** each works reads as an industrial machine of its own size, and the pumping station moves far more
  liquid than a one-cell pump.
- **What a builder must do:** the list in section 4 of the design page. Draw no works again before its footprint is in
  the defs: the four-facing set of the art sheet of 2026-11-29 was drawn on 3 x 2 and is void for a works whose
  footprint changes.
- **Check:** offline, each works' three state defs carry one size; a Kludged works turned 90 degrees over its wreck is
  refused; then the live station tests on the new cells, and a look.
- A new footprint is a Divergent change. It moves no bar of FlowWorks 0.1.0.

### A liquid intake that is built in a deep pool and feeds the pipes
- **He said (2026-11-30, about 6:15 AM PST):** *"We also need to make liquid intakes for deep pools a structure that can
  be built, so pipes can simply "draw from" large deep bodies. It would be designed to be buildable in deep liquid and
  provide a source for the network that pipes can connect to."*
- **The player sees:** a structure that stands in a deep body of liquid. A pipe connects to it, and the pipe network
  draws from the body through it.
- **What exists today:** `RM_LiquidPump` lifts liquid from an excavated cell in its own reach into the tanks on its net
  (`infrastructure/state/items/closed/FOUNTAIN_LOOP_BUILD_PUMPS_ITS_OWN_RAIN.md`, "Return"). No building of FlowWorks is
  built in deep liquid.
- **What a builder must do:** a building that can be placed on a deep liquid cell, with a pipe port; the net draws from
  the body's volume through the same draw that the pump uses, so the ledger stays exact. It goes with the fountain
  design (`fountain_design_2026-11-30.md`), the buried pipe and the pipe that meets a pit.
- **Settled by him, by card on 2026-11-30 about 5:05 PM PST:** the intake needs a pump on its network. It is a source
  that the pumps draw through, and the pumps' lift depth limits how deep it reaches (the entry "Pipes at pits", below).
- **Open, for the design with him:** how deep is
  "deep"; what a natural deep body gives while still natural water is not yet a filled pit
  (`RIMMANDRAKE_DESIGN_NATURAL_WATER_AS_PITS_NOT_FLAT_PONDS`); what the intake does when the level falls below it.
- **Check:** a pool, an intake, a pipe and a tank: the tank fills and the pool's level falls by the same volume.
- **He said again (2026-12-12, about 12:40 AM PST, at his walk of 0.2.0, station 91, marked by him "[Next version]"):**
  *"We need a building that will officially allow a pump or pipe network to "drink" from a pit or natural water source.
  Right now it just... happens. But that makes little sense."* So in 0.2.0 a pipe or pump at a pit still draws with no
  intake building. The next version builds the intake, and a network with no intake draws nothing from a pit or a
  natural body.

## A chemfuel or tar spill from a hose or an outlet on dry ground can be lit (FlowWorks 0.2.0, recommended with the fountain)

- **Proposed by:** `RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN`, 2026-11-30 about 6:50 AM PST, from a code
  read that the item asked for. The owner's words that day: *"the player can already have a pipe/hose pumping out
  chemfuel and lighting it (something for us to check too already present). Same for tar, only slower and smokier."*
- **Found:**
  - A hose or an outlet on dry ground lays filth (`Source/Machinery/RM_LiquidSpill.cs:393`). For chemfuel that filth is
    `RM_Filth_LiquidSpill`; for tar it is `RM_Filth_Tar`. Neither filth has Flammability, and vanilla's default is 0.
  - Only sheets and channels burn (`Source/Sheet/RM_SheetFire.cs`). So the dry-ground spill cannot be lit today.
  - Burning tar makes no smoke anywhere in FlowWorks.
  - Full text: `fountain_offline_proof_2026-11-30.md` beside this file.
- **What:** a chemfuel or tar spill from a hose or an outlet on dry ground can be lit, and it burns while it is fed.
  Chemfuel burns fast. Tar burns slower and smokier. The lit fountain inherits this.
- **Why not now:** the item that found the gap was told to build no C# and no def. The fountain itself is 0.2.0 work.
- **A helper's recommendation:** the next version (0.2.0), together with the fountain. The Conductor decides the
  version at filing.
- **Acceptance test (red today):**
  - Offline: the spill filth of `RM_Liquid_Chemfuel` and of `RM_Liquid_Tar`, read after patches, has Flammability
    above 0. Or the `Ground` outlet path feeds a burnable sheet instead of filth.
  - Live (UNRUN): a hose pumps chemfuel onto dry ground and the spill is lit. It burns for as long as the hose feeds it,
    and it goes out after the feed stops. The same scene with tar burns slower and shows smoke.

## Pipes at pits: the pipe follows the dig floor, the pump is a rate with a lift depth, the intake needs a pump

- **Decided by:** the owner, by card on 2026-11-30 about 5:05 PM PST, on the three questions of the offline study
  `pipes_at_pits_offline_study_2026-11-30.md` (§Decisions that are the owner's). He picked the recommended answer of
  each question. The whole card is on the ledger item `RIMMANDRAKE_LAUNCH_FLOWWORKS_ART_NOW_SCOPE_NEXT_WITH_HIM`.
- **What he decided:**
  1. Rigid pipe may stand on an open dug cell: the pipe lies at the dug depth of its cell and climbs the pit wall, and a
     dig reads the pipe again and does not destroy it. Decks and covers still refuse pipe, and pipe poles stay. This
     replaces, for rigid pipe, the two rules of his ruling of 2026-10-20
     (`design/RimMandrake/flowworks_pipes_across_pits_design_2026-10-20.md` P2 and P4), which FlowWorks 0.1.0 has built.
  2. A pump is a rate with a lift depth: more and larger pumps serve more ends at once and raise a fountain's jet, and
     the lift depth gives a larger pump its place at a deep pit.
  3. An intake needs a pump on its network.
- **What exists today:** a rigid pipe is refused on a dug cell and a dig under one destroys it
  (`Source/Machinery/RM_LineCrossingMath.cs`, `Source/Machinery/RM_LineDigBreakMath.cs`). Pressure is a yes or no: one
  working pump anywhere on the network (`Source/Sprinklers/RM_Sprinkle.cs`).
- **What a builder must do:** the 24 cases that the study lists. One of them needs a look in the game: the pipe's new
  segment drawing where it meets today's pipe art at the pit's edge.
- **Why not now:** FlowWorks 0.1.0 passed on 2026-11-29. This changes built behaviour, so it is scope for the next
  version, which he reviews before it opens.

## Several liquids on one network: tanks with a set kind, a picker on each end, one network panel

- **Proposed by:** the owner, in a design talk with the Conductor on 2026-11-30. His question, about 7:20 AM PST: *"we
  have explored only the simplest FlowWorks situations where the player is holding a single liquid type. What if they
  have tanks that hold three? Fuel, oil, and water? Then they want to run pipes to allow it to leave their ship, or suck
  in more. We need a way for them to manage this easily. What does the existing design say/allow? What do we need to
  think through together?"*
- **What the design and the code do today** (read on 2026-11-30; design:
  `design/RimMandrake/liquid_network_semantics_design_2026-10-11.md` §1, §3.2, §3.8):
  - A network carries any number of liquids. A pipe holds nothing. A hose holds one liquid at a time. A tank holds one
    liquid. Liquids never mix.
  - A tank has one of four jobs: Store, Fill, Empty, Dump. Only a Dump tank may leave the network.
  - An empty tank takes whichever liquid arrives first (`Source/LiquidTypes/Building_LiquidTank.cs`: no kind is set).
  - A sprinkler sprays the liquid that the network holds most of (`Source/Sprinklers/RM_Sprinkle.cs`, `MostHeld`). No
    end lets the player pick a liquid.
  - A pump sends liquid from the world to the Outflow ends first, then to the tanks.
  - No view shows what a network holds; the player clicks each tank.
- **The five points and his answers, about 7:28 AM PST, word for word:**

  > 1) yes, connections hold nothing is key to prevent complexity. 2) Yes, tanks need to be set to liquid/gas types for
  > sanity. 3) Agreed, pickets on the ends are the only way to give the player sanity back and prevent fuel-fountains
  > inadvertantly 4) Yes, and it will be hilarious what this looks like in the four art styles. 5) I will need to
  > experience it in play to know, but we certainly want to have the network "do the right thing" as easily as possible
  > for the player. Tedius interfaces are to be minimized entirely.

- **What his answers settle:**
  1. Pipes and hoses stay connections that hold nothing. No rule ties a pipe run to one liquid.
  2. A tank has a set kind (a liquid, or a gas if gas becomes a fluid kind). A tank with a set kind takes no other kind.
  3. Each end that could take several liquids has a picker: a sprinkler, a fountain, an Outflow hose end. Dump stays the
     permission to leave the network; the picker says which liquid.
  4. One network panel shows each liquid of a network: what is stored, what comes in and goes out, and what each end is
     set to. He expects it in the four looks. Asked by card on 2026-11-30 about 5:05 PM PST where the panel opens (at a
     built panel in the four looks; from any network part with no building; both), he typed: *"Both, but you DO need to
     build the central monitor to have access to it."* So the player builds a central monitor, drawn in the four looks.
     Once the monitor is built, the panel opens at the monitor and from any network part. With no monitor built, there
     is no panel.
  5. Whether the plumbing knows "the ship" (unload and load as orders) is not settled. He must play it first. The rule
     that binds the design: the network does the right thing with the fewest acts by the player, and no tedious
     interface.
- **Open design points:** how a tank gets its kind with no click (the first fill sets it; the player may set or clear
  it); what a picker shows as its default; what the pump does with world liquid when an Outflow end is set to another
  liquid.
- **Why not now:** FlowWorks 0.1.0 passed on 2026-11-29. This is new capability, so it is scope for the next version,
  which he reviews before it opens.
- **The Conductor's recommendation:** the next version (0.2.0), with the fountain, because the fountain is the first
  end that takes any liquid.
- **Acceptance tests (red today):**
  - Offline: on a network with a full water tank and an empty tank set to chemfuel, pumped water does not enter the
    chemfuel tank.
  - Offline: on a network that holds more chemfuel than water, a sprinkler set to water sprays water, and a sprinkler
    with nothing to spray of its set liquid sprays nothing.

## The name the player reads: "FlowWorks: Earth & Water" (FlowWorks next version, his ruling 2026-11-30)
- **He asked (2026-11-30, about 8:52 PM PST):** *"do you think Flowworks + Ignition is better called (Earth & Water) +
  (Fire and Air)? That's one kind of poetry. Or we keep FlowWorks + Ignition with a more active name. Your opinion
  interests me."* The Conductor proposed to keep both names and to carry the elements as subtitles.
- **He ruled (about 9:08 PM PST):** *"I accept Ignition and FlowWorks stay with the subtitles as specified."*
- **The player sees:** the mod list and the mod's page name the mod "FlowWorks: Earth & Water". The fire and air mod
  reads "Ignition: Fire & Air" (`design/pre_design_concepts/ignition.md`, "Settled by him on 2026-11-30").
- **What a builder must do:** change the name in `src/RimMandrake/FlowWorks/About/About.xml` (today
  `RimMandrake: FlowWorks`) so that it carries the subtitle, and say the two elements in the first line of the
  description. The packageId, the defNames, the namespaces and the mod folder do not change.
- **Why not now:** FlowWorks 0.1.0 passed on 2026-11-29. A change to the mod's files is scope for the next version.
- **Check:** offline, the name in About.xml holds "FlowWorks: Earth & Water" and the packageId is unchanged; in the
  game, the mod list shows the name with its subtitle.

## Placed at the 0.2.0 opening (2026-11-30, his scope answer OWNER:1796105717630665211)

His answer, about 10:14 PM PST: *"Yes ship in 0.2.0 (fountain). We're really going to address raids? I guess so... that's the last bar in case we need to push it farther, ok? I still feel we need better testing technology for raids, but perhaps we're ready after all this pipeline and BRIDGE work. Leave the tossed flame in Flowworks for now until Ignotion has it, so we can pass bars ok today. Ok. This agreement looks good. Lock it in for FlowWorks, but we don't start it until GSS next increment is done."* 0.2.0 is open and locked (`../VERSION.json`), and it does not start: the mod stays switched off (act ct_000395). Nothing of 0.2.0 needs Ignition. Where each entry above went (the bar ids are in `../VERSION.json` `bars_new`; the line-level marks are on `scope_proposal_0.2.0.md`, with the opening's changes in the block at its top). Nothing above is removed; an entry marked LATER stays here for a later version.

| Entry above | Where it went |
|---|---|
| RIMMANDRAKE_DESIGN_FLOWWORKS_DIG_INTERFACE_CONSOLIDATION | **IN**, bar `dig_fill_repair_in_one_place` |
| RIMMANDRAKE_DESIGN_MELEE_SHOVE_INTO_PIT_CONTEST_FLOWWORKS | **LATER**, a defence scope (the page) |
| Wetting, four bars moved out of 0.1.0 | **IN**, rewritten to the thin film: bars `canal_film_crops_drink` and `pour_spreads_inspect_tells` carry the intent of `inv_irrigation`, `canal_wets_two_squares` and `wetness_probe`; `wetting_is_not_flood` is reconciled as "standing water only where it is deep enough to flood" (his ruling "ALL game wetness should now migrate to a thin film") |
| RIMMANDRAKE_REBUILD_SWALE_AS_SOAKING_FLOOR_NOT_FURNITURE | **IN**, bar `swale_soaks_and_enriches` |
| The raid proof, moved out of 0.1.0 | **IN as the last bar**, `raiders_find_their_own_way` (his words "that's the last bar in case we need to push it farther"); no other bar reads it; its scene waits for the raid pause to lift. The trace of the raider who left a drained moat is work under that bar |
| The test hooks go into FlowWorks | **IN**, work that adds no bar |
| RIMMANDRAKE_FIND_STAR_WARS_JUMP_PACK_ELSE_MAKE_ONE_BLACKSTAR_WEARS | **IN** with the raid bar (dressing by capability); the old jump-pack cut stays **DROPPED** (his words: not a FlowWorks decision) |
| RIMMANDRAKE_DEEPEN_FLOWWORKS_PIT_LOOK_HE_SUSPECTS_READS_SHALLOW | **IN**, bar `pit_depth_reads_beside_pawn` |
| Caller scenario tests from the mined live bugs | **IN**, work that adds no bar (`fw_raid_stall_reach` runs with the raid bar) |
| Build where the water already stands | the intake's own build **IN** (bar `pool_intake_feeds_pump`); building in standing water in general **LATER**; the older island, spoil and loose-ground work **DROPPED** (already shipped) |
| Ledger tickets held for 0.2.0 (2026-11-26) | the live remnants **IN** as work that adds no bar (drowning under a deck, industrial ruins' hidden dependency, the refused spill remainder, loose-ground refusal in the dig controls); `RAIDERS_TRENCH_BUILD_BREACH_AND_JUMP` **IN** with the raid bar; drowned electronics **LATER**; the old held list **DROPPED** as a bundle |
| Three v2 ideas moved from tickets | the dig rig and droid digging **LATER**; the sculpture range **LATER**; the simple fountain **IN** (bars `fountain_runs_and_returns`, `fountain_liquid_reads_by_motion`); siege raids **LATER** (his word "Eventually") |
| RIMMANDRAKE_DESIGN_FLUID_THIN_SHEETS_TAR_SHOWED_MISTY_GREY | **IN**, bar `pour_spreads_inspect_tells` |
| RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND | **LATER**, waits for Ignition (the page read it DROPPED; by his answer the draft that moves to Ignition is later, not dropped) |
| RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY | **IN**, bar `rain_fills_open_moat_and_tank` |
| Eight ledger tickets aimed at 0.2.0 (2026-11-28) | fountain loop and art **IN**; thin-film wetting **IN**; tank fill gauge **IN** (bar `tank_side_shows_fill_and_liquid`); placeholder art **IN** (no bar); `RIMMANDRAKE_PIN_FLOWWORKS_FOUR_UNWATCHED_LAWS_FOR_ZERO_TWO` **IN** as work that adds no bar, and its toss-range and relight tests stay FlowWorks' (the tossed flame stays); tide marks, waves and pit-floor soils **LATER** |
| Two more ledger tickets aimed at 0.2.0 | `GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY`, the FlowWorks part **IN** (bar `works_on_approved_footprints`); still lakes as dug basins **LATER** |
| A body fully under tar shows a sign | **IN**, bar `hidden_body_shows_still_sign` |
| World river colours by tile and the source ramp | **LATER** (a version with world river art) |
| Raiders at a deep pit: the short-ladder try and the chop | **IN** with the raid bar, last (the page read LATER before his answer) |
| Work bundle of his walk 5 | **IN**: pit frame lines and nested walls (`pit_depth_reads_beside_pawn`), the sluice's wet face (`water_reaches_shut_sluice_face`), the drawbridge shores, pegs and looks (`drawbridge_clean_shores_and_looks`), the steel railings (`steel_bridge_pawn_planted`), timber with no chooser, the grate's description (no bar). **LATER**: fire drawn under a bridge deck (waits for Ignition, by his answer), the concealed pit lid, the toss-a-flame animation (the tossed flame stays as it ships until Ignition has it) |
| His art picks of 2026-11-29 that need code or a def | **IN**: timber and steel drawbridge looks, swale floor, emblems, the south railing, the corpse sign for animals, the tank gauges, the three fountain designs, the fountain's painted and frozen looks and its supply, the deployed reel. **LATER**: the fountain's burning look and its wind (Ignition), the tossed-flame rag bundle and smoke ribbon (with the toss's move to Ignition), the concealed pit lid's edge, joined gravel heaps |
| Stations owed to FlowWorks' next walk | **IN**, work that adds no bar (the reel and steel-span stations) |
| The four works get new footprints | **IN**, bar `works_on_approved_footprints`, the grade renamed Refurbished (his words of about 9:22 PM PST 2026-11-30); the deep-pool intake in it **IN** (bar `pool_intake_feeds_pump`) |
| A chemfuel or tar spill from a hose or an outlet can be lit | **LATER**, waits for Ignition (his answer; the page read it IN) |
| Pipes at pits | **IN**, bars `pipe_follows_pit_floor_and_wall`, `buried_pipe_shows_and_exposes`, `pool_intake_feeds_pump`, `bigger_pump_serves_more` |
| Several liquids on one network | **IN**, bars `set_liquid_per_tank_and_outlet`, `monitor_opens_network_panel`, `tank_side_shows_fill_and_liquid`; gas in pipes and ship loading orders **LATER** |
| The name the player reads: "FlowWorks: Earth & Water" | **IN**, bar `mod_named_earth_and_water` |

## Every liquid carries a conductivity (from his Gimme Some Slack walk, 2026-12-01)

- His words, during his walk of Gimme Some Slack 0.3.0: "connection with FlowWorks: make sure all flowworks fluids have
  Conductivity as a property alongside their color, viscosity, mass, opacity. Then ensure leaving a live wire sitting in
  conductive liquid can zap at a distance, and that this is displayed. Cut the power, George!"
- Not placed in 0.2.0, which is locked. This is an entry for the version after it.
- FlowWorks' part: each liquid declares its conductivity in its own def, against the contract that Gimme Some Slack owns.
  Gimme Some Slack's part (the zap through the liquid, and how the player sees it) is on
  `design/concepts/GimmeSomeSlack/version/next_version/README.md`.

## The tar look joins the next walk (his words, 2026-12-01)

- His words, about 9:45 AM PST 2026-12-01, on the old item `TAR_LOOK_TUNE_THICK_AND_SLOW` (the tar surface: a thick,
  slow, glossy look, tuned live with him): "Tar look... WTF? I think this should be added to the next FlowWorks live
  walk, right?"
- A station owed to FlowWorks' next walk, work that adds no bar: one tar pool that he looks at and tunes at the game. The
  item asks for a live look-tuning tool so that tuning costs no restart.

## Conductivity contract: what FlowWorks declares and where (follows "Every liquid carries a conductivity", 2026-12-06)

Appended by the Gimme Some Slack 0.4.0 Designer run (`RIMMANDRAKE_OPEN_SLACK_ZERO_FOUR_ALL_FIVE_WALK_ASKS`, on his card
answer `OWNER:1796542560437770675`). Changes nothing of FlowWorks 0.2.0, which is under construction. This is work for
FlowWorks' next version after 0.2.0.

- **Contract owner (acting mod):** Gimme Some Slack owns the conductivity contract (`standing_rulings.md` §A need that
  crosses two mods): a `DefModExtension` on `TerrainDef`, `RimMandrake.GimmeSomeSlack.RM_ConductivityExtension`, with
  one field `conductivity` taking four classes: `None`, `Weak`, `Water`, `Strong`.
- **Default when absent:** a terrain with `IsWater` true and `extinguishesFire` true conducts like `Water`; any other
  terrain (dry ground, non-water terrain, or a burnable terrain with `extinguishesFire` false such as oil or tar)
  conducts `None`. Gimme Some Slack 0.4.0 tests and passes against vanilla water, vanilla sea and spilled fuel without
  blocking on FlowWorks; FlowWorks liquids take the default until FlowWorks declares them.
- **What FlowWorks declares and where:**
  1. Add one `conductivity` property (alongside color, viscosity, mass and opacity, per his words of 2026-12-01) to each
     liquid row in `src/RimMandrake/FlowWorks/Tools/generate_liquid_suite.py` (`LIQUID_DEF_ROWS` and `LIQUID_ROWS`),
     carried on `LiquidDef` (`Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml`) and `FluidDef`
     (`Defs/Canals/FluidDefs/FlowWorks_Fluids.xml`, `FlowWorks_PitFluids.xml`).
  2. Emit `<li Class="RimMandrake.GimmeSomeSlack.RM_ConductivityExtension" MayRequire="mandrake.rm.gimmesomeslack"><conductivity>…</conductivity></li>`
     into `<modExtensions>` on every FlowWorks liquid `TerrainDef` (`Defs/LiquidTypes/TerrainDefs/*` and
     `Defs/Canals/TerrainDefs/*`, covering each liquid's shallow/deep `terrainSuite` and `floodTerrain`/`fillTerrain*`
     pit ladders). The `MayRequire` guard skips the extension cleanly when Gimme Some Slack is absent.
  3. Initial class table for FlowWorks' Designer pass to review: `Strong` for salt water, brine, acid, reaction liquor;
     `Water` for fresh water, boiling water, icy water, toxic water, coloured waters, blood, poison; `Weak` for slimes
     and coolant; `None` for oil, tar, chemfuel, propane, astrofuel and lava.
- **Acceptance test (FlowWorks' next-version exit check):** `python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_conductivity_census.py`
  on a joint list holding FlowWorks and Gimme Some Slack (owned by Gimme Some Slack; red if any FlowWorks liquid
  terrain lacks the extension, names a class outside the four, or disagrees with its owning `LiquidDef`/`FluidDef`),
  plus a live joint-walk station showing a live wire zapping across a conductive FlowWorks liquid and not zapping across
  a non-conductive one (e.g. oil or tar).
