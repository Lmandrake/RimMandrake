#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ENFORCE_CLIMB_ROUTE_IN_CLAUDE_LANE
(design/specs/2026-12-07-one-decider/tickets.md).

Runs the real codex_lane.settle_and_climb, list_dispatch.tick and work_router.plan
against fake clocks, fake launchers, fake machines and throwaway state folders.
Writes no live state.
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
_TMP = tempfile.mkdtemp(prefix="selftest_accept_climb_route_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "work_bundles")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
# A ledger of the test's own: the climb's end record asks the ledger for the fake ticket's state, which replayed the
# whole live ledger (21 files, about 3 of this test's 4 seconds) and could see a live item of the same name.
os.makedirs(os.path.join(_TMP, "ledger", "events"), exist_ok=True)
os.environ["RIMFLOW_LEDGER"] = os.path.join(_TMP, "ledger", "events.jsonl")

import codex_lane as CL  # noqa: E402
import effort as EF  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796709600.0
ARCH = R.ARCH
STEVE = R.STEVE
TEST_CHECK = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"
PATH_CHECK = "path-has:design/x.md::y"
G_OK = {"state": "OK", "why": "yes: agy has 90% left, over its 60% line"}
C_OK = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}


def _item(**kw):
    d = {
        "state": "open",
        "effect": TEST_CHECK,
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


def _cfg(*, climb=True):
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True, climb=climb)
    c["hosts"] = {}
    c["claude_pause"] = {"on": False}
    c["max_live"] = 6
    c["bundle_hold_h"] = 0
    return c


