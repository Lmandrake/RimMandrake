# Publish door selection boundary

Code: `src/RimMandrake/Utils/publish.py`, `src/RimMandrake/Utils/publish_tree_checks.json`,
`src/RimMandrake/Utils/run_selftests.py`, `src/RimMandrake/Utils/door_reads.py` and `src/RimMandrake/Utils/door_reads_hook/sitecustomize.py`.

The door accepts a candidate commit and its changed paths. It compares the checked commit with the origin commit
under it. Unknown inputs keep a check in scope. A comparison with an unreadable base cannot prove a failure
pre-existing. Remote writes can still race the push. Host state and opaque child processes remain outside what
the Python read hook can prove.

Offline simulation is yes. Local Git fixtures reproduce the comparisons, hook events and a blocked wide lane.
Historical changes exercise the same selector as a publish. The historical job logs supply elapsed times. A
selection replay measures which checks run and takes no reading of their wall time.

## Promises

- **tree_checks_follow_their_inputs.** A declared path, check file or imported file selects its check. A check
  without a readable declaration runs. Both names of a rename are inputs.
- **historical_catches_keep_their_check.** Each mod-relevant whole-tree refusal in the refusal census still
  selects the check that caught it.
- **unrelated_existing_red_warns_once.** A comparable failure already on origin gives one warning and does
  not refuse an unrelated edit. A new or unproved failure, or one whose reported cause the change touches,
  still refuses.
- **directory_open_does_not_read_descendants.** Opening a directory does not count as reading its files.
  Directory listings still react to membership changes. A Git command that reads a named subtree keeps that
  dependency. An older record that cannot tell those reads apart keeps its check in scope until it is refreshed.
- **a_fixture_red_stays_off_the_alarm_ledger.** A pre-existing red in a repo that does not hold the door's code
  records no publish incident, whatever root settings the process carries. A clone of this repo still records one.
- **no_pipeline_checks_need_no_wide_slot.** A publish with zero selected pipeline tests takes the independent
  lane, even when wide publishes hold every tree-check slot. A wide publish stays under the shared slot limit.
