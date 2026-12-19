# MACBENCH_HANDOFF_202612191453 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612190323`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
This Mac window stewards the HanSolo runs (Archmagi + SteveDesktop) while the owner is AFK: build -> fresh Opus review -> fix pass -> review again, per owner 'build any newly comissioned work out fully, THEN review for each'. Monitor script: /Users/mandrake/ClaudeWork/scratch/fleetwatch.sh (W list of run names); fleet view `HANSOLO_FLEET_SSH="docker exec -i tailscale-gmail tailscale ssh" python3 ~/dev/HanSolo/harness/fleet.py --text`. (filed: lessons)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
Cards owed when the owner returns: Pyrelands Q5 (Impid dress via Codex? ordinary Impid raids fire-immune as built or only rite parties?); Moving Dunes Q1 (corpse burial: only wild/enemy/factionless as built, or colonists too with a letter?) Q2 (items under deep powder drawn vanilla, or hidden look?), Q3/H2 (a buried wreck under a new wall is lost: block the build?) and H4 (ash banks deepest in a wall's lee like snow: keep, or shelter like sand?); FlowWorks F6 chemfuel canal flash; Pyrelands Q6 (grown grass hides only under ash 3.9-4.8 deep? lighter ash-dusted grass sprite?) and Q7 (raise cinderfall for more lightning burns?). Walk-ready and waiting: Graffiti 0.3.5 (ArchBig), SharedWorkSpots 0.3.5 (Steve1). GeminiAudio stopped with 458 WAVs.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `PyrelandsReview021-20261219T150641Z` — Archmagi ArchSmall, steven, Opus review of Pyrelands 1.0.1 + Tribes 0.2.1 (builder Pyrelands-20261218T222406Z wrote DONE: F1-F10 fixed, 30/30) running; NEXT: when DONE, send faults a player would mind to a Pyrelands-20261218T222406Z Fable/lukas fix pass, else leave for the walk
- `MovingDunesReview024-20261219T170032Z` — Archmagi ArchBig, steven, Opus review of Moving Dunes 0.2.4 (review 023 had 15/15, N1-N4 polish; builder fixed all) running; NEXT: when DONE, fix faults a player would mind (md_fix024.sh pattern), else leave for the walk
- `SOLO_NOW_MATURATION_LOOK` — Solo Now graphical pass live 9:44 AM (873baf0f6f, b1f3661e1d): walk board, account bars, live sparklines, 48 h lanes per mod; first fresh read (c911dd9987) found two test gaps, the reader repaired them (6bff793237); second fresh read started (/tmp/fresh_pm2.log on Archmagi); NEXT: read /tmp/fresh_pm2.log and fix what it finds
- `FlowWorksReview035-20261219T154719Z` — SteveDesktop Steve3, steven, Opus bar-by-bar review of FlowWorks 0.3.5 (builder fixed F1,F3,F5,F7,F8,H7) running; NEXT: when DONE, send faults a player would mind to a FlowWorks-20261218T055626Z fix pass (Opus, steven), else leave for the walk

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
Nothing new this wave (HanSolo traps filed in ~/dev/HanSolo/LESSONS.md). (filed: lessons)

## Commits

```
00ca3cd1c6 chronicle full scan: 100 rating file(s) (gemini 100), gemini rated 2026-11-25-1414-abc5ba04
2e015d33bd ledger: live sweep OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB kept
7677345f06 ledger: DISPATCHER notes (1)
a9e81fae99 ledger: ops_watch alarm(s) OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB
63186a83e1 ledger: ops_watch alarm(s) note:WRAPUP_DEBRIS:wrapup.debris_standing
09c67c841d ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
63fe1a20e0 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
adf7e8a4a1 chronicle full scan: 100 rating file(s) (gemini 100), gemini rated 2026-11-25-0331-b995b3e3
308b9decd0 ledger: live sweep OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB kept
d207b9fdb0 ledger: ops_watch alarm(s) OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB
8eb455b6ff ledger: live sweep OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB kept
af1a8904ed ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_0A536A2C1815A6C8 close
86a82f57ff ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_0A536A2C1815A6C8 renew
bf96b07486 selftest_reserve_work: cover missing/stale standing readings and unreadable config in list_home.offer and main('pass')
37f6b2551e ledger: DISPATCHER notes (1)
e3348fdc0f ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
b2999550c2 ledger: ops_watch alarm(s) OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB
2b8da40715 ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_0A536A2C1815A6C8 renew
347cce245e RIMMANDRAKE_RESERVE_STALE_DESIGN_0A536A2C1815A6C8: reconcile reserve_work.py and work_router.py with reserve_work_boundary.md (COULD NOT LOOK on control-store errors, standing recovery with omitted non-live Claude windows, dormant generator reporting)
e4ba514032 ledger: RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE note
... 333 more: git log --oneline f4b36e5ea7..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

