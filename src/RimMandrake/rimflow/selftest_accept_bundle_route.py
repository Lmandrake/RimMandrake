#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ROUTE_WHOLE_BUNDLE_ONCE_NOT_EACH_MEMBER
(design/specs/2026-12-07-one-decider/tickets.md).

Runs the real list_dispatch.tick, work_bundle.group and work_router.plan against fake clocks,
fake launchers, fake machines and throwaway state folders. Writes no live state.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_accept_bundle_route_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "work_bundles")

import codex_lane as CL  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402
import work_bundle as WB  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796697000.0
ARCH = R.ARCH
STEVE = R.STEVE
PATH_CHECK = "path-has:design/x.md::y"
TEST_CHECK = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"
G_OK = {"state": "OK", "why": "yes: agy has 90% left, over its 60% line"}
C_OK = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}


def _item(**kw):
    d = {
        "state": "open",
        "effect": PATH_CHECK,
        "verdict": "fails",
        "out": "FAIL t_x",
        "title": "Fix the tool",
        "mod_work": {"mod": None},
        "mod": None,
        "off": False,
        "held": False,
        "blocked": False,
        "wait_until": None,
        "claimed": None,
        "home": "pipeline:tools",
        "events": 3,
        "depth": 0,
        "needs": "offline",
    }
    d.update(kw)
    return d


def _cfg():
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True)
    c["hosts"] = {}
    c["claude_pause"] = {"on": False}
    c["max_live"] = 6
    c["bundle_hold_h"] = 0
    return c


def _snapshot_for(bundles, *, gemini_room=True, codex_room=True, claude_room=True):
    """Build a fake work_router snapshot with real R.plan routing over the given bundles."""
    def meter(left=80.0, state="MEASURED"):
        return dict(state=state, left=left, stale=False, periods=[], session={})

    arch = dict(
        live_account="steven",
        free_slots=4 if claude_room else 0,
        gate=claude_room,
        load_open=True,
        gemini_account=GL.POOL if gemini_room else None,
        gemini_why=None if gemini_room else "Archmagi Gemini slots are full",
    )
    steve = dict(
        live_account="steven",
        free_slots=2 if claude_room else 0,
        gate=claude_room,
        load_open=True,
        gemini_account=None,
        gemini_why="Gemini CLI or sign-in marker is missing",
    )
    return dict(
        schema=1,
        at=NOW,
        accounts={
            "codex": dict(meter(80.0 if codex_room else 10.0), provider="Codex", line=25.0),
            "steven": dict(meter(80.0 if claude_room else 5.0), provider="Claude", line=20.0),
            GL.POOL: dict(meter(85.0 if gemini_room else 0.0), provider="Gemini", line=60.0),
        },
        machines={ARCH: arch, STEVE: steve},
        lanes={
            "Codex": {"slots": {"build": 4 if codex_room else 0, "review": 2}, "states": {}, "tickets": {}},
            "Claude": {"ready": len(bundles), "running": 0},
            "Outside reviewer": {"open": 0},
        },
        offers=[],
        bundles=bundles,
        waits=[],
        runs=[],
        errors={},
    )


