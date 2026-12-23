# WB-pipeline-conductor-cards-20261223-015712

- Member `RIMMANDRAKE_FIX_TIP_CHECK_RED_691F2E98`: the red itself was ALREADY FIXED by 668a34398b (the card `restart.md`,
  5057 to 4976 characters). The card rule that 668a34398b shortened is whole in `conductor_restart.md`.
- The cause of the repeated ring: the publish door of a6375c3c63 deferred `selftest_conductor_cards.py` with 127 other
  checks, because the 120 s door budget was spent (`publish_door.jsonl` on Guardian). The row of that test now names
  `door_first`, so the door runs the test even with no time left.
- The deciding test is `selftest_test_budgets.py t_door_never_defers_a_cheap_class_guard`: red before the row change,
  green after it.
