# Ignition: Fire & Air

Read the wind and the air to fight a fire, find shelter and reclaim what the ash covers.

Design Version 0.1.0. Standalone RimMandrake mod, `mandrake.rm.ignition`, `RM_`, `RimMandrake.Ignition`.
A windy grass fire beside a working colony is the flagship. A small flame shows the wind before the colony needs
that information. A crew can contain a manageable fire with water, spent fuel or a break. The flank can become
the head while the crew is still working. The longer, brighter tracks in a hard wind show where to clear the
far bank and when to take a crosswind route to clean air. The colony can shelter while dirty air passes, then
sweep paths and find its supplies under the ash.

Early look: 0.1.0 (turning grass fire and its real embers, shelter and the red sky, drift and burial, and the heat shimmer court at play zoom)
Early look: 0.2.0 (the ash storm burying a yard, smoke banks during a smoke weather, soot on walls and on a colonist, the fire-start mark, and the Burn against a stone wall)

The first in-game visit stages one keeper with a grid key for these stations. Put a view of the shimmer court in
clear sun and at the same zoom indoors beside the fire lane. The look can be skipped and the bars keep their
normal checks and walk.

## Scope and sources

The [scope floor and picks](../../specs/2026-12-01-ignition-first-version/scope_menu.md), the
[pre-design rulings](../../pre_design_concepts/ignition.md), the [absorb census](../../specs/2026-12-01-ignition-absorb-census/one_page.md)
and the [contracts](contracts.md) define what the first version serves. The root and flagship are delegated
calls in [record.json](record.json). Wind, fire, smoke, gas, ash and their signs are one experience.
`The black is safe` is a Conductor call under Evidence-for-Ask and can be struck. Prefer nearby cooled, spent
fuel during a fire escape when the route and destination are breathable, cool and passable. Mark the spent
ground with the burn scar itself. Reassess if a plume, hot wall or new fire makes the black unsafe. Unavailable
safe black ground leaves ordinary safe routes in play.

