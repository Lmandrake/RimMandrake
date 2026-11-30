# Smoke as a visible entity: every place the game engages smoke, and where smoke should live

Item: `RIMMANDRAKE_CENSUS_SMOKE_EVERY_PLACE_BEFORE_ENTITY_DESIGN`. Written 2026-11-29, about 6:00 PM PST, offline, by a
detached helper of the BENCH seat. This page proposes. It opens no version, locks no bar and edits no next-version
list. It is an input to the FlowWorks and Pyrelands next-version scopes, which are his steps with the Conductor.

Number tags: **MEASURED** (read or counted, source named), **ESTIMATE** (a judgement, with its basis), **UNMEASURED**
(not looked at, or could not look).

The short answer is at the end of section 4.

## 1. His words

From the OWNER shard, item `RIMMANDRAKE_RECORD_PYRELANDS_WALK_TWO_HIS_FINDINGS_LIVE`, note of about 5:42 PM PST
2026-11-29 (his walk of Pyrelands 0.2.0 on ArchSmall):

> "I'm still walking the Pyrelands with you. The Pristine Firehawk feather looks great. All the art looks good and was
> already approved. The grass under ash, the growth of grass... all pass. I validate in the smoke review (different
> savegame provided to me) that the Hediff is applied, but there's no discernible visual signal that there's smoke in
> the air. So this is a pass for this version, but the next version must richly engage smoke. We need it all over. Tar
> in FlowWorks needs to produce smoke when it burns. Terrain fires should as well, with smoke plumes you don't want to
> breathe. Ambient smoke enters the screen during events like Choking smoke. So smoke as an entity needs to enter the
> game. I suspect it's all part of FlowWorks myself, but your design comments would be welcome on all other places we
> already engage smoke in the game design or will do so, plus where we already do. Next version I'd also like to watch
> an ash storm bury everything like snow."

Earlier words that this page builds on (each from the file named, not re-read from the ledger):
- FlowWorks walk of 2026-11-25, station 75 (`design/specs/2026-11-27-tar-smoke-gas-on-wind/design.md` §1): *"It should
  also make horrible smoke (burning tar produces choking smoke that should blow with the wind). That's a big area likely
  for the next version of FlowWorks: gas flows in the air with and without wind, sealed in rooms, and the effects they
  have. What a beast of a mod."*
- The Sump's tar fire, 2026-09-02 (`design/concepts/TheSump/design.md`): *"Not kill outright, just burns like normal
  fire. But yes, toxic thick smoke that obscures and produces coughing and stinging eyes and stink."*
- Pyrelands, 2026-11-13 (`src/RimMandrake/Pyrelands/Defs/WeatherDefs/Smoke.xml`): *"the choking smoke that sometimes
  come as its own weather"*.

**The design that already exists.** The Designer wrote a FlowWorks 0.2.0 draft on 2026-11-26/27:
`design/specs/2026-11-27-tar-smoke-gas-on-wind/design.md` (item `RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND`,
closed as a design). It designs a gas field, one wind law, one "smoke in the lungs" condition, eleven bars and four
questions for him. This page does not repeat it. This page widens its scope from tar to "all over", and asks again
where the engine lives.

## 2. The census

### 2a. Code and defs under `src/` (read 2026-11-29)

"State": **built** = code or defs exist (it does not say tested); **designed** = in a design text only; **idea** = his
words or a draft line, no design. "On screen now" is read from the code; nobody looked in the game for this page.

