# RimMandrake: a RimWorld 1.7 mod project (a Jawa scavenger clan on a desert world)
- In any document of this project, a term marked ᴸ is a precision term defined in LEXICON.md (and the fleet tier it inherits).
- Put only rules and pointers in this file. Put each rule's full text in the file that the rule points at. No guiding document carries provenance (dates, quoted words of the user, ledger or item ids, card references, incident stories): provenance lives on the ledger and in commit messages.
- Write each entry in Simplified Technical English. Full text: `design/RimMandrake/standing_rulings.md` §The root CLAUDE.md holds rule lines and pointers only.

## Read these first

- Read `PURPOSE.md`, which says what this repo is: an experimental agent software factory whose product is a game.
- Read `infrastructure/agents/CHARTER.md`, the full process rulebook.
- Before you add, repeat or retire a test, read the Principle of Impactful Evidence at the top of `infrastructure/agents/CHARTER.md`.
- Before you write a test that compares two runs, saves, pictures or files, read §A test is as strict as the harm it guards at the top of `infrastructure/agents/CHARTER.md`. The comparison names what must match. The comparison ignores a difference that costs nothing.
- Read your own window file. The Conductorᴸ reads `infrastructure/agents/CONDUCTOR.md`.
- Read `infrastructure/GAME_STATE_WORKFLOW.md` for the game cycle.
- Read `infrastructure/agents/Agent_Policy.md` for this repo's application of the fleet ladder. Only that file holds it. Do not restate it.
- Before you design or judge, read `GUIDING_PRINCIPLES.md`, which says what is always true of the game, above any one mod or biome. Its statements are binding rules.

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

- Every RimWorld DLC is always present: in design, in shipping and in every test mod list. Never build, test, guard or report anything for a game without a DLC.
- Keep `MayRequire` on mod guards for load safety. On a DLC, `MayRequire` decides nothing.

### Builds run in the Maturation Pipeline

- Run every build in the Maturation Pipelineᴸ (`design/specs/2026-11-13-maturation-pipeline.md`).
- The Conductor launches helpersᴸ with `src/RimMandrake/rimflow/detached_helper.py`.
- Send design work to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`).
- Send ops alarms to Operationsᴸ.
- Never bring back a `relentless*` module or any other part of a pipeline from before the Maturation Pipeline. `selftest_retired_era_gone.py` refuses one at `./publish`.
- Never write relentless in a live name, setting key, unit, printed line or page. `selftest_retired_word_gone.py` refuses one at `./publish`. `retired_loops_check.py` refuses such a unit or folder on the host. Name a thing for the pipeline that uses it (the Maturation Pipeline or the Workshop Pipelineᴸ), or by the plain name of what it does.
- Each rename of a live path or name that says FOUNDRY or pulse is its own ticket. The tickets are listed in `design/RimMandrake/retired_eras_index_2026-11-18.md`.
- FOUNDRY is not a seatᴸ. `rimflow` maps FOUNDRY to the Conductor's key (`RETIRED_SEATS` in `cli.py`). The FlowWorksᴸ lane does the same (`infrastructure/state/flowworks_lane.json`, field `seat`).
- Full text: `design/RimMandrake/standing_rulings.md` §The pipelines before the Maturation Pipeline are retired.

### Facts you cannot guess

- No game reads this repo. ArchBig reads `C:\Program Files (x86)\Steam\steamapps\common\RimWorld\Mods`, and ArchSmall reads its own `Mods` folder (§There are several live games). A file that you write here is not deployedᴸ.
- A cold load on the full mod list is slow. A quicktest map takes about 90 s. So never restart the game only to look at the result. The figures: `design/RimMandrake/CLAUDE.history.md` and the `rimworld-load-round` skill.
- `ModsConfig.xml` is the live mod list for the next load. Its path is `C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Config\ModsConfig.xml`. To count active mods, parse it (`ET.parse(p).find("activeMods")`). Do not `grep` it. Do not use a mod count from a doc.
- Do not restore the user's mod list. Leave ModsConfig on the tier that serves your work. There is no "restore before release" step.
- Nobody plays the game during development, and no game or save belongs to the user. Protect only the canonical world saves (`infrastructure/state/CANONICAL_SAVE.md`). Every other save is disposable. The user's OWNER hold and `./pipe off game:<name>` guard the user's look at staged work on ArchBig or ArchSmall.
- A test may remove things on any save that is not canonical.
- Never put the game in fullscreen or in focus. The user controls the clock in a sitting.
- Do not write a rule, a guard or a question that protects the user's play, games or saves. If you find one, delete it. Full text: `design/RimMandrake/standing_rulings.md` §Nobody plays during development.
- Stop a broken game at once, on any game. Report the stop.
- Ask "is this def in the game" through `game_defs.in_game(<Type>, <defName>)` (`src/RimMandrake/Utils/game_defs.py`). Never ask the def dump: it holds defs that Cherry Picker cuts, and every mod list loads Cherry Picker with `CherryPicker.SHIP.xml`. `lint_def_existence.py` refuses a new direct lookup. Detail: `infrastructure/state/facts/dump-is-pre-cherrypicker.md`.
- Read a defName, field or namespace from RimSage (`mcp__rimsage__*`, Windows Desktop only), the def, the About.xml or `measure`.
- Get a number about a large artifact from `measure`, never from a scan (`block_blind_scan.py` refuses one).
- Before you trust a count from an instrument, read the measured traps in `infrastructure/state/facts/instrument_traps.md`.
- A comp on a plant overrides `CompTickLong()`, because `Plant` ticks only `TickLong()`.
- To make a top-level `<Operation>` depend on a mod, guard it with `PatchOperationFindMod`/`Conditional`. `MayRequire` on a top-level `<Operation>` has no effect.
- A member mod that is composed into `mandrake.rm.biomes` has no packageId of its own at runtime. A `MayRequire` that names a member id never loads.
- A patch that matches nothing logs nothing (`PatchOperationConditional` and `PatchOperationFindMod` both return true on no match). To learn whether a patch matches, run `skills/rimworld-modding/scripts/validate_patch.py --defs <Defs root>`: 0 matches on an inner operation is an ERROR. Detail: `skills/rimworld-modding/references/project-engine-facts.md`.
- `modcheck run <Mod>` rewrites the live `ModsConfig.xml` (the expensive list).
- When a new game does not start, read the FIRST exception in `Player.log`, not the loudest one.
- Some tools have surprising side effects. Read `infrastructure/state/facts/tool_traps.md`. For the subagent watchdog, mid-session hooks and card gates, read `infrastructure/agents/Agent_Policy.md`. For `handoff.py` and two Conductor windows, read `skills/using-rimflow/references/traps.md`.
- Trust a dump or a harvest only after its fingerprint matches the live mod set.
- When you design against game defs, read the frozen `official` dump, never a `verification` dump (`infrastructure/GAME_STATE_WORKFLOW.md` §Dumps: which one is canon). To ask whether a def is in the game, still use `game_defs.in_game`.
- Full text: `design/RimMandrake/standing_rulings.md` §Facts you cannot guess.

### Queue items are NAMED, not numbered

- In this project, slot 1 of a new item name is `RIMMANDRAKE`.
- The registry Id stays `rimmaster`.
- The name forms `RIMMASTER_*`, `SUBJECT_INTENT_TWIST`, `…_1`, and the `B*`/`C*`/`D*`/`W*` names stay valid. Never rename an item that uses one.
- To see how a name parses, run `rimflow namecheck <NAME>`.
- For a bad name, the tool files the item and prints what is wrong.
- Naming rules: `design/RimMandrake/ticket_naming_2026-10-10.md`.

### Known work is done directly; the pipeline is for what must be found out

- The user decides what is right for the game. When the user is away, the Conductor decides for the user. The pipeline is automation: it decides nothing about what is right.
- Work has two lines. On the direct line, the user and the Conductor see, decide, build and fix. The pipeline finds out what nobody knows yet and does that work by itself.
- One test picks the line: is the right act already known? Known work goes on the direct line at once. A ticket is for work that must still be found out.
- Do not cut the pipeline's process for find-out work (a ticket that the pipeline works) until the 14-day count (`direct_record.py count`) is before the Conductor and the user.
- Normal operations (a standard pipeline event, a standard process, a frequent occurrence) never need the user or the Conductor to step in; the user and the Conductor are for extraordinary things. When one of them is there, that person's act replaces the ceremony that the pipeline needs when nobody is there.
- Bring direct work into the record in the same sitting, so that neither line does work again because the other line did not tell it. The records are the single sources of truth: the mod's own state (version, bars, test rows, description), the tickets, and the pages of the pipeline components. Close a ticket that the direct work finished.
- When direct work and a pipeline record disagree, the record is wrong: correct it. The pipeline reads the mod as it now is.
- No pipeline gate refuses, delays, repeats or judges again what the direct line did.
- Open a known job in one line of the rimflow ledger and close it in one line: `rimflow direct open|close`. One worker holds a job from its start to its end.
- Direct work that is not finished in the sitting stays one line in the rimflow ledger, marked as the direct line's. The pipeline starts nothing on it.
- Mark each direct line `mine` or `open`. A `--direct` launch makes it `mine`. Change the mark only with `rimflow direct mark <id> mine|open`. Never offer or launch a `mine` line. Launch an `open` line once, by one worker.
- Before the line of a known job that changes code closes, a run that did not make the change reads the changed files once: `fresh_reader.py read --fix <sha> <path>...`. A job that changes only text, data, art or records closes with no read.
- While the pipeline cannot yet do a step, do the step by hand and move the content on the direct line and in the pipeline at the same time. As soon as the way for the pipeline to do the step is known, build it.
- Add a rule, guard or process, or change one, only on evidence that the change makes things better on average. One mistake, on either line, is not that evidence. Keeping a guard needs less (§No limit without the danger it guards).
- In the commit of each direct fix, say what the pipeline did not find. A program counts these for each mod.
- The user's six acts, the user's holds and the account lines bind the direct line. So do the machine-safety brakes: the load line of a machine, the disk floor and the spend stop of a run.
- A helper works only the direct line it was launched on; it never takes or opens another line (`design/specs/2026-12-05-direct-launch/boundary.md`). A helper fixes what it sees in its own run.
- Full text: `infrastructure/agents/CHARTER.md` §Known work is done directly; the pipeline is for what must be found out; `design/RimMandrake/standing_rulings.md` §Known work is done directly; the pipeline is for what must be found out.

### Mods keep their own state; all other work goes in the one list

- Keep the open work of a mod in the folder of that mod: its version, bars, gaps, polish list and next version. The Maturation Pipeline works it.
- Put all other work in one list, the rimflow ledger. Write and close it there.
- If a debt is only in a handoff, a log, a status page, a memory file, a result file or a reply, file it in the list.
- The Workshop Pipeline (also named the List Pipeline) is the second pipeline and works the list. The Maturation Pipeline page shows it beside the mod pipeline, with its stages.
- Take these answers from the Workshop Pipeline, not from a seat: what it does now, what is next, what closed, what stays open and why, what is escalated, and what is ready for the user's review.
- Do not make a seat or a role that works the list by hand. Do not make the user the memory of the list. The Conductor monitors, works with the user, and rescues and repairs what must be done.
- Treat a stage that needs the Conductor window to keep it running as a defect of the pipeline.
- A trouble report names the outcome at risk, why the recovery was not enough, and the smallest act that clears it.
- Build each page for the user from the list by one rule (`owner_queue.is_his`). Beside it, put the count of needs that started somewhere and have no home in the list (`src/RimMandrake/Utils/no_home.py`).
- Do not make a gate that stops an agent until it reconciles a record (§A fault of form is repaired where it is found).
- Where a program can check the outcome, let the check decide that the work is done. A note does not decide it.
- Write an idea that nobody has designed as a Pre-Design Concept: one file in `design/pre_design_concepts/`. Do not write it as a ticket or in `design/V2_DREAMS.md`. A Pre-Design Concept can be of any kind: a mod, a capability for a mod that does not exist yet, an agent, a pipeline or a tool. Rules: `design/pre_design_concepts/README.md`.
- Any seat may add a concept, with no ticket and no ask. Write all that is known. Never shorten a concept.
- Do not treat a concept as owed work. Nothing starts from `design/pre_design_concepts/`. No sweep, filter or judge ages a concept. Only the user drops a concept.
- Put a capability for a mod that exists on that mod's next-version list, not in `design/pre_design_concepts/`.
- When the user picks a concept, it is no longer a concept. Write in its file where it went (a `Went to` line). The file stays in `design/pre_design_concepts/` as the record.
- Once a week, while the user is present, the Conductor offers the user one card of due concepts (`pre_design_concepts.py due`). The card never waits; with no answer, the concepts sleep.
- Full text: `design/RimMandrake/standing_rulings.md` §Mods keep their own state. Plan: `design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`.

### Old work is filtered before any process takes it

- Before any process acts on an old ticket or polish line, check that the work is still true and safe to do. The filter applies to every process. Such a process is a Work Bundleᴸ, a fixer, a sweep, a judge, or a person or agent working by hand.
- In the Workshop Pipeline, the work run reads each ticket against current code first. If it finds an unshaped ticket, it records the ticket's checks or routes with `rimflow shape`. Then it does the work in that run.
- A program drops or closes old work only with proof that the target is gone or that its outcome check holds on main. The older the work, the more proof it needs. Read the work against current code. Run its test on the current build.
- Drop a stale or wrong ticket with its reason. Delete a stale or wrong polish line. Do not do the work.
- Full text: `design/RimMandrake/standing_rulings.md` §Old work is filtered before any process takes it.

### Correctness outranks seat ownership; wrong material is deleted

- Delete wrong material. Do not supersede it.
- Full rule: `infrastructure/agents/CHARTER.md`. Also `design/RimMandrake/standing_rulings.md` §Correctness outranks seat ownership.

### Only six acts stay with the user; the Conductor may do the rest, mindfully

- Agents decide every call that is not one of the user's six acts (`LEXICON.md` "The user's six acts"), art included, inside the user's standing rulings.
- The Conductor may do everything but the six acts, a change of a standing ruling included, with its evidence, and answers to the user for each act later.
- A judge agent makes each taste call, art included. The maker never makes it.
- Log every delegated call with `--why "delegated: <class>"`.
- Six acts stay with the user: a live flight test of a flyer, which a human runs; a replacement of art that the user kept, or the release of a keep mark; the pass at the user's walk (gameplay, fun, theme, UI); a money spend; publication outside the private repos; the start of faction work.
- Three exceptions to the kept-art act stay open to agents: the art-eval redraw, a geometric correction and the user's own sheet marks (`design/RimMandrake/delegation_policy.md` §2).
- The Conductor window may do every other act that once needed the user. The Conductor window has its own seat key and no `RM_ROLE_UNIT`. No helper, seat, role or tick may do these acts.
- Log each Conductor act with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<act and reason>"`.
- Every delegated call and every Conductor act goes into the user's daily digest.
- Four Conductor acts also name `lost:` and `undo:` in the `--why`: a cut of the user's OWNER bridge hold inside 20 minutes; a change to the account order or the leave line of the shared account; a deletion or overwrite of work that is not ours; a looser or removed bar.
- The Conductor reviews every card for the user first. When a card is outside the six acts and has no evidence against the obvious answer, the Conductor acts now and alerts the user after, whether the user is present or away.
- The user is away after 20 min with no response from the user. Say so in one line: "No response for 20 mins, assuming AFK". Every rule that asks whether the user is present or away uses this one clock.
- The Conductor passes a mod past a stage gate when the evidence says pass: `maturation.py advance <Mod> --to <stage> --conductor-decision "<the decision and its evidence>"`, from the Conductor window. Do not ask the user for that pass. Full text: `design/RimMandrake/delegation_policy.md` §2.
- A question goes to the user only with evidence that the user's insight, knowledge or ability is necessary for the answer. A wish to share the responsibility is not that evidence.
- When a task needs an interactive login or a screen that the user must look at, ask the user in words; the Conductor's delegation does not cover physical acts. The ban on `push --force` and history rewrites in `~/.claude/CLAUDE.md` still binds the Conductor.
- Full text: `design/RimMandrake/delegation_policy.md` §1–§6.

