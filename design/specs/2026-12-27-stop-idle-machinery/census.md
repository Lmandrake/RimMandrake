# Census of the machinery, for the retirement of the old pipeline

Made on Sunday, December 27, 2026, 7 PM to 8:15 PM PST. Order: his words of 7:20 PM PST the same day ("we will retire ALL
the old pipeline stuff including Maturation. Of course we'll keep the pieces we're literally still using!").
Everything that leaves main stays under the tag `old-pipeline`; `./old-pipeline find|show|open` brings it back.

How it was read: MEASURED, unless a line says otherwise. Costs are processor-minutes a day on Archmagi from the units' own
records, 12 AM to 7 PM PST on December 27 (total 52 processor-hours a day). "Caller now" was read from an import and
command graph that starts at the live roots: the enabled timers, the hooks, the root commands (`./publish`, `./acct`,
`./game`, `./bridge`, `./pipe`, `./sound`, `./now`, `./tweak`), the HanSolo harness and the detached runs. A caller that is
itself old pipeline does not count. The code has 1,305,700 lines of Python in `rimflow`, `Utils` and the hooks; 606,700 of
them are tests and acceptance programs. The line counts of the groups come from file names and overlap a little.

## GO: old pipeline, no live caller, or a caller that needs one small part

| part | caller now | cost a day | what a live thing needs from it |
|---|---|---|---|
| Maturation engine: `maturation*`, `modledger*`, `demand_line`, `visit_*`, `walk_look`, `judge_certificate`, `coverage_*`, `preflight_*`, `overmeasure`, `exam_retake` (138 files, 93,000 lines) | none outside itself | tick 325 min | the clone level and the end of stops, offs and pauses (moved to `rimflow/upkeep.py`, a few seconds every other beat); `owner_rulings.py` stays |
| Maturation pages: `rm-maturation-page`, `maturation_now`, the page in his Drive folder | `public_monitors.py` (Mods Now) | 131 min | see ASK, Mods Now |
| Designer Pipeline: `designer_*`, `concept_tree`, `cleanse_*`, ten role texts (36 files, 20,000 lines) | none; last Designer run December 21 | 0 | nothing |
| Test lane on Guardian: `testq-tick`, `testq-steward-watch`, `testq/`, `steve_lane*` (75 files, 30,000 lines) | none; since December 16 it ran only its own filler jobs and one repair job | 580 min | the memory guard for an idle or oversized Guardian game (moved to `upkeep.py`) |
| Quiet scan and outside reviewer with its lander: three timers, 16 files, 6,700 lines | none; he turned them off on December 17 and 18 | 25 min | nothing |
| `rm-findings-judge` | none; its input is the test lane; 0 decided in 7 days | under 1 min | nothing |
| `rm-work-bundle-monitor` | none; a temporary report | under 1 min | nothing |
| `rm-troubleshooter-prod` | none; prints "MODE OFF" 288 times a day | under 2 min | nothing |
| Six models of our own process in `Utils/sim`, with their tests | none | 0 | nothing |
| Hooks of the old pipeline: `role_result_before_stop`, `filing_refusal_before_stop` | the role launches above | a start of Python in each turn end | read one by one before they go |
| Rule text: CLAUDE.md's Maturation section, `maturation_context.md`, `maturation_pipeline.md`, the Gemini scan line | agents read it | tokens in every start | the live rules inside move to `standing_rulings.md` |

## TRIM: it stays, cut to its core

| part | the danger it guards | cost a day | the core, and what goes |
|---|---|---|---|
| `./publish` and its 626 test rows | a landing that breaks main | in every landing | most rows and the slowest tests are the pipeline's own; they leave with it. The door itself stays |
| `rm-tip-check` | main is red and nobody knows | 567 min | 338 of 488 passes in one day looked at commits that change only ledger records. It now waits for a commit that changes code |
| `rm-door-reads-refresh` | landings get slow | 498 min | not touched before the Conductor's reading of December 28, 4 PM; the retired tests leave its work |
| `rm-public-monitors` | he uses the pages | 183 min | finished HanSolo runs are read once, not each pass; no Maturation page |
| `ops_watch`, metronome, deadman, ops census | a live part stops unseen; alarms on his phone | 175 min | the rules about the test lane, the mods' stages and the tick go |
| `control.py` and `./pipe` | his stops and settings | small | stops, offs, settings and `show` for accounts, games and runs stay; mod stages and grants go |
| Dispatcher | wakes the Conductor; alarm runs | part of the metronome | wakes and alarms stay; the Designer and Maturation triggers go |
| Ledger pushes, about 850 commits a day | his words get lost | one push each | his words still land at once. The tick's commits end with it. The big cost was the tip check on each one, and that ends |
| Hooks, 45 registrations | each a named past harm | up to 17 checks match one command | each check is read: a named harm that can still happen keeps it |
| `picture_judge` and `judge_beside` (6,700 lines) | a broken picture reaches him | 0 | the picture question stays; the Maturation look verdicts go |
| `detached_helper`, `fresh_reader`, `gemini_worker`, `codex_lane` | live, all day | in every start | only their Maturation parts go |

## KEEP: live, with a caller that is not the old pipeline

`account-plan`, `rm-account-usage`, `rm-account-resets`, account capture, augur (accounts) · `hansolo-sync` and the console
· `rm-game-watch`, the game lock, the bridge · `rm-run-alive`, `rm-clone-pack`, `rm-clone-return`, `rm-scratch-*`,
`rm-memwatch`, `rm-objstore`, `rm-order7` (disk and memory) · `rm-publish-watchdog`, `rm-verified-pointer` · `rm-deploy-update`
(it brings code to the timers' clone) · `rm-artpiped`, `rm-artpipe-idle-fill`, the art tools, the sound roster · `rm-mirror`
· `rm-defdump-db` · `timer-guard` · `rm-control-snapshot`, `rm-control-acts-export` (his orders, backed up) · his words
(`said.py`, `owner_rulings.py`, the card hooks) · phone alerts (`pager.py`, `rm-host-facts`, `rm-steve-*`) · Truestore with
`rm-canon-sweep` · `rm-family-clean` · `rm-ssd-check`, `rm-pool-room` (Guardian) · `modcheck` and each mod's own tests · the
Conductor's restart.

## ASK: he decides

| part | what it does for him | what it costs | view |
|---|---|---|---|
| Workshop Pipeline: `rm-list-dispatch`, `rm-list-effect`, `rm-work-router-page`, work bundles (59 files, 49,000 lines) | every 10 minutes it starts a helper by itself on an open ticket that is not a mod | 58 processor-minutes, and two or three helper runs a day. Of its 26 starts since December 20, 20 repaired our own machinery or sorted old tickets, and 6 were real work | GO. The list of tickets stays; the Conductor starts the work |
| The nightly test of the 8 mods that passed the old pipeline, with `rm-red-dispatch`, `rm-ops-reds`, the catch-up, the weekly run and the settings matrix | each night it runs 584 tests on 8 mods and starts a repair helper by itself for each failure | 8 processor-minutes, about an hour of wall time, and 5 helper runs in two weeks | GO for the nightly and the helpers. A HanSolo review plays the mod. Or keep one weekly run that only reports |
| The Operations role | an agent wakes three times a day on the clock, and at each alarm, reads the machine and repairs it | about 48M weighted tokens in 7 days, 101 runs (ESTIMATE from the runs' own records) | TRIM: keep the alarms for accounts, disk, load and landings; stop the three runs on the clock |
| Mods Now, the public page | shows the old pipeline's stage for each mod | it needs the Maturation code | replace its content with the mod roadmap that Solo Now already shows, or drop the page |
| Code Status Now and the clean or dirty record of each code file | shows how much code has a current review | 20 processor-minutes and 6,000 lines | GO. He turned the scan that feeds it off on December 17. The one fresh read of each fix stays |
| `rm-crystallize` and `rm-follow-through`, weekly model runs, and `rm-guiding-prose`, daily | propose rule edits; check that promised acts happened; test the prose check | one run each a week; the daily check is small | KEEP both weekly runs: their results were acted on; GO for the daily prose check |
| `rm-arteval-autojudge` | judges new art pictures by itself | 3 processor-minutes; 84 passes this week had nothing to judge | GO as a timer; the judge runs when an art job ends |
