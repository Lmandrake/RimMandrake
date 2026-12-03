#!/usr/bin/env python3
"""selftest_red_supporting_routed: the promises of design/specs/2026-12-02-red-supporting-test-routed/boundary.md, one
test per promise, each named as the promise is. A red offline test that decides no bar gets one advisory item from the
certificate rerun unit (Gimme Some Slack's T_H_EXPLODE_PARSE stayed red about 16 h with no owner; item
RIMMANDRAKE_OWN_RED_SUPPORTING_TEST_SIXTEEN_HOURS_UNSEEN). No game, no network, no real filing or publish."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="red_support_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_dispatcher")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "_maturation")
import maturation_dispatch as MD  # noqa: E402

MOD = "KMod"
NOW = 1795430000.0
NAME = "RIMMANDRAKE_GREEN_KMOD_T_PARSE_SUPPORT_RED"


def stamp(result, build="b1", rc=None):
    return {"ran": result != "UNRUN", "rc": rc if rc is not None else (0 if result == "PASS" else 1), "at": "2026-12-02T10:00:00Z",
            "result": result, "build": build, "command": "python3 x.py", "last": "failures=1"}


def table(stamps):
    """stamps {test: runs_today}; T_DEC is decided, T_OFF offline-decided, every other test only supports."""
    return {"tests": {t: {"kind": "offline", "command": "python3 x.py", "runs_today": s} for t, s in stamps.items()},
            "bars": [{"id": "b1", "decides": ["T_DEC"], "offline_decides": ["T_OFF"], "supports": ["T_PARSE", "T_CUT"]}]}


def clone_with(stamps):
    root = tempfile.mkdtemp(prefix="clone_", dir=TMP)
    d = os.path.join(root, "design", "concepts", MOD, "version")
    os.makedirs(d)
    with open(os.path.join(d, "test_table.json"), "w") as f:
        json.dump(table(stamps), f)
    return root


class Filer:
    def __init__(self, ok=True):
        self.calls, self.ok = [], ok

    def __call__(self, name, title, why):
        self.calls.append((name, title, why))
        return (True, "filed %s" % name) if self.ok else (False, "spawn refused: test")


def t_a_red_supporting_test_is_found():
    root = clone_with({"T_DEC": stamp("FAIL"), "T_OFF": stamp("FAIL"), "T_PARSE": stamp("FAIL"),
                       "T_CUT": stamp("UNMEASURED", rc=-1), "T_GREEN": stamp("PASS")})
    reds, err = MD.support_reds(root, MOD, {"ran": 5, "failed": ["T_DEC", "T_OFF", "T_PARSE", "T_CUT"]})
    return err is None and sorted(reds or {}) == ["T_PARSE"] and reds["T_PARSE"]["build"] == "b1", \
        "reds %s err %s" % (reds, err)


def t_no_reading_is_could_not_look():
    root = clone_with({"T_PARSE": stamp("FAIL")})
    a = MD.support_reds(root, MOD, None)
    b = MD.support_reds(root, MOD, {"ran": 0, "failed": [], "error": "no table"})
    c = MD.support_reds(os.path.join(TMP, "nowhere"), MOD, {"ran": 1, "failed": ["T_PARSE"]})
    good = all(r[0] is None and r[1] for r in (a, b, c))
    return good, "no run %s; run error %s; no table %s" % (a, b, c)


def t_a_red_supporting_test_gets_one_item():
    filer, book = Filer(), {}
    routes = MD.route_support_reds(MOD, {"T_PARSE": stamp("FAIL")}, book, {"OTHER_ITEM_ONE_TWO"}, lambda ids: set(),
                                   filer, NOW)
    r = routes.get("T_PARSE") or {}
    title = filer.calls[0][1] if filer.calls else ""
    good = (len(filer.calls) == 1 and filer.calls[0][0] == NAME and r.get("item") == NAME and r.get("filed") is True
            and all(w in title for w in (MOD, "T_PARSE", "b1")) and book.get("T_PARSE", {}).get("item") == NAME)
    return good, "calls %s routes %s book %s" % (filer.calls, routes, book)


def t_an_open_item_is_reused_never_a_second():
    filer, book = Filer(), {"T_PARSE": {"item": NAME, "build": "b1"}}
    routes = MD.route_support_reds(MOD, {"T_PARSE": stamp("FAIL", build="b2")}, book, {NAME}, lambda ids: set(), filer, NOW)
    r = routes.get("T_PARSE") or {}
    return not filer.calls and r.get("item") == NAME and r.get("filed") is False, "calls %s routes %s" % (filer.calls, routes)


def t_an_ended_item_on_the_same_build_is_not_refiled():
    filer, book = Filer(), {"T_PARSE": {"item": NAME, "build": "b1"}}
    same = MD.route_support_reds(MOD, {"T_PARSE": stamp("FAIL", build="b1")}, book, {NAME}, lambda ids: set(ids),
                                 filer, NOW)
    quiet = not filer.calls and same["T_PARSE"]["filed"] is False
    known = {NAME}
    new = MD.route_support_reds(MOD, {"T_PARSE": stamp("FAIL", build="b2")}, book, known, lambda ids: set(ids),
                                filer, NOW)
    r = new.get("T_PARSE") or {}
    good = (quiet and len(filer.calls) == 1 and r.get("filed") is True and r.get("item") not in (None, NAME)
            and book["T_PARSE"] == {"item": r.get("item"), "build": "b2"})
    return good, "same build %s; new build %s; calls %s" % (same, new, filer.calls)


def t_a_filing_that_fails_says_so():
    filer, book = Filer(ok=False), {}
    routes = MD.route_support_reds(MOD, {"T_PARSE": stamp("FAIL")}, book, {"X_Y_Z"}, lambda ids: set(), filer, NOW)
    r = routes.get("T_PARSE") or {}
    return r.get("item") is None and "refused" in str(r.get("error")) and book == {}, "routes %s book %s" % (routes, book)


def _worker(stamps, failed, filer, ok=True, known=("SOME_ITEM_NAME",)):
    root = clone_with(stamps)

    def runner(argv, **k):
        if "certificate" in argv:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"ok": ok, "rows": [], "run": {
                "ran": len(failed), "failed": failed}}), "")
        if "status" in argv:
            return subprocess.CompletedProcess(argv, 0, " M design/concepts/%s/version/test_table.json\n" % MOD, "")
        if argv and argv[0] == "./publish":
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED 0123abcd\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    return MD.cert_rerun_worker(MOD, "k1", "rm-cert-rerun-1", runner=runner, take=lambda name: (root, "made"),
                                now=lambda: NOW, fx={"file": filer, "known": lambda: set(known),
                                                     "ended": lambda ids: set()})


def t_the_worker_routes_and_the_gate_is_unchanged():
    try:
        os.remove(MD.support_book_path(MOD))
    except FileNotFoundError:
        pass
    filer = Filer()
    st = {"T_PARSE": stamp("FAIL"), "T_DEC": stamp("PASS")}
    first = _worker(st, ["T_PARSE"], filer, ok=False)
    again = _worker(st, ["T_PARSE"], filer, ok=True)
    os.remove(MD.support_book_path(MOD))
    bad = _worker(st, ["T_PARSE"], Filer(ok=False), ok=True)
    routing_failure = _worker(st, ["T_PARSE"], filer, known=())
    good = (first.get("ok") is False and again.get("ok") is True
            and (first.get("support_routes") or {}).get("T_PARSE", {}).get("filed") is True
            and len(filer.calls) == 1 and (again.get("support_routes") or {}).get("T_PARSE", {}).get("filed") is False
            and first.get("published") == "0123abcd" and bad.get("published") == "0123abcd"
            and (bad.get("support_routes") or {}).get("T_PARSE", {}).get("error")
            and routing_failure.get("support_error") and routing_failure.get("published") == "0123abcd")
    return good, "first %s; again %s; filing refused %s; routing failure %s; calls %d" % (
        first, again, bad.get("support_routes"), routing_failure, len(filer.calls))


def main():
    tests = [t_a_red_supporting_test_is_found, t_no_reading_is_could_not_look, t_a_red_supporting_test_gets_one_item,
             t_an_open_item_is_reused_never_a_second, t_an_ended_item_on_the_same_build_is_not_refiled,
             t_a_filing_that_fails_says_so, t_the_worker_routes_and_the_gate_is_unchanged]
    bad = 0
    try:
        for t in tests:
            try:
                ok, why = t()
            except Exception as e:  # noqa: BLE001  a crash is a FAIL with its cause
                ok, why = False, "%s: %s" % (type(e).__name__, e)
            bad += not ok
            print("%s %s: %s" % ("PASS" if ok else "FAIL", t.__name__[2:].replace("_", "-"), why))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("ALL PASS" if not bad else "%d of %d FAIL" % (bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
