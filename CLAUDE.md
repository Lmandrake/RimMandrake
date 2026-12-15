# RimMandrake: a RimWorld 1.7 mod project (a Jawa scavenger clan on a desert world)
- In any document of this project, a term marked ᴸ is a precision term defined in `LEXICON.md` (and the fleet tier it inherits).
- Put only rules and pointers in this file, in Simplified Technical English, with no provenance (full text: `design/RimMandrake/standing_rulings.md` §The root CLAUDE.md holds rule lines and pointers only).

## Read these first

- Read `PURPOSE.md` for what this repo is: an experimental agent software factory whose product is a game.
- Read `infrastructure/agents/CHARTER.md` for the process rulebook (including the Principle of Impactful Evidence and §A test is as strict as the harm it guards).
- Read your own window file; the Conductorᴸ reads `infrastructure/agents/CONDUCTOR.md`.
- Read `infrastructure/GAME_STATE_WORKFLOW.md` for the game cycle.
- Read `infrastructure/agents/Agent_Policy.md` for this repo's model ladder (held only there; never restate it).
- Before you design or judge, read `GUIDING_PRINCIPLES.md`, which states what is always true of the game.

## Where the full text lives

| topic | full text |
|---|---|
| biome, roster, sea and naming-tier rulings | `design/RimMandrake/biome_rulings.md` |
| who decides: Conductor authority, the six acts, delegated classes, cards, Evidence-for-Ask, ledger authority fields, judge protocol, daily digest | `design/RimMandrake/delegation_policy.md` |
| north star, LLM transport, pits, git, code review, art, bridge, savegame options, pipeline, judges, spend, tests | `design/RimMandrake/standing_rulings.md` |
| measurements and the user's quoted words | `design/RimMandrake/CLAUDE.history.md` |
| instruments that return a confident wrong number | `infrastructure/state/facts/instrument_traps.md` |
| tools with surprising side effects | `infrastructure/state/facts/tool_traps.md` |
| creature flight (stat, race flags, flip-book) | `skills/rimworld-modding/references/flight.md` |
| ticking, `MayRequire`, csproj, patch behaviour | `skills/rimworld-modding/references/project-engine-facts.md` |

## Always

These rules apply in every session, whatever the work.

### Every DLC is assumed

- Assume all five RimWorld expansions are always present in design, shipping, and every test mod list. Full text: `design/RimMandrake/standing_rulings.md` §Every DLC is assumed.

### Builds run in the Maturation Pipeline

- Run builds in the Maturation Pipelineᴸ (`design/specs/2026-11-13-maturation-pipeline.md`), helpers via `detached_helper.py`, and ops alarms via Operationsᴸ; older pipelines are retired (`selftest_retired_era_gone.py`, `selftest_retired_word_gone.py`).
- Send the formal design pass of commissioned work, a concept that the pipeline will build, to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`). Send other design work by `infrastructure/agents/Agent_Policy.md`.
- Full text: `design/RimMandrake/standing_rulings.md` §The pipelines before the Maturation Pipeline are retired.

### Facts you cannot guess

- Read live deploy paths, `ModsConfig.xml`, disposable non-canonical saves, `game_defs.in_game`, `measure`, engine traps, and dump currency before acting. Full text: `design/RimMandrake/standing_rulings.md` §Facts you cannot guess and §Nobody plays during development.

### Queue items are NAMED, not numbered

- Name new items `RIMMANDRAKE_<VERB>_<INTENTION>_<TWIST>` (`rimflow namecheck`). Keep legacy `RIMMASTER_*` and coded ids valid. Full text: `infrastructure/agents/CHARTER.md` §Queue and `design/RimMandrake/ticket_naming_2026-10-10.md`.

### Known work is done directly; the pipeline is for what must be found out

- Put known work on the direct line and record it in the same sitting; file tickets only for set-down work (`design/RimMandrake/standing_rulings.md` §Touching code has a cost).
- Before the line of a known job that changes code closes, a run that did not make the change reads the changed files once (`fresh_reader.py read --fix <sha> <path>...`); jobs changing only text, data, art or records close with no read.
- Full text: `infrastructure/agents/CHARTER.md` §Known work is done directly; the pipeline is for what must be found out.

### Mods keep their own state; all other work goes in the one list

- Keep a mod's open work in its mod folder, all other owed work in the rimflow ledger (worked by the Workshop Pipeline), and undesigned ideas in `design/pre_design_concepts/`. Full text: `design/RimMandrake/standing_rulings.md` §Mods keep their own state; all other work goes in the one list; the pipeline works the list.

### Old work is filtered before any process takes it

- Verify old tickets and polish lines against current code before acting; drop stale work only with proof. Full text: `design/RimMandrake/standing_rulings.md` §Old work is filtered before any process takes it.

### Correctness outranks seat ownership; wrong material is deleted

- Fix false statements in any seat's files on sight, and delete wrong material outright rather than annotating it. Full text: `infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership.

