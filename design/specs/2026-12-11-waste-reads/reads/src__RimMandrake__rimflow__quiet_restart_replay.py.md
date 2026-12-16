# Whole waste read: quiet_restart_replay.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 104.
Read all 316 lines (15,733 bytes) at origin/main `fdbe71e92b35a77843918e29b6ea4727c1b04568` on 2026-12-16
(re-checked unchanged at `7c6c8824aaa6f733bca69d610f611f1157910658`, 08:28 PST), by detached waste worker w5
on the Work Desktop (macOS). Source SHA256: `b948697f05c03ff21c2557b61ec5595804be203d85aa6d1b1323601a892bc9ff`.

## Before the read

No reads/ report and no clean record dated after 2026-12-11 covers this file. The older record is the flag
`infrastructure/state/code_review/flags/BENCH.jsonl:443` (2026-12-05); it stays as debt, and this historical
waste read neither clears it nor declares the component CLEAN. The newest source commit is `57b94184cf`.

## Recurring caller: none (the queue's timer chain is a false edge)

The queue gives the chain `rm-clone-return.timer → detached_helper.py → account_plan.py → control_settings.py →
quiet_restart_replay.py`. The last edge is false: `control_settings.py:642` names `quiet_restart_replay.py` only
inside a measurement string of the `backstop_quiet_idle_s` declaration; an AST walk of `control_settings.py`
found no import of it. `grep -rln "import quiet_restart_replay\|from quiet_restart_replay" src infrastructure`
found one importer, `selftest_quiet_restart_replay.py`. No `.timer`, `.service`, hook or script runs it. The tool
is a measurement a person runs by hand (`run`, `gaps`) to choose the quiet wait. By §Waste and rot "Where it
counts", every waste finding below is therefore polish. The same false edge puts `answer_first.py` (position 147)
into the chain through this file.

## Findings (all polish, none fixed)

- **Quadratic re-read of the growing copy, wasteful, polish.** `replay` calls `SR.tx_summary` (a tail of up to
  4 MiB) and `SR.last_human` (a scan of the whole file from byte 0) on the growing copy at each gated tick.
  Measured here by wrapping both readers and summing the copy's size at each call, on the three largest
  transcripts in `~/.claude/projects/-Users-mandrake` (600 s wait, live control-store keys,
  `backstop_quiet_tokens` 250,000):
  `818cc050` 8.9 MB, 1,377 records: 579 calls of each reader, 4.35 GB nominal bytes per reader, 17.5 s wall;
  `70895d2d` 8.0 MB: 54 calls, 116 MB, 4.4 s; `4c1efb11` 5.0 MB: 64 calls, 157 MB, 5.7 s.
  (The tail read caps `tx_summary` at 4 MiB per call, so its real bytes are below the nominal sum; `last_human`
  reads the whole copy.) A carried last-human offset would make it linear, but `last_human` is the real reader
  whose behaviour the replay must exercise, so a change would alter what the measurement reads. Listed, not made.
- **Subagent files re-read per tick, wasteful, polish.** `_helpers` globs and reads every `subagents/*.jsonl`
  of the window whole at each gated tick (579 calls on `818cc050`), though each file's first and last time
  cannot change during the replay. The measured windows had no subagent folder, so the bytes are 0 there; on a
  window with helpers the cost is (ticks × helper bytes). COULD NOT LOOK on a real window with helpers.
- **Temp folder left on the COULD NOT LOOK exit, polish.** `TMP` is made at import (line 37); `main` removes it
  only inside the `try` that starts after the folder check, so `main(["run","--dir","/nonexistent"])` returned 3
  and left `TMP` on disk (measured). One empty folder per hand run that finds no transcripts.
- **Unread result fields, dead, polish.** `replay` returns `ctx` and `reason`; neither `summary`, the `--rows`
  printer nor the selftest reads them (grep of both files). `asked_at` is used inside `replay` only. Harmless and small.

No duplicate-decider or stale-requirement finding: the file deliberately calls the real `seat_restart` readers
and `decide`, and its stand-ins (`_background`, `_helpers`) are named as stand-ins in its docstring, not second
deciders of live state.

## Tests

`python3 src/RimMandrake/rimflow/selftest_quiet_restart_replay.py`: PASS, 0 failures, 8 checks, 1.4 s wall
(before; no code changed, so no after run).

## NOT READ

The `gaps` and `run` sweeps over the real Conductor transcript folder: `answer_first.default_dir()` on this Mac
resolves to `~/.claude/projects/-home-mandrake-rm-bench`, which does not exist here (COULD NOT LOOK on the Linux
Conductor's 210-window set). Memory peak was not measured (`records` holds each transcript's lines in memory, two
copies with the growing copy on disk). `seat_restart.py` itself was not read beyond the two readers' heads.
