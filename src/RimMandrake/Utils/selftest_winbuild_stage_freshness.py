#!/usr/bin/env python3
"""Actual Windows compilation plus failure/retry protocol for content-led rebuilding."""
import contextlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import winbuild as W


class Freshness(unittest.TestCase):
    def test_native_same_second_change_restore(self):
        with tempfile.TemporaryDirectory() as repo, tempfile.TemporaryDirectory(
                prefix="winbuild-freshness-", dir=W.BUILD_ROOT) as build:
            root = Path(repo)
            src = root / "src" / "Probe"
            src.mkdir(parents=True)
            (root / "src/Directory.Build.props").write_text("<Project />")
            (root / "src/Directory.Build.targets").write_text("<Project />")
            project = src / "Probe.csproj"
            project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
                               '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
                               '</PropertyGroup></Project>')
            program = src / "Program.cs"
            original_rsync = W.rsync_stage

            def coarse(rels, stage, cwd, excl=()):
                result = original_rsync(rels, stage, cwd, excl)
                output = Path(stage) / "src/Probe/obj/Release/net8.0/Probe.dll"
                # A measured previous compiler output gives the same-second
                # collision; no assumed clock granularity, future time or sleep.
                if output.exists():
                    previous_second = int(output.stat().st_mtime)
                    os.utime(Path(stage) / "src/Probe/Program.cs",
                             (previous_second, previous_second))
                return result

            results = []
            with contextlib.ExitStack() as stack:
                for name, value in {"ROOT": repo, "BUILD_ROOT": build,
                                    "LOCK_DIR": str(root / "locks"),
                                    "_ce_snapshot": lambda scope=None: None,
                                    "source_sha": lambda paths: ("0" * 40, False),
                                    "rsync_stage": coarse}.items():
                    stack.enter_context(patch.object(W, name, value))
                for value, extra in ((1, ()), (2, ()), (2, ("-t:Rebuild",)), (1, ())):
                    program.write_text('System.Console.WriteLine(%d);' % value)
                    rc, record = W.stage_build(str(project), extra=extra)
                    self.assertEqual(rc, 0)
                    dll = Path(record["stage"]) / "src/Probe/bin/Release/net8.0/Probe.dll"
                    executed = W.run_interop_captured([W.dotnet_exe(), W.win(str(dll))],
                                                      capture_output=True, text=True, timeout=60)
                    self.assertEqual(executed.returncode, 0, executed.stderr)
                    results.append(int(executed.stdout.strip()))
                # Recreate an already-stale cache written by the old winbuild:
                # actual mutant DLL2, restored source1 already checksum-copied,
                # and legacy BUILD_SOURCE.json without freshness provenance.
                program.write_text('System.Console.WriteLine(2);')
                rc, record = W.stage_build(str(project), extra=["-t:Rebuild"])
                self.assertEqual(rc, 0)
                program.write_text('System.Console.WriteLine(1);')
                self.assertEqual(coarse(["src/Probe/"], record["stage"], repo,
                                        ["--exclude", "obj/", "--exclude", "bin/"]).returncode, 0)
                (Path(record["stage"]) / "BUILD_SOURCE.json").write_text('{"source_sha":"legacy"}')
                rc, migrated = W.stage_build(str(project))
                self.assertEqual(rc, 0)
                executed = W.run_interop_captured([W.dotnet_exe(), W.win(str(dll))],
                                                  capture_output=True, text=True, timeout=60)
                self.assertEqual(executed.returncode, 0, executed.stderr)
                results.append(int(executed.stdout.strip()))
            print("native same-second decisions: expected=[1, 2, 2, 1, 1] observed=%r worst=%d limit=0 cases=5" %
                  (results, sum(a != b for a, b in zip(results, (1, 2, 2, 1, 1)))))
            self.assertEqual(results, [1, 2, 2, 1, 1])

    def protocol(self, batches, compiler_results, rounds=1, cache=None):
        """Real stage orchestration; only transport/compiler results are supplied."""
        with tempfile.TemporaryDirectory() as repo:
            root = Path(repo)
            source = root / "src/Probe"
            source.mkdir(parents=True)
            project = source / "Probe.csproj"
            project.write_text('<Project><ItemGroup><EmbeddedResource Include="schema.txt;Assets/**/*.txt" />'
                               '</ItemGroup></Project>')
            if cache:
                stage = root / "build/Probe"
                stage.mkdir(parents=True)
                (stage / "src/Probe").mkdir(parents=True)
                (stage / "src/Probe/Probe.csproj").write_text(project.read_text())
                if cache == "legacy":
                    (stage / "BUILD_SOURCE.json").write_text('{"source_sha":"legacy"}')
            calls, records = [], []
            batches = iter(batches)
            compiler_results = iter(compiler_results)

            def sync(*args):
                rc, output = next(batches)
                return types.SimpleNamespace(returncode=rc, stdout=output, stderr="")

            def compile_(proj, cwd, config, extra):
                calls.append(extra)
                return next(compiler_results)

            with contextlib.ExitStack() as stack:
                for name, value in {"ROOT": repo, "BUILD_ROOT": str(root / "build"),
                                    "LOCK_DIR": str(root / "locks"), "win": lambda p: p,
                                    "_ce_snapshot": lambda scope=None: None,
                                    "source_sha": lambda paths: ("0" * 40, False),
                                    "rsync_stage": sync, "run_dotnet": compile_,
                                    "built_outputs": lambda stage, since: []}.items():
                    stack.enter_context(patch.object(W, name, value))
                stack.enter_context(patch.object(W.time, "sleep", lambda seconds: None))
                for _ in range(rounds):
                    records.append(W.stage_build(str(project)))
            return calls, records

    def test_compile_input_changes_force_rebuild(self):
        for change in ("Program.cs", "Probe.csproj", "Directory.Build.targets", "lib.dll",
                       "schema.txt", "Assets/schema.txt", "Assets/nested/schema.txt",
                       "*deleting   src/Probe/Removed.cs"):
            with self.subTest(change=change):
                line = change if change.startswith("*deleting") else ">f+++++++++ src/Probe/" + change
                calls, _ = self.protocol([(0, line + "\n")], [0])
                self.assertIn("-t:Rebuild", calls[0])
        for output in ("", ">f+++++++++ src/Probe/README.md\n"):
            calls, _ = self.protocol([(0, output)], [0])
            self.assertNotIn("-t:Rebuild", calls[0])

    def test_pending_input_changes_survive_failure(self):
        changed = ">f+++++++++ src/Probe/Program.cs\n"
        # Partial retry output cannot be replaced by the final no-op's stdout.
        calls, _ = self.protocol([(24, changed), (0, "")], [0])
        self.assertIn("-t:Rebuild", calls[0])
        # Failed compiler retains a request through unchanged staging; success clears it.
        calls, _ = self.protocol([(0, changed), (0, ""), (0, "")], [1, 0, 0], rounds=3)
        self.assertEqual(["-t:Rebuild" in call for call in calls], [True, True, False])
        # Nontransient partial rsync also leaves its request for the next invocation.
        calls, records = self.protocol([(23, changed), (0, "")], [0], rounds=2)
        self.assertEqual(records[0][0], 23)
        self.assertIn("-t:Rebuild", calls[0])


    def test_legacy_cache_rebuilds_once(self):
        for cache in ("legacy", "missing provenance"):
            with self.subTest(cache=cache):
                calls, _ = self.protocol([(0, ""), (0, "")], [0, 0], rounds=2, cache=cache)
                self.assertEqual(["-t:Rebuild" in call for call in calls], [True, False])


def t_native_same_second_change_restore():
    Freshness().test_native_same_second_change_restore()


def t_compile_input_changes_force_rebuild():
    Freshness().test_compile_input_changes_force_rebuild()


def t_pending_input_changes_survive_failure():
    Freshness().test_pending_input_changes_survive_failure()


def t_legacy_cache_rebuilds_once():
    Freshness().test_legacy_cache_rebuilds_once()


def main():
    failures = 0
    for check in (t_native_same_second_change_restore, t_compile_input_changes_force_rebuild,
                  t_pending_input_changes_survive_failure, t_legacy_cache_rebuilds_once):
        try:
            check()
            print("PASS " + check.__name__)
        except Exception as error:
            failures += 1
            print("FAIL " + check.__name__ + ": " + repr(error))
    print("content freshness worst=%d failed promises limit=0 cases=4" % failures)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
