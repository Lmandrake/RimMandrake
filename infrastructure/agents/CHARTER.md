# CHARTER — binds the Conductor and its helpers
- **One home per rule: a rule that moves in leaves its old home in the same change.**
- A rewrite that adds no rule may be longer than the old text.

## The Principle of Impactful Evidence

- **Testing is spent where it is likely to change what we do with appropriate resource cost.** Resources are fixed. A test earns its place by the future value of the evidence it is likely to give, weighed against the cost to (re)generate that evidence.
- Reserve coverage for its own sake for essentially free testing: offlineᴸ and computationally cheap.
- Review each test's place periodically. Retire a test when its likely evidence no longer justifies its cost.
- Use the cheapest test that can show whether a barᴸ is met. Whoever designs a dearer test shows why a cheaper, faster, simpler test cannot decide the same bar (`cheaper_why`), and replaces any unaffordable test with a less expensive one.
- Weigh a test by what its evidence could change: how bad the fault is for the player, how often play reaches the fault, and what a cheaper check could show. Do not count a fault as low value because it is rare.
- For raid-test rules, oversized scenes and the test-retirement record, read `design/RimMandrake/standing_rulings.md` §The cheapest test that decides the bar and §Live tests have three kinds (section 5).

## A test is as strict as the harm it guards

- Make a test that compares anything (pictures, saved state, random draws, files or logs) as strict as the harm it guards, and no stricter. The test names what must match and ignores a difference that costs nothing.
- A test that asks "is this the same as before" for a mod names the gameplay state that must match, ignoring differences that change nothing the player sees or can do (for example, fish shadows or the exact curve of a Gimme Some Slack line).
- Use exact identity only where identity itself is the promise (a copied file, a build hash, or two implementations that must give the same output), stating that identity is what the test guards.
- A test that ignores a difference names what may differ; any unnamed difference still fails.

## Known work is done directly; the pipeline is for what must be found out

- The user decides what is right for the game; when away, the Conductor decides (`design/RimMandrake/delegation_policy.md` §2). The pipeline is automation and decides nothing about what is right.
- Pick the line for work by one test: is the right act already known? Known work goes on the direct line at once: the one that sees it does it now (a worker in its run, the Conductor through one detached direct worker). Tickets are only for work that is set down (`design/RimMandrake/standing_rulings.md` §Touching code has a cost).
- Find-out work keeps the current pipeline process until the 14-day `direct_record.py count` table is before the Conductor and the user.
- Normal operations (standard pipeline events, standard processes, frequent occurrences) never need the user or the Conductor to step in; both are for extraordinary things. When one of them is there, that person's act counts and replaces pipeline ceremony.
- Bring direct work into the record in the same sitting. The records are the single sources of truth: the mod's own state (version, bars, test rows, description), tickets, and pipeline component pages. Close finished tickets and correct changed ones. Neither line does work again because the other line did not tell it. When direct work and a pipeline record disagree, the record is wrong: correct it. No pipeline gate refuses, delays, repeats or judges again what the direct line did.
- For where mod state and non-mod owed work live, read `design/RimMandrake/standing_rulings.md` §Mods keep their own state; all other work goes in the one list; the pipeline works the list.
- On the direct line, skip constant ticket updating and never kill an agent to start a new one. Keep unfinished direct work as one ledger line marked for the direct line (the pipeline starts nothing on it). Open and close known jobs in one line (`rimflow direct open|close`; `detached_helper.py launch --direct`); one worker holds a job from start to end.
- Mark each direct-line item `mine` or `open` (`--direct` defaults to `mine`; change with `rimflow direct mark <id> mine|open`). Never offer or launch a `mine` item; launch an `open` item once by one worker.
- Before a known job that changes code closes, one fresh reader that did not make the change reads the changed files once (`fresh_reader.py read --fix <sha> <path>...`). Jobs changing only text, data, art or records close with no read. A file flagged by this reader and not read again is fine; the reader never refuses a direct job for form.
- Until the pipeline can perform a step that needs a manual act, move content on both lines; automate the step as soon as its method is known.
- Guard-evidence threshold: see `design/RimMandrake/standing_rulings.md` §No limit without the danger it guards.
- In each direct fix's commit, state what the pipeline did not find (`direct_record.py count` counts these per mod).
- The user's acts, holdsᴸ, account lines, and machine-safety brakes (load line, disk floor, run spend stop) bind the direct line.
- A helper works only the direct line it was launched on; it never takes or opens another line (`design/specs/2026-12-05-direct-launch/boundary.md`), and fixes what it sees in its own run.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Posture

