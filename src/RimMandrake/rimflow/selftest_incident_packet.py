#!/usr/bin/env python3
"""Selftest for src/RimMandrake/rimflow/incident_packet.py.

Covers every promise on design/specs/2026-11-23-alarm-facts/boundary.md plus planted-fault cases.
"""
import os
import sys
import tempfile
import time
from collections import UserDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import incident_packet as IP  # noqa: E402

NOW = 1795492604
DAY = 86400
ROUTE = {
    "route": "program",
    "band": {"min": 0, "max": 10},
    "max_age_s": 3600,
    "slow_rise": {"days": 7, "share": 0.5},
}


def _rd(vals, last_age=60, m="MEASURED"):
    n = len(vals)
    return [{"t": NOW - last_age - DAY * (n - 1 - i), "v": v, "m": m} for i, v in enumerate(vals)]


def _facts(**over):
    base = {
        "definition": {"text": "count of x", "source": "src/RimMandrake/Utils/ops_watch.py:10"},
        "readings": _rd([3, 3, 3, 3]),
        "owner_of_cause": "Operations",
        "last_acts": [{"ts": "2026-11-23T12:00:00Z", "text": "acked: steady"}],
        "now": NOW,
    }
    base.update(over)
    return base


def t_a_slow_rise_calls_the_agent():
    who, why = IP.answer("disk.x", _facts(readings=_rd([2, 3, 4, 5, 6, 7, 8])), ROUTE)
    assert who == "agent", "slow rise must call agent, got %r (%s)" % (who, why)
    assert "rise" in why.lower(), "why must name the rise: %r" % (why,)
    # Dip followed by slow rise also caught
    who2, why2 = IP.answer("disk.x", _facts(readings=_rd([5, 2, 3, 5, 7])), ROUTE)
    assert who2 == "agent" and "rise" in why2.lower(), (who2, why2)
    # Rise smaller than share stays program
    who3, why3 = IP.answer("disk.x", _facts(readings=_rd([2, 3, 4, 5])), ROUTE)
    assert who3 == "program", "sub-threshold rise should stay program, got %r (%s)" % (who3, why3)
    # Low reading older than slow_rise.days must not trigger a slow rise when the window itself is steady
    who4, why4 = IP.answer("disk.x", _facts(readings=_rd([0, 6, 6, 6, 6, 6, 6, 6, 6])), ROUTE)
    assert who4 == "program", "rise older than slow_rise.days should stay program, got %r (%s)" % (who4, why4)


def t_could_not_look_calls_the_agent():
    unreadable = IP.answer("disk.x", _facts(readings=None), ROUTE)
    empty = IP.answer("disk.x", _facts(readings=[]), ROUTE)
    unmeasured = IP.answer("disk.x", _facts(readings=_rd([3, 3], m="UNMEASURED")), ROUTE)
    stale = IP.answer("disk.x", _facts(readings=_rd([3, 3], last_age=7200)), ROUTE)
    non_num = IP.answer("disk.x", _facts(readings=_rd(["bad"])), ROUTE)

    assert unreadable[0] == "agent" and "could not look" in unreadable[1].lower(), unreadable
    assert empty[0] == "agent" and "could not look" not in empty[1].lower(), empty
    assert unreadable[1] != empty[1], (unreadable, empty)
    assert unmeasured[0] == "agent" and "MEASURED" in unmeasured[1], unmeasured
    assert stale[0] == "agent" and "stale" in stale[1].lower(), stale
    assert non_num[0] == "agent" and "could not look" in non_num[1].lower(), non_num


def t_the_definition_comes_from_the_code():
    with tempfile.TemporaryDirectory() as tmp:
        code_dir = os.path.join(tmp, "src", "RimMandrake", "Utils")
        doc_dir = os.path.join(tmp, "design", "specs")
        os.makedirs(code_dir)
        os.makedirs(doc_dir)
        with open(os.path.join(code_dir, "ops_watch.py"), "w", encoding="utf-8") as fh:
            fh.write("# header\npoints['disk.sample_metric'] = M(1, 'count')\n")
        # A prose page naming a metric that does NOT exist in code must never be used.
        with open(os.path.join(doc_dir, "stale.md"), "w", encoding="utf-8") as fh:
            fh.write("metric 'disk.doc_only_metric' is documented here only\n")

        found = IP.read_definition("disk.sample_metric", repo=tmp)
        assert found is not None, "expected code definition"
        assert found["source"] == "src/RimMandrake/Utils/ops_watch.py:2", found
        assert "disk.sample_metric" in found["text"], found

        missing = IP.read_definition("disk.doc_only_metric", repo=tmp)
        assert missing is None, "prose page must never supply a definition: %r" % (missing,)

        pk_ok = IP.packet("disk.sample_metric", _facts(definition=found))
        assert "ops_watch.py:2" in pk_ok["text"] and "definition" not in pk_ok["could_not_look"]
        pk_miss = IP.packet("disk.doc_only_metric", _facts(definition=missing))
        assert "definition" in pk_miss["could_not_look"] and "could not look" in pk_miss["text"].lower()


