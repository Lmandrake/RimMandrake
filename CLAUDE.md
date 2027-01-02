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

## The Maturation Pipeline is retired

- The user retired the Maturation Pipeline, the Workshop Pipeline, the nightly test run, the Guardian test lane and the Mods Now page on his word; HanSolo runs build the mods (`src/RimMandrake/rimflow/roles/conductor_cards/hansolo.md`). Never build a part of them again. Enforced by: the code is gone from main, and `src/RimMandrake/rimflow/live_retired.txt` names their hooks and units.
- To see any part of it as it stood, run `./old-pipeline` (`find WORD`, `show PATH`, `open`): it reads the git tag `old-pipeline`. Never move or delete that tag.

## Where the full text lives

| topic | full text |
|---|---|
| biome, roster, sea and naming-tier rulings | `design/RimMandrake/biome_rulings.md` |
| who decides: Conductor authority, the user's acts, delegated classes, cards, Evidence-for-Ask, ledger authority fields, judge protocol, daily digest | `design/RimMandrake/delegation_policy.md` |
| north star, LLM transport, pits, git, code review, art, bridge, savegame options, pipeline, judges, spend, tests | `design/RimMandrake/standing_rulings.md` |
| which big mod each mod folder ships in, and how a part joins it | `design/MOD_CONSOLIDATION_PLAN.md`; the list is `src/big_mods.json` |
| measurements and the user's quoted words | `design/RimMandrake/CLAUDE.history.md` |
| instruments that return a confident wrong number | `infrastructure/state/facts/instrument_traps.md` |
| tools with surprising side effects | `infrastructure/state/facts/tool_traps.md` |
| creature flight (stat, race flags, flip-book) | `skills/rimworld-modding/references/flight.md` |
| ticking, `MayRequire`, csproj, patch behaviour | `skills/rimworld-modding/references/project-engine-facts.md` |

## Always

These rules apply in every session, whatever the work.

### Every DLC is assumed

- Assume all five RimWorld expansions are always present in design, shipping, and every test mod list. Full text: `design/RimMandrake/standing_rulings.md` §Every DLC is assumed.

### Facts you cannot guess

- Read live deploy paths, `ModsConfig.xml`, disposable non-canonical saves, `game_defs.in_game`, `measure`, engine traps, and dump currency before acting. Full text: `design/RimMandrake/standing_rulings.md` §Facts you cannot guess and §Nobody plays during development.

### Queue items are NAMED, not numbered

- Name new items `RIMMANDRAKE_<VERB>_<INTENTION>_<TWIST>` (`rimflow namecheck`). Keep legacy `RIMMASTER_*` and coded ids valid. Full text: `infrastructure/agents/CHARTER.md` §Queue and `design/RimMandrake/ticket_naming_2026-10-10.md`.

### Known work is done directly; the pipeline is for what must be found out

- Put known work on the direct line and record it in the same sitting; file tickets only for set-down work (`design/RimMandrake/standing_rulings.md` §Touching code has a cost).
- Before the line of a known job that changes code closes, a run that did not make the change reads the changed files once (`fresh_reader.py read --fix <sha> <path>...`); jobs changing only text, data, art or records close with no read.
- Full text: `infrastructure/agents/CHARTER.md` §Known work is done directly; the pipeline is for what must be found out.

### Mods keep their own state; all other work goes in the one list

- Keep a mod's open work in its mod folder, all other owed work in the rimflow ledger (the Conductor starts the run that works it), and undesigned ideas in `design/pre_design_concepts/`. Full text: `design/RimMandrake/standing_rulings.md` §Mods keep their own state; all other work goes in the one list.

### Ask `./lore` for a fact of the world

- Run `./lore <question or name>` for any fact of the game's world before you open a design page, and never search git history for lore. Enforced by: `.claude/hooks/block_trap_commands.py` (`history-search`).
- Write a fact of the world with `./lore fact add|replace|drop`, never on a page of `design/truestore/`: the pages are printed from the records in `design/truestore/facts/`. After a larger edit of a page, run `./lore fact adopt <page.md>`. Enforced by: `src/RimMandrake/Utils/truestore_page.py` and `selftest_lore_facts.py` at `./publish`.
- Write there only what must stay true of the world: its places, peoples, creatures, powers and story. A number or range that a setting or a balance pass can change, a mass, a count of mods, a map item, and how the engine or a mod does a thing go to the mod's folder. Enforcement: none yet, `lore_facts.py` gets the check when the user has judged the first boiled-down page (`RIMMANDRAKE_DRAFT_OF_ONE_TRUESTORE_PAGE_BOILED_DOWN_TO_WHAT`).
- Before you write that a thing is OPEN or that nobody has said it, ask `./lore` in three ways (`./lore asked <page>:<line> ...`). Enforced by: `src/RimMandrake/Utils/truestore_page.py` on the Truestore pages.

### Old work is filtered before any process takes it

