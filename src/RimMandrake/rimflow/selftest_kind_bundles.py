#!/usr/bin/env python3
"""Offline tests of the Workshop Pipeline's kind bundles, with a fake clock."""
import argparse
import json
import os
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["RM_UNDER_SELFTEST"] = "1"

import bundle_replay as replay
import kind_bundles as kinds
import list_dispatch as lane
import work_bundle as wb
import control as C
import control_settings as S

NOW = 1796256000
INSTALL_ROUTE = {"who": "owner", "ask": "Choose one", "resumes": "Run art.py install for the selected picture"}


def art(id_, mod="Alpha", *, text="Move the kept picture", route=None, answer=False, unreadable=False):
    return SimpleNamespace(
        id=id_, home={"home": f"mod:{mod}", "group": "art"}, needs="offline",
        shape=None if unreadable else {"at": "2026-12-02T20:00:00Z", "parts": [{"name": text, "route": route}]},
        history=[0] if answer else [],
    )


def installs(n):
    return [art(f"INSTALL_{i}", "ABCD"[i % 4], route=INSTALL_ROUTE, answer=True) for i in range(n)]


def tweak(id_, mod):
    return SimpleNamespace(id=id_, home={"home": "mod:" + mod, "group": "tweak"}, needs="offline")


def config():
    cfg = lane.load_cfg()
    return dict(cfg, enabled=True, max_live=12, bundle_hold_h=4, bundle_full_n=5, hosts={},
                max_chain_depth=2, opus_cap_usd=12, sonnet_cap_usd=5)


def bundles(tickets, cfg=None, facts=None):
    # The same owner answer was entered on each ticket in the batch. The shape predates it.
    event = {"seat": "OWNER", "event": "note", "ts": "2026-12-02T20:01:00Z"}
    return replay.kind_tick(tickets, [event], cfg or config(), NOW, facts=facts)


def sizes(runs):
    return [len(run["members"]) for run in runs]


def t_install_crosses_homes_up_to_its_cap(cfg=None):
    assert sizes(bundles(installs(5), cfg)) == [5]
    runs = bundles(installs(6), cfg)
    assert sizes(runs) == [5, 1], runs
    assert all(row["kind"] == "INSTALL" for row in runs)
    order = {ticket.id: ticket.home["home"] for ticket in installs(6)}
    mods = [order[i] for i in runs[0]["members"]]
    assert mods == sorted(mods)
    unanswered = art("RESEAT_WAIT", route=INSTALL_ROUTE)
    assert not bundles([unanswered])

    ticket = installs(1)[0]
    same_second = {"event": "note", "seat": "OWNER", "ts": ticket.shape["at"]}
    assert not replay.kind_tick([ticket], [same_second], config(), NOW)
    shape_event = dict(same_second, event="shape", parts=ticket.shape["parts"], tsn=10)
    ticket.history = [0, 1]
    answer = dict(same_second, tsn=11)
    assert sizes(replay.kind_tick([ticket], [shape_event, answer], config(), NOW)) == [1]
    other = installs(2)[1]
    other.history = [1]
    ticket.history = [0]
    other_answer = dict(answer, id=other.id, ts="2026-12-02T20:01:00Z")
    runs = replay.kind_tick([ticket, other], [dict(shape_event, id=ticket.id), other_answer], config(), NOW)
    assert sizes(runs) == [1] and runs[0]["members"] == [other.id], runs
    observed = lane.Openings()
    for event in (shape_event, answer):
        observed.observe(dict(event, id=ticket.id), None, True)
    facts = lane.kind_facts(ticket, observed.owner_answer[ticket.id], observed.shape_stamp[ticket.id])
    assert facts["kind_bundle"]["kind"] == "INSTALL" and facts["route"] is None


def t_picture_work_and_unreadable_shapes_run_alone():
    redraw = art("RESEAT_ONE", text="Make new front and back views")
    assert bundles([redraw])[0]["kind"] == "HEAVY"
    assert [row["kind"] for row in bundles([redraw, art("REDRAW_TWO")])] == ["HEAVY", "HEAVY"]

    routed = art("RESEAT_JUDGE", route={"who": "judge", "ask": "Draw a new front view", "resumes": "Record the verdict"})
    assert kinds.art_class(routed.id, routed.shape, None) == "HEAVY"


def t_unreadable_shape_runs_as_heavy():
    unreadable = art("RESEAT_TWO", unreadable=True)
    malformed = art("RESEAT_THREE", route={"who": 5, "resumes": "unreadable route"})
    assert [row["kind"] for row in bundles([unreadable, malformed])] == ["HEAVY", "HEAVY"]


