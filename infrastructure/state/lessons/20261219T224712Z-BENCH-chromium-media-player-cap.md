A test that loads every <audio> on a big page in Chromium reads about 1000 clips as fine and the rest as MEDIA_ERR_SRC_NOT_SUPPORTED (code 4), which looks like broken files. Chromium keeps about 1000 live media players per page. Measured 2026-12-19 on the 1613-row droid sound sheet: 1000 ok, 613 code 4; releasing each player after it loads (removeAttribute src, load()) gave 1613 ok. Release each player, or decode with one new Audio() at a time, before you call a clip broken.
item: RIMMANDRAKE_JUDGE_SOUND_ROSTER_PAGES_AND_ASSIGN_MODS
home: infrastructure/state/facts/instrument_traps.md
