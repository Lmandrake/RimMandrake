#!/usr/bin/env python3
"""selftest_publish_view_paths.py -- publish's view repair names the view files git lists, every one whole.

publish._repair_views read `git status --porcelain` through out(), which strips the whole output: the first line's leading
space went, so " M design/..." became "M design/..." and the p[3:] cut gave "esign/...". A publish that carried a mod's ledger
views then refused itself ("pathspec 'esign/concepts/GimmeSomeSlack/ledger/views/closed_0.1.0.md' did not match any files",
2026-12-01, RIMMANDRAKE_AUTOBUILD_GIMMESOMESLACK_SEVEN_BARS_LEFT).

Checks (exit 0 all pass, 1 any fail):
  V1 an unstaged change first (" M"), then an untracked view ("??"): both paths whole
  V2 only an untracked view: whole
  V3 a line outside views/ is left out
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish  # noqa: E402


class _Done:
    def __init__(self, stdout, returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, "", returncode


def repaired(status_text):
    """_repair_views with one stale mod, its views rebuild succeeding, and git status answering status_text."""
    saved = (publish.stale_view_mods, subprocess.run, publish.run)
    publish.stale_view_mods = lambda output: ["GimmeSomeSlack"]
    subprocess.run = lambda *a, **k: _Done("")
    publish.run = lambda top, *args, **k: _Done(status_text if args[:1] == ("status",) else "")
    try:
        return publish._repair_views("/nowhere", "")
    finally:
        publish.stale_view_mods, subprocess.run, publish.run = saved


def main():
    v = "design/concepts/GimmeSomeSlack/ledger/views/"
    checks = [
        ("V1 ' M' first, then '??'", repaired(" M %sclosed_0.1.0.md\n?? %sstate.json\n" % (v, v)), [v + "closed_0.1.0.md", v + "state.json"]),
        ("V2 '??' only", repaired("?? %shistory.md\n" % v), [v + "history.md"]),
        ("V3 outside views/ left out", repaired(" M design/concepts/GimmeSomeSlack/journal.md\n M %sstate.md\n" % v), [v + "state.md"]),
    ]
    bad = 0
    for name, got, want in checks:
        ok = got == want
        bad += not ok
        print("%s %s  want=%s got=%s" % ("PASS" if ok else "FAIL", name, want, got))
    print("%d/%d checks passed" % (len(checks) - bad, len(checks)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
