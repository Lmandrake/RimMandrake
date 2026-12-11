#!/usr/bin/env python3
"""Offline: the GSS C# selftest holds winbuild.exclusive("GimmeSomeSlackSelfTest") from build through run
(RIMMANDRAKE_LOCK_GSS_SELFTEST_STAGE_SHARED_BY_EVERY_CLONE). Every clone stages it in the same D: folder; stage_build locks
only the compile, so one clone's running test held the DLL while another rebuilt it (MSB3027 "being used by another
process", 2026-11-16) or could run the other's half-copied build. Read from the source: main's body runs inside the lock."""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(os.path.dirname(HERE), "GimmeSomeSlack", "selftest_gimmesomeslack.py"), encoding="utf-8").read()
tree = ast.parse(src)


def winbuild_call(call, method):
    return (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name) and call.func.value.id == "winbuild"
            and call.func.attr == method)


def holds_lock(fn):
    for node in ast.walk(fn):
        if isinstance(node, ast.With):
            for item in node.items:
                call = item.context_expr
                if (winbuild_call(call, "exclusive") and call.args and isinstance(call.args[0], ast.Constant)
                        and call.args[0].value == "GimmeSomeSlackSelfTest"):
                    body = ast.Module(body=node.body, type_ignores=[])
                    calls = [c for c in ast.walk(body) if isinstance(c, ast.Call)]
                    if all(any(winbuild_call(c, method) for c in calls) for method in ("stage_build", "run_interop")):
                        return True
    return False


main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
ok = holds_lock(main)
print(("PASS" if ok else "FAIL") + " GSS selftest build and run both inside winbuild.exclusive('GimmeSomeSlackSelfTest')")
sys.exit(0 if ok else 1)
