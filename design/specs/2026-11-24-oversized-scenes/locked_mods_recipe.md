# The long-play cuts on a mod whose Design Version is locked: what an edit of tree.json starts, and the commands

Item: `RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED` (parent
`RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED`). Written 2026-11-29 4:55 AM PST by a BENCH helper. The cuts are the
Conductor's signed text in `design/specs/2026-11-24-oversized-scenes/long_play_rulings_draft.md`.

## The result for Graffiti and Gimme Some Slack

The cuts are NOT applied to either mod. They were applied in the clone, measured, and reverted, by the brief's step 6
("If a reading changes and you cannot bring it back in this run, revert your change of that mod").

- Measured on both mods: the edit of `tree.json` voids the Cold Reader exam. `designer_stage.exam_errors` adds "exam: run
  against another tree than the current one; rerun it".
- Measured on both mods: `exam_retake.py plan` reads WHOLE: "no read map recorded for the last exam (exam_reads.json)".
  So the retake is the whole exam, by fresh Readers. This run starts no helpers, and its author is not blind to the
  trees. So the exam cannot come back in this run.
- Measured on Gimme Some Slack: the coverage signature moves from "signed by the coverage judge" to "the signature is on
  another tree hash" (`concept_tree.tree_hash` covers every field but `coverage`). Only a new coverage-judge look signs
  it again.
- Measured on Graffiti: `coverage_judge.plan` moves from `judge` to `skip` (the exam gate now refuses first).
- Nothing else moved: the Maturation stage and its exit tests (`maturation.py next`/`show`), the pass of Gimme Some Slack
  0.2.0, the owner hold of Graffiti, the tag `mod/GimmeSomeSlack/v0.2.0`, `locked_bars.json` (the ids) and the nightly
  set (`nightly_scope.py show`).

One gate on the route was wrong, and it is repaired: `designer_stage.repin` refused the Conductor's recorded act as a
source ("OWNER:1795952062904058362 carries no byCard or ownerSaid: it is not his word"; measured on a local probe commit
that was never published). It now takes the Conductor's act of a looser bar (`conductor_acts.is_conductor_event`, act
`loosen a bar`), and it still refuses another ruling, a why with no `lost:`/`undo:`, and an event that a launched run
wrote. Promise `repin-takes-conductor-act` in `design/specs/2026-11-19-conductor-acts/boundary.md`, test
`t_repin_takes_conductor_act` in `src/RimMandrake/rimflow/selftest_conductor_acts.py`, red on the base and green on the
fix (commit `b6d6dd90b7`).

What is left is a call for the Conductor, for each mod: apply the cut now and let the whole exam (and for Gimme Some Slack
the coverage look) be owed, or carry the cut to the mod's next version, where the tree is judged again anyway. See "The
call left for the Conductor" below.

## Every reader of a lock-pinned tree.json

`LOCK_PINNED` in `src/RimMandrake/rimflow/maturation.py` lists tree.json, sheet.md, scenes.json, floor.json, exam.json,
record.json, plan.md, stage.json and coverage_verdict.json.

| reader | file and function | what an edit of tree.json does to it |
|---|---|---|
| the pin check of each preflight | Graffiti `design/concepts/Graffiti/version/pilot_throwaway/preflight_graffiti.py` check `C12_lock_pins_current` (module level); Gimme Some Slack `design/concepts/GimmeSomeSlack/version/preflight_throwaway.py` check 10 `lock_pins_current`; Pyrelands `design/concepts/Pyrelands/version/pilot_throwaway/preflight_pyre_0_2_0.py` `C12_locked_files_unchanged`; FlowWorks `design/concepts/FlowWorks/version/advance_scripts/preflight_fw.py` `C12_locked_files_unchanged` | `git hash-object` of the file against its row in `version/bars.md`: the tree.json row drifts until it is re-pinned |
| `version/bars.md` | written by `maturation.pin_bars_md` at a lock (it never rewrites a file pinned at this lock); `maturation.lock_bars` only recounts its bar line | no command re-pins a changed row. The route is the re-pin rule: edit the row by hand, with the old blob and the reason in the row, and a journal line in `design/concepts/<Mod>/journal.md` (precedent: commit `8158c01ae4`) |
| `version/locked_bars.json` | `maturation.lock_bars` (ids at `locked_from_commit`) | none: the cuts keep every bar id |
| the lock commit | `maturation_autonomy.landed_lock_commit` (at a lock only) | none for a version already locked |
| the Designer's stage machine | `designer_stage.inputs` / `stale_stage` (tree is an input of stages 3, 4 and 5, `DEPS`); `designer_stage.repin` (hand re-pin); `designer_stage.repin_sources` (the tick's own re-pin, his cards only) | the accepted stages go stale on `tree`. `repin` re-pins stages 3 and 5, leaves stage 4 stale (its exam void, `EXAM_FROZEN`), and turns a `locked` status to `ready` so the exam can be retaken. Stage 5 locks it again after the retake |
| the Cold Reader exam | `designer_stage.exam_errors`; `exam_retake.plan`; `maturation_autonomy.exam_gate` | void: "run against another tree". Partial retake only with a read map (`exam_reads.json`): Pyrelands has one; Graffiti, Gimme Some Slack and FlowWorks have none, so WHOLE |
| the coverage judge | `concept_tree.tree_hash`, `concept_tree.coverage_problem`; `coverage_judge.plan` (skips a `locked` status; else the exam gate, then the signature) | the signature is on another tree hash: one new coverage look |
| `concept_tree.py gate` | `concept_tree.gate` | adds "the signature is on another tree hash" |
| `build_match.py` | `src/RimMandrake/rimflow/build_match.py`; the change relation `rerun_relation.scope` | build_match reads no tree.json. `rerun_relation.scope` puts `design/concepts/<Mod>` in a change's scope, so a check that declares tree.json in its reads runs again (Gimme Some Slack's proof-leaves row in `version/make_test_table.py` declares it) |
| the nightly tests of a finished mod | `src/RimMandrake/Utils/nightly_scope.py` (`show`) | none: it picks finished mods by `version/stage_record.json` |
| the version tag | `maturation.py tag-pass` (`mod/<Mod>/v<version>` on the pass commit) | none: the tag stays on its commit |
| the outcome check | `design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py` | the bar passes once its words are cut |

