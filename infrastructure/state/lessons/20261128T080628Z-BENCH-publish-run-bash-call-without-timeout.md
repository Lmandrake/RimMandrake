A ./publish run in a Bash call without a timeout parameter is moved to the background after 120 s and killed at 10 min; its commit stays local and unpushed. Run ./publish with timeout 3420000 under waitalive.py; a bare ./publish then lands the local commit.

Seen again 2026-11-28: a pipeline-file ./publish ran its pipeline checks for 638 s (168 tests); without waitalive the harness killed it at 10 min and the commit stayed local.
item: OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ
