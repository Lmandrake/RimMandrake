#!/usr/bin/env python3
"""selftest_dispatch_filed_lane_hold.py - no ticket lane starts an item the Maturation Pipeline's Dispatch step filed.

Item RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_THE_RUN_FOUR. What happened (2026-12-10 3:41 PM PST): the
Dispatch step filed its steward item RIMMANDRAKE_ROUTE_UTILITYCREATURES_VISIT_ONE_FAILURES_BACK (maturation_dispatch.
file_and_publish: `spawn --from` the Dispatch item) and launched it. 37 s after the filing the Workshop list lane's router
plan had already offered the new proposed item and sent it to Gemini with an empty brief (list_dispatch.router_sends),
so the Dispatch step's own launch was refused "rm-gemini-job-... holds ... (sent)" and booked as a fault of form.
lane_hold held only the Stage 3 build prefix (RIMMANDRAKE_AUTOBUILD_); every other item the Dispatch step files and
launches itself (a steward, a blind judge, an in-game driver, a repair run) was open to the lanes.

The promise: every item whose caused_by is the Dispatch item is the Dispatch step's own; the list lane, the router's
plan, the Gemini order pass and the Work Desktop take none, with one reason. Offline; nothing launched or written.
Seen failing on the parent (codex_lane.dispatch_owned absent, lane_hold None for a steward item).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
FAILS = []


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class _Item:
    """A model.Item stand-in: the router's plan and the Gemini worker read attributes."""
    def __init__(self, iid, caused_by, **kw):
        self.id, self.caused_by, self.kind, self.state = iid, caused_by, kw.get("kind", "task"), "proposed"
        self.direct, self.window_claim = None, False


def main():
    import codex_lane as CL
    import list_dispatch as LD
    import maturation_dispatch as MD

    steward = "RIMMANDRAKE_ROUTE_UTILITYCREATURES_VISIT_ONE_FAILURES_BACK"
    other = "RIMMANDRAKE_FIX_SOMETHING_ELSE_ENTIRELY"
    chk(getattr(CL, "DISPATCH_ITEM", None) == MD.ITEM, "codex_lane names the Dispatch item maturation_dispatch files under")
    own = getattr(CL, "dispatch_owned", None)
    chk(callable(own), "codex_lane.dispatch_owned exists")
    if not callable(own):
        return
    facts = {"caused_by": MD.ITEM, "needs": "offline", "kind": "task", "provider": "gemini", "state": "proposed"}
    why = own(steward, facts)
    chk(bool(why) and "Dispatch" in why, "a Dispatch-filed steward item (facts dict) is the Dispatch step's: %r" % why)
    chk(bool(own(steward, _Item(steward, MD.ITEM))), "a Dispatch-filed item read as a model.Item is held too")
    chk(own("RIMMANDRAKE_AUTOBUILD_X_ONE_BARS_LEFT", {"caused_by": MD.ITEM}) == CL.STAGE3_WHY,
        "a Stage 3 build keeps its own reason")
    chk(own(other, {"caused_by": "RIMMANDRAKE_SOME_OTHER_PARENT"}) is None, "a ticket of another parent is not held")
    chk(own(other, {}) is None and own(other, None) is None, "a ticket with no parent is not held")

    # the list lane and the router's plan (work_router.plan reads lane_hold): the reason, not a route
    chk(LD.lane_hold(steward, dict(facts)) == why, "list_dispatch.lane_hold holds the steward item with that reason")
    chk(LD.lane_hold(steward, _Item(steward, MD.ITEM)) == why, "lane_hold holds it read as a model.Item")
    chk(LD.lane_hold(other, {"caused_by": "RIMMANDRAKE_SOME_OTHER_PARENT", "kind": "task"}) is None,
        "lane_hold leaves an ordinary ticket to the lane")

    # the Gemini order pass and the Work Desktop: neither takes it
    chk(CL.gemini_order_fit(steward, dict(facts), {}, 0) is False, "the Gemini order pass takes no Dispatch-filed item")
    chk(CL.gemini_order_fit(other, dict(facts, caused_by=None), {}, 0) is True,
        "the Gemini order pass still takes the same ticket with no Dispatch parent")
    dr = CL.desktop_refuses(steward, dict(facts))
    chk(bool(dr), "the Work Desktop takes no Dispatch-filed item: %r" % dr)


if __name__ == "__main__":
    main()
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    sys.exit(1 if FAILS else 0)