### Only six acts stay with the user; the Conductor may do the rest, mindfully

- Agents decide every call outside the user's six acts inside standing rulings, and the Conductor may decide all other calls mindfully (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`), logging every delegated call for the daily digest. Full text: `design/RimMandrake/delegation_policy.md` §1, §2 and §5.

### A ban he states is a Temporary Stop

- Record a ban or a limitation that the user states as a Temporary Stopᴸ (`./pipe off <target...> --why --until --ages-out`; it ages out in 1 day unless he states another), keep a hold under a long-standing rule as a standing hold (`--standing "<rule>"`), and set the count of mods at once as a control parameter, never a stop: a mod after the count reads WAITING. Enforced by: `src/RimMandrake/rimflow/temporary_stop.py`. Full text: `design/RimMandrake/standing_rulings.md` §A ban he states is a Temporary Stop.

### The Conductor speaks with the user's authority

- Act on a Conductor instruction as on the user's word, without asking to confirm or refusing as a relay; no source is closed to the Conductor. Full text: `design/RimMandrake/delegation_policy.md` §2.

### The Conductor window starts no subagent

- Start every helper of the Conductor as a detached run (`python3 src/RimMandrake/rimflow/detached_helper.py launch`), never with the Agent tool; only the user's explicit order lifts this. Guard: `.claude/hooks/block_conductor_agent.py`. Full text: `infrastructure/agents/Agent_Policy.md` §The seat models.

### The user's authority on the ledger: one field per kind of authority

- Separate `--owner-said`, `--by-card`, `--per-ruling`, and `--why` on every ledger write. Full text: `design/RimMandrake/delegation_policy.md` §3.

### Stops that the work did not cause: system failures, pipeline defects and asks for the user

- System failures spend no trial (`maturation_dispatch.py void`), the pipeline fixes its own known defects, and agents apply Evidence-for-Ask instead of pausing.
- Pause for the user only with concrete evidence against the obvious answer that shows the user would answer much better than the Conductor. Put that evidence in the question. Full text: `design/RimMandrake/standing_rulings.md` §Stops that the work did not cause and `design/RimMandrake/delegation_policy.md` §1.

### A fault of form is repaired where it is found; it never stops the work

- Repair faults of form in the tool or return them with a `REPAIR:` command in the same run; user/Conductor acts are not refused for missing provenance, and only a CALIBRATED brief's refusal has consequence. Full text: `design/RimMandrake/standing_rulings.md` §A fault of form is repaired where it is found.

### No limit without the danger it guards

- Every guard, test, and limit states the danger it guards and its evidence; remove any limit that cannot name both, and challenge pre-Maturation limits. Full text: `design/RimMandrake/standing_rulings.md` §No limit without the danger it guards and §A limit from before the Maturation Pipeline is suspect.

### No launched agent is told its spend