def _snapshot_for(bundles, *, claude_left=80.0, claude_line=20.0, claude_gate=True,
                  claude_load_open=True, gemini_room=True, codex_room=True, account_name="steven"):
    def meter(left=80.0, state="MEASURED"):
        return dict(state=state, left=left, stale=False, periods=[], session={})

    arch = dict(
        live_account=account_name,
        free_slots=4,
        gate=claude_gate,
        gate_why=None if claude_gate else "NO: %s is at its line" % account_name,
        load_open=claude_load_open,
        load_why=None if claude_load_open else "load 18.0 on 14 cores is over its line",
        gemini_account=GL.POOL if gemini_room else None,
        gemini_why=None if gemini_room else "Archmagi Gemini slots are full",
    )
    steve = dict(
        live_account=account_name,
        free_slots=0,
        gate=claude_gate,
        gate_why=None if claude_gate else "NO: %s is at its line" % account_name,
        load_open=claude_load_open,
        load_why=None if claude_load_open else "load over line",
        gemini_account=None,
        gemini_why="Gemini CLI or sign-in marker is missing",
    )
    return dict(
        schema=1,
        at=NOW,
        accounts={
            "codex": dict(meter(80.0 if codex_room else 10.0), provider="Codex", line=25.0),
            account_name: dict(meter(claude_left), provider="Claude", line=claude_line),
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

    def __init__(self, *, binds=True, claude_left=80.0, claude_line=20.0, claude_gate=True,
                 claude_load_open=True, gemini_room=True, codex_room=True, account_name="steven",
                 account_gate_res=(True, ""), load_val=1.0, launch_fn=None):
        self.binds = binds
        self.claude_left = claude_left
        self.claude_line = claude_line
        self.claude_gate = claude_gate
        self.claude_load_open = claude_load_open
        self.gemini_room = gemini_room
        self.codex_room = codex_room
        self.account_name = account_name
        self.account_gate_res = account_gate_res
        self.load_val = load_val
        self.launch_fn = launch_fn
        self.claude_starts = []
        self.whole_packets = []
        self.plan_rows = []
        self.needs = []

    def fx(self, items, *, runs=None):
        def router_plan(bundles):
            snap = _snapshot_for(
                bundles,
                claude_left=self.claude_left,
                claude_line=self.claude_line,
                claude_gate=self.claude_gate,
                claude_load_open=self.claude_load_open,
                gemini_room=self.gemini_room,
                codex_room=self.codex_room,
                account_name=self.account_name,
            )
            rows = R.plan(snap)
            self.plan_rows.extend(rows)
            return {"rows": rows}

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.whole_packets.append(json.load(f))
            return 0, "ok", "rm-whole-%s" % iid

        def claude_launch(iid, model, cap, brief, seat, mod, **kw):
            rec = {"item": iid, "model": model, "cap": cap, "effort": kw.get("effort"),
                   "host": kw.get("host"), "env": kw.get("env") or {}, "brief": brief}
            self.claude_starts.append(rec)
            if self.launch_fn is not None:
                return self.launch_fn(iid, model, cap, brief, seat, mod, **kw)
            return 0, "DETACHED u-%s-%d" % (iid, len(self.claude_starts)), "u-%s-%d" % (iid, len(self.claude_starts))

        sys_map = {i: items[i].get("home") for i in items}
        facts = {
            "items": items,
            "runs": dict(runs or {}),
            "other_live": 0,
            "systems": sys_map,
            "bundles_live": {},
            "join": {},
            "onboard": None,
            "load": self.load_val,
            "cores": 14,
            "recent": None,
            "hosts": {},
            "pool": None,
            "games": None,
        }
        return {
            "facts": lambda st: facts,
            "account": lambda: self.account_gate_res,
            "launch": claude_launch,
            "codex_notice": lambda: {},
            "codex_advice": lambda: C_OK,
            "codex_launch": lane_launch,
            "codex_alive": lambda unit: True,
            "codex_remote_launch": lambda host, packet: (0, "queued", "rm-remote-%s" % packet["item"]),
            "codex_remote_read": lambda host, attempt: None,
            "patch_check": lambda path: (True, ""),
            "need": lambda text, now: self.needs.append(text),
            "gemini_first": lambda: False,
            "gemini_advice": lambda: G_OK,
            "claude_for_mod_builds": lambda: False,
            "gemini_available": lambda: True,
            "agy_pools": lambda now: {},
            "gemini_desktop_takes": lambda: set(),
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


def _state_path():
    return os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")


# ---- scenarios -------------------------------------------------------------------------------------------------------

def gemini_failed_claude_takes_named_model():
    """A Gemini job fails its check and climbs to a Claude route on rung 2; the Claude lane starts that model at that effort."""
    _fresh()
    iid = "RIMMANDRAKE_CLIMB_TEST_RUNG2"
    # Step 1: Run the real codex_lane.settle_and_climb on a rung-2 Gemini job whose check fails.
    # Codex rung-2 was already tried so the climb hands the ticket to Claude rung-2 (claude/opus/high).
    cst = {
        "items": {
            iid: {
                "state": "sent",
                "direct": True,
                "whole": True,
                "queued_at": NOW - 600,
                "unit": "rm-gemini-job-r2",
                "attempt": "a-r2",
                "voids": 0,
                "routes_tried": [
                    "gemini/gemini-4-neon/high",
                    "gemini/gemini-4-neon/xhigh",
                    "codex/gpt-6.1-sol/high",
                    "codex/gpt-6.1-sol/xhigh",
                    "claude/sonnet/high",
                    "claude/sonnet/xhigh",
                    "codex/gpt-6.2-sol/high",
                    "codex/gpt-6.2-sol/xhigh",
                ],
                "request": {
                    "provider": "gemini",
                    "model": "gemini-4-carbon-high",
                    "effort": "high",
                    "brief": "fix it",
                    "sandbox": None,
                    "paths": [],
                    "account": "agy",
                    "preferred": None,
                },
            }
        }
    }
    handed = []
    climb_fx = {
        "enabled": lambda: True,
        "usable": lambda p: True,
        "end_check": lambda _iid: ("fails", "FAIL t_broken"),
        "routed_files": lambda *a: None,
        "to_claude": lambda _iid, why: handed.append((_iid, why)) or (0, "ok"),
        "conductor": lambda *a: None,
    }
    CL.settle_and_climb(
        cst,
        iid,
        {"state": "whole_returned", "outcome": "done", "why": "ended", "result_path": "-"},
        {"result": "success", "ended_at": NOW - 10},
        NOW - 10,
        climb_fx,
    )
    rec = cst["items"][iid]
    assert rec.get("climb") and rec["climb"]["to"] == "claude/opus/high", rec
    assert handed and "claude/opus/high" in handed[0][1], handed

    # Persist the climbed lane state and verify the Claude lane starts opus at high (not sonnet from TEST_CHECK!).
    LD._write(_state_path(), {"codex_lane": cst})
    items = {iid: _item(effect=TEST_CHECK, provider="claude")}
    h = _Harness(binds=True)
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert len(h.claude_starts) == 1, (h.claude_starts, rd["items"])
    started = h.claude_starts[0]
    assert started["model"] == "opus", "expected climb model opus (not sonnet), got %r" % started
    assert started["effort"] == "high", "expected climb effort high, got %r" % started
    assert not h.whole_packets, h.whole_packets

    # Also verify a non-default effort (claude/opus/xhigh) is passed through verbatim when climbed.
    _fresh()
    iid_x = "RIMMANDRAKE_CLIMB_TEST_XHIGH"
    LD._write(_state_path(), {
        "codex_lane": {
            "items": {
                iid_x: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high", "claude/opus/xhigh"],
                    "climb": {"at": NOW - 30, "step": "effort", "to": "claude/opus/xhigh", "why": "check failed"},
                }
            }
        }
    })
    h_x = _Harness(binds=False)
    rd_x = LD.tick(_cfg(), True, fx=h_x.fx({iid_x: _item(effect=TEST_CHECK, provider="claude")}), now=NOW)
    assert len(h_x.claude_starts) == 1, (h_x.claude_starts, rd_x["items"])
    assert h_x.claude_starts[0]["model"] == "opus", h_x.claude_starts[0]
    assert h_x.claude_starts[0]["effort"] == "xhigh", h_x.claude_starts[0]


def tried_route_is_not_started_again():
    """A ticket with two tried routes never starts on either."""
    # Case 1: both claude/sonnet/high and claude/opus/high are in routes_tried; neither router-bound nor unbound starts them.
    for binds in (True, False):
        _fresh()
        iid = "RIMMANDRAKE_TRIED_TWO_ROUTES"
        LD._write(_state_path(), {
            "codex_lane": {
                "items": {
                    iid: {
                        "state": "whole_returned",
                        "routes_tried": ["claude/sonnet/high", "claude/opus/high"],
                    }
                }
            }
        })
        # Check with a test check (would pick sonnet/high) and a path check (would pick opus/high).
        for eff_check in (TEST_CHECK, PATH_CHECK):
            h = _Harness(binds=binds, gemini_room=False, codex_room=False)
            rd = LD.tick(_cfg(), True, fx=h.fx({iid: _item(effect=eff_check, provider="claude")}), now=NOW)
            assert h.claude_starts == [], (
                "binds=%s check=%s started a tried route: %r (row=%r)"
                % (binds, eff_check, h.claude_starts, rd["items"][iid]))
            assert h.whole_packets == [], h.whole_packets
            why = (rd["items"][iid].get("why") or "").lower()
            assert "tried" in why or "routes_tried" in why, rd["items"][iid]

    # Case 2: once a climbed route (claude/opus/high) IS started, a subsequent tick never starts it again.
    _fresh()
    iid2 = "RIMMANDRAKE_TRIED_AFTER_START"
    LD._write(_state_path(), {
        "codex_lane": {
            "items": {
                iid2: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high"],
                    "climb": {"at": NOW - 60, "step": "model", "to": "claude/opus/high", "why": "check failed"},
                }
            }
        }
    })
    h1 = _Harness(binds=True)
    rd1 = LD.tick(_cfg(), True, fx=h1.fx({iid2: _item(effect=TEST_CHECK, provider="claude")}), now=NOW)
    assert len(h1.claude_starts) == 1 and h1.claude_starts[0]["model"] == "opus", (h1.claude_starts, rd1["items"])
    unit1 = rd1["items"][iid2]["unit"]
    # Simulate run1 ended with LEFT OPEN so normal lane would want a 2nd run, but claude/opus/high is now tried!
    st = json.load(open(_state_path(), encoding="utf-8"))
    st["items"][iid2]["attempts"][-1]["next"] = "LEFT OPEN: still failing"
    LD._write(_state_path(), st)
    h2 = _Harness(binds=True)
    rd2 = LD.tick(
        _cfg(),
        True,
        fx=h2.fx({iid2: _item(effect=PATH_CHECK, provider="claude")},
                 runs={iid2: {"live": [], "ended": [unit1], "system": {}}}),
        now=NOW + 120,
    )
    assert h2.claude_starts == [], "restarted already-tried climb route: %r (row=%r)" % (h2.claude_starts, rd2["items"][iid2])


def closed_route_waits_with_reason():
    """The named account is at its line; the ticket waits, names the account, and never downgrades."""
    # Case 1: router.binds ON, named Claude account `steven` is at its 20% leave line while Gemini and Codex have room.
    _fresh()
    iid = "RIMMANDRAKE_CLIMB_CLOSED_ACCT"
    LD._write(_state_path(), {
        "codex_lane": {
            "items": {
                iid: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high"],
                    "climb": {"at": NOW - 60, "step": "model", "to": "claude/opus/high", "why": "check failed"},
                }
            }
        }
    })
    h = _Harness(binds=True, claude_left=20.0, claude_line=20.0, claude_gate=False,
                 gemini_room=True, codex_room=True, account_name="steven",
                 account_gate_res=(False, "NO: account steven is at its 20% line"))
    rd = LD.tick(_cfg(), True, fx=h.fx({iid: _item(effect=TEST_CHECK, provider="claude")}), now=NOW)
    assert h.claude_starts == [], "closed route launched Claude: %r" % h.claude_starts
    assert h.whole_packets == [], "closed route downgraded to Codex/Gemini: %r" % h.whole_packets
    row = rd["items"][iid]
    assert "steven" in (row.get("why") or ""), "wait must name the account steven: %r" % row
    assert row["decision"] in ("router_waits", "account_hold", "climb_waits"), row

    # Case 2: router.binds OFF, account gate refuses naming `steven`, and also machine over its load line.
    _fresh()
    LD._write(_state_path(), {
        "codex_lane": {
            "items": {
                iid: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/high"],
                    "climb": {"at": NOW - 60, "step": "model", "to": "claude/opus/high", "why": "check failed"},
                }
            }
        }
    })
    h_off = _Harness(binds=False, account_gate_res=(False, "NO: account steven is at its 20% line"))
    rd_off = LD.tick(_cfg(), True, fx=h_off.fx({iid: _item(effect=TEST_CHECK, provider="claude")}), now=NOW)
    assert h_off.claude_starts == [] and h_off.whole_packets == []
    assert "steven" in (rd_off["items"][iid].get("why") or ""), rd_off["items"][iid]
    assert rd_off["items"][iid]["decision"] == "account_hold", rd_off["items"][iid]

    # Case 3: machine over its load line -> waits with load reason, never downgrades.
    h_load = _Harness(binds=True, claude_load_open=False, gemini_room=True, codex_room=True, load_val=20.0)
    rd_load = LD.tick(_cfg(), True, fx=h_load.fx({iid: _item(effect=TEST_CHECK, provider="claude")}), now=NOW)
    assert h_load.claude_starts == [] and h_load.whole_packets == []
    assert "load" in (rd_load["items"][iid].get("why") or "").lower(), rd_load["items"][iid]


