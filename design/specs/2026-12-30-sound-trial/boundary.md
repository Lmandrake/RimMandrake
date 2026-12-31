# BOUNDARY: the six-minute sound trial, Design Version 0.1.0

Code: `src/RimMandrake/Utils/sound/trial.py` (build, server, result), `src/RimMandrake/Utils/sound/trial_page.html`
(the page). Tests: `src/RimMandrake/Utils/sound/selftest_sound_trial.py`. The clips of the first trial, with the draw:
`trial_list.json` beside this page. The design and its table: `design/specs/2026-12-29-sound-without-review/ADVICE.md`
§The smallest trial.

The trial measures one guess: most clips of the night run of 2026-12-19 can go into the mods unheard. The user hears 72
clips and presses the space bar when one is bad. 60 clips are drawn from the run, 6 are droid clips that the user
refused in September, and 6 come from the base game. The planted 12 show whether this way of listening works.

## ACCEPTS (the only inputs the trial is built for)

- **a-clip-list.** A JSON file with `seed` and `clips`; each clip has `kind` (`trial`, `refused`, `base`), `src`, `loop`,
  `name` and `line`. At most 100 clips.
- **one-user-one-window.** One person, in Chrome on the machine that serves the folder.

## PROMISES

- **table-of-the-design.** The result follows the table of the design page: 2 or more missed refused clips, or 2 or more
  marked base game clips, give no reading; otherwise 9 or fewer marked is good, 10 to 17 is cards, 18 or more is wrong.
- **failed-check-keeps-the-marks.** When the planted clips give no reading, the result says the one thing that the trial
  cannot say: whether the sounds that the user did not mark are good. The result says that the marked sounds are not
  used. A mark is the user's refusal of that clip, whatever the planted clips did (the user's marks of 2026-12-31).
- **range-is-exact.** The range of the true share is the 95% Clopper-Pearson range, as on the design page.
- **page-never-learns-the-plants.** The server gives the page names, lines and sounds. The server refuses `key.json` and
  `result.json`, and it sends the result only after the last clip.
- **press-counts-for-its-clip.** A press while a clip plays, or in the second after its end, marks that clip once. A held
  or repeated key adds nothing. The page names the clip that it marked.
- **backspace-takes-back.** Backspace takes the newest mark back, also when its clip is over.
- **pause-stops-the-time.** P stops the sound and the time, and P goes on from the same place. When the page loses the
  keyboard it pauses by itself: a key that the page cannot hear would count as "fine".
- **closed-page-loses-nothing.** Each press is in the browser at once and on disk through the server. A page that is
  opened again starts at the clip that was playing. When the server is down the browser keeps the answers and sends them
  later.
- **older-answers-refused.** The server refuses answers that are older than the disk or belong to another trial.
- **even-loudness.** The loudest 0.4 seconds of every clip measures -20 LUFS, within 0.5, and no clip peaks above -1 dBFS.
- **five-seconds-at-most.** No clip plays longer than 5 seconds. A longer sound fades out in its last second.
- **broken-files-named.** `build` names each file that is silent, has a hole or is clipped, and exits 1.
- **plants-stand-apart.** The first three clips are not planted, and no two planted clips follow each other.
- **answers-are-not-overwritten.** `build` refuses a folder that holds answers.
- **end-tells-the-conductor.** When the last clip is over, the server writes `result.json`. When the build named
  the program `owner_door.py` (`--door`), the server also puts one line in the Conductor's message inbox, once.

## DOES NOT SURVIVE (not promised)

- **two-windows-at-once.** Two windows that play at the same time: the older one reloads itself at its next save.
- **a-sound-that-does-not-suit.** The build names broken files. Only the user hears that a clip is ugly or is the
  wrong thing.
- **speakers-without-bass.** A very low hum can be silent on small speakers.
- **base-game-clips-elsewhere.** The folder holds clips of the base game. The folder stays on this machine, and
  the repository holds only the names of those clips.
