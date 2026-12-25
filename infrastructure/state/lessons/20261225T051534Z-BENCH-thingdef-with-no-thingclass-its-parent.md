A ThingDef with no thingClass (its parent BuildingNaturalBase names none) reads as one config error at the start, and then no new game starts at all: ReadingPolicyDatabase reads the class of every thing, and start_debug_game_ready answers success false with a NullReferenceException in GenTypes.SameOrSubclassOf. HanSolo's def_check.py finds it offline (check cls).
item: RIMMANDRAKE_FIRST_GAMES_WITHOUT_A_PICTURE_STONEBELOW_AND
home: skills/rimworld-modding
