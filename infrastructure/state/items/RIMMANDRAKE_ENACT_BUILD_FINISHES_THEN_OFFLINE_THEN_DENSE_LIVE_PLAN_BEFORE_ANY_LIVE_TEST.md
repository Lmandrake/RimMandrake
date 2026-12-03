# Build, then offline tests, then a dense live plan, then live tests

## The ruling

The owner's words of about 9:05 AM PST 2026-12-03 are on this item's ledger event. In short:

- The build of a mod version finishes completely before its live tests start.
- Then its offline tests finish completely.
- Then live testing.
- Before any live test, a dense, overlapping, minimal set of live scenarios is designed.

## What happened

The Ignition 0.1.0 builder worked in a loop: fix a few things, deploy, run a batch of 6 to 12 live scenes, read the
red rows, fix again. It ran eight batches in nine hours (`/mnt/d/ClaudeWork/scratch/ignition_scenes/b3` to `b10`). Of
7.2 hours inside tool calls, 4.5 hours were live scene runs and 1.6 hours were waits at `./publish` (38 landings),
MEASURED from its transcripts. The run obeyed its brief and the rule `CLAUDE.md` §The test is built with the item,
offline and live ("When a game is free, the builder or fixer runs the in-game checks that its change touches, in the
same run"). Its 19 scenes were written at Stage 3, about one scene for each bar, before the mod had any game-side code.

The Conductor stopped the run and launched a new one with the four steps in its brief
(`RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR`, notes of 2026-12-03). That brief is the working model.

## spec

Use the `deciding-and-superseding` skill (`~/dev/MandrakeWorkflows/skills/deciding-and-superseding/SKILL.md`): find
every file that instructs the old order, and change it. Delete the wrong text; do not supersede it.

1. `CLAUDE.md` §The test is built with the item, offline and live: rewrite it as rule lines in Simplified Technical
   English, with no provenance. The run that builds an item still writes its offline tests and its live scenarios. But
   the order is: build complete, offline tests complete, live plan landed, then live passes.
2. `design/RimMandrake/standing_rulings.md`: the same section, with his words and the date, and the measurement above.
3. `src/RimMandrake/rimflow/roles/builder.md`, and each role or brief template that tells a builder or fixer to run
   live checks beside each change (`fast_add.md`, the holder brief, the in-game driver): the four steps.
4. The live plan: one page for each mod version (`design/concepts/<Mod>/version/live_plan.md`). It holds a matrix of
   bars against scenarios, the smallest set of scenarios that decides every bar, and for each scenario the readings
   that mean PASS and FAIL, written before the run. The Designer and the Stage 3 text stop making one live scene for
   each bar.
5. The live pass: one run of every scenario of the plan with no code change inside it. After a pass, all repairs are
   made offline as one batch. A second pass runs only the scenarios whose inputs the repairs changed.
6. The report cards (`report_cards.py`): a live card opens only when the build card and the offline card are complete
   and the live plan is landed. Write the page of promises first, then the tests, then the code.
7. A fix after the first live pass still follows `CLAUDE.md` §After a change, only the checks that the change touches
   run again. A fast add and a Tweak keep their own rules, except that a fast add's live scene joins the mod's live
   plan.

## criteria

- No rule, role file or brief template tells a run to start a live test before the build and the offline tests of
  that version are complete.
- A program refuses the start of a live card with no landed live plan, and names the path to pass.
- The live plan of a version shows each locked bar decided by at least one scenario.

## verify

- `rg` for the old instruction finds no live copy (name the patterns that you searched in your close note).
- The selftests of the report-card change: red on a planted fault (a live card that opens with no live plan), green on
  the real code.
- No bar of any current Design Version moves.
