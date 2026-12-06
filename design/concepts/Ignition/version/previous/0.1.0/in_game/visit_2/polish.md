# Ignition 0.1.0 in-game visit 2: polish

- `src/RimMandrake/rimflow/selftest_ignition_start_blockers.py`: t_blocker2 pins `len(live_tests) == 19`, and the test table holds 18 since aa666b93 removed sc_air_and_escape; t_blocker4 reads the live holder lease (a rotate decision) and fails while a holder session is past its ceiling. No gate runs this file (not in pipeline_tests.d). risk: a run that cites it reads a red that is not a fault of Ignition.