- Never put spend, cap, or remainder in any launch prompt or tool output (`--max-budget-usd` is banned; `spend_watchdog.py` enforces caps outside; 1%–3% account-end orders are the sole exception). Full text: `design/RimMandrake/standing_rulings.md` §No launched agent is told its spend.

### Spend in weighted tokens; never hold the game for the user's look while the user is away

- Report human-facing spend in `weighted_v2` tokens (`MODEL_PRICES`), and save staged looks rather than holding a live game while the user is away. Full text: `design/RimMandrake/standing_rulings.md` §Spend in weighted tokens.

### Account and capacity budget

- Obey the single account plan in `./acct plan` without hand-stopping runs at the warning line. Full text: `design/RimMandrake/standing_rulings.md` §Account and capacity budget.

### Any provider can do any pipeline job

- Build every pipeline component and joint so Claude, Codex, and Gemini can run it under `./acct`, recording any evidence-backed provider reservation where enforced. A ticket's `provider` field is the user's order only with the user's words (`--owner-said`, `--by-card`). The router leaves a `provider` field without the user's words when that provider has a measured meter with no room above its line and its reset is more than 24 hours away. Full text: `design/RimMandrake/standing_rulings.md` §Any provider can do any pipeline job.

### A record that a pipeline component writes stands alone

- Write every component record to stand alone with fixed template values (`guiding_prose.py`). Full text: `design/RimMandrake/standing_rulings.md` §A record that a pipeline component writes stands alone.

### One Codex door

- Route all Codex work through Dispatch (`gpt_door.py` on `~/.codex`) and obey Codex's leave line in `./acct plan`. Full text: `design/RimMandrake/standing_rulings.md` §One Codex door, one sign-in and §Codex leave line.

### Todoist is for to-do lists only

- Never post alarms to Todoist; send CRITICAL phone alerts only through Pushover (`src/RimMandrake/Utils/pager.py`). Full text: `design/RimMandrake/standing_rulings.md` §Todoist is for to-do lists only.

### Nothing reaches the user unread

- Review every sheet, capture, walkthrough, or report with a fresh Opus judge before showing it to the user, fixing or dropping broken items first.
- For a big sheet, one that would take the user more than a few minutes to complete, use `gpt_consult.py`.
- Full text: `design/RimMandrake/standing_rulings.md` §Nothing reaches the owner unread.

### An operational item is done only when it is running

- Close operational items only with a verified live promise (`--live`), rechecked continuously by `rm-deadman` (`deadman_check.py`). Full text: `design/RimMandrake/parallel_review_2026-10-31/folded_into_operations.md`.

### Git

- Work in your seat or helper clone (never `D:\Luke\dev\RimMandrake`, never worktrees), land with `./publish` in a separate Bash call, and commit mod DLLs with `.srchash`. Full text: `infrastructure/agents/CHARTER.md` §Git and `design/RimMandrake/standing_rulings.md` §Git.

### What is where

```
src/                    mods, defs, C#, art            built by helpers the Conductor launches
design/                 campaign specs (Utinni)        the user's, via the Conductor
skills/                 tooling + how-to               curated in fresh-context passes
infrastructure/state/   ledger, items, facts/, V1.md   written only through rimflow
  items/<ID>.md         LIVE item prose only — this glob is the live set
  items/closed/         prose of done/dropped/superseded items (moved on close)
  handoffs/             reboot handoffs — NOT queue items, never greppable queue state
Transient/              output to LOOK AT, then bin    UNTRACKED (pins only)
```

#### Transient

- If a person reads the output once, put it in `Transient/`; if anyone reads it later, commit it outside `Transient/`.
- A Transient file lives about 14 days; never keep the only copy there, and never cite a Transient file from a committed doc.
- `Transient/` is untracked (only `*.decisions.json` stays tracked); pin any other file with `python3 src/RimMandrake/Utils/transient_pin.py add <path>`.

#### Art

