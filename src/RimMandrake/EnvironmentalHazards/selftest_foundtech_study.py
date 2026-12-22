#!/usr/bin/env python3
"""Regression checks for RM_FoundTechStudy.cs and RM_ShadeLessonsProof.cs.

Guards against:
  1. RM_CompFoundTechStudy relying solely on periodic CompTick* Refresh() calls
     (TickerType.Never items like hides never tick, and TickerType.Long plants
     lag up to 2000 ticks after a Mod Settings toggle or reveal).
  2. RM_CompFoundTechStudy / RM_FoundTechKnowledge ignoring Props.project.IsFinished
     (a project finished while the gate was off becoming studiable again when the
     gate is turned back on and firing a bogus reveal letter).
  3. RM_ShadeLessonsProof.Stage() reusing an immature, fogged, unreachable, or
     on-cooldown wild RM_Dewfringe instead of spawning a fresh grown one, or
     generating a colonist incapable of WorkTags.Intellectual.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def foundtech_findings(src):
    bad = []
    comp = src.split("class RM_CompFoundTechStudy", 1)[1].split("class RM_FoundTechRecord", 1)[0]
    if "IsFinished" not in comp:
        bad.append("RM_CompFoundTechStudy never checks Props.project.IsFinished")
    study_fn = comp.split("public override void Study(", 1)[1].split("public override string CompInspectStringExtra", 1)[0]
    if "Refresh();" not in study_fn:
        bad.append("RM_CompFoundTechStudy.Study() does not call Refresh() after crediting points")
    if "IsFinished" not in study_fn:
        bad.append("RM_CompFoundTechStudy.Study() still credits points for an already-finished project")
    inspect_fn = comp.split("public override string CompInspectStringExtra", 1)[1]
    if "IsFinished" not in inspect_fn:
        bad.append("RM_CompFoundTechStudy.CompInspectStringExtra() still shows progress on an already-finished project")
    add_fn = src.split("public void Add(", 1)[1].split("public void Reveal(", 1)[0]
    if "IsFinished" not in add_fn:
        bad.append("RM_FoundTechKnowledge.Add() does not guard against project.IsFinished")
    patch = src.split("class RM_Patch_FoundTechHidden", 1)[1]
    if "CurrentlyStudiable" not in patch:
        bad.append("RM_Patch_FoundTechHidden does not patch CompStudiable.CurrentlyStudiable for live sync")
    if "RM_CompFoundTechStudy" not in patch or "Refresh()" not in patch:
        bad.append("CompStudiable.CurrentlyStudiable prefix does not call Refresh() on RM_CompFoundTechStudy")
    return bad


def proof_findings(src):
    bad = []
    stage = src.split("public static string Stage(", 1)[1].split("public static string Read(", 1)[0]
    if not re.search(r"ClosestThing_Global\([^\n]*,\s*40f\s*,", stage):
        bad.append("Stage() calls ClosestThing_Global without a validator for wild RM_Dewfringe")
    for token, desc in (
        ("minGrowth", "wild plant maturity (minGrowth)"),
        ("TicksTilNextStudy", "wild plant study cooldown (TicksTilNextStudy)"),
        ("Fogged", "wild plant visibility (Fogged)"),
        ("CanReach", "wild plant reachability (CanReach)"),
    ):
        if token not in src:
            bad.append("RM_ShadeLessonsProof does not check %s" % desc)
    if "WorkTags.Intellectual" not in src:
        bad.append("RM_ShadeLessonsProof.Colonist() does not require WorkTags.Intellectual")
    if "ResearchSpeed" not in src:
        bad.append("RM_ShadeLessonsProof.Colonist() does not verify positive ResearchSpeed")
    if not re.search(r"if\s*\(\s*!Open\(\s*pc\s*,", stage):
        bad.append("Stage() does not verify fallback spawn cell pc is Open before spawning")
    return bad


FT_SRC = open(os.path.join(HERE, "Source", "RM_FoundTechStudy.cs"), encoding="utf-8").read().replace("\r\n", "\n")
PR_SRC = open(os.path.join(HERE, "Source", "RM_ShadeLessonsProof.cs"), encoding="utf-8").read().replace("\r\n", "\n")

ft_bad = foundtech_findings(FT_SRC)
check("RM_FoundTechStudy.cs passes live-sync and IsFinished guards", ft_bad == [], repr(ft_bad))

pr_bad = proof_findings(PR_SRC)
check("RM_ShadeLessonsProof.cs passes wild-plant validator and intellectual-studier guards", pr_bad == [], repr(pr_bad))

# Planted-fault sanity probes on the checkers themselves (only meaningful once shipped passes).
if not ft_bad:
    for label, broken in (
        ("drop CurrentlyStudiable patch", FT_SRC.replace("CurrentlyStudiable", "RemovedMethod")),
        ("drop Study() Refresh()", FT_SRC.replace("Refresh();\n        }\n\n        public override string CompInspectStringExtra", "}\n\n        public override string CompInspectStringExtra")),
        ("drop IsFinished guard", FT_SRC.replace("IsFinished", "IsHidden")),
    ):
        check("sanity: planted fault detected (" + label + ")", bool(foundtech_findings(broken)))

if not pr_bad:
    for label, broken in (
        ("drop TicksTilNextStudy check", PR_SRC.replace("TicksTilNextStudy", "RemovedProp")),
        ("drop WorkTags.Intellectual check", PR_SRC.replace("WorkTags.Intellectual", "WorkTags.None")),
    ):
        check("sanity: planted fault detected (" + label + ")", bool(proof_findings(broken)))

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
