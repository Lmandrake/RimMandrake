#!/usr/bin/env python3
"""RIMMANDRAKE_FIX_KRANNOCK_GNAW_JOB_NRE_ON_ONE_SEVEN: RM_JobDriver_GnawTreeBase never starts a toil on a dead gnawer.

The tree's fall swath can kill the Krannock that gnawed it; a dead pawn's stances are null, and
JobDriver.TryActuallyStartNextToil reads pawn.stances first. Green on the shipped source; each break turns
_gnaw_fall_findings red. The live reading (no GnawTreeBase exception in Player.log) is the ticket's acceptance.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validation as V  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


SRC = open(os.path.join(HERE, "Source", "RM_JobDriver_GnawTreeBase.cs"), encoding="utf-8").read().replace("\r\n", "\n")
GUARD = "if (ended || pawn.Dead || pawn.Destroyed)"
check("shipped source green", V._gnaw_fall_findings(SRC) == [], repr(V._gnaw_fall_findings(SRC)))
check("the guard is in the shipped source", GUARD in SRC)


def red(name, needle, src):
    check("sanity: the break changed the source: " + name, src != SRC)
    f = V._gnaw_fall_findings(src)
    check("break: " + name, any(needle in x for x in f), "findings=%r" % f)


red("the guard is removed", "no check", SRC.replace(GUARD, "if (false)"))
red("the guard checks only ended", "no check", SRC.replace(GUARD, "if (ended)"))
red("the guard requires every stop condition", "no check", SRC.replace(GUARD, GUARD.replace("||", "&&")))
red("the guard is commented out", "no check", SRC.replace(GUARD, "// " + GUARD))
red("the fall is removed", "never fells", SRC.replace("RM_TreeFallUtility.FellTree(", "Noop("))

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
