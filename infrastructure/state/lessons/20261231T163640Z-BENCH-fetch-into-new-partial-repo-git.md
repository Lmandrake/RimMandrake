A fetch into a new partial repo (git fetch --filter=tree:0) while GIT_ALTERNATE_OBJECT_DIRECTORIES names a mirror lets git's automatic maintenance pack the borrowed objects into that repo: a 33 MB commits-only repo of RimMandrake became 14 GB and the fetch took 167 s in place of 28 s (2026-12-31). Fetch with nothing borrowed, set gc.auto=0 and maintenance.auto=false in the repo, and lend the other objects only to the calls that read.
item: RIMMANDRAKE_PROVE_LANDED_CLONES_THE_REAPER_REFUSES
home: skills git-efficiency
