#!/usr/bin/env python3
"""Exercise list_dispatch consumption of close-refused hand-off records (design.md §5.3)."""
import contextlib
import datetime as dt
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (str(HERE), str(REPO / "src" / "RimMandrake" / "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

import cli  # noqa: E402
import handoff_record as HR  # noqa: E402
import list_dispatch as LD  # noqa: E402
import list_effect as LE  # noqa: E402


ITEM = "RIMMANDRAKE_TEST_CLOSE_HANDOFF_DISPATCH"
NO_CODE = ("--no-code", "fixture result")
CFG = {"enabled": True, "max_live": 4, "opus_cap_usd": 12, "sonnet_cap_usd": 4, "seat": "BENCH"}
NOW = 1_800_000_000


class DispatchFixture:
    def __init__(self, root):
        self.root = root
        self.journal = str(root / "handoffs.jsonl")
        self.conductor_log = root / "conductor.log"
        self.lane_dir = root / "lane"
        self.launched = []
        self.needs = []
        self.closes = []
        self.launch_result = None

    def close(self, *flags, item=ITEM):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(["close", item, *flags])
            except SystemExit as exc:
                rc = exc.code
        return rc, err.getvalue() + out.getvalue()

    def launch(self, iid, model, cap, brief, seat, mod, **kwargs):
        if self.launch_result is not None:
            return self.launch_result
        unit = "rm-detached-closefix-%d" % (len(self.launched) + 1)
        self.launched.append({"item": iid, "model": model, "cap": cap, "brief": brief, "unit": unit})
        return 0, "", unit

    def tick(self, facts, now=NOW, apply=True, pause_reason=None):
        fx = {
            "facts": lambda st: facts,
            "account": lambda: (True, ""),
            "launch": self.launch,
            "close": lambda *a, **k: self.closes.append((a, k)) or (1, "unexpected close"),
            "need": lambda line, at: self.needs.append((line, at)),
            "reap_chore": lambda *a: [],
            "bundle_waits": lambda *a: None,
            "claude_for_mod_builds": lambda: False,
        }
        cfg = dict(CFG)
        if pause_reason is not None:
            cfg["claude_pause"] = {"on": True, "reason": pause_reason}
        with patch("codex_lane.step", side_effect=lambda c, s, f, n, x, ap, ac: (f, [])):
            return LD.tick(cfg, apply=apply, fx=fx, now=now)

    def inbox(self, program="list_dispatch", now=None):
        at = dt.datetime.fromtimestamp(now, dt.timezone.utc) if now is not None else None
        return HR.inbox(program, path=self.journal, now=at)

    def records(self):
        return list(HR.state(HR.read_events(self.journal)).values())


@contextlib.contextmanager
def scratch_dispatch(effect="cmd:false", item=ITEM):
    with contextlib.ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="close-dispatch-")))
        fx = DispatchFixture(root)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("RIMFLOW_", "GIT_"))
               and k not in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")}
        env.update(
            RIMFLOW_SEAT="BUILD",
            RIMFLOW_LEDGER=str(root / "events.jsonl"),
            RIMFLOW_ITEMS=str(root / "items"),
            RM_HANDOFF_JOURNAL=fx.journal,
            RM_CONDUCTOR_LOG=str(fx.conductor_log),
            RM_LIST_DISPATCH_DIR=str(fx.lane_dir),
            RM_DISPATCHER_STATE=str(root / "dispatcher"),
            RM_WORK_BUNDLE_DIR=str(root / "bundles"),
            RM_UNDER_SELFTEST="1",
        )
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        for field in ("EVENTS", "ITEMS", "CLOSED"):
            stack.enter_context(patch.object(cli.model, field, getattr(cli.model, field)))
        argv = ["file", item, "--for", "BUILD", "--title", "Close dispatch fixture", "--needs", "offline"]
        if effect:
            argv += ["--effect", effect]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code
        assert rc == 0, (argv, rc, out.getvalue(), err.getvalue())
        yield fx


def _item_facts(effect="cmd:true", verdict="holds", **extra):
    base = {"state": "proposed", "title": "Close dispatch fixture", "effect": effect, "verdict": verdict,
            "out": "holds", "events": 1, "needs": "offline"}
    base.update(extra)
    return base


