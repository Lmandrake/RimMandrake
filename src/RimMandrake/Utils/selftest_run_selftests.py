#!/usr/bin/env python3
"""selftest_run_selftests.py — the suite harness's own classifier.

`run_one` sorts a non-zero child into UNMEASURED ("could not run here") or
FAIL ("something is wrong"). Getting that backwards in the FAIL direction only
makes noise; getting it backwards in the UNMEASURED direction hides a real
failure behind a green-looking summary, so the guard that separates them is
asserted here rather than trusted.

Fixtures are written to a temp dir and run through the real `run_one`.
"""
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import run_selftests as rs  # noqa: E402
from run_selftests import UNMEASURED_PHRASE, run_one  # noqa: E402

FAILS = []


def eq(got, want, what):
    if got != want:
        FAILS.append("%s: got %r, want %r" % (what, got, want))


CASES = (
    ("passes.py", "print('ok')\n", "PASS",
     "a child that exits 0 is a PASS"),

    ("unmeasured.py",
     f"print('dotnet.exe not found — {UNMEASURED_PHRASE}')\nraise SystemExit(1)\n",
     "UNMEASURED",
     "a non-zero child carrying the phrase could not run and is NOT a failure"),

    # The guard. A child that skips one check for want of a toolchain and then
    # genuinely fails another must read FAIL — the phrase must never launder a
    # real failure in the same file.
    ("mixed.py",
     f"print('dotnet.exe not found — {UNMEASURED_PHRASE}')\n"
     "print('FAIL something that really is broken')\nraise SystemExit(1)\n",
     "FAIL",
     "the phrase does NOT mask a real FAIL in the same output"),

    ("plain_fail.py", "print('assertion blew up')\nraise SystemExit(1)\n", "FAIL",
     "a non-zero child with no phrase is a FAIL"),

    # Owner card 2026-10-08: exit 0 is not enough. A child that prints the phrase
    # and exits 0 skipped its own check (selftest_deployed_biome_refs.py did), so it
    # is UNMEASURED — never a PASS.
    ("phrase_but_green.py", f"print('live dir absent — {UNMEASURED_PHRASE}')\n", "UNMEASURED",
     "a child that exits 0 after printing the phrase is UNMEASURED, not PASS"),

    # A signal death is CRASH even if the phrase was printed first (it used to fall
    # through into UNMEASURED and read green).
    ("phrase_then_sigkill.py",
     f"import os, signal\nprint('{UNMEASURED_PHRASE}', flush=True)\nos.kill(os.getpid(), signal.SIGKILL)\n",
     "CRASH", "a signal death after the phrase is CRASH"),

    ("uncaught.py", "print('starting')\n{}['missing']\n", "CRASH",
     "an uncaught KeyError never reached a verdict: CRASH"),

    ("asserts.py", "assert 1 == 2, 'wrong'\n", "FAIL",
     "a failed assert is a verdict: FAIL"),

    ("sysexit_msg.py", "raise SystemExit('FAIL counted 3, wanted 4')\n", "FAIL",
     "SystemExit with a message is a verdict: FAIL"),
)

with tempfile.TemporaryDirectory() as tmp:
    for name, body, want, what in CASES:
        p = Path(tmp) / name
        p.write_text(body)
        _, status, _, _ = run_one(p)
        eq(status, want, what)

# classify() is pure: pin the branches the fixtures above cannot reach cheaply.
C = rs.classify
eq(C(0, "ok")[0], "PASS", "rc 0, plain output")
eq(C(0, "x", {"oom_kill": 1, "peak": 1, "cap": 2})[0], "CRASH", "a cap kill at rc 0 is CRASH")
eq(C(137, "")[0], "CRASH", "rc 137 is a signal CRASH")
eq(C(1, UNMEASURED_PHRASE + "\nFAILED 2")[0], "FAIL", "rc 1 + phrase + FAIL text stays FAIL")
eq(C(2, "/clones/NIGHTLY_REDS_FIX_REMAINING_REAL_FAILS/x.dll absent\n" + UNMEASURED_PHRASE)[0], "UNMEASURED",
   "rc 2 + phrase + FAIL only inside a path identifier is UNMEASURED")