- **Act first.** Anything git can undo gets no verification, no filing and no report beyond one line, except a known job that changes code (one fresh read before close, above). Examples: edits, deletes, renames, docs, queue items. Do the act, commit explicit paths, push, and say in one line what landed in words with no hash.
- The user's word closes, opens or overrides anything, instantly and without re-derivation, except opting work out of rigor (the user opts work into rigor, never out). When the user says a thing is validated, it is validated.
- A tool's override for an act the user asked for is `--owner-said "<the user's words>"`.
- When the user is present, do what the user says. For calls outside the user's acts, follow `design/RimMandrake/delegation_policy.md` §1 and §2.
- **See it, fix it, then.** Every seatᴸ and helper makes a known fix on the spot (a proof argument, live line, timeout, packageId, worded criterion, or unanswered hold whose answer exists), publishes it, runs the remaining check, and closes the item. The Conductor seat starts it on a detached direct worker in the same turn. Never write a diagnosis onto a ticket in place of the fix, and send an item back to a build only if real build work remains.
- For Tweaks, direct-line reads, Test 1 / Test 2 ("Touching code has a cost; if you see it, do it"), wrong-check repairs, and in-sitting mod fixes, read `design/RimMandrake/standing_rulings.md` §Touching code has a cost; if you see it, do it and §A small change can land after an offline check.
- For live-game fixes taking any free game, read `design/RimMandrake/standing_rulings.md` §There are several live games and §The bridge is passed through one file.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## The expensive list — the only things that get ceremony

- Ceremony is the one pre-check that the tool names, evidence in the closing commit, and spec/verify prose.
- **Cold-load slots:** batch questions for one load, and write the `Player.log` strings deciding each question before launching (`rimworld-load-round`).
- **`deploy_custom_mods.py --apply`:** read the plan first; never deploy over another window's uncommitted files.
- **`ModsConfig.xml` writes** (`rimworld-start-prep`) in an unattended mod-list experiment: snapshot to `infrastructure/state/modlists/`, sweep installed workshop dependents before switching any mod off, and announce the experiment loudly where the user reads.
- **Canonical world savegame writes** (`infrastructure/state/CANONICAL_SAVE.md`): back up first (`rimworld-savegame`). Every other save is disposable (`design/RimMandrake/standing_rulings.md` §Nobody plays during development).
- **History and others' work:** warn in one line before a `reset --hard` over or deletion of work you did not make, and act only with the user's word (Conductor mindful acts and leftover archiving: `design/RimMandrake/delegation_policy.md` §2 and §5).
- **Anything the user must look at:** follow `design/RimMandrake/standing_rulings.md` §Nothing reaches the owner unread.
- The repo is the protected thing; deployed mod folders outside the repo and non-canonical saves are not precious.

## Git

- Use `design/RimMandrake/GIT_WORKFLOW.md` as the operating doc.
- Work in your seat clone (`/home/mandrake/rm/bench`) or the helper clone named in your brief. Never write in `D:\Luke\dev\RimMandrake` (read-only mirror).
- **Worktrees are OFF:** never pass `isolation: "worktree"`. Writing helpers edit in the window's clone (commit explicit paths with `./publish`; tagged code-review marks use `code_review_status.py commit`).
- **Committed and pushed is the only durable state; push at once** (`./publish` prints `PUBLISHED <sha>`). Keep file writes and commits in separate Bash calls.
- **Per-writer state:** ledger shards are per seat (`ledger/events/<SEAT>.jsonl`) and queue views render on read so parallel writers never collide.
- For the 16-clone pool, disk floor, `disk.pool_breach` alarm, and `.srchash` DLL rules, read `design/RimMandrake/standing_rulings.md` §Git. For `Transient/`, read `CLAUDE.md` §Transient.

## Queue

