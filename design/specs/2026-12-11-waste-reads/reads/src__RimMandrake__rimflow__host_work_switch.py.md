# Whole waste read: host_work_switch.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 116.
Read all 273 lines (13,169 bytes) on 2026-12-16 at origin/main `dc18bd549ac1ff2435b928ab6539159d6880821f`;
the source was byte-identical at origin/main `8dba90f29ed02006bab6c690122e6c7fa6dda6e7` before landing.
Source SHA256 as read: `2e9b8597fa6f06c89a62d47b3692ecb9033da8a5d184bf26ed261dea8246fcdd`;
after the docstring repair below: `9a2e53253f03dde1ef603bd6a2aba00d96e58cc5c031b4c4208ca6f53433acfe`.
Detached waste worker w4 on the Work Desktop (macOS), owner card 2026-12-16.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/BENCH.jsonl` (2026-11-28, the
queue's `old_read`); the later flag at `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`
(2026-12-01, the `load()` type check, since repaired in the source) remains debt. No reads/ report or clean record
after 2026-12-11 covered this file. This read neither clears the flag nor declares the component CLEAN.
The source's newest commit is `6a9f83ff50` (2026-12-13, Steve3 added).

## Recurring callers

- The queue's timer chain: `rm-clone-return.timer` → `detached_helper.py` → `game_lock.py`. `game_lock.py:449-464`
  calls only `host_key`, a pure string function with no I/O.
- `rm-list-dispatch.timer` (every 10 min) → `list_dispatch.switch_refuses` → `switched(host)` per ticket per host
  (`host_first`, `host_refusals`); also reached from `whole_jobs.py`, `codex_host.py`, `stage_host.py`, `work_router.py`.
- testq `pipeline_admit.switch_text_for` / `switch_refusal` (submit, idle filler, steward), `work_bundle.switch_refusal`,
  `maturation.py:9025`, `maturation_nonmod.py:510`, `maturation_restricted.py:392`, `maturation_now.py:2989`,
  `machine_closed.py` (reuses `_authority`, `host_key`, `CONDUCTOR_ACT`).

## Measured findings

- **Store open per `switched()` call, listed (not significant at measured volume).** Each `switched()` for a known host
  calls `load()`, which opens the control store once: 200 calls took 0.520 s, 2.60 ms per call, 200 store opens;
  `Archmagi` and an unknown host: 10 opens for 10 known-host calls, none for the unknown host (measured on a store
  restored from `infrastructure/state/control/acts.jsonl`). A dry `list_dispatch.py tick` over 224 items on this
  Mac took 219.0 s and made **0** `switched()` calls and 0 `load()` calls: no item reached the host gate here.
  On Archmagi, where `cfg["hosts"]` gates routed items, the count per tick is COULD NOT LOOK (no systemd, no dispatch
  clone, no live dispatcher state on this Mac). At the worst case of one call per item (224) the cost is about 0.6 s of
  a 219 s tick, under 0.3%. Not fixed: a per-tick cache would change when a set or lift binds ("binds at once").
- **Stale docstring, rot, fixed (polish).** The module docstring said the switch "is a tracked file
  (host_work_switch.json), so a set or a lift is a commit", and showed `--publish` on every verb. Since `7eb0839ba5`
  (2026-12-02) `load`, `set_switch` and `lift` use the control store unless `RM_HOST_SWITCH_FILE` or an explicit path is
  given, and `main` prints "written to control store (binds at once)" and returns before `--publish` is read. The
  tracked JSON holds one lifted row and no `switches` key. The docstring now states the store home and that
  `--publish` acts only with a switch file. The readers list gained `list_dispatch.switch_refuses`, the most frequent
  timer reader, which it did not name. No code line changed.

## Other categories

- **Duplicate code, polish, listed.** `set_switch` and `lift` each hold two branches (file and store) that repeat the
  filter and the lifted-row construction: 2 duplicated blocks of 3 lines. The two homes differ in write and authority
  plumbing; folding them is not waste on any hot path.
- **Dead code, listed.** With the store as the default, the `--publish` / `_publish` path runs only when
  `RM_HOST_SWITCH_FILE` is set; `grep` finds that variable set only by selftests; testq's `switch_applies`
  (`testq.py:2118`) only reads it. `_publish` names `PATH` (the tracked JSON), not the file in `RM_HOST_SWITCH_FILE`, so with a
  different test file it would land the wrong path. Reachable, not removed; recorded for the owner of the switch.
- `known` and `host_key` both hold the host alias list (two deciders of one fact, 2 lists of 6 aliases); listed polish.
- **Growth.** The store's `switches` list is bounded at 16 by its declaration. The file branch's `lifted` list grows one
  row per lift; one row in 24 days. Not waste.

## Tests

`python3 src/RimMandrake/rimflow/selftest_host_work_switch.py`: ALL PASS before and after the docstring repair. No new
test: no behaviour changed. `--help` still prints the first docstring line.

## NOT READ

The per-tick `switched()` count on Archmagi and SteveDesktop (COULD NOT LOOK on macOS: no systemd, no live
dispatch state). The callers' own code beyond their call sites. The snapshot read path on SteveDesktop
(`control_snapshot`) was not exercised.
