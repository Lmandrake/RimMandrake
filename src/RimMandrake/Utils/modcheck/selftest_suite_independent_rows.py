"""modcheck.selftest_suite_independent_rows -- a scene keeps testing after its first failed claim when later claims do
not depend on it (design/specs/2026-12-15-scene-telemetry/boundary.md §Suite; design/specs/2026-12-10-lean-live-visits/
design.md rule 4, "Spoiled is not failed").

No socket, no game.   python3 src/RimMandrake/Utils/modcheck/selftest_suite_independent_rows.py
"""
import os
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.dirname(_HERE)
for p in (_HERE, _UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

from suite import TestContext, Suite, ExpectationFailed, PASS, FAIL, UNMEASURED  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print("  %s %s  %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILURES.append(name)


class Calls(object):
    def __init__(self):
        self.sent = []

    def call(self, tool, **kw):
        self.sent.append(tool)
        return {"success": True}


def run(chain):
    s = Calls()
    t = TestContext(s)
    chain(t)
    return {c.name: c for c in t.components}, s.sent


def t_an_independent_row_is_scored_after_a_failed_row():
    def chain(t):
        with t.component("first"):
            raise AssertionError("the floor read dead")
        with t.component("second_dep"):
            t.bridge_call("jawa/read_second")
        with t.component("third_indep", independent=True):
            t.bridge_call("jawa/read_third")
        with t.component("fourth_indep_fails", independent=True):
            t.bridge_call("jawa/read_fourth")
            raise AssertionError("the label is wrong")
        with t.component("fifth_dep"):
            pass
    rows, sent = run(chain)
    check("the failed row is FAIL", rows["first"].verdict == FAIL, rows["first"].as_dict())
    check("a dependent row stays UNMEASURED", rows["second_dep"].verdict == UNMEASURED, rows["second_dep"].as_dict())
    check("a dependent row names the row that spoiled it", rows["second_dep"].as_dict().get("spoiled_by") == "first",
          rows["second_dep"].as_dict())
    check("an independent row is scored PASS", rows["third_indep"].verdict == PASS, rows["third_indep"].as_dict())
    check("an independent row runs its calls", "jawa/read_third" in sent and "jawa/read_second" not in sent, sent)
    check("an independent row can FAIL on its own claim", rows["fourth_indep_fails"].verdict == FAIL,
          rows["fourth_indep_fails"].as_dict())
    check("after the independent rows the chain is still latched", rows["fifth_dep"].verdict == UNMEASURED
          and rows["fifth_dep"].as_dict().get("spoiled_by") == "first", rows["fifth_dep"].as_dict())


def t_an_independent_row_stays_unmeasured_after_a_harness_fault():
    for planted, raise_it in (("harness", lambda: (_ for _ in ()).throw(ConnectionError("bridge gone"))),
                              ("unmeasured", lambda: (_ for _ in ()).throw(ExpectationFailed("UNMEASURED: needs a fresh map")))):
        def chain(t, raise_it=raise_it):
            with t.component("first"):
                raise_it()
            with t.component("second_indep", independent=True):
                t.bridge_call("jawa/read_second")
        rows, sent = run(chain)
        check("after a %s fault an independent row is UNMEASURED" % planted,
              rows["second_indep"].verdict == UNMEASURED and "jawa/read_second" not in sent, rows["second_indep"].as_dict())


def t_independent_harness_fault_spoils_later_rows():
    class DriverHeldError(Exception):
        pass

    def chain(t):
        with t.component("A"):
            raise AssertionError("claim failed")
        with t.component("B", independent=True):
            raise DriverHeldError("driver busy")
        with t.component("C", independent=True):
            t.bridge_call("jawa/read_third")

    rows, sent = run(chain)
    check("B's driver fault spoils C", rows["A"].verdict == FAIL and rows["B"].verdict == UNMEASURED
          and rows["C"].verdict == UNMEASURED and rows["C"].spoiled_by == "B" and not sent, rows["C"].as_dict())


def t_census_counts_only_later_independent_rows():
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, "src", "RimMandrake", "Sample")
        os.makedirs(folder)
        cases = [(", independent=True", ""), ("", ", independent=False"),
                 ("", ", independent=True"), ("", ", independent=flag")]
        with open(os.path.join(folder, "validation.py"), "w", encoding="utf-8") as f:
            for i, (first, second) in enumerate(cases):
                f.write(f'@suite.chain("c{i}")\ndef c{i}(t):\n'
                        f'    with t.component("A"{first}): pass\n'
                        f'    with t.component("B"{second}): pass\n')
        output = subprocess.check_output([sys.executable, os.path.join(_HERE, "first_fault_census.py"), root],
                                         text=True)
    check("two chains stop and one is unknown", "with 2+ rows: 4" in output
          and "stop at the first FAIL (no independent row): 2" in output
          and "unknown: 1" in output and "left UNMEASURED by a first-row FAIL): 2" in output, output)


def t_without_the_flag_nothing_changes():
    def chain(t):
        with t.component("a"):
            raise AssertionError("x")
        with t.component("b"):
            t.bridge_call("jawa/b")
    rows, sent = run(chain)
    check("old behaviour: the row after a FAIL is UNMEASURED and sends nothing",
          rows["b"].verdict == UNMEASURED and sent == [], (rows["b"].as_dict(), sent))


def t_the_declaration_probe_takes_the_flag():
    s = Suite("X")

    @s.chain("c")
    def c(t):
        with t.component("a"):
            pass
        with t.component("b", independent=True):
            pass
    check("components_declared walks an independent row", len(s.components_declared()) == 2)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None    # one test, for the page's tests file
    tests = (t_an_independent_row_is_scored_after_a_failed_row,
             t_an_independent_row_stays_unmeasured_after_a_harness_fault,
             t_independent_harness_fault_spoils_later_rows,
             t_census_counts_only_later_independent_rows,
             t_without_the_flag_nothing_changes,
             t_the_declaration_probe_takes_the_flag)
    for fn in tests:
        if only and fn.__name__ != only:
            continue
        print(fn.__name__)
        fn()
    print("FAIL: %s" % FAILURES if FAILURES else "all passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
