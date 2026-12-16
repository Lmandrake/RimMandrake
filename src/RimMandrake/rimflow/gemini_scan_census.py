#!/usr/bin/env python3
"""gemini_scan_census.py - how many pipeline files the outside reviewer (the Gemini worker on the Work Desktop) has not
read at their current bytes.

The owner's ruling of about 5:00 PM PST 2026-12-02 (item RIMMANDRAKE_ENACT_GEMINI_READS_UNREAD_PIPELINE_CODE_FIXES_FIRST):
the Gemini worker reads every pipeline file that it has not read; a file that it read at its current bytes is not sent
again; a fix or a build of a pipeline item comes before this blind read. Page:
design/specs/2026-12-03-gemini-scan-census/boundary.md.

    python3 src/RimMandrake/rimflow/gemini_scan_census.py [--ext .py,.sh] [--list] [--root DIR]

A pipeline file is a tracked file that a glob of pipeline_tests.d/pipeline_files matches. It is READ when a review
record of the seat OUTSIDE_REVIEWER holds the SHA-256 of its current bytes, FLAGGED when it is flagged now (nobody
reviews it again), and LEFT otherwise. `--list` prints the files left, code first (the Conductor's order 22).
Exit 0: none left. 1: one or more left. 2: COULD NOT LOOK (the cause is printed; no count is printed).
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path.insert(0, UTILS)

SEAT = "OUTSIDE_REVIEWER"
CODE = (".py", ".cs", ".sh", ".ps1", ".service", ".timer", "")
PAGES = (".md",)
DATA = (".json", ".jsonl")
TWEAK_RECEIPT_GLOB = "design/concepts/*/version/tweaks/*.json"


class CouldNotLook(Exception):
    pass


def ext_of(path):
    return os.path.splitext(path)[1]


def group_of(path):
    """-> the --list order: 0 code and units, 1 pages, 2 data, 3 any other kind."""
    e = ext_of(path)
    return 0 if e in CODE else 1 if e in PAGES else 2 if e in DATA else 3


def tracked(root):
    import time_budget
    try:
        p = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CouldNotLook("git ls-files: %s" % e)
    if p.returncode:
        raise CouldNotLook("git ls-files: %s" % p.stderr.decode("utf-8", "replace").strip())
    return [n for n in p.stdout.decode("utf-8", "surrogateescape").split("\0") if n]


def reader_seat(rec):
    rv = rec.get("reviewer")
    if isinstance(rv, dict) and rv.get("seat"):
        return rv["seat"]
    return rec.get("seat")


def tweak_unread_files(root, tracked_files):
    """-> set of tracked paths marked unread in any Tweak receipt under design/concepts/*/version/tweaks/*.json."""
    tracked_set = set(tracked_files)
    out = set()
    for rel in sorted(tracked_set):
        if not fnmatch.fnmatch(rel, TWEAK_RECEIPT_GLOB):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                row = json.load(f)
        except (OSError, ValueError) as e:
            raise CouldNotLook("Tweak receipt %s: %s" % (rel, e))
        if not isinstance(row, dict):
            continue
        unread = row.get("unread")
        if not isinstance(unread, list):
            continue
        for path in unread:
            if isinstance(path, str) and path in tracked_set:
                out.add(path)
    return out


def census(root, exts=None):
    """-> {"matched": [...], "read": [...], "flagged": [...], "left": [...]} of paths. Raises CouldNotLook."""
    os.environ["CODE_REVIEW_STATUS_ROOT"] = root  # code_review_status reads its root once, at import
    import shared_lists
    import code_review_status as C
    if os.path.realpath(C.ROOT) != os.path.realpath(root):
        raise CouldNotLook("code_review_status was loaded for %s, not %s" % (C.ROOT, root))
    try:
        globs = shared_lists.need_pipeline_tests(root)["pipeline_files"]
    except shared_lists.Unreadable as e:
        raise CouldNotLook("the pipeline file globs: %s" % e)
    tracked_files = tracked(root)
    # One compiled alternation, one test per file: the (file, glob) fnmatch loop cost ~9 s on the live repo.
    rx = re.compile("|".join(fnmatch.translate(os.path.normcase(g)) for g in globs)) if globs else None
    pipe_matched = {f for f in tracked_files if rx and rx.match(os.path.normcase(f))}
    tweak_matched = tweak_unread_files(root, tracked_files)
    matched = sorted(pipe_matched | tweak_matched)
    if exts is not None:
        matched = [f for f in matched if ext_of(f) in exts]
    try:
        records = C.read_records()
    except SystemExit as e:  # read_records exits on a shard that does not parse
        raise CouldNotLook("the review records: %s" % e)
    except OSError as e:
        raise CouldNotLook("the review records: %s" % e)
    try:
        flagged_now = C.flags()
    except C.FlagsUnreadable as e:
        raise CouldNotLook("the flags: %s" % e)
    seen = {}
    seen_any = {}
    for r in records:
        if r.get("path") and r.get("sha256"):
            seen_any.setdefault(r["path"], set()).add(r["sha256"])
            if reader_seat(r) == SEAT:
                seen.setdefault(r["path"], set()).add(r["sha256"])
    out = {"matched": matched, "read": [], "flagged": [], "left": []}
    unreadable = []
    for f in matched:
        if f in flagged_now:
            out["flagged"].append(f)
            continue
        h = C.file_hash(f)
        if h is None or h == C.UNREADABLE:
            unreadable.append(f)
        elif h in (seen if f in pipe_matched else seen_any).get(f, ()):
            out["read"].append(f)
        else:
            out["left"].append(f)
    if unreadable:
        raise CouldNotLook("%d matched file(s) cannot be read: %s" % (len(unreadable), ", ".join(unreadable[:10])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.environ.get("CODE_REVIEW_STATUS_ROOT")
                    or os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
    ap.add_argument("--ext", help="only these kinds, comma-separated, e.g. .py,.sh ('' is no extension)")
    ap.add_argument("--list", action="store_true", help="print each file left, code first")
    a = ap.parse_args(argv)
    exts = None if a.ext is None else {e.strip() for e in a.ext.split(",")}
    try:
        c = census(os.path.abspath(a.root), exts)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    by = {}
    for k in ("matched", "read", "flagged", "left"):
        for f in c[k]:
            by.setdefault(ext_of(f) or "(none)", {}).setdefault(k, 0)
            by[ext_of(f) or "(none)"][k] += 1
    for e in sorted(by, key=lambda e: (-by[e].get("matched", 0), e)):
        d = by[e]
        print("%-9s matched %d  read %d  flagged %d  left %d"
              % (e, d.get("matched", 0), d.get("read", 0), d.get("flagged", 0), d.get("left", 0)))
    if a.list:
        for f in sorted(c["left"], key=lambda f: (group_of(f), f)):
            print(f)
    print("read %d  flagged %d" % (len(c["read"]), len(c["flagged"])))
    print("RESULT: %d left of %d matched" % (len(c["left"]), len(c["matched"])))
    return 0 if not c["left"] else 1


if __name__ == "__main__":
    sys.exit(main())