| Mod | What the smoke is | State | On screen now | What it does to a pawn | Source |
|---|---|---|---|---|---|
| Pyrelands | Choking smoke weather `RM_FE_Weather_Smoke`, hediff `RM_FE_SmokeChoke` ("smoke in the lungs": coughing, choking, gasping) | built, 0.2.0, bar `pyre_smoke_weather_chokes` | Vanilla `WeatherOverlay_Fog` tinted ochre by the sky colour, sky glow capped at 0.75. He saw no discernible smoke. | Breathing down 0.10 to 0.35, Moving down 0.05 to 0.15 (MEASURED, the hediff def); only under open sky; roof protects; `ToxicEnvironmentResistance` (a gas mask) protects; cannot kill | A weather roll, weight 3 in the biome table (MEASURED, `Pyrelands.xml`) |
| Pyrelands | Grass and terrain fire smoke | built (vanilla only) | Vanilla `Fire` puffs: one grey `Smoke` fleck per fire now and then, **and none at all once the map has 15 or more fires** (MEASURED, RimSage `Fire.cs`, `FireCountParticlesOff = 15`). A real Pyrelands burn has more than 15 fires, so it shows no smoke (ESTIMATE ~95%, from the burn mechanics; fire counts UNMEASURED). | nothing | Fire |
| Pyrelands | Ash fall, cinderfall, ash drift, black rain | built | Own two-layer weather overlays (flakes, streaks), ash cover drawn by `SectionLayer_PyrelandsAsh`, ash dust printed on grass | none from the air (ash lies on the ground; see section 7) | Weather, and each burnt cell |
| Pyrelands | Fire-hawks "see smoke" | built | nothing | none | They read Fire things, not smoke (`JobGiver_RUT_FireHawkSeekBurn.cs`) |
| FlowWorks | Burning tar, oil, chemfuel, astrofuel (`RM_LiquidFire`, the sheet fire) | built, 0.1.0 (passed at his walk 2026-11-29 3:15 PM PST: MEASURED, the stage record and tag `mod/FlowWorks/v0.1.0`) | Flame (vanilla fire art on the non-ticking `RM_LiquidFlame`) and fire glow. **No smoke**: the flame Thing never ticks, so it throws nothing (MEASURED, `FlowWorks_LiquidFire.xml` `tickerType Never`; `RM_LiquidFire.cs` throws only `ThrowFireGlow`) | fire and heat only | Liquid fire |
| FlowWorks | Tar smoke and gas on the wind | designed (draft 2026-11-27; next-version entry in `design/concepts/FlowWorks/version/next_version/README.md`) | nothing yet | proposed: smoke in the lungs, up to collapse and (his choice) death; sight loss | Burning liquid |
| FlowWorks | A failed liquid reaction vents gas (`RM_LiquidReaction`, `ventGas` default ToxGas, 40) | built | vanilla tox gas cloud | vanilla tox buildup (Biotech) | A vat |
| FlowWorks | River steam ribbons (`RiverSteamHook`, `SmokeGrowing` flecks), coloured steam flecks, boiling water puffs | built | rising pale ribbons and puffs | none (decoration) | Hot water |
| FlowWorks | A thrown flame that trails cinders and smoke | idea (his walk 5, next version) | sparks only today | — | Flame toss |
| Explosive Knockback | Blast smoke column `RM_KnockbackBlastSmoke` (six textures), setting `showSmoke` | built | a dark column that boils up, pales, leans and thins; capped at 90 puffs a second map-wide (MEASURED, `RM_KnockbackShow.cs`) | none | An explosion |
| The Forge | White plume fronts (`RM_ForgePlumeFronts`) | built | vanilla BlindSmoke cloud on the gas layer, puddles | shots through it at 0.7 accuracy (vanilla); felt heat raised so vanilla heatstroke acts | Quench steam off crusting lava |
| The Forge | Gas-wash phase of the forge cycle; Dhoggur swell puffs; red fog, volcanic ash, forge still, boiling rain weathers | built | vanilla fog overlays; puffs | accuracy (weathers); fire (gas wash lights flammable ground) | Cycle, creature, weather |
| Cauldron (held) | Vent gas: **its own byte grid** beside vanilla's, vanilla's diffusion ported, a drift on a heading that changes once a day, burns into vanilla ToxGas (`RM_VentGas.cs`, `Kernel/RM_VentGasKernel.cs`) | built, untested live | own `SectionLayer_Gas` subclass | when lit: fire and tox gas | Natural vents |
| Cauldron (held) | Vapour bank weather; a creature that bursts into ToxGas; flora that sprays gas when hit | built | fog; tox cloud | accuracy; tox | Weather, creature, plant |
| Environmental Hazards | Thing gas kit: `RM_BaseGas`, `Gas_Damaging`, `Gas_Transmuting`, `CompActiveGasEmitter` (one `Verse.Gas` Thing per cell) | built | a gas sprite per cell | damage or a hediff per def | Emitter buildings, plants |
| Environmental Hazards | Threshold smoke column (`RM_MapComponent_ThresholdSmokeColumn`): one big fleck at the centroid while 20 or more blaze cells live | built | one tall column | none | Lit tar blaze cells |
| Environmental Hazards | `GameCondition_EnvironmentalWeather` with `RM_HediffComp_EnvironmentalExposure`: the shared "unroofed pawns take a hediff while this sky lasts" engine | built; used by 9 GameConditionDefs in 7 mods (MEASURED, XML parse of `src/`) | whatever the weather draws | a hediff per def, unroofed only | Weather or condition |
| Environmental Hazards | Ancient smoke vent ports (vanilla `CompAncientSmokeVent`); a vent burst that throws smoke | built | vanilla `AncientSmoke` flecks; darkened skies | none | Vents |
| Environmental Hazards and Terminal Biomes | Scald steam weather (`RM_WeatherOverlay_ScaldSteam`: vanilla fog plus two cloud layers of our own), the steam carrier, the steam devil column, the Scald vent (harmless gas emitter) | built | steam clouds, a column of puffs | the steam carrier's hediff, unroofed | The Scald's boil |
| RimUtinni (UtinniPatches) | `RUT_TarBlaze`: a lit tar cell that fills 9 cells with vanilla BlindSmoke and burns for 12 to 24 hours | built | vanilla smoke cloud and the fire graphic | shots at 0.7 accuracy; AI cannot target through it | A lit tar moat (The Sump) |
| The Sump | The smoke wall and the smoke column of a lit moat | designed, partly built: "nothing today makes the promised impassable smoke wall or its column" (MEASURED, `design/concepts/TheSump/design.md`) | BlindSmoke from `RUT_TarBlaze` only | accuracy only | Lit tar |
| Long Shade | Smoke haze front `RM_SmokeHazeCondition` | built | the light dims (glow 0.6) and shadows lengthen; **no smoke is drawn** (plain `GameCondition`, no overlay: MEASURED, the def) | none | An incident. Open ticket `RIMMANDRAKE_SWITCH_OFF_SMOKE_HAZE_SHADOWS_STAY_GEOMETRY`: the shadow part breaks Direct Sun |
| Greentide | Stench grenade (RotStink); the Roil hot fog weather and Breaklight, with exposure | built | rot cloud; own fog overlay | lung rot exposure (vanilla); exposure hediff | Grenade, weather |
| The Rot | Choking spores (a Thing gas), spore cloud and Sheen conditions, fauna that spray gas when hit, a shroom shell with ToxGas or RotStink | built | gas sprites, vanilla clouds | damage, exposure, tox | Plants, weather, creatures |
| Miasma | Miasma haze and the breath-tide weathers (vanilla `WeatherOverlay_NoxiousHaze`), with exposure | built | green-gold haze | mild exposure, cannot kill | Permanent weather |
| Blue Desert | The Haze (hydrocarbon condensate, `WeatherOverlay_SnowGentle`) with exposure; ice fog | built | falling flecks; blinding fog | exposure; accuracy | Weather |
| Wastes | Ash storm `RM_WastesAshStorm` (`WeatherOverlay_SandHard`, a sand rate, a dose); a waste cask that leaks ToxGas | built | a vanilla sand-storm overlay; drift laid by Moving Dunes | a radiation dose in the open; pollution; tox | Weather; a damaged cask |
| Tile Features | Geysers (`RM_CompGeyserGas`): tox gas, rot stink, blind smoke on an on/off cycle | built, placeholder art | vanilla gas clouds | vanilla effects | Vent features |
| Diving Interaction | Chill boil shroud (`ThrowSmoke` flecks) | built | puffs | none | Boiling water |
| Contagion (held) | A grown-limb ability that releases BlindSmoke; the Bloom red fog | built | vanilla smoke; fog | accuracy | Ability, weather |
| Explosive Growth | A plant top that ruptures into a ToxGas cloud | built | tox cloud | tox | A plant |
| Gelatinous Slime (held) | A gene that emits RotStink | built | rot cloud | lung rot exposure | A pawn |
| Propane Lake Mechanics (RimUtinni) | Gas saturation tracker that adds RotStink | built | rot cloud | lung rot exposure | Propane lake |
| Scarlands; Ship Shields (RimUtinni) | The aerosol screen scrubs ToxGas; the particulate screen guards against wind, ash, smoke and sand | built | — | protection | Buildings |
| Watchers | Watcher cues that read vanilla `GasGrid` density | built | — | — | A reader of gas, not a source |
| Rites (RimUtinni) | Nine Faults and the sinking rite throw smoke flecks | built | puffs | none | Rites |
| Leaning Scrub (held); Fever Wood (held); Abyss; Long Hunger | Wind-fog and gray pall; oil-boil haze (own overlay); the Dark and forsaken fog; dune haze | built | overlays | accuracy or exposure per def | Weather |
| Armoury; SWBestiary (RimStarWars) | KotOR grenades and a donor-pack blast with ToxGas; a race that sprays gas when hit | built | vanilla tox cloud | tox | Weapons, creature |

