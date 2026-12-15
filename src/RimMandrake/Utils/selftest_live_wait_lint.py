#!/usr/bin/env python3
"""selftest_live_wait_lint.py - the promises of design/specs/2026-12-14-live-wait-lint/boundary.md, one t_ each.

Each test builds a throwaway git repo that holds live files and runs the real `live_wait_lint.py` against it with
RM_LIVE_WAIT_LINT_ROOT pointing there.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.join(HERE, "live_wait_lint.py")
LIVE = "src/RimMandrake/Fixture/live_scene.py"
BASELINE = "src/RimMandrake/Utils/live_wait_lint_baseline.json"
FAILS = []

STANDING = (
    "import time\n"
    "def scene(s):\n"
    "    time.sleep(3)\n"
    "    s.advance(6000)\n"
)


def check(ok, what, got=None):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True, timeout=60)


class Repo:
    def __init__(self, text=STANDING, baseline_from_tree=True):
        self.root = tempfile.mkdtemp(prefix="live_wait_")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        self.write(LIVE, text)
        if baseline_from_tree:
            rc, out = self.run("baseline")
            assert rc == 0, out
        self.commit("base")
        git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)

    def commit(self, msg):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg)

    def run(self, *args):
        env = dict(os.environ, RM_LIVE_WAIT_LINT_ROOT=self.root)
        r = subprocess.run([sys.executable, PROG, *args], capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def with_repo(text=STANDING, baseline_from_tree=True):
    def deco(fn):
        def run():
            repo = Repo(text, baseline_from_tree)
            try:
                fn(repo)
            finally:
                repo.close()
        run.__name__ = fn.__name__
        return run
    return deco


@with_repo()
def t_an_unmarked_fixed_wait_not_in_the_baseline_is_refused(repo):
    repo.write(LIVE, STANDING + "def more(s):\n    s.W.sleep(0.3)\n")
    rc, out = repo.run("check")
    check(rc == 1 and "FAIL: UNMARKED WAIT %s:6" % LIVE in out and "REPAIR:" in out,
          "a new fixed wait with no reason is refused with its REPAIR line", (rc, out))


@with_repo()
def t_an_unmarked_advance_over_the_line_not_in_the_baseline_is_refused(repo):
    repo.write(LIVE, STANDING + "LONG = 3000\ndef more(s, A):\n    looked(A.advance, s, LONG)\n"
                                "    s.run(until=4000)\n    call(s, 'jawa/safe_advance', ticks=2 * LONG)\n"
                                "    call(s, 'jawa/order_pawn', waitTicks=5500)\n"
                                "def watch(s, ticks=5000, *, extra_ticks=7000):\n    pass\n    t.wait_ticks(9000)\n")
    rc, out = repo.run("check")
    for line, ticks in ((7, 3000), (8, 4000), (9, 6000), (10, 5500), (11, 5000), (11, 7000), (13, 9000)):
        check("FAIL: UNMARKED ADVANCE %s:%d %d ticks" % (LIVE, line, ticks) in out,
              "an advance of %d ticks (line %d) over the line is refused" % (ticks, line), out)
    check(rc == 1 and out.count("REPAIR:") == 7, "each refused advance carries a REPAIR line", (rc, out))


@with_repo()
def t_positional_suffixes_and_module_bindings(repo):
    repo.write(LIVE, "LONG = 6000\n"
                     "def short(s):\n    LONG = 100\n    s.advance(LONG)\n"
                     "def dynamic(s, LONG):\n    s.advance(LONG)\n"
                     "def scene(s):\n    s.advance(LONG)\n"
                     "    s.safeadvance(6000)\n    looked(s.fastwait_ticks, 3000)\n")
    rc, out = repo.run("check")
    for line, ticks in ((8, 6000), (9, 6000), (10, 3000)):
        check("FAIL: UNMARKED ADVANCE %s:%d %d ticks" % (LIVE, line, ticks) in out,
              "the long advance on line %d is refused" % line, out)
    check(rc == 1 and out.count("REPAIR:") == 3,
          "local assignments and parameters shadow the module constant only in their own scopes", (rc, out))


@with_repo()
def t_an_advance_at_or_under_the_line_needs_no_marker(repo):
    repo.write(LIVE, STANDING + "def more(s):\n    s.advance(2500)\n    s.run(until=30)\n"
                                "    call(s, 'jawa/pen_pin', pawns='a', ticks=600000)\n"
                                "    s.chain('x', tick_cap=120000)\n    note(t, {'ticks': 6000})\n")
    rc, out = repo.run("check")
    check(rc == 0 and "UNMARKED" not in out,
          "an advance of 2500 or fewer ticks, a pin's length, a tick cap and a recorded reading are no case", (rc, out))


@with_repo()
def t_a_marker_with_a_reason_clears_the_case(repo):
    repo.write(LIVE, STANDING + "def more(s):\n"
                                "    s.W.sleep(2)  # wait-for: the screenshot file lands on disk\n"
                                "    s.W.sleep(3)\n"
                                "    # advance-for: the gale ramps in over its transition\n"
                                "    s.advance(4100)\n"
                                "    s.W.sleep(1)  # wait-for: frames\n"
                                "    s.W.sleep(1)  # wait-for:\n"
                                "    s.advance(5000)  # wait-for: the dash shows\n"
                                "    s.W.sleep(1)  # advance-for: the dash shows\n")
    rc, out = repo.run("check")
    check("UNMARKED WAIT %s:6" % LIVE not in out and "UNMARKED ADVANCE %s:9" % LIVE not in out,
          "a marker with a reason on the line or the line above clears its case", out)
    check("UNMARKED WAIT %s:7" % LIVE in out, "an inline marker on the previous statement does not clear the next line", out)
    check("UNMARKED WAIT %s:10" % LIVE in out, "a one-word reason clears nothing", out)
    check("UNMARKED WAIT %s:11" % LIVE in out, "an empty reason clears nothing", out)
    check("UNMARKED ADVANCE %s:12" % LIVE in out, "a wait-for: marker does not clear an advance", out)
    check("UNMARKED WAIT %s:13" % LIVE in out, "an advance-for: marker does not clear a wait", out)
    check(rc == 1, "the uncleared cases refuse", (rc, out))


@with_repo()
def t_a_standing_case_is_counted_not_refused(repo):
    rc, out = repo.run("list")
    check(rc == 0 and "UNMARKED WAIT %s:3:" % LIVE in out and "UNMARKED ADVANCE %s:4 6000 ticks" % LIVE in out,
          "list reports both standing cases", (rc, out))
    rc, out = repo.run("check")
    check(rc == 0 and "standing 2" in out and "PASS live_wait_lint" in out, "the standing cases are counted, not refused", (rc, out))
    repo.write(LIVE, "import time\n\n\ndef scene(s):\n    time.sleep(3)\n    s.advance(6000)\n")
    rc, out = repo.run("check")
    check(rc == 0, "a moved standing line keeps its entry", (rc, out))
    repo.write(LIVE, "import time\ndef scene(s):\n    time.sleep(4)\n    s.advance(6000)\n")
    rc, out = repo.run("check")
    check(rc == 1 and "UNMARKED WAIT" in out, "a changed standing line is a new case", (rc, out))
    repo.write(LIVE, STANDING + "def again(s):\n    time.sleep(3)\n")
    rc, out = repo.run("check")
    check(rc == 1 and "UNMARKED WAIT %s:6" % LIVE in out, "a second copy of a standing line is past the entry's count", (rc, out))


@with_repo()
def t_the_baseline_may_not_gain(repo):
    base_sha = git(repo.root, "rev-parse", "HEAD").stdout.strip()
    repo.write(LIVE, STANDING + "def more(s):\n    s.W.sleep(0.3)\n")
    rc, out = repo.run("baseline")
    assert rc == 0, out
    rc, out = repo.run("check")
    check(rc == 1 and "the baseline gained" in out, "a baseline entry the base did not hold is refused", (rc, out))
    repo.write(LIVE, STANDING + "def dup(s):\n    time.sleep(3)\n")
    rc, out = repo.run("baseline")
    assert rc == 0, out
    rc, out = repo.run("check", "--base", base_sha)
    check(rc == 1 and "the baseline gained" in out, "a count gain on an existing baseline entry is refused", (rc, out))
    repo.write(LIVE, "import time\ndef scene(s):\n    s.advance(6000)\n")
    rc, out = repo.run("baseline")
    assert rc == 0, out
    rc, out = repo.run("check")
    check(rc == 0 and "standing 1" in out and "baseline growth: none" in out,
          "a shrinking baseline passes", (rc, out))
    os.remove(os.path.join(repo.root, BASELINE))
    rc, out = repo.run("check")
    check(rc == 3 and "COULD NOT LOOK" in out, "a missing baseline could not look, never zero standing cases", (rc, out))


@with_repo()
def t_the_baseline_growth_could_not_look_without_a_base(repo):
    git(repo.root, "update-ref", "-d", "refs/remotes/origin/main")
    rc, out = repo.run("check")
    check(rc == 0 and "baseline growth: COULD NOT LOOK" in out, "with no readable base the growth part says COULD NOT LOOK and the rest decides", (rc, out))


@with_repo()
def t_a_file_that_does_not_parse_could_not_look(repo):
    repo.write(LIVE, STANDING + "def broken(:\n")
    rc, out = repo.run("check")
    check(rc == 3 and "COULD NOT LOOK" in out and LIVE in out, "a live file that does not parse could not look", (rc, out))
    repo.write(LIVE, STANDING)
    repo.write(BASELINE, "{not json\n")
    rc, out = repo.run("check")
    check(rc == 3 and "COULD NOT LOOK" in out, "a malformed baseline could not look", (rc, out))
    with open(os.path.join(repo.root, BASELINE), "wb") as fh:
        fh.write(b"\xff")
    rc, out = repo.run("check")
    check(rc == 3 and "COULD NOT LOOK" in out and BASELINE in out,
          "an invalid UTF-8 baseline could not look", (rc, out))


@with_repo()
def t_selftests_are_not_live_code(repo):
    repo.write("src/RimMandrake/Fixture/scenes/selftest_live_scene.py", "import time\ntime.sleep(9)\n")
    repo.write("src/RimMandrake/Fixture/northstar/test_live_x.py", "import time\ntime.sleep(9)\n")
    repo.write("src/RimMandrake/Fixture/selftest_x_live.py", "import time\ntime.sleep(9)\n")
    repo.write("src/RimMandrake/Fixture/offline_tool.py", "import time\ntime.sleep(9)\n")
    rc, out = repo.run("check")
    check(rc == 0 and "selftest" not in out and "test_live_x" not in out and "offline_tool" not in out,
          "a selftest, a test_ file inside a live glob and a file outside the live globs are not read", (rc, out))


@with_repo()
def t_baseline_keeps_only_the_unmarked(repo):
    repo.write(LIVE, "import time\ndef scene(s):\n    time.sleep(3)  # wait-for: the save file lands\n    s.advance(6000)\n")
    rc, out = repo.run("baseline")
    with open(os.path.join(repo.root, BASELINE), encoding="utf-8") as fh:
        rows = json.load(fh)["standing"]
    check(rc == 0 and [r["kind"] for r in rows] == ["advance"] and rows[0]["count"] == 1,
          "the baseline holds exactly the unmarked cases with their counts", (rc, rows))


def main():
    tests = (t_an_unmarked_fixed_wait_not_in_the_baseline_is_refused, t_an_unmarked_advance_over_the_line_not_in_the_baseline_is_refused,
             t_positional_suffixes_and_module_bindings, t_an_advance_at_or_under_the_line_needs_no_marker,
             t_a_marker_with_a_reason_clears_the_case,
             t_a_standing_case_is_counted_not_refused, t_the_baseline_may_not_gain, t_the_baseline_growth_could_not_look_without_a_base,
             t_a_file_that_does_not_parse_could_not_look, t_selftests_are_not_live_code, t_baseline_keeps_only_the_unmarked)
    for t in tests:
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a crash of one test is its FAIL, the others still run
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("FAIL selftest_live_wait_lint: %d" % len(FAILS) if FAILS else "PASS selftest_live_wait_lint (%d tests)" % len(tests))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
