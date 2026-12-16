# Waste and rot: `src/RimMandrake/rimflow/left_open_continue.py`

Queue position 7 of [queue.json](../queue.json), read whole: 1,859 current source lines (the dated queue has
1,856), at origin/main `18ee0a9b7b`; source commit `2d9ae6cee872ceb994567351bd4710334c6366b5`, SHA-256
`daf335380f2b4ef683348c4198b5338d1334a457569cef7e94d7c99e2abbd6f9`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Before the read

2026-12-16 01:09:42 PST: the stop hook printed no order, origin was fetched, and the source matched origin/main.
No newer whole/clean read was found; the old flag remains at
`infrastructure/state/code_review/flags/BENCH.jsonl:13`. The only running work unit was this ticket; no other ticket worker held this file. Same-job fresh readers
owned earlier changed test files, not this source. No flag or clean-review record was written by this audit.

## Reachable work and source counts

`detached_helper.finish` calls `at_finish`; continuation units call `run`; the account-plan timed pass calls
`kick_waiting`; the Maturation tick can call `carry`. `at_finish` reads all lane/member states in one subprocess,
then saves one plan before kicking the continuation. `run` deliberately rechecks the target and gates later,
after the previous run's clone has been returned. Those observations can change between planning and launch.

`carry` follows a chain up to `CHAIN_MAX` (50, a cycle/hang guard with the measured chain cited beside it),
tracks visited unit names and uses the continuation step's existing gates. It starts no model directly.
A killed run delegates to the shared stop/resume decision; no conflicting answer was demonstrated.
The account timed pass reads its new-run account gate once per pass and reuses the answer for waiting records.
The two resume policies still read distinct current store settings; no operational value was copied from the
inventory or used as a live instruction by this audit.

Source count on the ordinary fresh continuation branch, with no blind role or model ladder: `resume_choice`
asks `blind_role` (one original-brief read), `run` asks it again (another), `written` reads the original brief
and `header` reads it for the role hint (two more). These are four reads of the same short brief around a
single launch, not four model prompts. Their byte cost and live frequency were not measured, so no meaningful
recurring waste Problem is asserted from this shape alone. A resumed continuation sends the short header;
a fresh one carries the saved progress and original assignment as required.

## Outcome and unknowns

No new significant measured waste or rot was established. Existing continuation compatibility branches have
current documented callers; retained old record shapes are not called retired without a retirement ruling.
Journal appends alone do not establish unbounded-growth waste: a demonstrated full reader and retention
analysis are also needed. No real continuation, model launch, game query or broad test was run by this audit.
Live elapsed time, run-record scan count, conductor-log byte cost and daily journal growth are unmeasured.
The source is unchanged; this report settles a historical whole-read debt and declares no clean-code verdict.
