# RIMMANDRAKE_MOVE_STEERING_NUMBERS_TO_STORE_BRIEFS_POINT_THERE

## spec

Numbers that steer pipeline behaviour sit in four homes: the control store, constants in code files, settings files beside the code, and sentences in the guiding documents and role pages. Some numbers have two or three values in different homes. Example: the context size at which a run hands over to a fresh session is 150k and 350k as constants in `left_open_continue.py`, 400k in `modledger.json`, and "about 150k" in prose.

The user's rule decides the home of each number. Ask of each number: will the user or the Conductor want to change it more often than a software version? If yes, the number lives in the control store (`control_settings.py` declares it), a change binds at the next launch, and each brief that needs the number points at the store so that the run reads the current value. If no, the number stays with its software version, as a parameter in code or as prose. By card, the user also ruled: only steering numbers move (technical constants such as lock retries and hang guards stay in code), and the user's own timing rules, such as the 20-minute away clock, live in the store like the rest.

The work, in this order:
1. Write the inventory: one row for each behaviour number in the guiding documents, the role pages, the pipeline spec and the pipeline code that passes or might pass the rule. Each row: the number, each home and value, yes or no by the rule, and the one reason. Land it as `design/specs/<date>-steering-numbers/inventory.md` with the boundary page.
2. Move the yes rows of the judge and loop group first (rounds, looks, the coverage judge's stops, launch retries), then the context hand-over group, then the rest. One declared setting for each number, with its danger and evidence beside it. The code reads the store. The declared default equals the live value.
3. Each brief and role page that states a moved number states no number: the launcher writes the live value into the brief at launch, or the page names the command that prints it. Never write a spend figure into a brief.
4. Do not edit the eight guiding documents (`CLAUDE.md`, `GUIDING_PRINCIPLES.md`, `PURPOSE.md`, `CHARTER.md`, `Agent_Policy.md`, `standing_rulings.md`, `biome_rulings.md`, `delegation_policy.md`): the four reconcile tickets edit them at the same time. The inventory names each line of those documents that states a moved number; the reconcile tickets delete those lines.
5. Add one check at `./publish` that reads red when a role page or a brief states a number that the store declares. The check can also read the eight guiding documents, behind a switch that is off; the ticket RIMMANDRAKE_SHRINK_ROOT_CLAUDE_TO_LINES_AND_POINTERS_LAST turns it on.

Do this work after RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES, which corrects the same documents.

## verify

`python3 src/RimMandrake/Utils/run_selftests.py --only <the new check>`: the check is red on origin/main today (the documents state numbers that the store declares, and the context hand-over number has three values) and green after the work. For each moved number, a selftest sets the store value and reads the changed behaviour, with no publish between.

## criteria

- Each inventory row has one home.
- No moved number has a second value in code, in a settings file or in prose.
- A change of a moved number in the store binds at the next launch.
- Each brief that needs a moved number shows the live value or points at the store.
- The publish check is red on a planted number and green on the tree.

## refs

file: src/RimMandrake/rimflow/control_settings.py
file: src/RimMandrake/rimflow/left_open_continue.py
file: src/RimMandrake/rimflow/judge_beside.py
file: src/RimMandrake/rimflow/coverage_judge.py

## What the card said

<!-- answered 2026-12-08T17:45:08Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** You asked that the numbers that steer pipeline behaviour live in one place, the control store (the small database on Archmagi that every launch reads at its start, with who set each value and why). Today such numbers sit in four homes: the store, constants inside code files, settings files beside the code, and sentences in the guiding documents. Most code constants are technical, such as retries on a locked file or a guard against a hung call. A steering number is one you or the Conductor would want to turn, such as how many rounds a judge gets. (Hard to read? Type STE, Binding or Both for a rewrite.) Which numbers move into the store?
**Picked:** Steering numbers only (Recommended)
**Its description:** Why: the store stays a short list you can read and turn. Buys: judge rounds, repeat passes, context limits and fail behaviour in one home. Costs: someone must judge each number as steering or technical, and a wrong call leaves a knob buried in code. Recommended: it fixes the conflicts you named without burying them.
**Other options:** Steering plus settings files · Every limit, technical too

**Question:** Some numbers are your own rules and not pipeline knobs. The example is the away clock: after 20 minutes with no response from you, every rule treats you as away. A program enforces it, so it can live in the control store like any other number. Where do your own timing rules live?
**Picked:** In the store, like the rest (Recommended)
**Its description:** Why: a program reads it, so it follows the same rule as every other number. Buys: one home, changed in one command. Costs: the Conductor can change it too, with evidence, and tells you after. Recommended: one rule with no exceptions is easier to keep true.
**Other options:** In the store, locked to you · Stay in the guiding documents

**Question:** Some numbers are obeyed by an agent that reads its brief (the instruction text a run starts with), not by a program. Examples: one fresh read of a fix and never a third, or stop and hand over at about 150 thousand tokens of context. If such a number only moves to the control store, no agent sees it. A standing rule says no agent is told its spend. How do agents get these numbers?
**His words:** Look, there's a simple principle here. Are we going to want to modify these numbers more. frequently than a "software version?" If so, they go into the control store, so that when the user or Conductor needs to change them, it's quick, easy, and has an immediate effect. Everyone for those numbers should be POINTED to them in their briefs so they always read the current versions. If they don't change faster than a software version, then leave them with their software version as parameters in code or prose. Make sense? Use that as a determinant... and ask me more questions if you need to. Let's get this cleared up. I know there's way too much stuck in prose, code, or worse still conflicting multiple locations. That must be cleaned up.
**Other options:** Launcher writes them in (Recommended) · A program enforces from outside · Keep them in the role files
