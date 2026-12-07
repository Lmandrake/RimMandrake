# Archmagi Load Measurement and Largest Cause (2026-12-06)

Item: `RIMMANDRAKE_MEASURE_ARCHMAGI_LOAD_AND_REMOVE_LARGEST_CAUSE`.
Machine: Archmagi WSL2 (`14` logical CPUs, `27 GiB` RAM, `16 GiB` swap, Linux 6.6 cgroup v2).
Launch line in force: `ticket_lane.machine_load_per_core = 1.25` (`17.5` on 14 cores).

## 1. Method

Two complementary measurements were taken so short-lived processes (`git`, `python3`, selftests, timers) could not hide:

1. **30-minute live sample (`2026-12-06 20:04:47` to `20:34:47` PST, `1800.0 s`, `900` samples at `2 s`)**: pure-Python sampler reading `/proc/loadavg`, `/proc/stat`, `/proc/meminfo`, `/proc/vmstat`, `/proc/pressure/{cpu,io,memory}`, every leaf cgroup's `cpu.stat` (tracked by `(path, inode)` so exited child processes inside a unit are accounted in full), and `/proc/<pid>/{stat,cmdline,cgroup,wchan,io}` (deltas tracked by `(pid, starttime)`). Paired with exact systemd `journalctl --user` `CPU_USAGE_NSEC` (`MESSAGE_ID=ae8f7b866b0347b9af31fe1c80b127c0`) over the same 30-minute window and direct start/end snapshots of `rm-verifier.slice`'s `cpu.stat` (`nr_throttled`, `throttled_usec`) and `memory.events`.
2. **4h10m incident window (`2026-12-06 14:00:00` to `18:10:00` PST)** and **63.5h uptime cumulative cgroup totals**: systemd `journalctl --user` `CPU_USAGE_NSEC` across all completed user units during the four-hour incident, plus cumulative `/sys/fs/cgroup/.../cpu.stat` across `user@1000.service` slices.

All numbers below are `[measured]`.

## 2. Executive Summary

- **Largest cause (unanimous across 30 min, 4h10m incident, and 63.5h uptime):** the two verifiers sharing `rm-verifier.slice` — `rm-tip-check.service` (`tip_check.py`) and `rm-door-reads-refresh.service` (`door_reads_refresh.py`).
  - **30-min window:** `4,050.9` CPU-s (`2.25` cores continuous, **37.0%** of all `10,956` busy core-seconds on Archmagi), **55.7%** of all runnable (`R`) tasks (`3,280` of `5,890` R-samples), `63.6 GB` disk reads (`234.7 GB` `rchar`), `28.2 GB` disk writes.
  - **4h10m incident (`14:00–18:10` PST):** `#1 rm-tip-check.service` (`21,833.1 s`, `29` runs) + `#2 rm-door-reads-refresh.service` (`14,050.4 s`, `8` runs) = `35,883.5 s` (`2.40` cores continuous, **28.4%** of all `126,398 s` systemd user CPU, plus a large share of `#5 systemd-run-transient.scope` `11,616 s`).
  - **63.5h uptime cumulative:** `rm-verifier.slice` alone burned `572,812 s` (`159.1` core-hours) = **34.9%** of all `user@1000.service` CPU (`1,639,000 s`).
