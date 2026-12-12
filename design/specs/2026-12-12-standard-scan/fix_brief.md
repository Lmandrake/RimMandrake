# Fix the findings of the standard scan of one program

The user's order, 2026-12-12: "For those that got less than that, go ahead and fix them now."
One job takes one program. The program is in the ticket title. Its findings are in
`design/specs/2026-12-12-standard-scan/findings/<path with / as __>.json`. The standard is `CODE_REVIEW_STANDARD.md`;
the method is `src/RimMandrake/rimflow/roles/code_review.md`. Read `skills/clone-landing-commits/SKILL.md` before a commit.

## The work
A finding is a scanner's claim, not a fact. For each finding, in the order of the file:
1. Reproduce it: write a test that is red because of the fault (for waste or growth: a measurement that shows the
   cost, with its number). The test goes in the program's own selftest.
2. Red seen: fix the fault, see the test green, and record `fixed` with the sha and `<test file>::<test name>`.
3. Not red after an honest try: record `not_reproduced` with what you ran and what it read. Do not change the code.
4. Real but not worth the touch (Test 1 of `CLAUDE.md` §Touching code has a cost; a `polish` finding often is):
   record `not_worth_it` with the measured cost of leaving it.
Write the record `design/specs/2026-12-12-standard-scan/fixes/<same name>.json`; its form is in the head of
`fix_status.py`. There is no limit on how many findings one job fixes: do all of them.

## Rules
- One finding, one commit, when the fixes do not depend on each other. Land with `./publish` in its own Bash call.
- Other jobs fix other programs of the same pipeline at the same time. Touch only your program, its selftest, its
  boundary page and your record. A fix that needs another program's change: record `not_worth_it` with
  "needs <program>: <what>", and say so in your end message.
- Keep every promise of the program's boundary page. A finding that says the page or the test is wrong: correct
  the page or the test, with the evidence.
- This code runs the live pipeline. Before each landing run the program's selftest and the pipeline checks that
  `./publish` runs. A red that you cannot explain stops the landing, not the job: go on with the next finding.
- Before the job ends, one fresh reader reads the changed files once:
  `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`.
- You start no workers. Ledger writes: `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "Conductor: his
  order of 2026-12-12 to fix the standard scan's findings"`.

## Done
`python3 design/specs/2026-12-12-standard-scan/fix_status.py <program path>` prints PASS. End with the counts of
fixed, not reproduced and not worth it, and each part you did not test, named as untested.
