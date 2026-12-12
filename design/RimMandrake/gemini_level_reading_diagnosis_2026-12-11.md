# Why the plan did not read the Gemini account level reliably (diagnosis of 2026-12-11)

The user's order, 2026-12-11: "I want you to thoroughly diagnose why we don't read the actual Gemini account level
reliably. We need to be able to plan and schedule account usage correctly."

Line: `RIMMANDRAKE_DIAGNOSE_WHY_THE_GEMINI_ACCOUNT_LEVEL_IS_NOT_READ`. Re-measure every number below with
`python3 src/RimMandrake/Utils/agy_level_census.py --hours 140` (it reads Augur's saved samples and changes nothing).
Unless a line says otherwise, the window is 2026-12-06 00:44 PST to 2026-12-11 20:43 PST: 140 hours, 8380 samples.

## Words used on this page

- **Gemini pool**: the Antigravity (`agy`) account's "Gemini Models" quota. It has a **weekly** limit and a
  **five-hour** limit. The second pool, "Claude and GPT models" (`agy claude+gpt`), has the same two limits.
- **Level**: the percent of the weekly limit that is left.
- **Reading**: one measurement of the level, with the time it was taken (`measured_at`) and the time the limit resets.
- **Meter**: Augur's collector `AgyQuotaCollector` (`~/dev/MandrakeWorkflows/augur/augur/collectors/fleet.py`). It has
  two sources. The **statusline** source is a file that agy's status line writes each time an agy session redraws
  (`latest_quota.json`); the meter uses it while the file is under 900 s old. The **`agy -p /usage`** source is a
  command that the meter runs at most once every 600 s, only when the status-line file is older than that.
- **Snapshot**: Augur's live file `D:\ClaudeWork\augur\live\snapshot.json`. The meter's result is its block
  `fleet.antigravity`: a list of rows, or `{"unknown": "<cause>"}`. Augur saves one sample of it a minute in
  `D:\ClaudeWork\augur\samples\snap-<date>.jsonl`.
- **The plan**: the account plan (`src/RimMandrake/Utils/account_plan.py`, `./acct`). It reads Gemini through
  `gemini_lane.read_augur_pools`, as do the work router, the Codex lane's Gemini door and the whole-job sender.
- **Stale**: older than the plan's freshness limit. A stale reading gives no level (`./acct can-use agy` answers
  COULD NOT LOOK), but it still shows its last level and its age.
- **Burn rate**: the points of the week that a pool uses in an hour.

## What the plan lost, in sum

Before the fixes, the plan had **no usable Gemini level in 201 of 8380 minutes (2.4%), in 150 separate episodes**,
which is about 26 a day. Two causes made these minutes; a third cause kept the plan from scheduling Gemini at all.

| cause | minutes | episodes | built fix |
|---|---|---|---|
| A. The plan's 900 s freshness limit is shorter than the meter's gap | 81 | (inside the 150) | the limit is now 2700 s, with its danger and evidence |
| B. Augur's block reads `unknown: warming_up` | 119 | 117 | Augur keeps its last reading; the plan holds the last recorded reading |
| C. The plan keeps no history of Gemini readings, so it has no burn rate | all | - | a history file and a burn rate |

Replayed over the same 8380 minutes with the fixes (the last reading held, the 2700 s limit), the plan has a usable
level in every minute. The oldest reading it then uses is 1299 s old. The median age of a held reading is 950 s.

## Cause A: the freshness limit was shorter than the meter's gap

**Measured.** The meter made 801 distinct measurements. The gap between two measurements has a median of 601 s, a
p90 of 912 s and a maximum of 1299 s. A new measurement first stands in a sample a median of 74 s after it was taken.
The gaps are long because of the meter's design: while the status-line file is under 900 s old the meter runs no
`agy -p /usage`, so a quiet agy session leaves the reading to age to 900 s or more before the other source runs.

