# The base game's ancient scenery is off on every new map (2026-12-31)

His words, 2026-12-31 9:05 AM PST: "We really must turn off all these ancient pipelines and other ridiculous objects from vanilla
game and add only our own salvage objects."

**The rule.** A building of the game or its expansions with "Ancient" in its defName is taken off every new map. The one exception
is a row under `kept` in `src/RimMandrake/Wreckage/Defs/RM_AncientLitterDefs/RM_AncientLitter.xml`: it names the object and says why it stays. 129 kinds are swept and 43
stay. An object that a game update adds is off until somebody writes a row for it. A map that exists already is not changed.

**The home.** Wreckage, an engine part of Baroque Biomes (`src/RimMandrake/Biomes.compose.json`). Every list with a biome of ours has it,
and it already owns the placing of wrecks. Mod Settings, "Old Earth scenery of the game", new maps only:

| switch | default |
|---|---|
| the old scenery off | on |
| the sealed ancient dangers off | on |
| the broken house walls off | off |
| the dead exostrider back | off |

## What laid it, and what stops it

One Harmony prefix on `MapGenerator.GenerateContentsIntoMap` sees the step list of every map: land, site, orbit, cave.
"Seen" is the count of swept objects on the measured maps, all switches off.

| path of the game | seen | now |
|---|---|---|
| scatter steps of an ordinary land: ScatterRoadDebris, ScatterCaveDebris, MechanoidRemains, AncientUtilityBuilding, AncientTurret, AncientMechs, AncientLandingPad, AncientFences, AncientPipelineSection, AncientJunkClusters, AncientPollutionJunk | 0 to 93 a map outside the Warscar | the steps do not run |
| Warscar and Odyssey steps: ScarlandsJunkClusters, ScarlandsJunkPrefabs, AncientExcavator, AncientDrillPlatform (and its asteroid twin) | 314 on the Warscar | the steps do not run |
| ScatterShrines, the sealed ancient danger | not counted: it is walls, caskets and foes | off, a switch of its own |
| AncientExostriderRemains, start of the mechanitor's quest | first map only | off, a switch brings it back ("No mechanitor.", 2026-08-29) |
| marks of the world map (tile mutators): junkyard, quarry, warehouse, garrison, refinery, launch site, ruins | 81 to 1252 | the place comes; the sweep empties it of the swept kinds |
| layouts and prefabs of sites, quests, caves and orbit | 35 to 1054 | the same |
| ancient roads: barriers and lamp posts | inside the counts of the lands | swept; the road surface stays |
| ScatterRuinsSimple, broken house walls | stone and wood, no Earth object | stays by default: our lands ask for ruins. A switch turns it off |
| our own templates, clusters and prefabs that named vanilla objects | 531 in the start yard of Zeddo alone | recast to our wrecks or plain furniture |

## What stays, and why

| kept | why |
|---|---|
| fortified walls, blast doors, emergency lights | the body, the doors and the light of a ruin |
| hermetic, security and sealed crates, safe, component boxes, slag boxes, chemfuel canister | loot that a site or a quest counts on |
| terminals, comms console, uplink | a crew hacks them: they open doors, start a quest or end one |
| grav engine, grav reactor, terraformer, hatch and its exit | the thing that the site is about |
| transport pods, cryptosleep caskets and pods | they still fly; sleepers lie in them |
| fuel node, mining charge, explosives crate, armoured turret, gestator tank | a live danger of the place |
| heat, smoke and tox vent | the mark promises them |
| two dead guns of the Warscar | they still turn after whoever walks past |

No picture of ours exists for these yet, so they show the game's own.

## Our own objects in their place

- A land with a wreck field of its own keeps it. A land without one gets no scatter: what falls where people travel is cleaned away
  (his card of 2026-10-03).
- Where a place loses swept things under the open sky: 1 wreck of ours for 8, at most 10, none under 8.
- A tile with the world map's junkyard mark (`Junkyard`): 37 to 62 wrecks on a map of 250, in clusters (58 counted on the last build). A tile with the old quarry mark (`AncientQuarry`): 2 to 5, besides the share above.
- The start yard of Zeddo: 221 pieces and 45 fortified walls, from 531 vanilla things.
- The density slider of the wreck fields scales the first two.

## The counts, before → after, same tile

Measured 2026-12-31 in the headless game NomadH1 (`src/RimMandrake/rimflow/game_names.py`) by `src/RimMandrake/Wreckage/prove_no_ancient_litter_live.py --both`. "Ours" counts only names with "Wreck".