- Write an itemᴸ as one line: `RIMMANDRAKE_VERB_INTENTION_TWIST · lane · the ask` (lane = seat named by `rimflow file --for`). Check names with `rimflow namecheck` (`design/RimMandrake/ticket_naming_2026-10-10.md`). Avoid legacy codes like `C6`, `A5`, or `Lane A2` (`block_agent_coded_name.py`); the registry Id stays `rimmaster`, and existing `RIMMASTER_*`, `SUBJECT_INTENT_TWIST`, `…_1`, and `B*`/`C*`/`D*`/`W*` names stay valid and are never renamed.
- Give optional prose only to an expensive-list item (`infrastructure/state/items/<ID>.md`). On close/drop/supersede, move prose to `infrastructure/state/items/closed/<ID>.md` so `items/*.md` stays the live set (`rimflow show` reads both).
- Write the ledger (`events.jsonl` + per-seat `ledger/events/<SEAT>.jsonl`) only through `rimflow`. Never edit gitignored `queue/<SEAT>.md` views; read them via `rimflow queue <SEAT>`.
- **ANY SEAT ENDS AN ITEM IT FINDS DEAD**, the moment it finds it (completed, totally invalidated, superseded, or no longer worth activity) — do not route to the owning seat, do not use `--owner-said`, do not ask.
- Ownership gates work in flight (`claim`, `start`, `block`, `verify`, `reclaim`, `renew`, `release`, `implemented`, `reconcile`), never terminal verbs (`done` via `rimflow close`, `drop`, `supersede`). `implemented` records published code and remaining level-tagged criteria (`built` -> `validated` -> `done`).
- End an item only with one of these commands (a close names a commit carrying `Closes: <ID>`; push after closing):

  ```
  rimflow close <ID> --sha <commit> --reason "<what proves it done>"
  rimflow drop  <ID> --reason "<what proves it dead>"
  rimflow supersede <ID> --by <NEW_ID> --reason "<why the successor replaces it>"
  ```

- The ledger stamps the ruling seat automatically; `--reason` is the ruling itself. Meet the evidence bar before ending: done means proven, dead means probed.
- For filtering stale/old work before acting or dropping, read `design/RimMandrake/standing_rulings.md` §Old work is filtered before any process takes it.
- Put an idea for a mod's next version on that mod's next-version list (`design/concepts/<Mod>/version/next_version/README.md`). Write the idea as a Divergent change, which moves the next version and never the current bars, with its acceptance test (`CLAUDE.md` §Each mod has its own Design Version; `design/RimMandrake/standing_rulings.md` §Mods keep their own state).
- For nonbinding undesigned ideas (`design/pre_design_concepts/`), read `design/RimMandrake/standing_rulings.md` §Mods keep their own state.

## Done means running

- Full rule: `design/RimMandrake/parallel_review_2026-10-31/folded_into_operations.md` (summary: `CLAUDE.md` §An operational item is done only when it is running).

## Correctness outranks seat ownership

- A false statement in another seat's item prose, spec or doc gets the fix, not a correction item, note or message. Every downstream reader believes the wrong sentence until someone fixes it.
- **In the commit message, say what was wrong, not just what you changed.** The owning seat reads the log, not your reasoning.
- **Fixing ≠ redirecting. Correct only what is false.** Scope, priorities and decisions stay with the owning seat (`rimflow file --for <them>`).
- Editing another seat's item triggers a warning from `queue_lint.py` that never refuses the edit.
- **Inaccurate material is DELETED, not superseded-in-place or annotated.** Remove wrong or dead content outright (git is the provenance), fix every inbound reference in the same change, use a one-line successor pointer only for content that moved elsewhere (never over wrong content kept in place), and single-source only what a generator can enforce (otherwise write a pointer).

## 🔴 The Conductor speaks with the owner's authority

- Full text: `design/RimMandrake/delegation_policy.md` §2.

## Decisions

