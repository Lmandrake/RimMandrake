#!/usr/bin/env python3
"""Selftest for runner.run()'s list handling: it never writes FULL back (no restore step, the owner 2026-10-24) -- not
after a good swap and not after a swap_to_test_list() that raises with MINIMAL on -- and it neither swaps nor restores
on dry_run or MODCHECK_KEEP_MODLIST=1. Offline: every side effect is stubbed; no ModsConfig write."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import runner  # noqa: E402

FAILS = []


def ok(cond, what, got=None):
    print(("PASS  " if cond else "FAIL  ") + what + ("" if cond or got is None else "   got: %r" % (got,)))
    if not cond:
        FAILS.append(what)


def attempt(swap, find_mod_dir, env=None, dry_run=False):
    """Run runner.run with stubs; returns (calls, exception or None)."""
    calls = []
    names = ("swap_to_test_list", "restore_full", "find_mod_dir", "owns_game", "prune_uninstalled")
    real = {n: getattr(runner, n) for n in names}
    saved = os.environ.pop("MODCHECK_KEEP_MODLIST", None)
    if env:
        os.environ.update(env)

    def fake_swap(*a, **k):
        calls.append("swap")
        swap()

    runner.swap_to_test_list = fake_swap
    runner.restore_full = lambda *a, **k: calls.append("restore")
    runner.find_mod_dir = find_mod_dir
    runner.owns_game = lambda *a, **k: False          # never a real lock read, never a real game restart
    runner.prune_uninstalled = lambda *a, **k: []     # never the live ModsConfig
    err = None
    try:
        runner.run([("ToyMod", "X_ITEM")], dry_run=dry_run)
    except Exception as ex:  # noqa: BLE001 -- the test inspects whatever escaped
        err = ex
    finally:
        for n, f in real.items():
            setattr(runner, n, f)
        os.environ.pop("MODCHECK_KEEP_MODLIST", None)
        if saved is not None:
            os.environ["MODCHECK_KEEP_MODLIST"] = saved
    return calls, err


def boom_after_minimal():
    raise RuntimeError("compose_test_list read-back missing ['x.y'] (MINIMAL already applied)")


def boom_find(m):
    raise RuntimeError("no mod dir for " + m)


# 1. the swap itself raises after MINIMAL is applied: no restore, and the error must surface
calls, err = attempt(boom_after_minimal, boom_find)
ok(calls == ["swap"], "swap raising after MINIMAL: no restore_full", calls)
ok(isinstance(err, RuntimeError) and "read-back" in str(err), "the swap's own error propagates", err)

# 2. swap succeeds, the next step fails: no restore
calls, err = attempt(lambda: None, boom_find)
ok(calls == ["swap"], "failure after a good swap: no restore_full", calls)
ok(isinstance(err, RuntimeError) and "no mod dir" in str(err), "the later error propagates", err)

# 3. MODCHECK_KEEP_MODLIST=1: neither swap nor restore
calls, err = attempt(lambda: None, boom_find, env={"MODCHECK_KEEP_MODLIST": "1"})
ok(calls == [], "KEEP_MODLIST never swaps or restores", calls)

# 4. dry_run: neither swap nor restore (the stubbed find_mod_dir may or may not be reached)
calls, err = attempt(lambda: None, boom_find, dry_run=True)
ok("swap" not in calls and "restore" not in calls, "dry_run never swaps or restores", calls)

# 5. HARNESS_REPAIR_CAUSE_17704C88_2: swap_to_test_list and restore_full invoke MODLIST_SWAP directly
#    under sys.executable even on Windows (os.name == "nt"), never shelling through wsl.exe (which
#    timed out with Wsl/Service/WSAETIMEDOUT on SteveDesktop). STAYS GREEN: py_cmd still uses wsl.exe
#    on Windows for POSIX-only scripts like rimflow.
import subprocess
from unittest.mock import patch


class _OkProc:
    returncode = 0
    stdout = "ok"
    stderr = ""


recorded = []


def _record_run(argv, **kwargs):
    recorded.append((list(argv), kwargs))
    return _OkProc()


with patch.object(runner.os, "name", "nt"), patch.object(subprocess, "run", side_effect=_record_run):
    runner.swap_to_test_list()
    runner.restore_full()
    posix_cmd = runner.py_cmd(r"D:\RimMandrake\src\RimMandrake\rimflow\cli.py", "show", "X_1")

swap_argv, swap_kw = recorded[0]
rest_argv, rest_kw = recorded[1]
ok(swap_argv == [sys.executable, runner.MODLIST_SWAP, "--minimal", "--apply"]
   and swap_kw.get("encoding") == "utf-8"
   and (swap_kw.get("env") or {}).get("PYTHONUTF8") == "1"
   and (swap_kw.get("env") or {}).get("PYTHONIOENCODING") == "utf-8",
   "swap_to_test_list runs modlist_swap directly via sys.executable (no wsl.exe) with UTF-8 env on Windows",
   (swap_argv, swap_kw.get("encoding"), (swap_kw.get("env") or {}).get("PYTHONUTF8")))
ok(rest_argv == [sys.executable, runner.MODLIST_SWAP, "--restore", "--apply"]
   and rest_kw.get("encoding") == "utf-8",
   "restore_full runs modlist_swap directly via sys.executable (no wsl.exe) on Windows",
   (rest_argv, rest_kw.get("encoding")))
ok(posix_cmd == ["wsl.exe", "python3", "/mnt/d/RimMandrake/src/RimMandrake/rimflow/cli.py", "show", "X_1"],
   "STAYS GREEN: py_cmd still routes POSIX-only scripts through wsl.exe python3 on Windows", posix_cmd)

print("\n%d failure(s)" % len(FAILS) if FAILS else "\nALL PASS")
sys.exit(1 if FAILS else 0)
