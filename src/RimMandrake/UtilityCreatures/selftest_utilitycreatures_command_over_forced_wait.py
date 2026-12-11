#!/usr/bin/env python3
"""T_COMMAND_OVER_FORCED_WAIT (bars given_up, inv_interrupted_dropped, dig_pit, clear_trees, whole_utility): a command
is not dropped by a pause that vanilla resumes, nor by a job that vanilla suspended before the command was given.

Vanilla's PawnUtility.ForceWait (a handler's rope, training or tending) starts Wait on the animal with
resumeCurJobAfterwards: the job in hand is suspended into the animal's job queue, and ThinkNode_QueuedJob, the first
node of the think tree, starts it again when the wait ends. Two ways this dropped a command (in-game visit 2,
sc_command_yard, 2 of 10 runs; caught by the job log in the sitting of 2026-12-10):

  - the wait came BEFORE the command: a handler roped the idle digger, its FollowRoper was suspended into the queue,
    and a command accepted during the wait left the queue as it was. At the first job boundary of the command (one dig
    level done, or the hunger break) the queued FollowRoper started and the command was given up, end reason OtherJob;
  - the wait came DURING the command: a handler's training interaction forced a Wait on the digging animal, and the
    Wait was read as a job that took it, end reason OtherJob.

The mod's source therefore holds: TryIssueCommand clears the animal's queued jobs after it accepts the command and
before it starts the animal (the player's command replaces what the animal was going to resume, as vanilla's ordered
job does for a colonist); and the StartJob prefix reads StartJob's own resumeCurJobAfterwards and fromQueue and passes
"vanilla resumes this" to the kernel, whose rule (a Wait that vanilla resumes is a pause) T_ORDER_KERNEL runs.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_command_over_forced_wait.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")


def strip_cs_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    text = "\n".join(strip_cs_comments(open(p, encoding="utf-8").read())
                     for p in sorted(glob.glob(os.path.join(SOURCE, "*.cs"))))
    bad, cases = [], 0

    # The wait before the command: the queue is cleared after the accept and before the animal is started.
    cases += 1
    m = re.search(r"public RM_OrderValidationResult TryIssueCommand\(.*?\n\t\t}\n", text, flags=re.S)
    body = m.group(0) if m else ""
    accept, clear, start = (body.find(s) for s in ("commandRecord.Accept(", "ClearQueuedJobs(", "CheckForJobOverride("))
    if not body:
        bad.append("no TryIssueCommand in the mod's source")
    elif clear < 0:
        bad.append("TryIssueCommand does not clear the animal's queued jobs: a job that vanilla suspended before the "
                   "command starts at the command's first job boundary and drops it")
    elif not accept < clear < start:
        bad.append("TryIssueCommand clears the queued jobs outside the accept and the start of the animal")

    elif not re.search(
        r"commandRecord\.Accept\([^;]*\);\s*ReleaseFromHandlers\(p\);\s*"
        r"p\.jobs\?\.ClearQueuedJobs\(\);\s*p\.jobs\?\.CheckForJobOverride\(\);\s*return result;",
        body,
    ):
        bad.append("the accepted command must clear the animal's queue even during Wait, before the job override")

    # Touch is met on the target itself. A dig there also needs a usable stand beside it.
    cases += 1
    if not re.search(
        r"if\s*\(\s*Role\s*==\s*RM_UtilitySpeciesRole\.Digger\s*&&\s*c\s*==\s*p\.Position\s*\)\s*"
        r"\{\s*reachable\s*=\s*reachable\s*&&\s*RM_UtilityJobHelper\.TryFindStandBeside\(p,\s*c,\s*out _\);\s*\}",
        body,
    ):
        bad.append("Touch alone accepts a dig under the animal even if every neighboring stand is blocked")

    # The wait during the command: the StartJob prefix tells the kernel when vanilla resumes the job in hand.
    cases += 1
    m = re.search(r"public static class RM_Patch_InterruptDropsCommand\s*\{.*?\n\t}\n", text, flags=re.S)
    body = m.group(0) if m else ""
    sig = re.search(r"public static void Prefix\(([^)]*)\)", body)
    params = sig.group(1) if sig else ""
    if not body:
        bad.append("no RM_Patch_InterruptDropsCommand in the mod's source")
    else:
        for name in ("resumeCurJobAfterwards", "fromQueue"):
            if not re.search(r"\bbool %s\b" % name, params):
                bad.append("the StartJob prefix does not read StartJob's %s" % name)
        if not re.search(r"ClassifyInterruption\([^;]*resumeCurJobAfterwards\s*\|\|\s*fromQueue[^;]*\);", body, flags=re.S):
            bad.append("the StartJob prefix does not pass 'vanilla resumes this' (resumeCurJobAfterwards || fromQueue) "
                       "to RM_CommandRecord.ClassifyInterruption")

    print("METRICS[command_over_forced_wait]: cases_read=%d worst_faults=%d limit=0" % (cases, len(bad)))
    for b in bad:
        print("FAIL:", b, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
