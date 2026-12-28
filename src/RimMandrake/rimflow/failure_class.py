#!/usr/bin/env python3
"""failure_class.py -- the one answer to "does this outcome count against the work?" (a check, a trial, a run, a retry).

Item RIMMANDRAKE_SHARE_ONE_FAILURE_CLASSIFIER_EVERY_COUNTER_ROLLED_ITS_OWN; page
design/specs/2026-11-23-one-failure-classifier/boundary.md; tests selftest_failure_class.py. The rule: no trial, turn,
look, cycle or retry is spent by a run that was killed, timed out, refused or never started, or whose outcome is not the
work's own (standing_rulings.md §No trial is spent by a system failure, §Live tests have three kinds). Every counter that
stops, gives up, escalates or files something asks here; Utils/failure_counter_lint.py refuses a new one that does not.

    read(word, why="")            -> Reading, from one of the words below
    of_artpipe(manifest)          -> Reading, from an art render's manifest
    count(readings)               -> (n that count, {word: n} of the failures left out)

An outcome nobody can class does NOT count, and its Reading says so (classed False, the word in `why`). Pure: no file is
written, and none is read."""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import live_kinds as LK  # noqa: E402

KILLED, TIMED_OUT, REFUSED, NEVER_STARTED = "KILLED", "TIMED OUT", "REFUSED", "NEVER STARTED"
STOPPED, ACCOUNT, ENDED, BAD_REQUEST = "STOPPED", "ACCOUNT LIMIT", "ENDED", "BAD REQUEST"
UNCLASSED = "UNCLASSED"
COUNTS = (LK.MOD_FAILURE, ENDED, BAD_REQUEST)
SYSTEM = (KILLED, TIMED_OUT, REFUSED, NEVER_STARTED, STOPPED, ACCOUNT)
NOT_COUNTED = (LK.SUCCESS, LK.TO_HIS_EYE, LK.RANDOM_MISS, LK.ENVIRONMENT, LK.APPARATUS, LK.UNRESOLVED, LK.NO_LOOK) + SYSTEM
WORDS = COUNTS + NOT_COUNTED
Reading = collections.namedtuple("Reading", "counts word why classed")


def read(word, why=""):
    w = LK.norm(word) if isinstance(word, str) else ""
    if w in WORDS:
        return Reading(w in COUNTS, w, why, True)
    return Reading(False, UNCLASSED, "outcome %r is none of %s%s" % (
        word, ", ".join(WORDS), "; %s" % why if why else ""), False)


# artpiped's worker_status: a picture judged on its merits counts; a worker, a master or the account that failed does not
_ARTPIPE = {"ok": LK.SUCCESS, "worker_error": LK.APPARATUS, "master_failed": LK.APPARATUS, "rate_limited": ACCOUNT,
            "worker_reported_fail": ENDED, "failed_canon": ENDED, "placeholder_output": ENDED, "size_mismatch": ENDED,
            "bad_job_file": BAD_REQUEST}


def of_artpipe(man):
    """A finished artpipe manifest."""
    if not isinstance(man, dict):
        return read(None, "no manifest that can be read")
    if man.get("timed_out"):
        return read(TIMED_OUT, str(man.get("note") or ""))
    ws = man.get("worker_status")
    return read(_ARTPIPE.get(ws), "worker_status %r" % (ws,))


def count(readings):
    """-> (how many count, {word: n} of those left out, successes not listed)."""
    n, left = 0, collections.Counter()
    for r in readings:
        if r.counts:
            n += 1
        elif r.word != LK.SUCCESS:
            left[r.word] += 1
    return n, dict(left)


def named(left):
    """-> "2 KILLED, 1 REFUSED" for a report line, "" for none."""
    return ", ".join("%d %s" % (n, w) for w, n in sorted((left or {}).items()))
