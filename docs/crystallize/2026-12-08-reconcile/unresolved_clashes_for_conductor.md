# Unresolved clashes for the Conductor (no newer side in `clashes.jsonl` and no user ruling)

Per ticket `RIMMANDRAKE_SETTLE_DOC_CLASHES_MOVE_AUTHORITY_TO_DELEGATION` (part 1 of 4, superseding `RIMMANDRAKE_RECONCILE_GUIDING_DOCUMENTS_ONE_HOME_PER_RULE`), Part 1 settled the non-pipeline clash situations where `clashes.jsonl` dates, code fact, `proposal.md` no-card proofs, or the user's eight answers pick a winner. The eight clash items below have no newer side in `clashes.jsonl` and no user answer; no winner was picked, and both texts remain in place in the guiding documents and are preserved below for the Conductor's ruling.

## 1. Evidence bar for pausing to ask the user outside the six acts (Clash 03, Row 3b)
- **Side A (`design/RimMandrake/standing_rulings.md:3311`, consolidated into `design/RimMandrake/delegation_policy.md` §1 and `CLAUDE.md` §Only six acts stay with the user, date `unknown`):**
  > A question reaches the user only with evidence that the user is required. The evidence is that the user's insight, ability, knowledge or judgment would give a better answer than the Conductor's. A wish to share the responsibility is not evidence. The user's six acts and the user's holds still wait for the user.
- **Side B (`CLAUDE.md:189`, and `design/RimMandrake/delegation_policy.md` §1, date `unknown`):**
  > Pause only with concrete evidence against the obvious answer. Put that evidence in the question.

## 2. Where an idea for the next version of an existing mod is written (Clash 10)
- **Side A (`infrastructure/agents/CHARTER.md:110`, date `unknown`):**
  > File an idea for a mod's next version as a Divergentᴸ change: a ticketᴸ with its acceptance test, for that version (`CLAUDE.md` §Each mod has its own Design Version).
- **Side B (`design/RimMandrake/standing_rulings.md:2611`, date `2026-11-26`):**
  > A capability for a mod that exists does not go in the store. Such a capability goes on the mod's next-version list (`design/concepts/<Mod>/version/next_version/README.md`).

## 3. One-line fix to pipeline code with no boundary page (Clash 11)
- **Side A (`design/RimMandrake/standing_rulings.md:2772`, date `2026-11-18`):**
  > Pipeline machinery owes a page when the machinery is new. Pipeline machinery also owes a page when a change adds a state, an input form, a read of the outside world, or a verb that kills, deletes, locks or launches. A one-line fix owes none. An existing component gets its page when it is next extended, never in a sweep.
- **Side B (`CLAUDE.md:829`, date `unknown`):**
  > Code with no page reads NO PAGE, not DIRTY, and gets its page when someone next changes it, or when it is on a mod's next-step path. Do not write pages for untouched code.

## 4. Human-approved creature placement vs Conductor overturning a ruling (Clash 14)
- **Side A (`design/RimMandrake/biome_rulings.md:57`, date `unknown`):**
  > A rule derived in-session never overturns a placement that a human already approved.
- **Side B (`design/RimMandrake/delegation_policy.md:48`, date `2026-11-23`):**
  > Among the rest, the Conductor does these acts: ... overturn a ruling ...

## 5. Conductor stays conversational vs foreground `fresh_reader.py read` wait (Clash 16, Row 16b)
- **Side A (`infrastructure/agents/Agent_Policy.md:104`, date `2026-11-07`):**
  > The Conductor stays conversational. Never block the user's window on long foreground waits (sleep/until loops, multi-minute checks). Never chain hidden steps. Push waits to the background. Answer the user in plain words first.
- **Side B (`CLAUDE.md:821`, date `unknown`):**
  > Before a run that fixes code ends, one fresh reader who did not make the fix reads the fixed file once. Run `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`, which runs the read, waits for its sealed result, and can run longer than the 10-minute limit of a tool call, so start it with a longer limit. A fix that already has the sealed verdict of a `judge_beside.py` look needs no second read. If the fresh reader finds nothing significant, the review is over.

## 6. Design work that is not a commissioned formal pass (Clash 19)
- **Side A (`CLAUDE.md:42`, date `2026-12-06`):**
  > Send design work to the Designerᴸ (`src/RimMandrake/rimflow/roles/designer.md`).
- **Side B (`infrastructure/agents/Agent_Policy.md:17`, date `unknown`):**
  > Send other design work to an **Opus** helper or a **Fable** helper. The Conductor keeps the conclusion.

## 7. Spawning only `rm-*` definitions vs naming `Explore` on `Agent` calls (Clash 20)
- **Side A (`infrastructure/agents/Agent_Policy.md:79`, date `2026-11-07`):**
  > Spawn only the `rm-*` definitions in `.claude/agents/`. Pick the type by its use:
- **Side B (`infrastructure/agents/Agent_Policy.md:116`, date `2026-11-07`):**
  > Pass `model` on every `Agent` call, every time. This includes a named agent type such as `Explore`. `block_agent_without_model.py` refuses a call without `model`.

## 8. Fable 5.2 "never a rerun" vs ladder step to Fable for a stuck worker (Clash 22)
- **Side A (`infrastructure/agents/Agent_Policy.md:50`, date `unknown`):**
  > | **Fable 5.2** | `fable` | **The Conductor's window.** One agent finishing a whole mod against its checklist. Design from a blank page. A helper only for design work or for an extremely difficult problem. Never a fan-out helper, a rerun, a fleet worker or a game-waiter. Every run has a hard dollar budget, enforced from outside by `spend_watchdog.py`. Never use `--max-budget-usd`. Tell no agent its spend. **Exception, the Test Pilot (`rm-testpilot`): Fable 5.2,** although a sitting waits on a live game. |
- **Side B (`infrastructure/agents/Agent_Policy.md:63`, date `unknown`):**
  > A hard Fable run starts at high: the ladder's step to Fable 5.2, a Test Pilot sitting (`rm-testpilot`) and a Fable Rescue (`detached_helper.py launch --effort high`).
