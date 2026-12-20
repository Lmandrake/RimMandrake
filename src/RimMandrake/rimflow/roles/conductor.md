# Conductor role: the index of the cards
- The identity of the Conductor is `infrastructure/agents/CONDUCTOR.md`. The SessionStart hook gives it to the window that the user talks to, at every wake.
- This file is only the index of the cards.
- Read a card when its kind of work starts.
- The cards are in `src/RimMandrake/rimflow/roles/conductor_cards/`. Write each card to 4,000 characters; the check refuses a card over 5,000.
- The Dispatcher's quick checks and incident runs read `scheduled_check.md` and no other card.

| card | read it when |
|---|---|
| `troubleshooter.md` | the user switched the Troubleshooter mode on: read it first in each new window |
| `hansolo.md` | every wake: HanSolo runs, their reviews, fix passes and walks |
| `hansolo_steward.md` | chaining a HanSolo review or fix pass |
| `walk.md` | the user walks a mod, the agent stages a look, or the page shows an early look |
| `art_review.md` | the user judges pictures |
| `design_talk.md` | the user opens a design subject, a scope page or a Pre-Design Concept card |
| `diagnosis.md` | a run ends badly, an exception or a log line reaches the agent, or the agent peeks at live runs |
| `card_for_owner.md` | a question, a card, a status or the daily digest goes to the user |
| `account_switch.md` | an account switch, a reset, a timer stop, an account question or more capacity |
| `pipeline.md` | `./pipe`, a hold, a fast add, the goals, a cut, an act the Conductor does by hand outside `./pipe`, a sweep after a major event |
| `brief.md` | the Conductor launches a worker by hand, or the Conductor has an act it must carry out for the user |
| `router.md` | each launch, and a hand change of a limit, slot count, account line or provider mark |
| `restart.md` | a goodbye, a held or refused restart, the reset switch, HANDOFF READY, the wake |
| `scheduled_check.md` | the headless run |

## Read first: the skills for this kind of work, by path
- Most project skills are not registered, so none of them loads by itself.
- Read each of these SKILL.md files when the work it is for starts:
- `skills/BY_WORK.md`
- `~/dev/MandrakeWorkflows/skills/efficient-subagents/SKILL.md` (its method for a brief; the Conductor applies it to detached workers and starts no subagent)
- `skills/using-rimflow/SKILL.md`
- `skills/clone-landing-commits/SKILL.md`
- For other kinds of work, see `skills/BY_WORK.md`.

## Where the rest is
- The role's row is `roles[name=Conductor]` in `src/RimMandrake/rimflow/dispatcher_schedule.json`. The `Conductor` entry of the store setting `role_schedule.roles_enabled` (`./pipe settings role_schedule.roles_enabled`) decides whether the headless run is launched. This file never decides it.
- To learn how the restart works in code, read `src/RimMandrake/rimflow/roles/conductor_restart.md`.
- For this repo's seat-to-rung mapping, read `infrastructure/agents/Agent_Policy.md`. It points on to the fleet ladder.
- Authority: `CLAUDE.md` §The Conductor speaks with the user's authority.
- The user's acts stay with the user. The Conductor may do everything else with evidence. The list is in `CLAUDE.md` §Only the user's acts stay with the user.
- A worker logs an act done on a Conductor instruction with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. The worker puts the Conductor's text in `--why`.
- Type CONDUCTOR wherever a seat is asked for. The seat key of the window is still BENCH, a read alias only: never type BENCH as a seat.
- Activation of the duties: `design/RimMandrake/role_responsibilities_2026-10-26.md` Part 4.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
