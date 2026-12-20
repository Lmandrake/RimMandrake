# Assessment of the WholeGame HanSolo run, session 1 (2026-12-19 4:15 PM to 11:30 PM PST)

Line: `RIMMANDRAKE_ASSESS_WHOLEGAME_ORCHESTRATOR_AND_LEARNING_LOOP`. Written 2026-12-19 by a read-only BENCH helper.
The run under assessment is `~/hansolo/runs/WholeGame-20261220T001505Z` on Archmagi: one Fable 5.2 agent that orchestrates
the whole game. WholeGame started eight runs. This page reads its stream file, the stream files of those eight runs, their
`PROGRESS.md`, `NOTES.md`, `BAR_STATUS.md`, `GAMES.md` and `outbox/`. The design that follows from it is in `README.md`
beside this page (built 2026-12-20; its page moved to HanSolo).

The scripts that produced every figure are in the agent storage root, `scratch/assess_wholegame/` (`spend.py`, `analyze.py`,
`eff.py`). The scripts are not committed. Each figure below names the file it was read from, so a reader can measure it again.

## How the spend was measured

- Unit: weighted_v2 tokens. Prices come from `~/dev/Lodestar/sync/models.json` (the `MODEL_PRICES` of
  `src/RimMandrake/rimflow/role_launch.py`). One weighted token is the list price of one uncached Opus 5.5 input token.
- A session with a `result` row: the cumulative `modelUsage` of its last `result` row, which includes its subagents.
  Such a figure is marked **measured**.
- A session with no `result` row (the window ended at a context goodbye, or the session is still running): the sum of the
  `usage` of its assistant messages, each message id counted once. Such a figure is marked **floor**. `~/hansolo/LESSONS.md`
  measured the gap between the two methods: a floor leaves out most subagent spend and undercounts output. In the runs
  of this page that have both readings, the floor is between 0.57 and 0.76 of the measured figure.
- All figures were read at 2026-12-19 about 11:50 PM PST. Five runs were still running then.

## 1. Token value: what each weighted token bought

| Run | Model of the main session | weighted_v2 | Basis | What it bought (state at 11:50 PM) |
|---|---|---:|---|---|
| WholeGame | Fable 5.2 | 6,410,030 | measured | 5 outbox pages, 8 research reports, 8 runs started, `FOR_HIM.md` kept current, 9 checks of the fleet |
| FirstLanding | Fable 5.2 | 15,660,623 | 3 of 4 sessions floor | The first load of the whole mod list on 1.7 on record (317 mods, 110-150 s to the menu); start-up reds 34 down to 4; `FIRST_WEEK.md` ("nobody survives it"); a second start in which 12 of 12 Jawa live to day 7; the landing walk staged. Bars 1-6 pass by its own checks; no fresh review yet |
| Stillsand | Fable 5.2 | 20,314,268 | measured | 18 bars "working" by its own checks; walk save `STILL_WALK_1` staged; 4 Codex pictures. 7,481,196 of the 20.3M were Opus subagents in its first 3.1 hours |
| ExplosiveKnockback | Fable 5.2 | 9,972,706 | measured | Bars 1-13 checked live on 1.7, the air wave built; no walk map (bar 14) |
| Arms | Fable 5.2 | 17,523,240 | measured | `ARSENAL.md` and `LAWS.md` (410 weapons, 85 turrets, 262 armour pieces; the Balance run reads them); draft 0.2.2 and an unapplied candidate 0.3.0, both parked by the owner's ruling of 9:53 PM |
| ArmsReview001 | Opus 5.5 | 4,865,204 | measured | 14 findings; 7 of the 10 bars that the builder had called passing were failing |
| WreckedMachines | Fable 5.2 | 4,416,897 | floor | 0.2.0 built and passing its offline checks; a pick sheet of 20 machines in 4 grades (80 of 80 named by blind readers). Never loaded in a game |
| Balance | Fable 5.2 | 3,305,938 | floor | First version of the graphs and `FOR_THE_TALK.md` (12 anchors), as the owner ordered |
| StillsandReview001 | Opus 5.5 | 1,759,443 | measured, running | Review in progress; 13 bars listed with the look each needs |
| **All nine** | | **84,228,348** | 5 measured, 4 floor | |

Inside WholeGame's own 6,410,030 (measured, `metrics/20261220T001547Z_s001.jsonl`):