eq(C(0, UNMEASURED_PHRASE + "\nFAIL x")[0], "UNMEASURED", "rc 0 + phrase is UNMEASURED whatever else printed")
# The could-not-look exit (unmeasured_exit.py): the child says it took no reading, and an "ok" line that names the word
# FAIL does not turn it red (selftest_game_version_guard.py prints such a line). The status alone is not enough.
import unmeasured_exit as UE
eq(C(UE.UNMEASURED_RC, "ok   a wrong answer stays a FAIL\nCOULD NOT LOOK x: no SDK\n" + UNMEASURED_PHRASE)[0],
   "UNMEASURED", "the could-not-look exit with the phrase is UNMEASURED, whatever else printed")
eq(C(UE.UNMEASURED_RC, "Traceback (most recent call last):\n  File x\nAssertionError: no")[0], "FAIL",
   "the could-not-look exit with no phrase is not laundered")
eq(C(1, "Traceback (most recent call last):\n  File x\nAssertionError: no")[0], "FAIL", "AssertionError is FAIL")
eq(C(1, "Traceback (most recent call last):\n  File x\nmodule.SomeError: no")[0], "CRASH", "other exception is CRASH")
eq(C(134, UNMEASURED_PHRASE, {"rc": -6})[0], "CRASH", "a SIGABRT the wrapper reports as 134 is CRASH, never UNMEASURED")
eq(C(134, UNMEASURED_PHRASE)[0], "CRASH", "rc 134 (128+SIGABRT) is a signal CRASH")
eq(C(143, UNMEASURED_PHRASE)[0], "CRASH", "rc 143 (128+SIGTERM) is a signal CRASH, never UNMEASURED")
eq((rs._signal_code(141), rs._signal_code(128), rs._signal_code(250)), (True, False, False), "128+N only for a real signal N")

# report(): green iff FAIL+CRASH == 0, per-state N/N, UNMEASURED never green-washes a FAIL.
import contextlib, io
def _rep(states):
    rows = [(Path(f"/x/t{i}.py"), s, 0.1, "why") for i, s in enumerate(states)]
    buf = io.StringIO()
    rs._OUTER[0] = False   # do not overwrite the real last_run.json
    with contextlib.redirect_stdout(buf):
        rc = rs.report([r for r in rows if r[1] != "SKIPPED"], [r for r in rows if r[1] == "SKIPPED"],
                       len(rows), 0.0, "fixture")
    return rc, buf.getvalue()
rc, out = _rep(["PASS", "UNMEASURED", "SKIPPED"])
eq(rc, 0, "PASS+UNMEASURED+SKIPPED is green")
eq("UNMEASURED 1/3" in out and "SKIPPED 1/3" in out and "PASS 1/3" in out, True, "explicit N/N per state")
eq("UNMEASURED (1/3)" in out, True, "UNMEASURED is listed loudly")
eq(_rep(["PASS", "CRASH"])[0], 1, "a CRASH makes the run red")
eq(_rep(["PASS", "FAIL", "UNMEASURED"])[0], 1, "a FAIL makes the run red")

# --only naming a file that does not exist is an error, never a green 0/0.
import subprocess as _sp
r = _sp.run([sys.executable, rs.__file__, "--only", "/nonexistent/selftest_nope.py"],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "RM_SELFTEST_NO_HARNESS": "1", "RM_SELFTEST_NESTED": "1"})
eq((r.returncode, "no such file" in r.stdout), (1, True), "--only on a missing path is rc 1")
r = _sp.run([sys.executable, rs.__file__, "--only", ","], capture_output=True, text=True, timeout=120,
            env={**os.environ, "RM_SELFTEST_NO_HARNESS": "1", "RM_SELFTEST_NESTED": "1"})
eq((r.returncode, "empty selection" in r.stdout), (1, True), "--only naming nothing is rc 1, never a green 0/0")

