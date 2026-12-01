# Central control store review verdicts

The numbers match [Gemini's review](00_review.md). Reproductions ran on SteveDesktop with temporary stores and fixtures.

| Finding | Verdict | Evidence |
| --- | --- | --- |
| 1. Settings changed before `ExecCondition` | With the held migration | A scratch run admitted with a true setting still returned `START` after a write changed it to false. No production launch spec passes `settings` today. The start check and reservation regression are on `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE` (`2038745b0b`). |
| 2. Census misidentifies readers | With the held migration | The fixture reported an unrelated `enabled` dictionary and `code_review_pause.id_patterns`, and missed `from rimflow import list_dispatch`. The exact-key census and migration tests are on `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE` (`2038745b0b`). |
| 3. Stop withdrawal tells a voided run to carry on | Fixed | `t_stop_reaches_the_agent` failed on both withdrawal messages and passed once they named the remaining void and the need for a fresh run for a counted result. The standing stop ruling voids trials when the stop is issued, and the test checks that the withdrawal preserves that record. |
| 4. A sweep can lift a replacement switch | Fixed | `t_his_holds_are_never_touched` lost an owner-authored replacement written during the condition check. It now keeps the replacement and records no lift act (`9ab4f6f9fc`). |
| 5. Rules spanning migration steps | No current rule spans steps | The production registry has no rules. A synthetic cross-step rule reproduced the two missing-row refusals, and the atomic import constraint is noted on `RIMMANDRAKE_MOVE_SLOT_ALLOCATOR_RULES_INTO_STORE_REPLAY_EQUAL` (`2038745b0b`). |
| 6. Settings undo skips a later act | Fixed | `t_undo_is_a_new_act` used to undo an older multi-setting act after one value cycled back. It now names the later act and leaves both rows and the revision intact. |
| 7. The hold mirror wins over the store | Fixed | `t_mirror_failure_is_an_alarm` reproduced a stale mirror hiding a new design allowance after a failed write. Readers now see the store's allowance while the mirror still raises its alarm. |
| 8. Digest advertises unsupported undo commands | Fixed | `t_every_act_reaches_the_digest_with_its_undo` reproduced an undo command for `on`. The digest now advertises the command only for supported act kinds, subject to the command's current-state checks. |
| 9. `pipe set` routing | Fixed in part, other claims disconfirmed | Signed `-1` already reaches range validation. The legacy count form has never accepted `--by-card`; it now reaches its own parser and help lists both forms. |
| 10. Reaping treats a PID as a process identity | Fixed | A real zombie blocked reservation reaping, readmission, and reconciliation. `t_dead_holders_do_not_keep_a_reservation_or_an_admission` now passes for a live holder, a zombie, and simulated PID reuse across start times and boots. Rows written before the fix can still check PID liveness only. |
| Acceptance mutations | Fixed | Five text fragments matched zero or multiple times, and the `python -c` worker defeated the child selftest's clean-environment ancestry check. The refreshed fragments and named test worker passed all 40 cases on clean copies and rejected all 40 planted faults. |

The migration items keep their December 2, 2026, 12:05 PM PST hold.

## Polish

- `control.py` now enforces the settings foreign key, allows reads on a read-only copy, and avoids reusing a millisecond-derived key on distinct owner lifts.
- `control_settings.py` now refuses the selected store as a restore destination, validates first-row imports and the restore checkpoint, and gives the repair for a missing `--why`.
- `delegated_digest.py` uses each act's stored Pacific timestamp.
- `control_settings.py` restore uses hard links for atomic publication without overwrite on ext4. risk: an untested fallback could overwrite a destination created during restore or expose a partial database.
- `control_acts_export.py` could report a malformed origin line and an error writing the reading after a successful push.
- `pipeline_control.py` could use owner-first reasons for overlapping holds and remove the unused legacy `queue_order()` helper.
