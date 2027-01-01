#!/usr/bin/env python3
"""selftest_judges_read_only.py — a judge that is to read only, or to run no tool, cannot run another tool.

Measured 2027-01-01: `claude -p --dangerously-skip-permissions --allowed-tools Read` ran a shell command and wrote a
file. `--allowed-tools` only approves tools in advance, and the skip flag approves the rest. `--tools` takes the other
built-in tools away and `--strict-mcp-config` takes the MCP servers away. The art calibration judge is checked in
rimflow/selftest_art_calibration.py, which stages a case for it.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE / "northstar_driver"), str(HERE / "art_eval")]

FAILS = []


def ok(cond, what, got=None):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else f" :: {got}"))
    if not cond:
        FAILS.append(what)


def limited(argv, tools):
    return ("--tools" in argv and argv[argv.index("--tools") + 1] == tools and "--strict-mcp-config" in argv
            # --tools takes a list: the word after its value must be a flag, not one more tool
            and (argv.index("--tools") + 2 == len(argv) or argv[argv.index("--tools") + 2].startswith("--")))


def seen_by(module, attr, call):
    """The argv that `call` hands to module.attr, which is stubbed for the length of the call."""
    seen = []

    def stub(cmd, *a, **k):
        seen.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 1, "", "stub")

    real = getattr(module, attr)
    setattr(module, attr, stub)
    try:
        call()
    finally:
        setattr(module, attr, real)
    return seen[0] if seen else []


def main() -> int:
    from modcheck import judge as mj
    with tempfile.TemporaryDirectory() as d:
        argv = seen_by(mj.harness_run, "run", lambda: mj._run_claude("q", cwd=d))
        ok(limited(argv, "Read"), "the modcheck judge has the Read tool and no other", argv)

        import judge_cli as jc
        img = Path(d, "shot.png")
        img.write_bytes(b"\x89PNG")
        real_root, real_problem = jc.stage_root, jc.stage_problem
        jc.stage_root, jc.stage_problem = lambda: d, lambda *a: None
        try:
            run = jc.claude_runner("sonnet", 60)
            argv = seen_by(jc.harness_run, "run", lambda: run(lambda p: "look at " + p, str(img)))
        finally:
            jc.stage_root, jc.stage_problem = real_root, real_problem
        ok(limited(argv, "Read"), "the north-star picture judge has the Read tool and no other", argv)

        spec = importlib.util.spec_from_file_location("art_eval_runner", HERE / "art_eval" / "runner.py")
        ae = importlib.util.module_from_spec(spec)   # by path: other folders hold a `runner` module too
        spec.loader.exec_module(ae)
        for tools, what in (("Read", "the art judge that reads pictures has the Read tool and no other"),
                            ("", "the art judge asked for no tools has none")):
            argv = seen_by(ae.subprocess, "run", lambda: ae.call_claude("q", Path(d), "sonnet", tools=tools))
            ok(limited(argv, tools), what, argv)

    # A new launch that approves some tools under the skip flag, and limits none, has the same fault.
    unlimited = []
    for f in SRC.rglob("*.py"):
        if f.name.startswith(("selftest", "test_")):
            continue
        s = f.read_text(encoding="utf-8", errors="replace")
        if ('"--dangerously-skip-permissions"' in s and ('"--allowed-tools"' in s or '"--allowedTools"' in s)
                and '"--tools"' not in s):
            unlimited.append(str(f.relative_to(SRC)))
    ok(not unlimited, "no file approves tools under the skip flag without limiting them with --tools", unlimited)

    print(("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