- **Why load average stood at `17–27` while `18–55%` of CPU was idle:**
  - Across the 30 min, sampled `R + D` averaged `8.56`: **`R` = `6.54` (76.5%)**, **`D` = `2.02` (23.5%)**. Global CPU (`/proc/stat`) was **54.89% idle** (`43.5%` busy, `2.47%` iowait).
  - `rm-tip-check.service` and `rm-door-reads-refresh.service` ran **simultaneously** in `rm-verifier.slice` (`CPUQuota=400%`, `MemoryMax=8G`, `MemorySwapMax=1G`), **both** setting `RM_PUBLISH_CHECK_SLOT_HELD=rm-verifier.slice` (bypassing `treecheck_slots.check_slot`) and **both** launching `ThreadPoolExecutor(max_workers=6)` = **12 concurrent selftests (`15–36` tasks)** inside a 4-core / 8 GiB cgroup.
  - That drove **85.5% CFS bandwidth throttling while overlapping** (`29.2%` across 26 min; **47.0% lifetime**: `960,743 / 2,044,212` periods, `258,402 s` throttled wait) and **`4,273,508` `memory.events max` hits** (combined peak `6.3G + 3.1G = 9.4G > 8G`, causing `275 MiB` slice swap and `2.4 GiB` swap churn even though global `MemAvailable` stayed `17.2–20.7 GiB`).
  - Throttled tasks inside `rm-verifier.slice` stay in Linux `TASK_RUNNING` (`R`) and are counted in `/proc/loadavg` — inflating load average by `~8–14` while 10 of 14 cores sit idle.
  - **Natural A/B inside the 30-min window:** during minutes 1–9 (`20:04–20:13`, both verifiers overlapping), `load1` stood at `14.05–24.44` (`load5` `15.71–18.65`, `R` `9.3–15.5`, `psi_cpu some10` `14.8–55.4%`). Once the overlap ended (minutes 10–30, `20:14–20:34`), `load1` fell immediately to `4.85–7.64` (`load5` down to `7.08`, `R` `1.9–3.8`, `psi_cpu some10` `0.0–1.0%`), spiking only when another verifier burst fired.
  - **Why both verifiers ran nonstop:**
    1. When a red held the verified pointer (`14fbdfbcde`), `tip_check.py` wiped `done=[]` on every new commit and re-ran all **310–338 checks (`~3,400` check-s)** from scratch every ~20 minutes (`256` runs and `19,009` check executions in 28 hours).
    2. `door_reads_refresh.py` re-ran **50–87 permanently `blind` tests** (`17–25` min, `~1,800` CPU-s) every 5 minutes whenever any commit (even ledger-only) moved `origin/main`.

## 3. Load Decomposition (30-Minute Window, 20:04:47–20:34:47 PST)

| metric | mean | p50 | p95 | min | max | note |
|---|---:|---:|---:|---:|---:|---|
| `load1` (`/proc/loadavg`) | `10.83` | `7.92` | `19.71` | `4.55` | `24.80` | over `17.5` launch line in minutes 1–9 |
| `load5` (`/proc/loadavg`) | `11.73` | `10.29` | `18.06` | `7.08` | `18.82` | |
| Runnable tasks (`R`, 900 ticks) | `6.54` | `5` | `16` | `0` | `39` | **76.5%** of `R + D`; **55.7%** from `rm-verifier.slice` |
| Uninterruptible tasks (`D`, 900 ticks) | `2.02` | `2` | `5` | `0` | `10` | **23.5%** of `R + D`; **61.0%** in `p9_client_rpc` (`/mnt/d/`) |
| CPU busy (`/proc/stat`) | `43.5%` | — | — | — | — | `nice 23.9%`, `sys 11.0%`, `user 4.4%`, `softirq 3.4%`, `iowait 2.5%`, **`idle 54.9%`** |
| `/proc/pressure/cpu` `some` | `12.23%` | `1.86%` | `41.24%` | `0.0%` | `59.26%` | exact window total `12.23%`; `full 0.0%` |
| `/proc/pressure/io` `some` / `full` | `3.68%` / `2.40%` | `1.89%` / `1.35%` | `10.72%` / `5.73%` | `0.0%` | `19.9%` / `9.6%` | exact window totals |
| `/proc/pressure/memory` `some` / `full` | `0.75%` / `0.60%` | `0.09%` | `2.39%` | `0.0%` | `8.79%` | exact window totals |
| `MemAvailable` (of `27 GiB`) | `19.38 GiB` | `19.56 GiB` | `20.32 GiB` | `17.21 GiB` | `20.68 GiB` | globally ample; swap churn came from cgroup `MemoryMax` |
| Swap used (of `16 GiB`) | `1.97 GiB` | `1.78 GiB` | `2.53 GiB` | `1.74 GiB` | `2.76 GiB` | `pswpin 615,552` (~2.4 GiB), `pswpout 628,278` (~2.4 GiB), `pgmajfault 563,383`, `pgpgin 283.3 GB` (`157 MB/s`) |

### Breakdown of `D`-State Tasks (23.5% of `R + D`, 1,814 D-samples)

