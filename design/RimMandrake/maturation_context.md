# Maturation Pipeline context (load only when you work on the Maturation Pipeline)

- These rules were in the root `CLAUDE.md` until the user's order of 2026-12-19 stopped the Maturation Pipeline and HanSolo took over the mods. They bind any work on the Maturation Pipeline; read this file before such work.
- Enforcement: each rule below names its own program; this file adds no rule.

## Pipeline-wide rules (were under Always and live games)

### Builds run in the Maturation Pipeline

- Run builds in the Maturation Pipelineᴸ (`design/specs/2026-11-13-maturation-pipeline.md`), helpers via `detached_helper.py`, and ops alarms via Operationsᴸ; older pipelines are retired (`selftest_retired_era_gone.py`, `selftest_retired_word_gone.py`).
- Send the formal design pass of commissioned work, a concept that the pipeline will build, to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`). Send other design work by `infrastructure/agents/Agent_Policy.md`.
- Full text: `design/RimMandrake/standing_rulings.md` §The pipelines before the Maturation Pipeline are retired.

### One walk may cover several mods

- Combine multiple mods ready at `his_walk` into one optional joint walk (`walk_stage.py joint`) with per-mod stations, verdicts, and build checks. Full text: `design/RimMandrake/standing_rulings.md` §One walk may cover several mods.

### A saved test map stands until a reason changes it

- Load each mod's standing save for its live tests, and rebuild or change it only for a reason of the closed list (`range_saves.py saves`). Full text: `design/RimMandrake/standing_rulings.md` §A saved test map stands until a reason changes it.

## When you run, judge or test a mod in the pipeline

### The Conductor may assert that a passed check passes again

- With a recorded PASS of a check in this mod version, the Conductor may assert that the check passes again on the build of now, overruling the judge and the tests (`conductor_assert.py pass <Mod> --checks|--all-owed|--card blind_challenge --why "…"`). The assertion stands until a change touches what the check reads. Full text: `design/RimMandrake/standing_rulings.md` §The Conductor may assert that a passed check passes again.

### No mod runs forward on a broken pipeline

- Never advance, release a ceiling for, or launch pipeline work on a mod while an open BLOCKS pipeline ticket lies on its readiness path. Full text: `design/RimMandrake/standing_rulings.md` §No mod runs forward on a broken pipeline.

### North-star validation

- Keep `## north star` prose state-independent, fix false text and re-validate in the same sitting, and measure validation via `modcheck floor --all`. Full text: `design/RimMandrake/standing_rulings.md` §North-star validation state.

### A passing bar is an experience, never a tuning number

- State each bar as what the player sees or does, never as a tuning number or variant count (`bar_rule.py`). Full text: `design/RimMandrake/standing_rulings.md` §A passing bar is an experience, never a tuning number.
- A check that reads a quantity states the reading when the thing works and the reading when it fails, and gives PASS or FAIL only when the reading stands clearly on one side; a reading between them is UNDECIDED and a look (captures and a fresh judge) decides it (`src/RimMandrake/Utils/two_readings.py`). One bare number never decides by itself.

### The judge refuses flaws, not polish

- Judge against flaws rather than polish, closing the named hole without changing a mod just to hit a test number. Full text: `design/RimMandrake/standing_rulings.md` §The judge refuses flaws, not polish.
- A judge says NO only when the bar's own words are not met (it quotes them) or a player would notice and mind the fault; any other NO is a note that decides nothing (`refusal_grounds.py`). Full text: `design/RimMandrake/standing_rulings.md` §A judge says NO only for the bar's words or a fault a player minds.

### Each mod has its own Design Version

- Version each mod with SemVer (`MAJOR.MINOR.PATCH`), Conductor-decided Polish/version filing, reviewed next-version scope, and `mod/<Mod>/v<version>` pass tags. Full text: `design/RimMandrake/standing_rulings.md` §Mod Design Versions use Semantic Versioning.

### A fast add takes one small idea of the user's to the game

- A fast add takes one small idea of the user's for a locked mod in the Maturation Pipeline to one tested bar. The bar gets one station at the end of the mod's walk map, the game map that the user walks at the stage `his_walk`.
- Open it with `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<the user's words>" --design-file <F>` (`--dry-run` changes nothing).
- The mod does not move back a stage. The idea skips the Designer, the blind challenge and the coverage judge.
- An idea is small when it is one mechanic or change, with one new bar, no new art and no change to another bar's check. A count of lines or files never decides it. A worker that finds the idea is not small runs `fast_add.py stop`.
- `fast_add.py status <ID>` closes the ticket when five records hold: green offline cases, the live scene's run (or UNRUN with its command), the locked bar, the station and a sealed fresh read. A sealed fresh read is the sealed result of `fresh_reader.py read`, or of a `judge_beside.py` look that covers the fix.
- The user's look at the walk decides the idea.
- Full text: `design/RimMandrake/standing_rulings.md` §A fast add takes one small idea of his to the game. Page: `design/specs/2026-11-28-fast-add-lane/boundary.md`.

### Each mod version gets one blind round, on new tests only

