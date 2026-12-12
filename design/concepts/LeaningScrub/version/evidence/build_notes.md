# Six-bar offline batch evidence

The acceptance command is `python3 src/RimMandrake/LeaningScrub/selftest_stage3_batch.py`.
`initial_red.log` records the same acceptance program against pre-build validation.py
at a7df04835a5f4c1119cef90ee98491d2f1474146: exit 1, all five entries absent.
`batch_acceptance.log` records healthy and corrupt observation tests, including the real
modcheck loader from outside the mod directory. No game is used by these checks.

The earlier legacy test run in the slim checkout had 371/371 healthy components but
missed the Gale placeholder fault because owned textures were absent. The full checkout
restored both shipped textures. `offline_runs/selftest_leaningscrub.txt` retains the final certificate receipt: command,
input hash, exit code and last reading. The certificate does not retain full stdout.
The complete healthy and planted-fault command passed with the correct media. No check was weakened.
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

The sealed read of c009b8789023268e03c42c09653851691c2d0dfb found and repaired
false-pass cases in range discrimination, canceled permission, held corpses and new
payout quantities, plus unreadable characterization replies and missing entry wiring
assertions. Repair 30125afcacf0ba88d5f2af99894a5cd538bc9e53 contains the red-first
regressions and corrections, including a missing Sweetline token control. Final route
coverage is 1,357 cases and rollbug corruption coverage is 20 cases. The sealed record
is `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/c009b8789023268e03c42c09653851691c2d0dfb/ff03f2e1c3c740958f7b53fa78b2d0df.json`.

The metadata read is sealed at
`/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/e41480992a528397272cccedbd0e6f37b90ca88c/5282654689b042b29c0b66b371fb62e5.json`.
Its live-scene-exclusion regression landed in 5f2a33b94ecbb3864cb61033b49d526df37f93a3.
One check of that repair found a test assertion rejecting the correct `reused=True`
provenance field. The assertion now compares all original receipt fields, requires the
reuse marker, and verifies that the command did not execute. The test file is FLAGGED
under the one-check-of-a-repair rule. All table-maker promises pass.
The final table reconstruction retained all 14 current green receipts with unchanged
command, input hash and timestamp; no test ran again to reconstruct the table.