# a relative import (`from . import helper`) in a package __init__ is a dependency too
import tempfile as _tf
with _tf.TemporaryDirectory() as _d:
    _root = Path(_d).resolve()
    (_root / "pkg").mkdir()
    (_root / "pkg" / "__init__.py").write_text("from . import helper\nfrom .sub import thing\n")
    (_root / "pkg" / "helper.py").write_text("X = 1\n")
    (_root / "pkg" / "sub.py").write_text("thing = 1\n")
    _deps = rs._direct_deps(_root / "pkg" / "__init__.py", _root)
    eq({p.name for p in _deps} >= {"helper.py", "sub.py"}, True, "relative imports are hashed as deps (%s)" % sorted(p.name for p in _deps))
    (_root / "pkg" / "child.py").write_text("Y = 2\n")
    (_root / "t").mkdir()
    (_root / "t" / "selftest_x.py").write_text("import pkg.child\n")
    _deps2 = {p.relative_to(_root).as_posix() for p in rs._direct_deps(_root / "t" / "selftest_x.py", _root)}
    eq({"pkg/child.py", "pkg/__init__.py"} <= _deps2, True, "a dotted import hashes its package __init__ too (%s)" % sorted(_deps2))

# A bare stem names the one discovered test; a stem that matches nothing stays a refusal.
_tests = [Path("/r/a/selftest_one.py"), Path("/r/b/selftest_two.py"), Path("/r/c/selftest_two.py")]
eq(rs._only_path("selftest_one", _tests), Path("/r/a/selftest_one.py"), "--only takes a bare stem")
eq(rs._only_names(["a,b", "c"]), ["a", "b", "c"], "--only takes commas as well as spaces")
_long = ",".join("selftest_name_%03d" % i for i in range(60))
# Python before 3.14 and macOS raise ENAMETOOLONG from Path.is_file(); 3.14 on Linux answers False. Make it raise, always.
import errno as _errno  # noqa: E402
_is_file = Path.is_file


def _raising_is_file(self, *a, **k):
    if len(str(self)) > 255:
        raise OSError(_errno.ENAMETOOLONG, "File name too long", str(self)[:40])
    return _is_file(self, *a, **k)


Path.is_file = _raising_is_file
try:
    try:
        _got, _err = rs._only_names([_long, "c"]), None
    except (Exception, SystemExit) as _e:  # noqa: BLE001 - the crash or refusal is what this case watches for
        _got, _err = None, "%s: %s" % (type(_e).__name__, _e)
    try:
        rs._only_names(["x" * 300])
        _refused = None
    except SystemExit as _e:
        _refused = str(_e)
finally:
    Path.is_file = _is_file
eq(bool(_refused) and f"errno {_errno.ENAMETOOLONG}" in _refused, True,
   "--only: a long entry with no comma refuses by name and errno (%s)" % _refused)
eq(_got, ["selftest_name_%03d" % i for i in range(60)] + ["c"], "--only with a 1000-char comma list splits, never raises (%s)" % _err)
_real = Path(__file__).resolve()
eq(rs._only_names([str(_real)]), [str(_real)], "--only: an entry that IS a real file stays whole")
eq(rs._only_path("selftest_one.py", _tests), Path("/r/a/selftest_one.py"), "--only takes a bare file name")
eq(rs._only_path("selftest_two", _tests).name, "selftest_two", "an ambiguous stem stays a missing path, refused")
eq(rs._only_path("selftest_nope", _tests).is_file(), False, "an unknown stem stays a missing path, refused")
eq(rs._only_path("one", _tests), Path("/r/a/selftest_one.py"), "--only takes the name without selftest_ (an item's verify line)")
eq(rs._only_path("two", _tests).name, "two", "an ambiguous short name stays a missing path, refused")

# The memory pen's report line: stripped from stderr, parsed, and only that line.
err, rep = rs._split_marker("real stderr\n" + rs._MARKER + '{"ok": true, "oom_kill": 2}\nmore\n')
eq(err, "real stderr\nmore\n", "wrapper marker is removed from the test's stderr")
eq(rep, {"ok": True, "oom_kill": 2}, "wrapper marker parses")

