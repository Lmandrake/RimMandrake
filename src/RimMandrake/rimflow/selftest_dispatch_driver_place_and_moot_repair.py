#!/usr/bin/env python3
"""selftest_dispatch_driver_place_and_moot_repair.py - two faults of the mod dispatcher's tick that kept three mods
waiting beside a free game (item RIMMANDRAKE_FIX_TICK_WRONG_GAME_FOR_DRIVER_AND_STALE_CERT_REFUSAL, 2026-12-10).

    python3 src/RimMandrake/rimflow/selftest_dispatch_driver_place_and_moot_repair.py

Fault 1: a run launched by hand has RM_GAME_INSTANCE=a in its record, whatever game it then took. The tick named
ArchBig as driven while the lock of ArchBig read FREE and the run held ArchSmall, so FlowWorks and UtilityCreatures
waited for a visit beside a free game. Each case below is a promise: a driver is placed by the game locks.
Fault 2: a form repair owed for a certificate refusal stayed owed after the certificate read OK, and the mod read
`repairing` for ever (WreckedMachines, 120 min).
The locks are stand-ins (fx["locks"]); no game, no lock file and no run record is read.
Exit 0 when every check passes; 1 otherwise.
"""
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

import maturation_dispatch as MD  # noqa: E402
import control as C  # noqa: E402

FAILS = []
NOW = 1796950000.0
HAND = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796937741"
OTHER = "rm-detached-bench-rimmandrake-drive-flowworks-in-game-visi-1796932451"


def check(ok, line):
    print("%s  %s" % ("PASS" if ok else "FAIL", line))
    if not ok:
        FAILS.append(line)


def held(unit, clone="/c/x"):
    return {"state": "HELD", "role_unit": unit, "clone": clone}


FREE = {"state": "FREE"}


def facts_of(**games):
    """facts of one mod whose live in-game drivers are {unit: record game}."""
    return {"Pyrelands": {"stage": "in_game", "ingame_live": list(games), "ingame_games": dict(games)}}


def place(games, locks, st=None):
    st = st if st is not None else {"mods": {}}
    out = MD.place_drivers({"game_instances": ["a", "b"]}, st, facts_of(**games), {"locks": lambda g: locks.get(g)})
    return out["Pyrelands"]


def bridge_free(p, game="a"):
    return True, "TAKEABLE  free"


def t_lock_names_the_driver_over_its_record():
    """the case of 2026-12-10: the record says a, the lock of ArchSmall (b) names the unit, the lock of ArchBig is FREE"""
    f = place({HAND: "a"}, {"a": FREE, "b": held(HAND)})
    got, why = MD.pick_game({"game_instances": ["a", "b"]}, bridge_free, "FlowWorks visit",
                            MD.held_games([HAND], f["ingame_games"]), hold=lambda g: None)
    check(f["ingame_games"] == {HAND: "b"} and got == "a" and not why,
          "lock-names-the-driver-over-its-record: placed %s; the free ArchBig is picked (%s, %s)" % (
              f["ingame_games"], got, why))


def t_unplaced_driver_holds_no_game():
    """no lock names the hand-launched driver: it is said as 'could not place', and no game is named as driven"""
    f = place({HAND: "a"}, {"a": FREE, "b": FREE})
    said = MD.unplaced_whys({"Pyrelands": f})
    check(f["ingame_games"] == {HAND: None} and MD.held_games([HAND], f["ingame_games"]) == {}
          and len(said) == 1 and said[0].startswith("could not place " + HAND) and "FREE" in said[0],
          "unplaced-driver-holds-no-game: placed %s, said %s" % (f["ingame_games"], said))


def t_two_drivers_never_take_one_game():
    """the one-driver rule: the lock names OTHER on b; a hand-launched driver whose record says b is not placed on b"""
    f = place({OTHER: "b", HAND: "b"}, {"a": FREE, "b": held(OTHER)})
    held_map = MD.held_games([OTHER, HAND], f["ingame_games"])
    check(held_map == {"b": OTHER} and f["ingame_games"][HAND] is None,
          "two-drivers-never-take-one-game: held %s, placed %s" % (held_map, f["ingame_games"]))


def t_the_record_stands_where_a_lock_agrees_or_cannot_be_read():
    agree = place({HAND: "a"}, {"a": held(HAND), "b": FREE})["ingame_games"]
    blind = place({HAND: "a"}, {})["ingame_games"]                    # no lock readable here: could not look
    far = place({HAND: "stevedesktop.b"}, {"a": FREE, "b": FREE})["ingame_games"]
    clone = place({HAND: "a"}, {"a": FREE, "b": held(None, clone="/c/pyre")}, st=None)["ingame_games"]
    check(agree == {HAND: "a"} and blind == {HAND: "a"} and far == {HAND: "stevedesktop.b"} and clone == {HAND: None},
          "record-stands-where-a-lock-agrees-or-cannot-be-read: %s %s %s (a lock naming no unit: %s)" % (
              agree, blind, far, clone))


def t_a_run_the_tick_launched_keeps_its_game_until_its_lock_names_it():
    """it has not claimed yet: the tick's own record of the launch (ingame_auto) keeps it on its game, so the next
    tick does not launch a second driver on that game"""
    st = {"mods": {"Pyrelands": {"ingame_auto": [{"unit": HAND, "visit_id": "0.3.0#1"}]}}}
    f = place({HAND: "a"}, {"a": FREE, "b": FREE}, st=st)
    check(f["ingame_games"] == {HAND: "a"} and not f["ingame_unplaced"],
          "tick-launched-run-keeps-its-game-until-its-lock-names-it: %s" % f["ingame_games"])


