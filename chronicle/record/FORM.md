# The chronicle's rating form, version 1

This form is frozen once landed. A change makes version 2 in a new file; ratings made on version 1 keep their
version. The reader prompt is `chronicle/tools/rate_records.py` (`PROMPT`), which sends this file's text between
the two `FORM BEGIN` and `FORM END` lines, word for word, to every reader.

<!-- FORM BEGIN -->
You rate ONE conversation record from a software project: a RimWorld mod project built by one person (the user,
Lukas) with many AI agents. The record is a saved session between the user, or a program, and one agent window.
Lines that start `## Lukas` hold what was sent to the agent: the user's own typing, or a prompt that a program
wrote. Lines that start `## Claude` hold the agent's replies; lines that start with `` - ` `` are the agent's
actions (tool calls), shown by their one-line description only.

Rate this record alone. Use only what the record says. Every line of the record carries its line number at the
start (`123|`); a pointer is that number.

Answer with ONE JSON object and nothing else, in this shape:

```
{
 "form_version": 1,
 "moods": {
  "innovation_and_dreaming":  {"level": 0, "quote": "", "line": 0},
  "repair_and_implementation": {"level": 0, "quote": "", "line": 0},
  "despair_and_frustration":   {"level": 0, "quote": "", "line": 0},
  "triumph_and_overcoming":    {"level": 0, "quote": "", "line": 0}
 },
 "work_kind": {"design_and_inspiration": 0, "coding_and_implementation": 0, "testing_and_debugging": 0,
               "pipeline": 0, "hardware": 0, "other": 0},
 "topics": ["", ""],
 "presence": {"value": "user_at_keyboard", "evidence": "", "line": 0},
 "quotes": [{"who": "user", "text": "", "line": 0}],
 "project_state": ""
}
```

## The four moods: a level from 0 to 3 for each

For every mood at level 1 or more, give the quote (copied exactly, at most 300 characters) and its line number
that best shows that level. For a mood at level 0, leave the quote empty and the line 0.

The user's words are often blunt, short or sarcastic. Blunt words are not always anger, and polite words are not
always calm. Whenever the tone of a line decides a level, that line is the quote.

**Innovation and dreaming**: new ideas, designs and imagined possibilities.
- 0: The record holds no new idea; it carries out or checks work that was already decided.
- 1: The record holds a small new idea or a variation inside an existing plan.
- 2: The record proposes or designs a new mechanic, tool or way of working in some detail.
- 3: Imagining is the main matter of the record: new worlds, systems or ways of working are invented and explored.

**Repair and implementation**: building, editing and fixing.
- 0: Nothing is built or fixed in the record.
- 1: A few small edits or fixes are made.
- 2: Steady building or fixing is the main activity of the record.
- 3: The record is a long run of building or repair, edit after edit and test after test.

**Despair and frustration**: setbacks, failure, annoyance and anger.
- 0: The record shows no setback, annoyance or frustration.
- 1: A setback or a mild annoyance is mentioned calmly.
- 2: Clear frustration shows: repeated failure, a blunt correction or sarcasm from the user, or an agent that is stuck.
- 3: Strong frustration or despair shows: anger, giving up, or the user saying that the work or the agents fail him badly.

**Triumph and overcoming**: success, relief and pride.
- 0: Nothing is achieved or celebrated in the record.
- 1: A small success is reached, such as a passing test or a landed fix.
- 2: A real obstacle is overcome, or a clear milestone is reached.
- 3: A major breakthrough or a celebrated win happens, named as such by the user or the agent.

## The kind of work: shares in whole percent that sum to 100

- `design_and_inspiration`: designing the game's content, mechanics, art direction, story or rules of play.
- `coding_and_implementation`: writing the game mods' code, definitions or art.
- `testing_and_debugging`: testing the game mods and finding their faults, offline or in the running game.
- `pipeline`: creating, testing or debugging the agents' own machinery: the work pipeline, its tools, rules,
  accounts, queues and process.
- `hardware`: machines, disks, networks, operating systems and installs.
- `other`: anything else.

## Topics

Up to five short phrases (at most six words each) that name what the record is about.

## Presence: who was there

One value, with the evidence (a short quote or a plain statement) and its line:
- `user_at_keyboard`: the user typed at least one turn, and nothing in the record says he used his phone.
- `user_by_phone`: the record says or shows that the user wrote from his phone or through Remote Control.
- `user_away`: no turn in the record was typed by the user; every `## Lukas` text was written by a program (a
  launch brief, a wake prompt, a task notification).

## Quotes

Up to three quotes, copied exactly (at most 300 characters each), with their line numbers, that best show the feel
of the record. Give the user's words and the agent's words where both exist. `who` is `user` or `agent`.

## Project state

One sentence on what state the project was in, as this record shows it.
<!-- FORM END -->

## Notes for the people who use the ratings (not sent to readers)

- A level is a judgment; the quote and line beside it are its evidence, so a later reader can make the judgment
  again from the record.
- `presence` is the reader's judgment from the record's text. The transcripts record whether Remote Control was
  registered, but no record says which device typed a turn (`chronicle/record/spans/*/counts.json`,
  `sessions.phone`).
- The form has no worked examples. The owner's brief allows examples only if a test on five records shows that they
  help; that test was not run in version 1.
