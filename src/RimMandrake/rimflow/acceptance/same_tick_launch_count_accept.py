#!/usr/bin/env python3
"""Acceptance for OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM_MSKC.

list_dispatch's spare-load estimate (slot_free: load + load_per_run * (same-tick launches + recent)) must count only the
runs that this tick starts on Archmagi. A ticket that joins another ticket's bundle starts no run of its own, and a run
placed on a host (SteveDesktop) loads that host, not Archmagi. On 2026-11-29 3:41 AM PST the lane held
RIMMANDRAKE_READ_FIX_AF880E57D7_WITH_FRESH_EYES at slots_full ("... plus 5 same-tick launches reaches the machine's line
of 28") while idle_room/free_room, which counts Archmagi runs only, read Archmagi free: the alarm LIST_IDLE_ROOM fired.
Each check also asks that the gate and free_room agree, so the alarm and the gate read the same room.
Exit 0 = every check passes, 1 = a check fails."""
import copy
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
sys.path.insert(0, RIMFLOW)
sys.path.insert(0, os.path.join(os.path.dirname(RIMFLOW), "Utils"))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ["RM_LIST_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="same_tick_count_")
import list_dispatch as LD  # noqa: E402

NOW = 1_800_000_000.0
CFG = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
       "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH", "load_line": 28, "load_per_run": 2,
       "machine_load_per_core": 2}
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  -- " + detail))
    if not ok:
        FAILS.append(name)


def it(**kw):
    d = {"state": "open", "blocked": False, "effect": "cmd:false", "verdict": "fails", "depth": 0, "waits_on": [],
         "out": "the text is not in the file", "title": "a title", "mod_work": {"mod": None}}
    d.update(kw)
    return d


def tick(items, systems, load, cfg=CFG, hosts=None):
    live = {"L1": it(), "L2": it()}             # Archmagi's own two slots are taken: past them, only spare load counts
    facts = {"items": dict(live, **items), "runs": {"L1": {"live": ["u1"]}, "L2": {"live": ["u2"]}}, "other_live": 0,
             "systems": systems, "bundles_live": {}, "join": {}, "load": load, "cores": 14, "hosts": hosts or {}}
    rows, launches = LD.decide(dict(cfg), {}, copy.deepcopy(facts), NOW)
    return {r["item"]: r for r in rows}, launches, LD.free_room(dict(cfg), facts, rows, launches)


# A bundle of five (B1 leads, B2..B5 join) and one more ticket Z1. Load 18: B1 is the one run before Z1, so 18 + 2 = 20 < 28.
# The estimate counts the runs started before the ticket (slot_free: load + load_per_run * (new + recent)).
items = {"B%d" % i: it() for i in range(1, 6)}
items["Z1"] = it()
systems = dict({"B%d" % i: "pipeline:b" for i in range(1, 6)}, Z1="pipeline:z")
rows, launches, free = tick(items, systems, 18.0)
z = rows.get("Z1") or {}
check("bundle joins start no run: Z1 launches on spare load 18 + 2 (B1) = 20 < 28",
      z.get("decision") == "launch" and "Z1" in launches, "%s: %s" % (z.get("decision"), z.get("why")))
check("the gate and free_room agree: no ticket held at slots_full while free_room reads Archmagi free",
      not ("Archmagi" in free and any(r.get("decision") == "slots_full" for r in rows.values())),
      "free=%s rows=%s" % (free, {k: r.get("decision") for k, r in rows.items()}))

# A host takes the first two tickets; the third goes to Archmagi's spare load. Load 24: no Archmagi run before A1, so 24 < 28.
hcfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
hitems = {k: it() for k in ("H1", "H2", "A1")}
rows, launches, free = tick(hitems, {"H1": "pipeline:h1", "H2": "pipeline:h2", "A1": "pipeline:a1"}, 24.0, cfg=hcfg,
                            hosts={"SteveDesktop": {"live": 0, "left": 50.0}})
a = rows.get("A1") or {}
check("host runs load the host: A1 launches on Archmagi at 24 < 28 after two runs went to SteveDesktop",
      a.get("decision") == "launch" and not a.get("host")
      and [rows[k].get("host") for k in ("H1", "H2")] == ["SteveDesktop", "SteveDesktop"],
      "%s host=%s: %s; H hosts %s" % (a.get("decision"), a.get("host"), a.get("why"),
                                      [rows.get(k, {}).get("host") for k in ("H1", "H2")]))

# The line still holds: at load 26, Z1 starts (26 < 28) and Z2 is held (26 + 2 = 28 reaches 28).
rows, launches, free = tick({"Z1": it(), "Z2": it()}, {"Z1": "pipeline:z1", "Z2": "pipeline:z2"}, 26.0)
check("the spare-load line still binds: at 26, Z1 starts and Z2 is held (26 + 2 = 28)",
      rows["Z1"].get("decision") == "launch" and rows["Z2"].get("decision") == "slots_full"
      and "1 same-tick" in str(rows["Z2"].get("why")),
      "%s / %s: %s" % (rows["Z1"].get("decision"), rows["Z2"].get("decision"), rows["Z2"].get("why")))

print("%s %d/%d" % ("FAIL" if FAILS else "PASS", 4 - len(FAILS), 4))
sys.exit(1 if FAILS else 0)
