# A judge whose verdict is malformed twice alerts the Conductor at once and is not asked again

Code: `src/RimMandrake/rimflow/judge_malformed_stop.py`, `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/walk_look.py`,
`src/RimMandrake/rimflow/designer_cleanse.py`, `src/RimMandrake/rimflow/maturation_dispatch.py`, `src/RimMandrake/rimflow/roles/builder.md`,
`src/RimMandrake/Utils/boundary_pages.d/2026-12-14-judge-malformed-alert.boundary.md.json`,
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_judge_malformed_alert.py.json`, `design/specs/2026-12-14-judge-malformed-alert/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_judge_malformed_alert.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_judge_malformed_alert.py`.

Design Version 0.1.0. Item `RIMMANDRAKE_A_TWICE_MALFORMED_JUDGE_ALERTS_THE_CONDUCTOR_AT`. Extends
`design/specs/2026-12-14-judge-loop-preflight/boundary.md` (§a-second-malformed-verdict-is-a-harness-fault-that-spends-no-trial).
The user, 2026-12-14: "A judge emitting malformed results should alert the conductor immediately. That's a major fault."

Danger: after the second malformed verdict the judge loop ended with cause `wait`, which spends no trial and has no count, so a
judge that always answers malformed was asked again on every fresh look until the stage's spend stop, and nobody was told. The
reload on a wrong loaded build ran only when `judge_beside.py look` was given `--restage`, and no caller passed it.

## PROMISES

- **a-second-malformed-verdict-writes-one-conductor-line-at-once**: a verdict still malformed after the re-ask (or after a room
  repair) writes one `NEEDS CONDUCTOR (judge malformed)` line to the Conductor log before the `HarnessFault` goes up. The line names
  the mod, the check (the look's scope), the judge's kind and model, both malformed answers (the first 300 characters of each), the
  form's fault, and the command that lifts the stop. A first malformed verdict that the re-ask repairs writes no line.
- **the-same-event-stops-every-further-look-of-that-judge-kind-on-that-check**: the same event writes a stop
  (`malformed_stops.jsonl` in the look store). A later look of that kind on an overlapping check (and the same scene, when both
  name one) is refused before it routes, prepares or asks anything, with a wait that spends no trial of the mod
  (`MalformedStop`, `maturation.WAIT_MARK`) and one REPAIR line that names the stop and its Conductor log line. The tick's launch of
  a blind look (`maturation_dispatch.launch_card_look`) reads the same stop and starts no unit. Another judge kind, another check and
  another mod are not stopped. A stop file that cannot be read refuses the look (`CouldNotLook`); it never reads as no stop. A test
  process never writes a stop to the real look store.
- **only-the-conductors-command-lifts-the-stop**: `judge_beside.py lift <id> --why "…"` is the only act that lifts a stop. A lift names
  its reason; an unknown id and a stop already lifted are refused. After the lift the judge is asked.
- **the-walk-judge-alerts-and-stops-in-the-same-way**: `walk_look.py` ends the asking of a part at its second unreadable answer
  (kind `walk_look`, check: the part's station), writes the line and the stop, and a later walk look that names a stopped station
  is refused with the REPAIR line before any judge is started. Other stations are not stopped.
- **the-walk-grouping-reader-alerts-and-stops-in-the-same-way**: the reader that groups the passes' faults into defects (kind
  `walk_look_group`) does the same on its second unreadable answer, per station.
- **the-cleanse-reviewer-alerts-and-stops-in-the-same-way**: `designer_cleanse.py` writes the line and the stop on the reviewer's
  second unreadable record or cold sort (kind `cleanse_reviewer`), and a stopped reviewer is not called: the mod stays blocked.
- **a-live-look-without-restage-prints-the-repair-line-that-names-the-flag**: a live look given neither `--restage` nor
  `--no-restage` prints one REPAIR line that names `--restage` and goes on; `--restage` reaches `reload_deployed_build`.
- **every-caller-that-stages-a-scene-and-starts-a-live-look-passes-restage**: no program under `src/` holds a live look command with
  neither flag. Each names the command that staged the scene, or (a scene that lives in the caller's own process, so that no command
  stages it again) says why with `--no-restage`. The builder role (`roles/builder.md`) names both flags.

## Places that parse a judge's verdict

Changed (the alert and the stop):

- `judge_beside.py` `run_look`: every look kind (`code_fix`, `repaired_check`, `blind_round` (the blind challenge's judge and the cycle
  look), `live_game`, `art`, `walk_brief`), at both raises of `HarnessFault`.
- `walk_look.py` `_judge_part` (the station judges) and `_reader` (the grouping reader).
- `designer_cleanse.py` `_look` (the reviewer's record) and `_blind_sort` (the cold sort).

Not changed, already alerting and stopping at the same count (`judge.malformed_limit`, read from the control store):

- `refusal_contract.py` `submit`: the family's alarm row (`_told` tells the Conductor) and `may_judge`.
- `coverage_judge.py` `_caps` and `hold`: the concept is blocked and the alarm row is raised.

Not changed, no such parse or no repeated asking:

- `set_down_judge.py` `judge`: one call per filing, a malformed answer is `could not judge` and the set-down passes; nothing asks the
  judge again. Its remaining gap: a judge that is malformed on every filing alerts nobody (not done: it has no re-ask to count).
- `fresh_read_beside.py`, `fresh_read_claude.py`, `fresh_read_gemini.py`: a reader's repair text (`WITHDRAWN …`), no verdict form.
- `look_judge_calibration.py`, `scene_look_calibration.py`, `art_calibration.py`, `art_first_pass_calibration.py`,
  `art_walk_look_calibration.py`, `coverage_calibration.py`: planted cases whose malformed answer is a reading (`got: malformed`) that
  fails the brief's calibration; they call the production path above, so a real malformed twice there writes the line and the stop of
  the fixture mod.

## Callers of a live look

Changed to pass `--restage` (a template for the agent to fill with the command that staged the scene, where the caller only prints
the look command): `LeaningScrub/home_islands_range.py`, `LeaningScrub/weather_plain_range.py` (two), `LeaningScrub/stall_forms_producer.py`,
`Pyrelands/validation.py` (two), `GimmeSomeSlack/live_probes/master_switch_live.py`. Passes `--no-restage` with its reason (its scene lives in
the process that runs the look): `LeaningScrub/vine_crown_owner.py`. Role text: `rimflow/roles/builder.md` (the block "The fresh judge
beside the game"). Not changed: `LeaningScrub/saved_family_look.py` calls `judge_beside.look` with its own bridge and has no reload path.

## DOES NOT SURVIVE

- A look refused by a stop that spends a trial of the mod.
- A stop lifted by anything but the Conductor's `lift`.
- A malformed twice that is told to nobody.

## What is not promised

- No real judge session and no real game ran in any test of this page: the judge is a stand-in that gives planted answers, the
  Conductor log is a temporary file. The real Conductor log line (`list_effect.conductor_need`) and the real re-ask are read live at
  their first use. The `--restage` templates in the printed commands are filled by the agent that runs them.
