# MONOLITH_HANDOFF_202612280803 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612280152`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
All 19 of Monolith's Dec 24-25 HanSolo fix passes are landed on HanSolo main, deployed, and loaded with 0 new red errors (the owner, 2026-12-27 ~7:35 PM PST: "I say Go now. do it all, max subagents. Get it done, pushed, ended."). The landing method, for any later pass left behind by main: a three-way merge per file (base mod.before_fix, ours builder/mod, theirs origin/main), keeping main's player text and the pass's code, then a fresh read of only the conflict resolutions (/Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/REBASE_LAND_BRIEF.md). Every result and its sha is in /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/REBASE_PROGRESS.md, and the [Monolith landed] / [Monolith deployed] lines are in Archmagi's nomad_sweep_progress.md. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- None of the 19 passes' LANDER live checks has run. They need staged walk scenes or long holds. Cauldron CA3-3 would fail as staged: the board stands 23.1 cells from a station, against a limit of 15.
- LeaningScrub's tools/walk_stage.py is a rewrite of fixes LS1-1, LS1-5 and LS1-16, made from the pass notes. The pass's own source survived only as a .pyc and was not found on any machine.
- The Conductor's active-mods list still says "Pyrelands waits ... assess the 19". Pyrelands 1.0.10 is now landed and deployed on ArchBig.
- On Nomad, colima rimtest2's container disk is still 5.9 GB with 1.7 GB free. The owner enlarged rimtest (12 GiB) and rimtest6 (14 GB); rimtest2 may fill the same way NomadH1 did.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_19_PASSES_LIVE_CHECKS` — landed and deployed, live checks owed for all 19 (list per mod in REBASE_PROGRESS.md); NEXT: run each mod's LANDER.md live checks at its next walk or a staged hold, starting with Cauldron CA3-1 to CA3-3 after the board is moved within 15 cells.
- `HANSOLO_FLOWWORKS_TEXT_DEPLOY` — FlowWorks' text is on origin, but its own pipeline run owns the DLL; NEXT: when that run ends, rebuild its DLL and deploy it by the method in /Users/mandrake/ClaudeWork/scratch/deploy-20261226/progress.md.
- `HANSOLO_MONOLITH_STALE_RUN_EDITS` — 124 files under /Users/mandrake/dev/HanSolo/runs differ from origin/main, tarred in /Users/mandrake/ClaudeWork/backups/gemini-night-20261226/monolith_differ_20261227.{tar,list}; NEXT: compare each with origin/main and write origin's copy into the work tree with git archive where origin is newer (never a reset).

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- A run's tools/deploy.sh did not copy Shaders/ (FlowWorks 0.4.3 ships them), so the game loaded Core alone; fixed in the kits and the template (HanSolo 63bb650195, dd7b4ffe8e, db023f6e) (see: /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/REBASE_PROGRESS.md)
- "No space left on device" on a Nomad game is that colima VM's container disk, not the Mac's (see: /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/REBASE_PROGRESS.md)
- A text pass reads a stale checkout unless it first levels the run with origin/main (filed: HanSolo recall/20261228T015503Z-text-pass-must-read-each-run.md)

## Commits

```
415f418815 lesson: a def gated on a replaced mod, the Head node and its helmet, and judging clothes on every body
84647a9606 ledger: RIMMANDRAKE_REPAIR_GAMORREAN_HELMET_AND_GARMENTS_HE_WALKED direct
3cef5eec51 lesson: a full head cover hides eye nodes; an apparel layer of its own is never pushed off
72cf81cb6a Catch garments with no body-specific worn pictures
17307db170 Test idle-play findings reach outbox and run inbox
0ed0942a2a seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
3bc8937f37 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
58edb5022e Women and thin people are a third wider, their sides stay under the cloth, and no cap hangs before the eye from the side
840c0ffdfe Idle play: the size of a save is asked of the disk; no page before the list without the mod has played
aa2398de08 said: 1 event(s) of his words from Archmagi (said.py lander)
4269f1117e said: 1 event(s) of his words from Archmagi (said.py lander)
2efda5234b said: 1 event(s) of his words from Archmagi (said.py lander)
a835ca3662 ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_B55B68BB close
87ba717133 ledger: OPS_ROOT_GROWER_MEASURE_CAUGHT_WRITING_QMOX close
22f61274ae said: 1 event(s) of his words from Archmagi (said.py lander)
d99cd4337a seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
f6c55c29e9 Ops alarms of the retired Guardian lane and Maturation tick leave for good
745281c8ae said: 1 event(s) of his words from Archmagi (said.py lander)
7d939cd9ca said: 1 event(s) of his words from Archmagi (said.py lander)
2db9de83b9 Test all eight idle play start attempts
... 224 more: git log --oneline 4513a81528..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Uncommitted (replace each marker below with whose it is — yours, another agent's, generated):

```
?? infrastructure/state/handoffs/MONOLITH_HANDOFF_202612280802.md   <<< WHOSE? >>>
?? infrastructure/state/lessons/2026-12-28-MONOLITH_HANDOFF_202612280802-1.md   <<< WHOSE? >>>
```

