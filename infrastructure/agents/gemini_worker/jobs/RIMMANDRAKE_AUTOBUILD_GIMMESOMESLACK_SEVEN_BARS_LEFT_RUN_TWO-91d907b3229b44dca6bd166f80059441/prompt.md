Own the whole RimMandrake ticket RIMMANDRAKE_AUTOBUILD_GIMMESOMESLACK_SEVEN_BARS_LEFT_RUN_TWO in {clone}.
GimmeSomeSlack Stage 3: build the checks for the 6 bars not runnable, offline (launched by the Dispatch step)
Outcome check: use the evidence the item asks for.

# Offline build (Stage 3): GimmeSomeSlack 0.4.0

Written by `maturation.py brief GimmeSomeSlack` at 2026-12-06 10:10 AM PST: the mechanical half (plan design/plans/2026-11-14-maturation-pipeline-build.md, slice 4; spec §4 Stage 3).

The user, 2026-11-14 ~9 PM PST: "So can we wire up Operations/Dispatch such that they do advance on these offline builders? This was pretty inefficient and pointlessly it seems, if I'm reading correctly. As long as we don't have automated loops rejecting/cycling things, we can't get into too much trouble."

## What the exit tests refuse now

- `every_bar_has_a_check_that_runs`: 6 of 79 bars not runnable: retract_broken_wires_job, shock_floor_laid_like_floor, shock_floor_zaps_crossers, zap_reads_the_body, zap_tells_the_player, wires_lean_with_ignition_wind
- `judge_certificate`: refused: 54 of 54 bars (battery_takes_looks, break_ends_live_dead, connectivity_truth, cord_enters_pipe_device_at_corner, cord_shape_variation_probe, cord_slack_lay ...); green T_IGNITION_WIND_SWAY_OFFLINE, T_RETRACT_JOB_OFFLINE, T_SHOCK_FLOOR_OFFLINE, T_ZAP_RULE_OFFLINE; ran_on_this_build T_CONDUCTIVE_LIQUID_OFFLINE, T_CORD_ENTERS_HOLE_OFFLINE, T_CORD_ENTRY_CENSUS, T_CORD_GEOMETRY_OFFLINE, T_CORE; red_seen T_CORD_ENTERS_HOLE_OFFLINE, T_CORD_ENTRY_CENSUS, T_CORE, T_FALLEN_CURVE_OFFLINE, T_IGNITION_WIND_SWAY_OFFLINE; cord_slack_lay/T_CORE ran_on_this_build: the recorded run (2026-12-01T18:29:37Z) was on build c03adb667a2065ce6672; the test and what it reads hash to 23d8d4333d3a6beb24d4 now; cord_slack_lay/T_CORE red_seen: T_CORE: a deciding test nobody has seen fail (its red proof (2026-12-01T16:55:14Z) was of another version of src/RimMandrake/Utils/selftest_gimmesomeslack.py; it was grandfathered, then edited); cord_slack_lay/T_CORD_GEOMETRY_OFFLINE ran_on_this_build: the recorded run (2026-12-01T18:44:13Z) was on build 0f8ba2852c6da52a4b09; the test and what it reads hash to 93fb343aaecfdc91eaa4 now
- `mod_built`: mod-built NOT BUILT GimmeSomeSlack: 1 fault(s): design/concepts/GimmeSomeSlack/version/build_state.md is absent
- `walk_bars_confirmed`: bars decided in part by the user's stage-8 look and flagged not runnable: walk_scavenger_base; steward_confirms: none in the request

## A program does not yet read the mod built

The exit test `mod_built` (`python3 src/RimMandrake/rimflow/mod_built.py check GimmeSomeSlack`) reads the census page `design/concepts/GimmeSomeSlack/version/build_state.md` and the mod's existence facts; each FAULT line names its path to pass. You do not write the census: start it beside your run as `src/RimMandrake/rimflow/roles/builder.md` says (the block "The census beside the build"), then build each row it reads not built, test first.

## Bars with a deciding check that does not run (6 of 79)

- **retract_broken_wires_job** (inventory, proves at stage 6)
  - decider `T_RETRACT_JOB_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_wire_jobs_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on the gimmesomeslack tier, bridge held)`
- **shock_floor_laid_like_floor** (inventory, proves at stage 6)
  - decider `T_SHOCK_FLOOR_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_shock_floor_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on the gimmesomeslack tier, bridge held)`
- **shock_floor_zaps_crossers** (inventory, proves at stage 6)
  - decider `T_SHOCK_FLOOR_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_shock_floor_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on the gimmesomeslack tier, bridge held)`
