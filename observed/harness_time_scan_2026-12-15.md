# Harness time-scan follow-up, 2026-12-15

Line: `RIMMANDRAKE_HARNESS_FIXES_FROM_THE_TIME_SCAN_GIMME_SOME_SLACK`.
Source: `design/RimMandrake/live_test_time_2026-12-14.md`, the offline gate and DirectSun driver findings.
Current code was read after fetching origin/main at `49bd0bc3202fe274438a13a770ea0c6fe6258da6`.

## Gimme Some Slack

The old LayFootDrop text pin has already been removed from `validation.py`; the C# selftest’s behavioral check covers that lead.
The remaining fault was `proof_all.py --live` running the complete offline gate through WSL every time. The new
route prepares the raw offline verdict and a separate copy of the generated design spec for clean HEAD in scratch.
A live proof reads the prepared result; absent preparation refuses before Proof construction. Debug partial routes
retain their existing skip behavior. An allow-red override does not enter the cache.

`python3 src/RimMandrake/GimmeSomeSlack/northstar/selftest_proof_gate_cache.py` failed all four promise tests before
the change and passed all four afterward. The unchanged proof harness regression suite reads ALL PASS.
The cache fixture counts one gate execution across preparation, repeated preparation and live-route admission.
No actual offline validation battery or live proof was run: this evidence decides the harness's routing and cache,
not Gimme Some Slack's mod behavior or the current offline battery verdict.

## DirectSun

The scan's rehearsal 13b predates later changes. Commit `e8713f865ea1f8b633637e43938c4de195282694` records a
0.82-second PowerShell process-list cost and a 0.3-second first-poll wait. Later commits cache the heartbeat filename
(`d4f08e231dd04762e093e3e29e16b81c482d2a18`), recheck the sole process at every admission
(`1f9fd97de2`), and use a warm PowerShell to answer process lists (`dd1a7c9cc2`). The herd watch now records one
clock run per herd (`caf1721784`). The listed commits are existing changes; this job changes no DirectSun code.

Read-only cProfile experiment, same clone, no bridge connection or game claim:

```python
import cProfile, sys, time
sys.path.insert(0, 'src/RimMandrake/Utils')
import scene_world, game_instance
world = scene_world.RealWorld()
profile = cProfile.Profile()
try:
    for sample in range(4):
        started = time.perf_counter()
        reading = profile.runcall(world.game_health, 'b')
        print(sample, time.perf_counter() - started, reading.state)
finally:
    game_instance.warm_list(False)
```

Readings: 0.836583, 0.174237, 0.178298, 0.182310 seconds; all four returned `process_gone` for ArchSmall.
The profile attributes 1.334 of 1.371 cumulative seconds to `game_instance._warm_ps`, including 1.242 seconds in
`select.select`. This locates today's admission cost, not the total between-step gap or a live-game result.
`python3 src/RimMandrake/Utils/selftest_game_watcher.py` prints `12 checks passed`, including
`t_each_admission_checks_the_process_list` and `t_warm_process_list`. The scene-library suite covers the short
first poll and preserving the paused-game admission checks. These fixture checks do not decide live step latency.

Full-step profiling still needs a running free game and its bridge. Per the job's stop condition, no game was
started or claimed. The line stays open for a diagnostic rehearsal profile, for example after selecting a free game:

```sh
python3 -m cProfile -o /home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/directsun-rehearsal.prof src/RimMandrake/Utils/range_live.py rehearse DirectSun --game ArchSmall --scene ds_forest_crowns_and_herds
```

ArchSmall here is an example, not a claim that ArchSmall is free or running. Read the stop hook and current game
locks before that separate live job. The requested outcome is the measured per-step attribution, not a mod verdict.

## Evidence files

- Red-first cache checks: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/gate-red.log`.
- Green cache checks: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/gate-green.log`.
- Targeted acceptance runner: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/acceptance.log`.
- Existing proof regression: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/proof-regression.log`.
- Admission cProfile output: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/directsun-profile.log`.
- Admission cProfile data: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/directsun-health.prof`.
- Watcher regression: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/directsun-regression.log`.
- Scene library regression: `/home/mandrake/rm/runs/conductor_jobs/e80abb8569dc424aaacd9b74832a2df2/scene-regression.log`.
