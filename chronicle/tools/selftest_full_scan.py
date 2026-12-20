"""Offline tests of the chronicle's full scan (full_scan.py): the fixed-seed tenth, the resumable rating of one
record with the quote check and the re-ask, the account gate as a wait, and the one-line progress.

    cd chronicle/tools && python3 selftest_full_scan.py
"""
from functools import partial
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import full_scan as FS

RECORD = "## Lukas\nPlease fix the sand lion.\n## Claude\nI fixed the Sand lion and the test passes.\n"


def answer(quote="I fixed the Sand lion and the test passes.", line=4):
    return json.dumps({
        "form_version": 1,
        "moods": {"innovation_and_dreaming": {"level": 0, "quote": "", "line": 0},
                  "repair_and_implementation": {"level": 1, "quote": quote, "line": line},
                  "despair_and_frustration": {"level": 0, "quote": "", "line": 0},
                  "triumph_and_overcoming": {"level": 1, "quote": "the test passes", "line": 4}},
        "work_kind": {"design_and_inspiration": 0, "coding_and_implementation": 100, "testing_and_debugging": 0,
                      "pipeline": 0, "hardware": 0, "other": 0},
        "topics": ["sand lion"],
        "presence": {"value": "user_at_keyboard", "evidence": "Please fix", "line": 2},
        "quotes": [{"who": "user", "text": "Please fix the sand lion.", "line": 2}],
        "project_state": "A fix landed."})


