# GUIDING_PRINCIPLES — what is always true of this game
- Put in this file what is always true of the game, above any one mod, biome or feature.
- This file says what the game is.
- Put what the project's words mean in `LEXICON.md`.
- Process rules (how agents work): `CLAUDE.md` and `infrastructure/agents/CHARTER.md`.
- This file binds every designerᴸ and judgeᴸ agent.
- Make a rulingᴸ that is a case of a principle in this file point here.
- Keep this file to at most 7 entries.
- Only the user's ruling adds an entry. Agents may only propose an entry, under "Proposed, not ruled". A proposal binds nothing.
- Give each entry these parts: the sentence; one example that honours it and one that breaks it; its scope; how it is checked; the condition that triggers its review; root line.

## 1. A mechanic works by its conditions

- **The sentence.** By default, make a mechanic work by the physical conditions where it acts, not by the biome it is in. Sun angle, heat, water, fire, ground, roof and food are examples of such conditions.
  - A biome holds its data: its plants, animals, terrain, weather odds and map generation.
  - A biome relates to a mechanic in three ways: it depends on the mechanic, showcases it, or holds the materials or sources that make it shine.
  - Many mechanics act in one biome only because only that biome has their conditions. This is a default, not a prohibition; do not write the rule as forbidding a biome-specific mechanic.
  - Build each mechanic to work anywhere its conditions are right, never because the biome type is X. Where a needed condition is missing (freezing cold, no light), the mechanic fails naturally.
  - **Native plants.** A plant spawns by itself only in its own biome. A player may plant or move it to another biome where conditions are right; no feature is built for planting or moving it.
  - **The stated exception.** A mechanic that is a heavy load even where it is not active may stay unloaded outside its parent biome. This is an exception, not the rule; state it in the mod's design with its reason.
  - Related homes: Direct Sun geometry lives in `design/RimMandrake/standing_rulings.md` §Direct Sun — one model, a pure function of geometry; hot water as physics lives in `design/RimMandrake/biome_rulings.md` §No biome-specific sun or heat.
- **Honours it.** The Rot's living floor covering (fungus mats) heats rooms and keeps life alive in the cold through food consumption. It works anywhere, though native to the Rot and tended when carried elsewhere; near the Scald, Direct Sunᴸ and ambient heat burn out the mats while all mechanics stay on.
- **Breaks it.** A past case, since fixed: `RM_JobGiver_BurrowOnFire.cs` checked `burnLine.IsPyrelandsMap` (a list of biome defNames), so the ashwallow dove from fire only on a Pyrelandsᴸ map.
- **Scope.** All new design and code follow this rule. Each existing mod converts at its next Design Versionᴸ (`design/specs/2026-11-21-guiding-principles/conversion_list.md`); no current version's barsᴸ move, and Pyrelands 0.1.0 is not reworked.
  - The switch for a mechanic is a plain on/off switch, default on, with no biome in it; when an existing mod converts, each "Enable outside this biome" switch becomes such a switch.
  - A dangerous mechanic is on by default on every map.
  - Vanilla and third-party biomes follow the same rule: conditions decide, with no tag list and no master switch.
- **How it is checked.** Check a mechanic under this rule in game, on our own home biome only. No cross-biome or foreign-map check and no offlineᴸ test is owed for this rule before v1.0.0.
- **Review when** a mechanic cannot be written as conditions, when the load exception is asked for twice for the same kind of mechanic, or at a MAJOR Design Version.
- **Root line:** `CLAUDE.md` §A biome's mechanics work by their conditions.

## 2. A visible effect with no meaning is removed, not confined

- **The sentence.** Remove every visible effect of every mod that has no meaning in play (a mark, ring, tint, glow or overlay); never keep it and confine it to one biome. Decorative atmosphere is allowed (the swirling steam over a geyser stays).
- **Honours it.** Swirling decorative steam over a geyser that suggests no game mechanic or zone.
- **Breaks it.** A past case, since removed: `RM_ForgeSkyPastures.cs` confined a constant pale marked region round each steam geyser to The Forge instead of removing a region with no meaning.
- **Scope.** Every mod's visible effects, overlays, rings, tints, marks and glows.
- **How it is checked.** The art and cosmetic judge (`design/RimMandrake/art_judge_brief.md`) and the reads-as floor line (`src/RimMandrake/rimflow/concept_floor.json`, `reads_as`) check each visible effect against what it means.
- **Review when** an effect is kept with no meaning, or when a player reads a meaning that is false.
- **Root line:** `CLAUDE.md` §A biome's mechanics work by their conditions.

## 3. A limit lives in the world

