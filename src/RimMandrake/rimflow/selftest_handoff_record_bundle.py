#!/usr/bin/env python3
"""Exercise the bundle refusal hand-off with temporary stores and fake external acts."""
import copy
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import handoff_record as HR
import list_dispatch as LD
import owner_queue as OQ
import work_bundle as WB

NOW = 1796637500
ITEM = "RIMMANDRAKE_FIX_TEST_BUNDLE_REFUSAL"
BUNDLE = "WB-item-test-refusal"
UNIT = "rm-detached-test-bundle"
CFG = {"enabled": True, "max_live": 4, "opus_cap_usd": 5, "sonnet_cap_usd": 1}


def scenario(root, reason, detail, live=True, pre=None):
    journal = root / "handoffs.jsonl"
    table = copy.deepcopy(HR.load_routes())
    table["writers"]["work_bundle"] = "live" if live else "shadow"
    wb = {"id": BUNDLE, "system": "pipeline:test", "members": [ITEM], "at": NOW - 10,
          "state": "live", "units": [{"unit": UNIT}], "state_file": "bundle.json"}
    ticket = {"state": "proposed", "effect": "cmd:false", "verdict": "fails", "out": "red", **(pre or {})}
    facts = {"items": {ITEM: ticket}, "systems": {ITEM: wb["system"]},
             "runs": {ITEM: {"live": [], "ended": [UNIT]}}, "other_live": 0}
    launched, parked, old = [], [], []
    cfg = CFG
    receiver = "work_router" if reason == "no-tool" else "list_dispatch"
    if reason == "no-tool":
        cfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 1}})
        ticket["needs"] = "offline"
        facts["hosts"] = {"SteveDesktop": {"live": 0, "left": 99}}
        facts["runs"][ITEM]["bundle_refused"] = {"unit": UNIT, "host": "SteveDesktop"}

    def launch(iid, model, cap, brief, seat, mod, **kwargs):
        unit = "rm-detached-test-%d" % (len(launched) + 1)
        launched.append((iid, model, brief, kwargs.get("env") or {}, unit, kwargs.get("host")))
        return 0, "", unit

    def park(iid, args):
        parked.append((iid, args))
        if args[0] == "wait":
            ticket.update(wait_until=HR.parse_iso(args[2]).timestamp(), wait_reason=args[-1])
        else:
            ticket.update(blocked=True, blocked_reason=args[-1])
        return 0, ""

    def tick(now):
        return LD.tick(cfg, True, now=now, fx={
            "facts": lambda st: facts, "account": lambda: (True, ""), "launch": launch,
            "handoff_park": park, "need": lambda line, at: old.append(line),
            "reap_chore": lambda *args: [], "bundle_waits": lambda *args: None,
        })

    env = {HR.ENV_JOURNAL: str(journal), "RM_LIST_DISPATCH_DIR": str(root / "lane"),
           "RM_WORK_BUNDLE_DIR": str(root / "bundles"), "RM_HOST": "archmagi",
           "RM_CONDUCTOR_LOG": str(root / "conductor.log"), "RM_UNDER_SELFTEST": "1"}
    with patch.dict(os.environ, env), patch.object(HR, "load_routes", return_value=table):
        WB.store_write(wb)
        outcome = WB.outcomes(wb, {ITEM: {"state": "proposed", "refusal_ts": NOW - 5,
                                         "refusal": f"REFUSED BY BUNDLE: {reason}: {detail}"}}, NOW)
        plan = {"act": "end", "outcomes": outcome, "ended_now": 1, "why": "each member has an outcome"}
        WB.note_end(BUNDLE, plan, UNIT, NOW, say=old.append)
        records = HR.state(HR.read_events())
        assert len(records) == 1, f"expected a bundle refusal in the journal, got {records}"
        rec = next(iter(records.values()))
        assert (rec["writer"], rec["reason"], rec["try"], rec["evidence"]) == (
            "work_bundle", reason, 1, "run:" + UNIT), rec
        assert detail in rec["next_act"], rec
        assert bool(HR.inbox(receiver)) == live
        WB.note_end(BUNDLE, plan, UNIT, NOW + 1, say=old.append)
        assert len(HR.read_events()) == 1, "repeated finish must not rewrite the refusal"
        if not live:
            assert any(rec["text"].endswith(line) for line in old)
            return
        assert not any("refused:" in line for line in old), old
        ticket["off"] = "stopped by the user"
        tick(NOW + 1)
        assert not launched and not parked and HR.inbox(receiver), "a stop must hold the hand-off"
        del ticket["off"]
        tick(NOW + 2)
        tick(NOW + 3)
        assert not HR.inbox(receiver), "the receiver did not settle the action"
        if pre:
            assert not launched and not parked, (launched, parked)
            act = HR.state(HR.read_events())[rec["key"]]["settled"]["act"]
            assert act.startswith("already parked") and not act.startswith("refused:"), act
            return
        if reason == "fix-unknown":
            assert len(launched) == 1 and not parked, (launched, parked)
            assert launched[0][:2] == (ITEM, "opus") and detail in launched[0][2]
            first = launched[0][4]
            facts["runs"][ITEM]["ended"].append(first)
            tick(NOW + 4)
            assert len(launched) == 2, launched
            assert launched[1][:2] == (ITEM, "opus"), launched[1]
            assert launched[1][3].get("RM_CLAUDE_AGENT") == "rm-consult", launched[1]
            assert first in launched[1][2] and UNIT in launched[1][2]
            tick(NOW + 5)
            assert len(launched) == 2, launched
        elif reason == "no-tool":
            assert not parked and len(launched) == 1 and launched[0][5] is None, launched
        else:
            assert not launched and len(parked) == 1, (launched, parked)
            iid, args = parked[0]
            assert iid == ITEM and detail in args[-1]
            assert args[0] == ("wait" if reason == "owner-act" else "block"), args
            if reason == "owner-act":
                assert HR.parse_iso(args[2]).timestamp() > NOW
                waiting = SimpleNamespace(id=ITEM, title="Bundle member", open=True, needs="offline",
                                          wait_until=args[2], wait_reason=args[-1])
                page = OQ.needs_you({ITEM: waiting}, {}, questions={}, now=NOW + 3)
                assert len(page["lines"]) == 1 and detail in page["lines"][0]["q"], page


