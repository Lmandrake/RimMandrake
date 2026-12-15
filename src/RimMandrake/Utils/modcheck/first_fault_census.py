#!/usr/bin/env python3
"""first_fault_census.py - how many live scenes stop at their first fault. Static (AST), no game.

Page: design/specs/2026-12-15-scene-telemetry/boundary.md (rule 4: a scene keeps testing after its first failed claim when
later claims do not depend on it). Re-run it as mods mark rows `independent=True`.
    python3 src/RimMandrake/Utils/modcheck/first_fault_census.py <repo root>

Suite chains: a @<suite>.chain function's `with <t>.component(...)` rows; after a FAIL every later row is UNMEASURED
unless it says independent=True. Range scenes: one read() per scene; a raise there leaves every bar of the scene unread."""
import ast, glob, json, os, sys


def independence(call):
    for keyword in call.keywords:
        if keyword.arg == "independent":
            return bool(keyword.value.value) if isinstance(keyword.value, ast.Constant) else None
    return False


root = sys.argv[1]
chains = []
for path in glob.glob(os.path.join(root, "src", "**", "*.py"), recursive=True):
    if "/selftest" in path or os.path.basename(path).startswith("selftest"):
        continue
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (SyntaxError, UnicodeDecodeError, ValueError):
        continue
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if not any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "chain" for d in node.decorator_list):
            continue
        rows = []
        for sub in ast.walk(node):
            if isinstance(sub, ast.With):
                for item in sub.items:
                    c = item.context_expr
                    if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "component":
                        rows.append(c)
        # ast.walk visits breadth first. A conditional first row can precede a top-level row.
        rows.sort(key=lambda call: (call.lineno, call.col_offset))
        later = [independence(call) for call in rows[1:]]
        chains.append((os.path.relpath(path, root), node.name, len(rows), later))
multi = [c for c in chains if c[2] >= 2]
stop = [c for c in multi if all(value is False for value in c[3])]
unknown = [c for c in multi if None in c[3] and True not in c[3]]
mods = sorted({c[0].split("/")[2] for c in chains})
print("suite chains: %d in %d mods; with 2+ rows: %d; of those stop at the first FAIL (no independent row): %d"
      % (len(chains), len(mods), len(multi), len(stop)))
print("  continuation after first-row FAIL unknown: %d" % len(unknown))
print("  rows after the first row in those chains (left UNMEASURED by a first-row FAIL): %d" % sum(c[2] - 1 for c in stop))
ranges = glob.glob(os.path.join(root, "design", "concepts", "*", "version", "range.json"))
sc = []
for p in ranges:
    try:
        spec = json.load(open(p))
    except ValueError:
        continue
    for s in spec.get("scenes") or []:
        sc.append((p.split("/")[-3], s.get("name"), len(s.get("bars") or [])))
print("range scenes: %d in %d mods; with 2+ bars (one raise in read() leaves all unread): %d"
      % (len(sc), len(ranges), len([s for s in sc if s[2] >= 2])))
