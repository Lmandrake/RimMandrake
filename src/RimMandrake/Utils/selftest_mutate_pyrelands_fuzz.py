#!/usr/bin/env python3
"""Offline selftest for mutate_pyrelands_fuzz.py: selector bounds, crash-vs-FAIL scoring, and byte-exact restore."""
import atexit
import io
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout

_PRIV = tempfile.mkdtemp(prefix="st_selftest_mutate_pyrelands_fuzz_")
atexit.register(shutil.rmtree, _PRIV, True)
tempfile.tempdir = os.environ["TMPDIR"] = _PRIV

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutate_pyrelands_fuzz as M  # noqa: E402

PASS, FAIL = [], []


def _make_fake_env(fuzz_code):
    d = tempfile.mkdtemp(dir=_PRIV)
    kdir = os.path.join(d, "Kernel")
    os.makedirs(kdir, exist_ok=True)
    kfile = os.path.join(kdir, "FakeKernel.cs")
    orig = b"int x = 1;\nint y = 2;\n"
    with open(kfile, "wb") as fh:
        fh.write(orig)
    fuzz = os.path.join(d, "fake_fuzz.py")
    with open(fuzz, "w", encoding="utf-8") as fh:
        fh.write(fuzz_code)
    muts = [
        ("FakeKernel.cs", "int x = 1;", "int x = 9;", "first mutant"),
        ("FakeKernel.cs", "int y = 2;", "int y = 8;", "second mutant"),
    ]
    return kdir, kfile, orig, fuzz, muts


def _run_with(argv, fuzz_code):
    kdir, kfile, orig, fuzz, muts = _make_fake_env(fuzz_code)
    old_k, old_f, old_m, old_sleep = M.K, M.FUZZ, M.MUTATIONS, M.time.sleep
    buf = io.StringIO()
    try:
        M.K, M.FUZZ, M.MUTATIONS = kdir, fuzz, muts
        M.time.sleep = lambda _s: None
        with redirect_stdout(buf):
            rc = M.main(argv)
    finally:
        M.K, M.FUZZ, M.MUTATIONS, M.time.sleep = old_k, old_f, old_m, old_sleep
    with open(kfile, "rb") as fh:
        restored = fh.read()
    return rc, buf.getvalue(), restored == orig


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok   %s" % name)
    except Exception as exc:  # noqa: BLE001
        FAIL.append(name)
        print("FAIL %s | %s: %s" % (name, type(exc).__name__, exc))


def t_out_of_range_selector_refuses():
    rc, out, ok = _run_with(["99"], "import sys; sys.exit(1)\n")
    assert rc != 0, "expected nonzero rc for out-of-range selector 99, got rc=%s out=%r" % (rc, out)
    assert ok


def t_zero_selector_refuses_and_runs_nothing():
    ran_marker = os.path.join(_PRIV, "zero_ran.flag")
    code = "import sys\nopen(%r, 'w').write('ran')\nprint('FAIL stub')\nsys.exit(1)\n" % ran_marker
    rc, out, ok = _run_with(["0"], code)
    assert rc != 0, "expected nonzero rc for selector 0, got rc=%s out=%r" % (rc, out)
    assert not os.path.exists(ran_marker), "selector 0 must not run any mutations"
    assert ok


def t_negative_selector_refuses():
    rc, out, ok = _run_with(["-1"], "import sys; sys.exit(1)\n")
    assert rc != 0, "expected nonzero rc for selector -1, got rc=%s out=%r" % (rc, out)
    assert ok


def t_non_integer_selector_refuses():
    rc, out, ok = _run_with(["bogus"], "import sys; sys.exit(1)\n")
    assert rc != 0, "expected nonzero rc for non-integer selector, got rc=%s out=%r" % (rc, out)
    assert ok


def t_fuzz_crash_without_fail_line_not_counted_caught():
    code = "import sys\nsys.stderr.write('Traceback: ModuleNotFoundError: winbuild\\n')\nsys.exit(1)\n"
    rc, out, ok = _run_with(["1"], code)
    assert rc != 0, "crashed fuzz without FAIL line must not exit 0: out=%r" % (out,)
    assert "CAUGHT" not in out, "crashed fuzz without FAIL line must not print CAUGHT: out=%r" % (out,)
    assert ok, "kernel must be restored byte-identical after crash"


def t_build_failed_not_counted_caught():
    code = "import sys\nprint('selftest build FAILED')\nsys.exit(1)\n"
    rc, out, ok = _run_with(["1"], code)
    assert rc != 0, "build failure must not exit 0: out=%r" % (out,)
    assert "CAUGHT" not in out, "build failure must not print CAUGHT: out=%r" % (out,)
    assert ok


def t_real_fail_line_counted_caught():
    code = "import sys\nprint('FAIL burn seed 1: broken invariant')\nsys.exit(1)\n"
    rc, out, ok = _run_with(["1"], code)
    assert rc == 0, "real FAIL line should exit 0: rc=%s out=%r" % (rc, out)
    assert "1 CAUGHT first mutant" in out, out
    assert "2 " not in out, "selector 1 should run only mutation 1: %r" % (out,)
    assert ok


def t_green_fuzz_counted_missed():
    code = "import sys\nprint('pyrelands fuzz: 10 cases -> OK')\nsys.exit(0)\n"
    rc, out, ok = _run_with(["2"], code)
    assert rc == 1, "green fuzz must exit 1 (MISSED): rc=%s out=%r" % (rc, out)
    assert "2 MISSED second mutant" in out, out
    assert ok


def t_all_production_mutation_patterns_match_once():
    bad = []
    for n, (f, old, _new, label) in enumerate(M.MUTATIONS, 1):
        p = os.path.join(M.K, f)
        with open(p, "r", encoding="utf-8") as fh:
            cnt = fh.read().count(old)
        if cnt != 1:
            bad.append((n, f, cnt, label))
    assert not bad, "mutation pattern mismatch: %s" % (bad[:5],)


def main():
    for name, fn in sorted((k[2:], v) for k, v in globals().items() if k.startswith("t_")):
        case(name, fn)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