def t_one_class_per_run():
    assert sorted(row["kind"] for row in bundles([art("REDRAW_ONE", "A"), *installs(1)])) == ["HEAVY", "INSTALL"]
    moves = [art("A_RESEAT_A1", "A"), art("B_RESCALE_B1", "B"), art("SPLIT_A2", "A"), art("WAIVE_C1", "C")]
    runs = bundles(moves)
    assert sizes(runs) == [3, 1]
    assert runs[0]["kind"] == "MECH" and runs[0]["members"][:2] == ["A_RESEAT_A1", "SPLIT_A2"]


def t_ready_kind_bundles_have_no_hold():
    runs = bundles(installs(1), dict(config(), max_live=1))
    assert sizes(runs) == [1] and runs[0]["at"] == NOW


def t_tweak_runs_share_one_mod_first():
    same = bundles([tweak("TWEAK_A1", "A"), tweak("TWEAK_A2", "A")])
    assert sizes(same) == [2] and same[0]["kind"] == "T2"
    other = bundles([tweak("TWEAK_A1", "A"), tweak("TWEAK_B1", "B")])
    assert sizes(other) == [2] and other[0]["kind"] == "T3" and other[0]["offline"]
    assert sizes(bundles([tweak(f"TWEAK_A{i}", "A") for i in range(6)])) == [5, 1]
    assert sizes(bundles([tweak(f"TWEAK_{m}", m) for m in "ABCD"])) == [3, 1]
    assert not bundles([tweak("TWEAK_A1", "A")], facts={"TWEAK_A1": {"held": "owner hold"}})
    assert not bundles([tweak("TWEAK_A1", "A")], facts={"TWEAK_A1": {"off": "OFF: A"}})
    assert not bundles([tweak("TWEAK_A1", "A")], facts={"TWEAK_A1": {"needs": "game-up"}})


def planted_config():
    cfg = config()
    cfg["kind_bundles"]["N_INSTALL"]["value"] = 50
    return cfg


def t_wrong_install_cap_fails_the_six_ticket_case():
    assert sizes(bundles(installs(5), planted_config())) == [5]
    assert sizes(bundles(installs(6), planted_config())) == [6]
    try:
        t_install_crosses_homes_up_to_its_cap(planted_config())
    except AssertionError:
        return
    raise AssertionError("the planted N_INSTALL=50 passed the install test")


def t_kind_readings_have_ticket_boundaries():
    def row(mid, inputs, sidechain=False):
        return json.dumps({"type": "assistant", "isSidechain": sidechain, "message": {
            "id": mid, "model": "claude-opus-5-5", "usage": {
                "input_tokens": inputs, "output_tokens": 2, "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0}}})

    first = row("msg1", 100)
    start = wb.sample_totals([first, first])
    end = wb.sample_totals([first, row("msg2", 140), row("msg3", 500, sidechain=True)])
    prior = [{"state": "ended", "units": ["u"], "sample_kind": ["INSTALL"]}] * 2
    held = {"state": "gated", "units": [], "sample_kind": ["INSTALL"]}
    assert wb.sample_kind("INSTALL", [*prior, held]) == ["INSTALL"]
    assert wb.sample_kind("INSTALL", [*prior, dict(held, state="launching")]) == []
    record = {"kind": "INSTALL", "members": ["TICKET_A", "TICKET_B"]}
    wb.record_sample(record, "TICKET_A", "start", "test-unit", "test-session", start)
    reading = wb.record_sample(record, "TICKET_A", "end", "test-unit", "test-session", end)
    assert reading == {"messages": 1, "context_growth": 40, "weighted_tokens": 150}
    assert record["member_samples"]["TICKET_A"]["test-unit"]["reading"] == reading
    assert wb.record_sample(record, "TICKET_B", "end", "test-unit", "test-session", end)["why"]
    assert wb.record_sample(record, "TICKET_A", "end", "another-unit", "another-session", end)["why"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plant-wrong-cap", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="kind-bundle-settings-") as tmp, patch.dict(os.environ, {
            "RM_CONTROL_DB": os.path.join(tmp, "control.db"), "RM_UNDER_SELFTEST": "1"}):
        os.environ.pop("RM_CONTROL_SNAPSHOT", None)
        C.init(seed_settings=False)
        S.seed_fixture_store(os.environ["RM_CONTROL_DB"])
        if args.plant_wrong_cap:
            t_install_crosses_homes_up_to_its_cap(planted_config())
            return
        tests = (t_install_crosses_homes_up_to_its_cap, t_picture_work_and_unreadable_shapes_run_alone,
                 t_one_class_per_run, t_ready_kind_bundles_have_no_hold, t_unreadable_shape_runs_as_heavy,
                 t_tweak_runs_share_one_mod_first, t_wrong_install_cap_fails_the_six_ticket_case,
                 t_kind_readings_have_ticket_boundaries)
        for test in tests:
            test()
            print("PASS", test.__name__)


if __name__ == "__main__":
    main()
