#!/usr/bin/env python3
"""folder_trust.py -- mark a window's folder trusted in the Claude Code config that the window starts on.

Each account vault (~/.claude-accounts/<acct>/.claude.json) and the machine login (~/.claude.json) keeps its own
projects.<folder>.hasTrustDialogAccepted. A window that starts on a config with no entry for its folder stops at "Do you
trust this folder?" and waits for a key; it never registers with Remote Control. On 2026-12-22 the Conductor's restart
from lukas to system stopped there.

    folder_trust.py window     claude_bounded.sh runs it just before a window starts, after the account is chosen
                               (CLAUDE_CONFIG_DIR): when the working folder is the folder of one of our own windows
                               (window_folders), mark it. Always exits 0: an answer that is not a mark is one line on
                               stderr and in the Conductor log, and the window starts.

messenger.py marks its own home with trust_home. Page: design/specs/2026-12-20-per-process-accounts/boundary.md
(a-seat-window-starts-in-a-trusted-folder); checks Utils/selftest_account_route.py and selftest_messenger.py.
"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def claude_json():
    """Claude Code's user config (MESSENGER_CLAUDE_JSON for a test, else <CLAUDE_CONFIG_DIR or ~>/.claude.json)."""
    return os.environ.get("MESSENGER_CLAUDE_JSON") or os.path.join(
        os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~"), ".claude.json")


def trust_home(home, path=None):
    """Mark `home` trusted in Claude Code's config. -> True written, False already trusted, or a probe_result
    could-not-look answer (the config is missing or unreadable) or failed answer (its shape is not Claude Code's, or the
    write broke); the config is then left as it was: Claude Code makes the file, never this tool. It writes only when the
    entry is missing, so a running window's own write is rarely raced."""
    import probe_result
    path = path or claude_json()
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError) as e:
        return probe_result.could_not_look("%s: %s: %s" % (path, type(e).__name__, e))
    entry = cfg.get("projects", {}).get(os.path.abspath(home), {}) \
        if isinstance(cfg, dict) and isinstance(cfg.get("projects", {}), dict) else None
    if not isinstance(entry, dict):
        return probe_result.failed("%s: not the shape of Claude Code's config (projects.<home> is not an object)" % path)
    cfg.setdefault("projects", {})[os.path.abspath(home)] = entry
    if entry.get("hasTrustDialogAccepted") is True:
        return False
    entry["hasTrustDialogAccepted"] = True
    tmp = "%s.trust-%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return probe_result.failed("%s: could not write: %s: %s" % (path, type(e).__name__, e))
    return True


def window_folders():
    """The folders of our own windows: each seat's clone and the home of each loop tile (the Messenger). A test process
    gets only the folders it names in RM_SEAT_WINDOW_FOLDERS, so no test marks a real one."""
    import test_process
    if test_process.under_test():
        return [p for p in os.environ.get("RM_SEAT_WINDOW_FOLDERS", "").split(os.pathsep) if p]
    sys.path.insert(1, os.path.join(HERE, "..", "Utils"))
    import install_wt_seat_profiles as W
    return [home for home, _ in W.SEAT_CLONES.values()] + [W.SEATS[tile][3][0] for tile in W.LOOP_TILES]


def trust_window():
    """Mark the working folder when it is one of window_folders(). -> trust_home's answer, or None: not our folder."""
    cwd = os.getcwd()
    if cwd not in [os.path.realpath(p) for p in window_folders()]:
        return None
    return trust_home(cwd)


def main(argv):
    if argv != ["window"]:
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help", "help") else 2
    try:
        got = trust_window()
    except Exception as e:  # noqa: BLE001 - this step never stops a window
        import probe_result
        got = probe_result.failed("%s: %s" % (type(e).__name__, e))
    if got is None or got is False:
        return 0
    if got is True:
        print("[folder_trust] marked trusted in %s: %s" % (claude_json(), os.getcwd()), file=sys.stderr)
        return 0
    text = ("the folder %s was not marked trusted, so the window that starts there may wait at "
            "\"Do you trust this folder?\": %s"
            % (os.getenv("PWD") or "?", got))
    print("[folder_trust] " + text, file=sys.stderr)
    try:
        import detached_helper
        detached_helper.conductor_line(text, time.time(), head="NEEDS CONDUCTOR")
    except Exception as e:  # noqa: BLE001 - this step never stops a window
        print("[folder_trust] the Conductor log line was not written: %s: %s" % (type(e).__name__, e), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