## The readings, before and after

Taken with `/mnt/d/ClaudeWork/scratch/long_play_locked/tools/readings.py <Mod>` (scratch, not kept), on the clone at
`651effecef`. "After" is with the apply written and not committed.

- Graffiti before: stage Blind challenge (Stages 4 and 5), held by owner; designer status ready, stage 5; exam errors
  none; coverage "the signature is on another tree hash"; coverage_judge plan `judge`; bars.md pins already off on 6 of
  the 7 files that its preflight checks (tree, sheet, scenes, exam, record, plan): the re-pins of 2026-11-16 to 2026-11-18
  went to stage.json and never reached bars.md.
- Graffiti after: the same, except exam errors "run against another tree than the current one" and "the control copy was
  made from another tree", and coverage_judge plan `skip` (the exam does not pass).
- Gimme Some Slack before: Version passed (0.2.0), tag `af0d9859e7`; designer status locked, stage 5, stale on `scenes`;
  coverage signed by the coverage judge; exam errors three (no Challenger scenario, control missed_ids, no control copy);
  bars.md pins off on scenes.json and record.json, tree.json level.
- Gimme Some Slack after: the same, except tree.json pin DRIFT, stale on `scenes` and `tree`, coverage "the signature is
  on another tree hash", and a fourth exam error "run against another tree than the current one".
- The two preflight scripts could not run whole on SteveDesktop: Graffiti's needs the def dump at the Archmagi path in
  `game_paths.DUMP_ROOT` (`unable to open database file`), and Gimme Some Slack's stops on `KeyError: 'runs_today'`
  against its current test table. Their pin checks were read with the scripts' own regex and file lists.

## The commands this run ran

```
python3 src/RimMandrake/rimflow/maturation.py show <Mod>; python3 src/RimMandrake/rimflow/maturation.py next <Mod>
python3 src/RimMandrake/rimflow/designer_stage.py status design/concepts/<Mod>
python3 src/RimMandrake/rimflow/concept_tree.py gate design/concepts/<Mod>; python3 src/RimMandrake/rimflow/concept_tree.py hash design/concepts/<Mod>
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py Graffiti         # WOULD APPLY, exit 0
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py GimmeSomeSlack   # WOULD APPLY, exit 0
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply Graffiti
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply GimmeSomeSlack
python3 src/RimMandrake/rimflow/exam_retake.py plan design/concepts/<Mod>                    # WHOLE on both (exit 2)
git commit -m "LOCAL PROBE ..." -- design/concepts/GimmeSomeSlack/tree.json                   # never published
python3 src/RimMandrake/rimflow/designer_stage.py repin design/concepts/GimmeSomeSlack --source "OWNER:1795952062904058362@<probe>" --why probe   # REFUSED
git reset --soft HEAD~1; git checkout -- design/concepts/GimmeSomeSlack/tree.json design/concepts/Graffiti/tree.json
python3 design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py                     # FAIL 5 of 30 (unchanged)
```

## The recipe for any locked mod (Pyrelands, FlowWorks, and Graffiti or Gimme Some Slack if the Conductor applies them)

First, what must be true:

