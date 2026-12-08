# Brief: a fast add on {MOD} {VERSION}: {IDEA}

You are a detached worker of the Conductor. The Conductor speaks with the user's authority
(`CLAUDE.md` §The Conductor speaks with the user's authority). Your item is `{ID}`. Claim the item first. Read it with
`python3 src/RimMandrake/rimflow/cli.py show {ID}`.

Your item is a fast add (`design/RimMandrake/standing_rulings.md` §A fast add takes one small idea of his to the game).
A fast add takes one small idea of the user's to a tested change in {MOD}. The change adds one bar on the locked current
version and one station on the user's walk. {MOD} stays at its stage ({STAGE}). The idea does not pass through the Designer, the blind
challenge cycles or the coverage judge. The lane's record of this fast add is
`infrastructure/state/fast_adds/{ID}.json`; `python3 src/RimMandrake/rimflow/fast_add.py status {ID}` reads its five
parts.

## the user's words, {SAID_AT}

{SAID_BLOCK}

## The design (the Conductor's, for you to build)

{DESIGN}

- **The bar:** "{BAR}"
- **The pass or fail test:** {TEST}
- Read each name from the game's own code and defs (the `mcp__rimsage__*` tools when your session has them, else the
  def dump `observed/inventory/DefDump_OFFICIAL/` and the game's assemblies). Do not guess a defName, field or method.
- The mechanic has a plain on/off switch in {MOD}'s Mod Settings, default on, with no biome in it. A number that is the
  experience is a Mod Setting with a label; its default is the design's default (`CLAUDE.md` §Every mod ships superb
  Mod Settings). A toggle that acts only on a newly generated map says so in its label.
- No biome in it: the mechanic works by its physical conditions, wherever they hold (`CLAUDE.md` §A mechanic works by
  its physical conditions).
- Use a sound, a letter style and art that the base game or {MOD} already ships. New art means the idea is not small
  (the section below).

## The job

1. Find the one place in {MOD}'s code where the thing that the idea changes starts. Put the change there, so that every
   path to that thing passes it.
2. Tests first. Write the offline cases beside {MOD}'s other self-test cases, and see each case fail on the present
   code. Record the red run (`python3 src/RimMandrake/rimflow/maturation.py red-seen "{MOD}" "<test id>" --patch
   "<the planted fault>"` when the test decides the bar).
3. Build the mechanic, its Mod Settings (the switch and each tuning number, with labels), and its text.
4. Build the mod. For a mod with C# source: `python3 src/RimMandrake/Utils/winbuild.py {MOD}`. Commit the DLL with its
   `.srchash`.
5. The live test, kind A (one valid run decides) unless the scene carries the evidence for kind B (`CLAUDE.md` §A live
   test declares its kind). Write the scene on the scene library (`python3 src/RimMandrake/Utils/scene.py help`).
   State the scene's contract before its first run: claim, entry point, valid opportunity, success, forbidden effects,
   end. Read the outcome by state, not by a picture. The scene stages no raid unless the idea itself is about raiders.
6. Run the live test only after steps 1 to 4 are complete: the change is built and its offline cases pass. Before the
   run, the scene joins {MOD}'s live plan (`design/concepts/{MOD}/version/live_plan.md`): add it to the scenario
   that stages the same place, or add one scenario row with its bar, its PASS and FAIL readings and its check id, and
   land the page. Add the scene's row to the test table first (step 7). Then run the live test on a free game, once;
   do not change the mod inside the run. Read `python3 src/RimMandrake/rimflow/game_lock.py query all` first. Never take
   a game that the user's OWNER hold or `./pipe off game:<name>` guards. Deploy {MOD}'s small list
   (`{SMALL_LIST}`). The scene must PASS on the build and FAIL on a planted fault (the switch off) in the same sitting.
   Record the run with `python3 src/RimMandrake/rimflow/maturation.py live-row {MOD} --item {ID} --row <file>`. If no
   game can take the test before you end, record the row UNRUN with its command (`maturation.py unrun {MOD} --item
   {ID} --check <the row id> ...`), and name the game that you tried and why it could not take the test.
   While you hold the game with the scene staged, a fresh judge judges the scene beside you (the section below).
7. Make the idea a current {MOD} {VERSION} item:
   - Add the bar to `design/concepts/{MOD}/version/bars.md`, word for word as "The bar" in §The design, with a bar id
     of your choice. The
     bar holds no number (`python3 src/RimMandrake/rimflow/bar_rule.py`). Add the id to the locked version with
     `python3 src/RimMandrake/rimflow/maturation.py lock-bars {MOD} --by <your seat, as your claim line names it> --add <bar id> --source {SOURCE}
     --why "fast add {ID}"` (it writes `version/locked_bars.json`). Then re-pin the Designer's record for the changed
     locked version: `python3 src/RimMandrake/rimflow/designer_stage.py repin design/concepts/{MOD} --source
     {SOURCE}@<the commit that added the bar> --why "fast add {ID}"`. {PROVENANCE_LINE}
   - Add the rows of your offline cases and your live scene to `design/concepts/{MOD}/version/test_table.json`. Put
     `"fast_add": "{ID}"` on each row. Put `cheaper_why` on the live row. Make the bar's row name its deciding rows.
     Each row's `reads` and `exercises` name the files it reads, a C# file by its parts (`F.cs::Type,member`), never a
     whole folder or `*` (`design/specs/2026-12-04-tests-name-their-part/boundary.md`).
   - Add one station for the user's walk at the END of {MOD}'s walk map, so that no station number moves. Use the tool that
     already builds that walk map (find it from `design/concepts/{MOD}/version/walk_brief/` and the review map source
     under `src/RimMandrake/{MOD}/`). The station shows the thing to try and a sign that says what to try. Put the
     text `{ID}` in the station's source (a comment or its label key), so that `fast_add.py status` can find it.
