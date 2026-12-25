# Plants drawn larger than one cell, by biome (2026-12-25)

Read 2026-12-25 10:28 PST with `python3 src/RimMandrake/HugeThings/large_plant_census.py --names`, from the newest builder run of each biome in HanSolo's
`runs/` (from `src/` where no run exists). The user on Greentide that morning: "Virtually all of these plants need Huge Things to click on properly."

- **Drawn side** is the largest side the plant can have on the map: `graphicData.drawSize.x` times the top of `plant.visualSizeRange`, through its parents.
- **Opted in** means that its def or a patch carries `RM_HugePlantExtension`: its picture is measured and its trunk is solid.
- **Not opted in** means that nothing of it is solid. Huge Things finds a click on its picture by itself (`src/RimMandrake/HugeThings/Source/LargePlantClicks.cs`).
- A plant named by two biomes counts in both rows. A plant row that another mod adds to a biome by a patch is not seen.
- Builds move while runs work. At 07:30 the same tool read 32 plants opted in; Contagion's run then opted in 13 of its own.

| biome mod | build read | plants | larger than 1 cell | of these 2 cells or more | largest | opted in | not opted in | size not read |
|---|---|---|---|---|---|---|---|---|
| Abyss | Abyss-20261222T175920Z | 10 | 8 | 7 | RM_TreeMushroom, 15.2 | 0 | 8 | 0 |
| BlueDesert | BlueDesert-20261222T175906Z | 13 | 2 | 0 | RM_Chimeglobe, 1.1 | 0 | 2 | 0 |
| Cauldron | Cauldron-20261222T175924Z | 16 | 12 | 4 | RM_GiantAgariTox, 9.0 | 0 | 12 | 0 |
| Contagion | Contagion-20261222T180407Z | 23 | 17 | 13 | RM_TentacularPlant, 7.0 | 13 | 4 | 0 |
| CrackedLands | CrackedLands-20261222T180354Z | 14 | 5 | 2 | RM_CrackedThornwood, 4.0 | 0 | 5 | 0 |
| DivingInteraction | src | 2 | 1 | 0 | RM_Glasskelle, 1.2 | 0 | 1 | 0 |
| FeverWood | FeverWood-20261222T180345Z | 22 | 13 | 7 | RM_CorriskTree, 11.5 | 0 | 13 | 0 |
| GelatinousSlime | GelatinousSlime-20261222T175915Z | 4 | 3 | 1 | RM_Plant_Thumbstalk, 2.1 | 0 | 3 | 0 |
| Greentide | Greentide-20261222T175936Z | 26 | 23 | 23 | RM_Greatbole, 16.0 | 23 | 0 | 0 |
| LanternDeeps | LanternDeeps-20261222T175929Z | 12 | 6 | 3 | RM_VellokReed, 2.5 | 0 | 6 | 0 |
| LeaningScrub | LeaningScrub-20261223T203434Z | 30 | 21 | 16 | RM_SweetlineTree, 16.0 | 0 | 21 | 0 |
| LongShade | LongShade-20261223T203454Z | 11 | 4 | 1 | RM_Shadespire, 4.5 | 0 | 4 | 0 |
| LongShadeSecond | LongShadeSecond-20261224T033330Z | 11 | 4 | 1 | RM_Shadespire, 4.5 | 0 | 4 | 0 |
| Miasma | Miasma-20261222T180349Z | 24 | 16 | 9 | RM_Nogtyl, 12.0 | 1 | 15 | 0 |
| Pyrelands | Pyrelands-20261218T222406Z | 5 | 3 | 0 | RM_FE_DeadQuickgrass, 1.4 | 0 | 3 | 0 |
| Scarlands | Warscar-20261222T175911Z | 3 | 1 | 0 | RM_ScorchedStars, 1.3 | 0 | 1 | 0 |
| SleepingIce | SleepingIce-20261222T175932Z | 3 | 2 | 0 | RM_HoarfrostGarden, 1.4 | 0 | 2 | 0 |
| Stillsand | Stillsand-20261220T004219Z | 6 | 4 | 2 | RM_Ollim, 10.5 | 0 | 4 | 0 |
| TerminalBiomes | TerminalBiomes-20261223T230411Z | 54 | 31 | 5 | RM_Thalquith, 7.0 | 0 | 31 | 0 |
| TheForge | TheForge-20261222T175824Z | 5 | 2 | 1 | RM_FirevineTree, 3.8 | 0 | 2 | 0 |
| TheRot | TheRot-20261222T175858Z | 50 | 29 | 22 | RM_Nogtyl, 12.0 | 8 | 21 | 0 |
| TheSump | TheSump-20261222T175902Z | 10 | 6 | 0 | RM_Velloch, 1.3 | 0 | 6 | 0 |
| UtinniPatches | src | 3 | 2 | 0 | RM_CrystalHorn, 1.2 | 0 | 2 | 0 |
| Wastes | Wastes-20261223T220424Z | 9 | 5 | 1 | RM_VaultRoot, 5.0 | 0 | 5 | 0 |
| Webwork | Webwork-20261222T180358Z | 21 | 14 | 8 | RM_JungleTree, 10.0 | 0 | 14 | 0 |
| WeepingStones | WeepingStones-20261222T180402Z | 12 | 4 | 2 | RM_Rockfinger, 4.5 | 0 | 4 | 0 |
| all | | 399 | 238 | 128 | | 45 | 193 | 0 |