def no_climb_record_is_unchanged():
    """A plain ticket with no climb record starts as before (same model, no climb effort override)."""
    _fresh()
    iid_test = "RIMMANDRAKE_PLAIN_TEST_TICKET"
    iid_path = "RIMMANDRAKE_PLAIN_PATH_TICKET"
    h = _Harness(binds=False)
    items = {
        iid_test: _item(effect=TEST_CHECK, home="pipeline:plain_a", provider="claude"),
        iid_path: _item(effect=PATH_CHECK, home="pipeline:plain_b", provider="claude"),
    }
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    by_item = {s["item"]: s for s in h.claude_starts}
    assert set(by_item) == {iid_test, iid_path}, (by_item, rd["items"])
    assert by_item[iid_test]["model"] == "sonnet" and by_item[iid_test]["effort"] is None, by_item[iid_test]
    assert by_item[iid_path]["model"] == "opus" and by_item[iid_path]["effort"] is None, by_item[iid_path]

    # A second Work run after LEFT OPEN on a plain ticket still starts on the same model as before.
    unit = rd["items"][iid_test]["unit"]
    st = json.load(open(_state_path(), encoding="utf-8"))
    st["items"][iid_test]["attempts"][-1]["next"] = "LEFT OPEN: finish part 2"
    LD._write(_state_path(), st)
    shutil.rmtree(os.environ["RM_WORK_BUNDLE_DIR"], ignore_errors=True)
    os.makedirs(os.environ["RM_WORK_BUNDLE_DIR"], exist_ok=True)
    h2 = _Harness(binds=False)
    rd2 = LD.tick(
        _cfg(),
        True,
        fx=h2.fx({iid_test: _item(effect=TEST_CHECK, home="pipeline:plain_a", provider="claude")},
                 runs={iid_test: {"live": [], "ended": [unit], "system": {}}}),
        now=NOW + 120,
    )
    assert len(h2.claude_starts) == 1 and h2.claude_starts[0]["model"] == "sonnet", (h2.claude_starts, rd2["items"])


