"""ideas.py - the class of every mark on the planet Ash'karr, written by hand. build.py reads it and counts.

One IDEA joins the kinds that are the same thing to a player. Every tile mutator and every landmark that the planet of
2026-12-30 carries is in exactly one idea (build.py stops when one is missing or is named twice).

The four classes (the user's task of 2026-12-30):
  FOLD        the biome's own map generator makes it, on some maps only; the world map says nothing before the landing
  CALLED OUT  it stays on the world map, because a player would move the ship for it
  PHYSICS     it follows from sun, height, water or a river: a rule sets it and nobody places it
  DROP        it leaves the planet

Fields of an idea:
  cls       FOLD | CALLED OUT | PHYSICS | DROP
  title     the plain name of the idea
  mutators  the TileMutatorDefs that are this idea
  landmarks the LandmarkDefs that are this idea
  homes     FOLD: the biomes whose generator makes it (a tile of today outside these loses it)
  rule      CALLED OUT and PHYSICS: the key of the rule in build.py; FOLD and DROP: None
  gets      what the player gets, gains or risks
  shows     what the world map shows after the plan
  why       the reason for the class
"""

S = "RM_Stillsand"; LS = "RM_LongShade"; SCR = "RM_LeaningScrub"; W = "RM_Wastes"; CR = "RM_FloodedCanyon"; PY = "RM_Pyrelands"
WS = "RM_WeepingStones"; GT = "RM_Greentide"; WEB = "RM_Webwork"; FW = "RM_FeverWood"; MI = "RM_Miasma"; CON = "RM_Contagion"
FORGE = "RM_TheForge"; RC = "RM_RustCathedral"; WAR = "RM_Warscar"; CAU = "RM_Cauldron"; ROT = "RM_TheRot"; SL = "RM_GelatinousSlime"
SUMP = "RM_TheSump"; AB = "RM_Abyss"; ICE = "RM_SleepingIce"; BD = "RM_BlueDesert"; UM = "RUT_Umbra"
SCALD = "RM_TheScald"; GREY = "RM_GreySea"; TWI = "RM_TwilightSea"; CHILL = "RM_TheChill"
DRY = [S, LS, SCR, W, CR, PY]
GREEN = [GT, WEB, FW, MI]
DARK = [ROT, AB, ICE, BD, UM]
ALL_LAND = [S, LS, SCR, W, CR, PY, WS, GT, WEB, FW, MI, CON, FORGE, RC, WAR, CAU, ROT, SL, SUMP, AB, ICE, BD, UM]

NAMES = {S: "the Stillsand", LS: "the Long Shade", SCR: "the Leaning Scrub", W: "the Wastes", CR: "the Cracked Lands",
         PY: "the Pyrelands", WS: "the Weeping Stones", GT: "the Greentide", WEB: "the Webwork", FW: "the Fever Wood",
         MI: "the Miasma", CON: "the Contagion", FORGE: "the Forge", RC: "the Rust Cathedral", WAR: "the Warscar",
         CAU: "the Cauldron", ROT: "the Rot", SL: "the Gelatinous Slime", SUMP: "the Sump", AB: "the Abyss",
         ICE: "the Sleeping Ice", BD: "the Blue Desert", UM: "the Auroral Umbra", SCALD: "the Scald", GREY: "the Grey Sea",
         TWI: "the Twilight Sea", CHILL: "the Chill"}

