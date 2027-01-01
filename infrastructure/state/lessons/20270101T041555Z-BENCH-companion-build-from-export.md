A build of the JawaBench companion from a git archive export fails without src/Directory.Build.targets and without the committed DLL folders src/RimMandrake/Oracle/Assemblies and src/RimMandrake/RimDefDump/1.6/Assemblies: on Guardian no game holds those two mods, so build.py has no other copy. Use companion_guard.py install <Game>, whose EXPORT list carries them.
item: RIMMANDRAKE_ADD_A_NEXT_STATION_CLICK_TO_EVERY_WALK
home: skills/rimbridge-companion/SKILL.md
