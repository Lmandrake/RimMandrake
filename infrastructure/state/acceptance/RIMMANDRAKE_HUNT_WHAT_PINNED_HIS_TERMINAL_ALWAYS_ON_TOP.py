#!/usr/bin/env python3
"""Acceptance of RIMMANDRAKE_HUNT_WHAT_PINNED_HIS_TERMINAL_ALWAYS_ON_TOP:
1. RmWin.Sink in launch_behind.py never passes a WS_EX_TOPMOST window as hWndInsertAfter to SetWindowPos.
2. A launch for a game under his look hold starts no guard and pauses live guards; launching the other local game
   while one is held starts a guard that spares the held one, and tells live guards; pipe off game:<g> and OWNER lock acquire pause live guards.
Exit 0 all pass, 1 a check failed."""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import selftest_launch_behind as S  # noqa: E402


def main():
    S.FAILS.clear()
    S.t_lifting_his_windows_never_sets_topmost()
    S.t_a_launch_under_a_hold_spares_the_held_game()
    print("acceptance: %s" % ("ALL PASS" if not S.FAILS else "FAILED: " + ", ".join(S.FAILS)))
    return 1 if S.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
