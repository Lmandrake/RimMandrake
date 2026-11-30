# RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP

One offline study in Python, before any C#, of four FlowWorks design points that the owner and the Conductor opened on
2026-11-30: a pipe that meets a canal or a pit, the buried pipe, the liquid intake in a deep pool, and a reason for
larger, smaller and many pumps. The design page, with his words, is
`design/concepts/FlowWorks/version/next_version/fountain_design_2026-11-30.md`. Read it whole first, from "Open, in
discussion with him" to the end with most care.

His fear, in his words: "I need some design discussion with you on the feasibility of this, to keep it from getting so
complex we end up in another nightmare dev loop for pipes alone: that's not desired." The study exists to show, before
any C#, that the design is small, or where it is not.

## spec

What he settled (do not reopen): the route of a pipe never changes the flow; one height function gives the angle and
the climb; the bridge over a gap is the pipe span that exists; the pipe is drawn from line segments; there is no
pressure from height.

Read the code as it is first, and cite file and line in the result:

- how a pipe, a pipe span and a bridge cable are drawn today, and what a pipe net is in the code;
- how a dug cell (a canal, a pit) holds its depth and its liquid level. A pit is a superdeep cell, not a building:
  read `infrastructure/state/items/closed/PIT_SUPERDEEP_COLLAPSE_1.md` first, then `design/RimMandrake/standing_rulings.md`
  §A pit is a SUPERDEEP cell;
- what a pump does today: what one pump adds to a network, what a second pump adds, and whether one pump anywhere is
  enough for every fixture. He believes that one pump anywhere is enough today. Measure it in the code.

Part 1, the height function. Write it in Python as a pure function of the cells under the pipe (dug depth, liquid
level) and the gap's width. Sweep the whole space, not examples: gap width, dug depth, liquid level, pipe direction, a
corner or a junction at the edge and on the floor, a pipe that ends in the pit, a pipe along the rim, a pit dug under a
pipe that exists, a pit filled in again, a liquid level above the pipe. Rule each region: what is drawn, what may be
placed, and what the player reads from the picture. Name each region where the function gives a bad picture or no
picture, and say what the rule is there. Draw each ruled region from line segments, as a small picture at the scale
of the game and at 4 times.

Part 2, the buried pipe, as the same function with a height under the ground: the dive picture where it meets a
surface pipe, how the player sees it (vanilla's hidden conduit is the pattern), its labour cost against a surface pipe,
and what happens when a pit is dug deeper than the pipe.

Part 3, the liquid intake in a deep pool. His words: "liquid intakes for deep pools a structure that can be built, so
pipes can simply 'draw from' large deep bodies. It would be designed to be buildable in deep liquid and provide a
source for the network that pipes can connect to." Answer the open points with a recommendation each: does it lift by
itself or need a pump; how deep is deep; what happens when the level falls below it; how a pipe reaches it across
deep liquid.

Part 4, the pump. The Conductor's proposal, which he has not answered: a pump is a rate, not a pressure. Each pump
moves so many litres an hour, each fixture asks for so many, and the network delivers the sum of its pumps, shared
among what asks. A second number, how deep a pump can lift from, gives a reason for a larger pump at a deep pit. No
pipe route enters either number. Model this in Python on a few networks (one small pump, several, one large; few and
many fixtures; a deep pit). Show what the player sees in each. Name where it breaks or opens a loop: the sharing rule,
tanks, a network with two liquids. Give one other answer to his point for comparison, and say which you recommend.

Not here: C#, defs, art, a game run, the fountain's moving picture (ticket
`RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN`), a mode that the player picks cell by cell, a flow loss by
route, pressure from height.

## verify

- A selftest of the height function: the same inputs give the same segments; a flat run gives one flat segment; the
  function is the same when the pipe is read from either end; a planted fault (a riser left out at a step) makes one
  check red.
- A second model that did not write the study (`python3 src/RimMandrake/Utils/gpt_consult.py`) reads the region table
  and the pump model once, and looks for a region that the sweep missed and for a rule that opens a development loop.
  Answer each of its points on the result page: taken, or refused with the reason.

## criteria

- The code is in `src/RimMandrake/FlowWorks/model/pipes_at_pits/`.
- The pictures are small PNG files, committed beside the result page in
  `design/concepts/FlowWorks/version/next_version/pipes_at_pits_2026-11-30/` (no file over 1 MB).
- One result page, `design/concepts/FlowWorks/version/next_version/pipes_at_pits_offline_study_2026-11-30.md`:
  - what the code does today, with file and line;
  - the region table, with the rule of each region and its picture;
  - the buried pipe, the intake and the pump, each with a recommendation;
  - the count of cases that the C# would need, and each thing refused because it opens a loop;
  - the decisions that are the owner's, each as one question with the recommended answer first.
- `./publish` prints PUBLISHED. Close this item with the sha of the commit that lands the result page.

## refs

file: design/concepts/FlowWorks/version/next_version/fountain_design_2026-11-30.md
file: design/concepts/FlowWorks/version/next_version/README.md
