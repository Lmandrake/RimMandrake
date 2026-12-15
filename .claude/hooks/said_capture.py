#!/usr/bin/env python3
"""UserPromptSubmit hook: his typed message is recorded by a program before the model starts
(design/specs/2026-12-14-his-words-stay-open/boundary.md). Only the Conductor window (AGENT_SEAT BENCH, no
RM_ROLE_UNIT) records; it prints the message's key and any entry the last reply left unbound. Logic:
src/RimMandrake/rimflow/said.py (prompt_hook_main). A failure never blocks his message: exit 0 always."""
import os
import sys

if (os.environ.get("AGENT_SEAT") or "").strip().upper() != "BENCH" or (os.environ.get("RM_ROLE_UNIT") or "").strip():
    sys.exit(0)
try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "RimMandrake",
                                    "rimflow"))
    import said
    said.prompt_hook_main()
except Exception as e:  # noqa: BLE001 - a hook never blocks his message
    sys.stderr.write("said_capture: %s: %s\n" % (type(e).__name__, e))
sys.exit(0)
