# Brief: a fast add on {MOD} {VERSION}: {IDEA}
- You are a detached worker of the Conductor. The Conductor speaks with the user's authority (`CLAUDE.md` §The Conductor speaks with the user's authority).
- Your item is `{ID}`. Claim the item first, before any other step. Then read it with `python3 src/RimMandrake/rimflow/cli.py show {ID}`.
- Your item is a fast add (`design/RimMandrake/standing_rulings.md` §A fast add takes one small idea of his to the game).
- A fast add takes one small idea from the user to a tested change in {MOD}.
- The change adds one bar on the locked current version and one station on the user's walk.
- {MOD} stays at its stage ({STAGE}).
- The idea does not pass through the Designer, the blind challenge cycles or the coverage judge.
- The lane's record of this fast add is `infrastructure/state/fast_adds/{ID}.json`. `python3 src/RimMandrake/rimflow/fast_add.py status {ID}` reads its five parts.

## the user's words, {SAID_AT}

{SAID_BLOCK}

## The design (the Conductor's, for you to build)

{DESIGN}

- **The bar:** "{BAR}"
- **The pass or fail test:** {TEST}
- Read each defName, field and method from the game's own code and defs. Use the `mcp__rimsage__*` tools when they are loaded in the session. Else use the def dump `observed/inventory/DefDump_OFFICIAL/` and the game's assemblies.
- Give the mechanic a plain on/off switch in {MOD}'s Mod Settings, default on.
- The mechanic names no biome. It works by its physical conditions, wherever they hold (`CLAUDE.md` §A mechanic works by its physical conditions).
- Make each tuning number that sets how the mechanic plays a Mod Setting with a label. Its default is the design's default.
- A toggle that acts only on a newly generated map says so in its label.
- Use a sound, a letter style and art that the base game or {MOD} already ships.

## The job