def t_fix_unknown_gets_one_work_run_then_one_consult(root):
    scenario(root, "fix-unknown", "the lane still loses the result after two probes")


def t_owner_act_gets_a_dated_wait(root):
    scenario(root, "owner-act", "the user's live flight test")


def t_next_version_gets_a_block_and_no_run(root):
    scenario(root, "next-version", "the mod's 0.2.0 version opens")


# The ticket already holds a wait or block, most often the bundle's own (2026-12-14: 4 of 7 open work_bundle records sat
# past the inbox limit in list_dispatch's inbox, each on a parked ticket, and lit the Conductor's receiver-late line).
def t_owner_act_on_a_ticket_the_bundle_already_waited_is_settled(root):
    scenario(root, "owner-act", "the user picks the tar look at his walk",
             pre={"wait_until": NOW + 3 * 86400, "wait_reason": "the user picks the tar look (A/B/C) at his walk"})


def t_held_on_a_blocked_ticket_is_settled(root):
    scenario(root, "held", "each mod is HELD BY OWNER", pre={"blocked": True, "blocked_reason": "waits on seven children"})


def t_other_mod_naming_no_mod_on_a_blocked_ticket_is_settled(root):
    scenario(root, "other-mod", "move the ticket to the mod whose code changes",
             pre={"blocked": True, "blocked_reason": "the nine per-mod port items carry the work"})


def t_a_shadow_refusal_stays_with_the_old_reader(root):
    scenario(root, "fix-unknown", "the lane still loses the result after two probes", live=False)


def t_no_tool_uses_an_alternate_host(root):
    scenario(root, "no-tool", "this job needs tools available on Archmagi")


def t_a_remote_bundle_delivers_once(root):
    table = HR.load_routes()
    table["writers"]["work_bundle"] = "live"
    bundle = {"id": BUNDLE, "system": "pipeline:test", "state": "live", "members": [ITEM], "at": NOW - 10,
              "units": [{"unit": UNIT}], "state_file": "bundle.json"}
    facts = {ITEM: {"state": "proposed", "refusal_ts": NOW - 5,
                    "refusal": "REFUSED BY BUNDLE: next-version: waits for 0.2.0"}}
    env = {HR.ENV_JOURNAL: str(root / "handoffs.jsonl"), "RM_WORK_BUNDLE_DIR": str(root / "steve"),
           "RM_HOST": "stevedesktop", "RM_CONDUCTOR_LOG": str(root / "conductor.log"),
           "RM_UNDER_SELFTEST": "1"}
    with patch.dict(os.environ, env), patch.object(HR, "load_routes", return_value=table):
        WB.store_write(bundle)
        plan = WB.plan_restart(bundle, facts, {"unit": UNIT}, NOW)
        WB.note_end(BUNDLE, plan, UNIT, NOW, say=lambda line: None)
        remote = WB.store_read(BUNDLE)
        assert not HR.read_events(), "the remote host must only write its own bundle store"
        with patch.dict(os.environ, {"RM_WORK_BUNDLE_DIR": str(root / "arch"), "RM_HOST": "archmagi"}):
            marker = dict(bundle, host="SteveDesktop")
            WB.store_write(marker)
            bundles = {BUNDLE: marker}
            WB.refresh_remote(bundles, NOW + 1, read=lambda b: (remote, None))
            WB.deliver_refusals(bundles[BUNDLE], NOW + 1)
            rec, = HR.inbox("list_dispatch")
            assert rec["evidence"] == "run:" + UNIT and rec["reason"] == "next-version", rec
            HR.settle(rec["key"], "list_dispatch", "blocked")
            WB.store_write(dict(bundles[BUNDLE], told=[]))
            WB.deliver_refusals(WB.store_read(BUNDLE), NOW + 2)
            assert len(HR.read_events()) == 2, "repeat delivery must retain the settled record"


