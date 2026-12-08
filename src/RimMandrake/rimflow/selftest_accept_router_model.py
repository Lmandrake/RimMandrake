#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO
(design/specs/2026-12-07-one-decider/tickets.md).

Runs the real work_router.plan, list_dispatch.tick, codex_lane, gemini_lane,
effort and control_settings code against fake clocks, fake launchers, fake
machines and throwaway state folders/databases. Writes no live state.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_accept_router_model_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "work_bundles")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")

import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import effort as EF  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_dispatch as LD  # noqa: E402
import work_router as R  # noqa: E402

NOW = 1796712000.0
ARCH = R.ARCH
STEVE = R.STEVE
TEST_CHECK = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"
ACCEPT_CHECK = "cmd:python3 src/RimMandrake/rimflow/some_accept.py"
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


def _cfg():
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True, climb=True)
    c["hosts"] = {}
    c["claude_pause"] = {"on": False}
    c["max_live"] = 6
    c["bundle_hold_h"] = 0
    return c


def _snapshot(offers=(), *, bundles=None, claude_room=True, gemini_room=True, codex_room=True,
              reservations=None, work_desktop=False):
    def meter(left=80.0, state="MEASURED"):
        return dict(state=state, left=left, stale=False, periods=[], session={})

    arch = dict(
        live_account="steven",
        free_slots=4 if claude_room else 0,
        gate=claude_room,
        gate_why=None if claude_room else "NO: steven is at its line",
        load_open=True,
        gemini_account=GL.POOL if gemini_room else None,
        gemini_why=None if gemini_room else "Archmagi Gemini slots are full",
    )
    steve = dict(
        live_account="steven",
        free_slots=0,
        gate=claude_room,
        load_open=True,
        gemini_account=None,
        gemini_why="Gemini CLI or sign-in marker is missing",
    )
    machines = {ARCH: arch, STEVE: steve}
    if work_desktop:
        machines[GL.WORK_DESKTOP] = dict(
            live_account=None,
            free_slots=0,
            gate=False,
            load_open=True,
            gemini_account=GL.POOL,
            gemini_why=None,
        )
    snap = dict(
        schema=1,
        at=NOW,
        accounts={
            "codex": dict(meter(80.0 if codex_room else 10.0), provider="Codex", line=25.0),
            "steven": dict(meter(80.0 if claude_room else 10.0), provider="Claude", line=20.0),
            GL.POOL: dict(meter(85.0 if gemini_room else 0.0), provider="Gemini", line=60.0),
        },
        machines=machines,
        lanes={
            "Codex": {"slots": {"build": 4 if codex_room else 0, "review": 2}, "states": {}, "tickets": {}},
            "Claude": {"ready": len(offers or bundles or ()), "running": 0},
            "Outside reviewer": {"open": 0},
        },
        offers=list(offers),
        waits=[],
        runs=[],
        errors={},
        route_marks=[],
    )
    if bundles is not None:
        snap["bundles"] = bundles
    if reservations is not None:
        snap["reservations"] = reservations
    return snap


