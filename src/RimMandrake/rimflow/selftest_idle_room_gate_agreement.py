#!/usr/bin/env python3
"""selftest_idle_room_gate_agreement.py - the class guard of OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM_MSKC.

The class: the lane's room gates and the alarm that watches them (list_dispatch.idle_room, LIST_IDLE_ROOM) read the
room by different rules. Page design/specs/2026-11-23-list-dispatch/boundary.md idle-room-beside-startable-work-is-told.
Instances: 2026-11-29 the spare-load estimate counted bundle joins and host runs (fixed e95df5c3be); 2026-12-02 a
kind-bundle ticket, which only Archmagi runs, was counted against SteveDesktop's room (fixed 6ee8606ebe); and a
kind-bundle ticket under an account hold read slots_full beside an "free" Archmagi.

The invariant: over every mix of load, live runs, account, host, pool and ticket kind below, the tick of the real lane
leaves no ticket that idle_room counts as startable beside free room. No bundle hold is planted, so a count here names
a gate or a room reading that is wrong.

`--at <commit>` replays an instance: list_dispatch.py is read as it stood at that commit. Offline.
"""
import copy
import itertools
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

# a test brings its own machine: no verdict here moves with the load (selftest_live_read_guard.py)
os.getloadavg = lambda: (0.5, 0.5, 0.5)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
import time_budget  # noqa: E402  the shared call budget
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="idle_agree_")
os.environ["RM_WORK_BUNDLE_DIR"] = tempfile.mkdtemp(prefix="idle_agree_bundles_")
os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="idle_agree_state_")

FIXTURE = Path(HERE) / "fixtures/settings/rimflow/list_dispatch.json"
NOW = 1_800_000_000.0
LINE, PER_RUN = 28, 2


def load_lane(at):
    if not at:
        import list_dispatch
        return list_dispatch
    src = subprocess.run(["git", "show", "%s:src/RimMandrake/rimflow/list_dispatch.py" % at], cwd=REPO, check=True,
                         capture_output=True, stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S).stdout.decode("utf-8")
    mod = types.ModuleType("list_dispatch")
    mod.__file__ = os.path.join(HERE, "list_dispatch.py")
    sys.modules["list_dispatch"] = mod
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    return mod


def ticket(**kw):
    d = {"state": "open", "blocked": False, "effect": "cmd:false", "verdict": "fails", "depth": 0, "waits_on": [],
         "out": "the text is not in the file", "title": "a title", "mod_work": {"mod": None}}
    d.update(kw)
    return d


def kind():
    return ticket(kind_bundle={"kind": "INSTALL", "mod": None})


# name -> (the ready tickets, their systems or None)
TICKETS = {
    "one plain ticket": ({"A": ticket()}, None),
    "four plain tickets": ({i: ticket() for i in "ABCD"}, None),
    "one kind-bundle ticket": ({"K": kind()}, None),
    "kind and plain tickets": ({"K": kind(), "A": ticket(), "B": ticket()}, None),
    "a ticket that needs a deploy": ({"A": ticket(needs="deploy")}, None),
    "a bundle of five and one more": (dict({"B%d" % i: ticket() for i in range(1, 6)}, Z=ticket()),
                                      dict({"B%d" % i: "pipeline:b" for i in range(1, 6)}, Z="pipeline:z")),
}
LOADS = (1.0, LINE - PER_RUN - 1.0, LINE - 1.0, float(LINE))
LIVE = (0, 1, 2)
ACCOUNTS = ((True, ""), (False, "the account is at its leave line"))
HOSTS = ("no host", "host free", "host full")
POOLS = (None, "the helper pool is full")


def main(argv):
    LD = load_lane(argv[argv.index("--at") + 1] if "--at" in argv else None)
    with open(FIXTURE, encoding="utf-8") as f:
        kinds = json.load(f)["kind_bundles"]
    base = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
            "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH", "load_line": LINE, "load_per_run": PER_RUN,
            "machine_load_per_core": 2, "kind_bundles": kinds}
    wrong, cells, held = {}, 0, 0
    for (name, (items, systems)), load, n_live, account, host, pool in itertools.product(
            TICKETS.items(), LOADS, LIVE, ACCOUNTS, HOSTS, POOLS):
        live = {"L%d" % i: ticket() for i in range(n_live)}
        facts = {"items": dict(live, **items), "runs": {i: {"live": ["u" + i]} for i in live}, "other_live": 0,
                 "load": load, "cores": 14, "pool": pool}
        if systems:
            facts.update(systems=systems, bundles_live={}, join={})
        cfg = dict(base)
        if host != "no host":
            cfg["hosts"] = {"SteveDesktop": {"max_live": 2, "min_left_pct": 5}}
            facts["hosts"] = {"SteveDesktop": {"live": 0 if host == "host free" else 2, "left": 50.0}}
        rows, launches = LD.decide(dict(cfg), {}, copy.deepcopy(facts), NOW, account=account)
        cells += 1
        held += sum(r.get("decision") in LD.IDLE_GATES for r in rows)
        ir, _tell = LD.idle_room(None, rows, launches, cfg, facts, {r["item"]: NOW - 3600 for r in rows}, NOW)
        if ir["n"]:
            t = ir["tickets"][0]
            cause = (name, "account held" if not account[0] else "account ok", host, ir["key"])
            wrong.setdefault(cause, "load %g, %d live, pool %s: %s %s: %s" % (load, n_live, pool, t["item"],
                                                                             t["gate"], t["why"]))
    # A silent alarm would satisfy every cell in the grid.
    rows = [{"item": "A", "decision": "slots_full"}]
    facts = {"items": {"A": ticket()}, "runs": {}, "load": LOADS[0], "cores": 14}
    ir, _tell = LD.idle_room(None, rows, [], base, facts, {"A": NOW - 3600}, NOW)
    ok = ir["n"] == 1 and ir["tickets"][0]["item"] == "A"
    print(("%s  the alarm counts a held ticket beside free room" % ("ok  " if ok else "FAIL")))

    # a grid that holds nothing at a room gate would prove nothing
    if held < 100:
        print("FAIL the grid reaches the room gates (%d held rows in %d cells)" % (held, cells))
        ok = False
    else:
        print("ok   the grid reaches the room gates (%d held rows in %d cells)" % (held, cells))
    if wrong:
        print("FAIL no ticket held at a room gate reads startable beside free room: %d causes" % len(wrong))
        for cause, first in sorted(wrong.items())[:12]:
            print("     %s -- %s" % (" / ".join(cause), first))
        ok = False
    else:
        print("ok   no ticket held at a room gate reads startable beside free room (%d cells)" % cells)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
