#!/usr/bin/env python3
"""Stop hook: at the end of each reply of the Conductor window, capture each message he typed while the turn ran (it
lands only in the transcript), and mark this session's entries left unbound; the next prompt prints them with the
command that binds each; a later reply that leaves a marked entry unbound is held (exit 2) until it is bound or
released. All of this but the capture runs only while the switch is ON (`rimflow said switch`; no argument prints it).
Page: design/specs/2026-12-14-his-words-stay-open/boundary.md; logic: rimflow/said.py (stop_hook_main). Any failure
exits 0."""
import os
import sys

if (os.environ.get("AGENT_SEAT") or "").strip().upper() != "BENCH" or (os.environ.get("RM_ROLE_UNIT") or "").strip():
    sys.exit(0)
code = 0
try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "RimMandrake",
                                    "rimflow"))
    import said
    code = said.stop_hook_main()
except Exception as e:  # noqa: BLE001 - a hook never breaks the window
    sys.stderr.write("said_stop: %s: %s\n" % (type(e).__name__, e))
    code = 0
sys.exit(code)
