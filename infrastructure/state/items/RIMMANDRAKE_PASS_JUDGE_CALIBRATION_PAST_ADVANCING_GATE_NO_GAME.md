# RIMMANDRAKE_PASS_JUDGE_CALIBRATION_PAST_ADVANCING_GATE_NO_GAME

A judge calibration that plays planted cases on saved evidence is pipeline work. The one-mod rule
(`src/RimMandrake/rimflow/one_mod_rule.py`, `not_advancing`) refuses it as game work of a mod that is not on the
advancing list, so the calibration can never end and the judge's brief stays stale.

## What happened (measured 2026-12-09 12:0x UTC)

- Incident `refusals-20261209115519`: three alarm rows `REFUSAL_NOTHING_COULD_EVER_PASS`, subjects
  `calibration:live_game`, `calibration:repaired_check`, `calibration:walk_brief`, raised 2026-12-09T11:53:19Z by
  `judge_calibration_watch.py` (stale for more than a day, no run finished).
- `infrastructure/state/judge_calibration/live_game.json`, `last_attempt` 2026-12-08T17:55:44Z: both planted cases
  `DID NOT RUN: the judge could not look: NOT ADVANCING: PitFittings is not on the advancing list`.
- `infrastructure/state/judge_calibration/walk_brief.json`, `last_attempt` 2026-12-08T17:57:40Z: the same refusal,
  for `MarkWeather`.
- The refusal is raised inside `JB.look(...)` called from `look_judge_calibration.py` (about line 436) and caught at
  line 448 as `CannotRun`. The case runs on a `SavedScene` (a crop on disk); no game is driven.
- `<RM_REFUSAL_DIR>/calibration_watch.json`: the three families have used both tries at brief hash
  `d171e5d89115427b`; `set_down_judge` has used both tries at `8ce656edad82b753` and reads stale too (its
  `last_attempt` is empty: cause not yet read; its alarm is due about 2026-12-09T14:31Z).
- The last good run of `live_game` was 2026-12-07T17:52:11Z, with the same planted cases.

## The work

1. Test first: a selftest case in which a look calibration of a planted case, for a mod that is not on
   `mod_pipeline.advancing`, runs to a verdict; and a second case in which real game work of the same mod is still
   refused `NOT ADVANCING`. See the first case red.
2. Make the calibration launch pass the one-mod rule as pipeline work (the rule's own words: "art, design text and
   pipeline work pass"). Do not add the mods to the advancing list, and do not weaken the rule for game work.
3. Read why `repaired_check` and `set_down_judge` gave no verdict (their `last_attempt` is empty). If the cause is the
   same, the fix covers them; if it is another cause with a known fix, fix it in the same run.
4. Give the four families their tries back at their current brief hash (the watch's refund path, or one hand run of
   `maturation_dispatch.py look-cal <family> --watch` each) and see each end with a verdict. A calibration run on a
   model spends; if no account can take it, leave the tries refunded and write the command on this item.
5. Update the boundary page `design/specs/2026-12-07-keep-judge-authority/boundary.md` with the promise and its test.
6. One fresh reader reads the changed files once (`fresh_reader.py read --fix <sha> <path>...`). Land with `./publish`.

## Acceptance test

`python3 src/RimMandrake/rimflow/judge_calibration_watch.py status | grep -c stale` prints `0`
(read 2026-12-09 12:0x UTC before the work: `4`), and
`python3 src/RimMandrake/rimflow/refusal_contract.py alarms | grep -c "calibration:"` prints `0` (before: `3`),
with the new selftest green and the game-work case still refused.

Offline simulation: yes. The calibration and the rule both run on files and the control store; no game is needed.