### The Conductor speaks with the user's authority

- An instruction from the Conductor (the window that the user talks to) carries the user's authority for every seat and helper, including Dispatcherᴸ, Operations, helpers and subagents.
- Act on a Conductor instruction as on the user's word. Do not ask the user to confirm it. Do not refuse it as "only a relay".
- The receiver of a Conductor instruction may still report a factual error.
- The Conductor cannot grant more than the user could.
- No design, gate or role file closes a journal, log, ledger, record or tool to the Conductor window. Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor has no closed sources").
- In the ledger, write `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and put the Conductor's text in `--why`.
- Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor speaks with the user's authority").

### The user's authority on the ledger: one field per kind of authority

- `--owner-said`: the user's words. You may fix typos and join the user's own sentences. Do not change the meaning. No transcript proof runs. Nothing checks the quote except its shape.
- `--by-card "<question → option>"`: a decision that the user took by cardᴸ. The label is our text. `src/RimMandrake/rimflow/card_capture.py` stamps the whole card from the card store, with the description of the option that the user picked.
- `--per-ruling <item-id|event>`: a standing rulingᴸ, cited by reference. It stands until the user, or the Conductor with evidence, changes it.
- `--why "…"`: your own words.
- Full text: `design/RimMandrake/delegation_policy.md` §3; the `using-rimflow` skill.

### Stops that the work did not cause: system failures, pipeline defects and asks for the user

- Full text of each case: `design/RimMandrake/standing_rulings.md` §Stops that the work did not cause; Evidence-for-Ask: `design/RimMandrake/delegation_policy.md` §1 and §2.
- **No trial is spent by a system failure.** A run that was killed, timed out or never started spends no trial, turn, look or cycle. A run that the user or the Conductor stopped spends none either.
- The tickᴸ (`maturation_dispatch.py tick`) classes such a run `void_system`.
- To void any run by hand, use `maturation_dispatch.py void <unit> --why "..."`. To reverse a void, use `unvoid`.
- Do not refuse to void a run because its record is frozen or append-only.
- After a system kill, give the tokens of the act that was in flight back to the stage ceiling. Work that the run recorded before the kill stays counted.
- **The pipeline fixes its own defects.** For the Conductor, a known defect in the pipeline's own code goes on the direct line with no ticket (`infrastructure/agents/CHARTER.md` §Known work is done directly). For any agent or program in the Maturation Pipeline, the rule covers defects in the pipeline's own machinery: code, tools, records, tests and the status page. When the fix is known and the defect passes test 1ᴸ (§Touching code has a cost), file the ticket with its acceptance test. Do the fix in the same run, tests first. Then publish, and say so.
- Never apply a hand workaround to a pipeline defect without the permanent fix.
- The rule that the pipeline fixes its own defects covers only the pipeline's own machinery: a mod's unbuilt bars still go through the stages, and a mod fault that your run can fix, fix in your run (§Touching code has a cost).
- **The Evidence-for-Ask rule** applies to every agent that would pause for the user. For every question and choice outside the user's six acts, take the obvious answer instead of the pause. Log it with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"`.
- Pause only with concrete evidence against the obvious answer. Put that evidence in the question.
- A question about one of the user's six acts also carries its evidence.
- The pipeline locks a new mod at Design Versionᴸ 0.1.0 without asking the user.

### A fault of form is repaired where it is found; it never stops the work

