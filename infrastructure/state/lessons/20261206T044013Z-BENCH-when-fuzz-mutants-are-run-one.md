When fuzz mutants are run one after another through selftest_wreckedmachines_fuzz.py (winbuild.stage_build), the second run gave the same failure count as the first. That points to a reuse of the earlier build, but the cause was not measured. Before you count a mutant as caught, read the FAIL line and confirm it names that mutant's fault. Touch the file and run again if it does not.
item: RIMMANDRAKE_BUILD_WRECKEDMACHINES_PLACEMENT_ROWS_RUIN_AND_RARE
home: skills/mutate-your-checker
