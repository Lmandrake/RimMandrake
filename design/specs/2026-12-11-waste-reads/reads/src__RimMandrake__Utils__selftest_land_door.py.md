# waste read 297 (light): src/RimMandrake/Utils/selftest_land_door.py

- source sha256: 75cd3ea0d86d1c7bcc2cce273989599fb1aae9d1a25776f7b2a088061de46ca6
- origin/main sha: 4c886f74e2fd9a91831132395f77e749cfc6f4f4
- light pass (owner card 2026-12-16: finish at lower cost)
- no recurring caller: grepped repo-wide for `selftest_land_door` across `*.py/*.json/*.sh/*.md`, `src/RimMandrake/Utils/systemd/`
  and `infrastructure/*/`; only hits are pipeline_tests.d test/glob registrations (it IS the registered test, not a
  caller of it), design/spec provenance text, ledger/code-review history, and outside_reviewer_log.md entries — no
  program imports or subprocess-invokes it except the pipeline test runner itself (`publish.py` / `pipeline_tests.d`),
  which is the expected one caller for a selftest, not a "recurring caller" in the sense this ticket guards against.

## Findings

- No dead code: every import (`os`, `subprocess`, `sys`, `tempfile`, `Path`, `shared_lists`), every helper
  (`check`, `git`, `land`, `fixture`, `tip`), and every module-level constant (`LAND`, `FAILS`, `PIPE_CFG`,
  `HELPER`, `PT`, `TD`) is read by at least one test function or `main()`. Nothing unused found.
- Polish, not fixed (per rule, repeated work/growth/two-deciders noted only): none worth noting beyond what
  `src__RimMandrake__Utils__land_door.py.md` already recorded (the git-quoted-name gap, already tracked in
  `design/specs/2026-11-28-land-sh-helper-door/polish.md`).

## Tests

- `python3 src/RimMandrake/Utils/selftest_land_door.py`: ALL PASS (12 checks) before and after (no change made,
  so one run suffices as both readings).

NOT READ: land.sh's `door()` implementation itself (covered by the prior `land.sh` and `land_door.py` waste reads).
