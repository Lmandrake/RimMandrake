# WB-pipeline-reserve-6a1c1ae3bdcf6ae7-20261223-213521

- `RIMMANDRAKE_RESERVE_STALE_DESIGN_6A1C1AE3BDCF6AE7`: REAL. `design/specs/2026-12-07-one-decider/reserve_work_boundary.md`
  says that the stall signal names the actual blocker. While the user's stop "Codex is for art generation only"
  (control act ct_001265) stands, `reserve_work.step` rang Operations for each Codex window and named
  `gemini_first` as the blocker. Seen on the live snapshot with a simulated Codex window. Fixed test first in
  `selftest_reserve_work.t_a_codex_stop_of_the_user_is_no_stall_of_reserve_work`.
- Reading for a later run: `reserve_work.offer` gives every entry the kind `review`, so a Codex stop that lets art
  through still holds the entry `borderline-art`. That entry has no source today.