- Judge art against `design/RimStarWars/canon_references/` via a second judge agent (`art_judge_brief.md`), install only via `art install`, check `artpipe_state.py find` before queuing, and show canon beside every creature review sheet. Full text: `design/RimMandrake/standing_rulings.md` §What is where, §Art runs on its own schedule, §Any slot may be queued for a redraw, §Check for existing regenerated art, and §Canon stands beside every creature picture he judges.

#### Options the user must LOOK at ship as a savegame

- Ship visual options on one labelled savegame map with a grid key and START/AFTER twins until the look finishes. Full text: `design/RimMandrake/standing_rulings.md` §Options he must LOOK at ship as a savegame.

### Tools

```
python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod <name>   dry run; --apply writes
python3 src/RimMandrake/Utils/winbuild.py <Mod|csproj>           C# build, staged on D:\ClaudeWork\rimmandrake\build
./mirror sync | status                              D:\…\RimMandrake as a writer-free origin/main export
python3 src/RimMandrake/Utils/gpt_consult.py "q" -f <file>...  ask GPT via the one Codex door (Dispatch); files inlined
./pipe show|why|log|off|on|stop|void|grant ...     command the pipeline in one line (control.py; standing_rulings.md §One control store and pipe)
python3 src/RimMandrake/Utils/scene.py help         write a live test on the scene library (ten names; `help <name>`)
python3 src/RimMandrake/Utils/refresh.py            what went stale since the mod list changed (changes nothing);
                                                    --offline rebuilds what needs no game load
~/dev/MandrakeWorkflows/skills/measuring-large-artifacts/bin/measure count <DefType>   one line; never a bare number;
                                                    `measure` is not on PATH
python3 skills/rimworld-modding/scripts/validate_patch.py <path> --defs ...
./src/RimMandrake/Utils/show.sh <path>              open it in Explorer, in front
python3 src/RimMandrake/Utils/open_front.py <path|url>   open a picture or page for the user IN FRONT (never a bare
                                                    Start-Process: from WSL it opens behind the user's windows)
./game --said "<the user's words>" up|down|loading  the moment the user says it; bare ./game measures
./game --idle-ok --why "<your reason>" down|loading|up   a reboot is yours to call; do not ask. ./game --idle-ok takes the bridge;
                                                    release it after (rimflow bridge release --mine).
./bridge [conductor|free]                           the user's override; bare ./bridge says who has it
python3 src/RimMandrake/rimflow/game_lock.py query  who drives each game (claim|release|run): the one record
rimflow …                                           the ledger: file/claim/close/drop/verify
rimflow pilot [<ID>]                                Test Pilot: 3 non-pass runs in a row or live-only defect → launch an rm-testpilot detached run
python3 src/RimMandrake/Utils/run_selftests.py --only <tests>   before a commit: only the tests for what you changed;
                                                     the nightly checks FINISHED mods only (`nightly_scope.py show`);
                                                     pipeline tests run at ./publish (pipeline_tests.d/)
python3 src/RimMandrake/Utils/system_screenshot.py <out.bmp>   OS desktop capture; always allowed, do not ask
python3 src/RimMandrake/Utils/system_click.py <x> <y>          OS-level click for dialogs a
                                                     bridge call can't reach
```

### Never send the user to a computer you can reach yourself

- Reach the other machine over Tailscale.

### Skills

- Read the skill roster in `skills/README.md` (core skills: `rimworld-modding`, `rimworld-deploy`, `rimworld-load-round`, `rimbridge`, `efficient-subagents`, `generating-rimworld-sprites`, `clone-landing-commits`), file lessons via `python3 src/RimMandrake/Utils/lessons.py add "…"`, and edit skills only in a fresh-context curation session (`infrastructure/agents/CHARTER.md` §Rules and lessons).

## When you design content: biomes, creatures, rosters, mechanics and names

### There is no worldgen feature, in any version