| kernel `wchan` | D-samples | share of D | top contributors |
|---|---:|---:|---|
| `p9_client_rpc` (9p `/mnt/d/`) | `1,106` | `61.0%` | `lodestar-sync.service` `py:sync.py` (`496`), `maturation_dispatch.py` (`170`), `maturation_now.py` (`48`), `facing_scale_lint.py` (`42`), selftests (`~150`) |
| `0` (exiting / transient syscall) | `331` | `18.2%` | `py:sync.py` (`123`), `maturation_dispatch.py` (`41`), `facing_scale_lint.py` (`13`), `maturation_now.py` (`12`) |
| `folio_wait_bit_common` (page/swap I/O) | `98` | `5.4%` | `git log` (`22`), `git reset` (`12`), `detached_helper.py` (`7`) |
| `jbd2_log_wait_commit` + `__jbd2_log_wait_for_space` | `113` | `6.2%` | `selftest_mod_next_equivalence.py` (`27`), `python3 -c` (`8`), `selftest_maturation_restricted.py` (`7`) |
| `__wait_on_buffer` (ext4 block read) | `76` | `4.2%` | `scratch_reap.py` (`38`), `find` (`9`) |
| `kernel_clone` + other | `90` | `5.0%` | `outside_review_lander.py` (`7`), `v9fs_evict_inode` (`10`), `do_get_write_access` (`10`) |

## 4. Per-Unit Table (30-Minute Window + 4h10m Incident Reference)

Cgroup CPU (`cpu.stat` deltas) covers every child process including those exiting in `<2 s`. Disk reads/writes are from `/proc/<pid>/io` `read_bytes`/`write_bytes` deltas (note: 9p reads count in `read_bytes`). Runs in 30 min are from systemd journal completions (plus cgroup inode count for active/long-lived units).

| unit / scope | 30m cgroup CPU (s) | 30m journal CPU (s) | 30m runs | 30m disk read (GB) | 30m disk write (GB) | 30m `R` samples | 30m `D` samples | 4h10m incident CPU (s) | 4h10m runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`rm-tip-check.service`** (`rm-verifier.slice`) | **`2,169.5`** | **`2,292.6`** | `6` | `41.8` | `14.7` | **`1,822`** | `164` | **`21,833.1`** | `29` |
| **`rm-door-reads-refresh.service`** (`rm-verifier.slice`) | **`1,881.4`** | **`1,798.2`** | `1+1` | `21.8` | `13.5` | **`1,458`** | `158` | **`14,050.4`** | `8` |
| `rm-maturation-dispatch.service` | `996.5` | `1,001.4` | `25` | `14.6` | `1.0` | `500` | `227` | `5,393.6` | `153` |
| `rm-clone-return.service` | `671.1` | `1,347.3` | `1` | `221.9` | `2.4` | `431` | `70` | — | — |
| `systemd-run-transient.scope` (harness/git scopes) | `616.1` | `743.6` | `147` | `34.3` | `0.2` | `255` | `117` | `11,616.3` | `1,529` |
| `testq-tick.service` | `559.9` | `907.0` | `13` | `7.8` | `0.3` | `303` | `84` | `11,852.3` | `16` |
| `rm-maturation-page.service` | `459.1` | `479.1` | `19` | `1.3` | `0.4` | `257` | `64` | `4,303.5` | `138` |
| `rm-scratch-reap.service` | `258.2` | `430.0` | `1` | `28.2` | `0.04` | `152` | `63` | `2,971.7` | `5` |
| `lodestar-sync.service` | `168.7` | — | long | `2.9` | `0.0` | `191` | **`625`** | — | — |
| `claude-seat-BENCH-368717.scope` (Conductor) | `163.7` | — | long | `20.1` | `0.7` | `65` | `19` | `1,249.4` | `1` |
| `rm-codex-lane-*.service` (Gemini/Codex lane) | `160.1` | `130.8` | `6` | `63.2` | `20.2` | `65` | `20` | — | — |
| `rm-gemini-outside-reviewer-*.service` (2 runs) | `227.0` | `144.2+` | `2` | `26.6` | `8.6` | `96` | `10` | `720.1` | `1` |
| `tailscaled.service` | `103.5` | — | daemon | `0.0` | `0.0` | `0` | `0` | — | — |
| `rm-metronome-sense.service` | `101.3` | `117.2` | `27` | `19.0` | `0.0` | `41` | `30` | `1,416.1` | `219` |
| `rm-codebase-now.service` | `99.9` | `101.8` | `2` | `0.4` | `0.01` | `42` | `11` | `2,083.2` | `17` |
| `rm-metronome.service` | `59.9` | `71.8` | `27` | `1.3` | `0.01` | `40` | `14` | `808.8` | `219` |
| `rm-mirror.service` | `54.0` | `54.7` | `2` | `5.2` | `0.05` | `2` | `3` | — | — |
| `rm-list-dispatch.service` | `42.0` | `42.4` | `3` | `12.5` | `0.2` | `19` | `18` | — | — |
| `rm-streams-collect.service` | `32.3` | `34.3` | `2` | `1.1` | `0.0` | `21` | `15` | — | — |
| `rm-account-usage.service` | `19.2` | `20.7` | `2` | `13.4` | `0.0` | `8` | `0` | — | — |
| `rm-list-effect.service` | `7.4` | `7.6` | `2` | `12.3` | `0.02` | `4` | `0` | — | — |
| Detached helpers (`claude-seat-BENCH-rm-detached-*`) | `7.9` | `34.5` | `1` | `1.3` | `0.01` | `2` | `4` | `25,361.7` (all helpers combined) | `8+` |

