# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261212-053449

State: done. 1 member, 1 closed (78061ec7f9, ledger ffd70829ec). Segment 1 (2026-12-11,
SteveDesktop clone `OPS_INGAME_VISIT_DRIVE_DPOF.det`).

## Classes

- `OPS_INGAME_VISIT_DRIVE_DPOF`: REAL (tool-fault). The ring at 2026-12-12T05:29Z (ExplosiveKnockback visit 1, 12
  bridge checks, 32 min) was a `repairing` landing wait: repair run
  rm-detached-bench-rimmandrake-repair-explosiveknockback-fo-1797046878 ended done, and the tick held the mod until the
  code it runs holds fix 1ab9430c639e (`landing_wait`). The verified pointer stood at 55c637c1e37b (04:09Z), behind
  reds on main. The ended unit in waits_on read inactive, so the alarm said "no driver".

## Group 1

- Test: `selftest_ingame_visit_owed.py` t_pointer_landing_wait_is_driven, 1 FAIL on base (expected queued, got
  waiting/60).
- Landed 09b7b9cb88: `maturation_dispatch.landing_wait` writes `row.landing {held, unit, tip}` into the reading;
  `ops_watch.ingame_visit_owed` reads held False as `queued`. held None and a repairing row with no landing record
  still wait; the no-progress clock (INGAME_VISIT_STUCK, 4 h) still counts the visit. Boundary page
  `design/specs/2026-11-24-ingame-visit-owed/boundary.md` §pointer-landing-wait-is-driven.
- Touched tests green: selftest_repair_at_refusal, selftest_maturation_idle_clock, selftest_builder_stalled_steward_key.
- Fresh read (Codex): TEST GAP on the selftest (a deploy unit named only in waits_on), repaired by the reader at
  78061ec7f9; selftest PASS (88 ok) after. Read ended.
- Guard red recorded at 8c2c45a2c2: the current test on the fix's parent code (09b7b9cb88^).
- Live: the fixed collector on Archmagi's real reading (9:58 PM PST) dropped GimmeSomeSlack's landing wait (held
  False) from the no-driver set. Outcome check rc=0 on Archmagi: 10:19:58 PM PST MEASURED 0 queued. The verified
  pointer d34ead4c41 (06:17Z) holds 09b7b9cb88 and 78061ec7f9.
