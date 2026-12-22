A selftest that builds SQLite stores or many small files in TMPDIR can wait minutes on disk commits when a machine's IO pressure is high (Guardian, load 110: selftest_codex_art_only passed 120 s; with TMPDIR in /dev/shm it took 2.9 s). Before you call such a test hung, read its wait with /proc/<pid>/wchan or faulthandler, then run it with TMPDIR=/dev/shm/<small folder>. Never put a clone there.
item: RIMMANDRAKE_CODEX_DRAWS_PICTURES_ONLY_REFUSE_PICTURE_JUDGING
home: NONE
