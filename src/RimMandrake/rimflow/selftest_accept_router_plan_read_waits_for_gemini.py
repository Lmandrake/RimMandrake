#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_ROUTER_PLAN_READS_WAIT_WHEN_GEMINI_FULL
(design/specs/2026-12-01-work-router/boundary.md promises `read_only_read_waits_when_gemini_slots_are_full` and
`claude_start_pause_is_a_plan_wait`; design/specs/2026-12-07-one-decider/first_use_on_real_records.md part 3).

With `ticket_lane.codex_lane.gemini_first` on and Gemini open in the account plan, an unordered offline read-only read
that no Gemini machine can take now (Archmagi's Gemini slots are full) gets no provider and a reason that names the
full slots. It is never placed on Claude. With a slot free it is Gemini. With the setting off, or Gemini closed in the
account plan, the placement is today's. While the Claude start pause is on, no row names Claude and the reason names
the pause. The account plan (leave line) still decides each Claude placement with the pause off.

Uses a throwaway control.db and isolated temp dirs; writes no live state.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _p in (str(HERE), str(HERE.parent / "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_accept_router_plan_waits_gf_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")

import codex_lane as CL  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402
import selftest_accept_router_plan_gemini_first as BASE  # noqa: E402
import work_router as R  # noqa: E402

ARCH, STEVE = R.ARCH, R.STEVE
FULL = "its 4 Gemini slots are full"
READ = {"item": "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_AAAAAAAAAAAA", "read_only": True, "model": "opus",
        "needs": "offline", "has_check": True}
WRITE = {"item": "RIMMANDRAKE_FIX_SOMETHING", "read_only": False, "model": "opus", "needs": "offline"}


def _db(name, gemini_first=True):
    db = os.path.join(_TMP, name)
    BASE._init_db(db, gemini_first=gemini_first)
    return db


def _snap(offers, *, slots_full=True, pause=None, steven=None):
    snap = BASE._snapshot(offers=offers, policy=BASE._policy(agy_leave=60.0), agy_source=BASE._agy_source(85.0))
    if slots_full:
        snap["machines"][ARCH]["gemini_why"] = FULL
    if pause:
        for host in (ARCH, STEVE):
            snap["machines"][host]["claude_pause"] = pause
    if steven:
        snap["accounts"]["steven"].update(steven)
    return snap


def t_read_waits_when_every_gemini_slot_is_full():
    """Red on the parent: the read was placed on Claude Opus on SteveDesktop while Archmagi's 4 Gemini slots were full."""
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("full.db")}):
        row, = R.plan(_snap([READ]))
        assert row["provider"] is None and row["machine"] is None and row["model"] is None, row
        assert FULL in row["why"], row
        direct = R._route_offer(READ, _snap([READ]))
        assert direct["provider"] is None and FULL in direct["why"], direct
        # the full-slots wait is not a Claude reason
        assert "Claude" not in row["why"].replace("Claude start pause", ""), row


def t_read_goes_to_gemini_when_a_slot_is_free():
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("free.db")}):
        row, = R.plan(_snap([READ], slots_full=False))
        assert (row["provider"], row["machine"], row["account"]) == ("Gemini", ARCH, GL.POOL), row


def t_setting_off_keeps_todays_placement():
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("off.db", gemini_first=False)}):
        row, = R.plan(_snap([READ]))
        assert row["provider"] == "Claude", row


def t_gemini_closed_in_the_account_plan_keeps_todays_placement():
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("closed.db")}):
        snap = BASE._snapshot(offers=[READ], policy=BASE._policy(agy_leave=60.0), agy_source=BASE._agy_source(55.0))
        snap["machines"][ARCH]["gemini_why"] = FULL
        row, = R.plan(snap)
        assert row["provider"] == "Claude", row


def t_other_work_still_goes_to_claude_while_slots_are_full():
    """A write ticket is not a read: full Gemini slots leave its placement alone."""
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("write.db")}):
        row, = R.plan(_snap([WRITE]))
        assert row["provider"] == "Claude", row


def t_claude_start_pause_waits_and_names_the_pause():
    pause = "Claude start pause: on (the user's order of 2026-12-06)"
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("pause.db")}):
        rows = {r["item"]: r for r in R.plan(_snap([READ, WRITE], pause=pause))}
        for iid, row in rows.items():
            assert row["provider"] != "Claude", row
        w = rows[WRITE["item"]]
        assert w["provider"] is None and "Claude start pause" in w["why"], w
        assert "account steven" not in w["why"], w
        # a read with a free Gemini slot still goes to Gemini: the pause stops Claude only
        row, = R.plan(_snap([READ], slots_full=False, pause=pause))
        assert row["provider"] == "Gemini", row


def t_pause_reason_is_read_from_the_lane_setting():
    assert R.claude_pause_of({"claude_pause": {"on": False}}) is None
    assert R.claude_pause_of({}) is None
    on = R.claude_pause_of({"claude_pause": {"on": True, "reason": "because"}})
    assert on == LD.claude_pause_reason({"claude_pause": {"on": True, "reason": "because"}}), on
    bad = R.claude_pause_of({"claude_pause": {"on": "yes"}})
    assert bad and "UNMEASURED" in bad, bad
    assert R.claude_pause_of(None) is None


def t_account_plan_leave_line_still_decides_claude():
    """With the pause off and the leave line of steven at 5%: at 4% left Claude waits and names the line; at 6% it is placed."""
    with patch.dict(os.environ, {"RM_CONTROL_DB": _db("line.db", gemini_first=False)}):
        low, = R.plan(_snap([WRITE], slots_full=False, steven=dict(left=4.0, line=5.0)))
        assert low["provider"] is None, low
        assert "at its line" in R._claude_wait_reason(STEVE, _snap([WRITE])["machines"][STEVE],
                                                       dict(left=4.0, line=5.0), WRITE, None)
        ok, = R.plan(_snap([WRITE], slots_full=False, steven=dict(left=6.0, line=5.0)))
        assert ok["provider"] == "Claude" and ok["account"] == "steven", ok


def main():
    tests = (
        t_read_waits_when_every_gemini_slot_is_full,
        t_read_goes_to_gemini_when_a_slot_is_free,
        t_setting_off_keeps_todays_placement,
        t_gemini_closed_in_the_account_plan_keeps_todays_placement,
        t_other_work_still_goes_to_claude_while_slots_are_full,
        t_claude_start_pause_waits_and_names_the_pause,
        t_pause_reason_is_read_from_the_lane_setting,
        t_account_plan_leave_line_still_decides_claude,
    )
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as e:  # noqa: BLE001 - report each red test by name
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"{'OK' if not failed else 'FAILED'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
