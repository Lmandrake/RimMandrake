# Waste and rot: `src/RimMandrake/Utils/walk_stage.py`

Queue position 8 of [queue.json](../queue.json), whole read: all 1,984 source lines before repair, at origin/main
`3a4d5b28c8`; source commit `f49a264887dc97806c4b63dfce8be1473f73d8e7`, SHA-256
`241b2cfd157a0230241f69279301ef2c133c5b1e7590b29d89c2642984a67a31`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

2026-12-16 01:10:57 PST: stop hook printed no order, origin was fetched, local source matched origin/main.
No newer whole/clean evidence was found. Historical flag `infrastructure/state/code_review/flags/BENCH.jsonl:145`
remains. The only running ticket service was this ticket (plus the timer); no other ticket worker owned this source.
Same-job fresh readers owned earlier changed test files, not this source. No flags or clean review records changed.

## Reachable work and measured Problem

`walk_stage.py stage` and `joint` run a bridge phase through `_stage`; normal staging loads a kept save or rebuilds,
checks station contents, removes hostiles, verifies pause across a two-second observation, places labels and takes
one overview per station plus planned close tiles. Only after all captures did it ask the armed first-exception tap
whether that load had already failed. A known failing load therefore paid for images that cannot make it ready.

A synthetic offline bridge fixture uses the existing three-station `LB_CFG`, constant tick100, nonempty stations,
empty pawn list and a local placeholder PNG. It returns the same SEEN exception throughout the load. Red-first:
three screenshot calls occurred before the expected exception refusal (test failed). Repair checks the tap after
load identity, before station/capture work: screenshot calls are now zero; the same exception text, step and false
`ok` survive. Clean companion: all three station screenshots still occur and `ok` is true. A tap that becomes SEEN
only during capture still refuses at the final check. This measures calls, not live elapsed time or image bytes.
No game, bridge, model or display was contacted by the fixture.

The early check refuses only a measured SEEN exception with a recorded firstException. It retains the final check
including BLIND handling, so unknown observations do not create a new early verdict. No cache or shared reader added.
The existing boundary page adds `a-load-exception-stops-before-captures`, reached by the existing offline test main.

## Other paths and unknowns

The two-second pause checks compare ticks and are not called waste. Save polling waits on save completion; the
process-tree watcher runs only during explicit acceptance. Their live cost and daily frequency were not measured.
The whole one-call staging boundary page and relevant selftest fixtures/callers were read. No other significant
measured waste/rot Problem was established. This whole-read report clears no flag and makes no clean-code claim.

## Validation and landing

- Red-first focused fixture: 3 captures despite known load failure; clean companion passed.
- Repaired focused fixture: early known exception, clean load, and late capture exception all pass.
- `python3 src/RimMandrake/Utils/boundary_check.py design/specs/2026-11-26-one-call-walk-stage/boundary.md --tests src/RimMandrake/Utils/selftest_walk_stage.py`: 35/35 promises covered.
- Full `python3 src/RimMandrake/Utils/selftest_walk_stage.py`: PASS, 0 fail; the subsequently added late-exception companion also passes in the focused run.
- Repair landed as `4f8e47d68a707a1adf17a546412e471b334423f7`; required fresh read is sealed. Historical source flags remain debt.

## Structured local finding

```json
{"id": "known-load-exception-before-captures", "class": "problem", "reason": "wasteful", "page_entry": "walk_stage.py stage/joint -> _stage on every staged walk", "why": "The known failing load fixture took three station screenshots before refusing; the early known-exception check takes zero with the same refusal, and clean staging keeps all three captures.", "fix": "4f8e47d68a707a1adf17a546412e471b334423f7; selftest_walk_stage.py::t_a_load_exception_stops_before_captures RED then GREEN"}
```