- Never build programmatic worldgen or alternative planets; ship one hand-authored, frozen world savegame. Full text: `design/RimMandrake/standing_rulings.md` §There is no worldgen feature, in any version.

### A biome with zero tiles is not a defect

- The planet is painted once at the end, so zero tiles on our BiomeDefs is expected and `ASHKARR_WORLDMAP_tiles.csv` is an export record, not the live planet. Full text: `design/RimMandrake/biome_rulings.md` §A BIOME WITH ZERO TILES IS NOT A DEFECT.

### Biome mods on holdᴸ; Pyrelandsᴸ is the only biome mod that advances

- Check held mods in the control store (`mod_owner_hold.py show` / `./pipe show`); only the user or Conductor lifts a hold, while design text and art may still run. Full text: `design/RimMandrake/standing_rulings.md` §Owner hold.

### No faction work starts until the user says so; the Deep Desert Tribes mod is held

- Starting faction work stays the user's (`PyrelandsMechanics` is held with no design pass; park faction tickets with `rimflow block <ID> --kind owner`). Full text: `design/RimMandrake/standing_rulings.md` §Mod Design Versions use Semantic Versioning and `design/RimMandrake/delegation_policy.md` §2.6.

### Biomes, rosters and seas

- Follow biome, roster, sea, stone, map-maker, and five-biome-answer rulings before designing or editing any biome (`RM_` twin rosters come from `UtinniPatches/Patches/WildAnimals_<Biome>.xml`). Full text: `design/RimMandrake/biome_rulings.md`.

### Star Wars style naming is not Star Wars IP

- Place names by IP rather than flavour, and ask whether a tier category is needed before adjudicating sub-questions. Full text: `design/RimMandrake/biome_rulings.md` §"Star Wars style" naming is NOT Star Wars IP.

### In-game LLM access is the Claude Code CLI, never a hosted API key

- Shell out to `claude -p` rather than an HTTP API, obeying the two laws in `design/RimMandrake/llm_ingame_wiring_spec.md`. Full text: `design/RimMandrake/standing_rulings.md` §In-game LLM access is the Claude Code CLI, never a hosted API key.

### A pit is a superdeep cell, not a building

- Read `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` before designing or building pits. Full text: `design/RimMandrake/standing_rulings.md` §A pit is a SUPERDEEP cell, not a building.

### One Direct Sun, a pure function of geometry

- Compute sun heat purely from tile geometry with no biome heat kind or exception, and treat hot water as physics everywhere. Full text: `design/RimMandrake/standing_rulings.md` §Direct Sun — one model, a pure function of geometry and `design/RimMandrake/biome_rulings.md` §No biome-specific sun or heat.

### Shipping names are three-tier

- Follow the three shipping tiers (`RimMandrake`/`RM_`, `RimStarWars`/`RSW_`, `RimUtinni`/`RUT_`) with no rename gate (`design/NAMING_SCHEME_PLAN.md`). Full text: `design/RimMandrake/biome_rulings.md` §Shipping names are three-tier.

### A need that crosses two mods has one contract and one home

- The acting mod owns the contract and census check, the item's mod declares against it, and neither names the other's defNames. Full text: `design/RimMandrake/standing_rulings.md` §A need that crosses two mods: the acting mod owns the contract, the item's mod declares.

### A mechanic works by its physical conditions

- Build every mechanic to work by physical conditions by default, test on its home biome, and remove meaningless visible effects. Full text: `GUIDING_PRINCIPLES.md` entries 1 and 2.

### Every mod ships superb Mod Settings

- Ship a real Mod Settings screen with plain on/off switches, tuning defaults matching shipped behaviour, and graceful degradation. Full text: `design/RimMandrake/standing_rulings.md` §Every mod ships superb Mod Settings.

### If it flies in the fiction, it flies in the game

- Give touched flyers real flight (`MaxFlightTime`, directional flip-book) verified via `Pawn_FlightTracker`; live flight tests stay human-only (`design/RimMandrake/delegation_policy.md` §2.1). Full text: `design/RimMandrake/standing_rulings.md` §If it flies in the fiction, it flies in the game.