# An unterminated stderr line must not swallow the wrapper's report (Codex round 4, finding 2).
err, rep = rs._split_marker("checking..." + rs._MARKER + '{"ok": true, "oom_kill": 0}\n')
eq(rep, {"ok": True, "oom_kill": 0}, "a marker appended to an unterminated stderr line still parses")
eq(err.strip(), "checking...", "...and the test's own unterminated text is kept")

# A quarantined test is never skipped by a saved quick PASS (Codex round 4, finding 1).
_qp = [Path("/r/a/selftest_slow.py"), Path("/r/a/selftest_other.py")]
_qs = {"a/selftest_slow.py": {"state": "PASS", "secs": 99.0, "hash": "h"},
       "a/selftest_other.py": {"state": "PASS", "secs": 99.0, "hash": "h"}}
_kept, _skipped = rs.quick_select(_qp, _qs, 1.0, rel=lambda t: "a/" + t.name, hash_of=lambda t: "h",
                                  jail={"a/selftest_slow.py"})
eq([t.name for t in _kept], ["selftest_slow.py"], "a quarantined test stays in the run despite a quick PASS")
eq([t.name for t, _ in _skipped], ["selftest_other.py"], "an unquarantined slow PASS is still skipped")

# A FAIL line above the output's tail survives into the detail, after the tail; a FAIL inside the tail is not doubled.
with tempfile.TemporaryDirectory() as tmp:
    long = Path(tmp) / "long.py"
    long.write_text("import sys\nprint('FAIL early check {detail}')\n"
                    "for i in range(60):\n    print('PASS', i)\nprint('FAIL late check')\nprint('RED: 2 failed')\nsys.exit(1)\n")
    _, status, _, detail = run_one(long)
    eq(status, "FAIL", "a test that prints FAIL and exits 1 is FAIL")
    eq(detail.count("FAIL early check {detail}"), 1, "a FAIL above the tail is kept in the detail")
    eq(detail.count("FAIL late check"), 1, "a FAIL in the tail is not doubled")
    eq(detail.index("RED: 2 failed") < detail.index("FAIL early check"), True, "the kept FAIL follows the tail")

# Planted break, live where the pen exists: a test that blows a 128 MiB cap must come
# back KILLED (never PASS, never a plain FAIL), even though it would exit 0 if it lived.
pen_note = "memory pen: UNMEASURED here"
harness, why = rs.probe_harness()
if harness:
    rs._HARNESS = harness
    try:
        with tempfile.TemporaryDirectory() as tmp:
            bomb = Path(tmp) / "bomb.py"
            bomb.write_text("hog = [b'x' * (64 << 20) for _ in range(8)]\n")  # 512 MiB
            _, status, _, detail = run_one(bomb, cap=128 << 20, est=0)
            eq(status, "CRASH", "a test over its cap is CRASH")
            eq(detail.startswith("memory cap"), True, "CRASH detail names the memory cap")
            ok = Path(tmp) / "ok.py"
            ok.write_text("print(open('/proc/self/cgroup').read())\n")
            _, status, _, _ = run_one(ok, cap=256 << 20, est=0)
            eq(status, "PASS", "a small test passes inside the pen")
    finally:
        rs._HARNESS = None
    # Fail closed: outside the pen the wrapper refuses to run the test at all.
    if not rs._in_harness(rs._cgroup_of("self")):
        import subprocess
        r = subprocess.run([sys.executable, rs.__file__, "--_harness-child", "--",
                            sys.executable, "-c", "print('TEST RAN')"], capture_output=True, text=True, timeout=120)
        eq((r.returncode, "TEST RAN" in r.stdout), (rs._PLACEMENT_RC, False),
           "wrapper outside rm-harness.slice refuses and never runs the test")
    pen_note = "memory pen: cap kill reads CRASH, small test PASSes in the pen"
else:
    # wave 72: the bare words "UNMEASURED here" are not UNMEASURED_PHRASE, so with no pen this file read PASS while
    # its cap-kill checks never ran -- the very laundering the phrase_but_green fixture above forbids in others
    print(f"memory pen probe failed ({why}) — the cap-kill checks did not run: {UNMEASURED_PHRASE}")

