jawa/pawn_get reports a pawn's cell (position) and no drawPos, so code that reads info.get('drawPos') silently falls back to a cell centre. Read the drawn position with jawa/thing_read members=DrawPos thingIds=<id>: it calls Pawn.DrawPos through every Harmony patch on Pawn_DrawTracker.DrawPos (FlowWorks visit 14).
item: RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN
home: skills/rimbridge/references/traps/pawns-factions.md