| land or mark | before | after | ours |
|---|---|---|---|
| LongShade | 59 | 0 | none |
| Wastes | 93 | 0 | WastesWreckHull 10, WastesWreckTank 3 |
| mark Junkyard | 1157 | 0 | ContagionWreckFragment 22, LongShadeWreckSpeeder 10, WindVaporatorWreck 10, WreckedCart 2, CrawlerTreadWreck 4, WreckedSkiff 10 |
| Stillsand | 0 | 0 | StillsandWreckHull 1, StillsandWreckTank 3 |
| LeaningScrub | 89 | 0 | WindVaporatorWreck 3 |
| Warscar | 314 | 0 | PumpingStation_Wrecked 1, WarscarWreckFrame 4, WarscarWreckHull 8 |
| SleepingIce | 49 | 0 | NightsideWreckHull 19, NightsideWreckTank 27 |
| Pyrelands | 77 | 0 | PumpingStation_Wrecked 1 |
| WeepingStones | 74 | 0 | none |
| RustCathedral | 59 | 0 | none |
| Miasma | 70 | 0 | none |
| TheRot | 77 | 0 | RotWreckFrame 6, RotWreckHull 10 |
| Greentide | 72 | 0 | none |
| mark AncientQuarry | 81 | 0 | ContagionWreckFragment 3, LongShadeWreckSpeeder 1, WindVaporatorWreck 3, WreckedCart 2 |
| mark AncientWarehouse | 592 | 0 | StillsandWreckHull 4, StillsandWreckTank 5, StillsandWreckTread 4 |
| mark Stockpile | 158 | 0 | WindVaporatorWreck 3 |
| mark AncientGarrison | 458 | 0 | WastesWreckHull 11, WastesWreckTank 7 |
| mark AncientChemfuelRefinery | 546 | 0 | ContagionWreckFragment 4, LongShadeWreckSpeeder 3, WindVaporatorWreck 2, WreckedCart 1 |
| mark AncientLaunchSite | 207 | 0 | StillsandWreckHull 6, StillsandWreckTank 7, StillsandWreckTread 2 |
| mark AncientInfestedSettlement | 102 | 0 | WindVaporatorWreck 3 |
| mark AncientRuins | 983 | 0 | WastesWreckHull 14, WastesWreckTank 6 |
| mark AncientRuins_Frozen | 1252 | 0 | NightsideWreckHull 20, NightsideWreckTank 21 |
| mark AncientUplink | 70 | 0 | none |
| mark AncientHeatVent | 83 | 0 | none |
| mark AncientSmokeVent | 0 | 0 | StillsandWreckHull 2, StillsandWreckTread 2 |
| mark AncientToxVent | 80 | 0 | WindVaporatorWreck 3 |
| mark AbandonedColonyTribal | 50 | 0 | none |
| mark AbandonedColonyOutlander | 66 | 0 | none |
| mark RM_DerelictClusters | 61 | 0 | WarscarWreckFrame 2, WarscarWreckHull 2 |
| mark RUT_ZeddosYard | 0 | 0 | ContagionWreckFragment 69, LongShadeWreckSpeeder 6, StillsandWreckHull 2, StillsandWreckTread 2, WarscarWreckFrame 68, WarscarWreckHull 14, WindVaporatorWreck 6, WreckedCart 14, CrawlerTreadWreck 10, WreckedSkiff 6 |
| mark RSW_PodracerWreck | 83 | 0 | FreshLandspeederWreck 1 |
| mark RSW_DeadCaravan | 83 | 0 | WreckedSkiff 1 |
| mark RSW_RoadWarehouse | 84 | 0 | none |