8. Record the parts on the lane's record, then read the status:
   `python3 src/RimMandrake/rimflow/fast_add.py record {ID} --bar-id <bar id> --station <N> --station-file <path>
   --fix-sha <sha> --publish`, then `python3 src/RimMandrake/rimflow/fast_add.py status {ID}`. `--offline-row` and
   `--live-row` name a row that has no `fast_add` field.

## The fresh judge beside the game

{FRESH_JUDGE}

## When the idea is not small

An idea is small when it is one mechanic or one change, with one new bar, and it needs no new art and changes the check
of no other bar. You can find in the build that the idea needs new art, changes the check of another bar, or reaches
into a second mod. Then stop the fast add:

`python3 src/RimMandrake/rimflow/fast_add.py stop {ID} --why "<what you found, with the file or bar>" --publish`

The stop writes the reason on the ticket. The stop also puts the idea, with the user's words, on
`design/concepts/{MOD}/version/next_version/README.md`. The Designer takes the idea from there by the ordinary route. Land what you built only if it is complete and tested; else leave it
in your clone and name it in your note. A count of lines or files never decides the size.

## Acceptance test

- The offline cases of step 2: red on the present code, green after the change.
- The live scene of step 5: PASS on the built mod, and FAIL on a planted fault (the switch off), in the same sitting;
  or UNRUN with its command when no game could take it.
- `bar_rule.py` accepts the new bar.
- Plant one fault in your own change and see its case go red
  (`~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`).
- `python3 src/RimMandrake/rimflow/fast_add.py status {ID}` reads done: the offline rows pass, the live row is
  recorded or UNRUN with its command, the bar is on the version, the station is on the map, and the fresh reader
  has sealed its verdict on your fix (`fresh_reader.py read --fix <sha> <path>...`, §Rules that bind this job).

## Another run may work {MOD} at this time

Two writers on one mod are expected. You do not wait for a live run on {MOD}, and you do not join it.

{OTHERS}

- Stay out of the files that the live run's state file names (a work bundle's state file is
  `infrastructure/bundles/WB-mod-{MOD}-*.md`; `./pipe show {MOD}` lists the live runs).
- Run `./sync` before your last build.
- Build the DLL from the merged sources. Never merge a DLL by hand. If `./publish` is refused because the other run
  landed first, run `./sync`, build again and publish again.
- A {MOD} record can refuse your write because the other run holds the record. Then write the refusal on your item, and
  go on with the code and the tests. Do the paperwork of step 7 last.

## Rules that bind this job

- `CLAUDE.md` §Every mod ships superb Mod Settings; §A passing bar is an experience, never a tuning number; §A live
  test declares its kind; §The test is built with the item; the live tests come last; §Each mod has its own Design Version.
- `CLAUDE.md` §Touching code has a cost: a fault that you meet on the way, you fix in this run, test first, when its
  fix is known. Do the polish of the files that you change, in a commit of its own with a subject that starts `polish:`.
- Never put the game in fullscreen or in focus. Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human.
- Wait for the fresh reader of your fix beside this run. Run
  `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`.
- Ledger provenance: `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` for your own acts, with the sentence of
  this brief that orders the act in `--why`. The user's words go in `--owner-said`, word for word as quoted above.
- Skills, by path: `skills/rimworld-modding/SKILL.md`, `skills/rimworld-deploy/SKILL.md`, `skills/rimbridge/SKILL.md`,
  `skills/live-debugging-proof-harness/SKILL.md`, `skills/using-rimflow/SKILL.md`,
  `skills/clone-landing-commits/SKILL.md`.
- Land with `./publish`, explicit paths. Keep file writes and commits in separate Bash calls. Never run two git
  commands in one clone at the same time.
- You start no helper of your own, except the fresh judge beside the game (the section above). You never put a command in the background, and you never end your turn to wait
  for one: nothing wakes you. Run each command in the foreground and let it finish.
- Take every time that you write from `date` in the same command.

## How the run ends

- Done: `fast_add.py status {ID}` reads done. Close the item with `--sha <the published sha>`. The close names the
  bar, the test rows, the live row or UNRUN, and the station number on the walk map.
- Stopped as not small: the stop above, then close the item as dropped with the reason that the stop wrote.
- Not done after a real attempt: write what is left on the item, in a note whose text starts `LEFT OPEN:` (the end of
  this brief). Put a dated wait (the wait line at the end of this brief) only for one of these: one of the user's five acts,
  a looser bar, a hold to lift or a date. A choice between known fixes is yours.
- Your last message is a short report in plain words: what the player now sees, what changes it and what does not, the
  test readings (red before, green after; the live row or UNRUN), where the bar, the test rows and the walk station
  are, and what is not tested.
