# Unresolved clashes for the Conductor (no newer side in `clashes.jsonl` and no user ruling)

**State: all eight are ruled (2026-12-09).** The run on `RIMMANDRAKE_REVISIT_GUIDING_DOCS_CRYSTALLIZATION_AFTER_RESET` took the obvious answer for each under Evidence-for-Ask (`--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME`): none is one of the user's six acts or a looser bar. The rulings and their evidence are in §Rulings at the end; the texts below are the two sides as they stood before the rulings. `check_clashes.py` reads `RULED_ROWS` for the text each ruling wrote.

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

## Rulings

- **Row 26, Clash 03 (evidence bar for an ask): one merged rule.** Side B is the Evidence-for-Ask ruling (the user, 2026-11-15: "Conductor must have evidence why it does not select the obvious answer before it pauses for the human"); Side A carries the user's later word (2026-12-07, `RIMMANDRAKE_ENACT_CONDUCTOR_ADVANCES_PAST_GATES_LATER_PHASE_NEVER_HOLDS`: "You need evidence that I can do much better than you"). The two are one bar seen from two sides, so `CLAUDE.md` and `delegation_policy.md` §1 now state one rule: pause only with concrete evidence against the obvious answer that shows the user would answer much better than the Conductor.
- **Row 24, Clash 10 (where a next-version idea goes): Side B wins.** A mod keeps its own open work in its folder (`CLAUDE.md` §Mods keep their own state), and `CLAUDE.md` §A fast add already sends an idea for a passed version to the mod's next-version list. `CHARTER.md` now puts the idea on that list, as a Divergent change with its acceptance test.
- **Row 25, Clash 11 (a one-line fix to pipeline code with no page): Side A wins.** `standing_rulings.md` §A boundary page before pipeline code is the specific rule (a page is owed for new machinery or an extension; a one-line fix owes none); the root line in `CLAUDE.md` said "next changes it", which a one-line fix would trip. `CLAUDE.md` now says "next extends it" and names the one-line fix.
- **Row 32, Clash 14 (a placement a human approved): both stand, scoped.** A rule that a session derives never moves an approved placement; the Conductor may, as a recorded act with evidence (`delegation_policy.md` §2, which lets the Conductor overturn a ruling; a placement is not one of the six acts). `biome_rulings.md` now says so.
- **Row 41, Clash 19 (design work that is not a formal pass): Side B wins.** `Agent_Policy.md` holds the user's split (the Designer does the formal pass of commissioned work; other design work goes to an Opus or Fable helper); the `CLAUDE.md` line was a summary that dropped the split. `CLAUDE.md` now names the formal pass and points at `Agent_Policy.md` for the rest.
- **Row 42, Clash 20 (spawning `Explore`): the code decides.** `.claude/hooks/block_unbounded_agent.py` refuses `general-purpose`, `claude`, a fork and an omitted type, and allows `rm-*` and the read-only built-ins; `block_agent_without_model.py` gates `Explore` for a model. `Agent_Policy.md` now says the read-only built-ins may do read-only lookups.
- **Row 44, Clash 22 (Fable never a rerun vs the ladder's step to Fable): both stand, scoped.** `left_open_continue.ladder_step` steps a stuck worker up to Fable 5.2 as a fresh run at high effort, the top rung; that is an escalation, not a rerun of the same job on the same model. The Fable row now says so.
- **Row 48, Clash 16 (the Conductor stays conversational vs a foreground fresh read): both stand, scoped.** The foreground wait in `CLAUDE.md` binds a launched run; the Conductor window starts each long wait (a fresh read, a `./publish`) in the background. `Agent_Policy.md` now says so.