# DIRTY_CODE_REVIEW_STANDING_LOOP_1 wave 11.
# (a) --only on a named file OUTSIDE the repo is run (main() says so), so the runner must not die on
#     relative_to(REPO_ROOT) while sorting/saving timings and print no N/N at all.
with tempfile.TemporaryDirectory() as tmp:
    outside = Path(tmp) / "selftest_outside_fixture.py"
    outside.write_text("print('ok')\n")
    r = _sp.run([sys.executable, rs.__file__, "--only", str(outside)], capture_output=True, text=True, timeout=120,
                env={**os.environ, "RM_SELFTEST_NO_HARNESS": "1", "RM_SELFTEST_NESTED": "1",
                     "SELFTEST_TIMINGS_FILE": str(Path(tmp) / "timings.json"),
                     "RM_SELFTEST_STATE_DIR": str(Path(tmp) / "state")})
    eq((r.returncode, "PASS 1/1" in r.stdout, "Traceback" in r.stderr), (0, True, False),
       "--only on a file outside the repo runs it and reports N/N (no relative_to crash)")
# (b) two pool threads building scope argv at once must get DIFFERENT unit names (the old `_SEQ[0] += 1` then a
#     later `_SEQ[0]` read interleaved across the os.getpid() call between them).
import threading
_real_getpid = os.getpid
def _slow_getpid():
    import time as _t
    _t.sleep(0.05)
    return _real_getpid()
