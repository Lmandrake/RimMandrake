#!/usr/bin/env python3
"""Exercise the outcome tick against a sent Codex host job and its receipts."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import list_effect as LE
import model as LM
import codex_host
import codex_lane as CL
import detached_helper as DH

ITEM = "RIMMANDRAKE_TEST_CODEX_HOST_OUTCOME_HOLD"
ATTEMPT = ITEM + "-35000c649bbd438f8cb933be44be11f0"
UNIT = "rm-codex-host-" + ATTEMPT.rsplit("-", 1)[-1]
HOST = "SteveDesktop"
EFFECT = "path-has:first-unit.md::landed"


def tick_with_host_unit(alive, *, publish=False):
    with tempfile.TemporaryDirectory(prefix="codex_host_outcome_") as directory:
        root = Path(directory)
        (root / "first-unit.md").write_text("landed\n", encoding="utf-8")
        with patch.dict(os.environ, RM_LIST_DISPATCH_DIR=str(root / "dispatch"),
                        RM_LIST_EFFECT_DIR=str(root / "effect")):
            job = Path(CL.host_job(ATTEMPT))
            job.mkdir(parents=True)
            (job / "start.lock").touch()
            (job / "job.json").write_text(json.dumps(
                dict(item=ITEM, attempt=ATTEMPT, whole=True)), encoding="utf-8")
            if alive is not None:
                (job / "receipt.json").write_text(json.dumps(
                    dict(unit=UNIT, why="", refused=False)), encoding="utf-8")
            if alive is False:
                (job / "result.json").write_text(json.dumps(
                    dict(item=ITEM, state="whole_returned")), encoding="utf-8")
            (root / "dispatch" / "state.json").write_text(json.dumps({
                "codex_lane": {"items": {ITEM: {
                    "state": "sent", "host": HOST, "attempt": ATTEMPT, "whole": True,
                    "unit": UNIT, "remote_alive": True,
                }}},
            }), encoding="utf-8")
            item = SimpleNamespace(id=ITEM, state="ready", effect=EFFECT, history=[], lease=None)
            closes = []

            def close(iid, _text, _why, _publish):
                closes.append(iid)
                return 0, "closed"

            def read_host(host, attempt):
                assert (host, attempt) == (HOST, ATTEMPT)
                return CL.host_read(attempt)

            def probe_unit(unit):
                assert unit == UNIT
                return alive

            fx = dict(pause=lambda now: None, blocked=lambda iid: None, bundle_of=lambda iid: None,
                      events=lambda: [], close=close,
                      run_many=lambda effects, root, **kwargs: ({effect: LE.run(effect, root) for effect in effects}, {}))
            with patch.object(LE, "_world", return_value=SimpleNamespace(items={ITEM: item})), \
                 patch.object(DH, "all_records", return_value=[]), \
                 patch.object(codex_host, "read", side_effect=read_host), \
                 patch.object(CL, "unit_alive", side_effect=probe_unit), \
                 patch.object(LE, "close_handoff", return_value="done"):
                row = LE.tick(apply=True, publish=publish, root=directory, fx=fx)["items"][ITEM]
    assert row["verdict"] == "holds", row
    return row, closes


def t_a_live_codex_host_job_holds_the_close():
    for publish in (False, True):
        row, closes = tick_with_host_unit(True, publish=publish)
        assert row["decision"] == "run_live" and UNIT in row["why"] and not closes, (publish, row, closes)


def t_an_ended_host_receipt_releases_the_run_hold():
    row, closes = tick_with_host_unit(False)
    assert row["decision"] == "closed_by_check" and closes == [ITEM], (row, closes)


def t_the_close_replays_no_live_ledger():
    # The close's handoff record is list_effect's own promise (selftest_list_effect.py); replaying the real ledger
    # here cost about 3 s a run at the publish door and its write was refused (the test item is in no ledger).
    real, replays = LM.replay, []
    with patch.object(LM, "replay", side_effect=lambda *a, **k: replays.append(1) or real(*a, **k)):
        tick_with_host_unit(False)
    assert not replays, "the tick replayed the live ledger %d times" % len(replays)


def t_an_unmeasured_host_attempt_holds_the_close():
    row, closes = tick_with_host_unit(None)
    assert row["decision"] == "blind" and not closes, (row, closes)


def main():
    failures = 0
    for test in (t_a_live_codex_host_job_holds_the_close, t_an_ended_host_receipt_releases_the_run_hold,
                 t_an_unmeasured_host_attempt_holds_the_close, t_the_close_replays_no_live_ledger):
        try:
            test()
        except AssertionError as exc:
            print(f"FAIL {test.__name__}: {exc}")
            failures += 1
        else:
            print(f"PASS {test.__name__}")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
