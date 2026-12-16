#!/usr/bin/env python3
"""A launch refused by a control switch, the router's wait for a slot, a closed pinned machine, a Claude start pause, or a machine's load line is a wait and owes no repair run.

Part: the Maturation tick's refusal classes (maturation_autonomy.wait_refusal, form_fault.fault_class, maturation_dispatch.form_repair_rows, maturation_dispatch.form_repair_step).
Danger guarded: a refusal that ends by itself read as a fault of form owes a repair run with nothing to repair, and the
mod sits at `repairing` (ExplosiveKnockback, 85 min on 2026-12-11; Pyrelands, 2026-12-12 and 2026-12-13; DirectSun, 2026-12-16). Reads: maturation_autonomy.py, form_fault.py, maturation_dispatch.py, list_dispatch.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form_fault as FF             # noqa: E402
import list_dispatch as LD          # noqa: E402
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
CLAUDE_PAUSE_BOTH = (
    "road-back item filed by the steward; REFUSED: SteveDesktop: Claude start pause: on (his order 2026-12-15 6:28 PM "
    "PST: ultra low token usage, no Claude account models; Codex and Gemini carry the work. Lift when he says or "
    "after the Claude resets (system 12:00 PM PST Wed); until after the system account reset, Wed 2026-12-16 12:00 PM "
    "PST (his order of 2026-12-15 6:28 PM PST); Operations lifts it at its incident read after that reset); Archmagi: "
    "Claude start pause: on (his order 2026-12-15 6:28 PM PST: ultra low token usage, no Claude account models; Codex "
    "and Gemini carry the work. Lift when he says or after the Claude resets (system 12:00 PM PST Wed); until after "
    "the system account reset, Wed 2026-12-16 12:00 PM PST (his order of 2026-12-15 6:28 PM PST); Operations lifts it "
    "at its incident read after that reset)"
)                                                               # DirectSun, 2026-12-16 12:00 PM PST: Claude start pause
CLAUDE_PAUSE_SINGLE = "REFUSED: Archmagi: Claude start pause: on (owner order)"
WAITS = (
    ("switch", SWITCH),
    ("slot", SLOT),
    ("load", LOAD),
    ("pinned_slots", PINNED_SLOTS),
    ("pinned_account", PINNED_ACCOUNT),
    ("climb_slots", CLIMB_SLOTS),
    ("claude_pause_both", CLAUDE_PAUSE_BOTH),
    ("claude_pause_single", CLAUDE_PAUSE_SINGLE),
)
FORMS = (
    "REFUSED: the brief has no end condition",
    "codex whole-job send refused (the item text is OFF topic)",
    "spawn refused: the stated model is not on the ladder",
    "REFUSED: pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop",
    "REFUSED: pinned machine Archmagi is unavailable (absent from router snapshot)",
    "REFUSED: pinned machine SteveDesktop is gone",
    "REFUSED: Archmagi: Claude start pause: UNMEASURED (claude_pause needs a boolean `on`); Claude starts wait",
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


def t_tick_owes_no_repair_for_claude_start_pause():
    """Claude start pause from list_dispatch.claude_pause_reason reads wait and owes no repair; UNMEASURED stays form."""
    bad = []
    now = 1797451227.0
    live_pause = LD.claude_pause_reason({"claude_pause": {"on": True, "reason": "owner pause", "until": "noon"}})
    live_text = "road-back item filed by the steward; REFUSED: SteveDesktop: %s; Archmagi: %s" % (live_pause, live_pause)
    if not (AUT.wait_refusal(live_text) and FF.fault_class(live_text) == "wait"):
        bad.append("live claude_pause_reason reads %s, not wait: %s" % (FF.fault_class(live_text), live_text))

    unmeasured = LD.claude_pause_reason({"claude_pause": {"on": "yes"}})
    unmeasured_text = "REFUSED: Archmagi: %s" % unmeasured
    if AUT.wait_refusal(unmeasured_text) or FF.fault_class(unmeasured_text) != "form":
        bad.append("UNMEASURED claude_pause_reason reads wait instead of form: %s" % unmeasured_text)

    st = {"mods": {"DirectSun": {"form_repairs": []}}}
    rows = [{"mod": "DirectSun", "stage": "in_game", "decision": "launch_failed", "why": CLAUDE_PAUSE_BOTH}]
    MD.form_repair_rows(st, rows, now)
    if st["mods"]["DirectSun"]["form_repairs"] or rows[0]["decision"] == "repairing":
        bad.append("form_repair_rows owed a repair for claude_pause_both: %r %r" % (
            rows[0]["decision"], st["mods"]["DirectSun"]["form_repairs"]))

    st2 = {"mods": {"DirectSun": {"form_repairs": [
        {"fp": FF.fingerprint(CLAUDE_PAUSE_BOTH), "what": FF.what_of(CLAUDE_PAUSE_BOTH), "text": CLAUDE_PAUSE_BOTH,
         "where": "DirectSun in_game", "at": now - 60, "state": "owed", "unit": None, "item": None, "seen": 1}
    ]}}}
    rows2 = [{"mod": "DirectSun", "stage": "in_game", "decision": "launch", "why": "fixer ready"}]
    started = []
    left = MD.form_repair_step("/nonexistent", {}, st2, rows2, ["DirectSun"], now, apply=True,
                               fx={"repair_launch": lambda *a, **k: (started.append(a), (True, "ok", "u"))[1]})
    rec = st2["mods"]["DirectSun"]["form_repairs"][0]
    if started or left != ["DirectSun"] or rec.get("state") != "wait":
        bad.append("form_repair_step did not clear owed claude_pause_both to wait: started=%r left=%r state=%r" % (
            started, left, rec.get("state")))
    return bad


def main():
    bad = []
    for fn in (t_pinned_machine_and_slot_waits, t_form_faults_stay_form,
               t_tick_owes_no_repair_for_pinned_slot_wait, t_tick_owes_no_repair_for_claude_start_pause):
        bad.extend(fn())
    for b in bad:
        print("FAIL", b)
    total = len(WAITS) + len(FORMS) + 7
    print("selftest_switch_and_slot_refusals_wait: %s (%d readings)" % ("FAIL" if bad else "PASS", total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
