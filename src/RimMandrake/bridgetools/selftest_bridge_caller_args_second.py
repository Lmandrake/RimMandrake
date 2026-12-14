"""selftest_bridge_caller_args_second.py - the caller-args census sees a tool named in a wrapper's second argument.

Bridge code review 2026-12-13, census-misses-tool-in-second-argument: selftest_bridge_caller_args read only calls whose
FIRST argument is a literal jawa/ name, so `_call(bridge, "jawa/spawn_pawn", kind=...)` (a wrapper that takes its client
first) was neither checked nor counted, and the census printed 0 mismatches over calls the companion refuses.
Offline: one temporary source file. Usage: selftest_bridge_caller_args_second.py [path of the census to test]
"""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "selftest_bridge_caller_args.py")
spec = importlib.util.spec_from_file_location("caller_args_under_test", target)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

src = '''def _call(bridge, tool, **kw):
    return bridge.call(tool, kw)
_call(S, "jawa/spawn_pawn", kind="RM_UtilityDigger", x=1)
S.call("jawa/map_info", {"mapId": 3})
_call("not a tool", "jawa/spawn_pawn", kind="x")
'''
fd, path = tempfile.mkstemp(suffix=".py")
try:
    with os.fdopen(fd, "w") as f:
        f.write(src)
    found = {(line, tool): sorted(keys) for line, tool, keys, _ in mod.calls_in(path)}
finally:
    os.remove(path)
want = {(3, "jawa/spawn_pawn"): ["kind", "x"], (4, "jawa/map_info"): ["mapId"]}
bad = [] if found == want else ["calls_in read %s, want %s" % (found, want)]
for b in bad:
    print("FAIL:", b)
print("selftest_bridge_caller_args_second: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