- This rule applies to every gate, hook, tool, tick and brief. This rule also applies to every agent and program that they check.
- A fault of form is a fault in how work is presented: a name, a flag, a missing paste, a missing section, a stale stamp, a file that a tool can make, a format.
- A fault of substance is a fault in the work: the mod is wrong, the test is wrong, the run died, a machine or an account failed without a plan. A wait that ends by itself is neither kind of fault.
- A gate that finds a fault of form does one of two things, in this order. First choice: the tool repairs the fault itself, writes a note, and the work continues. Otherwise: the tool returns the fault and its repair to the same agent, in the same run. The agent then repairs the fault and does the act again at once, with its context.
- A fault of form never counts as a system fault. A fault of form never pauses a mod, voids a run, spends a trial or waits for a hand. A fault of form in the paperwork around a run is never a reason to call the run's result unknown.
- Base a verdict about a mod on the mod itself.
- A program never sends the same refused input again unchanged.
- Only a fault of substance may stop work. The stop names the fault and who repairs it. The stop starts that repair.
- If you find a gate on a pipeline path that breaks this rule, repair the gate in the same run.
- **The user's word and the Conductor's act are not refused.** No gate, hook or tool refuses an act of the user or the Conductor for lack of a quote, a card text, a card answer or a provenance flag of a particular kind. Record the act. Write a missing piece as a note, or let the tool add it. This exemption does not cover a helper's acts.
- `--owner-said` records the user's words, a question included (§The user's authority on the ledger).
- The user's six acts, the user's holds, the user's OWNER bridge hold and `./pipe` stops still bind. No helper gains this.
- **A refusal carries its path to pass.** Before you write or run a judge or a gate, read `design/RimMandrake/standing_rulings.md` §A refusal carries its path to pass.
- Only a refusal from a CALIBRATED briefᴸ sends work back. A brief keeps the status that its last calibration earned. A file edit near the brief removes nothing; only an edit of the judge's own words starts a new calibration, by a program, and only a FAILED result removes the status.
- Full text: `design/RimMandrake/standing_rulings.md` §A fault of form is repaired where it is found.

### No limit without the danger it guards

- Every guard, test and limit rests on evidence. Keep a guard, test or limit when its negative event has happened at least once, or has a concrete case in normal use, and has a negative impact. Add a new one only on evidence that it makes things better on average; one mistake is not that evidence (the limits below stay whatever their history), and make its cost proportional to that impact: use the cheapest guard that protects, never expensive ceremony or overengineering. A test is as strict as the harm it guards, and no stricter. Remove a guard, test or limit for an event that never occurred or that would have no negative impact; do not tune it. In pipeline machinery, remove it in the same run. Write a limit's danger and its evidence beside the number, on the boundary page under LIMITS, or in the brief.
- A call or test deadline is a hang guard (`call_deadline_lint.py`, `run_selftests.py`).
- These limits stay: the user's holds and stops; the spend stop of a run; the account lines; the machine-safety brakes.
- Do not refuse an act because of a limit from before the Maturation Pipeline. Act, or ask the user first, quoting the decision's date and text.
- Full text and the planned measurement: `design/RimMandrake/standing_rulings.md` §No limit without the danger it guards, and §A limit from before the Maturation Pipeline is suspect.

### No launched agent is told its spend

- Never write spend, cap or remainder into a brief, footer, packet or resume prompt. A spend figure makes an agent less creative and makes it obsess on cost. One exception: when an account has 1% to 3% left, the account plan (`./acct`) sends a save warning and an emergency order to live runs. The save warning and the emergency order carry the numbers.
- For a hard cap, use `spend_watchdog.wrap(argv, cap_usd)`, which stops the run from outside.
- Full text: `design/RimMandrake/standing_rulings.md` §No launched agent is told its spend.

### Spend in weighted tokens; never hold the game for the user's look while the user is away

- The one price table is Lodestar's `sync/models.json`, read as `MODEL_PRICES` in `src/RimMandrake/rimflow/role_launch.py`.
- Do not hold live tests for the user's look while the user is away from the desktop. Keep the staged look as a save. Stage it again when the user is back. Give the game back to the tick.
- Full text: `design/RimMandrake/standing_rulings.md` §Spend in weighted tokens.

### Account and capacity budget

- Budget against the weekly reset, and use GPT capacity too. Obey the account plan that only `./acct` writes (`./acct plan` prints it): each account runs to its own line, at any hour. Do not stop runs or switch accounts by hand at the warning line. Full text: `design/RimMandrake/standing_rulings.md` §Account and capacity budget.

### Any provider can do any pipeline job

- Build each pipeline component, interface, agent role and product so that a Claude Code run, a Codex (GPT) run or an agy (Gemini) run can do the job. The account plan picks the provider. The design does not.
- Give each thing that a component takes from a run or hands to a run (a brief, a record, a transcript, a result) a form that all three harnesses read and write. A component that reads the files, environment variables or flags of one harness leaves the runs of the other two unchecked, or unable to start.
- Where one provider cannot do a job yet, write the missing part and its reason on the component's boundary page. Treat it as a defect to repair, not as a design.
- Reserve a job for one model or harness only on evidence that the others do it worse or cannot do it. Record the reservation in the guard that enforces it and on the component's boundary page: the job, the provider, the evidence, the date. A guard that refuses a provider with no such record is a defect.
- Full text: `design/RimMandrake/standing_rulings.md` §Any provider can do any pipeline job.

### A record that a pipeline component writes stands alone

- This rule covers each record that a pipeline component writes for another program or for a debugger: a job result, a hand-off record, an end record, a `DONE.md`, a status line and a wait reason.
- Write each record so that a reader with no other context can tell what happened and what to do. Each line names its subject.
- Take the value of a templated field from the fixed list of the template. Never coin a value. A value for a failed reading states the plain cause.
- Before a writer ends, the writer runs the binding-language check (`src/RimMandrake/Utils/guiding_prose.py`) on the free text of its record and repairs each fault in the same run.
- A reader never refuses a record for a fault of language (§A fault of form is repaired where it is found).
- Full text: `design/RimMandrake/standing_rulings.md` §A record that a pipeline component writes stands alone.

### One Codex door

- Send all Codex work through Dispatch's door (`gpt_door.py ask`, `image`, `agent`), on the one sign-in folder `~/.codex`. Never copy an `auth.json` or make a second sign-in folder. No API key pays for anything. Full text: `design/RimMandrake/standing_rulings.md` §One Codex door, one sign-in.
- Send no new Codex job below Codex's leave line in the account plan (`./acct plan`; `./acct can-use codex`); the share above it is the user's. On the Codex reset day, Codex drains to 0%. Full text: `design/RimMandrake/standing_rulings.md` §Codex leave line.

### Todoist is for to-do lists only

- No program, hook, unit or agent posts a Todoist task that is an alarm, alert or page. The decided alarm route is Pushover, for CRITICAL needs only, sent only by the Conductor or Operations (`src/RimMandrake/Utils/pager.py`). Full text: `design/RimMandrake/standing_rulings.md` §Todoist is for to-do lists only.

### Nothing reaches the user unread

- Here, a walkthrough is a zoomed capture of every station and connection. Examine each capture.
- A naive judge is a fresh Opus that did not make the work.
- For a big sheet, one that would take the user more than a few minutes to complete, use `gpt_consult.py`.
- Full text: `design/RimMandrake/standing_rulings.md` §Nothing reaches the owner unread.

### An operational item is done only when it is running

- An operational itemᴸ closes only with a live promise.
- Close it with `rimflow close <ID> --sha <sha> --live "unit=rm-foo.timer reading=<path> max_age=6h"`. The other promise forms are `unit=rm-foo.timer max_age=6h`, `hook=<file>`, `role=Operations max_age=2d` and `once: <why>`.
- `rimflow` runs the check at close. `rimflow` refuses a close that it cannot prove.
- `rm-deadman` (`deadman_check.py`) keeps rechecking every promise for as long as the item is closed. When a promise dies, `rm-deadman` reopens the same item (`rimflow live --result broken`) and records the outage.
- An alarm has one fixed item id. A repeat alarm reopens that item. Never file a second item for a dead fix.
- Full text: `design/RimMandrake/parallel_review_2026-10-31/folded_into_operations.md`.

### Git

- Read `design/RimMandrake/GIT_WORKFLOW.md` before you touch git.
- Work in your seat clone (`/home/mandrake/rm/bench`) or the helper clone that your brief names.
- Treat `D:\Luke\dev\RimMandrake` as a read-only mirror.
- Land with `./publish`, which prints `PUBLISHED <sha>`. Skill: `clone-landing-commits`.
- Keep file writes and commits in separate Bash calls. Hooks refuse a compound command whole.
- When more than 4 writers work at one time, they may use a clone pool of up to 16 reused clones.
- The pool has two limits. The first is 16 clones in the pool. The second is free space on `/`, less the largest clone, under the disk floor, which is `slot_allocator.ops.disk_brake_free_gb` in the control store (`./pipe settings`). `scratch_clone.py` refuses a new clone at either limit.
- The pool has one alarm, `disk.pool_breach`, which reads the same two limits. The alarm also fires on a helper clone that holds unlanded work after an idle hour.
- If a clone strands work or the free space on `/` goes under the disk floor, stop using the pool.
- Commit a mod DLL together with its `.srchash`.
- For pool reuse, the alarm details, the landing wrappers and per-writer state, read `design/RimMandrake/standing_rulings.md` §Git.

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