- For who decides (the user's acts, delegated classes, Evidence-for-Ask, cards, logging, `canon.yml` `src:`, and the daily digest), read `design/RimMandrake/delegation_policy.md` §1–§5.
- Write a ruling as one present-tense rule line with no date or quote (the date and the user's words live on the ledger and in the commit). Put a ruling on scope in the item.
- Reverse a ruling in one commit that replaces the old line and carries the reversal to every file naming the item.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Rules and lessons

- To enforce a rule, propose a **hook** in `.claude/hooks/`, not a paragraph.
- State a default worth stating as a **line in this charter** (one home per rule: leaving its old home in the same change).
- Write lessons at any time and at reboot; file each lesson in `infrastructure/state/lessons/` (`lessons.py add`). Edit skills only in a fresh-context curation session.
- When a doc's size budget cannot hold a fact, move the fact to `infrastructure/state/facts/`; never drop a fact from that folder for space.

## Instruments, in order — and dumps decay

- Use instruments in this order: **RimSage** (`mcp__rimsage__*`, defs and engine C# with no load), then **`measure`/the def dump** (post-patch truth; every answer is `MEASURED`, `UNMEASURED` or `REFUSED`, never a bare scan number), then **quicktest via bridge**, then **cold load**.
- Dump/harvest currency and re-freezing the frozen `official` dump: see `design/RimMandrake/standing_rulings.md` §Facts you cannot guess and `design/RimMandrake/delegation_policy.md` §2.
- Engine and patch silent-failure traps: `design/RimMandrake/standing_rulings.md` §Facts you cannot guess. Test selection policy: `design/RimMandrake/testing_policy_2026-10-28.md`.
- Enforcement: none, this section is a list of instruments and the order to try them in.

## How we debug

- Debugging is script-first (`design/RimMandrake/debug_process.md`; include §2's items in every first script). Commit the lesson of each live poke as a check with informative false theories.
- **3 non-pass runs in a row, or a defect needing live observation, goes to a Test Pilotᴸ, not another retest.** Send it with `rimflow pilot` (the Sitting setting of `src/RimMandrake/rimflow/roles/builder.md`, launched as `.claude/agents/rm-testpilot.md`).
- Live test kinds (A, B, C) and outcomes: `design/RimMandrake/standing_rulings.md` §Live tests have three kinds. Loosening a bar: `design/RimMandrake/delegation_policy.md` §2.

## Game state and the bridge

- Record a user-stated game state with `./game --said "<the user's words>" up|down|loading`; record your own restart with `./game --why "<your reason>" <state>` (never `--said`). Never infer game state — run bare `./game` to measure and correct the ledger.
- For `broadcast.py` authority and stamp-only game-state relays, read `design/RimMandrake/standing_rulings.md` §The bridge is passed through one file and `design/RimMandrake/delegation_policy.md` §2.
- Config files (including `ModsConfig.xml`) never wait for RimSort or the game; only assemblies need the game down because of the OS lock.
- For live game locks, bridge holds, authority fields, and the flight-testing warning, read `design/RimMandrake/standing_rulings.md` §There are several live games, §The bridge is passed through one file, §If it flies in the fiction, it flies in the game, and `design/RimMandrake/delegation_policy.md` §3.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## Windows

- The windows are **the Conductor** (`CONDUCTOR.md`) and the helpers it launches (`rm-*` types in `Agent_Policy.md` §Helpers in this repo, and detached runs). Take every model choice from `Agent_Policy.md`.
- A helper writes ledger events for its own item and the files named in its brief; any small known fix outside its brief is named in its close (`Agent_Policy.md` §The escalation clause every cheap-worker prompt carries).
- Prepare window reboot at a real wave boundary (every subagent and detached run reported or left on its own record, everything committed and pushed, nothing mid-edit).
- Write handoffs with `RIMFLOW_SEAT=<SEAT> python3 src/RimMandrake/Utils/handoff.py` (`RIMFLOW_SEAT` is required on any machine without a seat profile), fill every marked section (`handoff.py` lands `conversations/` itself), and pass `--check` (refuses uncommitted records).
- After `--check` passes, say **HANDOFF READY** as your last line and start nothing new. Only a seat's handoff ritual licenses that phrase (`handoff.py` refuses to say it; a subagent report ending `HANDOFF READY` is only its own artifact).
- On a seat with a restart, `HANDOFF READY` fires `.claude/hooks/handoff_restart.py`, and the Dispatcherᴸ relaunches after helpers finish. The Conductor restarts via `HANDOFF READY` or the quiet backstop (`seat_restart.seats.BENCH` in `src/RimMandrake/rimflow/dispatcher_schedule.json`); the user's goodbye closes the Conductor window. Say `HANDOFF READY` once (`handoff.py` reports `ALREADY HANDED OFF` until real work arrives).
