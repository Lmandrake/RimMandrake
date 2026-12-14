#!/usr/bin/env python3
"""selftest_stray_cx_return: the return sweep frees a stranded Codex clone, and only a cx- clone
(OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-07: cx-harness-repair-cause-4c678ad7 kept a duplicate commit for 40 min).

A fake returner and a fake stranded list; nothing outside a temp dir is touched."""
import importlib.machinery
import json
import importlib.util
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import job_clone_return as J  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:400] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def _git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                   capture_output=True, stdin=subprocess.DEVNULL)


def ended_job_retry():
    """An ended job whose own return kept its clone is returned again when the gate reads clean (2026-12-13: 18 ended
    Codex clones, about 50 GB, kept because a publish check tree borrowed each at its job's end, waited 24 h for the
    reaper; RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY)."""
    if not hasattr(J, "ended_kept"):
        check("ended jobs: job_clone_return has ended_kept, retry_gate and return_ended", False, "missing")
        return
    with tempfile.TemporaryDirectory() as d:
        root, scratch = Path(d, "jobs"), Path(d, "scratch", "BENCH")
        scratch.mkdir(parents=True)

        def job(key, status, clone_name, make_clone=True, raw=None):
            j = root / key
            j.mkdir(parents=True)
            c = scratch / clone_name
            if make_clone:
                (c / ".git").mkdir(parents=True)
            text = raw if raw is not None else json.dumps({"clone": str(c), "clone_return": {"status": status, "reason": "r"}})
            if status is not None:
                (j / "done.json").write_text(text)
            return str(c), j

        kept = job("a", "kept", "cx-kept-1")
        job("b", "freed", "cx-freed-2")
        job("c", None, "cx-running-3")                      # no done.json: the job has not ended
        job("d", "kept", "cx-gone-4", make_clone=False)     # the clone is gone already
        job("e", "kept", "cx-bad-5", raw="{not json")
        found, said = J.ended_kept(root)
        check("ended jobs: only an ended job whose return kept a standing clone is found",
              [(c, j.name) for c, j in found] == [(kept[0], "a")], found)
        check("ended jobs: an unreadable done.json is said as could not look",
              len(said) == 1 and "could not look" in said[0] and " e:" in said[0], said)

        calls = []

        def ret(c, j, item=None):
            calls.append(c)
            return {"status": "freed"}

        lines = J.return_ended([kept], returner=ret, gate=lambda c, j: None)
        check("ended jobs: a clean gate returns the clone again", calls == [kept[0]] and "freed" in lines[0], (calls, lines))
        check("ended jobs: a freed retry leaves its receipt in the job folder",
              json.loads((kept[1] / "clone_retry.json").read_text()).get("status") == "freed")
        calls.clear()
        lines = J.return_ended([kept], returner=ret, gate=lambda c, j: "borrowed by x")
        check("ended jobs: a gate that says why keeps the clone for the reaper, and says why",
              calls == [] and "waits for the reaper (borrowed by x)" in lines[0], lines)

        def boom(c, j):
            raise RuntimeError("git fetch: no network")

        lines = J.return_ended([kept], returner=ret, gate=boom)
        check("ended jobs: a gate that raises keeps the clone", calls == [] and "could not look" in lines[0], lines)
        check("ended jobs: nothing ended does nothing", J.return_ended([], returner=ret, gate=lambda c, j: None) == [])

        # The real gate on real repositories: an origin, a clone of it, one fake borrower map.
        origin = Path(d, "origin")
        origin.mkdir()
        _git(origin, "init", "-q", "-b", "main")
        (origin / "a.txt").write_text("a\n")
        _git(origin, "add", "a.txt")
        _git(origin, "commit", "-q", "-m", "a")
        real = scratch / "cx-real-6"
        _git(d, "clone", "-q", str(origin), str(real))
        jobdir = root / "f"
        jobdir.mkdir()

        class NoBorrows:
            hold = []

            @staticmethod
            def of(c):
                return []

        class Borrowed(NoBorrows):
            @staticmethod
            def of(c):
                return ["/k/rm-treecheck-text borrows objects from it"]

        check("gate: a clean pushed clone of an ended job may go", J.retry_gate(str(real), jobdir, NoBorrows) is None,
              J.retry_gate(str(real), jobdir, NoBorrows))
        why = J.retry_gate(str(real), jobdir, Borrowed)
        check("gate: a borrowed clone waits", bool(why) and "borrows" in why, why)
        (real / "art.png").write_bytes(b"\x89PNG generated art")
        why = J.retry_gate(str(real), jobdir, NoBorrows)
        check("gate: an untracked file with bytes (generated art) waits", bool(why) and "untracked byte" in why, why)
        (real / "art.png").unlink()
        (real / "stage.lock").write_bytes(b"")
        check("gate: a 0-byte lock file holds nothing", J.retry_gate(str(real), jobdir, NoBorrows) is None)
        (real / "a.txt").write_text("changed\n")
        why = J.retry_gate(str(real), jobdir, NoBorrows)
        check("gate: a tracked change waits", bool(why) and "tracked change" in why, why)
        _git(real, "commit", "-q", "-am", "local only")
        why = J.retry_gate(str(real), jobdir, NoBorrows)
        check("gate: a commit not on origin/main waits", bool(why) and "origin/main" in why, why)
        (origin / "a.txt").write_text("changed\n")       # ./publish lands the same patch under a new hash
        _git(origin, "commit", "-q", "-am", "landed by publish")
        check("gate: once that commit's patch is on origin/main the clone may go", J.retry_gate(str(real), jobdir, NoBorrows) is None)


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

    ended_job_retry()
    print("selftest_stray_cx_return: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