class _Harness:
    """Fake clock, fake launchers, fake machines and real work_router.plan."""

    def __init__(self, *, binds=True, plan_fn=None, takes=(), systems=None, join=None,
                 bundles_live=None, gemini_first=False, claude_room=True, gemini_room=True, codex_room=True):
        self.binds = binds
        self.plan_fn = plan_fn
        self.takes = set(takes)
        self.systems = systems
        self.join = join or {}
        self.bundles_live = bundles_live or {}
        self.gemini_first = gemini_first
        self.claude_room = claude_room
        self.gemini_room = gemini_room
        self.codex_room = codex_room
        self.router_calls = []
        self.claude_starts = []
        self.whole_packets = []
        self.remote_packets = []
        self.needs = []

    def fx(self, items):
        def router_plan(bundles):
            self.router_calls.append(bundles)
            if self.plan_fn is not None:
                return self.plan_fn(bundles)
            snap = _snapshot_for(
                bundles,
                gemini_room=self.gemini_room,
                codex_room=self.codex_room,
                claude_room=self.claude_room,
            )
            return {"rows": R.plan(snap)}

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.whole_packets.append(json.load(f))
            return 0, "ok", "rm-whole-%s" % iid

        def remote_launch(host, packet):
            self.remote_packets.append((host, packet))
            return 0, "queued remotely", "rm-remote-%s" % packet["item"]

        def claude_launch(iid, model, cap, brief, seat, mod, **kw):
            self.claude_starts.append({"lead": iid, "model": model, "brief": brief, "env": kw.get("env") or {}})
            return 0, "DETACHED u-%s" % iid, "u-%s" % iid

        sys_map = self.systems if self.systems is not None else {i: items[i].get("home") for i in items}
        facts = {
            "items": items,
            "runs": {},
            "other_live": 0,
            "systems": sys_map,
            "bundles_live": dict(self.bundles_live),
            "join": dict(self.join),
            "onboard": None,
            "load": 1.0,
            "cores": 14,
            "recent": None,
            "hosts": {},
            "pool": None,
            "games": None,
        }
        return {
            "facts": lambda st: facts,
            "account": lambda: (True, ""),
            "launch": claude_launch,
            "codex_notice": lambda: {},
            "codex_advice": lambda: C_OK,
            "codex_launch": lane_launch,
            "codex_alive": lambda unit: True,
            "codex_remote_launch": remote_launch,
            "codex_remote_read": lambda host, attempt: None,
            "patch_check": lambda path: (True, ""),
            "need": lambda text, now: self.needs.append(text),
            "gemini_first": lambda: self.gemini_first,
            "gemini_advice": lambda: G_OK,
            "claude_for_mod_builds": lambda: False,
            "gemini_available": lambda: True,
            "agy_pools": lambda now: {},
            "gemini_desktop_takes": lambda: set(self.takes),
            "whole_room": lambda host, provider: dict(load=1.0, cores=14),
            "whole_records": lambda: ([], {}),
            "routed_files": lambda iid, paths, take: None,
            "owned_paths": lambda iid, brief: [],
            "note": lambda iid, text: 0,
            "router_binds": lambda: self.binds,
            "router_plan": router_plan,
        }


def _fresh():
    for env_key in ("RM_LIST_DISPATCH_DIR", "RM_WORK_BUNDLE_DIR"):
        d = os.environ[env_key]
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d, exist_ok=True)


def _bundle_sizes_from_reading(rd):
    """Extract sorted list of bundle sizes (member counts) from a dry or applied tick reading."""
    sizes = []
    for iid, row in rd["items"].items():
        if row.get("decision") in ("launched", "would_launch", "router_sent", "would_route", "router_queued"):
            b = row.get("bundle")
            if b and b.get("members"):
                sizes.append(len(b["members"]))
            else:
                sizes.append(1)
    return sorted(sizes)


# ---- scenarios -------------------------------------------------------------------------------------------------------

def one_home_five_tickets_one_start():
    """Five ready tickets of one home, setting on, give one start with five members."""
    items = {
        "T1": _item(home="pipeline:tools", effect=PATH_CHECK),
        "T2": _item(home="pipeline:tools", effect=TEST_CHECK),
        "T3": _item(home="pipeline:tools", effect=PATH_CHECK),
        "T4": _item(home="pipeline:tools", effect=TEST_CHECK),
        "T5": _item(home="pipeline:tools", effect=PATH_CHECK),
    }
    _fresh()
    h = _Harness(binds=True)
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert len(h.router_calls) == 1, h.router_calls
    asked = h.router_calls[0]
    assert len(asked) == 1, "expected router asked once for the whole bundle, got %d: %r" % (len(asked), asked)
    assert set(asked[0]["members"]) == set(items), asked[0]
    starts = len(h.claude_starts) + len(h.whole_packets) + len(h.remote_packets)
    assert starts == 1, "expected 1 start for 5 tickets of one home, got %d (claude=%r, whole=%r)" % (
        starts, h.claude_starts, h.whole_packets)
    if h.claude_starts:
        bid = h.claude_starts[0]["env"][WB.ENV]
        rec = WB.store_read(bid)
        assert set(rec["members"]) == set(items), rec
    else:
        pk = h.whole_packets[0]
        assert set(pk.get("bundle_members") or ()) == set(items), pk
    bundled = [i for i in items if rd["items"][i]["decision"] == "bundled"]
    assert len(bundled) == 4, rd["items"]


