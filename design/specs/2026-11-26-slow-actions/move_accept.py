#!/usr/bin/env python3
"""move_accept.py: the outcome check of RIMMANDRAKE_MOVE_MACHINE_STATE_OFF_D_FOLDER_BY_FOLDER.

Holds (exit 0) when no Python file outside the selftests names the Windows-drive path of a folder that the decision of
design/specs/2026-11-26-slow-actions/wsl_move.md (section "Decided: what moves and what stays") moves to the Linux
drive. Exit 1 names each file that still does. Exit 2: the source tree could not be read.
It reads the code only: a systemd unit or a shell whose environment still points at D: passes it (see the item).
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MOVED = ("dispatcher", "testq", "metronome", "ops_watch", "waitalive", "switching_plan", "wrapup", "account_usage",
         "streams")
PAT = re.compile(r"/mnt/d/ClaudeWork/rimmandrake/(%s)(?=[/\"'\s)]|$)" % "|".join(MOVED))


def main():
    src = os.path.join(ROOT, "src")
    if not os.path.isdir(src):
        print("could not look: no source tree at %s" % src)
        return 2
    hits = {}
    for d, _, files in os.walk(src):
        for f in files:
            if not f.endswith(".py") or f.startswith("selftest_"):
                continue
            p = os.path.join(d, f)
            try:
                with open(p, encoding="utf-8", errors="replace") as h:
                    found = sorted(set(PAT.findall(h.read())))
            except OSError as e:
                print("could not look: %s (%s)" % (p, e))
                return 2
            if found:
                hits[os.path.relpath(p, ROOT)] = found
    if not hits:
        print("holds: no Python file outside the selftests names a moved folder on D:")
        return 0
    print("fails: %d files still name a moved folder on D:" % len(hits))
    for p, found in sorted(hits.items()):
        print("  %s: %s" % (p, ", ".join(found)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
