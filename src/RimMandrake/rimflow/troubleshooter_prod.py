#!/usr/bin/env python3
"""troubleshooter_prod.py: every 15 minutes, tell the Conductor window that it is the Troubleshooter.

WHY. The Troubleshooter mode (roles/conductor_cards/troubleshooter.md) woke itself with a wakeup that the window
scheduled. That wakeup lives in the window: a fresh window after a seat restart had none, and the window of
2026-12-11 12:28 AM PST ended its first turn as a plain Conductor. The user's order: a permanent 15-minute prod that
does not die with the window.

HOW. rm-troubleshooter-prod.timer runs `post` every 15 minutes. While the card list of
infrastructure/agents/CONDUCTOR.md says "`troubleshooter.md`: ON", `post` writes ONE pending record of the run-end
wake (run_end_wake.py), kind PROD_KIND, under a fixed name. The record is written with or without a live window: with
none, the record waits and the next window gets it at its first Stop. The fixed name means a busy window finds one
prod, not a pile. When the line does not say ON, `post` writes nothing and removes a prod that still waits, so the
prod ends with the mode and needs no second switch.

The four answers of `post` (exit 0 for the first two, 1 for the others):
  POSTED <path>             the mode is ON and the record is written
  MODE OFF: nothing posted  the card list does not say ON
  COULD NOT LOOK: <why>     CONDUCTOR.md is unreadable or holds no troubleshooter line
  FAILED: <why>             the record could not be written
"""
import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import doorbell  # noqa: E402
import run_end_wake as W  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROLE_FILE = os.path.join(REPO, "infrastructure", "agents", "CONDUCTOR.md")
UNIT = "troubleshooter-prod"
_LINE = re.compile(r"^\s*-\s*`troubleshooter\.md`:\s*(\S+)", re.M)

TEXT = (
    "You are the Troubleshooter (the mode is ON in infrastructure/agents/CONDUCTOR.md; only the user switches it "
    "off). Read src/RimMandrake/rimflow/roles/conductor_cards/troubleshooter.md if this window has not read it. "
    "Then do the wake, in three steps:\n"
    "1. Read the state: the pipeline screen (./now), the last tip check pass, the load per CPU of each machine, the "
    "running runs.\n"
    "2. Fix the one worst thing that stands between a mod and its next verdict, with your own hands, test first.\n"
    "3. Confirm, in the running system, the fix of the wake before.\n"
    "Tell him plainly: what moved, what you fixed, what is still stuck, what you got wrong. Schedule no wakeup of "
    "your own for this: rm-troubleshooter-prod.timer sends this prod every 15 minutes.")


def mode(role_file=None):
    """-> True (the line says ON), False (it says another word), or raises LookupError naming why it could not look."""
    path = role_file or ROLE_FILE
    try:
        with open(path, encoding="utf-8") as fh:
            m = _LINE.search(fh.read())
    except OSError as e:
        raise LookupError("%s is unreadable: %s" % (path, e))
    if not m:
        raise LookupError("%s holds no `troubleshooter.md`: line" % path)
    return m.group(1).rstrip(".").upper() == "ON"


def pending_path(root=None):
    return os.path.join(W.wake_dir(root), "pending", "%s.json" % UNIT)


def post(root=None, role_file=None, now=None):
    """-> (exit code, one line). Writes or removes the one pending prod."""
    try:
        on = mode(role_file)
    except LookupError as e:
        return 1, "COULD NOT LOOK: %s" % e
    path = pending_path(root)
    if not on:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        except OSError as e:
            return 1, "FAILED: the mode is off and the waiting prod %s could not be removed: %s" % (path, e)
        return 0, "MODE OFF: nothing posted"
    rec = {"unit": UNIT, "kind": W.PROD_KIND, "state": "prod", "result": None, "item": None, "owed": "",
           "at": now or time.time(), "report": {"text": TEXT}}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        doorbell._write_json_atomic(path, rec)
    except OSError as e:
        return 1, "FAILED: %s could not be written: %s" % (path, e)
    return 0, "POSTED %s" % path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("post", help="write the one pending prod while the mode is ON")
    sub.add_parser("show", help="print the mode and whether a prod waits; changes nothing")
    a = ap.parse_args(argv)
    if a.cmd == "post":
        rc, line = post()
        print(line)
        return rc
    try:
        on = mode()
    except LookupError as e:
        print("COULD NOT LOOK: %s" % e)
        return 1
    print("mode %s; a prod %s (%s)" % ("ON" if on else "off", "waits" if os.path.exists(pending_path()) else
                                       "does not wait", pending_path()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
