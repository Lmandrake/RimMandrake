#!/usr/bin/env python3
"""Exercise the return sweep and hand-off journal with a fake pool eviction."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import detached_helper as DH
import handoff_record as H


def t_three_failed_returns_route_one_record_to_operations():
    with tempfile.TemporaryDirectory(prefix="selftest_handoff_record_clone_") as tmp:
        root = Path(tmp)
        journal = str(root / "handoffs.jsonl")
        pool = root / "pool"
        with (
            patch.dict(os.environ, RM_DISPATCHER_STATE=str(root / "state"), RM_DETACHED_POOL=str(pool),
                       RM_HANDOFF_JOURNAL=journal, RM_CONDUCTOR_LOG=str(root / "conductor.md"), RM_UNDER_SELFTEST="1"),
            patch.object(H, "ledger_state", return_value="done"),
            patch.object(DH, "reap_leftovers", return_value=None),
        ):
            item = "RIMMANDRAKE_TEST_KEPT_CLONE_IN_SWEEP"
            clone = pool / "clones" / (item + ".det")
            clone.mkdir(parents=True)
            unit = DH.unit_name("BENCH", item, 100)
            record = {"unit": unit, "seat": "BENCH", "item": item, "clone": str(clone),
                      "clone_how": "made fixture", "status": "finished", "ended": 100}
            DH.write_record(record)

            def runner(argv, **kwargs):
                return subprocess.CompletedProcess(argv, 0, "", "")

            def sweep(now, evictor):
                return DH.return_all(runner=runner, evictor=evictor, busy=lambda path: False,
                                     publish_ledger=False, now=now, grace_s=0)

            table = H.load_routes()
            table["writers"]["detached_helper"] = "live"
            key = None
            for attempt, receiver in enumerate(("detached_helper", "detached_helper", "Operations"), 1):
                failure = f"fixture eviction failure {attempt}"
                rc, detail = sweep(100 + attempt, lambda *args: (None, failure))
                assert rc == 1 and failure in detail, detail
                assert clone.is_dir() and not DH.read_record(unit).get("returned")
                records = H.inbox(receiver, table=table)
                assert len(records) == 1, f"try {attempt}: expected one record to {receiver}, got {records}"
                handoff = records[0]
                key = key or handoff["key"]
                assert handoff["key"] == key and len(H.state(H.read_events())) == 1
                assert handoff["try"] == attempt and handoff["repeats"] == attempt - 1, handoff
                assert handoff["about"] == f"clone:{clone}" and handoff["ticket_state"] == "done", handoff
                assert failure in handoff["texts"][-1]

            texts = handoff["texts"]
            assert len(texts) == 3, texts
            for attempt, message in enumerate(texts, 1):
                assert f"fixture eviction failure {attempt}" in message, texts
            assert not H.inbox("detached_helper", table=table)

            def evict(item, path, before):
                shutil.rmtree(path)
                return None, None

            rc, detail = sweep(104, evict)
            assert rc == 0 and not clone.exists() and DH.read_record(unit)["returned"] == 104, detail
            assert not H.inbox("Operations", table=table)
            assert H.state(H.read_events())[key]["settled"], "successful return did not settle the failure"

            clone.mkdir()
            new_unit = DH.unit_name("BENCH", item, 105)
            DH.write_record(dict(record, unit=new_unit, ended=105))
            sweep(106, lambda *args: (None, "new checkout failed"))
            new_handoff, = H.inbox("detached_helper", table=table)
            assert new_handoff["key"] != key and new_handoff["try"] == 1, new_handoff


def main():
    t_three_failed_returns_route_one_record_to_operations()
    print("PASS three-failed-returns-route-one-record-to-operations")


if __name__ == "__main__":
    main()
