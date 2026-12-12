#!/usr/bin/env python3
"""Exercise the native wrapper's build reuse without invoking a real SDK."""
from pathlib import Path
import os
import subprocess
import tempfile
from unittest.mock import patch

import native_selftest
import selftest_flowworks_stock as stock
import selftest_flowworks_sheet as sheet
import selftest_flowworks_trench_cover as trench

SHEET_MODES = ['--sheet', '--hose-splice', '--hose-draw', '--hose-curves', '--hose-layouts', '--hose-fuzz']


def main():
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp)
        source = room / "candidate"
        project = source / "src/SelfTest.csproj"
        project.parent.mkdir(parents=True)
        project.write_text("<Project/>")
        trench_project = source / "src/TrenchSelfTest.csproj"
        trench_project.write_text("<Project/>")
        stage = room / "suite"
        stage.mkdir()

        def fake_dotnet(cmd, **kwargs):
            copied = Path(cmd[cmd.index("--project") + 1])
            assert copied.read_bytes() == project.read_bytes()
            build = copied.with_suffix(".built")
            if "--no-build" not in cmd:
                build.touch()
            else:
                assert build.is_file(), cmd
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with patch.multiple(stock, REPO=str(source), CSPROJ=str(project)), \
                patch.multiple(trench, REPO=str(source), CSPROJ=str(trench_project)), \
                patch.object(trench, 'wiring_checks', return_value=[(True, 'fixture')]), \
                patch.object(trench, 'mutant_selfcheck', return_value=[(True, 'fixture')]), \
                patch.dict(os.environ, {"RM_NATIVE_DOTNET": "fixture-dotnet", "RM_FLOWWORKS_NATIVE_STAGE": str(stage)}), \
                patch.object(subprocess, "run", side_effect=fake_dotnet) as dotnet:
            try:
                stock.main(["--only", "First*"])
            except SystemExit as exc:
                assert exc.code == 0, exc
            else:
                raise AssertionError("expected the wrapper to exit")
            # A second project built via native_selftest.run under the same RM_FLOWWORKS_NATIVE_STAGE
            # or via trench.main() must not wipe SelfTest's staged build.
            res = native_selftest.run(str(source), str(trench_project))
            assert res.returncode == 0
            try:
                trench.main()
            except SystemExit as exc:
                assert exc.code == 0, exc
            else:
                raise AssertionError("expected trench wrapper to exit")
            try:
                stock.main(["--no-build", "--only", "Second*"])
            except SystemExit as exc:
                assert exc.code == 0, exc
            else:
                raise AssertionError("expected the wrapper to exit")
            assert dotnet.call_count == 4
            with patch.dict(os.environ, {"RM_FLOWWORKS_NATIVE_STAGE": str(room / "missing")}):
                try:
                    stock.main(["--no-build", "--only", "Second*"])
                except SystemExit as exc:
                    assert isinstance(exc.code, str) and "--no-build" in exc.code, exc
                else:
                    raise AssertionError("expected refusal for a missing native stage")
                # trench.main() never uses --no-build and uses its own stage directory.
                try:
                    trench.main()
                except SystemExit as exc:
                    assert exc.code == 0, exc
                else:
                    raise AssertionError("expected trench wrapper to exit")
            assert dotnet.call_count == 5
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / 'candidate'
        project = source / 'src/Test.csproj'
        project.parent.mkdir(parents=True)
        project.write_text('<Project/>')
        calls = []
        bad_mode = None
        def fake_native(command, **kwargs):
            calls.append(command)
            assert Path(command[command.index('--project') + 1]).is_file()
            miss = '--only' in command
            assert ('--no-build' in command) == miss
            if miss and bad_mode and bad_mode in command:
                return subprocess.CompletedProcess(command, 0, 'UNEXPECTED PASS\n', '')
            return subprocess.CompletedProcess(command, 3 if miss else 0, 'PASS native mode\n', '')
        with patch.dict(os.environ, {'RM_NATIVE_DOTNET': 'fixture-dotnet'}), \
                patch.object(subprocess, 'run', side_effect=fake_native), \
                patch.multiple(sheet, REPO=str(source), CSPROJ=str(project)):
            try:
                sheet.main()
            except SystemExit as error:
                assert error.code == 0
            else:
                raise AssertionError('sheet wrapper did not exit')
            assert len(calls) == 7
            assert '--sheet' in calls[0]
            assert [command[command.index('--') + 1] for command in calls[1:]] == SHEET_MODES
            assert all(command[-1] == 'Typo' for command in calls[1:])
            bad_mode = '--hose-fuzz'
            try:
                sheet.main()
            except SystemExit as error:
                assert isinstance(error.code, str) and '--hose-fuzz' in error.code and 'expected 3' in error.code, error
            else:
                raise AssertionError('sheet wrapper accepted a non-3 empty filter exit code')
            bad_mode = None
        calls.clear()
        with patch.dict(os.environ, {'RM_NATIVE_DOTNET': 'fixture-dotnet'}), \
                patch.object(subprocess, 'run', side_effect=fake_native), \
                patch.multiple(trench, REPO=str(source), CSPROJ=str(project)), \
                patch.object(trench, 'wiring_checks', return_value=[(True, 'fixture')]), \
                patch.object(trench, 'mutant_selfcheck', return_value=[(True, 'fixture')]):
            try:
                trench.main()
            except SystemExit as error:
                assert error.code == 0
            else:
                raise AssertionError('trench wrapper did not exit')
            assert len(calls) == 1
    print('PASS native sheet modes and trench route')
    print("PASS native stage reuse")


if __name__ == "__main__":
    main()