- If a person reads the output once, put it in `Transient/`. If anyone reads it later, commit it in the repo, outside `Transient/`.
- A Transient file lives about 14 days. Never keep the only copy of anything there.
- Never cite a Transient file from a committed doc.
- `Transient/` is untracked. An unpinned file lives only in the clone that wrote it, not on `D:\`, GitHub or the other seat. `*.decisions.json` files always stay tracked. To keep any other file, pin it with `python3 src/RimMandrake/Utils/transient_pin.py add <path>`.

#### Art

- Judge art against the canon library, `design/RimStarWars/canon_references/`. Canon is the target. The library's operating doc is `AGENT_BRIEF.md`.
- To state the size of the canon library, count its entries. Do not cite a number.
- Delegate the judging of art and cosmetic changes to a second agent. The second agent judges against `design/RimMandrake/art_judge_brief.md`.
- Put art into the game only through the art ledger's `art install`.
- Three things do not stop an art run, its judging or `art install`: the game work pause, which mods advance, and a hold on a mod. The game work pause is the pause of the ticket lane that holds the game work of each mod that does not advance. `list_dispatch.py status` shows it. An explicit `./pipe off <Mod>` still stops the art of that mod. Full text: `design/RimMandrake/standing_rulings.md` §Art runs on its own schedule.
- You may queue a redraw for any texture slot, kept art included. `art install` refuses to write over a picture that the user kept. Full text: `design/RimMandrake/standing_rulings.md` §Any slot may be queued for a redraw.
- Before you queue more art, check for existing regenerated art. Search `artpipe_state.py find` and the sheets' `.decisions.json` files. Detail: `design/RimMandrake/standing_rulings.md` §Check for existing regenerated art.
- A sheet that asks the user to judge the art of a creature shows the creature's canon pictures beside our pictures. Full text: `design/RimMandrake/standing_rulings.md` §Canon stands beside every creature picture he judges.
- Before the user sees a sheet, a judge agent that did not make the art checks each offered picture. The judge agent compares the picture with canon and with the creature's kept pictures. The judge agent removes each picture that fails. A picture that the judge agent would call bad is never offered to the user, except a picture still REDO after three rounds or split by two UNSUREs, which reaches the user flagged (`delegation_policy.md` §6).
- A redraw of a creature takes its design from canon and from the creature's kept pictures.

#### Options the user must LOOK at ship as a savegame

- Save options for the user's review as savegames: one map, with a grid key. Full text: `design/RimMandrake/standing_rulings.md` §Options he must LOOK at ship as a savegame.
- Keep the saves until their look is done, or until nothing reads them. Then archive them, delete them and report in the digest (`design/RimMandrake/delegation_policy.md` §5).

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
rimflow pilot [<ID>]                                Test Pilot: 3 non-pass runs in a row or live-only defect → spawn rm-testpilot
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

- The skill roster is `skills/README.md`. To use a skill that is not registered, read it by path from the README's "Not registered" table.
- The skills used most are `rimworld-modding`, `rimworld-deploy`, `rimworld-load-round`, `rimbridge`, `efficient-subagents` and `generating-rimworld-sprites`.
- File each lesson as one file in `infrastructure/state/lessons/`. Use `python3 src/RimMandrake/Utils/lessons.py add "…"`.
- Restructure a skill or add to it only in a fresh-context curation session.

## When you design content: biomes, creatures, rosters, mechanics and names

### There is no worldgen feature, in any version

- Do not build automated or programmatic worldgen, or anything that makes alternative planets, including seed sweeps, variants and any setting that could roll a second world. The ban on worldgen and on alternative planets is permanent. Close such work as dropped, never as deferred to a later version.
- Players generate nothing. Players receive a savegame that holds one fixed, hand-made world. A faction, ideoligion or setting that is absent when the one world is fixed in the shipped savegame is absent from every player's game.
- Author the one map. Judge the map by realism first. Improve it by looking at it with `worldview.py`. Target and references: `design/Jawa/worldbuilding/the_one_map.md`.
- Full text: `design/RimMandrake/standing_rulings.md` §There is no worldgen feature.

### A biome with zero tiles is not a defect

- The planet is painted once, after every biome's content is in mods. Until then, a BiomeDef of ours on 0 tiles is the expected state. Do not report it or file it.
- Do not point our content at a donor def to make it show on today's map.
- Do not use a tile count as evidence that something is or is not built.
- The paint list is the item `BIOME_PAINT_ONCE_AT_THE_END_1`.
- `world/ASHKARR_WORLDMAP_tiles.csv` records the planet on its export date and is not the live planet. For the state now, check the live game.
- Full text: `design/RimMandrake/biome_rulings.md`.

### Biome mods on holdᴸ; Pyrelandsᴸ is the only biome mod that advances

- The held list is in the control store: `python3 src/RimMandrake/rimflow/mod_owner_hold.py show` or `./pipe show` lists it. The pipeline launches, chains and alarms nothing on a held mod.
- Only the user or the Conductor window may lift a hold. `pipe on` does not lift a hold.
- The user's lift is `mod_owner_hold.py lift <Mod> --said "…"`.
- The Conductor's lift, from the Conductor window, is `mod_owner_hold.py lift <Mod> --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "…"`.
- On a held mod, builds, tests, live runs and stage advances stay held. A helper may write design text. Limit def edits to the texture name or size.
- Full text: `design/RimMandrake/standing_rulings.md` §Owner hold.

### No faction work starts until the user says so; the Deep Desert Tribes mod is held

- Starting faction work is one of the user's six acts (§Only six acts stay with the user). No date starts it. Full text: `design/RimMandrake/standing_rulings.md` §Mod Design Versions, "No faction work starts until the user's word".
- Do not run a design pass on the Deep Desert Tribes mod (`PyrelandsMechanics`).
- Park each open faction-work ticket with `rimflow block <ID> --kind owner`. Name the user's word in the reason.
- Count work as faction work if it builds or changes what a faction is or does: its defs, settlements, raids, trade, goodwill rules, rites, visitors and place in the campaign. Three kinds of work are not faction work: the deletion of a dead faction def, or of a placeholder def left for a removed faction; a fix of a failure in a mod that advances today; a design text.
- If you cannot tell whether a ticket is faction work, do not park it. Ask the Conductor to class it.

### Biomes, rosters and seas

- Before you design, build, audit or edit a biome, roster, sea or creature, read `design/RimMandrake/biome_rulings.md`. The file holds the full rules.
- Every BiomeDef with a roster sets `animalDensity`. An unset value is 0, and then no animals ever spawn.
- Parse `<wildAnimals>` and `<wildPlants>` as XML elements. Do not count `<li>` tags.
- An `RM_` twin biome gets its real cast from patches (`UtinniPatches/Patches/WildAnimals_<Biome>.xml`).
- Evictions from a roster are stopped. No pass edits a roster to enforce the one-biome rule.

### Star Wars style naming is not Star Wars IP

- Before you name a creature, plant or roster, pick a naming tier (`RM_` or the Utinni patch layer) or call a name canon, read `design/RimMandrake/biome_rulings.md` §"Star Wars style" naming is NOT Star Wars IP.
- When a question about a naming tier (`RM_` or the Utinni patch layer) or about provenance starts to make sub-questions, stop. First ask whether that tier or provenance category is needed at all; decide inside it only after that.

### In-game LLM access is the Claude Code CLI, never a hosted API key

- Before you design or build an in-game LLM call, read `design/RimMandrake/standing_rulings.md` §In-game LLM access. Then read the two laws in `design/RimMandrake/llm_ingame_wiring_spec.md`.

### A pit is a superdeep cell, not a building

- Before you design or build a pit, or act on the spec `design/RimMandrake/pit_superdeep_collapse_spec.md`, read the item `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` first. Then read `design/RimMandrake/standing_rulings.md` §A pit is a SUPERDEEP cell.

### One Direct Sun, a pure function of geometry

- Before you design or build heat, sun, shade or a biome's climate, read `design/RimMandrake/standing_rulings.md` §Direct Sunᴸ, which holds the full text of every rule below. Design and migration: `design/RimMandrake/unified_direct_sun_heat_2026-10-19.md`.
- No biome has its own heat kind, number or exception.
- Make hot water harm the same way on any map where it is, and faster than its steam. Hot water is not an exception of TerminalBiomes' Scald; the Scald is only where such water is common.
- Never let an animal or pawn vanish without a sign that the player can read.
- Baroque Biomesᴸ requires Direct Sun. Where Direct Sun ships is not decided: in Baroque Biomes, or as a stand-alone mod. Until the user decides, do not do the work of a stand-alone mod. Do not remove the stand-alone option.

### Shipping names are three-tier

- Every new packageId, defName, C# namespace and mod folder follows `design/NAMING_SCHEME_PLAN.md`.
- The naming tiers are RimMandrake, RimStarWars and RimUtinni. The packageId is `mandrake.<tier>.<modname>`. The prefixes are `RM_`, `RSW_` and `RUT_`. The namespaces are `RimMandrake[.StarWars|.Utinni].<Mod>`.
- Use "Jawa" in lore text only. Dev tooling is exempt.
- A rename is ordinary owed work, with no gate of its own. Delete any citation of a rename gate as a reason to wait.
- Full text: `design/RimMandrake/standing_rulings.md` §Shipping names are three-tier.

### A need that crosses two mods has one contract and one home

- The acting mod is the mod whose code does the thing. The item's mod is the mod that owns the item.
- The acting mod owns a small contract: a declaration that an item can carry, with a default.
- The item's mod declares against the contract in its own def. The declaration is skipped when the acting mod is absent.
- Neither mod names the items of the other mod.
- The acting mod owns a census check. Run the census check on a mod list that holds both mods. The census check is red for an item with no declaration, and for a declaration that breaks the contract.
- A ticket whose work touches two or more mods has one home: the mod whose code changes. The ticket names each other mod that it touches.
- A fix on a passed version is a patch version of that mod.
- A fault blocks the pass of the mod where it was seen only if a bar of that mod reads on the fault.
- The user sees the fix on a joint walk, at a walk station of the acting mod.
- Full text: `design/RimMandrake/standing_rulings.md` §A need that crosses two mods.

### A mechanic works by its physical conditions

- By default, make a mechanic work by the physical conditions where it acts (sun angle, heat, water, fire, ground, roof, food, and the like), not by the biome it is in. A biome holds its data: its plants, animals, terrain, weather odds and map generation.
- Many mechanics will in effect appear in one biome only, because only that biome has the conditions, and that is correct.
- A mechanic that is a heavy load even where it is not active may stay unloaded outside its parent biome, as an exception. Write this exception and its reason in the mod's design.
- Keep a dangerous mechanic on by default on every map. Vanilla and third-party biomes follow the same rule.
- Apply this rule to all new design and code.
- Convert an existing mod on the list `design/specs/2026-11-21-guiding-principles/conversion_list.md` when the mod next advances. Make the conversion a planned change for the mod's next version. No current version's bars move.
- Test a mechanic in game, on its home biome. The physical-conditions rule owes no foreign-map check and no offline test.
- Remove a visible effect that has no meaning. Do not confine it to one biome. Keep decorative atmosphere.
- Full text: `GUIDING_PRINCIPLES.md` entries 1 and 2; `design/RimMandrake/standing_rulings.md` §Biome mechanics work by their conditions.

### Every mod ships superb Mod Settings

- Every mod has Mod Settings, with no exceptions.
- The Mod Settings have an on/off switch for each major feature.
- Give the Mod Settings a tuning setting for each number that is the experience, such as a spawn rate, an interval or a damage scalar.
- Each default equals the shipped behaviour.
- The game still works when every switch is off.
- A toggle that acts only on a newly generated map says so in its label.
- The switch for a mechanic is a plain on/off, default on, with no biome in it.
- When a mod with an "Enable outside this biome" switch converts, that switch becomes this plain on/off (§A mechanic works by its physical conditions).
- Full text: `design/RimMandrake/standing_rulings.md` §Every mod ships superb Mod Settings.

### If it flies in the fiction, it flies in the game

- Before you design or build a creature, read `design/RimMandrake/standing_rulings.md` §If it flies in the fiction, it flies in the game.
- Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human.
- Verify flight with a deterministic state read of `Pawn_FlightTracker`.

### Draw order

- For every large pawn, building and plant, game-wide, the more southern thing draws in front. The rule is built in `src/RimMandrake/MandrakePatches/Source/SouthDrawsFront/` (setting "Southern things draw in front"). Full text: `design/RimMandrake/standing_rulings.md` §Draw order.

### Aim at a playable version, and build on what already exists

- Work against the version's promise, not against frozen thresholds. Before you build a mechanism, look for a vanilla, DLC or proven open-source mechanism to stand on. Full text: `design/RimMandrake/standing_rulings.md` §Aim at a playable version.

## When you drive a live game or the bridge

### How we debug

- Debug each mod through its functional script first. Every mod has one. Run the script first. Test in the liveᴸ game only where the script cannot observe or measure the fault.
- End each live debug session with an update to that script. Write what the session learned, false theories included.
- In that update, add a check that fails for the reported reason before the fix lands.
- After the fix, keep a check made only for that fault in the live tests only while the fault is likely to return. Otherwise move the check to the offlineᴸ tests, or retire the check (§A live test declares its kind).
- Agents write, approve and declare passing on these scripts.
- Ship every new mod with its first script.
- Agents may add regression checks and new north-star barsᴸ (`design/RimMandrake/delegation_policy.md` §1).
- When Python cannot control or measure a thing through the bridgeᴸ, add generic C# to the bridge that reaches the thing. Do not ask first. Write the test first, then build the bridge function. Full text: `design/RimMandrake/standing_rulings.md` §What Python cannot reach goes into the bridge's C#.
- Keep tests, scene steps and verdicts in Python. Never put a test, a scene or a check of one mod in C#.
- When you are stuck, go to GPT early for hypotheses to test.
- Process: `design/RimMandrake/debug_process.md`.

### Sittings with the user keep the advanced-zoom mod

- Every mod list for a sitting with the user includes the advanced-zoom mod. The user uses it to zoom in and study things.
- Full text: `design/RimMandrake/standing_rulings.md` §Sittings with the owner keep the advanced-zoom mod.

### Mod development runs on small lists

- Do not test on the full mod list before the integration phase, at about version 0.3.0 of every mod. No test, stage exit, deploy or walkᴸ savegame asks for the full mod list.
- Each mod's small list is in `design/concepts/<Mod>/version/small_list.json` and holds an advanced-zoom mod (`ray1203.simplecamerasetting` or Camera+), Character Editor (`void.charactereditor`) and every mod that the mod patches or requires. Check the lists with `python3 src/RimMandrake/Utils/small_list.py check`.
- The user walks a mod on the game whose Saves folder holds the walk savegame: ArchBig or ArchSmall.
- Full text: `design/RimMandrake/standing_rulings.md` §Mod development runs on small lists.

### One walk may cover several mods

- A joint walk is one sitting: one game, one savegame and one mod list for two or more mods.
- A joint walk is allowed, never required. No mod waits for another mod.
- The pipeline offers a joint walk only when two or more mods stand at `his_walk` at the same time.
- Build a joint walk with `python3 src/RimMandrake/Utils/walk_stage.py joint <Mod> <Mod>... --game <free game>`.
- Make the joint mod list the union of the small lists of the walked mods, with each mod once. The joint mod list holds what §Mod development runs on small lists requires of a small list. Check it with `small_list.py check-joint <Mod> <Mod>...`.
- Each mod keeps its own stations, its own verdict and its own build check. A station is one place on the walk map that the user looks at. The stations are listed in `design/concepts/<Mod>/version/walk_stage.json`.
- Change no station number of a mod because another mod joined the walk. The grid key is the file `grid_key.md` that `walk_stage.py` writes into its capture folder (the folder that its READY line names). The grid key names the mod, the number and the cells of each station.
- When one mod of a joint walk fails, do not fail, stop or send back another mod of the same walk.
- In a joint walk, a station that a fast add made for a mod is a station of that mod (§A fast add takes one small idea of the user's to the game).
- Record the verdicts of a joint walk with `maturation.py joint-walk <file>`.
- Full text: `design/RimMandrake/standing_rulings.md` §One walk may cover several mods.

### There are several live games; a busy game is not a reason to wait

- Never write or say "waiting for the live game". Name the game by its name in every line that you write. Do not write `game a` or `game b`. Say why no other game can take the work.
- Each game has its own bridge lock. The games are ArchBig, ArchSmall, Steve1 and Steve2.
- ArchBig runs on Archmagiᴸ from Steam's install. Its lock key is `archmagi`, the default.
- ArchSmall runs on Archmagi from its own install, Mods and BridgeTools (`D:\ClaudeWork\rimmandrake\instances\b\game`). Its lock key is `archmagi.b`.
- Steve1 and Steve2 run on SteveDesktopᴸ. Their lock keys are `stevedesktop` and `stevedesktop.b`.
- Submit work to Steve1 and Steve2 through the SteveDesktop test lane (`infrastructure/stevedesktop/RUNBOOK.md`).
- Every tool takes a game name in any letter case (`./pipe off game:ArchBig`, `game_lock.py claim archsmall`, `--host Steve2`). Tools also accept the keys `a`, `b`, `game:a`, `archmagi`, `archmagi.b`, `stevedesktop` and `stevedesktop.b`. A tool refuses an unknown name by name.
- Do not rename the lock keys, the instance letters, the paths or the control-store keys. `src/RimMandrake/rimflow/game_names.py` is the one map from a key to its game name.
- A bridge holder is one process that drives one game. Two holders may drive two games at the same time.
- `python3 src/RimMandrake/Utils/game_instance.py status` lists the games that run and who drives each. `launch <name>` starts a game. `stop` ends a game.
- To act on ArchSmall, use `eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"` for a tool. Use `--host ArchSmall` for `rimflow bridge`. Use `--instance ArchSmall` for `deploy_custom_mods.py`. A deploy for ArchSmall writes only ArchSmall's folders.
- Choose the game by the work. Send any work to any free game. A seat that needs ArchSmall starts it without asking the user.
- The user's OWNER hold and `./pipe off game:<name>` guard the game that the user looks at.
- A pipeline stage or tick line that reads "needs the live game" while a game is free is a pipeline defect. Fix it.
- Full text: `design/RimMandrake/standing_rulings.md` §There are several live games. Code: `design/specs/2026-11-20-per-game-hold-own-install/boundary.md`.