def sizes_match_the_unbound_lane():
    """On the same ready set, the bundle sizes with the setting on equal the sizes with the setting off."""
    items = {
        "A1": _item(home="pipeline:alpha"),
        "A2": _item(home="pipeline:alpha"),
        "A3": _item(home="pipeline:alpha"),
        "A4": _item(home="pipeline:alpha"),
        "A5": _item(home="pipeline:alpha"),
        "B1": _item(home="pipeline:beta"),
        "B2": _item(home="pipeline:beta"),
        "B3": _item(home="pipeline:beta"),
        "C1": _item(home="pipeline:gamma"),
        "C2": _item(home="pipeline:gamma"),
    }
    join = {"J1": "pipeline:beta"}
    _fresh()
    h_off = _Harness(binds=False, join=join)
    rd_off = LD.tick(_cfg(), False, fx=h_off.fx(items), now=NOW)
    sizes_off = _bundle_sizes_from_reading(rd_off)

    _fresh()
    h_on = _Harness(binds=True, join=join)
    rd_on = LD.tick(_cfg(), False, fx=h_on.fx(items), now=NOW)
    sizes_on = _bundle_sizes_from_reading(rd_on)

    assert sizes_off == [2, 4, 5], (sizes_off, rd_off["items"])
    assert sizes_on == sizes_off, "setting on sizes %r != setting off sizes %r\non=%r\noff=%r" % (
        sizes_on, sizes_off, rd_on["items"], rd_off["items"])


def two_orders_split_in_two():
    """Three tickets ordered to Gemini and two ordered to Codex in one home give two bundles."""
    items = {
        "G1": _item(home="pipeline:tools", provider="gemini"),
        "G2": _item(home="pipeline:tools", provider="gemini"),
        "G3": _item(home="pipeline:tools", provider="gemini"),
        "C1": _item(home="pipeline:tools", provider="codex"),
        "C2": _item(home="pipeline:tools", provider="codex"),
    }
    _fresh()
    h = _Harness(binds=True)
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert len(h.router_calls) == 1, h.router_calls
    asked = h.router_calls[0]
    assert len(asked) == 2, "expected 2 split bundles (gemini + codex), got %r" % asked
    by_order = {b["provider_order"]: set(b["members"]) for b in asked}
    assert by_order == {"gemini": {"G1", "G2", "G3"}, "codex": {"C1", "C2"}}, by_order
    assert h.claude_starts == [], h.claude_starts
    assert len(h.whole_packets) == 2, h.whole_packets
    by_prov = {p["provider"]: set(p.get("bundle_members") or ()) for p in h.whole_packets}
    assert by_prov == {"gemini": {"G1", "G2", "G3"}, "codex": {"C1", "C2"}}, by_prov
    assert rd["items"]["G1"]["decision"] == "router_sent"
    assert rd["items"]["C1"]["decision"] == "router_sent"
    for m in ("G2", "G3", "C2"):
        assert rd["items"][m]["decision"] == "bundled", (m, rd["items"][m])


def held_member_waits_alone():
    """One member with an open Work Desktop take is left out; the other four start."""
    items = {
        "H1": _item(home="pipeline:tools"),
        "H2": _item(home="pipeline:tools"),
        "H3": _item(home="pipeline:tools"),
        "H4": _item(home="pipeline:tools"),
        "H5": _item(home="pipeline:tools"),
    }
    _fresh()
    h = _Harness(binds=True, takes={"H3"})
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert len(h.router_calls) == 1, h.router_calls
    asked = h.router_calls[0]
    assert len(asked) == 1, asked
    assert set(asked[0]["members"]) == {"H1", "H2", "H4", "H5"}, asked[0]
    assert "H3" not in asked[0]["members"], asked[0]
    assert CL.DESKTOP_TAKE_WHY in (rd["items"]["H3"].get("why") or ""), rd["items"]["H3"]
    assert rd["items"]["H3"]["decision"] not in ("launched", "bundled", "router_sent"), rd["items"]["H3"]
    starts = len(h.claude_starts) + len(h.whole_packets)
    assert starts == 1, (h.claude_starts, h.whole_packets)
    if h.claude_starts:
        rec = WB.store_read(h.claude_starts[0]["env"][WB.ENV])
        assert set(rec["members"]) == {"H1", "H2", "H4", "H5"}, rec
    else:
        assert set(h.whole_packets[0].get("bundle_members") or ()) == {"H1", "H2", "H4", "H5"}, h.whole_packets