Use the moving Kernel edge with Plumes and Rooms. Run one simulation per active map and one current wind
read. The older R12 geothermal ruling is the setting's source distribution along the dayside. Ignition accepts vent
declarations where they already exist. Vents, biome odds and world surface edits remain with their owners.
[Source](../../specs/2026-11-30-old-rulings-census/one_page.md#bare-rulings-to-read-first).

Keep the currently shipped features in Pyrelands and Explosive Knockback running under their own code
until those mods scope and prove their handoffs. FlowWorks owns its liquids, volume, decks, liquid fronts and
delivery systems. Moving Dunes owns loose-item burial and recovery, and supplies it as a dependency. Its current cache
checks sand depth. Extend that service with a saved material or depth-provider identity so an ash cache
reads Ignition's depth and never forces the sand grid. An old cache still reads sand. A shared cell
reveals a payload only when its covering material clears, and deposits of the other material still draw.
Keep the existing sand eligibility rules. Ash buries eligible loose, exposed supplies and never plants
as items, built things or pawns. Biomes supply fuel, weather odds, species
and other data. Existing plants and animals stay in their mods. The known neighbour implementations and
historical tests are evidence for the handoffs, not Ignition build evidence.

## Wind, fire and the air around a large fire

- **Wind.** Compose a weather-strength and bearing input, a slow-changing bias, gust and lull envelopes, and
  local contributions before exposing the result. Wind can blow from any bearing, become calm and reach
  much harder levels than vanilla. A prevailing bearing biases the ordinary draw and permits sustained
  shifts. Without a supplied preference let weather wander across bearings. Utinni supplies the prevailing
  ground bearing under [its world rule §2c](../../Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md) through
  Wind. Save the phase and seeds. Use the same measured vector at a cell for a campfire plume, a windsock,
  a vane, turbine facing, the edge and local readers such as fountain spray. A wind turbine's orientation
  should not rewrite its power law. Show a slack sock and an unforced plume in a lull.
- **Moving edge.** Feed existing vanilla fires into a sparse, scheduled fuel front. A spreading edge consumes
  local heat credit and fuel and preferentially advances downwind. Update link directions when the wind
  shifts. Expose a safe ignition query so the Pyrelands fire clock can choose a fuelled upwind edge and announce
  the fire that actually took. A wind with no safe upwind site leaves the incident waiting. In calm the first
  eligible edge may serve. The clock and its incident text belong to Pyrelands. Keep actual game fires available where pawns fight and external readers expect Fire. Wetness,
  firefoam, absent or spent fuel and the existing submerged combustion guard stop the edge. Provide a
  manageable crew window under ordinary wind and a visible reason that a dry gale defeats it. Use ordinary
  pawn firefighting and fire response, with shared reads for routing away from fire or severe smoke and for
  the existing foam sprayer handoff. Preserve vanilla heat, damage, attachments and normal fire response at
  integration. Establish the source IDs before suppressing any overlapping spread path.
- **Embers.** Follow the [continuous model and sweep](../../specs/2026-12-01-ignition-ember-extreme/one_page.md)
  at `8044086a32a`. Every active fire produces visible embers in calm and in wind. Heat drives the rate and
  time aloft, wind drives drift as a flight moves, and the actual touchdown heat, fuel and dryness decide
  ignition. Calm flights rise and fall close by. A hot fire in strong wind throws long glowing arcs. They
  can spot past a break even once their source dies. Water, nonfuel and cold landings brake spotting.
  Use the model's continuous curves as a starting point. Tune crew opportunity and calm pace with real
  firefighting evidence. Pool draw data and batch visible flight instances. Flight, draw and landing share
  identity. A sprite that never landed cannot explain a spot fire. The ember drive has no threshold or
  warning letter. At normal zoom a downwind threat should be legible even with its source near the screen edge.
- **Local fire weather.** A broad hot front feeds a coherent lofting column. It draws nearby surface air
  toward the hot area, bends nearby plumes and embers in that local flow and makes a conspicuous local smoke
  pall. Drive size, loft and inflow continuously from active heat and exposed geometry. Distance, source
  burnout and roof obstruction damp it. Decouple sound from individual flecks. Mix a nearby crackle up to
  a sustained roar with the same heat and wind. This is the first visible local fire weather. Mobile
  vortices, pyrocumulus storms and red lightning, black rain into water, planetary circulation and
  world-scale effects need their own scope after the local version works.
- **Deliberate ignition.** Use a direct light-fire order and a thrown burning rag with a cinder and smoke
  trail. Give immediate queue feedback and visible success or a plain reason for failure. Resolve on the
  actual landed cell and its depth. Support suitable dry ground fuel, declared liquid and declared
  creatures or devices as sources. Read native combustion and suppressant rules. A water pulse fights
  exposed wood and grass without granting the same response on all liquids. The first version includes
  deliberate preparation of a firebreak, with ordinary orders and wetting. Scheduled crew back-burning
  and automatic planning are later work.
- **Hot walls.** A fiercely heated stone or metal wall conducts bounded heat to its far face over time.
  Radiant exposure and ignition of suitable fuel touching that face read the same wall state. Show a local
  heat cue with the shimmer on. Cooling, distance and weak heat brake the effect. Shared air still treats
  that wall as sealed. Preserve the wall and its room separation.

## Plumes, rooms, cover and health

- Outdoor sources feed nearby coherent puffs with visible grass and dark tar looks, including declared
  weather banks and the blast's lingering smoke. Wind moves and disperses each puff. Paint the same
  sampled density used by breath, eye effects and sight. Loose puffs can pass overhead. At pawn height
  sealed room boundaries and solid decks block transfer, and ports allow bounded exchange. Use real
  roof, deck height, doorway and wall reads. Deck fire stays at its real depth. Grates allow upward exchange.
- Indoors keep a roof, head and low store per connected space. Smoke collects high first and reaches pawns
  as it fills. Every source needs a path out. In ordinary conditions an open exterior door is about enough
  for a campfire. A larger or dirtier fire needs a chimney or smoke hole. Use directed exchanges tied to open
  boundaries. A door can also admit smoke from outside. A sealed, initially clean room beside a plume
  shelters; a sealed room that holds the source fills. Clean air and mixing disperse or remove exposure.
- Cough, eye sting, watering or an obvious eye response, then choking or retreat and collapse mark an
  escalating dose. Eyes read the current irritant and ease in clean air. Irritated eyes reduce the pawn's native
  Sight and its ordinary dependent aim. Goggles protect the eyes. Clear the shot line in this comparison so
  the shooter effect is visible independently of the cloud's vanilla cover rule. Pawns seek a reachable safer
  destination out of a severe plume. A breathing pawn at risk receives an actionable warning letter
  early enough to order a retreat before collapse or death. Latch each episode, clear only after recovery,
  and save the latch. Reuse native protection reads and one exposure decision per pawn per sample.
  Harmful gas and smoke can kill. Vanilla gas kinds retain their own effects, including the harmless
  breathing default of BlindSmoke. The default keeps lungless pawns immune to lung dose. Closed, protected
  eyes use their own protection. Keep exposure bounded by time in the air, gear and clean air.
- **Vanilla smoke baseline.** Read the local installed 1.6 decompile's `Verse.ShotReport.HitReportFor` and
  `Verse.AI.AttackTargetFinder.BestAttackTarget`, with `RimWorld.Building_TurretGun` setting
  `LOSBlockableByGas`. A BlindSmoke cell on the shot line applies vanilla's single gas factor once
  to eligible shots. Gas-blockable searches use the existing smoke LOS validator. Preserve vanilla's
  accuracy-maluses exemption and targeting flags. Extend those existing smoke-presence predicates to
  read obscuring Ignition smoke at the relevant height, unioned with BlindSmoke. Check clear, vanilla,
  Ignition and overlapping sources on the same shot line. A visible obscuring plume can help cover a
  retreat at the existing cost to sight and gunfire on both sides. Use a hearth or existing gas source to
  stage it. A new smudge-pot tool waits with the fire kit.
- Vanilla gas moves with local wind and uses its existing gas identity, gameplay and decay. Keep movement
  conservative and direction-sensitive. Powered large fans produce bounded local motion in the direction
  they face. Allow a gas corridor to clear when there is a real exhaust path. A sealed outlet cannot make
  mass disappear. No additional oxygen system, back-draught or flashover.
- **Red sun.** Sample optical density of the pall along the light path. Move sunlight, sky and lit water
  toward amber then red with density, and recover in clear air. Keep map readability and existing shadow
  geometry. This first sky response leaves solar output and plant growth to their existing rules.

## Ash, blasts and heat shimmer

- A declared ash storm drives fall and drift with wind, collects depth on exposed surfaces and leaves a
  sparse saved ash layer alongside sand, water and snow. Use actual ash surface height for drawing and
  movement. Ordinary ash leaves grass visible, while ash hides very small plants and deep ash hides low
  plants. Plants remain alive in their real growth state. Call Moving Dunes' burial/recovery path through
  one adapter with the actual ash depth and a stable payload identity. Keep a visible mound over buried
  loose things. Sweeping and rain lower depth, reveal or recover the exact things and restore travel.
  Charring and recent-burn effects read the shared front and burn record. Track cause and actor (unknown
  when none is available), position and time through spread, reload and extinction. Offer a mod read
  without a player report or map mark. Keep watered deep-ash fertility in Pyrelands and fresh-burn soil
  effects available through the contract.
- A broadcast hot blast can send its air path past the fire cells. Open doors attenuate, and a closed door
  or solid wall shelters. The same air reach places smoke/soot and tests whether exposed fuels can catch.
  Use a type and event identity to limit duplicate notices. Basic Explosive Knockback still owns the
  throws, instant show and planned push. At handoff its optional soot calls Ignition. Hot blast
  ignition and lasting smoke remain Ignition's responsibility. Use the same flash handoff for declared
  liquid ignition groups and gas. Forward affected cells, strength and cause once. No new throw from
  Ignition. Gas of an undeclared kind has no inferred flammability.
- **Heat shimmer.** Make it a visible sign of heat, with a clear comparison against cool air. Above hot
  outdoor surfaces use the shared [Direct Sun geometry](../../RimMandrake/unified_direct_sun_heat_2026-10-19.md)
  and the actual surface heat. A flame and an active hot stove or smelter can shimmer indoors. A hot wall
  radiates from its hot face. Other mods declare a provider through the small HeatSource reader on
  IgnitionLaw. Bound the distortion to air above the source, with a narrow wavering edge, layered motion
  and soft falloff. Use refraction over visible background detail. Preserve silhouettes, selection,
  labels, smoke threat and near-camera readability. Build the court with fire, shade and sun on matching
  surfaces, an idle and working indoor stove and smelter, and a foreign declared source. Compare at normal
  play zoom and zoomed in, through heating and cooldown, with the camera held and then moving. Tune the
  visible scale and falloff until hot moving air reads separately from smoke, water and a screen-wide blur.
  Keep a renderer fallback that preserves readable heat and map interaction on the supported game path.

## Settings, save and load

Plain on/off switches default on for wind enhancements and readers, moving fire and its embers, fire weather,
fire orders, hot walls, smoke and indoor ventilation, breathing and eye effects, smoke cover, gas drift and
fan airflow, blast aftermath, ash, red sun and shimmer. Embers ride the moving fire switch. When fire is on,
every fire has them. Each switch describes downstream effects. Off restores the relevant vanilla path or
stops the added source and lets its residual effect clear in a safe, visible way. With all off, vanilla fire,
gas, targeting and controls are playable. Keep installed buildings and stored payloads recoverable. Label
new-map-only controls if any become necessary. Offer named wind and prevailing-bearing controls, smoke danger
and ventilation tuning, and a shimmer strength control. Defaults are the intended game. Per-feature settings
do not break contract callers. Disabled or missing providers use the defaults in [contracts.md](contracts.md).

Save cause, fuel consumption, front and pending heat links, current wind state, active ember flights and
randomness, puff mass and room layers, exposure/letter episode, ash depth/buried IDs and event deduplication.
Rebuild disposable indices and room geometry after load. Give missing fields in existing saves safe defaults.
Adopt existing vanilla fires once. Persist pending actions so a reload neither doubles a warning/flash nor
loses buried supplies. Switching off preserves a playable save. Uninstall with Ignition-owned buildings,
orders, airborne state or buried contents present needs explicit recovery guidance and a clean-save path.
Prove on a copied older save before claiming full save compatibility.

## offline simulation

Yes. Continue using [the kept simulator](../../specs/2026-12-01-ignition-engine-proof/one_page.md) as a
copy of the physics. It exercises calm through hard wind, heading changes, local sources, fire and fuel
residence, dry through wet ground, burnable and bare breaks, crew timing, continuous landings, puff drift,
roof-down fill/clear, door capacity and active workloads. Keep the engine and continuous ember suites in the
test loop. Use shipped kernels against fake ticks/map/rooms for rule invariants, event deduplication,
case tables and save round trips once implemented. Compare the copy with live traces of head and flank after
a turn, actual ember flights and landings, the head-height footprint of a leaning plume, and the one-hearth
open/shut/dirty-room contrast. Keep measured values in tests and tuning, outside bars.

The simulator does not decide the camera, game sound, combat path, dose/time to escape, actual job choice,
fan placement usability, effect of dressing a pawn, ash burial recovery, save integration or rendered tick
cost. Use the cheapest live state read or staged scene that decides each. On quiet maps do no full-map scan:
sleep sparse queues until weather/emissions or active readers need work. Budget and stagger plume indexing and
room exchange, merge nearby puffs with conserved mass, and index fire, hot things and ash by active chunks.
Measure idle, one large fire, many simultaneous fires and a reload/clear on the same small list, including
render time, path queries and inactive maps. Report inferred long duration properties as inferred. Size
numbers from the Python proof do not establish live cost.

0.2.0 (2026-12-06): **yes**, in the same form (the shipped kernels against a fake map and clock) for the new rules with
many cases and slow live tests: the edge chooser for an incoming fire (wind angle, fuel, blocked edges, calm, declared
prevailing bearing), the ash-storm rule (wind strength, roof, depth, reload), soot (laid on things and pawns, worn,
washed, restored paint), and the foam-path gate (switch off in mid-aim, sleeping carrier). Tenant mod declarations run
as fixtures against the same shipped kernels. **No**, for looks (storm sheets, smoke banks, soot, the fire-start mark),
for the doubled-effects census (two loaded mods on one vanilla method), and for the hot wall behind a real front: live
scenes and captures decide those.

## Builder entry

Use the ordered test table and scenes to build tests first. Stage 2 checks the specification. The builder
owns the later cards for this version in one unit, through offline work, the report-card judge, and live
acceptance as gates allow. Use pinned proof rows through reloads. Readiness records the actual path and
any blockers. Stage 1 ends with the written lock. Art needs design time on the plume, ember arcs, ash
states, wind readers, wall heat and shimmer. Build and stage them in the later cards.
