#!/usr/bin/env python3
"""progress_guard ends a silent child, and never one that is slow and alive. exit 0 all pass, 1 a promise is broken.

Page: design/specs/2026-11-24-progress-guard/boundary.md. Each case has its opposite: a guard that ends everything fails
`slow-writer-lives`, a guard that ends nothing fails `silent-child-ends`.
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import progress_guard as G  # noqa: E402

PY = sys.executable
BAD = []
BURN = "import time\nt = time.monotonic()\nwhile time.monotonic() - t < 9: pass"


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        BAD.append(what)


def hung(argv, **kw):
    t = time.monotonic()
    try:
        G.run(argv, **kw)
        return None, time.monotonic() - t
    except G.Hung as e:
        return e, time.monotonic() - t


def t_ended_child_keeps_its_result():
    r = G.run([PY, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"], silence_s=30)
    check((r.returncode, r.stdout, r.stderr) == (3, "out\n", "err\n"), "ended-child-keeps-its-result: rc, out and err")
    r = G.run([PY, "-c", "import sys; sys.stdout.write('x' * 3000000)"], silence_s=30)
    check(len(r.stdout) == 3000000, "ended-child-keeps-its-result: 3 MB of output, whole")
    p = subprocess.Popen([PY, "-c", "import sys, time; time.sleep(0.45); sys.exit(7)"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, _err = G.communicate(p, silence_s=0.35, poll_s=0.6, cpu=lambda _pid: 0.0)  # budget: fixture
        got = (p.returncode, out)
    except G.Hung as e:
        G.kill_session(p)
        got = ("HUNG", e.why)
    check(got == (7, ""), "ended-child-keeps-its-result: a child that exits during poll keeps rc and output (%r)" % (got,))


def t_silent_child_ends():
    e, s = hung([PY, "-c", "import time; time.sleep(600)"], silence_s=3)
    check(e is not None and "no CPU time" in e.why and s < 120, "silent-child-ends: a sleep is ended (%s)" % e)
    check(isinstance(e, subprocess.TimeoutExpired), "silent-child-ends: an old `except TimeoutExpired` still catches it")


def t_slow_writer_lives():
    r = G.run([PY, "-u", "-c", "import time\nfor i in range(12): print(i); time.sleep(0.5)"], silence_s=4)
    check(r.returncode == 0 and r.stdout.split()[-1] == "11", "slow-writer-lives: 6 s of slow output, silence 4 s")


def t_silent_worker_lives():
    r = G.run([PY, "-c", BURN], silence_s=4)
    check(r.returncode == 0, "silent-worker-lives: 9 s of CPU with no output, silence 4 s")
    r = G.run(["bash", "-c", "%s -c '%s'; exit 4" % (PY, BURN)], silence_s=4)
    check(r.returncode == 4, "silent-worker-lives: the CPU time is a grandchild's")


def t_spinning_child_ends_at_the_backstop():
    e, s = hung([PY, "-c", "while True: pass"], silence_s=60, cap_s=4)
    check(e is not None and "backstop" in e.why and s < 120, "spinning-child-ends-at-the-backstop (%s)" % e)


def t_run_kills_the_session():
    mark = "pg_selftest_%d" % os.getpid()
    hung(["bash", "-c", "exec -a %s sleep 600 & sleep 600" % mark], silence_s=3)
    time.sleep(0.5)
    left = _pids_with(mark)
    check(not left, "run-kills-the-session: no grandchild is left")


def t_could_not_look_is_not_a_hang():
    p = subprocess.Popen([PY, "-c", "import time; time.sleep(5)"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def blind(_pid):
        raise G.waitalive.CouldNotLook("planted")
    G.communicate(p, silence_s=2, poll_s=0.2, cpu=blind)
    check(p.returncode == 0, "could-not-look-is-not-a-hang: an unreadable process tree ends nothing")


def t_a_left_behind_process_does_not_hold_the_result():
    keep, G.LEFT_OPEN_S = G.LEFT_OPEN_S, 2
    t = time.monotonic()
    r = G.run(["bash", "-c", "sleep 60 & echo done; exit 5"], silence_s=40)
    try:
        r_short = G.run(["bash", "-c", "sleep 60 & echo done; exit 5"], silence_s=1, cap_s=1)  # budget: fixture
        short_got = (r_short.returncode, r_short.stdout)
    except G.Hung as e:
        short_got = ("HUNG", e.why)
    G.LEFT_OPEN_S = keep
    check((r.returncode, r.stdout) == (5, "done\n") and time.monotonic() - t < 35,
          "a-left-behind-process-does-not-hold-the-result")
    check(short_got == (5, "done\n"),
          "a-left-behind-process-does-not-hold-the-result: an exited child is not called hung while draining (%r)"
          % (short_got,))


def t_a_writing_descendant_does_not_hold_the_result():
    # The writer runs well past the drain deadline and also exits on its own if cleanup fails.
    writer = "for i in {1..40}; do echo descendant; sleep 0.1; done"
    p = subprocess.Popen(["bash", "-c", "(" + writer + ") & echo done; exit 5"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    keep, G.LEFT_OPEN_S = G.LEFT_OPEN_S, 0.5  # budget: fixture
    start = time.monotonic()
    try:
        out, _err = G.communicate(p, poll_s=0.05)  # budget: fixture
        elapsed = time.monotonic() - start
        check(p.returncode == 5 and "done" in out.splitlines() and elapsed < 2,
              "a writing descendant does not hold the result (%.2f s)" % elapsed)
    finally:
        G.LEFT_OPEN_S = keep
        G.kill_session(p)


def t_a_writing_child_costs_no_cpu_reading():
    calls = []

    def cpu(pid):
        calls.append(pid)
        return G._tree_cpu(pid)
    p = subprocess.Popen([PY, "-u", "-c", "import time\nfor i in range(40): print(i); time.sleep(0.1)"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, _err = G.communicate(p, silence_s=30, poll_s=0.5, cpu=cpu)  # budget: fixture
    check(p.returncode == 0 and out.split()[-1] == "39" and len(calls) <= 1,
          "a-writing-child-costs-no-cpu-reading: output proves life; %d CPU readings in 4 s of output" % len(calls))


def main():
    G.communicate.__defaults__ = tuple(0.2 if d == G.POLL_S else d for d in G.communicate.__defaults__)
    for t in (t_ended_child_keeps_its_result, t_silent_child_ends, t_slow_writer_lives, t_silent_worker_lives,
              t_spinning_child_ends_at_the_backstop, t_run_kills_the_session, t_could_not_look_is_not_a_hang,
              t_a_left_behind_process_does_not_hold_the_result,
              t_a_writing_descendant_does_not_hold_the_result, t_a_writing_child_costs_no_cpu_reading):
        t()
    print("RESULT: %s" % ("FAIL %d" % len(BAD) if BAD else "PASS"))
    return 1 if BAD else 0


def _pids_with(mark):
    if sys.platform == "darwin":
        r = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, check=False)
        return [ln.split()[0] for ln in r.stdout.splitlines() if mark in ln]
    return [p for p in os.listdir("/proc") if p.isdigit() and mark in _cmd(p)]


def _cmd(pid):
    try:
        return open("/proc/%s/cmdline" % pid, "rb").read().decode("utf-8", "replace")
    except OSError:
        return ""


if __name__ == "__main__":
    sys.exit(main())
