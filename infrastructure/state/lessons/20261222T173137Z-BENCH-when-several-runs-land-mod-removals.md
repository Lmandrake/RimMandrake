When several runs land mod removals at the same time, every landing conflicts on src/RimMandrake/Utils/modcheck/required_checks.json and on a shared mod's DLL, and a publish that replays an old build stops. Run ./sync, then rebuild the changed DLLs with winbuild.py, then regenerate required_checks.json with required_checks.py, and only then ./publish; on a replay conflict, start again from ./sync. Do not merge the generated file or the DLL by hand.
item: RIMMANDRAKE_ENACT_HIS_BIOME_SWITCH_OFFS_SECOND_GROUP_ROT_SUMP
home: clone-landing-commits