### Top Programs Inside the 30-Minute Window (`/proc/<pid>` deltas)

| program | own CPU (s) | disk read (GB) | `rchar` (GB) | `R` samples | `D` samples | primary unit(s) |
|---|---:|---:|---:|---:|---:|---|
| `py:maturation_dispatch.py` | `818.2` | `14.5` | `31.8` | `468` | `224` | `rm-maturation-dispatch.service` |
| `py:maturation_now.py` | `443.0` | `1.3` | `4.1` | `252` | `62` | `rm-maturation-page.service` |
| `py:gapprobe.py` | `370.4` | — | `11.3` | `194` | — | `testq-tick.service` |
| `py:cli.py` | `188.7` | — | `5.9` | `276` | `7` | `rm-door-reads-refresh`, `rm-tip-check` |
| `py:probe.py` / `py:t_a.py` / `py:t_b.py` / `py:t.py` | `401.6` | — | — | `432` | — | fixture tests inside `rm-tip-check` & `rm-door-reads-refresh` |
| `python3 -c` | `163.8` | `1.0` | `3.3` | `212` | `18` | `rm-tip-check`, `rm-door-reads-refresh`, `rm-clone-return` |
| `py:sync.py` | `161.5` | `2.9` | `4.5` | `191` | **`622`** | `lodestar-sync.service` |
| `selftest_settings_legacy_readers.py` | `146.4` | — | — | `75` | — | `rm-tip-check`, `rm-door-reads-refresh` |
| `selftest_scene_library.py` | `131.2` | — | `6.1` | `171` | `8` | `rm-door-reads-refresh` (`57` PIDs) |
| `git log` / `git reset` / `git read-tree` / `git checkout` / `git grep` / `git index-pack` | `392.5` | `123.5+` | `47.6+` | `316` | `41+` | `rm-tip-check`, `rm-door-reads-refresh`, `rm-clone-return`, `rm-scratch-reap` |
| `py:publish.py` | `36.0` | `110.1` | `74.8` | `36` | — | `rm-clone-return`, `rm-tip-check`, `rm-door-reads-refresh` |

### `rm-verifier.slice` Throttling & Memory Reclaim (Direct Cgroup Snapshots)

| counter (`rm.slice/rm-verifier.slice`) | at `20:08:43` PST | at `20:34:55` PST | 26m12s delta | 45s overlap delta (`20:07:58–20:08:43`) |
|---|---:|---:|---:|---:|
| `usage_usec` (CPU-s) | `569,674.4 s` | `572,811.6 s` | `+3,137.2 s` (`2.00` cores) | `+157.4 s` (`3.50` cores) |
| `nr_throttled / nr_periods` | `956,723 / 2,030,437` (`47.1%`) | `960,743 / 2,044,212` (`47.0%`) | `+4,020 / +13,775` (`29.2%`) | `+354 / +414` (**`85.5%`**) |
| `throttled_usec` | `257,362.8 s` | `258,401.5 s` | `+1,038.7 s` | `+102.7 s` (`2.28x` wall time) |
| `memory.events max` | `4,251,204` | `4,273,508` | `+22,304` | — |

