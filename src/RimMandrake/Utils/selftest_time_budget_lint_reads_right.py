#!/usr/bin/env python3
"""selftest_time_budget_lint_reads_right.py -- time_budget_lint reads a JSON-lines file, a tag above a multi-line call,
and tells a count from a time.

    python3 src/RimMandrake/Utils/selftest_time_budget_lint_reads_right.py

Danger guarded: three readings of the lint refused ./publish for no budget fault, and lessons taught agents to bend their
code around them (lessons time-budget-lint-parses-every-json, -reads-budget-tag, -py-reads-constant):
- a .json file of one record per line failed the tree check (JSONDecodeError: Extra data);
- a `# budget:` tag above `r = subprocess.run(` was not seen when `timeout=` sat on a later line of the call;
- a new file not yet added to git was not read when the lint ran alone, so it read green in the clone and red at
  ./publish (lesson time-budget-lint-py-could-not);
- `FRESH_EVERY = 10`, a launch count, was refused as a time budget with no hint that naming its unit ends the refusal.
Offline: the lint's readers are fed text.
"""
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time_budget_lint as L  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


try:
    got = L.budgets_in_json("x/rows.json", '{"a": 1, "timeout_s": 30}\n{"b": 2}\n')
    ok([b.name for b in got] == ["timeout_s"], "a JSON-lines .json is read line by line (got %r)" % [b.name for b in got])
except ValueError as e:
    ok(False, "a JSON-lines .json is read line by line (raised %s)" % e)
try:
    L.budgets_in_json("x/bad.json", '{"a": 1,\n')
    ok(False, "a .json that is neither JSON nor JSON lines still reads as unreadable")
except ValueError:
    ok(True, "a .json that is neither JSON nor JSON lines still reads as unreadable")

src = ('import subprocess\n'
       'def f():\n'
       '    # budget: danger=a hung git holds the tick; evidence=x; longest=12s (r)\n'
       '    r = subprocess.run(["git", "status"],\n'
       '                       capture_output=True,\n'
       '                       timeout=300)\n')
got = L.budgets_in_py("x/a.py", src)
ok(len(got) == 1 and "danger=a hung git" in got[0].tag,
   "a tag above the call's first line covers timeout= on a later line (tag %r)" % (got[0].tag if got else None))
src2 = ('import subprocess\n'
        'def f():\n'
        '    r = subprocess.run(["git", "status"],\n'
        '                       timeout=300)  # budget: class=call\n')
got = L.budgets_in_py("x/a.py", src2)
ok(len(got) == 1 and got[0].tag == "class=call", "a tag on the timeout= line still reads alone (tag %r)" % (got[0].tag if got else None))

reds = L.judge(L.budgets_in_py("x/a.py", "FRESH_EVERY = 10\n"), {})
ok(len(reds) == 1 and "FRESH_EVERY_COUNT" in reds[0], "a refused number is told how to say it is no time (red %r)" % reds)
with tempfile.TemporaryDirectory() as repo:
    os.makedirs(os.path.join(repo, "src", "x"))
    for name in ("old.py", "new.py", "skip.txt"):
        open(os.path.join(repo, "src", "x", name), "w").close()
    subprocess.run(["git", "init", "-q", repo], check=True, timeout=60)   # budget: fixture
    subprocess.run(["git", "-C", repo, "add", "src/x/old.py"], check=True, timeout=60)   # budget: fixture
    with patch.object(L.shared_lists, "need_pipeline_tests", return_value={"pipeline_files": ["src/x/*.py"]}), \
            patch.object(L, "ALSO", ()):
        got = sorted(L.scope_files(repo))
    ok(got == ["src/x/new.py", "src/x/old.py"], "a new file not yet added to git is in scope (got %r)" % got)
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
