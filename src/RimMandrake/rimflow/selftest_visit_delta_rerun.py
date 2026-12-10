#!/usr/bin/env python3
"""Offline regression for design/specs/2026-12-10-delta-rerun-cause/boundary.md. No game access."""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import build_match as B
import maturation as M
import rerun_relation as R


class VisitDeltaRerun(unittest.TestCase):
    def row(self):
        return dict(mod_hash="old", mod_sha="old", game_build="1.7", active_mods=["core"], tier="small")

    def test_missing_walk_defers_untouched_rows(self):
        tests = [(t, {}) for t in ("changed", "kept", "unknown", "new", "unread")]
        last = {t: self.row() for t, _ in tests if t != "new"}
        relation = {"rows": {"changed": {"state": "touched", "why": "member changed"},
                             "kept": {"state": "untouched"},
                             "unread": {"state": "unreadable", "why": "declaration missing"}}}
        res = B.compare(tests, last, {"why": ["no walk savegame"]}, lambda _: (None, "unused"), relation)
        self.assertEqual(set(res["rerun"]), {"changed", "new", "unread"})
        self.assertEqual(set(res["waiting"]), {"kept", "unknown"})
        self.assertEqual(res["count"], 0)
        self.assertTrue(res["walk_why"])
        self.assertTrue(all(not r["counts"] for r in res["rows"].values()))
        # The actual command must not print waiting rows as RERUN or pass an unreadable walk.
        with tempfile.TemporaryDirectory() as root, patch.object(B, "check_visit", return_value=res):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = B.main(["check", "--root", root, "--mod", "Mod"])
        self.assertEqual(rc, 1)
        names = {line.split()[1].rstrip(":") for line in out.getvalue().splitlines() if line.startswith("RERUN ")}
        self.assertEqual(names, {"changed", "new", "unread"})
        self.assertIn("WAIT  read the walk build", out.getvalue())
        only_wait = B.compare([("kept", {})], last, {"why": ["missing save"]}, lambda _: (None, ""), relation)
        with tempfile.TemporaryDirectory() as root, patch.object(B, "check_visit", return_value=only_wait):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(B.main(["check", "--root", root, "--mod", "Mod"]), 1)

    def test_readable_walk_still_checks_build_and_list(self):
        r = self.row()
        walk = dict(mod_hash="new", game_build="1.7", active_mods=["core"], why=[])
        rel = {"rows": {"kept": {"state": "untouched", "old": "old"}}}
        tiers = lambda _: (["core"], "")
        self.assertEqual(B.compare([("kept", {})], {"kept": r}, walk, tiers, rel)["count"], 1)
        for change in ({"game_build": "1.6"}, {"active_mods": ["other"]}):
            with patch.object(B, "other_tier_match", return_value=(None, "")):
                got = B.compare([("kept", {})], {"kept": dict(r, **change)}, walk, tiers, rel)
            self.assertEqual(got["rerun"], ["kept"])
            self.assertEqual(got["count"], 0)

    def test_sitting_brief_uses_source_relation(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "design", "concepts", "Mod"))
            brief = M.ingame_brief_text(root, "Mod")[0]
        # Commands after a fix are distinct from the walk match at the exit.
        first = brief.split("If you change the mod in the sitting,", 1)[1].split("Run each", 1)[0]
        fix = brief.split("**Mod wrong, and you can fix it**", 1)[1].split("**Mod wrong, and you cannot", 1)[0]
        self.assertIn("rerun_relation.py --mod Mod", first)
        self.assertIn("rerun_relation.py --mod Mod", fix)
        self.assertNotIn("build_match.py check", first + fix)
        self.assertIn("build_match.py check --mod Mod", brief)

    def test_gss_poll_fix_reruns_only_related_checks(self):
        tt, err = M.read_json(B.REPO, "GimmeSomeSlack", "version/test_table.json")
        self.assertIsNotNone(tt, err)
        tests = M.ingame_tests(tt)
        last = {t: dict(self.row(), mod_sha="faba43d998~1") for t, _ in tests}
        rel = R.relate(B.REPO, "GimmeSomeSlack", dict(tests), last, new="faba43d998")
        self.assertEqual((len(rel["touched"]), len(rel["untouched"])), (159, 75))
        res = B.compare(tests, last, {"why": ["the walk savegame (none named) is not on disk"]},
                        lambda _: (None, "unused"), rel)
        self.assertEqual(set(res["rerun"]), set(rel["touched"]))
        self.assertEqual(len(res["waiting"]), 75)
        self.assertEqual(res["count"], 0)


if __name__ == "__main__":
    unittest.main()