- **zap_reads_the_body** (inventory, proves at stage 6)
  - decider `T_ZAP_RULE_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_zap_bodies_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on the gimmesomeslack tier, bridge held)`
- **zap_tells_the_player** (inventory, proves at stage 6)
  - decider `T_ZAP_RULE_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_zap_bodies_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on the gimmesomeslack tier, bridge held)`
- **wires_lean_with_ignition_wind** (inventory, proves at stage 6)
  - decider `T_IGNITION_WIND_SWAY_OFFLINE` (offline, stage 4-5) does not run today: command `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py`
  - decider `sc_ignition_wind_sway_live` (live_minimal, stage 6) does not run today: command `python3 src/RimMandrake/GimmeSomeSlack/validation_aerial.py (game up on joint GimmeSomeSlack+Ignition list, bridge held)`

Bars the user's Stage 8 walk helps decide (a hand step for the Conductor, not yours): walk_scavenger_base.

## In-game checks: 234 in the table

Each in-game check you write has its exact command. Do not run them beside your changes: they run as one pass of the landed live plan, after the build and every offline test are complete, by the standing rules below; record one UNRUN with its command only when no game could take the pass.

## The journal says

- **Waiting on:** not yet written for this stage; the steward writes it (the earlier line is in the history entry of 2026-12-06 5:11 AM PST).
- Next: (no line)

## Steward's decisions

No Conductor decisions are written for this run, so the standing default holds: build the missing checks for the bars listed above, offline, and nothing else. Do not change a bar, its wording, the Design Version or the stage. A bar that cannot get a check offline gets a live check: take a free game (`python3 src/RimMandrake/rimflow/game_lock.py query all`) and build it there, never guessed around (CLAUDE.md §The bridge is passed through one file).

## Standing rules for this build

