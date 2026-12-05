#!/usr/bin/env python3
"""pipeline_stops.py - the test of convergence: pipeline stops per mod version.

Page: design/specs/2026-12-04-pipeline-stops/boundary.md. Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN
(step 7 of design/specs/2026-12-04-conductor-review/summary_and_plan.md; the count is suggestion 3 of
design/specs/2026-12-04-convergence-report/report.md, agreed by the owner 2026-12-04).

    pipeline_stops.py count <Mod> [--json]     the stops of the mod's current version (its record)

The Conductor log by date range (the review's gather scripts with a range) is conductor_measure.py.

A stop is each time the advancing mod waited on a pipeline fault. The record is
design/concepts/<Mod>/version/pipeline_stops.json; a row of class "unclassed" is listed and not counted.
Exit 0 read; 2 could not look (the cause named); 3 no record (UNMEASURED, never 0).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
COUNTED = "pipeline"
UNCLASSED = "unclassed"


def record_path(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version", "pipeline_stops.json")


def reading(root, mod, version=None):
    """-> {"count", "unclassed", "version", "rows"}; {"could_not_look": why}; or None when the mod has no record (the
    count is UNMEASURED, never 0). A record of another version than `version` is None: it counts a past version."""
    p = record_path(root, mod)
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        rows = d["stops"]
        if not isinstance(rows, list):
            raise ValueError("stops must be a JSON array")
    except (OSError, ValueError, KeyError, TypeError) as e:
        return {"could_not_look": "%s: %s: %s" % (os.path.relpath(p, root), type(e).__name__, e)}
    if version and str(d.get("version")) != str(version):
        return None
    bad = [r for r in rows if not isinstance(r, dict) or not r.get("source") or r.get("class") not in (COUNTED, UNCLASSED)]
    if bad:
        return {"could_not_look": "%s: %d row(s) lack a source or a class (pipeline|unclassed)" % (
            os.path.relpath(p, root), len(bad))}
    return {"count": sum(1 for r in rows if r["class"] == COUNTED),
            "unclassed": sum(1 for r in rows if r["class"] == UNCLASSED),
            "version": str(d.get("version")), "rows": rows, "from": d.get("from"), "counted_to": d.get("counted_to")}


def line_text(r, short=False):
    """-> the words beside the mod on the Maturation page; `short` fits the page's label column (about 20 characters)."""
    if r is None:
        return "stops UNMEASURED"
    if r.get("could_not_look"):
        return "stops COULD NOT LOOK"
    if short:
        return "%d stop%s%s" % (r["count"], "" if r["count"] == 1 else "s",
                                " +%d?" % r["unclassed"] if r["unclassed"] else "")
    return "%d pipeline stop%s%s" % (r["count"], "" if r["count"] == 1 else "s",
                                     " (+%d unclassed)" % r["unclassed"] if r["unclassed"] else "")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("count")
    c.add_argument("mod")
    c.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = reading(ROOT, a.mod)
    if a.json:
        print(json.dumps(r, indent=1))
    elif r is None:
        print("%s: UNMEASURED: no record at %s" % (a.mod, os.path.relpath(record_path(ROOT, a.mod), ROOT)))
    elif r.get("could_not_look"):
        print("%s: COULD NOT LOOK: %s" % (a.mod, r["could_not_look"]))
    else:
        print("%s %s: %s, from %s to %s" % (a.mod, r["version"], line_text(r), r["from"], r["counted_to"]))
        for row in r["rows"]:
            print("  %-9s %s  %s: %s [%s]" % (row["class"], row.get("at"), row.get("kind"), row.get("what"), row["source"]))
    return 3 if r is None else 2 if r.get("could_not_look") else 0


if __name__ == "__main__":
    sys.exit(main())
