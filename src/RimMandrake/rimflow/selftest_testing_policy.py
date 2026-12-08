#!/usr/bin/env python3
"""Selftest for testing_policy.py, the reader of testing_policy.json (TESTING_POLICY_DESIGN_RIGHT_TOOL_RIGHT_TIME).

    python3 src/RimMandrake/rimflow/selftest_testing_policy.py

The shipped file loads and carries the owner-approved mutation rule at its approved values; a malformed file is
refused naming the defect (never a silent default); an unknown param is a KeyError; only D/A params are tunable.
"""
import json
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import testing_policy as TP  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def refused(pol, needle):
    try:
        TP.validate(pol)
    except TP.PolicyError as e:
        return needle in str(e)
    return False


def main():
    pol = TP.load_policy()
    names = set(pol["params"])
    check(len(names) >= 10, "the shipped policy loads with %d params" % len(names))
    # ranges, not his numbers: the owner may move a day count or the bar (RIMMANDRAKE_PIN_TUNABLES_OUT_OF_SELFTESTS)
    check(TP.param("mutation.full_min_stable_days", pol) >= 1, "approved rule: full run only after >= 1 stable day")
    check(TP.param("mutation.full_requires_review_clean", pol) is True, "approved rule: full run only when CLEAN")
    check(0.5 <= TP.param("mutation.score_bar", pol) <= 1, "approved rule: a score bar in [0.5, 1]")
    check(TP.param("mutation.evolving_scope", pol) == "changed_functions", "approved rule: evolving -> changed functions")
    check(all(pol["params"][n]["provenance"] == "O" for n in names if n.startswith("mutation.") and
              n in ("mutation.scope", "mutation.full_min_stable_days", "mutation.full_requires_review_clean",
                    "mutation.score_bar", "mutation.evolving_scope")), "the approved rule's params are provenance O")
    check(not TP.tunable("mutation.full_min_stable_days", pol), "an O param is not tunable by the autotuner")
    check(TP.tunable("testq.fill_cap", pol), "a D param is tunable")
    try:
        TP.param("no.such.param", pol)
        check(False, "unknown param raises KeyError")
    except KeyError:
        check(True, "unknown param raises KeyError")

    good = {"value": 1, "unit": "u", "why": "w", "provenance": "D", "signal": "s"}
    for prov, want in (("O", False), ("C", False), ("D", True), ("A", True)):
        check(TP.tunable("p", {"params": {"p": dict(good, provenance=prov)}}) is want,
              "provenance %s tunable is %s" % (prov, want))
    check(TP.validate({"params": {"a": dict(good)}}) is not None, "a well-formed param validates")
    check(refused({"params": {}}, "no params"), "an empty params object is refused")
    check(refused({"params": {"a": {k: v for k, v in good.items() if k != "signal"}}}, "a: missing signal"),
          "a param missing `signal` is refused by name")
    check(refused({"params": {"a": dict(good, provenance="X")}}, "a: provenance"), "an unknown provenance is refused")
    check(refused({"params": {"a": dict(good, why="  ")}}, "a: why is empty"), "an empty `why` is refused")

    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "tp.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"params": {"x.y": dict(good, value=7)}}, fh)
        check(TP.param("x.y", path=p) == 7, "param() reads an explicit path")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"params": {"x.y": {"value": 7}}}, fh)
        try:
            TP.load_policy(p)
            check(False, "load_policy refuses a malformed file")
        except TP.PolicyError:
            check(True, "load_policy refuses a malformed file")

        entry = dict(good, store_setting="testing.testq.fill_cap")
        del entry["value"]
        with patch("control_settings.setting", return_value=3):
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"params": {"x.y": entry}}, fh)
            check(TP.param("x.y", path=p) == 3, "param() gets a store-backed entry's value from the store")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump({"params": {"x.y": dict(entry, why="")}}, fh)
            try:
                TP.param("x.y", path=p)
            except TP.PolicyError as exc:
                check("x.y: why is empty" in str(exc), "param() names malformed store-backed metadata")
            else:
                check(False, "param() refuses malformed store-backed metadata")

    print("%d failure(s)" % len(FAILS))
    print("reached-the-end")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
