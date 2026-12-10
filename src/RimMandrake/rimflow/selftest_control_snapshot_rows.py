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

NAME = "ticket_lane.codex_lane.max_live"     # a declared int row that the seeded store holds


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
    older = {k: v for k, v in S.DECLARATIONS.items() if k != NAME}
    with patch.dict(S.DECLARATIONS, older, clear=True):
        doc = SNAP.build(p=p)
    got = doc["settings"].get(NAME, "ABSENT")
    check(got == want, "a row whose declaration the sender's code lacks reaches the copy as stored", got)
    check(SNAP.snapshot_settings([NAME], doc=doc) == {NAME: want},
          "a reader that declares it reads it from that copy", SNAP.snapshot_settings([NAME], doc=doc))


def t_a_row_the_senders_older_declaration_refuses_is_sent_and_stops_nothing():
    p = store("refused")
    want = stored(p, NAME)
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


def t_a_declared_row_is_still_validated_and_derived():
    p = store("declared")
    doc = SNAP.build(p=p)
    check(doc["settings"].get(NAME) == stored(p, NAME), "a declared row reads as before")
    alias = next(iter(S.SETTING_ALIASES), None)
    if alias is not None:
        check(alias in doc["settings"] or S.SETTING_ALIASES[alias][0] not in doc["settings"],
              "an alias is still derived from its source row", alias)


def main():
    for t in (t_a_row_the_sender_does_not_declare_is_sent,
              t_a_row_the_senders_older_declaration_refuses_is_sent_and_stops_nothing,
              t_a_declared_row_is_still_validated_and_derived):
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