## Plants of two cells or more that no mod opted in

- **Abyss:** RM_TreeMushroom 15.2, RM_GiantFibreStalk 7.0, RM_Wickwood 6.5, RM_GlowGlobe 4.0, RM_SicklyGlowMushroom 2.8, RM_GlowberryBush 2.0, RM_GiantGlowGlobe 2.0
- **Cauldron:** RM_GiantAgariTox 9.0, RM_KeeningCordax 4.0, RM_TwistingThornwood 3.6, RM_GiantToxicFlower 2.2
- **CrackedLands:** RM_CrackedThornwood 4.0, RM_Harrovaq 2.4
- **FeverWood:** RM_CorriskTree 11.5, RM_Thulvane 9.5, RM_LumbrelTree 8.0, RM_Iashiphus 4.0, RM_Varnoth 2.5, RM_Sodderel 2.0, RM_GiantLeaf 2.0
- **GelatinousSlime:** RM_Plant_Thumbstalk 2.1
- **LanternDeeps:** RM_VellokReed 2.5, RM_Lantern 2.1, RM_ThrakkCap 2.0
- **LeaningScrub:** RM_SweetlineTree 16.0, RM_DrippingVenomvine 2.4, RM_TwitcherVenomvine 2.4, RM_HollowVenomvine 2.4, RM_CrownVenomvine 2.4, RM_StranglerVenomvine 2.4, RM_WeeperVenomvine 2.4, RM_SleeperVenomvine 2.4, RM_SleeperVenomvineAwake 2.4, RM_LureVenomvine 2.4, RM_RearingVenomvine 2.4, RM_WalkingVenomvine 2.4, RM_HoardVenomvine 2.4, RM_QuenchVenomvine 2.4, RM_SwornVenomvine 2.4, RM_SheddingVenomvine 2.4
- **LongShade:** RM_Shadespire 4.5
- **LongShadeSecond:** RM_Shadespire 4.5
- **Miasma:** RM_Thessamor 6.5, RM_Ollamane 6.5, RM_MangroveTree 3.8, RM_IlbareenDead 3.1, RM_Thrannock 2.6, RM_MangrovePalm 2.5, RM_ParasiticMangrove 2.0, RM_Ilbareen 2.0
- **Stillsand:** RM_Ollim 10.5, RM_KneelOllim 8.0
- **TerminalBiomes:** RM_Thalquith 7.0, RM_Vekkfan 3.6, RM_GlassVeilKelp 2.7, RM_SaltBladeGrey 2.5, RM_SaltBladeTwilight 2.5
- **TheForge:** RM_FirevineTree 3.8
- **TheRot:** RM_Ruskara 5.0, RM_Vellugra 5.0, RM_RecurvedStropharia 5.0, RM_SlimyPholiota 5.0, RM_Shinecap 3.0, RM_DulcisPlant 3.0, RM_GreenArpeau 2.5, RM_NogtylMarsh 2.5, RM_FurnaceCap 2.0, RM_GlowingAgarilux 2.0, RM_LilacBeacon 2.0, RM_WitchesOyster 2.0, RM_AgaricusDomeCap 2.0, RM_FlakespireFungus 2.0
- **Wastes:** RM_VaultRoot 5.0
- **Webwork:** RM_JungleTree 10.0, RM_Kollavane 6.4, RM_Gomphoeria 4.0, RM_Dulloth 2.8, RM_Norrveth 2.8, RM_Brimlock 2.4, RM_Tavrosk 2.2, RM_Vessark 2.0
- **WeepingStones:** RM_Rockfinger 4.5, RM_Talvessar 3.8
