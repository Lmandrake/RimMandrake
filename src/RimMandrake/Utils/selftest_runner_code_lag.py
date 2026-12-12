#!/usr/bin/env python3
"""selftest_runner_code_lag.py -- a runner clone that runs old code is said and rung, apart from SEAT_CLONE_DIRT.

A runner clone (verified_pointer.py) runs the last-verified pointer's code under a newer HEAD: by the owner's card of
2026-12-04 ("Land first, pointer guards") its ` M` files are the pointer's committed bytes, not dirt. On 2026-12-12 the
tip check held the pointer from 10:34 to 12:53 PM PST while it bisected two reds; the Conductor read the overlay as a
rogue writer, restored the files twice, and saw them laid again (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN).
Nothing said that the runners ran old code, or for how long. This test pins:
  code_lag_counts_only_code      a data-only commit after the pointer is not old code; a code commit is, from its landing
  code_lag_zero_at_the_tip       a pointer at origin/main reads 0
  code_lag_could_not_look        an unknown pointer sha raises, never reads 0
  ops_reading_names_old_code     ops_watch's testing.runner_code_lag_min says "runs old code" with the pointer and minutes
  ops_rule_rings_past_the_line   the rule alarms over its line under its own tag, not SEAT_CLONE_DIRT
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import verified_pointer as VP  # noqa: E402
import time_budget as TB  # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(repo, *a, env=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                           *a], capture_output=True, text=True, check=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL,
                          env=e).stdout.strip()


def commit(repo, rel, text, at):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    git(repo, "add", "--", rel)
    stamp = "@%d +0000" % at
    git(repo, "commit", "-q", "-m", rel, env={"GIT_COMMITTER_DATE": stamp, "GIT_AUTHOR_DATE": stamp})
    return git(repo, "rev-parse", "HEAD")


def t_runner_fixture():
    from selftest_tests_read_no_live_settings import live_paths
    with open(__file__, encoding="utf-8") as source:
        ok(not live_paths(source.read()), "runner_fixture: no live settings paths in this regression")
    tmp = tempfile.mkdtemp(prefix="selftest_runner_code_lag_")
    try:
        repo = os.path.join(tmp, "r")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        now = time.time()
        p = commit(repo, "src/RimMandrake/Utils/a.py", "x = 1\n", int(now - 4 * 3600))
        commit(repo, "infrastructure/state/x.json", "{}\n", int(now - 3 * 3600))          # data: not old code
        c = commit(repo, "src/RimMandrake/rimflow/b.py", "y = 2\n", int(now - 150 * 60))   # code, 150 min ago
        commit(repo, "src/RimMandrake/FlowWorks/Mod.py", "z = 3\n", int(now - 60))         # a mod's build: not old code
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")

        lag = VP.code_lag(repo, p, now=now)
        ok(abs(lag["min"] - 150) < 1.5, "code_lag_counts_only_code: %.1f min, from the code commit (want 150)" % lag["min"])
        ok(lag["first"] == c and lag["commits"] == 1,
           "code_lag_counts_only_code: first %s, %d code commit(s) (want %s, 1)" % (lag["first"], lag["commits"], c))

        tip = git(repo, "rev-parse", "HEAD")
        lag0 = VP.code_lag(repo, tip, now=now)
        ok(lag0["min"] == 0 and lag0["first"] is None, "code_lag_zero_at_the_tip: %r" % (lag0,))

        try:
            VP.code_lag(repo, "0" * 40, now=now)
            ok(False, "code_lag_could_not_look: an unknown pointer read a number")
        except RuntimeError as e:
            ok(True, "code_lag_could_not_look: %s" % str(e)[:80])

        root = os.path.join(tmp, "rmroot")
        VP.write(p, root=root, why="tip check: test")
        import ops_watch as OW
        r = OW.runner_code_lag_reading(now, repo=repo, root=root)["testing.runner_code_lag_min"]
        ok(r["m"] == "MEASURED" and abs(r["v"] - 150) < 1.5, "ops_reading_names_old_code: %r" % (r,))
        said = (r.get("x") or {}).get("said", "")
        ok("runs old code" in said and p[:12] in said, "ops_reading_names_old_code: said %r" % said)
        lag_text = "%.0f min" % lag["min"]
        ok(lag_text in said, "ops_reading_names_old_code: expected %r in %r" % (lag_text, said))
        u = OW.runner_code_lag_reading(now, repo=repo, root=os.path.join(tmp, "none"))["testing.runner_code_lag_min"]
        ok(u["m"] == "UNMEASURED", "ops_reading_names_old_code: no pointer reads UNMEASURED, not 0: %r" % (u,))

        with open(os.path.join(HERE, "..", "rimflow", "fixtures", "settings", "Utils", "ops_watch_rules.json"), encoding="utf-8") as f:
            rules = json.load(f)
        rule = [x for x in rules.get("targets") or []
                if isinstance(x, dict) and x.get("key") == "testing.runner_code_lag_min"]
        ok(len(rule) == 1, "ops_rule_rings_past_the_line: one rule for testing.runner_code_lag_min")
        if rule:
            rr = rule[0]
            threshold = rr.get("value")
            ok(OW.is_num(threshold) and rr.get("title_field") == "said",
               "ops_rule_rings_past_the_line: expected a numeric threshold and the reading's title: %r" % rr)
            if OW.is_num(threshold):
                key = "testing.runner_code_lag_min"
                aid = "RUNNER_RUNS_OLD_CODE:" + key
                at_line = OW.target_state({key: dict(r, v=threshold)}, rules)
                over_line = OW.target_state({key: dict(r, v=threshold + 1)}, rules)
                ok(at_line == {aid: False}, "ops_rule_rings_past_the_line: at threshold: %r" % at_line)
                ok(over_line == {aid: True}, "ops_rule_rings_past_the_line: above threshold: %r" % over_line)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


def main():
    return t_runner_fixture()


if __name__ == "__main__":
    sys.exit(main())