IDEAS = [
    # ------------------------------------------------------------------ CALLED OUT: a player would move the ship for it
    dict(key="old_vault", cls="CALLED OUT", title="Old vault", mutators=["AncientWarehouse", "Stockpile"], landmarks=["AncientWarehouse"],
         rule="old_vault", gets="A sealed store of old goods. Gain: a large haul for the hold. Risk: the store's guns may still work.",
         shows="one icon of the salvage family", why="Salvage is the clan's living: a full store is worth a flight."),
    dict(key="old_garrison", cls="CALLED OUT", title="Old garrison", mutators=["AncientGarrison"], landmarks=["AncientGarrison"],
         rule="old_garrison", gets="An old fort. Gain: weapons and armour. Risk: working turrets and what sleeps inside.",
         shows="one icon of the salvage family", why="Arms are scarce for a clan that trades; the risk is the price."),
    dict(key="fuel_works", cls="CALLED OUT", title="Fuel works", mutators=["AncientChemfuelRefinery"], landmarks=["AncientChemfuelRefinery"],
         rule="fuel_works", gets="An old refinery. Gain: fuel in bulk, which is flights. Risk: its guards; fuel burns.",
         shows="one icon of the salvage family", why="Fuel sets how far the ship can go next."),
    dict(key="launch_site", cls="CALLED OUT", title="Launch site", mutators=["AncientLaunchSite"], landmarks=["AncientLaunchSite"],
         rule="keep_today", gets="Old launch pads with working pods. Gain: pods. Risk: one lies in the Warscar and one in the Rust Cathedral.",
         shows="one icon of the salvage family", why="Both stand where the world definition puts them (section 13.3); both stay."),
    dict(key="old_quarry", cls="CALLED OUT", title="Old quarry", mutators=["AncientQuarry"], landmarks=["AncientQuarry"],
         rule="old_quarry", gets="A worked-out mine with its machines. Gain: ore, old mining machines, a cave for cover. Risk: old charges.",
         shows="one icon of the salvage family", why="Ore and heavy machines in one place; the def needs a mountain, and 22 of today's 26 have none."),
    dict(key="uplink", cls="CALLED OUT", title="Uplink", mutators=["AncientUplink"], landmarks=[],
         rule="uplink", gets="An old mast that talks to orbit. Gain: it shows a hidden place in orbit. Risk: none on the ground.",
         shows="one icon of the salvage family (new: today it has no icon at all)",
         why="It is the door to the orbit layer and the asteroids. Today 81 tiles hold one, and it has no mark of its own on the world map."),
    dict(key="ruins", cls="CALLED OUT", title="Ruins", mutators=["AncientRuins", "AncientRuins_Frozen", "AbandonedColonyTribal", "AbandonedColonyOutlander", "AncientInfestedSettlement"],
         landmarks=["Ruins", "FrozenRuins", "AbandonedColonyTribal", "AbandonedColonyOutlander", "AncientInfestedSettlement", "RUT_ComplexStructures"],
         rule="ruins", gets="A dead town. Gain: walls, small finds, a story. Risk: whatever moved in.",
         shows="one icon of the salvage family; on ice the frozen kind",
         why="The most common old thing: kept, but as the filler of the salvage family, far fewer than today (150 Ruins marks, 68 of them on the Rust Cathedral)."),
    dict(key="junk_field", cls="CALLED OUT", title="Junk field", mutators=["Junkyard"], landmarks=[],
         rule="junk_field", gets="A dumping ground far from any town. Gain: much junk to strip. Risk: low.",
         shows="one icon of the salvage family (new)", why="The plainest reason for a Jawa to land. Inside the Rust Cathedral and the Warscar it is folded: there the whole country is wreckage."),
    dict(key="old_harbor", cls="CALLED OUT", title="Old harbor", mutators=[], landmarks=["Harbor"],
         rule="old_harbor", gets="A dead port on a true bay of the Twilight Sea or the Grey Sea. Gain: salvage and a sheltered beach. Risk: the sea's own.",
         shows="one icon of the salvage family", why="Today all 11 Harbor marks lie on sea-floor tiles and none carries the Harbor mutator: no map holds a harbor."),
    dict(key="oasis", cls="CALLED OUT", title="Oasis", mutators=["Oasis"], landmarks=["Oasis"],
         rule="oasis", gets="Water and green in dry land, far from any river. Gain: water, food, shade, animals that come to drink.",
         shows="the painted oasis picture of the Orbit look", why="On a desert world water is the first reason to move. In the Weeping Stones it is folded: there every map has pools."),
    dict(key="great_cavern", cls="CALLED OUT", title="Great cavern", mutators=["Cavern"], landmarks=["Cavern", "RUT_ColdLavaTube"],
         rule="great_cavern", gets="A mountain hollowed through. Gain: shade from the fixed sun, cover from the search in orbit, room to build under rock. Risk: no siege comes, but what lives in the dark does.",
         shows="one icon of the land family", why="Rock overhead is cover (the three pressures). Today 582 marks say Cavern and 117 tiles hold one."),
    dict(key="rich_lode", cls="CALLED OUT", title="Rich lode", mutators=["MineralRich", "VEE_DeepOreRich"], landmarks=[],
         rule="rich_lode", gets="High ground with far more ore than usual, at the surface and deep. Gain: metal.",
         shows="one icon of the land family (new)", why="Ore is worth a flight only when it is rare: 614 rich tiles today are no call-out."),
    dict(key="sarlacc", cls="CALLED OUT", title="Sarlacc", mutators=["RSW_SarlaccLair"], landmarks=["RSW_Sarlacc"],
         rule="keep_today", gets="A living sarlacc. Gain: a great beast to deal with or to use. Risk: it eats what comes near.",
         shows="its own icon", why="Hand-placed and few; the eight stay where they are."),
    dict(key="dead_sarlacc", cls="CALLED OUT", title="Dead sarlacc", mutators=["RSW_DeadSarlaccCave"], landmarks=["RSW_DeadSarlacc", "RUT_GapingDoom"],
         rule="keep_today", gets="The body of a sarlacc as a cave. Gain: a cave of bone. The Gaping Doom is the named one.",
         shows="its own icon", why="Hand-placed and few; they stay."),
    dict(key="giant_bones", cls="CALLED OUT", title="Giant bones", mutators=["RM_GiantFossils"], landmarks=[],
         rule="keep_today", gets="Skeletons of giant beasts. Gain: bone, a landmark to steer by.",
         shows="one icon of the land family (new)", why="Rare and strange; seven tiles; they stay."),
    dict(key="old_vent", cls="CALLED OUT", title="Old vent",
         mutators=["AncientSmokeVent", "AncientToxVent", "AncientHeatVent", "RM_AncientFreezingVent", "RM_AncientBloodRainVent", "RM_AncientGrayPallVent"],
         landmarks=["AncientSmokeVent", "AncientToxVent", "AncientHeatVent"],
         rule="old_vent", gets="A ruin whose old machine still breathes. Gain: the ruin, and cold on the hot side, heat on the cold side, smoke that hides the ship. Risk: poison, red rain or a grey pall for days.",
         shows="one icon for the family; the tile's text says what it breathes",
         why="One family, six breaths. A player chooses it or steers round it, so the map must say it. Truestore (geysers and vents): an ancient vent is a machine of a ruin and stands only where an ancient ruin stands, so each of these tiles is a ruin too. The 164 heat vents of the Rust Cathedral are folded there."),
    dict(key="named_place", cls="CALLED OUT", title="Named place of the clan's tales",
         mutators=[], landmarks=[], rule="keep_today", gets="A place that the gazetteer names.",
         shows="its own label", why="None of the six RM_Geo places and none of the Ishko places is on today's planet; the row keeps their class for the day they are placed."),

    # ------------------------------------------------------------------ PHYSICS: a rule sets it
    dict(key="sun", cls="PHYSICS", title="Solar power", mutators=["VEE_MoreSolarPower", "VEE_LessSolarPower"], landmarks=[],
         rule="sun", gets="More or less power from a solar panel.",
         shows="nothing; the tile's text gives the sun's height. The lit and the dark half of the globe already say it.",
         why="The sun never moves, so a panel's power is the sun's height over the tile and nothing else (ruling: one Direct Sun). Today 1,116 of the 5,478 tiles under a high sun lack the mark."),
    dict(key="river", cls="PHYSICS", title="River, its start and its mouth", mutators=["River", "Headwater", "RiverDelta", "RiverConfluence"], landmarks=[],
         rule="river", gets="Running water on the map.", shows="the drawn river", why="The river links of the planet decide it; a mark on a tile with no link makes the map fail."),
    dict(key="sea_coast", cls="PHYSICS", title="Sea coast and its shape (bay, peninsula, island, broken coast)",
         mutators=["RM_SeaCoast", "Bay", "Peninsula", "RM_LoneIsland", "CoastalIsland", "Archipelago", "VEE_LoneIsland"],
         landmarks=["Bay", "CoastalIsland", "Archipelago"],
         rule="sea_coast", gets="A beach of the real sea on the real side, in the shape that the coast has on the globe.",
         shows="nothing; the painted coast is the picture", why="The shape of the coast is on the globe already. The game's own Bay, Peninsula and island workers look for the biome Ocean, which this planet does not have."),
    dict(key="relief", cls="PHYSICS", title="Mountain and its shape (cliffs, valley, hollow, basin, plateau)",
         mutators=["Mountain", "Cliffs", "Valley", "Hollow", "Basin", "Plateau"], landmarks=["Cliffs", "Valley", "Hollow", "Basin", "Plateau", "RUT_LightlessSink"],
         rule="relief", gets="The rock that the globe shows: an edge of a range, a pass, a closed hollow.",
         shows="nothing; the painted relief is the picture", why="Height decides it. Today 351 marks say Valley on tiles of which 65 hold one."),
    dict(key="fish", cls="PHYSICS", title="Fish, more or fewer", mutators=["Fish_Increased", "Fish_Decreased"], landmarks=[],
         rule="fish", gets="More or fewer fish.", shows="nothing; the tile's text", why="The water decides it: a sea by its depth, a river by its green."),
    dict(key="pollution", cls="PHYSICS", title="Pollution", mutators=["Pollution_Increased"], landmarks=[],
         rule="pollution", gets="Poisoned ground.", shows="the game's own pollution tint",
         why="His ruling of 2026-12-29 says where pollution lies (the Warscar, lightly the Rust Cathedral, near Junker ground, and down the rivers from these). A mark elsewhere breaks it."),
    dict(key="weather", cls="PHYSICS", title="Wind, fog, rain and storms", mutators=["WindyMutator", "FoggyMutator", "WetClimate", "VEE_DustStorms", "VEE_Sandstorms"], landmarks=[],
         rule="weather", gets="Weather.", shows="the moving clouds and storms of the globe",
         why="The planet has one wind system and one rain rule (world definition 2c and 6b), and each biome has its weather. A mark that adds rain to one tile breaks the rain rule."),
    dict(key="bad_river", cls="PHYSICS", title="Fouled river", mutators=["VEE_ContaminatedRiver"], landmarks=[],
         rule="bad_river", gets="A river that carries poison.", shows="the river's own colour, later",
         why="By his ruling pollution may flow down a river from polluted ground: the rule follows the river from the source of the poison."),

    # ------------------------------------------------------------------ FOLD: the biome's generator makes it on some maps
    dict(key="sand_forms", cls="FOLD", title="Sand country: dunes, pebble dunes, quicksand, red sand",
         mutators=["Dunes", "VEE_PebbleDunes", "VEE_QuicksandDunes", "VEE_QuicksandPits", "RM_QuicksandPits", "VEE_RedDesert", "Sandy"],
         landmarks=["Dunes", "VEE_PebbleDunes", "VEE_QuicksandDunes", "VEE_QuicksandPits", "RM_QuicksandPits", "VEE_RedDesert"],
         homes=[S, LS, W], rule=None, gets="The kind of sand under the ship.", shows="nothing",
         why="Sand is what the Stillsand is. The vanilla Dunes also removes junk, ruins and old structures from a tile (world definition 13.1): the fold keeps the dunes and not that ban."),
    dict(key="dry_water", cls="FOLD", title="Where water was: dry lake, dry river, salt plain, dust bowl, dry ground, old delta",
         mutators=["DryLake", "VEE_DryRiver", "VEE_SaltPlains", "VEE_DustBowl", "DryGround", "VEE_RelictDelta", "VEE_AlluvialFan", "VEE_PlantLife_Decimated", "VEE_Fertility_Reduced"],
         landmarks=["DryLake", "VEE_DryRiver", "VEE_SaltPlains", "VEE_DustBowl", "VEE_RelictDelta", "VEE_AlluvialFan"],
         homes=[W, LS, S, SCR, CR], rule=None, gets="Flat hard ground, salt, an old bed to follow.", shows="nothing",
         why="Water that flows in and never leaves is the Wastes' own story; a dry bed is the ground of the dry biomes."),
    dict(key="no_ore", cls="FOLD", title="Ground with no ore", mutators=["VEE_DeepOreDevoid", "VEE_MineralDevoid"], landmarks=[],
         homes=[S, LS, W, SCR], rule=None, gets="Nothing to mine.", shows="nothing",
         why="Open sand holds no ore: the biome's own ground says it, on every map of open sand. 1,534 marks say it tile by tile today."),
    dict(key="desert_plants", cls="FOLD", title="Plants of ours that a mark adds (hubba gourd, chakroot, jogan, nysillin)",
         mutators=["RSW_WildTattooinePlants", "RSW_WildGalacticPlants"], landmarks=[],
         homes=[S, SCR, W], rule=None, gets="A food plant on some maps.", shows="nothing",
         why="A plant belongs to its biome's roster, which the nature pass sets."),
    dict(key="living_variety", cls="FOLD", title="Richer and poorer maps: more or fewer animals and plants, a herd's home ground, fertile soil",
         mutators=["AnimalLife_Increased", "AnimalLife_Decreased", "AnimalHabitat", "PlantLife_Increased", "VEE_PlantLife_Overgrown", "Fertile", "VEE_NoTrees", "VEE_PoisonousFlora", "VEE_MarineSanctuary"],
         landmarks=[], homes=ALL_LAND + [SCALD, GREY, TWI, CHILL], rule=None, gets="A map that is fuller or emptier than the last one.", shows="nothing",
         why="How much lives on a map is the nature pass's own number for each biome. AnimalHabitat on 172 tiles of the Grey Sea may carry the Brine Elders (one on each tile): check before it leaves a tile."),
    dict(key="rot_ground", cls="FOLD", title="The Rot's ground: mould in the air, spores to eat, mycelium, sinkhole pools",
         mutators=["RM_MoldyEnvironment", "RM_EdibleAirborneMicrofungi", "VEE_Mycelium", "VEE_Cenotes", "VEE_Sinkholes"], landmarks=["VEE_Cenotes"],
         homes=[ROT], rule=None, gets="The Rot's own dangers and food.", shows="nothing",
         why="All of it is the Rot. The world definition bars cenotes from the deserts (13.3); 85 of the 339 cenote marks lie outside the Rot."),
    dict(key="wet_ground", cls="FOLD", title="Wet ground: marsh, mud, ponds, lakes, wetland, flood plain, slow river, river island",
         mutators=["Marshy", "Muddy", "Pond", "Lake", "LakeWithIsland", "LakeWithIslands", "Wetland", "VEE_FloodPlains", "VEE_StagnantRivulet", "RiverIsland"],
         landmarks=["VEE_StagnantRivulet"],
         homes=[GT, WEB, FW, MI, ROT, CON], rule=None, gets="Open pools and soft ground; fish; a slow river.", shows="nothing",
         why="His words of 2026-12-29: the oases in the jungle stood for open pools. The jungle's own generator makes the pools."),
    dict(key="swarm_country", cls="FOLD", title="Swarm country: locusts, hive nests, more infestations, the great hive, sickness, stench",
         mutators=["RM_LocustPlagues", "RM_SwarmHiveNests", "VEE_IncreasedInfestations", "InsectMegahive", "VEE_IncreasedDiseases", "VEE_RottenStench", "VEE_RotstinkVents"],
         landmarks=[], homes=[FW, MI, GT], rule=None, gets="A map where the small life bites back.", shows="nothing",
         why="They lie together in the Fever Wood and the Miasma today: they are those two biomes' fever."),
    dict(key="caves", cls="FOLD", title="Caves in the rock, cave pools",
         mutators=["Caves", "CaveLakes", "UndergroundCave"], landmarks=[],
         homes=ALL_LAND, rule=None, gets="Small caves; water in them on some maps.", shows="nothing",
         why="The game rolls caves on half the mountains and a quarter of the high hills; the roll moves to the day the map is made. UndergroundCave is a Core def with no text: what it does on a surface tile is UNMEASURED."),
    dict(key="broken_rock", cls="FOLD", title="Broken rock: chasm, canyons, jagged rocks, ridge, stone forest, twisted scar, crater",
         mutators=["Chasm", "VEE_SerpentineCanyons", "VEE_JaggedRocks", "VEE_RockRidge", "VEE_StoneForest", "TerraformingScar", "VEE_MeteorCrater", "VEE_ToxicCrater"],
         landmarks=["Chasm", "VEE_SerpentineCanyons", "VEE_JaggedRocks", "VEE_RockRidge", "VEE_StoneForest", "TerraformingScar", "VEE_MeteorCrater", "VEE_ToxicCrater", "RUT_ShadowedOverhang", "RUT_Lightfall"],
         homes=ALL_LAND, rule=None, gets="Rock to hide behind and to mine.", shows="nothing",
         why="None of these follows from a tile's neighbours, and none is worth a flight alone. The Cracked Lands are canyons on every map."),
    dict(key="fire_ground", cls="FOLD", title="Fire ground: lava, magma vents, hot springs, steam, smoke geysers, caldera",
         mutators=["LavaFlow", "LavaLake", "LavaCrater", "LavaCaves", "RM_MagmaticQuagmire", "RM_MagmaVents", "RM_GeothermalHotspots", "VEE_SmokeVents", "VEE_Volcano", "VEE_ResurgentCaldera", "HotSprings", "SteamGeysers_Increased"],
         landmarks=["LavaLake", "LavaCrater", "RM_MagmaticQuagmire", "VEE_ResurgentCaldera", "HotSprings", "VEE_CraterLake"],
         homes=[FORGE, SCALD, WS, GT, WEB], rule=None, gets="Heat for power; ground that burns.", shows="nothing; the globe's lava and steam are the picture",
         why="Truestore (geysers and vents): steam needs heat below and water in one place, and magma vents stand only in a volcanic crater. So the homes are the Forge, the Scald, the hot seep oases of the Weeping Stones, and rarely the river of the Greentide and the warm pools of the Webwork. The Contagion (7 hot springs today), the Pyrelands and every dry biome have none. The 34 lava caves under the Rot, the Sleeping Ice and the Abyss have no fire to feed them."),
    dict(key="machine_city", cls="FOLD", title="The machine city's own: derelict clusters, ship chunks, spacer parts, sour lakes and canals",
         mutators=["RM_DerelictClusters", "VEE_MechanoidShipChunks", "VEE_MineableComponentSpacer", "VEE_SulfuricLake", "VEE_SulfuricRiver", "VEE_ContaminatedReservoir", "ToxicLake"],
         landmarks=["VEE_SulfuricLake", "VEE_ContaminatedReservoir", "ToxicLake"],
         homes=[RC, WAR, SCALD], rule=None, gets="Wreckage to strip, water that harms.", shows="nothing",
         why="In the Rust Cathedral and the Warscar the wreckage is the place. The sour and toxic lakes of the Scald are its floor's own vent fields (world definition 13.5)."),
    dict(key="toxic_gas", cls="FOLD", title="Toxic gas geysers", mutators=["VEE_ToxicVents"], landmarks=[],
         homes=[RC, WAR, CAU], rule=None, gets="Gas that harms whoever stands in it.", shows="nothing",
         why="Truestore (geysers and vents): a gas vent with no heat follows its biome: toxic gas in the ruins of dead machines, and in the Cauldron everywhere. His word of 2026-12-28 makes the Rust Cathedral much less toxic: toxic geysers on 84 of its tiles are too many."),
    dict(key="tar", cls="FOLD", title="Tar lakes", mutators=["RM_TarLakes"], landmarks=["RM_TarLakes"],
         homes=[SUMP], rule=None, gets="Tar that no one crosses.", shows="nothing", why="Tar is what the Sump is."),
    dict(key="radiation", cls="FOLD", title="Radiation in the ground", mutators=["RM_AmbientRadiation"], landmarks=[],
         homes=[W, UM], rule=None, gets="A slow harm.", shows="nothing",
         why="Radiation is the mark of the Wastes, and it is high under the aurora of the Umbra (Truestore). All 104 marks of today lie on the Rust Cathedral, where no page puts it."),
    dict(key="shore_kind", cls="FOLD", title="The kind of a beach: gravel", mutators=["VEE_GravelBeach"], landmarks=["VEE_GravelBeach"],
         homes=[SCR, ROT, W], rule=None, gets="A stony beach.", shows="nothing",
         why="Each of the four seas has a shore with rules of its own (Truestore): the beach is the sea's rule. 21 of the 31 marks lie on sea-floor tiles, which have no beach."),
    dict(key="old_flesh", cls="FOLD", title="Flesh pits", mutators=["VEE_FleshPits"], landmarks=["VEE_FleshPits"],
         homes=[AB, BD, UM, ICE], rule=None, gets="An old danger under the ground.", shows="nothing",
         why="The flesh beasts are Rakatan war children met in ancient dangers, and strong sun kills them in a minute (Truestore): they belong to the dark biomes and to the mod of old dangers, never to a day-side tile."),

    # ------------------------------------------------------------------ DROP
    dict(key="earth_plants", cls="DROP", title="Plants of another world: wild cotton and cocoa, oak groves, archean trees, Earth cacti",
         mutators=["WildPlants", "WildTropicalPlants", "PlantGrove", "ArcheanTrees", "VEE_Cactus_OrganPipe", "VEE_Cactus_Beavertail", "VEE_Cactus_Barrel", "VEE_Cactus_Hedgehog", "VEE_RedDesertPlants"],
         landmarks=["VEE_CactusFields"], rule=None, gets="", shows="nothing",
         why="Each biome's plants are its own roster, made by the nature pass. These 516 marks add cotton, cocoa, oaks and cacti of the base game."),
    dict(key="ice_on_seas", cls="DROP", title="Ice and snow on a sea: iceberg, ice dunes, deep snow, crevasse",
         mutators=["Iceberg", "IceDunes", "VEE_DeepSnow"], landmarks=["IceDunes", "Crevasse"], rule=None, gets="", shows="nothing",
         why="A sea is its floor, and nobody stands on its surface (Truestore). All 48 of these marks lie on sea-floor tiles."),
    dict(key="tides", cls="DROP", title="Tides: rising waters", mutators=["VEE_RisingWaters"], landmarks=[], rule=None, gets="", shows="nothing",
         why="It floods the coast by a clock. This world has no moon and no clock (Truestore, the Miasma): the sea comes in by surges, and the surge of the Miasma is that biome's own. 90 tiles."),
    dict(key="atoll", cls="DROP", title="Atoll", mutators=["CoastalAtoll"], landmarks=[], rule=None, gets="", shows="nothing",
         why="A ring of land round a lagoon with very little room: the ship cannot land. 5 tiles."),
    dict(key="mixed", cls="DROP", title="Mixed biome", mutators=["MixedBiome"], landmarks=[], rule=None, gets="", shows="nothing",
         why="It mixes the plants and animals of the next biome into the map. Each biome's life is being ordered by its own pass, and two of the neighbours on this planet do not even share a chemistry. 326 tiles."),
    dict(key="sunny", cls="DROP", title="Sunny", mutators=["SunnyMutator"], landmarks=[], rule=None, gets="", shows="nothing",
         why="Clear weather more often. The sun stands still: 23 of the 145 marks lie on the Rot, at the edge of night."),
    dict(key="deadlife", cls="DROP", title="Deadlife geysers", mutators=["VEE_DeadlifeVents"], landmarks=[], rule=None, gets="", shows="nothing",
         why="Dust that raises the dead. His card of 2026-10-22: \"Drop them\". Truestore (geysers and vents): no vent raises the dead."),
]
