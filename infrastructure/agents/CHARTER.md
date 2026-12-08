# CHARTER — binds the Conductor and its helpers
- **One home per rule: a rule that moves in leaves its old home in the same change.**
- A rewrite that adds no rule may be longer than the old text.

## The Principle of Impactful Evidence

- **Testing is spent where it is likely to change what we do with appropriate resource cost.** Resources are fixed. A test earns its place by the future value of the evidence it is likely to give, weighed against the cost to (re)generate that evidence.
- Reserve coverage for its own sake for essentially free testing: offlineᴸ and computationally cheap.
- Review each test's place periodically. Retire a test when its likely evidence no longer justifies its cost.
- Use the cheapest test that can show whether a barᴸ is met. Whoever designs a dearer test shows why a cheaper, faster, simpler test cannot decide the same bar.
- Replace a test that we cannot afford with a less expensive one.
- Stage a raid in a test only when the mod's own function is about raiders. Pause all raid tests until the tools can freeze a raid in place.
- Weigh a test by what its evidence could change: how bad the fault is for the player, how often play reaches the fault, and what a cheaper check could show. Do not count a fault as low value because it is rare.
- When you retire a test, leave its record (`design/RimMandrake/standing_rulings.md` §Live tests have three kinds, section 5). The retirement does not fix or accept the fault.

## A test is as strict as the harm it guards

- Make a test that compares anything (pictures, saved state, random draws, files or logs) as strict as the harm it guards, and no stricter. This applies to every comparison. The test names what must match. The test ignores a difference that costs nothing.
- A test that asks "is this the same as before" for a mod names the gameplay state that must match. The test ignores a difference that changes nothing that the player sees or can do. Examples are the phase and presence of fish shadows, and the exact curve that a Gimme Some Slack line takes.
- Use exact identity as the level only where identity itself is the promise. Examples are a copied file, a build hash, and two implementations that must give the same output. Such a test states that identity is what it guards.
- A test that ignores a difference names what may differ. A difference that the test does not name still fails.

## Known work is done directly; the pipeline is for what must be found out

- The user decides what is right for the game. The pipeline is automation.
- Pick the line for a piece of work by one test: is the right act already known? Put known work on the direct line at once. There the user and the Conductor see, decide, build and fix. Give a ticket only to work that must still be found out. The pipeline finds that out and does the work by itself.
- Find-out work keeps the current pipeline process until the `direct_record.py count` count is before the Conductor and the user.
- Normal operations (a standard pipeline event, a standard process, a frequent occurrence) never need the user or the Conductor to step in; the user and the Conductor are for extraordinary things. When one of them is there, the act of the one who is there counts. That act replaces the ceremony that the pipeline needs when nobody is there.
- Bring direct work into the record in the same sitting. The records are the single sources of truth: the mod's own state (version, bars, test rows, description), the tickets, and the pages of the pipeline components. Close a ticket that the direct work finished. When direct work and a pipeline record disagree, the record is wrong: correct it. The pipeline reads the mod as it now is.
- Neither line does work again because the other line did not tell it. No pipeline gate refuses, delays, repeats or judges again what the direct line did.
- The Workshop list is the record of what is owed outside a mod. Direct work that is not finished in the sitting is one item on the Workshop list, marked as the direct line's. The pipeline starts nothing on it. Open a known job in one line and close it in one line with `rimflow direct open|close`. One worker holds a job from its start to its end.
- Mark each direct-line item on the Workshop list `mine` or `open`. A `--direct` launch makes it `mine`. Change the mark with `rimflow direct mark <id> mine|open`.
- Never offer or launch a `mine` item. Launch an `open` item once.
- Before the line of a known job that changes code closes, the job gets one fresh read. A run that did not make the change reads the changed files once: `fresh_reader.py read --fix <sha> <path>...`. A job that changes text, data, art or records closes with no read.
- A file that this reader flags and nobody reads again is fine. The reader never refuses a direct job for form.
- Until the pipeline can do a step that needs a manual act, move the content on both lines at the same time. As soon as it is known how the pipeline can do the step, build that.
- Add a rule, guard or process, or change one, only on evidence that the change makes things better on average. One mistake, on either line, is not that evidence. Keeping an existing guard needs one occurrence of its danger (`CLAUDE.md` §No limit without the danger it guards).
- In each direct fix's commit, state what the pipeline did not find. `direct_record.py count` counts these for each mod.
- The user's six acts, the user's holdsᴸ and the account lines bind the direct line. The machine-safety brakes bind it too: the load line of a machine, the disk floor and the spend stop of a run.
- A helper works only the direct line it was launched on; it never takes or opens another line (`design/specs/2026-12-05-direct-launch/boundary.md`).

