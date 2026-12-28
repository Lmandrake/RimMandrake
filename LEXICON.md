# LEXICON — this project's terminology

This file is the project tier. It narrows or extends the fleet's `~/dev/Lodestar/LEXICON.md`.

- If a term here and a term in the fleet file collide, the term here **wins on
  collision**. Then say so loudly.
- A term here is authorization to use the term when you talk to Mandrake.
- "The user" means Mandrake. This project used "the owner" until 2026-12-06; the OWNER seat, `--owner-said` and `owner_rulings.py` keep that word as code names.

## Who does the work

| Term | Means |
|---|---|
| **Conductor** | The one window the user talks to: it decides, routes the work and starts helpers. With the user, it does live-game development and testing through detached workers. It files a ticket only for work that is set down. |
| **Maturation Pipeline** | The pipeline that carries each mod, stage by stage, from design to the user's walk. |
| **Workshop Pipeline** | Removed by the user on 2026-12-27. It was the second pipeline: it worked the rimflow list, one helper for each list item whose outcome check failed (`src/RimMandrake/rimflow/list_dispatch.py`). The plan calls it the List Pipeline. A set-down ticket now waits for the Conductor. |
| **Judge** | An agent that did not build the work and decides whether it passes or is refused against what the work promised. |
| **Designer** | The Maturation Pipeline role that argues a mod idea into a well-defined design before any code, and again when an inconsistency needs refining. |
| **Operations** | The role that watches the production system's health and raises the alarm. |
| **Dispatcher** | The clock that starts scheduled roles; there is no AI in it. |
| **Test Pilot** | One live debugging sitting on one stuck item/ticket, ending in measured cause and check that it produces the fail (the check goes red for the reported reason before the fix). Also called Test Drive. |
| **Fable Rescue** | A Fable run sent to a stuck mod when ordinary building could not finish it: the Rescue setting of the builder role `src/RimMandrake/rimflow/roles/builder.md`. "Rescuer" and "Rescue agent" mean it. |
| **Foundry** | The old builder window; retired, folded into the Conductor now. |
| **Bench** | The old name for the window the user talks to; retired, it is the Conductor now. |
| **Relentless** | The retired pipeline era before the Maturation Pipeline. No live name, key, unit or printed line says it (`src/RimMandrake/rimflow/selftest_retired_word_gone.py`). |

## The game and the proof

| Term | Means |
|---|---|
| **Bridge** | The connection that lets a script drive the running game; one driver at a time. |
| **Live** | In the running game. |
| **Offline** | Needing no running game. |
| **Deployed** | Copied into the game's own mod folder; until then the game cannot see the change. |
| **Minimal mod list** | The handful of mods that loads in seconds. |
| **Full mod list** | Every mod we test with at once; slow to load. No test uses it before the integration phase (`CLAUDE.md` §Mod development runs on small lists). |
| **Lightspeed** | The test lane with no AI in it: scripts stage, run and decide every verdict. |
| **North star** | A mod's written list of what the player must see in the game, set down before the build and tested after. |
| **UNMEASURED** | The proof could not ask the question; never a soft pass. |
| **Blocked** | Cannot move until a named other thing is finished or fixed. |
| **Ruling** | A decision of the user's that stands until the user, or the Conductor with evidence, reverses it. |
| **Bar** | A key capability a mod promises the player, judged as an experience; never a tuning number. |
| **Walk** | The user's own sitting in the game that passes or refuses a mod; only the user does it. |
| **Hold** | The user's stop on a mod: nothing launches on it until the user or the Conductor lifts it. |

## How the programs hand work on

These words come from the locked hand-off design, `design/specs/2026-12-06-pipeline-integration/design.md` §2.

