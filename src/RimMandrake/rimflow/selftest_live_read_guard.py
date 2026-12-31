#!/usr/bin/env python3
"""selftest_live_read_guard.py -- under the door's flag, a test that reads the live machine fails at its first run.

Item RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR (design/specs/2026-11-29-one-control-store/options.md §5.1;
census.md table 5: 3 tests red from the live load in 7 days). The flag is test_process.DOOR_MARK; ./publish sets it on
each check it runs. Under it the readers of the machine load, of the live account and of a live game raise
test_process.TestReadLiveState, whose text starts "TEST READ LIVE STATE". A reading that the test brings (a stub, a
fake switcher, a fake bridge port) passes.
"""
import ast
import os
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
for p in (str(HERE), str(UTILS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import machine_line as ML  # noqa: E402
import test_process as TP  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def refused(fn):
    """-> the refusal text when fn raised TestReadLiveState, else None."""
    try:
        fn()
    except TP.TestReadLiveState as e:
        return str(e)
    return None


def door():
    return patch.dict(os.environ, {TP.DOOR_MARK: "1"})


def t_the_load_reader_refuses_under_the_door():
    with door():
        why = refused(ML.read_local)
        check(bool(why) and why.startswith("TEST READ LIVE STATE: ") and "load" in why,
              "machine_line.read_local under the door's flag raises TEST READ LIVE STATE (%r)" % why)
        check(refused(ML.loadavg) is not None, "machine_line.loadavg under the door's flag raises")
        r = ML.read_local(getloadavg=lambda: (1.0, 2.0, 3.0), cpu_count=lambda: 4)
        check(r == {"load1": 1.0, "load5": 2.0, "load15": 3.0, "cores": 4}, "a reading the test brings passes: %r" % r)
        with patch.object(os, "getloadavg", return_value=(5.0, 6.0, 7.0)):
            check(ML.loadavg() == (5.0, 6.0, 7.0), "a stubbed os.getloadavg passes")
    with patch.dict(os.environ, {TP.DOOR_MARK: ""}):
        check("load1" in ML.read_local() and len(ML.loadavg()) == 3, "without the flag the live load reads")
    # a test that stubs the load before it imports the code (a module-level fixture) passes too
    import subprocess
    r = subprocess.run([sys.executable, "-c", "import os; os.getloadavg = lambda: (1.0, 2.0, 3.0); import machine_line; "
                        "print(machine_line.loadavg())"], cwd=str(HERE), capture_output=True, text=True,
                       # budget: danger=a hung child holds the door; evidence=none measured; longest=1s (one measured run)
                       env=dict(os.environ, **{TP.DOOR_MARK: "1"}), timeout=60)
    check(r.returncode == 0 and r.stdout.strip() == "(1.0, 2.0, 3.0)",
          "a stub set before machine_line is imported passes (%s)" % (r.stdout + r.stderr).strip()[-200:])


def t_no_other_code_reads_the_load():
    """os.getloadavg is called only in machine_line: every reader of the load is guarded there."""
    root = HERE.parent
    calls = []
    for sub in ("rimflow", "Utils", "contracts"):
        for f in sorted((root / sub).rglob("*.py")):
            if f.name.startswith("selftest") or "acceptance" in f.parts or f.name == "machine_line.py":
                continue
            try:
                tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
            except (SyntaxError, UnicodeDecodeError, OSError):
                continue
            for n in ast.walk(tree):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "getloadavg"
                        and isinstance(n.func.value, ast.Name) and n.func.value.id == "os"):
                    calls.append("%s:%d" % (f.relative_to(root), n.lineno))
    check(not calls, "no code but machine_line calls os.getloadavg (found: %s)" % (", ".join(calls) or "none"))


def t_the_account_reader_refuses_under_the_door():
    import account_live as AL
    with door(), patch.dict(os.environ, {"RM_CLAUDE_ACCOUNT": ""}):
        check(refused(AL.read) is not None, "account_live.read of the live switcher under the door's flag raises")
        check(refused(lambda: AL.read(target="SteveDesktop")) is not None,
              "account_live.read of another machine under the door's flag raises")
        ans = AL.read(run=lambda argv, timeout: (0, '{"ok": true, "live": "fixture"}'))
        check(AL.name_of(ans) == "fixture", "a switcher the test brings passes: %r" % (ans,))
    import tempfile
    with tempfile.TemporaryDirectory() as directory, door(), patch.dict(os.environ, {"RM_CLAUDE_ACCOUNT": ""}):
        switcher = Path(directory) / "switcher"
        switcher.write_text("#!/bin/sh\nprintf '%s\\n' '{\"ok\": true, \"live\": \"explicit-fixture\"}'\n", encoding="utf-8")
        switcher.chmod(0o700)
        answer = AL.read(exe_path=str(switcher))
        check(AL.name_of(answer) == "explicit-fixture", "an explicit fixture executable passes: %r" % answer)
    with door(), patch.dict(os.environ, {"RM_CLAUDE_ACCOUNT": "/nonexistent/fake-switcher"}):
        check(refused(AL.read) is None, "a fake switcher named by RM_CLAUDE_ACCOUNT passes")


def t_the_game_reader_refuses_under_the_door():
    import rimbridge_client as RB
    with door():
        for port in (RB.DEFAULT_PORT, RB.DEFAULT_PORT + 1):
            with patch.object(RB.socket, "create_connection") as connect:
                connect.return_value.settimeout.side_effect = TP.TestReadLiveState("socket already open")
                why = refused(lambda: RB.RimBridge(port=port).connect())
                check(why is not None and not connect.called,
                      "the door refuses live bridge port %d before opening a socket" % port)
        b = RB.RimBridge(port=1, connect_timeout=0.2)     # budget: fixture
        try:
            b.connect()
            got = None
        except TP.TestReadLiveState as e:
            got = e
        except Exception:           # noqa: BLE001  the fake port is closed: any socket error is the fake's
            got = None
        check(got is None, "a connect to a test's own port is not refused by the guard")


def t_the_door_sets_the_flag():
    import publish
    planted = {k: "planted-%s" % k for k in publish.GAME_CHOICE + publish.LEDGER_IDENTITY + ("RM_RUN_ACCOUNT",)}
    with patch.dict(os.environ, planted):
        env = publish.door_env()
    check(env.get(TP.DOOR_MARK) == "1", "publish.door_env carries %s=1" % TP.DOOR_MARK)
    check(not any(k in env for k in publish.GAME_CHOICE), "publish.door_env still drops the game choice")
    check(not any(k in env for k in publish.LEDGER_IDENTITY), "publish.door_env still drops the ledger identity")
    check("RM_RUN_ACCOUNT" not in env,
          "publish.door_env drops the account of the run that publishes: a check's own launch reads no live account")


def main():
    for t in (t_the_load_reader_refuses_under_the_door, t_no_other_code_reads_the_load, t_the_account_reader_refuses_under_the_door,
              t_the_game_reader_refuses_under_the_door, t_the_door_sets_the_flag):
        try:
            t()
        except Exception as e:      # noqa: BLE001  a crash of one case is its FAIL, the others still run
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
