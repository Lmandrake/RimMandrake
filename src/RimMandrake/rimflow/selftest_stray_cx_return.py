#!/usr/bin/env python3
"""selftest_stray_cx_return: the return sweep frees a stranded Codex clone, and only a cx- clone
(OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-07: cx-harness-repair-cause-4c678ad7 kept a duplicate commit for 40 min).

A fake returner and a fake stranded list; nothing outside a temp dir is touched."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import job_clone_return as J  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:400] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def main():
    calls = []

    def fake(path, job, item=None):
        calls.append((path, str(job), item))
        return {"status": "freed"} if "good" in path else {"status": "kept", "reason": "process 1 names the clone"}

    lines = J.return_strays(["/s/BENCH/cx-good-1", "/s/BENCH/cx-busy-2", "/s/BENCH/not-a-codex-clone-3"], returner=fake)
    check("only cx- clones are returned", [c[0] for c in calls] == ["/s/BENCH/cx-good-1", "/s/BENCH/cx-busy-2"], calls)
    check("the item names the clone", calls and calls[0][2] == "STRAY_CX_GOOD_1", calls)
    check("a freed clone and a kept clone are each said", len(lines) == 2 and "freed" in lines[0] and "kept (process 1" in lines[1], lines)
    check("the job folder is gone after the call", not any(os.path.isdir(c[1]) for c in calls), calls)

    def boom(path, job, item=None):
        raise RuntimeError("x")

    lines = J.return_strays(["/s/B/cx-a-1"], returner=boom)
    check("a returner that raises is said, never raised", len(lines) == 1 and "could not look" in lines[0], lines)
    check("an empty stranded list does nothing", J.return_strays([], returner=fake) == [])
    print("selftest_stray_cx_return: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