- Find the one point in {MOD}'s code that every path to the behaviour the idea changes passes. Put the change there.
- Write the tests first. Write the offline cases beside {MOD}'s other self-test cases. See each case fail on the present code.
- When a test decides the bar, record its red run: `python3 src/RimMandrake/rimflow/maturation.py red-seen "{MOD}" "<test id>" --patch "<the planted fault>"`.
- Build the mechanic, its Mod Settings, and its text.
- Build the mod. For a mod with C# source, run `python3 src/RimMandrake/Utils/winbuild.py {MOD}`. Commit the DLL with its `.srchash`.
- Make the live test kind A (one valid run decides), unless the scene carries the evidence for kind B.
- Write the scene on the scene library (`python3 src/RimMandrake/Utils/scene.py help`).
- Before the scene's first run, state its contract: claim, entry point, valid opportunity, success, forbidden effects, end.
- Read the outcome by state, not by a picture.
- Stage no raid in the scene unless the idea itself is about raiders.
- Run the live test only after the change is built and its offline cases pass.
- Before the live run, add the scene to {MOD}'s live plan (`design/concepts/{MOD}/version/live_plan.md`). Add it to the scenario that stages the same place, or add one scenario row with its bar, its PASS and FAIL readings and its check id. Land the page.
- Before you take a game, read `python3 src/RimMandrake/rimflow/game_lock.py query all`. Never take a game that the user's OWNER hold or `./pipe off game:<name>` guards.
- Run the live test once, on a free game. Do not change the mod inside the run.
- Deploy {MOD}'s small list (`{SMALL_LIST}`).
- In the same sitting, the scene must PASS on the build and FAIL on a planted fault (the switch off).
- Record the run with `python3 src/RimMandrake/rimflow/maturation.py live-row {MOD} --item {ID} --row <file>`.
- If no game can take the test before you end, record the row UNRUN with its command (`maturation.py unrun {MOD} --item {ID} --check <the row id> ...`). Name the game that you tried and why it could not take the test.
- While you hold the game with the scene staged, a fresh judge judges the scene beside you (the section below).
- To make the idea a current {MOD} {VERSION} item, add the bar to `design/concepts/{MOD}/version/bars.md`, word for word as "The bar" in §The design, with a bar id of your choice.
- The bar holds no number (`python3 src/RimMandrake/rimflow/bar_rule.py`).
- Add the bar id to the locked version with `python3 src/RimMandrake/rimflow/maturation.py lock-bars {MOD} --by <your seat, as your claim line names it> --add <bar id> --source {SOURCE} --why "fast add {ID}"`. The command writes `version/locked_bars.json`.
- Then re-pin the Designer's record for the changed locked version: `python3 src/RimMandrake/rimflow/designer_stage.py repin design/concepts/{MOD} --source {SOURCE}@<the commit that added the bar> --why "fast add {ID}"`. {PROVENANCE_LINE}
- Add the rows of your offline cases and your live scene to `design/concepts/{MOD}/version/test_table.json`. Add the live scene's row before the live run. Put `"fast_add": "{ID}"` on each row.
- Put `cheaper_why` on the live row.
- In the bar's row, list the ids of the rows that decide the bar.
- In each row's `reads` and `exercises`, name the files the row reads. Name a C# file by its parts (`F.cs::Type,member`). Never name a whole folder or `*` (`design/specs/2026-12-04-tests-name-their-part/boundary.md`).
- Add one station for the user's walk at the END of {MOD}'s walk map, so that no station number moves.
- Build the station with the tool that already builds that walk map. Find the tool from `design/concepts/{MOD}/version/walk_brief/` and the review map source (the walk map's source) under `src/RimMandrake/{MOD}/`.
- The station shows the thing to try and a sign that says what to try.
- Put the text `{ID}` in the station's source (a comment or its label key), so that `fast_add.py status` can find it.
- Record the parts on the lane's record with `python3 src/RimMandrake/rimflow/fast_add.py record {ID} --bar-id <bar id> --station <N> --station-file <path> --fix-sha <sha> --publish`. Then read the status with `python3 src/RimMandrake/rimflow/fast_add.py status {ID}`.
- For a row that has no `fast_add` field, name the row with `--offline-row` or `--live-row`.

## The fresh judge beside the game

{FRESH_JUDGE}

## When the idea is not small

- An idea is small when it is one mechanic or one change, with one new bar. It needs no new art. It changes the check of no other bar.
- A count of lines or files never decides the size.
- While you build, you may find that the idea needs new art, changes the check of another bar, or reaches into a second mod. Then stop the fast add: `python3 src/RimMandrake/rimflow/fast_add.py stop {ID} --why "<what you found, with the file or bar>" --publish`
- The stop writes the reason on the item. The stop also puts the idea, with the user's words, on `design/concepts/{MOD}/version/next_version/README.md`. The Designer takes the idea from there by the ordinary route.
- Land what you built only if it is complete and tested. Else, leave it in your clone and name it in your note on the item.

## Acceptance test

- Plant one fault in your own change with `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`. Run the offline cases and see the case for that fault fail.
- `python3 src/RimMandrake/rimflow/fast_add.py status {ID}` reads done: the offline rows pass, the live row is recorded or UNRUN with its command, the bar is on the version, the station is on the map, and the fresh reader has sealed its verdict on your fix.

## Another run may work {MOD} at this time

Two writers on one mod are expected. Do not wait for a live run on {MOD}, and do not join it.

{OTHERS}

- Stay out of the files that the live run's state file names. A work bundle's state file is `infrastructure/bundles/WB-mod-{MOD}-*.md`. `./pipe show {MOD}` lists the live runs.
- Before your last build, run `./sync`. Then build the DLL from the merged sources.
- Never merge a DLL by hand.
- If `./publish` is refused because the other run landed first, run `./sync`, build again and publish again.
- A {MOD} record can refuse your write because the other run holds the record. Then write the refusal on your item. Go on with the code and the tests. Do the paperwork of step 7 last.

## Rules that bind this job

- Follow `CLAUDE.md` §Every mod ships superb Mod Settings. Follow these `design/RimMandrake/maturation_context.md` sections: §A passing bar is an experience, never a tuning number; §A live test declares its kind; §The test is built with the item; the live tests come last; §Each mod has its own Design Version.
- When you meet a fault on the way and its fix is known, fix it in this run, test first (`CLAUDE.md` §Touching code has a cost).
- Polish the files that you change in a commit of its own. Start its subject with `polish:`.
- Never put the game in fullscreen.
- Never put the game in focus.
- Do not attempt automated live tests of pawn flight: RimBridge cannot capture an action at that high a frame rate. Leave that check to a human, at the user's walk station.
- Wait for the fresh reader of your fix beside this run. Run `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`.
- For ledger provenance of your own acts, use `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Put the sentence of this brief that orders the act in `--why`.
- Put the user's words in `--owner-said`, word for word as quoted above. You may fix typos and join the user's sentences.
- Use these skills, by path: `skills/rimworld-modding/SKILL.md`, `skills/rimworld-deploy/SKILL.md`, `skills/rimbridge/SKILL.md`, `skills/live-debugging-proof-harness/SKILL.md`, `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md`.
- Land with `./publish`, with explicit paths.
- Keep file writes and commits in separate Bash calls.
- Never run two git commands in one clone at the same time.
- Start no helper of your own. The one exception is the judge in §The fresh judge beside the game.
- Run each command in the foreground and let it finish. Never end your turn to wait for a command: nothing wakes you.
- Take every time that you write from `date` in the same command.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## How the run ends

- When `fast_add.py status {ID}` reads done, close the item with `--sha <the published sha>`. The close names the bar, the test rows, the live row or UNRUN, and the station number on the walk map.
- When the run stops because the item is not small, make the stop above. Then close the item as dropped, with the reason that the stop wrote.
- When the run is not done after a real attempt, write what is left in a note on the item. Start the note text with `LEFT OPEN:`.
- Put a dated wait (the wait line at the end of this brief) on a `LEFT OPEN:` item only for one of these: one of the user's acts (`CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest), a looser bar, a hold to lift, or a date. Make a choice between known fixes yourself.
- Make your last message a short report in plain words. Say what the player now sees, and what changes it and what does not. Give the test readings: red before, green after, and the live row or UNRUN. Say where the bar, the test rows and the walk station are, and what is not tested.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