The plan called a reading stale when it was older than 900 s (`augur_snapshot.DEFAULT_MAX_AGE_S`, a limit made for
all of Augur's signals). The reading was older than 900 s in **81 minutes**.

**What it cost.** In each such minute `reading()` gave no level (state STALE). `./acct can-use agy` answered
COULD NOT LOOK, and the Codex lane sent no Gemini job.

**Fix built.** `gemini_lane.AGY_READING_MAX_AGE_S = 2700`. Its danger: a level that no longer describes the pool
sends work to a pool that has burned past its line since the reading. Its evidence: the longest measured gap is 1299 s,
so 2700 s is about twice it; the fastest measured fall of the weekly level inside 2700 s is 3.0 points (inside 900 s,
2.7 points; inside an hour, 4.0 points). The reading keeps its age (`age_min`), and `./acct readings` and
`./acct status` print it. Past the limit the reading is STALE, never 0, and its reset time stays known.

## Cause B: Augur's block said `warming_up`

**Measured.** The block read `{"unknown": "warming_up"}` in **119 minutes, in 117 episodes**; the longest was 6 min
(2026-12-09 2:13 AM PST). Over the whole history since 2026-12-01 there were 146 episodes: 123 came right after a
statusline row, and 23 at a daemon restart. In the 140 h window, the row before each episode shows the cause:

- In 111 of 117 episodes the row before was a statusline row 600 to 1020 s old (106 of them 900 to 1020 s). The
  meter, when the status-line file passed 900 s, set its last reading to nothing (`self._latest = None`) and started
  `agy -p /usage` in the background. Until that command answered, `read()` had nothing and said `warming_up`: one
  minute in most episodes. The 6-minute episode has a hole in the samples (Augur wrote none from 02:13 to 02:18), and
  the `/usage` reading that ended it was taken at about 02:18. Why Augur paused then is not found out.
- In the other 6 episodes Augur's daemon had restarted (7 counted with the restart of this repair).

**What it cost.** `read_augur_pools` returned nothing, so the plan had no level **and no reset time**. A line schedule
is placed against the reset, so without it the plan used the schedule's highest percent. At 5:59 PM PST 2026-12-11 the
router's page read "90% line, COULD NOT LOOK: the line schedule of agy cannot be placed: the reset is not measured: its
highest percent, 90%, holds", 3 minutes after a good reading of 19% (the Conductor's reading; not measured again
here): a pool with 17% left was closed.

**Fixes built.**
- Augur (MandrakeWorkflows `3c2c8a18`): when the status-line file ages out, the meter keeps serving its last reading,
  with its own `measured_at`, until `agy -p /usage` answers. `read()` still ends it after 2.5 × 600 s, and a failed
  command still replaces it with its cause. Test:
  `augur/tests/test_fleet.py::test_agy_quota_stale_tap_keeps_last_reading_while_the_probe_runs` (red, then green).
- The plan: `read_augur_pools` records each new reading in a history file (below). When the snapshot has no reading of
  a pool (no file, or an `unknown` block, as after a daemon restart), the last recorded reading holds, with its level,
  its reset and its age, and its `why` says so: "Augur's snapshot has no Gemini reading now (Augur: warming_up); the
  reading of N min ago holds". Past 2700 s it is STALE, and its reset is still known, so a line schedule can still be
  placed.

## Cause C: no history, so no burn rate

**Measured.** `./acct status` printed "BURN MODE agy: UNMEASURED ... no burn rate is measured", and `./acct status`'s
demand lines printed "agy COULD NOT LOOK (burn rate is unmeasured)" and the same for `agy claude+gpt`. The plan's
Gemini reading was read from the snapshot alone, with no record of earlier readings, so no rate could be measured.

**What it cost.** The plan could not say how many Gemini points the week would erase at its reset (Burn Mode), and the
demand line could not say how many points would expire. The plan could not forecast or schedule Gemini.

**Fix built.** Each reader of `read_augur_pools` appends each pool's new reading (once per `measured_at`) to
`~/.local/state/rimmandrake/account_plan/agy_readings.jsonl`. The file keeps 8 days and is cut back when it passes
1 MB (about 60 KB a day is written). `gemini_lane.history_burn` gives the burn rate over the plan's burn window
(`numbers.forecast.burn_window_h`, 24 h): the **net** fall of the level inside each week, summed, divided by the hours
covered; under an hour of history is no rate. It uses the net fall and not the sum of each step down, because the two
sources round differently: `agy -p /usage` gives whole points (469 of 469 readings), the status line gives tenths, and
readings of the two step down and up by up to 1.7 points with no work between them. Summing each step down would
count that saw-tooth as burn. The plan's Gemini reading (`agy_reading`, which Burn Mode reads) and the demand line
(both pools) now carry this rate. Over the 140 h the weekly level fell from 96.6% to 16.8%: 0.57 points an hour.

## The two sources agree

**Measured.** 166 statusline readings had an `agy -p /usage` reading within 30 min. They differ by a median of 0.3
points, a p90 of 0.6 and a maximum of 1.7. No statusline reading stood more than 2 points over the `/usage` reading
that came after it, so in this window the status line did not hide a real drop. The level never rose by more than 1.5
points inside one week. Each row carried one reset time in the window.

