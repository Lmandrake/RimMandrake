#!/usr/bin/env python3
"""selftest_reconcile_check_decides.py - an item that carries an outcome check is never offered as RECONCILE.

Page design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md (promise
an-item-with-a-check-is-never-offered-as-reconcile). Offline: a git fixture in a temporary folder, no ledger. Seen red on
the base (reconcile.assess read such an item as `reconcile`).
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
from rimflow import gitindex, model, reconcile  # noqa: E402

IID = "WRECK_FIELD_BUILD_PROBE_FIXTURE"
SHA = "a10000001" + "%031x" % 1


def index(tmp):
    path = os.path.join(tmp, "fx.json")
    with open(path, "w") as fh:
        json.dump({"ref": "origin/main", "head": "e" * 40, "commits": [
            {"sha": SHA, "ts": "2099-01-01T00:00:01Z", "subject": IID + " slice 1", "body": "",
             "files": ["src/RimMandrake/Mod/Defs/X.xml"]}]}, fh)
    return gitindex.from_fixture(path)


def item():
    it = model.Item(IID, 0)
    it.created_at, it.state, it.owner = "2026-01-01T00:00:00Z", "doing", "BENCH"
    return it


def t_an_item_with_a_check_is_never_offered_as_reconcile():
    tmp = tempfile.mkdtemp(prefix="rec_check_")
    try:
        idx, it = index(tmp), item()
        assert reconcile.assess(it, idx).kind == "reconcile", "with no check, the commits still ask for a verdict"
        it.effect = "path-has:README.md::a line"
        a = reconcile.assess(it, idx)
        assert a.kind == "build", "an item with an outcome check read %s" % a.kind
        assert [m.sha for m in a.unjudged] == [SHA], "the commits stay listed on the assessment: %r" % a
        offers, skipped = reconcile.guard([it], idx)
        assert [x.item.id for x in offers] == [IID] and not skipped, "it is offered as work, not skipped"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    failed = 0
    for t in (t_an_item_with_a_check_is_never_offered_as_reconcile,):
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:300]))
    print("selftest_reconcile_check_decides: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