class Door:
    """a stub reader door: returns the queued answers in order and keeps every prompt it was sent."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt, rid, attempt, tmpdir):
        self.prompts.append((prompt, attempt))
        a = self.answers.pop(0)
        return (a if isinstance(a, tuple) else (0, a, "stub-model", ""))


class Repo:
    def __init__(self, d):
        self.root = Path(d)
        (self.root / "conversations").mkdir()
        (self.root / "conversations" / "r1.md").write_text(RECORD, encoding="utf-8")
        self.rec = {"id": "r1", "path": "conversations/r1.md", "span": 9}
        self.out = self.root / "out"
        self.tmp = self.root / "tmp"
        self.tmp.mkdir()

    def rate(self, reader, door):
        return FS.rate_record(reader, self.rec, str(self.root), str(self.out), str(self.tmp), door)

    def saved(self, reader="gemini"):
        return json.loads((self.out / reader / "r1.json").read_text(encoding="utf-8"))


class TenthTest(unittest.TestCase):
    def test_tenth_is_fixed_by_its_seed_and_spread_over_every_span(self):
        pool = [{"id": "s%d-%03d" % (s, i), "path": "x", "span": s} for s, n in ((5, 47), (6, 111), (9, 1457))
                for i in range(n)]
        a, b = FS.draw_tenth(pool, 20261213), FS.draw_tenth(pool, 20261213)
        self.assertEqual(a, b)
        self.assertEqual(len(a), len(set(a)))
        by = {}
        for rid in a:
            by.setdefault(int(rid[1:rid.index("-")]), []).append(rid)
        self.assertEqual({s: len(v) for s, v in by.items()}, {5: 5, 6: 11, 9: 146})
        self.assertNotEqual(a, FS.draw_tenth(pool, 1))


class RateTest(unittest.TestCase):
    def test_exact_quotes_store_a_good_rating_that_is_never_asked_again(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            door = Door(answer())
            self.assertEqual(r.rate("gemini", door), "good")
            doc = r.saved()
            self.assertEqual(doc["state"], "good")
            self.assertEqual(doc["quote_check"]["not_found"], 0)
            self.assertEqual(len(doc["attempts"]), 1)
            self.assertEqual(r.rate("gemini", Door()), "kept")     # an empty door: any call would raise

    def test_a_quote_not_in_the_record_is_asked_again_with_the_quote_named(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            door = Door(answer(quote="I fixed the Sandlion."), answer())
            self.assertEqual(r.rate("gemini", door), "good")
            self.assertEqual(len(door.prompts), 2)
            second, attempt = door.prompts[1]
            self.assertIn("I fixed the Sandlion.", second)
            self.assertNotIn("I fixed the Sandlion.", door.prompts[0][0])
            self.assertEqual([p[1] for p in door.prompts], [1, 2])
            doc = r.saved()
            self.assertEqual(doc["state"], "good")
            self.assertEqual(doc["attempts"][0]["not_found"][0]["text"], "I fixed the Sandlion.")

    def test_a_reader_that_keeps_misquoting_ends_as_quote_fault_and_is_not_asked_again(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            bad = answer(quote="never said")
            door = Door(*[bad] * (1 + FS.MAX_REASKS))
            self.assertEqual(r.rate("gemini", door), "quote_fault")
            self.assertEqual(len(door.prompts), 1 + FS.MAX_REASKS)
            self.assertEqual(r.saved()["state"], "quote_fault")
            self.assertEqual(r.rate("gemini", Door()), "kept")

    def test_a_door_error_spends_no_try_and_an_unreadable_answer_does(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            self.assertEqual(r.rate("gpt", Door((21, "", None, "usage limit"))), "door_error")
            self.assertEqual(r.saved("gpt")["state"], "door_error")
            self.assertEqual(r.saved("gpt")["answer_tries"], 0)
            for _ in range(FS.MAX_ANSWER_TRIES - 1):
                self.assertEqual(r.rate("gpt", Door("no json here")), "unreadable")
            self.assertEqual(r.rate("gpt", Door("still no json")), "failed")
            self.assertEqual(r.saved("gpt")["answer_tries"], FS.MAX_ANSWER_TRIES)
            self.assertEqual(r.rate("gpt", Door()), "kept")
            # every attempt number is new, so a door that refuses an identical payload never sees one
            self.assertEqual([a["attempt"] for a in r.saved("gpt")["attempts"]], list(range(1, FS.MAX_ANSWER_TRIES + 2)))

    def test_the_gemini_door_asks_to_resend_because_a_record_it_is_called_for_has_no_answer(self):
        # the door is called only for a record with no stored answer; a run that died with a call in flight left the
        # same packet in Dispatch's ledger as sent, and without --resend the door refuses it for ever (door_error)
        seen = {}

        def fake_run(cmd, **kw):
            seen["cmd"] = cmd
            return type("P", (), {"returncode": 0, "stdout": "{}", "stderr": ""})()

        with TemporaryDirectory() as d, patch.object(FS.subprocess, "run", fake_run):
            FS.door_gemini("prompt", "r1", 1, d)
        self.assertIn("--resend", seen["cmd"])

    def test_no_partial_file_is_left_beside_the_ratings(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            r.rate("gemini", Door(answer()))
            self.assertEqual(sorted(os.listdir(r.out / "gemini")), ["r1.json"])

    def test_interrupted_rating_update_preserves_the_previous_rating(self):
        def partial_dump(doc, stream, **kwargs):
            stream.write("{")
            raise OSError("interrupted rating write")

        with TemporaryDirectory() as d:
            r = Repo(d)
            self.assertEqual(r.rate("gemini", Door("no json here")), "unreadable")
            rating = r.out / "gemini" / "r1.json"
            previous = rating.read_bytes()

            with patch.object(FS.json, "dump", side_effect=partial_dump):
                with self.assertRaisesRegex(OSError, "interrupted rating write"):
                    r.rate("gemini", Door(answer()))

            self.assertEqual(rating.read_bytes(), previous)
            self.assertEqual(sorted(os.listdir(rating.parent)), ["r1.json"])


class ReaderLoopTest(unittest.TestCase):
    def run_reader(self, repo, recs, door, gap=0, commit=lambda *args, **kwargs: None):
        with patch.multiple(FS, REPO=str(repo.root), OUT=str(repo.out),
                            DOORS={"gpt": door}, records_for=lambda reader: recs,
                            can_use=lambda reader: (True, "yes"), pipe_off=lambda: None,
                            say=lambda *args: None, log=lambda *args: None, commit=commit):
            FS.reader_loop("gpt", 1, gap, 0, str(repo.tmp))

    def test_elapsed_time_publishes_pending_ratings_before_the_next_batch(self):
        # A shutdown-only publish lets early ratings age past the dirt hour (see CommitPaceTest).
        with TemporaryDirectory() as d:
            repo = Repo(d)
            recs = [dict(repo.rec, id="r%d" % i) for i in range(1, 6)]
            pending = "chronicle/record/full_scan/gpt/r1.json"
            published = []
            now = 1000
            state = {"n": 0, "t": now}

            def door(prompt, rid, attempt, tmpdir):
                nonlocal now
                if rid == "r2":
                    now += FS.COMMIT_EVERY_S + 1
                return 0, answer(), "stub-model", ""

            def run(cmd, **kwargs):
                if cmd[0] == "git":
                    return FS.subprocess.CompletedProcess(cmd, 0, "?? " + pending + "\n", "")
                self.assertEqual(cmd[0], str(repo.root / "publish"))
                published.append((now, (repo.out / "gpt/r5.json").exists(), cmd))
                return FS.subprocess.CompletedProcess(cmd, 0, "PUBLISHED", "")

            with patch.object(FS.time, "time", lambda: now), patch.object(FS.subprocess, "run", run):
                self.run_reader(repo, recs, door, commit=partial(FS.commit, state=state))

            self.assertTrue((repo.out / "gpt/r5.json").exists())
            self.assertTrue(published)
            when, last_saved, cmd = published[0]
            self.assertEqual(when, 1000 + FS.COMMIT_EVERY_S + 1)
            self.assertFalse(last_saved)
            self.assertIn(pending, cmd)

    def test_unreadable_answer_is_retried_in_the_same_run(self):
        with TemporaryDirectory() as d:
            repo = Repo(d)
            door = Door("no json here", answer())
            self.run_reader(repo, [repo.rec], door)
            self.assertEqual(len(door.prompts), 2)
            self.assertEqual(repo.saved("gpt")["state"], "good")

    def test_gpt_gap_spaces_reasks_and_calls_for_different_records(self):
        with TemporaryDirectory() as d:
            repo = Repo(d)
            second = dict(repo.rec, id="r2")
            replies = Door(answer(quote="never said"), answer(), answer())
            starts = []
            now = 0

            def sleep(seconds):
                nonlocal now
                now += seconds

            def door(*args):
                starts.append(now)
                sleep(2)
                return replies(*args)

            with patch.multiple(FS.time, monotonic=lambda: now, sleep=sleep):
                self.run_reader(repo, [repo.rec, second], door, gap=10)
            self.assertEqual(len(starts), 3)
            self.assertGreaterEqual(starts[1] - starts[0], 10)
            self.assertGreaterEqual(starts[2] - starts[1], 10)


class LaunchTest(unittest.TestCase):
    def test_a_restart_takes_the_same_unit_name_again(self):
        import control
        seen = []

        class Done:
            refused, returncode, why = False, 0, None

        with patch.object(control, "launch_unit", lambda args, spec, **kw: seen.append(spec) or Done()):
            FS.main(["launch", "--gemini-jobs", "1"])
        self.assertEqual(seen[0]["unit"], FS.UNIT)
        self.assertTrue(seen[0].get("reuse_name"))


class GateTest(unittest.TestCase):
    def test_a_refusal_is_a_wait_and_an_off_switch_ends_the_loop(self):
        slept, said = [], iter([(False, "agy under its line"), (False, "agy under its line"), (True, "yes")])
        self.assertTrue(FS.wait_for_room("gemini", lambda r: next(said), lambda: None, slept.append, lambda *a: None))
        self.assertEqual(slept, [FS.GATE_POLL_S, FS.GATE_POLL_S])
        self.assertFalse(FS.wait_for_room("gemini", lambda r: (False, "x"), lambda: "pipe off family:chronicle_scan",
                                          slept.append, lambda *a: None))


class StatusTest(unittest.TestCase):
    def test_the_rate_counts_only_the_time_the_ratings_took_not_the_whole_window(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            recs = [dict(r.rec, id="r%d" % i) for i in range(1, 13)]
            now = FS.time.time()
            for i, rec in enumerate(recs[:10]):                  # ten ratings over the last half hour
                (r.out / "gemini").mkdir(parents=True, exist_ok=True)
                f = r.out / "gemini" / (rec["id"] + ".json")
                f.write_text(json.dumps({"state": "good"}), encoding="utf-8")
                os.utime(f, (now - 1800 + i * 200, now - 1800 + i * 200))
            line = FS.status_line("gemini", recs, str(r.out), now=now)
            self.assertIn("20.0/h", line)                     # 10 in 30 min, not 10 in 3 h (3.3/h)
            self.assertIn("left 2", line)

    def test_progress_is_one_line_per_reader_with_done_failed_left_and_rate(self):
        with TemporaryDirectory() as d:
            r = Repo(d)
            r.rate("gemini", Door(answer()))
            line = FS.status_line("gemini", [r.rec, {"id": "r2", "path": "conversations/r2.md", "span": 9}],
                                  str(r.out), now=FS.time.time())
            self.assertIn("gemini:", line)
            self.assertIn("done 1", line)
            self.assertIn("failed 0", line)
            self.assertIn("left 1", line)
            self.assertIn("/h", line)
            self.assertNotIn("\n", line)


class CommitPaceTest(unittest.TestCase):
    def test_the_scan_lands_its_ratings_well_inside_the_seat_dirt_hour(self):
        # The danger: the scan writes in the seat clone, and seat_dirt counts a path dirty past STALE_MIN as dirt.
        # A time pace equal to that hour plus the wait for the next rating and the publish rang SEAT_CLONE_DIRT
        # (incident work_belt-20261220011605: 12 gemini ratings dirty 60-69 min, landed by 12dfe6df6d at 17:12 PST).
        import seat_dirt
        self.assertLessEqual(FS.COMMIT_EVERY_S, seat_dirt.STALE_MIN * 60 // 2)


if __name__ == "__main__":
    unittest.main()