**Mentions that are only a name or a word** (one line each, not rows):
- `src/RimMandrake/ExplosiveKnockback/Patches/RM_Knockback_DamageDefs.xml`: vanilla DamageDef `Smoke` gets throw 0.
- `src/RimStarWars/StarWarsPatches/Patches/WeaponTags_Renormalise.xml`: vanilla `Gun_SmokeLauncher` weapon tags.
- `src/RimUtinni/ResearchRetag/Patches/*.xml`, `src/RimUtinni/PawnFlavor/Patches/PawnFlavorPhase2_ThoughtDef.xml`:
  research and a thought of the third-party Custom Gas Types mod (see 3).
- Smokeleaf, `Ingest_Smoke`, "smoked" lenses, the "dew-smoke" insect, Jawa voice lines: words, not smoke.
- `src/RimMandrake/RimDefDump/Source/RM_SettingsOpenSmoke.cs`: a "smoke test" of settings pages, not smoke.
- `src/RimMandrake/bridgetools/`: bridge tools that set and read gas for tests. They are instruments, not game smoke.
- `src/RimUtinni/PyrelandsMechanics/Source/IncidentWorker_FlameHarvest.cs` (held mod): the word "smoke" in a letter.

### 2b. Design texts

| Doc | What it says about smoke | State |
|---|---|---|
| `design/specs/2026-11-27-tar-smoke-gas-on-wind/design.md` | The FlowWorks air field, one wind law, tar smoke, sealed rooms, "smoke in the lungs", eleven bars, four questions | designed, not built, not answered |
| `design/concepts/FlowWorks/version/next_version/README.md` | Entry `RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND`; his station-84 question "I assume thick smoke is deferred to next version perhaps?"; the flame toss that trails smoke | next-version list |
| `design/concepts/Pyrelands/version/vision.md`, `next_version/scope_proposal_0.2.0.md` | The choking smoke weather and its bar | built in 0.2.0 |
| `design/concepts/TheSump/design.md` | His 2026-09-02 words above; the lit moat's smoke column "visible for a day's travel"; "a long-burning wall of flame and smoke that blocks sight and passage" | designed, the wall and column unbuilt |
| `design/concepts/Cauldron/design.md` | Toxic smoke from a gas fire; "a firefight in vent haze is a firefight in fuel" | built in part |
| `design/concepts/TheForge/design.md` | "herds grazing the smoke"; huge plumes of steam | built in part |
| `design/concepts/Wastes/design.md` | The ash storm: dose, dirty ground, drift and burial, exhumation, on the Moving Dunes engine | built |
| `design/concepts/LongShade/` | The smoke calendar's haze act; the ash act was cut on 2026-10-23 | built |
| `design/Jawa/proposals/fire_ecology_deep_design.md` | A big burn makes three wind-skewed bands: embers near, Heavy Smoke (sight and breathing) in the middle, ash fall far downwind; an ember-swarm weather "casting burning embers and smoke everywhere" | idea (draft proposal 2026-08-31) |
| `design/Jawa/proposals/weather_suite_deep_design.md` | A wind-carried plume system, to share with the fire doc's smoke transport | idea |
| `design/Jawa/proposals/tar_pits_deep_design.md` | Tar smoke heavy and persistent, a screening tool; "heavier smoke via the existing Gas/FleckMaker path" | idea |
| `design/Jawa/worldbuilding/vapor_emitter_inventory.md` | Every vent and smoke emitter on Ash'karr; VEE smoke vents and the ancient smoke vent unused | inventory |
| `design/RimMandrake/explosion_mods_characterized_2026-11-12.md` | Third-party mods that touch smoke: Dynamic Effects Forge skips fire smoke particles under a setting; Better Explosions retextures the Smoke fleck; Custom Gas Types adds five gases | measured notes |
| `GUIDING_PRINCIPLES.md`, `design/RimMandrake/biome_rulings.md`, `design/RimMandrake/standing_rulings.md`, `design/V2_DREAMS.md`, `design/pre_design_concepts/` | No design of smoke (MEASURED by search; the same search found "ash" and "smoke test" in them, so it could see) | — |

