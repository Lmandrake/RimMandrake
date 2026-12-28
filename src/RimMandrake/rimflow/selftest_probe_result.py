#!/usr/bin/env python3
"""Offline selftest of probe_result.py: one test per promise on
design/specs/2026-11-19-probe-result/boundary.md, each named after it (boundary_check.py reads that).

    python3 src/RimMandrake/rimflow/selftest_probe_result.py                 every test; exit 0 PASS, 1 FAILED
    python3 src/RimMandrake/rimflow/selftest_probe_result.py --only t_x ...  those alone (the promise-breaks check)
"""
import atexit
import operator
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest_probe_result_")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
FAILS = []


def check(ok, what, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def refuses(fn):
    """True when fn() raises NotAnswered (any other outcome, another exception included, is False)."""
    import probe_result as P
    try:
        fn()
    except P.NotAnswered:
        return True
    except Exception:       # noqa: BLE001  a TypeError is not the promise: the raise must name the cause
        return False
    return False


def t_probe_never_lies():
    """A could-not-look or failed answer raises at once as a truth value, a list or a number."""
    import probe_result as P
    for b in (P.could_not_look("systemctl show failed (rc 1)"), P.failed("store raised OSError")):
        uses = {"bool": lambda: bool(b), "x or []": lambda: b or [], "list": lambda: list(b), "len": lambda: len(b),
                "for": lambda: [x for x in b], "index": lambda: b[0], "in": lambda: 1 in b, "int": lambda: int(b),
                "float": lambda: float(b), "operator.index": lambda: operator.index(b), ".value": lambda: b.value,
                "if": lambda: 1 if b else 0}
        slipped = [k for k, fn in uses.items() if not refuses(fn)]
        check(not slipped, "%s raises NotAnswered on every use as an answer" % b.kind, slipped)
    try:
        bool(P.could_not_look("cgroup.procs unreadable"))
        said = ""
    except P.NotAnswered as e:
        said = str(e)
    check("cgroup.procs unreadable" in said, "the raise names the cause", said)


def t_blind_answers_keep_their_cause():
    """Each blind answer keeps its cause; str() names the kind and the cause; a blank cause is refused."""
    import probe_result as P
    c, f = P.could_not_look("systemctl timed out"), P.failed("boom")
    check(c.cause == "systemctl timed out" and f.cause == "boom", "the cause is kept", (c.cause, f.cause))
    check("could not look" in str(c).lower() and "systemctl timed out" in str(c), "str() of could-not-look", str(c))
    check("failed" in str(f).lower() and "boom" in str(f), "str() of failed", str(f))
    check("boom" in repr(f) and "%s" % f, "repr() and %-formatting never raise", repr(f))
    blank = []
    for mk in (P.could_not_look, P.failed):
        for cause in ("", "   ", None):
            try:
                mk(cause)
                blank.append((mk.__name__, cause))
            except ValueError:
                pass
    check(not blank, "a blank cause is refused", blank)


def t_looked_answers_read_plainly():
    """value(x) reads as x; empty() reads as an empty list and is false."""
    import probe_result as P
    v = P.value([4, 5])
    check(list(v) == [4, 5] and len(v) == 2 and v[1] == 5 and 4 in v and bool(v) and v.value == [4, 5],
          "value([4, 5]) reads as the list", v)
    check((P.value([]) or ["x"]) == ["x"] and not P.value(0) and int(P.value(3)) == 3 and P.value(None).value is None,
          "a measured [] / 0 / None reads as itself")
    e = P.empty()
    check(list(e) == [] and len(e) == 0 and not e and (e or [9]) == [9] and e.value == [] and 7 not in e,
          "empty() reads as an empty list and is false")
    check(str(v) == "[4, 5]" and "%s" % e == "[]" and "[4, 5]" in repr(v) and "empty" in repr(e),
          "a looked answer prints as its content and never raises", (str(v), repr(v), str(e), repr(e)))


def t_four_answers_never_blur():
    """kind is one of four; ok is true for value and empty only; value() of a blind answer raises."""
    import probe_result as P
    ans = [P.value(1), P.empty(), P.could_not_look("c"), P.failed("f")]
    check([a.kind for a in ans] == ["value", "empty", "could_not_look", "failed"] and tuple(P.KINDS) == (
        "value", "empty", "could_not_look", "failed"), "the four kinds", [a.kind for a in ans])
    check([a.ok for a in ans] == [True, True, False, False], "ok is true for value and empty only", [a.ok for a in ans])
    check([a.cause for a in ans[:2]] == [None, None], "a looked answer has no cause")
    check(refuses(lambda: P.value(P.could_not_look("c"))) and refuses(lambda: P.value(P.failed("f"))),
          "value() of a blind answer raises")
    check(P.value(P.value(2)).value == 2 and P.value(P.empty()).kind == "empty", "value() of a looked answer is it")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    for t in (t_probe_never_lies, t_blind_answers_keep_their_cause, t_looked_answers_read_plainly,
              t_four_answers_never_blur):
        if only is not None and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_probe_result")
    return 0


if __name__ == "__main__":
    sys.exit(main())