| site | before | after | ours |
|---|---|---|---|
| AncientComplex | 1054 | 0 | LongShadeWreckSpeeder 2, WindVaporatorWreck 1, WreckedCart 2, CrawlerTreadWreck 1, WreckedSkiff 4 |
| AncientComplex_Mechanitor | 529 | 0 | none |
| OpportunitySite_Satellite | 150 | 0 | none |
| AncientStockpile | 370 | 0 | ContagionWreckFragment 1, CrawlerTreadWreck 1, WreckedSkiff 2 |
| AncientAltar | 69 | 0 | none |
| WorshippedTerminal | 59 | 0 | WreckedCart 2, CrawlerTreadWreck 1, WreckedSkiff 2 |
| Archonexus | 59 | 0 | WreckedSkiff 1 |
| GravshipWreckage | 67 | 0 | CrawlerTreadWreck 1, WreckedSkiff 1 |
| AncientReactor | 450 | 0 | LongShadeWreckSpeeder 1, WindVaporatorWreck 1, CrawlerTreadWreck 1 |
| FrozenTerraformer | 150 | 0 | none |
| CrashedMechanoidPlatform | 100 | 0 | none |
| MechanoidRelay | 71 | 0 | CrawlerTreadWreck 1, WreckedSkiff 1 |
| InsectLair | 66 | 0 | CrawlerTreadWreck 1, WreckedSkiff 1 |
| AbandonedSettlement | 37 | 0 | none |
| Opportunity_SurveySite | 44 | 0 | LongShadeWreckSpeeder 1 |
| OpportunitySite_AncientLaunchSite | 47 | 0 | none |
| OpportunitySite_AncientGarrison | 35 | 0 | none |
| OpportunitySite_AncientChemfuelRefinery | 35 | 0 | none |
| OpportunitySite_AncientWarehouse | 35 | 0 | none |
| OpportunitySite_AncientInfestedSettlement | 35 | 0 | none |
| ItemStash | 37 | 0 | none |
| BanditCamp | 40 | 0 | none |
| Outpost | 37 | 0 | none |
| WorkSite_Mining | 43 | 0 | none |
| DownedRefugee | 35 | 0 | none |
| DistressCall_Fleshbeasts | 37 | 0 | none |
| OrbitalAncientPlatform | 304 | 0 | none |
| OrbitalMechanoidPlatform | 41 | 0 | none |
| Opportunity_AbandonedPlatform | 263 | 0 | none |
| Opportunity_MechanoidPlatform | 55 | 0 | none |
| Opportunity_OrbitalWreck | 553 | 0 | none |
| OrbitalFugitivePlatform | 268 | 0 | none |

| orbital or asteroid object | before | after | ours |
|---|---|---|---|
| AsteroidBasic | 1 | 0 | none |
| AsteroidMiningSite | 0 | 0 | none |
| OrbitalItemStash | 40 | 0 | none |
| Mechhive | not proved | not proved | none |

| quest, accepted, its site entered | before | after | ours |
|---|---|---|---|
| OpportunitySite_AncientComplex | 336 | 0 | ContagionWreckFragment 4, WindVaporatorWreck 4, WreckedCart 2 |
| Hack_WorshippedTerminal | 66 | 0 | none |
| Gravcore_AncientReactor | 640 | 0 | LongShadeWreckSpeeder 2 |
| Gravcore_AncientStockpile | 406 | 0 | LongShadeWreckSpeeder 1, WindVaporatorWreck 1 |
| Gravcore_FrozenTerraformer | 138 | 0 | none |
| Gravcore_OrbitalAncientPlatform | 362 | 0 | none |
| Gravcore_MechanoidRelay | 89 | 0 | none |
| Gravcore_CrashedMechanoidPlatform | 127 | 0 | none |
| OpportunitySite_OrbitalWreck | 626 | 0 | none |
| OpportunitySite_Satellite | 182 | 0 | none |
| Opportunity_AncientStructureLaunchSite | 330 | 0 | RotWreckFrame 9, RotWreckHull 11 |
| SurveySite | 90 | 0 | DesalPlant_Wrecked 1, PumpingStation_Wrecked 1, WreckedCart 1 |
| GravshipWreckage | 78 | 0 | PumpingStation_Wrecked 1 |

Each quest stood in the same state with its map made as in the unchanged game. With the switches off the same proof is red: Long Shade 39
left, a junkyard 1049, an ancient complex 1070, an orbital platform 288.

The map of the mechhive is not proved. Made without its last quest, the unchanged game cannot drop that map again. The same sweep runs
on it, since every map goes through the one patched method.

## What is missing: the wish list

- New salvage kinds. 60 folders of finished Star Wars pictures wait in `src/RimStarWars/StarWarsPatches/art_source/RSW_Junk/` (speeders,
  haulers, walkers, engines, containers, a dropship hull); each needs a def of its own.
- A crane of the Hutts, a big dropship hull, a goods crate and a lamp of ours: the yard of Zeddo (`RUT_ZeddosYard`) and our templates want them.
- Our own pictures for the kept objects, for `RM_WM_Distillation_Wrecked` and for the three buildings of
  `src/RimUtinni/StructureInjectionsRUT/Defs/CathedralDescent/ThingDefs_CathedralDescent.xml`, which still show the game's pictures.
- The shadow of the frame and hull wrecks. On bright sand a hard black box shows. It is seen through the ribs of `RM_WarscarWreckFrame` and at the
  corners of `RM_WarscarWreckHull`, 82 times in the yard of Zeddo. The box is the game's own drawing of `graphicData/shadowData`, which every
  wreck family of ours uses.
