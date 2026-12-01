#!/usr/bin/env python3
"""Offline promises for the Gemini worker."""
from pathlib import Path
from subprocess import CompletedProcess
import sys
from tempfile import TemporaryDirectory

import gemini_lane as GL


def t_a_gemini_run_requires_a_gemini_model():
    def never(*a, **kw):
        raise AssertionError("a non-Gemini model was started")

    with TemporaryDirectory() as work:
        for model in (None, "", "claude-opus", "orchestrator", "gemini-pro-orchestrator"):
            assert GL.run(work, "blind brief", model, work, None, runner=never)["state"] == "refused"


def t_a_fresh_read_returns_one_verified_record():
    with TemporaryDirectory() as work:
        called = []

        def runner(argv, **kwargs):
            assert argv[argv.index("--model") + 1] == GL.DEFAULT_MODEL
            assert "blind brief" in argv
            assert kwargs["cwd"] == work
            called.append(argv)
            Path(work, "proof").write_text("landed", encoding="utf-8")
            return CompletedProcess(argv, 0, "read finished", "")

        def verify(effect, clone):
            assert (effect, clone) == ("cmd:check", work)
            return ("holds", "one verified record") if Path(work, "proof").is_file() else ("fails", "no record")

        result = GL.run(work, "blind brief", GL.DEFAULT_MODEL, work, "cmd:check",
                        runner=runner, check=verify)
        assert len(called) == 1 and result["state"] == "whole_returned" and result["outcome"] == "holds", result
        assert Path(work, "answer.md").read_text(encoding="utf-8") == "read finished"
        result = GL.run(work, "blind brief", GL.DEFAULT_MODEL, work, "cmd:check",
                        runner=runner, check=lambda *a: ("fails", "no record at publication"))
        assert result["outcome"] == "fails", result


def t_one_gemini_account_has_unmeasured_allowance():
    account = GL.account()
    assert set(account["hosts"]) == {"Archmagi", "Work Desktop"}
    assert account["budget_basis"] == "one Claude Max account" and account["left"] is None
    with TemporaryDirectory() as work:
        def refused(argv, **kwargs):
            return CompletedProcess(argv, 1, "", "RESOURCE_EXHAUSTED: provider quota")
        result = GL.run(work, "read this", GL.DEFAULT_MODEL, work, None, runner=refused)
        assert result["state"] == "void" and result["quota_refusal"], result
        assert "RESOURCE_EXHAUSTED" in result["why"]


def main():
    tests = (t_a_gemini_run_requires_a_gemini_model, t_a_fresh_read_returns_one_verified_record,
             t_one_gemini_account_has_unmeasured_allowance)
    for test in tests:
        test()
        print("PASS", test.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
