## spec

Today a full in-game driver (a run with a model that can repair a scene in its sitting) holds only ArchBig or ArchSmall
(`maturation_dispatch.py` `driver_games`, `steve_takes`). Steve1 and Steve2 take only checks with a testq block through
the visit feed, a script with no model. Measured 2026-12-10 over three mods' visit rows: 295 of 528 SteveDesktop
readings were COULD NOT LOOK (82 a scene that failed while it staged, 44 picture checks, 42 chain checks, about 37 a
site refused for hostiles, 14 a log path, 14 no row, 9 a stale DLL). A visit then waited for an Archmagi game
(FlowWorks: `driver_busy`) while both SteveDesktop games were up.

Change: a waiting visit's driver may take Steve1 or Steve2 through `game_lock.py`, run on SteveDesktop
(`detached_helper.py launch --host`), with the deploy, the mod list swap and the bridge of that game. Read
`skills/using-stevedesktop/SKILL.md` and `design/RimMandrake/standing_rulings.md` §There are several live games first,
and find the reason the rule names for Archmagi-only drivers; if the reason is a real danger (the walk build is read
on Archmagi: `build_match.py` WALK_HOST), keep that one part and say so. The visit feed stays for checks that need no
model. Any provider with capacity and capability may drive (the user, 2026-12-10).

Offline simulation: yes; the tick's choice of game is a pure function of the facts, so a selftest stages four games.

## verify

Acceptance test: a new case in `selftest_tick_names_steve_games.py`: with ArchBig and ArchSmall held and Steve1 free,
the tick launches a waiting visit's driver on Steve1 (red before the change: the tick reads `driver_busy`). Live: one
visit's driver holds a SteveDesktop game and writes one row from it, or UNRUN with its command.
