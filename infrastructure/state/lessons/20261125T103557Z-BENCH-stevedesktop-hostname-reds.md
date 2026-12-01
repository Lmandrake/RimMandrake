On SteveDesktop, selftests that read the real host (its hostname, or a game letter's name through game_names.show) go red for the machine, not the change: selftest_scene_library refuses GAME_HELD (34 of 34 green with RM_HOST=archmagi), and selftest_run_alive read SteveDesktop runs as local (repaired at 28b3aa0692 to pin Archmagi). Run such tests with RM_HOST=archmagi before you call a red yours; when you write such a test, pin RM_HOST in a test world that models Archmagi and assert game_names.show(letter), never a literal game name.

Sightings:
- Filed 2026-11-27 (RIMMANDRAKE_READ_FIX_6F18007021_WITH_FRESH_EYES): a detached helper can run on SteveDesktop. There a test that pops RM_HOST reads the hostname stevedesktop, so the bridge default host archmagi is another machine and its locks are not read. Pin RM_HOST in a test world that models Archmagi.
- Filed 2026-11-27 (RIMMANDRAKE_CLOSE_TESTLESS_HOLES_HOMES_NOT_248_SHAPE_RUNS): a selftest that asserts a game's display name (ArchSmall) is red on SteveDesktop, where the same instance letter b is Steve2: game_names.show reads this machine. Assert game_names.show(letter) in a test, never a literal name.
- Filed 2026-11-29 (RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE): a selftest that asserts a game's name must read it from game_names.show(<letter>): the map is per host, so game a reads ArchBig on Archmagi and Steve1 on SteveDesktop. A literal 'ArchBig' in a check goes red on SteveDesktop with the code right (selftest_ceiling_raise.py, 2026-11-29).
- Filed 2026-11-30 (RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_NINE): a selftest that plants game letters (a, b) and checks game names must pin RM_HOST: game_names.show maps a letter by the host, so the same test reads ArchBig on Archmagi and Steve1 on SteveDesktop, and ./publish on SteveDesktop shows it as a pre-existing red that Archmagi never sees.

A selftest that runs a tool as a subprocess must pin each machine setting the tool reads (RM_TREECHECK_SLOTS, RM_HOST, RM_POOL_FLOOR_GB): SteveDesktop's testcentre_env.sh sets them, and an inherited value turned selftest_rm_pool_room red (4) on good code there, so a class guard run there proved nothing.
item: RIMMANDRAKE_READ_FIX_6F18007021_WITH_FRESH_EYES
item: RIMMANDRAKE_CLOSE_TESTLESS_HOLES_HOMES_NOT_248_SHAPE_RUNS
item: RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE
item: RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_NINE
item: RIMMANDRAKE_BUILD_DEVIATION_RECORD_SETTINGS_FIELD_JOINS_FIRST
home: skills/using-rimflow/references/traps.md
home: skills/rimworld-modding/references/project-engine-facts.md
