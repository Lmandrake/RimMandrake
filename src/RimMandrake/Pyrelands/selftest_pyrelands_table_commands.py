#!/usr/bin/env python3
"""selftest_pyrelands_table_commands.py - every in-game row of the Pyrelands test table carries a command that can run.

The Stage 6 driver's brief prints each check's `command` from design/concepts/Pyrelands/version/test_table.json
(maturation.py _check_lines). Two forms there cannot serve a check:
  - `validation.py --live <chain>`: validation.py dies at import (`No module named 'modcheck'`, measured 2026-11-28);
    da329b53fd moved the rows to the northstar driver and the table remake 2d45c52faf put the dead form back;
  - `modcheck run ...`: it rewrites the live ModsConfig.xml (CLAUDE.md, Facts you cannot guess).
A driver command must name chains that exist: a `.chain("<name>")` or a top-level `def <name>(` in a Pyrelands .py file.
The table maker (version/pilot_throwaway/make_test_table.py) must not seed either dead form, or a new row gets it.

  python3 src/RimMandrake/Pyrelands/selftest_pyrelands_table_commands.py     exit 1 on any failure
Item: RIMMANDRAKE_REPAIR_PYRE_TABLE_COMMANDS_REMAKE_REVERTED_THEM_AGAIN. Offline, reads files only."""
import glob
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
TABLE = os.path.join(ROOT, "design/concepts/Pyrelands/version/test_table.json")
MAKER = os.path.join(ROOT, "design/concepts/Pyrelands/version/pilot_throwaway/make_test_table.py")
SRC = os.path.join(ROOT, "src/RimMandrake/Pyrelands")
DEAD = (("validation.py --live", "validation.py dies at import; use the northstar driver"),
        ("modcheck run", "modcheck run rewrites the live ModsConfig.xml"))
FAILS = []


def check(ok, msg):
    print("%s  %s" % ("ok  " if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def chain_names():
    out = set()
    for f in glob.glob(os.path.join(SRC, "*.py")):
        txt = open(f, encoding="utf-8", errors="replace").read()
        out |= set(re.findall(r'\.chain\("(\w+)"\)', txt)) | set(re.findall(r"^def (\w+)\(", txt, re.M))
    return out


def dead_reason(cmd):
    for text, why in DEAD:
        if text in cmd:
            return why
    return None


def row_faults(tests, chains):
    """-> [(test id, fault)] for the in-game rows."""
    out = []
    for tid, t in sorted(tests.items()):
        if not str(t.get("kind", "")).startswith("live"):
            continue
        cmd = str(t.get("command") or "")
        if not cmd.strip():
            out.append((tid, "no command"))
            continue
        why = dead_reason(cmd)
        if why:
            out.append((tid, why))
            continue
        m = re.search(r"northstar_driver[/\\]cli\.py run .*--chains (\S+)", cmd)
        if m:
            missing = [c for c in m.group(1).split(",") if c not in chains]
            if missing:
                out.append((tid, "chains not found in a Pyrelands file: %s" % ",".join(missing)))
    return out


def main():
    tests = json.load(open(TABLE, encoding="utf-8"))["tests"]
    chains = chain_names()
    check(len(chains) > 20, "the chain census reads the Pyrelands files (%d names)" % len(chains))
    # the check itself goes red on a planted dead row and a planted unknown chain
    planted = {"x_dead": {"kind": "live_minimal", "command": "python.exe src\\RimMandrake\\Pyrelands\\validation.py --live burn_line"},
               "x_mc": {"kind": "live_minimal", "command": "modcheck run Pyrelands --chains burn_line"},
               "x_nochain": {"kind": "live_minimal", "command": "python.exe src/RimMandrake/Utils/northstar_driver/cli.py run "
                             "--mod Pyrelands --plan p.py --no-record --chains no_such_chain_xyz"},
               "x_ok": {"kind": "live_minimal", "command": "python.exe src/RimMandrake/Utils/northstar_driver/cli.py run "
                        "--mod Pyrelands --plan p.py --no-record --chains burn_line"}}
    got = {tid for tid, _ in row_faults(planted, chains)}
    check(got == {"x_dead", "x_mc", "x_nochain"}, "planted rows: dead, modcheck and unknown chain refused, the good one kept (%s)"
          % sorted(got))
    faults = row_faults(tests, chains)
    for tid, why in faults:
        print("      %s: %s" % (tid, why))
    check(not faults, "every in-game row of the table has a command that can run (%d faults)" % len(faults))
    maker = open(MAKER, encoding="utf-8").read()
    seeds = [text for text, _ in DEAD if re.search(r"command\s*=\s*'[^'\n]*" + re.escape(text), maker)]
    check(not seeds, "the table maker seeds no dead command form (%s)" % (", ".join(seeds) or "none"))
    print("\n%s" % ("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
