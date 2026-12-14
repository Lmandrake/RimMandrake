selftest_gimmesomeslack collides on shared build staging when another helper builds GSS at once (MSB3027 locked dll); run it with WINBUILD_ROOT=<own scratch dir>. Concurrent builds also blow its build-time budget in the nightly.

A selftest that builds with Windows dotnet.exe into one fixed folder under WINBUILD_ROOT (not through winbuild.stage_build, which locks its stage) collides with any second run of it on the machine: a red-seen or certificate beside another clone's run read FAIL on a locked exe (MSB3027) or a vanished obj (CS2012), and can compile the other clone's staged sources. Before trusting a red from such a test, read its log for MSB3027/CS2012; give each run its own tempfile folder under the stage root (selftest_ignition.py, 9fe5b1797b3e).
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO
home: skills/rimworld-modding
