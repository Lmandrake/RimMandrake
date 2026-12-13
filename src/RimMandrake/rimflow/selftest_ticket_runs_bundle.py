#!/usr/bin/env python3
"""Selftest: maturation_autonomy.ticket_runs counts a live work bundle that holds the item (item
RIMMANDRAKE_STOP_SECOND_LAUNCH_ON_A_LEASED_ITEM_ROAD_BACK).

The failure (2026-12-06): the work bundle WB-cause-RIMMANDRAKE-TRIAGE-WRECKEDMACHINES-BUILDER-RESOLVED-RUN-TWO-20261206-042705 held
RIMMANDRAKE_BUILD_WRECKEDMACHINES_RULE_ROWS_LIFT_AND_OLD_SAVE, and its run worked on SteveDesktop, so no detached record of it was
in Archmagi's store. The Archmagi tick's road back read ticket_runs(item) from that store alone, saw no live run, and launched a
second builder on the same item; both built the same four rows.

  local_record   a live detached record of the item on this machine is a live run (as before)
  live_bundle    a live bundle (launching, live, restarting) that holds the item as a member, with no local record, is a live
                 run: its unit (or the bundle id while its run is starting) reads "running"
  ended_bundle   an ended or replaced bundle holds nothing
  other_item     a live bundle that does not hold the item holds nothing
  blind_bundles  a bundle store that cannot be read adds nothing (the local records still answer)

No game, no ledger, no store on disk: the two stores are fakes. Exit 0 PASS, 1 FAIL.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import detached_helper as DH  # noqa: E402
import maturation_autonomy as MA  # noqa: E402
import work_bundle as WB  # noqa: E402

ITEM, OTHER = "RIMMANDRAKE_BUILD_X", "RIMMANDRAKE_BUILD_Y"
RESULTS = []


def say(ok, name, got):
    RESULTS.append(ok)
    print("%s  %-14s %s" % ("PASS" if ok else "FAIL", name, got))


def with_stores(records, bundles):
    def run():
        return MA.ticket_runs(ITEM)
    old_r, old_b = DH.all_records, WB.all_bundles
    DH.all_records = lambda **k: iter(records)
    if isinstance(bundles, Exception):
        def boom():
            raise bundles
        WB.all_bundles = boom
    else:
        WB.all_bundles = lambda: dict(bundles)
    try:
        return run()
    finally:
        DH.all_records, WB.all_bundles = old_r, old_b


def bundle(bid, state, members, units):
    return {bid: {"id": bid, "state": state, "members": members, "units": [{"unit": u} for u in units]}}


LIVE_LOCAL = [{"unit": "rm-detached-a", "item": ITEM, "status": "running"}]


def t_local_record():
    got = with_stores(LIVE_LOCAL, {})
    say(("rm-detached-a", "running") in got, "local_record", got)
    got = with_stores([{"unit": "rm-detached-b", "item": ITEM, "status": "launching"}], {})
    say(("rm-detached-b", "launching") in got, "local_record", "(launching) %s" % got)


def t_live_bundle():
    units = ["rm-detached-steve", "rm-detached-steve-second"]
    got = with_stores([], bundle("WB-1", "live", [ITEM, OTHER], units))
    say(all((unit, "running") in got for unit in units), "live_bundle", got)
    got = with_stores([], bundle("WB-2", "launching", [ITEM], []))
    say(("bundle:WB-2", "running") in got, "live_bundle", "(starting) %s" % got)
    units = ["rm-detached-steve-a", "rm-detached-steve-b"]
    got = with_stores([], bundle("WB-6", "restarting", [ITEM], units))
    say(all((unit, "running") in got for unit in units), "live_bundle", "(restarting) %s" % got)


def t_ended_bundle():
    got = with_stores([], dict(bundle("WB-3", "ended", [ITEM], ["u3"]), **bundle("WB-4", "replaced", [ITEM], ["u4"])))
    say(not [r for r in got if r[1] == "running"], "ended_bundle", got)


def t_other_item():
    got = with_stores([], bundle("WB-5", "live", [OTHER], ["u5"]))
    say(not got, "other_item", got)


def t_blind_bundles():
    got = with_stores(LIVE_LOCAL, OSError("store unreadable"))
    say(got == [("rm-detached-a", "running")], "blind_bundles", got)


def main():
    for t in (t_local_record, t_live_bundle, t_ended_bundle, t_other_item, t_blind_bundles):
        t()
    ok = all(RESULTS)
    print("selftest_ticket_runs_bundle: %s (%d checks, %d failed)" % ("PASS" if ok else "FAIL", len(RESULTS),
                                                                       sum(1 for r in RESULTS if not r)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
