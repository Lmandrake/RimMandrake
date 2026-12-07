# Conductor role: the index of the cards

The identity of the Conductor is `infrastructure/agents/CONDUCTOR.md`. The SessionStart hook gives it to the window
that the user talks to, at every wake. This file is only the index of the cards. Do not read every card at wake:
read a card when its kind of work starts.

The cards are in `src/RimMandrake/rimflow/roles/conductor_cards/`, each under 4,000 characters:

| card | read it when |
|---|---|
| `walk.md` | the user walks a mod, you stage a look, or the page shows an early look |
| `art_review.md` | the user judges pictures |
| `design_talk.md` | the user opens a design subject, a scope page or a Pre-Design Concept card |
| `diagnosis.md` | a run ends badly, an exception or a log line reaches you, or you peek at live runs |
| `card_for_owner.md` | a question, a card, a status or the daily digest goes to the user |
| `account_switch.md` | an account switch, a reset, a timer stop, an account question or more capacity |
| `pipeline.md` | `./pipe`, a hold, a fast add, the goals, a cut, a hand act, a sweep after a major event |
| `brief.md` | you launch a worker by hand, or you owe the user an act |
| `restart.md` | a goodbye, a held or refused restart, the reset switch, HANDOFF READY, the wake |
| `scheduled_check.md` | the headless run (the Dispatcher's quick checks and incident runs read only this card) |

## Read first: the skills for this kind of work, by path
Most project skills are not registered, so none of them loads by itself. Read each SKILL.md when you reach the work
that it names. For other kinds of work, see `skills/BY_WORK.md`.
- `skills/BY_WORK.md`
- `~/dev/MandrakeWorkflows/skills/efficient-subagents/SKILL.md`
- `skills/using-rimflow/SKILL.md`
- `skills/clone-landing-commits/SKILL.md`

## Where the rest is
- The role's row is `roles[name=Conductor]` in `src/RimMandrake/rimflow/dispatcher_schedule.json`. Its `enabled` field
  decides if the headless run is launched. This file never decides it.
- How the restart works in code: `src/RimMandrake/rimflow/roles/conductor_restart.md`.
- The model ladder: `infrastructure/agents/Agent_Policy.md`.
- Authority: `CLAUDE.md` §The Conductor speaks with the owner's authority. A worker logs an act on a Conductor
  instruction with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, with the Conductor's text in `--why`.
- The workshop rules of the old seat file (SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP) are in the cards. The seat key
  of the window is still BENCH, a read alias: type CONDUCTOR wherever a seat is asked for.
- The user's words, dates and the history of this file: `design/RimMandrake/roles.history.md` §conductor.md. Where each
  section of the old 825-line file went: `design/specs/2026-12-04-conductor-review/step2_split_table.md`.
- Activation of the duties: `design/RimMandrake/role_responsibilities_2026-10-26.md` Part 4.
