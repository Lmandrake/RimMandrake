Find.TickManager?.TicksGame is not null-safe: Find.TickManager is Current.Game.tickManager (Verse/Find.cs:148), so it throws NRE at the main menu before ?. is reached. In a hook that can run with no game loaded, read Current.Game?.tickManager. Seen: jawa/alloc_probe frame hook faulted on 2026-11-26 and the run read as A2 FAIL instead of a site fault.
item: MONO_ALLOC_MEASURE_PER_TICK_ON_GAME
home: skill:rimbridge-companion
