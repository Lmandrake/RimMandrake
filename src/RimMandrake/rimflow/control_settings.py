#!/usr/bin/env python3
"""Restore the settings and act history of a control store from its JSONL export."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

import control as C


SETTINGS_SQL = "CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL, act TEXT NOT NULL)"
SETTINGS_SCOPE = "settings"


def _replay_settings(c, act):
    """Apply the before/after maps of one settings act in the replay transaction."""
    if act["kind"] not in {"import", "set", "undo"}:
        raise ValueError("unknown settings act kind %r" % act["kind"])
    before = json.loads(act["before"])
    after = json.loads(act["after"])
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("settings before and after must be maps")
    c.executemany("DELETE FROM settings WHERE name=?", ((name,) for name in before.keys() - after.keys()))
    c.executemany("INSERT INTO settings (name, value, act) VALUES (?, ?, ?) "
                  "ON CONFLICT(name) DO UPDATE SET value=excluded.value, act=excluded.act",
                  ((name, json.dumps(value, sort_keys=True), act["id"]) for name, value in after.items()))


def _replay(source, store):
    C.init(store)
    with source.open(encoding="utf-8") as acts, C.txn(store) as c:
        c.execute(SETTINGS_SQL)
        columns = [row["name"] for row in c.execute("PRAGMA table_info(acts)")]
        fields = set(columns)
        insert = "INSERT INTO acts (%s) VALUES (%s)" % (", ".join(columns), ", ".join("?" for _ in columns))
        revision = 0
        for line_number, line in enumerate(acts, 1):
            try:
                act = json.loads(line)
                if not isinstance(act, dict) or act.keys() != fields:
                    raise ValueError("expected a complete act row")
                if type(act["rev"]) is not int or act["rev"] != line_number or act["id"] != "ct_%06d" % line_number:
                    raise ValueError("expected act ct_%06d at revision %d" % (line_number, line_number))
                c.execute(insert, [act[column] for column in columns])
                if act["scope"] == SETTINGS_SCOPE:
                    _replay_settings(c, act)
            except (ValueError, TypeError, OverflowError, sqlite3.Error) as e:
                raise C.Refused("%s line %d: %s" % (source, line_number, e)) from e
            revision = act["rev"]
        c.execute("UPDATE meta SET v=? WHERE k='rev'", (str(revision),))
    return revision


def restore(source, destination):
    """Replay a complete export, then publish the database at a fresh path. Return its revision."""
    source, destination = Path(source), Path(destination)
    active_paths = (C.DEFAULT_DB, os.environ.get("RM_CONTROL_DB"))
    if destination.resolve() in {Path(path).resolve() for path in active_paths if path}:
        raise C.Refused("%s is a control store path; choose a new database path" % destination)
    if os.path.lexists(destination):
        raise FileExistsError("%s already exists" % destination)
    with tempfile.TemporaryDirectory(prefix=".control-restore-", dir=destination.parent) as tmp:
        staged = Path(tmp) / "restored.db"
        revision = _replay(source, staged)
        # All SQLite connections are closed. The link publishes the whole DB without overwriting a racing creator.
        os.link(staged, destination)
    return revision


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("restore", help="replay an acts export into a new database")
    command.add_argument("--from", dest="source", required=True)
    command.add_argument("--to", dest="destination", required=True)
    args = parser.parse_args(argv)
    try:
        revision = restore(args.source, args.destination)
    except (C.Refused, C.Unreadable, OSError, ValueError, sqlite3.Error) as e:
        print("RESTORE FAILED: %s" % e, file=sys.stderr)
        return C.FAILED
    print("Restored revision %d to %s" % (revision, args.destination))
    return C.OK


if __name__ == "__main__":
    sys.exit(main())
