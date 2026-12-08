# Standing owner rulings and process detail — full text

`CLAUDE.md` keeps a one-line rule and points here.

Each entry states what is true now. When a line becomes false, delete the line at once. Never add a note to it.
## The Conductor speaks with the owner's authority

- Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor speaks with the user's authority").

## Only six acts stay his; the Conductor may do the rest, mindfully

- Full text: `design/RimMandrake/delegation_policy.md` §1, §2 and §5.
## North-star validation state

- **Validation state is never written as prose: `modcheck floor --all` measures it.**
- **Walk findings from `doctor` are not automatically rot:**
  - `doctor` derives the mod of a walk from the BASENAME of the walk, never from its `subject:` line.
  - Per-feature walks that share a live mod's subject trigger `ORPHAN_WALK` and `SUBJECT_COLLISION` together; never "fix" a walk on an `ORPHAN_WALK` finding alone.
  - Per-feature walks are first-class via a `feature:` key.
  - Do not assume a backtick-only regex reads every walk's subject packageId (subjects may be backticked, bare or absent).
  - Do not re-open "modcheck status reads a stored field" as a live defect without a new measurement; the stored field appears only as a `[stored: ...]` drift annotation.
- Do not casually edit the `## north star` section of a mod.
  - The hash covers the **whole section including explanatory prose**, so any edit reverts the checklist to DRAFT until re-validated.
  - Bar-scoped hashing is declined, not deferred.
  - Remedy for false text in a hashed section: correct the text and re-validate in the same sitting, on the user's word or as the Conductor's act (`design/RimMandrake/delegation_policy.md` §2). Never leave false text standing to protect a hash.
  - Write only state-independent prose inside `## north star` (for example, never write "binds nothing until validated").
  - `modcheck/cli.py validate <Mod>` refuses unless both `state:` and `validated-hash:` header lines exist (blank values are allowed) and refuses a section that parses to zero bars.
  - For a dry run that writes nothing, omit `--owner-said`.
## In-game LLM access is the Claude Code CLI, never a hosted API key

- Every mod that calls an LLM shells out to **`claude -p "<prompt>"`** (Claude Code in non-interactive mode) as a subprocess. Such mods are the Oracle, the raid-redesigner and any future consumer.
- Such a mod never makes an HTTP call to an OpenAI-compatible endpoint.
- **Supersedes `OracleClient`'s original HTTP/OpenAI-compatible design** (`design/RimMandrake/llm_ingame_wiring_spec.md` §1, and `OracleHttpClient` of `src/RimMandrake/Oracle`):
  - No base URL, no model string, no API key field, no local Ollama fallback.
  - The two laws in `design/RimMandrake/llm_ingame_wiring_spec.md` stay unchanged: text/menu authority only; the game is whole with the LLM absent.
  - The async/timeout/kill-switch threading shape stays unchanged; only transport moves from HTTP to subprocess.
- The game process (Mono/Unity on Windows) launches `claude -p` via `System.Diagnostics.Process`, using the existing off-tick `Task`-based async pattern and reading stdout instead of an HTTP response body.
- Verify the exact `claude -p` invocation and output shape against a real local `claude -p` call before wiring `OracleHttpClient`.
- Environment dependency: the user's machine must have Claude Code installed and logged in; this is a host dependency, not a Mod Setting.
- The Oracle calls of the raid-redesigner ride whatever `OracleClient` becomes.
## A pit is a SUPERDEEP cell, not a building

- The ruling's authority is `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` (`rimflow show PIT_SUPERDEEP_COLLAPSE_1`). Read it before acting on `design/RimMandrake/pit_superdeep_collapse_spec.md` (which predates revisions listed in that item).
- A pit is depth 4 on the D/F (dug depth / liquid fill) primitive defined in `design/RimMandrake/flowworks_mod_definition.md` (§20 and §21).
- The fitting concept collapses to **spikes alone**. Oil and poison are FluidDefs. The oubliette is cut.
- An enclosed superdeep area is a room and becomes a prison room once a bed is in it.
- A pit traps each creature by its own climb capability, and a ladder lets a creature out (`design/RimMandrake/relative_depth_climb_design_2026-10-12.md`).
- `capture down` and `convert down` happen from the lip, because a creature trapped by a pit cannot leave.
- TEMPERATURE is the softening mechanism.
- The FlowWorks door family is **two** stuffable defs, not three.
## Shipping names are three-tier

- Every new packageId, defName, C# namespace and mod folder follows `design/NAMING_SCHEME_PLAN.md`:
  - **RimMandrake**: any RimWorld game (`mandrake.rm.<modname>`, `RM_`, `RimMandrake.<Mod>`);
  - **RimStarWars**: any Star Wars scenario (`mandrake.rsw.<modname>`, `RSW_`, `RimMandrake.StarWars.<Mod>`);
  - **RimUtinni**: this campaign (`mandrake.rut.<modname>`, `RUT_`, `RimMandrake.Utinni.<Mod>`).
- Never use a bare `RimStarWars` or `RimUtinni` C# namespace.
- Use "Jawa" in lore text only; dev tooling is exempt.
- There is no rename gate: a mod rename is ordinary owed work. Delete any doc citation of a rename gate as a reason to wait.
## Every mod ships superb Mod Settings

- Every shipped mod carries a real Mod Settings screen, with no exceptions:
  - an on/off switch per major feature/mechanic;
  - tuning settings where a number is the experience (spawn rate, interval, damage scalar);
  - defaults equal to shipped behaviour;
  - graceful degradation when every switch is off (the game still works);
  - a label on each toggle that acts only on a newly generated map.
- The switch for a mechanic is a plain on/off, default on, with no biome in it. Each "Enable outside this biome" switch becomes such a switch when its mod converts (`GUIDING_PRINCIPLES.md` entry 1).
- For biome-mechanic testing scope (tested in game on its home biome only), read `GUIDING_PRINCIPLES.md` entry 1.
## Biome mechanics work by their conditions

- Full text: `GUIDING_PRINCIPLES.md` entries 1–5; conversion list: `design/specs/2026-11-21-guiding-principles/conversion_list.md`.
## Direct Sun — one model, a pure function of geometry

- **Direct Sun** feeds vanilla heat (felt temperature → Heatstroke, no new hediff):
  - Felt heat = 55 °C × sin(sun elevation) × weather sun factor × the strength dial.
  - Sun elevation comes solely from the map tile's position on the planet (fixed in Utinni; on a day/night world, follows the clock or switches off).
  - No BiomeDef field, heat kind, `heatKind`, `heatOffsetC` or per-biome number changes shade or sun strength.
- **Shade is geometry:** roofs and parasols cover at every sun angle; structures and rock cast shadows whose length grows as sun elevation drops (low sun gives less intensity and longer shade; high sun gives intense effect and mostly covered shade).
- **Shade gear** is the parasol and roof structures (a tent is any quick roof; the standing sun shield is not a shade item).
- **Ambient heat** is normal vanilla RimWorld air temperature on the thermometer (including volcanic, steam and hot-fog heat); shade never changes ambient heat.
- **Tree shade:** day-side biomes with massive trees cast fixed-angle shade beneath them (ambient heat applies, direct sun does not). Model and adopt-or-fall-back test: `design/RimMandrake/tree_shade_model_2026-10-19.md`.
- **No animal or pawn ever vanishes without a readable sign.**
- **Hot water is physics, not a Scald exception:** hot water harms the same way on any map where it is, and faster than its steam; steam keeps its exposure clock (`RM_HediffComp_EnvironmentalExposure`, answered by ordinary heat armour). At the Scald's next version, rewrite its clock to read those conditions (`design/specs/2026-11-21-guiding-principles/conversion_list.md` §TerminalBiomes; `design/concepts/TerminalBiomes/TheScald_design.md`).
- **Verification:** no BiomeDef or patch under `src/` carries `heatKind`, `heatOffsetC` or any per-biome sun field; the Direct Sun selftest gives identical numbers at the same elevation in every biome.
- **Shipping home:** Direct Sun is required for Baroque Biomes; whether it ships merged into Baroque Biomes or as a stand-alone mod remains open — neither build the stand-alone split nor remove the option until the user decides.
- Design and migration: `design/RimMandrake/unified_direct_sun_heat_2026-10-19.md`.
## Every DLC is assumed

- **Every RimWorld DLC (Royalty, Ideology, Biotech, Anomaly, Odyssey) is a hard prerequisite of design, shipping and testing, exactly like the base game.**
- Anything shipped may depend outright on all five expansions (mechanics, defs, biome rosters, quests, scenarios).
- Never design, build, test, review, guard, file or report anything for a DLC-absent configuration; no standalone-without-expansion fallback tier exists.
- Keep `MayRequire` on **mod** guards for load safety; on a DLC, `MayRequire` is harmless and decides nothing — never read it as evidence that a DLC-absent case is supported.
- **Every test mod list includes all five expansions:** all `modset_builder.py` tiers set `dlc: True`; a tier's `want` list may narrow which mods load for isolation, never which DLC loads.
## Art runs on its own schedule

- Art is its own class of work. The game work pause, which mods advance, and a hold on a mod allow its art pipeline runs, art judging and installation through `art install`. A held mod's art install can change the def lines that name or size the new texture.
- Nothing else moves on a held mod. Builds, tests, live runs and stage advances stay held.
- An explicit `./pipe off <Mod>` still stops the art of that mod.
- Kept art replacement and its open exceptions follow `design/RimMandrake/delegation_policy.md` §2.2.
## Any slot may be queued for a redraw

- A redraw may be queued for any texture slot: empty, stand-in, donor, ours, or user-kept. No tool judges the slot's art state before a job is filed.
- The install protects kept art (`design/RimMandrake/delegation_policy.md` §2.2).
- Before queuing, search for art that was already made and ruled on (§Check for existing regenerated art before queuing more).
## Draw order

- More south draws in front for every large pawn, building and plant, game-wide.
- Built in `src/RimMandrake/MandrakePatches/Source/SouthDrawsFront/` (setting "Southern things draw in front").
- Measured limits: `infrastructure/state/items/RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES.md`.
## Correctness outranks seat ownership

