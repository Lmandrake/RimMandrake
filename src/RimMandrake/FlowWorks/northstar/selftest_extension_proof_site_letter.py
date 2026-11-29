#!/usr/bin/env python3
"""extension_proof.py: Pyrelands' one-time dry-land letter does not void a FlowWorks chain on the dry calm site.

In-game visit 14 (ArchBig, 2026-11-28 18:03 PST): plot_G_pit's pit_captures_hostile stopped as a surprise. The stop was the
chain's own declared Pirate arriving, plus the ThreatSmall letter "No water here" that Pyrelands' MapComponent_BurnLine.WarnIfDry
sends once per player home with no open water (mandrake.rm.biomes is on flowworks_list; the calm site is dry). Neither resume
rule took it: clockgate.is_fixture_arrival refuses a threat letter beside the arrival. extension_proof now runs its suite
inside clockgate.expected_disturbance with SITE_NOISE, which takes exactly that letter and a declared fixture's arrival.

Cases (offline, no bridge):
  the recorded stop resumes;  the same stop with an undeclared hostile does not;  another threat letter does not;
  a death beside the letter does not;  a critical fixture does not;  extension_proof.main and concept_scenes.main
  each run inside that expectation (an AST read of each main).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils", "modcheck"))

import clockgate as CG  # noqa: E402

fails = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        fails.append(msg)


def stop(*triggers):
    return {"state": "stopped", "stopBy": triggers[-1], "triggers": list(triggers)}


LETTER = {"seq": 6, "kind": "letter", "severity": "threat", "tick": 62, "map": -1, "subjectId": -1,
          "subject": "No water here", "critical": False, "declared": False, "detail": "ThreatSmall letter: No water here"}
ARRIVAL = {"seq": 7, "kind": "hostile_arrival", "severity": "threat", "tick": 85, "map": 0, "subjectId": 21169,
           "subject": "Turkey", "critical": False, "declared": False, "detail": "arrived: Human Pirate (humanlike)"}

try:
    import extension_proof as EP  # noqa: E402
    label, pred = EP.SITE_NOISE
except (ImportError, AttributeError) as ex:
    check(False, "extension_proof.SITE_NOISE exists (label, predicate): %r" % ex)
    sys.exit(1)

CG.FIXTURE_IDS.clear()
CG.FIXTURE_IDS.add(21169)
check(CG.expected_stop_label(stop(LETTER, ARRIVAL), [(label, pred, None)]) == label,
      "the visit-14 stop (dry letter + own declared Pirate) resumes")
CG.FIXTURE_IDS.clear()
check(CG.expected_stop_label(stop(LETTER, ARRIVAL), [(label, pred, None)]) is None,
      "the same stop with the Pirate NOT declared (a real raider) still stops")
CG.FIXTURE_IDS.add(21169)
other = dict(LETTER, subject="Raid", detail="ThreatBig letter: Raid")
check(CG.expected_stop_label(stop(other, ARRIVAL), [(label, pred, None)]) is None, "another threat letter still stops")
death = {"seq": 8, "kind": "death", "severity": "damage", "subjectId": 5, "subject": "Ada", "critical": False}
check(CG.expected_stop_label(stop(LETTER, ARRIVAL, death), [(label, pred, None)]) is None, "a death beside the letter still stops")
crit = dict(ARRIVAL, critical=True)
check(CG.expected_stop_label(stop(LETTER, crit), [(label, pred, None)]) is None, "a critical fixture's arrival still stops")
check(CG.expected_stop_label(stop(dict(LETTER, critical=True)), [(label, pred, None)]) is None,
      "a critical letter still stops")
CG.FIXTURE_IDS.clear()

# concept_scenes (visit 14, ArchBig, 2026-11-28 21:50 PST): sc_hole_prison stopped on its own two declared Pirates beside the same
# letter (evidence sc_hole_prison_20261128T214957). The recorded stop resumes under the one shared rule, and concept_scenes.main
# runs every scene inside it (red before: main had no expected_disturbance).
HOLE = [{"seq": 43, "kind": "hostile_arrival", "severity": "threat", "tick": 32, "map": 0, "subjectId": 24588, "subject": "Turtle",
         "critical": False, "declared": False, "detail": "present at arm: Human Pirate (humanlike)"},
        {"seq": 44, "kind": "hostile_arrival", "severity": "threat", "tick": 32, "map": 0, "subjectId": 24594, "subject": "Hakuja",
         "critical": False, "declared": False, "detail": "present at arm: Human Pirate (humanlike)"},
        dict(LETTER, seq=45, tick=63)]
hole = {"state": "stopped", "stopBy": HOLE[0], "triggers": HOLE}
CG.FIXTURE_IDS.update({24588, 24594})
check(CG.expected_stop_label(hole, [(label, pred, None)]) == label, "the sc_hole_prison stop (two declared Pirates + letter) resumes")
CG.FIXTURE_IDS.discard(24594)
check(CG.expected_stop_label(hole, [(label, pred, None)]) is None, "one of the two Pirates undeclared: still stops")
CG.FIXTURE_IDS.clear()

import ast  # noqa: E402


def main_wraps(fname, call):
    """True when `fname`'s main() calls `call` inside a `with CG.expected_disturbance(*SITE_NOISE)` block."""
    tree = ast.parse(open(os.path.join(HERE, fname), encoding="utf-8").read())
    main = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    return main is not None and any(
        isinstance(w, ast.With) and any(isinstance(i.context_expr, ast.Call)
                                        and getattr(i.context_expr.func, "attr", "") == "expected_disturbance"
                                        and any(isinstance(a, ast.Starred) and getattr(a.value, "id", "") == "SITE_NOISE"
                                                for a in i.context_expr.args) for i in w.items)
        and any(isinstance(c, ast.Call) and getattr(c.func, "id", getattr(c.func, "attr", "")) == call for c in ast.walk(w))
        for w in ast.walk(main))


check(main_wraps("concept_scenes.py", "scene_hole_prison"),
      "concept_scenes.main runs its scenes (scene_hole_prison included) inside CG.expected_disturbance(*SITE_NOISE)")
# the visit-14 plot_G_pit fix itself: without this row, extension_proof.main could drop its wrap and stay green
check(main_wraps("extension_proof.py", "run_suite"),
      "extension_proof.main runs runner.run_suite inside CG.expected_disturbance(*SITE_NOISE)")
import site_noise as SN  # noqa: E402
check(EP.SITE_NOISE is SN.SITE_NOISE, "extension_proof and concept_scenes share site_noise.SITE_NOISE (one rule)")

print("selftest_extension_proof_site_letter.py: %d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