class _Harness:
    """Fake clock, fake launchers, fake machines and real work_router.plan (or custom plan rows)."""

    def __init__(self, *, binds=True, claude_room=True, gemini_room=True, codex_room=True,
                 reservations=None, custom_plan=None, work_desktop=False):
        self.binds = binds
        self.claude_room = claude_room
        self.gemini_room = gemini_room
        self.codex_room = codex_room
        self.reservations = reservations
        self.custom_plan = custom_plan
        self.work_desktop = work_desktop
        self.claude_starts = []
        self.whole_packets = []
        self.remote_packets = []
        self.plan_rows = []
        self.needs = []

    def fx(self, items):
        def router_plan(bundles):
            if self.custom_plan is not None:
                rows = list(self.custom_plan)
            else:
                snap = _snapshot(
                    bundles=bundles,
                    claude_room=self.claude_room,
                    gemini_room=self.gemini_room,
                    codex_room=self.codex_room,
                    reservations=self.reservations,
                    work_desktop=self.work_desktop,
                )
                rows = R.plan(snap)
            self.plan_rows.extend(rows)
            return {"rows": rows}

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.whole_packets.append(json.load(f))
            return 0, "ok", "rm-whole-%s" % iid

        def remote_launch(host, packet):
            self.remote_packets.append((host, dict(packet)))
            return 0, "the job folder reached the worker's queue", "rm-remote-%s" % packet["item"]

        def claude_launch(iid, model, cap, brief, seat, mod, **kw):
            rec = {"item": iid, "model": model, "cap": cap, "effort": kw.get("effort"),
                   "host": kw.get("host"), "env": kw.get("env") or {}, "brief": brief}
            self.claude_starts.append(rec)
            return 0, "DETACHED u-%s-%d" % (iid, len(self.claude_starts)), "u-%s-%d" % (iid, len(self.claude_starts))

        sys_map = {i: "item:" + i for i in items}
        facts = {
            "items": items,
            "runs": {},
            "other_live": 0,
            "systems": sys_map,
            "bundles_live": {},
            "join": {},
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
            "codex_advice": lambda: C_OK if self.codex_room else {"state": "LINE", "why": "Codex at leave line"},
            "codex_launch": lane_launch,
            "codex_alive": lambda unit: True,
            "codex_remote_launch": remote_launch,
            "codex_remote_read": lambda host, attempt: None,
            "patch_check": lambda path: (True, ""),
            "need": lambda text, now: self.needs.append(text),
            "gemini_first": lambda: False,
            "gemini_advice": lambda: G_OK if self.gemini_room else {"state": "LINE", "why": "Gemini at leave line"},
            "claude_for_mod_builds": lambda: False,
            "gemini_available": lambda: self.gemini_room,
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


def _lane_record(iid):
    st = LD.saved_status("state.json")
    return ((st.get("codex_lane") or {}).get("items") or {}).get(iid) or {}


# ---- acceptance scenarios --------------------------------------------------------------------------------------------

def same_model_as_pick_model_today():
    """For each case of the present pick_model tests, the plan row names the same model and its default effort from
    effort.py, and with router.binds on the Claude lane starts that model and effort."""
    cfg = _cfg()
    cases = (
        ("SELFTEST", TEST_CHECK, {}),
        ("ACCEPT", ACCEPT_CHECK, {}),
        ("PATH_CHECK", PATH_CHECK, {}),
        ("CMD_FALSE", "cmd:false", {}),
        ("NO_CHECK", None, {}),
        ("AFTER_GEMINI", TEST_CHECK, {"after_gemini": True}),
    )
    for iid, effect, extra in cases:
        expected_model = "opus" if extra.get("after_gemini") else LD.pick_model(cfg, effect)[0]
        expected_effort = EF.level(expected_model)
        offer = dict(item=iid, provider_order="claude", needs="offline", effect=effect, **extra)
        row, = R.plan(_snapshot(offers=[offer], gemini_room=False, codex_room=False))
        assert row["provider"] == "Claude", (iid, row)
        assert row.get("model") == expected_model, (iid, expected_model, row)
        assert row.get("effort") == expected_effort, (iid, expected_effort, row)

        if effect is not None:
            _fresh()
            h = _Harness(binds=True, gemini_room=False, codex_room=False)
            items = {iid: _item(effect=effect, provider="claude", **extra)}
            rd = LD.tick(cfg, True, fx=h.fx(items), now=NOW)
            assert rd["items"][iid]["decision"] == "launched", (iid, rd["items"][iid])
            (start,) = h.claude_starts
            assert start["model"] == expected_model, (iid, expected_model, start)
            assert start["effort"] == expected_effort, (iid, expected_effort, start)

    # With router.binds off, pick_model decides as today without reading the plan.
    _fresh()
    h_off = _Harness(binds=False, gemini_room=False, codex_room=False)
    items_off = {"OFF_S": _item(effect=TEST_CHECK), "OFF_O": _item(effect=PATH_CHECK)}
    rd_off = LD.tick(cfg, True, fx=h_off.fx(items_off), now=NOW)
    assert h_off.plan_rows == [], h_off.plan_rows
    by_id = {s["item"]: s for s in h_off.claude_starts}
    assert by_id["OFF_S"]["model"] == LD.pick_model(cfg, TEST_CHECK)[0], by_id
    assert by_id["OFF_O"]["model"] == LD.pick_model(cfg, PATH_CHECK)[0], by_id


def gemini_row_carries_model_and_effort():
    """A Gemini plan row names a model and an effort from effort.py, and the send uses both."""
    # Default Gemini route carries rung-1 model and effort from effort.py.
    def_offer = dict(item="GEM_DEF", provider_order="gemini", needs="offline", effect=TEST_CHECK)
    row_def, = R.plan(_snapshot(offers=[def_offer]))
    exp_m, exp_e = EF.route_start("gemini", 1)
    assert row_def["provider"] == "Gemini", row_def
    assert row_def.get("model") == exp_m and row_def.get("effort") == exp_e, row_def

    # Explicit Gemini model + xhigh effort from effort.py flows all the way through router_sends -> queue_routed -> job packet.
    xh_offer = dict(item="GEM_XH", provider_order="gemini", needs="offline",
                    model="gemini-4-neon", effort="xhigh", effect=TEST_CHECK)
    row_xh, = R.plan(_snapshot(offers=[xh_offer]))
    assert row_xh["provider"] == "Gemini", row_xh
    assert row_xh.get("model") == "gemini-4-neon-xhigh" and row_xh.get("effort") == "xhigh", row_xh

    _fresh()
    h = _Harness(binds=True, custom_plan=[row_xh])
    items = {"GEM_XH": _item(provider="gemini", effect=TEST_CHECK)}
    rd = LD.tick(_cfg(), True, fx=h.fx(items), now=NOW)
    assert rd["items"]["GEM_XH"]["decision"] == "router_sent", rd["items"]["GEM_XH"]
    assert h.claude_starts == [], h.claude_starts
    (pkt,) = h.whole_packets
    assert pkt["provider"] == "gemini", pkt
    assert pkt["model"] == "gemini-4-neon-xhigh", pkt
    assert pkt["effort"] == "xhigh", pkt
    rec = _lane_record("GEM_XH")
    assert rec["request"]["model"] == "gemini-4-neon-xhigh", rec
    assert rec["request"]["effort"] == "xhigh", rec

    # gemini_lane.run accepts model + effort and passes the resolved model to agy.
    with tempfile.TemporaryDirectory(prefix="gl_effort_") as work:
        seen_argv = []

        def fake_runner(argv, **kw):
            seen_argv.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, stdout="done\n", stderr="")

        res = GL.run(work, "do work", "gemini-4-neon", work, None,
                     effort="xhigh", runner=fake_runner, canary=lambda _c: {"ok": True})
        assert res["state"] == "whole_returned", res
        assert res["model"] == "gemini-4-neon-xhigh" and res.get("effort") == "xhigh", res
        assert seen_argv and "--model" in seen_argv[0], seen_argv
        assert seen_argv[0][seen_argv[0].index("--model") + 1] == "gemini-4-neon-xhigh", seen_argv