### The bridge is passed through one file

- Each game's driver lock is the one record of who drives that game. Read and write the lock with `python3 src/RimMandrake/rimflow/game_lock.py`, which is cheap to call.
- To learn who drives a game, run `query [ArchBig|ArchSmall|all]`, which says who drives the game, since when and for what.
- To take a game for this process tree, run `claim ArchBig|ArchSmall --for "<what for>"`.
- Run `release ArchBig|ArchSmall` the moment you stop driving the game.
- When a command needs the game for its whole life, run `run ArchBig|ArchSmall --for "<what>" -- CMD`.
- The lock tool's exit codes: 0 is free or done, 75 is held, 3 is the user's hold, 2 is could not look.
- A holder is a process. When the holder ends, the game is free at once. `--force` cuts a live holder, and the cut is recorded.
- `rimflow bridge who|take|release [--host <game>]` and `./bridge` use the same lock and write the ledger's history.
- No tool reads the ledger's history to decide who drives a game.
- The user overrides with `./bridge conductor|free`.
- Under the user's OWNER hold, nobody may take the game until 20 min after the user's last deliberate interaction, `--force` included. If that interaction is unmeasured, the take is refused.
- Only the Conductor window may cut the user's OWNER hold before 20 min, with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "…; lost: …; undo: …"`.
- Never cut the OWNER hold for a flyer's flight.
- A ledger event in seat OWNER carries the user's authority but is not proof that the user's own hands acted. So an agent's `--owner-said` or `--by-card` event does not restart the user's 20-minute clock.
- Nothing reads the user's keyboard or mouse clock. The user's touching, leaving or returning to the machine never gates, delays, yields, requeues or aborts anything; only the deliberate interactions of §The bridge is passed through one file start the OWNER hold's 20 minutes.
- A seat may take a free game, deploy it and restart it. Any seat or role that needs the live game to finish a fix does this. A judge does this too. A mod does not wait a stage for a game that sits unused.
- To take a free game, use `rimflow bridge take --idle-ok --for "<what>"` and `./game --idle-ok --why "<what>" ...`. Each such act goes in the user's daily digest, class `bridge idle`.
- These still bind: the user's OWNER hold, the `./bridge` override, no flyer flight, and never fullscreen or focus the game.
- While the agent holds the bridge, it may start Steam, launch the game or do anything else it needs, without asking.
- A game-state relay is stamp-only: `./game` writes the ledger event and messages no window.
- Other windows read the game state with `rimflow next`.
- To learn what counts as the user's interaction, read the full text in `design/RimMandrake/standing_rulings.md` §The bridge is passed through one file.

## When you run, judge or test a mod in the pipeline

### No mod runs forward on a broken pipeline