def t_steady_fresh_in_band_answered_by_program():
    who, why = IP.answer("disk.x", _facts(), ROUTE)
    assert who == "program", (who, why)
    # Boundary inclusive
    who_lo, _ = IP.answer("disk.x", _facts(readings=_rd([0, 0])), ROUTE)
    who_hi, _ = IP.answer("disk.x", _facts(readings=_rd([10, 10])), ROUTE)
    assert who_lo == "program" and who_hi == "program"


def t_packet_accepts_a_facts_mapping():
    facts = UserDict(_facts())
    assert IP.packet("disk.x", facts) == IP.packet("disk.x", dict(facts))


def t_answer_accepts_a_facts_mapping():
    assert IP.answer("disk.x", UserDict(_facts()), ROUTE)[0] == "program"


def t_gather_accepts_a_readers_mapping():
    readers = UserDict({"owner_of_cause": lambda: "Operations"})
    assert IP.gather("disk.x", readers)["owner_of_cause"] == "Operations"


def t_out_of_band_or_role_route_calls_the_agent():
    assert IP.answer("disk.x", _facts(readings=_rd([3, 11])), ROUTE)[0] == "agent"
    assert IP.answer("disk.x", _facts(readings=_rd([3, -1])), ROUTE)[0] == "agent"
    assert IP.answer("disk.x", _facts(), {"route": "program"})[0] == "agent"
    assert IP.answer("disk.x", _facts(), dict(ROUTE, route="role"))[0] == "agent"
    assert IP.answer("disk.x", _facts(), None)[0] == "agent"


def t_packet_holds_facts_and_blank_agent_lines():
    pk = IP.packet("disk.x", _facts())
    txt = pk["text"]
    assert pk["could_not_look"] == [], pk
    for needle in ("disk.x", "count of x", "ops_watch.py:10", "Operations", "acked: steady", "60s ago"):
        assert needle in txt, "missing %r in:\n%s" % (needle, txt)
    lines = [ln.strip().lower() for ln in txt.splitlines()]
    assert "plan:" in lines and "trigger:" in lines, txt

    pk_empty = IP.packet("disk.x", _facts(last_acts=[], readings=[]))
    assert pk_empty["could_not_look"] == [], pk_empty

    pk_none = IP.packet("disk.x", _facts(definition=None, owner_of_cause=None))
    assert set(pk_none["could_not_look"]) == {"definition", "owner_of_cause"}, pk_none

    many_readings = _rd(list(range(1, 20)))
    many_acts = [{"ts": "t%02d" % i, "text": "acked: act-%02d" % i} for i in range(1, 11)]
    pk_cap = IP.packet("disk.x", _facts(readings=many_readings, last_acts=many_acts))
    cap_lines = pk_cap["text"].splitlines()
    reading_lines = [ln for ln in cap_lines if ln.startswith("  - v=")]
    act_lines = [ln for ln in cap_lines if ln.startswith("  - [t")]
    assert len(reading_lines) == IP.MAX_READINGS_SHOWN, (len(reading_lines), reading_lines)
    assert "v=1 " not in pk_cap["text"] and "v=7 " not in pk_cap["text"], pk_cap["text"]
    assert "v=8 " in pk_cap["text"] and "v=19 " in pk_cap["text"], pk_cap["text"]
    assert len(act_lines) == IP.MAX_ACTS_SHOWN, (len(act_lines), act_lines)
    assert "act-01" not in pk_cap["text"] and "act-04" not in pk_cap["text"], pk_cap["text"]
    assert "act-05" in pk_cap["text"] and "act-10" in pk_cap["text"], pk_cap["text"]


def t_no_spend_reaches_the_agent():
    pk = IP.packet(
        "disk.x",
        _facts(
            last_acts=[{"ts": "t1", "text": "The run used $21.6 of the $30 budget. Acked steady."}],
            owner_of_cause="Operations (budget $50)",
        ),
    )
    assert "$" not in pk["text"], pk["text"]
    assert "budget" not in pk["text"].lower(), pk["text"]
    assert "Acked steady." in pk["text"], pk["text"]


def t_reader_deadline_returns_none_on_hang_or_error():
    t0 = time.monotonic()
    f = IP.gather(
        "disk.x",
        {
            "readings": lambda: time.sleep(5),
            "definition": lambda: {"text": "d", "source": "src/RimMandrake/Utils/ops_watch.py:1"},
            "last_acts": lambda: 1 / 0,
            "owner_of_cause": lambda: "Operations",
        },
        deadline_s=0.4,  # budget: fixture
    )
    elapsed = time.monotonic() - t0
    assert f["readings"] is None, f
    assert f["last_acts"] is None, f
    assert f["definition"]["text"] == "d", f
    assert f["owner_of_cause"] == "Operations", f
    assert elapsed < 3.0, "gather exceeded deadline: %.2fs" % elapsed


