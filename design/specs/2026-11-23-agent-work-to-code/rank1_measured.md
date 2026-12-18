# Rank 1 (the landing command), measured 7 and 14 days after it went live, and the pick of the next item

Item `RIMMANDRAKE_READ_LANDING_COMMAND_WEEK_THEN_PICK_OF_THREE`. Read on 2026-12-18, 12:10 AM to 1:30 AM PST, by a
Workshop Pipeline run (seat BENCH) on SteveDesktop. It follows `small_items_measured.md` (beside this page), which
started rank 1 on 2026-12-04. M is million weighted tokens (`weighted_v2`).

## How it was read

- Rank 1, `RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS` (`src/RimMandrake/Utils/finish.py`), went live at its
  close: 2026-12-04 7:56 AM PST (`a6867eef1c`). It has been live for 14 days.
- Instrument: `census/window.py`, unchanged since its build (md5 `ad6eed9f…` on both machines). Each reading is the sum
  of `window.py` on Archmagi and on SteveDesktop (turns, weighted tokens and runs summed before any rate). Both machines
  read 0 torn lines and 0 unread files. Every transcript is under `~/.claude/projects` on both machines (the account
  profiles' `projects` folders hold no file since 2026-12-04).
- Windows (each 7 days):
  - r1 A: 2026-12-04 8:00 AM to 2026-12-11 8:00 AM PST, the first full week with rank 1 live (2,346 runs, 1,304.0M);
  - r1 B: 2026-12-11 12:00 AM to 2026-12-18 12:00 AM PST (4,052 runs, 1,764.1M).
- **Window B holds a burst of 1,684 small judge runs** on SteveDesktop: the walk-look judge rooms
  (`-home-mandrake-rm-runs-judge-rooms-walk-look-*`, 1,706 transcripts, 2026-12-13 2 PM to 2026-12-16 2 PM PST, 184.0M,
  about 109k a run). They match none of the 18 counting rules (every count of SteveDesktop's B is the same with and
  without them), so they only add runs and lower every per-100-run rate. The rows below read B **without** them
  (2,368 runs, 1,580.2M) and give the share of the window's weighted tokens beside each rate.
- Readings: `/mnt/d/ClaudeWork/rimmandrake/scratch/a2c_r1_{A_2026-12-11,B_2026-12-18}_{arch,steve}/rates.json` and
  `a2c_r1_B_2026-12-18_steve_nowalk/rates.json` on SteveDesktop (Archmagi's own copies under the same path there). The
  sum: `a2c_r1_combine.py` beside them, its output `a2c_r1_combine.out`.
- "Per week" is the change per 100 runs times 19.07, the baseline's volume, as in `small_items_measured.md`.

## The landing pool

| window | `pure_landing` + `publish_refused` per 100 runs | turns per 100 runs | share of the window's weighted tokens |
|---|---|---|---|
| baseline (to 2026-11-23) | 5.72M | 253.2 | 6.3% |
| small items, window A (2026-11-24 to 12-01) | 4.26M | 184.3 | 6.1% |
| r1 A | 2.60M (`pure_landing` 1.67M, `publish_refused` 0.93M) | 113.4 | 4.7% |
| r1 B, without the walk-look judges | 2.99M (`pure_landing` 1.52M, `publish_refused` 1.47M) | 116.0 | 4.5% |

Against window A of the small items: -1.66M and -1.27M per 100 runs, **-31.7M and -24.2M a week** at baseline volume.
Against the baseline: -59.5M and -52.1M a week. `publish_refused` is not split by cause here (`p5.py` reads causes;
`window.py` does not), so the 215 form refusals that rank 1 was built to remove cannot be read alone.

**The fall is not rank 1's.** Rank 1 was almost never used:

- `finish.py` ran in 15 tool calls (10 sessions) in r1 A and in 1 call in r1 B, on both machines together. `./publish`
  ran in 2,396 and 2,565 calls; `cli.py close` in 509 and 275 (`census/finish_use.py`).
- By the reason that `finish.py` writes on a close, it made 4 closes in r1 A and 0 in r1 B, of 1,199 and 1,062 closes.
- Of the detached briefs launched, 26 of 468 (r1 A) and 8 of 457 (r1 B) named `finish.py`; every brief named
  `./publish`. Only the Work, Take and lane-cause briefs of `list_dispatch.py` named it. The Work Bundle brief, the
  footer of every detached brief and the filled command block (`brief_commands.py`) did not.
- Every other pool fell in the same weeks: the test pool (`one_test` + `red_green`) 2.78M -> 2.04M / 2.12M per 100 runs;
  `show` + `raw_ledger` 2.44M -> 1.41M / 0.86M; `wait` 2.22M -> 1.09M / 1.46M. The cost of a run fell from 694k to 556k
  and 667k. The landing pool's share of the week fell less (6.1% -> 4.7% / 4.5%).

Repaired in this run: the filled command block of every detached brief now carries a `finish.py` line, and the footer
points at it (promise `the-landing-command-is-offered`, `design/specs/2026-11-23-brief-commands/boundary.md`).

## Must not get worse

- **Closes that were reopened** (a broken live promise or a failed verify), by `rimflow.model.replay(observe=...)`, the
  method of rank 1's recorded baseline. The counter reproduces that baseline exactly (1,383 closes, 18 reopens, 1.30 per
  100). Script: `census/reopens.py`; output `a2c_r1_reopens2.out` beside the readings.

  | window | closes | reopens | per 100 closes | alarm items: closes / reopens | the rest: reopens per 100 closes | reopens after a `finish.py` close |
  |---|---|---|---|---|---|---|
  | baseline | 1,383 | 18 | 1.30 | 31 / 8 | 0.74 (10 of 1,352) | none (no `finish.py`) |
  | r1 A | 1,199 | 382 | 31.86 | 427 / 365 | 2.20 (17 of 772) | 0 of 4 |
  | r1 B | 1,062 | 411 | 38.70 | 442 / 394 | 2.74 (17 of 620) | 0 of 0 |

  The whole rise is alarm items (`kind alarm`, `OPS_*`, `LIVE_*`): an alarm item reopens at each new outage of the same
  alarm (`RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525` reads 22 outages). That is alarm volume, not wrong closes. The rest rose
  from 0.74 to 2.20 and 2.74 per 100 closes (most of them broken live promises; failed verifies 2 -> 1 -> 4). No reopen
  followed a close by `finish.py`, so rank 1 did not cause it. Watch: the second reading of rank 1 reads it again.
- **Work closed unfinished:** could not look. No reader separates a close that leaves a spec part unbuilt from a
  finished one: `--remainder` and `--no-remainder` are written by the closer. The reopen count above is the nearest
  reading.

## The guess against the result

Guess (corrected on 2026-12-04): about 24M a week. Result for rank 1 itself: about 0, at most what 16 calls and 4 closes
in two weeks saved `[measured: calls and closes]`. The landing pool fell by about 24M to 32M a week, but by other
causes. Lesson for the guesses: **a command that agents must choose to call delivers nothing until every brief that
lands work names it.** The small items that delivered were programs that ran without an agent choosing them
(`fetch_result` -96%, `lease_renew` -98%).

## The waiting items, with the guesses corrected

| rank | item | size | guess (2026-12-04) | corrected | why |
|---|---|---|---|---|---|
| 2 | `RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY` | large | 22M | not corrected (no census key reads its pool) | large; and a kit that the in-game driver must choose to run has rank 1's adoption risk |
| 4 | `RIMMANDRAKE_BUILD_ONE_TEST_CALL_PARENT_FIX_AND_FAULT` | medium | about 18M | about 13M (12M to 14M) if agents use it; about 0 if they do not | its pool fell 24% to 27% (2.78M -> 2.04M / 2.12M per 100 runs). `redgreen.py` is a command that agents must choose, the kind that rank 1 showed is not taken up by itself |
| 9 | `RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED` | medium | 10M | not corrected in tokens (no census key reads its pool); its pool grew | alarm items closed 31 -> 427 / 442 a week and reopened 8 -> 365 / 394 a week; detached runs named for an alarm (ops-, live-, tip-check-red-) 4 -> 42 / 56 a week `[guess ~60%: a file-name rule]`. The packet and the steady routes run by program: the launcher puts the packet in the brief, and a route answers without an agent |

DECISION: rank 9 (`RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED`) was the pick: it replaces an act by a
program that runs with no agent choosing it, the kind that delivered, and its pool grew about tenfold since its guess.
The pick is overtaken: **ranks 9, 4 and 2 were all built and closed on 2026-12-18 before it landed** (below). Nothing
is left to sequence. What is owed is the first reading of the three, 7 days after they went live, with rank 1's second
reading (`RIMMANDRAKE_READ_LANDING_COMMAND_AGAIN_ONCE_BRIEFS_NAME_IT`, wait to 2026-12-26). Rank 4 (`redgreen.py`) and
rank 2 (the visit and cycle kits) are commands that agents must choose: until a brief names them, their reading will
read about 0, as rank 1's did. This run put `redgreen.py` in every detached brief too (promise
`the-test-command-is-offered`). The kits are named in no brief: their live visit is UNRUN, so the second reading
decides whether the in-game driver's brief names them.

## Findings beside the rows

- **The three waiting items were built before this pick.** Their dated waits ended at 2026-12-18 8:00 AM UTC, the time
  this reading was due. A Gemini whole-jobs run of the parent cause
  (`RIMMANDRAKE_TICKET_TEN_AGENT_WORK_TO_CODE_CHANGES_SMALL_ONES_FIRST`, unit
  `rm-gemini-job-c29bfce7498d4204bb9a62c8f76487d9` on Archmagi) took them as work bundle members and closed rank 9 at
  8:31 AM, rank 4 at 8:41 AM (`f227a7a7`) and rank 2 at 8:47 AM UTC (`b191dc08`; its live visit UNRUN). A pick that is
  due when the waits it orders end cannot order them: a later chain of this kind sets the waits to end a day after the
  reading that picks.
- **The walk-look judge burst** (1,684 runs, 184.0M, 2026-12-13 to 2026-12-16, SteveDesktop) changes every per-100-run
  rate of window B by a factor of 1.7. Any later reading of a window that holds it reads the rates without those rooms,
  or by share of the window's weighted tokens.