def art_goes_to_codex_only():
    """An art ticket gets a Codex route, or waits for Codex, reading the reservation with its evidence from the control
    store. No other provider takes it. Audio jobs go to Gemini only."""
    # Real temporary control store migration proves router.reservations lives in control.db with evidence + date.
    with tempfile.TemporaryDirectory(prefix="res_db_") as tmp:
        db = Path(tmp) / "control.db"
        C.init(p=db)
        CS.migrate("router-reservations", p=db)
        stored = CS.setting("router.reservations", p=db)
        by_job = {r["job"]: r for r in stored}
        assert "graphics" in by_job and by_job["graphics"]["provider"] == "codex", stored
        assert by_job["graphics"].get("evidence") and by_job["graphics"].get("date"), by_job["graphics"]
        assert "audio" in by_job and by_job["audio"]["provider"] == "gemini", stored
        assert by_job["audio"].get("evidence") and by_job["audio"].get("date"), by_job["audio"]

        # 1. With Codex open: art ticket routes to Codex with Codex model + effort, and bound lane sends to Codex.
        art_offers = [
            dict(item="ART_PIC", picture=True, needs="offline", effect=PATH_CHECK),
            dict(item="ART_HOME", home="game:art-canon", needs="offline", effect=TEST_CHECK),
            dict(item="ART_FLAG", art=True, needs="offline", effect=TEST_CHECK),
        ]
        rows = R.plan(_snapshot(offers=art_offers, codex_room=True, claude_room=True, gemini_room=True,
                                reservations=stored))
        cx_m, cx_e = EF.route_start("codex", 1)
        for r in rows:
            assert r["provider"] == "Codex", r
            assert r.get("model") == cx_m and r.get("effort") == cx_e, r

        _fresh()
        h_open = _Harness(binds=True, codex_room=True, claude_room=True, gemini_room=True, reservations=stored)
        items = {"ART_PIC": _item(title="Generate a sprite for Jawa", product="sprite",
                                  home="game:art-canon", effect=PATH_CHECK)}
        rd = LD.tick(_cfg(), True, fx=h_open.fx(items), now=NOW)
        assert rd["items"]["ART_PIC"]["decision"] == "router_sent", rd["items"]["ART_PIC"]
        assert h_open.claude_starts == [], h_open.claude_starts
        (pkt,) = h_open.whole_packets
        assert pkt["provider"] == "codex" and pkt["model"] == cx_m and pkt["effort"] == cx_e, pkt

        # 2. With Codex closed and BOTH Claude and Gemini wide open: art waits for Codex and prints the reservation.
        rows_closed = R.plan(_snapshot(offers=art_offers, codex_room=False, claude_room=True, gemini_room=True,
                                       reservations=stored))
        for r in rows_closed:
            assert r["provider"] is None, r
            assert "graphics" in r["why"].lower() and "codex" in r["why"].lower(), r
            assert by_job["graphics"]["evidence"] in r["why"], r

        _fresh()
        h_closed = _Harness(binds=True, codex_room=False, claude_room=True, gemini_room=True, reservations=stored)
        rd_closed = LD.tick(_cfg(), True, fx=h_closed.fx(items), now=NOW)
        assert rd_closed["items"]["ART_PIC"]["decision"] == "router_waits", rd_closed["items"]["ART_PIC"]
        assert h_closed.claude_starts == [] and h_closed.whole_packets == [], (
            h_closed.claude_starts, h_closed.whole_packets)

        # 3. Conflicting order on an art ticket (ordered to Claude) is refused and prints the reservation.
        bad_order = dict(item="ART_CLAUDE", picture=True, provider_order="claude", needs="offline", effect=PATH_CHECK)
        r_bad, = R.plan(_snapshot(offers=[bad_order], codex_room=True, claude_room=True, reservations=stored))
        assert r_bad["provider"] is None, r_bad
        assert "graphics" in r_bad["why"].lower() and by_job["graphics"]["evidence"] in r_bad["why"], r_bad

        # 4. Audio job routes to Gemini only, or waits for Gemini with audio reservation evidence.
        audio_offer = dict(item="AUDIO_EVAL", audio=True, needs="offline", effect=PATH_CHECK)
        r_aud, = R.plan(_snapshot(offers=[audio_offer], codex_room=True, claude_room=True, gemini_room=True,
                                  reservations=stored))
        gm_m, gm_e = EF.route_start("gemini", 1)
        assert r_aud["provider"] == "Gemini" and r_aud.get("model") == gm_m and r_aud.get("effort") == gm_e, r_aud
        r_aud_w, = R.plan(_snapshot(offers=[audio_offer], codex_room=True, claude_room=True, gemini_room=False,
                                    reservations=stored))
        assert r_aud_w["provider"] is None, r_aud_w
        assert "audio" in r_aud_w["why"].lower() and by_job["audio"]["evidence"] in r_aud_w["why"], r_aud_w


