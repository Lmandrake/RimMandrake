#!/usr/bin/env python3
"""Selftest: a `repaired_check` look scopes only the builder-repaired checks that have no sealed PASS look yet.

Danger guarded: `judge_beside.look` scoped every repaired_check look to ALL builder-repaired checks of the commit
(`--scene` only labels the request). Ignition 0.2.0 visit 1 (2026-12-11): the builder asked for one look per check
(sc_fan, then sc_blast, then sc_ash_storm); the first look LOOK-Ignition-repaired_check-1-451de0 already judged and
sealed a PASS on all three, and the second and third (d3b95e, b8e445, about 300k and 240k weighted tokens each) judged
the same three checks at the same commit again. overmeasure.py raised OVER-MEASURE on both, rightly.
Still owed: a check with no sealed PASS, a check whose only look REFUSED or was voided or has a broken seal, and a
check the builder repaired again at another commit.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_beside as JB  # noqa: E402

FAILS = []
MOD = "FakeMod"
SHA = "b5064f70958e757cd3ae14754b710cf321a617f8"
CHECKS = ("sc_a", "sc_b", "sc_c")


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def verdict(scope, *, verdict="PASS", void=False, commit=SHA, both=True, seal=True, look_id="LOOK-X-1"):
    rec = {"kind": "repaired_check", "verdict": verdict, "scope": list(scope), "commit": commit, "void": void,
           "sealed": True, "both_readings_shown": both, "look_id": look_id}
    rec["seal_sha256"] = JB._seal_digest(rec) if seal else "0" * 64
    return rec


def root_with(records):
    d = tempfile.mkdtemp(prefix="rcl-")
    p = os.path.join(d, "design", "concepts", MOD, JB.SEALED_REL)
    os.makedirs(os.path.dirname(p))
    with open(p, "w") as f:
        f.write("".join(json.dumps(r) + "\n" for r in records))
    return d


def ask(records, scene="sc_b"):
    """-> (scope the look judged | None, error). Runs the real `look`, with the rest of the room stubbed out."""
    root = root_with(records)
    seen = {}
    repaired = {c: {"red": {"verdict": "FAIL"}, "green": {"verdict": "PASS"}} for c in CHECKS}
    saved = {n: getattr(JB, n) for n in ("look_route", "look_inputs", "repaired_look_rows", "stage_repair_evidence",
                                         "run_look")}
    JB.look_route = lambda *a, **k: {}
    JB.look_inputs = lambda *a, **k: ({}, [], {})
    JB.repaired_look_rows = lambda *a, **k: dict(repaired)
    JB.stage_repair_evidence = lambda *a, **k: []
    JB.run_look = lambda root_, request, room, scope, *a, **k: seen.update(scope=list(scope)) or {"verdict": "PASS"}
    try:
        JB.look(root, MOD, "repaired_check", SHA, "opus", runner=None, scene=scene)
        return seen.get("scope"), None
    except JB.Refused as e:
        return None, str(e)
    finally:
        for n, f in saved.items():
            setattr(JB, n, f)


def main():
    scope, err = ask([])
    ok(scope == list(CHECKS), "no sealed look yet: all three repaired checks are owed (%s, %s)" % (scope, err))

    first = verdict(CHECKS, look_id="LOOK-X-1")
    scope, err = ask([first], scene="sc_b")
    ok(scope is None and err and "LOOK-X-1" in err,
       "all three already have a sealed PASS: the second look is refused and names the first (%s, %s)" % (scope, err))

    scope, err = ask([verdict(("sc_a",))], scene="sc_b")
    ok(scope == ["sc_b", "sc_c"], "only sc_a has a sealed PASS: the look judges sc_b and sc_c (%s, %s)" % (scope, err))

    scope, err = ask([verdict(("sc_a",), look_id="LOOK-X-1"),
                      verdict(("sc_b",), look_id="LOOK-X-2")])
    ok(scope == ["sc_c"],
       "separate sealed PASS looks for sc_a and sc_b leave only sc_c owed (%s, %s)" % (scope, err))

    # still owed
    for what, rec in (("a REFUSE look", verdict(CHECKS, verdict="REFUSE")),
                      ("a voided PASS", verdict(CHECKS, void=True)),
                      ("a PASS with a broken seal", verdict(CHECKS, seal=False)),
                      ("a PASS that did not show both readings", verdict(CHECKS, both=False)),
                      ("a PASS on another commit", verdict(CHECKS, commit="1" * 40))):
        scope, err = ask([rec])
        ok(scope == list(CHECKS), "%s does not clear the checks (%s, %s)" % (what, scope, err))
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
