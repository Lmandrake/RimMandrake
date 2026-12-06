jawa/drain_log is not a drain: it returns the game's recent log messages, newest last, on every call, and the log outlives a map. A check that calls it once to clear and again to read re-reads old lines; write a sentinel (jawa/static_call Verse.Log Warning) and count only the lines after it.
item: RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/rimbridge/references/traps/lifecycle.md
