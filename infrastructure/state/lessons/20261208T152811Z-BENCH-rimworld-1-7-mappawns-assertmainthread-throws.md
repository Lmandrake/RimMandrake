On RimWorld 1.7, MapPawns.AssertMainThread throws 'Accessing map pawns off main thread' for a map-pawn list read off the main thread, and rimworld/list_colonists currentMapOnly=False can answer it. Read every map's colonists with jawa/colonists_every_map (Python: modcheck helpers.colonists_every_map), which runs on the main thread and falls back on an older companion.
item: RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS
home: skills/rimbridge/references/traps.md
