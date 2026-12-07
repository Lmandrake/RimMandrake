#!/usr/bin/env python3
"""Stop hook, the Claude Code adapter for stop_hold.py (the filing gate's last door:
item RIMMANDRAKE_REFUSE_FILING_WITHOUT_EVIDENCE_WHY_NOT_FIX_IT_NOW; slice 33
RIMMANDRAKE_BUILD_STOP_HOLD_THREE_HARNESSES_START_CANARY; pages
design/specs/2026-11-24-filing-gate/boundary.md and
design/specs/2026-12-07-stop-hold-three-harnesses/boundary.md).

Active only in a run with a unit (RM_ROLE_UNIT); otherwise exit 0, silent.
  RM_DISPATCHER_STATE  the state folder that holds filing_refusals/<unit>.jsonl (default doorbell.DEFAULT_STATE)
  RM_STOP_BLOCKS_DIR   where the per-unit counter lives (default: the temp dir, a role run's own TMPDIR)
Blocks at most MAX_BLOCKS (3) times per unit; the next stop lets the run end and says so on stderr (the run-end text
still names each refusal). Always exit 0; a block is {"decision": "block", "reason": ...} on stdout.
Tests: selftest_filing_refusal_before_stop.py, selftest_stop_hold.py, selftest_order_signals.py.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))

import stop_hold as SH  # noqa: E402

MAX_BLOCKS = SH.MAX_BLOCKS
counter_path = SH.counter_path
blocks_so_far = SH.blocks_so_far


def main(stdin_text, env=None):
    return SH.run_hook("claude", stdin_text=stdin_text, env=env)


if __name__ == "__main__":
    sys.exit(main(sys.stdin.read()))
