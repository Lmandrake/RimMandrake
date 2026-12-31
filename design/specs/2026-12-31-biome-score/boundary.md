# BOUNDARY: the score of a biome and the comparing page, Design Version 0.2.0

Code: `src/RimMandrake/Utils/sound/score.py` (events, render, check), `src/RimMandrake/Utils/sound/compare_page.py`
(build, serve, install, answers). Tests: `src/RimMandrake/Utils/sound/selftest_sound_compare.py`. The design and the
first proof: `design/specs/2026-12-29-sound-without-review/WAY_FORWARD.md`; the two first scores are in `scores/`
beside that page.

The user's words of 2026-12-31: a biome "should be a rich symphony of calls, wind, rattles, etc. unique to that place.
It should tell you a lot about a place." A score is one JSON file per biome: a ground, single parts that each say one
thing about the place, and moments of hush. `score.py` performs it from recordings into one file that a person can
hear. The comparing page puts a new sound ("Sound 2") beside the old one ("Sound 1") and saves "better", "same" or
"worse".

## ACCEPTS (the only inputs this code is built for)

- **a-score-file.** JSON with `biome`, `seconds`, `seed`, `learn` and `parts`; each part names its source file, its
  rights and the address that it came from. The optional keys stand in the head of `score.py`.
- **a-spec-of-pairs.** For the page: JSON with a title and pairs of an old and a new sound file.
- **one-user-one-browser.** The page is served on this machine only (127.0.0.1).

## PROMISES

- **score-names-its-faults.** `score.py check` names each fault of a score: no ground, fewer than 3 single parts, a part
  with no rights or no address. It exits 1 when a fault stands.
- **score-performs-the-same-each-time.** The same score and sources give the same file, sample for sample. A hush
  moment takes the single parts out and brings the level down.
- **score-hushes-slowly-and-shares-one-space.** With `hush_slow` the living parts fall silent, and come back, over the
  stated seconds. With `space`, each part that asks for a share rings on in one room, and the room falls silent.
- **score-keeps-the-two-sides-of-a-wide-part.** A part with `wide` keeps the left and the right side of its recording.
- **score-ground-has-no-hole-at-a-join.** Where one cut of a ground follows another, the two overlap, and the level
  does not sink.
- **score-finds-the-single-sounds.** `events` cuts a recording into its single sounds, and a performance does not play
  the same cut twice in a row.
- **clean-takes-the-background-out.** `clean` lowers the steady background of a recording and keeps the single sound.
- **page-serves-and-saves-each-click.** The page plays each sound, lets the listener seek in it (byte ranges), and
  writes each click to `answers.json` at once. `answers` says how many pairs are answered and how many are not.
- **page-keeps-playing-while-he-answers.** A click on an answer does not stop the sound that plays. Only one sound plays
  at a time. No label and no `says` line stands on the page before the pair is answered: which sound is the new one, and
  what it is meant to tell, is shown after the answer. (Sound 2 is always the new one.)
- **page-levels-each-pair.** `build` makes both sounds of a pair equally loud, at -20 LUFS or lower, with no peak over
  -1 dBTP, by gain alone. A pair that is too short or too quiet to measure is named "NOT LEVELLED".
- **unit-starts-again-with-the-machine.** `install` enables an instance of the unit `rm-sound-compare@.service` that starts with the machine and starts
  again after a crash.

## DOES NOT PROMISE

- That a performance sounds real. The spectral gate of `clean` is heard as a warble; the first scores use recordings as
  recorded (`clean` 0).
- That a score is in the game. No mod plays a score yet; the next steps are on the design page.
