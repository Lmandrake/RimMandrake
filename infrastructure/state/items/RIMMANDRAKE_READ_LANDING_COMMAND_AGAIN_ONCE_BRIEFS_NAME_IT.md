# RIMMANDRAKE_READ_LANDING_COMMAND_AGAIN_ONCE_BRIEFS_NAME_IT

Read rank 1 of agent work to code (`src/RimMandrake/Utils/finish.py`, item
`RIMMANDRAKE_BUILD_ONE_LANDING_COMMAND_215_FORM_REFUSALS`) again, 7 days after every detached brief names it, and read
ranks 9, 4 and 2 for the first time. (The title's last clause, "then pick rank 4 or rank 2", is overtaken: all three
were built and closed on 2026-12-18, 8:31 to 8:47 AM UTC, by a Gemini work-bundle run.) Filed by `RIMMANDRAKE_READ_LANDING_COMMAND_WEEK_THEN_PICK_OF_THREE`, whose reading
(`design/specs/2026-11-23-agent-work-to-code/rank1_measured.md`) found that `finish.py` ran 16 times in its first 14
days: only 34 of 925 detached briefs named it. Commit `cb5fb375` put a `finish.py` line in the filled command block of
every detached brief on 2026-12-18 12:40 AM PST. The owner, 2026-11-23: *"let's accept the small ones into the build
pipeline, while postponing the medium and large items until we learn from the small ones."*

## spec

1. Run `census/window.py` over the 7 days from 2026-12-18 1:00 AM PST, **on Archmagi and on SteveDesktop**, and sum
   the two (`rank1_measured.md` §How it was read). Before any per-100-run rate, list the runs by project folder and leave
   out a burst of judge rooms that match no counting rule (as the walk-look rooms were), or read by share of the
   window's weighted tokens.
2. Read adoption first: `finish.py` calls against `./publish` and `cli.py close` calls in the transcripts, and closes
   whose reason `finish.py` wrote (`census/finish_use.py` on both machines, summed;
   `census/reopens.py`).
3. Write `design/specs/2026-11-23-agent-work-to-code/rank1_second_reading.md`: the landing pool (`pure_landing` +
   `publish_refused`) per 100 runs and by share, against window A of the small items (4.26M per 100 runs, 6.1%) and
   rank 1's first reading (2.60M / 2.99M, 4.7% / 4.5%); the reopens of closes made by `finish.py` against the rest
   (non-alarm baseline 0.74 per 100 closes; 2.20 and 2.74 in the first reading); "could not look" with its cause
   where no reading exists.
4. Read ranks 9, 4 and 2 over the same 7 days, each against its guess (`rank1_measured.md` §The waiting items): rank 9
   by the alarm items' closes and reopens a week (`census/reopens.py`; 427 / 365 and 442 / 394 before it) and the
   alarm runs that ended in an ack; rank 4 by the test pool (`one_test` + `red_green`, 2.04M / 2.12M per 100 runs
   before it) and the `redgreen.py` calls; rank 2 by the in-game driver turns and the kit calls. A command that no brief
   names reads as not adopted, never as no saving. `redgreen.py` is in every detached brief since the run that
   filed this item (promise `the-test-command-is-offered`); rank 2's kits are named in no brief: when they are unused
   for that reason, name them in the in-game driver's brief before the reading counts them.
5. Write one line that starts `DECISION:`: what of the agent-work-to-code set goes next, or that the set is finished.
   No item of the set waits on it today.

## verify

`path-has:design/specs/2026-11-23-agent-work-to-code/rank1_second_reading.md::DECISION:`. The file does not exist on
2026-12-18. Acceptance test of the reading itself: none, it is a judgement over measured counts.

## criteria

- `rank1_second_reading.md` holds the reading of both machines, summed, the adoption reading and one line `DECISION:`.
- The reading of ranks 9, 4 and 2 stands beside rank 1's, each with its adoption reading.
