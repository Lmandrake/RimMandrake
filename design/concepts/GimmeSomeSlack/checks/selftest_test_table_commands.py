#!/usr/bin/env python3
"""Each live row of GimmeSomeSlack's test table names the validation_aerial.py flag that runs its own scene, offline.

Danger guarded: four stage-6 rows (sc_fallen_wire_curve_look, sc_shock_floor_live, sc_wire_jobs_live, sc_zap_bodies_live) carried
the command `validation_aerial.py --electrified-liquid` from one bulk edit (98a876bf28a, 2026-12-10), which stages EL1 and
none of their scenes. A run of a row's recorded command (an UNRUN row's rerun, a fresh session working from the table) then
stages another scene, and a live judge looks at the wrong map.

Check: for each row of design/concepts/GimmeSomeSlack/version/test_table.json whose command runs validation_aerial.py with a
flag, the flag exists in validation_aerial.py's argument parser, and that flag's help names the row's id or its entry, or the flag is
the entry's own name (entry wire_clicks, flag --wire-clicks).
Exit 0 PASS, 1 FAIL.

    python3 design/concepts/GimmeSomeSlack/checks/selftest_test_table_commands.py [--table <path>]
"""
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
TABLE = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "test_table.json")
SCRIPT = os.path.join(REPO, "src", "RimMandrake", "GimmeSomeSlack", "validation_aerial.py")


def flag_helps(text):
    """-> {flag: help text} of every add_argument with a help string in the script."""
    out = {}
    for m in re.finditer(r'add_argument\(\s*"(--[a-z0-9-]+)"[^\n]*?help="([^"]*)"', text):
        out[m.group(1)] = m.group(2)
    return out


def main(argv):
    path = argv[argv.index("--table") + 1] if "--table" in argv else TABLE
    tests = json.load(open(path, encoding="utf-8")).get("tests") or {}
    helps = flag_helps(open(SCRIPT, encoding="utf-8").read())
    fails, seen = [], 0
    for tid, row in sorted(tests.items()):
        m = re.search(r"validation_aerial\.py\s+(--[a-z0-9-]+)", str(row.get("command") or ""))
        if not m:
            continue
        seen += 1
        flag = m.group(1)
        if flag not in helps:
            fails.append("%s: its command's flag %s has no help in validation_aerial.py" % (tid, flag))
        elif tid not in helps[flag] and str(row.get("entry") or "\0") not in helps[flag] \
                and flag != "--" + str(row.get("entry") or "").replace("_", "-"):
            owner = [f for f, h in helps.items() if tid in h or str(row.get("entry") or "\0") in h]
            fails.append("%s: its command runs %s (%s); the flag for %s is %s" % (tid, flag, helps[flag], tid, owner or "none"))
    if not seen:
        fails.append("no row of the table runs validation_aerial.py with a flag: nothing was checked")
    for f in fails:
        print("FAIL " + f)
    print("test table commands: %s (%d rows read)" % ("PASS" if not fails else "FAIL (%d)" % len(fails), seen))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