- Verify old tickets and polish lines against current code before acting; drop stale work only with proof. Full text: `design/RimMandrake/standing_rulings.md` §Old work is filtered before any process takes it.

### Correctness outranks seat ownership; wrong material is deleted

- Fix false statements in any seat's files on sight, and delete wrong material outright rather than annotating it. Full text: `infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership.

### Only the user's acts stay with the user; the Conductor may do the rest, mindfully

- Agents decide every call outside the user's acts inside standing rulings, and the Conductor may decide all other calls mindfully (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`), logging every delegated call for the daily digest (`delegated_digest.py`). Full text: `design/RimMandrake/delegation_policy.md` §1, §2 and §5.

### A ban he states is a Temporary Stop

- Record a ban or a limitation that the user states as a Temporary Stopᴸ (`./pipe off <target...> --why --until --ages-out`; it ages out in 1 day unless he states another), keep a hold under a long-standing rule as a standing hold (`--standing "<rule>"`). Enforced by: `src/RimMandrake/rimflow/temporary_stop.py`. Full text: `design/RimMandrake/standing_rulings.md` §A ban he states is a Temporary Stop.

### The Conductor speaks with the user's authority

- Act on a Conductor instruction as on the user's word, without asking to confirm or refusing as a relay; no source is closed to the Conductor. Full text: `design/RimMandrake/delegation_policy.md` §2.

### The Conductor window starts no subagent

- Start every helper of the Conductor as a detached run (`python3 src/RimMandrake/rimflow/detached_helper.py launch`), never with the Agent tool; only the user's explicit order lifts this. Guard: `.claude/hooks/block_conductor_agent.py`. Full text: `infrastructure/agents/Agent_Policy.md` §The seat models.

### The user's authority on the ledger: one field per kind of authority

- Separate `--owner-said`, `--by-card`, `--per-ruling`, and `--why` on every ledger write. Full text: `design/RimMandrake/delegation_policy.md` §3.

### Stops that the work did not cause: system failures, pipeline defects and asks for the user

- System failures spend no trial (`./pipe void`), and agents apply Evidence-for-Ask instead of pausing.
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

- Build every pipeline component and joint so Claude, Codex, and Gemini can run it under `./acct`, recording any evidence-backed provider reservation where enforced. A ticket's `provider` field is the user's order only with the user's words (`--owner-said`, `--by-card`). Full text: `design/RimMandrake/standing_rulings.md` §Any provider can do any pipeline job.

### A record that a pipeline component writes stands alone

- Write every component record to stand alone with fixed template values (`guiding_prose.py`). Full text: `design/RimMandrake/standing_rulings.md` §A record that a pipeline component writes stands alone.

### One Codex door

- Route all Codex work through Dispatch (`gpt_door.py` on `~/.codex`) and obey Codex's leave line in `./acct plan`. Full text: `design/RimMandrake/standing_rulings.md` §One Codex door, one sign-in and §Codex leave line.

### Todoist is for to-do lists only

- Never post alarms to Todoist; send CRITICAL phone alerts only through Pushover (`src/RimMandrake/Utils/pager.py`). Full text: `design/RimMandrake/standing_rulings.md` §Todoist is for to-do lists only.

### Nothing reaches the user unread

- Review every sheet, capture, walkthrough, or report with a fresh Opus judge before showing it to the user, fixing or dropping broken items first.
- For a big sheet of pictures, one that would take the user more than a few minutes to complete, use `picture_judge.py`.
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
                                                    --compose <group> joins the passed parts of one big mod
python3 src/RimMandrake/Utils/winbuild.py <Mod|csproj>           C# build, staged on D:\ClaudeWork\rimmandrake\build
./mirror sync | status                              D:\…\RimMandrake as a writer-free origin/main export
python3 src/RimMandrake/Utils/gpt_consult.py "q" -f <file>...  ask an outside model: Gemini, then GPT via the one Codex door (Dispatch); files inlined
python3 src/RimMandrake/Utils/picture_judge.py "q" -i <png>...  judge pictures: Gemini, then Claude; Codex only draws
./pipe show|why|log|off|on|stop|void|settings ...  the switches, holds and settings of every run, in one line (control.py; standing_rulings.md §One control store and pipe)
./sound help                                        the sound roster: every needed SoundDef, its candidate samples, the
                                                    locked official one, publish into the mods (design/specs/2026-12-19-sound-roster/)
./lore <question or name>                           what is true now about the world of the game, his own words, other names, what is
                                                    open; finds by other names and by meaning (design/specs/2026-12-28-lore-database/)
python3 src/RimMandrake/Utils/truestore.py count     the Truestore (design/truestore/): facts workers did not find, page repairs;
                                                    `pages "<title>"` names the pages that a job gets
./old-designs find <word> | show <path>              a design page that left the live tree (git tag old-designs): history, never
                                                    the truth; what a biome is, stands on its Truestore page only (one_home.py)
