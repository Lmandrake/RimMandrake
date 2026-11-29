#!/usr/bin/env python3
"""extension_proof.py: Pyrelands' one-time dry-land letter does not void a FlowWorks chain on the dry calm site.

In-game visit 14 (ArchBig, 2026-11-28 18:03 PST): plot_G_pit's pit_captures_hostile stopped as a surprise. The stop was the
chain's own declared Pirate arriving, plus the ThreatSmall letter "No water here" that Pyrelands' MapComponent_BurnLine.WarnIfDry
sends once per player home with no open water (mandrake.rm.biomes is on flowworks_list; the calm site is dry). Neither resume
rule took it: clockgate.is_fixture_arrival refuses a threat letter beside the arrival. extension_proof now runs its suite
inside clockgate.expected_disturbance with SITE_NOISE, which takes exactly that letter and a declared fixture's arrival.

Cases (offline, no bridge):
  the recorded stop resumes;  the same stop with an undeclared hostile does not;  another threat letter does not;
  a death beside the letter does not;  a critical fixture does not.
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

print("selftest_extension_proof_site_letter.py: %d failure(s)" % len(fails))
sys.exit(1 if fails else 0)
