#!/usr/bin/env python3
"""Selftest for account_pick.pick: a lent account the machine is ON, off-limits, with no other account fit, is HELD
(never KEEP, which would keep releasing work on it). python3 src/RimMandrake/rimflow/selftest_account_pick.py"""
import json
import os
import sys
import time
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import account_pick as AP  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


NOW = time.time()
RULE = {"enabled": True, "act": "recommend", "hold": ["role_launch", "ring", "recover"],
        "switch_when": {"runway_lt": 0.8, "week_left_pct_lt": 10},
        "target_min": {"runway_ge": 1.2, "week_left_pct_ge": 20, "m": ["MEASURED"]},
        "rank": "soonest_reset", "lent_min_draw_pct": 10}
LENT = {"borrowed"}


def status(accts, hours=None):
    pts = {}
    for a, (rw, wl) in accts.items():
        pts["accounts.%s.runway" % a] = {"m": "MEASURED", "v": rw}
        pts["accounts.%s.week_left_pct" % a] = {"m": "MEASURED", "v": wl}
        pts["accounts.%s.hours_to_reset" % a] = {"m": "MEASURED", "v": (hours or {}).get(a, 30)}
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 60)), "alarms": {}, "points": pts}


def main():
    off = lambda view, now: (0.0, "off-limits")      # noqa: E731
    ok = lambda view, now: (50.0, "fine")            # noqa: E731
    st = status({"borrowed": (2.0, 50), "mine": (0.2, 5)})
    p = AP.pick(RULE, st, "borrowed", LENT, off, NOW)
    check(p["state"] == "HOLD" and p["hold"], "lent current, off-limits, no other fit -> HOLD + hold (not KEEP)")
    p = AP.pick(RULE, status({"borrowed": (2.0, 50), "mine": (3.0, 60)}), "borrowed", LENT, off, NOW)
    check(p["state"] == "SWITCH" and p["to"] == "mine", "lent current, off-limits, an owned account fit -> SWITCH")
    p = AP.pick(RULE, st, "borrowed", LENT, ok, NOW)
    check(p["state"] == "KEEP" and not p["hold"], "lent current within its allowance -> KEEP")
    p = AP.pick(RULE, status({"mine": (0.2, 5)}), "mine", LENT, off, NOW)
    check(p["state"] == "KEEP" and not p["hold"], "owned current under the line, none fit -> KEEP (bands pace it)")
    # review night: a zero allowance is off-limits whatever lent_min_draw_pct says (0 or omitted must not open it)
    r0 = dict(RULE, lent_min_draw_pct=0)
    p = AP.pick(r0, st, "borrowed", LENT, off, NOW)
    check(p["state"] == "HOLD" and p["hold"], "min draw 0: lent current at allowance 0, none fit -> HOLD, not KEEP")
    p = AP.pick(r0, status({"borrowed": (2.0, 50), "mine": (0.2, 5)}), "mine", LENT, off, NOW)
    check(p["state"] == "KEEP" and p["to"] is None, "min draw 0: an off-limits lent account is never a SWITCH target")
    # owner by card 2026-11-01 "Burn system down first": the REAL schedule rule keeps system at runway 0.23 / 29% left
    real = json.load(open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json")))["account_pick"]
    p = AP.pick(real, status({"system": (0.23, 29), "lukas": (10.0, 100)}), "system", LENT, ok, NOW)
    check(p["state"] == "KEEP", "real rule: system runway 0.23, 29%% left -> KEEP (burn system down), got %s" % p["state"])
    p = AP.pick(real, status({"system": (0.23, 9), "lukas": (10.0, 100)}), "system", LENT, ok, NOW)
    check(p["state"] == "SWITCH" and p["to"] == "lukas", "real rule: system 9%% left -> SWITCH to lukas, got %s" % p["state"])
    priority(ok, off)
    lent_from_the_plan()
    print("\n%s" % ("FAILED %d" % len(FAILS) if FAILS else "all passed"))
    sys.exit(1 if FAILS else 0)


def priority(ok, off):
    """ACCOUNTPICK_CORRECT_OWNER_PRIORITY: the target is the owner's fixed priority, read from the same file the
    account plan's pass reads (its order: account_plan.rules_now), never the soonest reset."""
    import json
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="st_ap_prio_")
    try:
        _priority(ok, off, d, json)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _priority(ok, off, d, json):
    plan = os.path.join(d, "plan.json")
    with open(plan, "w") as f:
        json.dump({"order": ["steven", "system", "lukas"]}, f)
    rule = dict(RULE, priority_plan=plan)
    lent = {"steven"}
    accts = {"lukas": (0.2, 5), "system": (3.0, 90), "steven": (3.0, 90), "zeta": (3.0, 90)}
    hours = {"system": 150, "steven": 160, "zeta": 2, "lukas": 1}
    p = AP.pick(rule, status(accts, hours), "lukas", lent, ok, NOW)
    check(p["state"] == "SWITCH" and p["to"] == "steven",
          "priority: steven fit (lent, in allowance) is first in the owner's order, ahead of a sooner reset (%s)" % p["why"])
    p = AP.pick(rule, status(accts, hours), "lukas", lent, off, NOW)
    check(p["state"] == "SWITCH" and p["to"] == "system",
          "priority: steven off-limits -> system, not the unlisted account resetting soonest (%s)" % p["why"])
    p = AP.pick(rule, status({"lukas": (0.2, 5), "zeta": (3.0, 90), "other": (3.0, 90)}, {"zeta": 9, "other": 3}),
                "lukas", lent, off, NOW)
    check(p["to"] == "other", "priority: accounts outside the order fall back to the schedule's rank (%s)" % p["why"])
    p = AP.pick(dict(RULE, priority_plan=os.path.join(d, "missing.json")), status(accts, hours), "lukas", lent, ok, NOW)
    check(p["state"] == "UNMEASURED" and p["to"] is None,
          "priority: the plan unreadable -> no switch recommended, alarmed (fail closed) (%s)" % p["why"])
    p = AP.pick(rule, status({"system": (3.0, 90), "lukas": (3.0, 90)}), "system", lent, ok, NOW)
    check(p["state"] == "KEEP", "priority: not under the switch line -> KEEP (priority only picks a target)")
    import tempfile
    utils = os.path.join(AP.REPO, "src", "RimMandrake", "Utils")
    sys.path.insert(0, utils)
    import account_plan as PLAN
    world = tempfile.mkdtemp(prefix="selftest_account_pick_plan_")
    had = os.environ.get("RM_ACCOUNT_PLAN_DIR")
    os.environ["RM_ACCOUNT_PLAN_DIR"] = world       # never the live plan file
    try:
        real = AP.load_priority({})
        first = PLAN.first_plan()
        for s_ in first["steps"]:
            s_.pop("when", None)
        order = [s_["use"] for s_ in first["steps"] if first["accounts"][s_["use"]]["kind"] == "claude"]
        check(bool(real) and [x for x in order if x in real] == real and {"system", "lukas"} <= set(real),
              "priority: with no account plan file the order is the first plan's (steven only inside his window) %s" % real)
        p = dict(first, steps=sorted(first["steps"], key=lambda s_: -order.index(s_["use"]) if s_["use"] in order else 9))
        PLAN.commit(lambda _old: p, {"why": "selftest", "create": True}, base=None)
        real = AP.load_priority({})
        check(real == list(reversed(order)), "priority: the default is the account plan's order %s" % real)
    finally:
        if had is None:
            os.environ.pop("RM_ACCOUNT_PLAN_DIR")
        else:
            os.environ["RM_ACCOUNT_PLAN_DIR"] = had