- Full text: `infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership.
## Inaccurate material is DELETED, not superseded-in-place

- Full text: `infrastructure/agents/CHARTER.md` §Correctness outranks seat ownership. Remove wrong or dead content outright (git is the provenance), fix every inbound reference in the same change, use a one-line successor pointer only for content that moved elsewhere (never over wrong content kept in place), and single-source only what a generator can enforce (otherwise write a pointer).
## Git

**Operating doc: `design/RimMandrake/GIT_WORKFLOW.md`** — read it before touching git.

- **Work in your seat clone** (`/home/mandrake/rm/bench`) or the helper clone named by your brief (ext4, one writer each).
- `D:\Luke\dev\RimMandrake` is a **read-only mirror** of `origin/main` (no `.git`, refreshed every 5 min). Never write to it; Windows tools read it.
- **Land with the wrappers:** `./publish -m "subject" path…` or `land.sh <sha> <paths>`. Each prints `PUBLISHED <sha>` (pass that sha to `rimflow close --sha`). Realign with `./sync`.
  - Never use `git pull --rebase` (refuses on dirty files) or `git stash` (`GIT_WORKFLOW.md`).
  - Put the pathspec on `commit` (`git commit <paths> -F -`). Never use `git add -A`/`.`/`-a` (hook-enforced), never `--force`, never commit a file over ~50 MB.
- Committed and pushed is the only durable state; commit each finished unit and push at once.
- Proof of publication is `git merge-base --is-ancestor <sha> origin/main`, not an empty `git log origin/main..HEAD`.
- Keep file writes and commits in separate Bash calls: pre-push and PreToolUse hooks refuse a compound command whole.
- **Worktrees are OFF:** never pass `isolation: "worktree"` or run `git worktree add` (`block_worktrees.py` refuses both). Writing helpers edit in the window's clone (one at a time when paths could overlap), and the window commits explicit paths. Brief helpers that `reset --hard`, `checkout --` and `stash` are forbidden and any conflict is reported, never cleared.
- **Clone pool: 16 clones and a disk floor.**
  - When more than 4 writers work at one time, they may use a clone pool of up to 16 reused clones.
  - `scratch_clone.py` refuses a new clone at 16 clones or when free space on `/` (less the largest clone in the pool) is under `slot_allocator.ops.disk_brake_free_gb` in the control store (`./pipe settings`, the `DISK_LOW` line). No fixed pool size in GB applies.
  - `scratch_clone.py` reuses an idle pushed clone first, sheds leftover artifacts (ignored files, publish checkouts, packed loose objects), and reports count, GB, free space, floor and oldest. A pool clone with unpushed work is never reused.
  - Danger, evidence and promises: `design/specs/2026-11-22-clone-pool-disk-floor/boundary.md`.
  - One alarm, `disk.pool_breach`, fires on >16 clones, free space under the disk floor, or any helper clone holding unlanded work after an idle hour (pool, `rm/scratch` or session dir; `PROTECTED` is no excuse). It ignores trailing lesson/ledger commits bundled into the orphans store and commits whose content `origin/main` already holds under another hash.
  - Revert the pool (return to at most 4 writers at one time) if a clone strands work or free space on `/` goes under the disk floor.
- **Per-writer state, nothing shared:**
  - Ledger shards: `ledger/events/<SEAT>.jsonl` (`merge=union`, `ledger_lint.py`); never `checkout --ours/--theirs` a shard.
  - Queue views: rendered on read (`rimflow queue <SEAT>`).
  - Lessons: one file each under `infrastructure/state/lessons/`.
  - Review status records: under `infrastructure/state/code_review/`.
  - Artpipe state: outside git, at `D:\ClaudeWork\rimmandrake\artpipe\`.
- **Windows-side tools:**
  - C# builds go through `winbuild.py <Mod|csproj>`.
  - Codex goes through one Linux door (§One Codex door, one sign-in).
  - Commit a mod DLL together with its `.srchash` (hook `block_dll_source_mismatch.py`, on push). After a merge that touches a mod's `Source/`, rebuild; never pick one side's DLL.
- Drained historical work lives in `archive/*` tags on origin.
- Origin is SSH (`git@github.com:Lmandrake/RimMandrake.git`); an HTTPS fallback can use a one-shot token header (`gh auth token`).
- A `cd` in one Bash call persists into later calls: use absolute paths or `cd` back.
## Code is clean when its promises are tested

- **For all code** (mods, defs, C#, tools, hooks and pipeline machinery), CLEAN is judged against a stated page of promises (`design/specs/<component>/boundary.md`, in the form of §A boundary page before pipeline code). A file is CLEAN when three things are true:
  - a page names the file in its `Code:` line;
  - each promise on that page has a test of the same name;
  - those tests pass.
  After a later edit, the file stays clean while those tests pass.
- **"A full-file review finds nothing" is not a pass condition, for any code.** A review record (`mark-clean`) does not make a file CLEAN.
- **Two meanings of clean, named apart:**
  - PAGE-CLEAN: each stated promise has a passing test (`check` reads it; what CLEAN means everywhere).
  - READ-CLEAN: a cold read of these exact bytes found nothing significant (`mark-clean` writes it, `check --record` reads it). The standing scan writes READ-CLEAN and never makes a file PAGE-CLEAN.
- **A finding is significant** when a measurement shows it breaks a stated promise or causes a failure, or when a prediction with a concrete case (this input, this wrong result) shows the same. A prediction with no concrete case is not significant.
- **The reviewer fixes a significant finding on the spot**, in the same job: write a test first and see it fail, then fix the code and see the test pass. No ticket carries the finding to a separate builder.
- **Precisely one blind reread checks a fix in a code review.**
  - For a mod fault fixed in a sitting, §Touching code has a cost applies (the reader reads only the fix).
  - One fresh reader who did not make the fix reads the fixed file once (receiving the file, its page and tests, not the diff or earlier findings).
  - A run that fixes code reads its fix with `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...` beside the run (prepared session holds the brief and rules only; the fixing run waits for the sealed record and yields the files if the reader finds a repair). Every code fix is read, including tests, lints, hooks and small utilities. No fresh-reader ticket or later reader run follows. The footer of each detached helper's brief carries this rule.
  - If the reader finds nothing significant, the review is over.
  - If the reader also finds a significant finding, the reader fixes it (same test rule) and flags the file (`code_review_status.py flag <path> --why "…"`). That ends the read; the flag goes to the weekly examination. There is no third read.
  - **Test gaps do not flag a file.** In a test gap, the code keeps the promise but no test would go red if it broke (`src/RimMandrake/rimflow/roles/code_review.md`). The reader writes the test (red on a planted fault, green on real code) and marks each read file clean. Flag a file only when changed for a broken promise, or for a page line or test that read wrong on real code; a test file that only gained a test for another file's fix is not flagged.
  - **Selftest hygiene flags a file only when a concrete case shows its harm.** Selftest hygiene is a leaked temporary folder, an unisolated environment variable, or a weak/tautological assert. Flag the test file only when the test writes live state (ledger, control store, dispatcher/dispatch state, repo file) or reads red on correct code. A weak or tautological assert is a test gap; a leaked temp folder or isolation with no named live write/wrong reading is polish in a changed file, and the reader marks the file clean.
  - **A rare input flags no file.** A rare input is an absent ledger or store, missing or malformed argument/config value, or missing `/proc`/cgroup root that no call site in the repo and no documented command makes. Hardening against a rare input is polish with one line under DOES NOT SURVIVE, and the reader marks the file clean. Flag only when naming the call site, documented command or real failure that makes the input, or when the same fix corrects a wrong reading in ordinary operation.
- **New pipeline machinery gets the same blind read:** include new pipeline files in `fresh_reader.py read --fix <sha> <path>...`. `src/RimMandrake/rimflow/fresh_reader.py` and `src/RimMandrake/rimflow/new_machinery_review.py` (under `src/RimMandrake/rimflow/roles/code_review.md`) still serve any existing reader tickets.
- **Flagged files are examined about weekly:** read `code_review_status.py list --flagged`, ask whether the definition of significant must change or the code is genuinely unstable, and record the answer with `code_review_status.py unflag <path> --why "<answer>"` or a ticket note. The Friday run of `rm-findings-judge.timer` (`src/RimMandrake/Utils/findings_judge_friday.md`, weekly Opus `claude -p`) runs this examination and files rule candidates.
- **Minor nits and insignificant claims:** in a file the run changed, fix before the fresh reader (§Touching code has a cost, polish rule). Any other nit goes as one line on `polish.md` beside the page; the next Work Bundle that changes that file takes the line. A polish line is never a ticket.
- **Filing gate:** a new ticket must cite a broken promise or a failure; file one ticket per source event, never one per symptom.
- **Standing scan on quiet files when idle:** a quiet file is unchanged for 7 days or more; the scan reads mod content first when no mod step needs the machine, using the same significant/fix/one-reread/flag method (`src/RimMandrake/rimflow/quiet_scan.py` on `rm-quiet-scan.timer`; page `design/specs/2026-11-24-quiet-scan/boundary.md`; view on Desktop `CODEBASE_NOW.html`; `quiet_scan.py status`; switch off with `./pipe off family:quiet_scan --why "..."`; run one file now with `quiet_scan.py tick --apply --hand "<why>"`).
- **A mod's locked bars are the page of every file inside the mod:** promises are `design/concepts/<Mod>/version/locked_bars.json`; tests are the deciding test table rows (no locked bars -> NO PAGE; bar with no test or red test -> DIRTY; bar whose test has not run on these bytes -> UNREADABLE; detail: `design/specs/2026-11-19-clean-means-promises-tested/boundary.md`).
- **Code with no page reads NO PAGE, not DIRTY:** code gets its page when next changed or when on a mod's next-step path (never in a sweep for untouched code; see also §A boundary page before pipeline code Decision 1).
- **Commands (`python3 src/RimMandrake/Utils/code_review_status.py`):** `check`, `check --record`, `mark-clean`, `flag`, `list --flagged`, `unflag`. `check` runs each covering page's test file once and exits 0 (CLEAN), 1 (DIRTY), 3 (UNREADABLE, including unregistered or unreadable rows in `src/RimMandrake/Utils/boundary_pages.d/`), or 4 (NO PAGE).
- **Before spending a review on a file, check that it is still reachable:** a Python file is a dead-file candidate when it has no importer, no doc/hook/script `python3 <it>`, and no CLI entry point; a `.cs` file is one when dropped from `.csproj` or with no live caller (including reflection-registered bridge tool names). Verify before filing or dropping — never delete on grep alone, and note human-run scripts.
- **What this does not change:** the mod judge rule (§The judge refuses flaws, not polish), Codex/GPT pipeline reviews (§A boundary page before pipeline code), "The test is built with the item", "The pipeline fixes its own defects", and a mod's Polish list (Conductor decides moves; Work Bundles take lines for files they change).
- **Verification:** `code_review_status.py check` reads NO PAGE on an unnamed file and CLEAN on a page with passing promise tests; a FLAGGED file reads FLAGGED in `list` and `mark-clean` refuses it; `roles/code_review.md` states reviewer-fixes + one blind reread.
## Touching code has a cost; if you see it, do it

- **Who this binds.** The rule binds every fixer that receives a ticket, and every reviewer and judge.
  - The rule also binds every pipeline monitor before the monitor files (Operations, ops alarm filers, findings judge, sweeps).
  - The rule binds open tickets of any age: drop any open ticket that fails test 1 with `not worth the touch: <why>`.
- **Test 1, the worth of the touch, asked before the touch.**
  Change code, a def, a test, a hook or a brief only to fix something that someone would care about. The touch is worth
  it when one of these is true:
  - the finding is significant, and ordinary operation reaches it.
    - §Code is clean defines significant: measured, or predicted with a concrete case, to break a stated promise or cause a failure.
    - Ordinary operation reaches a finding when a call site, documented command, player's game or later run produces the input;
  - a failure happened: a run, a test, a player-visible fault, or the user's report;
  - its ticket has a red test that shows misbehaviour (a wrong result or failure); a red test that only restates the ticket is not a go; a judge reads each red test.
- **A real chance of voiding a run is always worth the touch.**
  - A void is a run killed, timed out, never started, a lost trial, or a run's lost work (§No trial is spent by a system failure).
  - "Real" means a failure that happened, or a concrete case in normal use. Do not repair an imagined fault.
  - A rare failure listed under DOES NOT SURVIVE (§A boundary page before pipeline code, Decision 4) is not a real chance until it happens once; then it is a failure and worth the touch.
- **A finding that fails test 1 gets no ticket.**
  - If the finding is in a file that your run changed, do it now (the polish rule, below).
  - Else write one line on `polish.md` beside its page (or in your report where no page exists).
  - Drop an open ticket that fails test 1 with `not worth the touch: <why>`. (This does not trim worthy work; `roles/conductor_cards/pipeline.md` §Goals and cuts still forbids cutting worthy work to save spend.)
- **Test 2, if you see it, do it.** You are the fixer. When you find a fault, fix it in this run, test first (write the test, see it fail, fix, see it pass, publish). Hand it on only with test-2 evidence:
  - your verdict must stay independent of the work (never stops a blind judge that sees a fault: the judge fixes test first and a new blind judge validates);
  - you lack the tools or the access (a read-only role; a live-only fault and no bridge);
  - the fix is not known after a real attempt: name what you tried;
  - it needs one of the user's six acts, or it changes a north-star bar (a looser bar is the Conductor's act; `delegation_policy.md` §2);
  - another live run holds the files.

  A large task, a long run or a full context is not evidence; a fresh session goes on from your notes. Any ticket you file carries that evidence and the fix you would make. The one copy of the statement and evidence list in code is `src/RimMandrake/rimflow/fixer_rule.py`.
- **The polish rule:**
  - A run that changed a file does the polish of that file in the same run, before the fresh reader reads it, so polish adds no second read.
  - A Work Bundle takes each open line of the `polish.md` of its mod or subsystem that names a file the bundle changes, does the line (after verifying it is still true; delete stale/wrong lines), and removes it from `polish.md` (`work_bundle.py` `POLISH_RULE`).
  - Write a polish line in three cases only: it names a file the run did not change; it names a concrete risk after `risk:` (this change, this possible wrong result); or the change would move a bar, is a new feature of the mod, or is one of the user's six acts. A line recording a done act (such as a removed check) starts `record:`.
  - A blind judge that sees a fault fixes it in its run, test first; a new blind judge validates the fix.
  - Polish never moves a bar; a pass never waits for a polish line naming an unchanged file.
  - Make each polish change its own commit with a subject starting `polish:` so a regression can be traced and reverted.
  - Keep polish not covered by the run's own tests out of files the run did not otherwise change.
  - In a helper run, `./publish` refuses and hands back a new polish line naming a changed file with no `risk:` or `record:` part (`src/RimMandrake/Utils/polish_door.py`; page `design/specs/2026-11-25-polish-door/boundary.md`).
- **Test 1 comes first.** "If you see it, do it" never licenses a touch that fails test 1.
- **A fault is fixed in the sitting; a wrong check is repaired or removed there; neither sends the mod back**. The significance rule extends to an inappropriate or insignificant test.
  - Class each failed or unmeasured check first in `class`: MOD (mod is wrong), HARNESS (check is wrong), SITE (staged scene is wrong; skill `live-debugging-proof-harness`).
  - A wrong check or scene is worth repair only if a bar would go undecided without it. Remove a check no bar needs from `test_table.json` (and delete it when nothing else names it), recording one `record:` line on `polish.md` with no ticket.
  - "A failure happened" (test 1) does not by itself make a wrong check worth the touch.
  - The agent that classes a check wrong repairs it in the same sitting and runs it again while the game is up. "My verdict must stay independent" and a long task do not excuse a wrong check or scene (the repair does not touch the mod).
  - The guard that replaces distrust: a repaired check counts only when seen to FAIL on a planted fault or known-bad state (blind challenge planted cases, `--old`/mutant switch, or known-bad save), seen to PASS on the real build (a judge repairing a check shows PASS and FAIL at relevant thresholds, ignoring whether evidence in hand passes or fails, §A stage is a report card), and both readings are recorded beside the row. A needed check whose repair cannot be shown both ways stays UNMEASURED with an owner, never PASS.
  - The judge or driver that can fix a mod fault fixes it in the sitting: a before/after test (red on parent, green on fix), the fix, and the check shown passing on the fixed build (rerunning touched checks in a visit).
  - Validate each repair beside the fixing run with a fresh reader holding the fixed files, pages and tests (prepared brief and rules only; fork or fresh start). For repeated mod repairs, follow the report-card judge loop.
  - When a line item fails after its report card completed, each card whose exit reads it reads open until its rows are green. The same run repairs it; no stage record moves back and no run ends (`report_cards.py`). Only two things are handed off instead of fixed in the sitting (without moving a stage record back):
    - a mod fault the sitting could not fix, with test-2 evidence (no tools, fix unknown, another run holds files, one of the user's six acts, a north-star bar);
    - a bar left undecided.
  - A wrong check or scene never moves the mod back. The driver or judge files each handed-off line before ending; the router files only what they did not.
  - **Any role that needs the live game to finish a fix takes it when it is free**, judges included (§The bridge is passed through one file).
  - A resume never crosses a blind boundary: blind judge, fresh reader, examiner, challenger and coverage judge always start fresh. Runs that keep context (continuation, holder, red-seen proof) resume only their own session.
  - A run that edits a deciding test records its red run with `maturation.py red-seen` before closing.
  - In the blind challenge, a judge may repair the check or scene a Problem is `against` (shown both ways); a Problem fixed in the mod owes its fresh reader.
  - Enforced by `maturation.py` (`read_ingame_exit`, `read_exit`; briefs carry `WRONG_CHECK_RULE`, `RED_SEEN_RULE`; page `design/specs/2026-11-20-wrong-check-fixed-in-sitting/boundary.md`; test `src/RimMandrake/rimflow/selftest_wrong_check_fixed_in_sitting.py`).
- **Group the repairs.** Fix tickets with one cause, or in the same files, in one run and one context.
- **A stopping level in every judging brief:** every brief that reviews, judges, audits or files findings states three things: the level that is enough, when to stop looking, and the polish route that files no ticket. Any count in a brief names the danger it guards beside the count (§No limit without the danger it guards). Until a calibration run checks a brief's stop rule, that rule is only words.
- **Which change gets a blind read:** a Tweak runs its offline checks and lands with no blind read, code included (`design/specs/2026-12-01-tweak-process/boundary.md`). A Tweak that changes a mod's C# file marks that file unread on its receipt for `gemini_scan_census.py` (`design/specs/2026-12-03-gemini-scan-census/boundary.md`). On the direct line, a known job that changes code gets one fresh read, and one that changes only text, data, art or records gets none (`design/specs/2026-12-05-direct-line/boundary.md`). The pipeline is NOT to be used to "bless" a small change.
  - A non-code small change (defs, art, settings, text or a read-back) is checked on the spot and closed with `rimflow close <ID> --sha <sha> --evidence "<what ran and its result>"`.
  - A seat or helper that finds why an item is stuck makes the fix, runs the remaining check, and closes the item with that evidence — never write a diagnosis or `NEXT:` onto the ticket instead.
  - Never queue, unhold or re-release an item for a check alone; return an item to the pipeline only when real build work remains.
- **How the rules fit:** §Code is clean when its promises are tested applies this rule to code review; §The pipeline fixes its own defects is test 2 for pipeline machinery; CHARTER's "See it, fix it, then" is test 2 for small fixes (and larger fixes are also yours unless test-2 evidence applies).
- **Checked by:** `src/RimMandrake/rimflow/selftest_touching_code_cost_rule.py`.
## Old work is filtered before any process takes it

- **What it binds.** Every process that takes old work (a ticket or polish line written before the run that takes it): a Work Bundle, fixer, pipeline monitor, sweep, judge, or hand.
- **The filter comes first.** Before taking old work, verify that the fault/gap/nit is still true in current code and that doing it does not undo a later change, break a promise or move a bar.
- **The older, the more proof.** A line from this run or current build needs a read; an older line or ticket needs a read against current code and its test run on the current build where it has one; a ticket predating a changing ruling needs both plus judgment against that ruling.
- **What fails the filter.** Delete a stale or wrong polish line; drop a stale or wrong ticket with its reason (`ALREADY FIXED` with commit, or `not worth the touch: <why>`). Do not do the work.
- **Workshop ticket intake.** The working run reads each ticket against current code first, records any missing split with `rimflow shape`, and works each permitted part in that run (a routed part keeps its ask and resumption condition). Old tickets admitted by home enter the same kind of Work Bundle. A program drops or closes old work only with proof that the target is gone or its outcome check holds on main; the working run judges all other evidence. The game-work pause holds an unshaped ticket whose home is still unknown.
- **How it fits.** Work Bundle step 1 (`src/RimMandrake/rimflow/roles/builder.md`) filters tickets; the polish rule (§Touching code has a cost) filters polish lines; Test 1 still applies after the filter.
## What is where

**Art is judged against the canon library, and canon is the target.**

- `design/RimStarWars/canon_references/` holds the canon entries (creatures, species, droid chassis). Count the entries; never cite a number. Each entry has sourced canon, a visual brief against reference images, a `## Must show` checklist and `## Engine limits`. `AGENT_BRIEF.md` in that folder is the operating doc.
- **An empty `## ruling` means canon stands unopposed, not that the entry is unusable.**
- The user (or the Conductor as a recorded act, `delegation_policy.md` §2) rules on a deliberate departure from canon; replacing kept art stays the user's (`delegation_policy.md` §2.2). Ambiguity and contested regens go to the art judge first (`delegation_policy.md`).
- Keep three defect classes apart: a **missing gene** is edited in the def; an **engine limit** needs new art or more mask channels; a **rig limit** (Ithorian neck, Kaminoan proportions, Muun body, Lasat legs) cannot be fixed — art chasing a rig limit is waste.
- Art and cosmetic changes are delegated (`delegation_policy.md`): a judge agent applies `design/RimMandrake/art_judge_brief.md` (which also guards that pawn cosmetic changes never break animated faces).
- Every art review sheet shows the canon reference images and `## Must show` beside each row whenever the subject has a canon entry (or states that none exists).
- Art goes into the game through the art ledger and `art install` only (`design/RimMandrake/art_ledger_design_2026-10-04.md`).
- The user's art rulings live in `infrastructure/state/art_rulings/`, never only in `Transient/`.
- Folder tree and Transient rules (`Transient/` untracked, `*.decisions.json` tracked, pin with `transient_pin.py`): `CLAUDE.md` §What is where and §Transient. `rimflow sweep --transient` lists files by age without deleting them.
## Nothing reaches the owner unread

- Whatever we put before the user to judge (review sheet, art set, phone image, walkthrough map or save, list of rules, report, card material), the presenter first looks at every item an agent can judge — itself or through a naive judge (a fresh-context Opus that did not make the item; for a big sheet, use `gpt_consult.py`).
- Fix or drop what is obviously broken (does not render, does not connect, unrecognisable, contradicts itself or its spec, or repeats a settled ruling).
- For a walkthrough, take a zoomed capture of every station, connection and path, and examine each capture for faults.
- Send only surviving items, mark items an agent cannot judge, and include one line of what was caught. If the user's first comment is something an agent could have seen, the material was not ready.
- Enforced for sheets: `serve_gated.py`, `review_queue.py` and `sheet_to_artifact.py` refuse a sheet without a complete `<stem>.prereview.json` (`src/RimMandrake/Utils/art/prereview.py`). No agent composes the sheet page, while an agent still reads it.
- Unchanged: who decides (`delegation_policy.md` §6), the scaled-review gate, and a grader's score as evidence only. Traps: `skills/rimworld-live-review/references/traps.md`.
## Options he must LOOK at ship as a savegame

- When a pass produces in-world options for the user to judge (structures, layouts, creatures, pawn gear), build them and save the game rather than relying on screenshots alone.
- **One map, all options:** lay options out on a grid with non-overlapping pitch and write a grid key naming which option is at each cell.
- **Saves stay until their look is done.** Do not overwrite them on the next review. When nothing reads a save anymore, archive it, delete it, and list it in the user's digest (`delegation_policy.md` §5).
- **Stat the Saves folder after a save:** `rimworld/save_game` can silently write the current slot instead of `saveName`; confirm a new file appeared and no existing file changed size rather than trusting the returned path.
- Verify each option is actually present (`jawa/list_things` per slot); `thingsSpawned` is a net count and can go negative when builds clear plants.
- **An aftermath station has a START twin beside it** on every walk save: a station showing an aftermath (blast, collapse, flood) stands beside the unarmed before-state with matching key/name ending in `AFTER` and `START`. Check with `python3 src/RimMandrake/Utils/walk_twins.py check <save>` (`reviewmap.save_keeper` and Stage 6 exit refuse without it; page `design/specs/2026-11-24-walk-save-start-twin/boundary.md`).
## Check for existing regenerated art before queuing more

- Before filing a `fill_queue.py` job (or acting on "missing art" / "owed new art"), check whether art for that subject was already generated and ruled on; generate only what the search does not find.
- Search artpipe state by subject/defName first: `python3 src/RimMandrake/Utils/artpipe/artpipe_state.py find <term>…` (covers `done/`, `_artsrc/`, `registry.jsonl` and `art_status.json` in `D:\ClaudeWork\rimmandrake\artpipe`, and refuses rather than returning 0 when absent; inspect `rimflow_item_id` and `style_notes`).
- Check review sheets' `.decisions.json` (`Transient/*.decisions.json`, `port_tail_*`, `bulk_art_*`) so a fresh regen never discards an existing kept/replace/improve ruling.
## Canon stands beside every creature picture he judges

- **A sheet asking the user to judge a creature's art shows the creature's canon pictures beside our pictures** (`design/RimStarWars/canon_references/`); if none exist, the canon row says "no canon in the library" and is never omitted.
- **Pre-sheet judge check:** before the user sees a sheet, a judge agent that did not make the art compares each offered picture with canon and the creature's kept pictures and removes each picture that fails (except pictures still REDO after three rounds or split by two UNSUREs, which reach the user flagged per `delegation_policy.md` §6).
- **Redraws take design from canon and kept pictures:** never invent a new design; pass canon and kept pictures as generator references (where canon varies, use the canon picture the user named or the one nearest kept pictures).
- Tool and test: `src/RimMandrake/Utils/art/facing_set_sheet.py` (`src/RimMandrake/Utils/art/selftest_facing_set_sheet.py`); also carried in `design/RimMandrake/art_judge_brief.md`, `skills/rimworld-review-sheets/SKILL.md` and `skills/rimworld-art-evaluation/SKILL.md`.
## Spare capacity: finish, then strengthen, then explore — and a conditional pass is a pass

- When planned work runs out, spend spare capacity in order: finish, then strengthen, then explore.
- **Stop finishing or strengthening at a conditional pass** (never grind toward zero defects): hours of testing that turn up no issues, or only weak/partial issues that already went through several fix rounds. Record the conditional pass and move on.
- A conditional pass ends spare work and never passes a mod's version (only the user's walk does, `delegation_policy.md` §2.3).
- **Spare quota priority order:** when spare token capacity is available, spend it in this order: (1) quality work queued ahead; (2) durable no-review instruments (harnesses, instruments, wiring); (3) parallel helpers up to about 10 concurrent helpers (more than ~10 closes the fewest items per token); (4) clean/dirty code-review waves only as the backup plan (`src/RimMandrake/rimflow/roles/operations.md` §Success test). For ideas when a short-term need to burn tokens arises, also check the BURN row of `design/RimMandrake/operating_modes_2026-10-26.md` §1.1, `design/RimMandrake/spare_gpt_capacity.md`, and other recent short-term burn lists.
## Account and capacity budget

- Budget against the weekly reset and track and use GPT capacity too.
- The account order, leave lines and temporary rules live in one file that only `./acct` writes (`./acct plan` prints it; `./acct set numbers.K=V` changes one; pages `design/specs/2026-11-24-account-plan-one-file/boundary.md` and `design/specs/2026-11-20-account-drain/boundary.md`). Obey that plan: each account runs to its own line at any hour (no share reserved for evenings, no rough daily partition), and the order decides only which account is next.
- The Conductor may change the account order and the shared account's leave line as a mindful act with `lost:` and `undo:` (`delegation_policy.md` §2); money purchases stay the user's.
- **Soft line (account line + 2%):** notice, not a stop — land commits with `./publish` and start no new subagent inside an interactive window. Detached runs still start until a drain (`drain: true`).
- **End of an account (`design/specs/2026-11-24-account-end/boundary.md`):** use the account down to its own line without manually killing runs. At the warning line (2%, or 3% on fast/unread burn, scaled by burn rate; stale readings use safe values), warn live runs (including numbers and estimated time to save) to save state, publish finished work and keep working. At the 1% emergency line, send an emergency warning ("emergency: record your state immediately and prepare for termination"), pause briefly so there is <10% chance of hitting 0%, then initiate the switch without manually killing every run. An account with preserved space well above zero (such as Steven's) needs no emergency kill. If it is the last account, wait for a reset.
- The meter reads whole percents, so 1% is the lowest line the meter can see (0.1% waits for a finer meter).
- A switch above the line that rescues allowance from a reset waits for live runs too (up to `numbers.rescue.drain_h` in the plan).
- Do not stop runs or switch accounts by hand at the warning line; the plan drains them at the line.
## Nobody plays during development; only the canonical world saves are protected

- Nobody plays the game during development; no game or save belongs to the user. ArchBig is Steam's install on Archmagi; the user looks at staged work on ArchBig or ArchSmall.
- Only the canonical world saves (`infrastructure/state/CANONICAL_SAVE.md`) are protected (because repainting the world is slow). Every other save is disposable, and a test may remove things on any non-canonical save.
- Stop a broken game at once on any game (even while a hold stands) and report the stop.
- The user's OWNER hold and `./pipe off game:<name>` guard a look at staged work. Never put the game in fullscreen or in focus; the user controls the clock in a sitting.
- The CAMPAIGN profile of the companion guards a loaded canonical world save and nothing else (`design/RimMandrake/companion_handshake.md`).
- Delete any rule, guard, test or question that protects the user's play, game or non-canonical saves.
## There are several live games; a busy game is not a reason to wait

Scripted verdicts come from whichever game is free. Each game has its own install, bridge and lock:

| game | where | lock (`--host`) | what it is for |
|---|---|---|---|
| ArchBig | Steam's install on Archmagi, `C:\Program Files (x86)\Steam\steamapps\common\RimWorld` | `archmagi` (the default) | any work, the user's walks and looks included (§Mod development runs on small lists) |
| ArchSmall | its own install on Archmagi, `D:\ClaudeWork\rimmandrake\instances\b\game` (own Mods, BridgeTools, Saves) | `archmagi.b` | any work, the user's walks and looks included |
| Steve1, Steve2 | SteveDesktop, through `infrastructure/stevedesktop/RUNBOOK.md` | `stevedesktop`, `stevedesktop.b` | any work (through the SteveDesktop test lane) |

- **Game names:** ArchBig, ArchSmall, Steve1 and Steve2 (Steve1/Steve2 are game names; SteveDesktop is the machine). Name the game by its name in every human- or agent-facing line. Inputs accept any letter case and legacy aliases (`a`, `b`, `game:a`, `archmagi`, `archmagi.b`, `stevedesktop`, `stevedesktop.b`). Tools refuse unknown names or another machine's game name by name (never defaulting). Internal lock keys, instance letters/folders, `RM_GAME_INSTANCE`, control-store scopes (`game:a`) and ledger history stay unchanged. One map: `src/RimMandrake/rimflow/game_names.py` (`design/specs/2026-11-20-per-game-hold-own-install/boundary.md`, `src/RimMandrake/rimflow/selftest_game_names.py`).
- **Bridge holder:** one process drives one game at a time (`game_lock.py query|claim|release|run ArchBig|ArchSmall`; `rimflow bridge who|take|release --host <lock>`, default ArchBig; `RM_GAME_INSTANCE=b` targets ArchSmall). Two holders may drive two games simultaneously; one holder never drives two games. Every rule of §The bridge is passed through one file applies to each lock.
- **Policies:**
  - Choose the game by the work; send any work to any free game (ArchSmall or SteveDesktop if ArchBig is busy/held). No check needs ArchBig over another game (full-list testing is retired, §Mod development runs on small lists).
  - A seat that needs ArchSmall starts it without asking: `python3 src/RimMandrake/Utils/game_instance.py launch ArchSmall --wait`. Do not run the full mod list on ArchSmall beside ArchBig (Archmagi's RAM cannot hold two full lists above its 12 GB free-memory floor).
  - The user's walk holds only the walked game (`./pipe off game:ArchBig` or `game:ArchSmall`); other runs use the other game.
  - Never write or say "waiting for the live game", "needs the live game" or "the game is busy": name the game and say why no other game can take the work. A tick line, brief, refusal or status page saying work needs a game while a game is free is a pipeline defect — fix it in the same run (§The pipeline fixes its own defects).
  - The pipeline picks the game with `pick_game` (`src/RimMandrake/rimflow/maturation_dispatch.py`) for in-game visits, Stage 6 holders, and holders on spent offline road-backs of game-only items.
  - Detail: `design/specs/2026-11-20-per-game-hold-own-install/boundary.md`, `design/specs/2026-11-20-tick-game-only-exit/boundary.md`, `design/RimMandrake/two_rimworld_instances_2026-11-07.md`.
## The bridge is passed through one file

- One process drives each game at a time (for attributability, not ownership) via that game's driver lock (`design/specs/2026-11-21-one-game-lock/boundary.md`):
  - `python3 src/RimMandrake/rimflow/game_lock.py query [ArchBig|ArchSmall|all]`
  - `python3 src/RimMandrake/rimflow/game_lock.py claim ArchSmall --for "<what for>"`
  - `python3 src/RimMandrake/rimflow/game_lock.py release ArchSmall`
  - `python3 src/RimMandrake/rimflow/game_lock.py run ArchSmall --for "<what>" -- CMD`
- Exit codes: 0 free/done, 75 held, 3 user's hold, 2 could not look. `rimflow bridge who|take|release` and `./bridge` read/write the same lock and write ledger history; nothing decides from the ledger.
- The driver lock errs toward allowing: a dead process holds nothing; a live holder holds; `--force` cuts a live holder and records the cut.
- The user overrides every holder with `./bridge conductor|free`.
- **The user's presence at the machine is not an event:** nothing reads the user's keyboard or mouse clock; touching, leaving or returning never gates, delays, yields, requeues or aborts anything.
- When the game is free or ours, a seat may take the bridge (`rimflow bridge idle --for "<what>"`, `rimflow bridge take --idle-ok --for "<what>"`, `./game --idle-ok --why "<what>" ...`), deploy and restart on its own, listing each act in the daily digest (class `bridge idle`). Still binding: OWNER hold, `./bridge` override, no flyer flight (`--flyer`), never fullscreen or focus.
- **Any role that needs the live game to finish a fix takes it when it is free.** When free or ours, a judge, driver or fixer takes the bridge (`rimflow bridge take --idle-ok --for "<what>"`), starts the game (`./game --idle-ok --why "<what>" up`), finishes the fix, and releases at once. A mod does not wait a stage for a game that sits unused (`FREE_GAME_RULE` in `maturation.py` on in-game driver, blind judge and live fixer briefs; offline-stage fixers keep "Never take the bridge or a game").
- **The user's OWNER hold is takeable 20 minutes after the user's last deliberate interaction**, or when the user deliberately releases it. Deliberate interactions are only: a ledger event written by the user's hands (`./game`, `./bridge conductor|free`), a bare `./bridge`, a user chat prompt to a seat window, a question card answered in a seat window, or the hold's own events. Keyboard/mouse/presence and an agent's `--owner-said`/`--by-card`/`--per-ruling`/`--why` events never restart the clock (`is_his_act`, `src/RimMandrake/rimflow/owner_interaction.py`, `_take_decision`, `host_guard`). Until 20 minutes end (or if unmeasured), every take refuses (`--force` included), except the Conductor's mindful cut with `lost:` and `undo:` (`delegation_policy.md` §2; never cut for a flyer's flight).
- **Holding the bridge is blanket authorization:** while the lock says the bridge is yours, start Steam, launch the game, run a cold load or do anything else needed without asking.
- Only the user and the Conductor run `src/RimMandrake/Utils/broadcast.py` (`delegation_policy.md` §2). A seat's game-state relay (`./game --said ...`) is stamp-only (writes the ledger event and messages no window); peers read state via `rimflow next`.
- Run commands yourself (a `!`-prefixed paste handed to the user is a defect); give the complete native path for anything the user must look at.
## The Conductor has no closed sources

- Full text: `design/RimMandrake/delegation_policy.md` §2 ("The Conductor has no closed sources").
## The Test Pilot is a permanent way of working

- Full text: `src/RimMandrake/rimflow/roles/builder.md` §The Test Pilot is a permanent way of working.
## Retest only after a code change

- Full text: `src/RimMandrake/Utils/testq/retest.py` §The rule in full.
## No limit without the danger it guards; parallel work is the default

- Attack any decision that limits progress, productivity or parallel construction so it defends its requirement. Parallel subagent development is maximized up to the spare-capacity limit (~10 concurrent helpers, §Spare capacity) while reliable and fairly checked (`design/RimMandrake/parallel_review_2026-10-31/`).
- **Test for any guard:** no needless ceremony; each element defends precisely what it protects against with evidence that the danger happens, and protects cheaply.
- **Scope:** every cap, pause, wait, timeout, wall time, retry/attempt bound, rate/per-tick count, concurrency count, grant expiry and text cut in code, configs, role files and briefs. A limit inside a mod's gameplay is judged by that mod's design.
- **Each limit names two things where set** (comment beside the number, boundary page under LIMITS, or brief):
  - the **danger** it guards (what goes wrong without it);
  - the **evidence** that the danger happens (a recorded occurrence or concrete case in normal use; one occurrence keeps an existing limit; a new limit needs evidence it improves average outcomes).
- **Remove any limit that cannot name both; do not tune it.** When the danger is real but no evidence supports a fixed default level, let the launcher pick the bound per job (e.g., `detached_helper.py launch --budget-usd`, `design/specs/2026-11-19-launch-spend-cap/boundary.md`).
- **Keep guards that have danger and evidence, cheaply.** A limit in pipeline machinery with no named danger is a pipeline defect (§The pipeline fixes its own defects): remove it in the same run (or hand off with evidence if outside tools).
- **What this does not lift** (user rulings that change only by the user or by the Conductor with evidence, `delegation_policy.md` §2): mod holds, OWNER bridge hold (20 min), active stops, the hard per-run spend stop (§No launched agent is told its spend; only an unevidenced default level is in scope), account order and leave lines (§Account and capacity budget), machine-safety brakes (clone pool 16 clones and disk floor, §Git), and no live flyer flight test without the user.
- **Measurement:** `python3 src/RimMandrake/Utils/owner_objections.py conversations <start> <end>` counts `arbitrary_limit` objections over any 14-day window (target ≤ 2 blocks).
## Wrap-up is a script, never a request

- Make any wrap-up step that matters a scripted step or a post-run check, never an instruction to the agent (`design/RimMandrake/debug_process.md` "Test disturbances").
## Every mod's test script matures at first touch

- Full text: `src/RimMandrake/rimflow/roles/designer_grounding.md` §The first time an item names a mod.
## A passing bar is an experience, never a tuning number

- **The rule, for every mod:** a passing bar states an experience a player would notice. A passing bar never pins a yield rate, stat value, tuning number changed by renormalization, asset-variant count, or "every field of every row" of a def.
- **Test:** if the bar must be re-passed after renormalizing numbers or adding an art variant, it is not a bar.
- **Enforced in code:** `src/RimMandrake/rimflow/bar_rule.py` (`selftest_bar_rule_tuning_numbers.py`; Designer leaf rule `src/RimMandrake/rimflow/roles/designer_write.md`). Every coverage-judge gap names its `bar_kind`; only `experience` gaps block. Tuning-number, variant-count, declared-field, and late-look gaps on unchanged material are advisory (stored and shown, blocking nothing).
- **What stays:** player-visible comparisons are experiences ("gunfire leaves less mulch than a burn"); a mod's selftest may still check declared numbers as a regression check (not a passing bar); changing an existing numeric north-star bar requires the user or a mindful Conductor act with `lost:` and `undo:` (`delegation_policy.md` §2).
## Aim at a playable version, and build on what already exists

- Work against the version's promise for a playable v1, not against frozen thresholds or endless checklists grinding toward perfection.
- Before building a custom mechanism, look for a vanilla, DLC or proven open-source mechanism to stand on.
- §The judge refuses flaws, not polish is the pipeline's form of the first half of this rule.
## The judge refuses flaws, not polish

- **Rule 1, three reasons to refuse:** (a) a promise is not kept; (b) nobody would notice if a promise were broken (no test, or test cannot fail — judge describes the broken mod that would get through); (c) the test or paperwork is itself wrong. Every refusal quotes the promise it rests on; anything else (polish, tuning, "test more cases") is non-blocking advice.
- **Rule 2, looks of a judge:**
  - For a mod's line items, the judge loop runs until a judge passes, stopping on a circle, the stage's spend line in the control store or a real stop (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`; `design/specs/2026-11-13-maturation-pipeline.md`).
  - Pipeline code and the coverage judge keep one full inspection, then one check of the repairs (checking only whether listed problems were fixed, raising something new only when a repair broke something); then the judge stops.
- **Rule 3, a refusal creates no new requirement:** a refusal binds only "close this hole"; its numbers, day counts, bearings and methods are suggestions unless the user said the number. Never change the mod to hit a test's number (a test seeming to need that goes to the Conductor or user, `delegation_policy.md` §2).
- **Rule 4, only the user's promises must be proven:** a Designer's "must not read as" line that is neither the user's words nor the plain opposite of the promise is a tip for finding broken mods, never a separate requirement to test.
- **Dials:** who confirms a refusal (late findings get a second reader via `bar_rule.py`; one step up: every refusal); look count for pipeline code and coverage judge (configured in control store when tuned; mod line items loop until pass); Designer tips per promise (starts at 1).
- Polish-rated findings block nothing; a carried gap found repaired closes without a `coverage_fixes.json` claim form.
- Calibration status: `infrastructure/state/judge_calibration/` (§A fault of form is repaired where it is found). Spec: `design/specs/2026-11-17-judge-flaws-not-polish/6_proposed_ruling_plain.md`.
## The pipeline proposes a Fable Rescue; it never launches one

- Full text: `src/RimMandrake/rimflow/maturation_rescue.py` §The rule.
## A stuck builder changes the situation: resolve, invent or propose a relaxation

- Full text: `src/RimMandrake/rimflow/roles/builder.md` §When you are stuck.
## Every mod builder builds the offline model from the first build

- Full text: `src/RimMandrake/rimflow/roles/builder.md` §The work, the block "The offline model".
## Broken tests are expected; an inability to measure is reported up, never read as broken work

- Expect broken tests and acceptance tests; suspect the proof, harness, site, sandbox and contract alongside the code, and attribute every failure before rework.
- Report an inability to measure up for repair instead of reading it as a wrong value or broken mod.
- An instrument fault becomes repair work handled by the run that attributed it; the item waits without a strike. A false close is still worse than a wait.
## One Codex door, one sign-in

- All Codex work goes through Dispatch's door (`gpt_door.py ask`, `image`, `agent`; page `~/dev/Dispatch/design/specs/2026-11-23-one-codex-door/boundary.md`).
- One sign-in folder (`~/.codex`) serves all Codex work; the door renews login a day early by one process at a time. Never copy `auth.json` or make a second sign-in folder (copies break logins).
- No API key pays for anything; the door strips key variables from Codex's environment.
- The Windows `codex.exe` route is retired (refused by name and logged as `WINDOWS_RETIRED`).
- Keep the ChatGPT desktop app's `.codex` folder while the app stays installed (deleting it triggers the Windows consent dialog on next start).
## Codex leave line

- Stop sending new Codex jobs at Codex's leave line in the account plan (`./acct plan`; `./acct can-use codex`); the share above it is for the user's own use.
- **On the day of an account's reset, that account drains:** its leave line does not apply so allowance that the reset would erase is used (`numbers.reset_day` in `./acct plan`).
  - Codex drains to 0% on its reset day (Codex does not drive or orchestrate, so an empty Codex stops no run).
  - A Claude account drains to its floor on its reset day, never to 0% (an agent on a Claude account at 0% is stuck).
  - Applies to Codex, system and lukas; Steve's account keeps its own rulings (§Account and capacity budget) until the user says otherwise.
## Codex agents run with full machine access

- Full text: `src/RimMandrake/rimflow/roles/runner_options.md` §Runner selection.
## The test is built with the item; the live tests come last

- The run that builds an item writes the item's offline test and the PASS and FAIL readings of its bar for the live plan's matrix; the dense live plan holds the scenarios (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 3; `design/specs/2026-12-03-live-plan-before-live-card/boundary.md`).
- A live test that could not be run is recorded on the item as UNRUN, with its exact command.

### The build finishes, then the offline tests, then a dense live plan, then the live pass

- A mod version goes through four steps, in this order. A step starts only when the step before it is complete:
  1. **The build.** All the code, defs and settings of the version are built. The Offline build card is complete.
  2. **The offline tests.** All the offline tests of the version run green. The Blind challenge card (the offline
     challenge of the checks) is complete.
  3. **The live plan.** One page for each mod version, `design/concepts/<Mod>/version/live_plan.md`, is landed. It
     holds a matrix of the locked bars against the scenarios, the smallest set of scenarios that decides every locked
     bar, and, for each scenario, the readings that mean PASS and the readings that mean FAIL, written before the run.
  4. **The live pass.** The first pass runs every scenario of the plan once; the Stage 6 exit counts the newest standing verdict of each check, from any visit (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6). A judge beside the game may fix the mod
     inside the pass, in the same game (§A fresh judge beside the live game).
- A scenario is dense. It stages one place where many bars act at the same time, and it decides each of those bars.
  Scenarios may overlap. A scenario whose bars other scenarios all decide is not in the plan, because the plan is the
  smallest set. The Designer and the Stage 3 builder do not write one live scene for each bar.
- During a pass, each non-pass is classed (mod wrong, check wrong, scene wrong) and recorded. A judge beside the game
  may fix the mod in the same game, test first (§A fresh judge beside the live game). The duty to fix in the sitting
  (§Touching code has a cost) stays with the run that finds the fault: the fixes that the pass did not make come after
  the pass, as one batch, in the same run, offline. The next pass runs only the
  scenarios whose inputs the repairs changed (§After a change, only the checks that the change touches run again).
- A program refuses the live card early. `python3 src/RimMandrake/rimflow/report_cards.py live-gate <Mod>` reads
  OPEN only when the Offline build and Blind challenge cards read complete and the live plan is landed and decides
  every locked bar. `maturation.py live-row` refuses a row for the same reasons, and a row whose check is in no
  scenario of the plan. The tick does not move a mod into in-game acceptance until the plan is landed (decision
  `live_plan_owed`). Each refusal names its path to pass. Boundary:
  `design/specs/2026-12-03-live-plan-before-live-card/boundary.md`.
- A fast add keeps its own rules (§A fast add takes one small idea of his to the game). Its live scene joins the
  mod's live plan before its run, and its row does not wait for the cards. A Tweak runs no live test.
- A Test Pilot sitting on a stuck item is a debugging sitting at the game, not a pass. It changes the game through
  the bridge, not the mod.

### When the live pass is due, a free game takes it at once

This applies to the live pass of step 4 above, not to a single change.

- When the live plan is landed and a game is free, the run that holds the version takes the game and runs the pass.
  Read `python3 src/RimMandrake/rimflow/game_lock.py query all` and the SteveDesktop test lane (Steve1, Steve2).
  Deploy the mod list in `design/concepts/<Mod>/version/small_list.json`.
- Record each run with `maturation.py live-row`. Stage 6 counts that run as a row of its next visit. The run
  ends in one of the seven outcomes of §Live tests have three kinds (section 2). The run counts only on the build the user
  walks: its game build and deployed mod hash equal the user's walk's (`build_match.py`). The run counts only while the
  change since its commit touches nothing that the check reads or exercises (`rerun_relation.py`). Stage 6 does not
  run the check again while nothing that the check reads or exercises changes.
- Record UNRUN with its command only when no game could take the pass. Name which run held each game
  (`maturation.py unrun` stamps it).
- The user's OWNER hold and `./pipe off game:<name>` bind. Never put a game in fullscreen or focus. Stage no raid while raid
  tests are paused (`python3 src/RimMandrake/rimflow/raid_pause.py show` reads the pause).
- The Stage 3 exit still accepts UNRUN, so a busy game never blocks a build. The Stage 6 exit still needs each in-game
  check run on a commit that holds its change.
- Row machinery: `design/specs/2026-11-24-live-checks-in-builder-run/boundary.md`.

## Each design answers "offline simulation: yes or no, and why"

The Designer suggests offline simulations, geometry or other modeling that might help debug and understand the mod,
and specs them ahead of time; they need not be built. The cleanse pass carries them
(`src/RimMandrake/rimflow/roles/designer_cleanse.md` §The models). The builder's side is §Every mod builder builds the
offline model from the first build.

- **What it says:**
  - Each design of a new mod answers one question in writing: "offline simulation: yes or no, and why". The Designer
    writes the answer in the concept's `plan.md` under `## offline simulation`.
  - Each scope proposal page of a next version (`design/concepts/<Mod>/version/next_version/scope_proposal_<version>.md`)
    answers the same question for the scope that it proposes.
  - The boundary page of new pipeline machinery that is a state machine answers the same question, in a section
    `## OFFLINE SIMULATION` (§A boundary page before pipeline code). Pipeline machinery is a state machine when it keeps
    a state between calls and moves it on a clock or on events.
  - A yes names what the simulation covers (the states, inputs and range that it varies) and its form: the real code
    against a fake clock, a fake machine or a fake game, or a copy of the logic. A no gives the reason.
  - The answer moves no bar of a current Design Version. A mod in the pipeline answers the question at its next
    version, on its scope proposal page.
- **When a simulation pays:**
  - A simulation pays when the logic is a state machine or physics with many cases, and the live test is slow.
  - A simulation does not pay for art, for a def with no logic, or for a thing that one cheap live look decides.
  - The best form runs the real code against a fake clock, a fake machine or a fake game. A second copy of the logic in
    another language can drift from the real code. Such a copy needs a check against live readings.
- **What it does not change:** the rule builds nothing and opens no ticket. The rule moves no bar, stage or judge.
  `GUIDING_PRINCIPLES.md` is not changed: the rule is about how we build, not about the game.

## Live tests have three kinds

The Principle of Impactful Evidence is at the top of `infrastructure/agents/CHARTER.md`. Minimum
Force (section 7) is also in the live-testing skills: `skills/live-debugging-proof-harness/SKILL.md`,
`skills/rimworld-live-review/SKILL.md` and `~/dev/MandrakeWorkflows/skills/test-pilot-sitting/SKILL.md`.

### 1. Every live scene has a contract
Before its first run, a scene states:
- **the claim**: one sentence about what the mod does (example: "an ordered rescue carries this pawn out of the pit");
- **the entry point**: where the scene steps in, and which decisions of the mod it leaves to the mod;
- **a valid opportunity**: the state that must hold for the run to test the claim;
- **success**: game state that a program reads (who is where, who holds what), never only a message that the mod wrote;
- **forbidden effects**: what must not happen (a pawn lost or doubled, an exception);
- **the end**: when the program stops looking.
A program decides each run from the contract. An agent reads only a run that the program cannot decide.

### 2. A run ends in one of seven outcomes, kept apart
SUCCESS · MOD FAILURE · RANDOM MISS (a valid opportunity, an allowed miss) · ENVIRONMENT FAULT · APPARATUS FAULT
(our script, our tool or our staging spoiled the run) · UNRESOLVED (something went wrong and nobody knows why) · COULD
NOT LOOK (the run gave no reading).
- A run is an ENVIRONMENT FAULT only when the record shows that something outside the tested behaviour spoiled the
  opportunity. If the mod could have spoiled it, the run is UNRESOLVED.
- A forbidden effect is a MOD FAILURE in any run, even a spoiled one.
- Only SUCCESS speaks for the mod. No other outcome needs a later pass to cancel it.

### 3. The kind says how a scene is judged
A scene with no tag is kind A.
- **Kind A, deterministic.** The scene can make a valid opportunity on demand, and the result is not random. One valid
  run decides: PASS or FAIL. A count such as "4 of 5" is never used.
- **Kind B, stochastic.** After a sincere attempt at control, the opportunity is still uncertain, or the result is random
  by design. The scene looks for evidence of success.
  - A kind B scene passes on one SUCCESS, with no MOD FAILURE and no UNRESOLVED run (section 2) on the same claim and build.
  - That pass says "this was seen to work". That pass does not say how often the thing works.
  - How many runs to spend is a budget, written on the scene before the first run. When the budget ends with no
    SUCCESS, the verdict is INCONCLUSIVE, never PASS and never FAIL. (A scene with X of Y that ends short: below.)
  - Where the result is random by design (a yield, a drop chance), the scene passes on X successes in Y valid
    opportunities. X and Y come from the intended yield and from the testing budget, and are written before the first
    run. Check the rate itself offline where that is possible, because offline runs are free.
  - **Short of X of Y.** Before the first run, the scene contract marks X as `needed` or `guard` (`x_of_y_mark`), and a shortfall then decides itself (`needed`: the scene does not pass; `guard`: the shortfall is recorded and the scene's other readings decide). Only an unmarked shortfall escalates to the Conductor (`src/RimMandrake/rimflow/roles/designer_scene_contract.md`; `design/specs/2026-11-23-live-kinds-exit-reader/boundary.md`).
- **Kind C, intermittent hunt.** A temporary hunt for a fault that shows only sometimes. A hunt looks for evidence of failure.
  A hunt is never part of a mod's final acceptance tests. A hunt may use kind A or B scenes to get exposure; their verdicts
  stay their own.

### 4. Tags B and C carry their evidence
- Tag B names the things that spoil the run, what was tried to control each, and why that was not enough.
- Tag C names the symptom, how often it was seen in how many opportunities, and where the trace is.
- The tester gives the tag. The Conductor, the user or a Fable rescue run gives it when the tester does not see the need.
- A tag changes how a scene is judged. A tag never removes a recorded run.

### 5. An UNRESOLVED run, and the hunt
- One UNRESOLVED run is recorded and holds the scene's pass until someone classes it.
- A hunt opens when the fault is serious (one sighting is enough) or is seen again.
- **A hunt never opens silently.** The run that opens it tells the Conductor: what happened, why it matters, the next
  step that would tell two causes apart, and what that step costs. The Conductor may call a Fable rescue, add the hunt to
  a later rescue, or look itself.
- Each hunt step answers a named question. Before each step, state what the answer could change and what the step may
  spend. Count opportunities, not runs.
- A hunt ends as one of four: FIXED AND SHOWN · NOT A FAULT (the apparatus, or disproved) · STOPPED, UNRESOLVED ·
  HANDED ON.
- A trigger found is not a fix. A hunt stopped is not a fix.
- After a fix, the forced scene stays in the live tests only while the fault is likely to return. Otherwise its check
  goes to the offline tests, or is retired.
- A hunt that stops unresolved leaves a record: the symptom, how bad it is for the player, the trace and the save, the
  build and mod list, what was tried, and what would reopen it. A serious unresolved fault also needs a written decision
  at the mod's pass: the Conductor writes it, and the user reads it in the user's digest.

### 6. A spoiled environment is repaired, in proportion
- When a run names a thing that spoiled it, the run tries to remove that thing: hold or place it inside the scene, use
  the calm test environment, use a smaller mod list, use a bridge tool, or build a bridge tool.
- Lean towards building the control. A control is rarely for one scene: it lowers the cost of this scene's later runs
  and of many later scenes. So weigh a control against the testing it makes possible, not against one proof.
- Trace a spoiled run to its source. Be inventive. What still cannot be controlled is the reason for tag B.
- The calm test environment is a named bridge profile: one name for a list of controls that the bridge switches on.
  The profile reports which controls it switched on and which it could not.
  A scene checks that the controls it needs are on. A line in a list is not proof.

### 7. Minimum Force (goes in the live-testing skills)
> **Use the least force that makes a scene affordable and reliable, and that leaves to the mod every decision the scene
> claims to test.** Whatever the force steps past is outside that scene's evidence.

The ladder, from most force to least, for "a raider crosses a covered pit": teleport it onto the cover; give it a path
over the cover; a corridor with no other way and bait beyond; a ring of pits round a base and a natural raid. Say which
step the scene uses and, in one line, why not a lighter one. Trying every lighter step first is not required. (The natural
raid is not to be had while raid tests are paused; §The cheapest test that decides the bar.)

### 8. Verdicts keep, per scene
- A scene's verdict stands until a change touches what the scene reads or exercises. The record names the build that the
  game had loaded, not only the build on disk.
- The first live pass runs every scenario once; the Stage 6 exit counts the newest standing verdict of each check, from any visit (`design/specs/2026-11-13-maturation-pipeline.md` §4 Stage 6).
- **The testing horizon.** State which claims are left to the user's walk and to real play. Those gaps are accepted.

## The cheapest test that decides the bar

This ruling extends the Principle of Impactful Evidence (top of `infrastructure/agents/CHARTER.md`).

1. **The cheapest test that decides the bar is the test.**
   - The designer of a test shows why a cheaper, faster, simpler test cannot decide the same bar. The evidence stands on the
     scene or the check (`cheaper_why` in the test table). Without that evidence, the cheaper test is the test.
   - From cheap to dear: an offline test; a state read; one spawned or held pawn and one order; a staged event; a scene with
     many pawns; a raid. A smaller mod list is cheaper than the full list.
2. **A test that we cannot afford is replaced.** When a test costs more time and tokens than its evidence is worth, replace
   it by a less expensive test of the same bar, or of the part of the bar that matters. Do not keep running it.
3. **No raid in a test unless the mod's own function is about raiders.** A raid is hostile pawns that attack by their own
   will: a raid incident, a mech cluster, or pawns under an assault or siege lord. A raid is the most complex stage that a
   scene can use. A hostile pawn that a scene spawns, holds or orders is not a raid.
   - **Raid tests are paused.** Until the test tools can hold a raid still (the Bridge 2 scene library,
     `design/specs/2026-11-23-bridge-v2/`), no pipeline run stages a raid. The switch is
     `src/RimMandrake/rimflow/raid_pause.json`.
   - `raid_pause.py lift --why "..."` lifts the pause. The lift is the Conductor's act or the user's. Boundary:
     `design/specs/2026-11-23-raid-tests-paused/boundary.md`.
   - A test that stages a raid carries `stages_raid` (what it stages) and `cheaper_why` in its test table. While the pause is
     on, nothing starts that test.
   - The paused test reads `PAUSED: raid tests wait for the tools`. That reading is not PASS, not FAIL and not UNMEASURED. The
     paused test spends none of its mod's trials, turns, looks or cycles (§Stops that the work did not cause). The paused
     test does not pause its mod.
   - The bar of a paused scene stays open on the mod's record. The mod may go on to its walk brief, which names the open bar.
     The version does not pass until the bar is decided, or the Conductor decides by name what becomes of the bar.
   - The work that builds the raid tools may stage a raid. The item of that work is in the `allow` list of the switch, and
     its run sets `RM_RAID_FOR` to that item.
4. **No script plays a season, and an oversized scene carries its evidence.**
   - Give each scene one claim (`claims` in the test table). A season of play is play testing
     (§Season-long play is play testing).
   - "The full list might break it" is no scene: it waits for the integration phase (§Mod development runs on small lists).
   - A live scene is oversized when it plays more than one game day or holds several claims. An
     oversized scene carries `cheaper_why`. `src/RimMandrake/rimflow/scene_size.py` finds an oversized scene, and `./publish`
     refuses a new one with no `cheaper_why`. Boundary: `design/specs/2026-11-24-scene-size/boundary.md`.

**What this does not change:** the bars (a bar about raiders is still a bar about raiders), the kinds of live test and the seven outcomes (§Live tests have three kinds, section 2), the user's walk (where the user may play a raid), a live flight test of a flyer, and offline tests of raid code.

## A test is as strict as the harm it guards

- Full text: `infrastructure/agents/CHARTER.md` §A test is as strict as the harm it guards.

## Season-long play is play testing, not acceptance and not his walk

- **The rule.** "A long stretch of ordinary play goes well" is play testing. Such play is no part of passing a Design Version. No
  bar, scene, check or script decides it. The user's walk does not decide it. Do not move it from one of them to another.
- **Why.** A long stretch of play holds too many other forces to decide anything, and it costs more than the evidence is
  worth (§The cheapest test that decides the bar, point 4).
- **The user's walk** is the user's judgement of gameplay, fun, theme and UI (`design/RimMandrake/delegation_policy.md` §2), on prepared
  sittings and a dense, labelled savegame (`design/specs/2026-11-13-maturation-pipeline.md` Stage 8). Where a walk line
  asks for weeks or a season of play, remove that part of the line.
- **Where the claim goes.** Write it on `design/RimMandrake/play_testing_list.md`, or drop it. No ticket.
- **What this does not change:**
  - A bar's sentence. A bar that says only that long play goes well goes to the Conductor, who decides it by name.
  - An offline model that runs a season of a mechanic (growth, fire, weather). Such a model reads a mechanism, not play.
  - A slow thing (a crop, a burn, a regrowth) that one staged scene reads, with its time set ahead where that can be done.
  - The user's walk's other looks: gameplay, fun, theme and UI at the labelled places of the savegame.
- **How it is checked.** Search the repo (records of past runs excepted) for walk lines naming weeks or a season of play.

## Mod development runs on small lists

- **The rule.** Full-list testing is retired until the integration phase. The integration phase starts when the user says so, at about
  version 0.3.0 of every mod. World painting and world testing take place on the full list, later.
- **What runs on the small list.** Mod development, every test, every walk savegame and the user's walks. A joint walk runs on
  the union of the small lists of the walked mods (§One walk may cover several mods). No test, stage exit, deploy or
  savegame step asks for the full list. `./publish` refuses a test table that does (`src/RimMandrake/rimflow/scene_size.py`).
- **Each mod's small list has one place:** `design/concepts/<Mod>/version/small_list.json`. The file names a `modset_builder` tier. The list
  holds every mod that the mod patches or requires, all five expansions, the advanced-zoom mod and Character Editor
  (`void.charactereditor`). A test may run on a smaller tier of its own.
- **Character Editor sits beside the zoom mod:** every walk tier named in a `small_list.json` includes Character Editor (`CHARACTER_EDITOR` in `src/RimMandrake/Utils/modset_builder.py`) so the user can teleport characters and investigate them, and `small_list.py check` fails without it.
- **The check.** A patch that matches nothing logs nothing. So `python3 src/RimMandrake/Utils/small_list.py check` fails when a mod's
  patch targets a mod that is absent from its list. The Stage 6 exit reads that check and the walk savegame's list.
- **The game the user walks on** is the game whose Saves folder holds the walk savegame: ArchBig or ArchSmall. The walk build, its deploy and the user's
  hold are read on that game.
- **A locked bar that names the full list** is not edited; this ruling voids the phrase.
- **What waits for the integration phase:** `design/RimMandrake/integration_phase_list.md`. No ticket for a line of it.
- **What this does not change.** The walk is one of the user's six acts. A list for a sitting keeps the advanced-zoom mod and Character Editor. Every list holds all five expansions.

## One walk may cover several mods

Boundary: `design/specs/2026-11-28-joint-walk/boundary.md`.

- **A joint walk is one sitting.** A joint walk has one game, one savegame and one mod list, and it covers two or more
  mods. A walk of one mod is the same as before.
- **The joint mod list is the union of the small lists of the walked mods.** The joint mod list holds each mod once.
  The joint mod list keeps the rules of one small list: all five expansions, an advanced-zoom mod and Character Editor.
  The joint mod list is not the full mod list. The
  tier is `joint__<tier of mod 1>__<tier of mod 2>...` (`src/RimMandrake/Utils/modset_builder.py`), and
  `small_list.py check-joint <Mod> <Mod>...` checks it against the needs of each walked mod.
- **Each mod keeps its own stations.** The joint savegame holds the walk stations of each mod, and the stations of one
  mod stay together. The grid key is the file `grid_key.md` that `walk_stage.py` writes into its capture folder (the folder that its READY line names): one
  row for each station, with its mod, its number and its cells. No station number of a mod
  changes because another mod joined: the number is the station's place in that mod's own `walk_stage.json`.
- **Each mod keeps its own verdict.** The user's pass or fail is recorded per mod (`maturation.py joint-walk`). A fail of one
  mod does not fail, stop or send back another mod of the same walk.
- **Each mod keeps its own build check.** The walk build match reads each mod by itself: the mod's build in the joint
  savegame must be the build that passed that mod's tests.
- **A joint walk is allowed, never required.** A mod that is ready alone walks alone. No mod waits for another mod so
  that a joint walk can form. The pipeline offers a joint walk only when two or more mods stand at `his_walk` at the
  same time (`walk_stage.py joint-offer`).
- **A fast add rides on the walk of its mod.** A station that a fast add made for a mod is a station of that mod (§A fast add takes one small idea of his to the game).
- **How to build one.** `python3 src/RimMandrake/Utils/walk_stage.py joint <Mod> <Mod>... --game <free game>`. Each
  mod's `walk_stage.json` gives its stations and rebuild steps. The joint rebuild runs the mods' steps in the order
  named. `walk_stage.py` refuses the joint rebuild when two mods' stations overlap on the map, or when a later mod's step
  makes a fresh map, because a fresh map erases the stations of the mods before it.
- **What this does not change.** The walk is one of the user's six acts, per mod. Each mod still reaches `his_walk` through its
  own stages, and its own Stage 6 exit reads its own walk savegame on its own small list.

## A need that crosses two mods: the acting mod owns the contract, the item's mod declares

Two names: the **acting mod** is the mod whose code does the thing (for example, Gimme Some Slack drawing an electric cord), and the **item's mod** is the mod that owns the item the thing is done to (for example, FlowWorks owning a pipe device).

- **The acting mod owns a small contract.** A contract is a declaration that an item can carry, with a default for an
  item that carries none. The contract is in the code of the acting mod.
- **The item's mod declares against the contract in its own def.** The declaration is skipped when the acting mod is
  absent (the load guards: `skills/rimworld-modding/references/project-engine-facts.md`).
- **Neither mod names the items of the other mod.** The acting mod keeps no list of the defNames of another mod. The
  item's mod names only the contract.
- **The acting mod owns a census check.** The census check runs on a mod list that holds both mods. The census check is
  red for an item that the contract covers and that has no declaration, and for a declaration that breaks the contract.
- **A mixed-mod ticket has one home.** The home is the mod whose code changes. The ticket names each other mod that it
  touches.
- **A fix on a passed version is a patch.** The fix is the next patch version of the mod whose code changes.
- **The fault holds a pass only through a bar.** The fault holds the pass of the mod where it was seen only if a bar of
  that mod reads on the fault.
- **The user sees the fix at a station of the acting mod.** The station is on a joint walk (§One walk may cover several mods),
  because the fix shows only with both mods loaded.

## What Python cannot reach goes into the bridge's C#; tests stay in Python

This ruling has two halves, read together:

- **Half one: authorized without asking.** Python drives the game through the bridge. When a control or measurement is out
  of Python's reach through the bridge today (for example, a capture or an act on each tick, a hidden or private value, a
  live write of a value, or an event between two ticks), that wall authorizes adding generic C# to the bridge.
  - No agent asks the user or the Conductor first.
  - The agent that hits the wall builds the new bridge function, test first. The agent files a ticket for the
    function only with the test-2 evidence (§Touching code has a cost).
  - Do not poll from Python around the wall. A poll can miss an event that lasts one tick.
  - First check that no bridge tool reaches the thing already (`skills/rimbridge-companion/SKILL.md` §0).
- **Half two: tests stay in Python.** Tests, scene steps and verdicts stay in Python, where they change in progress with no DLL compile. The C# that an agent adds is a generic
  instrument that any test can call, never a test, a scene or a check of one mod. A C#-coded test that Python could keep as cheaply is an error.
- **The question that tells an instrument from a test:** could a scene of another mod call the C# function unchanged?
  Yes: the function is an instrument, so add it to the bridge. No: it is a test, so keep it in Python.
- **Not changed:** the driver lock, the gates of `build.py`, the live flight test of a flyer (one of the user's six acts), and
  the ordinary work on tools that Python can reach already.

## A cleansed design passes all three checks

Full text: `src/RimMandrake/rimflow/roles/designer.md` §What gates a cleansed design: all three checks.

## Mod Design Versions use Semantic Versioning

Every mod's Design Version is the version of the mod's design being built towards (neither the game version nor the git snapshot), numbered `MAJOR.MINOR.PATCH` (semver.org):
- **MAJOR**: the mod's vision changed (a redesign).
- **MINOR**: Divergent additions that extend or shift the vision; filed for the next version. The user's fast add (`design/specs/2026-11-28-fast-add-lane/boundary.md`) is the one exception by which a bar joins a locked current version.
- **PATCH**: Convergent polish and corrections after a version has passed.
- A version before release is `0.x`. `1.0.0` is the version shipped to players. A judge round before a pass is a release candidate (`-rc.N`), not a PATCH.

The core rule (along with Convergent and Divergent changes) is user-level (`~/dev/Lodestar/claude/rules/design-versions.md`, terms in `~/dev/Lodestar/LEXICON.md`); here the unit is the mod. The **judge layer** belongs to this repo: Problem or Polish and the Polish list, Judge deferral and its grounds, and `-rc.N` review rounds before a pass.

- **Problem or Polish:** a Problem is a defect, or an experience that a player would reject as strange or disappointing.
  - A refinement that fixes a Problem stays in the current version.
  - Polish goes to the mod's Polish list. Polish is not part of passing.
  - The Judge makes the call as best it can; in this repo the Conductor decides each move to a Polish list (below).
  - Outside this repo, a Problem is an experience its user (not a player) would reject, and each move to a Polish list is confirmed with the user.
- **Asked at filing:** the question "current version or next version" is decided when the ticket is filed as active, not when someone picks the ticket up. A ticket once filed as current moves to the next version only by Judge deferral. A judge may defer it only on two grounds: when it cannot be satisfied by its currently written acceptance tests, or when it keeps failing its goal on weak evidence and no other bar depends on it.
- **The Conductor decides both in this repo, and tells the user after.** "Both" is who decides Polish moves and who decides current-or-next version in RimMandrake. No filing waits for the user; each call reaches the user's daily digest with its reason.
  - The Conductor logs each call with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the call and its reason>"`.
  - A helper or a Judge files the change with the class it recommends and its evidence; the Conductor decides.
- **Judge deferral** of a bar is approved by the Conductor. The user sees each one after.
- **The Deep Desert Tribes are their own mod with their own Design Version:**
  - Pyrelands 0.1.0 is the biome alone and passes first.
  - The Tribes mod is `src/RimUtinni/PyrelandsMechanics`, `mandrake.rut.pyrelandsmechanics`, design `design/concepts/PyrelandsMechanics`, with its own Design Version 0.1.0.
  - The Tribes mod sleeps until faction work starts (next bullet) and stays out of test mod lists until then.
- **No faction work starts until the user's word; the Deep Desert Tribes mod sleeps until then.**
  - Starting faction work is one of the user's six acts (`design/RimMandrake/delegation_policy.md` §2). No date lifts this.
  - `PyrelandsMechanics` is held by the user via `mod_owner_hold.py` (§Owner hold); `pipe on PyrelandsMechanics` does not lift the user's hold.
  - Design runs on the Tribes mod wait too: the Designer and DesignerCodex chain never run on a held mod, and a design-only pass (`designer_cleanse.py`) runs on a held mod only where the user's hold record allows `design_allowed` (the hold record of `PyrelandsMechanics` does not allow it).
  - Each open faction-work ticket is parked on the list with `rimflow block <ID> --kind owner`. A block of kind `owner` is never offered to a lane, a Work Bundle or Codex (`list_dispatch.py`, `list_home.py offer`), and `list_dispatch.block_age` never marks a block of kind `owner` stale. The re-read reminder does not start faction work.
  - **Scope of "faction work":** work that builds or changes what a faction is or does (its defs, settlements, raids, trade, goodwill rules, rites, visitors, place in the campaign). Not faction work: deletion of a dead faction def or tombstone, a fix of a failure in a mod that advances today, or a design text. When a ticket cannot be classed, it is not parked; the Conductor classes it.
- **The scope of a mod's next Design Version is reviewed before it opens.**
  - The Designer writes a scope proposal page, `design/concepts/<Mod>/version/next_version/scope_proposal_<version>.md`, which opens nothing and locks nothing. Each block states what the player would see, the size, and a recommendation.
  - The Conductor reads the page and decides on its evidence, then alerts the user.
  - The version opens, and its bars lock, on the Conductor's act or the user's answer. Record it with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, `--owner-said` or `--by-card`. Then write `"scope_answer": "OWNER:<tsn>"` (that event) into the mod's `version/VERSION.json`.
  - `maturation.py next-version` refuses a next version (a MAJOR.MINOR.PATCH above the record's) when `scope_answer` does not name an OWNER event that carries the user's words (`ownerSaid` or `byCard`), or an OWNER event that `conductor_acts.is_conductor_event` accepts (written from the Conductor window, seat BENCH with no `role_unit`, under `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, its why tagged `delegated: conductor act:`). The refusal names the page, the missing answer and who brings it (the Conductor). Checked by `selftest_maturation_record.py` (`t_next_version_waits_for_his_scope_answer`).
  - Two things do not change: the pipeline still locks a new mod at 0.1.0 without asking the user (next bullet), and the Conductor still decides at filing whether a change goes to the current version, the next version or the Polish list (filing a change opens no version).
- **A new mod's first Design Version is 0.1.0, locked by the pipeline without asking the user** (`design/RimMandrake/delegation_policy.md` §1–§2).
  - When the mod's concept tree locks, `maturation_autonomy` writes VERSION.json `locked` 0.1.0, `locked_by: pipeline`, and a delegated record for the user's digest.
  - The pipeline asks the user only when it finds evidence against 0.1.0, quoting that evidence.
- **Each passed version is tagged.**
  - Every version that passes gets the annotated git tag `mod/<Mod>/v<MAJOR.MINOR.PATCH>` (for example, `mod/GimmeSomeSlack/v0.1.0`) on the commit that records the pass, pushed to origin.
  - To return to a version, check out its tag (`git checkout mod/<Mod>/v<version>`, read-only). To work from it, use `git switch -c <branch> mod/<Mod>/v<version>`.
  - `maturation.py advance <Mod> passed` lands the pass files with `./publish`, tags the published commit and pushes the tag.
  - A tag that fails is loud (`PASSED BUT NOT TAGGED`, exit 5). Retry with `python3 src/RimMandrake/rimflow/maturation.py tag-pass <Mod>`. The pass itself stands.
  - A tag name that is already taken refuses the pass before anything is written.
  - A tag push whose commit is already on origin/main passes the ledger hook (`.claude/hooks/block_ledger_lint.py`).
  - Seat and role clones follow tags via `./publish`, `./sync`, and `mirror` (`refs/tags/*`). Pool clones (`scratch_clone.py`) fetch with `--no-tags`, so run `git fetch origin tag mod/<Mod>/v<version>` there first.
  - Boundary: `design/specs/2026-11-20-maturation-pass-tag/boundary.md`. Spec: `design/specs/2026-11-13-mod-design-versions.md`.

## A limit from before the Maturation Pipeline is suspect: act, or ask him first

- A limit, gate or refusal that comes from a decision made before the Maturation Pipeline is suspect. Do not refuse an
  act because of such a limit. Take the action, or ask the user first with the old decision's date and text.
- In any "it cannot be done" claim, tag such a limit "old decision (date)". Challenge the old decision before you
  challenge our own newer rules.
- The rule does not change the user's rulings made for the pipeline or after it (for example: the user's mod holds, no flyer flight test, the machine-safety brakes).
- A limit that the user confirms again becomes a new decision.

## Stops that the work did not cause: system failures, pipeline defects and asks for the owner

This section has three cases: §No trial is spent by a system failure, §The pipeline fixes its own defects and
§Evidence-for-Ask. Each case holds its full rule (or pointer). A refusal at a gate is in §A fault of form is repaired
where it is found.

### No trial is spent by a system failure

Make it easy to tell the system that a run failed for a system cause; never answer that a record is frozen or write-only.

- **No trial, turn, look or cycle is spent** by:
  - a run that died of a system cause: killed, timed out, the CLI exiting with no result of its own, or a launch that
    never started;
  - a run that the user or the Conductor stopped or declares void.
- A mod's real non-pass still counts. "Failed", "void", "zero" and "could not look" stay four answers in every record
  and line.
- **Automatic:** the tick classes such a run `void_system` from its record's own result (`run_void.py`). The tick's
  books for the mod are in its `state.json`. The tick moves the run's entries in those books to the mod's `voided`
  list.
  - The faults of a run that died go on the mod's own count. A launch that never started is a
    fault of form and adds no fault (§A fault of form is repaired where it is found). One exception: its repair run
    ended, and the same refusal came back. That counts once.
  - At 3 faults since the last `clear`, the mod reads `system_fault` (alarm `OPS_MATURATION_SYSTEM_FAULT_LOOP`). Then
    none of the mod's own work launches, and no trial is spent. The tick starts one repair run. When that run ends, the
    tick resets the count, as a `clear` does. A killed repair run resets nothing.
  - After two repair runs since the last hand `clear`, the tick starts no more. Then the mod's row names the Conductor.
- **By hand, one verb:** `python3 src/RimMandrake/rimflow/maturation_dispatch.py void <unit>... | --item <ID> | --mod
  <Mod> --since <time> --why "..." [--owner-said "..."]`.
  - `unvoid <unit> --why "..."` reverses the void. `voids` lists every line.
  - A void takes with it the Designer runs and the judges that the run started. A void also gives back a coverage look
    that the run applied (one look of the Designer's coverage judge that `coverage_judge.py release` granted), restoring the earlier verdict file while keeping the void verdict as evidence. The verb lands the files.
  - The verb refuses an unknown run and a run that is already void.
  - An append-only file is no excuse. Every reader honours the sum of the void and unvoid lines, read in order.
- **Void spend is off the ceiling:**
  - The stage ceiling counts what the mod cost on its merits. A void run's spend stays measured and is shown apart as void
    spend (`void_tokens`). The system-fault alarm catches a fault loop.
  - A system kill credits only the tokens of the act in flight; earlier recorded work stays counted (§A stage is a report card). Other voids credit the run's spend.
  - A ceiling release that a **void_system** run spent is given back (delegated by evidence-for-ask, in the user's digest). A hand void leaves the release spent.

### The pipeline fixes its own defects

For the Conductor, a known defect in the pipeline's own code goes on the direct line (`infrastructure/agents/CHARTER.md`
§Known work is done directly): fix it in the sitting with no ticket and report in one line in words.

For every pipeline agent and program — the tick `maturation_dispatch`, `maturation_autonomy`, the steward (the run that
`maturation_autonomy` starts to do the Conductor's old hand step on a mod), a judge, a fixer, a builder, the Designer's
runs, and a Conductor helper — the pipeline fixes its own defects once detected:
- The rule covers a defect found in the **pipeline itself**: its code, tools, records, tests, status page. The defect has
  a clear cause and a known fix.
  - File the ticket with its acceptance test. Then do the fix in the same run, tests first.
  - Publish, and in the pipeline report name the ticket id and sha (the Conductor's direct-line fixes follow `CHARTER.md` §Posture instead).
  - When the fix is deterministic, a program does the fix itself and logs it. When the fix needs a model, the program
    itself files the ticket and launches a fixer on the ticket, inside its own caps.
- Hand off only with the evidence that §Touching code has a cost; if you see it, do it lists under its test 2:
  - the fix is not known after a real attempt: name what you tried;
  - the fix is outside the agent's tools (it needs the game and the agent holds no bridge, or it needs the user under
    `delegation_policy.md` §2);
  - the fix would change a north-star bar;
  - the fix touches files that another live run holds.
- Then the ticket carries the evidence and what was tried.
- A defect must pass test 1 of that section (worth the touch) before anyone fixes or files it.
- A workaround by hand without the permanent fix is not allowed.
- A mod's unbuilt bars still go through the stages. A mod fault that your run can fix, you fix in your run (§Touching
  code has a cost, a fault is fixed in the sitting). The rule is about the pipeline's own machinery.
- Ledger calls made under the rule: `--per-ruling
  RIMMANDRAKE_HARDEN_PIPELINE_WHERE_HANDS_CLEANED_UP --why "delegated: self-fix: <what and why>"`.
- Spec: `design/specs/2026-11-13-maturation-pipeline.md` §5 "The pipeline fixes its own defects".

### Evidence-for-Ask

- Full text: `design/RimMandrake/delegation_policy.md` §1 and §2.

## A fault of form is repaired where it is found; it never stops the work

Any agent that makes a fault of form gets the chance to fix it and redo it at once, with no delay and no large consequence for a triviality.

Definitions:
- **A fault of form** is a fault in how work is presented: a name, a flag, a missing paste, a missing section, a
  stale stamp, a file that a tool can make, a format, a count of the wrong slots.
- **A fault of substance** is a fault in the work: the mod is wrong, the test is wrong, the run died, or a
  machine or account failed without a plan.
- **A wait** ends by itself (a planned account drain, a held bridge, the user's hold on a game). A wait is neither kind of fault; the work waits, and the wait counts nothing.

The two repair routes, in this order:
1. **Repair and continue.** The tool repairs the input itself, prints one `NOTE (form, repaired): <what> -> <how>`
   line and records the note on its event. The act goes on (exit 0).
2. **Return to the agent.** For a fault that only the agent can repair, the refusal reads
   `REFUSED (form): <what>` with a `REPAIR: <the command, or the text to add>` line. The agent's run does the repair and
   repeats the act at once, with its context. Every launched brief carries the line: "A refusal that names its repair is
   an instruction: do the repair and repeat the act; never stop or hand off for it."

For a program caller (the tick):
- The tick never sends a refused input again unchanged. The tick applies the named repair itself, or launches one small
  repair run with the refusal as its brief. Meanwhile the mod's line reads `repairing: <what>`.
- A refusal of form never counts as a system fault, pauses a mod, voids a run, spends a trial or waits for a hand.

The fault loop is the count of system faults that stops a mod's launches (§No trial is spent by a system failure). The
fault loop counts substance only: a run that started and died, and a repair that did not hold. A launch refusal is
either a wait or a fault of form. There is no table of refusal
kinds, so a new gate cannot bring the old behaviour back unseen. When the loop trips on substance, the tick starts the
repair itself.

These still refuse, because each is substance by standing rulings:
- the user's six acts;
- the user's holds;
- the user's OWNER bridge hold;
- a `./pipe` stop;
- the per-run spend stop (§No launched agent is told its spend);
- the account order and leave lines;
- the machine-safety brakes (§No limit without the danger it guards lists them).

Mechanism: `src/RimMandrake/rimflow/form_fault.py`. Boundary:
`design/specs/2026-11-21-repair-at-the-refusal/boundary.md`.

### His word and the Conductor's act are not refused

Boundary: `design/specs/2026-11-20-owner-words-not-refused/boundary.md` (checked by `selftest_owner_words_not_refused.py`).

- When the user states something in the Conductor window, or when the Conductor acts for the user, no gate,
  hook or tool refuses the act for a missing quote, card text, card answer, or provenance flag of a particular kind.
  The act goes through and is recorded; a missing piece of provenance becomes a recorded note or a self-repair.
- `--owner-said` records the user's words; you may fix typos and join the user's own sentences. A quote that ends in "?" is recorded; a bare "yes" is recorded (add `--why` to name what the user agreed to).
- **What stays:** the user's six acts (`design/RimMandrake/delegation_policy.md` §2), the user's OWNER bridge hold and its 20 minutes after the user's last deliberate interaction, the user's mod holds for helpers, and `./pipe` stops.
- No helper, tick or other seat gains the user's authority or the Conductor's. Nobody writes words the user did not say into `--owner-said`. An act without the user's quote is recorded with `--per-ruling` or `--why`.

### A refusal carries its path to pass; a criterion nothing could pass is an alarm

A refusal is as detailed as the evidence it rejects. Evidence that nothing could ever pass is grounds for immediate,
swift action: repair the criterion, then rejudge the item at once.

- **Every refusal is a record** (`refusal_contract.py check`). The record holds its evidence and what the evidence
  shows, plus `would_pass`, `smallest_fix` (attainable, cost) and a `criterion_verdict` on the clause itself.
  - A refusal without them is refused itself. The judge is asked again once. Such a refusal never counts against the item
    and never goes back to the builder.
  - Two malformed answers mark the brief FAILED.
- **The judge repairs a wrong check or scene it finds.** It makes a fair test, ignores the outcome on the
  evidence in hand, and shows that it can pass and fail at relevant thresholds (§A stage is a report card).
  The neutral route (`roles/criteria_fixer.md`, `refusal_contract.py repair`) is available for repairs that
  must be handed off under the existing rules.
  - `diffguard` refuses any undeclared loosen.
  - The neutral fixer never repairs an owner bar (a `## north star` line, or anything tagged L4, the level of the
    user's own review). A change to an owner bar is a card for the user, or the Conductor's recorded act (`design/RimMandrake/delegation_policy.md` §2). The Conductor's act for a looser bar names `lost:` and `undo:`.
- **Only a CALIBRATED brief's refusal has a consequence** (`infrastructure/state/judge_calibration/`, one file per
  family). A brief keeps the status that its last calibration earned. An edit of a file near the brief (code, a
  harness, a schedule file) removes nothing. Each row's `brief` names only the text that the judge reads (a prompt
  file, or the prompt constants of a code file by `path.py::ROOT,ROOT`). After an edit of that text, the row reads
  `stale`, and `judge_calibration_watch.py` (called by the tick) starts one calibration unit for that
  family, with no hand; the earlier status stands until that run ends. Only a run that ends FAILED removes the status.
  A run that ends with no verdict (a refused call, a kill) removes nothing. A family that reads FAILED, UNTESTED for
  more than a day, or stale with no finished run for more than a day rings the one alarm
  `REFUSAL_NOTHING_COULD_EVER_PASS` (subject `calibration:<family>`). An UNTESTED brief's refusal is stored and shown only.
  Boundary: `design/specs/2026-12-07-keep-judge-authority/boundary.md`.
- **Loops stop.** A family is one judge brief or one gate's set of clauses.
  - The third refusal of one clause triggers repair and raises the alarm `REFUSAL_NOTHING_COULD_EVER_PASS` to the Conductor.
  - The fourth refused verdict on one item raises the same alarm. So does a family that refuses most of what it sees.
  - The Designer's coverage judge stops at its second not_covered. On a second refusal while the user is away, the judge parks a
    concept that needs the user's answer. The judge also parks a concept when the judge-and-rework loop
    has spent twice the item's cap. That park does not depend on whether the user is away.
- **A judge does not grade its own criterion.**
  - The coverage judge's `criterion_verdict` is kept as its opinion (`judge_criterion_verdict`).
  - The binding one comes from a second reader that did not judge (`coverage_judge.second_read`, one fresh Opus call).
    With no second read, the refusal is stored and shown only.
  - A judge that finds its check flawed repairs the check under the rule above. The coverage judge's binding
    second read still applies.

Spec: `design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md`.

## After a change, only the checks that the change touches run again

Piecemeal revalidation of touched items applies everywhere: live runs, offline certificates, blind rounds, walk build match, the nightly and `./publish`. Running every check on every change is prohibited unless the change touched the whole mod.

- **Targeted live runs:** a live run after a change runs only the chains and rows that the change touches (`modcheck run <Mod> --item <ID>`, `--chains`, or `--rows`; the whole suite needs `--full`). Never re-run a row only because it shares a chain with, or runs before, the row you need. A brief that asks a live helper for the whole suite to prove one fix is the defect.
- **Build match:** a game build that differs re-runs the row (the game itself changed); a mod hash that differs re-runs the row only when the change touches its check.
- **The rule applies at every stage:** the offline certificate, a blind cycle, an in-game visit, the walk build match, the nightly and `./publish`.
- **One relation program:** a check relates to a change when the change touches something that the check reads or exercises. One program answers that for every stage: `src/RimMandrake/rimflow/rerun_relation.py` (`design/specs/2026-11-21-rerun-only-related/boundary.md`).
- **Declarations:** a check declares its `exercises`, `reads` and `file`. When the mod's test table is locked, write the declaration in `version/exercises.json` beside the table. A path there may name parts of a C# file (`F.cs::Type,member`, `F.cs::~`) or say `none`.
  - After you write or edit an entry, run `python3 src/RimMandrake/rimflow/declaration_check.py --mod <Mod>`. Declare any listed C#, or write under `left_out` why the entry leaves it out; until then, a change to that C# makes the listed check run again.
- **How a changed file relates:**
  - a Python file by top-level name;
  - a JSON file by the check's own entry;
  - a C# file by member and by switch section (the DLL relates through the C# files whose `.srchash` hash moved);
  - C# that ships, to a check that runs in the game and declares no C# file: no readable relation, so that check runs again;
  - every other file by file;
  - a Python or C# file as a whole, when the program cannot relate its parts.
- **No wildcard reads:** a test declares the files or parts that it reads, never a whole folder, tree, suite or `"*"`. A check that truly reads a whole unit (such as a log budget or a load-without-errors check) states why in `whole_why` (`design/specs/2026-12-04-tests-name-their-part/boundary.md`), and a full-list or `whole_why` check relates to the whole mod (so any change in the mod runs it again).
- **Standing rows:** a row made on an earlier build still counts when nothing that its check reads or exercises changed. A whole table is never sent back because the build hash moved. When the relation cannot be read for a check, that check runs again and the program lists it for declaration; the others still count.
- **Full pass is explicit:** a full pass is a named act with its reason, never a default: `maturation.py certificate <Mod> --run --all "<why>"`. `--run` alone runs only the stale, red or unstamped deciders (tests that decide a bar).
- **Blind reproduction:** the blind judge's reproduction of recorded offline runs is the blind stage's own independent check, not a rerun after a change. After a fix that the blind judge itself makes, it reruns only the deciders that the fix touches.
- **Reporting:** never tell the user that all checks must run again after a small change. Name the checks that the change touches (`maturation.py next <Mod>`, `build_match.py check --mod <Mod>`).

**Where it is in force:**
- the in-game build match and Stage 6 exit (`build_match.py`, `maturation.py`);
- the visit brief and `next` (they name only the checks to run);
- Stages 7 and 8 (`walk_owed` in `maturation.py`): an in-game check that a landed change touches, or that is still recorded UNRUN, sends the mod back to Stage 6 for only those checks before the user walks;
- the walk identity (the build that the user walked: mod hash, game build and mod list; `walk_identity` in `maturation.py`);
- the offline certificate (`ran_on_this_build` hashes each test's own reads; `--run` keeps green-on-this-build tests);
- `./publish` selects whole-tree checks and pipeline tests from the inputs the change touches. An unknown read keeps its check in scope. A publish with zero pipeline tests uses a tree lane apart from the wide slots. A new wrong result refuses. A comparable behaviour failure already on origin rings the publish incident and permits an unrelated landing. A fault of form repairs or prints in the same landing. See `design/specs/2026-12-01-publish-door-delta/` and `design/specs/2026-12-01-door-form/`.
- the nightly runs the full publish door set on main. The separate mod sweep tests finished versions.

**Risk, stated once.** A change can break a check that no declaration connects to it. The guards are the whole-mod checks, the next visit of the related checks, and the user's walk. No full rerun is added to cover it.

## No mod runs forward on a broken pipeline

For every agent and program that can move a mod:

- **The rule:** while any open Maturation Pipeline ticket classed BLOCKS lies on a mod's path, no agent switches a stage of that mod on, releases a ceiling for it, or launches a pipeline build, fix or in-game visit of it. Direct-line work by the user or Conductor is bound by the six acts, holds, account lines and machine-safety brakes (§Known work is done directly), and does not switch a blocked mod's pipeline stage on or release its ceiling.
- **The check is a readiness list for that mod:**
  - The list names every component the mod will touch, in path order, judges included, plus the road back (taking a failed line back to a stage; §Touching code has a cost; if you see it, do it).
  - The list classes each open pipeline ticket as BLOCKS, RARE or NOT ON PATH:
    - **BLOCKS**: on this run, the ticket can give a wrong verdict, a lost trial, a ghost run (a run records show as started that systemd does not have) or a stuck stage.
    - **RARE**: a rare failure that is listed, not fixed (§A boundary page before pipeline code, Decision 4).
    - **NOT ON PATH**: this run does not reach the ticket's fault.
  - The list says for each component whether someone looked at it. "Could not look" is never counted as clean: an unlooked component keeps the list from reading READY.
- **"Fixed" is measured by that list reading READY for that mod** (no BLOCKS row open, no component unlooked). Then the mod runs under the usual rules: the user's holds, which mods advance (`./pipe settings`), and the stage ceiling.
- No agent asks the user whether to run a mod before its list reads READY; the answer is no.
- **What continues:** pipeline repair (BLOCKS tickets first, each under §The pipeline fixes its own defects), design text, investigations, read-only checks and readiness lists. The tick keeps running.
- The rule does not change the user's holds and other rulings. A ceiling above the stage's still needs the user's word or the Conductor's act (`design/RimMandrake/delegation_policy.md` §2).
- **The switch is one per mod:** `./pipe off <Mod> --why "no mod runs on a broken pipeline: readiness <path> NOT READY"`. Lift it by `./pipe on <Mod>` only with a READY list's path in its `--why`.
  - The switch refuses every launch that the tick makes for that mod (those launches carry `RM_CONTROL_MOD`).
  - A helper that the Conductor launches by hand carries no mod, so for that launch the rule binds by itself.
  - `./pipe off all` is the wrong switch: every run is in scope `all` (`control.run_scopes`), so it would also stop the repair helpers this rule wants.
- Ledger calls made under the rule: `--per-ruling RIMMANDRAKE_ENACT_NO_MOD_RUNS_ON_BROKEN_PIPELINE_RULING`.

## Known work is done directly; the pipeline is for what must be found out

- The user decides what is right for the game. The Conductor decides for the user when the user is away. The pipeline is
  automation: it decides nothing about what is right.
- Work has two lines. On the direct line, the user and the Conductor see, decide, build and fix. The pipeline finds
  out what nobody knows yet, and does that work by itself.
- One test picks the line: is the right act already known? Known work goes on the direct line, at once. A ticket is
  for work that must still be found out. Do not file known work for the pipeline.
- Normal operations (a standard pipeline event, a standard process, a frequent occurrence) never need the user or the Conductor to step in; the user and the Conductor are for extraordinary things. When one of them is there, that one's act
  counts, and it replaces the ceremony that the pipeline needs when nobody is there.
- The contract of the direct line: its work reaches the record in the same sitting. The records are the single sources
  of truth: the mod's own state (version, bars, test rows, description), the tickets, and the pages of the pipeline
  components. A ticket that the direct work finished is closed; a ticket that it changed is corrected. Neither line
  does work again because the other line did not tell it.
- When direct work and a pipeline record disagree, the record is wrong: correct it. The pipeline reads the mod as it
  now is. No pipeline gate refuses, delays, repeats or judges again what the direct line did.
- Direct work that is not finished in the sitting is one line in the one list, marked as the direct line's. The
  pipeline starts nothing on it.
- A step that needs a hand while we learn is allowed. The moment we know how the pipeline can do the step, we build
  that. Until then the content moves on both lines at the same time.
- A rule, guard or process is added or changed only on evidence that the change makes things better on average. One
  mistake is not that evidence, on either line. Do not add a guard because of one mistake. Keeping an existing guard
  needs only one occurrence of its danger, or a concrete case in normal use (§No limit without the danger it guards).
- Each direct fix says in its commit what the pipeline did not find. A program counts them for each mod.
- The user's six acts, the user's holds and the account lines bind the direct line as before. So do the machine-safety brakes:
  the load line of a machine, the disk floor and the spend stop of a run. A helper works only the direct line it was
  launched on; it never takes or opens another line (`design/specs/2026-12-05-direct-launch/boundary.md`). A helper fixes
  what it sees in its own run.
- **How this stands with §Mods keep their own state:** the pipeline takes over more and needs the user less, and nothing owed lives in a window's memory; work whose right act is already known goes on the direct line and writes its work to the record.
- **The Workshop list is the record of what is owed outside a mod.** A known job is opened in one line and closed in one line, with no constant ticket updating and no killing an agent to start a new one. One worker holds a job from start to end. Tools: `rimflow direct open|mark|close` (`src/RimMandrake/rimflow/cli.py`), `detached_helper.py launch --direct`, `direct_record.py check|count`.
- **Fresh read on known jobs:** a known job that changes code gets one fresh read (a run that did not make the change reads it once) before its line closes; text, data, art or records close with no read. A file that this reader flags and nobody reads again is fine. The reader never refuses a direct job for form.
- **Scope of the short path:** known jobs get the short path now; find-out work keeps today's process until the 14-day table (`direct_record.py count`) is before the Conductor and the user.
- **Marking direct lines:** each direct line carries `mine` or `open` (`mine` is the default when a `--direct` launch makes the line; `rimflow direct mark` changes the mark). A `mine` line is never offered or launched; an `open` line is launched once, by one worker.

## Mods keep their own state; all other work goes in the one list; the pipeline works the list

- **Two kinds of state.** A mod's open work (version, bars, gaps, polish, next version) lives in the mod's own folder.
  The Maturation Pipeline works it. All other work lives in one list, the rimflow ledger. Write such work there and close
  it there.
- **Nothing else holds open work.** A handoff, a log, a status page, a memory file, a run's result file and a reply to
  the user may describe work. None of them is where the work is owed. A debt that is only in one of those is not recorded.
- **The pipeline works the list.** The motive of every change to the pipeline is that the pipeline takes over more and
  needs the user less. A seat or role working the list by hand with the user or Conductor window as its memory is a reversion; the list's worker is the pipeline's own clock.
- **The pipeline knows when it needs a human and when it does not.** Each kind of list work states the evidence that
  sends it to the user. Everything else proceeds and reaches the user's daily digest. The user's six acts stay the user's. A trouble report
  names the outcome at risk, why the pipeline's own recovery was not enough, and the smallest act
  that clears the trouble.
- **A view is not a store.** A page for the user is built from the list by one rule. Beside it stands a count of needs that
  started somewhere and have no home in the list.
- **No gate for it.** No hard stop makes an agent reconcile a record before it ends (§A fault of form is repaired
  where it is found). Where a program can check an outcome, the check decides that the work is done, and a note does
  not. Not every remark is work (§Touching code has a cost).

### The list's worker is a pipeline in its own right, and it must not need the Conductor to run

- **Two pipelines.** The Maturation Pipeline works mods. A second pipeline works the list (the List Pipeline). A request to repair the pipeline is work for the second pipeline.
- **The second pipeline has stages, and it is shown on the Maturation Pipeline page** beside the mod pipeline. The
  second pipeline, not a seat, answers six questions: what it is doing now; what is next; what closed; what remains open and why; what is escalated for help; what is ready for human review.
- **It is as formal as its work needs, not as heavy as the mod pipeline.** A small fix with its test passes in seconds through the stages that are programs.
- **The Conductor's place:** the Conductor monitors, works with the user, and rescues and repairs what must be done. A stage
  that needs the Conductor window to keep it running is a defect of the pipeline. The page shows which stages are still
  worked by hand.
- Plan: `design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`.

### Ideas that nobody has designed are Pre-Design Concepts, kept in their own store

- **The store is `design/pre_design_concepts/`, one file per concept.** Its rules are in its `README.md`. A concept is
  not owed work, so it is not a ticket on the rimflow ledger.
- **A concept can be of any kind:** a new mod, a capability for a mod that does not exist yet, a new agent, a new
  pipeline, a tool, or another kind.
- **Any seat may add a concept**, with no ticket and no ask. The head of the file holds: a plain name; the kind; one
  sentence on what the player or the user would get; the date added; the source ticket; whether code exists
  (measured); the date of the last offer to the user, and the user's answer. The body holds everything known: the user's words with their
  dates (quoted from the ledger, never rewritten), the source ticket's full prose and notes, the card texts, and the
  paths of design files. More detail is better; never shorten a concept to save space.
- **Nothing in the store is scheduled.** No run starts from the store.
- **No sweep, filter or judge ages, shortens or drops a concept.** Only the user drops a concept. §Old work is filtered before
  any process takes it does not apply to the store, because no process takes a concept.
- **A capability for a mod that exists does not go in the store.** Such a capability goes on the mod's next-version list
  (`design/concepts/<Mod>/version/next_version/README.md`).
- **A concept leaves the store when the user picks it.** The concept then becomes a mod at the intake of the Maturation Pipeline, an
  entry of a next-version list, or a ticket. Its file gets a `Went to` line that says where, and stays as the record.
- **The page shows it.** MATURATION_NOW shows, at its intake, the count of concepts that wait and each plain name. A
  store that the page cannot read shows `UNMEASURED` with its cause, never 0.
- **The weekly card.** The daily tick of `rm-crystallize.timer` writes `PRE-DESIGN CONCEPTS: card due` and the due
  concepts to the Conductor log once per ISO week. The Conductor reads each due concept and, only while the user is present,
  offers the user one question card: one option per concept to flesh out with the Conductor, and one option that lets them
  all sleep. The card never waits; with no answer, the concepts sleep. After the user's answer, the
  Conductor runs `pre_design_concepts.py offered` for each concept on the card (`src/RimMandrake/rimflow/roles/conductor_cards/design_talk.md`).
- **A ticket that only holds such an idea ends** when the store takes it (`rimflow close <ID> --no-code`, naming the
  concept's file).
- Program: `src/RimMandrake/Utils/pre_design_concepts.py` (`list`, `check`, `due`, `offered`, `sweep`). Boundary:
  `design/specs/2026-11-26-pre-design-concepts/boundary.md`.
## The nightly checks finished mods only

Full text: `src/RimMandrake/rimflow/roles/operations.md` §The nightly checks finished mods only.

## Spend in weighted tokens; the live game is never held for his look while he is away

- **Weighted tokens, never money.** Every line that a person reads states spend in weighted tokens, including:
  - the `DETACHED RUN ENDED` lines and notes;
  - the status, pause, release and `releases` lines of `maturation_dispatch.py`;
  - the maturation status page and `maturation_hands.py list`;
  - the Conductor's own words to the user.
- **List dollars stay only inside, where a tool needs them:** `spend_watchdog.py --cap-usd` (fed by `role_launch.weighted_to_list_usd`) and the run record's `cost_usd`.
  - The stage ceiling (spend limit of one stage) and the caps are weighted tokens: a run counts its `weighted_v2` `tokens`, never the CLI's `cost_usd`. A legacy figure kept in dollars converts once at `role_launch.WT_PER_LIST_USD` (`1e6 / reference_input_price`, 250,000).
- **Weighted by model too (`weighted_v2`).**
  - The usage fields are input, 5-minute and 1-hour cache writes, cache reads, and output, each weighed at that model's own list price and divided by the list price of one uncached Opus 5.5 input token (= 1).
  - The one table is Lodestar's `sync/models.json` (Anthropic's published list prices), read as `role_launch.MODEL_PRICES`. A model not in the table fails by name with no fallback weight.
  - A run is weighed from its result's `modelUsage` (whole process, subagents included); without one, from its usage and model.
  - `role_launch.tokens_v2` converts legacy `weighted_v1` figures (which lacked model weight and counted Opus reads at 0.1 instead of 0.05) before comparison with `weighted_v2`.
- **No live hold for the user's look while the user is away.** A staged look for the user is never a reason for the pipeline to hold, park or pause the game.
  - Keep the look as a save; give the game back to the tick (`maturation_dispatch.py`); stage the look again from that save when the user sits down.
  - A stop of a live run to stage a look is a kill; the tick retries a killed run like any kill (`maturation_dispatch.retriable` counts kills, not launch faults).
  - `maturation_dispatch.py clear` lifts the stop that an automatic run left when it ended.
  - The in-game driver's brief keeps every `*OWNER_LOOK*` save.
  - The user's own OWNER bridge hold while walking a look stays the user's (§The bridge is passed through one file).

## No launched agent is told its spend; the hard cap is enforced from outside

- **The agent is blind to its spend.** No launch states its spend, its cap or what remains, in any harness flag, brief, footer, hook, packet, resume prompt, or tool output that the agent reads.
- **`claude --max-budget-usd` is banned in every launcher.** That flag injects a per-turn budget reminder into the agent context.
- **One exception: the save warning and the emergency order** that the switching plan sends to live runs when an account has 1% to 3% left (§Account and capacity budget). Those two orders tell each live run the account's percent left, burn rate and time left to save; no brief, footer or resume prompt carries those numbers.
- **The hard per-run stop stays,** enforced from outside by `src/RimMandrake/rimflow/spend_watchdog.py`.
  - The watchdog wraps the claude argv, pins the session, and reads usage from the transcript (`role_launch.transcript_usage`, `weighted_v2` at each model's list prices).
  - At the cap, the watchdog stops the run and writes the standard cap result (`error_max_budget_usd`, `stopped_by: spend_watchdog`), so the run raises the same alarms and stays resumable.
  - The watchdog's rate is `weighted_v2 x reference_input_price`. A model not in the table stops the run by name.
  - Launchers call `spend_watchdog.wrap(argv, cap_usd)`. Checked by `selftest_spend_blind_agents.py`.
- **Humans still see spend** in weighted tokens (run records, `DETACHED RUN ENDED` lines, status page).
- Operations and Conductor (`token_aware`) runs are told the account reading because that reading is their job, never their own budget or spend.

## The pipeline's pause switch and its "up next" forecast

Full text: `src/RimMandrake/rimflow/pipeline_pause.py` §The rule in full.

## One control store and `pipe`

Design and boundary: `design/specs/2026-11-18-pipeline-control-surface/03-merged.md` and `design/specs/2026-11-18-pipeline-control-surface/boundary.md`.

- **The store** is `~/.local/state/rimmandrake/control/control.db` (SQLite, WAL, ext4, outside every clone), managed by `src/RimMandrake/rimflow/control.py`. `RM_CONTROL_DB` names a store for tests, and a test process never reaches the live store. Control state never needs git, a clone, a publish or a tick; every launch reads the store when it starts.
- **One admission point:** every `systemd-run` that starts pipeline work goes through `control.launch_unit`.
  - `control.launch_unit` admits the launch in one transaction checking scope switches (all, mod, stage, item, family, role, game), accounts, and duplicate unit names, and attaches an end receipt and an `ExecCondition` re-check at start so a launch cancelled after admission exits REFUSED, never "running".
  - `selftest_control` fails on any launch site bypassing it unless `NOT_PIPELINE` or `BOOKKEEPING` names the site.
  - Retired pipeline families remain OFF in the store; any remaining launch site (`item_exam.py`) still goes through `control.launch_unit`.
- **The user's hold** (`mod_owner_hold.json`) lives in the store (with the JSON file as published mirror). `pipe on all` never lifts a mod's hold; `mod_owner_hold.py lift` lifts it in the store and mirror and binds at once.
- **To stop work:** `pipe off` blocks new starts only and names live runs.
  - `pipe stop <scope> --write-now | --at-easy-spot | --kill`: all three block new starts on the scope, void the trials of live runs, and print each unit and mode.
  - The two writing modes reach the running agent through its PostToolUse hook (`control.py hook`, carried in `--settings`). `--write-now` becomes `--kill` at its deadline (5 min by default).
  - `--kill` sends SIGKILL to the whole cgroup and scope, verifies death and prints elapsed milliseconds (reporting any survivor without recording it killed), and handles record and clone return for a killed detached run so relaunch needs no hand step.
  - With no mode, the default is `--at-easy-spot` (printed); agents always name the mode they mean.
- **Void spend:** a void run's spend is shown apart from the stage ceiling; for the system-kill rule see §A stage is a report card.
- **Consumables are reservations, not counters.** A consumable (such as a granted coverage look) is reserved before the run and charged only at a valid verdict. When there is no verdict, or the run raises, or the holder is dead, the store releases it as a system fault (`control:system_faults:<mod>`).
  - `pipe void <run>` returns a run's charges once and updates dispatch books (`run_void.py`). A void never moves a stage; `pipe show` flags a stage advanced on a voided run.
- **Unreadable store:** nothing launches, `pipe show` prints `CONTROL UNREADABLE: <cause>`, and `pipe doctor` names the fix. `pipe stop <unit> --kill` still works by unit name.

## A boundary page before pipeline code

"Pipeline machinery" means a file matched by `pipeline_files` in `src/RimMandrake/Utils/pipeline_tests.d/`.

- **Decision 1, the page comes before the code.**
  - The page is `design/specs/<component>/boundary.md`. It always has `ACCEPTS`, `DOES NOT SURVIVE`, and `PROMISES`; it has `LIFE CYCLES` when stateful, `LIMITS` when enforcing any limit, and `OFFLINE SIMULATION: yes or no, and why` when a new state machine (§Each design answers "offline simulation: yes or no, and why").
  - `LIMITS` lists every enforced cap, pause, timeout, retry bound or text cut beside the danger it guards and evidence that the danger happens; remove any limit that cannot name both rather than tuning it (§No limit without the danger it guards).
  - Name each entry with words; its test carries the promise name. `SURVIVES` entries owe tests the same way (`src/RimMandrake/Utils/boundary_check.py`).
  - Pipeline machinery owes a page when the machinery is new. Pipeline machinery also owes a page when a change adds a state, an input form, a read of the outside world, or a verb that kills, deletes, locks or launches. A one-line fix owes none.
  - An existing component gets its page when it is next extended, never in a sweep.
  - One fresh reader that did not write the page reads it before code is cut to it.
  - A page landed before its code carries a `PLANNED:` line naming its item so `boundary_check.py` passes it until the registered test file exists; promises built by later items carry `(PLANNED: <ITEM>)` until tested.
- **Decision 2, when code is clean:** promises are tested, the reviewer fixes a significant finding, and one blind reread checks the fix (§Code is clean when its promises are tested).
- **Decision 3, scope of claims:**
  - A claim outside the boundary page goes to `polish.md` or `next_version.md` beside the page as one line, with no ticket and no repair.
  - For pipeline machinery with no page yet, a claim is a Problem only if a call site in the repo or a documented command produces the input.
- **Decision 4, a rare failure that breaks a promise:**
  - A complaint is a Problem only when it breaks a promise in ordinary operation. A rare failure is not a Problem: record it under `DOES NOT SURVIVE` as one plain line and narrow the promise until the page is true, building no fix. Where code already survives a rare failure, mark it "handled today, not promised".
  - A failure is **rare** when it requires: something outside the broken promise's subject failing (a failed call, kill or read; a locked, corrupt or lost store; a crash); a second failure while handling the first; two events at the same instant; or an input/code shape no call site produces.
  - **Ordinary** is any input inside `ACCEPTS` at human or timer pace when the world answers, plus the single failure a promise names as its own subject met alone (for example, `probe-never-lies` naming a failed `systemctl` call).
- **To change a page after it has passed** is next-version work; never add a new accepted input, survived failure or promise to the current version's bars. Moving a failure to `DOES NOT SURVIVE` accepts a risk and is the Conductor's logged act for the daily digest.
- **What this does not change:** §The test is built with the item and §The pipeline fixes its own defects stand.
- **Codex and GPT reviews of pipeline machinery** use `src/RimMandrake/rimflow/roles/code_review.md` (or a prompt carrying the same significance rule, the same stop level of one full read plus one fresh read of a fix and never a third, and the same polish route of one line on `polish.md` with no ticket).
  - A finding that is not significant is one line on `polish.md`, never a ticket, done on the next touch to that file.
  - A Codex or GPT reviewer that cannot write the clone returns its Problems; the launching run filters them by the significance rule, fixes each significant Problem test first, writes others to `polish.md`, and runs one fresh reader on the fixed file once.
  - The `code_review` row in `infrastructure/state/judge_calibration/` tracks brief calibration (§A refusal carries its path to pass); an UNTESTED or FAILED row does not stop a review, and its refusal sends no work back by itself.
- **Gemini reads every pipeline file that it has not read.**
  - The Gemini worker on Work Desktop reads each unread pipeline file (matched by `src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/`) at its current bytes, using `src/RimMandrake/rimflow/roles/code_review.md`.
  - Do not re-read a file already read at its current bytes or flagged by a fresh reader (`code_review_status.py flag`; §Code is clean when its promises are tested).
  - Fix orders, build orders, and pipeline tickets come before this blind read.
  - Order within the read: code and units first, then boundary pages, then `.json` and `.jsonl` data last.
  - Check remaining count with `python3 src/RimMandrake/rimflow/gemini_scan_census.py` (`--list` lists unread files, code first; exit 0 means none left).
- **How it is checked:** a new pipeline component has `boundary.md` committed before its first code commit; a review finding on pipeline machinery quotes a page entry or goes to a later list.

## Owner hold

- Which mods are held lives only in the control store (`owner_holds.mods`; `mod_owner_hold.py show` lists them), mirrored in `src/RimMandrake/rimflow/mod_owner_hold.json` (`mod_owner_hold.py`). A hold has these effects:
  - The Dispatch tick (`maturation_dispatch.py`) launches nothing on a held mod: no builder, judge, live driver, fixer, steward (`maturation_autonomy`), or holder, and does not seed a discovered concept of a held mod.
  - Sweeps starting Designer or DesignerCodex runs, harvest chains, and pending run-nows skip a held mod.
  - A held mod is excluded from idle, paused, stalled, and Designer-stall readings and raises no alarm or incident.
  - `maturation_dispatch.py status` and the maturation page print **HELD BY OWNER** with the user's words and date.
  - On a held mod with a live run, the tick writes one stop order (`report_cards.observe`): the run finishes the act in hand, writes state, releases any game, and ends; two more acts after the order cut the run from outside, voiding only the act in flight.
- **The user or the Conductor lifts a hold:**
  - User's lift: `python3 src/RimMandrake/rimflow/mod_owner_hold.py lift <Mod> --said "<his words>"`.
  - Conductor's lift (from seat BENCH, not a launched run): `... lift <Mod> --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "<the Conductor's reason>"`. Records as the Conductor's act (`delegated: scope`) for the daily digest, never as the user's words.
  - A lift with neither is refused. No helper, other seat, Dispatch tick, or `pipe on` lifts a hold.
  - After a lift, publish `mod_owner_hold.json`. A lifted mod still waits while its readiness list is not READY (§No mod runs forward on a broken pipeline).
- **The Deep Desert Tribes mod (`PyrelandsMechanics`) is held** with no design pass allowed: no faction work starts until the user's word (§Mod Design Versions use Semantic Versioning).
- **A new hold** is recorded via `mod_owner_hold.py hold <Mod> --said "<his words>"`, then publish `mod_owner_hold.json` (after any manual edit, run `./pipe init --import`). Art follows §Art runs on its own schedule.
- **Design text on a held mod is allowed; held mods will return.**
  - The hold binds pipeline launches, chains, and alarms; no mod is deprecated.
  - A helper may write design text on a held mod (builds, tests and live runs stay held) when launched with `--env RM_CONTROL_WORK=design`, or `--read-only` for a read-only run. When the hold record allows a design pass (`mod_owner_hold.py allow-design`), the report-card stop leaves that run alone; undeclared runs stop and name the declaration (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`).
  - This lifts no hold; only `mod_owner_hold.py lift` does.

## Resetting a test scene is harness housekeeping, never a mod deliverable

Full text: `src/RimMandrake/rimflow/roles/designer_scene_contract.md` §Each acceptance or interaction scene, the bullet "Reset is housekeeping".

## Todoist is for to-do lists only, never an alert route

- No program, hook, unit or agent posts a Todoist task that is an alarm, alert, page or "ring his phone" message.
- Todoist posts in `ops_core/phone_push.py` (`deadman_check`, `login_watch`, `account_actuator`) and `windows/heartbeat.ps1` stay off by default (`RM_TODOIST_ALARM_POSTS=1` / `-TodoistAlarmPosts` unset).
- The phone alert route is **Pushover**, for CRITICAL needs only, sent only by the Conductor or Operations via `src/RimMandrake/Utils/pager.py`. Each alarm also goes to its own log, alarms file and ledger.
- To-do lists synced into Todoist (Lodestar Burning, Hestia) are unaffected.

## The root CLAUDE.md holds rule lines and pointers only

- Each `CLAUDE.md` entry has three parts: a plain heading; the rule in Simplified Technical English (no sentence over 20 words, active voice, one idea per sentence, the same word for the same thing); and a pointer to the file that holds its full text.
- **No guiding document carries provenance:** no dates, no "by card", no quoted words of the user, no ledger, item or commit ids, no incident stories, no measurements kept for history. This holds for `CLAUDE.md`, this file, and every other guiding document. Git holds provenance in the commit message.
- Write no emphatic riddles and no emoji shouting. A warning keeps its force when it states what the wrong move costs.
- Evidence moves to a home and never vanishes (the Crystallize merge gate, `checkable.py compare`).

## Rule prose can change without stopping a landing

A change to prose in `CLAUDE.md`, in a lesson, or in a `SKILL.md` may land. Drop checks that require wording, headings, sections or a file size. Checks for named harms such as retired commands still print findings in those files. A brief or hook that needs a rule sentence carries its own text. Tests still check the behaviour promised.

## There is no worldgen feature, in any version

- **Out, permanently:** any automated or programmatic worldgen, and worldgen that a player can use. Mark such work dead, never deferred or parked in v2.
- **Players never generate anything.** Players receive a savegame holding the fixed, hand-made, frozen world. Any faction, ideoligion or setting absent when the world freezes is absent forever.
- **Do not build anything that produces alternative planets** (including seed sweeps, variants, or settings that roll a second world).
- Author the one map, judge it by realism first, and improve it by looking at it (`worldview.py`). Target and references: `design/Jawa/worldbuilding/the_one_map.md`.

## The pipelines before the Maturation Pipeline are retired

- Builds run in the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md`). The Conductor launches helpers (`src/RimMandrake/rimflow/detached_helper.py`). Design goes to the Designer (`src/RimMandrake/rimflow/roles/designer.md`). Ops alarms go to Operations.
- `design/RimMandrake/retired_eras_index_2026-11-18.md` lists every retired era, what was removed, and remaining old names.
  - No `relentless*` module is left. No live name, setting key, unit, printed line or page says relentless (`src/RimMandrake/rimflow/selftest_retired_word_gone.py` refuses one at `./publish` and checks in the nightly sweep; allow rows document historical readers). `retired_loops_check.py` refuses retired units, masks or folders on the host.
  - Live paths and names still carrying retired words (FOUNDRY, pulse) are tracked for rename in that index.
- `selftest_retired_era_gone.py` refuses remnants at `./publish` and checks in the nightly sweep.
- `rm-findings-judge.timer` runs the daily findings judgment and the Friday memory sweep.
- FOUNDRY is a retired name, not a seat; `rimflow` (`RETIRED_SEATS` in `cli.py`) and `infrastructure/state/flowworks_lane.json` map it to the Conductor's key.

## Facts you cannot guess — the root CLAUDE.md list, with its rulings

The detail behind each fact is in the file that the fact names.

- **No game reads this repo.** ArchBig reads `C:\Program Files (x86)\Steam\steamapps\common\RimWorld\Mods`. ArchSmall reads its own `Mods` folder (§There are several live games). Writing a file here does not deploy it.
- **A cold load on the full list costs many minutes; a quicktest map is ~90 s.** Never restart the game only to see the result ("restart and see"). Figures live in `design/RimMandrake/CLAUDE.history.md` and the `rimworld-load-round` skill.
- **`ModsConfig.xml` is the live mod list.** ArchBig's is at `C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Config\ModsConfig.xml`.
  - **Parse it** for the active count (`ET.parse(p).find("activeMods")`). Never `grep` it. Never cite a mod count that a doc holds.
  - `ModsConfig.xml` describes the next load, not the game running now.
- **Never restore the user's mod list; only canonical world saves are precious.**
  - Leave `ModsConfig.xml` on whatever tier (minimal, test list, or full list) serves the work; there is no "restore before release" step.
  - Every save except the canonical world saves (`infrastructure/state/CANONICAL_SAVE.md`) is disposable. Saves waiting for the user's review follow §Options he must LOOK at ship as a savegame.
- **Never guess a defName, field, or namespace.** Read it from RimSage (`mcp__rimsage__*`, Windows Desktop only), the def, `About.xml`, or `measure`.
- **A number about a large artifact comes from `measure`, never from a scan** (`block_blind_scan.py` refuses a scan). `0` means measured zero; otherwise the answer is `UNMEASURED`.
- **Instrument traps** measured here live in `infrastructure/state/facts/instrument_traps.md`: the ledger key is `id`, not `item`; `python.exe` writes CRLF; `grep -c` exits 1 on no match; zsh does not split words; `ls|wc` on a missing folder; texture glob `*south*` matches mask files (`X_southm.png`); count creatures by description, not defName; answer "is there a mod for X" by searching both mod roots (the game's `Mods` folder and Steam workshop folder), inactive mods included.
- **`Plant` ticks only `TickLong()`.** A comp on a plant overrides `CompTickLong()`.
- **`MayRequire` on a top-level `<Operation>` is ignored.** Guard with `PatchOperationFindMod`/`Conditional`. A member mod composed into `mandrake.rm.biomes` has no packageId of its own at runtime, so a `MayRequire` naming its id never loads. A patch that matches nothing logs nothing. Detail: `skills/rimworld-modding/references/project-engine-facts.md`.
- **`modcheck run <Mod>` rewrites the live `ModsConfig.xml`** (the expensive list, slow to load).
- When a new game does not start, read the **first** exception in `Player.log`, not the loudest one.
- More tool traps live in `infrastructure/state/facts/tool_traps.md`. `handoff.py` and two Conductor windows live in `skills/using-rimflow/references/traps.md`.
- **Dumps and harvests decay.** Trust a dump or harvest only after its fingerprint matches the live mod set. The frozen `official` dump is the only design target.

## The weekly Crystallize pass improves the agents and carries the skill proposals

Full text: `src/RimMandrake/Utils/crystallize_weekly_brief.md` §The weekly Crystallize pass improves the agents and carries the skill proposals.

## Sittings with the owner keep the advanced-zoom mod

Any mod list built for a sitting with the user includes the advanced-zoom mod.

## If it flies in the fiction, it flies in the game

- When you touch the def of a flyer, give it real flight. Do not sweep all the defs for this.
- Flight is the stat `MaxFlightTime` (Core, not a donor). The animation is a whole-body directional flip-book (`flyingAnimationFramePathPrefix`). Never build a wing render tree with a Spastic node.
- Mechanics: `skills/rimworld-modding/references/flight.md`.
- **Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human.**
- Verify flight by a deterministic read of `Pawn_FlightTracker`. A visual check is a joint session, or it waits.

## Owner authority on the ledger — one field per kind of authority

- Full text: `design/RimMandrake/delegation_policy.md` §3.

## A fast add takes one small idea of his to the game

Lane: `src/RimMandrake/rimflow/fast_add.py`, worker template `src/RimMandrake/rimflow/roles/fast_add.md`, boundary `design/specs/2026-11-28-fast-add-lane/boundary.md`.

- A fast add is one small idea of the user for a mod in the Maturation Pipeline. The lane takes it to a tested change in the mod and one station on the user's walk without moving the mod back a stage or running the Designer, blind challenge cycles, or coverage judge.
- The Conductor writes a design file (headers `Name:`, `Idea:`, `Bar:`, `Test:`, `Said-at:`, then one design paragraph with what the player sees, the one parameter and its default, and pass/fail criteria), then runs `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<his words>" --design-file <F>` (or `--why "<reason>"` for a Conductor act; `--dry-run` prints without acting).
- `open` writes and lands `infrastructure/state/fast_adds/<ID>.json`, files the ticket with outcome check `fast_add.py status <ID>`, writes the brief from the template, launches one detached worker (`detached_helper.py`), and prints the ticket, brief path, and run.
- `open` refuses (each refusal naming its path to pass):
  - a mod not in the pipeline or whose version is unlocked (goes to the Designer);
  - a mod under an owner hold or `pipe off` (quotes hold and names lift);
  - a mod whose current version is passed (writes the idea with the user's words to `version/next_version/README.md`);
  - a bar sentence holding a tuning number per `bar_rule.py` (state what the player sees; put the number as the Mod Setting's default).
  - Faults of form in the design file repair in the call or return with the passing form; they never stop the work.
- An idea is small when it is one mechanic or change with one new bar, needing no new art and changing no other bar's check (no line/file count decides it). If the worker discovers it needs new art, changes another bar, or reaches a second mod, it runs `fast_add.py stop <ID> --why "..."` (moves the idea to the mod's next-version list).
- Tests stay required: offline cases written first and seen to fail; live scene seen to PASS on the build and FAIL on a planted fault; one fresh reader reads the change once (`fresh_reader.py read`). The user's look at the walk decides the idea.
- Records added: one bar on the locked current version (`maturation.py lock-bars --add --source OWNER:<tsn>`, then `designer_stage.py repin`); `test_table.json` rows carrying `"fast_add": "<ID>"`; one station at the end of the mod's walk map so no station number moves. Stage 6 counts the fast add's live row like any other; only touched checks rerun.
- Two writers on one mod are expected: the worker does not wait for or join another live run. It stays out of files named in the live run's state file, runs `./sync` before the final build, builds the DLL from merged sources, never merges a DLL by hand, and does contended record paperwork last.
- The Maturation Pipeline page shows one line per current-version fast add with the plain idea and state (building, tested offline, tested in game, at your walk as station N, or stopped), with no spend figure.
- Done is checked by `fast_add.py status <ID>`: offline rows pass on the present build, live row recorded (or UNRUN with command), bar locked on current version, station on walk map, and a sealed fresh read covers the fix. The ticket closes when the check reads done; a note does not close it.
- Pre-lane tickets join via `fast_add.py adopt <ID> <Mod> --idea "..." --bar "..."`.

## One blind round per mod version, new tests only

- Each mod version gets one blind-challenge round (Stages 4 and 5).
- The round challenges only the checks of bars that are new or changed in that version (a mod's first version has only new bars, so all checks are in scope).
- A bar is changed when its words, stage or deciders changed, or when any of its checks is new or changed (kind, stage, file, command or reads) compared against the previous version's pass tag (`mod/<Mod>/v<version>`). If the previous version cannot be read, every bar is in scope; inability to look never narrows the round.
- A next version with all bars and checks unchanged opens no round.
- There is no second full cycle. Each Problem found is repaired in the round, test first. For a mod's line items, validation of each mod repair repeats by forks until a judge passes, stopping only on a circle (broken earlier fix, repeated fault key, alternating line items on a shared file), the card's spend line or a real stop (`judge_beside.py`; §A stage is a report card).
- Exit: the one round is done and each repair has its fresh validation.
- A road back into the blind challenge after the version's round is done opens no new round; the steward confirms the move on to Stage 6.
- A second round in the same version opens only on the Conductor's decision (`maturation.py advance <Mod> --to blind_challenge --conductor-decision "..."`, or `pipe add <Mod> blind_cycles_total -1`).
- This ruling moves no bar of a mod. Boundary: `design/specs/2026-11-30-one-blind-round-new-tests/boundary.md`.

## A fresh judge beside the live game

- A run holding a game with a scene staged and something to judge starts a fresh judge (a run that did not make the work) without reloading the game or re-staging the scene.
- The fresh judge receives the captures, state reads and bar, with none of the builder's reasoning, theory or verdict and no exchange with the builder before its decision.
- After deciding, a judge that refuses may ask the builder questions, find the fix and make it in the same game, test first; a new fresh judge checks each repair under the same condition.
- The builder keeps the game throughout and releases it when the last judge decides.
- Stop level: for a mod's line items, the judge loop runs until a judge passes, stopping on a circle, the stage's spend line in the control store or a real stop (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`). Pipeline code and the coverage judge keep one inspection and one check of the repairs. A judge refuses flaws, not polish (§The judge refuses flaws, not polish).
- Blind boundaries stay unchanged (the one blind round of a version, fresh reader of a code fix, examiner, challenger, coverage judge); a resume never crosses them. The judge beside the game is evidence for the run holding the game and replaces no stage.
- Roles carrying the step: builder (`src/RimMandrake/rimflow/roles/builder.md`), Stage 3 builder, road-back and live fixers, in-game driver, fast add (`roles/fast_add.md`), and Test Pilot (`.claude/agents/rm-testpilot.md`), using an `rm-judge` subagent under the run's game lock (or a detached capture reader when no Agent tool is available). Checked by `selftest_fresh_judge_beside_game.py`.
- **Measure:** count mod returns (`ROADS_BACK` in `maturation.py`, from `blind_challenge` or `in_game` in `version/stage_record.json`) whose failed checks (`FAIL` + `MOD FAILURE` in `visit_<n>/rows.jsonl`, or Problems in move `why`) had an earlier row in `version/in_game/early_rows.jsonl` before the move.

## The opportunistic early look

- The Designer marks a version heavy in visuals or UI in `plan.md` (`Early look: <version> (<why>)`) when it adds new art, drawing code, UI or player-visible pathing. The Conductor may add or remove the mark (`early_look.py mark|unmark <Mod> <version> --why "..."`).
- While a marked version has no early-look record, each in-game visit brief asks the live driver for one keeper save with a `grid_key.md` (naming each place, its cells, and what to see) and `version/early_look.json` (game, save, grid key).
- The Maturation Pipeline page shows "early look ready" with game and save under "Ready for his review" until the user skips or looks, or the version reaches the user's walk.
- The Conductor offers the look when the user is at the desk (`early_look.py skip <Mod> --why "..."` or `early_look.py looked <Mod> --findings "..." --fault "..."`). Each named fault is its own finding; a later look adds beside open ones; `early_look.py resolve <Mod> --sha <sha> --why "..."` closes faults named before it.
- **Holding vs non-holding:** a ready save, a skip, or a look with no findings holds nothing and moves no stage. A look with open findings (before `early_look.py resolve`) holds the next in-game counted pass: the next in-game act (`maturation.py ingame_facts`, shown by `./pipe why <Mod>`) becomes one batch-fix run taking those findings with the mod's other open findings (`design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md`).
- **Same-day fix:** the Dispatch tick starts the batch fix at once, even while a live driver pass is already running; the driver finishes on the deployed build, the fixer does not deploy or take the driver's game, and after the fix lands only checks touched by the fix rerun. The Maturation page shows each open fault with hours elapsed.
- The early look does not replace the user's walk. Boundary: `design/specs/2026-11-30-early-look/boundary.md`.

## A stage is a report card; one run completes the cards; judges are started beside it

- A stage of the full pipeline is a report card for every mod version; a program reads its exit check, and a run can complete a card at any time in any order conditions allow.
- A run does not end because a card is complete; completing a card is not a reason to start a new run, re-read the mod, or reload the game.
- One builder run holds a mod version from its first build card until its cards are complete or it meets a real stop, building, testing offline, testing in-game and repairing in one context. A full context is not a stop: the run saves state and a fresh session of the same run continues.
- A judge is started beside the run in a separate context; at a live game it looks at the same game without reloading.
- A judge that refuses may ask the builder, find the fix and make it test first; a new judge validates the result with no exchange with the builder before deciding, repeating until a judge passes. The new judge may be a fork of a prepared judge session (brief, bars and rules loaded, no evidence of the work).
- Blind review stays: no builder judges its own work, no judge sees the builder's reasoning before deciding, and a fix is validated by a judge that did not make it.
- A judge that finds a wrong check repairs it, ignoring the result on the evidence in hand and proving it passes and fails at relevant thresholds.
- Keep an untouched walked bar out of another look when a shared drawing change could only change its pixels; play can reveal changes there.
- A system kill credits only the act in flight to its stage ceiling.
- Build the cards for all versions; a later version uses the delta. For standalone low-risk changes see §A small change can land after an offline check.
- **Unchanged:** the eight stages, their names and order; locked bars; each stage's exit condition; one blind round per full-pipeline version on new tests only; the user's walk and the user's other five acts; the user's holds and stops; the account plan; role models; one driver per game.
- Design and boundary: `design/specs/2026-12-01-stages-are-report-cards/design.md` and `design/specs/2026-12-01-stages-are-report-cards/boundary.md`.

## A small change can land after an offline check

- A Tweak is a standalone art edit, parameter tune, small local fix or offline check that adds zero bars. Run `./tweak <Mod> -m "<change>" <edited paths…>`. The program checks the edit, runs its relevant offline checks and lands with no blind read, code included. A Tweak that changes a mod's C# file marks that file unread on its receipt so `gemini_scan_census.py` picks it up after landing on spare capacity. A Tweak of defs, art, settings or text is never read (`design/specs/2026-12-01-tweak-process/boundary.md`; `design/specs/2026-12-03-gemini-scan-census/boundary.md`).
- The Design Version, pass tag, stage, exam and walk stations stand. The program publishes a receipt alongside the edit through its scoped door, runs touched mod checks one at a time, and uses the shared push lock and Git guards. Pipeline files use `./publish`. Optional `--deploy <Game>` plans and applies landed mod files. The status page and optional gathered walk read the receipt; deeper check notes carry no priority or run of their own.
- An eligible idea of the user with one new bar and station uses fast add. Live evidence, failed bars, changed promises, larger functionality and mixed Work Bundles use the full pipeline.

## The Conductor advances past gates on evidence; a later test phase never holds a stage back

- For the Conductor advancing a mod past a stage gate on evidence and the evidence bar for asking the user, read `design/RimMandrake/delegation_policy.md` §1 and §2.
- **A thing that only a later stage can decide never holds a stage back.** A live scene that has not run on a game does not hold the blind round. A bar that only the user's walk decides does not hold in-game acceptance. The stage hands the thing to the later stage as owed work, and the exit of the earlier stage reads met for it.
- Scope: Maturation Pipeline stage exits (`maturation.py`, blind judge `read_exit`).
- Checked by: `selftest_later_stage_exit.py`.
- Root line: `CLAUDE.md` §A stage is a report card; a run does not end for a stage.

## Any provider can do any pipeline job

- **A job is not tied to a provider.** Each pipeline component, interface, agent role and product is built so that a Claude Code run, a Codex (GPT) run or an agy (Gemini) run can do the job. Which provider runs it follows the accounts (`./acct`), not the design.
- **One form at each joint.** Every artifact passed between a component and a run (brief, record, transcript, result, stop order, sign of life) uses a form all three harnesses read and write. A component tied to one harness's files, environment variables or flags is a defect.
- **A gap is a written defect.** Where one provider cannot do a job yet, the component's boundary page names the missing part and reason; the gap is repaired (a very large repair goes to the user with its cost).
- **A reservation needs evidence written where enforced.** Keeping a job on one model or harness requires measured evidence that others perform worse or cannot do it, recorded in the enforcing guard and on the component's boundary page (job, provider, evidence, date). Without a reservation, every provider may run the job.
- **Unchanged:** one Codex door, the Codex leave line, account lines, and blind-judge independence.

## A record that a pipeline component writes stands alone

Covers every record a pipeline component writes for another program or debugger: job results (`design/specs/2026-12-07-one-decider/result_template.md`), hand-off records, end records, `DONE.md`, status lines, and wait reasons.

- **Each record stands alone.** A reader with no other context can tell what the record is about, what happened and what to do. Each line names its subject and uses no external pronoun, unfindable term, or coined run-specific word.
- **Templated values take words from a fixed list.** Templates name the allowed values of each fixed field; writers never coin values. A failed reading states the plain cause (for example, `NOT READ: the clone is behind origin`).
- **Free text goes through the binding-language check.** The writer runs `src/RimMandrake/Utils/guiding_prose.py` on free text before ending and repairs every reported fault in the same run.
- **Strict at the writer, permissive at the reader.** A language fault is a fault of form (§A fault of form is repaired where it is found). Readers accept the record as written, note the fault, and move the work.