python3 src/RimMandrake/Utils/scene.py help         write a live test on the scene library (ten names; `help <name>`)
python3 src/RimMandrake/Utils/refresh.py            what went stale since the mod list changed (changes nothing);
                                                    --offline rebuilds what needs no game load
bash ~/dev/MandrakeWorkflows/skills/measuring-large-artifacts/bin/measure count <DefType>   one line; never a bare number;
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
rimflow …                                           the ledger: file/claim/close/drop/verify; Guardian has no `rimflow`
                                                    command: python3 src/RimMandrake/rimflow/cli.py …
rimflow pilot [<ID>]                                Test Pilot: 3 non-pass runs in a row or live-only defect → launch an rm-testpilot detached run
python3 src/RimMandrake/Utils/run_selftests.py --only <tests>   before a commit: only the tests for what you changed;
                                                     no nightly run; the tests of rimflow and Utils run at ./publish
                                                     (pipeline_tests.d/)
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

### Faction work and every biome mod are open

- No hold stands on faction work, the Deep Desert Tribes mod (`PyrelandsMechanics`) or the biome mods Cauldron, Contagion, FeverWood, GelatinousSlime and Stillsand (the user lifted all of them); a hold or stop of the user's that is still listed by `./pipe show` binds. Full text: `design/RimMandrake/standing_rulings.md` §Owner hold.
- Enforcement: none, a pointer to the lifted rule; `./pipe show` prints every hold and stop that stands.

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

### Every interface is of one cloth: the old scope

- Give every window, page, button and settings screen of ours the look "the old scope" (amber lines of light on dark glass, in a grimy housing), and take each colour and picture from the one skin file. Full text: `design/specs/2026-12-31-jawa-interface/one_skin.md` §The law for every window of the whole game.
- Enforced by: `src/RimMandrake/Utils/interface_colour_check.py` (run by `./publish` on the changed files).

### If it flies in the fiction, it flies in the game

- Give touched flyers real flight (`MaxFlightTime`, directional flip-book) verified via `Pawn_FlightTracker`; an agent may run a live flight test, but flight is fast and hard to capture: stills show airborne state, track and speed, not animation smoothness. Full text: `design/RimMandrake/standing_rulings.md` §If it flies in the fiction, it flies in the game.

### Draw order

- Of any two objects in the game, of every kind and size, the more southern one draws in front (`SouthDrawsFront`). Full text: `design/RimMandrake/standing_rulings.md` §Draw order.

### Aim at a playable version, and build on what already exists

- Work toward the version's promise and build on vanilla, DLC, or open-source mechanisms before inventing. Full text: `design/RimMandrake/standing_rulings.md` §Aim at a playable version, and build on what already exists.

## When you drive a live game or the bridge

### How we debug

- Debug script-first (`design/RimMandrake/debug_process.md`), keep tests in Python while adding generic C# to the bridge only after proving `read_paths`, `static_call`, and `act_batch` cannot reach the job, and escalate to a Test Pilot after 3 non-pass runs. Full text: `infrastructure/agents/CHARTER.md` §How we debug and `design/RimMandrake/standing_rulings.md` §What Python cannot reach goes into the bridge's C#; tests stay in Python.

### Sittings with the user keep the advanced-zoom mod

- Include the advanced-zoom mod in every sitting mod list. Full text: `design/RimMandrake/standing_rulings.md` §Sittings with the owner keep the advanced-zoom mod.

### Mod development runs on small lists

- Develop, test, and walk mods on each mod's `small_list.json` (all five expansions, advanced zoom, Character Editor) until the integration phase. Full text: `design/RimMandrake/standing_rulings.md` §Mod development runs on small lists.
- Every list with a biome of ours loads Huge Things, so a click on a large plant's picture selects the plant. Enforced by: `src/RimMandrake/Utils/every_list_mods.py`. Full text: `design/RimMandrake/standing_rulings.md` §Every biome map loads Huge Things.

### There are several live games; a busy game is not a reason to wait

- Name each game by its name in `src/RimMandrake/rimflow/game_names.py` (ArchBig, ArchSmall, Steve1 to Steve4; headless, with no picture: SteveH1, SteveH2, NomadH1 to NomadH6), send work to any free game (`game_lock.py claim --any`; work that needs no picture: `--any --list headless`), queue with `game_lock.py wait` when every game is held, and never write "waiting for the live game". Full text: `design/RimMandrake/standing_rulings.md` §There are several live games; a busy game is not a reason to wait.

### The bridge is passed through one file

- Claim each game's bridge only through `game_lock.py` or `rimflow bridge`, obeying OWNER holds. Full text: `design/RimMandrake/standing_rulings.md` §The bridge is passed through one file.

## When you test a mod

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
- Code is CLEAN only when a boundary page names it and every stated promise has a passing test (`code_review_status.py check`); write new pipeline pages before code.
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