def lent_from_the_plan():
    """Steven's protection has one home, the account plan (item RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS:
    slot_allocator.lent_accounts kept a second, stale copy: a 48 h window, a 48% cap, a 10% floor and an off-limits date
    of 2026-10-28). The lent set is the plan's accounts marked lent; the line is the line of the account's step."""
    import re
    utils = os.path.join(AP.REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import account_plan as PLAN
    import slot_allocator as SA
    import control_settings as S
    plan = PLAN.first_plan()
    plan["numbers"]["evening_share_pct"] = 0        # the line of the step alone, so the numbers below are exact
    plan["steps"] = [s_ for s_ in plan["steps"] if s_["use"] != "steven"] + [
        {"name": "steven", "use": "steven", "leave": 52, "when": "hours_since_reset <= 48"}]
    check(plan["accounts"]["steven"].get("lent") is True and not PLAN.problems(plan),
          "the first plan marks steven lent (account_plan.seed.json), and a lent flag is a valid plan")
    check(SA.lent_set(plan) == {"steven"}, "the lent set is the plan's accounts marked lent: %s" % SA.lent_set(plan))
    sp = lambda left, h, src="MEASURED": {"account": "steven", "pct_left": left, "pct_used": 100.0 - left,  # noqa: E731
                                          "hours_to_reset": h, "resets_at": None, "source": src}
    cap, why = SA.lent_allowance(sp(80, 150), NOW, plan)
    check(cap == 28 and "steven" in why and "52% left" in why,
          "in his window (18 h after his reset), 80%% left, step line 52: 28%% may be drawn (%s %s)" % (cap, why))
    cap, why = SA.lent_allowance(sp(80, 100), NOW, plan)
    check(cap == 0 and "no step" in why, "outside the step's `when` (68 h after his reset): 0 (%s %s)" % (cap, why))
    tmp = dict(plan, steps=[{"name": "steven.T1", "use": "steven", "leave": 5, "ends_at_reset_of": "steven",
                             "from": PLAN.iso(NOW - 3600)}] + plan["steps"])
    cap, why = SA.lent_allowance(sp(12, 100), NOW, tmp)
    check(cap == 7 and "steven.T1" in why,
          "a temporary line of 5 binds as the plan says, no second floor of 10 under it: 7%% of 12%% (%s %s)" % (cap, why))
    moved = json.loads(json.dumps(plan))
    moved["steps"][-1]["leave"] = 40
    check(SA.lent_allowance(sp(80, 150), NOW, moved)[0] == 40, "the step's line moves the allowance (leave 40: 40%)")
    owned = json.loads(json.dumps(plan))
    owned["accounts"]["steven"].pop("lent")
    check(SA.lent_allowance(sp(80, 150), NOW, owned) == (None, "") and SA.lent_set(owned) == set(),
          "an account the plan does not mark lent is owned: no lent rule")
    for src in ("STALE", "UNMEASURED"):
        cap, why = SA.lent_allowance(sp(80, 150, src), NOW, plan)
        check(cap == 0 and "unmeasured" in why, "a %s reading of a lent account is 0 (%s)" % (src, why))
    cap, why, open_h = PLAN.loan(plan, "steven", 80, 150, NOW)
    check(abs(open_h - 30) <= 0.25, "the loan stays open until the step's window closes (48 h after the reset): %s h" % open_h)
    ok, why = SA.check_plan(sp(80, 150), 28, NOW, plan)
    check(ok and not SA.check_plan(sp(80, 150), 29, NOW, plan)[0], "check_plan reads the plan's allowance: %s" % why)
    real_lent_plan = SA.lent_plan
    SA.lent_plan = lambda plan=None: (None, "COULD NOT LOOK: control store unreadable (x)")
    try:
        cap, why = SA.lent_allowance(sp(80, 150), NOW)
        check(cap == 0 and "COULD NOT LOOK" in why, "an unreadable plan leaves an account alone: %s" % why)
        lent, fn = AP.load_lent()
        check(lent is None and fn is not None, "load_lent: an unreadable plan is no lent set")
        p = AP.pick(RULE, status({"borrowed": (2.0, 50), "mine": (0.2, 5)}), "mine", lent, fn, NOW)
        check(p["state"] == "UNMEASURED" and p["to"] is None,
              "pick: no lent set -> no switch is recommended (fail closed): %s" % p["why"])
    finally:
        SA.lent_plan = real_lent_plan
    src = open(SA.__file__, encoding="utf-8").read()
    check(not re.search(r"max_used_by_us_pct|prefer_start_of_week_h|floor_pct_left|off_limits_through", src),
          "slot_allocator.py holds no number of the old lent rule")
    check("slot_allocator.lent_accounts" not in S.DECLARATIONS, "the store declares no slot_allocator.lent_accounts")
    check(S.DECLARATIONS["account_plan.accounts"].value_type.checked({"steven": {"kind": "claude", "lent": True}})
          == {"steven": {"kind": "claude", "lent": True}}, "the store's account_plan.accounts takes the lent flag")


if __name__ == "__main__":
    main()
