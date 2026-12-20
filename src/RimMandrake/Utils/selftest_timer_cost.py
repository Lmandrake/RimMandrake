#!/usr/bin/env python3
"""Timer costs: lost short runs and resource overruns must reach Operations. No live state writes."""
import json
import tempfile
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import timer_cost as TC


class TimerCostTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cg = self.root / "cgroup"
        self.cg.mkdir()
        (self.cg / "cpu.stat").write_text("usage_usec 2500000\nuser_usec 2000000\n")
        (self.cg / "memory.peak").write_text("123456\n")
        self.props = {"TriggeredBy": "rm-example.timer", "InvocationID": "a" * 32,
                      "InactiveExitTimestampMonotonic": "1000000", "CPUUsageNSec": "9000000000",
                      "MemoryPeak": "999999", "TimeoutStartUSec": "10s", "MemoryMax": "200000"}

    def record(self, unit="rm-example.service", **kw):
        return TC.record(unit, self.props, self.cg, self.root / "state", now_monotonic=5.0,
                         environ={"SERVICE_RESULT": "success"}, **kw)

    def test_records_each_run(self):
        first = self.record()
        self.assertEqual((first["wall_s"], first["cpu_s"], first["peak_memory_bytes"]), (4, 2.5, 123456))
        self.assertEqual(first["result"], "success")
        self.record()
        self.props["InvocationID"] = "b" * 32
        failed = TC.record("rm-example.service", self.props, self.cg, self.root / "state",
                           now_monotonic=5, environ={"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed"})
        self.assertEqual(failed["result"], "timeout")
        self.assertEqual(len(TC.history(self.root / "state", limit=10)), 2)
        self.props["TriggeredBy"] = "rm-example.path"
        self.assertIsNone(self.record())
        self.assertEqual(len(TC.history(self.root / "state", limit=10)), 2)

    def test_record_cli_uses_control_group(self):
        state = self.root / "state"
        props = dict(self.props, ControlGroup="/cgroup")
        output = "\n".join(f"{key}={value}" for key, value in props.items())

        def fixture_path(path):
            return self.root if path == "/sys/fs/cgroup" else Path(path)

        with patch.object(TC, "Path", side_effect=fixture_path), \
                patch.object(TC.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output)) as show, \
                patch.object(TC.time, "monotonic", return_value=5.0), \
                patch.dict(os.environ, RM_TIMER_COST_DIR=str(state), RM_TIMER_COST_LINE="{}"):
            self.assertEqual(TC.main(["record", "rm-example.service"]), 0)
        self.assertIn("ControlGroup", show.call_args.args[0][-1].split(","))
        row, = TC.history(state)
        self.assertEqual((row["cpu_s"], row["peak_memory_bytes"]), (2.5, 123456))

    def test_long_timeouts(self):
        for span, seconds in (("1w", 604800), ("1month", 2629800), ("1y", 31557600)):
            with self.subTest(span=span):
                self.props.update(InvocationID=span, TimeoutStartUSec=span)
                self.record()
                self.assertEqual(TC.history(self.root / "state", limit=1)[0]["line"]["wall_s"], seconds)

    def test_own_line_decides(self):
        self.assertEqual(self.record()["over"], {})
        for metric, below in (("wall_s", 3), ("cpu_s", 2), ("peak_memory_bytes", 123455)):
            with self.subTest(metric=metric):
                self.props["InvocationID"] = metric
                row = TC.record("rm-example.service", self.props, self.cg, self.root / "state",
                                now_monotonic=5, environ={"RM_TIMER_COST_LINE": json.dumps({metric: below})})
                self.assertIn(metric, row["over"])
        self.props["InvocationID"] = "equal"
        line = {"wall_s": 4, "cpu_s": 2.5, "peak_memory_bytes": 123456}
        row = TC.record("rm-other.service", self.props, self.cg, self.root / "state",
                        now_monotonic=5, environ={"RM_TIMER_COST_LINE": json.dumps(line)})
        self.assertFalse(row["over"])
        self.assertIsNone(row["line"].get("unused"))
        self.assertIsNone(TC.line_of(dict(self.props, TimeoutStartUSec="infinity", MemoryMax="infinity"), {})["wall_s"])

    def test_kernel_ceiling_touch_is_not_a_breach(self):
        # rm-ops-census 2026-12-16: peak 2147672064 on MemoryMax=2G, result success (reclaimable page cache
        # charged before reclaim); the kernel's own ceiling is only breached by an OOM kill or a clear overshoot.
        self.props.update(MemoryMax="2147483648", InvocationID="touch")
        (self.cg / "memory.peak").write_text("2147672064\n")
        self.assertEqual(self.record()["over"], {})
        self.props["InvocationID"] = "oom"
        row = TC.record("rm-example.service", self.props, self.cg, self.root / "state", now_monotonic=5.0,
                        environ={"SERVICE_RESULT": "oom-kill"})
        self.assertIn("peak_memory_bytes", row["over"])
        self.props["InvocationID"] = "far"
        (self.cg / "memory.peak").write_text(str(2147483648 * 11 // 10) + "\n")
        self.assertIn("peak_memory_bytes", self.record()["over"])
        self.props["InvocationID"] = "own"
        (self.cg / "memory.peak").write_text("2147672064\n")
        row = TC.record("rm-example.service", self.props, self.cg, self.root / "state", now_monotonic=5.0,
                        environ={"SERVICE_RESULT": "success",
                                 "RM_TIMER_COST_LINE": json.dumps({"peak_memory_bytes": 2147483648})})
        self.assertIn("peak_memory_bytes", row["over"])

    def test_breaches_reach_operations(self):
        self.props["MemoryMax"] = "100000"
        self.record()
        self.props["InvocationID"] = "other"
        self.record("rm-other.service")
        self.props.update(InvocationID="good", MemoryMax="200000")
        self.record()
        self.assertEqual(len(TC.pending(self.root / "state")), 2)
        import ops_watch as OW
        with patch.object(TC, "state_dir", return_value=self.root / "state"), \
                patch.object(OW, "live_store", return_value=False):
            point = OW.timer_cost_point()
        self.assertEqual(point["v"], 2)
        rules = json.loads(OW.rules_path().read_text())
        target = next(t for t in rules["targets"] if t["key"] == "timers.cost_over_line")
        self.assertTrue(target["alarm"])
        self.assertGreater(point["v"], target["value"])
        rules_file = self.root / "rules.json"
        rules_file.write_text(json.dumps(rules))
        env = dict(os.environ, RM_TIMER_COST_DIR=str(self.root / "state"),
                   RM_OPS_WATCH_DIR=str(self.root / "ops"), RM_OPS_WATCH_RULES=str(rules_file))
        run = subprocess.run([sys.executable, str(Path(TC.__file__).parent / "ops_watch.py"),
                              "run", "--family", "timers"], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        alarms = json.loads((self.root / "ops/alarms.json").read_text())
        alarm = next((a for key, a in alarms.items() if "timers.cost_over_line" in key), None)
        self.assertIsNotNone(alarm, alarms)
        self.assertIn("rm-example.service", alarm["title"])
        self.assertIn("123456", alarm["title"])
        TC.acknowledge("rm-example.service", self.root / "state")
        self.assertEqual([r["unit"] for r in TC.pending(self.root / "state")], ["rm-other.service"])

    def test_fleet_breaches_reach_operations(self):
        import ops_watch as OW
        self.props["MemoryMax"] = "100000"
        remote = self.record()
        remote["host"] = "OtherHost"
        with patch.object(TC, "state_dir", return_value=self.root / "state"), \
                patch.object(OW, "live_store", return_value=True), \
                patch.object(OW, "timer_cost_remote", return_value=[remote]) as ask, \
                patch.object(OW, "load_hosts", return_value=[("here", "local", None), ("other", "OtherHost", "other-wsl")]):
            point = OW.timer_cost_point()
        self.assertEqual(point["v"], 2)
        ask.assert_called_once_with("other-wsl")
        self.assertIn("OtherHost", point["x"]["why"])
        with patch.object(TC, "state_dir", return_value=self.root / "state"), \
                patch.object(OW, "live_store", return_value=False), \
                patch.object(OW, "timer_cost_remote") as ask:
            OW.timer_cost_point()
        ask.assert_not_called()
        TC.acknowledge("rm-example.service", self.root / "state")
        with patch.object(TC, "state_dir", return_value=self.root / "state"), \
                patch.object(OW, "live_store", return_value=True), \
                patch.object(OW, "timer_cost_remote", side_effect=OSError("host unavailable")), \
                patch.object(OW, "load_hosts", return_value=[("other", "OtherHost", "other-wsl")]):
            self.assertEqual(OW.timer_cost_point()["m"], "UNMEASURED")

    def test_missing_is_not_zero(self):
        (self.cg / "cpu.stat").unlink()
        (self.cg / "memory.peak").unlink()
        self.props.update(CPUUsageNSec="[not set]", MemoryPeak="[not set]")
        with self.assertRaises(ValueError):
            self.record()
        self.props.update(CPUUsageNSec="0", MemoryPeak="123456")
        self.assertEqual(self.record()["cpu_s"], 0)

    def test_hooks_cover_timer_jobs(self):
        folder = Path(TC.__file__).parent / "systemd"
        for timer in folder.rglob("*.timer"):
            target = next((s.split("=", 1)[1].strip() for s in timer.read_text().splitlines()
                           if s.startswith("Unit=")), timer.with_suffix(".service").name)
            candidates = [folder / (target + ".d/50-timer-cost.conf")]
            candidates += [folder / (target[:i+1] + ".service.d/50-timer-cost.conf")
                           for i, c in enumerate(target) if c == "-"]
            hooks = [p for p in candidates if p.exists()]
            self.assertTrue(hooks, target)
            body = hooks[0].read_text()
            self.assertNotIn("CPUAccounting", body)   # systemd 259 removed the option: it warns on every unit start
            self.assertIn("MemoryAccounting=yes", body)
            self.assertIn("ExecStopPost=-/home/mandrake/ClaudeWork/python/py", body)
            self.assertIn("timer_cost.py record %n", body)
        import publish
        import shared_lists
        repo = Path(TC.__file__).resolve().parents[3]
        test_rel = "src/RimMandrake/Utils/selftest_timer_cost.py"
        rows = [c for c in shared_lists.need_pipeline_tests(repo)["tests"] if c["test"] == test_rel]
        self.assertEqual(len(rows), 1, rows)
        for probe, added in (("src/RimMandrake/Utils/systemd/new-job.timer", True),
                             ("src/RimMandrake/Utils/systemd/rm-deadman.timer", False)):
            selected = [c["test"] for c, _ in publish.pipeline_delta(
                str(self.root), rows, [probe], {probe} if added else set(), {}, str(repo))]
            self.assertEqual(selected, [test_rel], (probe, rows[0]))


def run_case(name):
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([TimerCostTests(name)]))
    if not result.wasSuccessful():
        raise AssertionError(name)


def t_records_each_run():
    run_case("test_records_each_run")
    run_case("test_record_cli_uses_control_group")


def t_own_line_decides():
    run_case("test_own_line_decides")
    run_case("test_long_timeouts")


def t_kernel_ceiling_touch_is_not_a_breach():
    run_case("test_kernel_ceiling_touch_is_not_a_breach")


def t_breaches_reach_operations():
    run_case("test_breaches_reach_operations")


def t_fleet_breaches_reach_operations():
    run_case("test_fleet_breaches_reach_operations")


def t_missing_is_not_zero():
    run_case("test_missing_is_not_zero")


def t_hooks_cover_timer_jobs():
    run_case("test_hooks_cover_timer_jobs")


def main():
    t_records_each_run()
    t_own_line_decides()
    t_kernel_ceiling_touch_is_not_a_breach()
    t_breaches_reach_operations()
    t_fleet_breaches_reach_operations()
    t_missing_is_not_zero()
    t_hooks_cover_timer_jobs()


if __name__ == "__main__":
    main()
