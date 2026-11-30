rimflow next is not a read: it reserves a 45-minute lease on the top item for the caller, so another run's next skips that item. A status reader, a script or a run that only wants to see the queue reads priority.rank(world, seat) over cli.load(), rimflow queue <SEAT> (render-on-read of a gitignored view) or rimflow show, never rimflow next; after a next taken by mistake, run the 'rimflow release <ID> --token <token>' line that next printed.
rimflow next is not a read: it reserves a 45-minute lease on the top item for the caller. A status reader or a script that wants the queue head reads priority.rank(world, seat) over cli.load(), or rimflow queue (render-on-read of a gitignored view), never rimflow next.
- Filed 2026-11-29 (RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW): a read of 'rimflow next --seat BENCH' is a write: it takes a 45-minute lease on the offered item, so another run's next skips that item. A run that only wants to see the queue reads 'rimflow queue <SEAT>' or 'rimflow show'; after a next taken by mistake, run the 'rimflow release <ID> --token <token>' line that next printed.
item: RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW
item: RIMMANDRAKE_BUILD_NOW_SCREEN_935_POLLS_IN_A_WEEK
home: infrastructure/state/facts/tool_traps.md
home: skills/using-rimflow/SKILL.md