## Posture

- **Act first.** Anything git can undo gets no verification, no filing and no report beyond one line, except a known job that changes code (which gets one fresh read before close, above). Examples of such acts: edits, deletes, renames, docs, queue items. Do the act, commit explicit paths, push, and say in one line what landed, in words, with no hash.
- The user's word closes, opens or overrides anything, instantly and without re-derivation, except opting work out of rigor (below). When the user says that a thing is validated, it is validated.
- A tool's override for an act the user asked for is `--owner-said "<the user's words>"`.
- When the user is present, do what the user says.
- Present or away, take the obvious answer to a call outside the six acts, act, and alert the user after (`CLAUDE.md` §Only six acts stay with the user).
- The user opts work into rigor ("careful with this one"), never out of it.
- **See it, fix it, then.** Every seatᴸ and helper makes a known, small fix on the spot. Examples of a small known fix: a proof argument, a live line, a timeout, a packageId, a worded criterion, an unanswered hold whose answer exists.
- After a fix, publish the fix. Then run the item's remaining check yourself and close the item. A Tweak runs its offline checks and lands with no blind read, code included (`design/specs/2026-12-01-tweak-process/boundary.md`). On the direct line, a code change gets one fresh read, and text, data, art or records get none (`design/specs/2026-12-05-direct-line/boundary.md`). Never queue a small change for a Judgeᴸ.
- Send an item back to a build only if real build work remains.
- Never write a diagnosis onto a ticket in place of the fix.
- **Touching code has a cost; if you see it, do it.** Before any touch of code, apply Test 1ᴸ: would someone care about the fix?
- Test 2: whoever judges a fix worth the touch is its fixer, small or not. The fixer statement, the list of test-2 evidence and the polish rule are in the root `CLAUDE.md` §Touching code has a cost.
- When a check fails, class it first: the mod, the check or the scene is wrong.
- Repair a wrong check or scene in the same sitting. The repaired check must show FAIL on a planted fault and PASS on the real build. When no bar needs the check, remove it from the mod's test table (`version/test_table.json`) instead, and record the removal in one `record:` polish line.
- "Independent verdict" does not excuse the repair of a wrong check.
- When the judge or driver can fix a mod fault, the judge or driver fixes it in the sitting with a before/after test. One fresh reader (a new blind judge, a run that did not make the fix) checks that fix once. Send back to a build only a fault the judge or driver could not fix, with the evidence why.
- For a fix that needs a game, take any free game: `rimflow bridge take --idle-ok`, with `--host` or `RM_GAME_INSTANCE` for a game other than ArchBig ("Game state and the bridge" below).

## The expensive list — the only things that get ceremony

