#!/usr/bin/env python3
"""selftest_ops_watch_tokentalk_retired.py — the token-talk family is gone and its old series are not silent
(TOKENTALK_SILENT_RETIRE_GHOST_SERIES; deleted 2026-12-11, design/specs/2026-12-11-waste-reads/ops_watch.md).

The family measured nobody (no seat and no role left). Its keys stay in last_measured.json and old episodes, so it is a
REMOVED family: nothing reads them as silent or "no longer reported", and an alarm of it leaves.

    python3 src/RimMandrake/Utils/selftest_ops_watch_tokentalk_retired.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
TMP = tempfile.mkdtemp(prefix="selftest_ops_watch_tokentalk_retired_")
os.environ["RM_OPS_WATCH_DIR"] = TMP
import ops_watch as ow  # noqa: E402

FAILS = []
NOW = 1_800_000_000.0
HOUR = 3600


def ok(cond, what, got=None):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  got: %r" % (got,)))
    if not cond:
        FAILS.append(what)


def main():
    R = ow.load_rules()
    ok("tokentalk" not in ow.ORDER and "tokentalk" not in ow.COLLECTORS and "tokentalk" not in ow.FAMILIES,
       "1: no pass measures a token-talk family")
    ghosts = ["tokentalk.BENCH.share", "tokentalk.commits.BENCH.share", "tokentalk.role.arbiter.share"]
    lm = {k: NOW - 30 * HOUR for k in ghosts}
    flags = [f for f in ow.andon({}, {}, lm, R, NOW) if str(f.get("key")).startswith("tokentalk.")]
    ok(not flags, "2: its old keys raise no silent or gone flag", flags)
    ok(not [t for t in R["targets"] if t["key"].startswith("tokentalk.")]
       and not [k for k in list(R["run"]["keys"]) + list(R["silent"]["per_key"]) if k.startswith("tokentalk.")],
       "3: the rules name no tokentalk key")
    ok(ow.tt_regex(R).search("save tokens") is not None, "4: the word list the blind digest reads is still there")
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(rc)
