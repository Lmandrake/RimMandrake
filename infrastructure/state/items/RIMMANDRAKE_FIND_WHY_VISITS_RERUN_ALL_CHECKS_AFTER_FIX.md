## spec

Brief from the Conductor: find and repair why an in-game visit runs every check again after one mod fix

Item: `RIMMANDRAKE_FIND_WHY_VISITS_RERUN_ALL_CHECKS_AFTER_FIX`. Read it first (`rimflow show`): it holds the user's
words. Rule: `CLAUDE.md` §After a change, only the checks that the change touches run again. The user's order:
the precaution "run the whole thing to be safe" is the fault to root out.

Skills to read: `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md`.

### What the Conductor measured (2026-12-10, on origin/main)

- Gimme Some Slack 0.4.0, in-game visit 1. The mod fix `faba43d998` changed one shipped file,
  `Source/Core/CordBuilder.cs` (three members). The visit's summary says: "build_match then names all 234 checks:
  the whole visit reruns on the fixed build".
- `python3 src/RimMandrake/rimflow/rerun_relation.py --mod GimmeSomeSlack --old faba43d998~1 --new faba43d998` reads:
  234 checks, 159 touched, 75 untouched. So the relation named 159, and the run ran 234.
- `design/concepts/GimmeSomeSlack/version/exercises.json`: each check declares 38 paths on average. 157 of 234
  checks declare `CordBuilder.cs`. A change to a core function touches almost every check. The declarations hold what
  a check's code can reach, so the checks are correlated.

### Part 1: the cause (find out; write it down)

1. Why did the run rerun 234 and not 159? Read `build_match.py check`, the Stage 6 driver's brief text in
   `maturation.py`, and the visit record (`design/concepts/GimmeSomeSlack/version/in_game/visit_1/`). Name the code
   line, brief line or record that made the 75 untouched checks run again. One likely cause to test: one command
   (`proof_all`) writes many rows, so a rerun of one row reruns all rows of that command.
2. Do the same reading for the second full rerun of that visit (the walk build: "233 of 234 count on the walk build")
   and for the Pyrelands 0.3.0 visit 1 (the first pass ran twice after the site repair `b976f869bd`, a change to
   `northstar_site.py`, not to the mod).
3. A defect with a known fix that you find here (a brief line that orders a full rerun, a check that names every row
   for a deploy, a relation that is not read): repair it in this run, test first (red on the parent, green on the fix),
   land it with `./publish`. Apply the two tests of `CLAUDE.md` §Touching code has a cost before each change.

### Part 2: the study (read only; the decision is the Conductor's and the user's)

For the last ten mod fixes made inside in-game visits (any mod; find them from `mod_fix` fields in
`design/concepts/*/version/in_game/visit_*/rows.jsonl` and from git), compute the number of in-game checks that run
again under each rule, and the wall time where rows record it:

- (a) today's relation (`rerun_relation.py`): every check that declares a changed member.
- (b) a smallest cover: the check that was red, plus the fewest checks whose declarations together cover every changed
  member (greedy set cover). Every other touched check keeps its row, with the name of the check that covers it.
- (c) the cover of (b), weighted by cost: rows that one batch command writes together count as one cost.

Write one table, one line per fix, with the three counts. Say which checks declare so many paths that they are touched
by almost every change, and what a narrower declaration would be. Give no recommendation that you did not measure.

Write the result as `design/specs/2026-12-10-delta-rerun-cause/findings.md` and land it. Close the item with the sha
of that page only if Part 1's cause is repaired; else leave it open with a `LEFT OPEN:` note that names what is left.

### Rules of this run

- Start no worker of your own. Touch no live game. Stop no run.
- Ledger writes: `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "Conductor: find and repair why a visit
  runs every check again after one fix"`.
- Write a skeleton of `findings.md` first, then fill it.
- Before the run ends, if you changed code: `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`
  (give it a limit longer than 10 minutes).
- Your last message: the cause in two sentences, the table, what you repaired with its sha, and what is untested.

## verify

Acceptance test: `python3 src/RimMandrake/rimflow/rerun_relation.py --mod GimmeSomeSlack --old faba43d998~1 --new faba43d998` names the checks to run; the Stage 6 driver's brief and `build_match.py check` name no check outside that set for that change (a new selftest holds this, red before the repair).
