#!/usr/bin/env python3
"""Offline promises for the Gemini readings (gemini_lane.py): the live model list and Augur's pool history. No test
reads the live account plan."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from tempfile import TemporaryDirectory

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_gemini_lane_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")

import gemini_lane as GL  # noqa: E402


def t_live_model_list_controls_admission():
    model = "claude-opus-5-5-high"
    assert not GL.usable_model(model, listed=frozenset({GL.DEFAULT_MODEL}))
    assert GL.usable_model(model, listed=frozenset({model}))
    assert not GL.usable_model("gemini-orchestrator-x", listed=frozenset({"gemini-orchestrator-x"}))


def t_augur_shares_history_rows_without_changing_readings_or_writes():
    """Recorded snapshot cases keep their readings, appends and trim effects with one tail parse."""
    from unittest.mock import patch

    now = 1797049800.0
    for mode, wanted_reads, stored in (("missing", 1, 2), ("unknown", 1, 2), ("partial", 1, 3),
                                      ("stale_both", 0, 2), ("fresh_both", 1, 4)):
        with TemporaryDirectory() as root:
            hist, snap = Path(root, "history.jsonl"), Path(root, "snapshot.json")
            hist.write_text("".join(json.dumps({"pool": p, "at": now - 10, "week": w,
                                               "week_resets_at": now + 7200}) + "\n"
                                    for p, w in ((GL.POOL, 42), (GL.CLAUDE_POOL, 77))), encoding="utf-8")
            original = hist.read_bytes()
            rows = [{"pool": p, "window": "Weekly", "left_pct": w, "resets_at": now + 7200,
                     "measured_at": now - 5} for p, w in (("Gemini Models", 41), ("Claude and GPT models", 76))]
            if mode != "missing":
                ant = {"unknown": "warming_up"} if mode == "unknown" else {
                    "rows": rows[:1] if mode == "partial" else rows}
                snap.write_text(json.dumps({"valid_until": now - 1 if mode == "stale_both" else now + 60,
                                            "fleet": {"antigravity": ant}}), encoding="utf-8")
            with patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
                result = GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
            expected = {GL.POOL: 42, GL.CLAUDE_POOL: 77}
            if mode not in ("missing", "unknown"):
                expected[GL.POOL] = 41
                if mode != "partial":
                    expected[GL.CLAUDE_POOL] = 76
            assert {k: r["week_pct_left"] for k, r in result.items()} == expected, result
            assert all(r["stale"] == (mode == "stale_both") for r in result.values()), result
            assert len(hist.read_text(encoding="utf-8").splitlines()) == stored
            if stored == 2:
                assert hist.read_bytes() == original
            print("Augur history parses:", mode, read.call_count)
            assert read.call_count == wanted_reads, (mode, read.call_count)
            after = hist.read_bytes()
            GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
            assert hist.read_bytes() == after, "unchanged measurements must not append twice"
            with patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
                GL._record(hist, {}, now)
            assert read.call_count == 0, "an empty append needs no history"

    # A real retention write changes the fallback's input: use retained rows, not the pre-trim tail.
    with TemporaryDirectory() as root:
        hist, snap = Path(root, "history.jsonl"), Path(root, "snapshot.json")
        hist.write_text(json.dumps({"pool": GL.CLAUDE_POOL, "at": now - GL.HISTORY_KEEP_S - 1,
                                    "week": 77, "detail": "x" * 2000}) + "\n", encoding="utf-8")
        snap.write_text(json.dumps({"valid_until": now + 60, "fleet": {"antigravity": {"rows": [
            {"pool": "Gemini Models", "window": "Weekly", "left_pct": 41, "measured_at": now - 5}]}}}),
            encoding="utf-8")
        # budget: fixture: a small file threshold exercises the existing retention write.
        with patch.object(GL, "HISTORY_MAX_BYTES", 800), \
                patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
            result = GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
        assert set(result) == {GL.POOL}, result
        assert len(hist.read_text(encoding="utf-8").splitlines()) == 1
        assert read.call_count == 2, "trimming needs one tail parse and one full retention read"


def main():
    tests = (t_live_model_list_controls_admission,
             t_augur_shares_history_rows_without_changing_readings_or_writes,
             )
    try:
        for test in tests:
            test()
            print("PASS", test.__name__)
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
