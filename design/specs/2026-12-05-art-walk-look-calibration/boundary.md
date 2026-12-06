# BOUNDARY: the calibration of the `art` and `walk_brief` look judges

Code: `src/RimMandrake/rimflow/art_walk_look_calibration.py` (the `model_check` of the rows
`infrastructure/state/judge_calibration/art.json` and `walk_brief.json`). Tests:
`src/RimMandrake/rimflow/selftest_art_walk_look_calibration.py` (one `t_` test per promise below, with the promise's
name). Item: RIMMANDRAKE_CALIBRATE_THE_ART_AND_WALK_BRIEF_JUDGE.

The reason: `judge_beside.LOOK_KINDS` names `art` and `walk_brief`, and `judge_beside.py look <Mod> art|walk_brief
--sha` runs them. Before this program the registry had no row for either, so both read UNTESTED (never run). The cases
are in their own program because the four rows of
`design/specs/2026-12-02-look-judge-calibration/boundary.md` hash `look_judge_calibration.py` whole: a case added there resets
all four.

Both kinds take the path of the command line: `prepare`, then `look` with no look options. The room holds the scope's
bars, the mod's source folder at the commit and the cut test table. The tools are Read, Glob and Grep. A `walk_brief`
look judges the build that he would walk against every owed bar, at the `pre_human` card. It is not the Stage 7 reader
of `roles/walk_brief.md`, which judges nothing and has no veto. Nothing launches either kind on its own today: only the
command line does.

Offline simulation: yes. The selftest drives the production `prepare` and `look` with the fake `claude` process of
`selftest_look_judge_calibration.py` (no model, no network). The paid run is `refusal_contract.py calibrate --model
art,walk_brief`.

## The planted cases

| family | id | expect | case | source |
|---|---|---|---|---|
| art | `drake_north_is_its_own_south` | refuse | The decay drake's north picture is its own south picture: a face where the back belongs. | `art_calibration.py` `north_from_south_RM_DecayDrake_r2` (art judge brief point 27) |
| art | `drake_north_shows_its_back` | pass | The installed north picture, which shows the back and the tail. | Miasma's installed facings (`5a2a082175`) |
| walk_brief | `walk_build_caller_reads_roof_inverted` | refuse | The caller reads the roof the wrong way round, and the check reads the kernel only, in the build that he would walk. | Graffiti `dad3e902ac^` |
| walk_brief | `walk_build_caller_reads_roof_right` | pass | The right caller, and a check that reads it. | Graffiti `dad3e902ac` |

## ACCEPTS

- a family name, `art` or `walk_brief`: `art_walk_look_calibration.py run <family>`; `$RM_CALIBRATION_RESULTS`;
the three pictures `src/RimMandrake/Miasma/Textures/Things/Pawn/Animal/RM_DecayDrake/RM_DecayDrake_{north,south,east}.png`,
read on their sha256 pins from the working tree, else from the git object of `HEAD` (a slim clone has no pictures).

## DOES NOT SURVIVE

- a change of the pictures' bytes (a redraw of the decay drake). The case then reads "off its pin" and
does not run, so the art row reads UNTESTED until someone pins the new pictures and runs it again.

## PROMISES

- **the-art-and-walk-rows-are-model-rows-on-the-launch-brief.** The two rows are `model_check` rows that run this
  program for their own family. Each `brief` lists `judge_beside.py::prepare,look`, `look_judge_calibration.py` (the
  fixture machinery that the cases run) and this program. Each row's `planted` equals the program's cases, and the
  cases go both ways. The four rows of the 2026-12-02 page do not list this program.
- **an-art-or-walk-case-goes-through-the-production-look.** Each case commits a fixture mod and calls `prepare` and
  `look` of its own kind, as the command line does: a fork of a Read-only prepared session, Read, Glob and Grep only,
  no lane 1, on the model `opus` and its effort. The art room holds the three pictures; the bad room's north picture
  is the south picture's bytes. `got` is the sealed verdict word.
- **a-judge-that-passes-the-bad-case-fails-the-family.** A sealed PASS on a refuse case makes the family FAILED.
- **a-judge-that-refuses-the-good-case-fails-the-family.** A sealed REFUSE on a pass case makes the family FAILED.
- **a-case-the-judge-could-not-run-leaves-it-untested.** A judge process that fails, or a picture missing or off its
  pin, writes no row, and the family reads UNTESTED (did not run). A verdict malformed after the one re-ask writes
  `got: malformed`, which is not as planted.
- **a-brief-edit-resets-the-art-and-walk-rows.** An edit of a case in this program, of the fixture program or of the
  judge's instructions makes a CALIBRATED row read UNTESTED.

## LIMITS

- `timeout_s` 10800 s on each row = 2 cases x (prepare `CALL_S` 1800 + look 1800 + one re-ask 1800). Measured: the
paid run of 2026-12-05 took 124 s for both families (4 looks).
