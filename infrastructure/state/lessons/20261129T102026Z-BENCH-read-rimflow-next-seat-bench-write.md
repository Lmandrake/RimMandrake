A read of 'rimflow next --seat BENCH' is a write: it takes a 45-minute lease on the offered item, so another run's next skips that item. A run that only wants to see the queue reads 'rimflow queue <SEAT>' or 'rimflow show'; after a next taken by mistake, run the 'rimflow release <ID> --token <token>' line that next printed.
item: RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW
home: infrastructure/state/facts/tool_traps.md
