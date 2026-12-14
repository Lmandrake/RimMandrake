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
    ok = sweep_cases() and ok
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


def sweep_cases():
    """The sweep keeps the loaded game unless --new-game is given, and a failed jawa/startup_types exits 2, never 0
    (bridge code review 2026-12-13, startup-types-replaces-the-loaded-game)."""
    import tempfile
    sys.path.insert(0, HERE)
    import prove_startup_types as P
    P.OUT = os.path.join(tempfile.mkdtemp(prefix="selftest_startup_types_"), "sweep.json")
    good = {"success": True, "count": 1, "types": [{"typeName": "X.BiomeWorker", "modName": "M", "modPackageId": "m"}]}

    def fake(reply, ready=True):
        seen = []

        def call(tool, **p):
            seen.append(tool)
            if tool == "rimworld/get_ui_state":
                return {"success": True, "programState": "Playing" if ready else "Entry"}
            return reply if tool == "jawa/startup_types" else {"success": True}
        return call, seen

    def run(reply, new_game):
        call, seen = fake(reply)
        try:
            rc = P.sweep(call, new_game=new_game, lifecycle=lambda c: True)
        except SystemExit as e:
            rc = e.code
        return rc, seen
    rows = []
    rc, seen = run(good, False)
    rows.append(("no --new-game: the loaded game is read, never replaced", rc == 0
                 and "rimworld/start_debug_game_ready" not in seen, (rc, seen)))
    rc, seen = run(good, True)
    rows.append(("--new-game starts the quicktest game", rc == 0 and "rimworld/start_debug_game_ready" in seen, (rc, seen)))
    rc, seen = run({"success": False, "message": "boom"}, False)
    rows.append(("a failed jawa/startup_types exits 2 (UNMEASURED), not 0", rc == 2, (rc, seen)))
    call, seen = fake(good)
    def refused_start(tool, **params):
        if tool == "rimworld/start_debug_game_ready":
            seen.append(tool)
            return {"success": False, "message": "A game is already loaded."}
        return call(tool, **params)

    try:
        rc = P.sweep(refused_start, new_game=True, lifecycle=lambda c: True)
    except SystemExit as e:
        rc = e.code
    rows.append(("a refused start cannot sweep the already loaded game",
                 rc == 2 and seen == ["rimworld/start_debug_game_ready"], (rc, seen)))
    for name, ok, detail in rows:
        print("%s %s %s" % ("ok  " if ok else "FAIL", name, str(detail)[:300]))
    return all(ok for _, ok, _ in rows)


if __name__ == "__main__":
    sys.exit(main())
