#!/usr/bin/env python3
"""Exercise scene acceptance around real Git changes, without a game."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import runpy
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import scene
import scene_mutants
import scene_world
import scene_verdicts
from selftest_scene_judge import fixture, keep

MOD = "src/RimMandrake/FixtureMod"
SCRIPT = MOD + "/proof/one.py"
SOURCE = MOD + "/Source/Mod.cs"
TOOL = "src/RimMandrake/Utils/scene_core.py"
LOAD_TOOL = "src/RimMandrake/Utils/modcheck/quiet_site.py"
LINKED = "src/RimMandrake/_Shared/Shared.cs"
LEDGER = "infrastructure/state/ledger/events/BENCH.jsonl"
CONVERSATION = "conversations/one.md"
VERSION_DIR = "design/concepts/FixtureMod/version"
MUTANTS = VERSION_DIR + "/mutants.json"
BARS = VERSION_DIR + "/locked_bars.json"
OTHER_MOD = "src/RimMandrake/OtherMod/Source/Mod.cs"


class SceneIdentity(unittest.TestCase):
    def setUp(self):
        room = self.enterContext(TemporaryDirectory())
        self.root = Path(room)
        self.enterContext(patch.object(scene_world, "REPO", room))
        self.enterContext(patch.object(scene, "WORLD", scene_world.RealWorld()))
        self.enterContext(patch.object(scene_mutants, "REPO", room))
        self.enterContext(patch.dict(scene.LAUNCH))
        self.git("init", "-q", "-b", "main")
        files = {
            SCRIPT: "import scene\nprint('SCENE RAN', scene.LAUNCH['commit'])\nchange_during_scene()\n",
            MUTANTS: "{}\n",
            BARS: '{"ids":["test"]}\n',
            SOURCE: "class Original {}\n",
            LINKED: "class Shared {}\n",
            MOD + "/Assemblies/Mod.dll.srchash": (
                "# project: RimMandrake/FixtureMod/Source/Mod.csproj\n"
                + "0" * 64 + " ../../_Shared/Shared.cs\n"
            ),
            TOOL: "# scene tool\n",
            LOAD_TOOL: "# load-window tool\n",
            LEDGER: '{"event":"file"}\n',
            CONVERSATION: "First entry\n",
            OTHER_MOD: "class Other {}\n",
        }
        for path, content in files.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        self.git("add", "--", *files)
        self.git("commit", "-qm", "start")

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.root, capture_output=True, text=True, check=True, timeout=60,
        ).stdout.strip()

    def change(self, path, commit):
        with (self.root / path).open("a", encoding="utf-8") as stream:
            stream.write('{"event":"note"}\n' if path == LEDGER else "\nchanged\n")
        if commit:
            self.git("commit", "-qm", "change during scene", "--", path)

    def accept_during(self, path, commit):
        execute = runpy.run_path
        start = self.git("rev-parse", "HEAD")

        def run_script(*args, **kwargs):
            return execute(*args, init_globals={"change_during_scene": lambda: self.change(path, commit)}, **kwargs)

        output = StringIO()
        with patch.object(runpy, "run_path", run_script), redirect_stdout(output):
            code = scene.main(["accept", str(self.root / SCRIPT)])
        self.assertIn("SCENE RAN " + start, output.getvalue())
        if commit:
            self.assertNotEqual(self.git("rev-parse", "HEAD"), start)
        return code, output.getvalue()

    def test_unrelated_changes_keep_identity(self):
        for path in (LEDGER, CONVERSATION, OTHER_MOD):
            with self.subTest(path=path):
                code, output = self.accept_during(path, commit=True)
                self.assertEqual(code, 0, output)
                self.assertNotIn("has no identity", output)

    def test_input_changes_lose_identity(self):
        for path, commit in ((SOURCE, True), (LINKED, True), (LOAD_TOOL, True), (TOOL, False)):
            with self.subTest(path=path, commit=commit):
                code, output = self.accept_during(path, commit)
                self.assertEqual(code, 1, output)
                self.assertIn("has no identity", output)

    def judge_during(self, changed_path, change_before_judge):
        folder = self.root / ".git" / ("kept-before" if change_before_judge else "kept-after")
        folder.mkdir()
        world = scene._world()
        judge = scene._judge_module()
        judge_in_scene = []

        def run_script(*args, **kwargs):
            session = scene.Session(world, "ArchSmall", "archmagi.b", "b")
            self.assertEqual(Path(session.run_dir), folder)
            metadata = (folder / "run.json").read_text()
            plan, rows, receipts = fixture()
            receipts[0].update(commit=scene.LAUNCH["commit"], overlay="none", tainted=False,
                               arm="reference", build_kind="RELEASE", map_kind="settlement")
            receipts[0]["game"]["session"] = session.id
            keep(folder, (plan, rows, receipts))
            (folder / "run.json").write_text(metadata)
            import site_watch      # the close's quiet reading of a quiet site (scene.Session._site_reading)
            (folder / "site.json").write_text(json.dumps(site_watch.judge([site_watch.quiet_fixture()])))
            if change_before_judge:
                self.change(changed_path, commit=True)
            verdict = scene.judge(folder, checks=[{"id": "V", "verdict": "PASS", "text": "read"}])
            judge_in_scene.append((verdict.outcome, verdict.counts_for_bar, (folder / "verdict.json").exists()))
            if not change_before_judge:
                self.change(changed_path, commit=True)

        output = StringIO()
        with (patch.object(runpy, "run_path", run_script),
              patch.object(world, "run_dir", return_value=str(folder)),
              patch.object(scene_verdicts, "REPO", str(self.root)),
              redirect_stdout(output)):
            code = scene.main(["accept", str(self.root / SCRIPT)])
            if code == 0:
                self.assertTrue((folder / "verdict.json").is_file())
            after = judge.judge(folder)
        lines, _ = scene_verdicts.read(self.root, "FixtureMod")
        return code, output.getvalue(), judge_in_scene, after, lines, folder

    def test_changed_inputs_never_credit_a_kept_run(self):
        for before in (True, False):
            with self.subTest(change_before_judge=before):
                code, output, provisional, kept, lines, folder = self.judge_during(SOURCE, before)
                self.assertEqual(code, 1, output)
                self.assertIn("has no identity", output)
                self.assertEqual(provisional, [("SUCCESS", False, False)])
                self.assertFalse(kept.counts_for_bar)
                self.assertFalse(lines)
                self.assertFalse((folder / "verdict.json").exists())

    def test_unchanged_inputs_credit_a_kept_run_at_completion(self):
        code, output, provisional, kept, lines, folder = self.judge_during(LEDGER, False)
        self.assertEqual(code, 0, output)
        self.assertEqual(provisional, [("SUCCESS", False, False)])
        self.assertTrue(kept.counts_for_bar)
        self.assertTrue((folder / "verdict.json").is_file())
        self.assertEqual(len(lines), 1)
        self.assertIsNone(scene_verdicts.bar_refusal(lines[0]))

    def run_both_ways(self, changed_path, *, change_on_arm=1):
        start = self.git("rev-parse", "HEAD")
        execute = runpy.run_path
        arms = []

        def change():
            arms.append(scene.LAUNCH["commit"])
            scene.LAUNCH["run_dirs"].append("fake kept run folder")
            if len(arms) == change_on_arm:
                self.change(changed_path, commit=True)

        def run_script(*args, **kwargs):
            return execute(*args, init_globals={"change_during_scene": change}, **kwargs)

        mutant = {"kind": "live", "name": "planted", "change": "target", "bar": "test", "apply": {"plant": "planted"}}
        output = StringIO()
        with (
            patch.object(runpy, "run_path", run_script),
            patch.object(scene_mutants, "load", return_value={}),
            patch.object(scene_mutants, "lint", return_value=[]),
            patch.object(scene_mutants, "draw", return_value=mutant),
            patch.object(scene, "judge", return_value=SimpleNamespace(outcome="stub")),
            patch.object(scene_mutants, "_side", return_value={"run": "fake", "rands": []}),
            patch.object(scene_mutants, "judge_both_ways", return_value={"verdict": scene_mutants.KILLED, "why": "stub"}),
            patch.object(scene_mutants, "record") as record,
            redirect_stdout(output),
        ):
            code = scene.main(["both-ways", str(self.root / SCRIPT)])
        return start, arms, code, output.getvalue(), record.call_count

    def test_both_ways_keeps_one_identity_after_a_note(self):
        start, arms, code, output, records = self.run_both_ways(LEDGER)
        self.assertEqual(code, 0, output)
        self.assertEqual(arms, [start, start])
        self.assertEqual(records, 1)

    def test_both_ways_stops_when_the_build_changes(self):
        for path in (SOURCE, MUTANTS, BARS):
            with self.subTest(path=path):
                start, arms, code, output, records = self.run_both_ways(path)
                self.assertEqual(code, 1, output)
                self.assertIn("has no identity", output)
                self.assertEqual(arms, [start])
                self.assertEqual(records, 0)

    def test_both_ways_refuses_a_comparison_after_second_arm_changes(self):
        start, arms, code, output, records = self.run_both_ways(SOURCE, change_on_arm=2)
        self.assertEqual(arms, [start, start])
        self.assertEqual(records, 0, output)
        self.assertEqual(code, 1, output)
        self.assertIn("has no identity", output)

    def test_unpublished_start_is_refused(self):
        published = self.git("rev-parse", "HEAD")
        self.change(CONVERSATION, commit=True)
        local = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", published)
        output = StringIO()
        with redirect_stdout(output):
            code = scene.main(["accept", str(self.root / SCRIPT)])
        self.assertEqual(code, 3, output.getvalue())
        self.assertIn("UNPUBLISHED", output.getvalue())
        self.assertNotIn("SCENE RAN", output.getvalue())
        self.git("update-ref", "refs/remotes/origin/main", local)
        code, output = self.accept_during(LEDGER, commit=False)
        self.assertEqual(code, 0, output)


class LargeInputSets(unittest.TestCase):
    """The comparison of a large input set (FlowWorks visit 1, 2026-12-07: 477 paths, ~35,200 characters) under
    Windows, where CreateProcess refuses a command line past 32,767 characters (WinError 206)."""

    LIMIT = 32767

    def test_large_input_sets_stay_under_the_command_line_limit(self):
        paths = ["src/RimMandrake/FixtureMod/northstar/%s_%03d.py" % ("long_input_name_" * 3, i) for i in range(500)]
        self.assertGreater(sum(len(p) + 1 for p in paths), self.LIMIT)
        changed = paths[-1]
        for command, reported_change in (("status", " M " + changed), ("diff", changed)):
            with self.subTest(command=command):
                calls = []

                def git(*args):
                    line = " ".join(["wsl.exe", "-d", "Ubuntu", "--exec", "git", "-C", "/home/x/clone"] + list(args))
                    calls.append(len(line))
                    if len(line) > self.LIMIT:
                        raise scene.Fault("COULD_NOT_LOOK", detail="git could not be run: [WinError 206] The filename or "
                                          "extension is too long")
                    asked = args[args.index("--") + 1:]
                    if args[0] == command and changed in asked:
                        return 0, reported_change + "\n"
                    return 0, ""

                out = scene._accept_changes(git, "0" * 40, paths)
                self.assertIn(changed, out)
                clean = scene._accept_changes(git, "0" * 40, paths[:-1])
                self.assertEqual(clean, "")
                self.assertTrue(calls and max(calls) <= self.LIMIT, calls)


def t_large_input_sets_stay_under_the_command_line_limit():
    return LargeInputSets("test_large_input_sets_stay_under_the_command_line_limit")


def t_unrelated_changes_keep_identity():
    return SceneIdentity("test_unrelated_changes_keep_identity")


def t_unpublished_start_is_refused():
    return SceneIdentity("test_unpublished_start_is_refused")


def t_input_changes_lose_identity():
    return SceneIdentity("test_input_changes_lose_identity")


def t_both_ways_keeps_one_identity_after_a_note():
    return SceneIdentity("test_both_ways_keeps_one_identity_after_a_note")


def t_both_ways_stops_when_the_build_changes():
    return SceneIdentity("test_both_ways_stops_when_the_build_changes")


def t_changed_inputs_never_credit_a_kept_run():
    return SceneIdentity("test_changed_inputs_never_credit_a_kept_run")


def t_unchanged_inputs_credit_a_kept_run_at_completion():
    return SceneIdentity("test_unchanged_inputs_credit_a_kept_run_at_completion")


def main():
    suite = unittest.TestSuite([
        t_changed_inputs_never_credit_a_kept_run(),
        t_unchanged_inputs_credit_a_kept_run_at_completion(),
        t_unrelated_changes_keep_identity(),
        t_input_changes_lose_identity(),
        t_both_ways_keeps_one_identity_after_a_note(),
        t_both_ways_stops_when_the_build_changes(),
        SceneIdentity("test_both_ways_refuses_a_comparison_after_second_arm_changes"),
        t_unpublished_start_is_refused(),
        t_large_input_sets_stay_under_the_command_line_limit(),
    ])
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


if __name__ == "__main__":
    raise SystemExit(main())