def repeat_refusal():
    """Failure repeat-refusal (tripped_us.md): the same refused input is not sent a third time."""
    _fresh()
    iid = "RIMMANDRAKE_REPEAT_REFUSAL_ITEM"
    LD._write(_state_path(), {
        "codex_lane": {
            "items": {
                iid: {
                    "state": "whole_returned",
                    "routes_tried": ["gemini/gemini-4-neon/high", "claude/opus/xhigh"],
                    "climb": {"at": NOW - 60, "step": "model", "to": "claude/opus/xhigh", "why": "check failed"},
                }
            }
        }
    })
    refusal = "REFUSED: --effort xhigh is rejected by policy; REPAIR: use an allowed effort"
    calls = []

    def always_refuse(item, model, cap, brief, seat, mod, **kw):
        calls.append((item, model, kw.get("effort")))
        return 2, refusal, None

    item_data = _item(effect=TEST_CHECK, provider="claude", events=3)
    h1 = _Harness(binds=False, launch_fn=always_refuse)
    LD.tick(_cfg(), True, fx=h1.fx({iid: item_data}), now=NOW)
    h2 = _Harness(binds=False, launch_fn=always_refuse)
    LD.tick(_cfg(), True, fx=h2.fx({iid: item_data}), now=NOW + 60)
    assert len(calls) == 2, "expected 2 attempts before repeat-refusal stops it, got %r" % calls

    # Third tick, even well past SYSTEM_WAIT_S (2 hours later!), with the EXACT SAME input -> NEVER sent a third time!
    h3 = _Harness(binds=False, launch_fn=always_refuse)
    rd3 = LD.tick(_cfg(), True, fx=h3.fx({iid: item_data}), now=NOW + 7200)
    assert len(calls) == 2, "same refused input was sent a third time! calls=%r row=%r" % (calls, rd3["items"][iid])
    assert rd3["items"][iid]["decision"] == "stopped", rd3["items"][iid]
    assert "REFUSED" in (rd3["items"][iid].get("why") or ""), rd3["items"][iid]

    # When the input changes (e.g. new ticket event / repair landed), retry IS allowed!
    h4 = _Harness(binds=False)
    rd4 = LD.tick(_cfg(), True, fx=h4.fx({iid: _item(effect=TEST_CHECK, provider="claude", events=4)}), now=NOW + 7300)
    assert len(h4.claude_starts) == 1, "changed input should be allowed to start again: %r" % rd4["items"][iid]


def reads_no_live_ledger():
    """The climb scenario's end record looks up its fake ticket in a ledger of the test's own, never in the checkout's
    ledger (a whole replay of the live ledger cost about 3 of this test's 4 seconds at each landing that runs it)."""
    import model as M

    real = os.path.realpath(M.REAL_LEDGER) + os.sep
    seen = []
    orig = M.ledger_files           # called on every read, before tick_scope's parse cache answers

    def spy(path=None):
        files = orig(path)
        seen.extend(f for f in files if os.path.realpath(f).startswith(real))
        return files

    M.ledger_files = spy
    try:
        gemini_failed_claude_takes_named_model()
    finally:
        M.ledger_files = orig
    assert not seen, "read %d file(s) of the live ledger, e.g. %s" % (len(seen), seen[:2])


def main():
    scenarios = (
        gemini_failed_claude_takes_named_model,
        tried_route_is_not_started_again,
        closed_route_waits_with_reason,
        no_climb_record_is_unchanged,
        repeat_refusal,
        reads_no_live_ledger,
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
    print("%d of %d climb-route acceptance scenarios passed" % (len(scenarios) - failed, len(scenarios)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
