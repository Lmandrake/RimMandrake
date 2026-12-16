#!/usr/bin/env python3
"""Context choices read changed control settings in the same process, with no publish."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control as C
import control_settings as S
import left_open_continue as LOC
import modledger as ML


class SteeringContext(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory(prefix="steering-context-")
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {
            "RM_CONTROL_DB": str(Path(self.tmp.name) / "control.db"),
            "RM_CONTROL_UNSEEDED": "1",
            "RM_UNDER_SELFTEST": "1",
        })
        self.env.start()
        # a mod holder's run (RM_MODLEDGER_WRITER=HOLDER.run-...) that runs this file must not make it write as that
        # holder: modledger.append refuses a DISPATCH line then (a GimmeSomeSlack holder run, 2026-12-10)
        for key in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN"):
            os.environ.pop(key, None)
        self.addCleanup(self.env.stop)
        C.init(seed_settings=False)
        S.seed_fixture_store(os.environ["RM_CONTROL_DB"], steps=["steering-context", "steering-rest"])
        self.progress = [{"text": "PROGRESS: saved the current work"}]

    def set_value(self, name, value):
        S.set_values({name: value}, "exercise context choice without a publish")

    def test_resume_reads_store(self):
        self.set_value("context.resume_max_tokens", 200000)
        self.assertTrue(LOC.whole_or_fresh(175000, self.progress)[0])
        self.set_value("context.resume_max_tokens", 160000)
        self.assertFalse(LOC.whole_or_fresh(175000, self.progress)[0])
        self.assertTrue(LOC.whole_or_fresh(175000, [])[0])
        self.assertFalse(LOC.whole_or_fresh(None, self.progress)[0])
        with patch.object(LOC, "blind_role", return_value=None), \
                patch.object(LOC, "ended_transcript", return_value=("plain-session", "transcript")), \
                patch.object(LOC.DH, "context_tokens", return_value=175000):
            self.set_value("context.checkpoint_resume_max_tokens", 350000)
            self.set_value("context.resume_max_tokens", 200000)
            self.assertEqual(LOC.resume_choice({}, {"progress": self.progress}, 0)[0], "plain-session")
            self.set_value("context.resume_max_tokens", 160000)
            choice = LOC.resume_choice({}, {"progress": self.progress}, 0)
            self.assertIsNone(choice[0])
            self.assertIn("160000", choice[1])

    def test_checkpoint_reads_store(self):
        # Only session discovery is staged. resume_choice itself decides which limit applies.
        with patch.object(LOC, "blind_role", return_value=None), \
                patch.object(LOC, "ended_transcript", return_value=("saved-session", "transcript")), \
                patch.object(LOC.DH, "context_tokens", return_value=300000):
            self.set_value("context.checkpoint_resume_max_tokens", 310000)
            choice = LOC.resume_choice({}, {"note": "LEFT OPEN: saved", "progress": self.progress}, 0)
            self.assertEqual(choice[0], "saved-session")
            self.set_value("context.checkpoint_resume_max_tokens", 290000)
            choice = LOC.resume_choice({}, {"note": "LEFT OPEN: saved", "progress": self.progress}, 0)
            self.assertIsNone(choice[0])
            self.assertIn("290000", choice[1])

    def test_bundle_checkpoint_reads_store(self):
        import work_bundle as WB
        # runs_dir is staged too: the real one makes the live state folder from a selftest (/mnt on the Mac: OSError)
        with patch.object(LOC, "result_reload", return_value=False), \
                patch.object(LOC.DH, "runs_dir", return_value=self.tmp.name), \
                patch.object(LOC, "ended_transcript", return_value=("bundle-session", "transcript")), \
                patch.object(WB, "context_reading", return_value={"verdict": "GO ON", "tokens": 300000, "why": "read"}):
            self.set_value("context.checkpoint_resume_max_tokens", 310000)
            self.assertEqual(LOC.bundle_resume_choice({}, {"state_file": "bundle-state"})[0], "bundle-session")
            self.set_value("context.checkpoint_resume_max_tokens", 290000)
            self.assertIsNone(LOC.bundle_resume_choice({}, {"state_file": "bundle-state"})[0])

    def test_holder_reads_store(self):
        events = [{"id": "session", "writer": "DISPATCH", "kind": "session.id", "subject": "session",
                   "body": {"session_id": "holder-session", "context_tokens": 390000}}]
        self.set_value("context.holder_max_tokens", 410000)
        self.assertEqual(ML.resume_plan(self.tmp.name, "Sample", events=events)["action"], "resume")
        self.assertFalse(ML.reduce(events)["session"]["rotate_due"])
        self.set_value("context.holder_max_tokens", 380000)
        self.assertEqual(ML.resume_plan(self.tmp.name, "Sample", events=events)["action"], "rotate")
        self.assertTrue(ML.reduce(events)["session"]["rotate_due"])
        self.assertEqual(ML.config()["holder_context_ceiling_tokens"], 380000)
        self.assertEqual(ML.resume_plan(self.tmp.name, "Sample", events=[])["action"], "packet")

    def test_packet_budget_reads_store(self):
        self.set_value("modledger.packet_budget_tokens", 5000)
        self.assertEqual(ML.config()["packet_budget_tokens"], 5000)
        _text, info = ML.packet_from("Sample", [])
        self.assertFalse(info["over_budget"])
        self.set_value("modledger.packet_budget_tokens", 100)
        self.assertEqual(ML.config()["packet_budget_tokens"], 100)
        _text, info = ML.packet_from("Sample", [])
        self.assertTrue(info["over_budget"])

    def test_lease_idle_reads_store(self):
        root, mod = self.tmp.name, "LeaseSample"
        ML.append(root, mod, "DISPATCH", "version.open", "version", version="0.1.0",
                  body={"version": "0.1.0"}, ts="2030-01-01T00:00:00Z", views=False)
        token = ML.grant(root, mod, "holder", ts="2030-01-01T00:00:00Z", views=False)
        self.set_value("modledger.lease_idle_minutes", 60)
        self.assertEqual(ML.config()["lease_idle_minutes"], 60)
        ML.append(root, mod, "HOLDER.holder", "lease.renew", "lease", token=token,
                  now="2030-01-01T00:30:00Z", ts="2030-01-01T00:30:00Z", views=False)
        self.set_value("modledger.lease_idle_minutes", 20)
        self.assertEqual(ML.config()["lease_idle_minutes"], 20)
        with self.assertRaisesRegex(ML.ModLedgerError, "lapsed"):
            ML.append(root, mod, "HOLDER.holder", "lease.renew", "lease", token=token,
                      now="2030-01-01T01:00:00Z", ts="2030-01-01T01:00:00Z", views=False)


if __name__ == "__main__":
    unittest.main()
