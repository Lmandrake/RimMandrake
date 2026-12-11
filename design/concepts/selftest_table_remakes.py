#!/usr/bin/env python3
"""Regression cases for the locked-table remakes. No game or offline suites run."""
import ast
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CONCEPTS = ROOT / "design/concepts"
RIMFLOW = ROOT / "src/RimMandrake/rimflow"
sys.path.insert(0, str(RIMFLOW))

EK = CONCEPTS / "ExplosiveKnockback/version/pilot_throwaway/make_test_table.py"
FW = CONCEPTS / "FlowWorks/version/advance_scripts/make_table.py"
GSS = CONCEPTS / "GimmeSomeSlack/version/make_test_table.py"
GRF = CONCEPTS / "Graffiti/version/pilot_throwaway/make_test_table.py"
LS = CONCEPTS / "LeaningScrub/version/pilot_throwaway/make_test_table.py"
PYRE = CONCEPTS / "Pyrelands/version/pilot_throwaway/make_test_table.py"


def nodes(path):
    return ast.parse(path.read_text(), filename=str(path)).body


def execute(path, statements, scope):
    exec(compile(ast.Module(body=statements, type_ignores=[]), str(path), "exec"), scope)


def assignment(node, name):
    return isinstance(node, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id == name for target in node.targets
    )


