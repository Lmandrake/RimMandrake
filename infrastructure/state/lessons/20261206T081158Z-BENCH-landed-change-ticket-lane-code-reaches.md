A landed change to ticket-lane code reaches the timers only after the tip check moves the verified pointer past it: the tick's clone /home/mandrake/rm/dispatch runs the verified overlay (verified_pointer.py sync), not its HEAD, and its HEAD can sit far behind (134 commits, seat_sync REFUSED on one overlapping dirty file) while the overlay is current. To know when a change runs, read tip_check.py show (pointer) and grep the dispatch clone's working file, not git log there. Measured 2026-12-05: landed 11:33 PM PST, pointer passed it 11:56 PM, first tick on it 12:05 AM.

Measured again 2026-12-06: fix 1bce2a1fdc landed 10:26 AM PST, the pointer took it at 11:26 AM, and in that hour the old code stopped UtilityCreatures and GimmeSomeSlack. Before you judge live tick behaviour after a fix, check that the pointer (verified_pointer.py show) holds your sha.
item: RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS
home: skills/clone-landing-commits/SKILL.md