def t_place_drivers_reads_the_lock_once():
    """the facts of 2026-12-10 placed once; a second call changes nothing"""
    cfg = {"game_instances": ["a", "b"], "advancing": ["Pyrelands"], "ingame_enabled": True}
    f = facts_of(**{HAND: "a"})
    f["Pyrelands"]["ingame_games"] = {HAND: "a"}
    st = {"mods": {}}
    fx = {"locks": lambda g: {"a": FREE, "b": held(HAND)}.get(g)}
    out = MD.place_drivers(cfg, st, f, fx)
    again = MD.place_drivers(cfg, st, out, fx)          # idempotent: a second reading changes nothing
    check(MD.driver_games(out) == {HAND: "b"} and again is out,
          "place-drivers-reads-the-lock-once: %s, idempotent %s" % (MD.driver_games(out), again is out))


# ---- fault 2 ------------------------------------------------------------------------------------------------------

def cert_repair(state="owed"):
    return {"fp": "f1", "what": "WreckedMachines: blind cycle 1: waiting on its certificate, which refuses", "text": "t",
            "where": "WreckedMachines certificate", "book": "cert_rerun", "key": "ccfcac81351c", "at": NOW - 7200,
            "state": state, "unit": None, "item": "RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_FOUR",
            "seen": 92, "launch_failed": "refused 3 times", "repair_tries": 3}


def t_a_certificate_that_reads_ok_withdraws_the_owed_repair():
    s = {"form_repairs": [cert_repair()]}
    said = MD.withdraw_moot_repairs(s, {"certificate": {"ok": True, "rows": []}}, NOW)
    rows = [{"mod": "WreckedMachines", "decision": "launch", "why": "blind cycle 1"}]
    la = MD.form_repair_step("/nonexistent", {}, {"mods": {"WreckedMachines": s}}, rows, ["WreckedMachines"], NOW, False)
    r0 = s["form_repairs"][0]
    check(r0["state"] == "moot" and "no longer refused" in r0["how"] and "no longer refused" in said
          and la == ["WreckedMachines"] and rows[0]["decision"] == "launch" and "repairing" not in rows[0],
          "certificate-ok-withdraws-the-owed-repair: state %s, launches %s, decision %s" % (
              r0["state"], la, rows[0]["decision"]))


def t_tick_withdraws_the_repair_before_gating_the_cycle():
    """The tick must reconsider the saved refusal before it gates the still-owed blind cycle."""
    mod = "WreckedMachines"
    repair = cert_repair()
    st = {"mods": {mod: {"form_repairs": [repair]}}}
    facts = {mod: {"mod": mod, "stage": "blind_challenge", "owed": "cycle", "cycle": 1,
                   "version": "0.1.0", "visit_first": 1, "live_units": [],
                   "certificate": {"ok": True, "rows": []}}}
    cfg = dict(MD.load_cfg(), advancing=[mod], enabled=True, blind_enabled=True, max_live=5)
    fx = {"autonomy": False, "facts": lambda: facts, "account": lambda: (True, "test account KEEP"),
          "releases": lambda: {}, "pins": lambda: {}}
    with tempfile.TemporaryDirectory(prefix="dispatch_moot_") as root, patch.dict(
            os.environ, RM_MATURATION_DISPATCH_DIR=root, RM_CONTROL_DB=os.path.join(root, "control.db")):
        C.init(seed_settings=True)
        with patch.object(MD, "read_state", return_value=st):
            row = MD.tick(root, cfg, False, fx=fx, now=NOW)["mods"][mod]
    check(repair["state"] == "moot" and row["decision"] == "would_launch",
          "tick-withdraws-the-repair-before-gating-the-cycle: %s, %s (%s)" %
          (repair["state"], row["decision"], row.get("why")))


def t_a_refusal_that_stands_keeps_its_repair():
    refused = {"ok": False, "rows": [{"status": "REFUSED", "clause": "green"}]}
    cases = {"refused": ({"certificate": refused}, "owed"), "unread": ({"certificate": None}, "owed"),
             "not-a-dict": ({"certificate": "COULD NOT LOOK"}, "owed"), "no-key": ({}, "owed"),
             "running": ({"certificate": {"ok": True}}, "running")}
    out = {}
    for name, (f, state) in cases.items():
        s = {"form_repairs": [cert_repair(state)]}
        MD.withdraw_moot_repairs(s, f, NOW)
        out[name] = s["form_repairs"][0]["state"]
    check(out == {k: v[1] for k, v in cases.items()},
          "refusal-that-stands-keeps-its-repair: states after the call %s" % out)
    other = {"form_repairs": [dict(cert_repair(), book="steward", where="launch")]}
    MD.withdraw_moot_repairs(other, {"certificate": {"ok": True}}, NOW)
    check(other["form_repairs"][0]["state"] == "owed",
          "refusal-that-stands-keeps-its-repair: a repair owed for another refusal is left alone")


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            try:
                fn()
            except Exception as e:      # noqa: BLE001
                check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