## 5. Largest Known-Fix Cause Removed

Fixed in `src/RimMandrake/Utils/publish.py`, `src/RimMandrake/Utils/tip_check.py`, and `src/RimMandrake/Utils/door_reads_refresh.py` (with red-then-green tests in `src/RimMandrake/Utils/selftest_test_budgets.py` and `src/RimMandrake/Utils/selftest_publish_delta.py`):

1. **Shared verifier lock (`<root>/verifier.lock`)**: `tip_check.py` and `door_reads_refresh.py` take one non-blocking lock so they never overlap inside `rm-verifier.slice` (eliminating the 12-worker collision and the `6.3G + 3.1G > 8G` `MemoryMax` thrash). If held, the second verifier exits 0 cleanly with `stopped: "another verifier holds the lock"`.
2. **Bounded verifier worker pool (`VERIFIER_MAX_WORKERS = 3`)**: `publish._run_tree_checks` accepts `max_workers` (default `6`, unchanged for publishes), and both `tip_check.py` (capped by `min(workers_now, 3)`) and bounded `door_reads_refresh.py` (`max_workers=3`) run at most 3 concurrent checks inside the 4-core `rm-verifier.slice` instead of 6+6=12, eliminating the 85% CFS throttling that inflated `/proc/loadavg`.
3. **Carry forward green checks in `tip_check.py` when a red holds the pointer**: `tip_check.py` records `green_at` on `state["tip"]` and, when advancing to a newer tip under the same pointer (`base`), carries forward checks that passed on `prev_tip` and are untouched by `prev_tip..tip` (never carrying `alarmed`, `new_reds`, or `reds_on_main`), eliminating the full ~328-check (~3,400 check-s) re-runs every 20 minutes while a red holds the pointer.
4. **Skip unchanged-pipeline `blind` re-runs in `door_reads_refresh.py`**: when `last_pass["sha"]..sha` touches no `pipeline_scope` path (e.g., ledger-only or journal-only commits), `door_reads_refresh.py` does not re-run permanently `blind` tests (`50–87` tests, `17–25` min) that already ran in `last_pass`; `stale`, `none`, and `reds` still run, and any `pipeline_scope` change still runs `blind` tests as before.

## 6. Other Causes (One Line Each)

- **`rm-clone-return.service` (`detached_helper.py:1284,1302`)**: runs `./publish` without `--ledger` on `infrastructure/state/ledger/events/BENCH.jsonl` from old detached clones (`1,347` CPU-s, `222 GB` reads, `15.6 GB` RAM peak in one run) because 55 pipeline selftests read live `BENCH.jsonl`.
- **55 pipeline selftests reading live `infrastructure/state/ledger/events/BENCH.jsonl`**: causes ledger-only ranges (e.g., `a69d7afec0..06b68bcf94`, 6 data/ledger files, 0 code files) to select `55–115` pipeline selftests in `tip_check` and non-`--ledger` publishes.
- **`rm-maturation-dispatch.service` & `rm-maturation-page.service`**: `1,456` CPU-s in 30 min (`9,697` CPU-s in 4h10m) and `291` `p9_client_rpc` D-samples from running every 1–2 min over `/mnt/d/` state.
- **`testq-tick.service` (`gapprobe.py`)**: `560–907` CPU-s in 30 min (`11,852` CPU-s in 4h10m), with `gapprobe.py` alone taking `370` CPU-s and occasional `7.5 min` CPU / `3.4 GB` RAM spikes on fill/ingest ticks.
- **`lodestar-sync.service` (`py:sync.py`)**: single largest `D`-state contributor (`625` of `1,814` D-samples = `34.5%`, `496` in `p9_client_rpc`), sitting in uninterruptible `/mnt/d/` 9p RPC waits.
- **`rm-scratch-reap.service`**: `258–430` CPU-s and `28.2 GB` reads per hourly run (`2,972` CPU-s in 4h10m), hitting `MemoryHigh=2G` `9,214` times and `__wait_on_buffer` during its `find` + `git` clone walk.
- **`systemd-run-transient.scope`**: `616–744` CPU-s across `147–217` scopes in 30 min (`11,616` CPU-s across `1,529` scopes in 4h10m) from per-child `systemd-run --scope` calls inside selftests (`publish_check_*`) and `outside_review_lander.py`.
- **`rm-codebase-now.service`**: `100` CPU-s in 30 min (`2,083` CPU-s in 4h10m across `17` runs) rebuilding `CODEBASE_NOW` every 15 minutes.
- **`rm-list-dispatch.service` & `rm-list-effect.service`**: `12.5 GB` + `12.3 GB` reads (`48.3 GB` + `31.3 GB` `rchar`) in 30 min despite only `49` CPU-s total, adding page-cache churn.

