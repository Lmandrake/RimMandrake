#!/usr/bin/env python3
"""Selftest for the bridge raid tools (page: design/specs/2026-12-17-bridge-raid-tools/boundary.md).

Source checks over JawaBenchRaidTools.cs, the jawa/fire_raid block of JawaBenchEventTools.cs, the safety and run-lock
tables and HOOKS.md. Each t_<promise> runs its check on the real source and on a planted fault of it: the real source
must pass and the plant must fail, so no check is blind. Prints PASS/FAIL per promise; exit 0 when all pass."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BT = os.path.join(HERE, "..", "bridgetools")
JB = os.path.join(BT, "JawaBench.BridgeTools")
sys.path.insert(0, HERE)


def rd(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


RAID = rd(JB, "JawaBenchRaidTools.cs")
EVENT = rd(JB, "JawaBenchEventTools.cs")
SAFETY = rd(JB, "JawaBenchSafetyCore.cs")
RUNLOCK = rd(JB, "JawaBenchRunLockCore.cs")
HOOKS = rd(BT, "HOOKS.md")

# The 1.6 defNames, read from the game's defs for this page (Core, Royalty, Anomaly) on 2026-12-17.
INCIDENTS = {"RaidEnemy", "RaidFriendly", "Infestation", "MechCluster", "ShamblerAssault", "PsychicRitualSiege"}
STRATEGIES = {"EmergeFromWater", "ImmediateAttack", "ImmediateAttackBreaching", "ImmediateAttackBreachingSmart",
              "ImmediateAttackFriendly", "ImmediateAttackSappers", "ImmediateAttackSmart", "PsychicRitualSiege",
              "ShamblerAssault", "Siege", "StageThenAttack"}


def tool_block(src, name):
    i = src.find('"%s"' % name)
    if i < 0:
        return None
    j = src.find("[Tool(", i)
    return src[i: j if j > 0 else len(src)]


def description(block):
    m = re.search(r'Description\s*=\s*((?:\s*"(?:[^"\\]|\\.)*"\s*\+?)+)', block or "")
    return "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))) if m else ""


def check_refusals(raid):
    bad = []
    for name in ("jawa/raid_catalog", "jawa/raid_trace", "jawa/screen_cells"):
        d = description(tool_block(raid, name))
        if not re.search(r"\bRefuses?\b|\bREFUSES\b|refused", d):
            bad.append(name + ": no refusal named")
    for name in ("jawa/raid_catalog", "jawa/screen_cells"):
        if not description(tool_block(raid, name)).startswith("READ ONLY"):
            bad.append(name + ": does not start READ ONLY")
    return bad


def check_dry_run(event):
    b = tool_block(event, "jawa/fire_raid") or ""
    bad = []
    if not re.search(r"bool\s+dryRun\s*=\s*true", b):
        bad.append("dryRun does not default to true")
    if not re.search(r'BridgeBegin\("jawa/fire_raid"\);\s*try\s*\{\s*executed\s*=\s*incident\.Worker\.TryExecute\(parms\);\s*\}'
                     r'.*?finally\s*\{\s*JawaBenchAwareness\.BridgeEnd\(awareness\);\s*\}', b, re.S):
        bad.append("TryExecute is not wrapped in BridgeBegin/finally BridgeEnd")
    if b.find("if (dryRun)") < 0 or b.find("if (dryRun)") > b.find("TryExecute(parms)"):
        bad.append("the dry-run return does not come before the firing")
    return bad


def check_kinds(raid, event):
    rows = re.findall(r'new\[\]\s*\{\s*"(\w+)",\s*"(\w+)",\s*"(\w*)"\s*\}', raid)
    bad = []
    if len(rows) < 10:
        bad.append("only %d kinds" % len(rows))
    for k, inc, st in rows:
        if inc not in INCIDENTS:
            bad.append("%s: incident %s is not a 1.6 IncidentDef" % (k, inc))
        if st and st not in STRATEGIES:
            bad.append("%s: strategy %s is not a 1.6 RaidStrategyDef" % (k, st))
    want = {"siege", "sapper", "breach", "infestation", "mechcluster", "shamblers", "psychicritualsiege"}
    missing = want - {k for k, _, _ in rows}
    if missing:
        bad.append("kinds missing: %s" % sorted(missing))
    b = tool_block(event, "jawa/fire_raid") or ""
    if "RaidKindRow(kind)" not in b or "unknown kind" not in b:
        bad.append("fire_raid does not refuse an unknown kind")
    return bad, len(rows)


def check_hooks(raid, hooks):
    import importlib.util
    spec = importlib.util.spec_from_file_location("sbh", os.path.join(BT, "selftest_bridge_hooks.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    fails = m.audit({"JawaBenchRaidTools.cs": raid}, hooks)
    fails = [f for f in fails if f.startswith("JawaBenchRaidTools.cs")]
    if "Orphans++" not in raid:
        fails.append("no orphan count")
    return fails


def check_registered(safety, runlock):
    bad = []
    if not re.search(r'\["jawa/raid_trace"\]\s*=\s*FTestOnly', safety):
        bad.append("raid_trace is not FTestOnly")
    m = re.search(r'case "jawa/raid_trace": return ([^;]*);', safety)
    if not m or "arm" in m.group(1) or any(tok not in m.group(1) for tok in ('"read"', '"status"', '"off"')):
        bad.append("CAMPAIGN does not allow read/status/off and refuse arm")
    if not re.search(r'\{\s*"jawa/raid_trace",\s*new\[\]\s*\{\s*"read",\s*"status"\s*\}\s*\}', runlock):
        bad.append("read/status are not declared reads")
    return bad


TRACE_FIELDS = ("faction", "strategy", "arrivalMode", "pointsBeforeFactor", "pointsAfterFactor", "pawnCount",
                "spawnCell", "firstTargetCell", "ticksToArrive")


def check_trace_fields(raid):
    i = raid.find("internal static object Json(Row r)")
    body = raid[i: raid.find("};", i)] if i >= 0 else ""
    return [f for f in TRACE_FIELDS if not re.search(r"\b%s\s*=" % f, body)]


def check_screen_keys(raid):
    b = re.sub(r'"(?:[^"\\]|\\.)*"', '""', tool_block(raid, "jawa/screen_cells") or "")  # code only, not the prose
    src = rd(HERE, "capture_overlay.py")
    need = set(re.search(r'for k in \(([^)]*)\)', src).group(1).replace('"', "").replace(" ", "").split(",")) - {""}
    need |= {"success"}
    ret = b[b.find("success = true"):]  # the returned object only; a local of the same name is not a key
    bad = [k for k in sorted(need) if not re.search(r"\b%s\s*=[^=]" % k, ret) and not re.search(r"[,{]\s*%s\s*[,}]" % k, ret)]
    for k in ("id", "def", "x", "z", "sx", "sy"):
        if not re.search(r"\b%s\s*=" % k, b):
            bad.append("things." + k)
    return bad, len(need)


def plant(src, old, new):
    assert old in src, "plant anchor missing: " + old[:60]
    return src.replace(old, new, 1)


def t_every_tool_says_what_it_refuses():
    real = check_refusals(RAID)
    planted = check_refusals(plant(RAID, '"READ ONLY. The screen-pixel', '"The screen-pixel'))
    return not real and planted, "real=%s planted=%s (tools read 3)" % (real, planted)


def t_fire_raid_stays_a_dry_run_by_default():
    real = check_dry_run(EVENT)
    p1 = check_dry_run(plant(EVENT, "bool dryRun = true", "bool dryRun = false"))
    p2 = check_dry_run(plant(EVENT, "finally { JawaBenchAwareness.BridgeEnd(awareness); }\n\n                var windowsOpened",
                             "\n\n                var windowsOpened"))
    return not real and p1 and p2, "real=%s plants=%d,%d" % (real, len(p1), len(p2))


def t_every_kind_names_a_real_incident():
    real, n = check_kinds(RAID, EVENT)
    planted, _ = check_kinds(plant(RAID, '"sapper", "RaidEnemy", "ImmediateAttackSappers"', '"sapper", "RaidEnemy", "Sappers"'), EVENT)
    return not real and planted, "real=%s planted=%s kinds read %d (floor 10)" % (real, planted, n)


def t_the_trace_hooks_follow_the_hook_rules():
    real = check_hooks(RAID, HOOKS)
    planted = check_hooks(plant(RAID, "if (!__runOriginal || !Armed || Rows.Count == 0 || !UnityData.IsInMainThread) return;",
                                "if (!Armed || Rows.Count == 0) return;"), HOOKS)
    return not real and planted, "real=%s planted=%s" % (real, planted)


def t_the_trace_is_registered_as_test_only():
    real = check_registered(SAFETY, RUNLOCK)
    p1 = check_registered(plant(SAFETY, '["jawa/raid_trace"] = FTestOnly, ', ""), RUNLOCK)
    p2 = check_registered(plant(SAFETY, ' || operation == "status"', ""), RUNLOCK)
    p3 = check_registered(plant(SAFETY, ' || operation == "status" || operation == "off";', ' || operation == "status";'), RUNLOCK)
    return not real and p1 and p2 and p3, "real=%s plants=%d,%d,%d" % (real, len(p1), len(p2), len(p3))


def t_the_trace_records_the_group_fields():
    real = check_trace_fields(RAID)
    planted = check_trace_fields(plant(RAID, "ticksToArrive = ", "ticks = "))
    return not real and planted, "real missing=%s planted missing=%s (fields read %d)" % (real, planted, len(TRACE_FIELDS))


def t_screen_cells_matches_capture_overlay():
    real, n = check_screen_keys(RAID)
    planted, _ = check_screen_keys(plant(RAID, "cellPx = UI.CurUICellSize() * scale;", "cellSize = UI.CurUICellSize() * scale;")
                                   .replace("uiScale = scale, cellPx,", "uiScale = scale, cellSize,"))
    return not real and planted, "real=%s planted=%s (consumer keys read %d)" % (real, planted, n)


def main():
    tests = (t_every_tool_says_what_it_refuses, t_fire_raid_stays_a_dry_run_by_default, t_every_kind_names_a_real_incident,
             t_the_trace_hooks_follow_the_hook_rules, t_the_trace_is_registered_as_test_only,
             t_the_trace_records_the_group_fields, t_screen_cells_matches_capture_overlay)
    bad = 0
    for t in tests:
        try:
            ok, why = t()
        except Exception as e:  # a crashed check is a failure, never a pass
            ok, why = False, "%s: %s" % (type(e).__name__, e)
        print("%s %s: %s" % ("PASS" if ok else "FAIL", t.__name__[2:], why))
        bad += not ok
    print("RESULT %s (%d/%d)" % ("PASS" if not bad else "FAIL", len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