- Start-up, 4:15 to 4:44 PM, one turn of 71 calls: 4,649,252. Of this, 19 subagents (3 Opus, 16 Sonnet) cost 2,572,894
  (Opus 581,064, Sonnet 1,991,830). The 19 subagents produced the 8 reports in `research/`.
- Nine checks of the fleet, 5:09 PM to 11:30 PM: 1,760,778 in total, from 112,733 to 376,832 each. The prompt cache held
  on every check: each check wrote 5,934 to 24,126 new cache tokens against a context of about 250,000 to 300,000.
  WholeGame slept at most 3,400 s between checks, under the 1-hour cache life.

### Spend that bought nothing

- **ExplosiveKnockback, 2 idle wakes, 1,921,788 measured** (`ExplosiveKnockback-*/metrics/20261220T003528Z_s001.jsonl`,
  rows of 04:50 and 06:50 UTC). A claim waiter for Steve2 ran out at its two-hour limit, the session woke, found the game
  still held, and armed the waiter again. Each wake had 3 turns and fewer than 1,300 output tokens, and wrote about
  230,000 cache tokens: the whole context, because the 1-hour cache had expired during the two-hour wait.
- **Arms session 2, 7,529,958 measured.** A fix batch for the 14 findings of ArmsReview001. Arms session 2 built candidate 0.3.0, and
  then the owner ruled that weapon numbers wait for one joint renormalization. The candidate is parked and not applied. Candidate 0.3.0
  can be used after the owner's balance talk (the meeting that the Balance run's `FOR_THE_TALK.md` prepares), so its value is deferred, not certainly lost.
- **WreckedMachines, 4,416,897 floor, value deferred.** Everything was built offline and none of it was seen live
  (`BAR_STATUS.md`: 8 bars untested, 4 built but not seen live).
- Not measured: how much of the 19 start-up reports repeated each other. Four of the subagents read the owner's words
  (`V1 and owner words reading`, `Owner words and retrospectives`, `Find owner walk-acceptance evidence`,
  `Verify owner quotes`). The last one was rework: it found 13 of 38 "quotes" in WholeGame's pages were not the owner's
  verbatim words (`NOTES.md`). UNMEASURED: the share of the 2,572,894 that this overlap cost.

## 2. Efficiency

| What | Count | Source |
|---|---|---|
| Sleeps in WholeGame's main session | 17, 27,957 s in total; each one a background timer that cost nothing while it slept | `eff.py` on WholeGame's stream file |
| Lock calls by the nine runs (query / claim / wait / release) | WholeGame 11/1/0/0; FirstLanding 45/4/5/11; Arms 30/5/2/5; Stillsand 29 queries; WreckedMachines 29 queries; ExplosiveKnockback 15 queries; ArmsReview001 16/3/1/1; Balance 9/5/0/4; StillsandReview001 8 queries | `eff.py` |
| Files read 3 times or more by the main session | 1 (FirstLanding, `FirstLandingFixesMod.cs`, 3 times); 0 in the other 8 runs | `eff.py` |
| Identical shell commands run 3 times or more | FirstLanding 12, WreckedMachines 2, Arms 2, Balance 2, the others 0 or 1. Most are deliberate repeats of a run's own probe | `eff.py` |
| Runs that waited for a game while another game was free | 2: ExplosiveKnockback and WreckedMachines waited for Steve2, which the Graffiti line held all evening. At 10:50 PM ExplosiveKnockback read Steve1 and Steve3 free, but its `GAMES.md` allowed it only Steve2 | `ExplosiveKnockback-*` row of 06:50 UTC; both `GAMES.md` |
| Hours that ExplosiveKnockback waited with only bar 14 (the walk map) left | about 4.6 (6:51 PM to about 11:30 PM, when WholeGame allowed Steve1) | its row of 02:51 UTC; WholeGame `PROGRESS.md` 12:35 AM |
| Hours that FirstLanding waited for ArchSmall at start | about 2.5, until WholeGame gave it ArchBig at 5:20 PM | WholeGame `PROGRESS.md` 5:20 PM |
| Idle game-hours across the five games | UNMEASURED: `game_lock.py` keeps only the current holder, so no record of past holds exists | `src/RimMandrake/rimflow/game_lock.py` |
| Work done again | 3 cases: the quote check (13 of 38 quotes repaired); the Arms fix batch (parked, see above); ExplosiveKnockback gave Steve2 back at WholeGame's request and then could not take it again | `NOTES.md`; Arms `PROGRESS.md`; ExplosiveKnockback row of 02:51 UTC |