def t_a_close_refusal_waits_while_closing_run_holds_ticket():
    with scratch_dispatch() as fx:
        rc, _ = fx.close()
        assert rc != 0
        assert len(fx.inbox()) == 1

        holds = (
            ("live", _item_facts(), {"live": ["u-closing"], "ended": []}, "live"),
            ("bundle", _item_facts(), {"live": [], "bundle": "WB-1", "ended": []}, "in_bundle"),
            ("run_hold", _item_facts(run_hold="lease held by u-lease"), {"live": [], "ended": []}, "live"),
            ("claimed", _item_facts(claimed="doing under BENCH"), {"live": [], "ended": []}, "live"),
            ("run_hold_blind", _item_facts(run_hold_blind="ledger unreadable"), {"live": [], "ended": []}, "blind"),
            ("runs_blind", _item_facts(), None, "blind"),
            ("off", _item_facts(off="stopped by ./pipe off"), {"live": [], "ended": []}, "off"),
        )
        for label, item, run, expected in holds:
            facts = {"items": {ITEM: item}, "runs": None if run is None else {ITEM: run}, "other_live": 0}
            rd = fx.tick(facts, now=NOW)
            assert rd["items"][ITEM]["decision"] == expected, (label, rd["items"][ITEM])
            assert not fx.launched, (label, fx.launched)
            assert len(fx.inbox()) == 1, (label, fx.inbox())

        facts = {"items": {ITEM: _item_facts()},
                 "runs": {ITEM: {"live": [], "ended": ["u-closing"]}}, "other_live": 0}
        rd = fx.tick(facts, now=NOW, pause_reason="fixture lane pause")
        assert not fx.launched, rd["items"][ITEM]
        assert len(fx.inbox()) == 1, fx.inbox()

        # Unseen prior lane closing run also holds cold close-fix and keeps the inbox record.
        st_path = fx.lane_dir / "state.json"
        import json
        st = json.loads(st_path.read_text(encoding="utf-8"))
        st.setdefault("items", {}).setdefault(ITEM, {})["attempts"] = [
            {"at": NOW - 60, "unit": "u-prior-work", "kind": "work", "failed": None}
        ]
        st_path.write_text(json.dumps(st), encoding="utf-8")
        rd = fx.tick({"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0},
                     now=NOW + 1)
        assert rd["items"][ITEM]["decision"] == "unseen", rd["items"][ITEM]
        assert not fx.launched and len(fx.inbox()) == 1


def t_an_ended_refusal_launches_one_close_fix_and_settles():
    # 1. Guard refusal: brief says the guard act and nothing else; settles so 25h later Conductor sees no receiver-late.
    with scratch_dispatch() as fx:
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            rc, _ = fx.close(*NO_CODE)
        assert rc != 0
        assert len(fx.inbox()) == 1

        # Failed launch keeps the hand-off unsettled in the inbox.
        fx.launch_result = (1, "temporary launch error", None)
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": ["u-work"]}}, "other_live": 0}
        rd_fail = fx.tick(facts, now=NOW)
        assert rd_fail["items"][ITEM]["decision"] == "launch_failed", rd_fail["items"][ITEM]
        assert len(fx.inbox()) == 1, "failed launch must leave hand-off unsettled"

        # Successful launch consumes the hand-off, briefs the single guard act, and settles it.
        fx.launch_result = None
        rd = fx.tick(facts, now=NOW + 10)
        assert rd["items"][ITEM]["decision"] == "launched", rd["items"][ITEM]
        assert len(fx.launched) == 1, fx.launched
        brief = fx.launched[0]["brief"]
        assert f"cli.py guard {ITEM}" in brief, brief
        assert "--live" not in brief and "decided by card" not in brief and "LEFT OPEN:" not in brief, brief
        assert fx.inbox("list_dispatch") == [], fx.inbox("list_dispatch")
        # 25 hours later, Conductor inbox must NOT report receiver-late:list_dispatch.
        late = [r for r in fx.inbox("Conductor", now=NOW + 25 * 3600) if r.get("key") == "receiver-late:list_dispatch"]
        assert late == [], late
        assert not fx.needs, fx.needs

    # 2. Pending live promise retry command is preserved verbatim in the close-fix brief.
    with scratch_dispatch() as fx:
        changes = SimpleNamespace(ok=True, value=[("rm-fixture.timer", "1234567", 0, "M")])
        with patch.dict(os.environ, RM_ROLE_UNIT=LE.UNIT), \
                patch.object(LE, "live_changes", return_value=changes), \
                patch.object(LE, "sdir", return_value=str(fx.conductor_log.parent)):
            rc, said = fx.close(*NO_CODE, "--live", "invalid-fixture-line")
        assert rc == 0 and LE.LIVE_WAIT_PREFIX in said, said
        retry = next(ln.removeprefix(LE.LIVE_WAIT_PREFIX) for ln in said.splitlines()
                     if ln.startswith(LE.LIVE_WAIT_PREFIX))
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        rd = fx.tick(facts, now=NOW)
        assert rd["items"][ITEM]["decision"] == "launched", rd["items"][ITEM]
        assert retry in fx.launched[0]["brief"], (retry, fx.launched[0]["brief"])
        assert fx.inbox() == []


def t_a_distinct_cause_gets_its_own_close_fix_run():
    with scratch_dispatch() as fx:
        # Cause 1: missing --sha
        assert fx.close()[0] != 0
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        rd1 = fx.tick(facts, now=NOW)
        assert rd1["items"][ITEM]["decision"] == "launched", rd1["items"][ITEM]
        assert len(fx.launched) == 1
        unit1 = fx.launched[0]["unit"]
        assert "--sha" in fx.launched[0]["brief"], fx.launched[0]["brief"]
        assert fx.inbox() == []

        # Run 1 ends, then rimflow close refuses for Cause 2 (distinct: a guard).
        facts["runs"][ITEM]["ended"].append(unit1)
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert len(fx.inbox()) == 1

        rd2 = fx.tick(facts, now=NOW + 60)
        assert rd2["items"][ITEM]["decision"] == "launched", rd2["items"][ITEM]
        assert len(fx.launched) == 2, fx.launched
        assert f"cli.py guard {ITEM}" in fx.launched[1]["brief"], fx.launched[1]["brief"]
        assert fx.inbox() == []
        assert not fx.needs, "distinct cause must get its own repair run, not ring Conductor"

        # A return to the first cause must use its spent run even after another cause was tried.
        facts["runs"][ITEM]["ended"].append(fx.launched[1]["unit"])
        assert fx.close()[0] != 0
        assert len(fx.inbox()) == 1
        rd3 = fx.tick(facts, now=NOW + 120)
        assert rd3["items"][ITEM]["decision"] == "stopped", rd3["items"][ITEM]
        assert len(fx.launched) == 2 and fx.inbox() == []
        escalations = [r for r in fx.records() if r["to"] == "Conductor" and r["route_row"] == "close-fix-failed"]
        assert [r["evidence"] for r in escalations] == ["run:" + unit1], escalations

    # Two distinct causes hit before the lane ticks: newest refusal wins and older cause is superseded cleanly.
    with scratch_dispatch() as fx:
        assert fx.close()[0] != 0
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 1 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert len(fx.inbox()) == 2
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        rd = fx.tick(facts, now=NOW)
        assert rd["items"][ITEM]["decision"] == "launched", rd["items"][ITEM]
        assert f"cli.py guard {ITEM}" in fx.launched[0]["brief"], fx.launched[0]["brief"]
        assert fx.inbox() == [], "older superseded close refusal must also settle"


def t_a_repeated_cause_after_close_fix_reports_to_conductor():
    with scratch_dispatch() as fx:
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        rd1 = fx.tick(facts, now=NOW)
        assert rd1["items"][ITEM]["decision"] == "launched"
        unit1 = fx.launched[0]["unit"]

        # Close-fix run ends, and rimflow close STILL refuses for the SAME cause (a guard).
        facts["runs"][ITEM]["ended"].append(unit1)
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert len(fx.inbox()) == 1

        rd2 = fx.tick(facts, now=NOW + 60)
        assert rd2["items"][ITEM]["decision"] == "stopped", rd2["items"][ITEM]
        assert len(fx.launched) == 1, "must not launch a second close-fix run for the same cause"
        assert fx.inbox() == [], "escalated close-refused record must be settled"
        assert len(fx.needs) == 1 and unit1 in fx.needs[0][0] and "guard" in fx.needs[0][0], fx.needs
        cond_records = [r for r in fx.records() if r["to"] == "Conductor" and r["route_row"] == "close-fix-failed"]
        assert len(cond_records) == 1, fx.records()
        assert cond_records[0]["kind"] == "close-fix run ended, close still refused (guard)", cond_records[0]
        assert cond_records[0]["evidence"] == "run:" + unit1, cond_records[0]


def t_a_reopened_ticket_starts_a_fresh_close_fix_episode():
    with scratch_dispatch() as fx:
        # Episode 0: cause 1 (--sha) and cause 2 (guard) each get their one close-fix run.
        assert fx.close()[0] != 0
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        assert fx.tick(facts, now=NOW)["items"][ITEM]["decision"] == "launched"
        facts["runs"][ITEM]["ended"].append(fx.launched[-1]["unit"])

        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 1 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert fx.tick(facts, now=NOW + 10)["items"][ITEM]["decision"] == "launched"
        facts["runs"][ITEM]["ended"].append(fx.launched[-1]["unit"])
        assert len(fx.launched) == 2

        # Ticket closes (ends episode 0), then reopens via deadman live outage.
        assert fx.close(*NO_CODE)[0] == 0
        with patch.dict(os.environ, RIMFLOW_SEAT="RUNNER"), contextlib.redirect_stdout(io.StringIO()):
            assert cli.main(["live", ITEM, "--result", "broken", "--detail", "fixture outage"]) == 0

        # Episode 1: BOTH cause 1 and cause 2 must get a fresh close-fix run again!
        assert fx.close()[0] != 0
        assert fx.tick(facts, now=NOW + 20)["items"][ITEM]["decision"] == "launched"
        facts["runs"][ITEM]["ended"].append(fx.launched[-1]["unit"])
        assert len(fx.launched) == 3

        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert fx.tick(facts, now=NOW + 30)["items"][ITEM]["decision"] == "launched"
        facts["runs"][ITEM]["ended"].append(fx.launched[-1]["unit"])
        assert len(fx.launched) == 4 and not fx.needs

        # Repeating cause 2 in episode 1 now escalates to Conductor.
        with patch.object(cli.model, "guard_owed", return_value=True), \
                patch.object(cli.model, "guard_why", return_value="guard this fix died 2 time(s)"):
            assert fx.close(*NO_CODE)[0] != 0
        assert fx.tick(facts, now=NOW + 40)["items"][ITEM]["decision"] == "stopped"
        assert len(fx.launched) == 4 and len(fx.needs) == 1 and fx.inbox() == []


def t_a_closed_or_non_lane_ticket_settles_without_launch():
    # 1. Dropped (closed) ticket settles cleanly with no launch.
    with scratch_dispatch() as fx:
        assert fx.close()[0] != 0
        assert len(fx.inbox()) == 1
        facts = {"items": {ITEM: _item_facts(state="dropped")}, "runs": {}, "other_live": 0}
        rd = fx.tick(facts, now=NOW)
        assert rd["items"][ITEM]["decision"] == "closed", rd["items"][ITEM]
        assert not fx.launched and fx.inbox() == []

    # 2. mod_work and owed tickets settle cleanly without launching Workshop runs.
    for label, extra, expected in (
        ("mod_work", {"mod_work": {"mod": "Pyrelands", "why": "mod ticket"}}, "mod_work"),
        ("owed", {"kind": "owed"}, "owed"),
    ):
        with scratch_dispatch() as fx:
            assert fx.close()[0] != 0
            assert len(fx.inbox()) == 1
            facts = {"items": {ITEM: _item_facts(**extra)}, "runs": {}, "other_live": 0}
            rd = fx.tick(facts, now=NOW)
            assert rd["items"][ITEM]["decision"] == expected, (label, rd["items"][ITEM])
            assert not fx.launched and fx.inbox() == [], (label, fx.launched, fx.inbox())

    # 3. gather() lists an unchecked open ticket with a pending close-refused hand-off and populates gate facts.
    with scratch_dispatch(effect=None) as fx:
        assert fx.close()[0] != 0
        close_recs = [r for r in fx.inbox() if r["reason"] == "close-refused"]
        assert len(close_recs) == 1, fx.inbox()
        with patch.object(LD, "readiness_texts", return_value=[]), \
                patch.object(LD, "_runs_kept", return_value=({}, None)), \
                patch.object(LD, "onboard_facts_safe", return_value=None), \
                patch.object(LD, "host_facts", return_value={}), \
                patch.object(LD, "_paused", return_value=None), \
                patch.object(LD, "_pool", return_value=None), \
                patch.object(LD, "load_now", return_value=SimpleNamespace(ok=True, value=0.1)), \
                patch("work_bundle.all_bundles", return_value={}), \
                patch("work_bundle.cited_live", return_value={}), \
                patch("work_bundle.refusals", return_value={}):
            gathered = LD.gather({}, now=NOW, root=str(REPO), run_many=lambda *a, **k: ({}, {}))
        assert ITEM in gathered["items"], gathered["items"]
        assert ITEM in gathered["close_handoffs"], gathered.get("close_handoffs")
        assert "held" in gathered["items"][ITEM] and "depth" in gathered["items"][ITEM], gathered["items"][ITEM]
        rd = fx.tick(gathered, now=NOW)
        assert rd["items"][ITEM]["decision"] == "launched", rd["items"][ITEM]
        assert len(fx.launched) == 1 and "Close-fix run for" in fx.launched[0]["brief"] and "--sha" in fx.launched[0]["brief"]
        assert fx.inbox() == [] and not fx.closes


def t_a_conductor_need_close_refusal_briefs_the_refusal_itself():
    # A close refusal reported as a Conductor need line (list_dispatch's own shadow record) carries the writer's name as
    # its evidence. The close-fix brief must still quote the refusal and its repair, never "refused: list_dispatch"
    # (LIVE_RESTORE_RM_POOL_ROOM, hand-off f410d7848f17, 2026-12-10: the run had to dig the guard out of the journal).
    with scratch_dispatch() as fx:
        text = ("%s: its outcome check cmd:true holds, but `rimflow close` refused it (the stop is the close, not the check)"
                " | not recovered: the check holds but the alarm has not read clear in 69 min since `rimflow close` refused"
                " (close: %s has not earned its close at abab8d258c: guard this fix died 1 time(s), so it closes only"
                " with a class guard test shown failing on the instance: `rimflow guard %s --test <selftest*.py>`)"
                " | smallest act: read ops_watch's reading" % (ITEM, ITEM, ITEM))
        HR.set_writer("list_dispatch", "live", "as on Archmagi since its switch", "selftest",
                      now=dt.datetime.fromtimestamp(NOW - 60, dt.timezone.utc), journal=fx.journal)
        LD._shadow_list_dispatch_line(text, NOW)
        assert [r.get("evidence") for r in fx.inbox(now=NOW + 5)] == ["list_dispatch"], fx.inbox(now=NOW + 5)
        facts = {"items": {ITEM: _item_facts()}, "runs": {ITEM: {"live": [], "ended": []}}, "other_live": 0}
        rd = fx.tick(facts, now=NOW + 10)
        assert rd["items"][ITEM]["decision"] == "launched", rd["items"][ITEM]
        brief = fx.launched[0]["brief"]
        assert "this fix died 1 time(s)" in brief, brief
        assert f"cli.py guard {ITEM}" in brief, brief
        assert "refused:\n  list_dispatch\n" not in brief, brief


def main():
    for check in (
        t_a_close_refusal_waits_while_closing_run_holds_ticket,
        t_an_ended_refusal_launches_one_close_fix_and_settles,
        t_a_distinct_cause_gets_its_own_close_fix_run,
        t_a_repeated_cause_after_close_fix_reports_to_conductor,
        t_a_reopened_ticket_starts_a_fresh_close_fix_episode,
        t_a_closed_or_non_lane_ticket_settles_without_launch,
        t_a_conductor_need_close_refusal_briefs_the_refusal_itself,
    ):
        check()
        print("PASS", check.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