**What the census shows**: the table has 38 rows over 31 mods (MEASURED, a count of the rows above). We engage smoke,
haze or gas in five unrelated ways (vanilla GasGrid gases, Cauldron's own grid, Thing gas per cell, flecks, weather overlays with an
exposure hediff). No two of them share an air. A pawn in Pyrelands smoke weather and a pawn beside burning tar meet two
different rules, or none. Seven mods give an unroofed pawn a hediff from the sky through the shared Environmental
Hazards class; Pyrelands does the same through its own `MapComponent_RM_SmokeWeather` (ESTIMATE: a judgement from the
rows).

## 3. What RimWorld 1.6 already gives

Read from RimSage (the decompiled 1.6 source and defs) on 2026-11-29.

- **Storage.** `Verse.GasGrid` keeps one `uint` per cell: four gases of one byte each, `GasType` BlindSmoke (bits 0-7),
  ToxGas (8-15), RotStink (16-23), DeadlifeDust (24-31) (MEASURED, `Verse/GasType.cs`, `GasGrid.SetDirect`). **No byte
  is free**: a fifth vanilla gas would need a Harmony rewrite of every reader of that `uint`.
- **Spread.** Each tick, when any gas was ever added, `GasGrid.Tick` visits area/64 cells to dissipate and area/32 cells
  to diffuse, in a fixed random order (MEASURED). On a 250 x 250 map that is 977 and 1,954 visits a tick; on 400 x 400
  it is 2,500 and 5,000 (MEASURED arithmetic on those constants). **BlindSmoke never diffuses**: `TryDiffuseGases` moves
  only tox gas, rot stink and deadlife dust; smoke only dissipates, 4 a visit, half under a roof, much more in vacuum
  (MEASURED, `GasGrid.TryDiffuseGases`, `TryDissipateGases`). So a vanilla smoke cloud stays where it was made and fades.
- **Walls and doors.** `GasCanMoveTo`: a full-fillage edifice blocks gas, a closed door blocks gas (MEASURED, via the
  2026-11-27 draft and our bridge code comments).
- **Wind.** `WindManager` has a speed only. 1.6 has no wind direction, and nothing in `GasGrid` reads wind
  (MEASURED in the 2026-11-27 draft; not re-read here).
- **Drawing.** `SectionLayer_Gas` draws one quad per gassy cell on the `Gas` altitude, with the `GasRotating` shader;
  the vertex colour is the four densities; a section rebuilds when a cell is marked dirty (MEASURED,
  `Verse/SectionLayer_Gas.cs`). Colours are fixed per gas type. The layer is a class a mod can subclass for its own grid
  (Cauldron does). It draws flat on the ground: it does not make a rising column.
- **Flecks.** `FleckMaker.ThrowSmoke` throws the `Smoke` fleck (6 s solid, 3.2 s fade, rises at 30-40 degrees) only
  where motes may spawn (`ShouldSpawnMotesAt`). `Fire.SpawnSmokeParticles` throws one only while the map has fewer than
  15 fires (MEASURED, `Fire.cs` lines 175-235). So a big fire shows no smoke in vanilla.
