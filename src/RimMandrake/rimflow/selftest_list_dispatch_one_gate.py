#!/usr/bin/env python3
"""The ticket scheduler asks "is this ticket ready" once and "is there room on Archmagi" once.

Boundary design/specs/2026-11-23-list-dispatch/boundary.md, promises a-ticket-is-ready-by-one-gate and
one-function-reads-archmagis-room. Fix 10 of the waste read design/specs/2026-12-11-waste-reads/list_dispatch.md.

The danger the test guards: ready_bundles offers the router a ticket that `decide` then parks (the router plans a
ticket for nothing, and a ticket that nobody can start holds a slot in a bundle), or free_room tells the Conductor of a
free Archmagi slot that the account gate refuses.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import list_dispatch as LD  # noqa: E402

FAILS = []
NOW = 1_800_000_000.0
CFG = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
       "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH", "blind_repair_passes": 3}
# the rows of `decide` that the gates between a ticket's check and its launch give: a ticket with one of these is not
# ready, so no bundle may hold it
PARKED = ("waits_on", "blocked", "waiting", "reshape", "held", "system_wait", "unseen", "stopped", "chain_stop",
          "in_bundle", "live", "claimed", "routed", "blind", "no_effect", "adopt", "adopt_refused", "adopt_too_heavy")


def chk(cond_fn, what):
    try:
        cond = cond_fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def item(**kw):
    d = {"state": "open", "blocked": False, "effect": "cmd:false", "verdict": "fails", "depth": 0, "waits_on": [],
         "out": "nope", "title": "t", "events": 1}
    d.update(kw)
    return d


def ready_and_rows(items, st_items=None, runs=None, account=(True, "")):
    """-> (members of every bundle, {item: row}) for one tick's facts, the router's plan sending each bundle to Claude."""
    facts = {"items": items, "runs": runs or {}, "other_live": 0, "systems": {}, "bundles_live": {}, "join": {}}
    st = {"items": st_items or {}}
    bundles, held, mtb, bk = LD.ready_bundles(dict(CFG), st, facts, NOW)
    routes = {b["item"]: {"provider": "Claude", "why": "w", "model": None, "effort": None} for b in bundles}
    f2 = dict(facts, router_routes=routes, router_bundles=bundles, router_held=held, router_member_bundle=mtb,
              router_bundle_keys=bk, routed_bundle_members={})
    rows, _launches = LD.decide(dict(CFG), st, f2, NOW, account=account)
    return {m for b in bundles for m in b["members"]}, {r["item"]: r for r in rows}


# ---- the shared steps ----------------------------------------------------------------------------------------------

def t_a_run_that_ended_by_a_system_cause_is_marked_void_in_place_or_in_a_copy():
    att = [{"unit": "u1", "at": 1}, {"unit": "u2", "at": 2, "failed": "x"}]
    run = {"system": {"u1": "oom", "u2": "oom"}}
    copy = LD.void_by_system(att, run, NOW, copy=True)
    chk(lambda: copy[0].get("void") == "oom" and copy[0].get("void_at") == NOW and "void" not in att[0],
        "a copy marks the run void and leaves the stored attempt alone")
    chk(lambda: "void" not in copy[1], "an attempt that never started is not marked")
    LD.void_by_system(att, run, NOW)
    chk(lambda: att[0].get("void") == "oom" and att[0].get("void_at") == NOW, "the tick's own step marks the stored attempt")


def t_a_passed_wait_that_names_the_conductor_is_one_take():
    it = item(conductor_wait=True, wait_until=NOW - 10, wait_reason="the Conductor decides")
    take, cwu = LD.conductor_take(it, [], None, NOW)
    chk(lambda: take is True and cwu == NOW - 10, "a passed wait that names the Conductor is a take (%s, %s)" % (take, cwu))
    chk(lambda: LD.conductor_take(it, [{"at": NOW - 5}], None, NOW)[0] is False, "a run launched since the date spent the take")
    chk(lambda: LD.conductor_take(dict(it, window_act=True), [], None, NOW)[0] is False, "a WINDOW ACT keeps it for the window")
    chk(lambda: LD.conductor_take(dict(it, wait_until=NOW + 60), [], None, NOW)[0] is False, "a wait still ahead is no take")


def t_intake_reads_a_ticket_with_no_check_one_way():
    run0 = {}
    want = (
        (item(effect=None, shape_due=True), "shape"),
        (item(effect=None), "no_effect"),
        (item(effect=None, accept="design/x_accept.py"), "adopt"),
        (item(effect=None, accept="design/x_accept.py", accept_s=None), "adopt_too_heavy"),
        (item(effect=None, accept="design/x_accept.py", accept_s=None, shape_due=True), "shape"),
        (item(effect=None, route={"who": "judge"}), "judge"),
        (item(effect=None, route={"who": "owner"}), "routed"),
    )
    for it, word in want:
        chk(lambda it=it, word=word: LD.intake_word(it, {}, run0, None, solo=False, kind_intake=False) == word,
            "intake reads %s as %s" % ({k: v for k, v in it.items() if k in ("accept", "accept_s", "shape_due", "route")}, word))
    chk(lambda: LD.intake_word(item(effect=None), {}, {"live": ["u"]}, None, solo=False, kind_intake=False) == "live",
        "a live run owns intake")
    chk(lambda: LD.intake_word(item(effect=None), {}, {}, "held by W", solo=False, kind_intake=False) == "claimed",
        "a lease owns intake")
    chk(lambda: LD.intake_word(item(effect=None), {}, {}, None, solo=False, kind_intake=True) == "shape",
        "a kind bundle's ticket with no check takes intake")


def t_the_gates_after_the_check_refuse_in_one_order():
    cfg = dict(CFG)

    def gate(it, att=(), run=None, **kw):
        att = list(att)
        run = run or {}
        done = LD.spent(att)
        flags = dict(bound=True, shape=False, judge=False, offer=False, take=False, solo=False, close_fix=None)
        flags.update(kw)
        return LD.park_gate(cfg, "T", it, {}, att, run, done, NOW, **flags)

    chk(lambda: gate(item())[0] is None, "a plain failing ticket passes every gate")
    chk(lambda: gate(item(waits_on=["X"]))[0]["decision"] == "waits_on", "an open dependency parks it")
    chk(lambda: gate(item(blocked=True, blocked_reason="r"))[0]["decision"] == "blocked", "a block parks it")
    chk(lambda: gate(item(wait_until=NOW + 600, wait_reason="r"))[0]["decision"] == "waiting", "a wait ahead parks it")
    chk(lambda: gate(item(wait_until=NOW - 600))[0]["decision"] == "reshape", "a passed wait with no second look reshapes")
    chk(lambda: gate(item(wait_until=NOW - 600, second_look=True))[1] is True, "a passed wait with a second look is a look")
    chk(lambda: gate(item(held="by a hand"))[0]["decision"] == "held", "a hold parks it")
    chk(lambda: gate(item(provider="codex"), bound=False)[0]["decision"] == "ordered", "an order to another provider parks an unbound lane")
    chk(lambda: gate(item(provider="codex"), bound=True)[0] is None, "the plan that binds the lane routes the order")
    chk(lambda: gate(item(), [{"unit": "u1", "at": NOW - 100, "kind": "work", "void": "oom", "void_at": NOW - 50}])[0]["decision"] == "system_wait",
        "a run that did not count waits an hour")
    att = [{"unit": "u1", "at": NOW - 900}]
    chk(lambda: gate(item(), att, {})[0]["decision"] == "unseen", "a run not yet seen ended holds the second launch")
    two = [{"unit": "u1", "at": NOW - 900, "next": "go"}, {"unit": "u2", "at": NOW - 800, "next": "go"}]
    r = gate(item(), two, {"ended": ["u1", "u2"]})[0]
    chk(lambda: r["decision"] == "stopped" and r["stop"]["reason"] == "fix-unknown", "max_runs Work runs stop it")
    r = gate(item(), [{"unit": "u1", "at": NOW - 900}], {"ended": ["u1"]})[0]
    chk(lambda: r["decision"] == "stopped" and "LEFT OPEN" in r["why"], "a run with no next act stops it")
    never = [{"unit": "a", "at": NOW - 100, "failed": "never started: disk"}, {"unit": "b", "at": NOW - 50, "failed": "never started: disk"}]
    r = gate(item(), never)[0]
    chk(lambda: r is not None and r["decision"] == "system_wait" and r.get("never"), "two launches that never started wait and are told once")
    chk(lambda: gate(item(), never[:1])[0] is None, "one launch that never started does not")
    refused = [dict(a, failed="REFUSED: no cap") for a in never]
    chk(lambda: gate(item(), refused)[0] is None,
        "two refusals of one input: the gate lets decide say it at the model (a repeat refusal is read there with the model)")
    chk(lambda: LD.chain_gate(cfg, item(depth=1), {}, [], None)[0] == "under", "below the chain limit")
    chk(lambda: LD.chain_gate(cfg, item(depth=2), {}, [], None)[0] == "stop", "at the chain limit with no clear: stop")
    chk(lambda: LD.chain_gate(dict(cfg, chain_take=True), item(depth=2), {}, [], None)[0] == "take", "at the limit: one take run")
    chk(lambda: LD.chain_gate(cfg, item(depth=2), {"cleared": [{"at": NOW - 5}]}, [], None)[0] == "grant", "a hand's clear grants a run")


def t_check_gate_reads_a_check_that_cannot_say_fails():
    cfg = dict(CFG)
    chk(lambda: LD.check_gate(cfg, item(verdict="unmeasured"), {}, {})[0] == "blind", "the first tick that the check cannot look: blind")
    chk(lambda: LD.check_gate(cfg, item(verdict="unmeasured"), {"blind_n": 2}, {}) == ("repair", 3), "the third tick: a Work run repairs the check")
    chk(lambda: LD.check_gate(cfg, item(verdict="unmeasured"), {}, {"live": ["u"]})[0] == "live", "a live run works it")
    chk(lambda: LD.check_gate(cfg, item(verdict="unmeasured", pointer_held={"path": "p"}), {}, {})[0] == "pointer", "a pointer-held check waits")


# ---- one answer for both callers --------------------------------------------------------------------------------------

def t_a_ticket_that_decide_parks_is_in_no_bundle():
    """Property over generated facts: no ticket in a bundle has a parked row, and every row that the gates park is out of the bundles."""
    seen_in, seen_parked, offered_while_parked = 0, 0, []
    for seed in range(120):
        r = random.Random(seed)
        items, st_items, runs = {}, {}, {}
        for i in range(30):
            iid = "I%d" % i
            d = item(depth=r.choice([0, 0, 1, 2, 3]), events=r.randint(1, 3))
            if r.random() < 0.1:
                d["waits_on"] = ["X"]
            if r.random() < 0.08:
                d["blocked"] = True
            if r.random() < 0.15:
                d["wait_until"] = NOW + r.choice([-4000, -50, 600])
                d["wait_reason"] = "w"
            if r.random() < 0.15:
                d["second_look"] = True
            if r.random() < 0.06:
                d["held"] = "h"
            if r.random() < 0.1:
                d["verdict"] = r.choice(["holds", "unmeasured"])
            if r.random() < 0.1:
                d["provider"] = r.choice(["codex", "claude"])
            if r.random() < 0.08:
                d.update(conductor_wait=True)
            items[iid] = d
            att, units = [], []
            for k in range(r.choice([0, 0, 0, 1, 2, 3])):
                a = {"unit": "u%d_%d" % (i, k), "at": NOW - 9000 + k * 100, "kind": "work"}
                if r.random() < 0.25:
                    a["failed"] = "never started: disk #%d" % k
                if r.random() < 0.2:
                    a["void"], a["void_at"] = "oom", NOW - r.choice([60, 9000])
                if r.random() < 0.3:
                    a["next"] = "go"
                att.append(a)
                units.append(a["unit"])
            st_items[iid] = {"attempts": att}
            run = {}
            if r.random() < 0.6:
                run["ended"] = [u for u in units if r.random() < 0.8]
            if units and r.random() < 0.15:     # the run records say a run ended by a cause outside the work: decide marks it void now
                run["system"] = {r.choice(units): "oom"}
            runs[iid] = run
        members, rows = ready_and_rows(items, st_items, runs)
        seen_in += len(members)
        for m in members:
            if rows[m]["decision"] in PARKED:
                offered_while_parked.append((seed, m, rows[m]["decision"]))
        seen_parked += sum(1 for row in rows.values() if row["decision"] in ("waits_on", "blocked", "waiting", "reshape", "held", "system_wait", "unseen", "stopped", "chain_stop"))
    chk(lambda: not offered_while_parked, "no ticket is in a bundle while its row is parked (%d of %d: %s)" % (
        len(offered_while_parked), seen_in, offered_while_parked[:3]))
    chk(lambda: seen_in >= 100 and seen_parked >= 100,
        "the generated facts reach both sides (%d bundled, %d parked)" % (seen_in, seen_parked))


def t_a_ticket_without_a_check_or_intake_action_is_not_offered():
    members, rows = ready_and_rows({"A": item(effect=None)})
    decision = rows["A"]["decision"]
    chk(lambda: "A" not in members and decision == "no_effect",
        "a ticket with no check or intake action stays out of bundles (%s, %s)" % (members, decision))


def t_a_run_that_ended_by_a_system_cause_is_not_offered_in_the_tick_that_marks_it():
    items = {"A": item()}
    st_items = {"A": {"attempts": [{"unit": "u1", "at": NOW - 900, "kind": "work", "next": "go"}]}}
    runs = {"A": {"ended": ["u1"], "system": {"u1": "oom"}}}
    members, rows = ready_and_rows(items, st_items, runs)
    chk(lambda: "A" not in members and rows["A"]["decision"] == "system_wait",
        "the row reads system_wait and the router is not asked (%s, %s)" % (members, rows["A"]["decision"]))
    chk(lambda: st_items["A"]["attempts"][0].get("void") == "oom", "decide marks the stored attempt void (its own step)")


def t_a_ticket_refused_twice_for_one_input_is_offered_and_decide_says_the_rest():
    att = [{"unit": "a", "at": NOW - 900, "failed": "REFUSED: no cap", "input_fp": ["m", "e", "c", 1]},
           {"unit": "b", "at": NOW - 800, "failed": "REFUSED: no cap", "input_fp": ["m", "e", "c", 1]}]
    members, rows = ready_and_rows({"A": item()}, {"A": {"attempts": att}}, {"A": {"ended": ["a", "b"]}})
    chk(lambda: "A" in members and rows["A"]["decision"] != "router_waits",
        "the ticket reaches the router and decide reads it (%s)" % rows["A"]["decision"])


# ---- Archmagi's room ----------------------------------------------------------------------------------------------

def t_archmagi_room_is_one_answer():
    cfg = dict(CFG, load_line=8, load_per_run=1, machine_load_per_core=1.0, alarm_load_per_core=2.0)
    facts = {"load": 1.0, "cores": 8, "recent": None, "pool": None}
    ok = LD.archmagi_room(cfg, facts, live_total=0, new=0)
    chk(lambda: ok["gate"] is None, "room: free (%s)" % ok)
    chk(lambda: LD.archmagi_room(cfg, facts, account=(False, "gate"), live_total=0, new=0)["gate"] == "account_hold",
        "the account gate holds it")
    chk(lambda: LD.archmagi_room(cfg, facts, account=(False, "gate"), live_total=0, new=0, host="SteveDesktop")["gate"] is None,
        "a host's launch is not the account's")
    over = dict(facts, load=9.0)
    chk(lambda: LD.archmagi_room(cfg, over, live_total=0, new=0)["gate"] == "machine_load", "at the machine line")
    path = LD.archmagi_room(cfg, over, live_total=0, new=0, mod_path="an advancing mod")
    chk(lambda: path["gate"] is None and path["path_pass"], "an advancing mod's path ticket takes its own slot under the alarm line (%s)" % path)
    full = LD.archmagi_room(cfg, dict(facts, load=None), live_total=2, new=0)
    chk(lambda: full["gate"] == "slots_full" and full["cnl"], "slots taken and the load unread: slots_full, said could-not-look (%s)" % full)
    chk(lambda: LD.archmagi_room(cfg, dict(facts, pool="no clone room"), live_total=0, new=0, clone_exists=False)["gate"] == "pool_full",
        "a clone that is not there yet meets the pool")
    chk(lambda: LD.archmagi_room(cfg, dict(facts, pool="no clone room"), live_total=0, new=0, clone_exists=True)["gate"] is None,
        "a clone that is there does not")


def t_free_room_reads_the_account_gate():
    cfg = dict(CFG, load_line=8, load_per_run=1, machine_load_per_core=1.0)
    facts = {"load": 1.0, "cores": 8, "recent": None, "pool": None, "items": {}, "runs": {}}
    chk(lambda: LD.free_room(cfg, facts, [], []) == {"Archmagi": True}, "with the account open, Archmagi has room")
    chk(lambda: LD.free_room(cfg, facts, [], [], account=(False, "gate")) == {},
        "with the account refused, the lane tells no free Archmagi slot")


def main():
    for t in (t_a_run_that_ended_by_a_system_cause_is_marked_void_in_place_or_in_a_copy,
              t_a_passed_wait_that_names_the_conductor_is_one_take,
              t_intake_reads_a_ticket_with_no_check_one_way,
              t_the_gates_after_the_check_refuse_in_one_order,
              t_check_gate_reads_a_check_that_cannot_say_fails,
              t_a_ticket_that_decide_parks_is_in_no_bundle,
              t_a_ticket_without_a_check_or_intake_action_is_not_offered,
              t_a_run_that_ended_by_a_system_cause_is_not_offered_in_the_tick_that_marks_it,
              t_a_ticket_refused_twice_for_one_input_is_offered_and_decide_says_the_rest,
              t_archmagi_room_is_one_answer,
              t_free_room_reads_the_account_gate):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            chk(lambda: False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
    print("selftest_list_dispatch_one_gate: %s (%d fail)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