## 3. Competence

### Decisions that were right

- **FirstLanding was the first line started (the "spine").** By 9:00 PM it showed that every Jawa dies before day 7
  on the real list. That set the first milestone: an opening that a careful player survives (`FIRST_WEEK.md`;
  `BAR_STATUS.md` bars 1-6 pass).
- **FirstLanding got a second game at 5:20 PM**, after 2.5 hours of waiting. The first full-list load on 1.7 followed at
  5:40 PM (`PROGRESS.md` 5:20 PM and 6:05 PM).
- **No walk counts as ready from a builder's word.** ArmsReview001 (4,865,204) found 7 of 10 bars failing where the
  builder had reported 10 of 10 passing. WholeGame took the Arms walk off `FOR_HIM.md`, the one page the owner reads (`ArmsReview001-*/BAR_STATUS.md`).
- **Quotes were checked before they reached the owner.** 13 of 38 were not his verbatim words. WholeGame recorded a
  rule (grep the quote in the clone) in `NOTES.md`.
- **The fleet checks stayed inside the cache life.** All 9 wakes read the cache instead of writing it again (see §1).
  A wake that missed it would have cost about 1,000,000 more, as ExplosiveKnockback's did.
- **WholeGame obeyed the owner's rulings within the hour.** WholeGame stopped Arms and started Balance within 38 minutes of
  the ruling of 9:53 PM, and passed the biome-ritual deferral of 8:25 PM to Stillsand.

### Decisions that were wrong

- **Arms was started to set numbers for the whole game from recorded laws.** WholeGame says so itself
  (`HOW_I_RUN_IT.md`: "I learned this by getting it wrong"). Arms and its review cost 22,388,444 (measured), and the
  result is a draft that the owner parked.
- **Two runs were given one contested game and no other.** WholeGame gave ExplosiveKnockback and then WreckedMachines
  only Steve2, while the Conductor's steward chain (a RimMandrake helper that ran fix passes and reviews of five mods) used Steve2 all evening. At its own 10:20 PM check it wrote that both were
  waiting on Steve2. WholeGame allowed ExplosiveKnockback Steve1 only at about 11:30 PM, and at 11:50 PM WreckedMachines still
  had only Steve2. Its own rule (`HOW_I_RUN_IT.md`: "A game or account idle while a line waits is my fault") names this
  fault. No program checks for it.
- **The two-hour claim waiter.** The ExplosiveKnockback run chose it, but no rule from WholeGame or the harness warned
  about the cache. WholeGame kept its own wakes under one hour, but it did not pass that practice to its runs. The cost
  was 1,921,788 for two wakes that did nothing (§1).
- **PLAUSIBLE: WholeGame put off parking its runs when the lukas and steven accounts fell fast.** At 10:05 PM WholeGame measured lukas 71% and steven 65%, a joint burn
  of about 5 points an hour, and 89 hours to the reset. Those figures leave about 27 hours of work left at that rate. WholeGame put the stop
  rule off to the morning check, about 8 hours away (about 40 points at that rate). Some of that burn was not
  WholeGame's: other work uses the same accounts. So this finding is plausible, not confirmed.
- **A child drove a game without the lock** (FirstLanding on ArchBig, 5:36 PM, 2 minutes, while Arms held it). FirstLanding
  reported it and undid it. The repair stays prose: a lock paragraph in every new `GAMES.md`, and a refusal in
  FirstLanding's own tools only. No program stops another run from doing the same.

## What this means for learning between runs

Four of the wrong decisions above were already known before this run. Each was known as prose, and no program
stopped them:

- WholeGame's own rule "a game idle while a line waits is my fault"
- the cache life, which `~/hansolo/LESSONS.md` measured on 12-17 and WholeGame itself followed
- the lock etiquette in `GAMES.md`
- the 12-19 lesson about numbers for the whole game, written after the Arms spend

The runs keep 4,071 lines of `NOTES.md` across 40 runs. 3 of those lines are tagged as lessons, and no program reads
them into a later run. `~/hansolo/LESSONS.md` (168 lines) is not copied into a run, and `harness/run_CLAUDE.md` does not
name it. `field_guide/` is copied into every run, but only by hand from RimMandrake on 12-16.
The loop that closes this gap was built on 2026-12-20: `README.md` beside this page.
