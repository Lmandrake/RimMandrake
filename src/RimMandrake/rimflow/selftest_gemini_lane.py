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


def t_live_model_list_controls_admission():
    from unittest.mock import patch

    import test_process

    model = "claude-opus-5-5-high"
    calls = []

    def runner(argv, **kwargs):
        calls.append(argv)
        return CompletedProcess(argv, 0, "done", "")

    with TemporaryDirectory() as work, patch.object(test_process, "under_test", return_value=False), \
            patch.dict("os.environ", {test_process.DOOR_MARK: ""}), \
            patch.object(GL, "listed_models") as listed:
        for reading in (frozenset({GL.DEFAULT_MODEL}), None):
            listed.return_value = reading
            result = GL.run(work, "blind brief", model, work, None, runner=runner)
            assert result["state"] == "refused" and not calls, (result, calls)
        listed.return_value = frozenset({model})
        result = GL.run(work, "blind brief", model, work, None, runner=runner)
        assert result["state"] == "whole_returned" and len(calls) == 1, (result, calls)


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


def t_agy_claude_model_is_admitted_and_booked_to_its_own_pool():
    import contextlib
    import io
    import json
    from unittest.mock import patch

    import codex_lane as CL
    import list_dispatch as LD
    import run_gemini_job as RGJ
    import whole_jobs as WJ
    import work_router as WR

    # (1) Door 1: gemini_lane.usable_model and gemini_lane.run
    for listed_claude in ("claude-opus-5-5-low", "claude-opus-5-5-medium", "claude-opus-5-5-high",
                          "claude-sonnet-5-5-low", "claude-sonnet-5-5-medium", "claude-sonnet-5-5-high"):
        assert GL.usable_model(listed_claude), listed_claude
        assert GL.is_claude_model(listed_claude), listed_claude
        assert GL.pool_of(listed_claude) == GL.CLAUDE_POOL and GL.pool_of(listed_claude) != GL.POOL
    assert GL.usable_model(GL.DEFAULT_MODEL) and not GL.is_claude_model(GL.DEFAULT_MODEL)
    assert GL.pool_of(GL.DEFAULT_MODEL) == GL.POOL
    for bad in (None, "", "claude-opus", "claude-unknown-9-9-high", "gemini-unknown-9",
                "gpt-5", "orchestrator", "gemini-pro-orchestrator", "gemini-pro-orchestrator-neon",
                "claude-orchestrator"):
        assert not GL.usable_model(bad), bad

    # Parsing `agy models` stdout admits listed non-orchestrator models and refuses orchestrators.
    sample_models = (
        "gemini-4-neon-high\tGemini 4 Neon (High)\n"
        "gemini-pro-orchestrator-neon\tOrchestrator (Neon)\n"
        "claude-opus-5-5-high\tClaude Opus 5.5 (High)\n"
        "claude-opus-5-6-high\tClaude Opus 5.6 (High)\n"
    )
    parsed = GL.parse_agy_models(sample_models)
    assert {"gemini-4-neon-high", "claude-opus-5-5-high", "claude-opus-5-6-high"} == parsed, parsed
    assert GL.usable_model("claude-opus-5-6-high", listed=parsed)
    assert not GL.usable_model("gemini-pro-orchestrator-neon", listed=parsed)
    assert not GL.usable_model("claude-opus-5-5-low", listed=parsed)

    # (2) Lane run record books claude- runs to the agy claude+gpt pool, not the gemini pool.
    with TemporaryDirectory() as work:
        called = []

        def runner(argv, **kwargs):
            called.append(argv)
            return CompletedProcess(argv, 0, "done", "")

        res = GL.run(work, "bridge proof", "claude-opus-5-5-high", work, None, runner=runner)
        assert res["state"] == "whole_returned" and res["model"] == "claude-opus-5-5-high", res
        assert res["account"] == GL.CLAUDE_POOL and res["account"] != GL.POOL, res
        assert len(called) == 1 and called[0][called[0].index("--model") + 1] == "claude-opus-5-5-high"

        # Augur snapshot exposes both pools separately; exhausting one leaves the other open.
        now = 1796226900.0
        snap = Path(work, "snapshot.json")
        snap.write_text(json.dumps({
            "valid_until": now + 120,
            "fleet": {
                "antigravity": {
                    "observed_at": now - 10,
                    "rows": [
                        {"pool": "Gemini Models", "window": "Weekly", "left_pct": 0.0,
                         "resets_at": now + 36000, "measured_at": now - 60},
                        {"pool": "Gemini Models", "window": "Five Hour", "left_pct": 95.0,
                         "resets_at": now + 3600, "measured_at": now - 60},
                        {"pool": "Claude and GPT models", "window": "Weekly", "left_pct": 96.0,
                         "resets_at": now + 72000, "measured_at": now - 60},
                        {"pool": "Claude and GPT models", "window": "Five Hour", "left_pct": 96.0,
                         "resets_at": now + 7200, "measured_at": now - 60},
                    ],
                },
            },
        }), encoding="utf-8")
        pools = GL.read_augur_pools(now, snapshot_path=snap)
        assert set(pools) == {GL.POOL, GL.CLAUDE_POOL}, pools
        assert pools[GL.POOL]["week_pct_left"] == 0.0
        assert pools[GL.CLAUDE_POOL]["week_pct_left"] == 96.0
        assert GL.pool_room_refusal(GL.POOL, pools, now) is not None
        assert GL.pool_room_refusal(GL.CLAUDE_POOL, pools, now) is None

        # A quota refusal on a claude- run books to agy claude+gpt and never sets gemini_quota.
        qjob = Path(work, "qjob")
        qjob.mkdir()
        (qjob / "result.json").write_text(json.dumps({
            "state": "void", "quota_refusal": True, "account": GL.CLAUDE_POOL,
            "model": "claude-opus-5-5-high", "why": "RESOURCE_EXHAUSTED",
        }), encoding="utf-8")
        cst = {"items": {"Q1": {"state": "sent", "kind": "gemini", "whole": True, "job": str(qjob)}}}
        CL.plan({}, cst, {"items": {}, "runs": {}}, now, (True, "ok"), (True, "ok"), (True, "ok"), lambda _: False)
        assert "gemini_quota" not in cst and GL.CLAUDE_POOL in (cst.get("agy_quota") or {}), cst

        # Door 2: run_gemini_job.py (model.txt) accepts listed claude-, books its pool, refuses bad names.
        clone = Path(work, "clone")
        clone.mkdir()
        job = Path(work, "job")
        job.mkdir()
        (job / "item.txt").write_text("TEST_ITEM\n", encoding="utf-8")
        (job / "prompt.md").write_text("Own {item} in {clone}.".replace("{item}", "TEST_ITEM"), encoding="utf-8")
        (job / "cwd.txt").write_text(str(clone) + "\n", encoding="utf-8")
        (job / "DONE.md").touch()
        (job / "model.txt").write_text("claude-opus-5-5-high\n", encoding="utf-8")
        seen_argv = []

        def fake_job_run(argv, **kwargs):
            seen_argv.append(argv)
            return CompletedProcess(argv, 0)

        with patch.object(RGJ, "AGY", sys.executable), \
                patch.object(RGJ.subprocess, "run", side_effect=fake_job_run), \
                contextlib.redirect_stdout(io.StringIO()):
            job_res = RGJ.run(str(job))
        assert job_res["ok"] and job_res["model"] == "claude-opus-5-5-high", job_res
        assert job_res["account"] == GL.CLAUDE_POOL, job_res
        assert seen_argv and seen_argv[0][seen_argv[0].index("--model") + 1] == "claude-opus-5-5-high"

        for bad_model in ("claude-opus", "gemini-pro-orchestrator", "unknown-model"):
            (job / "model.txt").write_text(bad_model + "\n", encoding="utf-8")
            try:
                RGJ.run(str(job))
            except ValueError:
                pass
            else:
                raise AssertionError(f"run_gemini_job admitted bad model {bad_model!r}")

        # (3) Door 3: work_router.py send --model admits claude- for bridge on Archmagi, refuses bad names/hosts.
        bridge_item = {"title": "Bridge proof", "needs": "bridge", "provider": None}
        facts = {"items": {"BRIDGE_PROOF": bridge_item}, "runs": {}}
        sdir = Path(work, "sdir")
        sdir.mkdir()
        LD._write(str(sdir / "state.json"), {"codex_lane": {"items": {}}})
        with patch.object(LD, "sdir", return_value=str(sdir)), \
                patch.object(CL, "hand_facts", return_value=facts), \
                patch.object(WR, "ticket_is_published", return_value=True), \
                patch.object(WJ, "local_host", return_value=WR.ARCH):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                              "--model", "claude-opus-5-5-high", "--host", WR.ARCH, "--dry-run"])
            assert rc == 0 and json.loads(buf.getvalue())["decision"] == "admissible", (rc, buf.getvalue())

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                              "--model", "claude-opus-5-5-high", "--host", WR.STEVE, "--dry-run"])
            assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (rc, buf.getvalue())

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                              "--model", "gemini-4-neon-high", "--host", WR.ARCH, "--dry-run"])
            assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (rc, buf.getvalue())

            for bad_model in ("claude-opus", "gemini-pro-orchestrator"):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = WR.main(["send", "BRIDGE_PROOF", "--provider", "gemini",
                                  "--model", bad_model, "--dry-run"])
                assert rc == 4 and json.loads(buf.getvalue())["decision"] == "refused", (bad_model, rc, buf.getvalue())

    # Standalone import with only rimflow on sys.path (acceptance form) still resolves Utils imports.
    import subprocess
    code = (
        "import sys; sys.path = [p for p in sys.path if not p.endswith('Utils')]; "
        "sys.path.insert(0, 'src/RimMandrake/rimflow'); "
        "import gemini_lane as GL; import time_budget; "
        "assert GL.usable_model('claude-opus-5-5-high', listed=GL.KNOWN_MODELS)"
    )
    standalone = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[3],
                                capture_output=True, text=True)
    assert standalone.returncode == 0, standalone.stderr

    # (4) work_router.py send --help states claude- models, agy claude+gpt pool, and bridge work on Archmagi.
    help_buf = io.StringIO()
    with contextlib.redirect_stdout(help_buf):
        try:
            WR.main(["send", "--help"])
        except SystemExit as exc:
            assert exc.code == 0
    help_text = help_buf.getvalue().lower()
    assert "claude-" in help_text and "claude+gpt" in help_text and "bridge" in help_text and "archmagi" in help_text, help_text


def main():
    tests = (t_a_gemini_run_requires_a_gemini_model, t_live_model_list_controls_admission,
             t_a_fresh_read_returns_one_verified_record,
             t_one_gemini_account_has_unmeasured_allowance,
             t_agy_claude_model_is_admitted_and_booked_to_its_own_pool)
    for test in tests:
        test()
        print("PASS", test.__name__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
