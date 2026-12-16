# SteveDesktop: a reading before discounting waiting Claude runs

Ticket: `RIMMANDRAKE_BRING_HIM_A_READING_FOR_THE_CHOICE_COUNT_A`.
Measured 2026-12-15, with completed runs from 2026-12-13 00:00 PST through
2026-12-15 22:07 PST. Code read at origin/main `a11d54c263`.

Recommendation: keep the admission count at one slot per live Claude run for now.
Discounting a positively identified waiting phase is worth a trial, but the present
evidence does not calibrate a safe CPU-slot fraction for either model or game waits.
The reading is complete; this report does not enact that later choice.

## What the current counter does

`src/RimMandrake/rimflow/run_host.py:live_units` counts active `rm-detached-*`
units, excluding return bookkeeping. `list_dispatch.py:host_facts` takes the larger
of that count and the lane's recorded count. `host_room` compares the count with
the configured maximum, without a model-wait or game-wait discount.

The control store's copy on SteveDesktop, revision 1192, answers:

```
./pipe settings ticket_lane.steve_slots
ticket_lane.steve_slots = 6 | copy r1192
./pipe settings ticket_lane.machine_load_per_core
ticket_lane.machine_load_per_core = 1.25 | copy r1192
./pipe settings ticket_lane.load_per_run
ticket_lane.load_per_run = 2.0 | copy r1192
```

No scheduling setting changed. No pipeline code changed. Six is the Claude ticket
lane's admission threshold; Codex jobs have their own admission path. The census
contains a peak of 12 overlapping recorded launch-to-end intervals, so six is not
a measured global concurrency ceiling. Launch-to-end intervals include setup and
finish time and do not prove that 12 Claude processes ran simultaneously.

The ticket's December 13 statement, "6.9 runs at 0.18 load per CPU", has no linked
raw series on the line. The ticket records an earlier observation, not a measurement of the CPU
cost of a waiting run. At 22:07 PST this job read 16 active Codex job services,
zero active Claude detached services, and whole-machine load 11.09 on 18 CPUs
(0.62 per CPU, using the larger of the one- and five-minute averages).
That sample describes a different workload and cannot confirm the earlier 0.18.
The machine reader's cache says `source=machine`, rather than its WSL-only fallback.

## Recorded time and the size of the possible gain

The census includes all 157 completed SteveDesktop Claude runs started in the
window, across Sonnet, Opus and Fable. The census includes unsuccessful runs.
Every row retains its unit, source record, launch/end times and missing-reading cause
in `evidence.json`; none of the three missing timing splits counts as zero.

| Reading | Sample | Result |
|---|---:|---:|
| Time outside main-thread tools, recorded as `model_seconds` | 154 runs | 117,957.244 s, 16.23% of timed main-thread wall time |
| Union of main-thread tool intervals | Same 154 runs | 608,772.282 s, 83.77% |
| Median per-run fraction outside tools | Same 154 runs | 21.01% |
| Missing timing split | 3 runs | UNMEASURED: unpaired tool call or result |
| CLI-reported API time / CLI duration | 133 final result files | 104,068.295 / 668,272.701 s = 15.57% |
| Missing or invalid final API duration | Remaining 24 runs | UNMEASURED; excluded from that ratio |

`detached_helper._transcript_seconds` measures elapsed time outside the union of
tool calls, within the first/last main-thread messages and the run's launch/end
window. The split does not directly measure idle CPU time: model streaming, hooks and
harness work can occupy that residual. The CLI's separate `duration_api_ms`
comparison has a different sample and denominator. In the same 133 accepted
runs, the transcript fraction outside tools is 14.35%
(95,847.049 / 668,027.234 s), compared with API time of 15.57%. The 21 timed runs
excluded from the API comparison have an outside-tool fraction of 37.66%
(22,110.195 / 58,702.292 s). The exclusions are therefore more model-heavy; the
API ratio does not independently validate the full sample's 16.23%.

No accepted API duration exceeds its launch-to-end window. Two excluded raw API
durations do: unit suffix `1797255710` reports 5,166.427 API seconds over 4,738.108
launch-to-end seconds; `1797292272` reports 4,549.675 over 2,852.116 seconds.
The raw duration fields remain in `evidence.json`; the two inconsistent readings
do not count as zero. Neither API time nor time outside tools isolates CPU use
during model requests or background tools that continue during inference.

For a sensitivity calculation only, keep all tool time at one slot and assign the
outside-tool fraction a weight `w`. The average charge is
`(608772.282018 + w * 117957.243979) / 726729.525997`.

| Hypothetical weight while outside tools | Average charge per run | Six slots / average charge |
|---|---:|---:|
| 0 | 0.8377 | 7.16 runs |
| 0.25 | 0.8783 | 6.83 runs |
| 0.5 | 0.9188 | 6.53 runs |
| 1 | 1.0000 | 6.00 runs |

