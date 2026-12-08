#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ROUTE_READ_ONLY_READS_TO_GEMINI_IN_PLAN
(design/specs/2026-12-07-one-decider/first_use_on_real_records.md part 3).

Verifies that work_router._route_offer and work_router.plan place a read-only
read by the same control-store setting the ticket lane reads
(`ticket_lane.codex_lane.gemini_first`):
- setting on + Gemini open in the account plan -> Gemini;
- setting off (or unreadable) -> today's placement;
- Gemini closed in the account plan (at/under leave line, no active step,
  0% weekly, closed 5h window, or unmeasured/stale against a line) -> today's placement.

Uses a throwaway control.db and isolated temp dirs; writes no live state.
"""
import atexit
import copy
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (str(HERE), str(HERE.parent / "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_accept_router_plan_gf_")
atexit.register(shutil.rmtree, _TMP, True)
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")

import account_plan as AP  # noqa: E402
import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import fresh_reader as FR  # noqa: E402
import gemini_lane as GL  # noqa: E402
import new_machinery_review as NMR  # noqa: E402
import outside_review_lander as OR  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796712000.0
ARCH = R.ARCH
STEVE = R.STEVE


def _init_db(db_path, *, gemini_first=True, present=True):
    C.init(str(db_path))
    if present:
        CS.set_values({CL.GEMINI_FIRST: bool(gemini_first)}, "acceptance fixture", p=str(db_path))
    else:
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute("DELETE FROM settings WHERE name=?", (CL.GEMINI_FIRST,))
            conn.commit()


def _policy(*, agy_leave=60.0, agy_step=True):
    pol = copy.deepcopy(AP.first_plan())
    pol["accounts"][GL.POOL] = {"kind": "meter"}
    if agy_step:
        pol["steps"].append({"name": "agy", "use": GL.POOL, "leave": agy_leave, "why": "acceptance fixture"})
    return pol


def _agy_source(left=85.0, *, stale=False, session_left=90.0):
    return {
        GL.POOL: {
            "source": "MEASURED" if left is not None else "UNMEASURED",
            "week_pct_left": left,
            "week_resets_at": AP.iso(NOW + 48 * 3600),
            "session_pct_left": session_left,
            "session_resets_at": AP.iso(NOW + 3600),
            "age_min": 2.0,
            "stale": stale,
            "why": "stale fixture" if stale else "",
        }
    }


def _meter(left=80.0, state="MEASURED"):
    return dict(state=state, left=left, ok=state == "MEASURED", reset=NOW + 48 * 3600,
                age_min=1.0, last_left=left, why="", stale=False, periods=[], session={})


def _snapshot(offers=(), *, policy=None, agy_source=None, agy_row=None):
    raw_claude = {
        "steven": {
            "source": "MEASURED",
            "week_pct_used": 20.0,
            "week_resets_at": AP.iso(NOW + 48 * 3600),
            "session_pct_left": 90.0,
            "session_resets_at": AP.iso(NOW + 3600),
            "stale": False,
        }
    }
    if policy is not None:
        accounts = R.account_rows(policy, {"entry": {}}, raw_claude, _meter(80.0), False, NOW, {},
                                  agy=agy_source if agy_source is not None else _agy_source(85.0))
        accounts["steven"]["line"] = 20.0
        accounts["steven"]["left"] = 80.0
    else:
        accounts = {
            "codex": dict(_meter(80.0), provider="Codex", line=25.0),
            "steven": dict(_meter(80.0), provider="Claude", line=20.0),
            GL.POOL: agy_row if agy_row is not None else dict(_meter(85.0), provider="Gemini", line=60.0),
        }
    if agy_row is not None and policy is not None:
        accounts[GL.POOL] = agy_row
    arch = dict(live_account="steven", free_slots=4, gate=True, gate_why=None,
                load_open=True, gemini_account=GL.POOL, gemini_why=None)
    steve = dict(live_account="steven", free_slots=4, gate=True, gate_why=None,
                 load_open=True, gemini_account=None, gemini_why="Gemini CLI or sign-in marker is missing")
    return dict(
        schema=1,
        at=NOW,
        accounts=accounts,
        machines={ARCH: arch, STEVE: steve},
        lanes={
            "Codex": {"slots": {"build": 4, "review": 2}, "states": {}, "tickets": {}},
            "Claude": {"ready": len(offers), "running": 0},
            "Outside reviewer": {"open": 0},
        },
        offers=list(offers),
        waits=[],
        runs=[],
        errors={},
        route_marks=[],
    )


def t_read_only_offer_with_gemini_first_on_places_on_gemini():
    """Red on the parent: a read-only offer with model='opus' and gemini_first=True
    in the control store was placed on Claude; green on the fix: placed on Gemini."""
    db = os.path.join(_TMP, "on.db")
    _init_db(db, gemini_first=True)
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        on, _ = CL.gemini_first_on()
        assert on is True, "control store setting must read True for the lane"

        offer = {
            "item": "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_3D45A512E91E",
            "read_only": True,
            "model": "opus",
            "needs": "offline",
            "has_check": True,
        }
        # Direct _route_offer check (red on parent: placed on Claude instead of Gemini).
        direct_snap = _snapshot(offers=[offer])
        direct = R._route_offer(offer, direct_snap)
        assert direct["provider"] == "Gemini", f"expected Gemini with gemini_first on, got {direct}"
        assert direct["machine"] == ARCH, direct
        assert direct["account"] == GL.POOL, direct
        assert str(direct.get("model") or "").startswith("gemini-"), direct
        assert direct.get("effort"), direct

        # Real account_rows + plan check with agy leave line from the account plan.
        snap = _snapshot(offers=[offer], policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        assert snap["accounts"][GL.POOL]["line"] == 60.0, snap["accounts"][GL.POOL]
        assert snap["accounts"][GL.POOL]["left"] == 85.0, snap["accounts"][GL.POOL]

        planned, = R.plan(snap)
        assert (planned["provider"], planned["machine"], planned["account"]) == ("Gemini", ARCH, GL.POOL), planned

        review_offer = dict(offer, item="READ_REVIEW", is_review=True, test_proven=True, codex_kind="review")
        review_snap = _snapshot(offers=[review_offer], policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        review, = R.plan(review_snap)
        assert review["provider"] == "Gemini", review

        # End-to-end offer_rows -> plan for all three read-only ticket classes whose pick_model is opus.
        items = {}
        it_or = R.model.Item(f"{OR.TICKET_PREFIX}3D45A512E91E", 0)
        it_or.title = "Read outside-review branch outside-review/X at tip 3d45a512e91e"
        it_or.effect = "cmd:python3 src/RimMandrake/rimflow/outside_review_lander.py settled outside-review/X 3d45a512e91e"
        items[it_or.id] = it_or

        it_fr = R.model.Item("RIMMANDRAKE_FRESH_READ_SAMPLE", 0)
        it_fr.title = f"{FR.PREFIX}src/RimMandrake/rimflow/work_router.py at 1234567 (made by unit; the reader is never that run)"
        it_fr.effect = FR.effect("1234567", ["src/RimMandrake/rimflow/work_router.py"])
        items[it_fr.id] = it_fr

        it_nmr = R.model.Item("RIMMANDRAKE_REVIEW_NEW_SAMPLE", 0)
        it_nmr.title = f"{NMR.PREFIX}src/RimMandrake/rimflow/work_router.py (written by unit)"
        it_nmr.effect = f"{CL.REVIEW_CHECK}1234567 src/RimMandrake/rimflow/work_router.py"
        items[it_nmr.id] = it_nmr

        lane = {"items": {iid: {"decision": "launch", "model": "opus"} for iid in items}}
        with patch.object(R.MW, "mods", return_value=set()), \
                patch.object(R.order_signals, "prose_text", return_value=""):
            projected = R.offer_rows(items, lane, {}, R.LD.load_cfg(), NOW, {})
        for o in projected:
            assert o["read_only"] is True, o
        snap_proj = _snapshot(offers=projected, policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        by_id = {r["item"]: r for r in R.plan(snap_proj)}
        for iid in items:
            assert by_id[iid]["provider"] == "Gemini", (iid, by_id[iid])


def t_gemini_first_off_keeps_todays_placement():
    """With ticket_lane.codex_lane.gemini_first off (or unreadable), the plan and
    the lane both read it off and keep today's placement."""
    db = os.path.join(_TMP, "off.db")
    _init_db(db, gemini_first=False)
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        on, _ = CL.gemini_first_on()
        assert on is False, "control store setting must read False for the lane"

        offers = [
            {"item": "READ_OPUS", "read_only": True, "model": "opus", "needs": "offline", "has_check": True},
            {"item": "READ_REVIEW", "read_only": True, "is_review": True, "test_proven": True,
             "codex_kind": "review", "model": "opus", "needs": "offline", "has_check": True},
            {"item": "READ_UNSET", "read_only": True, "needs": "offline", "has_check": True},
        ]
        snap = _snapshot(offers=offers, policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        rows = {r["item"]: r for r in R.plan(snap)}
        assert rows["READ_OPUS"]["provider"] == "Claude", rows["READ_OPUS"]
        assert rows["READ_OPUS"]["model"] == "opus", rows["READ_OPUS"]
        assert rows["READ_REVIEW"]["provider"] == "Codex", rows["READ_REVIEW"]
        assert rows["READ_UNSET"]["provider"] == "Gemini", rows["READ_UNSET"]

    # Unreadable (missing row in the control store): fails closed to today's placement.
    db_missing = os.path.join(_TMP, "missing.db")
    _init_db(db_missing, present=False)
    with patch.dict(os.environ, {"RM_CONTROL_DB": db_missing}):
        on, why = CL.gemini_first_on()
        assert on is False and "COULD NOT LOOK" in why, (on, why)
        offer = {"item": "READ_OPUS", "read_only": True, "model": "opus", "needs": "offline"}
        snap = _snapshot(offers=[offer], policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        row = R._route_offer(offer, snap)
        assert row["provider"] == "Claude", row


def t_gemini_closed_keeps_todays_placement():
    """With gemini_first on and Gemini closed in the account plan (at/under leave line,
    no active step, 0% weekly, closed 5h window, or unmeasured/stale against a line),
    the plan keeps today's placement."""
    db = os.path.join(_TMP, "closed.db")
    _init_db(db, gemini_first=True)
    offer = {"item": "READ_OPUS", "read_only": True, "model": "opus", "needs": "offline", "has_check": True}
    review_offer = {"item": "READ_REVIEW", "read_only": True, "is_review": True, "test_proven": True,
                    "codex_kind": "review", "model": "opus", "needs": "offline", "has_check": True}

    cases = [
        ("at_or_under_leave_line",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_leave=60.0), agy_source=_agy_source(55.0))),
        ("exact_leave_line",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_leave=60.0), agy_source=_agy_source(60.0))),
        ("no_active_plan_step",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_step=False), agy_source=_agy_source(85.0))),
        ("zero_weekly",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_leave=0.0), agy_source=_agy_source(0.0))),
        ("closed_5h_window",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_leave=0.0),
                   agy_source=_agy_source(85.0, session_left=0.0))),
        ("stale_meter_against_line",
         _snapshot(offers=[offer, review_offer], policy=_policy(agy_leave=60.0),
                   agy_source=_agy_source(85.0, stale=True))),
        ("unmeasured_against_line",
         _snapshot(offers=[offer, review_offer],
                   agy_row=dict(_meter(None, state="UNMEASURED"), provider="Gemini", line=60.0))),
    ]
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        for label, snap in cases:
            rows = {r["item"]: r for r in R.plan(snap)}
            assert rows["READ_OPUS"]["provider"] == "Claude", (label, rows["READ_OPUS"])
            assert rows["READ_REVIEW"]["provider"] == "Codex", (label, rows["READ_REVIEW"])


