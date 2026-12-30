#!/usr/bin/env python3
"""A consult goes to Gemini first; Codex answers only what Gemini cannot, or what names Codex.

    python3 src/RimMandrake/Utils/selftest_consult_gemini_first.py

Danger guarded: Codex's week was gone two days after its reset (Dec 29 2026: 51% to 44% in 26 minutes), and part of it went to
questions with no picture to draw. With the hold up, those questions ended with no answer at all. No model runs here.
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import gpt_consult as G  # noqa: E402
import picture_judge as PJ  # noqa: E402


class Consult(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("RM_CONSULT_PROVIDER", None)

    def run_it(self, *args, room=(True, "yes"), gemini="Gemini says so", gate=0):
        """-> (exit code, stdout, stderr, the Gemini mock, the Codex door's ask mock, the receipt mock)."""
        answer = SimpleNamespace(job=None, outcome="ANSWERED", text="Codex says so", rc=0, tokens=None, seconds=1.0, home=None,
                                 refused_tool_calls=[], detail="", exit_code=0, retried=False)
        door = SimpleNamespace(resolve_side=Mock(return_value="test"), build_prompt=Mock(return_value="q"), ask=Mock(return_value=answer))
        ask = Mock(side_effect=gemini) if isinstance(gemini, Exception) else Mock(return_value=PJ._answer(gemini, "gemini", "gemini-x", 1.0))
        out, err = io.StringIO(), io.StringIO()
        with patch.object(G, "door", door), patch.object(G.codex_advice, "gate", return_value=gate) as self.gate, \
                patch.object(PJ, "gemini_room", return_value=room), patch.object(PJ, "ask_gemini", ask), \
                patch.object(G, "_receipt") as receipt, patch.object(G, "_log_call"), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = G.cli(["is this sound?", *args])
        return rc, out.getvalue(), err.getvalue(), ask, door.ask, receipt

    def test_gemini_is_asked_first_and_codex_not_at_all(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out, err, gemini, codex, receipt = self.run_it("--out", d + "/a.md")
            self.assertEqual((rc, out.strip(), Path(d, "a.md").read_text()), (0, "Gemini says so", "Gemini says so\n"))
        self.assertIn("VERDICT=ANSWERED exit=0", err.splitlines()[-1])
        gemini.assert_called_once()
        codex.assert_not_called()
        self.gate.assert_not_called()
        self.assertEqual(receipt.call_args.args[1:3], ("gemini-x", True))

    def test_what_gemini_cannot_answer_goes_to_codex(self):
        for kw in (dict(room=(False, "NO: at its line")), dict(gemini=RuntimeError("quota")),
                   dict(gemini="I cannot read the attached file.")):
            rc, out, err, _, codex, _ = self.run_it(**kw)
            self.assertEqual((rc, out.strip()), (0, "Codex says so"), kw)
            codex.assert_called_once()
        self.assertIn("Gemini", err)

    def test_with_codex_held_too_the_refusal_names_gemini_s_cause(self):
        rc, out, err, _, codex, _ = self.run_it(room=(False, "NO: at its line"), gate=4)
        self.assertEqual((rc, out), (4, ""))
        self.assertIn("NO: at its line", err)
        codex.assert_not_called()

    def test_a_call_that_names_codex_goes_there(self):
        for args in (["--provider", "codex"], ["-m", "gpt-6.2-sol"], ["--lockdown"], ["--effort", "xhigh"]):
            _, out, _, gemini, codex, _ = self.run_it(*args)
            self.assertEqual(out.strip(), "Codex says so", args)
            gemini.assert_not_called()
        os.environ["RM_CONSULT_PROVIDER"] = "codex"
        self.assertEqual(self.run_it()[1].strip(), "Codex says so")
        self.assertEqual(self.run_it("-m", "gemini-4-carbon-high")[1].strip(), "Gemini says so")
        os.environ["RM_CONSULT_PROVIDER"] = "gemini"
        self.assertEqual(self.run_it("--lockdown")[1].strip(), "Codex says so")

    def test_gemini_with_a_switch_of_codex_is_refused(self):
        rc, _, _, gemini, codex, _ = self.run_it("--provider", "gemini", "--lockdown")
        self.assertNotEqual(rc, 0)
        gemini.assert_not_called()
        codex.assert_not_called()

    def test_a_call_that_names_gemini_never_falls_to_codex(self):
        for args in (["--provider", "gemini"], ["-m", "gemini-4-carbon-high"]):
            rc, out, err, _, codex, _ = self.run_it(*args, gemini=RuntimeError("signed out"))
            self.assertNotEqual(rc, 0)
            self.assertEqual(out, "")
            self.assertIn("signed out", err)
            codex.assert_not_called()
        self.assertEqual(self.run_it("-m", "gemini-4-carbon-high")[3].call_args.kwargs["model"], "gemini-4-carbon-high")

    def test_the_probe_of_codex_s_meter_asks_codex(self):
        import agent_runner
        with patch.object(agent_runner.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="ok", stderr="")) as run:
            agent_runner.codex_probe()
        self.assertEqual(run.call_args.args[0][-2:], ["--provider", "codex"])

    def test_every_list_of_providers_asks_gemini_before_codex(self):
        import effort
        import fresh_read_beside
        import fresh_reader
        for order in (effort.STEP_ORDER, fresh_read_beside.SEALED_PROVIDERS, fresh_reader.PROVIDERS):
            self.assertEqual(order, ("gemini", "codex", "claude"))


if __name__ == "__main__":
    unittest.main()