- **The sentence.** Hold back every mechanic that spreads, grows or accumulates by things the player can fight, never by a hidden code limit, even when this costs design work. Treat a thriving transplant as good play.
- **Honours it.** The Rot's living mat outside the Rot (`src/RimMandrake/TheRot/Source/RM_LivingMatRoot.cs`) eats food; when food runs out, its heat stops and the mat dies back. Examples of in-world brakes include roofs beating sunlight and farming feeding the Rot.
- **Breaks it.** The same mat inside the Rot reads the biome and "eats nothing and spreads free"; its planned in-world brake is dying in Direct Sun.
- **Scope.** Every mechanic that spreads, grows or accumulates in any mod.
- **How it is checked.** The Designer names the in-world brake of each spreading mechanic and the judge reads it.
- **Review when** a mechanic has no in-world brake that can be built.
- **Root line:** `CLAUDE.md` §Read these first.

## 4. An effect that implies harm is true

- **The sentence.** An overlay, tint, ring, mark, sound or glow that suggests a consequence (danger, heat or a zone) must match a real consequence that the player can read. Decoration that suggests no consequence stays free.
- **Honours it.** The heat soundscape (`src/RimMandrake/CreatureBehaviors/Source/RM_HeatSoundscape.cs`) changes sound between lit ground and shade directly from the real sun-heat exposure grid (`RM_MapComponent_ShadeGrid.ExposureAt`).
- **Breaks it.** A past case, since removed: the constant pale marked region round each steam geyser (`RM_ForgeSkyPastures.cs`) looked like a zone while having no consequence.
- **Scope.** Every overlay, tint, ring, mark, sound or glow in any mod.
- **How it is checked.** The art and cosmetic judge (`design/RimMandrake/art_judge_brief.md`) checks each new overlay or tint against the consequence it suggests.
- **Review when** a player reads a consequence that is not there.
- **Root line:** `CLAUDE.md` §Read these first.

## 5. Mechanics justify their combined load

- **The sentence.** Each new mechanic that can act on more than one map must justify what it adds to the combined load on every map (reading, chores and tick cost), because a dozen planet-wide mechanics can each look fine alone yet be unreadable, tedious or slow together.
- **Honours it.** The heat soundscape (`RM_HeatSoundscape.cs` header) adds no second sun model; it reads the exposure that the sun-heat grid already computes.
- **Breaks it.** Adding an independent per-map tick loop or duplicate environmental grid that duplicates an existing system or piles passive chores onto unrelated maps.
- **Scope.** Every new mechanic that can act on more than one map.
- **How it is checked.** The design states the added load (reading, chores, tick cost) and the judge reads that load statement.
- **Review when** two mechanics conflict on one map, or when a map becomes slow or unreadable.
- **Root line:** `CLAUDE.md` §Read these first.

## 6. A right click on ground moves the pawn

- **The sentence.** Let a right click on ground where a pawn can walk move the pawn at once. Add no line to the menu of that click, for a drafted pawn or an undrafted one. Give each order for a place a button on the pawn's action bar: the player presses the button, then clicks the square.
  - The game moves a drafted pawn at once only when "Go here" is the one line of the menu. One line more from a mod of ours, usable or greyed, opens the menu.
  - The game itself has no move order for an undrafted pawn (read in the 1.7 source, `FloatMenuOptionProvider_DraftedMove`). Its right click on bare ground opens no menu.
  - A right click on a thing or a person may offer what a pawn does to that thing or person.
- **Honours it.** FlowWorks gives a colonist the button "Toss a flame" (`RM_Patch_Pawn_TossFlameGizmo` in `src/RimMandrake/FlowWorks/Source/RM_TossFlame.cs`): press it, then click the square.
- **Breaks it.** Ignition's fire orders (`src/RimMandrake/Ignition/Source/Game/FireOrders.cs`) put "Light fire here", "Throw a burning rag here" and "Wet the ground here" into the menu of each square.
- **Scope.** Every mod. A case that is right on purpose carries `// GROUND_CLICK_WHY: <reason>` on its method.
- **How it is checked.** The checker reads the C# of every mod at `./publish`. In the separate HanSolo repo (`~/hansolo`), `harness/run_tools/one_click_check.py` runs the same checker on a builder's mod at the end of each session.
- Enforced by: `src/RimMandrake/Utils/ground_click_check.py`. The orders that a builder still has to move are in `src/RimMandrake/Utils/ground_click_owed.json`.
- **Review when** the game's own right-click menu changes, or when an order for a place cannot be a button.
- **Root line:** `CLAUDE.md` §Read these first.

## 7. Numbers in the world are the player's choice

- **The sentence.** The mod paints no number or measuring label into the game world unless the player turns it on, and the player can turn it off again; the interface (a readout, a click text, a window) may show numbers freely.
- **Honours it.** The depth marks of a pit (FlowWorks, planned): the player orders the marks, the painted number is a second choice that is off by default, and the readout under the mouse always tells the depth.
- **Breaks it.** A pit wall that shows its depth as a painted number in every dug hole and dried lake.
- **Scope.** Every texture, overlay and drawn text that stands in the map, in any mod.
- Enforcement: none, a number inside a picture needs an eye.
- **How it is checked.** The art and cosmetic judge (`design/RimMandrake/art_judge_brief.md`) looks for it.
- **Review when** a player asks why a number stands in the world.
- **Root line:** `CLAUDE.md` §Read these first.

## Proposed, not ruled

- Nothing is proposed now.
