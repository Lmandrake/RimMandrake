# Waste read 363: src/RimMandrake/Utils/scene_compare_plans/colony_drift_rand.py

- source sha256: `06d31dd1b34131c9c1fa7a70612e30d6a9ec7fe37e9fd1b5d5839e2d75afefef`
- origin/main sha: `203d796dcbf2a202da843de831310e059d004ec2` (HEAD == origin/main, clean)

light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide
for `colony_drift_rand` — hits are only `rand_trace.py` (a one-shot CLI driver, default `--plan`
value, run by a human/agent invocation, not a timer/service/hook/publish-landing path), design
notes, ledger/code_review records, and a closed item
(`RIMMANDRAKE_FIND_RAND_DRAWS_PARTING_RUNS_EVEN_STEP.md`). No entry in
`src/RimMandrake/Utils/systemd`, no `.claude/settings.json` hook, no `./publish` or landing/launch
path. `selftest_scene_compare.py` exercises the shared `scene_compare` machinery, not this plan
file directly, and is not a recurring caller either way.

## Findings

All four module-level names (`SAVE`, `LIMIT`, `CALM`, `CAST`) and the `plan()` function are read by
callers: `rand_trace.py` and `scene_compare.py` both read `m.SAVE`, `m.LIMIT`, and `m.CALM`
(`getattr(m, "CALM", None)`); `plan(c)` builds the record list, and `CAST` is used only inside
`plan()`. No unused import, function, parameter, or constant. Nothing to fix.

## Tests

No change made, so none run; `selftest_scene_compare.py` was run standalone during the read (11
checks passed, pre-existing, unrelated to this file's content).

NOT READ: nothing else in this file remains unread; it is 12 lines and all of it was read.
