#!/usr/bin/env python3
"""selftest_calm_release_reason_order.py - a calm or wild block ended by a load names the load, not the profile.

Danger guarded: since 205732fcb3 (2026-12-01) JawaBenchCompanionSafety.CurrentPolicy reads the campaign policy until the
profile snapshot matches the game, so right after a load it reads campaign on a test game. JawaBenchCalm.Active and
JawaBenchAwareness.WildTickPre asked the policy BEFORE the lease's own game check, so a load released the calm as
"campaign-profile" instead of "new-game" (Steve2, 2026-12-14: prove_three_tools calm.a_load_ends_it_and_read_says_so
FAIL, lastRelease=campaign-profile; the same row PASSed on ArchSmall 2026-11-23 before 205732fcb3). A reader of
lastRelease then hunts a profile fault that is not there. The check: in each of the two methods the lease's
Active(game, now) comes before the CurrentPolicy.WildSpawnerBlock release. Source shape; the live half is
prove_three_tools' row. Offline; exit 0 on pass.
"""
import os
import re
import sys

CS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "JawaBench.BridgeTools")
SITES = [("JawaBenchCalm.cs", r"private static bool Active\(double now\)", "Lease.Active("),
         ("JawaBenchAwareness.cs", r"private static bool WildTickPre\(\)", "Wild.Active(")]


def body(text, head):
    m = re.search(head, text)
    if not m:
        return None
    i = text.index("{", m.end())
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
    return None


bad = []
for fname, head, lease in SITES:
    b = body(open(os.path.join(CS, fname), encoding="utf-8").read(), head)
    if b is None:
        print("FAIL %s: method %s not found" % (fname, head))
        bad.append(fname)
        continue
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", b, flags=re.S)
    guard = re.search(r"if\s*\(\s*!" + re.escape(lease)
                      + r"Current\.Game,\s*(?:now|JawaBenchTpsWatchdog\.Now)\)\s*\)\s*return "
                      + ("true;" if lease == "Wild.Active(" else "false;"), code)
    li = guard.start() if guard else -1
    pi = code.find("CurrentPolicy.WildSpawnerBlock")
    ok = li >= 0 and pi >= 0 and li < pi
    print("%s %s: lease check at %d, profile check at %d" % ("ok  " if ok else "FAIL", fname, li, pi))
    if not ok:
        bad.append(fname)
awareness = open(os.path.join(CS, "JawaBenchAwareness.cs"), encoding="utf-8").read()
arm = body(awareness, r"internal static string EnsureGenerationHook\(string by\)")
if not arm or not re.search(r'EnsureInstalled\(\);\s*if \(GenerationHook\.StartsWith\("installed"\)\) return null;', arm):
    print("FAIL: an arm that triggers the early install must return before patching GeneratePawn again")
    bad.append("early install during arm")

print("selftest_calm_release_reason_order: %s" % ("FAIL" if bad else "PASS"))
sys.exit(1 if bad else 0)