- Offline first. The bridge, a game, a deploy and a ModsConfig change are only for the live pass, by the next rules.
- **Live tests come last: build, then offline tests, then a landed live plan, then one live pass** (the user, 2026-12-03: "These two processes shouldn't even be coupled. The build should completely finish. Then the offline tests should completely finish. Then live testing."). Never run a live test beside a change. Never fix the mod and run live again inside one pass. In order: (1) the build of every bar is complete; (2) every offline test is green; (3) the live plan is landed: `design/concepts/GimmeSomeSlack/version/live_plan.md` (its frame: `python3 src/RimMandrake/rimflow/live_plan.py draft GimmeSomeSlack`), the smallest set of dense, overlapping scenarios that decides every locked bar, never one scenario for each bar, each scenario with its PASS and FAIL readings written before the run, and `python3 src/RimMandrake/rimflow/live_plan.py check GimmeSomeSlack` reads OK; (4) the live pass, only when `python3 src/RimMandrake/rimflow/report_cards.py live-gate GimmeSomeSlack` reads OPEN (the Offline build and Blind challenge cards complete and the plan landed; `maturation.py live-row` refuses a row before that).
- **The pass.** Read `python3 src/RimMandrake/rimflow/game_lock.py query all` (ArchBig, ArchSmall) and the SteveDesktop test lane (Steve1, Steve2: `infrastructure/stevedesktop/RUNBOOK.md`). When any game is free, take it at once (the free game rule below), deploy every repo mod of its small list once (`python3 src/RimMandrake/Utils/small_list.py show GimmeSomeSlack` prints the tier and its mods; `python3 src/RimMandrake/rimflow/maturation.py game-repair GimmeSomeSlack --game <ArchBig|ArchSmall> --kind visit --purpose "<what for>"` (it deploys each repo mod of the small list that differs from the repo, Baroque Biomes included, stops the game for a DLL and starts it again; its last line is the verdict: `"state": "ok"`, or the file left unwritten and why, and then you do not run the check)), and run every scenario of the plan once, each with its exact command. Class each non-pass (the mod is wrong, the check is wrong, or the scene is wrong) and record it; the mod does not change inside the pass. After the pass, make all the repairs offline as one batch, test first; the next pass runs only the scenarios whose inputs the repairs touch.
- Record each live run, a pass or not, as the row a Stage 6 driver writes in `rows.jsonl`: `python3 src/RimMandrake/rimflow/maturation.py live-row GimmeSomeSlack --item <your item> --row <a file holding the row's JSON> --identity "$(python3 src/RimMandrake/rimflow/build_match.py identity --mod GimmeSomeSlack --tier <the tier you loaded>)"`, and land `design/concepts/GimmeSomeSlack/version/in_game/early_rows.jsonl` with your work. Stage 6 reads it as a row of its next visit, through the same outcome classes, build match and change relation, and does not run that check again while nothing it reads or exercises changes. Release the game the moment you stop.
- Record an in-game check UNRUN with its exact command (`maturation.py unrun`, which stamps who held each game) only when no game could take the pass, and name in your last note which run held each game. A busy game never blocks your exit: Stage 3 accepts UNRUN.
- The user's OWNER hold and `./pipe off game:<name>` bind; never put a game in fullscreen or in focus; stage no raid while the raid pause is on (`python3 src/RimMandrake/rimflow/raid_pause.py show`); never test a flyer's flight.
- **A fix that needs the live game takes it when it is free** (the user, 2026-11-20): there are several games, each with its own bridge holder: ArchBig (Steam's install on Archmagi), ArchSmall (its own install on Archmagi), and Steve1 and Steve2 on SteveDesktop. Take any game whose bridge is free, ours, or stale by the 45-minute rule, with `python3 src/RimMandrake/rimflow/cli.py bridge take --idle-ok --for "<what>" --seat BENCH` and `./game --idle-ok --why "<what>" up`; for ArchSmall run `eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"` first (a bare `RM_GAME_INSTANCE=b` does not reach a `python.exe` tool, which then drives ArchBig; deploy with `--instance ArchSmall`) and start it if it is down (`python3 src/RimMandrake/Utils/game_instance.py launch ArchSmall --wait`). If ArchBig is busy or held, use ArchSmall; no check needs one game rather than another. Release it the moment the work stops (`python3 src/RimMandrake/rimflow/cli.py bridge release --seat BENCH`). The user's OWNER hold, the `./bridge` override, no flyer flight, and never fullscreen or focus a game still bind. A mod does not wait a stage for a game that sits unused, and no line says "waiting for the live game": name the game and why no other game can take the work.
- The test is built with the item (the user, 2026-11-13): each missing check is watched failing where the behaviour is missing, then passing; an in-game check is written with its exact command and joins a scenario of the live plan. It runs in the live pass, and is recorded UNRUN only when no game could take the pass.
- Every offline test you add or edit that decides a bar is proven able to fail before the judge: plant a fault it must catch and run `python3 src/RimMandrake/rimflow/maturation.py red-seen GimmeSomeSlack <TEST> --patch <fault.patch>` (applied, run, reversed; recorded only when it goes red), then commit `version/evidence/red_seen.json`.
- Remake `design/concepts/GimmeSomeSlack/version/test_table.json` with the table's own maker (its `made_by` names it) and run `python3 src/RimMandrake/rimflow/maturation.py next GimmeSomeSlack`; say the count of bars not runnable before (6) and after in your last note.
- Never run `maturation.py advance`, never judge or send the mod back: the Conductor moves stages.
- One dated line in the journal's history for what you built. Every file you touch stays DIRTY until `code_review_status.py check` says CLEAN.
- Never guess a defName, field or namespace (RimSage, the def, or `measure`).
- The pipeline fixes its own defects (the user, 2026-11-15): a defect you find in the pipeline itself (its code, tools, records, tests, status page) with a clear cause and a known fix is yours: file it (its acceptance test in the body), fix it in this run, tests first, publish, and name the ticket and sha in your report. You are the fixer. When you find a fault, fix it in this run, test first. A later run knows less. Hand it on only with test-2 evidence. Test-2 evidence is one of these: your verdict must stay independent of the work; you lack the tools or the access; the fix is not known after a real attempt: name what you tried; it needs one of the user's five acts, or it changes a north-star bar (a looser bar is the Conductor's act); another live run holds the files. A large task, a long run or a full context is not evidence. A fresh session goes on from your notes. Write that evidence and what you tried on the ticket. Never work around it by hand. A mod's unbuilt bars still go through the stages. A mod fault that your run can fix, you fix in your run. Full text: `design/RimMandrake/standing_rulings.md` §The pipeline fixes its own defects.

## How a bar is shown to hold (the user, 2026-11-16)

Hunt parameter regimes and regions, not examples. A bar holds over every situation the game can produce for it, not over the scenes in the suite.