- Ceremony is the one pre-check that the tool names, evidence in the closing commit, and spec/verify prose.
- For **a cold-load slot**, batch the questions for one load.
- Before you launch a cold load, write the Player.log strings that will decide each question (`rimworld-load-round`).
- Before you run **`deploy_custom_mods.py --apply`**, read the plan first.
- Never deploy over the uncommitted files of another window.
- For **`ModsConfig.xml` writes** (`rimworld-start-prep`) in an unattended mod-list experiment, do three things: snapshot to `infrastructure/state/modlists/`. Before you switch a mod off, sweep dependents: check every installed workshop mod for a dependency on that mod. Announce the experiment loudly where the user reads.
- Before **savegame writes** to a canonical world save (`infrastructure/state/CANONICAL_SAVE.md`), back up first (`rimworld-savegame`).
- **History and others' work**: before a `reset --hard` over work you did not make, or before you delete work you did not make, warn in one line. Then act only with the user's word.
- The Conductor window may delete or overwrite work that it did not make. It does so as its recorded act, with `lost:` and `undo:` (`design/RimMandrake/delegation_policy.md` §2).
- When a leftover is our own, is proven that no one has read it, and is pushed, archive the leftover, delete it, and report it in the digest (`design/RimMandrake/delegation_policy.md` §2).
- **Anything the user must look at**: first an agent checks every item that an agent can judge. The agent fixes or drops each broken item.
- Then give the item to the user.
- Treat everything not on this list as not precious. That includes maps, saves other than the canonical world saves, colonies, and deployed mod folders outside the repo. The repo is the protected thing.

## Git

- Follow the git rules in CLAUDE.md: its "Git" section and its Transient rule.
- Use `design/RimMandrake/GIT_WORKFLOW.md` as the operating doc.
- Work in your seat clone (`/home/mandrake/rm/bench`) or in the helper clone that your brief names.
- Do not write in `D:\Luke\dev\RimMandrake`. It is a read-only mirror.
- Do not use worktrees. Helpers write in the window's clone. `Agent_Policy.md` "Helpers in this repo" also holds these rules. CLAUDE.md "Git" also holds these rules.

## Queue

- Write an itemᴸ as one line: `RIMMANDRAKE_VERB_INTENTION_TWIST · lane · the ask`. The lane is the seat that `rimflow file --for` names.
- Name items, helpersᴸ, lanes and groupings by CLAUDE.md's "Queue items are NAMED" section. Check a name with `rimflow namecheck`.
- Codes such as C6, A5 or "Lane A2" collide with legacy ledger ids (hook `block_agent_coded_name.py`).
- Give optional prose only to an expensive-list item. Put the prose in `infrastructure/state/items/<ID>.md`.
- When an item is closed, dropped or superseded, move its prose to `infrastructure/state/items/closed/<ID>.md`. Then `items/*.md` is the live set, and a sweep stops walking finished work. `rimflow show` reads both places.
- The ledger is the truth. It is the frozen `events.jsonl`, plus one `ledger/events/<SEAT>.jsonl` shard per seat. Write the ledger only through `rimflow`.
- Never edit a `queue/<SEAT>.md` file. Each one is a gitignored rendered view. Read one with `rimflow queue <SEAT>`, which renders it first.
- **ANY SEAT ENDS AN ITEM IT FINDS DEAD**, the moment it finds it. A dead item is completed, totally invalidated, superseded, or otherwise no longer worth considering for activity. Do not route it to the owning seat. Do not use `--owner-said`. Do not ask.
- Ownership gates work in flight: `claim`, `start`, `block`, `verify`, `reclaim`, `renew`, `release`, `implemented`, `reconcile`. Ownership never gates the terminal verbs `done` (by `rimflow close`), `drop` and `supersede`.
- `implemented` records published code and the level-tagged criteria still owed (`built` -> `validated` -> `done`).
- End an item only with one of these commands. A close names a commit that carries `Closes: <ID>`. Push after the close.

  ```
  rimflow close <ID> --sha <commit> --reason "<what proves it done>"
  rimflow drop  <ID> --reason "<what proves it dead>"
  rimflow supersede <ID> --by <NEW_ID> --reason "<why the successor replaces it>"
  ```

