#!/usr/bin/env python3
"""selftest_evidence_gate_retired.py - RIMMANDRAKE_RETIRE_EVIDENCE_GATE_SHADOW_OF_RETIRED_STORE: the evidence-record
shadow of `rimflow close` stays gone. Its predicate judged a close against the retired Relentless store (541 rows in
`evidence_shadow.jsonl` to 2026-12-07; gate and predicate differed in 173), so it could not be right for a close of
today and nothing read it. Fails when the module, its corpus, its calibration row or the close's shadow call returns."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FAILS = []


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def text(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


for rel in ("src/RimMandrake/rimflow/evidence_gate.py", "src/RimMandrake/rimflow/evidence_gate_corpus.json",
            "src/RimMandrake/rimflow/selftest_evidence_gate.py",
            "infrastructure/state/judge_calibration/evidence_gate.json"):
    check("%s is gone" % rel, not os.path.exists(os.path.join(REPO, rel)))
cli = text("src/RimMandrake/rimflow/cli.py")
check("rimflow close has no evidence shadow call", "_evidence_shadow" not in cli and "evidence_gate" not in cli)
if FAILS:
    print("selftest_evidence_gate_retired: FAIL (%d)" % len(FAILS))
    sys.exit(1)
print("selftest_evidence_gate_retired: PASS")