def t_alarm_launch_brief_carries_packet():
    import role_launch as RL
    status = {
        "t": NOW,
        "points": {"disk.scratch_dirty_end": {"v": 7, "m": "MEASURED"}},
        "alarms": {
            "SCRATCH_DIRTY_END:disk.scratch_dirty_end": {
                "state": "OPEN",
                "item": "OPS_SCRATCH_DIRT_MEASURE_AT_END",
                "title": "scratch dirty",
                "since": "2026-11-23T12:00:00Z",
                "told": {"v": 7},
            }
        },
    }
    with tempfile.TemporaryDirectory() as tmp:
        code_dir = os.path.join(tmp, "src", "RimMandrake", "Utils")
        os.makedirs(code_dir)
        with open(os.path.join(code_dir, "ops_watch.py"), "w", encoding="utf-8") as fh:
            fh.write("points['disk.scratch_dirty_end'] = M(0, 'problems')\n")
        routes_p = os.path.join(tmp, "alarm_routes.json")
        with open(routes_p, "w", encoding="utf-8") as fh:
            fh.write('{"routes": [{"match": "disk.scratch_dirty_end", "route": "program", "reader": "Operations"}]}\n')
        pkts = IP.alarm_packets(status, ["OPS_SCRATCH_DIRT_MEASURE_AT_END"], ops_dir=tmp, repo=tmp, routes_path=routes_p)
    assert len(pkts) == 1, pkts
    assert "INCIDENT PACKET: disk.scratch_dirty_end" in pkts[0], pkts[0]
    assert "Plan:\nTrigger:" in pkts[0], pkts[0]
    role = {
        "name": "Operations",
        "seat": "OPERATIONS",
        "clone": "/tmp/fake",
        "instructions": "infrastructure/agents/OPERATIONS.md",
        "token_aware": False,
    }
    reading = {"runway": 5.0, "runway_m": "MEASURED", "week_left": 80.0, "week_left_m": "MEASURED", "at": "now"}
    msg = RL.prompt(role, "alarm", "ops_watch alarm OPS_SCRATCH_DIRT_MEASURE_AT_END", reading, 0, 0, 0, "u1",
                    rows=["- OPS_SCRATCH_DIRT_MEASURE_AT_END"], packets=pkts)
    assert "INCIDENT PACKET: disk.scratch_dirty_end" in msg, msg
    assert "Plan:" in msg and "Trigger:" in msg, msg


def t_an_incident_key_packets_its_metric():
    """work_belt-20261224032700: the packet for key incident:<id>#0 looked up the id as a metric and held nothing."""
    import json
    key = "incident:work_belt-1#0"
    status = {"t": NOW, "points": {"disk.pool_breach": {"v": 1, "m": "MEASURED"}},
              "alarms": {key: {"state": "OPEN", "for": "Operations"}}}
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "told.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ev": "opened", "id": "work_belt-1", "state": "open", "rung": 0,
                                 "metric": "disk.pool_breach"}) + "\n")
        pkts = IP.alarm_packets(status, ["alarm:" + key], ops_dir=tmp, repo=tmp)  # role_launch prefixes an itemless key
    assert len(pkts) == 1 and pkts[0].startswith("INCIDENT PACKET: disk.pool_breach"), pkts


def t_an_incident_not_yet_journalled_packets_its_metrics():
    """disk-20261227234242: the brief is built before the tick writes the `opened` row, so the packet held the id."""
    key = "incident:disk-20261227234242#0"
    now = time.time()
    status = {"t": now, "points": {"disk.load_over_line": {"v": 1, "m": "MEASURED", "class": "distressed"},
                                   "disk.scratch_dirty_end": {"v": 7, "m": "MEASURED", "class": "distressed"},
                                   "disk.pool_breach": {"v": 0, "m": "MEASURED", "class": "sane"}},
              "alarms": {key: {"state": "OPEN", "for": "Operations"}}}   # the row the Dispatcher stands in
    with tempfile.TemporaryDirectory() as tmp:
        pkts = IP.alarm_packets(status, ["alarm:" + key], ops_dir=tmp, repo=tmp)
    assert [pkt.splitlines()[0] for pkt in pkts] == [
        "INCIDENT PACKET: disk.load_over_line",
        "INCIDENT PACKET: disk.scratch_dirty_end",
    ], pkts


def main():
    tests = [
        t_a_slow_rise_calls_the_agent,
        t_could_not_look_calls_the_agent,
        t_the_definition_comes_from_the_code,
        t_steady_fresh_in_band_answered_by_program,
        t_packet_accepts_a_facts_mapping,
        t_answer_accepts_a_facts_mapping,
        t_gather_accepts_a_readers_mapping,
        t_out_of_band_or_role_route_calls_the_agent,
        t_packet_holds_facts_and_blank_agent_lines,
        t_no_spend_reaches_the_agent,
        t_reader_deadline_returns_none_on_hang_or_error,
        t_alarm_launch_brief_carries_packet,
        t_an_incident_key_packets_its_metric,
        t_an_incident_not_yet_journalled_packets_its_metrics,
    ]
    for fn in tests:
        fn()
        print("PASS %s" % fn.__name__)
    print("PASS %d/%d" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
