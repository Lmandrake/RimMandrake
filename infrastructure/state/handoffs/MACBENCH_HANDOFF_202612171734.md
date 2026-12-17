# MACBENCH_HANDOFF_202612171734 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612162200`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The solo experiment works: a bare Fable 5.2 with a ~20-line brief, an optional field guide and the frozen RimMandrake tools built SharedWorkSpots (4 sessions, ~2.3 h, 7.4M weighted, passed his first walk) and grew Graffiti to 0.2.0 + four dream items (1 session, 62 min, ~6.6M weighted [guess], his provisional pass 2026-12-17 ~8:45 AM). The pipeline's Graffiti 0.1.0 took 22 runs, 34M weighted, three weeks. Everything lives in the private repo `~/dev/HanSolo` (Archmagi clone `/home/mandrake/hansolo`); the study is `~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/`. He wants FlowWorks next, after the blind-fault test. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- The blind-fault test on Graffiti is running: first finding (the planted drafted-painter fault in `JobDrivers_AnswerMark.cs:24`) found at +4.5 min with cause and fix. Score it against the key when DONE appears.
- Graffiti's four open questions (lure until removed vs one raid; faction memory weight; luminous paint price; Waylith.dll dependency) are unanswered: `runs/Graffiti-20261217T070347Z/outbox/questions.md` (held off-box during the blind test, see below).
- Token figures for window-mode runs are a guess until now.py reads window transcripts.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_BLIND_GRAFFITI_SCORE` — evaluator running headless in tmux `hansolo-GraffitiBlind-20261217T165359Z` on Archmagi (run `/home/mandrake/hansolo/runs/GraffitiBlind-20261217T165359Z`); answer key and the source Graffiti run are moved to `/mnt/d/ClaudeWork/.hansolo_hold_keys` and `/mnt/d/ClaudeWork/.hansolo_hold_graffiti_run` (Mac copy `~/ClaudeWork/hansolo_blind_hold/hold.tgz`); NEXT: when `DONE` exists, move both folders back (keys to `/home/mandrake/hansolo_tools/blind_keys`, run to `/home/mandrake/hansolo/runs/Graffiti-20261217T070347Z`), score findings.md against the key into `Pipeline_vs_Solo/RESULT_GraffitiBlind.md`, commit, push, tell him.
- `HANSOLO_ARCHSMALL_MODLIST` — ArchSmall runs the Graffiti 12-mod test list; his own list is `Config/ModsConfig.xml.before_hansolo_graffiti` in `/mnt/d/ClaudeWork/rimmandrake/instances/b`; NEXT: after the blind test releases ArchSmall, stop the game and restore that file.
- `HANSOLO_ARCHMAGI_RUN_COMMITS` — the Archmagi HanSolo clone has Graffiti run commits not on origin and harness files checked out from origin; NEXT: with no run active, `git pull --rebase` there (abort on conflict), push, and level the Mac clone.
- `HANSOLO_NOW_WINDOW_TOKENS` — now.py reads 0 tokens for window-mode transcripts; NEXT: teach now.py to sum assistant `usage` by message id in window transcripts, with a selftest.
- `HANSOLO_TILE_SMOOTH` — he asked for a much smoother HANSOLO tile ("this interface needs to be made much more smooth"); fixes landed (newest-run pick, DONE screen with Enter=talk, fullscreen+focus in run settings) but none is proven in his tile; NEXT: open the HANSOLO tile on Archmagi yourself (via the Fleet profile) after the blind test and prove Enter opens a talk window in fullscreen focus view.
- `HANSOLO_FLOWWORKS_PREP` — his next mod; NEXT: write `concepts/FlowWorks/` (VISION, the 81 locked 0.2.0 bars, his walk findings as backlog, START_FROM the current FlowWorks source) and bring him the start plan with walk checkpoints every few hours.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- Nine harness traps of the first two HanSolo runs (settings isolation, tmux PATH, launch-behind guard, run pick, idle DONE screen, renderer switch, window-mode tokens, snapshot companion check, measured idle gap) (filed: ~/dev/HanSolo/LESSONS.md, 57216b5)
- The pink tile's commandline change and the HANSOLO profile live in RimMandrake `install_wt_seat_profiles.py` (landed c337508593 via ./publish from ~/rm/bench); a Mac-clone ./publish fails without a control store (see: ~/dev/HanSolo/SETUP.md)

## Commits

```
fe347505b5 outside-reviewer: PREFLIGHT on Archmagi
4ab35ca1fe seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
2597f5fe34 outside-reviewer: PREFLIGHT on Archmagi
bdfd80dded ledger: DISPATCHER notes (1)
ba348e00ae ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
31df00152c ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
59ea4a1d27 outside-reviewer: PREFLIGHT on Archmagi
a65583173b outside-reviewer: PREFLIGHT on Archmagi
d3b82413f3 seat_dirt: land 1 safe path(s) left in the seat clone (conversation records, appended ledger lines, filed item prose, settled concept folders)
cbafc4e330 outside-reviewer: mark design/specs/2026-12-15-act-record/boundary.md clean
3a653f87ed ledger: detached run on RIMMANDRAKE_FIX_ACT_RECORD_PY_A_PROSE_MENTION_OF_NEEDS ended
1b72ecf1cb outside-reviewer: PREFLIGHT on Archmagi
255ef309d0 ledger: RIMMANDRAKE_FIX_ACT_RECORD_PY_A_PROSE_MENTION_OF_NEEDS direct
c0c99565f5 fresh read repair of 16ff4cae2463 by the Gemini reader
05b3cbceda act-record boundary: state the marker-position count and its promise
c6d9d8f315 outside-reviewer: PREFLIGHT on Archmagi
16ff4cae24 act_record: count NEEDS CONDUCTOR only in the marker position, never a prose mention
598d27ba59 ledger: RIMMANDRAKE_FIX_ACT_RECORD_PY_A_PROSE_MENTION_OF_NEEDS direct
ca4b383431 ledger: DISPATCHER notes (2)
c6bdfb91a2 seat_dirt: land 1 safe path(s) left in the role clone Conductor (conversation records, appended ledger lines, filed item prose, settled concept folders)
... 523 more: git log --oneline 3d3ee2d90a..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