- Before you change any code, write down that whole range of situations: what the game can vary for this bar (what the thing connects to, what surrounds it, the player's settings, seeds and time), the regimes and regions those make, and what you leave out and why. Read that whole range with the bar's own check. A sweep that shows any failure is swept again densely around those failures before you conclude anything from it.
- Every check you run or write prints its worst value, its limit and how many cases it read. A pass by a hair, where one more seed or frame could flip it, is a finding to explain, not a pass to bank.
- Before you change a check or the code it reads, search the tests for every check that reads the same thing, and run them all after each change. A fix that turns one green and another red is two bars in conflict, not a bug in either.
- The tuning tripwire: the second time you nudge the same number, or when a check you had made pass fails again, stop tuning. Two bars want different things in the same place. Map where each bar holds across the range of situations you wrote down, and why; then resolve the two into one thing, or invent something that satisfies both. In every "it cannot be done" claim, tag each limit "bar" (the user's) or "our own rule" (code, habit, an earlier builder's choice), and challenge our own rules first. Relaxing a bar is never yours: it is a question to the Conductor, with the map and a picture you have looked at.
- The user's positive steps: Get inventive. Innovate; do not just tune, and do not just diagnose: provide or repair what is broken. Provide bars where they are missing: that is not cheating, it is making it harder on yourself. Create instruments to prove your diagnoses. Think outside the box: collapse classes into one or invent new ones as needed to find a way around the problem.
- Every number you add says where it comes from: a bar, or a fact you measured.
- An old check that turns red when you change something is evidence about your change: find out why. Never edit it to pass.
- You may not end with open cases. A case your own notes or report list as failing, unlaid, untested but testable offline, or unexplained is fixed; or proved unreachable by a check you land; or written as a question to the Conductor with its picture. Only what truly needs the live game or the user may stay open, each with its command or its question.
- The cheapest test that decides the bar is the test (the user, 2026-11-23; standing_rulings.md §The cheapest test that decides the bar). A dearer check or scene says in `cheaper_why` (its test-table entry) why a cheaper, faster, simpler test cannot decide the same bar. Write no scene that stages a raid (hostile pawns that attack by their own will) unless the mod's own function is about raiders; tag one that must with `stages_raid`. Raid tests are paused: nothing starts them, they hold no exit, and their bars stay open on the record.

- **A run that edits a deciding test records its red run before it closes:** `python3 src/RimMandrake/rimflow/maturation.py red-seen <Mod> <test id> --patch <the planted fault's patch>`, for each decider in a file you changed (one edit to a shared test file invalidates every decider in it). A certificate refuses an edited decider with no recorded red run, and the mod waits until one is recorded.

**The offline model (the user, 2026-11-16 and 2026-11-17).** Hunt parameter regimes and regions, not examples.
- Keep the mod's decision logic runnable offline, on real game code wherever it runs. Decision logic is where a thing
  goes, which way, how far, and whether it fires. Then an offline test compiles and runs the SHIPPED decision, not a
  copy of it. Verse code that needs no Unity player runs in an offline .NET test that links the game's
  `Assembly-CSharp.dll`: cell and rect geometry, seeded `Rand`, and `GenSight.LineOfSight` on a hand-built `Map` with
  hand-made walls. Calls into Unity's engine, `ThingMaker`, a def's constructor, loaded defs and `Find.*` do not run
  there, so keep those at the edge of the decision. The Explosive Knockback rescue (2026-11-17) moved the throw decision into `RM_KnockbackPlan.cs`. It
  then read an enumerated map of lanes with the bars' own checks.
- Before any fix or tuning, build what lets you SEE the problem: a generator of the situations the mod can be in, read
  by the same checks the bars use. On Gimme Some Slack, the generator varied what the cord comes from, run length,
  last turn, walls, settings and look. The generator was about 300 lines and one run. Every mod can have one. The mathematics is
  optional.
- Declare that range of situations: what it varies, how many cases it makes, what it leaves out and why. The range is
  never "every case". Name the dimensions that it does not cover. Keep the mod's existing scenes, and the cases that
  used to fail, as separate challenge cases beside it.
- Keep the work in proportion. A mod with no decision logic (defs and art only) builds no generator. It says so in one
  line in your last note.

**The fresh judge beside the game** (the user, 2026-12-01: *"That's perfectly valid so long as the new judge doesn't
consort with the builder until after the user's decision. This seems like a way faster way to go."*).
- When you hold a game with a scene staged, and your work has a thing in it to judge (a look, a behaviour, the
  experience of a bar), start a fresh judge now: a run that did not make the work. Do not reload the game. Do not stage
  the scene again.
- `judge_beside.py` gives the fresh judge the captures, the state reads and the bar. The program reads the committed
  scene contract. Give it not your reasoning, your theory or your verdict. Send it nothing more, and answer nothing,
  before it writes its decision.
- The judge decides PASS or REFUSED for each thing, and quotes the bar for each refusal. A judge refuses flaws, not
  polish: polish is one line in its record and blocks nothing (`standing_rulings.md` §The judge refuses flaws, not
  polish).
- After its decision, a judge that refused may ask you questions, find the fix and make it in the same game, test
  first. Or you make the fix that it names, test first.
- A new fresh judge checks each repair, on the same condition: it gets the new captures, the state reads and the bar,
  and has no exchange with you or with an earlier judge before its decision.
- The stop level: for a mod, the judge loop repeats via forks until a judge passes, stopping only on a circle (a fix
  breaks an earlier fix, the same fault key returns, or two line items alternate on a shared file) or a real stop
  (`judge_beside.py`). For pipeline code, one inspection then one check of each repair (never a third look). What
  stops on a circle goes to the Conductor with the record of rounds.
- You keep the game for the whole of this. Release it when the last judge has decided.
- Write each decision on the row that it judged (`observed`, with the path of the judge's record). The decision is
  evidence for your run. The decision replaces no stage. These blind boundaries stay as they are, each run started fresh: the
  one blind round of a version (Stages 4 and 5), the fresh reader of a code fix, the examiner, the challenger and the
  coverage judge. A resume never crosses them.
- How to start the judge without leaving the game:
  - Run `python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> live_game --sha <published commit> --scene <name>`
    in the foreground after staging. Use the name in `version/judge_look_scenes.json`. The program reads the game you
    hold, takes the evidence, and returns the sealed verdict. Publish `version/judge_looks/verdicts.jsonl` with the
    row that cites it. A scene with no readable contract has no program verdict.
  - The tick starts the Stages 4 and 5 look when the offline certificate passes. Keep working on the other open
    cards. If nothing else is ready, use `report_cards.py wait --mod <Mod>` in the foreground. An exit of 7 means a stop
    order reached you. Read it, record your state, and release the game after the act in hand. An exit of 5 means the
    Dispatch tick waits on your run (its line says why, often a red certificate that only you repair): do that work,
    then wait again.
  - A builder-repaired check's row names `builder_repaired`, `repair_commit`, and the `repair` red and green
    readings with their commands and exit codes. Once the row is published, request a `repaired_check` look on that
    repair commit and publish its verdict. The in-game card reads that look with the row.
  - An in-flight stage-path brief that already uses `rm-judge` keeps its Agent tool route with the same blind boundary.

## A stage is a report card: your run goes on across the cards

- Each stage before the user's walk is a report card: Offline build, Blind challenge, In-game acceptance, Walk brief. A program reads whether a card is complete (`python3 src/RimMandrake/rimflow/report_cards.py show GimmeSomeSlack`) and the tick writes the completion itself. A complete card is not a reason to end your run.
- When the Offline build card is complete, go on to the next open card that you can work: the tick starts the blind judge beside you; meanwhile write the live plan (`design/concepts/GimmeSomeSlack/version/live_plan.md`, `python3 src/RimMandrake/rimflow/live_plan.py draft GimmeSomeSlack`): the smallest set of dense scenarios that decides every locked bar, each with its PASS and FAIL readings written before the run. Land it. No live test runs before the Offline build and Blind challenge cards read complete and the plan is landed: `python3 src/RimMandrake/rimflow/report_cards.py live-gate GimmeSomeSlack` reads OPEN. Then take a free game by name and run the plan as one pass, with no change to the mod inside it, each run recorded with `maturation.py live-row`; make the repairs offline as one batch after the pass, and run again only the scenarios they touch. End when every card before the user's walk reads complete, when nothing is left but the user's acts, or at a real stop.
- A full context is not a stop. At the first natural boundary after 400,000 tokens, record your game state in `session.checkpoint` (game, deployed build, staged scene save), write your state file, note `state saved, restart me`, and end the session. Your unit starts a fresh segment in the same clone and under the same game lock. The new segment reconciles first and re-measures nothing that already stands.
- While waiting for a look or a free game, use a foreground wait (`report_cards.py wait --mod GimmeSomeSlack`) that returns within 50 minutes with `still waiting` so your prompt cache stays warm. Its exit 5 means the Dispatch tick waits on your run (its line says why, often a red certificate that only you repair): do that work, then wait again.
- A real stop reaches you as a STOP ORDER at your next turn (the user's hold, a `pipe off`, or another real stop). Finish the act in hand, write your state, release the game, and end. A run that records two more acts after its order is cut from outside, and only the act in flight is lost.
- Write a `PROGRESS:` note after each act. The tick reads your run each hour; an hour with the same open line items and no recorded act is a line for the Conductor, never a stop.


Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
