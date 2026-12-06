# Pyrelands 0.3.0 scope

**Your answer (card, about 11:35 PM PST 2026-12-05, ledger `OWNER:1796542563365057517`).** Question: "What should
Pyrelands 0.3.0 add beyond the handoff?" You picked **Nothing, handoff only**. Its description, word for word:

> Why: you said its core mechanics all pass and polish should not hold it up. The handoff and the small fixes. Buys the
> fastest end to the doubled ash and lungs. Costs: the walk shows no new Pyrelands content, only Ignition's fire on
> Pyrelands grass. Recommended: the handoff alone is a large change to check.

Your typed words on the card: *"(1) and we are NOT going to be burning a field intentionally for farming at this time.
That is not part of this build."*

Your earlier rulings that this version carries out: *"For Pyrelands, most of what the next wave was going to be was
about fire and wind, and that all seems like it belongs in Ignition now."* (2026-11-30); *"Agreed, nothing leaves
Pyrelands until there's a sound home to leave TO with its own infrastructure (and to inherit its testing bars, etc.)."*;
foam goes to Ignition and the soil bonus on burned ground stays in Pyrelands (card, 2026-12-05).

Pyrelands 0.3.0 is open and its bars are locked on this answer ([VERSION.json](../VERSION.json)).

## Your decisions

Nothing on this page waits for you.

## What I decided for you (each is logged; say so if one is wrong)

- **Pyrelands requires Ignition from 0.3.0**, as Baroque Biomes requires Direct Sun. After the handoff Pyrelands has
  no fire spread, no ash and no smoke harm of its own. A Pyrelands without Ignition would be a grassland where the Burn
  never walks.
- **Pyrelands 0.3.0 builds when part one of Ignition 0.2.0 has green offline tests on main.** It does not wait for the
  ash storm, the fire-start mark or your walk of Ignition. The three versions go to one joint walk. (The Conductor's
  design decision.)
- **The "Fire pace" slider leaves Pyrelands.** Beside Ignition it does nothing (measured 2026-12-05). Ignition 0.2.0
  gains a Fire pace control, so the player keeps one.
- **The words "it never floods the map" leave the fire bar.** They described the brakes of the Pyrelands fire code,
  and those brakes do nothing beside Ignition. At your walk of 0.2.0 you said the fire "burns out rather than growing"
  and "should expand rather than contract on its own in the direction of the wind". Ignition's fire has its own brakes
  that the player can use: wet ground, spent fuel, a break, foam and rain.
- **"A colonist under a roof is spared" becomes "a colonist in a closed room is spared".** Ignition's air is real: smoke
  comes in through an open door. A roof alone no longer stops it. A gas mask helps.
- **The Pyrelands wind fix is in this version, not a patch before it.** The measurement page recommended a patch first.
  The handoff removes the private wind entirely, so a patch would be work done twice.

## The version

- The Burn walks in from upwind, on Ignition's fire, through Pyrelands grass. The player who gets "The Burn is coming"
  looks upwind and sees it.
- One ash lies on a burned Pyrelands map, drawn once. Today there are two.
- During Choking smoke the player sees smoke banks cross the map, and a colonist in the smoke carries one lung
  condition. Today the smoke weather shows no smoke and gives a second lung condition.
- The small fixes below.
- No new plant, animal, weather, building or order.

## The handoff, bar by bar

Each Pyrelands bar that touches fire, wind, smoke or ash was read against Ignition's fire as measured on 2026-12-05
([doubled_effects.md](../../../../specs/2026-12-05-ignition-handoffs/doubled_effects.md)).

**Three bars move to Ignition 0.2.0, with their tests.**

| Bar | Why it moves |
| --- | --- |
| `fire_walks_with_wind` | "The fire walks with the wind" is true of every fire on every map. Ignition's bars Fire edge and Turning wind hold it. Its scene runs on the joint list on Pyrelands grass. Its offline rows test the Pyrelands burn kernel, which is removed; they retire with that code. |
| `firefoam_sprayer_reaches_the_fruit` | The sprayer and the foam path go to Ignition (your card: "Foam to Ignition, soil stays"). In Ignition the bar speaks of an ordered job, not of scorch-fruit: Ignition names no Pyrelands item. The scene with the fruit runs on the joint list. |
| `inv_firefoam_sprayer` | The sprayer itself. |

**Nine bars are restated: the experience stays a promise of the Pyrelands, and Ignition now produces the mechanic.**

