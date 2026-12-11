#!/usr/bin/env python3
"""the-lint-refuses-a-new-counter: failure_counter_lint refuses a planted counter, on fixtures and planted faults alone
(design/specs/2026-11-23-one-failure-classifier/boundary.md; the live tree is the lint's own row)."""
import contextlib
import io
import sys
import tempfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import failure_counter_lint as L  # noqa: E402

FAILS = []


def check(ok, what, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  -- %s" % (got,)))
    if not ok:
        FAILS.append(what)


# fixtures and planted faults alone: the live tree is the lint's own row in publish_tree_checks.json and the style
# door's reading of a change's files (one fault, one red: design/specs/2026-12-11-tests-earn-their-place/boundary.md)
with mock.patch.object(L, "files", return_value=[]), contextlib.redirect_stdout(io.StringIO()) as out:
    rc = L.main([])
check(rc == 2 and "COULD NOT LOOK" in out.getvalue(), "a scan that sees no file reads COULD NOT LOOK (exit 2)", rc)
NEW = "src/RimMandrake/Utils/testq/new_feed.py"
with mock.patch.object(L, "files", return_value=[NEW]), \
        mock.patch.object(L, "check", return_value=(["planted: a counter"], 1)), \
        contextlib.redirect_stdout(io.StringIO()) as out:
    rc = L.main([])
check(rc == 1 and "FAIL planted: a counter" in out.getvalue(), "main names a finding and exits 1", rc)
PLANTS = {
    "the visit feed's own counter of 2026-11-22": "FAILS_TO_STOP = 2\ndef waiting(fails, m, c):\n"
        "    return [x for x in c if fails.get(m, {}).get(x, 0) >= FAILS_TO_STOP]\n",
    "a classifier reference without a call": "def stop(fails):\n    classify = FC.count\n    return fails >= 2\n",
    "a tries cap": "MAX_TRIES = 6\ndef step(rec):\n    if rec['tries'] < MAX_TRIES:\n        return 'again'\n    return 'given up'\n",
    "a length of failures": "def stop(dead):\n    return len(dead) >= 3\n",
    "a config limit": "def stop(cfg, n_failed):\n    return n_failed > int(cfg.get('most', 2))\n",
    "the limit on the left": "def stop(strikes):\n    return 3 <= strikes\n",
    "a retry loop": "TRIES = 3\ndef go(do):\n    for attempt in range(TRIES):\n        if do():\n            return True\n    return False\n",
    "a run cap": "def stop(work, max_runs):\n    return len(work) >= max_runs\n",
    "a counter in a class": "class A:\n    def stop(self):\n        return self.attempts >= 2\n",
    "a counter beside a function that does call it": "def a(r):\n    return FC.read(r).counts\ndef b(fails):\n    return fails >= 2\n",
}
for what, text in PLANTS.items():
    bad, _ = L.check(listed={}, extra={NEW: text}, only=[NEW])
    check(len(bad) == 1 and NEW in bad[0] and "failure_class" in bad[0], "a planted counter is refused by name: " + what, bad[:3])
GREEN = {
    "it calls failure_class": "import failure_class as FC\ndef stop(rs):\n    n, left = FC.count(FC.of_run(r) for r in rs)\n    fails = n\n    return fails >= 2\n",
    "a time": "def due(now, failed_at, wait_s):\n    return now - failed_at >= wait_s\n",
    "any at all": "def red(fails):\n    return 1 if fails > 0 else 0\n",
    "no failure word": "def big(rows):\n    return len(rows) > 40\n",
}
for what, text in GREEN.items():
    bad, _ = L.check(listed={}, extra={NEW: text}, only=[NEW])
    check(not bad, "must stay green: " + what, bad[:2])
with tempfile.TemporaryDirectory() as repo:
    rules = Path(repo, "src/RimMandrake/Utils/pipeline_tests.d")
    rules.mkdir(parents=True)
    scope = (
        "src/RimMandrake/Utils/testq/visit_feed.py",
        "src/RimMandrake/rimflow/list_dispatch.py",
        "src/RimMandrake/rimflow/maturation_dispatch.py",
        "infrastructure/stevedesktop/worker.py",
        "custom/worker.py",
    )
    for rel in scope:
        path = Path(repo, rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    row = rules / "pipeline_files" / "custom.json"
    row.parent.mkdir()
    row.write_text('{"glob": "custom/worker.py"}', encoding="utf-8")
    check(L.files(repo) == sorted(scope), "the scan reads built-in and registered pipeline files", L.files(repo))
    bad, _ = L.check(repo=repo, listed={NEW + "::gone::attempt >= 3": 1})
    check(len(bad) == 1 and "stale" in bad[0], "a stale list entry is refused", bad)
counter = NEW + "::stop::attempt >= 3"
source = "def stop(attempt):\n    if attempt >= 3:\n        return False\n    return attempt >= 3\n"
bad, _ = L.check(listed={counter: 1}, extra={NEW: source}, only=[NEW])
check(len(bad) == 1 and counter.rsplit("::", 1)[1] in bad[0],
      "one more of a listed counter in the same function is refused", bad)
print("selftest_failure_counter_lint: %s" % ("FAIL %d" % len(FAILS) if FAILS else "OK"))
sys.exit(1 if FAILS else 0)