- Do not run a mod forward while an open pipeline ticket classed BLOCKS touches a component that the mod's readiness list names.
- Each of these acts runs a mod forward: to switch a mod stage on; to release a stage ceiling (the spend limit of one stage) for the mod; to launch a build, a fix or an in-game visit of the mod.
- Check the mod's path with the mod's readiness list. The readiness list names every component the mod will touch. The readiness list marks each open ticket BLOCKS, RARE or NOT ON PATH.
- Treat a component that you could not look at as never clean.
- Do not ask the user whether to run a mod before its readiness list reads READY. Continue pipeline repair, design text and investigations.
- Full text: `design/RimMandrake/standing_rulings.md` §No mod runs forward on a broken pipeline.

### North-star validation

- The validated hash covers a mod's whole `## north star` section, prose included.
- When north-star prose is false, correct the text and re-validate in the same sitting. Change no code.
- Re-validate on the user's word or as the Conductor's act.
- In a mod's `## north star` section, write only prose that stays true in both validation states, DRAFT and VALIDATED (never "binds nothing until validated"). `modcheck floor --all` measures the state.
- The traps of walk findings, and all other detail: `design/RimMandrake/standing_rulings.md` §North-star validation state (full text).

### A passing bar is an experience, never a tuning number

- Write a bar as a plain sentence about what the player sees or can do. A check is the code that decides a bar.
- No bar pins a yield rate, a stat value, any tuning number or a count of asset variants.
- Test each bar: must it be passed again after we renormalize numbers or add an art variant? If yes, it is not a bar.
- Gate: `src/RimMandrake/rimflow/bar_rule.py`. Full text: `design/RimMandrake/standing_rulings.md` §A passing bar is an experience.

### The judge refuses flaws, not polish

- Before you judge, or write or edit a judge brief, read `design/RimMandrake/standing_rulings.md` §The judge refuses
  flaws, not polish.
- When a judge refuses work, the refusal binds only "close this hole": the hole that it names. Close that hole. Treat the refusal's numbers and methods as suggestions.
- Never change the mod to hit a test's number.

### Each mod has its own Design Version

- In this repo, the unit of the Design Versionᴸ rule (Semantic Versioningᴸ, Convergentᴸ and Divergentᴸ changes) is the mod. The user's fast add (`design/specs/2026-11-28-fast-add-lane/boundary.md`) is the one way a bar joins a locked current version.
- Judge a change to a mod by this repo's judge layer (`standing_rulings.md` §Mod Design Versions): a Problem stays in the current version; Polish goes to the Polish list; a ticket filed as current moves to the next version only by Judge deferral on its two grounds; a review round before a pass is `-rc.N`, not a PATCH.
- The Conductor decides each move to a mod's Polish list (`version/polish.md` in its design folder). The Conductor also decides whether a change goes in the current Design Version or the next. The Conductor decides at filing and does not ask the user, as the user-level rule also says.
- A helper that files a change names its recommendation: current version, next version or Polish list.
- Before a mod's next Design Version opens, its scope is reviewed. The Conductor reviews it with evidence and alerts the user after; it is not one of the six acts.
- For that review, the Designer writes `design/concepts/<Mod>/version/next_version/scope_proposal_<version>.md`. Each block says what the player would see, its size and a recommendation.
- The version opens, and its bars lock, on the Conductor's act (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`) or the user's answer (`--owner-said` or `--by-card`). VERSION.json names that event in `scope_answer`.
- `maturation.py next-version` refuses a next version without that answer and names what is missing.
- Put the git tag `mod/<Mod>/v<version>` on the pass commit of each version that passes. Push the tag.
- To return to a version, check out its tag.
- Full text: `design/RimMandrake/standing_rulings.md` §Mod Design Versions.

### A fast add takes one small idea of the user's to the game

- A fast add takes one small idea of the user for a mod in the Maturation Pipeline from the user's words to a tested change: one bar and one station at the end of the mod's walk map, which is the map the user walks at the stage `his_walk`. The mod does not move back a stage. The idea skips Stage 1 (the Designer), Stages 4 and 5 (the blind challenge) and the coverage judge.
- The Conductor opens a fast add with one command: `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<the user's words>" --design-file <F>`. The command files the ticket, writes the brief and launches one detached worker. With `--dry-run`, the command changes nothing.
- The fast add lane refuses a current Design Version that is not locked (`VERSION.json` state), a held mod, a passed version and a bar with a number. An idea for a passed version goes on the mod's next-version list.
- An idea is small when it is one mechanic or change, with one new bar, no new art and no change to the check of another bar. A count of lines or files never decides it.
- A worker that finds the idea is not small runs `fast_add.py stop`. The idea then goes to the Designer.
- First the offline cases go red. Then one live scene passes on the build and fails on a planted fault, with a row for each in the mod's `test_table.json`. Last, do one sealed fresh read (`fresh_reader.py read`).
- The user's look at the walk decides the idea.
- Two writers on one mod are expected. The worker does not wait for the other run.
- `fast_add.py status <ID>` closes the ticket when all of these hold: the offline cases pass, the live scene's run is recorded or UNRUN with its command, the bar is on the locked version, the station is on the walk map, and the sealed fresh read of the fix exists. A sealed look verdict from `judge_beside.py` that covers the fix can take the place of the fresh read.
- Full text: `design/RimMandrake/standing_rulings.md` §A fast add takes one small idea of his to the game. Page: `design/specs/2026-11-28-fast-add-lane/boundary.md`.

### Each mod version gets one blind round, on new tests only

- The full pipeline runs one blind round (Stages 4 and 5) for each mod version.
- The round challenges only the checks of the bars that are new or changed in that version.
- Every bar is in scope in two cases: a first version, which has only new bars, and a version whose previous version cannot be read.
- The judge repairs each Problem in the round, test first.
- The round exits when it is done and each repair has its fresh validation.
- A second round opens only on the Conductor's decision. A return to the stage after the round opens no round.
- Full text: `design/RimMandrake/standing_rulings.md` §One blind round per mod version, new tests only.

### A stage is a report card; a run does not end for a stage

