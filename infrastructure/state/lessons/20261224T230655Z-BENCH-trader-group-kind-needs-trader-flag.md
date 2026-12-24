A faction whose Trader group names a pawn kind without <trader>true</trader> never sends one caravan: PawnGroupKindWorker_Trader.CanGenerateFrom still answers true (it reads only traders and carriers), and GeneratePawns then logs 'a pawn kind who is not a trader but is in a traders list' and returns nobody. Read in the 1.7 source and measured in the dump of 2026-12-20 for seven of our factions (Free Droids, Wildsteam, Deepwater, Helix, Hutts, Junkers, Moot). A check that asks only CanGenerateFrom proves no caravan; make the caravan and count its people.
item: NONE
home: rimworld-modding
