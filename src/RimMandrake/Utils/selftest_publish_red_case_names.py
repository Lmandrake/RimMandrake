#!/usr/bin/env python3
"""Exercise publish's red comparison with planted output, without running a publish."""
import contextlib
from pathlib import Path
import tempfile
from unittest.mock import patch

import publish


OLD_CASE = "before: the text names each fault and its repair, and says nothing started"
NEW_CASE = "before: a repaired brief is read again and returns only what is left"


def held(case, load, quoted=False):
    # The prose selftest prints the captured launch output in parentheses, using both %s and %r.
    output = (f"HELD: the load on bench (1 min {load}, 5 min 15.8, 15 min 14.5 on 16 cores) "
              "is at or over its line of 14 (0.875 per core, list_dispatch.json machine_load_per_core)\n")
    return f"FAIL {case} ({repr(output) if quoted else output})\n"


def compare(base_output, head_output, head_rc):
    check = {"test": "selftest_guiding_prose.py"}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp, "base")
        base.mkdir()
        (base / check["test"]).touch()

        def run_one(c, tree):
            rc, output = (1, base_output) if tree == str(base) else (head_rc, head_output)
            return c, rc, output, 0.0

        with patch.object(publish, "_head_rerun_tree", return_value=contextlib.nullcontext(tmp)), \
                patch.object(publish, "full_head_tree", return_value=contextlib.nullcontext(str(base))), \
                patch.object(publish, "_short_head", return_value="head"):
            return publish.split_pre_existing(tmp, ("1234567890", None), [(check, head_output, head_rc)], run_one)


def timed(clock, what="a stop on ModA"):
    return ('Traceback (most recent call last):\n  File "fixture.py", line 3, in <module>\n'
            'fixture.Stopped: OFF by pipe (act ct_000035 at 2026-12-16 %s PST): %s\n' % (clock, what))


def main():
    old, changed = held(OLD_CASE, "20.3"), held(OLD_CASE, "29.7")
    added = held(NEW_CASE, "29.7")
    crash = 'Traceback (most recent call last):\n  File "fixture.py", line 3, in <module>\nRuntimeError: boom\n'
    cases = [
        ("same prose case with a different load is pre-existing", old, changed, 1, None),
        ("quoted load diagnostics are also pre-existing", held(OLD_CASE, "20.3", quoted=True),
         held(OLD_CASE, "29.7", quoted=True), 1, None),
        ("new prose case sharing the old case's prefix refuses", old, changed + added, 1, NEW_CASE),
        ("a repaired case can lower the summary count", old + added + "FAIL: 2 failure(s)\n",
         changed + "FAIL: 1 failure(s)\n", 1, None),
        ("a delimited case keeps its name when its details change", "FAIL launch case 1001  load is high\n",
         "FAIL launch case 1001  waited 3 of 9 rounds\n", 1, None),
        ("different numbered case names still refuse", "FAIL launch case 1001  load is high\n",
         "FAIL launch case 1002  load is high\n", 1, "launch case 1002"),
        ("a bare case name keeps its full number", "FAIL launch case 1001\n", "FAIL launch case 1002\n", 1,
         "launch case 1002"),
        ("legacy case labels keep short numbers", "FAIL took 3 of 9 rows\n", "FAIL took 4 of 9 rows\n", 1,
         "took 4 of 9 rows"),
        ("an additional occurrence of the same case still refuses", old, changed + changed, 1, OLD_CASE),
        ("the same traceback and case with a new load are pre-existing", old + crash, changed + crash, 1, None),
        ("a new traceback still refuses", old, changed + crash, 1, "crash: RuntimeError: boom"),
        # selftest_whole_jobs.py crashed the same way on origin/main and at the door of the hold-reading fix of
        # RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX (2026-12-16): its message carries the clock
        # time of the stop act ("12:27:25 PM PST" vs "12:27:53 PM PST"), and the door refused it as new.
        ("the same traceback with a new clock time is pre-existing", old + timed("12:27:25 PM"),
         changed + timed("12:27:53 PM"), 1, None),
        ("a traceback with a new message and a new clock time still refuses", old + timed("12:27:25 PM"),
         changed + timed("12:27:53 PM", "a hold on ModB"), 1, "a hold on ModB"),
        ("a changed exit code still refuses", old, changed, 2, "exit 2"),
        ("an aggregate alone cannot prove a failure pre-existing", "FAIL: 1 failure(s)\n", "FAIL: 1 failure(s)\n",
         1, "no FAIL line and no traceback"),
    ]
    failed = 0
    for label, base, head, rc, new in cases:
        still, pre = compare(base, head, head_rc=rc)
        note = still[0][2] if still else ""
        if new is None:
            ok = not still and len(pre) == 1 and pre[0][1] == head
        else:
            ok = not pre and len(still) == 1 and new in note
            if new == NEW_CASE:
                ok = ok and OLD_CASE not in note and "29.7" in note
        print(("PASS " if ok else "FAIL ") + label + (f" ({note})" if note and not ok else ""))
        failed += not ok
    print(f"{'FAIL' if failed else 'PASS'}: {failed} failure(s)")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
