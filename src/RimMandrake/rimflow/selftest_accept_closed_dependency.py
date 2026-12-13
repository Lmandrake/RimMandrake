#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM.

Spec: design/specs/2026-12-07-one-decider/tickets.md (section RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM).
Boundary: design/specs/2026-12-07-one-decider/closed_dependency_boundary.md.

Runs the real cli.py, list_dispatch.py, start_check.py, handoff_record.py, model.py and priority.py code against fakes
(fake clock, fake launcher/runner, temporary ledger, temporary hand-off journal, temporary lane state folder and
temporary control store) on all five scenarios of the section. Never touches live state.
"""
import atexit
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"
_TMP = tempfile.mkdtemp(prefix="rm-accept-closed-dep-")
atexit.register(lambda: shutil.rmtree(_TMP, ignore_errors=True))

os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "state")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "ld")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(_TMP, "wb")
os.environ["RM_RED_DISPATCH_DIR"] = os.path.join(_TMP, "rd")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_TMP, "voids.jsonl")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.log")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
os.environ["RM_REFUSAL_DIR"] = os.path.join(_TMP, "refusal")
os.getloadavg = lambda: (0.5, 0.5, 0.5)

import control as C  # noqa: E402
import handoff_record as HR  # noqa: E402
import list_dispatch as LD  # noqa: E402
import model as LM  # noqa: E402
import start_check as SC  # noqa: E402
import time_budget  # noqa: E402

T0 = 1796700000.0
BASE_CFG = {
    "enabled": True,
    "max_live": 4,
    "load_line": 20.0,
    "load_per_run": 1.0,
    "machine_load_per_core": 2.0,
    "max_runs_per_item": 2,
    "max_never_started": 2,
    "max_chain_depth": 2,
    "chain_take": False,
    "load_lag_s": 0,
    "bundle_min_age_s": 0,
    "seat": "BENCH",
    "model": "sonnet",
    "sonnet_cap_usd": 1.0,
    "opus_cap_usd": 3.0,
    "hosts": {},
    "code_review_pause": {"on": False, "reason": ""},
    "game_work_pause": {"on": False, "reason": ""},
    "claude_pause": {"on": False, "reason": ""},
    "codex_lane": {"enabled": False, "whole_first": False, "climb": False},
    "shape_from": "2026-11-23T08:00:00Z",
    "onboard_classes": {"pipeline": "on"},
}


class Env:
    """Isolated temporary ledger, control store, hand-off journal and lane state for one scenario."""

    def __init__(self, name):
        self.root = Path(_TMP) / name
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)
        self.ledger = str(self.root / "ledger" / "events.jsonl")
        self.items_dir = str(self.root / "items")
        os.makedirs(os.path.join(self.items_dir, "closed"), exist_ok=True)
        os.makedirs(os.path.dirname(self.ledger), exist_ok=True)
        self.db = str(self.root / "control.db")
        self.state_dir = str(self.root / "state")
        self.ld_dir = str(self.root / "ld")
        self.wb_dir = str(self.root / "wb")
        self.journal = str(self.root / "handoffs.jsonl")
        self.log = str(self.root / "conductor.log")
        self.cfg_path = str(self.root / "list_dispatch.json")
        os.makedirs(self.state_dir, exist_ok=True)
        os.makedirs(self.ld_dir, exist_ok=True)
        os.makedirs(self.wb_dir, exist_ok=True)
        with open(self.cfg_path, "w", encoding="utf-8") as f:
            json.dump(BASE_CFG, f)
        self.activate()
        C.init(self.db)

    def activate(self):
        os.environ["RIMFLOW_LEDGER"] = self.ledger
        os.environ["RIMFLOW_ITEMS"] = self.items_dir
        os.environ["RM_CONTROL_DB"] = self.db
        os.environ["RM_DISPATCHER_STATE"] = self.state_dir
        os.environ["RM_LIST_DISPATCH_DIR"] = self.ld_dir
        os.environ["RM_WORK_BUNDLE_DIR"] = self.wb_dir
        os.environ["RM_HANDOFF_JOURNAL"] = self.journal
        os.environ["RM_CONDUCTOR_LOG"] = self.log
        os.environ["RM_LIST_DISPATCH_CFG"] = self.cfg_path
        LM.EVENTS = self.ledger
        LM.ITEMS = self.items_dir
        LM.CLOSED = os.path.join(self.items_dir, "closed")
        for mod_name in ("model", "rimflow.model"):
            m = sys.modules.get(mod_name)
            if m is not None:
                m.EVENTS = self.ledger
                m.ITEMS = self.items_dir
                m.CLOSED = os.path.join(self.items_dir, "closed")

    def cli(self, *args, seat="BENCH", unit=None):
        env = {k: v for k, v in os.environ.items()
               if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RM_ROLE_UNIT",
                            "RIMFLOW_GITINDEX", "CLAUDE_CODE_SESSION_ID")}
        env.update(
            RIMFLOW_LEDGER=self.ledger,
            RIMFLOW_ITEMS=self.items_dir,
            RIMFLOW_SEAT=seat,
            AGENT_SEAT=seat,
            RM_CONTROL_DB=self.db,
            RM_HANDOFF_JOURNAL=self.journal,
            RM_CONDUCTOR_LOG=self.log,
            RM_UNDER_SELFTEST="1",
        )
        if unit:
            env["RM_ROLE_UNIT"] = unit
        r = subprocess.run(
            [sys.executable, os.path.join(HERE, "cli.py"), *args, "--why", "accept test"],
            cwd=REPO,
            env=env,
            capture_output=True,
            text=True,
            timeout=time_budget.CALL_S,
        )
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args, **kw):
        rc, out = self.cli(*args, **kw)
        assert rc == 0, "cli %s -> %d:\n%s" % (" ".join(args), rc, out[-1200:])
        return out

    def append_raw(self, ev):
        """Append one ledger event directly to the temp BENCH shard (e.g. to plant legacy blocks or timestamps)."""
        self.activate()
        shard = LM.shard_path(ev.get("seat") or "BENCH", self.ledger)
        os.makedirs(os.path.dirname(shard), exist_ok=True)
        with open(shard, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, sort_keys=True) + "\n")

    def world(self):
        self.activate()
        return LM.replay(LM.read())

    def events_of(self, iid):
        self.activate()
        return [ev for ev in LM.read() if ev.get("id") == iid]

    def notes_of(self, iid):
        return [ev.get("text") or "" for ev in self.events_of(iid) if ev.get("event") == "note"]

    def run_tick(self, *, apply=True, now=T0, launches=None, check_verdict="fails", account_open=True):
        """Run real list_dispatch.gather + tick against this temp ledger, mocking only launch/check/external host IO."""
        self.activate()
        launched = [] if launches is None else launches

        def fake_run_many(checks, root, world=None, write=False):
            return {c: (check_verdict, "fake check " + check_verdict) for c in checks}, {"ran": len(checks)}

        def fake_launch(iid, model_name, cap, brief, seat, mod, **kw):
            unit = "rm-fake-%s-%d" % (iid.lower()[:20], len(launched) + 1)
            launched.append({"item": iid, "model": model_name, "unit": unit, "brief": brief})
            return 0, "DETACHED " + unit, unit

        def gather_fx(st):
            return LD.gather(st, now=now, root=REPO, load_lag_s=0, keep=False, run_many=fake_run_many)

        fx = {
            "facts": gather_fx,
            "account": lambda: (True, "") if account_open else (False, "account at line"),
            "launch": fake_launch,
            "need": lambda *a, **k: None,
            "close": lambda *a, **k: (0, ""),
            "effect": lambda *a, **k: (0, ""),
            "reap_chore": lambda st, n, f: [],
            "bundle_waits": lambda *a, **k: None,
        }
        with patch.object(LD, "old_step", lambda *a, **k: {}):
            with patch.object(LD, "_paused", lambda n=None: None):
                with patch.object(LD, "_pool", lambda: None):
                    with patch.object(LD, "_off", lambda iid, mod, work=None, **k: (None, None)):
                        with patch.object(LD, "held_work", lambda *a, **k: None):
                            return LD.tick(dict(BASE_CFG), apply=apply, fx=fx, now=now)

    def status_text(self):
        self.activate()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = LD.main(["status"])
        assert rc == 0, "list_dispatch status exited %d:\n%s" % (rc, buf.getvalue())
        return buf.getvalue()


def closed_dependency():
    """Scenario 1: a ticket blocked on a closed item is unblocked with one note and ready on the next pass."""
    env = Env("closed_dependency")
    parent = "RIMMANDRAKE_DEP_PARENT_ONE"
    child = "RIMMANDRAKE_DEP_CHILD_ONE"
    env.ok("file", parent, "--for", "BENCH", "--title", "Parent ticket",
           "--independent", "root of chain")
    env.ok("file", child, "--for", "BENCH", "--title", "Child ticket",
           "--effect", "cmd:false", "--blocked-on", parent)
    # Close parent
    env.ok("close", parent, "--no-code", "parent finished in accept test")

    # Before the pass, child is still blocked on the ledger.
    assert env.world().items[child].blocked is True, "child should still be blocked before lane pass"

    # Dry pass writes nothing.
    rd_dry = env.run_tick(apply=False, now=T0)
    assert env.world().items[child].blocked is True, "dry pass must not unblock child on the ledger"
    assert child in (rd_dry.get("blocks") or {}).get("would_unblock", []), rd_dry.get("blocks")

    # Pass 1 (applied, account closed so no launch yet): clears the block on the ledger with one note naming parent.
    launches_1 = []
    rd1 = env.run_tick(apply=True, now=T0 + 60, launches=launches_1, account_open=False)
    assert child in (rd1.get("blocks") or {}).get("unblocked", []), rd1.get("blocks")
    it_after = env.world().items[child]
    assert it_after.blocked is False, "child must be unblocked on the ledger after pass 1"
    assert it_after.blocked_on is None, "blocked_on must be cleared on the ledger"
    notes1 = env.notes_of(child)
    assert len(notes1) == 1 and parent in notes1[0], f"expected one note naming {parent}, got {notes1}"

    # Pass 2 (account open): child is already unblocked on the ledger, no second unblock or note is written, and child is ready.
    rd2 = env.run_tick(apply=False, now=T0 + 120, account_open=True)
    assert not (rd2.get("blocks") or {}).get("would_unblock"), rd2.get("blocks")
    assert len(env.notes_of(child)) == 1, "pass 2 must not write a duplicate note"
    assert rd2["items"][child]["decision"] == "would_launch", f"expected child ready on next pass, got {rd2['items'][child]}"


def block_until_validated_is_respected():
    """Scenario 2: a block that asks for `validated` stays while the item is only `built`, then clears at `validated`."""
    env = Env("block_until_validated_is_respected")
    parent = "RIMMANDRAKE_LEVEL_PARENT_ONE"
    child = "RIMMANDRAKE_LEVEL_CHILD_ONE"
    env.ok("file", parent, "--for", "BENCH", "--title", "Parent with live validation",
           "--independent", "root")
    env.ok("file", child, "--for", "BENCH", "--title", "Child waiting for validated",
           "--effect", "cmd:false", "--blocked-on", parent, "--block-until", "validated")

    # Move parent to `built` with two owed live criteria so passing one moves it to `validated` (not yet `done`).
    env.ok("claim", parent)
    env.append_raw({
        "seat": "BENCH", "event": "implemented", "id": parent, "sha": "0123456789ab", "needs": "bridge",
        "ts": "2027-01-01T10:00:00Z", "tsn": 100,
        "criteria": [
            {"id": "C1", "level": "L1", "text": "first live check"},
            {"id": "C2", "level": "L2", "text": "second live check"},
        ],
    })
    assert env.world().items[parent].state == "built", env.world().items[parent].state

    # Pass while parent is only `built`: child MUST stay blocked, no unblock, no note, no launch.
    launches_built = []
    rd_built = env.run_tick(apply=True, now=T0, launches=launches_built)
    assert env.world().items[child].blocked is True, "block --until validated must hold while parent is built"
    assert env.notes_of(child) == [], f"unexpected note while parent only built: {env.notes_of(child)}"
    assert not any(x["item"] == child for x in launches_built), f"child must not launch while parent is only built: {launches_built}"
    assert rd_built["items"][child]["decision"] == "waits_on", rd_built["items"][child]

    # Pass criterion C1 -> parent enters `validated`.
    env.append_raw({
        "seat": "BENCH", "event": "verify", "id": parent, "result": "pass", "config": "min-13",
        "level": "L1", "criterion": "C1", "sha": "0123456789ab",
        "ts": "2027-01-01T11:00:00Z", "tsn": 200,
    })
    assert env.world().items[parent].state == "validated", env.world().items[parent].state

    # Next pass: parent reached `validated`, so child IS unblocked with one note naming parent.
    rd_val = env.run_tick(apply=True, now=T0 + 60)
    assert child in (rd_val.get("blocks") or {}).get("unblocked", []), rd_val.get("blocks")
    assert env.world().items[child].blocked is False, "child must clear once parent reaches validated"
    notes = env.notes_of(child)
    assert len(notes) == 1 and parent in notes[0], notes


def dropped_dependency_goes_to_conductor():
    """Scenario 3: a ticket blocked on a dropped item writes one hand-off record to Conductor and stays blocked."""
    env = Env("dropped_dependency_goes_to_conductor")
    dead = "RIMMANDRAKE_DROPPED_PARENT_ONE"
    waiter = "RIMMANDRAKE_WAITING_ON_DROPPED_ONE"
    env.ok("file", dead, "--for", "BENCH", "--title", "Dead predecessor", "--independent", "root")
    env.ok("drop", dead, "--reason", "superseded by reality")
    # Block waiter on the dropped item (cli records with warning; shows as confirm).
    env.ok("file", waiter, "--for", "BENCH", "--title", "Dependent of dead item",
           "--effect", "cmd:false", "--blocked-on", dead)

    assert env.world().items[dead].state == "dropped"
    assert env.world().items[waiter].blocked is True

    # Pass 1: writes ONE hand-off record to Conductor; waiter stays blocked and does not launch.
    launches_1 = []
    rd1 = env.run_tick(apply=True, now=T0, launches=launches_1)
    assert env.world().items[waiter].blocked is True, "ticket blocked on dropped item must stay blocked"
    assert env.notes_of(waiter) == [], "dropped dependency must not be unblocked/noted as closed"
    assert not any(x["item"] == waiter for x in launches_1), f"ticket blocked on dropped item must not launch: {launches_1}"
    assert rd1["items"][waiter]["decision"] == "blocked", rd1["items"][waiter]

    recs1 = list(HR.state(HR.read_events(env.journal)).values())
    dropped_recs = [r for r in recs1 if r.get("ticket") == waiter and r.get("kind") == "blocked on a dropped item"]
    assert len(dropped_recs) == 1, f"expected 1 hand-off record for {waiter}, got {recs1}"
    rec = dropped_recs[0]
    assert rec["to"] == "Conductor", rec
    assert rec["route_row"] == "dropped-dependency", rec
    assert dead in (rec.get("next_act") or "") or dead in (rec.get("evidence") or ""), rec
    assert "dead" in (rec.get("next_act") or "").lower(), rec

    # Pass 2: no duplicate hand-off record, waiter still stays blocked.
    env.run_tick(apply=True, now=T0 + 600)
    recs2 = [r for r in HR.state(HR.read_events(env.journal)).values()
             if r.get("ticket") == waiter and r.get("kind") == "blocked on a dropped item"]
    assert len(recs2) == 1, f"second pass must not create a second record: {recs2}"
    assert recs2[0]["repeats"] == 0, f"second pass should not repeat already-told dropped block: {recs2[0]}"
    assert env.world().items[waiter].blocked is True


def lost_next_step():
    """Scenario 4: a waiting ticket with no end event is listed on status with 'no end event' and its age;
    nothing is filed or refused for it. A valid wait with an end event is not listed."""
    env = Env("lost_next_step")
    endless_block = "RIMMANDRAKE_ENDLESS_BLOCK_NO_EVENT"
    bad_wait = "RIMMANDRAKE_WAIT_UNREADABLE_DATE"
    valid_wait = "RIMMANDRAKE_VALID_FUTURE_WAIT_ONE"
    chain_stuck = "RIMMANDRAKE_CHAIN_LIMIT_STUCK_ONE"

    block_ts = "2026-12-06T00:00:00Z"  # 36 hours before check_now
    check_now = LM.epoch("2026-12-07T12:00:00Z")
    future_date = "2026-12-20T08:00:00Z"

    # Legacy block with no kind and no --on (41 of these exist on the live ledger).
    env.append_raw({"seat": "BENCH", "event": "file", "id": endless_block, "for": "BENCH",
                    "title": "Legacy block with no lift event", "kind": "task", "needs": "offline",
                    "ts": "2026-12-05T00:00:00Z", "tsn": 1})
    env.append_raw({"seat": "BENCH", "event": "block", "id": endless_block,
                    "reason": "old prose block with no end", "ts": block_ts, "tsn": 2})

    # Wait with unreadable date.
    env.append_raw({"seat": "BENCH", "event": "file", "id": bad_wait, "for": "BENCH",
                    "title": "Wait with unreadable date", "kind": "task", "needs": "offline",
                    "effect": "cmd:false", "ts": "2026-12-05T00:00:00Z", "tsn": 3})
    env.append_raw({"seat": "BENCH", "event": "wait", "id": bad_wait, "until": "someday",
                    "reason": "no date", "ts": block_ts, "tsn": 4})

    # Valid future wait (MUST NOT be listed as no end event).
    env.append_raw({"seat": "BENCH", "event": "file", "id": valid_wait, "for": "BENCH",
                    "title": "Valid dated wait", "kind": "task", "needs": "offline",
                    "effect": "cmd:false", "ts": "2026-12-05T00:00:00Z", "tsn": 5})
    env.append_raw({"seat": "BENCH", "event": "wait", "id": valid_wait, "until": future_date,
                    "reason": "waiting for reset", "ts": block_ts, "tsn": 6})

    # Chain-stop ticket (the original lost-next-step failure: 4 chain-limit tickets with no next step).
    chain_root = "RIMMANDRAKE_CHAIN_LIMIT_ROOT_ONE"
    env.append_raw({"seat": "BENCH", "event": "file", "id": chain_root, "for": "BENCH",
                    "title": "Root of chain limit", "kind": "task", "needs": "offline",
                    "ts": "2026-12-05T00:00:00Z", "tsn": 7})
    env.append_raw({"seat": "BENCH", "event": "close", "id": chain_root, "sha": "0123456789ab",
                    "noCode": "finished root", "reason": "done", "ts": "2026-12-05T12:00:00Z", "tsn": 8})
    env.append_raw({"seat": "BENCH", "event": "file", "id": chain_stuck, "for": "BENCH",
                    "title": "Stuck at chain limit", "kind": "task", "needs": "offline",
                    "effect": "cmd:false", "caused_by": chain_root, "role_unit": "rm-fake-root-2",
                    "ts": "2026-12-05T13:00:00Z", "tsn": 9})

    # Seed kind_since for chain_stuck at 35 hours before check_now and a depth>=2 parent chain in lane state.
    with open(os.path.join(env.ld_dir, "state.json"), "w", encoding="utf-8") as f:
        json.dump({
            "items": {
                chain_root: {
                    "attempts": [
                        {"unit": "rm-fake-root-1", "at": check_now - 40 * 3600},
                        {"unit": "rm-fake-root-2", "at": check_now - 36 * 3600},
                    ]
                }
            },
            "kind_since": {
                chain_stuck: ["chain_stop", check_now - 35 * 3600],
            },
        }, f)

    before_ids = set(env.world().items)
    launches = []
    rd = env.run_tick(apply=True, now=check_now, launches=launches)

    # Check nothing was filed or refused on the ledger, and chain_stuck was not launched.
    assert set(env.world().items) == before_ids, "pass must file nothing for waits with no end event"
    assert not any(x["item"] == chain_stuck for x in launches), f"chain_stuck must not launch: {launches}"
    assert rd["items"][chain_stuck]["decision"] == "chain_stop", rd["items"][chain_stuck]

    no_end = {e["item"]: e for e in (rd.get("no_end_waits") or [])}
    assert endless_block in no_end, f"{endless_block} missing from no_end_waits: {no_end}"
    assert bad_wait in no_end, f"{bad_wait} missing from no_end_waits: {no_end}"
    assert chain_stuck in no_end, f"{chain_stuck} missing from no_end_waits: {no_end}"
    assert valid_wait not in no_end, f"valid future wait {valid_wait} must not be in no_end_waits: {no_end}"
    assert abs(no_end[endless_block]["age_s"] - 36 * 3600) < 5, no_end[endless_block]
    assert "36.0h" in no_end[endless_block]["age"], no_end[endless_block]
    assert abs(no_end[chain_stuck]["age_s"] - 35 * 3600) < 5, no_end[chain_stuck]
    assert "35.0h" in no_end[chain_stuck]["age"], no_end[chain_stuck]

    # Status output prints "no end event" and the age for each such ticket, and NOT for valid_wait.
    status_out = env.status_text()
    assert "no end event" in status_out, f"'no end event' missing from status:\n{status_out}"
    endless_lines = [ln for ln in status_out.splitlines() if endless_block in ln and "no end event" in ln]
    assert endless_lines and "36.0h" in endless_lines[0], f"expected age on status line:\n{status_out}"
    bad_lines = [ln for ln in status_out.splitlines() if bad_wait in ln and "no end event" in ln]
    assert bad_lines and "36.0h" in bad_lines[0], f"expected bad_wait age on status line:\n{status_out}"
    chain_lines = [ln for ln in status_out.splitlines() if chain_stuck in ln and "no end event" in ln]
    assert chain_lines and "35.0h" in chain_lines[0], f"expected chain_stuck age on status line:\n{status_out}"
    assert not any(valid_wait in ln and "no end event" in ln for ln in status_out.splitlines()), status_out


def premature_dependent():
    """Scenario 5: a ticket filed with its block is never taken before the block is read; once predecessor closes,
    the pass clears the block and the next pass sees it ready."""
    env = Env("premature_dependent")
    parent = "RIMMANDRAKE_PREM_PARENT_ONE"
    child = "RIMMANDRAKE_PREM_CHILD_ONE"
    env.ok("file", parent, "--for", "BENCH", "--title", "First step",
           "--effect", "cmd:false", "--independent", "first step")
    env.ok("file", child, "--for", "BENCH", "--title", "Second step after first",
           "--effect", "cmd:false", "--blocked-on", parent)

    # Immediately after filing: both file and block are on disk in the same shard.
    w = env.world()
    assert w.items[child].blocked is True and w.items[child].blocked_on == parent
    evs = [e["event"] for e in env.events_of(child)]
    assert evs[:2] == ["file", "block"], evs

    # start_check parks child; rimflow claim refuses child; ticket lane never launches child.
    pk = SC.check(w.items, w.items[child], T0)
    assert pk is not None and pk.kind == "waits_on" and parent in pk.on, pk
    rc_claim, out_claim = env.cli("claim", child)
    assert rc_claim != 0 and "REFUSED" in out_claim, (rc_claim, out_claim)

    launches = []
    rd1 = env.run_tick(apply=True, now=T0, launches=launches)
    assert rd1["items"][child]["decision"] == "waits_on", rd1["items"][child]
    assert not any(x["item"] == child for x in launches), f"child was taken prematurely: {launches}"

    # Parent closes -> pass 2 unblocks child with a note, and pass 3 sees child ready to launch.
    env.ok("close", parent, "--no-code", "first step finished")
    rd2 = env.run_tick(apply=True, now=T0 + 60, launches=[], account_open=False)
    assert child in (rd2.get("blocks") or {}).get("unblocked", []), rd2.get("blocks")
    assert env.world().items[child].blocked is False
    assert any(parent in n for n in env.notes_of(child)), env.notes_of(child)

    rd3 = env.run_tick(apply=False, now=T0 + 120, account_open=True)
    assert rd3["items"][child]["decision"] == "would_launch", rd3["items"][child]


SCENARIOS = [
    closed_dependency,
    block_until_validated_is_respected,
    dropped_dependency_goes_to_conductor,
    lost_next_step,
    premature_dependent,
]


def main():
    failed = 0
    for fn in SCENARIOS:
        try:
            fn()
            print("PASS  %s" % fn.__name__)
        except Exception as e:
            failed += 1
            print("FAIL  %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    if failed:
        print("RESULT: FAIL (%d/%d failed)" % (failed, len(SCENARIOS)))
        return 1
    print("RESULT: PASS (%d/%d passed)" % (len(SCENARIOS), len(SCENARIOS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
