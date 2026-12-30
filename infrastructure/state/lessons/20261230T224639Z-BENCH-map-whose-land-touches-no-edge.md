A map whose land touches no edge (a lone island) breaks two steps of map generation: GenStep_FindPlayerStartSpot and RCellFinder.RandomAnimalSpawnCell_MapGen accept only land whose district touches the map edge, and else take a random cell, so animals stood in deep water (23 of 57 on one map). Neither message names a GenStep, so a proof that reads only errors with GenStep in the text stays green. RM_LoneIsland.cs patches both for the lone island; do the same for any other map with water on every side.
item: NONE
home: skills/rimworld-modding/SKILL.md
