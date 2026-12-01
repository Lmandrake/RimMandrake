#!/usr/bin/env python3
"""No wrapper of the FlowWorks C# SelfTest suite sets its own deadline below the runner's hang guard.

Item SELFTEST_FIX_SWIM_SHORE_REACH_QNSJ. The 2026-12-01 nightly read selftest_swim_shore_reach.py as CRASH: its call
of selftest_flowworks_stock.py carried `timeout=580`, and the stock suite took longer (it builds the whole SelfTest
project, and waits on the shared dotnet_lock behind other dotnet builds: 720 s was not enough in the 2026-11-03
nightly). The wrapper raised TimeoutExpired, so a slow pass read as a crash. The runner's one hang guard
(run_selftests.PER_TEST_TIMEOUT_S, design/specs/2026-11-22-selftest-deadline/boundary.md) ends a test that spins, and
reads it UNMEASURED; no wrapper makes that guard tighter.

The check: in every tracked selftest*.py, each subprocess call whose argv names the stock suite passes no `timeout=`,
or a literal at or above PER_TEST_TIMEOUT_S. A timeout that is not a literal reads red (it cannot be shown safe).
Its can-fail case: a planted `timeout=580` call reads red.

    python3 src/RimMandrake/FlowWorks/selftest_stock_wrapper_deadline.py      exit 0 all hold, 1 a wrapper is tight
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src" / "RimMandrake" / "Utils"))
from run_selftests import PER_TEST_TIMEOUT_S  # noqa: E402

SUITE = "selftest_flowworks_stock.py"   # the script's file name: a git grep for the bare word is not a call of it
CALLS = {"run", "check_output", "check_call", "call", "Popen"}


def tight_calls(src: str, name: str) -> list[str]:
    """Calls of the stock suite in src whose own deadline is below the hang guard (empty = none)."""
    tree = ast.parse(src)
    # names bound to an expression that names the stock suite (STOCK = HERE / ... / "selftest_flowworks_stock.py")
    aliases = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) and SUITE in ast.unparse(n.value)
               for t in n.targets if isinstance(t, ast.Name)}
    out = []
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and n.args and isinstance(n.func, (ast.Attribute, ast.Name))
                and (n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id) in CALLS):
            continue
        argv = ast.unparse(n.args[0])
        if SUITE not in argv and not any(
                isinstance(x, ast.Name) and x.id in aliases for x in ast.walk(n.args[0])):
            continue
        for k in n.keywords:
            if k.arg != "timeout":
                continue
            v = k.value
            if isinstance(v, ast.Constant) and v.value is None:
                continue
            if isinstance(v, ast.Constant) and isinstance(v.value, (int, float)) and v.value >= PER_TEST_TIMEOUT_S:
                continue
            out.append("%s:%d: timeout=%s on the stock suite (hang guard %d s)" % (name, n.lineno, ast.unparse(v),
                                                                                  PER_TEST_TIMEOUT_S))
    return out


PLANTED = '''import subprocess, sys
STOCK = HERE / "selftest_flowworks_stock.py"
r = subprocess.run([sys.executable, str(STOCK), "--only", "X*"], capture_output=True, timeout=580)
'''


def main() -> int:
    fails = []
    if not tight_calls(PLANTED, "planted"):
        fails.append("can-fail: a planted timeout=580 call of the stock suite reads green")
    if tight_calls(PLANTED.replace("timeout=580", "timeout=None"), "planted-none"):
        fails.append("a timeout=None call reads red")
    if tight_calls('subprocess.run(["git", "grep", "-l", "selftest_flowworks_stock"], timeout=60)', "planted-grep"):
        fails.append("a git grep for the suite's name reads as a call of the suite")
    r = subprocess.run(["git", "-C", str(ROOT), "grep", "-l", "selftest_flowworks_stock", "--", "src/**/selftest*.py"],
                       capture_output=True, text=True, timeout=600)
    files = r.stdout.split()
    if r.returncode != 0 or not files:
        print("FAIL: could not list the wrappers (git grep rc=%d): UNMEASURED" % r.returncode)
        return 1
    for rel in files:
        fails += tight_calls((ROOT / rel).read_text(encoding="utf-8"), rel)
    for f in fails:
        print("FAIL " + f)
    if fails:
        return 1
    print("PASS: %d files name the stock suite; no call of it sets a deadline below the %d s hang guard; "
          "a planted timeout=580 reads red" % (len(files), PER_TEST_TIMEOUT_S))
    return 0


if __name__ == "__main__":
    sys.exit(main())