### Draw order

- More southern large pawns, buildings, and plants draw in front game-wide (`SouthDrawsFront`). Full text: `design/RimMandrake/standing_rulings.md` §Draw order.

### Aim at a playable version, and build on what already exists

- Work toward the version's promise and build on vanilla, DLC, or open-source mechanisms before inventing. Full text: `design/RimMandrake/standing_rulings.md` §Aim at a playable version, and build on what already exists.

## When you drive a live game or the bridge

### How we debug

- Debug script-first (`design/RimMandrake/debug_process.md`), keep tests in Python while adding generic C# to the bridge when Python cannot reach something, and escalate to a Test Pilot after 3 non-pass runs. Full text: `infrastructure/agents/CHARTER.md` §How we debug and `design/RimMandrake/standing_rulings.md` §What Python cannot reach goes into the bridge's C#; tests stay in Python.

### Sittings with the user keep the advanced-zoom mod

- Include the advanced-zoom mod in every sitting mod list. Full text: `design/RimMandrake/standing_rulings.md` §Sittings with the owner keep the advanced-zoom mod.

### Mod development runs on small lists

- Develop, test, and walk mods on each mod's `small_list.json` (all five expansions, advanced zoom, Character Editor) until the integration phase. Full text: `design/RimMandrake/standing_rulings.md` §Mod development runs on small lists.

### One walk may cover several mods

- Combine multiple mods ready at `his_walk` into one optional joint walk (`walk_stage.py joint`) with per-mod stations, verdicts, and build checks. Full text: `design/RimMandrake/standing_rulings.md` §One walk may cover several mods.

### There are several live games; a busy game is not a reason to wait

- Name ArchBig, ArchSmall, Steve1, Steve2, and Steve3 explicitly, send work to any free game (`game_lock.py claim --any`), queue with `game_lock.py wait` when every game is held, and never write "waiting for the live game". Full text: `design/RimMandrake/standing_rulings.md` §There are several live games; a busy game is not a reason to wait.

### A saved test map stands until a reason changes it

- Load each mod's standing save for its live tests, and rebuild or change it only for a reason of the closed list (`range_saves.py saves`). Full text: `design/RimMandrake/standing_rulings.md` §A saved test map stands until a reason changes it.

### The bridge is passed through one file

- Claim each game's bridge only through `game_lock.py` or `rimflow bridge`, obeying OWNER holds. Full text: `design/RimMandrake/standing_rulings.md` §The bridge is passed through one file.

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
- One builder run holds a mod version from its first build card until its cards are complete or the run meets a real stop: the user's hold or a `pipe off`, the account's leave line, the spend stop of the run or the stage ceiling (the spend limit of one stage), a system failure, or nothing left but the user's walk or one of the user's other five acts.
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

### Broken tests are expected

- Suspect the instrument alongside the code, attribute before rework, and repair instrument faults without penalizing the item. Full text: `design/RimMandrake/standing_rulings.md` §Broken tests are expected.

### A valid measurement stands until evidence says it does not apply

- Keep a valid measurement valid when the code changes. Set it aside only with concrete evidence that it does not apply: a contrary reading, or a named change and why that change alters the reading. A hash or key kept with a measurement is provenance only. Full text: `design/RimMandrake/standing_rulings.md` §A valid measurement stands until evidence says it does not apply.

## When you write or review code

### After a change, only the checks that the change touches run again

- At every stage and at `./publish`, re-run only the checks whose declared reads or exercises a change touches (no wildcard reads; full passes are explicit). Full text: `design/RimMandrake/standing_rulings.md` §After a change, only the checks that the change touches run again.

### Touching code has a cost; if you see it, do it

