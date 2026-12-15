#!/usr/bin/env python3
"""alarm_route_lint.py - no program posts an alarm to Todoist; Pushover is reached only through pager.py.

Rule: design/RimMandrake/standing_rulings.md §Todoist is for to-do lists only, never an alert route. Page:
design/specs/2026-12-14-rule-repairs/boundary.md. Runs at ./publish on a change to a .py, .sh, .ps1 or unit file.

    python3 src/RimMandrake/Utils/alarm_route_lint.py [--root DIR]

Reads every .py, .sh, .ps1, .service and .timer file under src/ and .claude/hooks/ (selftests excluded: they plant the
hosts on purpose). FAIL when a file other than the two legacy hooks names the Todoist API host, when a legacy hook
loses its off switch (RM_TODOIST_ALARM_POSTS / TodoistAlarmPosts), or when a file other than pager.py names the
Pushover API host. Exit 0 none; 1 one or more (each named); 3 could not look.
"""
import argparse
import os
import re
import sys

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
TODOIST = re.compile(r"api\.todoist\.com", re.I)
PUSHOVER = re.compile(r"api\.pushover\.net", re.I)
LEGACY = {"src/RimMandrake/Utils/ops_core/phone_push.py": "RM_TODOIST_ALARM_POSTS",
          "src/RimMandrake/Utils/windows/heartbeat.ps1": "TodoistAlarmPosts"}
PAGER = "src/RimMandrake/Utils/pager.py"
SUFFIXES = (".py", ".sh", ".ps1", ".service", ".timer")
ROOTS = ("src", ".claude/hooks")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=TOP)
    a = ap.parse_args(argv)
    if not os.path.isdir(os.path.join(a.root, "src")):
        print("COULD NOT LOOK: %s has no src/ folder" % a.root)
        return 3
    bad, files = [], 0
    for top in ROOTS:
        for dirpath, dirs, names in os.walk(os.path.join(a.root, top)):
            dirs[:] = [d for d in dirs if d not in ("obj", "bin", "__pycache__", ".git")]
            for name in names:
                if not name.endswith(SUFFIXES) or name.startswith("selftest"):
                    continue
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, a.root)
                files += 1
                try:
                    with open(path, encoding="utf-8", errors="replace") as fh:
                        text = fh.read()
                except OSError as e:
                    print("COULD NOT LOOK: %s (%s)" % (rel, e.strerror or e))
                    return 3
                if TODOIST.search(text):
                    if rel not in LEGACY:
                        bad.append("%s names the Todoist API: Todoist is for to-do lists only; route a CRITICAL "
                                   "alarm through %s" % (rel, PAGER))
                    elif LEGACY[rel] not in text:
                        bad.append("%s posts to Todoist with no %s off switch (off by default)" % (rel, LEGACY[rel]))
                if PUSHOVER.search(text) and rel != PAGER:
                    bad.append("%s names the Pushover API: send a page only through %s" % (rel, PAGER))
    for b in bad:
        print("FAIL: " + b)
    print("FAIL alarm_route_lint: %d fault(s) in %d files" % (len(bad), files) if bad
          else "PASS alarm_route_lint: %d files, no alarm route outside pager.py" % files)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