## 7. Does the Load Line Measure the Right Thing? (Proposal — Line Not Changed)

**No.** On Archmagi (WSL2 with cgroup `CPUQuota` slices and 9p `/mnt/d/`), `/proc/loadavg` (`ticket_lane.machine_load_per_core = 1.25` -> `17.5` on 14 cores) is a distorted launch gate for three measured reasons:

1. **CFS-throttled cgroups inflate `loadavg` while cores are idle:** `rm-verifier.slice` (`CPUQuota=400%`) accounted for `55.7%` of all `R` tasks while throttled `85.5%` of the time; those throttled tasks stay counted in `/proc/loadavg`, holding Conductor hand launches at `load1 = 18–25` while global CPU was `18–55%` idle.
2. **Uninterruptible 9p `/mnt/d/` waits count as CPU load:** `23.5%` of `R + D` (`mean 2.02`, up to `10` tasks) was `D`-state, `61.0%` of it `p9_client_rpc` (chiefly `lodestar-sync.service` and `maturation_dispatch.py`), which does not consume CPU cores.
3. **It misses the real failure mode (`ENOMEM`):** the 2026-11-29 failure that created the load line was `ENOMEM` on `D:` and memory exhaustion, yet `/proc/loadavg` does not read memory pressure; tonight it held launches while `MemAvailable` was `18.0–20.7 GiB` (`psi_mem some < 1.7%`).

### Proposed Replacement Measure (For Conductor / Owner Review)

Keep the existing `machine_load_per_core` line untouched until approved. Replace `os.getloadavg()` in `machine_line.py` with a three-signal machine-saturation gate (readable from `/proc` in `<1 ms`, consistent with `treecheck_slots.py`'s `/proc/stat` + `MemAvailable` model):

| gate | hold launches when ANY holds | `ops_watch` sustained alarm (`avg300` / 5 min) | danger guarded |
|---|---|---|---|
| **CPU saturation** | `/proc/stat` idle `< 20%` (busy `> 80%`) **AND** `/proc/pressure/cpu` `some avg60 >= 25.0` | idle `< 10%` **AND** `psi_cpu some avg300 >= 40.0` | real CPU starvation & timing-test false reds (requiring low idle prevents CFS-throttled cgroups from holding launches while cores sit idle) |
| **Memory pressure** | `MemAvailable < 4.0 GiB` **OR** `/proc/pressure/memory` `some avg60 >= 10.0` | `MemAvailable < 2.5 GiB` **OR** `psi_mem some avg300 >= 20.0` | `ENOMEM` on `D:` / OOM kills / swap thrashing (matches `treecheck_slots.MEM_RESERVE_GIB = 4.0`) |
| **I/O stall** | `/proc/pressure/io` `full avg60 >= 20.0` | `psi_io full avg300 >= 30.0` | whole-machine disk/9p stall (`full`, not `some`, so one `lodestar-sync` 9p wait never blocks launches) |

**Backtest against this 30-minute window:** the current `17.5` loadavg line held launches across minutes 1–9 (`load1` up to `24.80`, `load5` up to `18.82`) despite `MemAvailable 17.2–20.7 GiB`, `psi_io full 0.0–9.6%`, `psi_mem some 0.0–8.8%`, and `45–55%` idle CPU. The proposed gate produces **zero false holds** in that window while immediately holding any true CPU, memory, or whole-machine I/O saturation event.
