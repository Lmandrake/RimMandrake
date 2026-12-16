# Maturation clone sync: decision after the cost fix

Item: `RIMMANDRAKE_DECIDE_WHETHER_THE_MATURATION_TICK_S_SYNC_CLONE`.
Recorded: 2026-12-15 21:46 PST, from Archmagi's running dispatcher.

Decision: keep `sync_clone` inside the Maturation tick. No separate synchronization
service or further optimization job is justified by this reading. This item decides
whether to split the step; it does not implement a split.

## Evidence

The dispatch journal was read before performance analysis:

```sh
ssh -o BatchMode=yes -o ConnectTimeout=15 mandrake@archmagi-wsl 'journalctl --user -u rm-maturation-dispatch.service --since "2026-12-16 04:24:22 UTC" --no-pager -o json --grep="tick seconds:"'
```

Both the service and timer reported `LoadState=loaded`. The timer reported
`OnUnitActiveSec=60s` and `AccuracySec=5s`. The service runs
`/home/mandrake/rm/dispatch/src/RimMandrake/rimflow/maturation_dispatch.py tick --apply`.
The SteveDesktop journal is not evidence for this service: its unit is absent.

The capture has 81 tick rows and 81 journal phase lines after the cost-fix commit's
publication time. Publication was not deployment: 64 rows ran older verified code.
For each distinct `running_code`, the command below selected only descendants of
the landed cost fix; return code 0 means the fix is included:

```sh
git -C /home/mandrake/rm/dispatch merge-base --is-ancestor dad75cd6e6171ac9efdfa213754a0c4225af7917 <running_code>
```

`13ed572fcb` and `6ebe6e60d0` returned 1; `b0655f16ec` and `f3782820c7`
returned 0. The 17 qualifying completed ticks started between 21:28:54.933 and
21:44:57.598 PST. Each complete phase vector matches a `tick seconds:` journal
line. At capture, the overlay pointer was
`f3782820c782e38a5c0e7a7b8501946d231eb03d`, a descendant of the fix.
The deployed `verified_pointer.py` and `seat_sync.py` matched their bytes at
`dad75cd6e6171ac9efdfa213754a0c4225af7917` exactly.

| Measurement | Minimum | Median | p95, nearest rank | Maximum |
|---|---:|---:|---:|---:|
| `sync_clone` | 4.8 s | 6.3 s | 8.2 s | 8.2 s |
| Sum of measured tick phases | 26.3 s | 32.1 s | 39.4 s | 39.4 s |
| Interval between tick starts | 60.0 s | 60.1 s | 60.5 s | 60.5 s |

Sync consumed 19.26% of the summed measured phases. No measured phase total
exceeded the timer cadence. Phase totals exclude final record writes after the
phase mark; the observed start intervals independently show the maintained cadence.
One representative journal line, at 21:44:26 PST:

```text
tick seconds: start_and_repair_landing 0.1, sync_clone 6.5, widen 0.0, gather 11.3, machine_load_and_game_deploy_sync 0.0, judge_calibration_watch 1.6, decide_and_execute 9.5
```

## Why the step stays in the tick

Current `origin/main` was read at `d98ab2c138` before the decision. In
`src/RimMandrake/rimflow/maturation_dispatch.py`, `_tick` calls `sync_clone`
before gathering facts. `sync_clone` holds automatic Git packing, restores stale
committed bytes while preserving real edits, calls `seat_sync`, and lands stranded
DISPATCH ledger lines. These are ordered writes to the runner clone.

Inference from that sequence: an independent service would need coordination
with the tick and other runner users to avoid clone writes during reads. Making
the tick wait for that service would retain the serial wait. The observed cadence
does not justify either change now. The measured sync cost remains real; the
older 6–43-second range alone does not describe this deployed sample.

## Limits and reproduction

This is an operational decision from 17 completed ticks, not a new performance
limit. The sample launched no builders. It does not establish sync cost during
heavy landings or under other network and disk conditions, nor does it measure a
causal A/B improvement in full-tick duration. No game or bridge was needed.
A future reading showing sync responsible for missed timer cadence would provide
new evidence for reconsidering the split.

The read-only collector, frozen capture and verifier are outside the repository:

- `/home/mandrake/rm/runs/conductor_jobs/4134a2df538640959b9498453ac22392/collect_evidence.py`
- `/home/mandrake/rm/runs/conductor_jobs/4134a2df538640959b9498453ac22392/dispatch_evidence.json`
- `/home/mandrake/rm/runs/conductor_jobs/4134a2df538640959b9498453ac22392/verify_evidence.py`

The capture contains journal JSON, tick rows, unit text, ancestry results, overlay
provenance and deployed-file hashes. Recheck the frozen evidence with:

```sh
python3 /home/mandrake/rm/runs/conductor_jobs/4134a2df538640959b9498453ac22392/verify_evidence.py
```

Result: `PASS: 17 post-deployment ticks match the live dispatch journal; 64 older-code ticks excluded`.
No production code, tests, timer or settings changed. No red-first behavior test
is owed for this evidence-only decision.
