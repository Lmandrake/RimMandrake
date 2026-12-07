#!/usr/bin/env python3
"""Acceptance for RIMMANDRAKE_PREFLIGHT_PY_PASSES_A_TEST_TABLE_THAT_THE: preflight.py refuses a test table whose bars
lack the true/false runnable-today flags (every_decider_runnable_today, offline_green_today, any_test_runnable_today)
or that maturation._table_runnable refuses, routing to Stage 2, and its boundary page carries the promise."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(RIMFLOW, "..", "..", ".."))
if RIMFLOW not in sys.path:
    sys.path.insert(0, RIMFLOW)

import selftest_preflight as SP  # noqa: E402

PAGE = os.path.join(REPO, "design", "specs", "2026-12-05-preflight-one-program", "boundary.md")


def main():
    SP.FAILS.clear()
    SP.t_a_table_missing_runnable_flags_routes_to_stage_two()
    with open(PAGE, encoding="utf-8") as fh:
        text = fh.read()
    SP.ok("**a-table-missing-runnable-flags-routes-to-stage-two.**" in text,
          "boundary.md carries promise a-table-missing-runnable-flags-routes-to-stage-two")
    print("%s: %d failed" % ("FAIL" if SP.FAILS else "ALL PASS", len(SP.FAILS)))
    return 1 if SP.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
