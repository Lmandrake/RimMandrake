# Ignition 0.1.0: build state

One row for each locked bar and each effect of `plan.md` and `contracts.md`, with `built`, `partial` (what is missing is
named) or `UNREAD` (only the live game can decide it), and where it lives. Paths are under `src/RimMandrake/Ignition/Source/`
unless named. The census of 2026-12-03 read the plan against the code; this run built every row the census found `not
built` and every `partial` row whose missing part was code, test first.

- `UNREAD` rows are looks and live readings; the live plan (`live_plan.md`) and the early-look save decide them.
- `partial` rows that remain name art (its own class of work, `CLAUDE.md` §Art) or a cost that the live pass measures first.
- "fixture-only caller": a contract entry that only an Ignition fixture calls today; `contracts.md` accepts that until the
  adopting mod declares.

Counts: UNREAD 6, built 107, partial 5.

| row id | source | effect | state | where |
|---|---|---|---|---|
| bar_turning_wind | bar Turning wind | Read gust, lull and turn from a small plume, windsock, vane or turbine facing. | built | sock, vane and turbine draw their facing and lean (turbine pointer on, Game/Comps.cs WindReaderPatch); the campfire plume is painted (Game/SmokePaint.cs). Art is placeholder; art is its own class of work |
| bar_fire_edge | bar Fire edge | Hold a grass fire at a wet or bare break; see the flank become the head when the wind turns. | built | Game/Fire.cs:TickFire,WetCell,CanIgnite; Kernel/RM_FireEdgeKernel.cs |
| bar_continuous_embers | bar Continuous embers | Sparks rise and settle in calm; glowing embers arc downwind and light fuel across a break. | built | glowing ember heads with fading trails drawn each frame from the live flights, batched (Game/Comps.cs RM_IgnitionDraw.EmberGlow) |
| bar_fire_weather | bar Fire weather | A broad hot fire raises a smoke column and draws ground air toward it. | built | column loft and inflow (Game/FireWeather.cs); the smoke is painted; column flecks are placeholder art |
| bar_fire_orders | bar Fire orders | Order a fire or throw a burning rag and see fuel catch where it lands. | built | Game/FireOrders.cs:FloatMenuOptionProvider_RM_FireOrders; Game/Jobs.cs:JobDriver_RM_LightFire,RM_Projectile_BurningRag |
| bar_hot_wall | bar Hot wall | See a fierce fire heat a stone/metal wall's far face enough to harm pawns or light touching fuel. | built | conduction, radiant harm, ignition; the hot face shimmers (Kernel/RM_SkyKernel.cs RM_ShimmerKernel.WallFace, Game/HeatAshSky.cs TickShimmer) |
| bar_fire_weather_smoke | bar Fire and weather smoke | See where fire/weather smoke goes; tell a thin grass plume from a dense tar bank. | built | puffs painted by material (Game/SmokePaint.cs SectionLayer_RMSmoke, Kernel/RM_SmokePaint.cs) |
| bar_clean_shelter | bar Clean shelter | Keep a room clear of an outside plume, or vent a hearth by door, chimney or smoke hole. | built | room stores and ports; indoor head and roof layers painted (SectionLayer_RMSmoke) |
| bar_breathing_eyes | bar Breathing and eyes | Warning time to retreat; visible eye sting and breathing worsening; protection and clean air help. | built | native ToxGas keeps its vanilla harm; Ignition warns, stages and routes on it (RM_BreathingRule.HarmDose); shut eyes protect (RM_BreathingRule.EyeProtection) |
| bar_smoke_cover | bar Smoke cover | Cross behind thick smoke; shot and target reads respond to smoke in the line. | built | Game/Cover.cs:Patch_GasUtility_AnyGas_IgnitionSmoke,Patch_ShotReport_HitReportFor_Watch |
| bar_gas_fan | bar Drifting gas and fan | Point a powered fan down a gas corridor and see gas drift out an open outlet. | built | Game/Fan.cs:TickGasDrift,RM_CompGasFan; Defs RM_GasFan |
| bar_blast_wakes | bar Blast wakes | A hot blast leaves downwind smoke, soot where it reaches and new fire on exposed fuel. | built | soot, ignition and the lofted blast smoke (painted) |
| bar_ash_recovery | bar Ash and recovery | Ash drifts onto paths; a mound marks buried supplies; clearing ash recovers them. | built | drift, path cost, plant hiding; burial through Moving Dunes' cache under the ash depth provider (Game/DunesAdapter.cs, MovingDunes DuneBurialUtility.RegisterDepthProvider) |
| bar_black_safe | bar The black is safe | A fleeing pawn or animal retreats into cooled black when route and air are safe. | built | refuge choice on flee; a running flee to a black that turned unsafe is re-routed (Game/Black.cs ReassessFlees, RM_BlackSafetyKernel.Reassess) |
| bar_red_sun | bar Red sun | Sky and light on water warm toward red with smoke and clear as it disperses. | built | Game/HeatAshSky.cs:TickSky,UpdateSky,TintSky,Patch_SkyManager_CurrentSkyTarget |
| bar_heat_shimmer | bar Heat shimmer | Shimmer over a sunny hot surface and over a fire, stove or smelter indoors. | built (look UNREAD: needs a live view) | Game/HeatAshSky.cs:WriteSourceHeat,TickShimmer,ThrowShimmer |
| bar_mod_settings | bar Mod Settings | Switch off effects one by one and keep playing with all off. | built | RM_IgnitionSettings.cs:ToKernelSettings; per-tick S.*Enabled gates |
| bar_fight_shelter_recover | bar Fight, shelter and recover | Read a turning fire, pull a crew into clean air, reclaim supplies after the ash. | built | the rows above |
| flagship_scene | plan intro | Windy grass fire beside a colony: flame shows wind, crew contains, flank turns, shelter, sweep and recover. | built | the rows above |
| early_look_keeper | plan Early look | One keeper with a grid key for the stations and a shimmer-court view; optional. | UNREAD: a staging act, needs the live game | src/RimMandrake/Ignition/scenes/sc_shimmer.py (scene exists) |
| black_prefer_spent | plan Scope | During escape prefer nearby cooled spent fuel when route and destination are breathable, cool and passable. | built | Game/Black.cs:BlackRefugeFor (RouteAirSafe, FlameNear, CanReach) |
| black_burn_scar | plan Scope | Mark spent ground with the burn scar itself. | built | Game/Fire.cs:MarkBurned (Filth_Ash) |
| black_reassess | plan Scope | Reassess if a plume, hot wall or new fire makes the black unsafe. | built | Game/Black.cs ReassessFlees |
| black_fallback | plan Scope | With no safe black, ordinary safe routes stay in play. | built | Game/Black.cs:Patch_FleeUtility_FleeLargeFireJob (keeps vanilla target) |
| one_sim_per_map | plan Scope | One simulation per active map and one current wind read. | built | Game/RM_IgnitionMapComponent.cs:MapComponentTick |
| vent_declarations | plan Scope | Accept existing geothermal vent declarations; leave vents/biome odds to owners. | built | Ignition accepts a vent through the HeatSource and SmokeSource declarations (contracts.md); no vent declares yet: each vent's declaration is its owner's at handoff (TerminalBiomes RM_ScaldVent, EnvironmentalHazards VentFlash) |
| neighbours_keep_running | plan Scope | Pyrelands and Explosive Knockback keep their shipped features; FlowWorks owns liquids/decks. | built | Game/Blast.cs (postfix only); Game/Fire.cs:DeclareSpill; Game/GasAndHazard.cs:RegisterDeck |
| dunes_provider_identity | plan Scope | Extend Moving Dunes burial with a saved material/depth-provider identity; ash cache reads Ignition depth, old cache reads sand, shared cell reveals per material. | built | MovingDunes Thing_BuriedCache.depthProvider (saved), DuneBurialUtility.RegisterDepthProvider/TryProviderDepth/BuryThingsAt(...,provider)/CacheAt(...,provider), RM_CacheKernel.ShouldRevealProvided/SameMaterial; fuzz family 'provider' |
| burial_eligibility | plan Scope | Keep Dunes' sand eligibility; ash buries loose exposed supplies, never plants, buildings or pawns. | built | loose, exposed, haulable items not reserved; never plants, buildings or pawns (RM_AshKernel.IsBurialCandidate, Game/HeatAshSky.cs BuryAt). Moving Dunes' home-area and storage exemptions are not taken (live pass 1 read no burial with them) |
| wind_compose | plan Wind | Compose weather strength/bearing, slow bias, gust and lull envelopes and local sources. | built | Game/Wind.cs:TickWind; Kernel/RM_WindKernel.cs:SampleAt |
| wind_range | plan Wind | Any bearing, calm, and levels well past vanilla. | built | Kernel RM_WindLevels.FromVanillaWindSpeed; RM_WindKernel.WeatherCalm |
| wind_prevailing_wander | plan Wind | Prevailing bearing biases the draw; without one, weather wanders. | built | Game/Wind.cs:Prevailing; RM_WeatherWander.Step |
| wind_utinni | plan Wind | Utinni supplies the prevailing ground bearing through Wind. | built (entry; fixture-only caller) | Game/Wind.cs:RegisterPrevailingBearing |
| wind_save | plan Wind | Save the phase and seeds. | built | Game/Wind.cs:ExposeWind |
| wind_shared_vector | plan Wind | One measured cell vector feeds campfire plume, sock, vane, turbine facing, edge and local readers (fountain spray). | built | one vector at a cell for every reader; turbine pointer drawn; plume painted |
| turbine_power_law | plan Wind | Turbine orientation does not rewrite its power law. | built | no patch on the turbine power comp |
| slack_sock_plume | plan Wind | Show a slack sock and an unforced plume in a lull. | built | slack sock in calm; the plume is painted |
| edge_feed | plan Moving edge | Feed vanilla fires into a sparse scheduled front that spends heat credit and fuel and favours downwind. | built | Game/Fire.cs:TickFire; Kernel/RM_FireEdgeKernel.cs |
| edge_links_on_shift | plan Moving edge | Update link directions when the wind shifts. | built | Kernel/RM_FireEdgeKernel.cs |
| edge_safe_ignition | plan Moving edge | Safe ignition query for the Pyrelands clock; no safe site leaves the incident waiting; calm takes the first edge. | built (entry; fixture-only caller) | Game/Fire.cs:TrySelectSafeIgnition |
| edge_game_fires | plan Moving edge | Keep real game Fires where pawns fight and readers expect Fire. | built | Game/Fire.cs:OnKernelIgnited |
| edge_brakes | plan Moving edge | Wetness, firefoam, absent/spent fuel and the submerged guard stop the edge. | built | Game/Fire.cs:IgnitionBrakes; Game/RM_GameIgnitionMap.cs:IsSubmerged,HasFirefoam |
| edge_crew_window | plan Moving edge | A manageable crew window in ordinary wind and a visible reason a dry gale defeats it. | UNREAD: no explicit gale cue in code; whether embers/front make it legible needs a live look | Game/Fire.cs |
| edge_shared_reads | plan Moving edge | Ordinary firefighting; shared reads for routing from fire/severe smoke; foam sprayer handoff; vanilla heat/damage kept. | built | Game/GasAndHazard.cs:WriteHazard; Game/Breathing.cs:CleanAirNear; Game/Patches.cs Extinguish |
| edge_source_ids | plan Moving edge | Establish source IDs before suppressing any overlapping spread path. | built | the one suppressed path is vanilla Fire's own tick spread (Patch_Fire_TickInterval.Ticking); every other TryStartFireIn caller (Pyrelands' burn line and the like) passes Ignition's brakes only (Game/Patches.cs) |
| ember_model | plan Embers | Continuous model: every fire emits in calm and wind; heat sets rate/time aloft; wind drifts; touchdown heat/fuel/dryness decide. | built | Game/Fire.cs:TickEmbers,LaunchAttachedEmbers; Kernel/RM_EmberKernel.cs |
| ember_spotting | plan Embers | Spot past a break after the source dies; water, nonfuel and cold landings brake it. | built | Kernel/RM_EmberKernel.cs landing rule; Game/Fire.cs:TickEmbers |
| ember_look | plan Embers | Calm flights rise and fall close by; hot fire in strong wind throws long glowing arcs. | built | glow arcs (EmberGlow); art placeholder |
| ember_pool_batch | plan Embers | Pool draw data and batch visible flight instances. | built | one pooled matrix list per brightness, Graphics.DrawMeshInstanced (EmberGlow) |
| ember_identity | plan Embers | Flight, draw and landing share identity; no threshold or warning letter. | built | Game/RM_IgnitionSave.cs:LookEmbers; Game/Fire.cs:emberLitSource |
| ember_legible_edge | plan Embers | At normal zoom a downwind threat is legible with its source near the screen edge. | UNREAD: needs a live view (the ember glow is drawn; whether a downwind threat reads at the screen edge is a look) | Game/Comps.cs:RM_IgnitionDraw.EmberGlow |
| fw_column | plan Local fire weather | Hot front feeds a lofting column with inflow that bends plumes and embers; size/loft/inflow from heat; distance, burnout, roof damp. | built | Game/FireWeather.cs:TickFireWeather; RM_FireWeatherRule |
| fw_pall | plan Local fire weather | A conspicuous local smoke pall. | built | painted overhead loft and placeholder column flecks; art owed |
| fw_sound | plan Local fire weather | Sound decoupled from flecks: crackle to sustained roar with heat and wind. | built | RM_IgnitionFireRoar mixed by RM_FireWeatherRule.RoarOf (heat and wind) per burning area (Game/FireWeather.cs UpdateFireSound); heard: a live look |
| fw_exclusions | plan Local fire weather | No vortices, pyrocumulus, red lightning, black rain or world effects. | built (correctly absent) | none |
| order_light_fire | plan Deliberate ignition | Direct light-fire order from an upwind stand cell. | built | Game/FireOrders.cs:StandCell; Game/Jobs.cs:JobDriver_RM_LightFire |
| order_rag | plan Deliberate ignition | Thrown burning rag with cinder and smoke trail. | built | Game/Jobs.cs:JobDriver_RM_ThrowBurningRag,RM_Projectile_BurningRag.Tick |
| order_feedback | plan Deliberate ignition | Immediate queue feedback; visible success or a plain failure reason. | built | Game/FireOrders.cs:Patch_JobTracker_TryTakeOrderedJob_FireOrders; Game/Jobs.cs:ShowRefusal |
| order_landed_cell | plan Deliberate ignition | Resolve on the actual landed cell and its depth (decks). | built | Game/Jobs.cs:RM_Projectile_BurningRag.Impact |
| order_sources | plan Deliberate ignition | Dry ground fuel, declared liquid and declared creatures/devices as sources; native combustion and suppressant rules. | built (declared entries fixture-only) | Game/Fire.cs:DeclareGroundFuel,DeclareSpill,SubmitFireAttempt |
| order_water_pulse | plan Deliberate ignition | A water pulse fights wood and grass without treating all liquids alike. | built | Game/Jobs.cs:JobDriver_RM_WetGround; Game/Fire.cs:WetCell,DeclareSpill |
| order_firebreak | plan Deliberate ignition | Firebreak prep with ordinary orders and wetting; no scheduled back-burn yet. | built | Game/FireOrders.cs float menu |
| hotwall_conduct | plan Hot walls | A heated stone/metal wall conducts bounded heat to its far face; cooling, distance, weak heat brake it. | built | Game/HeatAshSky.cs:TickHotWalls; RM_HotWallRule.Step |
| hotwall_same_state | plan Hot walls | Radiant exposure and ignition of touching fuel read the same wall state; air still sealed. | built | Game/HeatAshSky.cs:RadiantAt,HasTouchingFuel |
| hotwall_cue | plan Hot walls | Show a local heat cue with shimmer on. | built | the face shimmer |
| plume_puffs | plan Plumes | Outdoor sources feed coherent puffs (grass, dark tar, weather banks, blast smoke) that wind moves and disperses. | built (sim) | Game/Air.cs:TickAir,CollectFireEmissions,RegisterSmokeSource; Kernel/RM_PlumeKernel.cs |
| plume_paint | plan Plumes | Paint the same sampled density that breath, eyes and sight read, with grass and tar looks. | built | SectionLayer_RMSmoke |
| plume_layers_decks | plan Plumes | Puffs pass overhead; sealed rooms and solid decks block at pawn height; ports bound exchange; deck fire at real depth; grates exchange up. | built | Game/Air.cs:SmokeLayer,overheadPlumes,underDeckPlumes,portShare |
| room_store | plan Plumes | Roof/head/low store per connected space; smoke collects high first. | built | Kernel/RM_RoomExchangeKernel.cs; Game/Air.cs:BuildRooms |
| room_ports | plan Plumes | Every source needs a way out: open door for a campfire, chimney/smoke hole for more; doors admit outside smoke; sealed clean room shelters. | built | Game/Air.cs:BuildRooms (RM_CompRoomVent, doors) |
| health_escalation | plan Plumes | Cough, eye sting/watering, choking or retreat, collapse. | built | Defs RM_SmokeInhalation,RM_EyeSting; Game/Breathing.cs |
| eyes_sight | plan Plumes | Eyes read current irritant, ease in clean air, cut native Sight and aim; goggles protect. | built | Defs RM_EyeSting capMods; RM_SmokeGoggles; RM_SmokeProtectionExtension |
| retreat_letter | plan Plumes | Pawns seek safer air; early actionable letter; latch episode, clear after recovery, save the latch. | built | Game/Breathing.cs:MaybeAvoid; Game/Comps.cs:RM_CompBreathingWatch (episodeOpen,warned saved) |
| native_protection | plan Plumes | Reuse native protection reads; one exposure decision per pawn per sample; harmful air can kill. | built | Game/Breathing.cs:Sample |
| vanilla_gas_effects | plan Plumes | Vanilla gases keep their own effects; BlindSmoke harmless to breath. | built | ToxGas harm is vanilla's alone (HarmDose) |
| lungless_eyes | plan Plumes | Lungless immune to lung dose; closed, protected eyes use their own protection; exposure bounded. | built | lungless skip the dose; shut eyes use their own protection |
| cover_baseline | plan Vanilla smoke baseline | Ignition smoke joins vanilla's single BlindSmoke factor and LOS validator once; exemptions kept; four line cases checked. | built | Game/Cover.cs (3 patches) |
| gas_drift | plan Plumes | Vanilla gas moves with local wind, conservatively, keeping identity and decay. | built | Game/Fan.cs:TickGasDrift; RM_GasDriftRule |
| gas_fan | plan Plumes | Powered large fans make bounded motion where they face; corridor clears through a real exhaust; sealed outlet keeps mass; no oxygen system. | built | Game/Fan.cs:RM_CompGasFan |
| redsun_tint | plan Red sun | Pall density along the light path moves sun, sky and lit water to amber then red; recovers; glow, shadows and growth untouched. | built | Game/HeatAshSky.cs:TickSky,TintSky,UpdateSky |
| ash_fall | plan Ash | Declared ash storm falls and drifts with wind; sparse saved layer beside sand/water/snow. | built (fall entry fixture-only) | Game/HeatAshSky.cs:RegisterAshFall,EmitAsh,ExposeAsh |
| ash_height | plan Ash | Use actual ash surface height for drawing and movement. | partial: movement and plant hiding read the depth; the draw is vanilla ash filth from a visible depth, not by height | art owed: plan.md names ash states as art needing design time |
| ash_plants | plan Ash | Ordinary ash leaves grass; hides very small and, deep, low plants; plants live on. | built | Game/Patches.cs Plant.Print; RM_AshKernel.HidesPlant |
| ash_burial_adapter | plan Ash | Call Moving Dunes burial/recovery through one adapter with actual ash depth and stable payload ID. | built | RM_DunesAdapter.BuryAsh/RegisterAsh/IsCandidate/RevealAshAt |
| ash_mound_recover | plan Ash | Visible mound over buried things; sweep and rain lower depth, recover exact things, restore travel. | built | the ash cache reveals on Ignition's ash depth (sweep: at once; rain: at its rare tick) |
| burn_reads | plan Ash | Charring and recent-burn effects read the shared front and burn record. | built | RM_IgnitionBurnRead.At/RecentBurn/FrontCount/FrontCentre (Game/BurnRead.cs; RM_BurnRead) |
| burn_lineage | plan Ash | Track cause, actor (unknown if none), position, time through spread, reload and extinction; a mod read, no report or map mark. | built | cause and actor saved per cell after extinction (Game/Fire.cs ExposeFire) |
| fresh_burn_contract | plan Ash | Pyrelands keeps watered deep-ash fertility; fresh-burn soil effects available through the contract. | built | RM_IgnitionBurnRead.RecentBurn |
| blast_air | plan Blasts | Hot blast air path past fire cells; open doors attenuate; closed door/wall shelter; same reach places soot and tests fuel. | built | Game/Blast.cs:SubmitBlast,BlastTransmission; RM_BlastAftermathKernel.Reach |
| blast_dedup | plan Blasts | Type and event identity limit duplicate notices, saved. | built | Game/Blast.cs:ExposeBlast (blastDedup) |
| blast_ek_handoff | plan Blasts | EK keeps throws and push; its optional soot calls Ignition; no new throw from Ignition. | built (entry; EK not yet calling) | Game/Blast.cs:SubmitBlast |
| flash_handoff | plan Blasts | Same flash handoff for declared liquid groups and gas; undeclared gas not flammable. | built (entry; fixture-only caller) | Game/Blast.cs:SubmitFlash |
| flash_forward | plan Blasts | Forward affected cells, strength and cause once. | built | RM_IgnitionAirWave.Flash, published once per accepted group (Game/Blast.cs SubmitFlash) |
| shimmer_sources | plan Heat shimmer | Shimmer over sunlit hot surfaces (Direct Sun), flames and active stove/smelter indoors, declared HeatSource. | built | Game/HeatAshSky.cs:WriteSourceHeat,TickShimmer |
| shimmer_hot_wall | plan Heat shimmer | A hot wall radiates shimmer from its hot face. | built | RM_ShimmerKernel.WallFace |
| shimmer_look | plan Heat shimmer | Bounded wavering edge, layered motion, soft falloff, refraction; silhouettes and labels kept. | UNREAD: needs a live view (pawn cells zeroed in code) | Game/HeatAshSky.cs:ThrowShimmer |
| shimmer_court | plan Heat shimmer | Court with fire, shade, sun, idle/working stove and smelter, foreign source; compare zooms, heat-up, cooldown, camera moves; tune. | UNREAD: scene file exists, the comparison needs the live game | scenes/sc_shimmer.py |
| shimmer_fallback | plan Heat shimmer | Renderer fallback that keeps heat readable. | built | a heat glow when the refraction fleck is missing (ThrowShimmer) |
| settings_switches | plan Settings | 13 plain switches default on; embers ride moving fire; each describes downstream effects. | built | RM_IgnitionSettings.cs |
| settings_off | plan Settings | Off restores vanilla or stops the source and its residue clears safely and visibly; all off is playable; payloads recoverable. | built (visible clearing UNREAD live) | RM_IgnitionSettings.cs; Game/Fire.cs:TryIgnite fallback; Game/HeatAshSky.cs:TickAsh |
| settings_controls | plan Settings | Named wind and prevailing controls, smoke danger, ventilation and shimmer strength; contract defaults when off or missing. | built | RM_IgnitionSettings.cs:ToKernelSettings |
| save_fields | plan Save | Save cause, fuel use, front and links, wind, ember flights and RNG, puffs and room layers, episode, ash and buried IDs, dedup. | built | burn cause and actor saved |
| save_rebuild | plan Save | Rebuild indices and room geometry after load; safe defaults for missing fields; adopt vanilla fires once; pending actions persist. | built | Game/RM_IgnitionMapComponent.cs:LookInts; Game/Fire.cs:AfterLoadFire |
| uninstall_guidance | plan Save | Explicit recovery guidance and a clean-save path for uninstall with Ignition state present. | built | About.xml: switch off, let clear, deconstruct, save, remove; ash caches open by themselves once Ignition is gone |
| old_save_proof | plan Save | Prove on a copied older save before claiming full compatibility. | built: no claim | 0.1.0 makes no save-compatibility claim (About.xml makes none); the copied-older-save proof is owed before such a claim |
| sim_in_loop | plan offline simulation | Keep the simulator, engine and ember suites in the test loop; kernels against fake maps. | built | src/RimMandrake/Ignition/selftest_ignition.py |
| sim_live_compare | plan offline simulation | Compare the copy with live traces (head/flank after turn, ember landings, plume footprint, hearth rooms). | UNREAD: live act | none offline |
| perf_quiet_map | plan offline simulation | On quiet maps do no full-map scan; sleep until work. | partial: the black step visits spent cells only; the wind, sky, hazard and gas-adapter steps still pass over the map's arrays | their cost is read in the live pass (live_plan.md, the tick-cost reading); restructured only if that reading shows a cost |
| perf_budget | plan offline simulation | Budget/stagger plume and room work, merge puffs with conserved mass, index by active chunks. | partial: puff budget and merge built; no stagger, no chunk index | Kernel/RM_PlumeKernel.cs:PuffBudget |
| perf_measure | plan offline simulation | Measure idle, one large fire, many fires, reload/clear, render, paths, inactive maps. | partial: no offline row | the live plan reads tick cost idle and with a large fire |
| art_design | plan Builder entry | Designed art for plume, ember arcs, ash states, wind readers, wall heat, shimmer. | partial: all placeholder (vanilla flecks, solid quad tail); no Textures folder | Game/Comps.cs:RM_IgnitionDraw |
| c_wind | contract Wind | Read vector/calm at cell and tick; register local sources, prevailing, forcing and gust bounds; neutral when off. | built | RegisterGustBound (Game/Wind.cs; RM_ContractRules.BoundGust) |
| c_gassource | contract GasSource | Register emission identity, kind, rate, reachable cells; per-kind harm, cue and flash eligibility; native adapter. | built | RegisterGasSource (Game/GasAndHazard.cs; RM_ContractRules.GasPerCell); native GasGrid adapter |
| c_ignitionlaw | contract IgnitionLaw | Submit fire attempts; read fuel/wetness/suppression/depth; accept declared fuel/liquid/creature sources; HeatSource. | built (fixture-only callers) | Game/Fire.cs:SubmitFireAttempt,DeclareSpill,DeclareGroundFuel,RefusalReason; HeatAshSky.cs:RegisterHeatSource |
| c_breathingharm | contract BreathingHarm | Head-height exposure with native gear reads; eye coverage separate; never double-charge. | built | HarmDose: no double charge |
| c_ashandburn | contract AshAndBurn | Read front, count/centre, burned cells, timing, cause/actor; register ash fall and soot; Dunes burial; recent-burn reads. | built | burn read, recent burn, Dunes burial |
| c_smokesource | contract SmokeSource | Declare emissions with material/mass/heat/height; sample one state for density, optics, eyes, breath; draw matches. | built | declare, sample and paint |
| c_airwave | contract AirWave | Query air-connected cells and attenuation; receive deduped blast notice; publish one flash notice per group. | built | RM_IgnitionAirWave.Reach and .Flash |
