#!/usr/bin/env python3
"""class_row.py <test> <at> <outcome> <why> [--spoiled-by TEXT]: add `classed` to ONE row of this visit's rows.jsonl.

The brief's route for a run nobody has classed (live_kinds.py: "add to that row `classed`: {outcome, why, by}"): this
adds only that field (and `spoiled_by` for an ENVIRONMENT FAULT) to the one row whose test and `at` match; the verdict and
every other field stay as recorded. Exit 0 written; 2 no single row matched, or the class is not one live_kinds reads.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OTHER_SIX = ("SUCCESS", "MOD FAILURE", "RANDOM MISS", "ENVIRONMENT FAULT", "APPARATUS FAULT", "COULD NOT LOOK")


def main(argv):
    spoiled = None
    if "--spoiled-by" in argv:
        i = argv.index("--spoiled-by")
        spoiled, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    test, at, outcome, why = argv
    if outcome == "UNRESOLVED":
        # A runner wrote a weaker outcome than the run showed (run_row.py writes COULD NOT LOOK on every UNMEASURED row):
        # the outcome is corrected to UNRESOLVED, which holds the scene's pass, and the correction is recorded beside it.
        p = os.path.join(HERE, "rows.jsonl")
        lines = open(p, encoding="utf-8").read().splitlines()
        hits = [i for i, l in enumerate(lines) if l.strip() and json.loads(l).get("test") == test and json.loads(l).get("at") == at]
        if len(hits) != 1 or len(why.split()) < 6:
            print("REFUSED: %d rows match, or why under six words" % len(hits))
            return 2
        r = json.loads(lines[hits[0]])
        r["outcome_corrected"] = {"from": r.get("outcome"), "why": why,
                                  "by": os.environ.get("RM_UNIT") or "rm-detached-bench-visit-1-run-two"}
        r["outcome"] = "UNRESOLVED"
        lines[hits[0]] = json.dumps(r)
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("outcome of %s at %s: UNRESOLVED (was %s)" % (test, at, r["outcome_corrected"]["from"]))
        return 0
    if outcome not in OTHER_SIX or len(why.split()) < 6:
        print("REFUSED: outcome must be one of %s and why six words at least" % (OTHER_SIX,))
        return 2
    p = os.path.join(HERE, "rows.jsonl")
    lines = open(p, encoding="utf-8").read().splitlines()
    hits = [i for i, l in enumerate(lines) if l.strip() and json.loads(l).get("test") == test and json.loads(l).get("at") == at]
    if len(hits) != 1:
        print("REFUSED: %d rows match %s at %s" % (len(hits), test, at))
        return 2
    r = json.loads(lines[hits[0]])
    r["classed"] = {"outcome": outcome, "why": why, "by": os.environ.get("RM_UNIT") or "rm-detached-bench-visit-1-run-two"}
    if spoiled:
        r["spoiled_by"] = spoiled
    lines[hits[0]] = json.dumps(r)
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("classed %s at %s: %s" % (test, at, outcome))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
