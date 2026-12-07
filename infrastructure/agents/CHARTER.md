# CHARTER — binds the Conductor and its helpers

*Adopted 2026-08-27 (the user's ruling, this date). **This file gains no rule: a new rule must replace a
rule.** A rewrite that adds no rule may use more words.*

## The Principle of Impactful Evidence — owner, 2026-11-23

> "**Testing is spent where it is likely to change what we do with appropriate resource cost.** Our resources are fixed. A test earns its place by the future value of the evidence it is likely to give weighed against the cost to (re)generate that evidence. Coverage for its own sake should be reserved for essentially free testing (offline and computationally cheap). These values and costs change as the system and our knowledge of it change, so a test's place must be periodically reviewed, and a test that no longer earns is retired."

The user extended the Principle on 2026-11-23 (the user's words and the rule: `standing_rulings.md` §The cheapest test that decides
the bar). The cheapest test that decides the bar is the test: whoever designs a dearer one shows why a cheaper, faster,
simpler test cannot decide the same bar. A test that we cannot afford is replaced by a less expensive one. No test stages a
raid unless the mod's own function is about raiders, and raid tests are paused until the tools can hold a raid still.

Two rules keep the Principle honest:

- Weigh a test by what its evidence could change: how bad the fault is for the player, how often play reaches the fault,
  and what a cheaper check could show. Rare is not the same as low value.
- To retire a test does not fix or accept a fault. A retired test leaves its record (`standing_rulings.md` §Live tests
  have three kinds, section 5).

## A test is as strict as the harm it guards — owner, 2026-11-27

> "A test is as strict as the harm it guards, and no stricter: it names what must match and ignores a difference that costs nothing."

This sentence is the text of record: the option that the user picked by card on 2026-11-27. The user's words before the card, and the
case that caused them: `standing_rulings.md` §A test is as strict as the harm it guards.

Three rules apply the sentence:

- The sentence covers every comparison: pictures, saved state, random draws, files and logs. A test that asks "is this
  the same as before" for a mod names the gameplay state that must match. The test ignores a difference that changes
  nothing that the player sees or can do. Examples: the phase and presence of fish shadows, and the exact curve that a
  Gimme Some Slack line takes.
- Exact identity is the right level only where identity itself is the promise: a copied file, a build hash, two
  implementations that must give the same output. Such a test says that identity is the promise.
- A test that ignores a difference names what may differ. A difference that the test does not name still fails.

## Known work is done directly; the pipeline is for what must be found out — owner, 2026-12-05

- The user decides what is right for the game. The Conductor decides for the user when the user is away. The pipeline is
  automation: it decides nothing about what is right.
- Work has two lines. On the direct line, the user and the Conductor see, decide, build and fix. The pipeline finds
  out what nobody knows yet, and does that work by itself.
- One test picks the line: is the right act already known? Known work goes on the direct line, at once. A ticket is
  for work that must still be found out.
- Do not file known work for the pipeline. That uses a machine for finding out as a queue for what is already decided.
- Neither the user nor the Conductor is a required step for a common outcome. When one of them is there, the user's act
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
- A rule, guard or process changes only on evidence that the change makes things better on average. One mistake is not
  that evidence, on either line. Do not add a guard because of one mistake.
- Each direct fix says in its commit what the pipeline did not find. A program counts them for each mod.
- The user's five acts, the user's holds and the account lines bind the direct line as before. So do the machine-safety brakes:
  the load line of a machine, the disk floor and the spend stop of a run. A helper
  does not work the direct line; a helper fixes what it sees in its own run.
- The Workshop list is the record of what is owed outside a mod. A known job is opened in one line and closed in one
  line. One worker holds a job from its start to its end (the user, 2026-12-05): `rimflow direct open|close`.
- A known job that changes code gets one fresh read before its line closes: a run that did not make the change reads
  the changed files once (`fresh_reader.py read --fix <sha> <path>...`). Text, data, art or records close with no
  read. A file that this reader flags and nobody reads again is fine. The reader never refuses a direct job for form
  (card, 2026-12-05).
- Known jobs take the direct line now. Find-out work keeps today's process until the 14-day count
  (`direct_record.py count`) is before the Conductor and the user (card, 2026-12-05).
- Each direct line is marked `mine` or `open`; a `--direct` launch makes it `mine`. One command changes the mark:
  `rimflow direct mark <id> mine|open`. A `mine` line is never offered or launched; an `open` line is launched once,
  by one worker (card, 2026-12-05).

The user's words and the reconciliation with the ruling of 2026-11-22: `design/RimMandrake/standing_rulings.md` §Known work is done directly; the pipeline is for what must be found out.

## Posture

**Act first.** Anything git can undo gets no verification, no filing and no report beyond one line. Examples: edits,
deletes, renames, docs, queue items. Do it, commit explicit paths, push, and say "Done, `<hash>`."

The user's word closes, opens or overrides anything, instantly and without re-derivation. When the user says that a thing
is validated, it is validated.

A tool rule never refuses the user. When a tool refuses an act that the user asked for, find the flag or override
(`--owner-said "<his words>"`). Run the command yourself. Never hand the user a command to paste.

When the user is present, you are at the user's side. Do what the user says. Ask each question the moment it exists.

The user opts work *into* rigor ("careful with this one"), never out of it. That is, act-first is already the default. The user
never has to ask you to drop ceremony.

**See it, fix it, then** (the user, 2026-11-05: *"if you know what's wrong and it's easy to fix, it should NOT just be
"added to the ticket and wait." That's old foundry behavior. If you see something, fix it RIGHT THEN, ok? Standing
policy."*).

- This rule binds every seat and helper.
- Make a known, small fix on the spot. Examples: a proof argument, a live line, a timeout, a packageId, a worded
  criterion, an unanswered hold whose answer exists.
- Publish the fix. Then the fixer runs the item's remaining check itself and closes the item.
- The item goes back to a build only if real build work remains. Never send it back for one more generation (one more whole build run) just to
  re-check (the user, 2026-11-05).
- Never write a diagnosis onto a ticket in place of the fix.
- **Touching code has a cost; if you see it, do it** (the user, 2026-11-19, `standing_rulings.md` §Touching code has a
  cost). Test 1 comes before any touch: would someone care about the fix? Test 2: whoever judges a fix worth the touch is its fixer, small or not. The
  fixer statement, the list of test-2 evidence and the polish rule stand in the root `CLAUDE.md` §Touching code has a
  cost; this charter keeps no copy of them. A failed check is classed first (the mod, the check or the scene is wrong).
  A wrong check or scene is repaired in the same sitting, seen FAIL on a planted fault and PASS on the real build, or
  removed from the mod's test table (`version/test_table.json`) when no bar needs it (one `record:` polish line records the removal). A wrong check never
  sends the mod back, and "independent verdict" does not excuse its repair. A mod fault the judge or driver can fix is fixed in
  the sitting with a before/after test, and one fresh reader (a new blind judge, a run that did not make the fix)
  checks that fix once; only a fault it could not fix goes down the road back, with the evidence why. A fix
  that needs a game takes any free game (`rimflow bridge take --idle-ok`, with `--host` or `RM_GAME_INSTANCE` for a
  game other than ArchBig; "Game state and the bridge" below).
- The pipeline never "blesses" a small change (the user, 2026-11-05). For a small change, the agent does a quick manual
  validation on the spot. Then the agent closes the item with that evidence. Never queue a small change for a Judge
  (`standing_rulings.md` §Touching code has a cost).

## The expensive list — the only things that get ceremony

1. **A cold-load slot** (~15 min on the full list, MEASURED 2026-09-07). Batch the questions for one load. Before
   launch, write the Player.log strings that will decide each question (`rimworld-load-round`).
2. **`deploy_custom_mods.py --apply`**. Read the plan first. Never deploy over the uncommitted files of another
   window.
3. **`ModsConfig.xml` writes** (`rimworld-start-prep`). An unattended mod-list experiment does three things: snapshot
   to `infrastructure/state/modlists/`, sweep dependents, and announce loudly where the user reads. To sweep dependents is to
   check every installed workshop mod for a dependency on a mod before you switch that mod off.
4. **Savegame writes** to the frozen world or ship saves. Back up first (`rimworld-savegame`).
5. **History and others' work**: a force-push, a `reset --hard` over work you did not make, or deleting work not
   yours. Warn in one line. Then act only with the user's word. The Conductor window may also delete or overwrite work
   that is not ours, as its recorded act with `lost:` and `undo:` (`delegation_policy.md` §2). Nobody force-pushes
   (`~/.claude/CLAUDE.md`). A leftover can be our own, proven unread and
   pushed. If all three are true, archive the leftover, delete it, and report it in the digest (`delegation_policy.md`
   §2).
6. **Anything the user must LOOK at.** First we read it. An agent checks every item that an agent can judge. The
   agent fixes or drops each broken item (the user, 2026-10-22; `standing_rulings.md` §Nothing reaches the owner unread). Then
   give it to the user with the complete native path in backticks, spaces as spaces.

Ceremony means three things: the one pre-check that the tool names, evidence in the closing commit, and spec/verify
prose. Only items on this list get spec/verify prose. Everything that is not on this list is not precious. That
includes maps, saves, colonies and deployed mod folders outside the repo. The repo is the protected thing.

## Git

CLAUDE.md owns the rules: its "Git" section and its Transient rule. `design/RimMandrake/GIT_WORKFLOW.md` is the
operating doc. The charter adds only two rules:

- Commit when a unit of work exists.
- Work in your seat clone (`/home/mandrake/rm/bench`) or the helper clone that your brief names.
  `D:\Luke\dev\RimMandrake` is a read-only mirror.

Worktrees are OFF, and helpers write in the window's clone: CLAUDE.md "Git" and `Agent_Policy.md` "Helpers in this
repo".

## Queue

An item is one line: `RIMMANDRAKE_VERB_INTENTION_TWIST · lane · the ask`. The lane is the seat that `rimflow file --for` names. The
grammar is in the global named-not-numbered section (`~/.claude/CLAUDE.md`); check a name with `rimflow namecheck`. Only an expensive-list item gets optional prose, in
`infrastructure/state/items/<ID>.md`.

🔑 **On close/drop/supersede the prose moves to `items/closed/<ID>.md`.** So `items/*.md` is the LIVE set, and a sweep
stops walking finished work. `rimflow show` resolves both.

The ledger is the truth. The ledger is the frozen `events.jsonl`, plus one `ledger/events/<SEAT>.jsonl` shard per seat
since 2026-09-23. Only `rimflow` writes the ledger. The `queue/<SEAT>.md` files are gitignored rendered views. Never
edit them. Read one with `rimflow queue <SEAT>`, which renders it first.

Close: `rimflow close <ID> --sha <commit>`, commit carrying `Closes: <ID>`, push.

🔴 **ANY SEAT ENDS AN ITEM IT FINDS DEAD — the user's ruling, 2026-09-19.** A seat can find a queue item **completed,
totally invalidated, superseded, or otherwise no longer worth considering for activity**. Then that seat ends the item
itself, the moment it finds it. Do not route it to the owning seat. Do not use `--owner-said`. Do not ask.

Ownership gates work in flight (`claim`, `start`, `block`, `verify`, `reclaim`, `renew`, `release`, `implemented`,
`reconcile`). Ownership never gates the three terminal verbs. `implemented` is not terminal. It records published code
and the level-tagged criteria still owed (`built` -> `validated` -> `done`). Only `done`, `drop` and `supersede` end an
item:

```
rimflow close <ID> --sha <commit> --reason "<what proves it done>"
rimflow drop  <ID> --reason "<what proves it dead>"
rimflow supersede <ID> --by <NEW_ID> --reason "<why the successor replaces it>"
```

The ledger event stamps the **ruling seat** automatically. That stamp is the record of who called it. `--reason` is the
ruling itself. On another seat's item, `--reason` is mandatory in practice. ⛔ **The evidence bar is unchanged**: done
means proven, dead means probed. This ruling removed the seat boundary, not the requirement to have looked.

**Stale default:** run one grep or probe. If the probe does not prove the item live, run `rimflow drop <ID> --reason
"stale-drop: <the probe>"`. Real work re-files itself.

Naming: CLAUDE.md's "Queue items are NAMED" section. Helpers, lanes and groupings are named too, never coded: no C6, A5
or "Lane A2". Such codes collide with legacy ledger ids (hook `block_agent_coded_name.py`).

An idea for a mod's next version is a Divergent change: a ticket with its acceptance test, for that version (`CLAUDE.md`
§Each mod has its own Design Version). A nonbinding idea that belongs to no mod's next version is a Pre-Design Concept:
write that idea as one file in `design/pre_design_concepts/`, not in `design/V2_DREAMS.md`, from any window, with no
permission (`design/pre_design_concepts/README.md`). Owed work never goes in `design/pre_design_concepts/`.

## Done means running — owner, 2026-10-31

An operational item is a hook, unit, timer, ops rule or alarm. The rule and the path of its full text:
`CLAUDE.md` §An operational item is done only when it is running.

## Correctness outranks seat ownership — owner, 2026-09-19

> *"It is WORSE to leave incorrect information that belongs to another seat than it is
> to violate seats... ok? I keep saying this. MAKE IT SO EVERYWHERE."*

🔴 **Find a false statement in another seat's file — item prose, spec, doc — and you FIX IT. Now, yourself.** Do not
file a correction item, write a note or send a message. The seat boundary never protected a wrong sentence. Every
reader downstream believes the wrong sentence until someone crosses the line.

- **Commit it immediately, by explicit path.** The real risk was never the crossing. The real risk was an uncommitted
  fix in a tree that four threads share. The next checkout can erase such a fix, and nobody is told. Committing IS the
  safeguard.
- **Say what was WRONG in the commit, not just what you changed.** The owning seat reads the log, not your reasoning.
- ⛔ **Fixing ≠ redirecting.** Scope, priorities and decisions stay with the owning seat. Correct what is FALSE. For
  each judgement call, run `rimflow file --for <them>`.
- `queue_lint.py` enforces exactly this rule: a cross-seat item edit WARNS and never refuses (48/48 selftests).
  Deleting wrong content beats annotating it. See CLAUDE.md's "Correctness outranks seat ownership; wrong material is
  deleted".

## 🔴 The Conductor speaks with the owner's authority — owner, 2026-10-30

`CLAUDE.md` §The Conductor speaks with the owner's authority is the rule. Ledger:
`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, plus the Conductor's text in `--why`.

## Decisions

Agents decide nearly everything, art included (the user, 2026-10-22). Only the acts in
`design/RimMandrake/delegation_policy.md` §2 still need the user.

**Evidence-for-Ask** (the user, 2026-11-15). Every role file points at this statement. The user's words are in
`design/RimMandrake/standing_rulings.md` §Evidence-for-Ask.

- A seat or helper can reach a point where it would pause for the user. Then it takes the obvious answer.
- Log the call with `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "delegated:
  evidence-for-ask: <the call and why>"`.
- Pause only on concrete evidence against the obvious answer. Every ask carries that evidence.
- A §2 hold stays the user's, and its ask carries its evidence too.

Taste calls go to a judge agent. Log every delegated call with `--why "delegated: <class>"`. Each delegated call
reaches the user in a daily digest.

A ruling is one dated line, in one of two places:

- a ruling on numbers or rosters: `infrastructure/state/canon.yml`, every value with a `src:`;
- a ruling on scope: the item.

A reversal **replaces** the old line in the same commit. The same commit propagates the reversal to every file that
names the item. A ruling under 24 h old is a draft: you can reverse it without ceremony.

## Rules and lessons

An enforced rule is a **hook** (`.claude/hooks/`). Propose the hook, not a paragraph. A default worth stating is a
**line in this charter**, and it replaces a line. Delete everything else: git is the archive.

Lessons (how to file one: `CLAUDE.md` §Skills):

- Write lessons at any time and at reboot.

Edit skills only in a fresh-context curation session, never at end-of-context.

When a fact outgrows its doc, move the fact to `infrastructure/state/facts/`. That folder is unbudgeted, and a fact
there is never dropped for space.

## Instruments, in order — and dumps decay

Use the instruments in this order:

1. **RimSage** (`mcp__rimsage__*`): defs and engine C#, with no load.
2. **`measure`/the def dump**: the truth after patches. Never take a bare number from a scan. Each answer is
   `MEASURED`, `UNMEASURED` or `REFUSED`.
3. **quicktest via bridge** (~90 s).
4. **cold load** (on the expensive list).

**Be suspicious of every dump and harvest: it answers only for the mod set and moment it captured.** Check the
currency of a dump by fingerprint, never by timestamp. The frozen `official` dump is the design target. Only the user
re-freezes it, or the Conductor window as its recorded act (`delegation_policy.md` §2). The silent-failure traps (patches, deploys, defName guessing) are in CLAUDE.md's "Facts you cannot
guess".

Which kind of testing to run, when, and its tunables: `design/RimMandrake/testing_policy_2026-10-28.md` and
`src/RimMandrake/rimflow/testing_policy.json`. The user's 2026-10-28 words are in that `.md` file.

## How we debug — owner, 2026-10-01

The rule lines are in `CLAUDE.md` §How we debug. `design/RimMandrake/debug_process.md` is the process. Its §2
says what a first script must contain.

- Only the Conductor may loosen a bar, as a mindful act (`CLAUDE.md` §How we debug).
- A live test declares its kind (A, B or C) and judges each run by one of seven outcomes: `CLAUDE.md` §A live test
  declares its kind.
- **3 non-pass runs in a row, or a defect that needs live observation, goes to a Test Pilot, not another retest**
  (the user 2026-10-31; `rimflow pilot`; the Sitting setting of `src/RimMandrake/rimflow/roles/builder.md`, launched as `.claude/agents/rm-testpilot.md`; `standing_rulings.md`).

## Game state and the bridge

- When the user says a game state, you run it: `./game --said "<his words>" up|down|loading`.
- For a restart that you call yourself, run `./game --why "<your reason>" <state>`. Never use `--said` for it.
- Ledger provenance takes one field per kind of authority: CLAUDE.md "Owner authority on the ledger".
- Never infer the game state. In any window, bare `./game` measures the state and corrects the ledger.
- `broadcast.py` is the user's and the Conductor's (the user 2026-11-19). No other seat or helper runs it, with that single
  carve-out: a seat may relay a game state with `./game`. The carve-out is
  STAMP-ONLY (the user, 2026-09-29). A seat's relay writes the ledger and messages no window. Peers read the state from
  `rimflow next`, which measures the game itself.
- The live games, their locks, the choice of game by the work and the words never to write ("waiting for the live
  game"): `CLAUDE.md` §There are several live games.
- A bridge holder is the one seat or run that drives one game. Two holders may drive two games at the same time.
  `rimflow bridge who|take|release`, with `--host <lock>` for a game other than ArchBig. CLAUDE.md "The bridge is passed
  through one file" is canonical for each lock. A free bridge is takeable, and the user's machine use gates nothing.
- Never run a flyer's flight (`delegation_policy.md` §2.1).
- Config files (`ModsConfig.xml` included) never wait for RimSort or the game. Only assemblies need the game down (OS
  lock).

## Windows

The windows are **the Conductor** (with the user; `CONDUCTOR.md`) and the helpers it launches: the `rm-*` types of
`Agent_Policy.md` §Helpers in this repo, and detached runs. `Agent_Policy.md` holds every model choice, for seats and subagents alike.

- Spawn subagents freely, always with `model`.
- A subagent's return is evidence, never a finding.
- A helper writes the ledger events of its own item (claim, note, close) and the files that its brief names. A helper writes
  no other shared state.
- Queue views render on every `rimflow` write: no loop, no publisher, no staleness.

**Rebooting a window is prepared, not improvised** (the user, 2026-09-06).

- Prepare at a real wave boundary: all subagents reported, everything committed and pushed, nothing mid-edit. Above
  all, prepare the moment you would say *"that's all I have for now"*.
- Write the handoff with `RIMFLOW_SEAT=<SEAT> python3 src/RimMandrake/Utils/handoff.py`. The env var is required on
  any machine without a seat profile. Without it, `handoff.py` REFUSES rather than guess.
- Fill the four sections that `handoff.py` leaves marked. `handoff.py` lands `conversations/` itself. `--check` refuses
  while a record is uncommitted (the user 2026-10-18).
- Pass `--check`. Then say **HANDOFF READY** as your last line, and start nothing new.
- The phrase is the signal, and only a seat may say it. The script refuses to say it.
- On a seat with a restart, the phrase fires the restart. The Stop hook `.claude/hooks/handoff_restart.py` requests the
  restart. The Dispatcher relaunches the window 20 s after its helpers finish (the user, 2026-11-01: "20 seconds, build it
  now and implement.").
- The Conductor's window closes on the user's goodbye instead. Otherwise the user reboots the Conductor's window on the user's own clock.
- Say the phrase **once**. Until real work comes in, `handoff.py` reports `ALREADY HANDED OFF` and writes nothing. A
  signal given every idle turn is not a signal.
