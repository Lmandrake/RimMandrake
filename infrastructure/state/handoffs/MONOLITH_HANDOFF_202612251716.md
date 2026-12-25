# MONOLITH_HANDOFF_202612251716 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612242210`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Monolith's whole job overnight was HanSolo source work from the Conductor's orders in nomad_sweep_progress.md on Archmagi: fix passes (claim with next_step.py at once, Nomad's first hour goes unused; mkfix.sh with HOSTS=<host of the run>; fixer.sh; pass_pipeline.sh under a Monitor; READY FOR A LANDER line), no-game builds of new mods (bin/newmod.sh), early reads (early_batch.sh, deliver_early.sh), and pushes to concepts/<Mod>/source (bin/export_source.py, which merges main's changes and refuses a mod with HOLD_PUSH.md). Two traps cost time: (1) Apple patch -p1 writes a NEW file of a mod.before_fix -> builder/mod diff outside mod/; FIX_BRIEF.tmpl's "Patch form" section makes every pass check it; (2) the Mac HanSolo clone's git lock collides with the Monitor's fetch: retry the pull after a few seconds. The Conductor lands a mod whose first headless game ran (HeatGear, ExpertOffers, SmallThings, ForsakenVaults on main); Monolith then takes main and never pushes it without a line. Orders still in force: nothing of the ship (ShipsWill, ShipStory, TheGate, SpireAndWarLab, AncientDangers), nothing of Droidworks (a run's Droidworks folder is never edited), Factions/StoneBelow/Wildsteam are Archmagi's. (filed: lessons 20261224T210117Z-UNSEATED-selftest-that-runs-wake-said-or)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- His picks collected overnight (each also in the pass's LANDER.md or outbox/questions.md): TerminalBiomes salts' colours (TB1-3, TB1-36, question 1); Wastes ash-burial share and storm gap (questions 2 and 1); Cauldron the shallow acid's colour (DECIDE 1) and whether the four foreign natives become thornproof race-wide; SleepingIce SI5-3 roads as dusty ice (his 2026-09-07 ruling kept), frost colour (question 1); FeverWood the eye and natives at play zoom (art wants 12, 13); Faces painted heads for all; BlueDesert the krissek station (sign only, or free it); ForsakenVaults a shorter forceActTicks act; Bazaar 'Clear the hold' from surplus and the wording; Cuisine the dianoga reading.
- Chosen without him (Conductor or Monolith): five rebased folders took a version one up (yesterday); HeatGear's second push went out one minute before the Conductor's 11:36 PM hold line reached Monolith (it was green; main has been the source since).
- Ready for a lander and not yet landed (folders under ~/ClaudeWork/rimmandrake/monolith-fix/): Shipworks-review1, Pyrelands-review25, MovingDunes-review29 (rebase.patch), Contagion-review3, Cauldron-review3 (patch -p0), Abyss-review2, TheForge-review4, FeverWood-review4, CampaignQuests-review1, Miasma-review3, TheRot-review4, TerminalBiomes-review1 (all 36), SleepingIce-review6 (replaces 0.2.8), Wastes-review1, Cuisine-review2, Bazaar-review1, Faces-review1, BlueDesert-review4, HeatGear-review1, ForsakenVaults-review1, Inhabited-review1.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `Watchers-review1` — fix pass 0.1.8 -> 0.1.9 (claimed 8:20 AM): fixer 10 of 11, blind read running detached; NEXT: when BLIND_REVIEW.md stands, check fix.patch's new files land under mod/ and write its READY FOR A LANDER line in nomad_sweep_progress.md.
- `LeaningScrub-review1` — fix pass 0.1.4 -> 0.1.5 (claimed 8:50 AM): fixer running detached; NEXT: run bin/pass_pipeline.sh LeaningScrub-review1 under a Monitor, then the READY line.
- `Monolith sweep` — in-session cron 2cf1556c (17 and 47 past) dies with this window; NEXT: on a new window recreate it from the prompt in MONOLITH_HANDOFF_202612241840 (claim with HOSTS=<host> for mkfix.sh; nothing of the ship or Droidworks; Factions, StoneBelow, Wildsteam are Archmagi's).
- `New mods on main` — HeatGear, ExpertOffers, SmallThings, ForsakenVaults are landed on HanSolo main by the Conductor, each with HOLD_PUSH.md in monolith-fix/new/<Mod>/; NEXT: never push them without a Conductor line; start any later write from concepts/<Mod>/source on main.
- `Monolith control store` — fresh_reader.py still COULD NOT LOOK (no ~/.local/state/rimmandrake/control/control.db); the fresh reads of 2026-12-24's two RimMandrake code fixes are still owed; NEXT: ask the Conductor whether Monolith runs `pipe init --import`.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- Apple patch -p1 lands a new file of a mod.before_fix -> builder/mod diff outside mod/; check every fix.patch on a copy. (filed: lessons 20261225T171706Z-UNSEATED-apple-patch-p1-plain-diff-run)
- On Monolith endpoint security deletes any file holding an exec of a base64-decoded blob within ~3 s. (filed: lessons 20261224T184643Z-UNSEATED-monolith-endpoint-security-deletes-within-3)
- A selftest that runs a wake folds the real 69 MB ledger unless it binds RIMFLOW_LEDGER. (filed: lessons 20261224T210117Z-UNSEATED-selftest-that-runs-wake-said-or)

## Commits

```
c7167b6a97 ledger: DISPATCHER notes (1)
c0cb6d264f ledger: RIMMANDRAKE_DETACHED_RUNS_COMPACT_AT_400_000_TOKENS_THE direct
6824010689 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
48cbf3a394 ledger: Operations read of accounts-20261123022952, the pace rose
d4cf56e16f lesson: three traps of writing HanSolo game text drafts; mark on the text line
d66c15cb07 said: 1 event(s) of his words from Archmagi (said.py lander)
7cc1626d77 ledger: HARNESS_REPAIR_CAUSE_3A38C661_4 unblock
8dfaa51ba5 ledger: steward updated a recovered incident
d461cf2494 said: 1 event(s) of his words from Archmagi (said.py lander)
4a76e7c933 said: 1 event(s) of his words from Archmagi (said.py lander)
348be903c9 ledger: DISPATCHER notes (1)
6b0425644b said: 1 event(s) of his words from Archmagi (said.py lander)
fb5f559791 said: 1 event(s) of his words from Archmagi (said.py lander)
254e58ea74 said: 1 event(s) of his words from Archmagi (said.py lander)
adf0522950 said: 1 event(s) of his words from Archmagi (said.py lander)
2397905ad3 South Draws Front 0.2.0: unexplored rock no longer cuts the crowns of big trees
8030ed9202 ledger: RIMMANDRAKE_TRIAL_SMALL_BODIES_PATH_THROUGH_DUCTS_FOR_REAL direct
6bf45c2b8e said: 1 event(s) of his words from Archmagi (said.py lander)
ff83215747 said: 1 event(s) of his words from Archmagi (said.py lander)
0269d55443 ledger: RUNNER ingest of 1 testq job(s)
... 859 more: git log --oneline c8eeb3dbb2..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

