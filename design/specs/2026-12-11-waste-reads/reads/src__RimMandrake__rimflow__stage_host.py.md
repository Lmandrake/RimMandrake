# Whole waste read: stage_host.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 161.
Read all 126 lines (6,098 bytes) at origin/main `184f24003a30e9203c63f21371b1399584e54d47` on
2026-12-16, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`b11382a4bcfd8a89c9fa27d51564192a981686b5a6454d2a81eae095a70b3b2d`. The source's newest commit was
`ea8b167ace179143ff03f1cc0c206c73ba5a0f28`.

## Before the read

The file exists. No `reads/` report covered it. The newest clean records of this path are
`infrastructure/state/code_review/` entries dated 2026-11-29 and 2026-12-02, both before the rule date, so
the read was owed. The queue's older-review pointer is `OUTSIDE_REVIEWER.jsonl:1317` (2026-12-03).

## Recurring caller

`rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`) runs `maturation_dispatch.py tick --apply`.
In that tick, `maturation_dispatch.placed_kw` calls `stays` and `where` once per launch. The callers are
`execute`'s Stage 3 launch, `launch_holder`, and `maturation_autonomy`'s steward or offline fixer launch.
`booked_host` calls `booked` after each launch placed on a host. The queue's timer chain
(`rm-clone-return.timer` → `detached_helper.py` → `cli.py` → `maturation_dispatch.py`) is a second static path.
`main show` is a hand tool.

## Findings

- **The host is read again for each placement in one tick, wasteful, listed (fix not local).** When Archmagi
  is at its load line, each `where` call with no stand-in calls `reading()`. `reading()` builds a fresh
  `lambda: LD.host_facts(lane, {})`, so `place` reads the host's facts once per placement.
  Measured on this Mac with a counting runner in place of `subprocess.run`: one `host_facts` call starts
  **5 ssh subprocesses** for SteveDesktop (`systemctl list-units`, the clone room probe, `claude-account status`,
  the load probe, `./acct can-use`). A tick with N placements at the line therefore pays 5·N ssh calls, and
  each call can wait up to its timeout of 60 s or `time_budget.CALL_S`.
  The same re-read also counts a run twice. `booked` adds the placed run to `_placed`, and the fresh reading's
  `live` (from `run_host.live_units`) also counts that run once its unit is active. Measured with a scripted
  reading: max_live 3, 1 live, Archmagi at its line, 3 placements in one process where each started unit is
  live at the next read. Result: 3 host readings and **1 run placed**. The second refusal read
  "2 live and 1 placed this tick, its max_live is 3". A reading taken once per tick plus `_placed` would
  have placed 2 runs.
  This fix is not made here because it changes what the room check reads: a later placement would see the
  tick's first `live` count instead of a new one. Under the worker brief, that is not a small fix.
  Smallest change seen: `reading()` keeps one `LD.once(lambda: LD.host_facts(lane, {}))` per process, since
  one tick is one process (see the `_placed` comment). That way `live` and `_placed` stay disjoint.
  How many ticks place two or more runs at the line: COULD NOT LOOK. The tick records are on Archmagi, and
  SteveDesktop's ssh door (`stevedesktop-wsl`) does not resolve from this Mac (exit 255, measured).
- **The `stage_hosts` and `stage_hosts_not_for` checks are written three times, polish.**
  `stage_host.where`/`place`, `maturation_dispatch.placed_kw:9485-9486` and
  `maturation_autonomy.live_fixer_elsewhere:3872-3875` each test the same two settings with the same expressions.
  No input gives them different answers, so this is not a duplicate-decider Problem. The copies are outside
  this file.
- **The `pilot` argument of `stays`/`where` has no production caller, not dead.** `maturation_autonomy:3992`
  sends pilot runs past `placed_kw` (`on_game`), so no production call passes `pilot=True`. The page's ACCEPTS
  line names the argument (`stage_host.where(cfg, mod, game, session, pilot, live, fx)`) and
  `selftest_stage_host.py:151` tests it, so a document still reaches it. It is not dead by the method's rule.

No unbounded-growth finding: the module writes no file, and `_placed` lives only as long as the process.
No stale-requirement finding: the stage-host page (`design/specs/2026-11-29-stage-host/boundary.md`) is current.

## Tests

No code changed. `python3 src/RimMandrake/rimflow/selftest_stage_host.py`: 20 PASS, ALL PASS, 3.8 s wall time.
The measurement probes ran against a temporary control store restored from
`infrastructure/state/control/acts.jsonl`, which was deleted afterwards.

## NOT READ

The callee files (`list_dispatch.py`, `run_host.py`, `maturation_dispatch.py`) were read only at the lines
this module reaches. Live placement counts per tick and real ssh durations to SteveDesktop: COULD NOT LOOK from
the Work Desktop. No live tick or remote host was run.
