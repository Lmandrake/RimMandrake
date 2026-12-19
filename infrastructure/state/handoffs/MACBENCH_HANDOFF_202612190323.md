# MACBENCH_HANDOFF_202612190323 — READ FIRST on wake

Follows `MACBENCH_HANDOFF_202612182102`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
HanSolo runs can each use their own Claude account: `HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/<acct>` in run.env (HanSolo 77111cf), guarded by `./acct line <acct> 100 --until-reset` on Archmagi (lukas rev 49, steven rev 50) so the machine never switches its live login under a run; and from 4b73125 the loop wraps up at 8% left and moves to another account (live loops pick it up only on restart). (filed: ~/dev/HanSolo/LESSONS.md)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Five HanSolo runs at 7:23 PM PST: Pyrelands+Tribes (Archmagi ArchSmall, lukas, Fable; 25/25 bars, fire cost fixed 31.8->48.6 ticks/s at 3,600 fires, outbox/fire_cost.md; grid-interior fire not built), FlowWorks (SteveDesktop Steve3, Opus bug hunt), Graffiti 0.3.1 fix pass and SharedWorkSpots 0.3.1 fix pass (Archmagi, steven, Opus), Gemini audio (Archmagi, agy gemini-4-neon-high, pass 2: sound master list). Pattern by his word: "build any newly comissioned work out fully, THEN review for each".
- Gemini pass 1 left `listen/index.html` in runs/GeminiAudio-20261219T021100Z (Jawas, Utinni ship, nine gods, live layer mixer): unheard by any person.
- Public monitors: NO filtering by his card ("DO NOT FILTER ANYTHING IN THESE WEB PAGES!"); Fleet Now = FLEET_NOW.md as is, Code = the treemap, Solo = one row per live run (b2fb7e7c86). Only the untracked-project rule kept.
- Waiting on his walks: FlowWorks (Steve3, save FLOWWORKS_0.2.0_WALK_REBUILT_20261214_100343), Graffiti, SharedWorkSpots, Pyrelands. Pyrelands pipeline stopped for HanSolo (ct_001232, ages out 2027-01-01).

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HANSOLO_GRAFFITI_031` — Opus fix pass on review R1-R5/W1/M1-M5 running; NEXT: when DONE, start a fresh Opus reviewer of 0.3.1 (copy the GraffitiReview030 setup, account steven).
- `HANSOLO_SWS_031` — Opus fix pass on review F1-F3 running; NEXT: when DONE, start a fresh Opus reviewer of 0.3.1 (copy the SharedWorkSpotsReviewOpus setup, account steven).
- `HANSOLO_GEMINI_AUDIO` — pass 2 running until the agy pool's line (resets Sat 5:23 PM PST); NEXT: when it writes DONE or stops, read NOTES.md and tell him what is on listen/index.html.
- `HANSOLO_SPEED_BAR` — every live-game run got a "does not slow the game" bar by inbox note; NEXT: read each BAR_STATUS for its speed reading and report it.
- `HANSOLO_FLEET_BAR_COUNT` — fleet.py counts a range bar line as one bar (FlowWorks "18 of 81"); NEXT: make now.py count a range line per bar, or brief runs to write one line per bar.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- fleet.py counts "26-81: working" as one bar, so a nearly finished mod reads 18 of 81 (filed: ~/dev/HanSolo/LESSONS.md)
- The public-pages brief's scrub (not his words) rewrote account names to "an account"; he ordered no filtering (see: infrastructure/state/facts/public_monitors.md)
- A csproj Version left at 0.1.0 under a 0.3.0 About.xml stamps the DLL wrong and trips start_run's guard (filed: ~/dev/HanSolo/LESSONS.md)
- ./publish from the Mac fails on a missing control.db; use ~/ClaudeWork/rimmandrake/scratch/macpublish.sh (see: infrastructure/state/lessons/20261214T015402Z-MACBENCH-publish-work-laptop-stops-with-control.md)

## Commits

```
f9e26e15c0 said: 1 event(s) of his words from Archmagi (said.py lander)
8a10ad2b6b ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_B0E25112D2A7CB96 claim
fc7d425d38 ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_214ADFCE2C976567 claim
56ce4bdb89 ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_B0E25112D2A7CB96 shape
0c9167f5f8 ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_214ADFCE2C976567 shape
ec65a974d4 ledger: DISPATCHER notes (1)
c08f8a0b06 said: 1 event(s) of his words from Archmagi (said.py lander)
c30f6e57b1 seat_dirt: land 1 safe path(s) left in the role clone Operations (conversation records, appended ledger lines, filed item prose, settled concept folders)
e9ec60d4c2 ledger: RIMMANDRAKE_SOLO_NOW_READS_GEMINI_RUN_TOKEN_SPEND direct
179f3d417e ledger: Operations notes, incident timers-20261219024013 read
f8d727489b said: 1 event(s) of his words from Archmagi (said.py lander)
409934e36d ledger: DISPATCHER notes (1)
0eb838adcd ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_F5617CF1D8319E49 close
6b5c23aa78 ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_8E85AAB7424A0905 close
1f4cc5ebb4 ledger: AGARILUX_PRIME_COPIES_RECONCILE_SPLIT close
a2d030d7f6 ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_F5617CF1D8319E49 renew
793a3ad225 ledger: RIMMANDRAKE_RESERVE_STALE_DESIGN_8E85AAB7424A0905 renew
2c88e5b8db ledger: RIMMANDRAKE_RESERVE_OLD_TICKETS_F5617CF1D8319E49 shape
4190499282 RIMMANDRAKE_RESERVE_STALE_DESIGN_8E85AAB7424A0905: reconcile one-decider step 1 boundary.md with current code and 2026-12-13 ruling (launch_bundle_row builder override, SteveDesktop Gemini machine order, stale_order/lift_left_orders preference lifting, ready_bundles default_reservations and joiners vs plan _bundle_specs_to_offers, router_sends placement_rank and gemini_slots_full, --only plan skip)
2ff48bf9ab ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
... 86 more: git log --oneline ea2895de36..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

