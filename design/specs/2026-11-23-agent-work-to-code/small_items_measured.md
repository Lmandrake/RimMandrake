# The five small items, measured 7 days after they went live, and the pick of the next item

Item `RIMMANDRAKE_READ_SMALL_ITEM_MEASUREMENTS_THEN_PICK_OF_FIVE`. Read on 2026-12-04, 5:25 AM to 7:30 AM PST, by a
Workshop Pipeline take run (seat BENCH), as the Conductor's call under the Evidence-for-Ask rule.

## How it was read

- All five items went live between 2026-11-23 10:01 PM and 2026-11-24 12:29 AM PST (their close events). So every
  item is more than 7 days old.
- Instrument: `census/window.py` (unchanged since its build; the same md5 on both machines).
- **The transcripts are on two machines.** Archmagi holds the baseline week and the Conductor window
  (`-home-mandrake-rm-bench`). SteveDesktop holds the detached runs that it ran from 2026-11-24 4:36 PM PST. A reading
  on one machine alone is a part reading (SteveDesktop alone saw 2 runs of the baseline week). Each reading below is
  the sum of `window.py` on Archmagi and on SteveDesktop.
- Calibration: `window.py` on Archmagi over the baseline week gives 1,907 runs (recorded: 1,908), `help` 2,804 (2,807),
  `show` 1,613 (1,615). The instrument reproduces the baseline.
- Windows (each 7 days):
  - baseline: to 2026-11-23 7:56 PM PST (1,907 runs, 1,717.6M, 901k a run);
  - A: 2026-11-24 12:30 AM to 2026-12-01 12:30 AM PST, the first full week with all five live (2,960 runs, 2,053.1M,
    694k a run);
  - B: the 7 days to 2026-12-04 5:00 AM PST (2,137 runs, 1,458.1M, 682k a run).