def unknown_model_starts_nothing():
    """A row or offer with an unknown model name is skipped, prints valid names from effort.py, and starts nothing."""
    # 1. work_router.plan skips offers naming a model unknown to effort.py and prints valid names.
    for iid, prov_ord, bad_model in (
        ("BAD_CLAUDE", "claude", "haiku-imaginary-9"),
        ("BAD_GEMINI", "gemini", "gemini-99-bogus"),
        ("BAD_CODEX", "codex", "gpt-99-magic"),
        ("BAD_ANY", None, "mystery-model-404"),
    ):
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            row, = R.plan(_snapshot(offers=[dict(item=iid, provider_order=prov_ord, model=bad_model, needs="offline")]))
        assert row["provider"] is None and row.get("model") is None and row.get("effort") is None, (iid, row)
        valid_expected = EF.known_models(prov_ord)
        assert valid_expected, prov_ord
        for name in valid_expected:
            assert name in row["why"], (iid, name, row["why"])

    # 2. list_dispatch.tick refuses a plan row naming an unknown model (Claude, Gemini, or Codex), prints valid names,
    #    and starts nothing.
    for iid, prov, bad_model in (
        ("ROW_BAD_C", "Claude", "claude-fake-99"),
        ("ROW_BAD_G", "Gemini", "gemini-fake-99"),
        ("ROW_BAD_X", "Codex", "gpt-fake-99"),
    ):
        _fresh()
        bad_row = {"item": iid, "machine": ARCH, "provider": prov,
                   "account": {"Claude": "steven", "Gemini": GL.POOL, "Codex": "codex"}[prov],
                   "model": bad_model, "effort": "high", "why": "planted unknown model"}
        h = _Harness(binds=True, custom_plan=[bad_row])
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            rd = LD.tick(_cfg(), True, fx=h.fx({iid: _item(effect=PATH_CHECK)}), now=NOW)
        assert rd["items"][iid]["decision"] == "router_waits", (iid, rd["items"][iid])
        assert h.claude_starts == [] and h.whole_packets == [] and h.remote_packets == [], (
            iid, h.claude_starts, h.whole_packets, h.remote_packets)
        combined = rd["items"][iid]["why"] + "\n" + err_buf.getvalue()
        for name in EF.known_models(prov.lower()):
            assert name in combined, (iid, name, combined)

    # Stays green: a known model from effort.py starts cleanly.
    _fresh()
    good_row = {"item": "ROW_GOOD", "machine": ARCH, "provider": "Claude", "account": "steven",
                "model": "sonnet", "effort": "high", "why": "known model"}
    h_ok = _Harness(binds=True, custom_plan=[good_row])
    rd_ok = LD.tick(_cfg(), True, fx=h_ok.fx({"ROW_GOOD": _item(effect=TEST_CHECK)}), now=NOW)
    assert rd_ok["items"]["ROW_GOOD"]["decision"] == "launched", rd_ok["items"]["ROW_GOOD"]
    assert h_ok.claude_starts[0]["model"] == "sonnet" and h_ok.claude_starts[0]["effort"] == "high", h_ok.claude_starts