- **Effects on a pawn.** BlindSmoke: shots through it at 0.7 accuracy (`ShotReport`), AI cannot pick a target through it
  (`AttackTargetFinder`); **no harm to the body**. ToxGas: tox gas exposure and toxic buildup (Biotech). RotStink: lung
  rot exposure. DeadlifeDust: raises shamblers (Anomaly). Gas masks and genes with `immuneToToxGasExposure` protect
  (MEASURED, `Verse/GasUtility.cs`).
- **Hooks a mod can use without a patch.** `HediffComp_SeverityFromGas` (a hediff that grows with one gas's density and
  falls outside it) (MEASURED); `CompReleaseGas`, `CompGasOnDamage`, `CompGasOnDestroyed`, an explosion's
  `postExplosionGasType`, `CompAbilityEffect_ReleaseGas` (MEASURED names, RimSage); `GasGrid.GetDirect`/`SetDirect`/
  `AddGas` (public).
- **Screen-wide smoke.** A `GameCondition` or a `WeatherDef` can draw `SkyOverlay` layers that pan over the whole map.
  Odyssey's `GameCondition_VolcanicAsh` draws a cloud layer and a particle layer, darkens the sky, and gives unroofed
  pawns the `VolcanicAsh` hediff (MEASURED, `GameCondition_VolcanicAsh.cs`). Odyssey's `AncientSmokeVent` throws big
  `AncientSmoke` flecks and causes `DarkenedSkies` (MEASURED, the def). Biotech's noxious haze is a sky overlay and a sky
  colour (MEASURED). Our Pyrelands overlay comment records that vanilla's light streaks and flakes vanish on dark ash under
  a dim sky (`PyrelandsWeatherOverlays.cs`): the same is likely true of the tinted fog he did not see (ESTIMATE ~70%).
- **Legacy Thing gas.** `RimWorld.Gas` is a Thing per cell with an expiry; Environmental Hazards builds on it.
- **Burial.** `ThingDef.hideAtSnowOrSandDepth` hides a thing under snow or sand deeper than its value (MEASURED,
  `SectionLayer_Things.cs`, `Plant.cs`). Vanilla sets 0.5 only on wild low plants; items, buildings and pawns are never
  hidden (MEASURED, RimSage search of the defs). Snow and Odyssey sand lie as a mesh with alpha, not as cover over things.
- **A third-party precedent.** Custom Gas Types (`Greg.CustomGasTypes`) adds five gases with their own exposure hediffs
  and three Harmony postfixes on `GasGrid` and `ShotReport`. How it stores them is UNMEASURED (not read). It ships no
  licence, so we cannot absorb its code.

## 4. Where smoke should live: the options and their costs

All three options keep his list: tar smoke, terrain-fire plumes you do not want to breathe, ambient smoke on screen in
events, smoke "all over". All three need the same parts, in some form:
- **a source**: something that burns, a weather, an event, a vent;
- **an air**: where the smoke is, cell by cell, so a roof, a wall and a door matter;
- **a look**: a plume that rises (flecks), smoke that lies (a gas layer), and a screen-wide overlay for a weather;
- **a lung**: one "smoke in the lungs" condition (Pyrelands already has one by that name), read from the air, so a mask,
  a roof and a sealed room work the same for every source.

### Option A: smoke is part of FlowWorks (his suspicion; the 2026-11-27 draft's recommendation)

- **The player gets** everything in the draft: tar and liquid fire smoke, wind, sealed rooms, one lung. For the other
  sources, each mod emits into the FlowWorks field.
- **Each emitting mod declares**: a smoke declaration on its own defs (the fire, the weather, the explosion), against a
  contract that FlowWorks owns. Pyrelands declares on its weather and on vanilla `Fire` cells of its fires.
