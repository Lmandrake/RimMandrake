#!/usr/bin/env python3
"""selftest_stray_cx_return: the return sweep frees a stranded Codex clone, and only a cx- clone
(OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-07: cx-harness-repair-cause-4c678ad7 kept a duplicate commit for 40 min).

A fake returner and a fake stranded list; nothing outside a temp dir is touched."""
import importlib.machinery
import importlib.util
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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

    # rm-clone-return.service runs detached_helper.py return --all with only rimflow/ on sys.path (no Utils/).
    utils_real = os.path.realpath(os.path.join(HERE, "..", "Utils"))
    saved_path, saved_mod = list(sys.path), sys.modules.pop("scratch_clone", None)
    sys.path[:] = [p for p in sys.path if os.path.realpath(p) != utils_real]

    class _ScratchFinder:
        def find_spec(self, fullname, path, target=None):
            if fullname != "scratch_clone":
                return None
            real = importlib.machinery.PathFinder.find_spec("scratch_clone", sys.path)
            if real is None:
                return None
            return importlib.util.spec_from_loader("scratch_clone", _ScratchLoader())

    class _ScratchLoader:
        def create_module(self, spec):
            mod = types.ModuleType("scratch_clone")
            mod.scratch_stranded = lambda: {"stranded": ["/s/BENCH/cx-good-default"]}
            return mod

        def exec_module(self, module):
            pass

    finder = _ScratchFinder()
    sys.meta_path.insert(0, finder)
    try:
        default_lines = J.return_strays(returner=fake)
    finally:
        sys.meta_path.remove(finder)
        sys.modules.pop("scratch_clone", None)
        if saved_mod is not None:
            sys.modules["scratch_clone"] = saved_mod
        sys.path[:] = saved_path
    check("default stranded lookup imports scratch_clone without Utils on sys.path",
          default_lines == ["stray cx-good-default: freed"], default_lines)

    # Waste read 102: return_clone put Utils/ on sys.path again on every call (the hourly sweep calls it once per clone).
    import tempfile
    job = tempfile.mkdtemp(prefix="w102-")
    try:
        J.return_clone("/nonexistent/cx-w102", __import__("pathlib").Path(job))
        before = len(sys.path)
        for _ in range(5):
            J.return_clone("/nonexistent/cx-w102", __import__("pathlib").Path(job))
        J.return_strays(["/nonexistent/cx-w102"])
    finally:
        os.rmdir(job)
    utils_entries = [p for p in sys.path if os.path.realpath(p) == utils_real]
    check("repeated returns add no sys.path entry", len(sys.path) == before and len(utils_entries) == 1,
          (len(sys.path) - before, len(utils_entries)))

    print("selftest_stray_cx_return: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
