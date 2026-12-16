# Whole waste read: scene_verdicts.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 75.
Read all 450 lines (22,791 bytes) at origin/main `222b012721ca26fe571ecab46f9d8a8cb80d2ba5` on 2026-12-16,
07:30–07:57 PST, by a detached waste worker (w4) on the Work Desktop. Source SHA256 read:
`dd33dd5f781b70fd8899c1d5dd925686ea195e2f4ea3fc8d9666bab194cfdb3f`; after the repair:
`e11d3d6d1d4237a0a51f9412cabe916776b0bc7f06bc088fe10c58c6008b5eb2`.

## Before the read

The file exists. No `reads/` report covered it. The code_review shards hold no clean record for this source file;
clean records dated 2026-12-13 cover only `selftest_scene_verdicts.py`. The historical flag at
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-11-25, a receipt reused under another scene) remains;
this waste read neither clears it nor declares the component CLEAN.

## Recurring callers

- `maturation.read_ingame_exit` (Stage 6 exit, reached by `rm-maturation-dispatch` ticks and `report_cards.py`) and
  `maturation.ingame_to_run` (next-visit plan) call `exit_veto` with every check of the mod.
- `overmeasure._ledger_veto` calls `exit_veto`, or `read` plus `summary` per check.
- `scene_judge.ledger_append` calls `read` and `add_run` after each judged accept; `scene_mutants.py` reads the ledger.
- Queue timer chain: `rm-clone-return.timer` → `detached_helper.py` → `scene.py` → `scene_mutants.py` → this module.
  Enabled timers were not measured on this Mac (no systemd).

## Findings

- **One hunt notice repeated per check, wasteful, fixed.** `exit_veto` extended its notice list with every check's
  `summary()["hunts"]`. Checks whose commands run one dense scenario share its runs, so a serious UNRESOLVED run gave
  one copy of the same notice per check. Measured on the checked-in test tables: Ignition has four scenes holding
  4, 4, 4 and 3 checks (`dn_steady_works`, `dn_turn_north`, `dn_calm_air`, `dn_fire_rules`); a probe ledger with one
  serious UNRESOLVED run and four checks on its scene gave 4 notices for 1 distinct run. `read_ingame_exit` stores the
  list as the exit's `hunts`. `exit_veto` now keeps the first notice of each run id; the veto map is unchanged.
  `t_exit_gives_one_hunt_notice_per_run` failed with 4 notices, then passed with 1. Promise added to
  `design/specs/2026-11-23-scene-verdicts/boundary.md` as `exit-gives-one-hunt-notice-per-run`.
- **History rebuilt once per check, listed (not significant).** `exit_veto` calls `summary` per check, and each call
  rebuilds `history(lines)` and the receipt map over the whole ledger. Measured on the live ledgers: Ignition 50
  checks × 238 lines in 14.5 ms, ExplosiveKnockback 112 × 229 in 27.1 ms, FlowWorks 215 × 57 in 13.0 ms (one history
  build per check each). Under 30 ms per exit reading; sharing the history would change `summary`'s signature for
  four callers. Polish, not fixed.

No dead-code, duplicate-decider or retired-requirement finding met the method's evidence bar. `add_run` and `add_class`
read the whole ledger once per append to check run identity; that read is what the identity promise needs.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_scene_verdicts.py` PASS, 26 checks, 21 planted faults caught.
After: PASS, 27 checks, 21 planted faults caught. Also green after: `selftest_to_his_eye.py` (11),
`Utils/selftest_scene_accept_ledger.py` (7/7), `selftest_owner_row.py` (0 of 9 failed);
`boundary_check.py` covers 27 of 27 promises on the scene-verdicts page.

## NOT READ

The ledgers' growth: `scene_runs.jsonl` is append-only history (Ignition 136,541 bytes, ExplosiveKnockback 118,166,
FlowWorks 30,231, GimmeSomeSlack 810 at this sha); daily growth was not measured and no age limit is proposed.
The Windows `msvcrt` lock path was not exercised (macOS). No live game, bridge or real Stage 6 dispatch tick ran.
