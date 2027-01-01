A MapComponent constructor that reads map.Biome, map.Tile or map.TileInfo throws for every saved map: the game makes the components (Map.ExposeData, ConstructComponents) before the map has its parent, three times for each map, and each is a red error 'Could not instantiate a MapComponent'. Read the biome in FinalizeInit, which runs for a new map and a loaded one. A selftest whose stand-in map always has a biome stays green on this fault.
item: NONE
home: rimworld-modding
