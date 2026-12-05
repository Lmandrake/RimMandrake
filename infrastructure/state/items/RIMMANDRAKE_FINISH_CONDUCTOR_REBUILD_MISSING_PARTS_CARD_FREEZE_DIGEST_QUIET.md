# RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET

## spec
The owner's order of 2026-12-05: finish building the Conductor. The missing parts, read on 2026-12-05:
1. A question card can freeze the Conductor window. On 2026-12-05 a card opened at 2:27 AM PST held the window until
   10:00 AM PST while he was away. A hook must stop a card when his last typed message is older than a few minutes,
   and tell the window to act or to leave the question in its reply text.
2. The answer-first line is not in his daily digest.
3. The quiet wait of the soft restart (600 s) is a guess. Measure it on real windows and set it from the measurement.
4. The soft restart has never fired on a live window. Prove it live, or show by replay of real transcripts that it fires.
5. The Conductor does not use `conductor_record.py` during work: on 2026-12-05 the window wrote no record. Find why
   (the card, the prompt or the tool) and repair the cause, so that a decision is recorded without a hand step.
6. The first line of a reply is late: 9 of 13 typed messages on 2026-12-05 had the first line after 1 minute. Find
   what in the configuration delays it and repair it.

## verify
Each part has a test that is red on today's code and green after. Part 1 has a planted case: a card with his last
message 10 minutes old is stopped, and a card 30 seconds after his message passes.

## criteria
The tests pass on main; the hook of part 1 is live in the Conductor window's settings and its `--live` promise holds.

## refs
file: src/RimMandrake/rimflow/seat_restart.py
file: src/RimMandrake/rimflow/answer_first.py
file: src/RimMandrake/rimflow/delegated_digest.py
