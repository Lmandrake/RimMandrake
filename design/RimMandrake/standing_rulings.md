# Standing rulings and process detail — full text

`CLAUDE.md` keeps a one-line rule and points here. Each entry states what is true now; when a line becomes false, delete it at once rather than annotating or superseding it in place. No entry carries dates, user quotes, `Ledger:` lines, or incident stories (provenance lives on the ledger and in commit messages).

## The Conductor speaks with the owner's authority

- Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor speaks with the user's authority").

## Only the user's acts stay his; the Conductor may do the rest, mindfully

- Full text: `design/RimMandrake/delegation_policy.md` §1, §2 and §5.

Enforced by: `src/RimMandrake/rimflow/conductor_acts.py` (refuses the Conductor window each kept act) and `.claude/hooks/block_delegated_cards.py` (reviews each card bound for the user)

## North-star validation state

- Measure validation state with `modcheck floor --all`; never write validation state as static prose.
- Do not casually edit the `## north star` section of a mod: the validation hash covers the entire section, including explanatory prose, so editing text reverts the checklist to `DRAFT` and stops enforcement. Bar-scoped hashing is declined.
- Write only state-independent prose inside `## north star` (for example, never write "binds nothing until validated").
- When text inside a hashed `## north star` section is false, correct it and re-validate in the same sitting. Re-validate on the user's word or as the Conductor's recorded act (`design/RimMandrake/delegation_policy.md` §2). Never leave false text standing to protect a hash.
- `modcheck/cli.py validate <Mod>` requires both `state:` and `validated-hash:` header lines (blank values are valid) and refuses any section that parses to zero bars. Omit `--owner-said` for a dry run that writes nothing.
- Drop as stale an open mod ticket whose only owed criteria are `GREEN-MIN` or `GREEN-FULL`, and keep its `validation.py` on `main` for later report-card work. Leave a ticket of a mod on the user's hold, and a ticket with an owner block, until the hold or block lifts.
- Keep a ticket that also owes other criteria open for those criteria; the retired level no longer blocks it. Keep a non-mod integration ticket that owes `GREEN-FULL` under its integration-phase or owner block.
- Keep `GREEN-MIN` and `GREEN-FULL` readable in `src/RimMandrake/rimflow/model.py`, so that old ledger events replay.
- Scope: mods validated through `modcheck/cli.py validate` (`## north star` sections).
- Enforced by: `src/RimMandrake/Utils/modcheck/cli.py` (`validate`, by hand).
- Root line: `CLAUDE.md` §Where the full text lives.

## In-game LLM access is the Claude Code CLI, never a hosted API key

- Every mod that calls an LLM (the Oracle, the raid-redesigner, and future consumers) shells out to `claude -p` as a subprocess. Launch `claude -p` via `System.Diagnostics.Process` from Mono/Unity on Windows and read stdout on the existing off-tick `Task`-based async/timeout/kill-switch pattern.
- Never make HTTP calls to an OpenAI-compatible endpoint; ship no base URL, model string, API key field, or local Ollama fallback in code or Mod Settings.
- Keep the two laws of `design/RimMandrake/llm_ingame_wiring_spec.md` unchanged: text/menu authority only, and the game stays whole when the LLM is absent.
- Claude Code installed and logged in on the user's machine is an environment prerequisite, not a Mod Setting.
- Scope: `src/RimMandrake/Oracle/` (`OracleClient.cs`) and every mod that invokes an LLM in game.
- Enforced by: `src/RimMandrake/Utils/llm_transport_lint.py` (the publish door, on a change to any C# file), for the ban on an HTTP client, an LLM endpoint, an API key and a base URL. No program checks the two laws.
- Root line: `CLAUDE.md` §In-game LLM access is the Claude Code CLI.

## A pit is a SUPERDEEP cell, not a building

- Model a pit as depth 4 on the D/F (depth and liquid fill) grid primitive defined in `design/RimMandrake/flowworks_mod_definition.md` (§20 and §21).
- Restrict pit fittings to spikes alone. Model oil and poison as `FluidDef`s. The oubliette is cut.
- Treat an enclosed superdeep area as a room; it becomes a prison room once a bed is placed inside.
- Pit escape follows creature climb capability and ladders (`design/RimMandrake/relative_depth_climb_design_2026-10-12.md`); `capture down` and `convert down` act from the lip when a trapped creature cannot leave. Temperature is the softening mechanism.
- Ship the FlowWorks door family as two stuffable defs (never three).
- Treat `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` as authoritative over `design/RimMandrake/pit_superdeep_collapse_spec.md`. Read that record before acting on the spec.
- Scope: FlowWorks pit, ladder, and door-family design and code.
- Checked by: FlowWorks offline and live validation (`src/RimMandrake/FlowWorks/`).
- Root line: `CLAUDE.md` §A pit is a SUPERDEEP cell.

## Shipping names are three-tier

- Full text: `design/RimMandrake/biome_rulings.md` §Shipping names are three-tier.

## Every mod ships superb Mod Settings

- Ship every mod with a real settings screen providing:
  - an on/off switch for each major feature or mechanic, on by default and free of biome-gate conditions (for biome-mechanic switch rules, see `GUIDING_PRINCIPLES.md` §1);
  - tuning sliders or fields where a number defines the player experience;
  - defaults matching the shipped behavior;
  - graceful degradation so the game still works when every switch is turned off;
  - a clear label on any toggle that takes effect only on a newly generated map.
- For biome-mechanic testing and converting legacy "Enable outside this biome" switches, read `GUIDING_PRINCIPLES.md` §1.
- Scope: every shipped mod, with no exceptions.
- Checked by: `src/RimMandrake/Utils/selftest_settings_screens.py`.
- Root line: `CLAUDE.md` §Every mod ships superb Mod Settings.

## Biome mechanics work by their conditions

- Full text: `GUIDING_PRINCIPLES.md` §§1–5 (with conversion list in `design/specs/2026-11-21-guiding-principles/conversion_list.md`).

## Direct Sun — one model, a pure function of geometry

- Model Direct Sun as one planet-wide heat load feeding vanilla felt temperature and vanilla Heatstroke (no new hediff): `felt heat = 55 °C * sin(sun elevation) * weather sun factor * strength dial`.
- Derive sun elevation solely from the map tile's position on the planet (fixed sun position on Utinni; on a day/night world, follow the clock or switch Direct Sun off). Never vary sun strength or shade by BiomeDef field, heat kind, or per-biome number.
- The altitude of the map's tile makes Direct Sun a little stronger, by one formula for every tile of the planet. A cloud that opens (the Contagion's Burn) only lets Direct Sun through: it has no harm of its own.
- Compute shade strictly from geometry. A roof is a lid raised on 3 m walls: a low sun slants in under its open side, and its shade falls on the ground beside it. A parasol covers its carrier at every sun angle. Structures and rock cast shadows whose length grows as the sun drops. One plant throws one shade, in its own shape. The shared part One Light computes it, and heat reads the same number: `/home/mandrake/hansolo/concepts/Light/DIGEST_SunAndPlants.md`.
- Shade gear is parasols and roof structures (a tent is any quick roof); the standing sun shield is not a shade item.
- Keep ambient heat (including volcanic, steam, and hot-fog heat) as vanilla air temperature on the thermometer; shade never changes the thermometer. One exception, by the user's card of 2026-12-22 ("Keep the heat, make shade save you"): where a land adds heat to its own air and asks for it in its def, a person under great tree crowns does not feel that added heat.
- For hot water as physics (not a Scald exception), read `design/RimMandrake/biome_rulings.md` §No biome-specific sun or heat.
- Ensure no animal or pawn ever vanishes without a readable sign.
- Where Direct Sun ships (merged into Baroque Biomes or stand-alone) is the user's open question, kept in `design/concepts/DirectSun/plan.md`. Baroque Biomes requires Direct Sun either way; until the user decides, no work builds the stand-alone split or removes that option.
- Scope: Direct Sun, Baroque Biomes, and all biome defs and patches under `src/`.
- Checked by: no BiomeDef or patch under `src/` carries `heatKind`, `heatOffsetC`, or any per-biome sun field; equal-elevation selftest across biomes.
- Root line: `CLAUDE.md` §Direct Sun — one model, a pure function of geometry.

Enforcement: none, no program reads this whole section; the selftest that §Checked by names covers the biome fields, and the altitude test comes with the next Contagion build (`~/hansolo/runs/Contagion-20261222T180407Z`)

## Every DLC is assumed

- Treat all five RimWorld DLCs (Royalty, Ideology, Biotech, Anomaly, Odyssey) as hard prerequisites of design, shipping, and testing, equal to the base game.
- Never design, build, file, review, or test a DLC-absent fallback or degradation path, and never raise a missing DLC as a defect, risk, or open question.
- Keep `MayRequire` on mod guards for load safety; on a DLC, `MayRequire` is harmless and proves nothing about DLC-absent support.
- Include all five expansions in every test mod list (`dlc: True` across all `modset_builder.py` tiers). A tier's `want` list may narrow loaded mods for isolation, never loaded DLCs.
- Scope: all mods, designs, reviews, and test mod lists.
- Checked by: `src/RimMandrake/Utils/modset_builder.py`.
- Root line: `CLAUDE.md` §Every DLC is assumed.

## Art runs on its own schedule

- Treat art as its own class of work: the game-work pause, `mod_pipeline.advancing`, and a mod hold do not block art pipeline runs, art judging, or `art install`.
- On a held mod, `art install` may edit only the def lines that name or size the installed texture; builds, tests, live runs, and stage advances stay held. An explicit `./pipe off <Mod>` still stops that mod's art.
- Kept-art replacement and its four open exceptions follow `design/RimMandrake/delegation_policy.md` §2.1.
- Scope: art pipeline runs, art judging, and `art install` across all mods.
- Checked by: `src/RimMandrake/Utils/art/art.py` and `src/RimMandrake/rimflow/mod_owner_hold.py`.
- Root line: `CLAUDE.md` §Art.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Any slot may be queued for a redraw

- Allow queuing a redraw for any texture slot: missing art, stand-in, donor picture, our own picture, or user-kept art. No queuing tool judges slot art state before filing a job.
- Search existing regenerated and ruled art before queuing (§Check for existing regenerated art before queuing more).
- Installation protection over kept art is enforced at `art install` (`design/RimMandrake/delegation_policy.md` §2.1).
- Scope: art queue filing tools and agents queuing texture redraws.
- Checked by: `src/RimMandrake/Utils/art/art.py` (`install`).
- Root line: `CLAUDE.md` §Art.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Draw order

- Where two things overlap, draw the more southern one in front, always, for ALL objects in the game: people, animals, corpses, plants, buildings, doors, items, chunks and fire, of every size, with every part that their comps draw. "More southern" is the south edge of the thing's cells. The rule is one small mod, South Draws Front (`src/RimMandrake/SouthDrawsFront/`, package `mandrake.rm.southdrawsfront`, setting "Southern things draw in front"). It changes the order of drawing and nothing else.
- Out of the order are only flat ground (floors, filth, conduits, small ground plants), what is in the air (motes, gas, projectiles, falling and flying things), signs for the player (blueprints, overlays, labels, lines), weather, light, roofs and fog, and the named exceptions. The mod's `README.md` §What is not in the order gives the reason for each.
- Every game that we play or test loads it. `src/RimMandrake/Utils/every_list_mods.py` is the one list of such mods: the mod-list builder, `small_list.py check` and each game launch read it, so a new list needs no line of its own.
- Give a standing thing any altitude layer from LowPlant to PawnState, and draw its parts at vanilla's heights: the mod puts them in their row. Do not lift one thing over others with a high layer or an own height. `python3 src/RimMandrake/SouthDrawsFront/draw_order_census.py` lists every kind of ours, of any size, that the order does not reach; a kind that must stay out needs a line with its reason in that file.
- Unexplored rock does not cut a large plant: a plant larger than one cell that stands on explored ground shows its whole picture over the fog, in the light it stands in, and a plant that stands in the fog shows nothing. The same mod does this (`CrownsOverFog.cs`, setting "Big plants stay whole beside unexplored rock", RimWorld 1.7).
- Scope: every object, game-wide.

