#!/usr/bin/env python3
"""Focused unit tests for RimMandrake Augur single-source consolidation:
- `augur_snapshot.py` (freshness, schema, env resolution, fail-to-None)
- `ops_watch.c_codex` (fresh Augur hit with zero rollout read, stale fallback, missing fallback)
- `work_router.py` (`codex_reading`, `antigravity_reading`/`account_rows`, `claude_readings` fallback)
- `account_usage.py` (`read_genai_status` fresh Augur hit without spawning `genai-switch`, non-circularity of `read_now`)

Fixture files only; never touches live state or spawns external tools.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

UTILS = Path(__file__).resolve().parent
RIMFLOW = UTILS.parent / "rimflow"
for _p in (str(UTILS), str(RIMFLOW)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import account_usage as AU  # noqa: E402
import augur_snapshot as AS  # noqa: E402
import ops_watch as OW  # noqa: E402
import work_router as WR  # noqa: E402


def write_snapshot(path: Path, *, now: float, codex: dict | None = None,
                   antigravity: dict | None = None, genai: dict | None = None,
                   accounts: dict | None = None, use_ts: bool = False,
                   written_at: float | None = None, extra: dict | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    ts_val = now - 20.0 if written_at is None else written_at
    fleet = {}
    if codex is not None:
        fleet["codex"] = codex
    if antigravity is not None:
        fleet["antigravity"] = antigravity
    if genai is not None:
        fleet["genai"] = genai
    if accounts is not None:
        fleet["accounts"] = accounts
    doc = {
        "schema": "augur.snapshot",
        "version": "1.17",
        ("ts" if use_ts else "written_at"): ts_val,
        "fleet": fleet,
    }
    if extra:
        doc.update(extra)
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


class TestAugurSnapshotHelper(unittest.TestCase):
    def test_fresh_and_stale_and_edge_cases(self):
        now = 1796227000.0
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "snapshot.json"
            # Missing -> None
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # Fresh with `written_at`
            write_snapshot(p, now=now, codex={
                "left_pct": 57.0, "resets_at": now + 3 * 86400,
                "measured_at": now - 60, "window_min": 10080, "source": "app-server",
            })
            c = AS.read_codex(now=now, path=p)
            self.assertIsNotNone(c)
            self.assertEqual(c["left_pct"], 57.0)
            self.assertEqual(c["used_pct"], 43.0)
            self.assertEqual(c["source"], "app-server")

            # Fresh with `ts` alias
            write_snapshot(p, now=now, use_ts=True, codex={
                "left_pct": 80.0, "resets_at": now + 86400, "measured_at": now - 10, "window_min": 10080,
            })
            self.assertEqual(AS.read_codex(now=now, path=p)["left_pct"], 80.0)

            # Stale top-level (> 900 s) -> None
            write_snapshot(p, now=now, written_at=now - 1000, codex={
                "left_pct": 57.0, "resets_at": now + 86400, "measured_at": now - 60, "window_min": 10080,
            })
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # Stale provider measured_at (> 900 s) -> None
            write_snapshot(p, now=now, written_at=now - 5, codex={
                "left_pct": 57.0, "resets_at": now + 86400, "measured_at": now - 1200, "window_min": 10080,
            })
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # Non-weekly window_min (e.g. 5h = 300) -> None (not weekly)
            write_snapshot(p, now=now, codex={
                "left_pct": 90.0, "resets_at": now + 3600, "measured_at": now - 10, "window_min": 300,
            })
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # off: true -> None
            write_snapshot(p, now=now, extra={"off": True}, codex={
                "left_pct": 57.0, "resets_at": now + 86400, "measured_at": now - 10, "window_min": 10080,
            })
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # unknown -> None
            write_snapshot(p, now=now, codex={"unknown": "no source"})
            self.assertIsNone(AS.read_codex(now=now, path=p))

            # Malformed JSON -> None
            p.write_text("{broken", encoding="utf-8")
            self.assertIsNone(AS.read_codex(now=now, path=p))


class TestOpsWatchCodexConsolidation(unittest.TestCase):
    def test_c_codex_fresh_augur_hit_skips_rollout_reader(self):
        now = 1796227000.0
        rules = OW.load_rules()
        with tempfile.TemporaryDirectory() as td:
            snap = write_snapshot(Path(td) / "snapshot.json", now=now, codex={
                "left_pct": 62.0, "resets_at": now + 48 * 3600,
                "measured_at": now - 120, "window_min": 10080, "source": "app-server",
            })
            boom = types.SimpleNamespace(readings=lambda *a, **k: (_ for _ in ()).throw(AssertionError("rollout read!")))
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(snap), "RM_OPS_WATCH_DIR": td}, clear=False), \
                    patch.dict(sys.modules, {"csuite_codex_limits": boom}):
                res = OW.c_codex(now, rules, {})
            self.assertEqual(res["codex.week_used_pct"]["m"], "MEASURED")
            self.assertEqual(res["codex.week_used_pct"]["v"], 38.0)
            self.assertEqual(res["codex.week_used_pct"]["x"]["source"], "augur:app-server")
            self.assertEqual(res["codex.hours_to_reset"]["m"], "MEASURED")
            self.assertEqual(res["codex.hours_to_reset"]["v"], 48.0)
            self.assertEqual(res["codex.runway"]["m"], "ESTIMATE")

    def test_c_codex_stale_and_missing_augur_fall_back_to_rollout(self):
        now = 1796227000.0
        rules = OW.load_rules()
        reset_iso = OW.iso(now + 72 * 3600)
        fake_cx = types.SimpleNamespace(
            readings=lambda *a, **k: ([(OW.iso(now - 600), 25.0, 10080, reset_iso, None, None, None, "plus")], 1)
        )
        with tempfile.TemporaryDirectory() as td:
            # Stale Augur snapshot
            stale_snap = write_snapshot(Path(td) / "stale.json", now=now, written_at=now - 1500, codex={
                "left_pct": 62.0, "resets_at": now + 48 * 3600, "measured_at": now - 1500, "window_min": 10080,
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(stale_snap), "RM_OPS_WATCH_DIR": td}, clear=False), \
                    patch.dict(sys.modules, {"csuite_codex_limits": fake_cx}), \
                    patch.object(OW, "codex_dirs", return_value=[td]):
                res_stale = OW.c_codex(now, rules, {})
            self.assertEqual(res_stale["codex.week_used_pct"]["m"], "MEASURED")
            self.assertEqual(res_stale["codex.week_used_pct"]["v"], 25.0)

            # Missing Augur snapshot
            missing_snap = Path(td) / "does_not_exist.json"
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(missing_snap), "RM_OPS_WATCH_DIR": td}, clear=False), \
                    patch.dict(sys.modules, {"csuite_codex_limits": fake_cx}), \
                    patch.object(OW, "codex_dirs", return_value=[td]):
                res_missing = OW.c_codex(now, rules, {})
            self.assertEqual(res_missing["codex.week_used_pct"]["m"], "MEASURED")
            self.assertEqual(res_missing["codex.week_used_pct"]["v"], 25.0)


class TestWorkRouterConsolidation(unittest.TestCase):
    def test_codex_reading_fresh_augur_skips_frame_json(self):
        now = 1796227000.0
        with tempfile.TemporaryDirectory() as td:
            snap = write_snapshot(Path(td) / "snapshot.json", now=now, codex={
                "left_pct": 57.0, "resets_at": now + 36 * 3600,
                "measured_at": now - 180, "window_min": 10080, "source": "app-server",
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(snap)}), \
                    patch.object(WR, "object_file", side_effect=AssertionError("must not read frame.json")):
                reading, stale = WR.codex_reading(now)
            self.assertFalse(stale)
            self.assertTrue(reading["ok"])
            self.assertEqual(reading["state"], "MEASURED")
            self.assertEqual(reading["left"], 57.0)
            self.assertEqual(reading["age_min"], 3.0)
            self.assertEqual(reading["source"], "augur")

    def test_codex_reading_stale_and_missing_fall_back_to_frame_json(self):
        now = 1796227000.0
        frame_doc = {
            "at": now - 60,
            "codex": {"left": 44.0, "last_left": 44.0, "reset": now + 86400,
                      "state": "MEASURED", "ok": True, "age_min": 5.0, "why": ""},
        }
        with tempfile.TemporaryDirectory() as td:
            stale_snap = write_snapshot(Path(td) / "stale.json", now=now, written_at=now - 1200, codex={
                "left_pct": 99.0, "resets_at": now + 86400, "measured_at": now - 1200, "window_min": 10080,
            })
            for p in (stale_snap, Path(td) / "missing.json"):
                with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(p)}), \
                        patch.object(WR, "object_file", return_value=frame_doc):
                    reading, stale = WR.codex_reading(now)
                self.assertFalse(stale)
                self.assertEqual(reading["left"], 44.0)

    def test_account_rows_uses_fresh_augur_antigravity_and_falls_back_when_stale(self):
        now = 1796227000.0
        codex_m = {"left": 50.0, "last_left": 50.0, "reset": now + 86400,
                   "state": "MEASURED", "ok": True, "age_min": 2.0, "why": ""}
        with tempfile.TemporaryDirectory() as td:
            snap = write_snapshot(Path(td) / "snapshot.json", now=now, antigravity={
                "observed_at": now - 10,
                "rows": [
                    {"pool": "Gemini Models", "window": "Weekly", "left_pct": 70.0,
                     "resets_at": now + 5 * 86400, "measured_at": now - 60},
                    {"pool": "Gemini Models", "window": "Five Hour", "left_pct": 95.0,
                     "resets_at": now + 3 * 3600, "measured_at": now - 60},
                    {"pool": "Claude and GPT models", "window": "Weekly", "left_pct": 10.0,
                     "resets_at": now + 5 * 86400, "measured_at": now - 60},
                ],
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(snap)}):
                accts = WR.account_rows(None, None, {}, codex_m, False, now, {})
            self.assertEqual(accts["agy"]["provider"], "Gemini")
            self.assertEqual(accts["agy"]["state"], "MEASURED")
            self.assertEqual(accts["agy"]["left"], 70.0)
            self.assertEqual(accts["agy"]["age_min"], 1.0)

            # Stale -> falls back to raw.get("agy") (absent -> UNMEASURED)
            stale_snap = write_snapshot(Path(td) / "stale.json", now=now, written_at=now - 1500, antigravity={
                "rows": [{"pool": "Gemini Models", "window": "Weekly", "left_pct": 70.0,
                          "resets_at": now + 5 * 86400, "measured_at": now - 1500}],
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(stale_snap)}):
                accts_stale = WR.account_rows(None, None, {}, codex_m, False, now, {})
            self.assertEqual(accts_stale["agy"]["state"], "UNMEASURED")
            self.assertIsNone(accts_stale["agy"]["left"])

    def test_claude_readings_falls_back_to_augur_when_local_latest_missing(self):
        now = 1796227000.0
        with tempfile.TemporaryDirectory() as td:
            snap = write_snapshot(Path(td) / "snapshot.json", now=now, accounts={
                "observed_at": now - 15,
                "rows": [
                    {"account": "acct_a", "left_pct": 64.0, "resets_at": now + 48 * 3600,
                     "measured_at": now - 120, "measured_on": "peer", "source": "MEASURED"},
                ],
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(snap)}), \
                    patch.object(WR, "object_file", side_effect=FileNotFoundError("no local latest.json")):
                res = WR.claude_readings(now)
            self.assertIn("acct_a", res)
            self.assertEqual(res["acct_a"]["week_pct_left"], 64.0)
            self.assertEqual(res["acct_a"]["source"], "MEASURED")


class TestAccountUsageGenaiAndNonCircularity(unittest.TestCase):
    def test_read_genai_status_prefers_fresh_augur_without_spawning(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as td:
            snap = write_snapshot(Path(td) / "snapshot.json", now=now, genai={
                "observed_at": now - 20,
                "rows": [
                    {"account": "acct_idle", "active": False, "left_pct": 99.0, "measured_at": now - 30},
                    {"account": "acct_active", "active": True, "left_pct": 73.5, "measured_at": now - 30},
                ],
            })
            with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(snap)}), \
                    patch.object(AU.subprocess, "run", side_effect=AssertionError("must not spawn genai-switch")):
                status = AU.read_genai_status()
            self.assertEqual(status[0], "ok")
            line, ok = AU._genai_line(now, status)
            self.assertTrue(ok)
            self.assertIn("73.5% left", line)

    def test_read_genai_status_falls_back_when_augur_stale_or_missing(self):
        now = time.time()
        with tempfile.TemporaryDirectory() as td:
            stale = write_snapshot(Path(td) / "stale.json", now=now, written_at=now - 1500, genai={
                "rows": [{"account": "acct_active", "active": True, "left_pct": 73.5, "measured_at": now - 1500}],
            })
            for p in (stale, Path(td) / "missing.json"):
                with patch.dict(os.environ, {"AUGUR_SNAPSHOT": str(p)}), \
                        patch.object(AU, "GENAI_SWITCH", str(Path(td) / "no-such-tool")):
                    self.assertEqual(AU.read_genai_status(), ("absent", None))

    def test_read_now_upstream_provider_does_not_read_augur_snapshot(self):
        # Critical non-circularity guard: Augur calls `account_usage.py now --json` -> `read_now()`.
        with tempfile.TemporaryDirectory() as td:
            with patch.object(AU, "DATA_DIR", Path(td)), \
                    patch.object(AS, "load_snapshot", side_effect=AssertionError("read_now must never read Augur")):
                st = AU.read_now()
            self.assertEqual(st["accounts"], {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
