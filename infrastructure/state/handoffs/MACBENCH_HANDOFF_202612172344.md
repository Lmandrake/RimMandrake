# MACBENCH_HANDOFF_202612172344 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612171734`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Blind review works and Opus 5.5 does it at about half the tokens: on the same planted Graffiti build, Opus found 3 of 3 planted faults with cause in 43 min for 2.35M weighted, Fable 5.2 3 of 3 in 35 min for 4.19M; Fable's longer second pass (110 min, 7.3M) confirmed its 5 code-only finds live and added 18 more. Results: `~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/RESULT_GraffitiBlind.md` and `RESULT_GraffitiBlindOpus.md`. Model choice is now `HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL harness/start_run.sh <run>` (the var is in Archmagi's `~/.claude/settings.json` env). (filed: ~/dev/HanSolo/LESSONS.md)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Opus and Fable disagree on Graffiti's most serious unplanted fault: Fable F2 says paint orders are never taken unless forced (missing `scanCells`); Opus says an art-12 colonist painted an ordered luminous mark through the real path. Unresolved.
- Graffiti now has 28 Fable findings and 5 Opus findings, none checked by a second reader: `/home/mandrake/hansolo/runs/GraffitiBlind-20261217T165359Z/outbox/findings.md`, `/home/mandrake/hansolo/runs/GraffitiBlindOpus-20261217T225327Z/outbox/findings.md` (Archmagi).
- Graffiti's four open questions are still unanswered (`runs/Graffiti-20261217T070347Z/outbox/questions.md`).
- New runs now cap Read at 8000 tokens and Bash at 12000 chars; untested for effect on find rate.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_GRAFFITI_SECOND_READER` — both models' unplanted findings unverified; NEXT: start an Opus run (HANSOLO_MODEL_VAR) on a copy of the planted build with a brief to confirm or refute each finding of both findings files live, the order-path conflict first.
- `HANSOLO_GRAFFITI_FIX` — no fix session yet; NEXT: after the second reader, start a solo fix run on Graffiti from `runs/Graffiti-20261217T070347Z` (unplanted source) with the confirmed findings as its inbox, and bring the owner a walk.
- `HANSOLO_TILE_SMOOTH` — fixes pushed, unproven in his tile; NEXT: open the HANSOLO tile on Archmagi via the Fleet profile and prove Enter opens a talk window in fullscreen focus view.
- `HANSOLO_FLOWWORKS_PREP` — his next mod; NEXT: write `concepts/FlowWorks/` (VISION, the 81 locked 0.2.0 bars, his walk findings as backlog, START_FROM the current FlowWorks source) and bring him the start plan.
- `HANSOLO_CAPS_EFFECT` — output caps landed in new_run.sh (e6f6953) after the Opus run started; NEXT: on the next run, compare its tool-result chars and finds against the two blind runs.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- now.py read 0 tokens for any transcript without a result row (window mode, or headless ended by goodbye.sh); fixed 49658b9, it now counts message rows (filed: ~/dev/HanSolo/LESSONS.md)
- solo_loop.sh restarted a DONE run at session 1, merging rows and losing tokens; fixed 1d190de (filed: ~/dev/HanSolo/LESSONS.md)
- stream-json output_tokens are early snapshots and undercount output (filed: ~/dev/HanSolo/LESSONS.md)
- A solo agent's own "found +N min" times can run ahead of the clock; take them from its commits (see: RESULT_GraffitiBlindOpus.md)
- archmagi_env prints a model-var error on the first start_run line even when the second line starts fine (the inner shell re-sources it); harmless, not fixed (filed: ~/dev/HanSolo/LESSONS.md)
- Cache expiry is not a cost in review runs: 0 gaps over 5 min in 505 calls (filed: ~/dev/HanSolo/LESSONS.md)

## Commits

```
5d9c09a134 outside-reviewer: log PREFLIGHT on Archmagi (all 5 review kinds clear)
f204fb6d91 ledger: DISPATCHER notes (1)
b9d52e524a seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
040665453e selftest_seat_model_from_store: tile --model compared to the launch id, not the bare alias
0c4a526753 outside-reviewer: log PREFLIGHT on Archmagi (all 5 review kinds clear)
a5254357d3 ledger: DISPATCHER notes (1)
7f99fbba4f outside-reviewer: log PREFLIGHT on Archmagi (all 5 review kinds clear)
8eeb6b5293 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
ba027bbdc6 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
77d19bc738 outside-reviewer: log PREFLIGHT on Archmagi (all 5 review kinds clear)
bb56b14aa3 outside-reviewer: log PREFLIGHT on Archmagi (all 5 review kinds clear)
171b92d8a2 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
783944ecf3 outside-reviewer: log PREFLIGHT on Archmagi (all kinds 1-5 clear)
3c3a67a9e4 outside-reviewer: log PREFLIGHT on Archmagi
2c7afc042d ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
44fca30cc6 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
cfb65b66f0 outside-reviewer: log PREFLIGHT on Archmagi
f9111cb37d seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
e0f5b79c0c outside-reviewer: log PREFLIGHT on Archmagi
a962577044 ledger: ops_watch alarm(s) note:MATURATION_HAND_ACT:maturation.hand_acts_overdue
... 51 more: git log --oneline 21979815d7..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