def codex_send_uses_named_model_and_effort():
    _fresh()
    iid = "CODEX_NAMED_ROUTE"
    model, effort = "gpt-6.2-sol", "xhigh"
    row = dict(item=iid, machine=ARCH, provider="Codex", account="codex",
               model=model, effort=effort, why="named Codex route")
    h = _Harness(binds=True, custom_plan=[row])
    rd = LD.tick(_cfg(), True, fx=h.fx({iid: _item(provider="codex", effect=PATH_CHECK)}), now=NOW)
    assert rd["items"][iid]["decision"] == "router_sent", rd["items"][iid]
    (pkt,) = h.whole_packets
    assert (pkt["provider"], pkt["model"], pkt["effort"]) == ("codex", model, effort), pkt


def order_router():
    """Failure order-router (tripped_us.md / router_sim_cases.json): a ticket ordered to Codex is never started by a
    Claude starter, whether Codex is open or closed, bound or unbound, or even if a plan row misroutes it."""
    cases = json.loads(Path(HERE, "router_sim_cases.json").read_text(encoding="utf-8"))
    case = next(c for c in cases if c["id"] == "order-router")
    filed = next(e[2] for e in case["events"] if e[1] == "file")
    assert filed["provider"] == "codex", filed
    iid = "ORDER_ROUTER_CHECK"

    # 1. Bound with Codex open: routes to Codex with Codex model + effort, never Claude.
    _fresh()
    h = _Harness(binds=True, codex_room=True, claude_room=True, gemini_room=True)
    rd = LD.tick(_cfg(), True, fx=h.fx({iid: _item(provider="codex", effect=PATH_CHECK)}), now=NOW)
    assert h.claude_starts == [], h.claude_starts
    assert rd["items"][iid]["decision"] == "router_sent", rd["items"][iid]
    (pkt,) = h.whole_packets
    cx_m, cx_e = EF.route_start("codex", 1)
    assert pkt["provider"] == "codex" and pkt["model"] == cx_m and pkt["effort"] == cx_e, pkt

    # 2. Bound with Codex closed and Claude wide open: waits for Codex, never starts Claude.
    _fresh()
    h_closed = _Harness(binds=True, codex_room=False, claude_room=True, gemini_room=True)
    rd_closed = LD.tick(_cfg(), True, fx=h_closed.fx({iid: _item(provider="codex", effect=PATH_CHECK)}), now=NOW)
    assert h_closed.claude_starts == [] and h_closed.whole_packets == [], (
        h_closed.claude_starts, h_closed.whole_packets)
    assert rd_closed["items"][iid]["decision"] == "router_waits", rd_closed["items"][iid]

    # 3. Defensive: even if a bad plan row gives a Codex-ordered ticket to Claude, Claude starter refuses it.
    _fresh()
    bad_plan = [{"item": iid, "machine": ARCH, "provider": "Claude", "account": "steven",
                 "model": "opus", "effort": "high", "why": "misrouted to Claude"}]
    h_bad = _Harness(binds=True, custom_plan=bad_plan)
    rd_bad = LD.tick(_cfg(), True, fx=h_bad.fx({iid: _item(provider="codex", effect=PATH_CHECK)}), now=NOW)
    assert h_bad.claude_starts == [], h_bad.claude_starts
    assert rd_bad["items"][iid]["decision"] == "ordered", rd_bad["items"][iid]


def main():
    scenarios = (
        same_model_as_pick_model_today,
        gemini_row_carries_model_and_effort,
        art_goes_to_codex_only,
        unknown_model_starts_nothing,
        order_router,
        codex_send_uses_named_model_and_effort,
    )
    failed = []
    for fn in scenarios:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}")
            failed.append(fn.__name__)
    if failed:
        print(f"FAILED {len(failed)}/{len(scenarios)} acceptance scenarios: {', '.join(failed)}")
        return 1
    print(f"{len(scenarios)} of {len(scenarios)} router-model acceptance scenarios passed")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
