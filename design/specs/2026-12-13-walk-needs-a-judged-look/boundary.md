# BOUNDARY: no walk reaches the user before a fresh judge has looked at close captures of every station

Code: `src/RimMandrake/rimflow/walk_look.py` (the tiles, the judge's look, the verdict), `src/RimMandrake/Utils/walk_stage.py`
(the tile captures in the bridge phase, the step `look`, the READY line). Tests:
`src/RimMandrake/rimflow/selftest_walk_look.py` (one `t_` test per promise, with the promise's name). Line:
`RIMMANDRAKE_GIVE_NO_WALK_TO_HIM_BEFORE_A_JUDGE_LOOKED_CLOSE`. Card: `src/RimMandrake/rimflow/roles/conductor_cards/walk.md`.

## Why (2026-12-13, PST, Archmagi)

Gimme Some Slack 0.4.0 stood at `his_walk` from 6:20 AM. At 2:22 PM `walk_stage.py GimmeSomeSlack --game ArchBig`
printed READY. The walk card asked for `judge_beside.py look <Mod> live_game` before "ready", and that command refused
on a walk twice: first under the walk card's own `pipe off game:ArchBig` hold, then with `--despite-hold` because the
walk's stations are not a scene of `judge_look_scenes.json`. So the walk went to the user with no look. At 3:05 PM he
stopped it at the first station: "station 1 clearly has bad ends added to the cable that don't look right, should not
have been shown to me like this. ... COME ON! You can check this stuff easily. ... NO MORE. Go and take your own
screenshots on each item RIGHT NOW, ON THIS VERY WALKTHROUGH, and capture your own evidence and then judge it. This
isn't what I'm for, ok?"

The station captures of `walk_stage.py` were one picture per station, the whole station rect in one frame (up to 66 by
40 cells): a cut cord end, a plug or a switch is a few pixels there. The Conductor's own close tiles (14 by 10 cells,
57 tiles for the nine stations, `D:\ClaudeWork\rimmandrake\showings\gss_walk_conductor_look_20261213`) show each of the
four faults that the user saw.

The design: the bridge phase captures each station as tiles of 12 by 9 cells at 96 pixels a cell (play_zoom), beside
its whole-station picture. The look cuts each tile into crops of 4 by 3 cells and shows each crop at 192 pixels a cell.
One cold judge reads each part of at most 40 crops plus the whole-station picture. Its answer lists every part it
checked, with a word on each, then its verdict and faults. The size of the crop decides what the judge sees (measured
below): at 96 or 128 pixels a cell the judge missed the faults that it named at 192.

Offline simulation: yes. The selftest drives the tile plan, the crops, the look's room and prompt, the verdict reader
and the READY decision with a fake judge process and real small capture pictures: no game, no model. The paid proof is one run of
`walk_look.py judge` on the 57 real tiles of 2026-12-13 (the table below).

## ACCEPTS

- **a-capture-folder.** The folder that `walk_stage.py` writes: `look_stations.json` (one entry per station: its key,
  number, name, LOOK and TEST NOW lines, and its tiles, each with its cell rect and its picture file) and the tile
  pictures under `look/`. `walk_look.py judge <folder>` reads only that folder.
- **a-station-rect.** `x, z, w, h` cells of `walk_stage.json`, as the map holds it (a station past the map edge is cut
  to the map first, as for its station capture).

## DOES NOT SURVIVE (not handled)

- **a-fault-under-an-action.** A fault that shows only after a click or a tick (a job that never starts, a switch that
  does nothing). The judge looks at a paused map; TEST NOW is the user's part of the walk.
- **a-fault-smaller-than-a-crop-shows.** A crop is shown at 192 pixels a cell, upscaled from a capture at 96; a fault
  smaller than about one capture pixel is not seen.
- **a-miss-by-chance.** One judge per part can miss a fault that it names on another run: of the eight runs at 192
  pixels a cell since the brief asked for what the judge noticed, seven named the cut end (measured below). Two judges per part, with the union of their faults,
  would halve that miss at twice the spend; it is not built.
- **a-judge-that-sees-nothing.** A judge that calls every station clean on pictures that show faults: the proof below
  is the guard, and a new real miss is a repair of the judge's brief or the tile size, with its case added to the proof.

## PROMISES (each one is owed a test of the same name)

- **a-station-is-cut-into-close-tiles.** Each station rect is cut into tiles of at most 12 by 9 cells, row by row from
  its south-west corner, that cover every cell of the rect exactly once; a rect smaller than one tile is one tile.
- **a-capture-is-cut-into-crops-shown-close.** Each tile picture is cut into crops of at most 4 by 3 cells that cover its
  cells, each shown at 192 pixels a cell; a fault names its crop, and the record names the tile file and the cells.
- **a-cut-that-runs-out-of-memory-is-cut-again.** A capture whose cut fails for want of memory (OSError ENOMEM or
  MemoryError) is cut again after a wait, up to `CUT_TRIES` tries, so its station still gets its verdict; a cut that
  never gets memory, or fails for any other cause, leaves its station COULD NOT LOOK with the cause named. Evidence:
  FlowWorks look 2 on ArchBig (2026-12-13), where one ENOMEM left station 96 unjudged
  (`RIMMANDRAKE_RETRY_WALK_LOOK_CUT_ON_ENOMEM_NOT_SKIP`).
- **the-count-is-the-count-of-files.** The `capture` step's count and every count that `walk_look.py` prints is the count
  of picture files that exist on disk, never the count of answers of the screenshot call.
- **an-absent-capture-is-a-staging-fault.** A station whose planned tile has no picture file on disk is NOT READY with
  `staging: <station>: tile <name> absent`, whatever the judge says; it is never a pass.
- **the-judge-sees-only-the-pictures-and-the-lines.** The judge starts cold (no fork; a resume only re-asks its own
  session) in a room outside the repo that holds only its part's crops and the station's whole picture; its prompt holds
  the station's name, LOOK and TEST NOW lines and picture names, and no OPEN line, test row, bar text or builder note.
  Its tools are Read only. A read outside the room, or a crop it never opened, is not a look.
- **ready-only-with-every-verdict-and-no-fault.** The look reads READY only when every station has a verdict and no
  verdict names a fault. A station with no verdict, an empty `checked` list, a fault with no tile, or a fault whose tile
  is not one of that part's pictures is not READY (a malformed answer is asked again up to `judge.malformed_limit` of the control store,
  then COULD NOT LOOK).
