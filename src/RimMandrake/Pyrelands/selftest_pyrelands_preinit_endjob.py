#!/usr/bin/env python3
"""No Pyrelands job driver ends its job from a toil's pre-init action.

Vanilla JobDriver.TryActuallyStartNextToil (Verse/AI/JobDriver.cs 475-550, RimWorld 1.6) runs a toil's preInitActions and
then reads CurToil again (the loop bound and `if (CurToil != curToil)`), with no `ended` check. A pre-init action that calls
EndJobWith / EndCurrentJob ends the job, the next job starts and clears this driver's toils, and that read logs
"<pawn> with job <next job> tried to get CurToil with curToilIndex=N but only has 0 toils". After an initAction vanilla
checks `!ended` first, so a job may end there. Live, Pyrelands 0.2.0 visit 1 (2026-11-29): jawa/job_trace caught
JobDriver_RUT_FireHawkCarryEmber (not the current driver, index 1, 0 toils) from Notify_PatherArrived when the hawk reached
a burnt-out source and its take-ember pre-init action ended the job.

python3 src/RimMandrake/Pyrelands/selftest_pyrelands_preinit_endjob.py      exit 0 PASS, 1 FAIL, 2 could not look."""
import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
SRC = os.path.join(ROOT, "src", "RimMandrake", "Pyrelands", "Source")
END = re.compile(r"\b(EndJobWith|EndCurrentJob|ReadyForNextToil)\s*\(")


def preinit_bodies(text):
    """Pure. -> [(line, body)] of every AddPreInitAction(...) argument, the parentheses balanced."""
    out = []
    for m in re.finditer(r"AddPreInitAction\s*\(", text):
        i, depth = m.end(), 1
        while i < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        out.append((text.count("\n", 0, m.start()) + 1, text[m.end():i - 1]))
    return out


def main():
    cases = [("x.AddPreInitAction(delegate { if (a) { EndJobWith(JobCondition.Incompletable); } });", 1),
             ("x.AddPreInitAction(delegate { Foo(); });", 0),
             ("x.initAction = delegate { EndJobWith(JobCondition.Incompletable); };", 0),
             ("x.AddPreInitAction(() => pawn.jobs.EndCurrentJob(JobCondition.Errored));", 1)]
    bad_rule = [c for c, want in cases if sum(1 for _l, b in preinit_bodies(c) if END.search(b)) != want]
    files = sorted(glob.glob(os.path.join(SRC, "**", "*.cs"), recursive=True))
    if not files:
        print("UNMEASURED: no C# under %s" % SRC)
        return 2
    hits = []
    for f in files:
        if os.sep + "SelfTest" + os.sep in f:
            continue
        t = open(f, encoding="utf-8", errors="replace").read()
        hits += ["%s:%d" % (os.path.relpath(f, ROOT), ln) for ln, b in preinit_bodies(t) if END.search(b)]
    for h in hits:
        print("FAIL a pre-init action ends its job (vanilla then reads the cleared toils): %s" % h)
    if bad_rule:
        print("FAIL the rule misreads its own cases: %r" % bad_rule)
    print("selftest_pyrelands_preinit_endjob: %d file(s), %s" % (len(files), "PASS" if not (hits or bad_rule) else "FAIL"))
    return 1 if hits or bad_rule else 0


if __name__ == "__main__":
    sys.exit(main())