class Remakes(unittest.TestCase):
    def remake(self, path, mod, bar, decider):
        import preflight

        version = CONCEPTS / mod / "version"
        expected = json.loads((version / "test_table.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            target = repo / path.relative_to(ROOT)
            target.parent.mkdir(parents=True)
            shutil.copyfile(path, target)
            for name in ("test_table.json", "locked_bars.json", "VERSION.json"):
                shutil.copyfile(version / name, repo / version.relative_to(ROOT) / name)
            (repo / "src/RimMandrake").mkdir(parents=True)
            (repo / "src/RimMandrake/rimflow").symlink_to(RIMFLOW)
            concept = repo / version.parent.relative_to(ROOT)
            for name in ("tree.json", "record.json", "scenes.json"):
                shutil.copyfile(version.parent / name, concept / name)
            for rel in (
                "src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackProof.cs",
                "src/RimMandrake/ExplosiveKnockback/validation.py",
                "design/RimMandrake/validation_holding/walk_defects_2026-11-14_graffiti.md",
            ):
                dest = repo / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dest)
            helper = CONCEPTS / "refresh_test_table.py"
            if helper.exists():
                shutil.copyfile(helper, repo / "design/concepts" / helper.name)

            def fake_run(root, command):
                self.assertEqual(Path(root), repo)
                return {"result": "PASS", "rc": 0, "seconds": 0, "last": ""}

            real_open = builtins.open
            def mock_open(path, *args, **kwargs):
                if path == "/tmp/fw_pilot/selftests.tsv":
                    return io.StringIO("")
                if path == "/tmp/fw_pilot/held_place.json":
                    return io.StringIO("[]")
                return real_open(path, *args, **kwargs)

            cwd = Path.cwd()
            chdir = os.chdir
            try:
                chdir(repo)
                with contextlib.ExitStack() as stack:
                    stack.enter_context(patch.object(sys, "argv", [str(target)] + ([tmp] if mod == "ExplosiveKnockback" else [])))
                    runner = stack.enter_context(patch.object(preflight, "run_command", side_effect=fake_run))
                    stack.enter_context(patch.object(builtins, "open", side_effect=mock_open))
                    stack.enter_context(patch.object(os, "chdir", side_effect=lambda _: chdir(repo)))
                    stack.enter_context(patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)))
                    stack.enter_context(patch.object(Path, "mkdir"))
                    real_write = Path.write_text
                    stack.enter_context(patch.object(Path, "write_text", lambda p, *a, **kw:
                        0 if p.suffix == ".txt" else real_write(p, *a, **kw)))
                    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                    sys.modules.pop("refresh_test_table", None)
                    try:
                        runpy.run_path(str(target), run_name="__main__")
                    except SystemExit as exc:
                        self.assertEqual(exc.code, 0)
                    self.assertTrue(runner.called)
            finally:
                os.chdir(cwd)
            table = json.loads((repo / version.relative_to(ROOT) / "test_table.json").read_text())
            self.assertEqual(table["version"], expected["version"])
            self.assertEqual([b["id"] for b in table["bars"]], [b["id"] for b in expected["bars"]])
            self.assertIn(decider, next(b for b in table["bars"] if b["id"] == bar)["decides"])
            self.assertTrue((repo / version.relative_to(ROOT) / "test_table.md").is_file())

    def test_knockback_carries_current_lock(self):
        self.remake(EK, "ExplosiveKnockback", "carried_thing_own_arc", "T_KERNEL_CARRY_OWN_PLAN")

    def test_flowworks_carries_geyser_bar(self):
        self.remake(FW, "FlowWorks", "inv_geyser_tub", "sc_geyser_tub")

    def test_graffiti_uses_current_split_scenes(self):
        self.remake(GRF, "Graffiti", "inv_breach_bias", "sc_breach_pick_read")

    def test_slack_carried_command_runs_unless_reusing(self):
        tid = "T_CORDS_UNDER_ITEMS_OFFLINE"
        path = "src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_cords_under_items.py"
        row = {"kind": "offline", "file": path, "command": "python3 " + path,
               "runs_today": {"ran": True, "rc": 0, "result": "PASS"}}
        copy = next(n for n in nodes(GSS) if isinstance(n, ast.For) and ast.unparse(n.iter) == "CARRIED")
        for args, expected in [([], "FAIL"), (["--reuse"], "PASS")]:
            with self.subTest(args=args):
                executed = []
                def run(argv):
                    executed.append(argv)
                    return {"ran": True, "rc": 1, "result": "FAIL"}

                scope = dict(tests={}, CARRIED=[tid], _committed={"tests": {tid: row}}, run=run,
                             sys=sys, os=os, _carried_runs={}, shlex=__import__("shlex"), reuse="--reuse" in args)
                with patch.object(sys, "argv", ["make_test_table.py", *args]):
                    execute(GSS, [copy], scope)
                self.assertEqual(scope["tests"][tid]["runs_today"]["result"], expected)
                self.assertEqual(executed, [] if args else [["python3", path]])

    def test_scrub_offline_entry_is_runnable_but_unmeasured(self):
        tree = nodes(LS)
        statements = [next(n for n in tree if isinstance(n, ast.FunctionDef) and n.name == "runnable")]
        statements += [n for n in tree if isinstance(n, ast.FunctionDef) and n.name == "offline_green"]
        statements += [n for n in tree if assignment(n, "ORDER") or assignment(n, "bars") or
                       isinstance(n, ast.For) and ast.unparse(n.target) == "bid"]
        tid = "sc_route_observer"
        bar = "route_observer"
        scope = dict(T={tid: {"kind": "offline", "stage": "4-5", "entry": "scene_route_observer",
                              "entry_exists": True, "runs_today": {"ran": False}}},
                     LOCKED=[bar], DEC={bar: [tid]}, SUP={}, LEAVES={}, INV={bar: {}}, held=[])
        execute(LS, statements, scope)
        self.assertTrue(scope["bars"][0]["every_decider_runnable_today"])
        self.assertFalse(scope["bars"][0]["offline_green_today"])

    def test_pyrelands_seeds_from_committed_table_when_output_is_missing(self):
        tree = nodes(PYRE)
        statements = [n for n in tree if isinstance(n, ast.FunctionDef) and n.name == "previous_table"]
        statements += [next(n for n in tree if assignment(n, "PREV"))]
        rel = "design/concepts/Pyrelands/version/test_table.json"
        committed = subprocess.check_output(["git", "show", "HEAD:" + rel], cwd=ROOT, text=True)
        os_stub = type("OS", (), {"path": type("Path", (), {"exists": staticmethod(lambda _: False)})})
        scope = dict(os=os_stub, json=json, subprocess=subprocess, V=rel.removesuffix("test_table.json"), VER="0.3.0")
        cwd = Path.cwd()
        try:
            os.chdir(ROOT)
            execute(PYRE, statements, scope)
        finally:
            os.chdir(cwd)
        self.assertEqual(scope["PREV"]["bars"], json.loads(committed)["bars"])
        self.assertIn("T_BURN_UPWIND_FIXTURE_OFFLINE", scope["PREV"]["tests"])


if __name__ == "__main__":
    unittest.main()
