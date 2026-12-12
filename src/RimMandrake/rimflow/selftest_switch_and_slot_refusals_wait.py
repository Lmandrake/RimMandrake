#!/usr/bin/env python3
"""A launch refused by a control switch, the router's wait for a slot, or a machine's load line is a wait and owes no repair run.

Part: the Maturation tick's refusal classes (maturation_autonomy.wait_refusal, form_fault.fault_class).
Danger guarded: a refusal that ends by itself read as a fault of form owes a repair run with nothing to repair, and the
mod sits at `repairing` (ExplosiveKnockback, 85 min on 2026-12-11). Reads: maturation_autonomy.py, form_fault.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form_fault as FF             # noqa: E402
import maturation_autonomy as AUT   # noqa: E402

SWITCH = ("codex whole-job send on red deciders T_SETTINGS_SCREEN refused (OFF (family:list_dispatch, act ct_000932 at "
          "2026-12-10 08:55:07 PM PST): Fixer, on his order of 8:53 PM PST 2026-12-10: new ticket launching is off "
          "entirely; this window is the only launcher); not falling back to Claude")
SLOT = ("retry of RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_THE_GATE, filed earlier; publish: pushed; "
        "REFUSED: stated model opus waits: SteveDesktop: no free Claude slots; Archmagi: no free Claude slots")
LOAD = ("road-back item filed by the steward; REFUSED: pinned machine Archmagi is closed: Archmagi: 1.40 per CPU (load "
        "19.67, 14 CPUs) is at or over the machine's line")     # Pyrelands, 2026-12-12 4:39 AM PST: a brake, no fault
FORMS = ("REFUSED: the brief has no end condition", "codex whole-job send refused (the item text is OFF topic)",
         "spawn refused: the stated model is not on the ladder")

bad = []
for name, text in (("switch", SWITCH), ("slot", SLOT), ("load", LOAD)):
    if not (AUT.wait_refusal(text) and FF.fault_class(text) == "wait"):
        bad.append("%s reads %s, not wait" % (name, FF.fault_class(text)))
for text in FORMS:
    if AUT.wait_refusal(text) or FF.fault_class(text) != "form":
        bad.append("a fault of form reads wait: %s" % text)
for b in bad:
    print("FAIL", b)
print("selftest_switch_and_slot_refusals_wait: %s (%d readings)" % ("FAIL" if bad else "PASS", 3 + len(FORMS)))
sys.exit(1 if bad else 0)
