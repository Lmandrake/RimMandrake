# Whole waste read: list_pipeline.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 93.
Read all 327 lines (17,455 bytes) at origin/main `1287a9fcb847cfb1c95b48c563d70c404dfb8750` on
2026-12-16, Work Desktop (macOS), detached waste worker w5. Source SHA256 before the read:
`0ebb47f8286a4cd1a51b488bbc1d888f79e56c700d222bc8d3dc64bace9e9b7d` (newest commit
`ed22a1becbd8c9f2c5a1c907bc229ef58cd9e386`). After the fix, 325 lines, SHA256
`632873dd68a908e3aefdf3e7f1eea2db5dabd4c0045a7338d423bc38b81882d3`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, 2026-12-06
(sha256 `0ebb47f8…`, the bytes read here). No `reads/` report and no clean record dated after 2026-12-11 covered
the file, so the read was still owed.

## Recurring callers

The module is pure: it does no file, store, subprocess or network reads (the only lazy imports are `list_shape`
and `zoneinfo`). Its cost is what its callers pay per item:
- `rm-list-dispatch.timer` (`OnUnitActiveSec=10min`) → `list_dispatch.tick` → `row_stage` → `stage_of` and
  `lane_verdict`, once per tick row.
- `rm-maturation-page.timer` (`OnUnitInactiveSec=15min`) → `maturation_now` → `maturation_nonmod.section` →
  `last_act` (one pass over the ledger events already in memory), `facts` and `stage_of` per open non-mod item,
  and `six`.
- `list_home.py`, `work_router.py`, `no_home.py` (`last_act`), `maturation_trend.py` (`epoch`).

## Findings

- **Dead argument, dead, fixed.** `facts(..., age_from=None)` and its two-line branch, which overwrote `age_h`.
  The search `grep -rn age_from src design` found no call site, test, acceptance script or page that names it
  (the only hits were the definition and the branch). Both are deleted. The behaviour of every call site
  stays the same, because none passes the argument. Per the method, a dead-code removal marks the file clean
  rather than flagging it.
- **Stage computed twice per item, polish.** `maturation_nonmod.section` calls `stage_fn` over every fact, then
  `six(facts, now, stage=stage_fn)` calls it again. Counted with a wrapper on 400 synthetic items: 800 calls.
  Measured cost: one `stage_of` pass over 400 items takes 0.192 ms, and `six` over 400 takes 0.451 ms (`timeit`,
  200 repeats, this Mac). On a 15-minute page timer the doubled work is about 0.2 ms per build: not significant.
  The fix would be in `maturation_nonmod.py`, not in this file (`six` taking precomputed stages).
- **Two builders of the stage facts, listed, not a decider fault.** `list_dispatch.row_stage` builds its own
  fact dict from tick rows (`waits_on`, its own block text), and `facts()` builds one from the ledger. Both
  call the one decider, `stage_of`, which is the page's design (`design/specs/2026-11-23-list-stage-view/boundary.md`).
  The wording of the waiting text differs ("a block: …" against "a <kind> block: …"); the stage does not.
  The search found no record where the two gave different stages, so this is not a `duplicate-decider` finding.

No wasteful work, unbounded growth or stale requirement met the evidence bar: the module holds no store and
appends to nothing. `_NOT_RUN` and `_HOLDS` hold decision names of the live `list_dispatch`. All stage names in
`STAGES` and `MOVED_BY` are reached (`selftest_list_pipeline.t_each_stage_says_program_or_by_hand`).

## Tests before and after

All of the following were green before and after the fix:
- `python3 src/RimMandrake/rimflow/selftest_list_pipeline.py`: ALL PASS (14).
- `python3 src/RimMandrake/Utils/selftest_maturation_nonmod.py`: ALL PASS (30).
- `python3 src/RimMandrake/rimflow/acceptance/step3b_stage_view_accept.py`: PASS 17/17.

`acceptance/list_stage_view_mutants.py` reads 29 of 30 mutants caught on unchanged origin/main. That result is
pre-existing: its 30th mutant reads NOT APPLIED ("his question is not escaped in html: its anchor is absent"), a
drifted anchor in another file. This read did not touch that file.

## Not read

The real ledger size and the item count on a live tick were not measured on this Mac: no systemd and no live
reading.json. The per-item costs above are from synthetic items. A real page build's share spent here is COULD
NOT LOOK. The callers' own code (`maturation_nonmod.section`, `list_dispatch.row_stage`) was read only where it
calls this module.
