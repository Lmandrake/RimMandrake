#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_FIX_CERTIFICATE_RUN_STAMPS_UNBUILT_TESTS_AS_FAIL (filed 2026-11-29 by the Pyrelands 0.2.0
blind cycle 1 judge: `maturation.py certificate Pyrelands --to in_game --run` overwrote the stamps of three tests that the
table itself records as "specified, not built (Stage 3)", {"ran": false}, with {"ran": true, "rc": 2, "result": "FAIL",
"last": "python3: can't open file ... No such file or directory"}: a test that could not be looked at read as a failed one).

    python3 src/RimMandrake/rimflow/acceptance/guard_certificate_missing_file_accept.py      # "PASS 8/8" when built

THE CONTRACT IT ADDS to `judge_certificate.run_offline(root, mod, runner, now, resume)`: a test whose command names a
script (its first word ending in .py) that does not exist under root is NOT run and NOT failed: its runs_today becomes
{"ran": false, "result": "UNRUN", "why": "command file missing: <path>", "build", "command", "at"} and its id goes in the
returned "unrun" list, never in "failed". A test whose file exists keeps today's behaviour (rc 0 PASS, rc != 0 FAIL), and
a command that names no .py file (a `-c` one-liner) still runs.
Exit 0 when every check passes.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.dirname(HERE)
sys.path.insert(0, RIMFLOW)
MOD = "FixtureMod"
RESULTS = []


def check(ok, what):
    RESULTS.append(bool(ok))
    print(("ok    " if ok else "FAIL  ") + what)


def tpath(root):
    return os.path.join(root, "design/concepts", MOD, "version/test_table.json")


def fixture(root):
    for d in ("design/concepts/%s/version" % MOD, "src"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    open(os.path.join(root, "src", "t_green.py"), "w").write("import sys\nprint('PASS')\nsys.exit(0)\n")
    open(os.path.join(root, "src", "t_red.py"), "w").write("import sys\nprint('FAIL: red')\nsys.exit(1)\n")
    py = sys.executable
    tests = {
        "T_GREEN": {"kind": "offline", "file": "src/t_green.py", "reads": [], "command": "%s src/t_green.py" % py},
        "T_RED": {"kind": "offline", "file": "src/t_red.py", "reads": [], "command": "%s src/t_red.py" % py},
        "T_UNBUILT": {"kind": "offline", "file": "src/t_unbuilt.py", "reads": [], "command": "python3 src/t_unbuilt.py",
                      "runs_today": {"ran": False, "why": "specified, not built (Stage 3)"}},
        "T_ONE_LINER": {"kind": "offline", "file": "", "reads": [], "command": "%s -c \"print('one liner ok')\"" % py},
    }
    for k, v in tests.items():
        v["id"] = k
    json.dump({"mod": MOD, "version": "0.1.0", "tests": tests, "bars": []}, open(tpath(root), "w"), indent=1)


def main():
    import judge_certificate as JC
    with tempfile.TemporaryDirectory(prefix="cert_missing_") as root:
        fixture(root)
        out = JC.run_offline(root, MOD, now="2026-11-29T00:00:00Z")
        t = json.load(open(tpath(root)))["tests"]
        u = t["T_UNBUILT"].get("runs_today") or {}
        check(u.get("ran") is False, "a test whose file is missing is stamped ran: false (got %r)" % u.get("ran"))
        check(u.get("result") == "UNRUN", "its result is UNRUN, never FAIL (got %r)" % u.get("result"))
        check("missing" in str(u.get("why", "")) and "src/t_unbuilt.py" in str(u.get("why", "")),
              "its why names the missing file (got %r)" % u.get("why"))
        check("T_UNBUILT" not in out.get("failed", []), "it is not in the failed list (got %r)" % out.get("failed"))
        check("T_UNBUILT" in out.get("unrun", []), "it is in the unrun list (got %r)" % out.get("unrun"))
        check((t["T_GREEN"].get("runs_today") or {}).get("result") == "PASS", "a green test with its file still PASSes")
        check((t["T_RED"].get("runs_today") or {}).get("result") == "FAIL" and "T_RED" in out.get("failed", []),
              "a red test with its file still FAILs")
        check((t["T_ONE_LINER"].get("runs_today") or {}).get("result") == "PASS", "a command naming no .py file still runs")
    n, ok = len(RESULTS), sum(RESULTS)
    print(("PASS %d/%d" if ok == n else "FAIL %d/%d") % (ok, n))
    return 0 if ok == n else 1


if __name__ == "__main__":
    sys.exit(main())