def order_rulings():
    """Failure order-rulings (tripped_us.md): a bundle is not started on a ticket that another provider already holds."""
    items = {
        "RULINGS": _item(home="pipeline:rulings", provider="codex"),
        "OTHER1": _item(home="pipeline:rulings"),
        "OTHER2": _item(home="pipeline:rulings"),
    }
    _fresh()
    # Pre-seed Codex lane holding RULINGS (sent/running on Codex), as happened in order-rulings.
    st_path = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
    LD._write(st_path, {
        "codex_lane": {
            "items": {
                "RULINGS": {
                    "state": "sent",
                    "unit": "rm-codex-job-rulings",
                    "at": NOW - 60,
                    "direct": True,
                    "whole": True,
                    "request": {"provider": "codex", "model": None, "preferred": ARCH, "paths": []},
                    "why": "Codex works it",
                }
            }
        }
    })
    h = _Harness(binds=True)
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert len(h.router_calls) == 1, h.router_calls
    for b in h.router_calls[0]:
        assert "RULINGS" not in b["members"], "RULINGS is held by Codex and must not enter any bundle: %r" % b
    assert rd["items"]["RULINGS"]["decision"] == "codex_live", rd["items"]["RULINGS"]
    # The other two free members still start as one bundle of 2.
    starts = len(h.claude_starts) + len(h.whole_packets)
    assert starts == 1, (h.claude_starts, h.whole_packets)
    if h.claude_starts:
        rec = WB.store_read(h.claude_starts[0]["env"][WB.ENV])
        assert set(rec["members"]) == {"OTHER1", "OTHER2"}, rec
    else:
        assert set(h.whole_packets[0].get("bundle_members") or ()) == {"OTHER1", "OTHER2"}, h.whole_packets
        # Tick 2 while the routed whole-job bundle is live: neither OTHER1 nor OTHER2 starts a second bundle.
        h2 = _Harness(binds=True)
        rd2 = LD.tick(_cfg(), True, fx=h2.fx(items), now=NOW + 60)
        assert h2.claude_starts == [] and h2.whole_packets == [], (h2.claude_starts, h2.whole_packets)
        for m in ("RULINGS", "OTHER1", "OTHER2"):
            assert rd2["items"][m]["decision"].endswith("_live"), (m, rd2["items"][m])


def unreadable_plan_falls_back():
    """The plan raises an error; the lane uses its own rule for that pass."""
    items = {
        "F1": _item(home="pipeline:tools", effect=TEST_CHECK),
        "F2": _item(home="pipeline:tools", effect=PATH_CHECK),
        "F3": _item(home="pipeline:tools", effect=PATH_CHECK),
    }

    def broken(bundles):
        raise RuntimeError("work_router.py plan crashed")

    _fresh()
    h = _Harness(binds=True, plan_fn=broken, gemini_first=True)
    rd = LD.tick(_cfg(), False, fx=h.fx(items), now=NOW)
    assert (rd["router"].get("fault") or "").startswith("COULD NOT LOOK"), rd["router"]
    # Lane's own rule for this pass: F1 (test check, gemini_first=True) -> would_gemini; F2+F3 -> one Claude bundle.
    assert rd["items"]["F1"]["decision"] == "would_gemini", rd["items"]["F1"]
    assert rd["items"]["F2"]["decision"] == "would_launch", rd["items"]["F2"]
    assert rd["items"]["F3"]["decision"] == "bundled", rd["items"]["F3"]


def main():
    scenarios = (
        one_home_five_tickets_one_start,
        sizes_match_the_unbound_lane,
        two_orders_split_in_two,
        held_member_waits_alone,
        order_rulings,
        unreadable_plan_falls_back,
    )
    failed = 0
    try:
        for fn in scenarios:
            try:
                fn()
                print("ok   %s" % fn.__name__)
            except Exception as exc:  # noqa: BLE001 - report every scenario
                failed += 1
                print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, str(exc)[:600]))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    print("%d of %d bundle-route acceptance scenarios passed" % (len(scenarios) - failed, len(scenarios)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
