# Whole waste read: walk_order.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 184.
Read all 50 lines (2,155 bytes) of `src/RimMandrake/Utils/walk_order.py` at origin/main
`3115310576e6d644f803c56f1bffdfecd2e7f75b` on 2026-12-16 by detached waste worker w3 on the Work Desktop.
Source SHA256: `0bbe75dc3841eb07ef565e811b08ccd03d067b06c86c9c76a883b0df5d55bc71`.

## Before the read

The file exists; its newest commit is `8229d8e0116d9afdd029d9311671e87aa2d7f669` (2026-12-10). The older
review is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4082` (2026-12-10). A BENCH flag of
2026-12-10T20:23Z ("Fractional layout cell counts passed planning instead of being refused before staging")
predates the rule date; the current source refuses non-integer cell counts (`type(cells) is not int`), and this
read neither clears the flag nor declares the file CLEAN. No reads/ report or clean record after 2026-12-11 covered it.

## Callers

Static timer chain from the queue: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
→ `brief_commands.py` → `maturation.py` → `walk_stage.py` → `walk_order.py`. Within `walk_stage.py`:
`load_config` calls `plan` once per loaded config that has a `layout` (line 277); `stage_job` (line 486) and the
joint-walk builder (line 722) call `signpost` once per mod. `tweak.py:742` reaches `plan` through
`walk_stage.load_config`. No loop calls either function more than once per config. Timer enablement and executed
branches were not measured (macOS: no systemd).

## Measurements and findings

Measured on the one checked-in layout config, `design/concepts/GimmeSomeSlack/version/walk_stage.json`
(9 stations, 8,885 bytes, 4 topic groups):

- `plan`: 0.052 ms per call (mean of 1,000). It `deepcopy`s the config once, so the caller's dict is not
  mutated; the copy is needed because `plan` rewrites each station's `rect` and `number`. Not waste.
- `walk_stage.load_config('GimmeSomeSlack')` whole: 0.14 ms per call (mean of 50).
- `signpost`: 0.001 ms per call. `stage_job` computes it even when `cfg["signposts"]` overrides it; one
  sub-microsecond call per staging. Polish only, not fixed.

Five categories: wasteful work — none significant (above); unbounded growth — none (pure function, no state,
no file writes); dead code — none (both public functions have live callers); two deciders of one fact — none
(the "no station decides a bar" check in `walk_stage.py:280` reads `plan`'s filtered result, it does not
re-decide it); gone requirement — none found (the `gap` default of 24 cites Slack's longest automatic mast link,
20 cells, which is a live mod's fact and not checked further).

Nothing fixed.

## Tests

`python3 src/RimMandrake/Utils/selftest_walk_order.py`: rc 0, `PASS six walk-order promises`, 1.06 s wall.
The two "dead switch" lines in its output are a fake probe's rows that the test asserts on, not failures.
No code changed, so no after-run and no fresh read.

## NOT READ

`walk_stage.py` beyond the three call sites; the GimmeSomeSlack walk save and any live staging; whether
`rm-clone-return.timer` actually reaches a staging branch at runtime.
