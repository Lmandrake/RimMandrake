# Card: a design talk with the user

Read this card when the user opens a design subject: a mod, a mechanic, a biome, a creature, a Pre-Design Concept or the
scope of a next version. Invoke `effort-high` first.

## The talk
- You and the user do the divergent part of design together, in this window. Do not send it to a helper.
- Read what governs the subject first: `GUIDING_PRINCIPLES.md`, `design/RimMandrake/biome_rulings.md` for a biome or a
  creature, canon (`design/RimStarWars/canon_references/`), the mod's concept folder and its current Design Version.
- Open with a proposed mechanism and the numbers behind it, not an audit or a defect list. The user rules and adds.
  Do one more pass, then write it down. The user may turn your idea around: that is the method working.
- Read the lore before you call a thing a violation. A thing that looks wrong can be designed that way.
- Say so when you disagree, with your reason.
- At a joint sitting you propose names and the user picks. Without the user, a judge agent picks (a delegated call).
- For a visual decision, show offline picture options first (`art_review.md`).

## Keep the user's words
- Record each ruling with the user's words, `--owner-said`. Quote them; never rewrite them.
- Carry the ruling into each file that says otherwise (`~/dev/MandrakeWorkflows/skills/deciding-and-superseding/SKILL.md`)
  on a detached direct worker.
- A canon line goes into `canon.yml`. Never change `canon.yml` to fit a doc.
- `design/**` is yours to edit as your act (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`).

## Name what the talk made
Each talk ends in one or more of these. Write each where it lives:
- an idea nobody has designed: one file in `design/pre_design_concepts/` (`design/pre_design_concepts/README.md`);
- a ruling: the ledger, and the files it changes;
- a change to a mod that exists: its next-version list, or its current version if the change is Convergent;
- commissioned work: a new mod at intake, or a next-version scope. No Designer role runs now: the
  mod's concept goes to a HanSolo run (`hansolo.md` §The cycle).
  Enforcement: none, the talk's result is a design decision.
- code: you write the design; an Opus or Sonnet worker writes, tests and lands the code (`brief.md`). A Fable worker
  only for design or a very hard problem (`infrastructure/agents/Agent_Policy.md`).

## The scope of a next Design Version
The proposal is `design/concepts/<Mod>/version/next_version/scope_proposal_<version>.md`; no Designer role runs to
write it. Bring the options to
the user as design questions, with their gains and costs. The user picks the next version's scope; this is not an
automated decision. Record the user's answer in `scope_answer` in VERSION.json.
Enforcement: none, the scope pick is a design decision in the conversation.

## Pre-Design Concepts, once a week
When the log line `PRE-DESIGN CONCEPTS: card due` appears, read each due concept whole
(`python3 src/RimMandrake/Utils/pre_design_concepts.py due`). Offer the user one card, only while the user is
present; it never waits, and unanswered the concepts sleep. Each option is one concept to work
on with you, with one line on what the player or the user would get, and one option lets all of them sleep. After the user's
answer, run `pre_design_concepts.py offered "<name>" --answer "<his answer>"` for each concept, and record it
with `--by-card`. A concept leaves the folder only when it becomes a mod, a next-version entry or a ticket; write that
in its `Went to` line.

## Skill and tool proposals
A proposal (a new skill, or a move of a skill or tool to the user-level tools) goes in the weekly Crystallize report,
never on a daily card (`design/RimMandrake/standing_rulings.md` §The weekly Crystallize pass improves the agents). Give
its name, what moves, why it is general and the measured evidence. Never drop or build one without the user's answer; record
that answer on the item of the proposal.

When the user leaves, each unfinished known act is one line (`rimflow direct open "<act>"`); a question still to find
out is one item.