| Term | Means |
|---|---|
| **Hand-off record** | One fixed line that a program writes when it finishes, refuses or sees something: who wrote it, which ticket, what kind of result, who receives it, and the next act. **Collision:** the fleet's **Handoff** is a session handing over to the next session; a hand-off record is one program's result handed to another program. |
| **Writer** | The program that writes a hand-off record. |
| **Receiver** | The program, the Conductor or the user that must act on a hand-off record next. |
| **Router** | The one table that names the receiver of each kind of hand-off record (`src/RimMandrake/rimflow/handoff_routes.json`), and the one function that reads it. A record that the table has no row for goes to the Conductor as a gap in the table. |
| **Inbox** | The hand-off records of one receiver that nobody has settled yet. |
| **Settled** | Said of a hand-off record: its receiver did the next act, or the record needs nothing more. A settled record leaves every inbox. **Collision:** the fleet uses "settled" inside its meaning of **Quiescent** (nothing changed recently); here the word is only for hand-off records. |
| **Hand-off journal** | The one file that holds every hand-off record and every act on one (`D:\ClaudeWork\rimmandrake\dispatcher\handoffs.jsonl`). Not the Ops tick's own `journal.jsonl` beside it. |

## Mods, layers and machines

| Name | Is |
|---|---|
| **FlowWorks** | The liquid engine: dig a channel and a liquid flows into it — canals, pits, ponds, tanks, hoses. |
| **Gimme Some Slack (GSS)** | Power cables with slack in them: loose cords on the floor and overhead lines between masts. |
| **Huge Things** | Huge plants and animals that behave like their size. |
| **Pyrelands** | A hot savanna biome that burns on a cycle of its own. |
| **Graffiti** | (the user's to write) |
| **Explosive Knockback** | Every blast throws everything light near it away from its centre. |
| **Baroque Biomes** | Our family of exotic biomes, each a mod of its own. |
| **Star Wars layer** | Everything that would suit any Star Wars scenario unchanged: races, droids, weapons. |
| **Utinni layer** | Everything that belongs to this one campaign only: its clan, its story, its lore. |
| **Archmagi** | The main machine: the user's desk, the Conductor, and the games ArchBig and ArchSmall. |
| **Guardian** | The second machine (old name SteveDesktop; its keys stay `stevedesktop`): the games Steve1, Steve2, Steve3 and Steve4, which run test jobs unattended. |
| **Work Desktop** | The user's work Mac (`MT-515497`). It runs the Gemini worker, the outside reviewer, and reaches Archmagi only through the door that it opens (`infrastructure/agents/gemini_worker/CHANNEL_TO_ARCHMAGI.md`). |

## Machinery words of the rule files

These words are for the files that agents read, not for talk with Mandrake. Each row points at the home of the word.

| Term | Means |
|---|---|
| **Seat** | A name that signs ledger writes: BENCH (the Conductor), OWNER, RUNNER, DISPATCHER. "A seat" in a rule is the window, role or helper that signs with that name (`src/RimMandrake/rimflow/cli.py`, `--seat`). |
| **Helper** | A run that the Conductor or the pipeline starts with `src/RimMandrake/rimflow/detached_helper.py`. |
| **Item** | One entry of the rimflow ledger, shown by `rimflow show <ID>`; "ticket" is the same thing, except a direct-line record, which is a record and not a ticket. |
| **Card** | A question to the user with options that the user picks from; the pick is in the card store (`src/RimMandrake/rimflow/card_capture.py`). |
| **The user's acts** | A replacement of art that the user kept, the pass at the user's walk, a money spend, publication outside the private repos (the one list: `design/RimMandrake/delegation_policy.md` §2). |
| **Tick** | One timed run of the pipeline: `maturation_dispatch.py tick`. In a game sentence, a tick is the game's own time step. |
| **Clone pool** | The reused helper clones under `/home/mandrake/rm/runs/clones` (`src/RimMandrake/Utils/scratch_clone.py`). |
| **Disk floor** | The free space below which no new clone is made: `slot_allocator.ops.disk_brake_free_gb` in the control store (`./pipe settings`). |
| **Leave line** | The percent left on an account at which work moves to the next account (the `leave` of that account's step in the account plan; `./acct plan` prints it, `./acct line <account> <percent>` sets it). |
| **Companion** | The JawaBench DLL that adds tools to the bridge (`skills/rimbridge-companion/SKILL.md`). |
| **Calibrated brief** | A judge brief whose planted cases ran on its present text and came out as planted (`infrastructure/state/judge_calibration/`, one file per family). |
| **Design Version** | The numbered version of a mod's design that the mod is built towards (`CLAUDE.md` §Each mod has its own Design Version). |
| **Temporary Stop** | The record of a ban or a limitation that the user (or the Conductor) states, with four parts: what it bans, why (the intention), the expected end (an event or a date), and when it ages out no matter what (default: 1 day from its start). A program lifts it at its age-out (`CLAUDE.md` §A ban he states is a Temporary Stop; `src/RimMandrake/rimflow/temporary_stop.py`). |
| **Standing hold** | A hold under a long-standing rule (a hold under a rule the user states, his own hold): it never ages out, and `./pipe show` prints it apart from the Temporary Stops, with its rule. |
| **Count of mods at once** | The control parameter `mod_pipeline.mods_at_once`: the number of mods of the advancing order that the pipeline works at once. A mod after the count is WAITING, never OFF or stopped. |
| **Operational item** | An item whose result must stay running: a hook, unit, timer or alarm. Its close names its live promise (`CLAUDE.md` §An operational item is done only when it is running). |
| **Live promise** | The `--live` text of a close: what must stay alive and its last reading (`src/RimMandrake/rimflow/live_line.py`). |
| **Boundary page** | The page of promises of a piece of pipeline code, `design/specs/<component>/boundary.md`. |
| **Official dump** | The frozen dump of the game's defs, `observed/inventory/DefDump_OFFICIAL/`. |
| **Naming tiers** | RimMandrake, RimStarWars and RimUtinni, with the prefixes `RM_`, `RSW_` and `RUT_` (`design/NAMING_SCHEME_PLAN.md`). |
| **Direct Sun** | The one heat of the sun, a function of the sun's angle (`design/RimMandrake/unified_direct_sun_heat_2026-10-19.md`). |
| **Work Bundle** | One run that fixes all ready tickets of one mod or one subsystem in one context (`src/RimMandrake/rimflow/work_bundle.py`; the Work Bundle setting of the builder role `src/RimMandrake/rimflow/roles/builder.md`). |
| **Test 1** | The question before any touch of code: would someone care about the fix (`CLAUDE.md` §Touching code has a cost). |
| **Test-2 evidence** | The only reasons to hand a fault on instead of fixing it in the run: a verdict that must stay independent, no tool or access, a fix not known after a real attempt, one of the user's acts or a north-star bar, files that another live run holds (`CLAUDE.md` §Touching code has a cost, test 2; `src/RimMandrake/rimflow/fixer_rule.py` `EVIDENCE`). |
| **Polish line** | One line on a `polish.md` beside a boundary page or in a mod's `version/`: a small change that is not owed now. The polish rule of `CLAUDE.md` §Touching code has a cost says when one may stay. |
| **Direct line** | Known work that is done now, with no ticket: by the worker that sees it, or by one detached worker that the Conductor starts in the same turn (`CLAUDE.md` §Known work is done directly). A job not finished in the sitting is one item of kind `direct` on the Workshop list, marked `mine` or `open`: `rimflow direct open`, `mark` and `close` (`src/RimMandrake/rimflow/direct_line.py`). |
| **Account lines** | The order of the accounts and the leave line of each one in the account plan (`./acct plan` prints them; `src/RimMandrake/Utils/account_plan.py`). |
| **Load line of a machine** | The load average per core at which a machine starts no new run: `ticket_lane.machine_load_per_core` in `./pipe settings`, read by `src/RimMandrake/Utils/maturation_restricted.py`. |
| **Spend stop of a run** | The dollar cap at which `src/RimMandrake/rimflow/spend_watchdog.py` stops a launched run from outside. The launch states it; the run is never told it (`CLAUDE.md` §No launched agent is told its spend). |
| **Truestore** | The one place that says what is true in the end: one kept page for each subject, short, each statement with the line it rests on, rewritten when the truth changes. Look there before you search the design documents. The user named it on 2026-12-24. The pages: `design/truestore/`, first `INDEX.md`. |

## Retired names

A rule file never uses these names. `src/RimMandrake/Utils/guiding_prose.py` returns each one to the writer.

| Name | Write instead |
|---|---|
| **canon pages** | The Truestore. The words also meant the loose canon documents. |
| **the belt** | The queue of builders of the retired Relentless era. Name the step that does the work now, for example the clone's return step at the end of a run. |
