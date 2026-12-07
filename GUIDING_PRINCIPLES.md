# GUIDING_PRINCIPLES — what is always true of this game
- Put in this file what is always true of the game, above any one mod, biome or feature.
- This file says what the game is.
- Put what the project's words mean in `LEXICON.md`.
- Keep process rules (how agents work) in `CLAUDE.md` and `infrastructure/agents/CHARTER.md`.
- This file binds every designerᴸ and judgeᴸ agent.
- Make a rulingᴸ that is a case of a principle in this file point here.
- Keep this file to at most 7 entries.
- Only the user's ruling adds an entry. Agents may only propose an entry, under "Proposed, not ruled". A proposal binds nothing.
- Give each entry these parts: the sentence; one example that honours it and one that breaks it; its scope; how it is checked; the condition that triggers its review.

## 1. A mechanic works by its conditions

- **The sentence.** By default, make a mechanic work by the physical conditions where it acts, not by the biome it is in. Sun angle, heat, water, fire, ground, roof and food are examples of such conditions.
- A biome holds its data: its plants, animals, terrain, weather odds and map generation.
- A biome depends on its mechanics, showcases them, or holds the materials or sources that make them shine.
- For the full ruling, read `design/RimMandrake/standing_rulings.md` §Biome mechanics work by their conditions.
- Many mechanics act in one biome only, because only that biome has their conditions. This is a default, not a prohibition. Do not write the rule as forbidding a biome-specific mechanic.
- We build each mechanic to work anywhere its conditions are right. A mechanic never acts because the biome type is X. Where a condition it needs is missing (freezing cold, no light), the mechanic will likely fail.
- **Native plants.** A plant spawns by itself only in its own biome. A player may plant it, or move it to another biome, where the conditions there are right. No feature is built for planting or moving it.
- **The stated exception.** A mechanic that is a heavy load even where it is not active may be left unloaded outside its parent biome. This is an exception, not the rule. Write it in the mod's design with its reason.
- **Honours it.** The Rot's living floor covering (fungus mats) heats rooms and keeps life alive in the cold through food consumption. It works anywhere, but it is native to the Rot and must be tended and carried elsewhere. Food and tending limit it. A Direct Sunᴸ limit on it is a planned change.
- If the Rot sat near the Scald, the Direct overhead sun would overheat characters and burn out the fungus mats, and the plants would likely die of the ambient heat. All the mechanics stay on, with a very different outcome.
- **Breaks it.** A past case, since fixed: `RM_JobGiver_BurrowOnFire.cs` asked `burnLine.IsPyrelandsMap`, a list of biome defNames, so the ashwallow dove from fire only on a Pyrelandsᴸ map.
- Shade against Direct Sun is planet-wide, with no biome in it.
- **Scope.** All new design and code follow this rule. Each existing mod converts as a planned change for its next Design Versionᴸ. No current version's barsᴸ move. Pyrelands 0.1.0 is not reworked.
- To find which mods convert, read `design/specs/2026-11-21-guiding-principles/conversion_list.md`.
- When a mod converts, each "Enable outside this biome" switch becomes a plain on/off for its mechanic, default on, with no biome in it.
- A dangerous mechanic is on by default on every map.
- Treat the Scald's hot water as physics, not a biome exception.
- Vanilla and third-party biomes follow the same rule: conditions decide, with no tag list and no master switch.
- **How it is checked.** Check a mechanic under this rule in game, in our own biomes only. No cross-biome or foreign-map check and no offlineᴸ test is owed for this rule, likely not before v1.0.0.
- **Review when** a mechanic cannot be written as conditions, when the load exception is asked for twice for the same kind of mechanic, or at a MAJOR Design Version.

## 2. A visible effect with no meaning is removed, not confined

- Remove every visible effect of every mod that has no meaning in play: a mark, ring, tint, glow or overlay. Do not keep it and confine it to one biome.
- Decorative atmosphere is allowed. The swirling steam over a geyser stays.
- `RM_ForgeSkyPastures.cs` broke this rule. It confined a constant pale marked region round each steam geyser to The Forge. It did not remove the region. That region had no meaning. The region was removed later.
- The art and cosmetic judge (`design/RimMandrake/art_judge_brief.md`) and the reads-as floor line (`src/RimMandrake/rimflow/concept_floor.json`, `reads_as`) read each visible effect against what it means.
- Review this rule when an effect is kept with no meaning. Also review it when a player reads a meaning that is false.

## 3. A limit lives in the world

- Hold back every mechanic that spreads, grows or accumulates by things the player can fight, never by a hidden code limit, even when this costs design work. This makes each limit part of the gameplay. Examples: a roof beats sunlight, and farming feeds the Rot.
- Treat a thriving transplant as good play.
- The Rot's living mat outside the Rot follows this rule (`src/RimMandrake/TheRot/Source/RM_LivingMatRoot.cs`). The mat eats food. When the food is gone, its heat stops and the mat it grew dies back.
- The same mat inside the Rot breaks this rule. There it "eats nothing and spreads free", because the code reads the biome. Its in-world brake is to die in Direct Sun. That brake is still to be built.
- The Designer names the in-world brake of each spreading mechanic. The judge reads it.
- Review this rule when a mechanic has no in-world brake that can be built.

## 4. An effect that implies harm is true

- An overlay, tint, ring, mark, sound or glow that suggests a consequence (danger, heat or a zone) must match a real consequence that the player can read. This buys trust in what the screen shows.
- Decoration that suggests no consequence stays free.
- For a case that honours this rule, read the heat soundscape. Lit ground and shade sound different. The bed follows the real exposure that the sun-heat grid reports at the camera's cell (`src/RimMandrake/CreatureBehaviors/Source/RM_HeatSoundscape.cs`, `RM_MapComponent_ShadeGrid.ExposureAt`).
- A past case broke this rule: the constant pale marked region round each steam geyser (`RM_ForgeSkyPastures.cs`). It looked like a zone and had no consequence. That region has since been removed.
- The art and cosmetic judge (`design/RimMandrake/art_judge_brief.md`) checks each new overlay or tint against the consequence that it suggests.
- When a player reads a consequence that is not there, review this rule.

## 5. Mechanics justify their combined load

- A dozen planet-wide mechanics can each be fine and together be unreadable, a pile of chores, or slow.
- The design of each new mechanic that can act on more than one map states what the mechanic adds to the load on every map: reading, chores and tick cost.
- The judge reads that load statement in the design.
- An example that honours this rule: the heat soundscape adds no second sun model. It reads the exposure that the sun-heat grid already computes (`RM_HeatSoundscape.cs` header).
- Review this rule when two mechanics conflict on one map, or when a map becomes slow or unreadable.

## Proposed, not ruled

- Nothing is proposed now.