units = []
os.getpid = _slow_getpid
try:
    ths = [threading.Thread(target=lambda: units.append(
        next(a for a in rs._scope_argv(1 << 28, 30, ["x"]) if a.startswith("--unit=")))) for _ in range(4)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
finally:
    os.getpid = _real_getpid
eq(len(set(units)), 4, "concurrent _scope_argv calls get distinct systemd unit names: %r" % units)

# Serial lanes: the dotnet tests share one lane, the memory-heavy ones another, the rest none.
import subprocess as _sp2
_tracked = {Path(l).name for l in _sp2.run(["git", "-C", str(rs.REPO_ROOT), "ls-files", "*selftest_*.py"],
                                           capture_output=True, text=True).stdout.split()}
if not _tracked:    # an exported tree has no .git, and all of it is tracked; this test itself proves the listing was blind
    _tracked = {q.name for q in (rs.REPO_ROOT / "src").rglob("selftest_*.py")}
eq(sorted(rs.DOTNET_LANE - _tracked), [], "every DOTNET_LANE name is a tracked selftest (a rename must not drop it silently)")
eq(rs._lane_of(Path("selftest_sun_heat.py")), "dotnet", "sun_heat is in the dotnet lane")
eq(rs._lane_of(Path("selftest_mandrakepatches.py")), "heavy", "memory-heavy lane unchanged")
eq(rs._lane_of(Path("selftest_ledger_lint.py")), None, "an ordinary test has no lane")
# SELFTEST_FIX_SIX_TIMEOUTS_AT_240S: these drive dotnet.exe and CRASHed [timeout] at 240 s beside the lane
# in the 2026-11-02 nightly; alone they pass, so only lane membership keeps them out of the contention.
for _n in ("selftest_atmosphericbase_kernel.py", "selftest_wasterun_kernel.py", "selftest_coldstorage.py",
           "selftest_vexxith_uses.py", "selftest_spire_one_building.py"):
    eq(rs._lane_of(Path(_n)), "dotnet", "%s runs in the dotnet lane (it drives dotnet.exe)" % _n)
    eq(_n in _tracked, True, "%s is a tracked selftest (the pin names a real file)" % _n)

# Each test gets a TMPDIR of its own, gone after the run, pass or fail; read-only fixtures and all.
with tempfile.TemporaryDirectory() as _td:
    _base, _saved_tmp, _saved_harness = Path(_td), tempfile.tempdir, rs._HARNESS
    tempfile.tempdir, rs._HARNESS = str(_base), False
    _leak = _base / "selftest_leak_probe.py"
    _leak.write_text("import os, sys, tempfile\n"
                     "d = tempfile.mkdtemp(prefix='fx_')\n"
                     "os.mkdir(d + '/ro'); open(d + '/ro/f', 'w').close(); os.chmod(d + '/ro', 0o500)\n"
                     "print('ok', tempfile.gettempdir())\n"
                     "sys.exit(int(os.environ.get('LEAK_RC', '0')))\n")
    try:
        _st = rs._run_one(_leak)[1]
        eq(_st, "PASS", "the leak probe passes")
        eq(sorted(p.name for p in _base.iterdir()), ["selftest_leak_probe.py"], "a passing test's TMPDIR is removed")
        os.environ["LEAK_RC"] = "1"
        rs._run_one(_leak)
        eq(sorted(p.name for p in _base.iterdir()), ["selftest_leak_probe.py"], "a failing test's TMPDIR is removed")
    finally:
        os.environ.pop("LEAK_RC", None)
        tempfile.tempdir, rs._HARNESS = _saved_tmp, _saved_harness

# A dropped WSL launch (NIGHTLY_COP_FIX_RED_HMGHDI_RQAA): that red alone runs again, and only a real PASS turns it green.
_saved_in, _saved_wait = rs._run_one_in, rs.INTEROP_WAIT_S
rs.INTEROP_WAIT_S = 0
def _scripted(*answers):
    seen = []
    def fake(path, cap=0, est=0, env=None):
        seen.append(path)
        return answers[min(len(seen) - 1, len(answers) - 1)]
    rs._run_one_in = fake
    return seen
_p = Path(HERE) / "selftest_run_selftests.py"
_drop, _real, _ok = (_p, "FAIL", 1.0, "rc 1\n<3>WSL (9) ERROR: UtilAcceptVsock:273: accept4 failed 110"), (_p, "FAIL", 1.0, "rc 1\nassert"), (_p, "PASS", 1.0, "")
try:
    _s = _scripted(_drop, _ok)
    eq(rs._run_one(_p)[1], "PASS", "a dropped launch that passes on rerun is PASS")
    eq(len(_s), 2, "a dropped launch ran twice")
    eq(rs._INTEROP_RERUN.get(rs._rel(_p)), 1, "the rerun is counted for the summary")
    _s = _scripted(_real, _ok)
    eq(rs._run_one(_p)[1], "FAIL", "a real FAIL is never rerun into a PASS")
    eq(len(_s), 1, "a real FAIL ran once")
    _s = _scripted(_drop)
    eq(rs._run_one(_p)[1], "FAIL", "a launch dropped every time stays red")
    eq(len(_s), rs.INTEROP_RERUNS + 1, "the reruns are bounded")
    _s = _scripted(_drop, _real, _ok)
    eq(rs._run_one(_p)[1], "FAIL", "a real FAIL after a dropped launch stops there")
    eq(len(_s), 2, "...without another rerun")
finally:
    rs._run_one_in, rs.INTEROP_WAIT_S = _saved_in, _saved_wait
    rs._INTEROP_RERUN.clear()

# A test run from inside a launched run must not inherit that run's account pick: detached_helper reads
# RM_PICKED_ACCOUNT from os.environ, and selftest_route_journal's local launches were refused "live account UNMEASURED
# is not the picked account steven" in every runner started by a detached run (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_NINE).
_was = os.environ.get("RM_PICKED_ACCOUNT")
os.environ["RM_PICKED_ACCOUNT"] = "steven"
try:
    with rs.launch_pick_cleared():
        eq(os.environ.get("RM_PICKED_ACCOUNT"), None, "the suite's children see no launching run's account pick")
    eq(os.environ.get("RM_PICKED_ACCOUNT"), "steven", "the pick comes back after the suite")
finally:
    if _was is None:
        os.environ.pop("RM_PICKED_ACCOUNT", None)
    else:
        os.environ["RM_PICKED_ACCOUNT"] = _was

if FAILS:
    print("FAIL selftest_run_selftests.py")
    for f in FAILS:
        print("  " + f)
    sys.exit(1)
print("ok  selftest_run_selftests.py — PASS/FAIL/UNMEASURED/CRASH classification, report N/N, "
      "and the guard that stops an unmeasured child masking a real failure; " + pen_note)
