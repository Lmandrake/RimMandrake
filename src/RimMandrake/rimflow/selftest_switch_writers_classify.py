#!/usr/bin/env python3
"""selftest_switch_writers_classify.py: ./publish refuses a new code site that writes an unclassed switch row (promise
an-unclassed-switch-off-is-refused-at-publish of design/specs/2026-12-15-temporary-stop/boundary.md). It runs on a change
to any Python file of rimflow or Utils, because a new writer can be any of them; about 1 s.

    python3 src/RimMandrake/rimflow/selftest_switch_writers_classify.py      exit 0 clean, 1 a site named
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import temporary_stop as TS  # noqa: E402

if __name__ == "__main__":
    hits = TS.publish_scan()
    print("\n".join(hits) if hits else "PASS every writer of a switch row classifies it")
    sys.exit(1 if hits else 0)