- No run is live on the mod: `python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads `launch: none`, and no
  in-game visit, blind cycle or Designer run of the mod is running (`python3 src/RimMandrake/rimflow/game_lock.py query
  all` names no holder for it). The edit voids the exam that a live Designer or judge run reads.
- The Conductor's act for the cut is on the OWNER shard: a note under `--per-ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` from the Conductor window, with `lost:` and `undo:` in its why.
  The act of 2026-11-29 11:34 UTC (`OWNER:1795952062904058362`) passes `is_conductor_event(act="loosen a bar")`. A
  note under `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` does not: `repin` refuses another ruling.

Then, per mod (`<Mod>` = Pyrelands or FlowWorks; `<ACT>` = the Conductor's act tsn):

```
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py <Mod>
python3 design/specs/2026-11-24-oversized-scenes/apply_long_play_rulings.py --apply <Mod>
git hash-object design/concepts/<Mod>/tree.json          # the new blob
#   edit the tree.json row of design/concepts/<Mod>/version/bars.md: the new blob, and in its role column
#   "(re-pinned <date>: long-play words cut, the Conductor's act OWNER:<ACT>, was `<old blob 10>`)";
#   add a journal line to design/concepts/<Mod>/journal.md that names the ruling, the parent item and the act
./publish -m "RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED: <Mod> <bar>: long-play words cut (the Conductor's act OWNER:<ACT>)" design/concepts/<Mod>/tree.json design/concepts/<Mod>/version/bars.md design/concepts/<Mod>/journal.md
python3 -c "import sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import designer_stage as DS; print(DS.repin_sources('design/concepts/<Mod>'))"
#   read-only: the other commits since the stage pins that a repin must also cite (Gimme Some Slack is stale on scenes
#   already; each such commit needs its own card, act or TEXT@ source)
python3 src/RimMandrake/rimflow/designer_stage.py repin design/concepts/<Mod> --source "OWNER:<ACT>@<the publish sha>" [--source ...] --why "the Conductor's signed long-play cut (RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED)"
#   then re-pin the stage.json row of bars.md the same way, and publish stage.json, bars.md and journal.md
python3 src/RimMandrake/rimflow/exam_retake.py plan design/concepts/<Mod>
#   Pyrelands has exam_reads.json: the plan names the scenarios to retake (PARTIAL or WHOLE). FlowWorks has none: WHOLE.
python3 design/specs/2026-11-24-oversized-scenes/check_long_play_bars.py
```

What the edit starts, in order: the bars.md re-pin (by hand, above); the stage re-pin, which leaves stage 4 stale and
sets the status to `ready`; one Cold Reader exam retake (Pyrelands 0.2.0 `version/VERSION.json` `work_no_bar` names it:
"new words for walk_season_on_the_pyre in tree.json (re-runs the Cold Reader exam once)"); then one coverage-judge look,
after which stage 5 locks the concept again. Do the edit in the same commit as any other owed tree.json change of that
mod, so the exam is retaken once, not twice.

The lines the cuts owe the next builder (write them in the commit that applies the cut, not before):

- Gimme Some Slack, on `design/concepts/GimmeSomeSlack/version/next_version/`: `LOOK_STAGE8` leaves the deciders of
  `walk_scavenger_base` and becomes a support; the bar proves at stage 6 by `sc_save_reload_wire_down`.
- Graffiti, on `design/concepts/Graffiti/version/polish.md`: "risk: `sc_lived_in_soak` still decides `stories_not_tax`
  after the cut; a new offline case on the shipped mark-thought and message-limiter code against a fake clock, red first
  on a planted fault, replaces it when Graffiti advances."

## The call left for the Conductor

- **Graffiti (0.1.0, held).** Its exam is retaken whole, and a retake is a Designer run on a held mod. The owner hold and
  the Conductor's own stage 4+5 hold stop that run. Applying the cut now leaves the exam void until the hold lifts; at
  the next open the retake is owed anyway, because the coverage signature is already on another tree hash.
  Recommendation: apply the cut now with the recipe above, but without the `designer_stage.py repin` step, so the status
  stays as it is and nothing is launched on the held mod. The re-pin and the whole retake run at the next open, after the
  hold lifts.
- **Gimme Some Slack (0.2.0, passed).** The edit voids the exam and the coverage signature of a version that has passed;
  with the status `locked` nothing acts on that (`coverage_judge.plan` skips it, and no open starts). A `repin` would
  set the status to `ready` and so owe a whole exam retake and a coverage look on a passed version. Recommendation:
  apply the cut with the bars.md re-pin and journal line only, no `designer_stage.py repin`. The next version re-locks
  the tree and runs its own exam. The proofs of 0.2.0 stay as recorded.