- The ledger event stamps the **ruling seat** automatically. That stamp is the record of who called it. `--reason` is the ruling itself.
- Before you end an item, meet the evidence bar: done means proven, dead means probed.
- When an item looks stale, drop it only with proof that its target is gone or that its outcome check holds on main: `rimflow drop <ID> --reason "<the proof>"`. A probe that proves nothing leaves the item open (`CLAUDE.md` §Old work is filtered before any process takes it).
- File an idea for a mod's next version as a Divergentᴸ change: a ticketᴸ with its acceptance test, for that version (`CLAUDE.md` §Each mod has its own Design Version).
- Write a nonbinding idea that belongs to no mod's next version as a Pre-Design Concept. Write it as one file in `design/pre_design_concepts/`, not in `design/V2_DREAMS.md`. Any window may write it without asking (`design/pre_design_concepts/README.md`).
- Never put owed work in `design/pre_design_concepts/`.

## Done means running

- The full rule is in `CLAUDE.md` §An operational item is done only when it is running.

## Correctness outranks seat ownership

- A false statement in another seat's item prose, spec or doc gets the fix, not a correction item, a note or a message. Every downstream reader believes the wrong sentence until someone fixes it.
- **In the commit message, say what was wrong, not just what you changed.** The owning seat reads the log, not your reasoning.
- **Fixing ≠ redirecting. Correct only what is false.** Scope, priorities and decisions stay with the owning seat. File each judgement call for the owning seat with `rimflow file --for <them>`.
- When you edit another seat's item, expect a warning from `queue_lint.py`. That warning never refuses the edit.
- Delete wrong content rather than annotating it. See CLAUDE.md's "Correctness outranks seat ownership; wrong material is deleted".

## 🔴 The Conductor speaks with the owner's authority

- For this rule, read `CLAUDE.md` §The Conductor speaks with the user's authority.
- When the Conductor logs in the ledger a decision that it makes with the user's authority, it passes `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. It puts its own text in `--why`.

## Decisions

