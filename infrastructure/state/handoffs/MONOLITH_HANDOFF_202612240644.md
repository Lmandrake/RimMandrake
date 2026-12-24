# MONOLITH_HANDOFF_202612240644 — READ FIRST on wake

First handoff for this seat.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
Monolith now compiles every HanSolo mod (no game) and is the fix-and-review engine for HanSolo. All work lives in /Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/ (one folder per pass: builder/ copy, review_outbox/, BRIEF.md, fix.patch, monolith.patch, LANDER.md, RESULT.md, BLIND_REVIEW.md). bin/mkfix.sh <builder run> <review run> sets up a fix pass from FIX_BRIEF.tmpl; headless `claude -p --model opus` fixers and blind readers (BLIND2_BRIEF.md) run detached; bin/buildall.sh <folder> compiles. Claim with `next_step.py claim <Mod> fix --by Monolith` on Archmagi FIRST. Nomad no longer works this project (owner, 2026-12-23: "Nomad isn't doing anything anymore on this project."). Report in D:\ClaudeWork\hansolo\steward_scripts\nomad_sweep_progress.md (owner card: keep that name). (filed: lessons 20261224T064441Z-MONOLITH-monolith-compiles-hansolo-mods)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Three design pages are RULED drafts on Archmagi, to seed Fable builds: ~/hansolo/concepts/MovingDunes/proposals/WIND_COMBINATIONS_draft_2026-12-23.md (+ WIND_RULINGS_2026-12-23.md), ~/hansolo/concepts/Droidworks/proposals/DROID_WIPE_RESIDUE_draft_2026-12-23.md (+ DROID_WIPE_RULINGS) and DROID_PARTS_ECOSYSTEM_draft_2026-12-23.md (+ DROID_PARTS_RULINGS; he called it "worth another Fable expansion"). Every question on all three is answered. Copies on Nomad: ~/ClaudeWork/scratch/{wind,droid-wipe,droid-parts}-design-2026-12-23/.
- Game-wide rulings he gave today, logged for the Conductor to file (not confirmed filed): the trap rule ("colonists and guesdts should NEVER step into colony traps..."), no zombies ("dead organic bodies don't rise ... It's just machinery"), mechanoids ("Mechanoid tech belongs only to the Rust Cathedral and the ancients"; the old mechanoids are the Cathedral's own war machines). Word for word in nomad_sweep_progress.md and WholeGame's inbox.
- Small questions from blind reviews, not yet carded: Stillsand's cave drip may need Anomaly (lander checks the folder); TheRot giant armour 2.0 and ShipChunk_Mech in Wreckage's fresh list; LanternDeeps mining-blow rouse and first-descent letter with darkness off. All in nomad_sweep_progress.md.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `HanSolo Guardian landings` — RustCathedral 0.2.3, TheForge 0.5.2, FeverWood 1.0.2, TheRot 0.1.2, BlueDesert 1.0.2 are written, compiled and Opus-blind-reviewed in monolith-fix/ and claimed by Monolith; the Conductor has not started them (Guardian games belong to the Fable burst until Thu Dec 24 9 PM PST); NEXT: after 9 PM Thu, ask the Conductor to start one lander per Guardian game from those folders.
- `HanSolo Archmagi landings` — Stillsand 0.1.4 is in the Conductor's batch lander on ArchSmall; Pyrelands (Pyrelands-review24) and Windswept 0.6.3 (MovingDunes-review27) are ready and not started; NEXT: read the batch lander's end in D:\ClaudeWork\rimmandrake\conductor\log.md, then ask the Conductor to land Pyrelands and Windswept on the free game.
- `Monolith patches for landed mods` — TheSump, FlowWorks, Cauldron, ExplosiveKnockback, Graffiti, Warscar and Contagion have a monolith.patch in monolith-fix/ that nobody has applied; NEXT: at each mod's next fix pass (reviews reopen Thu 9 PM), include its monolith.patch in the pass (FIX_BRIEF.tmpl already looks for it).
- `Droidworks early read 2` — a headless Opus read runs since 10:23 PM in monolith-fix/fable/Droidworks/ (its review is held); NEXT: when EARLY_READ.md appears, send its Defects section to the Droidworks inbox on Guardian and log one line in nomad_sweep_progress.md.
- `Monolith sweep` — the 30-minute in-session cron dies with this window; NEXT: on wake, recreate it (claim due fix passes --by Monolith; mkfix.sh; Opus fixer, then a BLIND2 reader; report to nomad_sweep_progress.md).
- `FLEET_NOW mirror` — /Users/mandrake/ClaudeWork/scratch/fleet-now-mirror/mirror.sh copies Monolith's FLEET_NOW.md to Nomad ~/ClaudeWork/scratch/FLEET_NOW_monolith.md every 60 s for him; NEXT: leave it running, or touch /Users/mandrake/ClaudeWork/scratch/fleet-now-mirror/STOP when he no longer wants it.
- `Stale NOT TAKEN rows` — Contagion, Miasma and SleepingIce read NOT TAKEN in next_step.py after Monolith released Nomad's claims, though all three landed; NEXT: ask the Conductor to clear those rows.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- Monolith compiles HanSolo mods only with its own refs and scripts. (filed: lessons 20261224T064441Z-MONOLITH-monolith-compiles-hansolo-mods)
- The Mac HanSolo clone can lag a review's outbox by an hour. (filed: lessons 20261224T064454Z-MONOLITH-hansolo-sync-lags-review-outbox)
- A length cap in a design brief made the reviser cut content the owner wanted. (filed: lessons 20261224T064442Z-MONOLITH-brief-length-caps-cut-content)
- The re-asked-card hook can false-match by word overlap. (filed: lessons 20261224T064442Z-MONOLITH-cards-reask-hook-false-match)

## Commits

```
352fd47ea0 said: 1 event(s) of his words from Archmagi (said.py lander)
e69a23fdbd ledger: RIMMANDRAKE_DEEP_DESIGN_PASS_BY_FABLE_5_2_THE_MIASMA direct
b741d2202c canon page: Warscar
367650a84f ledger: RIMMANDRAKE_DESIGN_FORGE_TOWER_AS_A_PLOT_DUNGEON direct
10ed641148 ledger: ops_watch alarm(s) OPS_TIMER_REPAIR_PRXC_XKGA
41c50c4fe3 canon page: the Rust Cathedral, the place and the mind in it
682d7ee698 said: 1 event(s) of his words from Archmagi (said.py lander)
750e0b6353 ledger: DISPATCHER notes (1)
6e89721b40 ledger: BENCH shard
47bb5ad79c ledger: RIMMANDRAKE_FIX_TIP_CHECK_RED_B55B68BB note
589f88d247 canon pages: the Pyrelands, the Forge
fa65d9b5ed canon pages: the Wastes, the Blue Desert, the Cracked Lands, the Weeping Stones
33c7228134 fix(tps): keep watcher scene, pause, and ticks live after RuntimeError
7f7b28feb0 Lore sources: Archon grieves, the Warscar still serves it, rooms are cut and painted with a toxin
bbe30aba7c said: 1 event(s) of his words from Archmagi (said.py lander)
346df29bf4 said: 1 event(s) of his words from Archmagi (said.py lander)
61bd9c980a ledger: live sweep OPS_TIMER_REPAIR_PRXC_XKGA kept
97fdf93d89 canon pages: the Long Shade, the Leaning Scrub
c9e38f4f58 ledger: RIMMANDRAKE_CORRECT_THE_DEEP_DESIGNS_AGAINST_THE_LORE_ARCHON direct
ed23fac78f ledger: detached run on RIMMANDRAKE_DEEP_DESIGN_PASS_BY_FABLE_5_2_THE_GREENTIDE_2 ended
```

## Tree state at wrap

- upstream: origin/main, pushed

Uncommitted (replace each marker below with whose it is — yours, another agent's, generated):

```
D src/RimMandrake/Utils/art/people_gear_provenance.py   not mine: present at session start (gitStatus), deleted by another writer; left untouched
```