**Not measured.** How old the quota inside a status-line redraw is. agy redraws its status line from a cached quota,
and the meter takes the file's write time as `measured_at`, so a statusline reading may be older than its age says.
The meter refuses a file whose own reset times are past (the replay of 2026-12-03, MandrakeWorkflows ticket
`MANDRAKEWORKFLOWS_LABEL_AGY_QUOTA_ESTIMATES_HONESTLY`), but a replay inside one window is not caught. The agreement
above bounds its effect in this window to under 2 points.

## The five-hour pool (a proposal, not built)

**Measured.** The plan's Gemini door (`./acct can-use agy`, `gemini_lane.advice`) reads only the weekly level. The
five-hour level is read only by `gemini_lane.pool_room_refusal` (the Codex lane and the whole-job sender), and it
refuses only when the five-hour pool is at 0%. On 2026-12-02 two Opus-high jobs emptied the five-hour pool in about
25 min. In this window the Gemini five-hour pool never fell under 75%.

**What it costs.** A job can be sent to a five-hour pool with a few points left; it fails when the pool is empty.

**Proposal.** Refuse a new Gemini job when the five-hour level is under what one job uses, read from the history
(the fall of the five-hour level per job). The history file already keeps the five-hour level and its reset, so the
rate can be measured. How the plan paces this pool is a design choice, so it is left to the Conductor.

## A pool that is not used: its reset moves

**Measured.** The `agy claude+gpt` pool read 100% in 446 readings since 2026-12-08, and its reset was 168.0 h after
each reading (median and maximum; the minimum, 151.0 h, is a reading taken after a small use began a week). The Gemini
pool did the same before 2026-12-05 5:23 PM, when its first use began the week that resets Sat Dec 12 5:23 PM PST.
So a pool's week begins at its first use, and until then its reset moves with the clock.

**What it cost.** With a burn rate now measured, the demand line would have said that such a pool's points expire at
a reset that never comes (100 points less the burn of 168 h).

**Fix built.** `demand_line.week_not_started`: an Antigravity pool at 100% whose reset is a full week (within 600 s)
after its reading has not started its week; its expiring points are 0, and the line says why. Test:
`selftest_gemini_level_reading.py` `t_an_unused_pools_week_has_not_started_and_nothing_expires` (red, then green).
The plan's line schedule of an unused pool is placed against a reset a week away, so it holds the schedule's line at
the start of a week; at 100% the Gemini pool is over its 90% line, so this closes nothing.

## The hour after the weekly reset (Sat Dec 12 5:23 PM PST)

Read from the code, not seen live (the reset is tomorrow):

1. At the reset, the status-line file's reset time is past, so the meter refuses it and runs `agy -p /usage` (at most
   one 600 s interval later).
2. Until that reading comes, the snapshot (or the held reading) carries the old reset. The plan's `reading()` then says
   RESET PASSED and gives no level: `./acct can-use agy` answers COULD NOT LOOK, and no Gemini job goes. This lasts
   until the next measurement, bounded by the meter's gap (1299 s measured).
3. The new reading reads 100%, and if nobody uses the pool its reset moves (above). The burn rate keeps the last
   week's falls for the 24 h window; a fall across the reset is not counted as burn.

## What else was found and fixed in this run

- The history reader dropped the first line of a short file as if it were a partial line, so it wrote a reading twice
  (seen live in the first minute). Fixed with its test (`t_each_reading_is_recorded_once`, two pools).

## What stays unmeasured

- How old the cached quota inside a status-line redraw is (above).
- The burn rate of the live plan in its first hour: the history began 2026-12-11 8:38 PM PST, so `./acct status`
  reads the rate only after an hour of readings.
- The plan in the hour after the weekly reset: read from the code, not seen live.
- How much of one job's use the five-hour pool takes: not in this window's data (lowest 75%).
- Why Augur wrote no sample from 2026-12-09 02:13 to 02:18 PST.
- (Not a fault: 82 of 801 measurements carry no `source`. All are from before 2026-12-06 5:20 PM PST, when Augur began
  to name the source of each row.)

## Commands

- The census of this page: `python3 src/RimMandrake/Utils/agy_level_census.py --hours 140`
- The plan's Gemini answer now: `./acct can-use agy`; the level with its age: `./acct readings`; Burn Mode and demand:
  `./acct status`
- The history: `~/.local/state/rimmandrake/account_plan/agy_readings.jsonl`
- The tests: `python3 src/RimMandrake/rimflow/selftest_gemini_level_reading.py`; Augur's:
  `cd ~/dev/MandrakeWorkflows/augur && uv run --no-project --with pytest python -m pytest tests -q -o addopts=""`
