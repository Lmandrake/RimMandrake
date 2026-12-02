# Ignition: Fire & Air — first-version scope menu

Updated 2026-12-01, Pacific time. Pick any additions from the menu after the dependency floor and the rulings you've
already made.

## The floor

These are the pieces other mods need from Ignition. **Blocked** means the named change needs the piece. **Better with**
means the change can work without it. **Handoff** means a passed feature needs a proven replacement before it moves.
A contract is a shared rule, a read, or a notice between mods. The mod that acts owns the contract. The mod that owns
a source declares what it supplies.

### Explosive Knockback

| Need and status | What you see | Ignition contract | Evidence |
| --- | --- | --- | --- |
| Blocked · Air path and fuel or gas flash | A wide patch of fuel or gas catches and the visible push reaches past the fire. Open doorways let it through with less force. Closed doors and walls shelter people and goods. | Air wave supplies open-air paths and the cells and strength of a flash or ignition together. The push, throws and short blast show belong to Explosive Knockback. | [Knockback scope, lines 52–62](../../concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md#L52), [census](../2026-12-01-ignition-absorb-census/census.tsv) C007–C009, C036, D015–D016. |
| Blocked · Blast smoke and lingering air | After the flash, real smoke drifts in the wind and lingers where the blast leaves it. Its visible reach tells pawns where to steer clear. | Air wave receives the blast notice. Smoke source supplies the smoke, wind carries it, and breathing harm governs exposure. | [Knockback scope, lines 5–11, 58, 115–117](../../concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md#L5), [census](../2026-12-01-ignition-absorb-census/census.tsv) C001, D015–D016, HIS-4. |
| Blocked · Ignition after a hot blast | A hot explosion washes over things that can burn and leaves new fires in its path. | Air wave carries the blast notice. Ignition law decides what catches. | [Knockback scope, lines 7–11 and 58](../../concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md#L7), [census](../2026-12-01-ignition-absorb-census/census.tsv) D015–D016, HIS-4. |
| Handoff · Soot, optional for basic knockback | Soot darkens buildings, floors and pawns after an appropriate blast. With Ignition absent, Explosive Knockback plays without soot. | Ash and burn provides the soot rule and owns its deposits. | [Knockback scope, lines 5–11 and 115–117](../../concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md#L5), [census](../2026-12-01-ignition-absorb-census/census.tsv) C004–C005, X002–X003, HIS-2. |
| Better with · Wind on the burst of dust | Kicked-up dust leans the same way as smoke. The wave can still push with the wind read absent. | Wind supplies current direction and strength. | [Census, Explosive Knockback two-way contract](../2026-12-01-ignition-absorb-census/one_page.md#3-explosive-knockback--whole-audit), [rows](../2026-12-01-ignition-absorb-census/census.tsv) C001–C003. |

The full moat wave also needs FlowWorks to report which cells catch together, when, and with which fuel. FlowWorks
keeps the liquid fire. For the gas case, the scope names Cauldron's existing vent-gas source. A common flash notice
can serve that case while Cauldron's engine stays in place (**INFERRED** integration order). [Knockback scope, lines
28–30 and 52–62](../../concepts/ExplosiveKnockback/version/next_version/scope_proposal_0.3.0.md#L52).

### Pyrelands

| Need and status | What you see | Ignition contract | Evidence |
| --- | --- | --- | --- |
| Blocked · The Burn arrives from upwind | The Burn starts in burnable grass at the upwind edge and comes toward you. It waits if that edge lacks a safe site. In calm, any edge with fuel can serve. Its notice points to the fire that took. | Wind supplies the bearing at ignition. Ignition law starts the fire. Ash and burn exposes the active front. Pyrelands declares its fire clock and standing-burn odds. | [Pyrelands scope, lines 32–38 and 87–96](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L32), [census](../2026-12-01-ignition-absorb-census/census.tsv) C011, C013, X020, D029. |
| Blocked · Grass fire grows with the wind | A small fire runs through dry grass downwind, creeps upwind and moves more slowly at the flanks. Spent fuel, bare ground, wet ground and firefighting give the crew ways to stop it. | Wind drives the moving fire edge. Ignition law carries fuel and spread conditions. Ash and burn exposes the front. | [Pyrelands scope, lines 131–137](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L131), [census](../2026-12-01-ignition-absorb-census/census.tsv) C011–C013, C015, X015, D029. |
| Blocked · Grass-fire plume | Nearby fires feed a rising plume that leans in the wind and shows where a pawn can cough or choke. Pawns scatter from terrible plumes, and a gas mask matters. | Smoke source and wind drive visible plumes. Breathing harm reads the same smoke, lets exposure fall in clean air and reads mask protection. | [Pyrelands scope, lines 62–68](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L62), [census](../2026-12-01-ignition-absorb-census/census.tsv) C014, C026, X007, X019, D029. |
| Blocked · Choking smoke weather | Banks sweep across the open map with the wind. Roofed shelter with clean air reads clear. The weather and grass plumes share one smoke-in-the-lungs effect. | Smoke source accepts the weather. Wind carries it. Breathing harm and air wave handle exposure and openings. | [Pyrelands scope, lines 62–69](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L62), [census](../2026-12-01-ignition-absorb-census/census.tsv) C014, X006–X007, D029. |
| Blocked · Ash storm and recovery | Wind drives ash onto exposed paths. Deep ash slows travel and a mound marks buried supplies. Sweeping returns them. Rain washes ash away. Ordinary ash leaves grass visible. | The wind and ash contracts drive the storm. Moving Dunes keeps loose-item burial and recovery. Its connection to the ash depth and drawing is open. | [Pyrelands scope, lines 73–79](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L73), [census](../2026-12-01-ignition-absorb-census/census.tsv) C015, C018–C021, C023, C061, X008–X010, X015, D029, D034, HIS-3. |
| Handoff · Burn memory and living readers | Ash stays on burnt ground and fresh burns help the soil. Scorch-fruit and the local animals can still respond to fire. Existing fire-hawks and furnace-beasts can still light things, and the cause of a fire remains known. | Ash and burn exposes front, burn history and cause, and supplies fresh-burn effects. Ignition law accepts the existing creature sources. Pyrelands keeps its flora, fauna, terrain and watered deep-ash fertility. | [Pyrelands scope, lines 87–96](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L87), [census](../2026-12-01-ignition-absorb-census/census.tsv) C011, C019, C022, C028–C034, X018, D036. |
| Handoff · Fire sense and foam | Colonists step away from fire and can use their firefoam sprayer along a firefighting path. | Ignition law supplies the fire response and foam interaction. Breathing harm covers smoke avoidance. | [Pyrelands scope, lines 40–45 and 87–96](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L87), [census](../2026-12-01-ignition-absorb-census/census.tsv) C026–C027, X013, X019. |

The Pyrelands proposal puts the ash storm in its recommended 0.3.0 package and the owner moved that work to Ignition.
The census suggests a later ash storm. **INFERRED** from the more specific scope, the storm is part of the floor
for that proposed 0.3.0 experience. Existing code,
approved looks, save state and the tests for what moves stay with the passed version until Ignition is a sound home
and the handoff is scoped. [Pyrelands scope, lines 3–24 and 81–96](../../concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md#L3),
[census, first-version and later lists](../2026-12-01-ignition-absorb-census/one_page.md#6-input-for-the-designer-what-ignition-v1-needs-vs-what-waits).

### FlowWorks

The locked 0.2.0 has no Ignition dependency. These needs apply to the later handoff and upgrades. [FlowWorks next-version list, line 756](../../concepts/FlowWorks/version/next_version/README.md#L754).

| Need and status | What you see | Ignition contract | Evidence |
| --- | --- | --- | --- |
| Blocked · Fountain wind upgrade | Jets bend and spray flies downwind. In a gale you see the strength of the wind in the spray. The 0.2.0 fountain can ship before that upgrade. | Wind supplies current direction and strength. Smoke source can take emissions for the later burning look. | [FlowWorks next-version list, lines 530–563 and 781](../../concepts/FlowWorks/version/next_version/README.md#L530), [census](../2026-12-01-ignition-absorb-census/census.tsv) C041, D019. |
| Handoff · Toss a flame and light a spill | A pawn tosses a burning rag with a cinder and smoke trail. It lights fuel that can catch, including eligible spills from a hose or outlet. FlowWorks will require Ignition at the handoff. | Ignition law owns the order and landing. FlowWorks declares its liquid fuel and keeps the liquid front. | [FlowWorks next-version list, lines 756, 780–784](../../concepts/FlowWorks/version/next_version/README.md#L776), [census](../2026-12-01-ignition-absorb-census/census.tsv) C038–C039, D021, [November rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30). |
| Blocked · Tar smoke and shared air | Burning tar sends choking black smoke downwind and into openings. A sealed room gives shelter from outside smoke. | Smoke source receives burning-liquid reports and their smoke kinds. Wind, air wave, and breathing harm move smoke and decide exposure. | [FlowWorks next-version list, line 773](../../concepts/FlowWorks/version/next_version/README.md#L772), [census](../2026-12-01-ignition-absorb-census/census.tsv) C035, C037, X085, D011–D012, D020, D023. |
| Blocked · Fire under a deck | Fire under a bridge reads at its real depth. Smoke can rise through a grate and is obstructed by a solid deck. | Ignition law and smoke source/air wave use FlowWorks' deck and depth information (**INFERRED** contract mapping for the draw change). | [FlowWorks next-version list, line 780](../../concepts/FlowWorks/version/next_version/README.md#L780), [census](../2026-12-01-ignition-absorb-census/census.tsv) C051, D022. |
| Better with · Sprays, coatings and venting | Buckets, hoses and sprinklers still deliver liquid. Fuel and suppressant responses can differ. Tar on a pawn can keep burning, and a reaction vat's vented cloud can drift. | Ignition law accepts liquid and coating responses and gas source accepts emissions. FlowWorks keeps delivery and its own coatings, machines and depth. | [Census](../2026-12-01-ignition-absorb-census/census.tsv) C039–C042, C049, X086, D027. |

### Held biomes

None of these waits on an Ignition release ahead of its owner hold. **Better with** below means a later common
implementation can use the contract. The census asks for the shared contract shapes now and puts the held engines'
moves after Ignition is proven. [Census, first-version and later lists](../2026-12-01-ignition-absorb-census/one_page.md#6-input-for-the-designer-what-ignition-v1-needs-vs-what-waits).

| Need and status | What you see | Ignition contract | Evidence |
| --- | --- | --- | --- |
| Better with · Cauldron and FeverWood | Vent and oil-boil clouds follow wind, burn when their fuel permits, and can leave toxic smoke. Masks or shelter protect against the airborne dose. | Gas source, smoke source, wind, ignition law and breathing harm. Biomes keep their sources and weathers. | [Census](../2026-12-01-ignition-absorb-census/census.tsv) C106–C111, C114, C180–C181, X076–X079, D054–D055. |
| Better with · Leaning Scrub and Stillsand | Fire, leaning scrub, debris and gale-driven sand agree on wind, calm and gusts. | Wind and ignition law. Biomes keep their weather data and readers. | [Census](../2026-12-01-ignition-absorb-census/census.tsv) C152–C160, C164–C168, X080–X081, D056–D057. |
| Better with · Contagion and Gelatinous Slime | Contagion's red haze and slime-emitted vanilla gas travel with local air. Exposure follows the haze. | Gas source, wind and breathing harm. | [Census](../2026-12-01-ignition-absorb-census/census.tsv) C177, C182, X078, D059, HIS-1. |

**Smallest Ignition that unblocks Explosive Knockback 0.3.0 and Pyrelands 0.3.0**

- One shared wind and moving fire edge that grow a grass fire downwind and bring the Burn in from an upwind fuelled edge.
- Shared, visible and harmful fire, weather and blast smoke, with doors, shelter, masks and exposure tied to the air the player sees.
- The blast handoff, including open-air paths, fuel and gas flash reports, and Ignition's blast smoke, lingering air, hot-blast ignition and optional soot. Explosive Knockback owns the push and throws. FlowWorks supplies the liquid ignition cells.
- An ash storm with persistent depth, visible burial and recovery of supplies, and plant cover as ruled. Use the shared front and burn reads to keep the existing Pyrelands features whole at their handoff.

The common rules act where the fuel, heat, air or ash exists. Each shipped major feature gets a plain switch, on by
default, with a playable game when all switches are off. Tune the values that players feel and label any switch that
only affects new maps. [Repository rules](../../../CLAUDE.md#a-mechanic-works-by-its-physical-conditions),
[Mod Settings](../../../CLAUDE.md#every-mod-ships-superb-mod-settings).

## Already his

- **2026-11-30 · One standalone mod for fire, smoke, gas and ash.** Ignition: Fire & Air changes every vanilla fire.
  Watch fightable fire that surges in wind and eases in calm, plumes to avoid, and pawns scattering from terrible
  smoke. Smoke and gas can kill after a warning letter. Gas masks matter. [November rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).
- **2026-11-30 · One wind of the moment.** It can blow from any direction and much harder than RimWorld's usual wind.
  Read it in the world, including the fountain spray. On Ash'karr the prevailing ground flow is toward the sub-solar
  point and the Stormwall stands at the terminator. [November rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).
- **2026-11-30 · Every indoor smoke source needs a way out.** Smoke gathers high in closed rooms before spreading down. An open
  door is about enough for one campfire. A larger or dirtier fire can need a chimney or smoke hole. Oxygen simulation, back-draught and flashover are out.
  [November rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).
- **2026-11-30 · Handoffs.** The two waiting 0.3.0 scopes take their fire and wind design from Ignition. Passed work
  moves to a proven home with its tests. The tossed flame moves when FlowWorks can use the replacement, then FlowWorks
  requires Ignition. Gas in FlowWorks pipes and tanks is an experiment with one added fluid type. Stop the experiment
  if it needs a new transport model. [November rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).
- **2026-12-01 · Moving fire edge, outdoor plumes and indoor room layers.** Keep the offline simulator.
  [Engine pick](../../pre_design_concepts/ignition.md#engine-proof-2026-12-01),
  [engine proof](../2026-12-01-ignition-engine-proof/one_page.md).
- **2026-12-01 · Embers are continuous and always drawn.** In calm they rise and fall close to the fire. In wind
  they arc visibly downwind. More fire gives more embers and longer travel. Landings can light suitable fuel. The
  change is smooth, with no threshold and no ember warning letter. The fire graphics tell the story. [Owner's two
  ledger answers](../../../infrastructure/state/ledger/events/OWNER.jsonl#L11118).
- **2026-12-01 · Vanilla gas drifts and the giant fan makes local wind.** The fan can ventilate a gas-filled corridor.
  [December rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-12-01).
- **2026-12-01 · Ignition owns soot and the air behind a blast.** Explosive Knockback calls Ignition for soot when loaded
  and has none without it. A hot blast can light things it washes past. The blast show, throws and planned push stay
  with Explosive Knockback. [December rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-12-01).
- **2026-12-01 · Ash starts to bury like water.** Only very small plants, or low plants under very deep ash, are
  covered. Ordinary ash leaves grass visible. The ash grid is still open.
  [December rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-12-01).
- **2026-12-01 · The hot wall.** Fierce fire can heat a stone or metal wall enough to expose pawns on the far side
  and light things touching it. The wall itself holds. [December rulings](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-12-01).
- **2026-09-02 · Earlier setting rulings.** He approved a conflagration vortex with local fire-driven red lightning,
  cinderclutch eggs triggered by hot fire, nearby-fire ember weather, and black rain that washes ash into water and
  darkens it. Local fire clouds supply the red lightning. World-scale fire weather and planetary pressure tides were placed later in those proposals.
  The later faction hold applies to the fire-farming Tribes. [Fire ecology rulings](../../Jawa/proposals/fire_ecology_deep_design.md#-ruled--owner-sitting-saved-2026-09-02-review-sheet-10-rows-1-cut),
  [weather rulings](../../Jawa/proposals/weather_suite_deep_design.md), [faction hold](../../../CLAUDE.md#no-faction-work-starts-until-the-owner-says-so-the-deep-desert-tribes-mod-sleeps).

## The menu

**the ten I would add to the first version, and why**

Pick the ten as a group or name your changes in one line.

- **The black is safe** · Fire crews and fleeing animals can use the visibly spent ground.
- **Who lit it** · A map mark explains the start of a fire using the cause already carried with it.
- **Smoke as cover** · Smoke changes a shot, which gives the visible cloud an immediate use.
- **The column is the wind vane** · One small fire shows where the wind is going.
- **Reading the wind** · A cloth streamer gives the crew a wind read before anyone lights a fire.
- **Gusts and lulls** · A crew can see a surge pass and move during the lull.
- **Eyes** · Stinging eyes and poorer aim make the edge of harmful smoke matter visibly.
- **The red sun** · Amber and red light make the changing pall readable across the map.
- **Heat shimmer** · The air above a fierce fire visibly wavers.
- **The fire history** · You can inspect the trace of yesterday's front on the ground.

MEASURED 124 ideas. I parsed the 149 named entries under section 3's family headings, matched each to
one menu row or a floor/ruling entry, and checked the section 4 pass and its full answer for additions and overlaps.
Each row is one named idea, including the extra play within a partially covered idea. Sizes are estimates of that
extra work. A faction-dependent part waits for the owner's word.

### Fire behaviour

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Fuel and dryness** | Grass, wood and stockpiles dry after heat and rainless days, and a fire-danger word helps you decide when to burn or wet them. | ESTIMATE medium. The edge reads fuel now. Changing dryness, wetness and a danger readout add state. | Pyrelands, FlowWorks, Direct Sun | **LATER** · Start with the fuel and wet-ground brakes the edge already needs. |
| **Ground, brush and crown fire** | Fire races low in grass, climbs through brush and runs through the crowns when conditions favour it. | ESTIMATE large. The edge needs fuel layers, intensity and tree rules. | Pyrelands and wooded biomes | **LATER** · Layered forest fire is a new spread system. |
| **Smoulder and rekindle** | A wisp, a glow or warmth you can inspect reveals a hot spot that can reignite when wind returns, even under insulating ash. | ESTIMATE medium. The edge and ash need a lasting hot-spot state and readable cues. | Pyrelands, FlowWorks | **LATER** · Persistent heat and mop-up need their own pass. |
| **The black is safe** | Pawns and animals fleeing a fire head for black ground whose fuel has already burned. | ESTIMATE small. The existing flee response can read spent fuel and burn history. | Pyrelands, Creature Behaviors | **FIRST VERSION** · You can see why a crew can retreat into the black. |
| **The fire map** | A planning overlay shows fuel, wet ground, breaks and a guess at where fire and embers could reach in this wind. | ESTIMATE medium. Needs the edge, wind, dryness and an ember reach estimate. | Pyrelands, FlowWorks | **LATER** · A useful forecast needs the fuel and wetness model first. |
| **Back-burning** | You burn a strip from a safe line so the main fire meets ground with its fuel already spent. | ESTIMATE medium. The edge and burn history carry the effect. Player orders and crew work are extra. | Pyrelands, FlowWorks | **LATER** · The crew plan depends on the controlled-burn tools. |
| **Funnels and fuel ladders** | Fire accelerates through windy gaps and dense fuel and slows in thin fuel or behind a wall. | ESTIMATE medium. Needs local shelter and funnel wind plus the moving edge. | Moving Dunes, Pyrelands | **LATER** · Terrain-driven air needs its own model. |
| **The fire whirl** | A short-lived wandering column breaks off a large fire, throws embers and gives people time to run. | ESTIMATE medium. Needs the edge, wind and a moving vortex with a visible cue. | Environmental Hazards, Pyrelands | **LATER** · The roaming column is additional work beyond the ruled conflagration vortex. |
| **What the fire leaves** | Mild fire scorches a tree, hotter fire leaves charcoal, and the hottest fuel can glaze sand, crack stone or slag metal. | ESTIMATE medium. Needs intensity and material outcomes on the edge. | Pyrelands, FlowWorks, Environmental Hazards | **LATER** · Material damage and useful yields need tuning together. |
| **Fire and the sun** | Fuel in strong Direct Sun dries before shaded fuel, so the two patches burn differently. | ESTIMATE small. Needs dryness and the Direct Sun exposure read. | Direct Sun | **LATER** · The effect depends on changing fuel dryness. |
| **Things that carry fire** | A burning animal can spread fire by contact, and a rolling ball of brush can leave a line of fire. | ESTIMATE medium. Needs the ignition law, wind and a moving plant. | Creature Behaviors, Pyrelands | **LATER** · Contact ignition and the moving plant need their own handling. |
| **Fire as a weapon** | You light grass upwind of a camp, light a moat or smoke a room, and enemies react to the hazard. | ESTIMATE medium. Sits on wind, ignition law and breathing harm. Enemies need threat responses. | Explosive Knockback, FlowWorks, faction mods | **LATER** · WAITS FOR FACTION WORK for how enemies respond. |

### Ignition itself

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **The tossed brand** | A long throw of the burning rag can drift and miss in a crosswind. | ESTIMATE small. Adds flight behaviour to the already owed toss, using wind and ignition law. | FlowWorks | **LATER** · Prove that the replacement order and landing play well before adding aim error. |
| **The fire kit** | You choose a torch, drip torch, fed ember pot, flint and steel or fire arrow for the kind of fire you want to start. | ESTIMATE medium. Ignition law covers the sources. Items and jobs are extra. | Pyrelands, weapon mods | **LATER** · Give each tool a purpose once the ordinary fire orders work. |
| **The kept fire** | You tend one hearth that makes fire easier to start and keeps the clan content until it goes out. | ESTIMATE medium. Needs the fire kit, hearth state and a thought. | Rites, Deep Desert Tribes | **LATER** · Build the tool loop first. A faction rite WAITS FOR FACTION WORK. |
| **A muzzle flash in gas** | Gunfire, grenades, turrets or a short can light a cloud, and aiming through flammable gas shows a warning tint. | ESTIMATE medium. Needs ignition-law callers, gas kinds, a flammable range and a readable warning. | Cauldron, FeverWood, Gimme Some Slack, Explosive Knockback | **LATER** · Aiming needs a dependable reading of flammable air. |
| **Hot ash** | Fresh ash burns bare feet and can reignite dry grass when the wind moves it. | ESTIMATE medium. Needs ash depth, hot-spot state and a boot response. | Pyrelands, Moving Dunes | **LATER** · Use the same lingering heat work as smouldering. |
| **Lightning that waits** | A lightning-struck tree smoulders long enough to find before it lights surrounding dry fuel. | ESTIMATE small. Uses fuel dryness and the smoulder state. | Pyrelands, Ash'karr weather | **LATER** · It becomes cheap once hot spots exist. |
| **Fire from the sun** | A lens can light tinder in strong sun, or an aimed mirror bank can light a far target. | ESTIMATE medium. Needs a Direct Sun read, ignition law, tools and aiming. | Direct Sun, Solar Mirrors | **LATER** · It adds a new way to aim and light a fire. |
| **Machines and fumes** | A generator, short, running pump or forge can light visible fumes in a closed workshop. | ESTIMATE small. Needs machine declarations and fumes over fuel. | FlowWorks, Gimme Some Slack | **LATER** · Give the fumes a readable presence first. |
| **Piles that heat themselves** | A heap of hay, oily rags or tarry ash warms, wisps and starts to smoulder. | ESTIMATE small. Needs smoulder state and rules for risky stacks. | FlowWorks | **NOT WORTH IT** · Storage upkeep adds another chore to the same hidden-fire problem. |
| **Fuses and slow match** | In game, you can set a fire to start later with a burning trail or a slow match. | ESTIMATE medium. Needs ignition law and a timed item. Spills and the fuse post already exist. | FlowWorks, Environmental Hazards | **LATER** · Timed burns gain value once deliberate fire orders are playable. |
| **Fire thrown by a blast** | A burning item thrown by a blast can start a new fire where it lands. | ESTIMATE small. Needs the ignition law and a thrown-item landing notice from Explosive Knockback. | Explosive Knockback | **LATER** · Get the hot blast handoff working before making throws carry fire. |
| **Who lit it** | A map mark and report tell you where a large fire started and what caused it. | ESTIMATE small. Nothing new in the engine. Ash and burn already carries the cause. | Pyrelands | **FIRST VERSION** · It answers a question the player has as soon as a front starts. |

### Smoke

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Each fuel has its smoke** | Beyond grass and tar, wood, wet greenery, wrecks and plastics give distinct smoke that tells you what is burning. | ESTIMATE small. Smoke source already supplies colour and harm. Each extra fuel needs a declaration and look. | FlowWorks, Environmental Hazards, wreck mods | **LATER** · Grass and tar already give a clear contrast at the first walk. |
| **Smoke in the low ground** | In cold calm air, smoke settles over water and in pits and canyons, dimming the low ground. | ESTIMATE medium. Needs a calm-air pooling rule and FlowWorks depth. | FlowWorks, Pyrelands | **LATER** · Height-driven pooling is extra air physics. |
| **Smoke as cover** | Shots through thick smoke lose accuracy and targets become harder to pick out, so a smudge pot can cover a retreat. | ESTIMATE small. Connect plume density to the existing cover rule and give the pot a smoke source. | Vanilla combat, Armoury | **FIRST VERSION** · The same cloud you see changes a shot at the walk. |
| **Smoke as a signal** | A far-off column can carry a message, and a major fire can reveal your presence. | ESTIMATE large. Needs a world sight read and responses to signals. | The Sump, faction mods | **LATER** · WAITS FOR FACTION WORK for trade, warnings and anyone who answers. |
| **The day after** | A thin orange haze hangs over the map after the fire and pawns notice the lingering smell. | ESTIMATE small. Needs the smoke colour read and a lasting weather effect and thought. | Pyrelands | **LATER** · The active smoke already shows the day's fire. Prove how it clears first. |
| **Soot** | Beyond the ruled deposits, sooty rooms lose beauty and solar panels and mirrors lose output until cleaned. | ESTIMATE medium. Ash and burn gives deposits. Extra effects need stat and cleaning hooks. | Explosive Knockback, Solar Mirrors | **LATER** · Make the deposits read clearly before adding cleanup and output costs. |
| **Smoke at work** | You use smoke to preserve meat, calm a hive, flush a burrow or pit, or clear pests and growths from a room. | ESTIMATE medium. Needs plume and room exposure plus separate declarations from affected targets. | Cuisine, Creature Behaviors, FlowWorks, Hostile Flora | **LATER** · Each use goes with the food, animal or growth that makes it worthwhile. |
| **Smoke eats light and sun** | Thick smoke dims a yard, weakens solar panels and crop growth, and makes a hot crossing easier. | ESTIMATE medium. Needs smoke attenuation and the Direct Sun weather read. Geometric shadows keep their shape. | Direct Sun, Long Shade, Solar Mirrors | **LATER** · The heat, light and growth connections go beyond the first sky tint. |
| **Coloured smoke** | Adding salts to a fire gives red, green or blue smoke for a gathering or signal. | ESTIMATE small. Uses smoke kinds. Signalling responses would need their own work. | Rites | **LATER** · Fuel colours have a practical job first. WAITS FOR FACTION WORK applies to any response to a signal. |
| **Smoke in the lee** | Smoke curls behind cliffs, walls and machines, and streams through gaps. | ESTIMATE medium. Needs local shelter and funnel wind plus the plume. | Moving Dunes, FlowWorks | **LATER** · It needs a local wind model that can steer the plume. |
| **The column is the wind vane** | You can light one small fire specifically to see which way its smoke leans. | ESTIMATE small. Nothing new. Make the floor's plume and wind readable at campfire scale. | Pyrelands, FlowWorks | **FIRST VERSION** · A player can read wind beside the fire without opening a panel. |
| **Steam is smoke's cousin** | Water on a hot fire can raise a scalding white cloud that later cools, while decorative river steam keeps its own look. | ESTIMATE large. Needs temperature-bearing vapour, cooling, water exchange and the existing heat path. | FlowWorks, The Forge, The Scald | **LATER** · Shared steam adds heat and liquid exchange. The Scald keeps its existing exposure. |

### Gas

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Gas kinds as data** | Custom gases differ in colour, weight, smell, harm and what they leave behind when they burn. | ESTIMATE medium. The gas-source contract gives a home. Weight, senses and burn products need readers. | Cauldron, FeverWood, Tile Features, FlowWorks | **LATER** · Expand the gas catalogue as real sources need those properties. |
| **Heavy gas pools** | Heavy gas sinks into pits and canals, while light gas gathers at roofs and can leave through a roof hole. | ESTIMATE medium. Needs gas kinds, room layers and FlowWorks' depth read. | FlowWorks, Cauldron | **LATER** · Air that moves by weight and depth is a new rule. |
| **The flammable window** | Thin gas fails to catch, a suitable mix flashes, and a very rich cloud burns at its edge. | ESTIMATE medium. Needs gas-kind data, density and visible signs of which mix is present. | Cauldron, FeverWood, FlowWorks | **LATER** · A changing mix needs a reliable visible cue before it punishes choices. |
| **Flash or blast** | Open gas flashes and singes, while a gas fire in a closed space or pit can throw people and break doors. | ESTIMATE medium. The floor gives a flash notice. Volume, confinement and damage choice are extra. | Explosive Knockback, Cauldron, FlowWorks | **LATER** · Establish the simple flash handoff before adding confinement-based escalation. |
| **Gas pockets** | A miner opens a hissing pocket or a drill taps it, and lamps and warning signs matter underground. | ESTIMATE medium. Needs local map content, gas kinds, pooling and a break-open event. | FlowWorks, Lantern Deeps | **LATER** · Underground sources need readable gas and safe escape choices. |
| **The green geyser, grown up** | A geyser warns before each cloud, leaves a downwind trail, and can be capped, tapped or lit into a steady pillar. | ESTIMATE medium. Needs wind, gas source, plume art and vent interactions. | Tile Features, Cauldron, FlowWorks | **LATER** · Give the existing vent a readable cloud before adding the full resource loop. |
| **Gas light and gas heat** | Piped gas feeds lamps, kilns, forges and flares, and a leak can fill a room. | ESTIMATE large. Needs a successful pipe experiment, useful burners and leak-to-air rules. | FlowWorks | **LATER** · The fuel economy depends on the result of the one-fluid experiment. |
| **The gas that makes no sign** | A shut room can gather odourless, colourless gas while people sleep, so only an outlet or detector gives them a chance. | ESTIMATE medium. Needs room gas, sleep behaviour, detectors and warnings. | None | **NOT WORTH IT** · It makes a sleeping colony depend on special equipment for a danger it cannot read directly. |
| **Gas as a trap** | You can gather heavy gas in a pit or corridor and light it when enemies enter. | ESTIMATE medium. Needs pooling, flash and blast, the tossed brand and enemy reactions. | FlowWorks, Cauldron, Explosive Knockback, faction mods | **LATER** · WAITS FOR FACTION WORK for enemies that recognise or avoid the trap. |
| **Dust that burns** | Suspended dust can flash indoors, and lightning in a dusty storm can bring scattered fires. | ESTIMATE large. Needs particle data, the flammable range and new storm behaviour. | Abyss, Pyrelands | **LATER** · The Abyss and Ignition need one rule where their particles overlap. |
| **Marsh lights** | Small blue flames mark spots where burnable gas seeps out of wet ground. | ESTIMATE small. The look reads a real gas source and its state. | Tile Features, Cauldron | **LATER** · Add it when there is a playable wet-ground seep to mark. |
| **Burn it off** | You choose to light a small seep as a steady flame so gas stops gathering there. | ESTIMATE small. Needs the flammable range and a source that can keep burning. | Cauldron, Tile Features | **LATER** · Give vent gas a usable burn rule first. |
| **Fumes over fuel** | Hot chemfuel and astrofuel produce flammable fumes, propane boils off, and tar gives smoke while flames can run back through a vapour cloud. | ESTIMATE medium. Needs FlowWorks fuel declarations, gas emission and heat. | FlowWorks, Direct Sun, Propane Lake Mechanics | **LATER** · This changes familiar liquid fires and needs a clear way to read fumes. |
| **The smell comes first** | A smell and small alert warn you about a gas with an odour before it harms. | ESTIMATE small. Needs smell data and a warning read for gas kinds. | Cauldron, Tile Features | **LATER** · Add it with the custom gases whose odours differ. |

### The wind

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Reading the wind** | A cloth streamer and a simple weather arrow show the wind direction and strength without a speed meter. | ESTIMATE small. Nothing new in the engine. Both read wind. | FlowWorks, Moving Dunes | **FIRST VERSION** · Use the same wind to read a calm and a gale before a fire starts. |
| **The wind turns** | A fire's flank becomes its head as wind shifts, with flicking streamers or rising birds as folk signs. | ESTIMATE medium. Needs wind shifts and signs tied to the current trend. | Pyrelands, Ash'karr weather | **LATER** · Prove the sign in the world first. The owner kept folk signs for forecasting. |
| **Gusts and lulls** | The fire surges and eases, and ember showers give way to a lull when you can act. | ESTIMATE small. A time-varying wind term drives the same edge and ember physics. | Pyrelands, FlowWorks | **FIRST VERSION** · The front and fountain can show the same pulse. |
| **Shelter and funnels** | Walls, ships and cliffs shelter the lee, while gaps speed up the wind. | ESTIMATE large. Needs a local wind field responsive to geometry. | Moving Dunes, FlowWorks, Ship Shields | **LATER** · Get one map wind and the ruled fan working before adding terrain airflow. |
| **The fire's own wind** | Large fires pull in low smoke, lift cinders, and can draw a second fire or back-burn into the main front. | ESTIMATE medium. Needs a heat-driven local wind term and the front's centre. | Pyrelands | **LATER** · General inflow and uplift extend beyond the ruled vortex. |
| **Draughts indoors** | A cross-draught through open doors clears smoke and fans a flame, and a chimney draws. | ESTIMATE medium. Extends basic room venting with a graph of openings and wind. | FlowWorks, Pyrelands | **LATER** · The campfire door rule needs less than wind through a whole building. |
| **What else reads the wind** | Wind carries predator scent, spores, pollen, radiation dust and rot stink, bends rain, and moves sand in the same direction. | ESTIMATE medium. Wind is ready. Each new reader has work in its own mod. | Moving Dunes, Creature Behaviors, The Rot, Wastes, weather mods | **LATER** · Adopt the shared read as each caller needs it. |
| **Dead calm** | In still air, smoke palls and a geyser's gas spreads around the source and can pool. | ESTIMATE small. Uses wind at calm and the air and gas transport rules. | Cauldron, Tile Features, FlowWorks | **LATER** · The heavier pooling behaviour waits for gas weight and depth. |

### Ash

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Ash from what burned** | Beyond the ash where the fuel burned, smoke drops a grey fan of fine ash downwind. | ESTIMATE medium. Needs the plume and ash depth plus deposition along the plume's track. | Pyrelands, Moving Dunes | **LATER** · The storm and ash on burnt cells already show depth. Plume fallout adds a separate source. |
| **Drift and lee piles** | Wind scours open ground, heaps ash behind walls and can drift a doorway shut, while a fence can keep a yard clearer. | ESTIMATE medium. Needs Moving Dunes to transport ash and read local wind shelter. | Moving Dunes, Pyrelands | **LATER** · Reuse drift physics once ash depth and drawing have a single home. |
| **Ash on roofs** | Unless someone sweeps it, wet ash can load a light roof until it creaks, sags and falls. | ESTIMATE medium. Needs ash weight, roof load and a clearing job. | Pyrelands | **LATER** · Roof failure and safe warning cues need their own work. |
| **Burn and sow** | A patch you burn on purpose gives a short fertility boost to the crop you sow there. | ESTIMATE small. Uses burn history and extends the existing fresh-burn soil effect. | Pyrelands, FlowWorks | **LATER** · Extend it with deliberate field burns so the player can use it on purpose. |
| **Ash to use** | You gather swept ash for soap, potash, bricks, glaze, hides, smothering small fires or better footing on tar or slime. | ESTIMATE medium. Needs an ash item, recipes and two uses on the ground. | Cuisine, FlowWorks, Gelatinous Slime, Moving Dunes | **LATER** · Add uses with industries that need them. |
| **Tracks** | Footprints and wheel marks in ash show where someone went until wind, traffic or new ash erase them, and a skilled pawn can read their age and direction. | ESTIMATE medium. Ash depth supplies a print surface. Creature Behaviors owns the tracks, and interpretation is new. | Creature Behaviors, Pyrelands, Moving Dunes | **LATER** · Add the tracking play after the shared surface and existing prints are sound. |
| **Ash in the air again** | Wind lifts fallen ash and shortens sight, stings eyes and clogs open machine intakes. | ESTIMATE medium. Needs ash depth, wind, exposure and intake responses. | Pyrelands, Moving Dunes | **LATER** · It turns the aftermath into a new hazard that needs its own signs. |
| **Black rain and black water** | You can divert the first dirty runoff or shut a tank before the black rain fouls your supply. | ESTIMATE medium. Needs the ruled washout and stain, plus FlowWorks handling the runoff and clean storage. | FlowWorks, Pyrelands | **LATER** · Diverting contaminated water is extra work beyond the settled black-water effect. |
| **Crust and mud** | Wet ash turns to mud and sets into a cracking crust that can cover what lies under it. | ESTIMATE small. Needs wetness states on ash and a visible way to find buried things. | FlowWorks, Moving Dunes | **LATER** · Readable burial comes first. |
| **Kinds of ash** | Wood ash feeds soil, volcanic ash irritates lungs, Wastes ash carries a dose and tar soot is sticky. | ESTIMATE medium. Needs ash-kind declarations, effects and a rule for mixed ash. | Pyrelands, The Forge, Wastes, FlowWorks | **LATER** · Prove one ash system before making mixtures matter. |
| **The buried house** | You dig out a floor, room and belongings left under a long-ago ash fall. | ESTIMATE medium. Needs local map content and Moving Dunes' buried caches. | Moving Dunes, Pyrelands, wreck mods | **LATER** · Make loose supplies recoverable first, then try a whole ruin. |
| **The grey quiet** | Ash fall softens the light and sound, and pawns notice the first fall. | ESTIMATE small. Uses the sky and sound effects and adds a thought. | Pyrelands, Long Shade | **LATER** · Pair it with a soundscape once the storm reads on its own. |
| **Ash dunes** | On an ash plain the dunes move over time. | ESTIMATE medium. Needs moving ash deposits and ash–sand drawing to agree. | Pyrelands, Moving Dunes | **LATER** · This is a showcase for the drift work once it exists. |

### The lungs and the body

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Eyes** | Smoke stings eyes and worsens sight and aim, and goggles help. | ESTIMATE small. Breathing harm already knows the smoke exposure. Add the eye effect and gear read. | Armoury, Pyrelands | **FIRST VERSION** · You can see the pawn struggle at the harmful edge of the plume. |
| **Wet cloth to sealed suit** | A wet cloth buys time, a dust mask stops ash, a gas mask handles smoke and many gases, and sealed gear handles worse air. | ESTIMATE medium. Needs pollutant-specific protection on top of basic breathing harm and working gas masks. | Armoury, Cauldron, Warcasket, Utinni Patches | **LATER** · Gear tiers need distinct pollutants worth dressing for. |
| **Stay low** | A pawn can crawl under upper smoke, and someone down on the floor lasts longer. | ESTIMATE medium. Room layers supply the smoke. Posture and crawl jobs are extra. | None | **LATER** · Connect the room model to real movement before relying on it in rescues. |
| **Carry them out** | A rescuer holds a breath, finds someone in the smoke and drags them back to clean air. | ESTIMATE medium. Needs room exposure, search and a breath time on top of rescue jobs. | None | **LATER** · Do it with the indoor survival and rescue work. |
| **Harm that stays** | A very heavy dose can leave lung scars, and long exposure to sharp ash can cause lasting ash lung. | ESTIMATE medium. Needs exposure history and ash kinds. | Pyrelands, The Forge, Wastes | **LATER** · Chronic harm needs an exposure and recovery model with clear signs. |
| **The heat of a big fire** | A pawn near an inferno feels its heat and can suffer heatstroke. | ESTIMATE small. Needs nearby fire intensity to feed the existing felt-heat path. | Direct Sun, The Forge | **LATER** · Set the reach of general fire heat alongside the hot-wall work. |
| **Burns that stick** | Tar keeps burning on a pawn until the pawn rolls, gets doused or reaches water. | ESTIMATE small. Reads the coating and ignition law. Needs the response to rolling and water. | FlowWorks, Environmental Hazards | **LATER** · Finish the shared liquid response before extending it to a burning pawn. |
| **Nerve** | Some pawns freeze or run, trained crew hold the line, and the colony remembers a fire it beat. | ESTIMATE medium. Needs trait and thought reads plus active fire orders. | Pyrelands | **LATER** · The crew jobs and existing trait effects need to agree. |
| **The stampede and the fire truce** | A herd flees the front with predator and prey side by side, sometimes through your camp. | ESTIMATE medium. Needs group escape and a truce triggered by fire and smoke. | Environmental Hazards, Creature Behaviors, Pyrelands | **LATER** · Herd routing and the truce are more than individual smoke avoidance. |
| **Animals that cannot flee** | You open a pen to let trapped animals out, while fire-adapted animals may dig in or stay. | ESTIMATE small. Needs a pen order and alert over fire-response reads. | Creature Behaviors, Pyrelands | **LATER** · Add it with the animal escape work so the order has a dependable result. |
| **Machines and droids** | Lungless droids can work in smoke, while ash or heat can still trouble them. | ESTIMATE small. Basic breathing harm can exempt non-breathers. Ash and heat responses add work. | Droidworks | **LATER** · Preserve the basic exemption and give ash or heat responses their own scope. |
| **Sleepers** | Smoke sleepers may need a bell, a bark or help from another pawn to wake. | ESTIMATE small. Needs detectors, wake behaviour and clear warning. | Creature Behaviors | **LATER** · Add it only when rescue and warning tools are in place. |

### Sky and screen

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **The red sun** | With more smoke, the sky and the light on water shift through amber toward red. | ESTIMATE small. Use the plume or pall's density for sky colour. | Pyrelands, Long Shade, FlowWorks | **FIRST VERSION** · The sky tells you how the smoke is building. |
| **The glow on the horizon** | The edge of the map glows upwind before an actual incoming fire arrives. | ESTIMATE medium. Needs a real incoming source, its bearing and an edge effect. | Pyrelands | **LATER** · Prove the Burn arrives correctly before giving it a visible lead-in. |
| **The shadow of the plume** | The light dulls as a big smoke column passes above the base. | ESTIMATE medium. Needs plume shape and smoke dimming, with sun geometry intact. | Direct Sun, Long Shade | **LATER** · The smoke attenuation work must support a local moving patch. |
| **Sound** | You hear directional roar, close crackle, embers on metal, rain on coals, gas flashes and the quiet after ash fall. | ESTIMATE medium. Needs camera-relative reads of fire, embers, gas and ash and a soundscape. | Creature Behaviors, Explosive Knockback, Tile Features | **LATER** · Build a soundscape once its sound can follow each real source. |
| **Heat shimmer** | Air wavers above a fierce fire or genuinely hot ash. | ESTIMATE small. The fire can use its heat read. Hot ash needs its later heat state. | Direct Sun, FlowWorks, Explosive Knockback | **FIRST VERSION** · Start over the fire, where it visibly marks real heat. |
| **Smoke on the world map** | The world map shows a burning tile's plume, and travellers or neighbouring maps can encounter the smoke. | ESTIMATE large. Needs cross-map smoke and caravan exposure with planetary wind. | Ash'karr weather, caravan and faction mods | **LATER** · Local smoke comes first. WAITS FOR FACTION WORK applies to how others respond. |
| **Fire lights the dark** | On the night side a fire lights the ground and shows from a distance. | ESTIMATE medium. Needs a glow read by fire size. Vanilla glow behaviour is unverified here. | Night-side biomes | **LATER** · First check what vanilla already lights and how often the glow can update. |

### The living world's answer

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Plants that need fire** | Smoke opens seeds, ash brings flowers, bark protects trees, resin throws burning sap and fungi fruit on charred wood. | ESTIMATE medium. Burn and smoke reads exist. Each plant needs its own data and reaction. | Pyrelands, Explosive Growth, biome mod rosters | **LATER** · Keep new plants with the biomes that provide them. |
| **Animals that hunt the fire** | Animals patrol a fire edge, lay eggs in hot wood, or scavenge in the black after a burn. | ESTIMATE medium. The front and smoke are readable. New animal behaviour and rosters are extra. | Pyrelands, Creature Behaviors | **LATER** · Give these animals their own work once the shared reads are proven. |
| **The animals know first** | Herds move across the wind, birds leave and burrowers hide before a real incoming fire. | ESTIMATE small. Needs an incoming fire source and a movement bias. | Pyrelands, Creature Behaviors | **LATER** · It can share the incoming source used by the horizon glow. |
| **Smoke grazers and gas drinkers** | Flyers circle a hot plume, a creature drinks at a vent, and a grub eats ash and enriches the ground. | ESTIMATE medium. Needs the plume as a readable column and separate animal reactions. | The Forge, Cauldron, Pyrelands, Creature Behaviors | **LATER** · The new creatures are additions for their respective biomes. |
| **Pests that fire cures** | Smoke calms a hive and heat ends it, or fire clears a growth in a room. | ESTIMATE small. Needs declarations of how each growth responds to the shared air and heat. | Hostile Flora, Ship Vermin, Creature Behaviors | **LATER** · Pair each target with the smoke or fire response it needs. |
| **Jobs, orders and alerts** | Crew can hold a line, clear fuel, wet an escape lane, mop up hot spots or evacuate, with notices about smoke, flammable gas and the front. | ESTIMATE large. Needs the edge, air, orders, hot spots and a defensible estimate of where fire may go. | Pyrelands, FlowWorks, Mandrake Patches | **LATER** · Keep the owed notices. Crew orders and forecasts need their own work. |
| **Fire as a rite** | Colonists can gather for bonfire night, a funeral pyre or a feast when the kept fire is lit again. | ESTIMATE medium. Needs the kept fire and gatherings. | Rites, Deep Desert Tribes | **LATER** · WAITS FOR FACTION WORK applies to rites that define the Tribes. |
| **Tending the land with fire** | You burn small patches to manage old fuel and keep productive ground between the colony and a hot front. | ESTIMATE medium. Needs fuel age, fire aftermath and fertility tied to deliberate burns. | Pyrelands | **LATER** · It needs the controlled burn and a longer fuel cycle. |
| **Raiders and settlements** | Raiders can start or avoid fires, and settlements can clear breaks or burn on a schedule. | ESTIMATE large. Needs faction AI, settlement rules and the common fire and smoke reads. | Deep Desert Tribes, FlowWorks, faction mods | **LATER** · WAITS FOR FACTION WORK. |
| **Dead trees fall** | A burnt standing tree eventually falls, can injure someone and leaves charcoal you can collect. | ESTIMATE small. Needs a burnt-tree state and the existing tree-fall rule. | Environmental Hazards, Pyrelands | **LATER** · Pair it with material outcomes from fire. |

### The player's tools

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Detectors** | A burn-string bell, cough-bird, colour-changing lamp or powered detector gives a fire or gas warning, and the powered kind can start vents or sprinklers. | ESTIMATE medium. Needs smoke and gas reads, several detectors and equipment calls. | FlowWorks, Creature Behaviors | **LATER** · Choose detectors when the hazards they read are established. |
| **Fans, bellows and the wind tower** | Small fans clear rooms, bellows heat a forge fire, and an unpowered wind tower draws air through a house. | ESTIMATE medium. Needs room draughts and local wind or fire inputs. | FlowWorks, The Forge | **LATER** · The ruled giant fan covers the first active ventilation tool. |
| **Wet lines** | You hose down a break or escape lane, wet a roof with sprinklers, and choose water, foam or sand to suit the burning fuel. | ESTIMATE medium. Needs lasting wetness and suppressant rules through ignition law. FlowWorks supplies the liquid. | FlowWorks, Pyrelands | **LATER** · The floor needs wet ground as a brake. Designing and maintaining lines is extra play. |
| **Breaks as orders** | You order a strip cleared of grass, raked to bare ground or ploughed as a break. | ESTIMATE medium. Needs a designation and jobs over the fuel read. | Pyrelands | **LATER** · Add alongside the other crew tools once the front and ordinary breaks are proven. |
| **The controlled burn** | You mark an area and a line to light, and the crew waits for the right wind, holds the flanks and mops up. | ESTIMATE medium. Needs back-burning, wind, wet lines, tools and work orders. | Pyrelands, FlowWorks, Mandrake Patches | **LATER** · This is the expanded field-burn order already deferred in the Pyrelands proposal. |
| **Hand tools** | You equip a flail, rake-hoe, shovel, wet sack or hand pump, or shelter under foil when a front overtakes you. | ESTIMATE medium. Needs a fightable fire edge plus item uses and a shelter job. | Pyrelands, FlowWorks | **LATER** · It is worth choosing tools once hand firefighting shows which ones matter. |
| **The house that does not burn** | A stone house with a cleared yard and tile roof can hold while a thatch roof catches, and a report explains the risk. | ESTIMATE medium. Needs ember landings, roof materials and the fire map. | Pyrelands | **LATER** · A reliable report needs the construction and forecast work. |
| **The signal fire** | You build a beacon and choose the smoke it sends. | ESTIMATE small. Needs coloured smoke and the signal rule. | Rites, faction mods | **LATER** · A beacon can be decorative. WAITS FOR FACTION WORK applies to any answer. |
| **Gas works** | You build a chain from capped vent to pipe and flare, with lamps and kilns using the captured gas. | ESTIMATE large. Needs vent interactions, gas consumers and success with the one-fluid pipe experiment. | FlowWorks, Cauldron, Tile Features | **LATER** · Consider a production chain after the experiment gives an answer. |
| **Fires that the colony tends** | You tend a charcoal, brick or lime clamp, a tar kiln, a smokehouse or a firing pit, each with its own smoke. | ESTIMATE large. Needs tended states, smoke kinds, smouldering and production recipes. | Cuisine, FlowWorks | **LATER** · Take individual crafts when their supply chains need them. |
| **Weapons** | Fire arrows, oil pots, smoke shells and a liquid-fed flame projector use the same fire and air rules as other sources. | ESTIMATE medium. Needs ignition law and smoke cover, with weapon declarations. | Armoury, weapon mods, FlowWorks | **LATER** · Add declarations with the weapons that need them. |
| **The fire watch** | A pawn on lookout duty gives the colony an earlier warning of smoke or a distant glow. | ESTIMATE small. Needs a real distant source, its glow and a lookout job. | Pyrelands | **LATER** · An approaching fire needs to be readable before it needs a watch post. |
| **The last clean room** | You keep patients in a sealed refuge with replaceable filters and a pump powered by hand or electricity. | ESTIMATE medium. Needs room air, pollutant-specific filtration and refuge jobs. | FlowWorks, Ship Shields | **LATER** · Filtration and refuge duty need their own play. |
| **The soot orchard** | You collect soot from a real burn for ink or pigment, then clean the collectors before they clog or catch. | ESTIMATE medium. Needs soot deposits and a collection and maintenance loop tied to fuel burned. | FlowWorks | **LATER** · This is a craft and a maintenance job beyond showing soot. |

### Fire indoors

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **Roofs that burn** | Embers can catch thatch or wooden roofs until they burn through and fall in. | ESTIMATE large. Needs roof material and a new roof burn state with ember landings. | Pyrelands, building mods | **LATER** · Roofs need their own visible failure and repair rules. |
| **Walls and doors hold** | Wood holds a fire for a time, stone holds it physically, and a fire door closes on its own. | ESTIMATE small. Uses wall health and the hot-wall ruling. Adds the auto-closing fire door. | Building mods | **LATER** · Confirm the ordinary closed-door behaviour before adding a special door. |
| **Fire in a pit** | Smoke rises as a column from a pit while heavy gas can stay trapped below. | ESTIMATE medium. Needs heavy gas and a pit-depth read for plume and gas movement. | FlowWorks | **LATER** · It needs weight and depth working together. |
| **Fire in a sealed ship** | Smoke fills a gravship, and opening a hatch in space vents smoke while the existing vacuum rule puts the fire out. | ESTIMATE medium. Needs the room model and the game's vacuum behaviour on ships. | Odyssey, Ship Shields | **LATER** · Ship venting is a new integration with the room model. |

### The map remembers

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **The burn scar** | Black ground, standing burnt trees and pale marks where logs lay give way to green shoots. | ESTIMATE medium. Burn history carries the scar. Changing art and plant states add work. | Pyrelands, FlowWorks | **LATER** · Build on the approved looks and visible regrowth once the common record is sound. |
| **The fire history** | An overlay tells you when each patch of ground last burned. | ESTIMATE small. Nothing new in the engine. Ash and burn already records when it burned. | Pyrelands, Explosive Growth | **FIRST VERSION** · Lets you trace the front you just fought. |
| **Soot and scorch** | Cleanable dark marks remain on walls near a fire. | ESTIMATE small. The ruled soot gives deposits. A separate tint would add a second mark. | Explosive Knockback, Pyrelands | **NOT WORTH IT** · Use the common soot marks for this job. |
| **Named fires** | A large fire gets a name in the colony's history and can appear in its later art. | ESTIMATE small. Needs the origin record and tale entries. | None | **LATER** · See which fires are worth naming once their origin and path can be read. |

### More from the GPT pass

| Idea | What you see or do | Size and what it stands on | Other mods | Recommendation |
| --- | --- | --- | --- | --- |
| **The blast takes a breath** | A blast opens a brief clear pocket, pushes smoke outward and can release trapped gas through a torn wall. | ESTIMATE medium. Uses the blast notice and needs movement of existing air as well as new smoke. | Explosive Knockback | **LATER** · The floor takes blast smoke and lingering air. Moving a pre-existing cloud without losing its mass is extra. |
| **The empty tank** | An empty fuel container can still vent fumes, so you air it and test it before salvaging it. | ESTIMATE medium. FlowWorks supplies residual fuel state. Needs fumes and ignition law. | FlowWorks | **LATER** · Try it only when residual fuel and its fumes are readable. |

## Source notes

### Coverage

[Concept sections 3 and 4](../../pre_design_concepts/ignition.md#3-the-idea-space-by-family) and
[full GPT pass](../2026-11-29-ignition-exploration/ignition_gpt_pass.md). The floor and rulings cover the entries below.

- **Floor and related rulings** · `A fire with a head`, `A fire dies for a reason`, `One law of ignition`,
  `Creatures that light`, `The plume`, `The pall`, `Smoke fills a room`, `One wind`, `The ash storm`,
  `One smoke in the lungs`, `Smoke enters the screen`.
- **Settled features and cuts** · `Embers that jump`, `Falling embers`, `The wind of the planet`,
  `The giant fan`, `Chimneys and smoke holes`,
  `A hearth needs a way out`, `The hot wall`, `Fire eats the air`, `The back-draught`, `Flashover`.
- **Earlier rulings** · `The fire's own weather`, `The fire cloud`, `Born in the fire`, `Wind by a calendar`.

The GPT pass's distinct named additions are the blast clearing smoke, empty tank, last clean room and soot orchard.
The additions within other ideas are on the rows for wet lines, black rain and smouldering. The pass also asks for visible harm at breathing height, clear air in clean rooms, distinct looks for scalding and
decorative steam, and a visible sign over buried supplies. The oxygen and back-draught cuts also apply to the pass.

### Contract names in the census

Wind (`Wind`), gas source (`GasSource`), ignition law (`IgnitionLaw`), breathing harm (`BreathingHarm`),
ash and burn (`AshAndBurn`), smoke source (`SmokeSource`), and air wave (`AirWave`).
[Census contract list](../2026-12-01-ignition-absorb-census/one_page.md#5-the-smallest-set-of-ignition-contracts).

### Found, not fixed

- The concept's fire-behaviour section still reserves long jumps for a visible extreme in the source copy read here. The 2026-12-01 continuous-ember ruling supersedes that claim. [Old wording](../../pre_design_concepts/ignition.md#fire-behaviour), [owner's answers](../../../infrastructure/state/ledger/events/OWNER.jsonl#L11118).
- The concept's boundary options still call FlowWorks' dependency optional in the Whole Fire option. The 2026-11-30 ruling requires Ignition at the handoff. [Old option](../../pre_design_concepts/ignition.md#five-boundary-maps), [ruling](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).
- The concept's name-and-tier section gives an old display name. The owner chose Ignition: Fire & Air. [Old name](../../pre_design_concepts/ignition.md#the-name-and-the-tier), [ruling](../../pre_design_concepts/ignition.md#settled-by-him-on-2026-11-30).

**Offline simulation.** Yes. The kept model covers wind and fuel at the moving edge, ember spotting and firebreaks, plume movement and density, and smoke filling or clearing a room. The ember model is being updated to the new ruling. In-game checks decide fire and smoke readability, sound, pawn jobs and harm, gear, cross-mod calls, ash burial and recovery, save/load and actual tick cost. [Engine proof](../2026-12-01-ignition-engine-proof/one_page.md).

**Could not look.** The brief's Windows path was absent. I read the same brief from the sibling run's prompt and checked the two owner ledger entries. Live RimWorld, the simulator pick images and third-party gas internals were outside this text check.