def t_a_router_alarm_about_a_closed_parked_or_started_ticket_is_settled(root):
    """The work router's records that no lane step takes (launch-failed, no-tool: route `elsewhere`) are answered by
    their ticket's own state. 2026-12-14: 12 such records from five writers sat past the inbox limit with no reader."""
    table = copy.deepcopy(HR.load_routes())
    for w in ("list_dispatch", "whole_jobs"):
        table["writers"][w] = "live"
    at = HR.dt.datetime.fromtimestamp(NOW, HR.dt.timezone.utc)
    tickets = {"T_DONE": "done", "T_PARKED": "proposed", "T_RAN": "proposed", "T_STUCK": "proposed"}
    with patch.dict(os.environ, {HR.ENV_JOURNAL: str(root / "handoffs.jsonl"), "RM_UNDER_SELFTEST": "1",
                                 "RM_CONDUCTOR_LOG": str(root / "conductor.log")}), \
            patch.object(HR, "load_routes", return_value=table):
        keys = {}
        for t in tickets:
            rec, _ = HR.write({"writer": "list_dispatch", "ticket": t, "kind": "launches in a row never started",
                               "outcome": "failed", "reason": "launch-failed", "evidence": "list_dispatch",
                               "ticket_state": "open"}, now=at, table=table)
            keys[t] = rec["key"]
        none, _ = HR.write({"writer": "whole_jobs", "ticket": "none", "about": "mod:FlowWorks",
                            "kind": "provider job failed, no fallback", "outcome": "failed", "reason": "no-tool",
                            "evidence": "mod:FlowWorks"}, now=at, table=table)
        assert none["to"] == "Conductor", none        # row elsewhere-no-ticket: no ticket to give another machine
        records = LD.router_alarms(NOW + 60)
        assert {r["key"] for r in records} == set(keys.values()), records
        records.append(dict(none, to="work_router"))   # one routed before that row still has no ticket to answer it
        parks = {"T_PARKED": SimpleNamespace(kind="blocked", why="it is blocked: waits on a child")}
        attempts = {"T_RAN": [{"at": NOW - 600, "unit": "rm-before", "failed": None},
                              {"at": NOW + 30, "unit": "rm-after", "failed": None}],
                    "T_STUCK": [{"at": NOW + 30, "unit": None, "failed": "never started"}]}
        got = LD.router_alarm_answers(records, tickets.get, parks.get, attempts)
        assert got[keys["T_DONE"]] == ("work_router", "ticket is done"), got
        assert got[keys["T_PARKED"]][1].startswith("already parked (blocked)"), got
        assert got[keys["T_RAN"]] == ("work_router", "work started as rm-after"), got
        assert keys["T_STUCK"] not in got and none["key"] not in got, got
        assert not any(a.startswith("refused:") for _, a in got.values()), got


def main():
    for check in (t_fix_unknown_gets_one_work_run_then_one_consult, t_owner_act_gets_a_dated_wait,
                  t_next_version_gets_a_block_and_no_run, t_a_shadow_refusal_stays_with_the_old_reader,
                  t_no_tool_uses_an_alternate_host, t_a_remote_bundle_delivers_once,
                  t_owner_act_on_a_ticket_the_bundle_already_waited_is_settled, t_held_on_a_blocked_ticket_is_settled,
                  t_other_mod_naming_no_mod_on_a_blocked_ticket_is_settled,
                  t_a_router_alarm_about_a_closed_parked_or_started_ticket_is_settled):
        with tempfile.TemporaryDirectory() as td:
            check(Path(td))
        print("PASS", check.__name__)


if __name__ == "__main__":
    main()