- Readings: `/mnt/d/ClaudeWork/rimmandrake/scratch/a2c_arch_*/rates.json` and `a2c_after_*/rates.json` on SteveDesktop
  (Archmagi's own copies are under its `D:\ClaudeWork\rimmandrake\scratch\a2c_steve_read_*`). The sum:
  `a2c_combine.py` beside them.
- "Per week" below is the change per 100 runs times 19.07, the baseline's volume, so that a figure compares with the
  item's guess. The ten pools overlap: the rows do not add up.

## One row for each item

| rank | item | baseline (per 100 runs) | after, A / B (per 100 runs) | change per week at baseline volume, A / B | must not get worse | the guess against the result |
|---|---|---|---|---|---|---|
| 3 | `RIMMANDRAKE_FILL_COMMANDS_INTO_BRIEFS_HELP_ASKED_2807_TIMES` | `help` 147.0 turns, 2.68M; `help_ledger_verbs` 59.5 turns, 1.20M | `help` 118.2 / 118.0 turns, 2.42M / 2.44M; `help_ledger_verbs` 31.9 / 32.5 turns, 0.85M / 0.83M | `help` -5.0M / -4.6M (`help_ledger_verbs` -6.7M / -7.1M; other help rose about 2M) | `wrong_flag` 18.1 -> 11.1 / 10.7 turns per 100 runs: better. First load of a run: could not look (no census rule reads it). | Guess 20M; result about 5M (25%). The good-result bar (`help_ledger_verbs` under 20 per 100 runs) is not reached: 32. |
| 5 | `RIMMANDRAKE_CARRY_RESULT_IN_CONDUCTOR_WAKE_408_FILES_OPENED` | four Conductor keys 89.2 turns, 2.87M (54.8M a week); `fetch_result` + `report_after_fetch` 0.80M | four keys 45.6 / 59.0 turns, 2.00M / 2.87M; `fetch_result` 47 / 49 turns a week (408 before) | four keys -16.5M / -0.1M; fetch and report alone -14.2M / -13.7M; wake and state reads -2.3M / +13.6M | Results that nobody acted on: could not look (the builder did not count a baseline; no reading tool exists). Average Conductor turn: **worse**, 30.0k -> 37.8k weighted (median 23.4k -> 30.8k). See the finding below. | Guess 18M. The part that the item removes by program (fetch and report, 408 -> 47 turns) gave about 14M, as guessed. The wake and state reads did not fall. The good-result bar (`fetch_result` under 100 a week) is reached. |
| 6 | `RIMMANDRAKE_PASTE_ITEM_HISTORY_INTO_BRIEFS_1503_SHOWS_CUT` | `show` + `raw_ledger` 127.2 turns, 3.00M | 107.9 / 97.2 turns, 2.44M / 2.33M | -10.7M / -12.7M | Work already done (`census/already.py`, a wording rule): 93 of 701 results (13.3%) -> 222 of 1,112 (20.0%) in window A; records not read rose from 29 to 200. Watch, see below. First load: could not look. | Guess 15M; result 11M to 13M (71% to 85%). |
| 7 | `RIMMANDRAKE_LENGTHEN_WAITS_UNDER_ONE_HOUR_CACHE_DIES_AFTER` | `wait` 118.5 turns, 2.26M; `cache_rebuilt_after_gap` 1.3 turns, 1.03M | `wait` 121.0 / 122.6 turns, 2.22M / 2.41M; `cache_rebuilt_after_gap` 0.3 / 0.2 turns, 0.14M / 0.12M | `wait` -0.8M / +2.9M; cache rebuilds -16.9M / -17.3M | `cache_rebuilt_after_gap`: better by far (25 turns -> 10 and 4). Hung jobs found late: could not look (no baseline; the HUNG log of `waitalive.py` has no week before). | Guess 8M from fewer waits; result about 0 from waits. The saving came where nobody guessed it: about 17M from cache rebuilds that no longer happen. |
| 10 | `RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES` | `progress_note` + `lease_renew` 35.9 turns, 1.14M | 29.6 / 26.0 turns, 0.61M / 0.51M; `lease_renew` 0.2 / 0.4 turns | -10.1M / -11.9M (`lease_renew` alone -7.4M / -7.3M) | Leases that lapsed under a live run, and stopped runs with no state: could not look (the builder did not count the baselines; no reading tool exists). | Guess 8M; result 10M to 12M (125% to 150%). PROGRESS notes per 100 runs did not fall (25.3 -> 29.4 / 25.6): briefs ask for them. Each note costs less. |

The whole week per run fell from 901k to 694k and 682k (-23% and -24%). Many changes landed in those weeks; this
figure is not the five items alone.

## What the small items taught about the guesses

- **A program that replaces an act delivers.** `fetch_result` fell 96%, `lease_renew` 98%, `show` and `raw_ledger` 20% to
  25%. These items gave 75% to 150% of their guess.
- **A text that asks the agent to stop an act gives little.** `help` fell 20% against a guess of 40%; the waits did not
  fall at all. These items gave 0% to 25% of their guess.
- **A saving can come from a side that nobody guessed.** Rank 7 saved about 17M through the cache, not through fewer
  waits.
- **The pools moved without their items.** The landing pool (`pure_landing` + `publish_refused`, rank 1) fell from 5.72M
  to 4.26M and 3.85M per 100 runs (-26% to -33%). The test pool (`one_test` + `red_green`, rank 4) fell from 3.00M to
  2.78M and 2.62M (-7% to -13%).
- The guessed sum of the five was 69M a week; the measured sum is about 43M to 64M, with overlap. The guesses were
  right in size where the item replaced an act by a program.

## The waiting items, with the guesses corrected

| rank | item | size | guess | corrected | why |
|---|---|---|---|---|---|
| 1 | `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS` | medium | 35M | about 24M (23M to 26M) | its pool fell 26% to 33%; it replaces acts by a program, the kind that delivered; its pool is still the largest measured (4.26M per 100 runs, 82.6M + 43.4M in window A) |
| 2 | `RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY` | large | 22M | not corrected (no census key reads its pool) | large, and the owner postponed large items |
| 4 | `RIMMANDRAKE_BUILD_ONE_TEST_CALL_PARENT_FIX_AND_FAULT` | medium | 20M | about 18M (17M to 19M) | its pool fell 7% to 13% |
| 8 | `RIMMANDRAKE_MOVE_STAGES_BY_PROGRAM_REVERSES_A_WRITTEN_NEVER` | medium | 10M | none | dropped on 2026-12-02 (stale, the open-ticket sort); no ruling is asked |
| 9 | `RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED` | medium | 10M | not corrected (no census key reads its pool) | smallest |

DECISION: `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS` (rank 1) goes next. It has the largest corrected
saving (about 24M a week), it is medium, and it replaces acts by a program, the kind of change that delivered. Ranks 2,
4 and 9 keep waiting until the 7-day reading of rank 1. Rank 8 is dropped and asks for no ruling.

## Findings beside the rows

- **The Conductor's turns cost a quarter more** (rank 5's must-not-get-worse). Over `-home-mandrake-rm-bench` on Archmagi:
  baseline 127 sessions, 6,443 turns, 193.3M, mean 30.0k; window A 67 sessions, 7,233 turns, 273.2M, mean 37.8k;
  window B 71 sessions, 7,568 turns, 293.6M, mean 38.8k. The cause, measured: cache read per turn 217k -> 298k tokens;
  cache write per turn 3.5k -> 3.5k (flat); output 745 -> 933; Fable's share of turns 84% -> 97%. The first 50 turns of a
  session already cost more (28.0k -> 39.3k). The standing context is about 81k tokens larger. `CLAUDE.md` grew from
  40.9k bytes (2026-11-20) to 87.0k bytes (2026-12-04), about 11k tokens of that. The wake text is not written again
  each turn (cache writes are flat). This reading cannot tell how much of the rest is the wake that stays in the context
  and how much is other context. Filed as its own item (below).
- **The already-done share rose** (rank 6's must-not-get-worse): 13.3% -> 20.0% of the results read. The rule is a wording
  rule: it cannot tell a run that found the work done at once (the old-work filter working, as in the Workshop
  Pipeline's take runs since 2026-11-26) from a run that did the work twice. Records not read rose from 29 to 200, so the
  share is less sure. No double work was shown: no item. The next reading of rank 1 reads it again.
- The measurement commands in the five items' prose run on one machine. Since 2026-11-24 the runs are on two machines.
  The next reading sums both (lesson filed).