- **Which mod must be loaded for Pyrelands smoke to show**: FlowWorks. Baroque Biomes already depends on FlowWorks
  through the composed union of its members' dependencies (Environmental Hazards and The Forge name
  `mandrake.rm.flowworks`), so wherever Pyrelands loads, FlowWorks loads too (ESTIMATE ~85%: read from
  `biomes_compose.py` and the members' About.xml; the built About.xml was not opened). Explosive Knockback does not depend
  on FlowWorks (MEASURED, its About.xml).
- **Rough size**: the draft's FlowWorks 0.2.0 list, plus emitters for vanilla fire, the weather overlays and an
  explosion hook. FlowWorks today is about 130,000 lines of C# in 377 files (MEASURED, `wc`, without selftests).
- **Risk**: FlowWorks 0.1.0 passed on 2026-11-29 and its 0.2.0 is not opened (MEASURED, the stage record; `VERSION.json`
  still reads locked, and an earlier text of this page read that as not passed). Pyrelands' next smoke, The
  Forge's, The Sump's and Explosive Knockback's all wait for FlowWorks 0.2.0 to open, build and pass. "No mod waits for
  another mod" holds for walks, not for builds, but the effect is the same: one queue for every smoke. The largest mod
  grows larger.
- **Rules**: GUIDING_PRINCIPLES entry 1 holds (the field acts by fire, roof and wind on every map). §A need that crosses
  two mods holds (FlowWorks is the acting mod; each item's mod declares). Mod Settings hold (FlowWorks' page gets the
  smoke switches; every other mod keeps a plain on/off for its own emission). Performance: the draft's empty-field rule
  makes a map with no smoke pay nothing.
- **Where his suspicion is right**: gas is a fluid. Sealed rooms, vents, doors, pits and a heavy gas that sinks into a
  pit are FlowWorks' own world, and tar smoke is FlowWorks' own emission. A pipe that carries gas would also be
  FlowWorks'.

### Option B: smoke is a small mod of its own that owns one contract (the Moving Dunes and Direct Sun pattern)

- **The player gets** the same as A.
- **The precedent is already in the repo**: Moving Dunes is a small engine (about 3,800 lines with its selftests,
  MEASURED) composed into Baroque Biomes. Wastes binds to it by a guarded patch (`RM_Wastes_MovingDunesBinding.xml`:
  a material def, a `DuneFieldExtension` on the biome, a `DuneWeatherExtension` on the storm), and its ash storm drifts,
  buries and exhumes with no code of Wastes. Direct Sun is planned the same way: one engine, a pure function, other mods
  declare.
- **Each emitting mod declares**, on its own defs, one extension of the contract, skipped when the engine is absent:
  - a ThingDef that is a source while spawned: vanilla `Fire` (the engine's own patch, since it owns the act), FlowWorks'
    `RM_LiquidFlame` (one per burning cell already exists, so no FlowWorks code must call the engine), `RUT_TarBlaze`,
    a vent;
  - a WeatherDef or GameConditionDef that fills the open air while it lasts (Choking smoke, the Long Shade haze, the
    Forge's weathers);
  - a DamageDef that leaves smoke after a blast (Explosive Knockback's column becomes real smoke for a while).
  The declaration says the smoke kind (a small def: colour, how fast it settles, its lung strength) and the amount.
- **Which mod must be loaded for Pyrelands smoke to show**: the engine. Composed into Baroque Biomes, as Moving Dunes is,
  it adds no entry to the Pyrelands small list (ESTIMATE ~80%: the composition is a packaging step; the choice is his or
  the Conductor's, like Direct Sun's). As a stand-alone mod it adds one entry to each small list that wants smoke.
- **Rough size**: the draft's engine (kernel, field, layer, gas kind def, lung, flee job, shot patch, wind law) without
  the FlowWorks wiring, plus a census check; about the size of Cauldron's vent gas (about 700 lines, MEASURED) plus the
  lung, the overlay and the census check (ESTIMATE: 2,000 to 4,000 lines). FlowWorks' own part shrinks to one extension
  on `RM_LiquidFlame` and `RM_LiquidFlame_Inferno`, and a smoke kind for tar.
- **Risk**: one more pipeline unit and one more settings page; the wind law and the lung must be settled before the
  emitters (they are the contract). A source that is internal state with no Thing (a future one) must call the engine's
  public emit, which is a soft dependency.
- **Rules**: entry 1 holds. §A need that crosses two mods holds in its plainest form: the engine is the acting mod, owns
  the contract and the census check ("every ThingDef that burns, or every WeatherDef labelled smoke, has a declaration
  or a stated none"); no mod names another's items. Mod Settings: the engine's page holds "Smoke is real" (on), "Wind
  moves gas" (on), "Smoke in the lungs can kill" (his question); each emitter keeps its own plain on/off. Entry 4 ("an
  effect that implies harm is true") gets one home: a smoke that looks choking chokes, wherever it came from.
  Performance: the same as A.

### Option C: an extension of what the game has, with no engine of ours

- **The player gets**: vanilla BlindSmoke clouds from fires and tar (`CompReleaseGas` on a fire, as `RUT_TarBlaze`
  does), more `Smoke` flecks (lift the 15-fire limit by a patch on `Fire.SpawnSmokeParticles`), a hediff with
  `HediffComp_SeverityFromGas` on BlindSmoke, and a better sky overlay for Choking smoke (Odyssey's volcanic ash
  pattern).
- **Each emitting mod declares**: nothing shared; each adds vanilla comps to its own defs.
- **Which mod must be loaded**: none beyond the emitter.
- **Rough size**: small (ESTIMATE: a few hundred lines and defs).
- **Risk, and where it breaks the asks**: BlindSmoke never spreads (section 3), so no plume streams downwind and no room
  fills; colours are fixed (pale grey), so tar smoke cannot look like tar smoke; every smoke grenade and smoke launcher in
  the game would choke, a change to vanilla play that is not his ask; there is no wind. On a big Pyrelands burn,
  thousands of BlindSmoke cells give 0.7 accuracy everywhere at once. It meets "smoke you can see" and fails "plumes" and
  "sealed rooms". Entry 1 holds; §A need that crosses two mods is not engaged; GUIDING_PRINCIPLES entry 4 holds only if
  the hediff is added.

### GUIDING_PRINCIPLES entry 2 (a visible effect with no meaning is removed, not confined)

- **A and B hold it.** Smoke that the engine draws has a meaning in play (sight, lungs, wind), so it is no empty effect.
  Pure decoration may stay (entry 2 keeps decorative atmosphere): river steam, rite puffs, the boil shroud. Two of our
  rows come close to the line and the engine gives each a meaning or a plain label of decoration: the Long Shade haze,
  which dims the light but draws no smoke and harms nobody, and the Explosive Knockback column, which looks like a dark
  smoke and does nothing. Under A or B both can declare a thin real smoke. Neither is confined to a biome under any
  option.
- **C holds it only in part.** More vanilla `Smoke` flecks from every fire have no effect in play; they are atmosphere,
  which entry 2 allows. But a dark plume over a burn that suggests "do not breathe this" and does nothing breaks entry 4
  (an effect that implies harm is true), unless the BlindSmoke hediff is added, which then also chokes every smoke
  grenade.

### Comparison

| | A: in FlowWorks | B: its own contract engine | C: vanilla only |
|---|---|---|---|
| Plumes on the wind, sealed rooms | yes | yes | no |
| Tar smoke looks like tar smoke | yes | yes | no |
| One lung for every source | yes | yes | only for BlindSmoke |
| Pyrelands smoke waits for FlowWorks 0.2.0 | yes | no | no |
| New mod and pipeline unit | no | yes (small) | no |
| FlowWorks' share of the work | all of it | one extension and a smoke kind | none |
| Third-party smoke (smoke launcher) changed | only if he says so | only if he says so | yes, always |

### Recommendation

**Option B: one small air engine that owns the smoke contract, composed into Baroque Biomes like Moving Dunes, with
FlowWorks as its first and largest emitter.**

The reason: most of the smoke he asked for is not FlowWorks' smoke. Terrain fires, the Choking smoke weather, ash, the
Forge's steam, blast smoke and the Long Shade haze come from Pyrelands, The Forge, Explosive Knockback and Long Shade.
Under A each of those waits for FlowWorks 0.2.0, which is not opened, and the largest mod grows. Under B the
emitters declare on their own defs, each at its own next version, and FlowWorks keeps its own part small: one extension
on the flame Thing it already spawns per burning cell. The engine itself is the one in the 2026-11-27 draft (its kernel,
wind law, sealed rooms and lung are good and carry over whole). Only its home moves. B is also the form that the
2026-11-29 rule on needs that cross two mods writes down.

**Pushback on his suspicion, plainly**: he is right that gas is a fluid and that tar smoke, sealed rooms and vents are
FlowWorks' world. He is wrong, on this evidence, that the smoke engine should be inside FlowWorks: that would make one
mod's version gate every smoke in the game. If he still prefers A, A works; the cost is the queue, not the design.

## 5. The first design questions for him

1. **Where does the air engine live?**
   - B (recommended): its own small mod, composed into Baroque Biomes. Gains: no mod waits for FlowWorks; one home for
     the contract. Costs: one more pipeline unit and settings page.
   - A: inside FlowWorks. Gains: no new mod. Costs: every smoke waits for FlowWorks 0.2.0; FlowWorks grows.
2. **Does every fire smoke, vanilla fires included?**
   - Yes (recommended; his "terrain fires should as well"; entry 1): grass, wood and buildings send up plumes and lay
     smoke that harms in thickness. Vanilla's 15-fire limit on smoke goes. Gains: "all over". Costs: a raid with fire now
     brings choking smoke; the plume budget must be tied to what is on screen.
   - Only our sources (tar, Pyrelands burns, events). Gains: vanilla fights stay vanilla. Costs: a burning house
     makes no smoke beside a burning tar pit, which reads false.
3. **Can smoke kill a pawn left in it?** (the draft's question 4, carried)
   - Yes, after coughing, choking and collapse, with a setting to stop at collapse (recommended: a sealed room that fills
     is only a danger if it can kill). Costs: a new way to lose colonists, which needs its alert.
   - No: it stops at collapse. Gains: safer. Costs: the sealed-room danger he named is soft.
4. **Does wind move every gas, vanilla's too?** (the draft's questions 1 and 3, joined)
   - Yes (recommended): one wind law for every mod and every gas, shown in the weather readout; smoke grenades drift.
     Costs: vanilla smoke screens blow away in a gale; seven mods convert their own winds at their next versions.
   - Only our smoke. Gains: vanilla stays vanilla. Costs: a tox cloud stands still beside a drifting plume.
5. **What does "an ash storm buries everything like snow" bury?** (section 7)
   - Low plants hide under deep ash, as under vanilla snow, and loose items are buried by drift and dug out later, as in
     the Wastes (recommended). Costs: it reverses bar `grass_still_seen_under_ash` for deep ash, which he passed today;
     the grass would show again as the ash thins.
   - The ground and loose items only; grass stays drawn at every depth, as today. Gains: today's bar stands. Costs:
     "everything" is not buried.

## 6. Offline simulation: yes or no, and why

**Yes**, for the engine, as the 2026-11-27 draft says (its section 10): gas movement is physics with many cases (wind,
calm, rooms, doors, rain, vacuum), and each live check costs a staged scene. The form is the real kernel, Verse-free,
against a fake grid, a fake room map and a fake clock, as Cauldron's `RM_VentGasKernel` runs in `CauldronFuzz.cs`. It
covers drift along the bearing, calm-air pall, walls and doors, sealed rooms, rain washout, the lung's severity rule and
the empty-field cost. Option B adds one offline check: the contract census over the def dump (every source def has a
declaration or a stated none). **No** offline simulation for the look (the plume, the overlay, whether he can see it),
the pawn AI and the tick cost on a real map: those are live, and the look is his walk.

## 7. The ash storm

**What Pyrelands ash does now** (read from code and defs, not from evidence files):
- Ash is Odyssey's sand grid on an ash map (`PyrelandsAshSand.cs`, his card of 2026-11-08 "Rebuild ash on vanilla
  sand"). Ash fall lays it through vanilla's own path at sand rate 1.2, about 0.048 depth a game hour (MEASURED, the code
  comment and `AshFall.xml`); cinderfall at 0.54; a burnt cell gets one drift level (0.25). An ash fall lasts 25,000 to
  70,000 ticks (MEASURED, `AshFall.xml`), so a long fall can reach full depth (ESTIMATE, 0.048 x up to 28 hours).
- Dry ash lasts about ten days; black rain clears a full cover in about 2.5 hours; colonists clear it with vanilla's
  clear-snow-and-sand job.
- It is drawn by `SectionLayer_PyrelandsAsh` as a pale, frayed sheet that lies in the ground's ripples; grass is
  printed with an ash-dust overlay; footprints take in ash deep enough.
- Grass stays drawn and grazeable at every ash depth on purpose (`hideAtSnowOrSandDepth` 9999 on Quickgrass and Ember
  Grass; bar `grass_still_seen_under_ash`, passed at his walk today).
- The weathers are ash fall, cinderfall, ash drift and black rain. **No Pyrelands weather is an ash storm**, and no
  Pyrelands bar names a storm, burial or drift (MEASURED by search of `bars.md`, `vision.md`, `polish.md` and the
  next-version list).

**What is missing between that and "an ash storm buries everything like snow" that he can watch**:
- **A storm weather.** Wind, a dark moving sky and ash that falls fast: a rate several times ash fall's, with an
  overlay he can see on dark ash (the Pyrelands overlay classes already solve that look for ash fall).
- **Burial.** Today nothing is hidden: vanilla hides only low wild plants under sand, and Pyrelands turned that off for
  its grass. Moving Dunes already buries loose items under deep drift and returns them when the drift erodes
  (`DuneBurialUtility.BuryThingsAt`, `Thing_BuriedCache`), and the Wastes ash storm binds to it with a guarded patch.
  Pyrelands can bind the same way: an ash material, a `DuneFieldExtension`, a `DuneWeatherExtension` on the storm. Moving
  Dunes is already composed into the same package (MEASURED, `Biomes.compose.json`).
- **A clash to settle first.** Moving Dunes draws its own sand layer (`SectionLayer_DuneSand`) and Pyrelands draws ash
  with `SectionLayer_PyrelandsAsh` while it silences vanilla's sand layer. On one map only one may draw. Moving Dunes
  also sets the hide depth of every plant still at the vanilla default at startup; Pyrelands met that already (the
  Quickgrass comment). UNMEASURED: whether a bound ash map draws twice or not at all.
- **Things that read deep ash**: buildings and walls do not drift over; a pawn in deep ash moves slower (sand path cost
  already does this, MEASURED in the comment); a roof keeps it out.
- **A way to watch it**: a station on his walk map with the storm forced and the clock running, as the smoke station
  was staged.

## 8. What this page did not look at

- The game: no live look; every "on screen now" is read from code (UNMEASURED in the game).
- The numbers of fires in a real Pyrelands burn (UNMEASURED), the tick cost of any gas or fleck (UNMEASURED), and the
  built About.xml of Baroque Biomes (not opened; the FlowWorks dependency is an ESTIMATE).
- How Custom Gas Types stores its gases (not read).
- The `in_game/**/evidence/` folders and logs, by the brief.
- Design folders other than those named in section 2b were searched by word only; rows came from the lines found.
- `src/RimMandrake/Utils/small_list.py check` on this machine resolves 0 mods for all 6 mods with small lists (could not
  look: the tool resolves against a mod set that this machine's clone does not hold). So the small lists' contents were
  read from `TIERS` in `modset_builder.py`, not resolved.

## Found, not fixed

- `design/concepts/Pyrelands/version/next_version/README.md` said "Today the RM_Pyrelands weather table holds no smoke
  weather". That was false after 0.2.0 built `RM_FE_Weather_Smoke`. Corrected in this run to a dated statement.
- `RIMMANDRAKE_SWITCH_OFF_SMOKE_HAZE_SHADOWS_STAY_GEOMETRY` (open): the Long Shade haze lengthens shadows, against
  Direct Sun. Under option B the haze becomes an air declaration (dim light, real thin smoke) and the shadow factor goes;
  that ticket's recommendation is unchanged.
- Seven wind conventions: the six the draft lists, and Explosive Knockback's smoke, which leans by wind speed at a fixed
  screen angle with no bearing (`RM_KnockbackShow.cs`). One wind law (question 4) would cover it.
