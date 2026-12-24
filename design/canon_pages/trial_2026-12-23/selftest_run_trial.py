#!/usr/bin/env python3
"""Offline regression test for run_trial.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_trial  # noqa: E402


class RunTrialJudge(unittest.TestCase):
    def test_judge_creates_raw_dir_in_fresh_room(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = os.path.join(tmp, "work")
            room = os.path.join(tmp, "fresh_room")
            os.makedirs(work)
            os.makedirs(room)

            questions = {"questions": [{"id": "q1", "ask": "How many suns?", "answer": "One.", "outdated": "Two."}]}
            answers = {
                "files_1": {"reply": {"q1": "One."}, "weighted_v2": 100, "turns": 2, "seconds": 5, "models": [], "tool_calls": 1},
                "page_1": {"reply": {"q1": "Two."}, "weighted_v2": 50, "turns": 1, "seconds": 2, "models": [], "tool_calls": 0},
            }
            with open(os.path.join(work, "questions.json"), "w", encoding="utf-8") as f:
                json.dump(questions, f)
            with open(os.path.join(work, "answers.json"), "w", encoding="utf-8") as f:
                json.dump(answers, f)

            model = run_trial.role_launch.launch_model("opus")

            def fake_subproc(argv, input, cwd, env, capture_output, text):
                self.assertEqual(cwd, os.path.join(room, "judge"))
                self.assertTrue(os.path.isdir(cwd))
                # Grade "One." as RIGHT and "Two." as OUTDATED based on the shuffled lines in the prompt.
                grades = {}
                for line in input.splitlines():
                    if line.startswith(("1. ", "2. ")):
                        idx, text_ans = line.split(". ", 1)
                        grades[idx] = "RIGHT" if text_ans == "One." else "OUTDATED"
                event = {
                    "type": "result",
                    "is_error": False,
                    "result": json.dumps({"q1": grades}),
                    "num_turns": 1,
                    "duration_ms": 1000,
                    "modelUsage": {
                        model: {"inputTokens": 10, "outputTokens": 5, "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}
                    },
                }
                return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(event) + "\n", stderr="")

            with mock.patch.object(run_trial, "HERE", work), \
                 mock.patch.object(run_trial.subprocess, "run", side_effect=fake_subproc):
                run_trial.judge(room)

            self.assertTrue(os.path.isfile(os.path.join(room, "raw", "judge_1.jsonl")))
            self.assertTrue(os.path.isfile(os.path.join(room, "raw", "judge_2.jsonl")))
            with open(os.path.join(work, "grades.json"), encoding="utf-8") as f:
                saved = json.load(f)
            for j in ("judge_1", "judge_2"):
                self.assertEqual(saved[j]["grades"]["files_1"]["q1"], "RIGHT")
                self.assertEqual(saved[j]["grades"]["page_1"]["q1"], "OUTDATED")


if __name__ == "__main__":
    unittest.main()