- **the-verdicts-are-written-beside-the-captures.** Each look writes `walk_look.json` (each station's verdict, each fault
  with its tile, the judge's model, session and weighted tokens) and `walk_look.md` (the verdict table) into the
  capture folder, READY or not.
- **the-stager-prints-ready-only-after-the-look.** `walk_stage.py` prints READY only when the look reads READY. A look
  with faults prints `NOT READY <Mod> on <game>: look: <n> fault(s)`, one line per fault with its tile, and exits 1; a
  look that could not finish prints `NOT READY ... look: COULD NOT LOOK: <why>` and exits 2. The launch guard stays on
  for a walk that is not READY. `--stage-only` stages with no look and prints `STAGED`, never READY: only the
  stager's own live acceptance (`walk_stage.py accept`, which reads that no model ran) uses it.
- **the-look-runs-under-the-walk-hold.** The look needs no game and no entry in `judge_look_scenes.json`; it is routed
  as an offline judge (`judge_beside.look_route`, kind `walk_look`), so `pipe off game:<g>` for the user's walk does not
  refuse it.
- **the-brief-exempts-walk-signboards.** The judge's brief exempts both the floating text signs and the walk's in-save
  wooden signboard markers (`RM_StationSign`, carrying RimWorld's red forbidden X and `'norm'` quality label), so the
  walk's own markers are never reported as stray or dropped items.
- **the-brief-exempts-base-game-pawn-draws.** The judge's brief names the base game's own pawn draws as never a fault:
  the shadow under a standing pawn, the name labels of pawns that share a cell touching, and no name label on a pawn in
  the air. The fault rules that a mod's own draws answer to stay. Evidence: ExplosiveKnockback's walk look arrival 2
  (2026-12-13) faulted all three on stations 5, 6 and 7, where a freshly spawned colonist with no mod activity cast
  the same shadow (`RIMMANDRAKE_RECORD_KNOCKBACK_WALK_LOOK_JUDGE_ERRORS_ARRIVAL_TWO`).

## The proof on the real tiles of 2026-12-13

Run: `python3 src/RimMandrake/rimflow/walk_look.py judge <folder>` on the 57 tiles of
`D:\ClaudeWork\rimmandrake\showings\gss_walk_conductor_look_20261213` (14 by 10 cells at 96 pixels a cell, so cut into
681 crops) with the nine stations' LOOK and TEST NOW lines of `design/concepts/GimmeSomeSlack/version/walk_stage.json`,
and no hint of the faults. The four faults that the user saw must each be named: the cut cord end at station 1, the
switch, the lamp plug, and the shock floor of station 7. All runs used Opus; the spend is in weighted tokens.

| run | picture shown | brief | cut end | switch | lamp plug | shock floor | weighted tokens |
|---|---|---|---|---|---|---|---|
| one judge, 57 tiles | 14 x 10 cells, 96 px a cell | first | no | no | no | yes | 395,219 |
| a judge per station | 7 x 5, 96 | first | no | no | no | yes | 809,517 |
| station 1 | 4 x 3, 192 | first | no | no | no | - | 74,619 |
| station 1 | 4 x 3, 192 | + say what you see | no | no | seen, passed | - | 73,780 |
| station 1 | 4 x 3, 192 | + report what you notice | yes | no | yes | - | 74,882 |
| all 9 | 7 x 5, 96 | same | yes | no | no | yes | 820,224 |
| station 1 | 7 x 5, 128 | same | yes | no | no | - | 41,392 |
| station 1 | 4 x 3, 192 | same | yes | no | yes | - | 79,036 |
| all 9 | 4 x 3, 192 | same | yes | seen, passed | yes | yes | 3,484,896 |
| station 1 | 4 x 3, 192 | + name every join at a device | yes | yes | yes | - | 83,996 |
| all 9 | 4 x 3, 192 | same | yes | seen, passed | yes | yes | 3,376,593 |
| station 1, twice | 4 x 3, 192 | + a named difference is wrong | yes, no | yes, yes | yes, yes | - | 85,508; 86,638 |
| **all 9 (final)** | 4 x 3, 192 | same (the shipped brief) | **yes** | **yes** | **yes** | **yes** | 3,416,055 |

The final run named 4, 11, 15, 4, 4, 5, 6, 11 and 5 faults on stations 1 to 9, and printed NOT READY. Two repairs made
the misses go: the crop shown at 192 pixels a cell (a cut end of a few pixels at 96 was "the same width as its cord"),
and a brief that has the judge describe each part physically and then report what it noticed, not what it could
explain. In the last repair, the judge's own checked line had already said "the cord from the wall goes straight into
its left side, one cord goes into a grey fitting on top ... -> ok"; the brief now makes a difference that the judge's
words name a fault. Cost of a Gimme Some Slack look (nine stations, 681 crops): about 3.4 million weighted tokens and 12
minutes. A capture at 12 by 9 cells, as `walk_stage.py` now takes, gives the same crops with less overlap.

## What let Gimme Some Slack stand at his_walk (promise 3 of the brief, read 2026-12-13)

The pre_human exit (`maturation.py` clause `walk_stage`) reads only that `version/walk_stage.json` parses as
`walk_stage.py` needs it (`maturation.walk_stage_why`). No clause reads the stations' OPEN lines or any picture. Seven
of the nine stations carried OPEN lines, five of which state a visible fault the builder knew of. A clause that refuses
on any OPEN line is wrong: OPEN also carries the user's picks and questions (FlowWorks has 17, UtilityCreatures 12, read
2026-12-13). With this page, a walk with a fault that a look can see is NOT READY at staging, whatever its stage.

The Conductor's decision of 2026-12-13 moved the look into the Walk brief card: its page is
`design/specs/2026-12-13-walk-brief-card-needs-the-look/boundary.md`.
