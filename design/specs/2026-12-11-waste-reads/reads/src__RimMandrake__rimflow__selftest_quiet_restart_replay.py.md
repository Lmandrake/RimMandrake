# Light waste read: selftest_quiet_restart_replay.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 312.
Light pass (owner card 2026-12-16: finish at lower cost).
Source sha256: `8d21971aadc8e528ed308307fddf3f399fc78433cd864259eb9ccb7f31e37486`
(145 lines). Origin/main at read time: `0405cfefacca3b43c828858b68d229e910f12b48`.

## No recurring caller

`grep -rln "import selftest_quiet_restart_replay\|from selftest_quiet_restart_replay" src infrastructure`
and a repo-wide name grep found no importer. The only runners are the nightly/door test
registries (`design/specs/2026-12-11-tests-earn-their-place/inputs/{nightly,door_tests}.json`)
and the pipeline test file lists under `src/RimMandrake/Utils/pipeline_tests.d/`, which invoke
it as a selftest script, not as an import. It is the selftest for `quiet_restart_replay.py`
(a separate file, already read at queue position 104 — see
`design/specs/2026-12-11-waste-reads/reads/src__RimMandrake__rimflow__quiet_restart_replay.py.md`).

## Findings

None. Read the whole file: fixture builders, five test functions driving `Q.replay`/`Q.summary`
against synthetic JSONL windows, and `main`'s runner loop. Every import, helper, parameter and
constant has a reader in the file. This source sha256 matches the existing
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` clean record dated 2026-12-05 — the
file is byte-identical to what a prior outside review already passed clean, which is consistent
with finding no dead code now.

## Tests

`python3 src/RimMandrake/rimflow/selftest_quiet_restart_replay.py`: PASS, 0 failures, 8 checks
(before only; no code changed, so no after run).

## NOT READ

`quiet_restart_replay.py` itself (already covered at queue position 104) and `dispatcher.py`
beyond the one call used here (`D.load_schedule`).
