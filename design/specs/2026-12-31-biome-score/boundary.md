# BOUNDARY: the score of a biome and the comparing page, Design Version 0.1.0

Code: `src/RimMandrake/Utils/sound/score.py` (events, render, check), `src/RimMandrake/Utils/sound/compare_page.py`
(build, serve, install, answers). Tests: `src/RimMandrake/Utils/sound/selftest_sound_compare.py`. The design and the
first proof: `design/specs/2026-12-29-sound-without-review/WAY_FORWARD.md`; the two first scores are in `scores/`
beside that page.

The user's words of 2026-12-31: a biome "should be a rich symphony of calls, wind, rattles, etc. unique to that place.
It should tell you a lot about a place." A score is one JSON file per biome: a ground, single parts that each say one
thing about the place, and moments of hush. `score.py` performs it from recordings into one file that a person can
hear. The comparing page puts a new sound beside the old one and saves "better", "same" or "worse".

## ACCEPTS (the only inputs this code is built for)

- **a-score-file.** JSON with `biome`, `seconds`, `seed`, `learn` and `parts`; each part names its source file, its
  rights and the address that it came from.
- **a-spec-of-pairs.** For the page: JSON with a title and pairs of an old and a new sound file.
- **one-user-one-browser.** The page is served on this machine only (127.0.0.1).

## PROMISES

- **score-names-its-faults.** `score.py check` names each fault of a score: no ground, fewer than 3 single parts, a part
  with no rights or no address. It exits 1 when a fault stands.
- **score-performs-the-same-each-time.** The same score and sources give the same file, sample for sample. A hush
  moment takes the single parts out and brings the level down.
- **score-finds-the-single-sounds.** `events` cuts a recording into its single sounds, and a performance does not play
  the same cut twice in a row.
- **clean-takes-the-background-out.** `clean` lowers the steady background of a recording and keeps the single sound.
- **page-serves-and-saves-each-click.** The page plays each sound, lets the listener seek in it (byte ranges), and
  writes each click to `answers.json` at once. `answers` says how many pairs are answered and how many are not.
- **unit-starts-again-with-the-machine.** `install` writes a systemd user unit that starts with the machine and starts
  again after a crash.

## DOES NOT PROMISE

- That a performance sounds real. The spectral gate of `clean` is heard as a warble; the first scores use recordings as
  recorded (`clean` 0).
- That a score is in the game. No mod plays a score yet; the next steps are on the design page.