- Apply Test 1 (worth the touch) before changing code. Then Test 2: the one that sees a fault with a known fix owns it until a reading shows the fix works. A worker fixes it in its run (wrong checks and polish on changed files included), the Conductor starts one detached direct worker in the same turn, and a program fixes it or starts one worker. Never file a ticket for a known fix; a worker hands a fault on only with test-2 evidence.
- A blind judge that sees a fault fixes the fault in its run, test first, and a new blind judge validates the fix. Full text: `design/RimMandrake/standing_rulings.md` §Touching code has a cost; if you see it, do it.

### Code is clean when its promises are tested

- Review code against `CODE_REVIEW_STANDARD.md` (promises kept and tested; work that grows only as the answer needs; no redundant decider or retired code; little waiting, tokens, processor, memory and disk), by the method in `src/RimMandrake/rimflow/roles/code_review.md`.
- Code is CLEAN only when a boundary page (or a mod's locked bars) names it and every stated promise has a passing test (`code_review_status.py check`); write new pipeline pages before code, and keep Gemini scanning unread pipeline files.
- Before a run that fixes code ends, one fresh reader who did not make the fix reads the fixed files once: `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...` (start it with a limit longer than 10 minutes). A reader that also fixes runs `code_review_status.py flag <path> --why "…"`, and nobody reviews a FLAGGED file again; there is no third read.
- Code with no page reads NO PAGE, not DIRTY, and pipeline code gets its page only when someone next extends it. A one-line fix owes no page.
- A code review also reads for waste and rot (wasteful work, growth with no bound, dead code, two deciders of one fact, a requirement that is gone), each finding with a count or a measurement (`src/RimMandrake/rimflow/roles/code_review.md` §Waste and rot).
- Full text: `design/RimMandrake/standing_rulings.md` §Code is clean when its promises are tested and §A boundary page before pipeline code (Codex and GPT reviews use `src/RimMandrake/rimflow/roles/code_review.md`).

### Wrap-up is a script, never a request

- Make required wrap-up steps scripted checks rather than instructions to an agent. Full text: `design/RimMandrake/standing_rulings.md` §Wrap-up is a script, never a request.

### A prose requirement names the program that enforces it

- Give each requirement in a rule file or role text a line `Enforced by: <program>` or `Enforcement: none, <reason>`. A requirement with neither is an unenforced fault, and you repair it. `rule_enforcement.py check` refuses a new or changed one at `./publish`. Full text: `design/RimMandrake/standing_rulings.md` §A prose requirement names the program that enforces it.

### Rule prose can change without stopping a landing

- Drop tests that pin wording, headings, sections, or file sizes in `CLAUDE.md`, lessons, or skills while keeping checks for named harms. Full text: `design/RimMandrake/standing_rulings.md` §Rule prose can change without stopping a landing.

## Compact Instructions

- When this conversation is compacted, idle or not, the summary must keep the seven things below. Keep quotes word for word.
- Keep every open `NEXT:` pointerᴸ, with its item ID (`` `ID` — state; NEXT: <action> ``).
- Keep every lesson from this session that is not yet filed with `lessons.py add`.
- Keep every ruling of the user that was quoted word for word in this session, with its date.
- Keep the bridge holds and the game state. The bridge holds are who drives each game and for what, from `game_lock.py query all`.
- Keep the running detached runs: unit name, item or line, and what each one writes where. The Conductor window starts no subagent, so it keeps no subagent. A seat or worker that started subagents keeps their name or ID, task, and what each one writes where.
- Keep the uncommitted or unpushed paths.
- If nobody said **HANDOFF READY** since the last commit, write the line **HANDOFF OWED**.
- After a compaction, take each ruling's date from disk: `python3 src/RimMandrake/rimflow/owner_rulings.py --grep <words>`, or the ledger's `--owner-said`/`--by-card` events. Never take the date from the summary or from today's date.
- When a session resumes from a summary with the line HANDOFF OWED, the session writes the handoff first. If necessary, write it from the transcript on disk.