The calculated counts are steady-mix equivalents, not measured throughput or permission to launch
that many runs. Even assuming zero charge outside tools yields about 19% more
runs in this sample, rather than several times the current six. A phase discount
also differs from charging an entire run a fraction because it waits sometimes.
The calculation holds the workload mix fixed and does not model synchronized
tool starts, disk room, memory or account room.

## CPU and memory: why the fraction is not yet calibrated

The surviving local journal starts on December 15 at 12:26 PST. Eight Claude
seat scopes ended since then with structured CPU and memory readings. The scope
contains the seat and its delegated tool cgroups (`claude_bounded.sh`); separately
started scopes, services and Windows game processes are outside that accounting.

| Completed job, identified by unit suffix | CPU seconds / scope seconds | Mean cores | Cgroup memory peak, GiB |
|---|---:|---:|---:|
| conductor-s-launch-order-1797363398 | 732.290 / 3,159.325 | 0.232 | 1.59 |
| a-selftest-that-could-not-lo-1797363481 | 1,358.625 / 3,641.702 | 0.373 | 6.02 |
| build-the-temporary-stop-as-1797356892 | 13,514.382 / 13,559.521 | 0.997 | 5.90 |
| night-order-of-2026-12-14-la-1797321161 | 4,761.447 / 51,663.909 | 0.092 | 2.58 |
| compare-utilitycreatures-liv-1797321470 | 2,590.797 / 56,735.673 | 0.046 | 2.75 |
| utilitycreatures-scene-speed-1797378504 | 298.472 / 603.302 | 0.495 | 1.53 |
| ignition-a-fresh-judge-decid-1797374497 | 1,780.793 / 6,545.041 | 0.272 | 6.15 |
| census-leaningscrub-walk-fix-1797363279 | 5,450.258 / 25,179.552 | 0.216 | 6.18 |

The duration-weighted average is 0.189 cores **per sampled scope**, not the fleet's
total CPU use or 0.189 of a Claude slot. The two overnight jobs contribute 67.3%
of the sampled scope time; the other six average 0.439 cores. A CPU core and an
admission slot have no measured exchange rate here. The roughly 22-fold range across jobs argues against
one blanket fraction for an entire run. Memory peaks include charged cache, are
not waiting-phase RSS, and did not necessarily occur together.

The completed UtilityCreatures comparison supplies a concrete game-related
example without opening a live game. Its transcript contains four calls polling
`pgrep -f "game_lock.py wait --any ..."` with `sleep 10`. Their merged elapsed
time is 13,224.505 s (3.67 hours). The whole 15.76-hour scope averaged 0.046 cores.
This proves long polling and low average local CPU in that run; it does not prove
that every polling second was waiting for a game. In particular, a command-line
search can match the polling shell itself. The scope also does not account for the
Windows game's CPU while a test is running.

**UNMEASURED:** CPU and memory isolated to confirmed model-wait and game-wait
phases; the fleet's concurrent wake-up peak; game-wait fraction across all runs;
completed work per hour after changing admission. Existing telemetry was queried
first: `telemetry series --grep wsl` returned Archmagi's unlabeled series, and
`telemetry series --grep cpu` returned none. The returned series cannot fill the SteveDesktop
gaps. No live game, bridge claim or new Claude run was used for this reading.

## Evidence and reproduction

The pipeline did not supply the requested comparison: the slot counter has no
phase measurement, and the ledger line had no outcome command or evidence file.
This job adds this reading and the numeric census, without changing that counter.

- `evidence.json` is the committed measurement. The file retains source paths and the
  eight journal messages with their structured numbers, without prompts or spend.
- Census command, from a clone: `python3 /home/mandrake/rm/runs/conductor_jobs/0748cf5dc1184fcba96fd0a22b60fa37/collect_reading.py .`.
  The census command reads current records again; the window end and live sample will move.
- Fixed-snapshot acceptance: `python3 /home/mandrake/rm/runs/conductor_jobs/0748cf5dc1184fcba96fd0a22b60fa37/check_reading.py .`.
  The acceptance first failed because this report was absent. The acceptance checks the arithmetic, sample
  partition, host/window membership, unknown readings and explicit limits.
- Existing timing-instrument regression: `python3 src/RimMandrake/rimflow/selftest_run_seconds.py`:
  eight tests passed, including overlapping tools, resumed/killed runs and missing
  readings. The regression validates the instrument's stated contract, not a slot weight.

A later trial could measure confirmed waiting phases and their resumed work
together, while preserving independent machine, memory, disk and account gates.
The current evidence supports that experiment; it does not select a production
weight or establish a throughput gain.
