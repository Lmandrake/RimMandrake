#!/usr/bin/env python3
"""Exercise the native wrapper's build reuse without invoking a real SDK."""
from pathlib import Path
import os
import subprocess
import tempfile
from unittest.mock import patch

import selftest_flowworks_stock as stock
import selftest_flowworks_sheet as sheet
import selftest_flowworks_trench_cover as trench


def main():
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp)
        source = room / "candidate"
        project = source / "src/SelfTest.csproj"
        project.parent.mkdir(parents=True)
        project.write_text("<Project/>")
        stage = room / "suite"
        stage.mkdir()

        def fake_dotnet(cmd, **kwargs):
            copied = Path(cmd[cmd.index("--project") + 1])
            assert copied.read_bytes() == project.read_bytes()
            build = copied.with_suffix(".built")
            if cmd[-1] == "First*":
                assert "--no-build" not in cmd
                build.touch()
            else:
                assert "--no-build" in cmd and build.is_file(), cmd
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with patch.multiple(stock, REPO=str(source), CSPROJ=str(project)), \
                patch.dict(os.environ, {"RM_NATIVE_DOTNET": "fixture-dotnet", "RM_FLOWWORKS_NATIVE_STAGE": str(stage)}), \
                patch.object(subprocess, "run", side_effect=fake_dotnet) as dotnet:
            for args in (["--only", "First*"], ["--no-build", "--only", "Second*"]):
                try:
                    stock.main(args)
                except SystemExit as exc:
                    assert exc.code == 0, exc
                else:
                    raise AssertionError("expected the wrapper to exit")
            assert dotnet.call_count == 2
            with patch.dict(os.environ, {"RM_FLOWWORKS_NATIVE_STAGE": str(room / "missing")}):
                try:
                    stock.main(["--no-build", "--only", "Second*"])
                except SystemExit as exc:
                    assert isinstance(exc.code, str) and "--no-build" in exc.code, exc
                else:
                    raise AssertionError("expected refusal for a missing native stage")
            assert dotnet.call_count == 2
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / 'candidate'
        project = source / 'src/Test.csproj'
        project.parent.mkdir(parents=True)
        project.write_text('<Project/>')
        calls = []
        def fake_native(command, **kwargs):
            calls.append(command)
            assert Path(command[command.index('--project') + 1]).is_file()
            miss = '--only' in command
            assert ('--no-build' in command) == miss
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
            assert all(command[-1] == 'Typo' for command in calls[1:])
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