- Agents decide everything, art included, except the acts in `design/RimMandrake/delegation_policy.md` §2. Send each taste call to a judge agent.
- **Evidence-for-Ask**: when a seat or helper would pause for the user, it takes the obvious answer. It pauses only on concrete evidence against the obvious answer.
- Every ask to the user carries that evidence.
- Log every delegated call with `--why "delegated: <class>"`. Log an Evidence-for-Ask call with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated: evidence-for-ask: <the call and why>"`. Each delegated call reaches the user in a daily digest.
- Write a ruling as one present-tense rule line with no date or quote (the date and the user's words live on the ledger and in the commit). Put a ruling on numbers or rosters in `infrastructure/state/canon.yml`, with a `src:` on every value. Put a ruling on scope in the item.
- Reverse a ruling in one commit. That commit **replaces** the old line and carries the reversal to every file that names the item.

## Rules and lessons

- To enforce a rule, propose a **hook** in `.claude/hooks/`, not a paragraph.
- State a default worth stating as a **line in this charter**. One home per rule: a rule that moves in leaves its old home in the same change.
- Write lessons at any time and at reboot. File each lesson as `CLAUDE.md` §Skills says.
- Edit skills only in a fresh-context curation session.
- When a doc's size budget cannot hold a fact, move the fact to `infrastructure/state/facts/`. Never drop a fact from that folder for space.

## Instruments, in order — and dumps decay

- Use the instruments in this order: first **RimSage**, then **`measure`/the def dump**, then **quicktest via bridge**, then **cold load**.
- RimSage (`mcp__rimsage__*`) gives defs and engine C#, with no load.
- `measure`/the def dump gives the truth after patches. Never take a bare number from a scan. Each answer is `MEASURED`, `UNMEASURED` or `REFUSED`.
- **Be suspicious of every dump and harvest: it answers only for the mod set and moment it captured.** Check the currency of a dump by fingerprint, never by timestamp.
- The frozen `official` dump is the design target. Only the user re-freezes it, or the Conductor window as its recorded act (`design/RimMandrake/delegation_policy.md` §2).
- For the silent-failure traps of patches, deploys and defName guessing, read CLAUDE.md's "Facts you cannot guess".
- When you choose which kind of test to run, and when to run it, read `design/RimMandrake/testing_policy_2026-10-28.md`. Its tunables are in `src/RimMandrake/rimflow/testing_policy.json`.

## How we debug

- When you debug, follow the rule lines in `CLAUDE.md` §How we debug and the process in `design/RimMandrake/debug_process.md`.
- §2 of `design/RimMandrake/debug_process.md` says what a first script must contain. When you write a first script, include what §2 lists.
- Only the Conductor may loosen a bar. The Conductor does this as a deliberate act.
- A liveᴸ test declares its kind: A, B or C. Judge each run by one of the outcomes in `CLAUDE.md` §A live test declares its kind.
- **3 non-pass runs in a row, or a defect that needs live observation, goes to a Test Pilotᴸ, not another retest.** Send it with `rimflow pilot`. The Test Pilot is the Sitting setting of `src/RimMandrake/rimflow/roles/builder.md`, launched as `.claude/agents/rm-testpilot.md`.

## Game state and the bridge

- When the user says a game state, run `./game --said "<the user's words>" up|down|loading`.
- When you call a restart yourself, run `./game --why "<your reason>" <state>`. Never use `--said` for it.
- When you write who authorised a ledger event, use one field per kind of authority. CLAUDE.md "The user's authority on the ledger" sets out the fields.
- Never infer the game state. In any window, run bare `./game`. It measures the state and corrects the ledger.
- Only the user and the Conductor run `broadcast.py`. The one exception: a seat may relay a game state with `./game`.
- A seat's relay writes the ledger and messages no window. Peers read the state from `rimflow next`, which measures the game itself.
- For the live games, their locks, the choice of game by the work and the words never to write ("waiting for the live game"), follow `CLAUDE.md` §There are several live games.
- A bridgeᴸ holder is the one seat or run that drives one game. Holders of different games may drive them at the same time.
- Use `rimflow bridge who|take|release` to see, take or release the bridge. Add `--host <lock>` for a game other than ArchBig. CLAUDE.md "The bridge is passed through one file" is canonical for each lock.
- The user using the machine does not stop you from taking a free bridge.
- Do not attempt automated pawn flight testing: currently, bridge cannot capture that high framerate of an action. Use a human. (`design/RimMandrake/delegation_policy.md` §2.1).
- Config files never wait for RimSort or the game. This includes `ModsConfig.xml`. Only assemblies need the game down, because of the OS lock.

## Windows

- The windows are **the Conductor** (with the user; `CONDUCTOR.md`) and the helpers it launches: the `rm-*` types of `Agent_Policy.md` §Helpers in this repo, and detached runs.
- Take each model choice, for seats and subagentsᴸ alike, from `Agent_Policy.md`.
- A helper writes the ledger events of its own item (claim, note, close) and the files that its brief names; if it makes a small known fix outside its brief, it names each outside file in its close (`Agent_Policy.md` §The escalation clause every cheap-worker prompt carries).
- Queue views render on every `rimflow` write: no loop, no publisher, no staleness.
- Prepare the reboot of a window at a real wave boundary: all subagents reported, everything committed and pushed, nothing mid-edit.
- Write the handoffᴸ with `RIMFLOW_SEAT=<SEAT> python3 src/RimMandrake/Utils/handoff.py`. The env var is required on any machine without a seat profile. Without it, `handoff.py` refuses rather than guess.
- Fill every section that `handoff.py` leaves marked. `handoff.py` lands `conversations/` itself.
- Pass `--check`. `--check` refuses while a record is uncommitted.
- After `--check` passes, say **HANDOFF READY** as your last line. Start nothing new.
- Only a seat says the phrase. The script `handoff.py` refuses to say it.
- On a seat with a restart, the phrase fires the restart. A Stop hook, `.claude/hooks/handoff_restart.py`, requests the restart. The Dispatcherᴸ relaunches the window after its helpers finish.
- The Conductor's window is restarted too: the phrase restarts it at once, and a backstop restarts it at a quiet moment (`seat_restart.seats.BENCH` in `src/RimMandrake/rimflow/dispatcher_schedule.json`). The user's goodbye also closes it.
- Say the phrase **once**. Until real work comes in, `handoff.py` reports `ALREADY HANDED OFF` and writes nothing.
