#!/usr/bin/env python3
"""A launch refused by a control switch, the router's wait for a slot, a closed pinned machine, or a machine's load line is a wait and owes no repair run.

Part: the Maturation tick's refusal classes (maturation_autonomy.wait_refusal, form_fault.fault_class, maturation_dispatch.form_repair_rows, maturation_dispatch.form_repair_step).
Danger guarded: a refusal that ends by itself read as a fault of form owes a repair run with nothing to repair, and the
mod sits at `repairing` (ExplosiveKnockback, 85 min on 2026-12-11; Pyrelands, 2026-12-12 and 2026-12-13). Reads: maturation_autonomy.py, form_fault.py, maturation_dispatch.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form_fault as FF             # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import maturation_dispatch as MD    # noqa: E402

SWITCH = ("codex whole-job send on red deciders T_SETTINGS_SCREEN refused (OFF (family:list_dispatch, act ct_000932 at "
          "2026-12-10 08:55:07 PM PST): Fixer, on his order of 8:53 PM PST 2026-12-10: new ticket launching is off "
          "entirely; this window is the only launcher); not falling back to Claude")
SLOT = ("retry of RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_THE_GATE, filed earlier; publish: pushed; "
        "REFUSED: stated model opus waits: SteveDesktop: no free Claude slots; Archmagi: no free Claude slots")
LOAD = ("road-back item filed by the steward; REFUSED: pinned machine Archmagi is closed: Archmagi: 1.40 per CPU (load "
        "19.67, 14 CPUs) is at or over the machine's line")     # Pyrelands, 2026-12-12 4:39 AM PST: a brake, no fault
PINNED_SLOTS = ("road-back item filed by the steward; REFUSED: pinned machine Archmagi is closed: "
                "Archmagi: no free Claude slots")               # Pyrelands, 2026-12-13 12:04 AM PST: full Claude slots
PINNED_ACCOUNT = ("road-back item filed by the steward; REFUSED: pinned machine Archmagi is closed: "
                  "Archmagi: account steven is at its line (8% left <= 10% line)")
CLIMB_SLOTS = "REFUSED: climb route claude:opus:high is closed: Archmagi: no free Claude slots"
WAITS = (
    ("switch", SWITCH),
    ("slot", SLOT),
    ("load", LOAD),
    ("pinned_slots", PINNED_SLOTS),
    ("pinned_account", PINNED_ACCOUNT),
    ("climb_slots", CLIMB_SLOTS),
)
FORMS = (
    "REFUSED: the brief has no end condition",
    "codex whole-job send refused (the item text is OFF topic)",
    "spawn refused: the stated model is not on the ladder",
    "REFUSED: pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop",
    "REFUSED: pinned machine Archmagi is unavailable (absent from router snapshot)",
    "REFUSED: pinned machine SteveDesktop is gone",
)


def t_pinned_machine_and_slot_waits():
    """Control switches, model slot waits, closed pinned machine waits, and bare Claude slot waits read as wait."""
    bad = []
    for name, text in WAITS:
        if not (AUT.wait_refusal(text) and FF.fault_class(text) == "wait"):
            bad.append("%s reads %s, not wait" % (name, FF.fault_class(text)))
    return bad


def t_form_faults_stay_form():
    """True form refusals (including pin conflicts and missing-machine router faults) still read as form."""
    bad = []
    for text in FORMS:
        if AUT.wait_refusal(text) or FF.fault_class(text) != "form":
            bad.append("a fault of form reads wait: %s" % text)
    return bad


def t_tick_owes_no_repair_for_pinned_slot_wait():
    """form_repair_rows owes no repair for PINNED_SLOTS; form_repair_step clears an owed PINNED_SLOTS record to wait."""
    bad = []
    now = 1797150000.0
    st = {"mods": {"Pyrelands": {"form_repairs": []}}}
    rows = [{"mod": "Pyrelands", "stage": "in_game", "decision": "launch_failed", "why": PINNED_SLOTS}]
    MD.form_repair_rows(st, rows, now)
    if st["mods"]["Pyrelands"]["form_repairs"] or rows[0]["decision"] == "repairing":
        bad.append("form_repair_rows owed a repair for pinned_slots: %r %r" % (
            rows[0]["decision"], st["mods"]["Pyrelands"]["form_repairs"]))

    st2 = {"mods": {"Pyrelands": {"form_repairs": [
        {"fp": FF.fingerprint(PINNED_SLOTS), "what": FF.what_of(PINNED_SLOTS), "text": PINNED_SLOTS,
         "where": "Pyrelands in_game", "at": now - 60, "state": "owed", "unit": None, "item": None, "seen": 1}
    ]}}}
    rows2 = [{"mod": "Pyrelands", "stage": "in_game", "decision": "launch", "why": "fixer ready"}]
    started = []
    left = MD.form_repair_step("/nonexistent", {}, st2, rows2, ["Pyrelands"], now, apply=True,
                               fx={"repair_launch": lambda *a, **k: (started.append(a), (True, "ok", "u"))[1]})
    rec = st2["mods"]["Pyrelands"]["form_repairs"][0]
    if started or left != ["Pyrelands"] or rec.get("state") != "wait":
        bad.append("form_repair_step did not clear owed pinned_slots to wait: started=%r left=%r state=%r" % (
            started, left, rec.get("state")))

    st3 = {"mods": {"Pyrelands": {"form_repairs": []}}}
    conflict = "REFUSED: pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop"
    rows3 = [{"mod": "Pyrelands", "stage": "in_game", "decision": "launch_failed", "why": conflict}]
    MD.form_repair_rows(st3, rows3, now)
    if rows3[0]["decision"] != "repairing" or len(st3["mods"]["Pyrelands"]["form_repairs"]) != 1:
        bad.append("form_repair_rows failed to owe a repair for pin conflict: %r %r" % (
            rows3[0]["decision"], st3["mods"]["Pyrelands"]["form_repairs"]))
    return bad


def main():
    bad = []
    for fn in (t_pinned_machine_and_slot_waits, t_form_faults_stay_form, t_tick_owes_no_repair_for_pinned_slot_wait):
        bad.extend(fn())
    for b in bad:
        print("FAIL", b)
    total = len(WAITS) + len(FORMS) + 3
    print("selftest_switch_and_slot_refusals_wait: %s (%d readings)" % ("FAIL" if bad else "PASS", total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
