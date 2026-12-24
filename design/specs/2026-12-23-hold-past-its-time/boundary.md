# BOUNDARY: a game hold says how long it is past the time that it asked for, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/driver_lock.py` (`asked_min`, `time_text`, `more_time`),
`src/RimMandrake/rimflow/game_lock.py` (`over_notice`, `client_notice`, the time words of `line` and `claim`, the verb
`more-time`), `src/RimMandrake/rimflow/game_wait.py` (`waiting`), `src/RimMandrake/Utils/rimbridge_client.py`
(`_hold_time_notice`).
Line: `RIMMANDRAKE_MAKE_NOMADH1_A_CLAIMABLE_HEADLESS_TEST_GAME_LOCK`, its second part, ordered by the Conductor on
2026-12-23. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_hold_time.py`.

The danger: runs wait for a game that another run holds longer than it said. In 24 hours on the test games, 147 holds
named a time, and 44 of them ran past that time. The time over was 1,535 minutes in all. Holds with no bridge call lost 847 minutes. Nobody was
told (`design/specs/2026-12-23-more-test-games/README.md`, section 1).

## ACCEPTS (the only inputs this is built for)

- **a-time-in-the-words-of-the-claim.** `--for "bars 1 to 13 (about 50 min)"`: the last number with `min`, `minutes`, `h` or
  `hours`, or `1 h 30 min` together. The user's own words after `[with the owner:` are not read.
- **a-time-stated-later.** `game_lock.py more-time <Game> --min <N> --why "<what is left>"`, by the holder.

## DOES NOT SURVIVE (not promised)

- **another-number-of-minutes-at-the-end.** `--for "bars, then a wait of 5 min"` reads as a hold that asked for 5 minutes. The
  holder is told, and `more-time` puts it right.
- **a-holder-that-uses-neither-the-lock-nor-the-bridge.** Nothing reaches a run that does not call. The runs that wait for the game still see the time in `query`.

## PROMISES (each one is owed a test of the same name)

- **the-asked-time-is-read-from-the-claims-words.** Each form above gives its minutes. Words with no time give none.
- **a-hold-past-its-asked-time-says-by-how-much.** `query`, `query all`, a refused `claim` and the view of a `wait` say how many
  minutes a hold is over the time that it asked for, or how many are left. `query --json` has `asked_min` and `over_min`.
- **a-hold-that-named-no-time-says-so.** The same lines say "no time named". No line says that such a hold is on time.
- **the-holder-is-told-at-its-next-use-of-the-lock-and-of-the-bridge.** The holder of a hold over its time reads, on stderr, by
  how much, how many runs wait and which, and its two acts: release the game, or state a new time. `game_lock.py` says it at
  each use by the holder. The bridge client says it at most once in 10 minutes, so that a script of many calls stays
  readable. No other run is told that the hold is its own.
- **the-holder-states-a-new-time.** `more-time` counts the minutes from now, and the lines show the new time. The release row of
  the hold history has the time that was asked for last. Another run's `more-time` is refused.
- **a-hold-over-its-time-is-never-ended-or-taken.** The game stays held, a claim by another run is refused with exit 75, and
  the holder's calls go on. Danger: a long test can be right.
