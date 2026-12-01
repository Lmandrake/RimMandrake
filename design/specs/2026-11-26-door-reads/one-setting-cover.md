# Publish selection after the SteveDesktop slot change

The ticket reports 211 pipeline tests in 559 seconds after `hosts.SteveDesktop.max_live` went from 2 to 6. In the scratch clone, calling the selector for `src/RimMandrake/rimflow/list_dispatch.json` named 287 candidates before it consulted any read records, including `selftest_scene_library.py`. Three tests named the fleet JSON explicitly. The rest reached it through the import closure, which automatically paired `list_dispatch.py` with its same-stem JSON.

The door already sends tests to settings fixtures and refuses attempts to read fleet settings. A missing or stale read record leaves an import candidate in place, so the obsolete pairing still sends unrelated tests to the runner. The selector should honor the same fleet settings inventory as the guard and the fixture router. The three explicit inputs should follow what their tests exercise.

`src/RimMandrake/Utils/selftest_publish_one_setting_selects_few.py` checks the 2-to-6 change in a scratch tree and checks the real pipeline list for the same changed path. It also checks that code, fixture data and explicitly declared inputs still select their tests.

Before the fix the acceptance check ended `RED: 4 red`. With no usable read records it handed all 287 candidates to the runner. After the fix it selects zero for the fleet value edit and ends `GREEN: 0 red`.