- Use report cards in the full pipeline for every mod version. Each card has an exit check that a program reads.
- A complete card is not a reason to end a run, to start a new run, to read the mod again or to load the game again.
- One builder run holds a mod version from its first build card until its cards are complete or the run meets a real stop.
- A real stop is one of these: the user's hold or a `pipe off`; the leave line of the account in `./acct`; the spend stop of the run or the stage ceiling; a system failure; nothing left but the user's walk or one of the user's other five acts.
- On a full context, the run saves its state, and a fresh session of the same run goes on.
- A thing that only a later stage can decide never holds a stage back. Examples: a live scene that has not run on a game yet, and a bar that only the user's walk decides. The stage hands that thing to the later stage as owed work, and the stage exit reads met for it.
- Start a judgeᴸ as a separate context beside the run.
- A judge that refuses a mod for a fault of the mod fixes the fault, test first. A new judge that saw nothing of the fix or of the fixer's reasoning then validates the result. For a mod's line items, the judge loop runs until a judge passes; pipeline code and the coverage judge keep one look and one check of the repairs (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`; `design/specs/2026-11-13-maturation-pipeline.md`).
- A judge owes a look only to a bar that is new, changed or touched. Do not look again at a bar that an earlier walk passed and that nothing touched, even for a possible pixel change from a shared drawing file: let play reveal that change.
- A new judge may be a fork of a prepared judge session. A prepared judge session has read its brief, the bars and the rules, and holds no evidence of the work.
- No builder judges its own work. No judge has an exchange with the builder before its decision.
- Design: `design/specs/2026-12-01-stages-are-report-cards/design.md`. Full text: `design/RimMandrake/standing_rulings.md` §A stage is a report card.

### A small change can land after an offline check

- Land a Tweak with `./tweak <Mod> -m "<change>" <edited paths…>`. A Tweak runs the related offline checks and lands with no blind read, code included. A Tweak that changes a mod's C# file marks that file unread on its receipt for `gemini_scan_census.py` (`design/specs/2026-12-01-tweak-process/boundary.md`; `design/specs/2026-12-03-gemini-scan-census/boundary.md`).
- `./tweak` runs only the checks that its changed mod inputs need (XML parse, static-state, settings, launch gate, texture), one at a time. `./tweak` lands through the shared push lock, the pre-push hooks and the same-mod landing fence, and does not wait for a `./publish` tree-check slot.
- Use `./publish` for pipeline files.
- Use `--deploy <Game>` to plan and copy the landed mod to that game's Mods folder.
- A Tweak adds zero bars and keeps the version, stage and walk state. A Tweak lands one receipt, `design/concepts/<Mod>/version/tweaks/<id>.json`, with the Design Version, paths, check readings, readers, date and deferred observations for a later large change. A look at gathered visual Tweaks (`walk_stage.py tweaks <Mod>`) is optional and creates no station.
- Take an eligible new bar and station through fast add. Take failed bars, higher-risk changes and live evidence through the full pipeline.
- Full text: `design/RimMandrake/standing_rulings.md` §A small change can land after an offline check. Command and boundary: `design/specs/2026-12-01-tweak-process/`.

### A version heavy in visuals or UI offers the user an early look

- The Designer marks such a version with an `Early look:` line in the concept's `plan.md`.
- The first in-game visit of a marked version makes one keeper save with a grid key.
- The Maturation page then shows "early look ready" under "Ready for his review".
- A ready save, a skip and a look with no words hold nothing: the pipeline does not wait for them, and no exit reads the look.
- The Conductor offers the look when the user is at the desk. When the user has no time, record the skip.
- The user's words from a look go to the mod's next builder as findings, one for each fault.
- A fault that the user names starts its fix the same day, beside a live pass.
- The next in-game pass whose rows count toward the stage exit waits for the fix (`early_look.py resolve`).
- The Maturation page shows each open fault with the hours since the user named it.
- The early look does not replace the user's walk.
- Tool: `src/RimMandrake/rimflow/early_look.py`. Full text: `design/RimMandrake/standing_rulings.md` §The opportunistic early look.

### The test is built with the item; the live tests come last

- The run that builds an item writes the item's offline selftest and the PASS and FAIL readings of its bar for the live plan's matrix; the dense live plan holds the scenarios (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 3; `design/specs/2026-12-03-live-plan-before-live-card/boundary.md`).
- Take a mod version through four steps, in this order. Do not start a step before the step before it is complete. First, the build: all the code, defs and settings of the version. Second, the offline tests: all of them, green. Third, the live plan: one page, `design/concepts/<Mod>/version/live_plan.md`, landed. Last, the live pass: the first pass runs every scenario of the plan once, and the Stage 6 exit counts the newest standing verdict of each check from any visit (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6). A judge beside the game may fix the mod inside the pass, in the same game (§A fresh judge may judge beside the live game).
- The live plan page holds three things, written before the run: a matrix of bars against scenarios, the smallest set of scenarios that decides every locked bar, and for each scenario the readings that mean PASS and FAIL. `live_plan.py draft <Mod>` writes the frame of the page. Check the page with `live_plan.py check <Mod>`.
- Make each scenario dense. A dense scenario stages one place where many bars act at the same time, and it decides each of them. Scenarios may overlap.
- `python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` reads OPEN only when three things are true: the Offline build card is complete, the Blind challenge card is complete, and the live plan is landed and decides every locked bar. `maturation.py live-row` refuses a run that the gate refuses. The tick does not move a mod into in-game acceptance without the plan.
- After a pass, make the repairs that the pass did not make offline, as one batch.
- For a live pass, deploy the mod list in `design/concepts/<Mod>/version/small_list.json`.
- Record each live run with `maturation.py live-row`. The Maturation Pipeline's in-game acceptance stage (Stage 6) counts that run.
- If no game can take the pass, record each scenario UNRUN, with its command.
- A fast add and a Tweak keep their own rules. A fast add's live scene joins the mod's live plan.
- Full text: `design/RimMandrake/standing_rulings.md` §The test is built with the item.

### A fresh judge may judge beside the live game

- A run that holds a game with a scene staged starts a fresh judge then: a run that did not make the work. Do not reload the game. Do not stage the scene again.
- The fresh judge gets the captures, the state reads and the bar from `judge_beside.py`. The program builds the packet and takes the live evidence. No builder words enter.
- Before its decision, every fresh judge gets nothing of the builder's reasoning, theory or verdict.
- After its decision, a judge that refuses may ask questions and fix in the same game, test first.
- A new fresh judge checks each repair.
- The builder keeps the game until the last judge has decided.
- For a mod's line items, repeat the judge loop via forks until a judge passes. Stop on any of these:
  - a circle: a broken earlier fix, a repeated fault key, or line items that alternate on a shared file;
  - the card's spend line (the stage ceiling, `stage_ceiling_tokens`);
  - a real stop (`judge_beside.py`).
- The rule of a fresh judge beside the live game does not change the blind round of a version (Stages 4 and 5), the fresh reader of a code fix or any other blind boundary (§Touching code has a cost).
- The step, its mechanics and their cost: `src/RimMandrake/rimflow/roles/builder.md`, the block "The fresh judge beside the game". Full text: `design/RimMandrake/standing_rulings.md` §A fresh judge beside the live game.

### Each design answers "offline simulation: yes or no, and why"

- Answer "offline simulation: yes or no, and why" in writing in three places: each design of a new mod, each scope proposal page of a next version, and the boundary page of new pipeline machinery that is a state machine.
- The Designer writes the answer for a new mod in the concept's `plan.md`.
- A yes names what the simulation covers and its form. A no gives the reason.
- Prefer the real code against a fake clock, a fake machine or a fake game. When the simulation copies the logic instead of running the real code, check the copy against live readings.
- The answer moves no bar of a current Design Version.
- Full text: `design/RimMandrake/standing_rulings.md` §Each design answers "offline simulation: yes or no, and why".

### A live test declares its kind

- A scene is one staged live test. A run is one play of a scene. Before a scene's first run, state its contract: claim, entry point, valid opportunity, success, forbidden effects and end. Full text: `design/RimMandrake/standing_rulings.md` §Live tests have three kinds.
- **Kind A, deterministic.** A scene with no tag is kind A. One valid run decides: PASS or FAIL. Do not use a count such as "4 of 5".
- **Kind B, stochastic.** After an attempt to control each thing that spoils the run, the opportunity is still uncertain, or the result is random by design. Look for evidence of success. Write the budget of runs on the scene before the first run.
- One SUCCESS passes a kind B scene if no run on the same claim and build is a MOD FAILURE or UNRESOLVED.
- When the budget of a kind B scene with no X of Y ends with no SUCCESS, the verdict is INCONCLUSIVE. INCONCLUSIVE is not PASS and not FAIL.
- For a random-by-design result, write X in Y valid opportunities and mark `x_of_y_mark` as `needed` or `guard` before the first run. A marked shortfall decides itself, and only an unmarked shortfall escalates to the Conductor (`src/RimMandrake/rimflow/roles/designer_scene_contract.md`; `design/specs/2026-11-23-live-kinds-exit-reader/boundary.md`).
- **Kind C, intermittent hunt.** A hunt is temporary. A hunt looks for evidence of failure. Never make a hunt part of a mod's final acceptance tests.
- Put the evidence for a B tag or a C tag on the scene. Tag B names what spoils the run, what was tried to control each thing, and why that was not enough. Tag C names the symptom, the count of sightings and of opportunities, and the trace.
- Class each run as one of seven outcomes: SUCCESS, MOD FAILURE, RANDOM MISS, ENVIRONMENT FAULT, APPARATUS FAULT, UNRESOLVED, COULD NOT LOOK. RANDOM MISS: a valid opportunity with an allowed miss. APPARATUS FAULT: our script, our tool or our staging spoiled the run. UNRESOLVED: something went wrong and nobody knows why. COULD NOT LOOK: the run gave no reading.
- When you read a scene's outcomes, let only SUCCESS speak for the mod. No other outcome needs a later pass to cancel it.
- Class a run as ENVIRONMENT FAULT only when the record shows that something outside the tested behaviour spoiled the opportunity. If the mod could have spoiled the opportunity, class the run UNRESOLVED.
- Class any run that shows a forbidden effect as a MOD FAILURE.
- One UNRESOLVED run holds the scene's pass until someone classes the run.
- Open a hunt when the fault is serious (one sighting is enough) or is seen again. Never open a hunt silently. Tell the Conductor what happened, why it matters, the next step that tells two causes apart, and the cost of that step.
- When a run names a thing that spoiled it, try to remove that thing. Lean towards building a tool that holds that thing still.
- Stage each scene with Minimum Force: the least force that makes the scene affordable and reliable, and that leaves to the mod every decision that the scene claims to test.
- The cheapest test that decides the bar is the test. Show on the scene or check why a cheaper, faster, simpler test cannot decide the same bar (`cheaper_why` in the test table).
- Replace a test that we cannot afford with a less expensive test of the same bar. Do not keep running it.
- Do not stage a raid in a test unless the function of the mod itself is about raiders.
- Raid tests are paused. Mark a scene that stages a raid with `stages_raid` in its test table. Start no such scene while the pause is on (`raid_pause.py show`). Full text: `design/RimMandrake/standing_rulings.md` §The cheapest test that decides the bar.
- Treat season-long or weeks-long play as play testing. Such play is not an acceptance test, not a bar and not part of the user's walk. Full text: `design/RimMandrake/standing_rulings.md` §Season-long play is play testing.
- For live-test order and Stage 6 exit counting (first pass runs every scenario once; Stage 6 exit counts each check's newest standing verdict from any visit), see `design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6.

### Spare capacity: finish, then strengthen, then explore

- When the planned work runs out, spend the rest on finishing, then strengthening, then exploring. Stop finishing or strengthening at a conditional pass: hours of testing that find no issues, or only weak issues that already had several fix rounds. A conditional pass never passes a mod's version. Full text: `design/RimMandrake/standing_rulings.md` §Spare capacity.

### Broken tests are expected

- When a test fails, suspect the proof, harness, site, sandbox and contract alongside the code, and attribute the failure before any rework. The run that finds an instrument fault repairs it; the item waits without a strike. Full text: `design/RimMandrake/standing_rulings.md` §Broken tests are expected.

## When you write or review code

### After a change, only the checks that the change touches run again

- This rule applies at every stage: the offline certificate, a blind cycle, an in-game visit, the walk build match, the nightly and `./publish`.
- A change touches a check when the change touches something that the check reads or exercises. Only those checks run again.
- A first version starts with all its applicable checks.
- A row made on an earlier build still counts when nothing that its check reads or exercises changed. Do not send a whole table back because the build hash moved.
- When the relation between a change and a check cannot be read, that check runs again.
- Run a full pass only as a named act with its reason, never as a default or a safety step.
- At `./publish`, whole-tree checks name their inputs. A check runs when its inputs, its file or an import changes.
- A whole-tree check that is already red on origin rings its alarm. `./publish` refuses a change that touches the cause or adds a failure. Publish selection and evidence: `design/specs/2026-12-01-publish-door-delta/`.
- Never tell the user that all checks must run again after a small change. Name the checks that the change touches.
- A test declares the files or parts that it reads, never a whole folder, tree, suite or `*`. A check that truly reads a whole unit states why in `whole_why`.
- A guard refuses a new whole-unit declaration at the edit, at the tools that add rows and at `./publish`. The guard marks a ticket whose acceptance test names a whole suite or no test: `design/specs/2026-12-04-tests-name-their-part/boundary.md`.
- Full text: `design/RimMandrake/standing_rulings.md` §After a change, only the checks that the change touches run again.

### Touching code has a cost; if you see it, do it

- Apply this rule as a fixer, a reviewer or a judge. As a pipeline monitor, apply it before you file. The rule covers every open ticket, whatever its age.
- Test 1ᴸ comes first, before you touch code, a def, a test, a hook or a brief. Show that someone would care about the fix. One of these must be true: the finding is significant, and ordinary operation reaches it; a failure happened; the ticket has a red test that shows misbehaviour, a wrong result or a failure. A test that only restates the ticket is not a go. Test 2 never makes a fix that fails test 1 worth it.
- A real risk that a run is voided always passes test 1. A real risk is a failure that happened, or a concrete case in normal use. A rare failure that a page lists as not survived is not a real risk until it happens once.
- A finding that fails test 1 gets no ticket. If it is in a file that your run changed, do it now by the polish rule. Else write one line on `polish.md`, or in your report.
- Drop an open ticket that fails test 1 with the reason `not worth the touch: <why>`.
- The polish rule: a run that changes a file does the polish of that file in the same run. Do the polish before the fresh reader reads the changed file, so that the polish adds no second read.
- A Work Bundle also takes each open line of the `polish.md` of its mod or its subsystem that names a file that the bundle changes. The worker does the line and removes it from `polish.md`.
- Write a polish line in three cases only: the line names a file that the run did not change; the line names a concrete risk after `risk:` (this change, this possible wrong result); the change would move a bar, is a new feature of the mod, or is one of the user's six acts.
- A blind judge that sees a fault fixes the fault in its run, test first. A new blind judge, a run that did not make the fix, then validates the fix. A judge that fixed is no longer blind to that fix. For a mod's line items, the judge loop repeats via forks until a judge passes (stopping only on a circle, the card's spend line or a real stop, `judge_beside.py`); for pipeline code, one fresh reader reads the fix once (no third read).
- A pass never waits for a polish line that names a file that nobody changed.
- Make each polish change its own commit, with a subject that starts `polish:`, so that a regression can be traced and reverted.
- Make no polish change that the run's own tests do not cover in a file that the run did not otherwise change.
- In a helper run, `./publish` refuses a new polish line that names a file of the run's changes and has no `risk:` or `record:` part, and hands the line back to the run (`polish_door.py`). Then do the polish, remove the line, and publish again.
- Test 2: when you, the fixer, find a fault, fix it in this run, test first. Hand the fault on only with test-2 evidence, and write that evidence on the ticket. Test-2 evidence is one of these: your verdict must stay independent of the work; you lack the tools or the access; the fix is not known after a real attempt, and you name what you tried; the fix needs one of the user's six acts, or it changes a north-star bar; another live run holds the files.
- A large task, a long run or a full context is not test-2 evidence. A fresh session goes on from your notes.
- When code needs the statement or the evidence list of this rule, use the one copy in `src/RimMandrake/rimflow/fixer_rule.py`.
- In a helper run, `rimflow file` and `spawn` refuse a work ticket (exit 6) with no `--not-now "<class>: <evidence>"`. Then do the work and give `--did-it <sha>`, file with `--not-now`, or give `--not-worth-it "<why>"`. The Stop hook keeps the run until each refusal has one of these.
- Fix a fault in the sitting. The agent that classes a check wrong repairs or removes it in the same sitting and runs it again, without touching the mod. "My verdict must stay independent" and a long task do not excuse a wrong check or scene. Neither a fault nor a wrong check sends the mod back.
- Class each failed or unmeasured check first: the mod is wrong, the check is wrong, or the staged scene is wrong.
- Repair a wrong check or scene only if a bar would go undecided without it. Remove a check that no bar needs from the test table, and delete it when nothing else names it. Write one line that starts `record:` on the mod's `polish.md` as the record. File no ticket.
- "A failure happened" does not by itself make a wrong check worth the fix.
- When a judge repairs a check, ignore whether the evidence in hand will pass or fail. Show that the fair check can pass and fail at relevant thresholds.
- For every other sitting repair, show the check FAIL on a planted fault or known-bad state and PASS on the real build. Record both readings beside the row.
- A needed check whose repair cannot be shown both ways stays not counted (UNMEASURED), never PASS, and keeps an owner.
- When the mod is wrong and the judge or driver can fix it, fix it in the sitting: a before/after test (red on the parent, green on the fix), the fix, and the check shown passing. Then one fresh reader, a run that did not make the fix, reads only that fix, once.
- When a line item (a bar with the check that decides it) fails after its report card completed, each card whose exit reads it reads open until its rows are green. The same run repairs it; no stage record moves back and no run ends (`report_cards.py`).
- Of the sitting's faults and checks, file only a mod fault that could not be fixed in the sitting, or a bar left undecided. File it with the evidence why, before the run ends.
- A run that edits a deciding test records its red run with `maturation.py red-seen` before it closes.
- A resume never crosses a blind boundary. A blind judge, the fresh reader of a fix, an examiner, a challenger and the coverage judge always start fresh.
- Fix tickets with one cause, or in the same files, in one run.
- A brief that reviews, judges, audits or files findings states three things: the level that is enough; when to stop looking; the polish route, which files no ticket.
- Full text: `design/RimMandrake/standing_rulings.md` §Touching code has a cost; if you see it, do it.

