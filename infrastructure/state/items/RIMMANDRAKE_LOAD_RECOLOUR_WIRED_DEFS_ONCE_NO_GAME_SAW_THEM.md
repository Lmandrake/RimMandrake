# RIMMANDRAKE_LOAD_RECOLOUR_WIRED_DEFS_ONCE_NO_GAME_SAW_THEM

## spec

Commit 6a9d2a7241 (ticket EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN) edited 24 def files to wire 25 colour variants of creatures as alternate looks. The run parsed each file as XML and loaded no game. A wrong texture path or a wrong node in such a def shows only when a game loads the mod. This ticket loads each touched mod once and reads the result. The touched mods are Abyss, BlueDesert, Greentide, LanternDeeps, SWBestiary, Scarlands, TerminalBiomes, TheSump, UtinniPatches, Wastes and WeepingStones. A mod that is held (`./pipe show`) gets no live run from this ticket: record that mod as UNRUN with the hold as the cause.

## verify

On a free game, for each touched mod that is not held: deploy the mod on its small list (`design/concepts/<Mod>/version/small_list.json`) and run `modcheck run <Mod> --chains defs_resolve,core_species_spawn`. Read the FIRST exception in `Player.log`.

## criteria

- `Player.log` of each load holds no error that names a def or a texture path of the 24 files in `## refs`.
- The graphic of each wired colour variant resolves in the game (a state read through the bridge, not a look by a person).
- A red reading names the def; the same run fixes the def, test first, and loads the mod again.
- Before the work the test is UNRUN: no game has loaded these files since commit 6a9d2a7241.

## refs

file: src/RimMandrake/Abyss/Defs/ThingDefs_Races/RM_Krizzak.xml
file: src/RimMandrake/BlueDesert/Defs/ThingDefs_Races/RM_BlueDesertFauna.xml
file: src/RimMandrake/Greentide/Defs/ThingDefs_Races/RM_CanopySwinger.xml
file: src/RimMandrake/Greentide/Defs/ThingDefs_Races/RM_Thurrock.xml
file: src/RimMandrake/LanternDeeps/Defs/Fauna/RM_LanternDeeps_Hydrocarbon_Wave1.xml
file: src/RimMandrake/LanternDeeps/Defs/Fauna/RM_LanternDeeps_Hydrocarbon_Wave2.xml
file: src/RimMandrake/Scarlands/Defs/ThingDefs_Races/RM_WarscarFauna.xml
file: src/RimMandrake/TerminalBiomes/Defs/ThingDefs_Races/RM_ScaldFloorFauna.xml
file: src/RimMandrake/TerminalBiomes/Defs/ThingDefs_Races/RM_SeaBeasts_Invented.xml
file: src/RimMandrake/TerminalBiomes/Defs/ThingDefs_Races/RM_TwilightSeaFauna.xml
file: src/RimMandrake/TheSump/Defs/ThingDefs_Races/RM_SumpFauna.xml
file: src/RimMandrake/Wastes/Defs/ThingDefs_Races/RM_Sloghog.xml
file: src/RimMandrake/Wastes/Defs/ThingDefs_Races/RM_Sootgrazer.xml
file: src/RimMandrake/WeepingStones/Defs/ThingDefs_Races/RM_StockedPoolFauna.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_FeralNerf.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Iriaz.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Klorslug.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Krykna.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Pikobis.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Qormot.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_ScrapNestBird.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Silooth.xml
file: src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_Whisperbird.xml
file: src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RM_Visceral.xml
