#!/usr/bin/env python3
"""maturation_tests_off: the one switch that leaves the Maturation Pipeline's tests out of the publish door, the tip check
and the nightly.

His order, 2026-12-20 7:35 PM PST (said S20261221T033525Z-c923): "Please disable tests of the maturation pipeline even at
night. We are not wanting to maintain that code actively right now."

Danger guarded: a red of Maturation code that nobody maintains (the Maturation Pipeline is stopped, his order of
2026-12-19) holds a landing of HanSolo, rimflow or mod work, or files a fix ticket that nothing will work.
Evidence: 136 tests, all of them selected by any change to a rimflow or Utils file that they import.

The switch is the file `src/RimMandrake/Utils/maturation_tests_off.json`: "off": true skips the listed "tests"; the files
and rows stay. The tests that cover Maturation code AND something that is still live (HanSolo, WholeGame, the ledger, the
door, accounts, game locks, the bridge) are not in the list.

    maturation_tests_off.py show        the switch, the count, the names
    maturation_tests_off.py on          turn the Maturation tests back on  (sets "off": false)
    maturation_tests_off.py off         turn them off again               (sets "off": true)
    maturation_tests_off.py check       exit 1 when a listed test is not a file of this tree

Readers: publish.pipeline_cfg (door, tip check and the nightly door list), publish.tree_selection (whole-tree checks),
nightly_scope.tests_for (the nightly's mod and pipeline tests), land_door.py. Each prints `skip_line()` when it skipped
something, so a skip is never read as a pass. A switch file that cannot be read turns nothing off and says so on stderr
(more tests, never fewer). Selftest: selftest_maturation_tests_off.py.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SWITCH_REL = "src/RimMandrake/Utils/maturation_tests_off.json"
ON_COMMAND = "python3 src/RimMandrake/Utils/maturation_tests_off.py on"
_SAID = set()


def read(root=TOP):
    """-> the switch document of the tree at ROOT, or None when the tree has none or it cannot be read (said on stderr)."""
    path = os.path.join(root, SWITCH_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        print("maturation tests switch UNREADABLE (%s: %s): nothing is switched off" % (SWITCH_REL, e), file=sys.stderr)
        return None
    tests = doc.get("tests", []) if isinstance(doc, dict) else None
    if not isinstance(tests, list) or any(not isinstance(t, str) for t in tests):
        print("maturation tests switch MALFORMED (%s): nothing is switched off" % SWITCH_REL, file=sys.stderr)
        return None
    return doc


def off_set(root=TOP):
    """-> the frozenset of repo-relative test paths that are switched off in the tree at ROOT (empty when the switch is on)."""
    doc = read(root)
    if not doc or doc.get("off") is not True:
        return frozenset()
    return frozenset(doc.get("tests", ()))


def split(rows, root=TOP, key=lambda r: r["test"]):
    """-> (kept, skipped): ROWS without and with the switched-off tests, order kept."""
    off = off_set(root)
    if not off:
        return list(rows), []
    kept, skipped = [], []
    for r in rows:
        (skipped if key(r) in off else kept).append(r)
    return kept, skipped


def apply_to_cfg(cfg, root=TOP):
    """-> a copy of the pipeline list CFG without the switched-off rows; the removed rows are in cfg["switched_off"].
    None and a list the switch does not touch come back as they are."""
    if not cfg:
        return cfg
    kept, skipped = split(cfg.get("tests", ()), root)
    if not skipped:
        return cfg
    out = dict(cfg)
    out["tests"] = kept
    out["switched_off"] = skipped
    return out


def skip_line(n, where, what="test"):
    """The one line that says a skip is a skip."""
    return ("maturation tests SWITCHED OFF (%s, his order 2026-12-20 7:35 PM PST): %s skipped %d %s(s), NOT passed; "
            "back on: %s" % (SWITCH_REL, where, n, what, ON_COMMAND))


def say(n, where, what="test", out=None):
    """Print the skip line once per process and text; -> the line, or None when n is 0."""
    if not n:
        return None
    line = skip_line(n, where, what)
    if line not in _SAID:
        _SAID.add(line)
        print(line, file=out or sys.stdout, flush=True)
    return line


def _write(root, on):
    path = os.path.join(root, SWITCH_REL)
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    doc["off"] = not on
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    return doc


def main(argv=None, root=TOP):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0] + " (show | on | off | check)")
    ap.add_argument("cmd", nargs="?", default="show", choices=("show", "on", "off", "check"))
    cmd = ap.parse_args(argv).cmd
    if cmd in ("on", "off"):
        doc = _write(root, cmd == "on")
        print("maturation tests %s: %d listed test(s); commit and ./publish %s" % (
            "ON (switch off)" if cmd == "on" else "OFF (skipped)", len(doc.get("tests", ())), SWITCH_REL))
        return 0
    doc = read(root)
    if doc is None:
        print("no switch file in this tree: every Maturation test runs")
        return 0
    if cmd == "check":
        gone = [t for t in doc.get("tests", ()) if not os.path.isfile(os.path.join(root, t))]
        for t in gone:
            print("FAIL listed test is not a file: %s" % t)
        return 1 if gone else 0
    print("%s: off=%s, %d test(s) listed; said %s (%s): %r" % (
        SWITCH_REL, doc.get("off"), len(doc.get("tests", ())), doc.get("owner_said_id"), doc.get("owner_said_at"),
        doc.get("owner_said")))
    for t in doc.get("tests", ()):
        print("  " + t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