### Code is clean when its promises are tested

- A file of any code (mods, defs, C#, tools, hooks and pipeline machinery) is CLEAN when three things are true: a page of promises names it, each promise has a test of the same name, and those tests pass. The page is `design/specs/<component>/boundary.md`, which says what the code accepts, which failures it does not survive, and what it promises.
- To measure whether a file is clean, run `python3 src/RimMandrake/Utils/code_review_status.py check <path>`, which reads CLEAN, DIRTY, UNREADABLE or NO PAGE.
- For a file inside a mod, the mod's locked bars are its page. The test table rows that decide each bar are its tests.
- A full-file review that finds nothing does not make a file clean. Two meanings stay apart. PAGE-CLEAN, which is what CLEAN means: each promise has a passing test (`check`). READ-CLEAN: a cold read of these bytes found nothing significant (`mark-clean`, read by `check --record`).
- A finding is significant when it is measured to break a stated promise or cause a failure. A finding is also significant when it is predicted to do so with a concrete case (this input, this wrong result). A prediction with no concrete case is not significant.
- The reviewer fixes a significant finding in the same job. First write a test and see it fail. Then fix the code and see the test pass.
- Before a run that fixes code ends, one fresh reader who did not make the fix reads the fixed file once. Run `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`, which runs the read, waits for its sealed result, and can run longer than the 10-minute limit of a tool call, so start it with a longer limit. A fix that already has the sealed verdict of a `judge_beside.py` look needs no second read. If the fresh reader finds nothing significant, the review is over.
- If the fresh reader also finds a significant thing, the reader fixes it by the same test rule. Then the reader flags the file with `code_review_status.py flag <path> --why "…"`. Nobody reviews a FLAGGED file again. There is no third read.
- A test gap does not flag a file. In a test gap, the code keeps the promise, but no test would go red if the code broke it. The reader writes the test (red on a planted fault, green on the real code) and marks the files clean.
- Selftest hygiene (a temporary folder left on exit, an unisolated environment variable, a weak assert) flags a file only when the test writes live state or reads red on correct code. Other selftest hygiene is polish or a test gap.
- A rare input (an absent ledger, a malformed argument, a missing `/proc` root) flags a file only when a call site, a documented command or a failure that happened makes that input. Otherwise the hardening is polish.
- About weekly, examine the flagged files (`code_review_status.py list --flagged`). For each file, ask: must the definition of significant change, or is this code really unstable?
- Write a nit in a file that the run did not change as one line on `polish.md` beside the page.
- A new ticket must cite a broken promise or a failure. File one ticket per source event, never one per symptom.
- Code with no page reads NO PAGE, not DIRTY, and gets its page when someone next changes it, or when it is on a mod's next-step path. Do not write pages for untouched code.
- Before you write new pipeline code, write its page. Pipeline machinery is any file that `pipeline_files` matches in `src/RimMandrake/Utils/pipeline_tests.d/`.
- The `pipeline_files` list and `boundary_pages.d/` hold one file per row. Add a row with `python3 src/RimMandrake/Utils/shared_lists.py add-test|add-file|add-page`.
- New pipeline machinery gets the same blind read as a fix: include the new files in the paths of `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`.
- Codex and GPT may review pipeline code. Each such review uses `src/RimMandrake/rimflow/roles/code_review.md`, or a prompt that carries the same significance rule, stop level and polish route. A finding that is not significant is one line on `polish.md`, under the polish rule. Such a finding is never a ticket.
- When a run reads a Codex review, the run judges each Problem by the significance rule itself. Codex calls rare inputs Problems.
- The Gemini worker on the Work Desktopᴸ reads each pipeline file that it has not read at its current bytes. A fix or a build of a pipeline item comes before this read. Count: `python3 src/RimMandrake/rimflow/gemini_scan_census.py`. Full text: `design/RimMandrake/standing_rulings.md` §A boundary page before pipeline code, its item "Gemini reads every pipeline file that it has not read".
- Before you spend a review on a file, check that the file is still reachable.
- Full text: `design/RimMandrake/standing_rulings.md` §Code is clean when its promises are tested, and §A boundary page before pipeline code.

### Wrap-up is a script, never a request

- When a wrap-up step matters, make it a scripted step or a check that runs after the agent, never an instruction to the agent. Full text: `design/RimMandrake/standing_rulings.md` §Wrap-up is a script.

### Rule prose can change without stopping a landing

- A test that compares rule prose with code text does not require wording, headings, sections or a file size in `CLAUDE.md`, a lesson or a `SKILL.md`. Checks for named harms, such as retired commands, stay. Full text: `design/RimMandrake/standing_rulings.md` §Rule prose can change without stopping a landing.

## Compact Instructions

- When this conversation is compacted, idle or not, the summary must keep the seven things below. Keep quotes word for word.
- Keep every open `NEXT:` pointerᴸ, with its item ID (`` `ID` — state; NEXT: <action> ``).
- Keep every lesson from this session that is not yet filed with `lessons.py add`.
- Keep every ruling of the user that was quoted word for word in this session, with its date.
- Keep the bridge holds and the game state. The bridge holds are who drives each game and for what, from `game_lock.py query all`.
- Keep the running subagents: name or ID, task, and what each one writes where.
- Keep the uncommitted or unpushed paths.
- If nobody said **HANDOFF READY** since the last commit, write the line **HANDOFF OWED**.
- After a compaction, take each ruling's date from disk: `python3 src/RimMandrake/rimflow/owner_rulings.py --grep <words>`, or the ledger's `--owner-said`/`--by-card` events. Never take the date from the summary or from today's date.
- When a session resumes from a summary with the line HANDOFF OWED, the session writes the handoff first. If necessary, write it from the transcript on disk.
