#!/usr/bin/env python3
"""Acceptance for RIMMANDRAKE_FIND_WRITER_OF_NO_COMMIT_BYTES_IN_DISPATCH_RUNNER:
publish.py's branch moves (rebase, _carry_landed_repair, _end_on_main) preserve a runner clone's verified overlay
and serialize on rm-seat-sync.lock, so later upstream hunks are never 3-way merged onto overlaid pointer bytes."""
import os
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
TEST = os.path.join(REPO, "src", "RimMandrake", "Utils", "selftest_test_budgets.py")
CASE = "t_runner_publish_keeps_verified_code"

r = subprocess.run([sys.executable, TEST, CASE], cwd=REPO, capture_output=True, text=True,
                   timeout=180)  # budget: danger=a hung git fixture holds the check; longest=3 s; 60x
out = (r.stdout or "") + (r.stderr or "")
if r.returncode != 0 or f"PASS {CASE}" not in out:
    sys.stdout.write(out)
    sys.exit(1)
print(f"PASS {CASE}")
