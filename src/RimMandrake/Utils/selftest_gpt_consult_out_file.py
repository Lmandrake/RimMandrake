#!/usr/bin/env python3
"""selftest_gpt_consult_out_file.py -- a gpt_consult --out answer file always ends in a newline.

    python3 src/RimMandrake/Utils/selftest_gpt_consult_out_file.py

Danger guarded: an --out file without a final newline made `cat a.txt b.txt` join the last JSON verdict line of one
batch to the first of the next (24 verdict lines read as 20; tool_traps.md, 2026-11). The door is faked: no codex runs.
"""
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gpt_consult as G  # noqa: E402

os.environ["RM_CONSULT_PROVIDER"] = "codex"       # this file tests the Codex half; selftest_consult_gemini_first.py the choice

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def run(outcome, text):
    ans = SimpleNamespace(job=None, outcome=outcome, text=text, rc=0, tokens=None, seconds=1.0, home=None,
                          refused_tool_calls=[], detail="stub", exit_code=0 if outcome == "ANSWERED" else 1,
                          retried=False)
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "a.jsonl"
        door = SimpleNamespace(resolve_side=Mock(return_value="test"), build_prompt=Mock(return_value="q"),
                               ask=Mock(return_value=ans))
        with patch.object(G.codex_advice, "gate", return_value=0), patch.object(G, "door", door), \
                patch.object(G, "_receipt") as receipt, patch.object(G, "_log_call"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = G.cli(["q", "--out", str(out)])
        ok(rc == ans.exit_code, "%s returns its exit code" % outcome)
        ok(receipt.call_args.args[2] == (outcome == "ANSWERED"), "%s receipt records whether it answered" % outcome)
        return out.read_text(encoding="utf-8") if out.exists() else None


got = run("ANSWERED", '{"id": 1}\n{"id": 2}')
ok(got == '{"id": 1}\n{"id": 2}\n', "an answer without a final newline is written with one (got %r)" % got)
got = run("ANSWERED", '{"id": 1}\n')
ok(got == '{"id": 1}\n', "an answer that ends in a newline gains no second one (got %r)" % got)
got = run("MODEL_REFUSED", "I cannot read that")
ok(got == "I cannot read that\n", "a refusal written to --out also ends in a newline (got %r)" % got)
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
