# Six-bar offline batch evidence

The acceptance command is `python3 src/RimMandrake/LeaningScrub/selftest_stage3_batch.py`.
`initial_red.log` records the same acceptance program against pre-build validation.py
at a7df04835a5f4c1119cef90ee98491d2f1474146: exit 1, all five entries absent.
`batch_acceptance.log` records healthy and corrupt observation tests, including the real
modcheck loader from outside the mod directory. No game is used by these checks.

The earlier legacy test run in the slim checkout had 371/371 healthy components but
missed the Gale placeholder fault because owned textures were absent. The full checkout
restored both shipped textures. `offline_runs/selftest_leaningscrub.txt` records the
complete healthy and planted-fault run with the correct media. No check was weakened.
The original diagnostic is `/tmp/leaningscrub-legacy.txt`.

The table-maker repair first failed its entry-execution regression; the independent
reader added a complete table-construction test in f1a438ae24116bf56a0c576d1608a859c3ca81eb.
Later regressions reject stale input hashes and prove certified runs are retained only
for the same command and input build. New runs read the input hash before executing.

The dirty-caller replay regression reproduced the exact fresh-reader checkout failure
on real temporary git repositories. Repair 3493c9e0254d1312219b0c60fd71e02fc3aa4800 passed
50 beside tests, 4 reader tests and 44 Gemini-route tests. The standing FLAGGED rule
excludes another reader for those already-flagged pipeline files; `fresh_reader.py holds`
returns 0. The original helper diagnostic is `/tmp/leaningscrub-fresh-read-selftests.log`;
`fresh_read_replay_tests.log` keeps the beside-suite output in this version.

The census is independent: 214 rows cover 123 locked bars, 71 contracts and 20 plan
effects. `contracts.md` is absent; the actual contracts are `contracts_03.json`. Existing
out-of-batch production gaps keep the whole-mod build card and live gate open. No
live pass, deploy, ModsConfig write, game acquisition, raid or flight was performed.
Ruins/camps remain deferred read-only characterization; their presence never certifies
acceptance. Prepared exact commands and pre-run readings are in batch_live_scenarios.md.
