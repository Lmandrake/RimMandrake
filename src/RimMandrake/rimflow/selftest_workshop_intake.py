#!/usr/bin/env python3
"""Exercise Workshop launch entry points with fake launchers and an in-memory ledger."""
from unittest.mock import patch

import list_dispatch as LD
import list_shape as LS
import model
import work_bundle as WB

NOW = 1_800_000_000
CFG = {"enabled": True, "max_live": 2, "opus_cap_usd": 12, "sonnet_cap_usd": 5}
HOME = "pipeline:workshop"
FRESH = "RIMMANDRAKE_FIX_WORKSHOP_FRESH_CASE"
OLD = "RIMMANDRAKE_FIX_WORKSHOP_OLD_CASE"


def item(**updates):
    return {"state": "open", "title": "Repair a Workshop check",
            "mod_work": {"mod": None}, "home": HOME, **updates}


def launch(items, **facts):
    inputs = {"items": items, "runs": {}, "load": 0.5, "cores": 14, **facts}
    st = {}
    called = []

    def capture(iid, model, cap, brief, *args, **kw):
        called.append((iid, brief))
        return 0, "started", "unit"

    with patch.object(LD, "claude_pause_reason", return_value=None):
        rows, launches = LD.decide(CFG, st, inputs, NOW)
    LD.execute(CFG, st, rows, launches, inputs, NOW, {"launch": capture})
    return {r["item"]: r for r in rows}, called


def t_due_tickets_start_work_with_intake():
    rows, called = launch({FRESH: item(shape_due=True, shape_size="large")})
    assert rows[FRESH]["decision"] == "launched"
    assert rows[FRESH].get("kind", "work") == "work"
    assert len(called) == 1
    brief = called[0][1]
    assert brief.startswith("Work list item")
    assert brief.index("current code") < brief.index("shape " + FRESH) < brief.index("same run")
    assert "--size large" not in brief


def t_old_tickets_start_the_ordinary_work_bundle():
    onboard = {"homes": {HOME: {"open": 1, "members": [OLD]}},
               "items": {OLD: item()}}
    checked = item(effect="cmd:false", verdict="fails")
    with patch.object(WB, "_lock"), patch.object(WB, "live_bundles", return_value={}), \
         patch.object(WB, "run_holds", return_value={}), patch.object(WB, "_replace_gated"), \
         patch.object(WB, "store_write"), patch.object(WB, "store_read", return_value=None):
        for tickets in ({}, {FRESH: checked}, {FRESH: item(shape_due=True)}):
            rows, called = launch(tickets, onboard=onboard, systems={iid: HOME for iid in tickets})
            assert len(called) == 1
            lead, brief = called[0]
            assert rows[lead].get("kind", "work") == "work"
            assert brief.startswith("You are the worker of work bundle")
            assert OLD in brief and all(i in brief for i in tickets)
            assert brief.index("current code") < brief.index("cli.py shape")
            assert "roles/list_onboard.md" not in brief
        rows, called = launch({}, onboard=onboard, bundles_live={HOME: "existing-bundle"})
        assert not called and not rows["-onboard"]["onboard"]["started"]


def t_intake_respects_the_game_pause():
    on = {"on": True, "reason": "owner pause", "advancing_mods": ["Ignition"]}
    unreadable = {"could_not_look": "unreadable"}
    for home in (None, "unplaced"):
        _, called = launch({FRESH: item(home=home, shape_due=True,
                                        mod_work={"mod": None, "heading": ["LeaningScrub"]})}, game_pause=on)
        assert not called
        _, called = launch({FRESH: item(home=home, shape_due=True)}, game_pause=on)
        assert len(called) == 1
        _, called = launch({FRESH: item(home=home, shape_due=True)}, game_pause=unreadable)
        assert not called
    for pause in (on, unreadable):
        _, called = launch({FRESH: item(shape_due=True)}, game_pause=pause)
        assert len(called) == 1


def t_a_working_run_can_record_a_route():
    _, called = launch({FRESH: item(shape_due=True)})
    assert "work the parts you can" in called[0][1]

    for who in ("owner", "conductor"):
        route = {"who": who, "ask": "Choose between the documented goals",
                 "resumes": "Record the answer"}
        fields, _ = LS.write_fields(FRESH, [{"name": "choice", "route": route}], "small", None)
        filed = {"event": "file", "id": FRESH, "title": "Repair a Workshop check",
                 "seat": "BENCH", "for": "BENCH", "kind": "task", "target": "v1",
                 "ts": "2026-12-01T00:00:00Z"}
        shaped = {"event": "shape", "id": FRESH, "seat": "BENCH",
                  "ts": "2026-12-01T00:01:00Z", **fields}
        projected = LS.facts(model.replay([filed, shaped]).items[FRESH])["route"]
        assert projected == route
        for effect, verdict in ((None, None), ("cmd:false", "unmeasured")):
            rows, called_again = launch({FRESH: item(route=projected, effect=effect, verdict=verdict)})
            assert not called_again
            assert rows[FRESH]["decision"] == "routed"
            assert route["resumes"] in rows[FRESH]["why"]


def main():
    tests = (
        t_due_tickets_start_work_with_intake,
        t_old_tickets_start_the_ordinary_work_bundle,
        t_intake_respects_the_game_pause,
        t_a_working_run_can_record_a_route,
    )
    for test in tests:
        test()
        print("PASS", test.__name__)


if __name__ == "__main__":
    main()
