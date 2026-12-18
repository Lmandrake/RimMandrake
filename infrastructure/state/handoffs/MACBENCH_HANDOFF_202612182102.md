# MACBENCH_HANDOFF_202612182102 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612181520`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
HanSolo now commits and pushes itself: `hansolo-sync.timer` on Archmagi (:05, merges every machine/* branch into main in a bare clone) and SteveDesktop (:00), each machine pushing only `machine/<host>` (HanSolo 9edefab). Workers' briefs say they never need git; a steward never hand-pushes a run again, and never hand-copies files into a run machine's clone (it blocks the pull). (filed: ~/dev/HanSolo/LESSONS.md)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- FlowWorks 0.3.0 build pass on SteveDesktop (Fable, run FlowWorks-20261218T055626Z, session 25 live at 13:00 PST): list `concepts/FlowWorks/BUILD_0_3_0.md` (bars 98-105, his asks). 98-102 pass live, 103 half built, 104-105 not started; then version 0.3.0, tag, walk, DONE. Bars 1-97 are not re-run (his 2026-12-18 ruling).
- His four FlowWorks answers of 2026-12-18 (cards) are quoted in the run's inbox: step-down "yes automated!" with angular sight and cover from heights and distances ("cover % would now be a function of that angle and all those variables too"), raiders bring a crossing ("they want a reward!"), covers by weight in the build menu, sieges as built.
- Waiting on him: the droid listening sheet (Archmagi http://localhost:8791/?t=d3hLYmiMHz3__RcQMfyKEw, tmux ear-marks, decisions listen/ear_marks.decisions.json in the DroidVoices run), the FlowWorks walk (32 items + 0.3.0's), Graffiti F8, the AIMAF account past 12/27.
- myrandus.com: Archmagi's own DreamHost key is now on the server (12:57 PST) and its monitor pages published and read back; facts in infrastructure/state/facts/public_monitors.md (3228031b4b).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_FLOWWORKS_030` — Fable building bars 103-105 then 0.3.0; NEXT: when its DONE lands, read BAR_STATUS 98-105 and the 0.3.0 walk, check the tag FlowWorks/v0.3.0 exists on origin, summarize for him, start nothing else.
- `HANSOLO_EAR_MARKS` — listening sheet served on Archmagi; NEXT: after he marks it, `serve_sheet.py --decisions <file> --status` must read touchedBySheet true, then read his marks against the droid night's NOTES.md and file what they change.
- `HANSOLO_SYNC_UNTESTED` — sync timer live; NEXT: after FlowWorks ends, confirm SteveDesktop's checkout fast-forwards to main and both fleet sync lines stay green.
- `KRONOS_WEEK_1221` — next timecard; NEXT: fill the week of 12/21 from ~/dev/jpl-private/jpl-weblore-personal/systems/kronos-split.md (RASI on 109425 from 12/28) and ask him about the AIMAF account before 12/27.
- `RIMMANDRAKE_BRIDGE_RAID_TOOLS_PROOF` — raid tools offline only (6e27ebf5df); NEXT: live proof on a free Arch game plus the fresh read named in the 12/17 builder report.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- start_run.sh's isolation guard compared paths as strings and refused a run under a symlinked home (filed: ~/dev/HanSolo/LESSONS.md)
- A night of run commits sat unpushed on SteveDesktop and the mod never left 1.0.0 (filed: ~/dev/HanSolo/LESSONS.md)
- FlowWorks' run CLAUDE.md says "context about half full" as a natural stop, so 400k sessions still end near 300k (filed: ~/dev/HanSolo/LESSONS.md)

## Commits

```
93cc3475f9 said: 1 event(s) of his words from Archmagi (said.py lander)
e2367153df ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
d0dd04a8ed ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
1f777d7c90 said: 1 event(s) of his words from Archmagi (said.py lander)
3228031b4b public_monitors facts: Archmagi's myrandus upload key is installed (was the one missing step)
3b5609e5f4 Agent_Policy: the Conductor window runs on Opus 5.5
db015d2459 said: 1 event(s) of his words from Archmagi (said.py lander)
67252b21f8 said: 1 event(s) of his words from Archmagi (said.py lander)
6e3fb5b79b said: 1 event(s) of his words from Archmagi (said.py lander)
ebf1d064c1 said: 1 event(s) of his words from Archmagi (said.py lander)
4c2a5a3f4e said: 1 event(s) of his words from Archmagi (said.py lander)
da5b0b3e93 said: 1 event(s) of his words from Archmagi (said.py lander)
3a438aee17 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
eca26a4695 ledger: DISPATCHER notes (1)
112c7d6936 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
ebfeec1c57 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
99a51d9af3 lesson: mask a credstore entry by an allowlist of fields; the DreamHost passwords there are refused
9d69dff80a fresh read repair of 6012e2ede0c5 by the Gemini reader
0850e40fc3 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
6012e2ede0 public_monitors: a failed upload names ssh's cause, not rsync's generic code-255 trailer
... 31 more: git log --oneline 0a51009608..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

