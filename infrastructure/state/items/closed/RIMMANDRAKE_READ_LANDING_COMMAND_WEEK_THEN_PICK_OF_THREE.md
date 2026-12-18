# RIMMANDRAKE_READ_LANDING_COMMAND_WEEK_THEN_PICK_OF_THREE

Read the 7-day measurement of the landing command (agent-work-to-code rank 1,
`RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS`), then pick which of ranks 2, 4 and 9 goes next. Filed by
`RIMMANDRAKE_READ_SMALL_ITEM_MEASUREMENTS_THEN_PICK_OF_FIVE`, whose DECISION started rank 1 on 2026-12-04. The owner,
2026-11-23: *"let's accept the small ones into the build pipeline, while postponing the medium and large items until we
learn from the small ones."* The decision and the corrected guesses: `design/specs/2026-11-23-agent-work-to-code/small_items_measured.md`.

## spec

1. If rank 1 is not live for 7 full days, put a dated wait to its live date + 7 days. Do nothing else.
2. Run `census/window.py` over the 7 days after rank 1 went live, **on Archmagi and on SteveDesktop**, and sum the two
   (`small_items_measured.md` §How it was read). One machine alone reads a part.
3. Write `design/specs/2026-11-23-agent-work-to-code/rank1_measured.md`: `pure_landing` and `publish_refused` per 100 runs
   against the baseline (5.72M per 100 runs) and against window A of the small items (4.26M per 100 runs); its
   must-not-get-worse readings (closes that the outcome check refused afterwards; work closed unfinished), or "could not
   look" with the cause; the guess (about 24M a week, corrected) against the result.
4. Correct the guesses of ranks 2, 4 and 9 by what rank 1 showed. Write one line that starts `DECISION:`. `rimflow unwait`
   the item that goes next; move the dated wait of the others.

## verify

`path-has:design/specs/2026-11-23-agent-work-to-code/rank1_measured.md::DECISION:`. The file does not exist on
2026-12-04, so the check fails (seen). Acceptance test of the reading itself: none, it is a judgement over measured counts.

## criteria

- `rank1_measured.md` holds the reading of both machines, summed, and one line `DECISION:`.
- The waits of ranks 2, 4 and 9 agree with the decision.
