#!/usr/bin/env python3
"""pages_open.py: open the standing status pages as tabs of ONE Chrome window (./pages).

Tabs, in order: the public Solo Now page, then CODEBASE_NOW.html from the conductor folder that rmpaths names. A missing page is named and the rest still open. Promises: design/specs/2026-11-19-standing-status-tabs/boundary.md.

    ./pages [--dry-run] [--show]
exit 0 all opened, 2 a page missing (others opened), 3 the launch failed, 4 --show opened it but did not see it in front
(open_front.py's line says NOT IN FRONT or COULD NOT LOOK).
--show opens the window for him IN FRONT, through open_front.py (owner, 2026-12-05: a page shown to him is never sent
behind his windows). The default (the logon start) starts it minimized, so a logon never takes the focus from a game.
A Windows Startup shortcut is made by pages_logon_shortcut.py (owner card, 2026-11-19: at every logon).
"""
import os
import subprocess
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rmpaths  # noqa: E402
import open_front  # noqa: E402
import pages_index  # noqa: E402

SOLO = pages_index.PUBLIC["solo"]
PAGES = ["CODEBASE_NOW.html"]


def url_of(win_path):
    p = quote(win_path.replace("\\", "/"), safe="/:")
    return "file://" + p if p.startswith("/") else "file:///" + p


def plan(show=False):
    """-> (command list, [urls present], [names missing])."""
    here = str(rmpaths.rm_path("conductor"))
    win = rmpaths.rm_win("conductor")
    present, missing = [], []
    for n in PAGES:
        (present if os.path.isfile(os.path.join(here, n)) else missing).append(n)
    urls = [SOLO] + [url_of(win.rstrip("\\/") + "\\" + n) for n in present]
    cmd = ["cmd.exe", "/c", "start", ""] + ([] if show else ["/min"]) + ["chrome", "--new-window"] + urls
    return cmd, urls, missing


def launch(cmd):
    """The minimised logon start (cmd.exe start /min); --show goes through launch_front instead."""
    return subprocess.run(cmd, cwd=str(rmpaths.rm_path("conductor")), timeout=60).returncode


def front_plan(urls):
    """-> open_front's plan of one new Chrome window with every url as a tab."""
    p = open_front.plan_win("chrome", urls[0])
    p["args"] = "--new-window " + " ".join('"%s"' % u for u in urls)
    return p


def launch_front(cmd, urls=None):
    """--show: one Chrome window brought to the front. -> 0 in front; open_front's exit otherwise (its line printed)."""
    rc, line = open_front.open_planned(front_plan(urls or [c for c in cmd if c.startswith(("file:", "https:"))]))
    print(line)
    return rc


def main(argv=None, launcher=None):
    argv = sys.argv[1:] if argv is None else argv
    dry, show = "--dry-run" in argv, "--show" in argv
    launcher = launcher or (launch_front if show else launch)
    cmd, urls, missing = plan(show)
    if show:
        print("open_front.py: chrome.exe --new-window, brought to the front")
    else:
        print(" ".join(c or '""' for c in (cmd[:-len(urls)] if urls else cmd)))
    for u in urls:
        print("  " + u)
    for n in missing:
        print("MISSING: %s (not opened)" % n)
    if dry:
        return 2 if missing else 0
    try:
        rc = launcher(cmd)
    except (OSError, subprocess.SubprocessError) as e:
        print("launch failed: %s" % e)
        return 3
    if show and rc in (1, 3):
        return 4
    if rc:
        print("launch failed: exit %s" % rc)
        return 3
    print("opened %d tab(s) in one Chrome window" % len(urls))
    return 2 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
