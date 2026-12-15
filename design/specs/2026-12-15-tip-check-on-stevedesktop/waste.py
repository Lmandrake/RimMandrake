#!/usr/bin/env python3
"""Count the tip check's re-runs of a check that no landed change touched (item
RIMMANDRAKE_MOVE_THE_TIP_CHECK_TO_STEVEDESKTOP_AND_MAKE, work step 5). Read-only.

    waste.py TOP RECORD.jsonl FROM_ISO TO_ISO

TOP: a clone of the repo whose publish.py decides selection (Archmagi's runner clone). For each check a run of
[FROM, TO) ran, it finds the newest earlier record line where that check read green (rc 0) at a tip T0 that is an
ancestor of the run's tip T. The re-run is WASTE when the door's own selection of T0..T (publish._tree_selected and
selected_pipeline with base T0, rev T) does not select the check: no change landed since its last green touched it.
The selection reads the config and the read records of TOP now, not of T: an approximation, said in the output.
"""
import collections
import contextlib
from datetime import datetime, timezone
import io
import json
import os
import subprocess
import sys

TOP, RECORD, FROM, TO = sys.argv[1:5]
sys.path.insert(0, os.path.join(TOP, "src", "RimMandrake", "Utils"))
os.environ.pop("RM_PUBLISH_SKIP_TREE_CHECKS", None)
os.environ.pop("RM_PUBLISH_SKIP_PIPELINE_CHECKS", None)
import publish as P  # noqa: E402

rows = [json.loads(x) for x in open(RECORD) if x.strip()]
cfg, pcfg = P._committed(TOP, P.TREE_CHECKS), P.pipeline_cfg(TOP)


def git(*a):
    return subprocess.run(["git", "-C", TOP, *a], capture_output=True, text=True)


_anc, _sel = {}, {}


def ancestor(a, b):
    if (a, b) not in _anc:
        _anc[a, b] = git("merge-base", "--is-ancestor", a, b).returncode == 0
    return _anc[a, b]


def selected(t0, t):
    if (t0, t) not in _sel:
        d = git("diff", "--name-only", "--no-renames", "-z", t0, t)
        changed = sorted(x for x in d.stdout.split("\0") if x)
        with contextlib.redirect_stdout(io.StringIO()):
            s = {c["test"] for c in P._tree_selected(TOP, changed, cfg, (t0, None), committed=True, bypass=False,
                                                     rev=t)}
            s |= {c["test"] for c in P.selected_pipeline(TOP, changed, pcfg, (t0, None), rev=t)}
        _sel[t0, t] = s
    return _sel[t0, t]


def instant(value):
    """Treat ISO dates and times without an offset as UTC, like the tip records."""
    stamp = datetime.fromisoformat(value)
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


start, end = instant(FROM), instant(TO)
runs = waste_runs = 0
n_checks = n_waste = n_same_tip = n_no_prior = 0
s_checks = s_waste = 0.0
by_test = collections.Counter()
for i, r in enumerate(rows):
    if not (start <= instant(r["at"]) < end):
        continue
    runs += 1
    seen, wasted_here = set(), 0
    for c in r["checks"]:
        t = c["test"]
        if t in seen:          # the confirmation alone of a red: the same reading, not a second selection
            continue
        seen.add(t)
        n_checks += 1
        s_checks += c["s"] or 0
        prior = None
        for p in reversed(rows[:i]):
            if any(x["test"] == t and x["rc"] == 0 for x in p["checks"]) and (p["tip"] == r["tip"] or ancestor(p["tip"], r["tip"])):
                prior = p["tip"]
                break
        if prior is None:
            n_no_prior += 1
            continue
        if prior == r["tip"]:
            n_same_tip += 1
            waste = True
        else:
            waste = t not in selected(prior, r["tip"])
        if waste:
            n_waste += 1
            wasted_here += 1
            s_waste += c["s"] or 0
            by_test[t] += 1
    if wasted_here:
        waste_runs += 1
print(json.dumps({"from": FROM, "to": TO, "runs": runs, "runs_with_waste": waste_runs, "check_runs": n_checks,
                  "check_seconds": round(s_checks), "wasted_check_runs": n_waste, "wasted_seconds": round(s_waste),
                  "same_tip_reruns": n_same_tip, "no_prior_green": n_no_prior,
                  "top_wasted": by_test.most_common(15),
                  "approximation": "selection by the config and read records of %s now" % TOP}, indent=1))
