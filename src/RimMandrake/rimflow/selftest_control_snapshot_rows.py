#!/usr/bin/env python3
"""Selftest: the snapshot that Archmagi sends carries every settings row of the store, whatever code the sender runs
(item RIMMANDRAKE_SEND_UNDECLARED_STORE_ROWS_PAST_OLD_SENDER). The sender (rm-control-snapshot in the dispatch clone)
runs the tip-check pointer's code, which can be older than the code that declared or widened a row. A row it does
not declare, or one whose value its older declaration refuses, is sent as stored, and the reader's own declaration
validates it (control_snapshot.snapshot_settings). Seen 2026-12-09: the lane-flags rows of store rev 876 reached
SteveDesktop once, then the timer's rev 877 dropped them; an `account_plan.accounts` row with `lent` would have made
the old sender's build raise and stop every copy. Temp stores only: never the live store."""
import dataclasses
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest-control-snapshot-rows-")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "unused.db")
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import control_snapshot as SNAP  # noqa: E402

NAME = "ticket_lane.opus_cap_usd"     # a declared int row that the seeded store holds
OTHER = "ticket_lane.load_lag_s"


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def store(name):
    p = os.path.join(TMP, name + ".db")
    C.init(p, seed_settings=True)
    return p


def stored(p, name):
    with C.txn(p) as conn:
        return json.loads(conn.execute("SELECT value FROM settings WHERE name=?", (name,)).fetchone()["value"])


def t_a_row_the_sender_does_not_declare_is_sent():
    p = store("undeclared")
    want = stored(p, NAME)
    other_want = stored(p, OTHER)
    future_name = "future_lane.admission"
    future_value = {"accounts": ["one", "two"]}
    with C.txn(p) as conn:
        conn.execute("INSERT INTO settings (name, value, rev, act) "
                     "SELECT ?, ?, rev, act FROM settings WHERE name = ?",
                     (future_name, json.dumps(future_value), NAME))
    older = {k: v for k, v in S.DECLARATIONS.items() if k != NAME}
    with patch.dict(S.DECLARATIONS, older, clear=True):
        doc = SNAP.build(p=p)
    check(doc["settings"].get(future_name) == future_value,
          "an undeclared namespace reaches the copy as stored", doc["settings"].get(future_name))
    got = doc["settings"].get(NAME, "ABSENT")
    check(got == want, "a row whose declaration the sender's code lacks reaches the copy as stored", got)
    check(SNAP.snapshot_settings([NAME], doc=doc) == {NAME: want},
          "a reader that declares it reads it from that copy", SNAP.snapshot_settings([NAME], doc=doc))
    with patch.dict(S.DECLARATIONS, older, clear=True):
        got_other = SNAP.snapshot_settings([OTHER], doc=doc)
    check(got_other == {OTHER: other_want},
          "a reader whose code lacks that declaration still reads another declared setting", got_other)


def t_a_row_the_senders_older_declaration_refuses_is_sent_and_stops_nothing():
    p = store("refused")
    want = stored(p, NAME)
    other_want = stored(p, OTHER)
    d = S.DECLARATIONS[NAME]
    narrow = dataclasses.replace(d, value_type=dataclasses.replace(d.value_type, bounds=(want + 1, want + 2)))
    with patch.dict(S.DECLARATIONS, {NAME: narrow}):
        try:
            doc = SNAP.build(p=p)
        except Exception as e:      # noqa: BLE001 - the case is that build does not stop
            doc = None
            check(False, "a row the sender's declaration refuses does not stop the copy", "%s: %s" % (type(e).__name__, e))
    if doc is not None:
        check(doc["settings"].get(NAME, "ABSENT") == want, "that row reaches the copy as stored",
              doc["settings"].get(NAME, "ABSENT"))
        check(len(doc["settings"]) > 50, "every other row is still in the copy", len(doc["settings"]))
        check(SNAP.snapshot_settings([NAME], doc=doc) == {NAME: want}, "a reader with the wider declaration reads it")
        try:
            with patch.dict(S.DECLARATIONS, {NAME: narrow}):
                SNAP.snapshot_settings([NAME], doc=doc)
            check(False, "a reader whose declaration refuses the value stops on that one setting")
        except S.SettingUnreadable:
            check(True, "a reader whose declaration refuses the value stops on that one setting")
        with patch.dict(S.DECLARATIONS, {NAME: narrow}):
            got_other = SNAP.snapshot_settings([OTHER], doc=doc)
        check(got_other == {OTHER: other_want},
              "a reader whose declaration refuses one setting still reads another declared setting", got_other)


def t_a_declared_row_is_still_validated_and_derived():
    p = store("declared")
    doc = SNAP.build(p=p)
    check(doc["settings"].get(NAME) == stored(p, NAME), "a declared row reads as before")
    alias = next(iter(S.SETTING_ALIASES), None)
    if alias is not None:
        check(alias in doc["settings"] or S.SETTING_ALIASES[alias][0] not in doc["settings"],
              "an alias is still derived from its source row", alias)