def t_guards_and_non_read_only_unchanged():
    """Non-read-only Opus work, explicit provider orders, non-offline needs,
    after_gemini retries, blind judges and art jobs keep their rules even with gemini_first on."""
    db = os.path.join(_TMP, "guards.db")
    _init_db(db, gemini_first=True)
    offers = [
        {"item": "WRITE_OPUS", "read_only": False, "model": "opus", "needs": "offline"},
        {"item": "READ_CLAUDE_ORDER", "read_only": True, "model": "opus", "provider_order": "claude", "needs": "offline"},
        {"item": "READ_CODEX_ORDER", "read_only": True, "model": "opus", "provider_order": "codex", "needs": "offline"},
        {"item": "READ_CODEX_ONLY", "read_only": True, "model": "opus", "codex_only": True, "needs": "offline"},
        {"item": "READ_BRIDGE", "read_only": True, "model": "opus", "needs": "bridge"},
        {"item": "READ_AFTER_GEMINI", "read_only": True, "model": "opus", "after_gemini": True, "needs": "offline"},
        {"item": "READ_JUDGE", "read_only": True, "model": "opus", "blind_judge": True, "needs": "offline"},
        {"item": "READ_ART", "read_only": True, "model": "opus", "art": True, "needs": "offline"},
    ]
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}):
        snap = _snapshot(offers=offers, policy=_policy(agy_leave=60.0), agy_source=_agy_source(85.0))
        rows = {r["item"]: r for r in R.plan(snap)}
        for iid in ("WRITE_OPUS", "READ_CLAUDE_ORDER", "READ_BRIDGE", "READ_AFTER_GEMINI", "READ_JUDGE"):
            assert rows[iid]["provider"] == "Claude", (iid, rows[iid])
        for iid in ("READ_CODEX_ORDER", "READ_CODEX_ONLY", "READ_ART"):
            assert rows[iid]["provider"] == "Codex", (iid, rows[iid])

        # Bundle spec carrying read_only=False from list_dispatch must not erase snapshot_offers read_only=True.
        snap_b = _snapshot(
            offers=[{"item": f"{OR.TICKET_PREFIX}AABBCC112233", "read_only": True, "model": "opus", "needs": "offline"}],
            policy=_policy(agy_leave=60.0),
            agy_source=_agy_source(85.0),
        )
        snap_b["bundles"] = [{
            "item": f"{OR.TICKET_PREFIX}AABBCC112233",
            "system": "pipeline:review",
            "members": [f"{OR.TICKET_PREFIX}AABBCC112233"],
            "member_offers": [{"item": f"{OR.TICKET_PREFIX}AABBCC112233", "read_only": False,
                               "model": "opus", "needs": "offline"}],
        }]
        row_b, = R.plan(snap_b)
        assert row_b["provider"] == "Gemini", row_b


def main():
    tests = (
        t_read_only_offer_with_gemini_first_on_places_on_gemini,
        t_gemini_first_off_keeps_todays_placement,
        t_gemini_closed_keeps_todays_placement,
        t_guards_and_non_read_only_unchanged,
    )
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"OK ({len(tests)} tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