Enforced by: `src/RimMandrake/SouthDrawsFront/selftest_south_draws_front.py` (the C#, at the publish door), `src/RimMandrake/SouthDrawsFront/selftest_south_draws_front_scenarios.py` (every kind against every kind, by hand), `src/RimMandrake/SouthDrawsFront/selftest_draw_order_census.py` (our defs, at the publish door), `src/RimMandrake/Utils/selftest_every_list_mods.py` (the lists).

- Root line: `CLAUDE.md` §Draw order.

## Correctness outranks seat ownership

- Full text: `infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership.

## Inaccurate material is DELETED, not superseded-in-place

- Delete wrong or dead content outright rather than annotating or superseding it in place; git holds history.
- Repair every inbound reference in the same change.
- Use a one-line successor pointer only when content moved to another file. Never place a pointer banner above wrong text left in place.
- Write every entry in present tense stating what is true now; "not my file" does not excuse leaving false text.
- Single-source a copy only when a generator enforces it; where only discipline would maintain a copy, write a pointer instead.
- Scope: every guiding document, spec, item prose file, and doc in the repo.
- Enforcement: none, no program can decide that a statement is wrong; the one that finds it deletes it.
- Root line: `CLAUDE.md` §Correctness outranks seat ownership; wrong material is deleted.

## Git

- For seat clones, the read-only `D:\Luke\dev\RimMandrake` mirror, `./publish`, `land.sh`, `./sync`, worktrees OFF, per-writer state, Windows builds (`winbuild.py`), `.srchash` DLL pairs, and `archive/*` tags, read `design/RimMandrake/GIT_WORKFLOW.md`.
- **Clone pool (16 clones and disk floor):** when more than 4 writers work concurrently, they may use a pool of up to 16 reused clones via `scratch_clone.py` (`design/specs/2026-11-22-clone-pool-disk-floor/boundary.md`).
- `scratch_clone.py` enforces two limits and refuses a new clone at either: 16 clones in the pool, or free space on `/` less the largest pool clone falling under the disk floor `slot_allocator.ops.disk_brake_free_gb` in the control store (`./pipe settings`). No fixed GB pool cap applies.
- `scratch_clone.py` reuses an idle pushed clone first (never a clone with unpushed work), sheds leftover ignored files, publish checkouts, and packed loose objects, and reports count, GB, free space, floor, and oldest clone.
- The `disk.pool_breach` alarm fires on three conditions: pool over 16 clones, free space below the disk floor, or any helper clone (in the pool, in `rm/scratch`, or in a session dir, even if marked `PROTECTED`) holding unlanded work after an idle hour. The alarm excludes trailing lesson/ledger commits (bundled into the orphans store on clone return) and commits whose content `origin/main` already holds under another hash.
- If a clone strands work or free space on `/` drops below the disk floor, revert the pool. Return to at most 4 concurrent writers.
- Scope: all git operations and helper clone pools across all seats and workers.
- Enforced by: `.claude/hooks/block_shared_tree_merge.py` (PreToolUse Bash hook), for a forced push anywhere and a merge or whole-tree discard in a shared tree.
- Root line: `CLAUDE.md` §Git.

## Code is clean when its promises are tested

- **Definition of CLEAN (PAGE-CLEAN vs READ-CLEAN):** for all code (mods, defs, C#, tools, hooks, and pipeline machinery), CLEAN means PAGE-CLEAN: a boundary page (`design/specs/<component>/boundary.md`) names the file in its `Code:` line, every promise on that page has a test of the same name, and those tests pass. A file stays clean after later edits while those tests pass.
- "A full-file review finds nothing" is never a pass condition. A review record (`mark-clean`) records READ-CLEAN (a cold read of those exact bytes found nothing significant, read by `check --record`); READ-CLEAN and the standing scan never make a file PAGE-CLEAN.
- **Mod pages:** a mod's `design/concepts/<Mod>/version/locked_bars.json` is the boundary page for every file inside that mod, with the test-table rows as its tests (`design/specs/2026-11-19-clean-means-promises-tested/boundary.md`). A mod with no locked bars reads `NO PAGE`; a bar with no test or a red test reads `DIRTY`; a bar whose test has not run on these bytes (in-game tests included) reads `UNREADABLE`.
- **Untouched code with no page:** code named by no page reads `NO PAGE`, not `DIRTY`. Write a mod file's page when someone next changes the file. Also write it when the mod's next step runs through it. Write pipeline code's page only when §A boundary page before pipeline code Decision 1 requires one (new machinery, or a change that adds a state, input form, outside read or a verb that kills, deletes, locks or launches); a one-line fix owes none. Never sweep untouched code to write pages.
- **`code_review_status.py` commands and exit codes:** use `check`, `check --record`, `mark-clean`, `flag`, `list --flagged`, and `unflag` (`python3 src/RimMandrake/Utils/code_review_status.py --help`). Over several paths, `check` returns the worst exit code: `0` CLEAN; `1` DIRTY (promise lacks a test or tests fail); `3` UNREADABLE (page, tests file, or `src/RimMandrake/Utils/boundary_pages.d/` registration missing or unreadable; add rows with `python3 src/RimMandrake/Utils/shared_lists.py add-test|add-file|add-page`); `4` NO PAGE.
- **Significant finding:** a finding is significant only if a measurement or a concrete case (specific input, specific wrong result) shows it breaks a stated promise or causes a failure. A prediction with no concrete case is not significant.
- **A review also reads for waste and rot:** each code review asks a second question beside "does it keep its page": does the code do its job without waste or rot. Five findings count, each only with a count or a measurement: wasteful work on a path that a timer, a landing, a launch or a loop over a store runs; growth with no bound; dead code; two deciders of one fact; a requirement that is gone. The reviewer fixes a finding whose fix stays in the file, test first (same output, lower count), and returns the others with the measurement for one direct worker. A finding of taste stays polish. Danger guarded: a program that keeps every promise and costs a hundred times what its job needs passes every promise review (the mod scheduler's tick, measured 2026-12-11: 81 to 115 s and up to 1 GB to make one decision for each mod, about 20 passes over the ledger; it was read and FLAGGED on 2026-12-02 and no read named its cost). Method: `src/RimMandrake/rimflow/roles/code_review.md` §Waste and rot.
- **A read made before 2026-12-11 did not ask the second question:** a review record or a flag from before that date answers only the promise question. Each such pipeline file owes one read for waste and rot, files that a timer runs first and the largest first; a FLAG does not close a file to that one read.
- **Reviewer fixes on the spot:** when a reviewer finds a significant finding, the reviewer writes a failing test, fixes the code, confirms the test passes, and lands it in the same job rather than filing a ticket for a separate builder.
- **Precisely one blind reread checks a code fix:** every code fix (including tests, lints, hooks, utilities, and new pipeline machinery) gets one fresh read beside the fixing run (`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`). The reader receives the fixed files, their pages, and their tests—never the diff or prior findings—and starts with brief and rules only. The fixing run waits for the sealed record and yields the files if the reader finds a repair; the read can outlast the 10-minute limit of a tool call, so start it with a longer limit. No fresh-reader ticket follows (`new_machinery_review.py` serves only pre-existing reader tickets).
  - If the reader finds nothing significant, the review ends.
  - If the reader also finds a significant fault, the reader fixes it test-first, flags the file (`code_review_status.py flag <path> --why "..."`), and stops. There is no third read, and no review reads a FLAGGED file again.
  - **When not to flag:** do not flag a file for a test gap (code keeps its promise, only a test was missing—add the red-then-green test and mark clean), for a test file that only gained a test for another file's fix, for selftest hygiene with no named live-state write or false-red reading (such as a leaked temp dir or weak assert—treat as polish and mark clean; flag only if the test writes live state or reads red on correct code), or for a rare input that no repo call site or documented command produces (add a `DOES NOT SURVIVE` line and mark clean; flag only when a real caller, command, or observed failure triggers it).
  - **Form-only page or test-wiring repairs flag no file.** A page or test-wiring form fault is a fault of form, not instability (§A fault of form is repaired where it is found). Form-only page repairs cover a heading, section placement, bold promise syntax, `boundary_pages.d` registration, a stray `t_` promise prefix, or a retired-era word. Form-only test-wiring repairs cover a `t_*` wrapper, a `main()` entry point, `getattr` in `main()`, a `# budget: fixture` tag, or a renamed-word pin. Repair the form fault so `./publish` and `boundary_check.py` pass, then mark the file clean. Flag the file when the repair fixes a false page claim, a substantive test failure on ordinary runs, or broken product code.
- **Minor nits and filing gate:** fix non-significant nits in files your run changed before the fresh read (§Touching code has a cost, polish rule); write any other nit as one line on `polish.md` beside the page (never a ticket). Every new ticket must cite a broken promise or failure, one ticket per source event.
- **Dead-file check before reviewing:** before spending a review on a file, verify it is reachable. A Python file is a dead-file candidate if it has no importer, no doc/hook/script `python3 <it>` call, and no CLI entry point; a `.cs` file is a candidate if dropped from its `.csproj` or lacking live callers (including reflection-registered bridge tool strings). Verify (do not delete on grep alone, since human-run scripts can look unused), state what you checked, and drop plainly dead files instead of reviewing them.
- **What stays separate:** mod line-item judging follows §The judge refuses flaws, not polish (loop until pass for mod line items); Codex/GPT pipeline reviews follow §A boundary page before pipeline code; a mod's Design Version Polish list is governed by §Mod Design Versions use Semantic Versioning.
- Scope: all mod, tool, hook, and pipeline code.
- Enforced by: `src/RimMandrake/rimflow/fresh_reader.py` (the one read of a code fix) and `src/RimMandrake/Utils/code_review_status.py` (the CLEAN reading); no program refuses a landing for a file that is not CLEAN.
- Root line: `CLAUDE.md` §Code is clean when its promises are tested.

## Touching code has a cost; if you see it, do it

- **Who this binds:** every agent and program that sees a fault: each worker in a run, the Conductor, and each program (the tip check, ops watch, Operations, sweeps), including pre-existing open tickets.
- **Test 1, the worth of the touch, asked before the touch.** Before you change code, a def, a test, a hook or a brief, check that one of these holds:
  - the finding is significant (§Code is clean when its promises are tested) and ordinary operation reaches it (a repo call site, documented command, player game, or later run produces the input);
  - a failure happened (a run, test, player-visible fault, or user report);
  - the ticket carries a red test demonstrating misbehavior (a wrong result or failure, read by a judge; a red test that merely restates the ticket is not a go).
- **A real chance of voiding a run is always worth the touch:** a void is a killed, timed-out, or never-started run, a lost trial, or lost work. "Real" means an observed failure or a concrete case in normal use—never an imagined fault. A rare failure listed under `DOES NOT SURVIVE` (§A boundary page before pipeline code) is not worth a touch until it happens once.
- **A finding that fails Test 1 gets no ticket:** if it is in a file your run changed, do it under the polish rule below; otherwise add one line to `polish.md` beside its page (or one line in your report if no page exists). Drop an open ticket that fails Test 1 with reason `not worth the touch: <why>` (dropping unworthy touches is not trimming worthy work to save spend).
- **Test 2, if you see it, do it: a known fix is done now.** The one that sees a fault that passes Test 1 and whose fix is known owns the fault, small or not, until a reading shows that the fix works:
  - A worker in a run (fixer, builder, judge, driver, reader, steward, helper): write the failing test, fix it, see the test pass, and publish in the same run.
  - The Conductor: in the same turn, start one detached worker on the direct line (`detached_helper.py launch --direct "<job>"`), with no ticket. Then read the end of that run and take a reading that shows the fault is gone. The Conductor window writes no code and starts no in-window subagent (a window that holds work cannot restart).
  - A program (the tip check, ops watch, a sweep): do a deterministic fix itself and log it. When the fix needs a model, the program starts one worker on the fix itself and writes one line to the Conductor log.
- **A worker hands a fault on** (as a ticket that carries the evidence and the proposed fix) only with Test-2 evidence (`src/RimMandrake/rimflow/fixer_rule.py`):
  - your verdict must stay independent of the work (does not stop a blind judge from fixing test-first so a new blind judge can validate);
  - you lack tools or access (read-only role, or live-only fault with no bridge);
  - the fix is unknown after a real attempt (name what you tried);
  - it requires one of the user's acts or changes a north-star bar (loosening a bar is a Conductor act);
  - another live run holds the files.
  A large task, long run, or full context is never Test-2 evidence; a fresh session continues from your notes.
- **A ticket is only for work that is set down:** (a) big or long work whose resources and schedule are not yet known; (b) research or exploration whose result decides the rest; (c) work that waits for one of the user's acts, a hold, or a named event. Never file a ticket for a known fix. Such a ticket has two dangers: a second worker takes it and makes a duplicate; nobody takes it and the filer waits. A ticket carries its acceptance test; a known fix has its red-then-green test in the run that makes it. A direct-line record (`rimflow direct open`, one ledger line marked `mine`) is a record, not a ticket.
- **Test 1 comes first.** "If you see it, do it" never licenses a touch that fails Test 1.
- **The polish rule:**
  - A run that changed a file does that file's polish before its fresh read so polish adds no second read.
  - A new `polish.md` line is allowed only in three cases: it names an untouched file, it names a concrete risk after `risk:`, or it would move a bar, add a feature, or require one of the user's acts. A line recording a completed act starts with `record:`. `./publish` refuses a helper's new polish line naming an edited file without `risk:` or `record:` (`src/RimMandrake/Utils/polish_door.py`, `design/specs/2026-11-25-polish-door/boundary.md`).
  - A blind judge that sees a fault fixes it test-first in its run, and a new blind judge validates the fix; a judge that fixed is no longer blind to that fix. Polish never moves a bar and never blocks a pass on untouched files.
- **A fault is fixed in the sitting; a wrong check is repaired or removed there; neither sends the mod back** (`old-pipeline:design/specs/2026-11-20-wrong-check-fixed-in-sitting/boundary.md`):
  - Class every failed or unmeasured check first in `class`: `MOD` (mod is wrong), `HARNESS` (check is wrong), or `SITE` (staged scene is wrong).
  - Repair a wrong check or scene only if a bar would go undecided without it; if no bar needs the check, remove it from `version/test_table.json` (and delete it if nothing else names it), recording one `record:` polish line with no ticket. A check's own failure does not by itself satisfy Test 1.
  - The agent that classes a check or scene wrong repairs it in the same sitting and re-runs it while the game is up. "Independent verdict" and "long task" do not excuse handing off a check/scene repair.
  - **The guard that replaces distrust:** a repaired check counts only when the sitting records both a FAIL on a planted fault (or known-bad state, via blind-challenge cases, `--old`/mutant switch, or known-bad save) and a PASS on the real build (or, for a judge repairing a check, PASS and FAIL at relevant thresholds while ignoring whether the evidence in hand will pass or fail). A needed check that cannot be shown both ways stays `UNMEASURED` with an owner (the run or a filed item with evidence), never `PASS`.
  - A judge or driver that can fix a `MOD` fault fixes it in the sitting with a red-on-parent / green-on-fix test, the fix, and the touched checks passing on the fixed build, validated by a fresh reader.
  - **Any role that needs the live game to finish a fix takes it when it is free** (§The bridge is passed through one file).
  - A resume never crosses a blind boundary: blind judges, fresh fix readers, and examiners always start fresh; a continuation resumes only its own session.
- **Group repairs:** fix tickets sharing one cause or the same files in one run and one context.
- **A stopping level in every judging brief:** each brief that reviews, judges, audits, or files findings states three things—the level that is enough, when to stop looking, and the polish route that files no ticket—with the guarded danger named beside any count (§No limit without the danger it guards). Until a calibration run checks a brief's stop rule, that rule is only words (§A refusal carries its path to pass).
- **Which change gets a blind read:** a known job on the direct line that changes code gets one fresh read, and one that changes only text, data, art or records gets none (`design/specs/2026-12-05-direct-line/boundary.md`). A non-code small change is checked on the spot (offline checks, a hash, a read or a single bridge call) and closed in one command: `rimflow close <ID> --sha <sha> --evidence "<what ran and its result>"`.
- Scope: every worker, the Conductor, and every program that sees a fault.
- Enforced by: `src/RimMandrake/rimflow/filing_gate.py` (`rimflow` filing gate), and `.claude/hooks/filing_refusal_before_stop.py` (Stop hook).
- Unenforced parts: Test 1 is judgment, and `src/RimMandrake/Utils/polish_door.py` prints a publish advisory only. Stopping-level and blind-boundary checks have no enforcing program yet.
- Root line: `CLAUDE.md` §Touching code has a cost; if you see it, do it.

## Old work is filtered before any process takes it

- Before any process (fixer, sweep, judge, or manual run) acts on an old ticket or polish line written before the current run, verify two things:
  - the fault, gap, or nit is still present in current code;
  - doing the work will not undo a later change, break a promise, or move a bar.
- Match proof depth to age: a line from the current build needs a read; an older line or ticket needs a read against current code plus its test run on the current build where one exists; a ticket predating a changing ruling also needs judgment against that ruling.
- Delete a stale or wrong polish line rather than doing it. Drop a stale or wrong ticket with its reason (`ALREADY FIXED` with the commit, or `not worth the touch: <why>`).
- A run that works a ticket reads the ticket against current code before editing and records any missing split with `rimflow shape`. The run works each permitted part now and keeps routed parts with their ask and resumption condition. A program drops or closes old work only with proof that the target is gone or its outcome check holds on `main`; the working run judges all other evidence. The game-work pause holds an unshaped ticket whose home is still unknown.
- After filtering, apply Test 1 of §Touching code has a cost (still-true work can still fail Test 1).
- Scope: all sweeps, fixers and manual runs.
- Enforcement: none, whether an old line still holds is a judgement (`src/RimMandrake/rimflow/roles/builder.md` "The work", step 1, tells it; `src/RimMandrake/Utils/polish_door.py` prints an advisory at publish).
- Root line: `CLAUDE.md` §Old work is filtered before any process takes it.

## What is where

- **Canon art library (`design/RimStarWars/canon_references/`):** judge art against canon as the target (`AGENT_BRIEF.md` is the operating doc). Always count entries rather than citing a fixed number. Each entry holds sourced canon, a visual brief against reference images, `## Must show`, and `## Engine limits`.
- An empty `## ruling` means canon stands unopposed, not that the entry is unusable. Deliberate departures from canon require the user or the Conductor's recorded act (`design/RimMandrake/delegation_policy.md` §2); replacing kept art stays the user's; ambiguity and contested regens go to the art judge first.
- Keep the three art defect classes distinct: a **missing gene** is a def edit; an **engine limit** requires new art or more mask channels; a **rig limit** (Ithorian neck, Kaminoan proportions, Muun body, Lasat legs) cannot be fixed—never waste art runs chasing a rig limit.
- Art and cosmetic judging is delegated (`delegation_policy.md`) using `design/RimMandrake/art_judge_brief.md` (preserving the guard that pawn cosmetics must not break animated faces). Every art review sheet shows canon reference images and `## Must show` beside each row with a canon entry (or explicitly notes absence).
- Install art only via the art ledger's `art install` (`design/RimMandrake/art_ledger_design_2026-10-04.md`). Store user art rulings in `infrastructure/state/art_rulings/`, never only in `Transient/`.
- For `Transient/` tracking and pinning (`transient_pin.py`), read `CLAUDE.md` §What is where and §Transient; `rimflow sweep --transient` lists files by age and never deletes any file.
- Scope: repo folder layout, canon art library, art rulings, and `Transient/`.
- Checked by: `src/RimMandrake/Utils/art/art.py` and `src/RimMandrake/Utils/transient_pin.py`.
- Root line: `CLAUDE.md` §What is where and §Art.

## Nothing reaches the owner unread

- Before presenting any material for the user to judge—review sheet, art set, phone image, walkthrough map or save, rule list, report, or card material—the presenter inspects every item an agent can judge, either directly or via a naive judge (a fresh-context Opus that did not make the item; for a large sheet of pictures, use `src/RimMandrake/Utils/picture_judge.py`, which asks Gemini, then Claude, never Codex).
- Fix or drop every obviously broken item: does not render, does not connect, is unrecognizable, contradicts itself or its spec, or repeats a settled ruling.
- For a walkthrough, capture zoomed views of every station, connection, and path and inspect each capture for mod faults.
- Send only surviving items to the user, mark items an agent cannot judge as such, and include one line stating what was caught. If the user's first comment catches something an agent could have seen, the material was not ready.
- No agent composes a review-sheet page by hand, yet an agent still reads every generated page.
- Scope: every artifact, sheet, save, image, card, or report presented to the user.
- Enforced by: `src/RimMandrake/Utils/art/prereview.py` (the sheet server, the review queue and the artifact maker run it and refuse any sheet without a complete prereview record).
- Root line: `CLAUDE.md` §Nothing reaches the user unread.

## Options he must LOOK at ship as a savegame

- When a pass produces in-world options for the user to judge (structures, layouts, creatures, or pawn gear), build them in game and save the game rather than relying on static screenshots.
- Lay all options out on one map in a non-overlapping grid and write an item or grid-key file mapping each option to its cell.
- Keep review saves until their look is complete (never overwrite them with the next review); once nothing reads a save, archive it, delete it, and report it in the daily digest (`design/RimMandrake/delegation_policy.md` §5).
- Always stat the Saves folder after `rimworld/save_game` to verify a new file appeared and no existing save changed size (the call can silently write the current slot). Verify every option is present via `jawa/list_things` per slot (because `thingsSpawned` is a net count that goes negative when clearing plants).
- Every aftermath station (blast, collapse, flood) in a walk save must stand beside an unarmed `START` twin sharing the same key and name (ending in `AFTER` and `START`; `design/specs/2026-11-24-walk-save-start-twin/boundary.md`).
- Scope: all in-world option reviews and walk saves.
- Enforced by: `src/RimMandrake/Utils/walk_twins.py` (`check <save>`, by hand).
- Root line: `CLAUDE.md` §Options the user must LOOK at ship as a savegame.

## Check for existing regenerated art before queuing more

- Before filing a `fill_queue.py` job or treating a def/item as missing art, search existing generated and ruled art and generate only what is genuinely absent:
  - Search the artpipe state dir (`D:\ClaudeWork\rimmandrake\artpipe`, covering `done/`, `_artsrc/`, `registry.jsonl`, and `art_status.json`) by subject/defName with `python3 src/RimMandrake/Utils/artpipe/artpipe_state.py find <term>...` (refuses rather than reporting 0 if the directory is absent; check `rimflow_item_id` and `style_notes` on finished jobs).
  - Check review-sheet decision files (`Transient/*.decisions.json`) so a fresh regen never discards an existing keep/replace/improve ruling.
- Scope: all agents and scripts queuing art generation jobs.
- Checked by: `src/RimMandrake/Utils/artpipe/artpipe_state.py`.
- Root line: `CLAUDE.md` §Art.

## Canon stands beside every creature picture he judges

- Every sheet asking the user to judge creature art shows the creature's canon pictures from `design/RimStarWars/canon_references/` beside our pictures; if no canon folder exists, the canon row explicitly states "no canon in the library" (never omit the row).
- Before the user sees a sheet, a separate judge compares each candidate against canon and kept pictures, removing failures. Flagged exceptions follow `design/RimMandrake/delegation_policy.md` §4.5 and §6.
- Every creature redraw takes its design from canon and the creature's kept pictures rather than inventing a new design; pass both as generator references, choosing the user-named canon picture or the one nearest kept art where canon varies.
- Scope: creature art redraws, art judging, and creature review sheets (`art_judge_brief.md`, `skills/rimworld-review-sheets/SKILL.md`, `skills/rimworld-art-evaluation/SKILL.md`).
- Checked by: `src/RimMandrake/Utils/art/facing_set_sheet.py` and `src/RimMandrake/Utils/art/selftest_facing_set_sheet.py`.
- Root line: `CLAUDE.md` §Art.

## Spare capacity: finish, then strengthen, then explore — and a conditional pass is a pass

- **Spare quota priority order:** spend spare token capacity in this order:
  1. quality work queued ahead;
  2. durable no-review instruments (harnesses, instruments, wiring);
  3. parallel helpers up to about 10 concurrent helpers (more than ~10 closes the fewest items per token);
  4. clean/dirty code-review waves only as the backup plan (`src/RimMandrake/rimflow/roles/operations.md` §Success test).
- When a short-term need to burn tokens arises, also check the BURN row of `design/RimMandrake/operating_modes_2026-10-26.md` §1.1, `design/RimMandrake/spare_gpt_capacity.md`, and other recent short-term burn lists.
- **Conditional pass stopping bar:** spare finish/strengthen work aims for a build where a human will not immediately get frustrated and produce bug reports—never zero bugs. Stop at a conditional pass when hours of testing find no issues or only weak or partial repeated issues. Record the conditional pass and move on.
- A conditional pass ends spare work only; it never passes a mod's Design Version (only the user's walk does, `design/RimMandrake/delegation_policy.md` §2).
- Scope: spare-capacity allocation across all seats, helpers, and Operations.
- Checked by: no check (`infrastructure/agents/Agent_Policy.md` points here).
- Root line: `CLAUDE.md` §Account and capacity budget.

## Account and capacity budget

- Budget against the weekly reset and monitor and use Codex/GPT and Gemini capacity alongside Claude. No capacity share is reserved for evenings and no rough daily partition applies; each account runs to its own line at any hour.
- **One account plan (`./acct plan`):** the account order, leave lines, schedules, temporary rules, and end-of-account parameters live in the account plan file and nowhere else (`design/specs/2026-11-24-account-plan-one-file/boundary.md`; `./acct set numbers.K=V` changes a number). Always obey `./acct plan`; the active account stays live until its own line, and the order decides only which account comes next.
- For changing the fixed account order or a shared account's leave line as a Conductor mindful act (requiring `lost:` and `undo:`), follow `design/RimMandrake/delegation_policy.md` §2. Capacity purchases remain one of the user's acts.
- **Soft line and account end (`design/specs/2026-11-24-account-end/boundary.md`, `design/specs/2026-11-20-account-drain/boundary.md`):**
  - At the soft line (`line + 2%`), land commits with `./publish` and start no new helper inside an interactive window (the Conductor window starts no subagent at any time, `infrastructure/agents/Agent_Policy.md` §The seat models); detached runs still start until the plan's drain flag is true.
  - At the warning line (`warn_pct` / `warn_fast_pct`, scaled by burn rate and safe values when stale), live runs receive a save warning carrying percent left, burn rate, and estimated save time; they save state, publish finished work, and keep working while new work may still start.
  - At the account's line (`1%` for full-burn accounts, the lowest line the whole-percent meter can read), live runs receive an emergency save-and-prepare-for-termination order, get a brief burn-sized pause (<10% chance of reaching 0%), and then the plan initiates the switch automatically without manually killing runs.
  - An account with preserved space well above 0% (such as a shared account above its leave line) needs no emergency kill. If the draining account is the last available account, wait for a reset.
  - A rescue switch above the line waits for live runs up to `numbers.rescue.drain_h` in `./acct plan`.
  - Never stop runs or switch accounts by hand at the warning line; let `./acct` drain them at the line.
- Scope: all seats, launchers, and account automation.
- Checked by: `./acct plan`, `./acct can-use`, and account-plan selftests.
- Root line: `CLAUDE.md` §Account and capacity budget.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Nobody plays during development; only the canonical world saves are protected

- Nobody plays the game during development; no game install or save belongs to the user. ArchBig is Steam's install on Archmagi; the user looks at staged work on ArchBig or ArchSmall.
- Protect only the canonical world saves (`infrastructure/state/CANONICAL_SAVE.md`), because repainting the world is slow. Every other save is disposable, and tests may remove or overwrite things on non-canonical saves. The companion's `CAMPAIGN` profile guards only a loaded canonical world save (`design/RimMandrake/companion_handshake.md`).
- Stop a broken game at once on any game—even while an OWNER hold stands—and report the stop.
- The user's OWNER hold and `./pipe off game:<name>` guard looks at staged work; never put the game in fullscreen or focus, and leave the clock to the user during a sitting.
- Delete any rule, guard, test, or question that protects the user's play, game, or non-canonical saves.
- Scope: all agents, tests, hooks, and bridge tools.
- Checked by: `src/RimMandrake/Utils/selftest_canonical_saves_current.py`.
- Root line: `CLAUDE.md` §Facts you cannot guess.

## There are several live games; a busy game is not a reason to wait

- Take scripted verdicts from whichever game is free; each game has its own install, bridge, and driver lock:
  | game | where | lock (`--host`) | what it is for |
  |---|---|---|---|
  | ArchBig | Steam install on Archmagi (`C:\Program Files (x86)\Steam\steamapps\common\RimWorld`) | `archmagi` (default) | any work, including user walks and looks |
  | ArchSmall | Own install on Archmagi (`D:\ClaudeWork\rimmandrake\instances\b\game`, own Mods/BridgeTools/Saves) | `archmagi.b` | any work, including user walks and looks |
  | Steve1, Steve2, Steve3, Steve4 | Guardian (`infrastructure/stevedesktop/RUNBOOK.md`) | `stevedesktop`, `stevedesktop.b`, `stevedesktop.c`, `stevedesktop.d` | any work; its runs start on Guardian |
  | SteveH1, SteveH2 (Guardian), NomadH1 to NomadH6 (locks on Archmagi, processes on Nomad) | `game_names.HEADLESS` | `stevedesktop.h`, `stevedesktop.i`, `archmagi.j` to `archmagi.o` | work that needs no picture: the headless games. `claim --any` never gives one; name the game (`design/specs/2026-12-23-more-test-games/boundary.md`) |
- **Game naming (`src/RimMandrake/rimflow/game_names.py`, `selftest_game_names.py`):** name games `ArchBig`, `ArchSmall`, `Steve1`, `Steve2`, `Steve3`, and `Steve4` in all human/agent-readable prose (never a game's name for the machine Guardian). Inputs accept any letter case and legacy aliases (`a`, `b`, `c`, `d`, `game:a`, `archmagi`, `archmagi.b`, `stevedesktop`, `stevedesktop.b`, `stevedesktop.c`, `stevedesktop.d`); internal keys (`RM_GAME_INSTANCE`, lock keys, control-store scopes) keep their existing values. A letter alias names a game on its own machine: `b` on Archmagi is ArchSmall, and `b` on Guardian is Steve2. Tools refuse unknown names and another machine's game name rather than defaulting.
- **Driver locks:** one process drives one game at a time; two holders may drive two games concurrently, but one holder never drives two games. Use `game_lock.py query|claim|release|run ArchBig|ArchSmall` or `rimflow bridge who|take|release --host <lock>` (default ArchBig). Set `RM_GAME_INSTANCE=b` to target ArchSmall.
- **Game routing:** send any small-list work to any free game (ArchBig, ArchSmall, Steve1, Steve2, Steve3, Steve4); no check requires ArchBig over another game (§Mod development runs on small lists). Start ArchSmall without asking via `python3 src/RimMandrake/Utils/game_instance.py launch ArchSmall --wait`. Do not load the full mod list on ArchSmall beside ArchBig (memory headroom is insufficient). A user walk holds only the game being walked (`./pipe off game:ArchBig` or `./pipe off game:ArchSmall`), leaving the other game free.
- **One queued wait for a held game:** `python3 src/RimMandrake/rimflow/game_lock.py claim --any --for "<what>"` takes the first free game of the six that can run the caller's list (`--list full`: ArchBig only; `--machine`), on either machine, and names it. `game_lock.py wait --any|<Game> --for "<what>"` queues the caller first come first served and returns once a game is free and claimed for it; it has no time limit, and a waiter that dies is skipped. Never write a poll loop for a held game. The queue is per machine (`design/specs/2026-12-14-queued-game-wait/boundary.md`).
- Never write or say "waiting for the live game", "needs the live game", or "the game is busy": name the specific game and state why no other game can take the work. A program text that claims work needs a game while another game is free is a defect: fix it in the same run.
- Scope: all live game runs, bridge tools, and status prose.
- Enforced by: `src/RimMandrake/rimflow/game_lock.py` (each claim), for one driver to each game, and `src/RimMandrake/rimflow/selftest_game_names.py` with `src/RimMandrake/rimflow/selftest_game_names_prose.py` (the publish door), for the game names.
- Root line: `CLAUDE.md` §There are several live games.

## A saved test map stands until a reason changes it

- Every mod under development keeps the maps of its live tests as saved games. Each rehearsal and visit of the quiet
  range loads the standing save (`range_live.py`); a mod whose scenes are not on the range yet keeps its sitting's keeper
  saves as standing saves (`range_saves.py adopt`). A test that loads the same map reads the same cast and
  ground each time, so a failure can be checked again without the random number generator or a new event changing it,
  and a person can load the map later to look.
- A standing save is rebuilt or changed only for a reason of a closed list (`range_saves.REASONS`): the save fails to
  load or logs a load error; its null run or quiet scan names an interferer; a change moves the place of a bay that
  exists (name the bay), or a new bay has no room; a mod the save records is not loaded. A change of scene code, a def,
  the plan or the shared harness is no reason.
- A new or changed scene stages its own bay into the loaded save, and the save is written again; no other bay is staged
  again. Each change writes a record: reason, evidence, what changed, who.
- The record is `design/concepts/<Mod>/version/range_saves.json`: each save with its path, game, build, bays (place
  name, landmark, the revision that last staged it), last null and last scan. A copy of each standing save goes to
  ArchBig's saves folder, and one to the mod's durable home on Archmagi (the agent storage root's `range_saves/<Mod>/`),
  by `range_saves.py copy <Mod>`; the repo keeps the manifest, not the save (618 MB of saves on 2026-12-14).
- `python3 src/RimMandrake/Utils/range_saves.py saves` lists each such mod with its saves or
  NONE. Scan a save before a round with `range_saves.py scan <Mod> --record`; a mitigation it names is applied to a save
  only with a change record.
- Scope: every live scene of a mod under development, the quiet range, and every keeper save a sitting makes.
- A keeper save is named for its scene only when it can be the scene: a sitting tool saves it after the scene's cast
  stands on the current map, and renames it `REFUSED_<ANSWER>_<name>` when `keeper_check.py` reads it EMPTY or DIRTY.
  `python3 src/RimMandrake/Utils/keeper_check.py check <Mod> [--remote|--live --game <Game>]` prints one line a save:
  HOLDS, EMPTY, DIRTY, UNDECLARED (the scene declares no keeper contract) or COULD NOT LOOK. A scene's keeper contract
  (cast, staged things, rect, declared interferers) is `design/concepts/<Mod>/version/keeper_contracts.json`.
  Enforced by: `src/RimMandrake/Utils/selftest_keeper_check.py`,
  `design/RimMandrake/gss_scene_sitting_2026-12-14/test_scene_sitting.py`,
  `design/RimMandrake/scene_sitting_tools/selftest_ds_observer.py`. Page: `design/specs/2026-12-14-keeper-check/boundary.md`.
- Checked by: `src/RimMandrake/Utils/selftest_range_saves.py`. Page: `design/specs/2026-12-10-quiet-range/boundary.md`
  §Standing saves.
- Root line: `CLAUDE.md` §A saved test map stands until a reason changes it.

## The bridge is passed through one file

- One process drives each game at a time for attributability, coordinated through that game's driver lock file (`design/specs/2026-11-21-one-game-lock/boundary.md`):
  - `python3 src/RimMandrake/rimflow/game_lock.py query [ArchBig|ArchSmall|all]`
  - `python3 src/RimMandrake/rimflow/game_lock.py claim ArchSmall --for "<what for>"`
  - `python3 src/RimMandrake/rimflow/game_lock.py release ArchSmall`
  - `python3 src/RimMandrake/rimflow/game_lock.py run ArchSmall --for "<what>" -- CMD`
  Exit codes: `0` free/done, `75` held, `3` OWNER hold, `2` could not look. `rimflow bridge who|take|release` and `./bridge` read and write the same lock (and record ledger history; nothing decides from the ledger).
- The driver lock errs toward allowing: a dead process holds nothing, a live holder holds, and `--force` cuts a live non-OWNER holder and records the cut. The user overrides any holder via `./bridge conductor|free`.
- **The user's presence at the machine is not an event:** nothing reads keyboard or mouse idle clocks. When a game is free or ours, a seat may take the bridge, deploy, and restart on its own (`rimflow bridge idle --for "<what>"`, `rimflow bridge take --idle-ok --for "<what>"`, `./game --idle-ok --why "<what>" ...`) and log the act for the daily digest (class `bridge idle`). Still forbidden: cutting an active OWNER hold or `./bridge` override, or putting the game in fullscreen/focus.
- **Any role that needs the live game to finish a fix takes it when it is free:** a judge, driver, or live fixer takes a free bridge (`rimflow bridge take --idle-ok`), launches the game (`./game --idle-ok`), completes the fix, and releases the bridge immediately. A mod does not wait a stage for a game that sits unused.
- **OWNER hold expiry:** an OWNER hold is takeable once the owner-presence/hold duration in the control store (`./pipe settings`, `slot_allocator.presence.*`) has elapsed since the user's last deliberate interaction, or when the user deliberately releases it (`src/RimMandrake/rimflow/owner_interaction.py`, `_take_decision` in `cli.py`, `host_guard`).
  - Deliberate interactions are only: a ledger event written by the user's own hands (`./game`, `./bridge conductor|free`), a bare `./bridge`, a user chat prompt to any seat window, a question card answered by the user, or the hold's own events. Keyboard/mouse activity and agent-relayed `--owner-said`/`--by-card`/`--per-ruling`/`--why` events never reset the clock (`is_his_act`).
  - Before the control-store hold duration ends (or when the signal is unmeasured), every take—`--force` included—refuses and names the last interaction. The sole exception is the Conductor window's mindful cut with `lost:` and `undo:` (`design/RimMandrake/delegation_policy.md` §2).
- **Holding the bridge is blanket authorization:** once the lock is yours, start Steam, launch the game, run a cold load, or take any needed game action without asking.
- Only the user and the Conductor run `src/RimMandrake/Utils/broadcast.py`. A game-state relay (`./game --said ...`) is stamp-only: write the ledger event and message no window (`rimflow next` measures game state itself).
- Run commands yourself rather than handing `!`-prefixed pastes to the user. Always give full native paths for anything the user must look at.
- Scope: all bridge clients, seats, drivers, judges, and fixers.
- Checked by: `src/RimMandrake/rimflow/game_lock.py` and `src/RimMandrake/rimflow/owner_interaction.py`.
- Root line: `CLAUDE.md` §The bridge is passed through one file.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## The Conductor has no closed sources

- Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor has no closed sources").

## No limit without the danger it guards; parallel work is the default

- Attack any decision that limits progress, productivity, or parallel construction and make it defend its requirement. Maximize parallel helper work (for the Conductor, detached workers) up to the spare-capacity limit (~10 concurrent helpers, §Spare capacity) while work stays reliable and fairly checked; any architectural comparison that omits parallel work cannot decide the best design.
- **Scope of the guard test:** every cap, pause, wait, timeout, wall time, retry or attempt bound, rate or per-tick count, concurrency count, grant expiry, and text cut in our code, configs, role files, and briefs. Gameplay limits inside a mod are judged by that mod's design.
- **Two required facts beside every limit** (in the comment beside the number, under `LIMITS` on the boundary page, or in the brief):
  - the **danger** guarded (what goes wrong without the limit);
  - the **evidence** that the danger occurs (an incident, measurement, record, lesson, or concrete case in normal use; one occurrence suffices to keep a guard, while adding a new guard requires evidence it improves outcomes on average).
- Remove any limit that cannot name both—never tune it upward. If the danger is real but no evidence supports a fixed default level, remove the default and let the caller pass the bound per job (`detached_helper.py launch --budget-usd`, and `--resume` carries the earlier run's cap). When evidence exists, keep the guard as cheap as possible with no needless ceremony.
- A limit in pipeline machinery without a named danger is a pipeline defect: remove it in the same run, test first, with no ticket (§The pipeline fixes its own defects), or hand off with Test-2 evidence if outside your tools.
- **What this rule does not lift** (already grounded by standing rulings; changeable only by the user or by the Conductor with evidence per `delegation_policy.md` §2):
  - the user's mod holds, OWNER bridge hold (duration in the control store, `./pipe settings`), and `./pipe` stops;
  - the hard per-run spend stop (§No launched agent is told its spend; only an unmeasured default level falls under this rule);
  - the account order and leave lines (§Account and capacity budget);
  - the machine-safety brakes (16-clone pool cap and disk floor, §Git);
- Scope: all repo code, configs, boundary pages, role files, and briefs.
- Checked by: `src/RimMandrake/Utils/time_budget_lint.py`, `src/RimMandrake/Utils/call_deadline_lint.py`, and `src/RimMandrake/Utils/owner_objections.py`.
- Root line: `CLAUDE.md` §No limit without the danger it guards.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Wrap-up is a script, never a request

- Implement any wrap-up that matters as a scripted step or post-run check, never as an instruction asking the agent to remember it (`design/RimMandrake/debug_process.md` "Test disturbances").
- Scope: all agent roles, harnesses, and test runners.
- Checked by: no check.
- Root line: `CLAUDE.md` §Wrap-up is a script, never a request.

## A passing bar is an experience, never a tuning number

- Every passing bar states an experience a player would notice. A passing bar never pins a yield rate, stat value, or other tuning number changed by renormalization, an asset-variant count, or "every field of every row" of a def.
- Judge test: if renormalizing numbers or adding an art variant would force the bar to be re-passed, it is not a bar.
- Behaviour comparisons visible to a player remain valid bars (for example, "gunfire leaves less mulch than a burn"), and a mod's selftest may still read declared numbers as a regression check without turning them into passing bars.
- A check that reads a quantity decides by two readings, never by one bare number. The user, 7:27 PM PST 2026-12-10: "I don't like 0.5 limit vs 0.473 measure... bars shouldn't be defined by simple numbers like that, so 0.51 should never fail a 0.5-oriented limit, because the impact is roughly the same."
  - The check states the reading when the player sees the thing work and the reading when the player sees it fail, and takes both from its own controls or planted fault where it has them.
  - The check gives PASS or FAIL only when the reading stands within the third of the way nearest one of the two readings. A reading in the band between them reads UNDECIDED (recorded UNMEASURED, its detail starting `UNDECIDED:`), never a PASS or a FAIL, and names the look that decides it: captures and a fresh judge.
  - A reading of 0.51 against a number of 0.50 can never be a FAIL by itself.
  - Code: `src/RimMandrake/Utils/two_readings.py` (`decide`, `RULE_TEXT`); tests: `src/RimMandrake/Utils/selftest_two_readings.py`. First check under the rule: Pyrelands `sc_burn_line_walks` (`burned_share_verdict`). The checks that still decide on one number: `design/RimMandrake/bare_number_checks_2026-12-10.md`.
- Changing an existing north-star bar that pins a number requires the user or the Conductor's mindful act (naming `lost:` and `undo:` if looser or removed, `delegation_policy.md` §2).
- Scope: every passing bar and every judge of one.
- Enforcement: none, a bar's words are a judgement; `src/RimMandrake/Utils/selftest_two_readings.py` tests the two-readings rule.
- Root line: `CLAUDE.md` §A passing bar is an experience, never a tuning number.

## Aim at a playable version, and build on what already exists

- Work toward the version's playable promise rather than grinding checklists against frozen thresholds (in the pipeline, §The judge refuses flaws, not polish enforces this).
- Before building a custom mechanism, look for an existing vanilla, DLC, or proven open-source mechanism to build on.
- Scope: all mod design and implementation work.
- Checked by: no check.
- Root line: `CLAUDE.md` §Aim at a playable version.

## The judge refuses flaws, not polish

- **Three reasons to refuse:** a judge may refuse only when (a) a stated promise is not kept, (b) nobody would notice if a promise broke (no test, or a test that cannot fail: the judge must describe the broken mod that would pass), or (c) the test or paperwork is itself wrong. Every refusal quotes the promise it rests on; anything else ("prove it more thoroughly", "test more cases", polish, tuning) is non-blocking advice.
- **Looks of a judge of pipeline code:** one full inspection, then one check of the repairs (only whether the listed problems were fixed, and a new problem only when a repair itself broke something); then the judge stops.
- **A refusal creates no new requirement:** a refusal binds only "close this hole". Numbers, day counts, bearings, and methods in a refusal are suggestions; a number binds only if the user stated it. Never alter a mod just to hit a test's number: raise that conflict to the user or Conductor (`delegation_policy.md` §2).
- **Only the user's promises must be proven:** a "must not read as" line that is neither the user's words nor the plain opposite of the promise is a tip for catching broken mods, never a separate requirement to test.
- A judge's refusal binds only when its brief's calibration status in `infrastructure/state/judge_calibration/` is `CALIBRATED` (§A refusal carries its path to pass).
- Scope: all mod and code-review judges.
- Enforced by: `src/RimMandrake/rimflow/refusal_contract.py` (the form of a refusal; the grounds are the judge's judgement).
- Root line: `CLAUDE.md` §Code is clean when its promises are tested.

## A judge says NO only for the bar's words or a fault a player minds

- **The rule:** a judge says NO (a refusal, a FAIL, a fault) only when (a) the bar's own stated experience is not there, or (b) the evidence shows a fault a player would notice and mind in play. Each NO names which ground it stands on: for (a) it quotes the bar's words that are not met, for (b) it says what the player sees.
- **A NO on neither ground is a NOTE:** a NO for a thing that no bar states and that no player would mind is recorded as a note and decides nothing.
- **Read the bar as a player reads it:** a word of colour or look in a bar names the experience ("green again" means the grass is back). A tint, dusting, shade, style or degree that the bar does not state is not a NO.
- **A judge's question asks for the experience:** whoever writes a judge's question asks what the bar states ("has grass grown back over most of the patch?"), never a colour, shade or style that the bar does not state.
- Measured on judge verdicts of 2026-12-07 to 2026-12-14: `design/RimMandrake/judge_pedantry_scan_2026-12-14.md`.
- Scope: every judge that refuses a mod's bar or check.

Enforcement: none, whether a player would mind is the judge's judgement.

## Every mod builder builds the offline model from the first build

- Full text: `src/RimMandrake/rimflow/roles/builder.md` §The work, the block "The offline model".

## Broken tests are expected; an inability to measure is reported up, never read as broken work

- Treat the proof, harness, site, sandbox, and contract as suspects alongside the mod or pipeline code.
- Attribute every failure before starting rework. An inability to measure or an instrument fault becomes repair work (repaired by the run that attributed it) and the item waits without taking a strike; never misread an inability to measure as a broken mod.
- A false close remains worse than a wait.
- Scope: all test runs, judges, fixers, and validation harnesses.
- Enforced by: `src/RimMandrake/rimflow/failure_class.py` (each counter of bad outcomes that asks it).
- Root line: `CLAUDE.md` §Broken tests are expected.

## A valid measurement stands until evidence says it does not apply

- A measurement that was valid when it was made stands. Record it as valid and move on. The codebase moves under every test, so "something changed somewhere" is no reason to say that a measurement no longer applies.
- To set a measurement aside, show concrete evidence that it does not apply: a later reading that contradicts it, or a named change with the reason why that change alters what was measured. The burden is on the one who sets it aside, never on the measurement.
- Never answer a moved codebase with a narrower hash, a per-file hash table, a fingerprint of states or a comparison of pixels. A key or hash kept with a measurement is provenance only (when and on what it was measured); it decides nothing.
- A measurement that never covered a new part (a claim added later) is unmeasured for that part only; the parts it measured stand.
- First home: scene speed records (`src/RimMandrake/Utils/scene_speed.py`). An AGREE record plays its scene at the fast speed whatever its key. It is set aside only by `scene_speed.py set-aside <Mod> <scene> --evidence "<the contrary reading, or the named change and why>"`, or by a COMPLETE visit at the declared speed that reads a measured claim otherwise than speed 1 read it.
- Scope: every recorded measurement, comparison and PASS that a program or agent reads later.
- Enforced by: `src/RimMandrake/Utils/selftest_scene_speed.py` (`test_an_agree_record_declares_its_speed_whatever_its_key`, `test_set_aside_needs_evidence_in_words_and_a_recorded_scene`), for scene speed records. Enforcement for other measurements: none yet; each tool that expires a record on a key change is a fault to repair when found.
- Root line: `CLAUDE.md` §A valid measurement stands until evidence says it does not apply.

## One Codex door, one sign-in

- Route all Codex work (`ask`, `image`, `agent`) through Dispatch's single door (`~/dev/Dispatch/providers/chatgpt/bin/gpt_door.py`; boundary `~/dev/Dispatch/design/specs/2026-11-23-one-codex-door/boundary.md`).
- Share the single Linux sign-in folder (`~/.codex`), which the door renews a day early under single-process locking. Never copy `auth.json` or create a second sign-in folder.
- Never pay via an API key; the door strips API-key environment variables from Codex runs.
- The Windows `codex.exe` route is retired (calls are refused by name and logged `WINDOWS_RETIRED`). Leave the ChatGPT desktop app and its `.codex` folder untouched unless the user says otherwise. Removing them triggers the Windows consent dialog on next start.
- Scope: all Codex invocations across tools, daemons, and roles.
- Checked by: `src/RimMandrake/Utils/dispatch_door.py` and `gpt_door.py`.
- Root line: `CLAUDE.md` §One Codex door.

## Codex leave line

- Stop sending new Codex jobs at Codex's leave line in `./acct plan` (queried via `./acct can-use codex`); the reserve above that line belongs to the user.
- While a stop that lets only `art` through stands on Codex (`./pipe show`), Codex takes only a job that makes or changes a picture. A question that judges, grades, ranks or captions a picture makes no picture and is refused, whatever kind its caller names; the door the job uses decides.
- With or without that stop, the pipeline's picture judges go to Gemini, then Claude (`src/RimMandrake/Utils/picture_judge.py`; page `design/specs/2026-12-22-picture-judge/boundary.md`). A judge that did not run is recorded as not run, never as a pass.
- Enforced by: `src/RimMandrake/rimflow/codex_art_only.py` (each Codex door asks it) and `src/RimMandrake/Utils/selftest_picture_judge.py` (`./publish`).

## A share of an account kept for some kinds of work

- Keep the share under a leave line of Codex or Gemini for some kinds of work with the step's field `reserve_for` (`./acct step set <step> reserve_for=audio`). Those kinds go at and under the line, and every other kind stops at the line.
- Gemini's share under its line is kept for audio work. A program that hands sound files to Gemini asks `./acct can-use agy --kind audio`.
- Never put such a limit in a note (`why`): no gate reads a note, so the gate and the Ops screen then say different things.
- Enforced by: `src/RimMandrake/Utils/account_plan.py` (`can_use`; `put_field` refuses a `why` that begins `for <kind>`), and `./acct limits --check`, which exits 1 when the gate refuses a kind of work that no limit on the screen names.

### On the day of an account's reset, that account drains

- On an account's reset day (`numbers.reset_day` in `./acct plan`, applied automatically by `./acct can-use codex`), its leave line lifts so allowance the reset would erase is used.
- Codex drains to 0% on its reset day (it does not orchestrate, so an empty Codex stops no run). A Claude account (`system`, `lukas`) drains to its floor, never to 0% (an agent on a 0% Claude account stalls). Shared accounts keep their own scheduled leave lines in `./acct plan` unless the user extends reset-day drain to them.
- Scope: Codex, `system`, and `lukas` accounts under `./acct plan`.
- Checked by: `./acct can-use codex` and `src/RimMandrake/Utils/selftest_codex_advice.py`.
- Root line: `CLAUDE.md` §One Codex door.

## The test is built with the item; the live tests come last

- The run that builds an item writes the item's offline test and states the PASS and FAIL readings of its bar before any live run.
- Build first, then run the offline tests, then run the live scenes. Make scenes dense: stage many bars together, and leave out a scene whose bars are already covered.
- Class and record every non-pass (`MOD`, `HARNESS`, `SITE`). Fix them as one batch after the pass; the next pass runs only the scenes whose inputs changed (§After a change, only the checks that the change touches run again).
- Record any live test that could not run as `UNRUN` with its exact command and who held each game.
- Enforcement: none, no program reads this section's requirements; the run that builds the item applies them.

## Each design answers "offline simulation: yes or no, and why"

- Every new mod design (`design/concepts/<Mod>/plan.md` under `## offline simulation`), every next-version scope proposal (`design/concepts/<Mod>/version/next_version/scope_proposal_<version>.md`), and every boundary page for stateful pipeline machinery (`## OFFLINE SIMULATION`, when the component keeps state across calls and moves it on a clock or events) answers in writing: "offline simulation: yes or no, and why".
- A `yes` names what the simulation covers (states, inputs, range) and its form. Prefer real code against a fake clock, machine, or game; when using a second-language copy, the builder checks it against live readings. A `no` states the reason.
- Simulations pay for stateful logic or multi-case physics with slow live tests; they do not pay for art, logic-free defs, or cheap single live looks.
- This rule moves no bars of a current Design Version and opens no ticket by itself.
- Scope: new mod designs, next-version scope proposals, and stateful pipeline boundary pages.
- Enforced by: `src/RimMandrake/Utils/offline_sim_lint.py` (the publish door, on a new or changed `plan.md` or scope proposal). No program checks a stateful boundary page for the answer.
- Root line: `CLAUDE.md` §Each design answers "offline simulation: yes or no, and why".

## Live tests have three kinds

- The Principle of Impactful Evidence sits at the top of `infrastructure/agents/CHARTER.md`. Minimum Force (section 7 below) also stands in `skills/live-debugging-proof-harness/SKILL.md`, `skills/rimworld-live-review/SKILL.md`, and `~/dev/MandrakeWorkflows/skills/test-pilot-sitting/SKILL.md`.

### 1. Every live scene has a contract
- Before its first run, every scene states: **the claim** (one sentence about what the mod does), **the entry point** (where the scene steps in and which decisions stay with the mod), **a valid opportunity**, **success** (program-readable game state, never only a mod log message), **forbidden effects** (lost/doubled pawn, exception), and **the end** (when to stop looking).
- A program decides each run from the contract; an agent reads only a run the program cannot decide.

### 2. A run ends in one of eight outcomes, kept apart
- Outcomes: `SUCCESS`, `MOD FAILURE`, `RANDOM MISS` (valid opportunity, allowed miss), `ENVIRONMENT FAULT`, `APPARATUS FAULT` (our script, tool, or staging spoiled the run), `UNRESOLVED` (something failed and cause is unknown), `COULD NOT LOOK` (no reading), `TO HIS EYE` (program measurements pass; his brief look decides the remaining taste, tuning, art or behaviour).
- Classify `ENVIRONMENT FAULT` only when the record proves something outside the tested behavior spoiled the opportunity; if the mod could have spoiled it, classify `UNRESOLVED`.
- Any forbidden effect is `MOD FAILURE` in any run, even a spoiled one. Only `SUCCESS` speaks for the mod; no other outcome requires a later pass to cancel it.

- `TO HIS EYE` is granted only by an independent judge or the Conductor, never a maker of the check or scene. Every program reading passes; no error or unresolved cause remains. The grant records runs and hours, one yes-or-no walk question, measurements, leaning and pictures. The TO HIS EYE grant does not pass the bar or version. His answer and pictures remain references for the next version.

### 3. The kind says how a scene is judged
- An untagged scene is **Kind A (deterministic)**: it creates a valid opportunity on demand and the result is not random; one valid run decides `PASS` or `FAIL` (never use counts like "4 of 5").
- **Kind B (stochastic):** after a sincere attempt at control, the opportunity remains uncertain or the result is random by design.
  - Passes on one `SUCCESS` with no `MOD FAILURE` and no `UNRESOLVED` run on the same claim and build (meaning "seen to work", not a rate).
  - Write the run budget before the first run; ending the budget with no `SUCCESS` is `INCONCLUSIVE`, never `PASS` or `FAIL`.
  - Where the result is random by design (yield, drop chance), pass on `X` successes in `Y` valid opportunities. `X` and `Y` come from the intended yield and from the testing budget, written before the first run (check rates offline whenever possible).
  - **Short of X of Y:** before the first run, the scene contract marks `X` as `needed` or `guard` (`x_of_y_mark`), and a shortfall then decides itself (`needed`: the scene does not pass; `guard`: the shortfall is recorded and the scene's other readings decide). Only an unmarked shortfall escalates to the Conductor.
- **Kind C (intermittent hunt):** a temporary hunt for an intermittent fault looking for evidence of failure. Never part of a mod's final acceptance suite; may use Kind A or B scenes for exposure while keeping their verdicts separate.

### 4. Tags B and C carry their evidence
- Tag B names what spoils the run, what control attempts were tried, and why they were insufficient.
- Tag C names the symptom, observed frequency over opportunities, and trace location.
- The tester applies the tag (or the Conductor or user when missed). A tag changes judging rules and never erases a recorded run.

### 5. An UNRESOLVED run, and the hunt
- One `UNRESOLVED` run is recorded and holds the scene's pass until classified.
- Open a hunt when a fault is serious (one sighting suffices) or recurs. Never open a hunt silently: report to the Conductor what happened, why it matters, the next discriminating step, and its cost.
- Each hunt step answers a named question with pre-stated impact and spend, counting opportunities rather than runs. A hunt ends as one of four: `FIXED AND SHOWN`, `NOT A FAULT`, `STOPPED, UNRESOLVED`, or `HANDED ON`. Neither a found trigger nor a stopped hunt is a fix.
- After a fix, keep the forced scene in live acceptance only while recurrence is likely; otherwise move its check offline or retire it.
- A hunt stopped unresolved leaves a full record (symptom, player impact, trace, save, build, mod list, attempts, reopen condition); a serious unresolved fault requires a written Conductor decision at pass reported in the user's daily digest.

### 6. A spoiled environment is repaired, in proportion
- When a run names a spoiler, try to control it (hold/place inside the scene, calm test environment, smaller mod list, existing or new bridge tool). Lean toward building reusable bridge controls.
- The calm test environment is a named bridge profile reporting which controls switched on and which failed; every scene verifies required controls are active rather than assuming from a list.

### 7. Minimum Force
- Use the least force that keeps a scene affordable and reliable while leaving tested decisions to the mod. Whatever force bypasses is outside that scene's evidence.
- State which force step a scene uses and, in one line, why a lighter step was not used (trying every lighter step first is not required).

### 8. Verdicts keep, per scene
- A scene's verdict stands until a change touches what the scene reads or exercises; the record names the loaded game build, not only disk state.
- State the **testing horizon**: which complex claims are explicitly left to the user's walk and real play.
- Scope: all live acceptance scenes and intermittent hunts.
- Enforced by: `src/RimMandrake/rimflow/live_kinds.py` (each scene run that states its kind).
- Root line: `CLAUDE.md` §A live test declares its kind.

## The cheapest test that decides the bar

- For the Principle of Impactful Evidence (cheapest test first), read `infrastructure/agents/CHARTER.md` §The Principle of Impactful Evidence.
- **Cost ladder and `cheaper_why`:** order tests from cheapest to dearest—offline test, state read, one spawned/held pawn with one order, staged event, multi-pawn scene, raid (smaller mod list before larger)—and record why a cheaper tier cannot decide the bar in `cheaper_why` in `version/test_table.json`.
- **No raid unless the mod is about raiders; raid tests are paused:** a raid is hostile pawns acting under their own will (raid incident, mech cluster, assault/siege lord; a spawned/held/ordered hostile pawn is not a raid). While the control-store switch `raid_pause.paused` is true (`python3 src/RimMandrake/rimflow/raid_pause.py show`; `design/specs/2026-11-23-raid-tests-paused/boundary.md`), no run stages a raid until the scene library (`src/RimMandrake/Utils/scene.py`) can hold a raid still.
  - Lift the pause only via the user or Conductor (`raid_pause.py lift --why "..."`).
  - A raid-staging test reads `PAUSED: raid tests wait for the tools` (neither PASS, FAIL, nor UNMEASURED), and does not pause its mod. The version does not pass until the bar is decided, or the Conductor decides by name what becomes of the bar. Work building the raid tools itself is allowlisted and sets `RM_RAID_FOR`.
- **No season-long scripts; oversized scenes require `cheaper_why`:** give each scene one claim (`claims` in `version/test_table.json`). A live scene playing more than one game day or holding several claims is oversized and requires `cheaper_why`.
- **Unchanged:** mod bars, the three live-test kinds and eight outcomes, the user's walk, and offline tests of raid code.
- Scope: all live scene designs and test tables.
- Checked by: `src/RimMandrake/rimflow/raid_pause.py`.
- Root line: `CLAUDE.md` §The cheapest test that decides the bar.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Season-long play is play testing, not acceptance and not his walk

- "A long stretch of ordinary play goes well" is play testing—never part of passing a Design Version, never a bar, scene, check, or script, and never part of the user's walk.
- Keep the user's walk focused on gameplay, fun, theme, and UI over prepared sittings and a dense, labelled savegame. Remove any walk line asking for weeks or a season of play.
- Record play-testing claims in `design/RimMandrake/play_testing_list.md` or drop them, with no ticket.
- **Unchanged:** a bar whose sole text is long play goes to the Conductor to decide by name; offline mechanic models simulating a season of growth/fire/weather remain valid; slow mechanics tested in one staged scene with time advanced remain valid.
- Scope: all mod designs, test tables, and walk preparations.
- Enforcement: none, no program reads a walk plan.
- Root line: `CLAUDE.md` §Season-long play is play testing.

## Mod development runs on small lists

- Full-list testing is retired until the integration phase (which starts only on the user's word, around version 0.3.0 of every mod; world painting and world testing happen on the full list then). Record integration-only items in `design/RimMandrake/integration_phase_list.md` with no ticket.
- Run all mod development, tests, walk savegames, and user walks on small lists (or the union of small lists for a joint walk, §One walk may cover several mods). No test, stage exit, deploy, or savegame step may demand the full list.
- Each mod declares its small list in `design/concepts/<Mod>/version/small_list.json` naming a `modset_builder` tier. That tier includes every patched or required mod, all five expansions, an advanced-zoom mod (`ray1203.simplecamerasetting` or Camera+), and Character Editor (`void.charactereditor`, `CHARACTER_EDITOR` in `src/RimMandrake/Utils/modset_builder.py`). Individual tests may run on an even smaller tier.
- Verify patch coverage with `python3 src/RimMandrake/Utils/small_list.py check` (fails if a patch targets a mod absent from the list or if Character Editor is missing from a walk tier).
- The walk game is whichever game's Saves folder holds the walk savegame (`ArchBig` or `ArchSmall`); read walk build, deploy, and OWNER hold on that game. Any locked bar wording that still names the full list is voided by this rule without editing the locked bar.
- Scope: all mod builds, test tables, walk savegames, and deploys before the integration phase.
- Enforced by: `src/RimMandrake/Utils/small_list.py` (`check`, by hand and before a walk).
- Root line: `CLAUDE.md` §Mod development runs on small lists.

## Every biome map loads Huge Things

- The user, 2026-12-25, on their Contagion walk: "I think every biome tester map should just have Huge Things from now on, ok? It's fundamental to Baroque Biomes." On their Greentide walk the same morning: "Virtually all of these plants need Huge Things to click on properly. And their central click box is misaligned."
- Every list that loads a biome of ours loads Huge Things (`mandrake.rm.hugethings`, `src/RimMandrake/HugeThings/`) in front of our other mods: each test list, each walk list, each list a run writes for itself. Nobody adds it by hand. `src/RimMandrake/Utils/every_list_mods.py` holds the one table of such mods (`BIOME`), and the step that starts a game puts the mod in the list, with its current build in the game.
- Huge Things finds each plant that is drawn larger than its cell by itself and makes a click on its picture select it. The plant needs no mark in its def for that, and pawns still walk through it. Give a plant's def the `RM_HugePlantExtension` (`src/RimMandrake/HugeThings/Source/Extensions.cs`) only in two cases. In the first, the trunk must also stop pawns from walking through it. In the second, the click area must differ from the picture. Measure the extension with `src/RimMandrake/HugeThings/measure_huge_plant_masks.py`.
- A builder run of a biome reads the click in its own game, on a generated map: `RimMandrake.HugeThings.LargePlantClickProbe.Map(map)`. The reading is right when `missed` is `none` and `clearSelected` is 0; `behindAnother` counts plants that a nearer plant covers at that point, which is not a fault. The probe prints the time of a click too (a full Webwork jungle, 31,946 plants, 2026-12-25: 0.1 ms, and 1,006 of 2,453 clicks missed with the feature off, none with it on).
- The plants drawn larger than one cell, by biome: `python3 src/RimMandrake/HugeThings/large_plant_census.py`; the page of 2026-12-25 is `old-designs:design/RimMandrake/large_plant_census_2026-12-25.md`.
- Never change a saved walk to add the mod. A saved map loads with it: the list of the coming load gets it, the save stays as it is.
- Scope: every list with a mod of ours that holds a `BiomeDef`, on both machines, in this repo and in the runs of the HanSolo repo (`~/hansolo`, the separate repo whose runs build the mods).
- HanSolo refuses a biome walk without it and prints the repair: `walk_port.py` when it makes the list, `walk.py begin` before it takes the game.
Enforced by: `src/RimMandrake/Utils/every_list_mods.py` (each game start) and `src/RimMandrake/Utils/small_list.py` (each small list).
- Root line: `CLAUDE.md` §Mod development runs on small lists.

## One walk may cover several mods

- A joint walk covers two or more mods in one sitting, one game, one savegame, and one union mod list (`design/specs/2026-11-28-joint-walk/boundary.md`). Single-mod walks work unchanged.
- Build the joint mod list as the union of the walked mods' small lists (`joint__<tier1>__<tier2>...` in `src/RimMandrake/Utils/modset_builder.py`, containing all five expansions, advanced zoom, and Character Editor—never the full list), checked with `small_list.py check-joint <Mod>...`.
- Keep each mod's stations grouped together without renumbering (`walk_stage.json` numbers stay fixed), with `grid_key.md` in the capture folder listing mod, station number, and cells. Build with `python3 src/RimMandrake/Utils/walk_stage.py joint <Mod>... --game <free game>` (refuses if stations overlap or a later step resets the map).
- Keep verdicts independent per mod: one mod's failure never fails another mod in the same walk.
- A joint walk is optional, never required: no mod waits for another mod.
- Scope: user walks across multiple mods.
- Enforced by: `src/RimMandrake/Utils/walk_stage.py` (each joint walk that it stages).
- Root line: `CLAUDE.md` §One walk may cover several mods.

## A need that crosses two mods: the acting mod owns the contract, the item's mod declares

- Separate the **acting mod** (whose code performs the behavior) from the **item's mod** (which owns the target item).
- The acting mod defines a small contract in its code with a safe default for undeclared items, and owns a census check run on a mod list holding both mods (red on any covered item missing a declaration or breaking the contract).
- The item's mod declares against that contract in its own defs, guarded so the declaration is skipped when the acting mod is absent (`skills/rimworld-modding/references/project-engine-facts.md`).
- Neither mod hardcodes the other mod's defNames; the item's mod references only the contract.
- File a mixed-mod ticket under the one mod whose code changes (naming each other touched mod). On a passed version, ship the fix as the next patch version; hold another mod's pass only if one of its bars reads on the fault. Present the fix to the user on a joint walk (§One walk may cover several mods) at a station of the acting mod.
- Scope: all cross-mod interactions and mixed-mod tickets.
- Checked by: acting-mod census selftests (for example `src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py`).
- Root line: `CLAUDE.md` §A need that crosses two mods.

## What Python cannot reach goes into the bridge's C#; tests stay in Python

- **Authorized without asking:** whenever Python driving the game through the bridge hits something out of reach (per-tick capture or action, private/hidden field read, live value write, intra-tick event), add a generic instrument in the bridge's C# test-first without asking the user or Conductor first (file a ticket only with Test-2 evidence per §Touching code has a cost). Check existing bridge tools first (`skills/rimbridge-companion/SKILL.md` §0); never poll from Python around a single-tick wall.
- **Prove primitives cannot reach first:** before adding any new companion tool, show that `jawa/read_paths`, `jawa/static_call`, `jawa/act_batch`, or a mod hook cannot do the job.
- **Tests stay in Python:** keep all tests, scene steps, and verdicts in Python. Every C# addition must be a generic instrument callable unchanged by scenes of other mods—never a single-mod test, scene, or check.
- **Unchanged:** the driver lock, `build.py` gates, and work Python can already reach.
- Scope: `src/RimMandrake/bridgetools/` and all Python live test harnesses.
- Checked by: `src/RimMandrake/bridgetools/build.py` and companion selftests.
- Root line: `CLAUDE.md` §What Python cannot reach goes into the bridge's C#.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Mod Design Versions use Semantic Versioning

- Version every mod's Design Version as `MAJOR.MINOR.PATCH`:
  - **MAJOR:** redesign changing the mod's vision.
  - **MINOR:** Divergent additions extending or shifting the vision, written on the mod's next-version list (`design/concepts/<Mod>/version/next_version/README.md`).
  - **PATCH:** Convergent polish and corrections after a version has passed.
  - Pre-release versions are `0.x`, `1.0.0` is shipped to players, and pre-pass judge rounds are `-rc.N` (not a `PATCH`).
- The core Design Version rule and Convergent/Divergent definitions live in `~/dev/Lodestar/claude/rules/design-versions.md` (`~/dev/Lodestar/LEXICON.md`). The judge layer—Problem vs Polish and the Polish list, Judge deferral and its two grounds, and `-rc.N` rounds—is specific to this repo.
- **Problem vs Polish and filing decisions:** a Problem is a defect or an experience a player would reject as strange or disappointing (stays in current version); Polish goes to the mod's Polish list (`version/polish.md`) and does not block passing. Decide current-version vs next-version when the ticket is filed as active (never wait to decide at pickup). In this repo, the Conductor decides both Polish moves and current-vs-next classification, plus Judge deferral approvals (logged with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<call and reason>"` for the daily digest); helpers and judges file with their recommended class and evidence without waiting.
- **Judge deferral grounds:** a ticket once filed as current moves to the next version only by Judge deferral (approved by the Conductor). Deferral is permitted on two grounds only: it cannot be satisfied by its written acceptance tests, or it repeatedly fails its goal on weak evidence and no other bar depends on it.
- **Deep Desert Tribes is open (lifted 2026-12-19, `S20261220T002426Z-f5bc`):** faction work no longer waits for the user. The Deep Desert Tribes mod (`src/RimUtinni/PyrelandsMechanics`, `mandrake.rut.pyrelandsmechanics`, `design/concepts/PyrelandsMechanics`) has its own Design Version `0.1.0`; no owner hold stands on it. Faction work means building or changing what a faction is or does (defs, settlements, raids, trade, goodwill, rites, visitors, campaign place).
- Scope: all mods, versions, bars, and faction-work tickets .
- Enforced by: `src/RimMandrake/rimflow/mod_owner_hold.py` (the holds on a version).
- Scope-choice enforcement: none, the user's design choice occurs in the conversation.
- Root line: `CLAUDE.md` §Each mod has its own Design Version and §Faction work and every biome mod are open.

## A limit from before the Maturation Pipeline is suspect: act, or ask him first

- Never refuse an act because of a limit, gate, or refusal rooted in a decision predating the Maturation Pipeline: either act, or ask the user first quoting that old decision's date and text.
- In any "cannot be done" claim, tag such a limit as an old decision and challenge it before challenging newer rules.
- That rule does not weaken rulings made for or after the Maturation Pipeline (mod holds, machine-safety brakes); a limit reconfirmed by the user stands as a current decision.
- Scope: all agents and automated gates evaluating legacy restrictions.
- Checked by: no check.
- Root line: `CLAUDE.md` §No limit without the danger it guards.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Stops that the work did not cause: system failures, pipeline defects and asks for the owner

- A run that died of a system cause (killed, timed out, no result, never started) or that the user or Conductor stopped spends no trial of its item. Keep "failed", "void", "zero", and "could not look" distinct in every record. `./pipe void <run> --why "..."` marks such a run by hand; never refuse to void a run because a record is append-only.
- A known defect in our own machinery (code, tools, records, tests, pages) is fixed by the one that finds it, test first, in the same run (§Touching code has a cost, Test 2). The Conductor starts one detached direct worker on it in the same turn. A workaround by hand without the permanent fix is not allowed.
- For the evidence that an ask for the user needs, read `design/RimMandrake/delegation_policy.md` §1 and §2.
- Scope: every run, program and helper.
- Enforced by: `src/RimMandrake/rimflow/control.py` (`./pipe void`), for the void.
- Root line: `CLAUDE.md` §Stops that the work did not cause.

## A fault of form is repaired where it is found; it never stops the work

- **Definitions:** a **fault of form** is a presentation error (name, flag, missing paste or section, stale stamp, tool-generatable file, format, wrong slot count). A **fault of substance** is a work error (wrong mod, wrong test, dead run, unplanned machine/account failure). A **wait** ends by itself (planned account drain, held bridge, user game hold) and is neither fault.
- **Two repair routes, in order (`src/RimMandrake/rimflow/form_fault.py`, `old-pipeline:design/specs/2026-11-21-repair-at-the-refusal/boundary.md`):**
  1. **Repair and continue:** the tool repairs the input itself, prints `NOTE (form, repaired): <what> -> <how>`, logs the note, and continues (exit 0).
  2. **Return to the agent:** when only the agent can repair it, print `REFUSED (form): <what>` plus `REPAIR: <command or text to add>`. The same agent repairs and retries at once in its own context. Every launched brief states that a refusal naming its repair is an instruction to repair and repeat, never to stop or hand off.
- **Program callers:** never resend refused input unchanged; apply the named repair. A fault of form never voids a run, spends a trial, or waits for a hand, and never makes a run's verdict unknown.
- **Substance refusals that still bind:** see `design/RimMandrake/delegation_policy.md` §2 (the user's acts and OWNER bridge hold), §Owner hold, §One control store and `pipe`, §No launched agent is told its spend, §Account and capacity budget, and §No limit without the danger it guards.
- Scope: every gate, hook, tool, brief and agent.
- Checked by: `src/RimMandrake/rimflow/form_fault.py`.
- Root line: `CLAUDE.md` §A fault of form is repaired where it is found.

### His word and the Conductor's act are not refused

- When the user speaks in the Conductor window or the Conductor acts for the user, no gate, hook, or tool refuses the act for a missing quote, card text, card answer, or provenance flag (`design/specs/2026-11-20-owner-words-not-refused/boundary.md`). Record the act and add any missing provenance as a note or self-repair.
- For `--owner-said` shape rules, read `design/RimMandrake/delegation_policy.md` §3 (a question ending in `?` or a bare "yes" with `--why` is accepted; never put words the user did not speak into `--owner-said`, and record acts without a quote using `--per-ruling` or `--why`).
- No helper, tick, or other seat gains this exemption. Still binding: the user's acts, the OWNER bridge hold (duration in the control store, `./pipe settings`), mod holds for helpers, and `./pipe` stops.
- Scope: all ledger, hold, and control gates when invoked from the Conductor window.
- Checked by: `src/RimMandrake/rimflow/selftest_owner_words_not_refused.py`.
- Root line: `CLAUDE.md` §A fault of form is repaired where it is found.

### A refusal carries its path to pass; a criterion nothing could pass is an alarm

- **Structured refusal record (`refusal_contract.py check`):** every refusal carries its evidence, what the evidence shows, `would_pass`, `smallest_fix` (attainable and cost), and `criterion_verdict`. A malformed refusal does not count against the item or send it back.
- **Repairing wrong checks or criteria:** a judge repairs a wrong check or scene it finds, fairly, whether or not the evidence in hand then passes, and proves PASS and FAIL at relevant thresholds. No judge edits an owner bar (`## north star` or anything tagged `L4`, the level of the user's own review); changing an owner bar requires the user or Conductor (`delegation_policy.md` §2, naming `lost:` and `undo:` if looser).
- **Only a `CALIBRATED` brief's refusal binds (`infrastructure/state/judge_calibration/`, `old-pipeline:design/specs/2026-12-07-keep-judge-authority/boundary.md`):** a brief keeps its last earned calibration status across nearby edits; only a `FAILED` calibration run removes it. An `UNTESTED` brief's refusal is stored and shown only.
- **Loop stops:** the third refusal of one clause triggers repair of the criterion; the fourth refused verdict on one item goes to the Conductor.
- Scope: all judges, refusal gates, and calibration records (`design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md`).
- Enforced by: `src/RimMandrake/rimflow/refusal_contract.py` (the form of a refusal).
- Root line: `CLAUDE.md` §A fault of form is repaired where it is found.

## After a change, only the checks that the change touches run again

- **Applies everywhere:** `./publish`, offline tests, live scenes and manual live runs (`modcheck run <Mod> --item <ID>|--chains|--rows`, requiring `--full` for a full suite; never re-run a row merely because it shares a chain or precedes a needed row).
- A check runs again when a change touches anything it reads or exercises, or when the game build itself changes. A row from an earlier build stays valid while its inputs are untouched (`build_match.py`).
- **Declarations:** every check names the files and parts that it reads, never a whole folder, tree, suite or `"*"` unless genuinely whole-tree with `whole_why` (`design/specs/2026-12-04-tests-name-their-part/boundary.md`).
- **Named full pass only:** never tell the user all checks must rerun after a small change; list the touched checks.
- **`./publish` (`design/specs/2026-12-01-publish-door-delta/`, `design/specs/2026-12-01-door-form/`):** `./publish` selects only checks matching changed inputs (unknown reads stay in scope; pre-existing reds on origin alert without blocking unrelated landings; form faults repair or report in the same landing). There is no nightly run.
- **Accepted risk:** a change can affect an undeclared check; the user's walk and play guard that risk. Never add a full rerun to cover it.
- Scope: all offline, live and publish test runners.
- Enforced by: `src/RimMandrake/rimflow/tests_name_their_part.py` (the publish door) and `src/RimMandrake/rimflow/build_match.py`.
- Root line: `CLAUDE.md` §After a change, only the checks that the change touches run again.

## Known work is done directly; the pipeline is for what must be found out

- Full text: `infrastructure/agents/CHARTER.md` §Known work is done directly; the pipeline is for what must be found out.

## Mods keep their own state; all other work goes in the one list

- **Two kinds of state:** keep a mod's open work (version, bars, gaps, polish, next version) inside the mod's folder; put all other owed work in one list—the rimflow ledger—and close it there (`design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`).
- **Nothing else holds open work:** a handoff, log, status page, memory file, result file, or chat reply is never a debt store; file any debt found only there onto the ledger.
- **Views, escalation, and checks:** each kind of list work states the evidence that sends it to the user. Everything else proceeds and reaches the user's daily digest. Build user pages from the ledger by one rule (`owner_queue.is_his`). Never add a hard gate forcing an agent to reconcile records before ending; let programmatic outcome checks decide completion rather than notes. Trouble reports name the outcome at risk, why the recovery fell short, and the smallest clearing act.

### A set-down ticket waits until the Conductor starts it

- The user removed the **Workshop Pipeline** (List Pipeline), the program that started a helper by itself on an open ticket (his card of 2026-12-27 8:38 PM PST: "Remove it, fix the mod starter"; commit `76531ea1b16`). A set-down ticket waits until the Conductor starts it. `ticket_close.py` closes a ticket whose outcome check holds, once each hour (`src/RimMandrake/rimflow/upkeep.py`).

### Ideas that nobody has designed are Pre-Design Concepts, kept in their own store

- Store undesigned ideas as one file per concept in `design/pre_design_concepts/` (`design/pre_design_concepts/README.md`, `src/RimMandrake/Utils/pre_design_concepts.py`, `design/specs/2026-11-26-pre-design-concepts/boundary.md`), never as ledger tickets or in `design/V2_DREAMS.md`. A concept may be a new mod, capability for a nonexistent mod, agent, pipeline, or tool.
- Any seat may add a concept with no ticket and no ask. Include plain name, kind, one-sentence value, date added, source ticket, measured code-existence check, last offer date/answer, and full known body detail (verbatim user words from ledger, source prose/notes, card texts, design paths); never shorten a concept.
- Nothing schedules from `design/pre_design_concepts/`, and no sweep, filter, or judge ages, shortens, or drops a concept (§Old work is filtered does not apply); only the user drops one.
- A capability for a mod that exists does not go in the store. Such a capability goes on the mod's next-version list (`design/concepts/<Mod>/version/next_version/README.md`).
- When the user picks a concept, record a `Went to` line in its file (leaving the file as the record) and move it to intake, a next-version list, or a ticket. Close any old idea-only ticket with `rimflow close <ID> --no-code` naming the concept file.
- For the weekly Pre-Design Concepts card schedule and offer rules, read `design/RimMandrake/delegation_policy.md` §2.
- Scope: all owed work, mod state and Pre-Design Concepts.
- Enforced by: `src/RimMandrake/Utils/pre_design_concepts.py` (the concept store) and `src/RimMandrake/rimflow/ticket_close.py` (closed outcome checks, each hour).
- Root line: `CLAUDE.md` §Mods keep their own state; all other work goes in the one list.

## Spend in weighted tokens; the live game is never held for his look while he is away

- **Weighted tokens (`weighted_v2`), never money:** caps, and every human-readable spend line (`DETACHED RUN ENDED`, status pages, Conductor chat) count and state `weighted_v2` `tokens`, never the CLI's `cost_usd`. Weigh tokens by each model's published list prices in Lodestar's `sync/models.json` (`role_launch.MODEL_PRICES`, normalized to one uncached Opus 5.5 input token; unknown models fail loudly with no fallback weight). Keep list dollars internal only at the launch boundary (`spend_watchdog.py --cap-usd` via `role_launch.weighted_to_list_usd` / `WT_PER_LIST_USD` and run record `cost_usd`). Weigh runs from `modelUsage` (falling back to usage + model) and convert legacy `weighted_v1` via `role_launch.tokens_v2`.
- **Never hold the live game for the user's look while the user is away:** save staged looks (`*OWNER_LOOK*`), give the game back, and re-stage from the save when the user returns. Active OWNER bridge holds while the user walks still bind.
- Scope: all spend reporting, ceilings, and live-game staging.
- Enforced by: `src/RimMandrake/rimflow/role_launch.py` (it writes the figure of each run).
- Root line: `CLAUDE.md` §Spend in weighted tokens; never hold the game for the user's look while the user is away.

## No launched agent is told its spend; the hard cap is enforced from outside

- Keep every launched agent blind to its own spend, cap, and remainder: never place spend figures in harness flags, briefs, footers, hooks, packets, resume prompts, or tool output the agent reads.
- Ban `claude --max-budget-usd` in every launcher (it injects per-turn USD reminders).
- **One exception:** the save warning and emergency termination order sent to live runs when an account reaches 1% to 3% remaining (§Account and capacity budget), which carry percent left, burn rate, and estimated save time (never placed in briefs, footers, or resume prompts). Operations and `token_aware` Conductor runs may read account-level capacity status, never their own run spend or budget.
- **External hard cap:** enforce per-run spend stops from outside via `spend_watchdog.wrap(argv, cap_usd)` (`src/RimMandrake/rimflow/spend_watchdog.py`), reading `role_launch.transcript_usage` (`weighted_v2` at model list prices; unknown models stop by name) and emitting `error_max_budget_usd` / `stopped_by: spend_watchdog` so runs stay resumable and trigger normal alarms. Humans still read spend in weighted tokens on run records and status pages.
- Scope: all launchers, briefs, footers, hooks, and watchdogs.
- Enforced by: `src/RimMandrake/rimflow/spend_watchdog.py` (each launched run with a cap).
- Root line: `CLAUDE.md` §No launched agent is told its spend.

## One control store and `pipe`

- **Single SQLite control store (`~/.local/state/rimmandrake/control/control.db`, WAL, ext4, `src/RimMandrake/rimflow/control.py`):** control state binds immediately on launch with no git commit, publish, or tick (`RM_CONTROL_DB` redirects tests so no test touches the live store; `design/specs/2026-11-18-pipeline-control-surface/03-merged.md`).
- **One admission point:** every pipeline `systemd-run` launch goes through `control.launch_unit` in one transaction checking scope switches (`all`, `mod`, `stage`, `item`, `family`, `role`, `game`), accounts, and duplicate unit names, attaching an end receipt and an `ExecCondition` recheck so post-admission cancellations exit `REFUSED`. `selftest_control.py` fails any unlisted launch site outside `NOT_PIPELINE`/`BOOKKEEPING`.
- **Mod holds in store:** `owner_holds.mods` holds mods solely in the control store (no checked-in JSON mirror). `pipe on all` never lifts a mod hold, while `mod_owner_hold.py lift` binds immediately in the store.
- **Stopping work:** `pipe off` blocks new starts and lists live runs. `pipe stop <scope> --write-now | --at-easy-spot | --kill` blocks new starts, voids live trials, and prints affected units and mode (default `--at-easy-spot`, always printed; agents name the mode explicitly):
  - `--write-now` and `--at-easy-spot` deliver stop orders via `control.py hook` (`--write-now` escalates to `--kill` at its configured deadline, `control.WRITE_NOW_DEADLINE_S`).
  - `--kill` sends `SIGKILL` to the whole cgroup/scope, verifies death (reporting survivors without recording killed), and runs end-record and clone return for detached runs.
- **Unreadable store:** nothing launches, `pipe show` prints `CONTROL UNREADABLE: <cause>`, `pipe doctor` names the repair, and `pipe stop <unit> --kill` still works by unit name.
- Scope: all pipeline launches, stops, switches, holds, and consumables.
- Enforced by: `src/RimMandrake/rimflow/control.py` (each pipeline launch and `pipe` command) and `src/RimMandrake/rimflow/selftest_control.py` (the publish door).
- Root line: `CLAUDE.md` §Tools (`./pipe`).

## A ban he states is a Temporary Stop

The user, 8:27 AM PST 2026-12-15 (carried whole in the said record S20261215T162700Z-82c0): when the user
states a ban or a limitation, the record is a Temporary Stop with four parts: what it bans, why (the intention), when it
is expected to end (an event or a date), and when it ages out no matter what. The default age-out is 1 day from the
start of the stop, unless he states another. The name is Temporary Stop, an official object; a temporary pause is never
mixed with a long-standing rule.

- **The record:** `./pipe off <target...> --why "<intention>" [--what "..."] [--until "<expected end>"]
  [--ages-out <Nd|Nh|date>] [--owner-said "<his words>"]` writes one Temporary Stop over every target; `./pipe on
  <target> --why "..."` ends it. A missing part is filled (what: new starts on the targets; expected end: not stated;
  age-out: 1 day) and marked `MISSING: ask him once` in the printed template; nothing is refused for it. Every other
  writer of a control switch (`pipe stop` on a scope) writes a Temporary Stop the same way.
- **The age-out:** at its age-out the stop stops binding at once (the row's `until`), and the next upkeep pass (`upkeep.py`, on the metronome)
  lifts it as one control act whose why carries the four parts, with one `TEMPORARY STOP AGED OUT` line in the
  Conductor log; the daily digest reads the act from the store. A stop whose expected end is a past date reads DUE in
  `./pipe show` and `./now`.
- **A standing hold** stands on a long-standing rule and never ages out: `./pipe off <target> --why "..." --standing
  "<the rule>"`, and his own hold (`mod_owner_hold.py hold`, the owner layer). `./pipe show` prints the two lists apart:
  TEMPORARY STOPS (each with its four parts and the time left) and STANDING HOLDS (each with its rule). A row that is
  neither prints as UNCLASSED.
- **Stop orders on ended runs** stay in the store as the record of each order (who, why, when); they bind nothing.
  `./pipe show` counts them in one line and `./pipe show --all` prints each. A pending order whose run no longer
  exists is withdrawn with `control.withdraw_orders` and a why that names the missing run.
- Scope: every control switch of the one control store and every program text that states a mod's state.
- Page: `design/specs/2026-12-15-temporary-stop/boundary.md`.
- Enforced by: `src/RimMandrake/rimflow/temporary_stop.py` (the class at every write, the age-out sweep in `upkeep.py`)
  and `src/RimMandrake/rimflow/selftest_switch_writers_classify.py` (the publish door refuses a new writer of an
  unclassed switch row).
- Root line: `CLAUDE.md` §A ban he states is a Temporary Stop.

## A boundary page before pipeline code

"Pipeline machinery" below means any file matched by `pipeline_files` in `src/RimMandrake/Utils/pipeline_tests.d/`.

- **Decision 1, boundary page before code (`design/specs/<component>/boundary.md`):**
  - Required parts: `ACCEPTS`, `DOES NOT SURVIVE`, and `PROMISES`; add `LIFE CYCLES` if stateful across calls, `LIMITS` if enforcing any limit (each naming danger and evidence per §No limit without the danger it guards), and `OFFLINE SIMULATION` for new state machines (§Each design answers "offline simulation: yes or no, and why").
  - Name each promise (and any `SURVIVES` entry) with words; its test carries the exact same name (`src/RimMandrake/Utils/boundary_check.py`).
  - Pipeline machinery owes a page when the machinery is new. Pipeline machinery also owes a page when a change adds a state, an input form, a read of the outside world, or a verb that kills, deletes, locks or launches. A one-line fix owes none. An existing component gets its page when it is next extended, never in a sweep.
  - One fresh reader who did not write the page reads it before code is cut. A page landing ahead of code carries `PLANNED: <ITEM>` (passes `boundary_check.py` until its tests file exists); multi-item pages mark later promises `(PLANNED: <ITEM>)` until the implementing item adds their tests and removes the mark.
- **Decision 2, clean code:** follows §Code is clean when its promises are tested.
- **Decision 3, out-of-page claims:** record any claim outside the page as one line on `polish.md` or `next_version.md` beside the page (no ticket, no repair). For pipeline machinery without a page yet, a claim is a Problem only if a repo call site or documented command produces the input.
- **Decision 4, rare vs ordinary failures:** a complaint is a Problem only when it breaks a promise in ordinary operation (an input inside `ACCEPTS` at normal pace when the world answers, or the single failure a promise explicitly names as its subject). A rare failure (an unrelated crash/kill/corrupt store, a second failure during handling of a first, simultaneous events, or an unreachable input) is not a Problem: document it in one plain line under `DOES NOT SURVIVE` ("handled today, not promised" if already survived) and narrow the promise to stay true without building a fix. Moving a failure to `DOES NOT SURVIVE` accepts a risk and is a logged delegated Conductor decision shown in the daily digest.
- **Post-pass page changes:** adding a new accepted input, survived failure, or promise to a passed page is next-version work—never add it to current-version bars.
- **Codex and GPT reviews of pipeline machinery:** allowed using `src/RimMandrake/rimflow/roles/code_review.md` (or a prompt stating the significance rule, one full read + one fresh fix read with no third read, and the `polish.md` route). When a Codex/GPT reviewer cannot edit the clone, the launching run filters returned Problems by the significance rule. The launching run fixes significant Problems test-first, puts non-significant ones on `polish.md`, and runs one fresh read. Calibration lives in `infrastructure/state/judge_calibration/code_review.json` (an `UNTESTED`/`FAILED` status does not stop a review, only prevents its refusal from blocking by itself).
- Scope: all `pipeline_files` components, boundary pages, and pipeline code reviews.
- Enforced by: `src/RimMandrake/Utils/boundary_check.py` (the publish door, on a page and its tests).
- Root line: `CLAUDE.md` §Code is clean when its promises are tested.

## Owner hold

- Held-mod state lives only in the control store (`owner_holds.mods`; `python3 src/RimMandrake/rimflow/mod_owner_hold.py show` lists holds). The checked-in `src/RimMandrake/rimflow/mod_owner_hold.json` is a stub; `mod_owner_hold.py` mirrors to a file only when `RM_OWNER_HOLD_FILE` is set.
- **Adding or lifting a hold:**
  - Add a hold with `mod_owner_hold.py hold <Mod> --said "<words>"` (writes the control store and binds immediately; publish no JSON file unless `RM_OWNER_HOLD_FILE` is set).
  - Lift a hold only via the user (`mod_owner_hold.py lift <Mod> --said "<words>"`) or the Conductor window (`mod_owner_hold.py lift <Mod> --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "<reason>"`, logged as `delegated: scope` for the daily digest; publish the `BENCH.jsonl` ledger note). No helper, other seat, tick, or `pipe on` lifts a hold.
- **Lifted 2026-12-19 (`S20261220T002426Z-f5bc`):** the user ruled "Remove the limit of no faction work. Remove the held biome restriction." No hold stands on `PyrelandsMechanics` (the Deep Desert Tribes) or on Cauldron, Contagion, FeverWood, GelatinousSlime and Stillsand; faction work is open. Holds that stand for another reason (`./pipe show`) still bind.
- **Design text on held mods:** held mods are not deprecated and will return. Where a hold allows design passes (`mod_owner_hold.py allow-design`), helpers may write design text (while builds, tests, and live runs stay held) by launching with `--env RM_CONTROL_WORK=design` or `--read-only`. Art follows §Art runs on its own schedule.
- Scope: all mods held under `owner_holds.mods`.
- Enforced by: `src/RimMandrake/rimflow/mod_owner_hold.py` and `src/RimMandrake/rimflow/control.py`.
- Root line: `CLAUDE.md` §Faction work and every biome mod are open.

## Todoist is for to-do lists only, never an alert route

- No program, hook, unit, or agent may post a Todoist task as an alarm, alert, or page.
- Legacy Todoist alarm hooks in `src/RimMandrake/Utils/ops_core/phone_push.py` and `src/RimMandrake/Utils/windows/heartbeat.ps1` remain off by default (`RM_TODOIST_ALARM_POSTS=1` / `-TodoistAlarmPosts`; nothing sets them).
- Route CRITICAL alerts exclusively through Pushover via `src/RimMandrake/Utils/pager.py`, sent only by the Conductor or Operations (while still recording each alarm in logs, alarms files, and the ledger). Personal to-do syncs (Lodestar Burning, Hestia) are unaffected.
- Scope: all ops monitors, hooks, units, and alerting tools.
- Enforced by: `src/RimMandrake/Utils/alarm_route_lint.py` (the publish door), for the Todoist and Pushover routes.
- Root line: `CLAUDE.md` §Todoist is for to-do lists only.

## The root CLAUDE.md holds rule lines and pointers only

- Give each `CLAUDE.md` entry three parts: a plain heading, the rule in Simplified Technical English (no sentence over 20 words, active voice, one idea per sentence, consistent terms), and a pointer to the one file holding its full text.
- No guiding document carries provenance: no dates, no "by card", no user quotes, no `Ledger:` lines, no item or commit IDs, no incident stories, and no historical measurements. Provenance lives on the ledger and in commit messages.
- Avoid emphatic riddles and emoji shouting; convey force by stating what the wrong move costs.
- When moving evidence out of a guiding document, move it to its durable home (ledger, commit message, or history record) so evidence never vanishes (`checkable.py compare`).
- Scope: `CLAUDE.md`, `design/RimMandrake/standing_rulings.md`, and all other guiding documents.
- Checked by: `src/RimMandrake/Utils/guiding_prose.py` and `docs/crystallize/2026-12-08-reconcile/check_standing_rulings.py`.
- Root line: `CLAUDE.md` (top preamble).

## Rule prose can change without stopping a landing

- Edits to rule prose in `CLAUDE.md`, lessons, or `SKILL.md` files may land freely: drop tests that pin exact wording, headings, sections, or file size.
- Keep checks that guard named harms (such as retired commands) as advisory/targeted checks; any brief or hook needing specific rule text carries its own text, and tests continue to verify promised behavior.
- Scope: all selftests touching guiding prose, lessons, and skills.
- Checked by: `src/RimMandrake/Utils/rule_prose.py` and `src/RimMandrake/Utils/section_pointers.py`.
- Root line: `CLAUDE.md` §Where the full text lives.

## A prose requirement names the program that enforces it

- Every requirement in a rule file names the program that fails when the rule is broken. The rule files are the full-text files (this file, `delegation_policy.md`, `biome_rulings.md`, `CHARTER.md`, `GUIDING_PRINCIPLES.md`, `CODE_REVIEW_STANDARD.md`) and the role texts in `src/RimMandrake/rimflow/roles/`.
- Write the name as a line `Enforced by: `<program path>` (<what runs it>)` in the requirement's `## ` section. A hook, a door check, a launch check, a gate or a timer runs the program; a program that only prints advice does not enforce.
- A rule of taste or design that no program can decide carries `Enforcement: none, <reason>` instead.
- A requirement with neither line is an unenforced fault. Repair it: write the checker test first with a planted fault, or show that no program can decide the rule and give the reason.
- A `Checked by:` line is a claim that nobody has proved. When you change its section, replace it with `Enforced by:` (after you read the refusing code) or with `Enforcement: none, <reason>`.
- `rule_enforcement.py check` runs at `./publish` when a rule file changes. The check refuses a new or changed `## ` section with neither line, and an `Enforced by:` line that names a path that does not exist. The unmarked sections from before this rule are counted in `src/RimMandrake/Utils/rule_enforcement_baseline.json`; that count can fall and never rise. The check pins no wording, heading or size.
- Census, ranked faults and what is left: `design/RimMandrake/rule_enforcement_census_2026-12-14.md`. Page: `design/specs/2026-12-14-rule-enforcement/boundary.md`.
- Scope: every rule file named above.
- Enforced by: `src/RimMandrake/Utils/rule_enforcement.py` (the publish door, a row of `src/RimMandrake/Utils/publish_tree_checks.json`).
- Root line: `CLAUDE.md` §A prose requirement names the program that enforces it.

## There is no worldgen feature, in any version

- Permanently ban automated or programmatic worldgen and any player-facing worldgen, seed sweep, variant generator, or setting that could roll an alternative planet. Close such requests as dropped, never deferred to v2.
- Ship one fixed, hand-authored world as a savegame: any faction, ideoligion, or setting absent when the world freezes is absent from every player's game.
- Author the one map by realism first and inspect it visually via `worldview.py` (`old-designs:design/Jawa/worldbuilding/the_one_map.md`).
- Scope: all worldbuilding, scenario, and mod design work.
- Enforced by: `src/RimMandrake/Utils/worldgen_slider_check.py` (the publish door, on a change to any C# file), for a biome-rarity slider.
- Root line: `CLAUDE.md` §There is no worldgen feature, in any version.

## The old pipelines are retired

- The Maturation Pipeline, the Workshop Pipeline, the nightly test run and the Guardian test lane are retired, and their code is gone from main (`./old-pipeline` shows any part of it). HanSolo runs build the mods (`CLAUDE.md` §The Maturation Pipeline is retired). Launch helpers via `src/RimMandrake/rimflow/detached_helper.py`. Route design work by `infrastructure/agents/Agent_Policy.md`. Route ops alarms to Operations.
- Never reintroduce any retired `relentless*` module or pre-Maturation pipeline component, and never use the retired word `relentless` in any live name, setting key, unit, printed line, or page (`design/RimMandrake/retired_eras_index_2026-11-18.md`, `design/specs/2026-11-30-relentless-names-gone/one_page.md`). Rename remaining live paths containing retired `FOUNDRY` or `pulse` names via the tickets listed in that index.
- Retired seat `FOUNDRY` is not a seat: `rimflow` (`RETIRED_SEATS` in `cli.py`) and `infrastructure/state/flowworks_lane.json` map it to the Conductor's key (`BENCH`).
- Scope: all live modules, units, settings, pages, and seat keys.
- Enforced by: `src/RimMandrake/rimflow/selftest_retired_era_gone.py`, `src/RimMandrake/rimflow/selftest_retired_word_gone.py`, and `retired_loops_check.py`.
- Root line: `CLAUDE.md` §The Maturation Pipeline is retired.

## Facts you cannot guess

- **No game reads this repo:** writing a file here does not deploy it; deploy to ArchBig (`C:\Program Files (x86)\Steam\steamapps\common\RimWorld\Mods`) or ArchSmall's own `Mods` folder (§There are several live games).
- **Cold loads are slow:** a full-list cold load takes many minutes and a quicktest map ~90 s; never restart the game just to look (`design/RimMandrake/CLAUDE.history.md`, `rimworld-load-round` skill).
- **`ModsConfig.xml` describes the next load, not the running game:** ArchBig's lives at `C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Config\ModsConfig.xml`. Parse it (`ET.parse(p).find("activeMods")`) rather than grepping it or citing doc counts. Never restore the user's mod list; leave it on the tier needed for work (§Nobody plays during development).
- **Never guess a defName, field, or namespace:** verify via RimSage (`mcp__rimsage__*`), the def, `About.xml`, or `measure`.
- **Measure large artifacts, never scan:** use `measure` (`block_blind_scan.py` refuses blind scans); `0` means measured zero, unknown means `UNMEASURED`. Ask def existence through `game_defs.in_game(<Type>, <defName>)` (`src/RimMandrake/Utils/game_defs.py`; never query the raw def dump because Cherry Picker cuts defs via `CherryPicker.SHIP.xml`; `infrastructure/state/facts/dump-is-pre-cherrypicker.md`).
- **Engine & tool traps:** `Plant` ticks only `TickLong()` (a plant comp overrides `CompTickLong()`). `MayRequire` on a top-level `<Operation>` has no effect (guard with `PatchOperationFindMod`/`PatchOperationConditional`, and verify patch matches with `skills/rimworld-modding/scripts/validate_patch.py --defs <Defs root>` because unmatched conditionals log nothing). A member mod composed into `mandrake.rm.biomes` has no runtime packageId of its own. `modcheck run <Mod>` rewrites live `ModsConfig.xml`. Read the FIRST exception in `Player.log` when a new game fails to start. For full trap lists, read `infrastructure/state/facts/instrument_traps.md`, `infrastructure/state/facts/tool_traps.md`, `skills/rimworld-modding/references/project-engine-facts.md`, `infrastructure/agents/Agent_Policy.md`, and `skills/using-rimflow/references/traps.md`.
- **Dumps and harvests decay:** trust a dump or harvest only when its fingerprint matches the live mod set; design against the frozen `official` dump only (`infrastructure/GAME_STATE_WORKFLOW.md`).
- Scope: all sessions, helpers, and scripts touching RimWorld defs, logs, or live games.
- Enforced by: `.claude/hooks/block_blind_scan.py` (PreToolUse Bash hook), for a blind scan of the def dump, a savegame, a DLL, `Player.log` or `ModsConfig.xml`.
- Root line: `CLAUDE.md` §Facts you cannot guess.

## The weekly Crystallize pass improves the agents and carries the skill proposals

- Full text: `src/RimMandrake/Utils/crystallize_weekly_brief.md` §The weekly Crystallize pass improves the agents and carries the skill proposals.

## Sittings with the owner keep the advanced-zoom mod

- Full text: §Mod development runs on small lists (every sitting and walk mod list includes the advanced-zoom mod and Character Editor).

## If it flies in the fiction, it flies in the game

- Whenever you touch the def of a creature that flies in the fiction, give it real flight (do not sweep untouched defs).
- Implement flight using Core's `MaxFlightTime` stat and a whole-body directional flip-book (`flyingAnimationFramePathPrefix`), never a wing render tree with a Spastic node (`skills/rimworld-modding/references/flight.md`).
- An agent may run a live flight test. Flight is fast and hard to capture: stills show airborne state, track and speed, not animation smoothness (the Pyrelands hawk run), so read `Pawn_FlightTracker` state as the proof and do not claim a smoothness verdict from stills.
- A live flight test takes a game like any other work (`./game`, `rimflow bridge take`): no flag, purpose wording or seat refuses it.
- Scope: all flying creature defs, render animations, and flight tests.
- Checked by: `src/RimMandrake/rimflow/selftest_rule_homes_in_briefs.py`.
Enforcement: none, the flight warning guards a wrong claim (a smoothness verdict from stills), not a danger a program can see.
- Root line: `CLAUDE.md` §If it flies in the fiction, it flies in the game.

## Owner authority on the ledger — one field per kind of authority

- Full text: `design/RimMandrake/delegation_policy.md` §3.

## Any provider can do any pipeline job

- Build every pipeline component, interface, agent role, and product so a Claude Code run, a Codex (GPT) run, or an agy (Gemini) run can perform the job; `./acct` picks the provider rather than the design.
- Give every cross-run artifact (brief, record, transcript, result, stop order, liveness signal) a form all three harnesses read and write; reading only one harness's files, env vars, or flags leaves other providers unchecked or unable to start.
- Treat any provider gap as a defect to repair. Document the missing piece and reason on the component's boundary page (escalating very large repairs to the user with cost).
- Reserve a job for one model or harness only on measured evidence that others perform worse or cannot do it. Record the job, provider, evidence, and date in both the enforcing guard and the boundary page; a guard refusing a provider without that record is a defect.
- Treat a ticket's `provider` field as the user's order only when its ledger event carries his words (`--owner-said`) or his card (`--by-card`).
- Treat any other `provider` field (a filer's, a program's, a `--per-ruling` act) as a preference. A filer without his words may still file `--provider` as a preference.
- **Unchanged:** one Codex door, Codex leave line, account lines, and independent blind judging.
- Scope: all pipeline components, interfaces, role briefs, and launchers.
- Enforcement: none, a review of each new component reads it.
- Root line: `CLAUDE.md` §Any provider can do any pipeline job.

## A sound is clean

- Every sound of the project is clean: no white noise, hiss, static, bit crushing or noisy filter in a droid, an animal, a ship or a machine.
- Noise stands only in the sound of a thing that truly is noise: wind, waves, rain, steam, sand, fire.
- A technical place does not hum with noise by default. Give it the sounds of what works there.
- Enforced by: `src/RimMandrake/Utils/sound/selftest_voice_booth.py` (`./publish`), for each change that the voice booth makes of a voice.
- Enforcement: none for a sound from another source, because a program cannot yet tell the hiss of a filter from the steam that a sound shows.

## A record that a pipeline component writes stands alone

- Every record a pipeline component writes for another program or a context-free debugger—job result (`design/specs/2026-12-07-one-decider/result_template.md`), hand-off record, end record, `DONE.md`, status line, and wait reason—must stand alone so a reader can tell what happened and what to do without external context.
- Name the subject in each line. Use no pronouns for outside referents, no terms a reader cannot locate in one step, and no coined terms.
- Fill templated fixed-list fields strictly from the template's allowed values (never coin a value); report any failed reading with a plain cause (for example, `NOT READ: the clone is behind origin`).
- Run the binding-language check (`src/RimMandrake/Utils/guiding_prose.py`) on free text before the writer ends and repair every fault in the same run.
- Strict at the writer, never refusing at a reader: a language fault is a fault of form (§A fault of form is repaired where it is found); readers accept the record, note the fault, and move the work.
- Scope: all pipeline component records (`RESULT.md`, `DONE.md`, hand-off records, end records, status lines, wait reasons).
- Checked by: `src/RimMandrake/rimflow/job_result.py`, `src/RimMandrake/Utils/guiding_prose.py`, and `src/RimMandrake/rimflow/selftest_accept_records_stand_alone.py`.
- Root line: `CLAUDE.md` §A record that a pipeline component writes stands alone.
