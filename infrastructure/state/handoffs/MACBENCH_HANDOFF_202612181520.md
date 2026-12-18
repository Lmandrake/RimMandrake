# MACBENCH_HANDOFF_202612181520 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612180207`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The owner's standing rule since 2026-12-18 00:48 PST: "I will always want to repair between reviewers anyway, so never just auto-launch a new one once they report." A review's DONE is followed by a summary and a fix run landed with HanSolo `harness/land_fix.py` (never a hand `git apply`, which skips silently from a subdirectory), and then nothing until he says so. (filed: ~/dev/HanSolo/CLAUDE.md, memory repair-between-reviewers)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- The owner asked (going AFK 2026-12-18 ~00:55 PST): "Tell me what I didn't get to hear about the last opus reviewer's performance when I come back to the keyboard." Tell him first: 0.2.3 Opus review, 77 min, 5.42M weighted, 9 bar-failing faults + F8, 0.60M per fault, still finding one every ~7 min when stopped; all 9 fixed and confirmed live in 0.2.4 (HanSolo 4046825/3a0f249/96b8562). Written: ~/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/RESULT_GraffitiBlindCompare.md (7f2fe550).
- Droid voices night done (32.6M weighted, 3 sessions): Archmagi ~/hansolo/runs/DroidVoices-20261218T082909Z/listen/index.html, quiz.html, play.html, NOTES.md. Six droids pass blind real-or-ours; door eye, Jawas, speaking droids, Chopper wait on his ear and ~2 min of his voice.
- The night's Gemini door showed file names, and names led Gemini's scores (fixed, c47af6a); session-2 A/B "wins" did not survive blind.
- FlowWorks (SteveDesktop, Fable since 04:19): Phase A all 81 bars own-checked, Phase B bars 82-92 written by Fable and all passing live; two walk requests in the run's outbox/walk_request.md; Phase C (ocean swells, bar 93) running.
- F8 (Graffiti glyph looks low contrast on dark walls) waits for his look; ArchSmall still holds the 12-mod test list with 0.2.4 (his list: Config/ModsConfig.xml.before_hansolo_graffiti).
- His call: FlowWorks sessions now last 10-30 min at the 150k line (25-34k re-read each); 400k as on the droid night would cut restarts.
- Mail: IMVIGORATE extended to 9/26/2027 (Marcel 12/10) but Kronos read 12/27 on 12/17; RASI moves to 109425 from 12/28 (Marcel added it 12/17); AIMAF extension never confirmed, no ask to Kelli found.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_FLOWWORKS_PHASE_C` — Fable free-dreaming on SteveDesktop (tmux hansolo-FlowWorks-20261218T055626Z); NEXT: when its DONE lands, summarize Phase C and start nothing new without the owner's word.
- `HANSOLO_GRAFFITI_F8` — glyph contrast on dark walls, art; NEXT: put captures/glyph_looks.png from the 0.2.3 review run to the owner and fix only on his word.
- `KRONOS_WEEK_1221` — next timecard; NEXT: fill the week of 12/21 from ~/dev/jpl-private/jpl-weblore-personal/systems/kronos-split.md, RASI on 109425 from 12/28, and ask him about the AIMAF account before 12/27.
- `RIMMANDRAKE_BRIDGE_RAID_TOOLS_PROOF` — raid tools landed offline only (6e27ebf5df); NEXT: live proof on a free Arch game and the fresh read named in the 12/17 builder's report.
- `HANSOLO_TILE_SMOOTH` — tile now shows a busy run read-only (eb9d393); NEXT: have him open HANSOLO on Archmagi once and confirm Enter opens a talk window on a DONE run.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- `git apply` from inside a repo subfolder applies nothing and exits 0 (filed: ~/dev/HanSolo/LESSONS.md)
- A landing that copies the DLL but not the source leaves the run at the old version (filed: ~/dev/HanSolo/LESSONS.md; enforced by land_fix.py --check-run in start_run.sh)
- A listener shown file names scores the names (filed: ~/dev/HanSolo/LESSONS.md)
- Solo agents write DONE citing a full context at 26-28% of the window (filed: ~/dev/HanSolo/LESSONS.md)
- The HANSOLO tile opened a second agent in a headless run (filed: ~/dev/HanSolo/LESSONS.md; fixed eb9d393)
- Archmagi HanSolo pull blocked by hand-copied files; copy by `git show origin/main:<path>` only when the copy matches, then pull (filed: ~/dev/HanSolo/LESSONS.md) (filed: lessons)

## Commits

```
a11ac3b3ac ledger: DISPATCHER notes (1)
1eaba79811 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
8e1302dd79 ledger: OPERATIONS_MONITOR_ACCOUNTS_OFF_SHARED_TABLE note (07:30 economy + deep read)
28774d2e76 ledger: DISPATCHER notes (1)
b4fb45c2f5 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
2d48debd47 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
00d51dff51 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
023c9afc01 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
cc23b297d1 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
13c7fc862d ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
91010879ce ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
327e2727be ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
9628459d1f ledger: RIMMANDRAKE_FIX_NIGHTLY_DOOR_CD619BBF2B63C close
41406de164 Fix nightly door red: mark Touching code has a cost with Enforced by
67046e9c72 ledger: RIMMANDRAKE_FIX_NIGHTLY_DOOR_CD619BBF2B63C claim
4c2350a6c9 ledger: spawn
48e9fb12db ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
2a79dcc5b8 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
d619bbf2b6 ledger: DISPATCHER notes (1)
5f7f690202 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
... 233 more: git log --oneline e70c729ee5..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