def t_pipe_settings_on_steve_shows_the_copy_its_readers_read():
    """`./pipe settings` on SteveDesktop shows Archmagi's copy, the one its readers read, never the local control.db:
    measured 2026-12-09, the local db at revision 45 read `ticket_lane.claude_pause.on: MISSING` while the copy at
    revision 878 carried it and every reader read it (a confident wrong answer for a helper that reads a limit)."""
    archmagi = store("archmagi")
    other = stored(archmagi, NAME) + 7               # a value the local db does not hold
    with C.txn(archmagi) as conn:
        conn.execute("UPDATE settings SET value=? WHERE name=?", (json.dumps(other), NAME))
    want = stored(archmagi, NAME)
    doc = SNAP.build(p=archmagi)
    doc["settings"].pop("ticket_lane.load_lag_s", None)
    copy = os.path.join(TMP, "snapshot.json")
    SNAP.write_local(doc, copy)
    local = store("steve_local")                      # SteveDesktop's own db: its settings rows are nobody's reading
    os.environ["RM_CONTROL_DB"] = local
    try:
        with patch.object(SNAP, "use_snapshot", return_value=True), patch.object(SNAP, "snapshot_path",
                                                                                   return_value=copy):
            shown = "\n".join(S.settings(NAME))
            check("%s = %s" % (NAME, json.dumps(want)) in shown and "revision %d" % doc["rev"] in shown,
                  "pipe settings shows the copy's value and revision", shown)
            check("copy" in shown.split("\n")[0], "its first line says it reads Archmagi's copy", shown)
            gone = "\n".join(S.settings("ticket_lane.load_lag_s"))
            check("MISSING" in gone, "a row the copy lacks reads MISSING from the copy", gone)
            alias = next(iter(S.SETTING_ALIASES), None)
            if alias is not None:
                check(S.SETTING_ALIASES[alias][0] in "\n".join(S.settings(alias)), "an alias names its source row")
            try:
                S.set_values({NAME: want + 1}, "selftest: a write on SteveDesktop")
                check(False, "a settings write on SteveDesktop is refused: no reader there reads the local db",
                      stored(local, NAME))
            except C.Refused as e:
                check("Archmagi" in str(e) and stored(local, NAME) != want + 1,
                      "a settings write on SteveDesktop is refused and names Archmagi", str(e))
        with patch.object(SNAP, "use_snapshot", return_value=False):
            local_shown = "\n".join(S.settings(NAME))
            check("%s = %s" % (NAME, json.dumps(stored(local, NAME))) in local_shown
                  and "%s = %s" % (NAME, json.dumps(want)) not in local_shown,
                  "Archmagi (no copy) still reads its own store", local_shown)
            S.set_values({NAME: want + 1}, "selftest: a write on Archmagi")
            check(stored(local, NAME) == want + 1, "Archmagi (no copy) still writes its own store", stored(local, NAME))
    finally:
        os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "unused.db")


def t_build_reads_each_settings_row_once():
    """Waste read 84: the 1-minute rm-control-snapshot push built the copy with two SQL statements per declared
    setting after one query had already loaded every row (768 statements on the store restored from acts.jsonl on
    2026-12-16). The copy stays the same and the statements no longer grow with the declarations."""
    p = store("reads")
    bumped = stored(p, NAME) + 3
    with C.txn(p) as conn:
        conn.execute("UPDATE settings SET value=? WHERE name=?", (json.dumps(bumped), NAME))
    stmts = []
    orig = C.read

    def traced(path=None, timeout=1.5):
        c = orig(path, timeout)
        c.set_trace_callback(stmts.append)
        return c
    with patch.object(C, "read", traced):
        doc = SNAP.build(p=p, now=1000.0)
    with C.txn(p) as conn:
        want = {}
        for name, decl in S.DECLARATIONS.items():
            try:
                want[name] = S._stored(decl, conn)
            except S.SettingMissing:
                pass
    got = {k: doc["settings"][k] for k in want}
    check(got == want, "every declared row in the copy equals the per-row read", [k for k in want if got[k] != want[k]])
    check(len(stmts) <= 12, "one build runs a fixed few statements, not two per declaration (%d declarations)"
          % len(S.DECLARATIONS), len(stmts))


def main():
    for t in (t_a_row_the_sender_does_not_declare_is_sent,
              t_a_row_the_senders_older_declaration_refuses_is_sent_and_stops_nothing,
              t_a_declared_row_is_still_validated_and_derived,
              t_pipe_settings_on_steve_shows_the_copy_its_readers_read,
              t_build_reads_each_settings_row_once):
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_control_snapshot_rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
