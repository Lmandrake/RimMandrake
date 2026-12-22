#!/usr/bin/env python3
"""Regression check for RM_MapComponent_Stampede reissue logic in RM_ShadeExtras.cs.

Guards against interrupting the entire stampeding herd when a single runner is
bashing a door/fence (JobDefOf.AttackMelee), already at target, or downed.
"""
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def stampede_findings(src):
    bad = []
    comp = src.split("class RM_MapComponent_Stampede", 1)[1].split("class IncidentWorker_RM_ShadeStampede", 1)[0]
    tick = comp.split("public override void MapComponentTick()", 1)[1]
    if re.search(r"\bIssue\(\s*\)", tick):
        bad.append("MapComponentTick() calls herd-wide Issue() instead of per-pawn reissue")
    if "AttackMelee" not in tick:
        bad.append("MapComponentTick() does not spare JobDefOf.AttackMelee (door/fence bashing)")
    if "p.Downed" not in tick:
        bad.append("MapComponentTick() does not skip downed runners before reissuing")
    if "p.Position == target" not in tick:
        bad.append("MapComponentTick() does not skip runners already standing at target")
    if not re.search(r"\bIssueOne\(\s*p\s*\)", tick):
        bad.append("MapComponentTick() does not reissue per pawn via IssueOne(p)")
    return bad


SRC = open(os.path.join(HERE, "Source", "RM_ShadeExtras.cs"), encoding="utf-8").read().replace("\r\n", "\n")
bad = stampede_findings(SRC)
check("RM_ShadeExtras.cs stampede reissue is per-pawn and spares AttackMelee/downed/at-target", bad == [], repr(bad))

if not bad:
    for label, broken in (
        ("restore herd-wide Issue()", SRC.replace("IssueOne(p);", "Issue();")),
        ("drop AttackMelee guard", SRC.replace("JobDefOf.AttackMelee", "JobDefOf.Wait")),
        ("drop Downed guard", SRC.replace("p.Downed || p.Position == target", "false")),
    ):
        check("sanity: planted fault detected (" + label + ")", bool(stampede_findings(broken)))

# Ensure prove_stampede.py offline checks still pass alongside our change.
spec = importlib.util.spec_from_file_location("prove_stampede", os.path.join(HERE, "prove_stampede.py"))
pm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pm)
check("prove_stampede.py --offline passes", pm.offline() == 0)

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
