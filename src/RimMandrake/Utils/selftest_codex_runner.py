#!/usr/bin/env python3
"""Codex worker transport: opt-in, meter refusal, usage and unchanged stage acceptance."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import agent_runner as AR
import account_plan as AP
import role_launch as RL


def meter(used=50):
    return {"codex.week_used_pct": {"m": "MEASURED", "v": used},
            "codex.hours_to_reset": {"m": "MEASURED", "v": 24}}


class CodexRunnerTests(unittest.TestCase):
    def test_quota_unreadable(self):
        for p in ({}, {**meter(), "codex.hours_to_reset": {"m": "UNMEASURED", "v": None}},
                  {**meter(), "codex.week_used_pct": {"m": "ESTIMATE", "v": 50}}):
            with self.assertRaises(AR.Refused):
                AR.quota_gate(p)

    # The Codex leave line has one home, the account plan (`./acct can-use codex`); the gate holds no number of its
    # own (item RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS: it refused at 90% used, beside the
    # plan's 25% left and a DesignerCodex 25 in dispatcher_schedule.json).
    def plan_with_codex_line(self, leave):
        plan = AP.first_plan()
        plan["steps"] = [s for s in plan["steps"] if s["use"] != "codex"] + [
            {"name": "codex", "use": "codex", "leave": leave}]
        return plan

    def gate_on_plan(self, used, leave, **kw):
        """The real plan answer (account_plan.meter_answer on the gate's own reading), on a plan whose Codex line is
        `leave`. 100 h to the reset: outside the reset-day rule, which lifts the line."""
        plan = self.plan_with_codex_line(leave)
        pts = {"codex.week_used_pct": {"m": "MEASURED", "v": used}, "codex.hours_to_reset": {"m": "MEASURED", "v": 100}}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_ACCOUNT_PLAN_DIR": d}), \
                patch.object(AP, "load_plan", return_value=(plan, None)):
            return AR.quota_gate(pts, **kw)

    def test_quota_holds_at_the_plan_line(self):
        with self.assertRaises(AR.AtLine) as c:
            self.gate_on_plan(75.5, 25)          # 24.5% left, under the plan's 25% line
        self.assertIsInstance(c.exception, AR.Refused)
        self.assertIn("25% line", str(c.exception))
        self.assertEqual(c.exception.points["codex.week_used_pct"]["v"], 75.5)
        self.assertEqual(self.gate_on_plan(74, 25)["codex.week_used_pct"]["v"], 74)

    def test_quota_has_no_line_of_its_own(self):
        """A plan line of 5 lets 94% used through (the old gate refused over 90); a plan line of 50 holds 60% used."""
        self.assertEqual(self.gate_on_plan(94, 5)["codex.week_used_pct"]["v"], 94)
        with self.assertRaises(AR.AtLine):
            self.gate_on_plan(60, 50)

    def test_quota_plan_unreadable_sends_and_says_so(self):
        """The one gate's rule (codex_advice): a plan that cannot be read is could not look, and the job is sent."""
        pts = meter(95)
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_ACCOUNT_PLAN_DIR": d}), \
                patch.object(AP, "load_plan", return_value=(None, "COULD NOT LOOK: control store unreadable (x)")):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(AR.quota_gate(pts), pts)
        self.assertIn("COULD NOT LOOK", err.getvalue())

    def test_quota_normal(self):
        self.assertEqual(AR.quota_gate(meter(90)), meter(90))

    # stale-meter refresh: a stale ESTIMATE weekly % is cured by ONE probe + re-read, never looped
    @staticmethod
    def stale():
        return {"codex.week_used_pct": {"m": "ESTIMATE", "v": 29.0}, "codex.hours_to_reset": {"m": "MEASURED", "v": 24}}

    @staticmethod
    def seq(*readings):
        it = iter(readings)
        calls = []
        def reader():
            calls.append(1)
            return next(it)
        return reader, calls

    def test_stale_probe_gives_measured_passes(self):
        reader, reads = self.seq(self.stale(), meter(29))
        probes = []
        self.assertEqual(AR.quota_gate(probe=lambda: probes.append(1), reader=reader), meter(29))
        self.assertEqual((len(probes), len(reads)), (1, 2))

    def test_stale_failing_probe_refuses_naming_probe(self):
        reader, _ = self.seq(self.stale())
        def boom():
            raise RuntimeError("codex exited 1")
        with self.assertRaises(AR.Refused) as c:
            AR.quota_gate(probe=boom, reader=reader)
        self.assertIn("probe failed", str(c.exception))
        self.assertIn("codex exited 1", str(c.exception))

    def test_probe_answering_usage_limit_is_a_hold(self):
        """gpt_consult exit 21 (ALLOWANCE) is Codex saying that it is at its limit, not an unreadable meter: the launch
        waits (codex_stop) and never launches degraded to fail (2026-12-10, incident roles-20261210041937)."""
        said = subprocess.CompletedProcess([], 21, "", "You've hit your usage limit.\n[consult] VERDICT=ALLOWANCE exit=21")
        with patch.object(AR.subprocess, "run", return_value=said), \
                patch.object(AR, "_read_meter", side_effect=self.stale):
            with self.assertRaises(AR.AtLine) as c:
                AR.quota_gate()
            r = RL.codex_reading()
        self.assertIn("usage limit", str(c.exception))
        self.assertIn("usage limit", RL.codex_stop({"runner": "codex"}, r) or "")

    def test_probe_non_allowance_exit_is_refusal_not_hold(self):
        """Only gpt_consult exit 21 (ALLOWANCE) is AtLine; any other non-zero exit from codex_probe is a plain
        Refused ('probe failed') and reads UNMEASURED, never holding the Codex lane as at-limit."""
        said = subprocess.CompletedProcess([], 1, "", "auth error")
        with patch.object(AR.subprocess, "run", return_value=said), \
                patch.object(AR, "_read_meter", side_effect=self.stale):
            with self.assertRaises(AR.Refused) as c:
                AR.quota_gate()
            r = RL.codex_reading()
        self.assertNotIsInstance(c.exception, AR.AtLine)
        self.assertIn("probe failed", str(c.exception))
        self.assertIn("auth error", str(c.exception))
        self.assertEqual(r["state"], "UNMEASURED")
        self.assertIsNone(RL.codex_stop({"runner": "codex"}, r))

    def test_stale_probe_timeout_refuses_naming_probe(self):
        reader, _ = self.seq(self.stale())
        def slow():
            raise subprocess.TimeoutExpired("gpt_consult", 150)
        with self.assertRaises(AR.Refused) as c:
            AR.quota_gate(probe=slow, reader=reader)
        self.assertIn("probe failed", str(c.exception))

    def test_stale_probe_leaves_estimate_refuses_once(self):
        reader, reads = self.seq(self.stale(), self.stale(), self.stale())
        probes = []
        with self.assertRaises(AR.Refused) as c:
            AR.quota_gate(probe=lambda: probes.append(1), reader=reader)
        self.assertIn("still not MEASURED", str(c.exception))
        self.assertEqual((len(probes), len(reads)), (1, 2))

    def test_fresh_never_probes(self):
        reader, _ = self.seq(meter(40))
        self.assertEqual(AR.quota_gate(probe=lambda: self.fail("probed a fresh reading"), reader=reader), meter(40))

    def test_at_line_after_probe_still_refuses(self):
        reader, _ = self.seq(self.stale(), meter(95))
        with self.assertRaises(AR.AtLine) as c:
            AR.quota_gate(probe=lambda: None, reader=reader, answer=lambda pts: (AP.NO, "NO: codex has 5% left"))
        self.assertIn("NO: codex has 5% left", str(c.exception))

    def test_unreadable_not_stale_never_probes(self):
        bad = ({}, {**meter(), "codex.week_used_pct": {"m": "MEASURED", "v": None}},
               {**meter(), "codex.week_used_pct": {"m": "MEASURED", "v": -1}},
               {**meter(), "codex.week_used_pct": {"m": "MEASURED", "v": float("nan")}},
               {**meter(), "codex.week_used_pct": {"m": "ESTIMATE", "v": float("nan")}},
               {**meter(), "codex.week_used_pct": {"m": "ESTIMATE", "v": -3}},
               {"codex.week_used_pct": {"m": "UNMEASURED", "v": None}, "codex.hours_to_reset": {"m": "UNMEASURED", "v": None}})
        for p in bad:
            reader, _ = self.seq(p)
            with self.assertRaises(AR.Refused) as c:
                AR.quota_gate(probe=lambda: self.fail("probed an unfixable reading"), reader=reader)
            self.assertIn("unreadable", str(c.exception))

    def test_explicit_snapshot_without_probe_not_probed(self):
        with patch.object(AR, "codex_probe", side_effect=AssertionError("probed")):
            with self.assertRaises(AR.Refused):
                AR.quota_gate(self.stale())

    @staticmethod
    def result(outcome="ANSWERED", **kw):
        """A door result (Dispatch's door_agent.AgentResult), planted."""
        door = AR.dispatch_door.load("door_agent")
        return door.AgentResult(outcome, door.D.EXIT[outcome], **kw)

    def test_arguments_reach_the_door(self):
        with tempfile.TemporaryDirectory() as d:
            seen = {}
            def call(prompt, cwd, **kw):
                seen.update(kw, prompt=prompt, cwd=cwd)
                return self.result(text="done")
            with patch.dict(os.environ, {"CODEX_MODEL": "", "CODEX_EFFORT": ""}):
                res = AR.run(d, "native prompt", Path(d)/"last", Path(d)/"events", Path(d)/"spend", call=call, meter=meter())
            self.assertFalse(res["is_error"], res)
            self.assertEqual((seen["prompt"], seen["cwd"], seen["model"], seen["effort"], seen["home"], seen["timeout"]),
                             ("native prompt", Path(d).resolve(), None, "high", None, 7200))   # None: the door names its own default model, never Codex's CLI default (GPT-6.3 Astra, 2026-12-20)
            for said in ("inherit", "config"):    # the old words for "Codex's own default": the door's default now
                AR.run(d, "p", Path(d)/"last", Path(d)/"events", Path(d)/"spend", call=call, meter=meter(), model=said)
                self.assertIsNone(seen["model"], said)
            AR.run(d, "p", Path(d)/"last", Path(d)/"events", Path(d)/"spend", call=call, meter=meter(),
                   model="configured-model", effort="medium", sandbox="read-only")
            self.assertEqual((seen["model"], seen["effort"], seen["sandbox"]), ("configured-model", "medium", "read-only"))

    def test_an_old_result_is_never_this_runs_answer(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "last").write_text("yesterday's answer")
            AR.run(d, "p", Path(d)/"last", Path(d)/"events", Path(d)/"spend", meter=meter(),
                   call=lambda *a, **k: self.result("DEADLINE"))
            self.assertFalse(Path(d, "last").exists())

    def test_door_failure_kinds_are_errors_by_name(self):
        for outcome, kw, kind in (("AUTH", {}, "failed"), ("DEADLINE", {}, "no_answer_in_time"),
                                  ("BAD_INPUT", {"started": False}, "could_not_start"), ("MODEL_REFUSED", {}, "failed")):
            with tempfile.TemporaryDirectory() as d:
                res = AR.run(d, "p", Path(d)/"last", Path(d)/"events", Path(d)/"spend", meter=meter(),
                             call=lambda *a, **k: self.result(outcome, detail="why", **kw))
                self.assertTrue(res["is_error"])
                self.assertIn(outcome, res["result"])
                sp = json.loads((Path(d)/"spend").read_text())
                self.assertEqual((sp["outcome"], sp["kind"], sp["state"]), (outcome, kind, "failed"))

    def test_usage(self):
        ev = lambda i, o: json.dumps({"type": "turn.completed", "usage": {"input_tokens": i, "output_tokens": o}})
        self.assertEqual(AR.event_usage(ev(10, 2) + "\nnoise\n" + ev(20, 3)), {"input_tokens": 30, "output_tokens": 5})
        self.assertEqual(AR.event_usage(""), "UNMEASURED")
        self.assertEqual(AR.event_usage(ev(1, True)), "UNMEASURED")


    def test_unreadable_does_not_launch(self):
        with tempfile.TemporaryDirectory() as d:
            result = Path(d) / "last"
            result.write_text("yesterday's answer")

            def unexpected(*a, **kw):
                self.fail("quota refusal still launched a process")

            res = AR.run(d, "prompt", result, Path(d)/"events", Path(d)/"spend", call=unexpected, meter={})
            self.assertTrue(res["is_error"])
            self.assertIn("unreadable", res["result"])
            self.assertFalse(result.exists(), "a refused retry left the previous answer")

    def test_designer_argv(self):
        role = {"name":"designer", "seat":"BENCH", "clone":"/clone", "model":"opus", "run_max_s":600}
        default = RL.launch_argv(role, "unit", "injected", "/out", "/err", "/bin/claude")
        self.assertIn("/clone/src/RimMandrake/Utils/claude_bounded.sh", default)
        role.update(runner="codex", codex_model="from-config", codex_effort="high")
        a = RL.launch_argv(role, "unit", "injected", "/out", "/err", "/bin/claude")
        cmd = a[a.index("--")+1:]
        self.assertEqual(cmd[:2], ["python3", "/clone/src/RimMandrake/Utils/agent_runner.py"])
        import form_fault as FF     # every launched brief carries the repair line (1e91cc0953)
        self.assertEqual(cmd[cmd.index("--prompt")+1], "injected\n\n" + FF.BRIEF_LINE)
        self.assertNotIn("--output-format", cmd)
        self.assertIn("from-config", cmd)
        self.assertEqual(RL.launch_role(role, {"run_now":{"runner":"codex"}})["runner"], "codex")


    def test_spend_separation(self):
        self.assertEqual(RL.spent_today({"runs":[{"day":RL.day_of(1),"runner":"codex","tokens":100}]}, 1), 0)


    def test_killed_run_usage_is_read(self):
        """RIMMANDRAKE_READ_CODEX_SPEND_OF_A_KILLED_DESIGNER_RUN: a run that times out, or a unit stopped before it
        printed its result line, still reads the usage of every turn it completed."""
        ev = json.dumps({"type": "turn.completed", "usage": {"input_tokens": 70, "output_tokens": 9}}) + "\n"
        with tempfile.TemporaryDirectory() as d:
            def slow(prompt, cwd, **kw):
                Path(kw["events"]).write_text(ev)
                return self.result("DEADLINE", rc=124)
            res = AR.run(d, "p", Path(d)/"last", Path(d)/"events", Path(d)/"spend", call=slow, meter=meter())
            self.assertTrue(res["is_error"])
            self.assertEqual(res["codex_usage"], {"input_tokens": 70, "output_tokens": 9})
            self.assertEqual(json.loads((Path(d)/"spend").read_text())["usage"], {"input_tokens": 70, "output_tokens": 9})
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "rm-role-designer-1.json")
            run = {"out": out, "runner": "codex"}
            self.assertEqual(RL.codex_usage(run, {}), "UNMEASURED")
            Path(out + ".events.jsonl").write_text(ev + ev)
            self.assertEqual(RL.codex_usage(run, {}), {"input_tokens": 140, "output_tokens": 18})
            Path(out + ".spend.json").write_text(json.dumps({"usage": {"input_tokens": 1, "output_tokens": 2}}))
            self.assertEqual(RL.codex_usage(run, {}), {"input_tokens": 1, "output_tokens": 2})
            self.assertEqual(RL.codex_usage(run, {"codex_usage": {"input_tokens": 5, "output_tokens": 6}}),
                             {"input_tokens": 5, "output_tokens": 6})
            self.assertEqual(RL.codex_usage({"runner": "codex"}, {"codex_usage": "UNMEASURED"}), "UNMEASURED")


    def test_rollout_usage_of_an_unfinished_turn(self):
        """codex exec is one turn: a run killed mid-turn has no turn.completed, so its usage is read from Codex's own
        session rollout (the last token_count's running total) for the thread its events started."""
        tid = "01a1e1e6-2713-7983-8668-aac2e813aa91"
        started = json.dumps({"type": "thread.started", "thread_id": tid}) + "\n" + json.dumps({"type": "turn.started"})
        tc = lambda i, o: json.dumps({"type": "event_msg", "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": i, "cached_input_tokens": i - 1, "output_tokens": o}}}})
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(AR.rollout_usage(started, home), "UNMEASURED")       # no rollout file
            day = Path(home, "sessions", "2026", "11", "15")
            day.mkdir(parents=True)
            Path(day, "rollout-2026-11-15T17-08-39-%s.jsonl" % tid).write_text("\n".join([tc(10, 1), "junk", tc(50, 4)]))
            u = AR.rollout_usage(started, home)
            self.assertEqual((u["input_tokens"], u["output_tokens"], u["cached_input_tokens"]), (50, 4, 49))
            self.assertEqual(AR.rollout_usage(json.dumps({"type": "thread.started", "thread_id": "../../x"}), home),
                             "UNMEASURED")
            ev = Path(home, "ev.jsonl")
            ev.write_text(started)
            self.assertEqual(AR.usage_of_files(Path(home, "no-spend"), ev, home)["input_tokens"], 50)
            self.assertEqual(AR.usage_of_files(Path(home, "no-spend"), Path(home, "no-events"), home), "UNMEASURED")


    def test_codex_stop_line(self):
        """A Codex role holds its launch while the plan's line holds Codex (codex_reading carries the plan's answer as
        at_line); a Claude role, an unmeasured or a degraded reading is not held by it. No role carries a line of its own:
        dispatcher_schedule.json names none (item RIMMANDRAKE_SETTLE_CODEX_LINE_STEVEN_GUARD_VERSION_CONFLICTS)."""
        cfg = {"runner": "codex"}
        m = lambda **kw: dict({"state": "MEASURED", "week_left": 24.5}, **kw)
        why = "NO: codex has 24.5% left, at or under its 25% line"
        self.assertIn(why, RL.codex_stop(cfg, m(at_line=why)))
        self.assertIsNone(RL.codex_stop(cfg, m()))
        self.assertIsNone(RL.codex_stop(dict(cfg, runner="claude"), m(at_line=why)))
        self.assertIsNone(RL.codex_stop(cfg, {"state": "UNMEASURED", "at_line": why}))
        self.assertIsNone(RL.codex_stop(cfg, m(at_line=why, degraded="x")))
        with patch.object(AR, "quota_gate", side_effect=AR.AtLine(why, meter(75.5))):
            r = RL.codex_reading()
        self.assertEqual((r["state"], r["week_left"], r["at_line"]), ("MEASURED", 24.5, why))
        with patch.object(AR, "quota_gate", side_effect=AR.Refused("Codex weekly meter unreadable: x")):
            self.assertEqual(RL.codex_reading()["state"], "UNMEASURED")
        path = FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"   # tests read the named fixture, never the live store
        sch = json.load(open(path))
        self.assertFalse([k for r in sch["roles"] for k in r if "week_left" in k], path)

    def test_quota_uses_newest_account_reading_from_either_home(self):
        """The account meter is the newest reading in any known session folder; readings are never added."""
        import time
        import ops_watch as ow
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {
                "RM_CODEX_SESSIONS": td + "/one:" + td + "/two", "RM_OPS_WATCH_DIR": td}):
            now = int(time.time())
            for name, age, used in (("one", 2, 66), ("two", 1, 67)):
                folder = Path(td) / name
                folder.mkdir()
                payload = {"primary": {"used_percent": 1, "window_minutes": 300, "resets_at": now + 3600},
                           "secondary": {"used_percent": used, "window_minutes": 10080, "resets_at": now + 86400}}
                (folder / "rollout-test.jsonl").write_text(json.dumps({"timestamp": now - age,
                                                                       "payload": {"rate_limits": payload}}) + "\n")
            self.assertEqual(ow.c_codex(now, ow.load_rules(), {})["codex.week_used_pct"]["v"], 67)
            # the gate's own reader, with nothing injected (a missing import here refused every real run)
            self.assertEqual(AR.quota_gate()["codex.week_used_pct"]["v"], 67)
            p = Path(td) / "one/rollout-test.jsonl"
            row = json.loads(p.read_text())
            row["timestamp"] = now
            row["payload"]["rate_limits"]["secondary"]["used_percent"] = 68
            p.write_text(json.dumps(row) + "\n")
            self.assertEqual(ow.c_codex(now, ow.load_rules(), {})["codex.week_used_pct"]["v"], 68)

    def test_the_retired_windows_route_is_refused_and_logged(self):
        import gpt_consult as gc
        for argv, env in ((["q", "--codex", "win"], ""), (["q"], "win")):
            with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"GPT_DOOR_LOG_DIR": td, "RM_CODEX_SIDE": env,
                                                                              "GPT_DOOR_CALLER": "hidden"}), \
                    patch.object(gc.codex_advice, "gate", return_value=0), patch.object(gc.door, "ask", side_effect=AssertionError("asked")):
                self.assertNotEqual(gc.cli(argv), 0)
                self.assertEqual([(r["outcome"], r["caller"]) for r in gc.door.read_log(Path(td))], [("WINDOWS_RETIRED", "hidden")])

    def test_consult_lockdown_through_the_door(self):
        """gpt_consult --lockdown asks the door with no tools, in the job folder, on the named sign-in."""
        import gpt_consult as gc
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "auth.json").write_text('{}')
            def invoke(argv, **kw):
                self.assertEqual(kw["env"]["CODEX_HOME"], str(root))
                for flag in ("--ephemeral", "--strict-config", "image_generation"):
                    self.assertIn(flag, argv)
                self.assertEqual(argv[argv.index("-C") + 1], kw["cwd"])
                Path(argv[argv.index("-o") + 1]).write_text("ok")
                return subprocess.CompletedProcess(argv, 0)
            with patch.dict(os.environ, {"CODEX_SCRATCH": td + "/scratch", "GPT_DOOR_LOG_DIR": td + "/log",
                                         "GPT_DOOR_SIDE": "linux"}), \
                    patch.object(gc.door, "find_codex", return_value="codex"), patch.object(gc.codex_advice, "gate", return_value=0), \
                    patch.object(gc, "_receipt"), patch.object(gc, "_log_call"), patch.object(gc.door, "RUNNER", invoke):
                self.assertEqual(gc.main(["q", "--codex-home", td, "--lockdown", "--effort", "low"]), 0)


if __name__ == "__main__":
    unittest.main()
