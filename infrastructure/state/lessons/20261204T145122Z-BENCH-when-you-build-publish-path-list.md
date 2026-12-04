When you build a ./publish path list from git status, exclude the ledger shards by their folder (grep -v 'infrastructure/state/ledger/'), never by the word 'ledger': the bare word also drops src/RimMandrake/rimflow/modledger*.py, and the commit then lands without that file (a run's own new test went red at the door for this reason on 2026-12-04).
item: RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES
home: skills/clone-landing-commits/SKILL.md
