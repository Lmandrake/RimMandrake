#!/usr/bin/env python3
"""Selftest: prove_startup_types.py --selftest runs offline without connecting to the bridge.

prove_startup_types.py previously ran rb.resolve_endpoint() and S.connect() at module top level before
checking `"--selftest" in sys.argv`, so invoking `--selftest` offline raised RimBridgeError / ConnectionRefusedError
instead of exiting 0 with its offline selftest message. Exit 0 = all cases pass.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "prove_startup_types.py")


def main():
    env = dict(os.environ)
    # Point at an unreachable port so this fails even on a host with a live RimWorld bridge running.
    env["RIMBRIDGE_HOST"] = "127.0.0.1"
    env["GABP_SERVER_PORT"] = "1"
    env.pop("RM_GAME", None)
    pr = subprocess.run(
        [sys.executable, SCRIPT, "--selftest"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    ok_rc = pr.returncode == 0
    ok_msg = "OK" in pr.stdout
    ok = ok_rc and ok_msg
    print("%s prove_startup_types.py --selftest offline: rc=%d stdout=%r stderr=%r"
          % ("ok  " if ok else "FAIL", pr.returncode, pr.stdout.strip(), pr.stderr.strip()[:240]))
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
