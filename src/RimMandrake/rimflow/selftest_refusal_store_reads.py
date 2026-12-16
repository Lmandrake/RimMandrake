#!/usr/bin/env python3
"""Refusal submission counts its append-only record file once per locked transaction; fixtures are isolated."""
import builtins
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import refusal_contract as R


def t_one_submission_counts_the_record_store_once():
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_REFUSAL_DIR": d}):
        # Synthetic multi-clause verdict; no calibration or model call runs here.
        given = {"criteria": {"R%d" % i: "the pawn moves at least three cells" for i in range(4)},
                 "inputs": {"scene.log": "pawn displaced one cell after the blast"}}
        row = {"criterion_hash": R.criterion_hash(next(iter(given["criteria"].values()))), "evidence": ["scene.log"],
               "observed": "pawn displaced one cell", "would_pass": "scene records a displaced distance of three cells",
               "smallest_fix": {"what": "raise the configured push force", "attainable": "yes", "cost": "edit"},
               "criterion_verdict": "sound", "criterion_why": "The scene can show the specified push distance."}
        verdict = {"item": "SYNTHETIC_STORE_READS", "family": "unproven_fixture", "sha": "first",
                   "passed": [], "refusals": [dict(row, clause=k) for k in given["criteria"]]}
        recorded = json.loads((HERE / "fixtures/refusal_store_rows.json").read_text())["rows"]
        with open(R.records_path(), "w", encoding="utf-8") as f:
            for rec in recorded:
                f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
        real_open = builtins.open
        reads = []

        def opened(path, mode="r", *a, **kw):
            if os.fspath(path) == R.records_path() and "r" in mode:
                reads.append(mode)
            return real_open(path, mode, *a, **kw)

        for attempt in range(2):
            if attempt == 1:
                with R._locked():
                    pointer = R._store(dict(recorded[0], sha="intervening"))
                assert pointer == "refusals.jsonl:%d" % (len(recorded) + 5), pointer
            verdict["sha"] = "attempt%d" % attempt
            reads.clear()
            with patch("builtins.open", opened), patch.object(R, "status", return_value="UNTESTED"):
                result = R.submit(verdict, given, now=1797410000 + attempt)
            assert result["ok"] and not result["counted"] and not result["cached"], result
            assert len(reads) == 1, "whole record counts in one submit: %s" % len(reads)
            got = R.counters()["cache"]
            pointers = sorted(int(ent["pointer"].rsplit(":", 1)[1]) for ent in got.values()
                              if ent["sha"] == verdict["sha"])
            start = len(recorded) + attempt * 5 + 1
            assert pointers == list(range(start, start + 4)), pointers
            for ent in got.values():
                if ent["sha"] == verdict["sha"]:
                    stored = R._row_at(ent["pointer"])
                    expected = next(rec for rec in verdict["refusals"] if rec["clause"] == ent["clause"])
                    assert stored["record"] == expected and stored["sha"] == verdict["sha"], stored
        with open(R.records_path(), encoding="utf-8") as f:
            assert [json.loads(next(f)) for _ in recorded] == recorded


def t_recorded_rows_keep_bytes_and_pointers():
    recorded = json.loads((HERE / "fixtures/refusal_store_rows.json").read_text())["rows"]
    expected = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in recorded)
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_REFUSAL_DIR": d}):
        after = None
        with R._locked():
            for i, row in enumerate(recorded, 1):
                pointer = R._store(row, after=after)
                assert pointer == "refusals.jsonl:%d" % i, pointer
                after = int(pointer.rsplit(":", 1)[1])
        assert Path(R.records_path()).read_text() == expected
        for i, row in enumerate(recorded, 1):
            assert R._row_at("refusals.jsonl:%d" % i) == row


def main():
    t_one_submission_counts_the_record_store_once()
    t_recorded_rows_keep_bytes_and_pointers()
    print("selftest_refusal_store_reads: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
