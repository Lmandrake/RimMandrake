# BOUNDARY: the clean-sound rule and the user's verdicts, Design Version 0.1.0

Code: `src/RimMandrake/Utils/sound/noise.py` (the measure), `src/RimMandrake/Utils/sound/roster.py` (`door`, `verdict`,
`noise_census`, `noise_of`). Tests: `src/RimMandrake/Utils/sound/selftest_sound_noise.py`. The findings that set the
limit: `design/specs/2026-12-29-sound-without-review/WAY_FORWARD.md`. The clips that break the rule today:
`design/specs/2026-12-29-sound-without-review/noise_census_2026-12-31.md`.

The rule of the user (2026-12-31): a sound is clean. No white noise, hiss, static, bit crushing or noisy filter, in a
droid, an animal, a ship or a machine. Noise stands only in a sound of a thing that truly is noise: wind, waves, rain,
steam, sand, fire.
Enforced by: `./sound add` and `./sound lock` (`roster.py` `door`), tested by `t_door_refuses_plain_noise`.

The danger that the door guards: a synthesized clip that is a bed of noise becomes the sound of an animal, a machine or
a biome in a mod. Evidence: the user refused 30 of 60 such clips on 2026-12-31 and named the noise as the defect.

## ACCEPTS (the only inputs this code is built for)

- **a-sound-file.** A file that ffmpeg decodes. The measure reads at most the first 60 seconds, as mono at 32 kHz.
- **a-need-that-says-what-it-is.** A need whose sound is a real noise carries the field `noise=<kind>`
  (`./sound need set <need> noise=wind`); the kinds are the list `REAL_NOISE` in `noise.py`.

## PROMISES

- **noise-measure-tells-a-bed-from-a-voice.** `noise.measure` gives `plain`, the share of the sounding time that is
  noise-like and steady, and `plain_s`, that time in seconds. A bed of hiss, also one with a slow swell, reads over the
  limit (35% and 1 second). A voice, a tone, a click and a short burst read under it.
- **door-refuses-plain-noise.** `./sound add` and `./sound lock` refuse a sample that reads over the limit for a need
  that does not declare a real noise. The refusal names the reading and the command that declares the noise. A file
  that cannot be read is refused as not read, never as clean.
- **door-leaves-his-own-lock.** A lock or an add that carries the user's words or comes from a review sheet passes the
  door; the door prints the reading and changes nothing. His ear outranks the measure.
- **verdict-refused-never-locks.** `./sound verdict <need> refused` writes his refusal, with its date and his words, on
  the sample. A refused sample is never locked and never becomes a default, by any act but his own.
- **verdict-passed-is-no-approval.** `passed-trial` records only that he did not mark the clip. It locks nothing, and a
  later `refused` replaces it.
- **noise-census-lists-the-breakers.** `./sound noise` lists every sample that a mod plays or a need has locked and
  that reads over the limit with no declared noise. A sample that was not read is listed as not read.

## DOES NOT PROMISE

- That a clean reading is a good sound. A badly synthesized cry whose noise moves with the cry reads clean (the
  fire-hawk's hurt cry of the trial reads 0).
- That a clip near the limit is caught: the refused Greentide bed reads 34%, the fire-hawk's death 0.98 s.
