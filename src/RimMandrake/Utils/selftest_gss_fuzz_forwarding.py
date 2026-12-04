#!/usr/bin/env python3
"""Check that the Gimme Some Slack wrapper preserves the fuzz-only selector."""
from contextlib import nullcontext
from unittest.mock import patch

import selftest_gimmesomeslack as runner


def main():
    with patch.multiple(runner, sliced_rebuild_callers=lambda: 0,
                        probe_read_wiring=lambda: 0, selftest_cwd=lambda: "."):
        with patch.multiple(runner.winbuild, exclusive=lambda *_: nullcontext(),
                            stage_build=lambda *a, **kw: (0, None),
                            staged_win=lambda *a: "stage", dotnet_exe=lambda: "dotnet",
                            win=lambda path: path):
            for family, exit_code in (([], 1), (["cords"], 0)):
                with patch.object(runner.winbuild, "run_interop", return_value=exit_code) as run:
                    request = ["--fuzz-only", *family]
                    assert runner.main(["--no-export", *request]) == exit_code
                    assert run.call_args.args[0][-len(request):] == request, run.call_args
    print("PASS fuzz-only reaches the C# runner with or without a family")


if __name__ == "__main__":
    main()
