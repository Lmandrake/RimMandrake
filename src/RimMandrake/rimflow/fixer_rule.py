#!/usr/bin/env python3
"""The one statement that the fixer is you, and the one list of test-2 evidence (CLAUDE.md §Touching code has a cost).

Every brief that a program writes cites these constants, so the copies cannot drift: the detached-helper footer
(detached_helper.py), the pipeline's SELF_FIX_RULE (maturation.py) and the fixer briefs (maturation_autonomy.py). The
runtime checks cover the generated briefs. Report: design/specs/2026-11-25-the-fixer-is-you/findings.md (wording 1, Part 4 homes 2 to 5).
"""

STATEMENT = ("You are the fixer. When you find a fault, fix it in this run, test first. A later run knows less. Hand it "
             "on only with test-2 evidence.")
# Wording 3 of the report for judges and readers. A mandatory reader repair follows its sealed verdict.
JUDGE_STATEMENT = ("When in doubt, the responsibility is yours: find, fix, test and close the fault now. To defer, "
                   "write why you cannot: one of the test-2 reasons, with its evidence.")
EVIDENCE = (
    "your verdict must stay independent of the work",
    "you lack the tools or the access",
    "the fix is not known after a real attempt: name what you tried",
    "it needs one of the owner's five acts, or it changes a north-star bar (a looser bar is the Conductor's act)",
    "another live run holds the files",
)
# The line in the root rules and the fuller brief share one command.
READER_LINE = ("A run that fixes code reads its fix with a fresh reader beside the run "
               "(`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`).")
READER_RULE = READER_LINE + (" The reader did not make the fix. The reader gets the fixed files, their pages and tests. "
                             "Keep the diff, the fixer's reasoning and earlier verdicts out of the packet. "
                             "The fixing run waits for the sealed verdict and yields the files for a reader repair. "
                             "The fresh reader's repair and its tests end the read. No ticket follows.")
NEW_MACHINERY_RULE = ("The same fresh read covers new pipeline machinery in that commit. Include the new files "
                      "in the read's paths.")
NOT_EVIDENCE = "A large task, a long run or a full context is not evidence. A fresh session goes on from your notes."
STALE = ("would not finish", "more than this run", "more than one run")


def evidence_line():
    """-> the list as one sentence, for a brief: `Test-2 evidence is one of these: a; b; ... . <NOT_EVIDENCE>`."""
    return "Test-2 evidence is one of these: %s. %s" % ("; ".join(EVIDENCE), NOT_EVIDENCE)


def text(judge=False):
    """-> the statement with the list printed under it, as one paragraph for a brief."""
    return "%s %s" % (JUDGE_STATEMENT if judge else STATEMENT, evidence_line())
