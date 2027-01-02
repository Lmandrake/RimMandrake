#!/usr/bin/env python3
"""Test how the tip check reopens an ejected item's ticket."""
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import tip_eject as TE


def _git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True)
    return r.stdout.strip()


class BuildColandedTest(unittest.TestCase):
    def _repo(self, d):
        _git(d, "init", "-q", "-b", "main")
        _git(d, "config", "user.email", "t@t")
        _git(d, "config", "user.name", "t")
        for rel, body in (("a.txt", "good\n"), ("shared.py", "x = 1\n"), ("infrastructure/state/note.txt", "base\n")):
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
        _git(d, "add", "-A")
        _git(d, "commit", "-qm", "base")
        return _git(d, "rev-parse", "HEAD")

    def _commit(self, d, files, msg, epoch=None):
        for rel, body in files.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
        _git(d, "add", "-A")
        env = dict(os.environ)
        if epoch is not None:
            stamp = f"{int(epoch)} +0000"
            env["GIT_AUTHOR_DATE"] = stamp
            env["GIT_COMMITTER_DATE"] = stamp
        subprocess.run(["git", "-C", d, "commit", "-qm", msg], check=True, capture_output=True, text=True, env=env)
        return _git(d, "rev-parse", "HEAD")

    def test_colanded_multi_commit_publish_reverts_as_one_unit(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_coland_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-bench-test-1797039866"
            c1 = self._commit(
                d,
                {"a.txt": "bad_v1\n", "shared.py": "x = 2\n", "infrastructure/state/note.txt": "from c1\n"},
                "RIMMANDRAKE_TEST_COLAND: first commit\n\n" + unit,
            )
            c2 = self._commit(
                d,
                {"a.txt": "bad_v2\n", "extra.py": "y = 9\n"},
                "RIMMANDRAKE_TEST_COLAND: second commit\n\n" + unit,
            )
            c3 = self._commit(d, {"other.txt": "keep me\n"}, "unrelated later commit")
            msg = TE.message(d, c1, "check_a.py", "FAIL bad", "RIMMANDRAKE_TEST_COLAND")
            rev, why = TE.build(d, c1, c3, msg)
            self.assertIsNone(why, f"expected co-landed revert to succeed, got: {why}")
            self.assertEqual(_git(d, "show", f"{rev}:a.txt"), "good")
            self.assertEqual(_git(d, "show", f"{rev}:shared.py"), "x = 1")
            self.assertEqual(_git(d, "show", f"{rev}:other.txt"), "keep me")
            self.assertEqual(_git(d, "show", f"{rev}:infrastructure/state/note.txt"), "from c1")
            self.assertNotIn("extra.py", _git(d, "ls-tree", "-r", "--name-only", rev).splitlines())
            body = _git(d, "show", "-s", "--format=%B", rev)
            self.assertEqual(body.splitlines().count(f"{TE.TRAILER}: {c1}"), 1)
            self.assertIn(c2[:12], body)
            paths, pwhy = TE.ejected_paths(d, c1, c3)
            self.assertIsNone(pwhy)
            self.assertEqual(sorted(paths), ["a.txt", "extra.py", "shared.py"])

    def test_unrelated_overlapping_commit_still_refuses(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_unrel_") as d:
            self._repo(d)
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "break\n\nMade-in-unit: rm-detached-A")
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "later edit\n\nMade-in-unit: rm-detached-B")
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")

    def test_non_contiguous_same_unit_does_not_sweep_middle_commit(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_gap_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-A"
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + unit)
            self._commit(d, {"middle.txt": "innocent\n"}, "unrelated middle commit")
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "part 2\n\n" + unit)
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")

    def test_same_item_different_unit_does_not_group(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_diffunit_") as d:
            self._repo(d)
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "RIMMANDRAKE_TEST_ITEM: part 1\n\nMade-in-unit: rm-detached-A")
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "RIMMANDRAKE_TEST_ITEM: part 2\n\nMade-in-unit: rm-detached-B")
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", "RIMMANDRAKE_TEST_ITEM"))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")

    def test_prose_run_python_does_not_group(self):
        for cmd2 in ("Run: python3 selftest_b.py", "Run: python3 selftest_a.py"):
            with tempfile.TemporaryDirectory(prefix="tip_eject_proserun_") as d:
                self._repo(d)
                c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "first edit\n\nRun: python3 selftest_a.py")
                c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "second unrelated edit\n\n" + cmd2)
                rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
                self.assertIsNone(rev)
                self.assertIn("does not apply cleanly", why or "")

    def test_asymmetric_explicit_trailer_does_not_group(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_asym_") as d:
            self._repo(d)
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "RIMMANDRAKE_TEST_ITEM: part 1\n\nMade-in-unit: rm-detached-A")
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "RIMMANDRAKE_TEST_ITEM: human follow-up")
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", "RIMMANDRAKE_TEST_ITEM"))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")

    def test_separate_publish_outside_time_window_does_not_group(self):
        sess = "Made-in-session: 11111111-2222-3333-4444-555555555555"
        with tempfile.TemporaryDirectory(prefix="tip_eject_window_in_") as d:
            self._repo(d)
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + sess, epoch=1798800000)
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "part 2\n\n" + sess,
                              epoch=1798800000 + TE.COLANDED_WINDOW_S)
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(why, why)
            self.assertEqual(_git(d, "show", f"{rev}:a.txt"), "good")
        with tempfile.TemporaryDirectory(prefix="tip_eject_window_") as d:
            self._repo(d)
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + sess, epoch=1798800000)
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "later separate publish\n\n" + sess,
                              epoch=1798800000 + TE.COLANDED_WINDOW_S + 60)
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")

    def test_clean_single_commit_does_not_pull_in_colanded_followup(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_single_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-clean-1"
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + unit)
            c2 = self._commit(d, {"extra.py": "keep_me = 1\n"}, "part 2\n\n" + unit)
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(why, why)
            self.assertEqual(_git(d, "show", f"{rev}:a.txt"), "good")
            self.assertEqual(_git(d, "show", f"{rev}:extra.py"), "keep_me = 1")
            paths, pwhy = TE.ejected_paths(d, c1, c2)
            self.assertIsNone(pwhy)
            self.assertEqual(paths, ["a.txt"])

    def test_minimal_colanded_prefix_stops_before_non_conflicting_third(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_prefix_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-prefix-1"
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + unit)
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "part 2\n\n" + unit)
            c3 = self._commit(d, {"extra.py": "v1\n"}, "part 3\n\n" + unit)
            c4 = self._commit(d, {"extra.py": "v2\n"}, "unrelated later edit to extra.py")
            rev, why = TE.build(d, c1, c4, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(why, why)
            self.assertEqual(_git(d, "show", f"{rev}:a.txt"), "good")
            self.assertEqual(_git(d, "show", f"{rev}:extra.py"), "v2")
            body = _git(d, "show", "-s", "--format=%B", rev)
            self.assertIn(c2[:12], body)
            self.assertNotIn(c3[:12], body)

    def test_tip_check_revert_barrier_and_later_unrelated_conflict(self):
        with tempfile.TemporaryDirectory(prefix="tip_eject_barrier_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-bar-1"
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + unit)
            self._commit(d, {"other.txt": "r\n"}, f"Tip check ejects x\n\n{unit}\n{TE.TRAILER}: {'0' * 40}")
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "part 2\n\n" + unit)
            rev, why = TE.build(d, c1, c2, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")
        with tempfile.TemporaryDirectory(prefix="tip_eject_unrel_c3_") as d:
            self._repo(d)
            unit = "Made-in-unit: rm-detached-unrel-1"
            c1 = self._commit(d, {"a.txt": "bad_v1\n"}, "part 1\n\n" + unit)
            c2 = self._commit(d, {"a.txt": "bad_v2\n"}, "part 2\n\n" + unit)
            c3 = self._commit(d, {"a.txt": "unrelated_v3\n"}, "unrelated later edit to a.txt")
            rev, why = TE.build(d, c1, c3, TE.message(d, c1, "check_a.py", "FAIL", None))
            self.assertIsNone(rev)
            self.assertIn("does not apply cleanly", why or "")


class ReopenTest(unittest.TestCase):
    def test_live_refusal_prevents_note(self):
        def run(argv, **kwargs):
            if argv[2] == "live":
                return subprocess.CompletedProcess(argv, 1, "", "fixture: live refused")
            return subprocess.CompletedProcess(argv, 0, "noted", "")

        say = mock.Mock()
        with mock.patch.dict(os.environ, {"RM_UNDER_SELFTEST": ""}), \
                mock.patch.object(TE.P, "holds_the_door", return_value=True), \
                mock.patch.object(TE.P, "kept_root", return_value="/fixture"), \
                mock.patch.object(TE.subprocess, "run", side_effect=run) as cli:
            why = TE.reopen("/fixture", "RIMMANDRAKE_FIX_THE_BREAK", "done", "fixture red", say=say)

        self.assertEqual([call.args[0][2] for call in cli.call_args_list], ["live"])
        self.assertIn("live refused", why or "")
        say.assert_not_called()


if __name__ == "__main__":
    unittest.main()
