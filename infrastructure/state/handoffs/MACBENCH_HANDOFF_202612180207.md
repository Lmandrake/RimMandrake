# MACBENCH_HANDOFF_202612180207 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612172344`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Graffiti is at 0.2.1 (Opus fix run: every finding of both reviews confirmed or refuted live, 26/26 red-to-green probes) and blind tests now run on the newest fixed build with the plants applied by `~/hansolo_tools/blind_plant/plant_graffiti3.py` on Archmagi, never on an old buggy build (owner: "We need to actually be getting work done too"). Model score on the same three plants: Fable 5.2 3/3 at 4.19M, Opus 5.5 3/3 at 2.35M, Sonnet 5.5 1/3 at 0.44M (Sonnet trusts the test probes). (filed: ~/dev/HanSolo/LESSONS.md; see: ~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/RESULT_GraffitiBlindSonnet.md)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Graffiti 0.2.1 walk is staged on ArchSmall: save `Graffiti_0_2_1_walk`, unplanted 0.2.1 deployed, request in `runs/Graffiti-20261217T070347Z/outbox/walk_request.md`; ArchSmall's ModsConfig is the 17-mod test list (his own is `Config/ModsConfig.xml.before_hansolo_graffiti`).
- Graffiti's open questions are now six (`runs/Graffiti-20261217T070347Z/outbox/questions.md`).
- Sonnet found a real 0.2.1 fault the fix run opened: an "Any mark" order left with no room loops 10 jobs a tick and fills the log.
- Timecard week of 12/14 approved with AIMAF 10, PILLAR 20, IMVIGORATE 20, RASI 25, AI Infusion 20, HEAT28-DT 5. From 12/21: PILLAR 15, IMVIGORATE 15, GeoFM 10 (`~/dev/jpl-private/jpl-weblore-personal/systems/kronos-split.md`). IMVIGORATE, AIMAF and RASI close 12/27 in Kronos: 50% of next week's split has no account after that unless extended.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_GRAFFITI_FIX_022` — Sonnet's 0.2.1 findings unfixed; NEXT: add `runs/GraffitiBlindSonnet-20261218T005505Z/outbox/findings.md` to the Graffiti run's inbox with a fix brief (F1 loop first, F3, F5 probe; F4 is his call), clear DONE, start it with HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL.
- `HANSOLO_OPUS_TWO_PASS` — the fair Opus-vs-Fable depth test never ran; NEXT: after 0.2.2, plant the three faults into a copy with plant_graffiti3.py, run Opus with the pass-1 brief, then the pass-2 "keep going" brief, and compare with Fable's two passes.
- `HANSOLO_TILE_SMOOTH` — fixes pushed, unproven in his tile; NEXT: open the HANSOLO tile on Archmagi via the Fleet profile and prove Enter opens a talk window in fullscreen focus view.
- `HANSOLO_FLOWWORKS_PREP` — his next mod; NEXT: write `concepts/FlowWorks/` (VISION, the 81 locked 0.2.0 bars, his walk findings as backlog, START_FROM) and bring him the start plan.
- `KRONOS_WEEK_1221` — next timecard; NEXT: fill the week of 12/21 from kronos-split.md (GeoFM 10), and before 12/27 ask him where the IMVIGORATE/AIMAF/RASI share goes if not extended.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- The Timesheet Helper iframe answers no CDP eval until the Kronos tab gets `Page.bringToFront` over the ws session, then a reload and reopen (filed: ~/dev/JPL_Weblore/systems/kronos-timekeeping.md)
- The helper reuses last week's % fields; the standing split lives in the private overlay (filed: ~/dev/JPL_Weblore/systems/kronos-timekeeping.md)
- A fix run correctly refutes planted faults when it works from unplanted source; blind plants must go into a copy, never the working run (filed: ~/dev/HanSolo/LESSONS.md)
- MandrakeWorkflows main checkout holds another agent's uncommitted work; land through a fresh clone (see: RESULT_GraffitiBlindSonnet.md commit fc33f322)

## Commits

```
df573f5ef5 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
1cbdce5207 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
e8eea69db0 outside-reviewer: preflight check on Archmagi (0 jobs across kinds 1-5)
dcd4f14c96 outside-reviewer: preflight check on Archmagi
dcf7e9b4c0 outside-reviewer: preflight check on Archmagi
7532424385 ledger: ops_watch alarm(s) note:TIMER_FAILED:timers.failed_units
28b45f1301 ledger: DISPATCHER notes (1)
1511d4973c outside-reviewer: log PREFLIGHT on Archmagi
b6b7658bcd ledger: DISPATCHER notes (1)
6f9eb69bee seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
19bf555c94 lesson: a missing ~/.claude/skills link fails skill-using timers (timers-20261218003321)
73c771923c ledger: DISPATCHER notes (1)
866bc98414 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
ce050b2e4e ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
c6f1aec3bf outside-reviewer: log PREFLIGHT on Archmagi
eb968eec72 outside-reviewer: mark Utils.selftest_rimflow_author.py.json clean (scan 0 left)
7fd6cd1f92 outside-reviewer: log PREFLIGHT on Archmagi (1 unread pipeline file)
b06d64f42a ledger: DISPATCHER notes (1)
f60a992ff2 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
84e8cfd829 ledger: BENCH role run (role clone Operations)
... 11 more: git log --oneline 4dd5738694..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

