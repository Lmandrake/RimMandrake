# MONOLITH_HANDOFF_202612242210 — READ FIRST on wake

Follows `MONOLITH_HANDOFF_202612241840`. Everything below is committed and pushed unless a line says otherwise.

## The one thing to carry forward

<!-- The single most important thing learned. Not a list — the thing that would cost the next session hours if it had to rediscover it. If nothing qualifies, write 'nothing this wave' and mean it. -->
The Monolith window is the Conductor's HanSolo source engine and is still RUNNING (the owner stepped away 2026-12-24 ~2:10 PM PST, back tonight); this handoff is a checkpoint, not a shutdown. The real test cost on Archmagi is in ~/rm/tip-check/record.jsonl (per-check seconds of every tip-check run): read it before guessing which selftest is slow. A READY fix folder whose run moved on is rebased with ~/ClaudeWork/rimmandrake/monolith-fix/bin/rebase.sh <folder> <host> <run>; a version number another commit already took (the geyser commit 27131c033) must go up by one more. (filed: lessons 20261224T210117Z-UNSEATED-selftest-that-runs-wake-said-or)

## What the owner should see

<!-- Findings that need the owner's eye or decision: a number nobody ruled on, a change they can veto, anything shipped deliberately with a flag raised. Empty is a legitimate answer. -->
- Chosen without him: five rebased fix folders took a version one higher than their pass named (Greentide 0.1.5, TheRot 0.1.5, FeverWood 1.0.5, Miasma 1.0.4, CrackedLands 0.2.6), because the geyser commit used the old number.
- SleepingIce SI4-2 (does hull on the deck rim count) is his pick; only the either-way fault was fixed.
- Selftests: three cuts landed (seat_restart 153 s -> 6 s, publish_delta 73 s -> 29 s, wake_words 4 s -> 0.7 s on Monolith); the big remaining costs (selftest_control, selftest_test_budgets, selftest_gemini_worker) are real git and subprocess work and were not cut.

## What is half-done, and where it stops

<!-- Anything left mid-flight, one bullet each: `- ITEM_OR_TOPIC — state; NEXT: <one imperative action>`. A pointer without a NEXT: measured ~0% pickup; with one, near-100%. -->
- `ShipStory-review1` — fixer running (20 findings, 0.1.1 -> 0.1.2, Narrator carries the version) under a Monitor of pass_pipeline.sh; NEXT: when BLIND DONE, write the READY FOR A LANDER line for Archmagi run ShipStory-20261224T024729Z.
- `new/ShipsWill` — Opus writer running the no-game steps 1-6 of concepts/ShipsWill/BUILD_PLAN.md; NEXT: when HANDOFF.md appears, check its compile and kernel tests, then write READY FOR A BUILDER.
- `New mod plans` — HeatGear, ForsakenVaults, SpireAndWarLab BUILD_PLAN.md not yet on HanSolo main (a Monitor watches); NEXT: when one lands, start it from new/NEW_BRIEF.tmpl as ShipsWill was started.
- `Live-check scripts` — 6 of 7 rebased folders have tools/live_checks.py; NEXT: read the last LIVECHECK_DONE.md and write one progress line naming the seven folders and their picture checks.
- `Early reads` — Watchers, Faces, Bazaar reads running in monolith-fix/early/; NEXT: deliver each with bin/deliver_early.sh <dir> <run> stevedesktop, then read LongShadeSecond and LeaningScrub.
- `Monolith sweep` — in-session cron 2cf1556c (17 and 47 past) dies with this window; NEXT: on a new window, recreate it from the prompt in MONOLITH_HANDOFF_202612241840.
- `Monolith control store` — fresh_reader.py reads COULD NOT LOOK (no ~/.local/state/rimmandrake/control/control.db), so the owed fresh reads of the two 10:4x fixes did not run; NEXT: ask the Conductor whether Monolith runs `pipe init --import`.

## Traps learned

<!-- Instruments that lied, silent failures, commands that ate their own input. ONE line each, ending with where it now lives — append it to the lessons file the moment it is learned, then cite `(filed: LESSONS)` or `(see: <doc>)`. Never re-explain a trap that is already recorded. -->
- On Monolith endpoint security deletes any file holding an exec of a base64-decoded blob within ~3 s. (filed: lessons 20261224T184643Z-UNSEATED-monolith-endpoint-security-deletes-within-3)
- A selftest that runs a wake folds the real 69 MB ledger unless it binds RIMFLOW_LEDGER. (filed: lessons 20261224T210117Z-UNSEATED-selftest-that-runs-wake-said-or)

## Commits

```
0b8cdeb228 said: 1 event(s) of his words from Archmagi (said.py lander)
58495573c5 said: 1 event(s) of his words from Archmagi (said.py lander)
a81f77e279 ledger: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_SIX_RUN_FOUR note
6c9a8b8148 said: 1 event(s) of his words from Archmagi (said.py lander)
6f59eaf20b ledger: RIMMANDRAKE_FIRST_CAST_OF_REAL_STAR_WARS_DROIDS_FIND_THE_2 direct
8996f56c24 ledger: RIMMANDRAKE_MINDS_OF_DROIDS_SECOND_PASS_BY_FABLE_WHAT_A direct
30c01a2b8c Lesson: one item id for each subject in refusal_contract submit; the judge's last note on the B1 page
2c006af71d Six headless games on Nomad: NomadH1 to NomadH6, each with its own virtual machine, port, keeper and guard
86cdea6ab8 Evidence: one light for a whole day on a Weeping Stones map, a day and a night with the fix off
28a5ab3c63 droid_cast selftest: the never-ordered check names B2 too
1834a8bade ledger: RIMMANDRAKE_SPIRE_WAR_LAB_AND_THE_STONE_BELOW_BUILDER_READY direct
7e452a5f8e ledger: detached run on RIMMANDRAKE_STILLSAND_WALK_FAULT_THE_WATCHING_GLASS_ARE_EYES ended
bf8460cfb0 ledger: RIMMANDRAKE_THE_FIVE_QUESTIONS_OF_THE_SPIRE_AND_STONE_BELOW direct
3e49084b4e ledger: detached run on RIMMANDRAKE_INHABITED_DESIGN_BY_FABLE_PEOPLE_AND_PLACES_FOR_2 ended
d7b5dc1e55 ledger: RIMMANDRAKE_STILLSAND_WALK_FAULT_THE_WATCHING_GLASS_ARE_EYES direct
0b8cd83c3a ledger: detached run on RIMMANDRAKE_MINDS_OF_DROIDS_SECOND_PASS_BY_FABLE_WHAT_A ended
4fb3a7d12b ledger: RIMMANDRAKE_FORSAKEN_VAULTS_AND_ANCIENT_DANGERS_BUILDER_READY direct
6580c38f2d said: 1 event(s) of his words from Archmagi (said.py lander)
b354a49a48 ledger: RIMMANDRAKE_MINDS_OF_DROIDS_SECOND_PASS_BY_FABLE_WHAT_A direct
0c93b28c42 seat_dirt: land 1 safe path(s) left in the role clone Conductor (conversation records, appended ledger lines, filed item prose, settled concept folders)
... 253 more: git log --oneline 0e950435dc..HEAD
```

## Tree state at wrap

- upstream: origin/main, pushed

Working tree clean.