| Bar | What changes in its words |
| --- | --- |
| `fire_catches_and_runs` | Stays: a spark in standing grass takes hold, and the same day it is a front that the player must answer, running downwind. Goes: "faster than the fire of 0.1.0" (Ignition's fire is the measure now) and "it never floods the map" (above). The Fire pace slider goes to Ignition. |
| `inv_burn_line_fire_clock` | Stays: the Burn, the fire clock, the standing burn that relights, the opening front. Goes: "its own front logic (burn kernel)" and the Pyrelands wind carry; fire sense and the meal before fire duty go to Ignition. Pyrelands declares the clock, the standing burn and its prevailing bearing. |
| `pyre_smoke_weather_chokes` | Stays: Choking smoke rolls as its own weather and hampers a colonist out in it, with a readable sign. New: the player sees smoke banks. Changed: one lung condition (Ignition's), and a closed room spares, not a roof alone. |
| `inv_ash_field` | Stays: deep ash ground, fertile when watered; the fresh-burn soil bonus (it stays in Pyrelands and reads Ignition's burn record). Changed: loose ash that blows and banks is Ignition's ash, not ash on the sand grid. |
| `inv_weather` | Stays: Ash fall, Cinderfall and black rain, and no ordinary rain. Changed: Ash fall banks Ignition's ash; black rain washes it and puts fires out as rain does in Ignition. |
| `inv_ruins_scorched` | Stays: ruins generate blackened, with ash in them. Changed: the loose ash and the charred paint are laid through Ignition's ash and soot. |
| `grass_still_seen_under_ash` | Stays true for ordinary ash. New, by your HIS-3 answer: very deep ash hides low grass, and the grass lives under it. |
| `mechanics_switch_plain_no_biome` and `inv_settings_gate` | The switches of the mechanics that moved (wind carries fire, fire sense, meal before fire duty, the foam path, ash dusting from fire, the smoke harm) go to Ignition's screen. Pyrelands keeps a plain switch for each thing it keeps. |

**These bars keep their words and are proved again on Ignition's fire**, because the handoff touches what they read:
`burn_line_walks`, `ash_ground_and_blowing_ash`, `fresh_burn_compounds_with_black_rain`, `scorchfruit_born_of_fire`,
`ruins_stand_blackened`, `firehawk_lights_ahead`, `ashwallow_dives_unharmed`, `ullai_graze_old_burns`, `three_skies`,
`fire_rite_hook_silent_alone` and `walk_season_on_the_pyre`. The fire-hawk's ember and the furnace-beast's bed declare
to Ignition as things that can light a fire. The ullai read Ignition's burn record.

**Retired, with the reason:** the "Fire pace" slider and the "wind carries fire" switch of Pyrelands (they do nothing
beside Ignition; Ignition has the controls); the "never a flood" clause (above); the Pyrelands lung condition
`RM_FE_SmokeChoke` (one lung harm); the Pyrelands burn-line wind (one wind).

## What leaves the Pyrelands code, and what Pyrelands declares

| Leaves (Ignition has it) | Pyrelands declares to Ignition | Stays in Pyrelands |
| --- | --- | --- |
| The wind-driven burn kernel, the wind carry and the private burn-line wind | Its prevailing bearing (Wind) | The fire clock, the Burn's schedule and letter, the standing burn and its odds |
| Loose ash on the sand grid, its cover and its dust on plants | Ash fall and ambient ash as ash sources; the ash laid in ruins at map generation; grass heights for burial (AshAndBurn) | Deep ash terrain, watered fertility, wet roots, the fresh-burn soil bonus |
| The smoke weather's own lung condition | Choking smoke as weather smoke (SmokeSource) | The weather defs, their odds, their sky and overlays, no ordinary rain |
| Fire sense, the meal before fire duty, the sprayer and its foam path | The fire-hawk's ember and the furnace-beast's bed as fire sources (IgnitionLaw) | Grass, scorch-fruit, animals and their behaviour, ruins, map generation, the rite hook |

A Pyrelands map saved before the handoff loads with its ash moved into Ignition's layer once.

## Small fixes kept (marked IN on the earlier page, and not fire, wind, smoke or ash work)

- Correct the Mod Settings text of the furnace-beast size switch.
- Keep the watered-ash slider at or above the dry setting.
- Repair the flamefang venom scene before it next decides a bar, with the old wait-out death finding folded in.
- Check the richer shore ring on a site with a pond.
- The burrow-priority caller check.
- Check repairs on scenes that the handoff runs again: a failed ash placement leaves the rain check unmeasured; the
  Burn's off control reads every setting before it changes one; the short fire and ash scenes refuse a cut-short thing
  list; the boot line and the probe's gate-off text say what the code now does.
- In the first game visit, read the map generation log and run the grass-under-ash and smoke-weather scenes. These
  three ran on no machine at the 0.2.0 walk build.

## Mod Settings

Pyrelands keeps a plain on/off, default on, for each thing it keeps: the fire clock and the Burn, the standing burn,
scorch-fruit, the three weathers and their frequency, ambient ash, watered fertility and the fresh-burn bonus with
their sliders, each animal behaviour, the sand shovel, scorched ruins. No switch names a biome. The switches and the
slider of what moved are on Ignition's screen from 0.3.0. With every Pyrelands switch off, the map still generates and
plays; Ignition's fire is governed by Ignition's switches.

## The bars

Two new bars. Three bars leave to Ignition. Nine are restated (above). The count goes from 50 to 49.

- **The Burn comes from upwind** (`burn_comes_from_upwind`). A player who gets "The Burn is coming" can look upwind and
  see the front come in through the grass. Your words: "the Burn event needs to read the wind and have it approach from
  upwind or else it's a non-event".
- **One ash, one smoke harm** (`one_ash_one_smoke_harm`). On a Pyrelands map the ash that falls, the ash that a fire
  leaves and the ash that buries are one ash, drawn once, and a colonist in smoke weather and in a fire's smoke carries
  one lung condition.

| Bar | Its red-first check (named here, built by the builder) |
| --- | --- |
| `burn_comes_from_upwind` | Live: force the fire clock on a prepared grass map at three wind bearings and in calm; read the start cell against the wind, the letter's target and the advancing head (red today: the walk of 0.2.0 saw the front die against the wind). Offline: Pyrelands' declaration as a fixture against Ignition's edge chooser. |
| `one_ash_one_smoke_harm` | Live: the Pyrelands half of the measurement of 2026-12-05 as a scene on the joint list (red today: two ash stores on 122 and 380 of 380 strip cells, two lung conditions on one colonist). Offline: the census check that Pyrelands registers no second ash store and no lung condition. |
| restated bars | Each keeps its scene, run on the joint list: `sc_fire_catches_and_runs`, `sc_burn_line_walks`, `sc_smoke_weather_chokes` (with a closed room, an open door and a gas mask), `sc_fire_dusts_ash`, `sc_burn_compounds`, `sc_grass_seen_under_ash` (ordinary and very deep ash), `sc_three_skies`, `sc_ruins`. Each row made on Pyrelands' own fire is void for the code that left. |

## Offline simulation: yes or no, and why

**Yes, on Ignition's kernels.** The Pyrelands burn kernel and its offline rows leave with the handoff. Pyrelands'
declarations (prevailing bearing, fire clock, ash sources, weather smoke, grass heights, fire sources) run as fixtures
against Ignition's shipped kernel code on a fake map and clock: the Burn's edge at every wind angle and in calm, ash
from a fall and from a fire into one store, burial depth against grass height, one lung dose under a bank and a plume.
The fertility and fresh-burn models that stay in Pyrelands keep their offline tests and read a fake burn record.

**No**, for the looks and for the doubled-effect census: the game shows them.

## Pictures to draw

None in Pyrelands. The smoke banks and the storm sheets are Ignition's pictures. The approved ash texture goes to
Ignition as the starting point for its ash.

Early look: none of Pyrelands' own. Ignition 0.2.0's early look is staged on Pyrelands grass.

## Not in this version

- A field burned on purpose (your words, above).
- Animals that read the fire in new ways.
- The Deep Desert Tribes, the Struck Glass rite, caravan warmth, rain that fills moats and tanks: as before.

## Entries of the earlier page, with what became of each

### Problems

### The Burn starts upwind

- **IN (bar `burn_comes_from_upwind`; Ignition chooses the edge, Pyrelands declares its fire clock and sends the letter)** A player who gets “The Burn is coming” can look upwind and see the front come in. It uses Ignition's wind at ignition and starts in burnable grass near the upwind edge. If that edge lacks a safe ignition site, the event waits. In calm air, it can use any edge with fuel. The letter points to the fire that actually took. Medium. The starting edge, fuel, and warning must agree at every wind angle. Needs Ignition's Wind and MovingFire contracts. Take it because the owner watched the front go out on arrival. [Walk finding](README.md#L130)

  > It appeared at the edge of the map correctly. But it immediately was extinguished because the wind was blowing against it. So the Burn event needs to read the wind and have it approach from upwind or else it's a non-event, as a next version issue.

  `TryFindOrigin` can pick grass anywhere on the map. `IgniteLine` already turns the line across the wind. Apply the edge rule to the scheduled Burn. [PyrelandsFireFront.cs](../../../../../src/RimMandrake/Pyrelands/Source/PyrelandsFireFront.cs)

### Firefoam sprayer

- **TO IGNITION 0.2.0, with the sprayer** An automatic foam shot stops during aim when the player turns automatic foam off. Manual use still works. Small. Cancel the pending automatic shot through the sprayer's aim rule. Needs no other mod. The setting currently stops new casts and can leave a cast in progress. [Polish](../polish.md#L84)
- **TO IGNITION 0.2.0, with the sprayer** Keep a sleeping pawn from firing the automatic sprayer. Address the nearby code and settings nits when changing the automatic shot. Small. The current gate checks downed pawns and misses sleep. Needs no other mod. [Polish](../polish.md#L59)
- **TO IGNITION 0.2.0, with the sprayer** Tell the player that a shield belt blocks the sprayer. Its description omits the rule. Small. This needs text and the existing game rule. [Polish](../polish.md#L58)
- **DROPPED** A pawn can still step off a burning cell during a cooldown. This is the intended fire safety rule. [Polish](../polish.md#L57)

### The furnace-beast size setting

- **IN** Mod Settings says that changing giant size on restart also changes existing furnace-beasts. Small. Correct the text to match the shared animal definition. Needs no other mod. The current tooltip promises that existing beasts keep their size. [Polish](../polish.md#L82)

### Roofed grass that wilts and leaves dead grass

- **DROPPED** The old wilt redesign is complete. The grass now wilts and leaves dead grass. The owner saw it at his walk. [Old block](README.md#L35) [Filing](README.md#L38) [Earlier sort](README.md#L40) [Wither code](../../../../../src/RimMandrake/Pyrelands/Source/CompWithersUnderRoof.cs)
- **DROPPED** The old roofed grass exception is fixed. The wither now queues death outside the plant's own tick. [Old problem](README.md#L42) [Filing](README.md#L45) [Earlier sort](README.md#L47) [Wither code](../../../../../src/RimMandrake/Pyrelands/Source/CompWithersUnderRoof.cs)

> the grass just suddenly all dies at the same time. Kinda weird. And it doesn't turn into dead grass, just... barren nothing. You can't see grass health, so it was quite abrupt.

> But for this version, that's a pass.

### Divergent changes (earlier page)

### Smoke you can see and avoid

- **IN as a handoff (Pyrelands' weather declares, Ignition draws the banks and gives the one lung condition; bar `pyre_smoke_weather_chokes` restated)** Smoke banks move across the screen during Choking smoke. A closed clean room shelters colonists from that smoke, and a gas mask helps. Outdoor grass fires show Ignition's plumes leaning with the wind. The ground under thick smoke shows where a colonist can gain smoke in the lungs. Take this because the walked build applied smoke in the lungs without a visible warning. [Walk finding and RIMMANDRAKE_CENSUS_SMOKE_EVERY_PLACE_BEFORE_ENTITY_DESIGN](README.md#L133)

  > the next version must richly engage smoke. We need it all over. Tar in FlowWorks needs to produce smoke when it burns. Terrain fires should as well, with smoke plumes you don't want to breathe. Ambient smoke enters the screen during events like Choking smoke. So smoke as an entity needs to enter the game. I suspect it's all part of FlowWorks myself

  Ignition's shared air draws the banks and drives the one lung condition; Pyrelands declares Choking smoke as weather smoke and removes its own `RM_FE_SmokeChoke` condition. [Smoke census](../../../../specs/2026-11-29-smoke-entity/census.md)
- **DROPPED** Building the original Choking smoke weather is complete. The weather rolls and applies its dose in the passed version. The visible smoke block above gives it a new look. [Old block](README.md#L21) [RIMMANDRAKE_BUILD_PYRE_SMOKE_WEATHER_ONLY_LONGSHADE_HAS_ONE](README.md#L23) [Deferral](README.md#L24) [Earlier sort](README.md#L26) [Weather definition](../../../../../src/RimMandrake/Pyrelands/Defs/WeatherDefs/Smoke.xml)

> the choking smoke that sometimes comes as its own weather

### An ash storm that buries the yard

- **TO IGNITION 0.2.0, part two (Pyrelands' Ash fall weather declares its ash)** Wind drives thick ash across the map. Ash builds deep enough to cover paths and bury loose supplies outdoors. A mound marks buried supplies, and sweeping uncovers them. Roofed ground stays clear of falling ash. Medium. Built on Ignition's ash layer and Moving Dunes' buried cache. Take it because the owner asked to see the land disappear under ash. [Walk finding](README.md#L140)

  > Next version I'd also like to watch an ash storm bury everything like snow.

  Ignition's ash layer holds the depth, sweeping, black-rain washout and plant burial (`grass_still_seen_under_ash` stays true for ordinary ash; under his 2026-12-01 ruling `HIS-3`, *"3) Yes, it BEGINS to bury plants like water. Only very small plants get covered, or very deep ash."*). Moving Dunes' buried cache holds loose supplies under Ignition's ash layer. [Smoke and ash study](../../../../specs/2026-11-29-smoke-entity/census.md#7-the-ash-storm) [Buried cache](../../../../../src/RimMandrake/MovingDunes/Source/Thing_BuriedCache.cs)

### Shared fire, smoke, and ash

- **IN: this is the handoff of 0.3.0** Ignition gives the player the same wind, fire, smoke, and ash rules wherever their sources exist. Every vanilla fire responds to wind and produces smoke. Ignition 0.1.0 passed, and Ignition 0.2.0 part one receives what leaves here. [Ignition ruling and boundary](../../../../pre_design_concepts/ignition.md)

  > Agreed, nothing leaves Pyrelands until there's a sound home to leave TO with its own infrastructure (and to inherit its testing bars, etc.).

  | Mechanic that moved in this handoff | Home from 0.3.0 |
  | --- | --- |
  | Wind-driven ground fire, fuel, ignition, carry and flank spread, and ember handling | Ignition owns the common fire and wind rules. |
  | Front tracking, burn history, and fire attribution | Ignition owns the common reads. Pyrelands declares its fire clock and the odds of a standing burn. |
  | Fire sense, the automatic firefoam path, and the firefoam sprayer | Ignition owns the common fire responses and the sprayer (card, 2026-12-05: "Foam to Ignition, soil stays"). FlowWorks keeps liquid delivery. |
  | Choking smoke dose, smoke in the lungs, plumes, and smoke drawing | Ignition owns the shared air, exposure, and drawing. Pyrelands declares the smoke weather and its source. |
  | Loose ash from fire and weather, ash buildup, drift, cover, dust, clearing, and rain wash | Ignition owns the ash rules and drawing. Pyrelands declares its ash weather and black rain. |
  | Fresh-burn soil bonus | Stays in Pyrelands (card, 2026-12-05: "Foam to Ignition, soil stays"); reads Ignition's burn record. Pyrelands keeps deep ash terrain and its watered fertility. |

  Pyrelands keeps its grass, scorch-fruit, animals, terrain, weather definitions and odds, and map generation. Its animals and scorch-fruit later read Ignition's fire signals. Moving Dunes keeps its burial engine. Creature Behaviors keeps tracks. Move the approved pictures with their code. Preserve saved names and state. Carry each moved bar and test into Ignition. Run a joint walk for the experiences the move touches. [Ownership by mechanic](../../../../specs/2026-11-29-ignition-exploration/ignition_boundary_table.md)

- **LATER** Burning tar gives off choking smoke. Large. FlowWorks owns the liquid fire and will require Ignition for the shared air. The tossed flame also moves to Ignition under the owner's ruling. Wait for their versions. [Ignition ruling](../../../../pre_design_concepts/ignition.md)

### Water, rites, and travel

- **LATER** Heavy rain fills open tanks and dug moats. Medium in FlowWorks. It needs FlowWorks to collect rain and move the water. Black rain already counts as rain. The owner gave rain collection to FlowWorks. [Old block](README.md#L14) [RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY](README.md#L16) [Deferral](README.md#L17) [Earlier sort](README.md#L19)

  > a rare chance to fill your moat against the fire and fill your water tanks

  > Filling a moat is soundly a flowworks ticket not a pyrelands ticket. It should fill precisely the same as any heavy rain so there’s no special pyrelands code except to make sure they black rain is treated as rain in terms of making ground water and that the biomes are configured correctly for ground water level and porosity and other parameters like evaporation. Still all flowworks.

  [His scope answer](scope_proposal_0.2.0.md)
- **LATER** The Deep Desert Tribes can visit, harvest, defend fruit, trade, and take their share. Large. Their own mod needs a faction design and a walk. Their live Fire clock check waits with them. [His scope answer](../VERSION.json)

  > We are not ready to do faction work yet. The tribes sleep until we start faction work much later.

  > But then the Deep Tribes come: learning to watch rather than confront. Offer trade and leave them their share, and you'll be ok.

  [His trade words](scope_proposal_0.2.0.md)
- **LATER** A colonist can perform the Struck Glass rite. Medium. It needs the Rites mod to restore the cut rite. Wait with the other rites of the Nine. [Previous scope](scope_proposal_0.2.0.md)

  > Struck Glass. Make a ~ring of the lightning glass, and then during any lightning storm step on them violently to break them.

- **LATER** A colonist can burn a field for the fresh-burn soil bonus. Medium. It needs a burn order and a way to hold the edge. Wait for that design. His words on the card of 2026-12-05: "we are NOT going to be burning a field intentionally for farming at this time. That is not part of this build." [Previous scope](scope_proposal_0.2.0.md)
- **LATER** A furnace-beast keeps a caravan warm. Large. It needs a world-map warmth rule. Keep the owner's deferral. [Previous scope](scope_proposal_0.2.0.md)

> Keep all three later

- **DROPPED** The cut firebreak floor, lightning breakers, and fulgurite stay cut. The current cut check guards that decision. [Previous scope](scope_proposal_0.2.0.md) [Current test table](../test_table.md)

> Drop both

### Work that adds no bar (earlier page)

### Fire that grows in the wind

- **DROPPED as Pyrelands tuning** A player sees a small fire gain ground downwind through dry standing grass. The fire on Pyrelands grass is Ignition's now, and it was measured about four times faster than the Pyrelands fire that he called lethargic (2026-12-05). The Pyrelands pace code leaves with the handoff, so there is nothing of Pyrelands to tune. The joint walk judges the fire. [Walk finding](README.md#L126)

  > the fire is still lethargic and unimpressive. It burns out rather than growing, as though the grass is not very flammable. That's a polish adjustment and does not fail this run, it is a polish item. The note would be that fire should expand rather than contract on its own in the direction of the wind.

  Spent fuel, bare or paved ground, and firefighting stop the line. Black rain can put it out. Keep the existing checks on direction and width. Read the growth of a small unmanaged fire on a fresh map. This tunes the existing fire bar. [Current fire bar and tests](../test_table.md)
- **DROPPED** The old faster-fire build already shipped. The proposed wind tuning above follows the new walk. [Old block](README.md#L28) [Filing](README.md#L31) [Earlier sort](README.md#L33)

> The fire barely catches, to be honest. I had expected faster spread.

> Yes, slow fire is a pass for this version, next version puts more aggressive fire.

### Storm and fire checks

These small checks use the existing ash and fire scenes. They add no feature or mod dependency.

- **IN** In the first game visit, run `P_mapgen_log`, `sc_grass_seen_under_ash`, and `sc_smoke_weather_chokes`. Small. Reuse short checks on the Pyrelands list with the walked ash-cover fix. Record the map generation log and check grass and smoke again. [Walk follow-up](README.md#L142) [Walked build](../passes/0.2.0.json)
- **DROPPED** Black rain already has a matched clear-sky ash control. The current sky check reloads the site for each patch and compares the wash. [RIMMANDRAKE_SHARPEN_BLACK_RAIN_CONTROL_AGAINST_DRY_ASH_WEAR](../polish.md#L5)
- **IN** A failed ash placement should leave the rain check unmeasured. `wash_verdict` still treats missing rain-side ash as a failed wash. Check staging before reading the wash. [Polish](../polish.md#L96)
- **IN** Check the richer shore ring on a site with a pond. Read the ground along the shore. Show the check fail when the ring is missing. [Polish](../polish.md#L52)
- **IN** Check that the Burn's off control reads every setting before changing it. Stop if the read fails. The present restore can put back a false value. [Polish](../polish.md#L101)
- **IN** Check for complete thing lists in the short fire and ash scenes. A truncated read currently can lower their counts. [Polish](../polish.md#L105)
- **DROPPED** The old opening-front probe depends on a retired save. The scheduled Burn gets its own short test. [Polish](../polish.md#L40)
- **DROPPED** The old ash ground scene uses sky glow for a change drawn in sky colour. Keep the short fire dust and pond checks. [Polish](../polish.md#L34)
- **DROPPED** The test sky starts clear by design. The sky scenes force the weather they read. [Polish](../polish.md#L69)
- **DROPPED** The vanilla rain control already has a same-site replacement with Pyrelands switched off. [Polish](../polish.md#L47)
- **DROPPED** The ordinary rain name list has a live check in `sc_no_rain`. Keep that check. [Polish](../polish.md#L62)
- **DROPPED** The old wind fault note already points to live callers. Keep the current short wind scenes. [Polish](../polish.md#L27)
- **DROPPED** The old wind caller ticket duplicates the live checks. Test changed code through the new Burn scene. [Polish](../polish.md#L63)
- **DROPPED** A stray attached fire in the old probe can only spoil its off control. The fire journal now identifies stray igniters. [Polish](../polish.md#L49)
- **DROPPED** The old smoulder-size mismatch had no observed effect on the burn. Check the changed fire against the shipped code. [Polish](../polish.md#L50)
- **DROPPED** (the tuned Pyrelands fire code leaves with the handoff) Include diagonal flanks, reloads, and the warning cone when tuning fire. Compare rain calls after tuning. The old note names live and model edges. [Polish](../polish.md#L72)
- **DROPPED** (the burn kernel and the carry leave with the handoff) Fix the stale fire carry comment and duplicate kernel summaries in the fire files touched by the tuning. [Polish](../polish.md#L73)
- **IN** Update the boot line to describe the current fire carry. It still says a fire lights one cell. [Polish](../polish.md#L74)
- **IN** Fix the gate-off probe text when touching the fire kernel. The roster toggle no longer controls mechanics. [Polish](../polish.md#L107)
- **DROPPED** The probe's missing `stamps` comment does not affect readers. They read keys by name. [Polish](../polish.md#L106)

### Grass, soil, and field checks

The fertility slider is a small settings change. The checks here use the existing grass and soil scenes.

- **LATER** Tune how green the old scar looks if play shows slow recovery. The existing growth bar passed. The owner also saw the growth pass. [RIMMANDRAKE_TUNE_PYRE_REGREEN_TOWARD_NEARLY_ALL_GREEN](../polish.md#L12)

  > A week-old scar is about 60% green, inside his card thresholds; nearly-all-green is playtest tuning

  [Original advisory as filed](../polish.md)
- **IN** Keep the watered-ash slider at or above the dry setting. The settings screen still allows the reverse. Small. Keep the existing fertility cap and explain it if the player reaches it. Needs no other mod. [Polish](../polish.md#L56)
- **LATER** Read the fresh-burn control pad before its long run. The current check can waste a visit when staging fails. Take it when that soil check next runs. [Polish](../polish.md#L85)
- **LATER** Validate the fresh-burn bonus probe value before deciding whether it has faded. Take it when the bonus scene next runs. [Polish](../polish.md#L99)
- **LATER** Treat a missing wet-roots inspect read as unmeasured. Take it with the wet-roots scene. [Polish](../polish.md#L100)
- **DROPPED** The old fertility probe note names polluted and built-over cells outside its staging. The soil bar has its own controls. [Polish](../polish.md#L64)
- **DROPPED** A natural-water burst belongs to Explosive Growth. Its burst code owns that trigger. [Polish](../polish.md#L83)
- **DROPPED** The old roofed grass test is out of the table. The wither scene now checks the visible change. [Polish](../polish.md#L35)
- **DROPPED** The unverified roof and grass staging is in the retired `roof_withers` scene. Use `sc_roofed_grass_declines`. [Polish](../polish.md#L104)
- **LATER** Check wither pictures for prefix names if the grass art changes. Current names avoid the collision. [Polish](../polish.md#L89)
- **LATER** Check canvas margins when the wither generator next changes. The existing edge touch shows no measured defect in play. [Polish](../polish.md#L90)
- **LATER** The duplicate Quickgrass picture is part of the art the owner kept. Replacing it needs his choice when that art comes up. [Polish](../polish.md#L91)

### Fire-hawks, herds, and the furnace-beast

These animal checks are small. Each can use the existing scene for that animal.

- **LATER** Check that a fire-hawk chooses the larger reachable fuel patch. `sc_firehawk` still reads the carry. Take it when the hawk changes. [RIMMANDRAKE_TEST_FIREHAWK_PICKS_LARGEST_FUEL](../polish.md#L18)
- **LATER** Let a fire-hawk choose an unfoamed edge within a patch. The present search can reject a patch after checking its best cell. Medium. It needs the hawk's search and a foam control. Wait for a hawk pass. [Polish](../polish.md#L78)
- **LATER** Check that a dropped ember lights its target. The job records whether it lit. The scene still needs to use that read. [Polish](../polish.md#L79)
- **LATER** Let a wild ullai get its own follow-burn job in the herd check. The scene sends that job directly. Wait for herd work. [Polish](../polish.md#L80)
- **LATER** Read the furnace-beast's warmth sign through the colonist's inspect pane. The present scene calls the sign helper. Wait for furnace work. [Polish](../polish.md#L81)
- **LATER** Add the existing burrow order test as support when the ashwallow test table next changes. The planned caller check can also test dive priority. [Polish](../polish.md#L55)
- **LATER** Check the optional Huge Things guard when touching the furnace definitions. The guard is correct and the test omits its ID. [Polish](../polish.md#L71)
- **DROPPED** Keep the ullai art the owner approved. The art record asks for no change. [Polish](../polish.md#L86)

> They should not be brought up again.

- **DROPPED** The rubble appearance came from the game's zoomed-out silhouettes. A closer walk image already shows the animal. [Polish](../polish.md#L60)
- **DROPPED** The herd scene already reads movement by position. The old empty capture decides no bar. [Polish](../polish.md#L70)
- **DROPPED** The anchorless herd already avoids live fire by its path rule. The existing herd check passed. [Polish](../polish.md#L67)
- **DROPPED** Use the settings sweep for the giant switch. The removed live control read a private method. [Polish](../polish.md#L44)
- **DROPPED** The old giant scene lost its control. The furnace and ullai scenes now decide the relevant bars. [Polish](../polish.md#L39)
- **DROPPED** The old bed comparison lost its muffalo. Run the existing warmth scene for warmth. [Polish](../polish.md#L37)
- **DROPPED** The old hide bank scene decides no bar and lacks a usable control. [Polish](../polish.md#L38)
- **DROPPED** The refused cooking bill affects the retired hide bank scene. [Polish](../polish.md#L103)
- **DROPPED** The old herd thirst check left the table. Its gate-off map lacks its read tool. [Polish](../polish.md#L36)
- **DROPPED** A missing animal can spoil the retired walk thirst row. The current short walk omits it. [Polish](../polish.md#L98)

### Flamefang venom check

- **IN** Repair the venom scene before it next decides a bar. Medium. Its wait can count a second bite as a venom death. Keep the biter away after the bite. Read the cause of death. Start the tend clock when the venom condition shows treatment. Name the biter's job when a bite never lands. Needs the existing game test tools. Prove the death read offline, then run the short scene and its wrong-patient control. [RIMMANDRAKE_REPAIR_PYRE_VENOM_SCENE_MISREADS_DEATH_AND_TEND](tickets.md#L5)
- **IN** Fold the old wait-out death finding into that repair. Mark a proven venom death as a failure and an unrelated death as unmeasured. [Polish](../polish.md#L51)
- **DROPPED** The venom dose test already holds the shipped reading. A change to bite power can measure a fresh dose then. [Polish](../polish.md#L53)
- **DROPPED** The removed immunity control adds no claim to the shorter scene. The scene reads the venom condition and dose. [Polish](../polish.md#L45)

### Short scenes and old records

These small changes keep the current short scenes useful. Any game check uses the existing Pyrelands mod list.

- **TO IGNITION 0.2.0, with fire sense** Eat-before-fire-duty still needs a fire-capable test colonist. Check the work priority read. Prove the assertion in the short fire-sense scene. [Polish](../polish.md#L97)
- **LATER** Give the active fire-sense scene its own clean log read when that scene changes. The startup log is a separate check. [Polish](../polish.md#L76)
- **IN for burrow priority; the hunger and step-away checks go TO IGNITION 0.2.0 with fire sense** Finish the specified caller checks for hunger, stepping away from fire, and burrow priority. Their scripts are absent. Small. Use the existing real-types pilot and run the changed caller paths. The wet-roots and furnace heat-cap checks can wait with those mechanics. [Caller checks](README.md#L63) [Pilot decision](README.md#L71) [Earlier sort](README.md#L73)
- **LATER** Retire the old season walk chain and its bed test when cleaning the test file. They no longer decide a bar. [Polish](../polish.md#L75)
- **DROPPED** The season walk now names the small list. Its old duration hint decides no bar. Keep the short scenes. [Polish](../polish.md#L77) [Recorded cut](../bars.md)
- **DROPPED** An unread bed-fire list is a flaw in the retired walk row. No current bar uses that row. [Polish](../polish.md#L102)
- **DROPPED** The full-list test already left the table. Integration will decide full-list testing. [Polish](../polish.md#L88)
- **LATER** Group short checks that can share a site when a new runner needs it. Shared weather and letter state must stay independent. [Polish](../polish.md#L87)
- **LATER** The old review script still has paved stations. Clean them up if that script is used again. [Polish](../polish.md#L68)
- **DROPPED** Removed controls already have deciders or cannot stage on this list. Keep the last sound check for each claim. [Polish](../polish.md#L41)
- **DROPPED** The population scene counts its own animals. The plant allowlist has its own offline test. [Polish](../polish.md#L42)
- **DROPPED** The check for unpainted vanilla ruins adds no claim. The Pyrelands ruins check reads the scorch paint. [Polish](../polish.md#L43)
- **DROPPED** The herd and ash gate-off controls belong to scenes that left the table. [Polish](../polish.md#L46)
- **DROPPED** The removed captures had no subject. The definitions and the map scenes already have their own reads. [Polish](../polish.md#L48)
- **LATER** A missing ruins reading should be unmeasured. Fix that reading when touching the ruins check. [Polish](../polish.md#L95)
- **DROPPED** The current About text makes no world placement promise. The word-list note describes a possible future text change. [Polish](../polish.md#L28)
- **DROPPED** Dead firebreak constants alone give the player nothing. Keep the test of definitions, text, and settings. [Polish](../polish.md#L54)
- **DROPPED** The old four-fault item leaves only dead constants outside the cut check. They do not restore a feature. [Polish](../polish.md#L65)
- **DROPPED** The conversion removed the donor grasslands biome gate. The shared gate reads Mod enabled. [Polish](../polish.md#L66)
- **DROPPED** Pyrelands already received covered status under the calibrated brief. [Old coverage block](README.md#L7) [Owner card](README.md#L10) [Earlier sort](README.md#L12)
- **LATER** The Flea warning has no confirmed caller in Pyrelands. Trace it only if it returns on the small list. The FlowWorks swim read remains a candidate. [Old warning](README.md#L49) [Filing](README.md#L52) [Earlier sort](README.md#L54)
- **DROPPED** CrackedLands guards the optional framework. The Jawa budget belongs to UtinniPatches. The current small-list startup check passed. [Old startup block](README.md#L56) [Filing](README.md#L59) [Earlier sort](README.md#L61) [Game visit summary](../in_game/visit_1/SUMMARY.md)
- **DROPPED** The earlier proposal summary is a record of the decision before that version opened. [Proposal history](README.md#L75)
- **DROPPED** The opening summary records the owner's prior scope. The passed work stays in the pass record. [Opening history](README.md#L95)
- **DROPPED** The live verdict is a record. The walk findings each have a recommendation above. [Walk history](README.md#L120)

> The core mechanics are all a pass. There is polishing needed on tunable parameters and visual effects. That should not hold up this mod's advancement.

### Other tickets that name Pyrelands

The open home report shows no `mod:Pyrelands` rows. The folded ledger also holds mod work that the report excludes. These recommendations use the ticket title and its current code or design. The IDs identify the tickets for the Conductor.

- **IN** The richer shore ring gets the pond check above. The shore generator still places rich soil. The ash ground bar still names it. `RIMMANDRAKE_STAGE_PYRE_POND_SO_SHORE_RING_CLAUSE_GETS_A_READING`
- **LATER** The Tribes trade and leave with their share. This needs their own economy design when faction work starts. `RIMMANDRAKE_BUILD_DEEP_TRIBES_TRADE_CODE_SAYS_NO_TRADE`
- **LATER** The Fire clock's Tribes check waits for their mod. The raid and harvest callers already read the switch. `FIRE_CLOCK_FIX_RAIDS_IGNORE_THE_SWITCH`
- **LATER** The rite harvest capacity and safe route check waits for faction work. The old fix has a built ledger state. `RITE_HARVEST_FIX_PICKS_PAST_FULL`
- **LATER** The Struck Glass rite waits with the rites of the Nine. The record defers it. `PYRELANDS_STRUCK_GLASS_RITE_BUILD_1`
- **LATER** The player can see steam over rivers once FlowWorks proves its built effect. Medium to prove and tune across the water and sky. The Pyrelands site check waits for that proof. `RIVER_STEAM_ANIMATION_1` and `RIVER_STEAM_BUILD_PYRELANDS_SWEEP_SITE`

  > could we add animated steam rising from the river? That is an amazing idea, file a ticket on that alone!

  [His steam words](scope_proposal_0.2.0.md)
- **DROPPED** Wind fire shared by all biomes belongs to Ignition under the new ruling. The old Baroque Biomes design ticket has the wrong home. `RIMMANDRAKE_GENERALIZE_WIND_FIRE_ALL_BAROQUE_BIOMES_NEXT_VERSION`
- **DROPPED** The feather has its own picture and the owner passed it. `RIMMANDRAKE_JUDGE_PYRE_POST_SHEET_ART_CRESTFEATHER_A_HORN`
- **DROPPED** The grasses now show through ordinary ash. The owner saw them on the fixed build. `RIMMANDRAKE_SHOW_PYRE_GRASS_UNDER_ASH_COVER_COUNTED_UNSEEN`
- **DROPPED** The Gizka sheet display needs the art sheet tools and the animal's own art home. It adds no Pyrelands feature. `GIZKA_SHEET_FIX_ALTERNATE_SHOWN_AS_RENDER`
- **DROPPED** The other biomes' definition names are separate work. The ticket cites Pyrelands as a precedent. `BIOME_DEFNAME_MIGRATION_WAVE_1`
- **DROPPED** Acceptance visit six belongs to the passed version. The pass record replaces that old launch. `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_SIX`
- **DROPPED** The original locked build and proof are complete. The current version passed. `RIMMANDRAKE_FINISH_PYRELANDS_AGAINST_TREE_FURNACE_GREW_TO_NINE`
- **DROPPED** The old full-list long run belongs to integration. Keep the current short Pyrelands scenes. `RIMMANDRAKE_READ_PYRE_LONG_RUN_FOUR_OWED_ZHAKKA_FIRST`
- **DROPPED** The shared clone incident belongs to launcher work. It adds no Pyrelands feature. `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE`
- **DROPPED** A stale Designer stage belongs to the pipeline. It adds no Pyrelands feature. `RIMMANDRAKE_GUARD_DESIGNER_STAGE_ADVANCE_LOST_TO_A_STALE_OPEN`
- **DROPPED** The owner hold on the road back belongs to the pipeline. The ullai art has his approval. `RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD`
- **DROPPED** The deploy launch's memory limit belongs to the pipeline. It adds no Pyrelands feature. `RIMMANDRAKE_SHRINK_TICK_DEPLOY_PLAN_PEAK_HIT_ONE_GIG`
- **DROPPED** The watered tree burst belongs to Explosive Growth. It reads water and growth there. `TREE_BURST_BUILD_LITRES_BUY_YEARS`
