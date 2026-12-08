#!/usr/bin/env python3
"""Acceptance test (RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES, ruling 4):
a first-touch Designer pass is filed for the Conductor and is absent from the user's queue.

Offline, no ledger writes.
"""
import os
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path.insert(0, HERE)
sys.path.insert(0, UTILS)

import first_touch as FT  # noqa: E402
import owner_queue as Q  # noqa: E402


def _item(iid, needs="owner", title=None):
    return SimpleNamespace(
        id=iid,
        open=True,
        needs=needs,
        blocked=False,
        blocked_kind=None,
        blocked_reason=None,
        blocked_on=None,
        blocked_also=(),
        blocked_until=None,
        wait_until=None,
        title=title or iid,
        history=[],
        created_at="2026-12-08T00:00:00Z",
    )


def t_first_touch_filed_for_conductor():
    args = FT.pass_file_args("RimMandrake/Pyrelands")
    assert args[0] == "file" and args[1] == "PYRELANDS_DESIGN_FIRST_TOUCH", args
    assert "--for" in args and args[args.index("--for") + 1] == "BENCH", args
    assert "--needs" in args and args[args.index("--needs") + 1] != "owner", args
    title = FT.pass_title("RimMandrake/Pyrelands")
    assert "certify with the Conductor" in title, title
    assert "certify with the owner" not in title, title


def t_first_touch_absent_from_users_queue():
    done_ft = _item("DONE_DESIGN_FIRST_TOUCH", needs="owner", title="First touch pass")
    bare_ft = _item("BARE_DESIGN_FIRST_TOUCH", needs="owner", title="Bare first touch")
    plain_ask = _item("PLAIN_OWNER_ASK", needs="owner", title="Fly the flyer")
    items = {x.id: x for x in (done_ft, bare_ft, plain_ask)}
    # Even when the Designer pass exists on disk, certification is the Conductor's, never the user's.
    assert not Q.is_his(done_ft, None, evs=[], passes={"DONE_DESIGN_FIRST_TOUCH"}, certs=set()), (
        "first-touch pass with Designer result must not be on the user's queue"
    )
    # Even when passes or certs cannot be read (None), a first-touch pass still does not go to the user.
    assert not Q.is_his(done_ft, None, evs=[], passes=None, certs=None), (
        "first-touch pass with unreadable passes/certs must not fall onto the user's queue"
    )
    # Genuine user asks stay on the user's queue.
    assert Q.is_his(plain_ask, None, evs=[], passes={"DONE_DESIGN_FIRST_TOUCH"}, certs=set()), (
        "ordinary owner ask must stay on the user's queue"
    )
    n = Q.needs_you(items, {}, {}, evs=[], turns={}, passes={"DONE_DESIGN_FIRST_TOUCH"}, certs=set())
    listed = [x["item"] for x in n["lines"]]
    assert listed == ["PLAIN_OWNER_ASK"], f"expected only PLAIN_OWNER_ASK in user queue, got {listed}"
    assert [x["item"] for x in n["conductor"]] == ["DONE_DESIGN_FIRST_TOUCH"], (
        f"expected DONE_DESIGN_FIRST_TOUCH under conductor bucket, got {n.get('conductor')}"
    )
    assert [x["item"] for x in n["awaiting_designer"]] == ["BARE_DESIGN_FIRST_TOUCH"], n["awaiting_designer"]


def main():
    failed = 0
    for fn in (t_first_touch_filed_for_conductor, t_first_touch_absent_from_users_queue):
        try:
            fn()
            print(f"PASS {fn.__name__}", flush=True)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