- Run one blind round (Stages 4 and 5) for each mod version. The round challenges only the checks of the version's new or changed bars. A second round opens only on the Conductor's decision. Full text: `design/RimMandrake/standing_rulings.md` §One blind round per mod version, new tests only.

### A stage is a report card; a run does not end for a stage

- Each stage of the full pipeline is a report card with an exit check that a program reads. A complete card is not a reason to end a run, to start a new run, to read the mod again or to load the game again.
- One builder run holds a mod version from its first build card until its cards are complete or the run meets a real stop: the user's hold or a `pipe off`, the account's leave line, the spend stop of the run or the stage ceiling (the spend limit of one stage), a system failure, or nothing left but the user's walk or one of the user's other acts.
- Start each judgeᴸ as a separate context beside the run; blind-review independence stays unchanged (`design/RimMandrake/delegation_policy.md` §4).
- A thing that only a later stage can decide never holds an earlier stage back (`design/RimMandrake/standing_rulings.md` §The Conductor advances past gates on evidence).
- Full text: `design/RimMandrake/standing_rulings.md` §A stage is a report card. Design: `design/specs/2026-12-01-stages-are-report-cards/design.md`.

### A small change can land after an offline check

- Land a Tweak, a change that adds zero bars, with `./tweak <Mod> -m "<change>" <edited paths…>` (`--deploy <Game>` copies the landed mod to that game). A Tweak runs only the offline checks that its changed inputs need and lands with no blind read, code included; use `./publish` for pipeline files.
- Full text: `design/RimMandrake/standing_rulings.md` §A small change can land after an offline check. Command and boundary: `design/specs/2026-12-01-tweak-process/`.

### A version heavy in visuals or UI offers the user an early look

- Mark visual/UI-heavy versions for an optional early-look save (`early_look.py`); named faults start same-day batch fixes and hold the next counted pass until resolved. Full text: `design/RimMandrake/standing_rulings.md` §The opportunistic early look.

### The test is built with the item; the live tests come last

- The run that builds an item writes its offline selftest and the PASS and FAIL readings of its bar for the live plan.
- Take a mod version through four steps, each only after the step before it is complete: the build; the offline tests, all green; the live plan (`design/concepts/<Mod>/version/live_plan.md`, `live_plan.py draft|check <Mod>`), landed; the live pass on `small_list.json`, recorded with `maturation.py live-row`. When no game can take the pass, record each scenario UNRUN with its command (`maturation.py unrun`).
- `report_cards.py live-gate <Mod>` reads OPEN only when the Offline build and Blind challenge cards are complete and the landed live plan decides every locked bar.
- Full text: `design/RimMandrake/standing_rulings.md` §The test is built with the item.

### A fresh judge may judge beside the live game

- A run that holds a game with a scene staged starts a fresh judge then, through `judge_beside.py`, without a reload or a second staging; the judge gets the captures, the state reads and the bar, and nothing of the builder's reasoning before its decision. The builder keeps the game until the last judge has decided.
- Full text: `design/RimMandrake/standing_rulings.md` §A fresh judge beside the live game. Mechanics: `src/RimMandrake/rimflow/roles/builder.md`, the block "The fresh judge beside the game".

### Each design answers "offline simulation: yes or no, and why"

- Answer "offline simulation: yes or no, and why" in new mod designs, next-version scope proposals, and stateful pipeline boundary pages. Full text: `design/RimMandrake/standing_rulings.md` §Each design answers "offline simulation: yes or no, and why".

### A live test declares its kind

- Every live scene states its contract, declares Kind A/B/C, records one of the eight outcomes, uses Minimum Force and the cheapest deciding test (raid tests paused; season-long play is play testing, not acceptance).
- For a random-by-design result, write X in Y valid opportunities and mark `x_of_y_mark` as `needed` or `guard` before the first run. A marked shortfall decides itself, and only an unmarked shortfall escalates to the Conductor (`src/RimMandrake/rimflow/roles/designer_scene_contract.md`; `design/specs/2026-11-23-live-kinds-exit-reader/boundary.md`).
- For live-test order and Stage 6 exit counting (first pass runs every scenario once; Stage 6 exit counts each check's newest standing verdict from any visit), see `design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6.
- Full text: `design/RimMandrake/standing_rulings.md` §Live tests have three kinds, §The cheapest test that decides the bar, and §Season-long play is play testing.

### Spare capacity: finish, then strengthen, then explore

- Spend spare capacity in order—finish, strengthen, explore—stopping at a conditional pass (which never passes a mod version). Full text: `design/RimMandrake/standing_rulings.md` §Spare capacity.

## The Maturation Pipeline's tests are switched off

- His order 2026-12-20 7:35 PM PST (said `S20261221T033525Z-c923`): the tests of the Maturation Pipeline do not run at the publish door, the tip check or the nightly, because that code is not maintained now. The one switch is `src/RimMandrake/Utils/maturation_tests_off.json`; each skip prints a line that names it and the count. Turn it back on with `python3 src/RimMandrake/Utils/maturation_tests_off.py on` when the Maturation Pipeline is turned back on.
- Enforced by: `src/RimMandrake/Utils/selftest_maturation_tests_off.py`. Page: `design/specs/2026-12-20-maturation-tests-off/boundary.md`.
