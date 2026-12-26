#!/usr/bin/env python3
"""Offline promises for the Gemini worker, and for Gemini first in the ticket lane (codex_lane.py, account_plan.py):
design/specs/2026-12-01-work-router-gemini/boundary.md. The lane tests drive the real list_dispatch.tick and the real
codex_lane functions with fake readings (Gemini's leave line, the switch, the sign-in), fake launchers and a fake
note; no test reads the live account plan, starts a unit or writes the ledger."""
import json
import os
from pathlib import Path
import shutil
from subprocess import CompletedProcess
import sys
import tempfile
from tempfile import TemporaryDirectory

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_gemini_lane_")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(_TMP, "list_dispatch")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(_TMP, "dispatcher")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(_TMP, "ops_watch")

import gemini_lane as GL  # noqa: E402


def t_a_gemini_run_requires_a_gemini_model():
    def never(*a, **kw):
        raise AssertionError("a non-Gemini model was started")

    with TemporaryDirectory() as work:
        for model in (None, "", "claude-opus", "orchestrator", "gemini-pro-orchestrator"):
            assert GL.run(work, "blind brief", model, work, None, runner=never)["state"] == "refused"


def t_a_gemini_command_that_reads_its_input_ends_at_once():
    """The lane's door only; every door and the cases that keep their input: selftest_agy_command_input.py."""
    from unittest.mock import patch
    import selftest_agy_command_input as CI

    with TemporaryDirectory() as work, patch.dict(os.environ, CI.bare_env(), clear=True):
        env = CI.door_gemini_lane(Path(work))
    assert env is not None, "gemini_lane.run passed no env to agy"
    for shell in CI.SHELLS:
        back, rc, _out = CI.as_agy(env, CI.HANGS, shell)
        assert back and rc == 0, "under %s the command waited for input" % shell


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


def t_unpublished_head_fails_while_unread_git_spends_no_try():
    """Git exit 1 proves unpublished work; an actual Git error stays unread."""
    from unittest.mock import patch
    import codex_lane as CL

    for bad_step, code, output, expected in (
            ("merge-base", 1, "", "fails"),
            ("merge-base", 128, "", "could_not_look"),
            ("fetch", 1, "", "could_not_look"),
            ("status", 0, " M proof.py\n", "fails"),
            (None, 0, "", "holds")):
        def git(argv, **kwargs):
            step = argv[1]
            return CompletedProcess(argv, code if step == bad_step else 0,
                                    output if step == bad_step else "", "")

        with patch.object(GL.subprocess, "run", side_effect=git), \
                patch.object(CL, "run_check", return_value=("holds", "published proof")) as check:
            outcome, why = GL.published_check("cmd:proof", "/unused")
        assert outcome == expected, (bad_step, code, outcome, why)
        assert check.call_count == (1 if bad_step is None else 0), check.call_count


def t_last_claim_reads_only_the_tail_and_keeps_long_records():
    """The last claim decides liveness without copying the preceding claim history."""
    from datetime import datetime
    from unittest.mock import patch

    with TemporaryDirectory() as root:
        path = Path(root, "infrastructure/state/gemini_worker/claims.jsonl")
        path.parent.mkdir(parents=True)
        newest = "2026-12-12T00:00:00Z"
        expected = datetime.fromisoformat(newest.replace("Z", "+00:00")).timestamp()
        path.write_text('{"time":"2026-12-11T00:00:00Z"}\n' * 100000 +
                        json.dumps({"time": newest}) + "\n \n", encoding="utf-8")
        original_open = Path.open
        reads = []

        class Metered:
            def __init__(self, file):
                self.file = file
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.file.close()
            def __getattr__(self, name):
                return getattr(self.file, name)
            def read(self, *args):
                data = self.file.read(*args)
                reads.append(len(data))
                return data

        def measured_open(file, *args, **kwargs):
            stream = original_open(file, *args, **kwargs)
            return Metered(stream) if file == path else stream

        with patch.object(Path, "open", measured_open):
            assert GL.last_claim_at(root) == expected
        print("last_claim_at bytes read:", sum(reads), "of", path.stat().st_size)
        assert sum(reads) <= 4096, reads
        # A chunk boundary must not truncate a large record or its UTF-8 text.
        path.write_text(json.dumps({"time": newest, "detail": "é" * 40000}, ensure_ascii=False) +
                        "\n" * 5000, encoding="utf-8")
        assert GL.last_claim_at(root) == expected
        path.write_text('{"time":"2026-12-11T00:00:00Z"}\ninvalid\n', encoding="utf-8")
        assert GL.last_claim_at(root) is None
        path.write_text(" \n\n", encoding="utf-8")
        assert GL.last_claim_at(root) is None
        path.unlink()
        assert GL.last_claim_at(root) is None


def t_one_run_probes_an_unchanged_model_once():
    """One launch reuses admission, while the next launch reads a fresh catalog."""
    from unittest.mock import patch
    import codex_lane  # load the legacy dependency before metering subprocesses
    import effort
    import test_process

    for model, catalog, effort_value, state in (
            ("claude-opus-5-5-high", {"claude-opus-5-5-high"}, None, "whole_returned"),
            ("claude-opus-5-5-high", set(), None, "refused"),
            ("gemini-new-listed-high", {"gemini-new-listed-high"}, "high", "whole_returned"),
            ("gemini-new-listed-high", set(), "high", "refused"),
            ("gemini-4-neon-high", {"gemini-4-neon-high"}, "high", "whole_returned")):
        probes, launches = [], []
        def probe(argv, **kwargs):
            assert argv[1:] == ["models"], argv
            probes.append(argv)
            return CompletedProcess(argv, 0, "\n".join(sorted(catalog)), "")
        def runner(argv, **kwargs):
            launches.append(argv)
            return CompletedProcess(argv, 0, "done", "")

        with TemporaryDirectory() as root, patch.object(test_process, "under_test", return_value=False), \
                patch.dict(os.environ, {test_process.DOOR_MARK: ""}), \
                patch.object(GL, "_LISTED_CACHE", None), \
                patch.object(GL.shutil, "which", return_value="/fake/agy"), \
                patch.object(GL.os.path, "exists", return_value=True), \
                patch.object(GL.subprocess, "run", side_effect=probe):
            result = GL.run(root, "brief", model, root, None, effort=effort_value, runner=runner)
        assert result["state"] == state and len(launches) == (state == "whole_returned"), result
        print("agy models probes:", model, len(probes), state)
        assert len(probes) == 1, (model, probes)


def t_augur_shares_history_rows_without_changing_readings_or_writes():
    """Recorded snapshot cases keep their readings, appends and trim effects with one tail parse."""
    from unittest.mock import patch

    now = 1797049800.0
    for mode, wanted_reads, stored in (("missing", 1, 2), ("unknown", 1, 2), ("partial", 1, 3),
                                      ("stale_both", 0, 2), ("fresh_both", 1, 4)):
        with TemporaryDirectory() as root:
            hist, snap = Path(root, "history.jsonl"), Path(root, "snapshot.json")
            hist.write_text("".join(json.dumps({"pool": p, "at": now - 10, "week": w,
                                               "week_resets_at": now + 7200}) + "\n"
                                    for p, w in ((GL.POOL, 42), (GL.CLAUDE_POOL, 77))), encoding="utf-8")
            original = hist.read_bytes()
            rows = [{"pool": p, "window": "Weekly", "left_pct": w, "resets_at": now + 7200,
                     "measured_at": now - 5} for p, w in (("Gemini Models", 41), ("Claude and GPT models", 76))]
            if mode != "missing":
                ant = {"unknown": "warming_up"} if mode == "unknown" else {
                    "rows": rows[:1] if mode == "partial" else rows}
                snap.write_text(json.dumps({"valid_until": now - 1 if mode == "stale_both" else now + 60,
                                            "fleet": {"antigravity": ant}}), encoding="utf-8")
            with patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
                result = GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
            expected = {GL.POOL: 42, GL.CLAUDE_POOL: 77}
            if mode not in ("missing", "unknown"):
                expected[GL.POOL] = 41
                if mode != "partial":
                    expected[GL.CLAUDE_POOL] = 76
            assert {k: r["week_pct_left"] for k, r in result.items()} == expected, result
            assert all(r["stale"] == (mode == "stale_both") for r in result.values()), result
            assert len(hist.read_text(encoding="utf-8").splitlines()) == stored
            if stored == 2:
                assert hist.read_bytes() == original
            print("Augur history parses:", mode, read.call_count)
            assert read.call_count == wanted_reads, (mode, read.call_count)
            after = hist.read_bytes()
            GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
            assert hist.read_bytes() == after, "unchanged measurements must not append twice"
            with patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
                GL._record(hist, {}, now)
            assert read.call_count == 0, "an empty append needs no history"

    # A real retention write changes the fallback's input: use retained rows, not the pre-trim tail.
    with TemporaryDirectory() as root:
        hist, snap = Path(root, "history.jsonl"), Path(root, "snapshot.json")
        hist.write_text(json.dumps({"pool": GL.CLAUDE_POOL, "at": now - GL.HISTORY_KEEP_S - 1,
                                    "week": 77, "detail": "x" * 2000}) + "\n", encoding="utf-8")
        snap.write_text(json.dumps({"valid_until": now + 60, "fleet": {"antigravity": {"rows": [
            {"pool": "Gemini Models", "window": "Weekly", "left_pct": 41, "measured_at": now - 5}]}}}),
            encoding="utf-8")
        # budget: fixture: a small file threshold exercises the existing retention write.
        with patch.object(GL, "HISTORY_MAX_BYTES", 800), \
                patch.object(GL, "_history_lines", wraps=GL._history_lines) as read:
            result = GL.read_augur_pools(now, snapshot_path=snap, history_path=hist)
        assert set(result) == {GL.POOL}, result
        assert len(hist.read_text(encoding="utf-8").splitlines()) == 1
        assert read.call_count == 2, "trimming needs one tail parse and one full retention read"


def t_run_loads_codex_lane_only_when_publication_needs_it():
    """Refusal, returned work and an injected outcome check need no Codex lane import."""
    import builtins
    from unittest.mock import patch

    original_import = builtins.__import__
    for model, effect, state in (("claude-opus", None, "refused"),
                                 ("claude-opus-5-5-high", None, "whole_returned"),
                                 ("claude-opus-5-5-high", "cmd:proof", "whole_returned")):
        loaded, checked = [], []
        def importing(name, *args, **kwargs):
            if name == "codex_lane":
                loaded.append(name)
            return original_import(name, *args, **kwargs)
        def check(effect, clone):
            checked.append(effect)
            return "holds", "offline proof"
        with TemporaryDirectory() as root, patch.object(builtins, "__import__", side_effect=importing):
            result = GL.run(root, "brief", model, root, effect, check=check,
                            runner=lambda *a, **kw: CompletedProcess([], 0, "done", ""))
        assert result["state"] == state, result
        assert checked == ([effect] if effect else []), checked
        assert not loaded, (model, effect, loaded)


def t_a_gemini_session_is_not_cut_by_the_git_limit():
    """2026-12-07: a Gemini try of a mod ticket was cut at 3,600 s and voided: gemini_lane.run passed codex_lane's
    GIT_TIMEOUT_S (a git call's limit) as the agy session's. A Claude run has no wall limit; a Codex try has 7,200 s."""
    from unittest.mock import patch

    import codex_lane as CL
    import test_process
    seen = {}

    def runner(argv, **kwargs):
        seen.update(kwargs)
        return CompletedProcess(argv, 0, "done", "")

    with TemporaryDirectory() as work, patch.object(test_process, "under_test", return_value=False), \
            patch.dict("os.environ", {test_process.DOOR_MARK: ""}), patch.object(GL, "listed_models") as listed:
        listed.return_value = frozenset({GL.DEFAULT_MODEL})
        GL.run(work, "p", GL.DEFAULT_MODEL, work, None, runner=runner)
    check = seen.get("timeout")
    assert check == GL.RUN_HANG_S and check > CL.GIT_TIMEOUT_S, (check, CL.GIT_TIMEOUT_S)
    assert GL.RUN_HANG_S >= 24 * 60 * 60, GL.RUN_HANG_S      # the worker's own session hang guard (24 h)


def t_one_gemini_account_has_unmeasured_allowance():
    account = GL.account()
    assert set(account["hosts"]) == {"Archmagi", "Guardian", "Work Desktop"}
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
    import test_process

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
    new_model = "claude-opus-5-6-high"
    assert new_model not in GL.KNOWN_MODELS
    assert GL.usable_model(new_model, listed=parsed)

    @contextlib.contextmanager
    def live_listing(models):
        with patch.object(test_process, "under_test", return_value=False), \
                patch.dict(os.environ, {test_process.DOOR_MARK: ""}), \
                patch.object(GL, "listed_models", return_value=models) as listed:
            yield listed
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
        (job / "model.txt").write_text(new_model + "\n", encoding="utf-8")
        seen_argv = []

        def fake_job_run(argv, **kwargs):
            seen_argv.append(argv)
            return CompletedProcess(argv, 0)

        with live_listing(parsed) as listed, patch.object(RGJ, "AGY", sys.executable), \
                patch.object(RGJ.subprocess, "run", side_effect=fake_job_run), \
                contextlib.redirect_stdout(io.StringIO()):
            job_res = RGJ.run(str(job))
            assert job_res["ok"] and job_res["model"] == new_model, job_res
            assert job_res["account"] == GL.CLAUDE_POOL, job_res
            assert seen_argv and seen_argv[0][seen_argv[0].index("--model") + 1] == new_model

            listed.return_value = parsed - {new_model}
            seen_argv.clear()
            try:
                RGJ.run(str(job))
            except ValueError:
                assert not seen_argv, seen_argv
            else:
                raise AssertionError(f"model.txt admitted delisted model {new_model!r}")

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
            argv = ["send", "BRIDGE_PROOF", "--provider", "gemini",
                    "--model", new_model, "--host", WR.ARCH, "--dry-run"]
            with live_listing(parsed) as listed:
                for expected_rc, decision in ((0, "admissible"), (4, "refused")):
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        rc = WR.main(argv)
                    assert (rc, json.loads(buf.getvalue())["decision"]) == (expected_rc, decision), (rc, buf.getvalue())
                    listed.return_value = parsed - {new_model}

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

    # Dry-run checks ticket eligibility only. The router plan checks room and records the pool.
    snapshot = {
        "machines": {WR.ARCH: {"load_open": True, "gemini_account": GL.POOL}},
        "lanes": {},
        "accounts": {
            GL.POOL: {"state": "MEASURED", "left": 0.0},
            GL.CLAUDE_POOL: {"state": "MEASURED", "left": 96.0},
        },
        "offers": [{"item": "BRIDGE_PROOF", "needs": "bridge", "provider_order": "gemini", "model": new_model}],
    }
    with live_listing(parsed):
        route, = WR.plan(snapshot)
    assert (route["provider"], route["machine"], route["account"]) == ("Gemini", WR.ARCH, GL.CLAUDE_POOL), route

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


# ---- Gemini first in the ticket lane ---------------------------------------------------------------------------------

NOW = 1795800000.0
EASY = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"
G_OK = {"state": "OK", "why": "yes: agy has 90% left, over its 60% line (line schedule)"}
G_LINE = {"state": "LINE", "why": "NO: agy has 40% left, at or under its 60% line (line schedule)"}
C_OK = {"state": "OK", "why": "yes: codex has 80% left, over its 25% line"}


def _item(**kw):
    d = {"state": "open", "effect": EASY, "verdict": "fails", "out": "FAIL t_x", "title": "Fix the tool",
         "mod_work": {"mod": None}, "mod": None, "off": False, "held": False, "blocked": False, "wait_until": None,
         "claimed": None, "home": "pipeline:tools", "events": 3, "depth": 0, "needs": "offline"}
    d.update(kw)
    return d


def _cfg(**lane):
    import list_dispatch as LD
    import control_settings as S
    S.set_values({"ticket_lane.gemini_max_live": lane.pop("gemini_max_live", 4),
                  "ticket_lane.gemini_desktop_max_live": lane.pop("gemini_desktop_max_live", 4)},
                 "set capacity in the isolated lane test store")
    c = LD.load_cfg()
    c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True, **lane)
    c["hosts"] = {}
    return c


class _Tick(object):
    """One tick's fakes: Gemini's line, the switch and the sign-in; what each lane launched; the notes written."""
    def __init__(self, gemini=G_OK, first=True, available=True, load=1.0, pools=None, lean=None, onboard=None,
                 games=None, desktop=None, desktop_takes=None):
        self.gemini, self.first, self.available, self.load, self.pools = gemini, first, available, load, pools or {}
        self.lean, self.onboard = lean, onboard     # lean None: the switch is read from the (seeded test) store
        self.games = games
        self.desktop = desktop      # the Work Desktop's whole-job room reading; None: the lane's own reading
        self.desktop_takes = desktop_takes      # tickets the Work Desktop worker has an open take on
        self.claude, self.codex, self.notes, self.packets, self.needs = [], [], [], [], []
        self.remote = []            # (host, packet) of each send to a host other than Archmagi

    def fx(self, items):
        def first():
            if isinstance(self.first, Exception):
                raise self.first
            return self.first

        def lane_launch(iid, job):
            with open(os.path.join(job, "job.json"), encoding="utf-8") as f:
                self.packets.append(json.load(f))
            self.codex.append(iid)
            return 0, "ok", "rm-codex-lane-%s" % iid

        def lean():
            if isinstance(self.lean, Exception):
                raise self.lean
            return self.lean

        fx = {"facts": lambda st: {"items": items, "runs": {}, "other_live": 0, "systems": None,
                                   "onboard": self.onboard, "load": self.load, "cores": 14, "recent": None,
                                   "hosts": {}, "pool": None, "games": self.games},
              "account": lambda: (True, ""),
              "launch": lambda *a, **k: (self.claude.append((a[0], a[1])) or (0, "DETACHED u-%s" % a[0], "u-" + a[0])),
              "codex_notice": lambda: {}, "codex_advice": lambda: C_OK,
              "codex_launch": lane_launch, "codex_alive": lambda unit: True,
              "patch_check": lambda path: (True, ""), "need": lambda text, now: self.needs.append(text),
              "gemini_first": first, "gemini_advice": lambda: self.gemini,
              "gemini_available": lambda: self.available, "agy_pools": lambda now: self.pools,
              "note": lambda iid, text: self.notes.append((iid, text)) or 0}
        if self.lean is not None:
            fx["claude_for_mod_builds"] = lean
        if self.desktop is not None:
            fx["gemini_desktop_room"] = lambda: self.desktop
        if self.desktop_takes is not None:
            fx["gemini_desktop_takes"] = lambda: self.desktop_takes

        def remote_launch(host, packet):
            self.remote.append((host, packet))
            return 0, "the job folder reached the worker's queue", "rm-gemini-job-%s" % packet["item"]
        fx["codex_remote_launch"] = remote_launch
        return fx


def _fresh():
    d = os.environ["RM_LIST_DISPATCH_DIR"]
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)


def _tick(items, t, apply=False, keep=False, **lane):
    import list_dispatch as LD
    if not keep:
        _fresh()
    return LD.tick(_cfg(**lane), apply, fx=t.fx(items), now=NOW)


def _decision(rd, iid):
    return (rd["items"].get(iid) or {}).get("decision"), (rd["items"].get(iid) or {}).get("why") or ""


def t_an_easy_ticket_goes_to_gemini_first_while_its_line_has_room():
    t = _Tick()
    rd = _tick({"A": _item(), "B": _item(effect="cmd:python3 design/specs/x/thing_accept.py")}, t)
    for iid in ("A", "B"):
        d, why = _decision(rd, iid)
        assert d == "would_gemini" and "Gemini first" in why, (iid, d, why)
    t = _Tick()
    rd = _tick({"A": _item()}, t, apply=True)
    assert _decision(rd, "A")[0] == "gemini_sent", rd["items"]["A"]
    assert t.claude == [] and len(t.packets) == 1, (t.claude, t.packets)
    pk = t.packets[0]       # the unit runs Gemini, never Codex: the job names the provider and a Gemini model
    assert pk["provider"] == "gemini" and pk["model"] == GL.DEFAULT_MODEL and pk["whole"] is True, pk
    assert pk["kind"] == "gemini" and pk["account"] == GL.POOL, pk


def t_an_easy_ticket_takes_todays_route_when_gemini_has_no_room():
    import codex_lane as CL
    cases = (("at its leave line", _Tick(gemini=G_LINE), "leave line"),
             ("its line unread", _Tick(gemini={"state": "UNMEASURED", "why": "no plan step"}), "COULD NOT LOOK"),
             ("no sign-in", _Tick(available=False), "sign-in"),
             ("a closed 5-hour window", _Tick(pools={GL.POOL: {"source": "MEASURED", "stale": False,
                                                                "week_pct_left": 50.0, "session_pct_left": 0.0,
                                                                "session_resets_at": "2026-11-28T00:00:00Z"}}),
              "5-hour"),
             ("the machine over its line", _Tick(load=99.0), None))
    for why, t, said in cases:
        rd = _tick({"A": _item()}, t)
        d, row_why = _decision(rd, "A")
        if said is None:        # over the load line Codex waits for room too: neither provider sends it
            assert d not in ("would_gemini", "gemini_sent", "would_codex", "codex_sent"), (why, d, row_why)
            continue
        assert d == "would_codex" and "Gemini cannot take it now" in row_why and said in row_why, (why, d, row_why)
    # every Gemini slot is held: the next easy ticket goes to Codex at once (nothing waits for Gemini)
    t = _Tick()
    items = {"A": _item(), "B": _item(), "C": _item()}
    rd = _tick(items, t, gemini_max_live=2)
    got = sorted(_decision(rd, i)[0] for i in items)
    assert got == ["would_codex", "would_gemini", "would_gemini"], got


def t_a_hard_ticket_never_goes_to_gemini():
    import new_machinery_review as NMR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    hard = {"P": _item(effect="path-has:design/x.md::y"),               # a check that is no test: Opus
            "M": _item(mod_work={"mod": "FlowWorks"}, home="mod:FlowWorks"),   # a mod build: its pipeline
            "N": _item(needs="bridge"),                                   # live work: the game
            "R": _item(title=NMR.title(sha, ["src/RimMandrake/rimflow/x.py"], "BENCH") if hasattr(NMR, "title")
                       else "Review new machinery", effect="cmd:python3 src/RimMandrake/rimflow/new_machinery_review.py "
                       "holds src/RimMandrake/rimflow/x.py")}
    t = _Tick()
    rd = _tick(hard, t)
    for iid in hard:
        assert _decision(rd, iid)[0] not in ("would_gemini", "gemini_sent"), (iid, rd["items"].get(iid))


def t_an_ordered_ticket_keeps_its_order():
    t = _Tick(desktop=DESK)     # the Work Desktop can take a Gemini-ordered ticket with a check: the lane leaves it
    rd = _tick({"C": _item(provider="codex"), "K": _item(provider="claude"), "G": _item(provider="gemini")}, t)
    assert _decision(rd, "C")[0] == "would_codex", rd["items"].get("C")
    for iid in ("K", "G"):
        assert _decision(rd, iid)[0] not in ("would_gemini", "would_codex"), (iid, rd["items"].get(iid))


def t_the_switch_off_restores_todays_routes():
    import fresh_reader as FR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    paths = ["src/RimMandrake/rimflow/codex_lane.py"]
    reader_id = FR.ticket_id(sha)
    reader = _item(title=FR.title(sha, paths, "another run"), effect=FR.effect(sha, paths))
    for first in (False, RuntimeError("no row: ticket_lane.codex_lane.gemini_first")):
        # off, or a switch that cannot be read: the easy ticket goes to Codex, and a fresh read goes to Gemini as
        # before the rule, with no leave line asked (Gemini's line reads LINE here and is not read)
        t = _Tick(gemini=G_LINE, first=first)
        rd = _tick({"A": _item(), reader_id: reader}, t)
        assert _decision(rd, "A") == ("would_codex", _decision(rd, "A")[1]), (first, rd["items"]["A"])
        assert "Gemini" not in _decision(rd, "A")[1], (first, rd["items"]["A"])
        assert _decision(rd, reader_id)[0] == "would_gemini", (first, rd["items"].get(reader_id))
    # the switch is the control store's row (a test child's store is seeded from the settings fixture: on)
    import codex_lane as CL
    import control_settings as S
    assert CL.gemini_first_on({}) == (True, "on"), CL.gemini_first_on({})
    S.set_values({CL.GEMINI_FIRST: False}, "selftest: the switch off")
    try:
        on, why = CL.gemini_first_on({})
        assert on is False and CL.GEMINI_FIRST in why, (on, why)
    finally:
        S.set_values({CL.GEMINI_FIRST: True}, "selftest: the switch on again")


def t_fresh_reads_take_gemini_line_and_slots():
    import fresh_reader as FR
    sha = "da73cbc922e6053502f6a73143b74ef8d1bec958"
    paths = ["src/RimMandrake/rimflow/codex_lane.py"]
    rid = FR.ticket_id(sha)
    reader = _item(title=FR.title(sha, paths, "another run"), effect=FR.effect(sha, paths))
    rd = _tick({rid: reader}, _Tick())
    assert _decision(rd, rid)[0] == "would_gemini", rd["items"].get(rid)
    rd = _tick({rid: reader}, _Tick(gemini=G_LINE))       # Gemini at its line: the read stays with the Claude lane
    assert _decision(rd, rid)[0] != "would_gemini", rd["items"].get(rid)
    rd = _tick({"A": _item(), "B": _item(), rid: reader}, _Tick(), gemini_max_live=2)   # two builds hold both slots
    assert _decision(rd, rid)[0] != "would_gemini", rd["items"].get(rid)


def _write_try_result(job, outcome):
    with open(os.path.join(job, "result.json"), "w", encoding="utf-8") as f:
        json.dump({"state": "whole_returned", "outcome": outcome, "why": "FAIL t_x still red", "model": GL.DEFAULT_MODEL,
                   "account": GL.POOL}, f)


def _seed_try(iid, failed, outcome, jobs=()):
    """The lane's record of a Gemini try that ended with `outcome`, and its job folder's result."""
    import list_dispatch as LD
    job = os.path.join(_TMP, "jobs", "%s-%d" % (iid, failed))
    os.makedirs(job, exist_ok=True)
    _write_try_result(job, outcome)
    rec = {"state": "sent", "kind": "gemini", "whole": True, "job": job, "unit": "rm-codex-lane-%s" % iid, "at": NOW,
           "voids": 0}
    if failed:
        rec.update(gemini_failed=failed, gemini_jobs=list(jobs))
    _fresh()
    LD._write(os.path.join(LD.sdir(), "state.json"), {"codex_lane": {"items": {iid: rec}}})
    return job


def t_two_failed_gemini_tries_hand_the_ticket_to_opus():
    import list_dispatch as LD

    # the first try's check fails on its published result: Gemini tries once more
    job1 = _seed_try("A", 0, "fails")
    t = _Tick(gemini={"state": "OK", "why": "yes"})
    rd = _tick({"A": _item()}, t, apply=True, keep=True)
    assert _decision(rd, "A")[0] == "gemini_sent" and t.claude == [], (rd["items"]["A"], t.claude)
    # the second try fails too: an Opus run takes it, and the ticket's note names what Gemini tried
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["A"]
    job2 = lane["job"]
    _write_try_result(job2, "fails")
    t = _Tick()
    rd = _tick({"A": _item()}, t, apply=True, keep=True)
    assert t.codex == [] and t.claude == [("A", "opus")], (t.codex, t.claude, rd["items"].get("A"))
    assert len(t.notes) == 1 and t.notes[0][0] == "A", t.notes
    note = t.notes[0][1]
    assert "GEMINI LANE" in note and job1 in note and job2 in note, note
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["A"]
    assert lane["gemini_failed"] == 2 and lane["handoff_noted"] is True, lane
    # a held check counts no failure: the ticket closes by its check, and Gemini is never handed off
    _seed_try("H", 0, "holds")
    t = _Tick()
    _tick({"H": _item(verdict="holds")}, t, apply=True, keep=True)
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["H"]
    assert not lane.get("gemini_failed") and t.notes == [], (lane, t.notes)
    # a check that could not look spends no try: it is no outcome of the work (failure_class: COULD NOT LOOK)
    _seed_try("C", 1, "could_not_look", jobs=["earlier"])
    t = _Tick()
    _tick({"C": _item()}, t, apply=True, keep=True)
    lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["C"]
    assert lane.get("gemini_failed") == 1 and t.notes == [] and t.claude == [], (lane, t.notes, t.claude)


def _review(path="src/RimMandrake/rimflow/codex_lane.py"):
    import new_machinery_review as NMR
    return _item(title="%s%s (written by rm-detached-bench-x-1)" % (NMR.PREFIX, path),
                 effect="cmd:python3 src/RimMandrake/rimflow/new_machinery_review.py holds %s" % path)


def t_a_machinery_review_goes_to_gemini_first():
    # the owner's order of 2026-12-05: Codex's lane work goes to Gemini, graphics excepted. A blind review of new
    # machinery was Codex's (gpt_consult and a Sonnet judge); Gemini now reads it first as a whole job
    t = _Tick()
    rd = _tick({"R": _review()}, t, apply=True)
    assert _decision(rd, "R")[0] == "gemini_sent", rd["items"].get("R")
    assert t.claude == [] and len(t.packets) == 1, (t.claude, t.packets)
    pk = t.packets[0]
    assert pk["kind"] == "gemini-review" and pk["provider"] == "gemini" and pk["whole"] is True, pk
    assert pk["model"] == GL.DEFAULT_MODEL and pk["account"] == GL.POOL, pk
    b = pk["brief"]     # the review brief names the file and its page; Gemini flags a repair and starts no Claude
    assert "src/RimMandrake/rimflow/codex_lane.py" in b and "roles/code_review.md" in b, b
    assert "code_review_status.py flag" in b and "Gemini" in b and "fresh_reader.py read" in b, b
    # Gemini cannot take it: the review takes its route of before (Codex), in the same tick, and says why
    rd = _tick({"R": _review()}, _Tick(gemini=G_LINE))
    d, why = _decision(rd, "R")
    assert d == "would_codex" and "Gemini cannot take it now" in why and "code_review.md" in why, (d, why)
    # a review whose title names no file cannot be briefed: it keeps Codex's route
    import new_machinery_review as NMR
    rd = _tick({"R": _item(title=NMR.PREFIX + "nothing parsable", effect=_review()["effect"])}, _Tick())
    assert _decision(rd, "R")[0] == "would_codex", rd["items"].get("R")


def t_failed_gemini_reviews_go_to_codex_not_opus():
    import list_dispatch as LD
    job1 = _seed_try("R", 0, "fails")
    st = LD._read(os.path.join(LD.sdir(), "state.json"), {})
    st["codex_lane"]["items"]["R"]["kind"] = "gemini-review"
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    t = _Tick()
    rd = _tick({"R": _review()}, t, apply=True, keep=True)      # one failed try: Gemini reads it once more
    assert _decision(rd, "R")[0] == "gemini_sent" and t.packets[-1]["kind"] == "gemini-review", rd["items"].get("R")
    _seed_try("R", 1, "fails", jobs=[job1])
    st = LD._read(os.path.join(LD.sdir(), "state.json"), {})
    st["codex_lane"]["items"]["R"]["kind"] = "gemini-review"
    LD._write(os.path.join(LD.sdir(), "state.json"), st)
    t = _Tick()
    rd = _tick({"R": _review()}, t, apply=True, keep=True)      # two: Codex's review route, no Opus and no Opus note
    assert _decision(rd, "R")[0] == "codex_sent" and t.packets[-1]["kind"] == "review", rd["items"].get("R")
    assert t.claude == [] and t.notes == [], (t.claude, t.notes)


def t_graphics_keep_their_route():
    import codex_lane as CL
    art = {"G1": _item(group="art"),
           "G2": _item(home="game:art-canon"),
           "G5": _item(title="Redraw the sprites of the tank"),
           "G6": _item(product="sprite")}
    rd = _tick(art, _Tick())
    for iid in art:
        assert CL.graphics(art[iid]), iid
        assert _decision(rd, iid)[0] == "would_codex", (iid, rd["items"].get(iid))
    for plain in (_item(), _item(effect="cmd:python3 src/RimMandrake/rimflow/selftest_start_check.py"),
                  _item(effect="cmd:python3 src/RimMandrake/rimflow/selftest_artifact.py"),
                  _item(title="Restart the partial startup tool"),
                  # a program of the art pipeline in the CHECK is code, and a judgement of pictures makes none
                  _item(effect="cmd:python3 src/RimMandrake/Utils/selftest_art_checks.py"),
                  _item(effect="cmd:python3 src/RimMandrake/Utils/artpipe/selftest_art_install_dryrun.py"),
                  _item(title="Grade the sprites of the tank"),
                  # a word of the art pipeline in the TITLE of control-store work does not make a picture
                  _item(title="Wire art_eval.regen_rounds_before_escalate to its reader"),
                  _item(title="Hold the art image call model in the store")):
        assert not CL.graphics(plain), plain


def t_the_gemini_cap_is_set_from_the_measurement():
    import codex_lane as CL
    import control as C
    import list_dispatch as LD
    name = "ticket_lane.gemini_max_live"
    # a store of its own: earlier tests write the cap into the shared test store (_cfg), which would be read back here
    with TemporaryDirectory() as tmp:
        cap = CL.CS.setting(name, C.init(os.path.join(tmp, "control.db")))
    shipped = json.loads(Path(HERE, "steering_numbers.seed.json").read_text(encoding="utf-8"))[name]
    lane = CL.lane_cfg(LD.load_cfg())
    assert cap == shipped == 4 and "gemini_max_live" not in lane, (cap, shipped, lane)
    # the danger: free memory after the peak of the cap's jobs stays over the machine's reserve
    import treecheck_slots as TS
    assert CL.GEMINI_LOW_AVAILABLE_GIB - cap * CL.GEMINI_JOB_GIB > TS.MEM_RESERVE_GIB


def t_gemini_pacing_is_the_account_plans_leave_line():
    import account_plan as AP
    plan = json.loads(Path(REPO, "src/RimMandrake/Utils/account_plan.seed.json").read_text(encoding="utf-8"))["plan"]
    plan.setdefault("machines", {})
    args = AP.parser().parse_args(["account", "add", "agy", "--why", "selftest"])
    fn, _what = AP.change_of(args, NOW)
    plan = fn(plan)
    assert plan["accounts"]["agy"] == {"kind": "meter"} and AP.problems(plan, writing=True) == [], AP.problems(plan)
    try:
        fn(plan)
        raise AssertionError("a second add of agy was not refused")
    except AP.Refused:
        pass
    reset = NOW + 3.5 * 86400       # the middle of Gemini's week
    plan["steps"].append({"name": "agy", "use": "agy", "leave": 90})
    AP.put_schedule(plan, plan["steps"][-1], "%s=90 hold; %s=0 ramp" % (
        _point(reset - AP.WEEK + 600), _point(reset - 1800)))
    assert AP.problems(plan, writing=True) == [], AP.problems(plan, writing=True)

    def answer(left, at=NOW):
        row = {"source": "MEASURED", "stale": False, "week_pct_left": left, "week_resets_at": AP.iso(reset)}
        return AP.can_use(plan, {"now": at, "rows": {}, AP.AGY: AP.reading(row, at)}, AP.AGY)
    # the line ramps from 90 to 0 over the week: in the middle of the week it reads about 45
    assert answer(60)[0] == AP.OK, answer(60)
    assert answer(40)[0] == AP.NO, answer(40)       # spent faster than the week: no new Gemini job until time catches up
    assert answer(10, at=reset - 3600)[0] == AP.OK, answer(10, at=reset - 3600)    # near the reset, the rest is spent
    assert AP.can_use(plan, {"now": NOW, "rows": {}}, AP.AGY)[0] == AP.COULD_NOT_LOOK
    # gemini_lane.advice is that answer read by the lane (share() reads OK, LINE, UNMEASURED as Codex's door does)
    import codex_lane as CL
    assert CL.share(G_OK, "Gemini")[0] and not CL.share(G_LINE, "Gemini")[0]
    assert "Gemini's leave line" in CL.share({"state": "UNMEASURED", "why": "x"}, "Gemini")[1]
    assert GL.advice()["state"] == "UNMEASURED"       # a test child never reads the live plan


# ---- Claude for mod builds (codex_lane.MOD_BUILDS_ONLY; item RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS)

NOTEST = "path-has:design/x.md::y"      # a check that is no test: before the switch, an Opus or Sonnet Claude run


def _waits(rd, iid):
    import codex_lane as CL
    d, why = _decision(rd, iid)
    return d == "gemini_waits" and why.startswith(CL.LEAN_HEAD), (iid, d, why)


def t_claude_for_mod_builds_sends_a_list_ticket_to_gemini_first_with_the_check_first_brief():
    import codex_lane as CL
    import fixer_rule
    items = {"P": _item(effect=NOTEST),                                          # a check that is no test
             "Q": _item(effect=None, verdict=None, shape_due=True, shape_why="no outcome check")}   # no check at all
    rd = _tick(items, _Tick(lean=True))
    for iid in items:
        d, why = _decision(rd, iid)
        assert d == "would_gemini" and why.startswith(CL.LEAN_HEAD), (iid, d, why)
    t = _Tick(lean=True)
    rd = _tick(items, t, apply=True)
    assert t.claude == [] and sorted(p["item"] for p in t.packets) == ["P", "Q"], (t.claude, t.packets)
    for pk in t.packets:        # a whole Gemini job whose brief reads the ticket first and writes its check first
        assert pk["provider"] == "gemini" and pk["whole"] is True and pk.get("list_first") is True, pk
        b = pk["brief"]
        for part in ("cli.py show %s" % pk["item"], "already holds", "drop %s" % pk["item"], "write the check first",
                     "red now", "Test 1", fixer_rule.STATEMENT, fixer_rule.EVIDENCE[2], "fresh_reader.py read --fix"):
            assert part in b, (part, b)
    # the switch off: today's routes, the same tickets take Claude runs
    t = _Tick(lean=False)
    rd = _tick(items, t)
    assert _decision(rd, "P")[0] == "would_launch", rd["items"].get("P")
    assert _decision(rd, "Q")[0] == "would_launch", rd["items"].get("Q")


def t_claude_for_mod_builds_holds_a_list_ticket_that_gemini_cannot_take_now():
    import codex_lane as CL
    for t, said in ((_Tick(lean=True, gemini=G_LINE), "leave line"), (_Tick(lean=True, first=False), "off")):
        rd = _tick({"P": _item(effect=NOTEST)}, t, apply=True)
        ok, got = _waits(rd, "P")
        assert ok and CL.LEAN_WAIT in got[2] and said in got[2], got
        assert t.claude == [] and t.packets == [], (t.claude, t.packets)
    t = _Tick(lean=True)        # Gemini's slots are full: the third waits
    items = {"A": _item(effect=NOTEST), "B": _item(effect=NOTEST), "C": _item(effect=NOTEST)}
    rd = _tick(items, t, gemini_max_live=2)
    got = sorted(_decision(rd, i)[0] for i in items)
    assert got == ["gemini_waits", "would_gemini", "would_gemini"], got
    # a run that Gemini does not take (a judge of a routed part) waits too, and says so
    judged = _item(effect=None, verdict=None, route={"who": "judge", "ask": "judge it", "resumes": "x"},
                   judge={"live": False})
    rd = _tick({"J": judged}, _Tick(lean=True))
    ok, got = _waits(rd, "J")
    assert ok and "judge" in got[2], got
    # an easy ticket (a test) that Gemini cannot take keeps today's route: Codex, which is no Claude run
    rd = _tick({"E": _item()}, _Tick(lean=True, gemini=G_LINE))
    assert _decision(rd, "E")[0] == "would_codex", rd["items"].get("E")
    # old tickets by home start no Opus Work bundle
    rd = _tick({}, _Tick(lean=True, onboard={"homes": {}}))
    assert _decision(rd, "-onboard")[0] == "gemini_waits", rd["items"].get("-onboard")
    rd = _tick({}, _Tick(lean=False, onboard={"homes": {}}))
    assert _decision(rd, "-onboard")[0] == "onboard", rd["items"].get("-onboard")


def _kept(iid, it, seed=None, **tick):
    """-> the ticket's decision under the switch on, with Gemini at its line, so a kept ticket shows as a Claude run."""
    if seed:
        seed()
    rd = _tick({iid: it}, _Tick(lean=True, gemini=G_LINE, **tick), keep=bool(seed))
    return _decision(rd, iid)


def t_claude_for_mod_builds_keeps_blocks_alarms_live_graphics_failed_and_ordered_tickets():
    cases = {"blocks": ("B", _item(effect=NOTEST, blocks="Pyrelands")),
             "an operations alarm": ("RIMMANDRAKE_OPS_DISK_ALARM", _item(effect=NOTEST)),
             "a broken live promise": ("L", _item(effect=NOTEST, live_broken="rm-foo.timer is dead")),
             "live work": ("N", _item(effect=NOTEST, needs="bridge")),
             "graphics": ("G", _item(effect=NOTEST, home="game:art-canon")),
             "an order": ("K", _item(effect=NOTEST, provider="claude"))}
    for case, (iid, it) in cases.items():
        d, why = _kept(iid, it)
        assert d == "would_launch", (case, d, why)
    # Gemini's two tries failed: an Opus run takes it, past the switch
    job1 = os.path.join(_TMP, "jobs", "F-first")
    d, why = _kept("F", _item(effect=NOTEST), seed=lambda: _seed_try("F", 1, "fails", jobs=[job1]))
    assert d == "would_launch" and "Gemini tries" in why, (d, why)
    # the plain ticket of each case, without its case, waits: each case is what keeps it
    plain = {"B": _item(effect=NOTEST), "X_ALARM": _item(effect=NOTEST), "N": _item(effect=NOTEST)}
    rd = _tick(plain, _Tick(lean=True, gemini=G_LINE))
    for iid in plain:
        ok, got = _waits(rd, iid)
        assert ok, got
    # a judge whose ask needs in-game captures takes a free game: Claude keeps it; with no game it waits for one
    judged = _item(effect=None, verdict=None, route={"who": "judge", "ask": "judge the captures", "resumes": "x"},
                   judge={"live": True})
    d, why = _kept("J", judged, games=[{"game": "ArchSmall", "state": "FREE"}])
    assert d == "would_judge", (d, why)
    # a mod's work is the mod pipeline's: the switch does not touch it
    d, why = _kept("M", _item(effect=NOTEST, mod_work={"mod": "Pyrelands"}, home="mod:Pyrelands"))
    assert d == "mod_work", (d, why)


def t_claude_for_mod_builds_tells_the_conductor_once_after_a_day_of_waiting():
    import list_dispatch as LD
    _fresh()
    LD._write(os.path.join(LD.sdir(), "state.json"), {"kind_since": {"P": ["gemini_waits", NOW - 2 * 86400]}})
    t = _Tick(lean=True, gemini=G_LINE)
    _tick({"P": _item(effect=NOTEST)}, t, apply=True, keep=True)
    assert len(t.needs) == 1 and "P:" in t.needs[0] and "waited since" in t.needs[0], t.needs
    t = _Tick(lean=True, gemini=G_LINE)      # the same wait is listed once
    _tick({"P": _item(effect=NOTEST)}, t, apply=True, keep=True)
    assert t.needs == [], t.needs
    _fresh()        # a wait under a day is not listed
    LD._write(os.path.join(LD.sdir(), "state.json"), {"kind_since": {"P": ["gemini_waits", NOW - 3600]}})
    t = _Tick(lean=True, gemini=G_LINE)
    _tick({"P": _item(effect=NOTEST)}, t, apply=True, keep=True)
    assert t.needs == [], t.needs


def t_claude_for_mod_builds_counts_a_gemini_try_that_leaves_the_ticket_open():
    import list_dispatch as LD
    # a list try with no check to read (Gemini was to write it) that left the ticket open counts a try: the next
    # tick sends it again; the second hands it to an Opus run with the note of what Gemini tried
    job = os.path.join(_TMP, "jobs", "Q-0")
    os.makedirs(job, exist_ok=True)
    with open(os.path.join(job, "result.json"), "w", encoding="utf-8") as f:
        json.dump({"state": "whole_returned", "why": "Gemini returned; this item names no outcome check",
                   "model": GL.DEFAULT_MODEL, "account": GL.POOL}, f)
    q = _item(effect=None, verdict=None, shape_due=True, shape_why="no outcome check")
    for tries, want in ((0, "gemini_sent"), (1, "launched")):
        _fresh()
        rec = {"state": "sent", "kind": "gemini", "whole": True, "job": job, "unit": "rm-codex-lane-Q", "at": NOW,
               "voids": 0, "list_first": True}
        if tries:
            rec.update(gemini_failed=tries, gemini_jobs=["earlier"])
        LD._write(os.path.join(LD.sdir(), "state.json"), {"codex_lane": {"items": {"Q": rec}}})
        t = _Tick(lean=True)
        rd = _tick({"Q": q}, t, apply=True, keep=True)
        lane = LD._read(os.path.join(LD.sdir(), "state.json"), {})["codex_lane"]["items"]["Q"]
        assert lane["gemini_failed"] == tries + 1, lane
        assert _decision(rd, "Q")[0] == want, (tries, rd["items"].get("Q"))
        if tries:
            assert t.claude == [("Q", "opus")] and len(t.notes) == 1 and "GEMINI LANE" in t.notes[0][1], (t.claude,
                                                                                                        t.notes)


def t_claude_for_mod_builds_is_on_by_default_and_off_restores_todays_routes():
    import codex_lane as CL
    import control_settings as S
    d = S.DECLARATIONS[CL.MOD_BUILDS_ONLY]
    assert d.step == "claude-for-mod-builds" and d.step in S.STEPS, d
    assert S._OPTIONAL_SOURCE_DEFAULTS[(d.source, d.key)] is True       # the live first row ships on
    assert CL.mod_builds_only_on({"claude_for_mod_builds": lambda: True}) == (True, "on")
    for value in (False, RuntimeError("no row: ticket_lane.claude_for_mod_builds_only")):
        def read(v=value):
            if isinstance(v, Exception):
                raise v
            return v
        on, why = CL.mod_builds_only_on({"claude_for_mod_builds": read})
        assert on is False and CL.MOD_BUILDS_ONLY in why, (on, why)
        t = _Tick(lean=value)
        rd = _tick({"P": _item(effect=NOTEST)}, t)
        assert _decision(rd, "P")[0] == "would_launch", (value, rd["items"].get("P"))
    # a run-now (--only) is the Conductor's act: the switch does not hold it
    import list_dispatch as LD
    _fresh()
    t = _Tick(lean=True)
    rd = LD.tick(_cfg(), False, fx=t.fx({"P": _item(effect=NOTEST)}), now=NOW, only=["P"])
    assert _decision(rd, "P")[0] == "would_launch", rd["items"].get("P")


def t_run_finds_agy_outside_the_path():
    """Model discovery and worker launch both work when the unit's PATH lacks ~/.local/bin."""
    from unittest.mock import patch

    import test_process

    with TemporaryDirectory(dir=_TMP) as work:
        exe = Path(work, ".local", "bin", "agy")
        exe.parent.mkdir(parents=True)
        exe.write_text(
            "#!/bin/sh\n"
            "case \"$1\" in\n"
            f"    models) printf '%s\\n' '{GL.DEFAULT_MODEL}' ;;\n"
            "    --print) printf '%s\\n' 'worker returned' ;;\n"
            "    *) exit 2 ;;\n"
            "esac\n",
            encoding="utf-8",
        )
        exe.chmod(0o755)
        with patch.dict(os.environ, {"HOME": work, "PATH": "/nonexistent", test_process.DOOR_MARK: ""}), \
                patch.object(test_process, "under_test", return_value=False), \
                patch.object(GL, "_LISTED_CACHE", None):
            res = GL.run(work, "p", GL.DEFAULT_MODEL, work, None)
        assert res["state"] == "whole_returned", res
        assert Path(work, "answer.md").read_text(encoding="utf-8") == "worker returned\n"


def _point(t):
    import account_plan as AP
    from datetime import datetime
    d = datetime.fromtimestamp(t, AP.TZ)
    return "%s %02d:%02d" % (AP.DAYS[d.weekday()].capitalize(), d.hour, d.minute)


# ---- the Work Desktop takes Gemini work that Archmagi has no room for (RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING)

DESK = {"load": 2.0, "cores": 16, "why": None}       # the worker's whole-job room: ready, far under its load line


def t_gemini_work_goes_to_the_work_desktop_when_archmagi_has_no_room():
    """2026-12-07 1:05 AM PST: 19 tickets read gemini_waits on Archmagi's load line (18.7 on 14 cores) while the Work
    Desktop advertised whole-job room at load 9 on 16 cores. Archmagi's room is its own; the Work Desktop's is its own."""
    import codex_lane as CL
    # Archmagi over its load line: the list ticket goes to the Work Desktop as a whole Gemini job
    t = _Tick(lean=True, load=99.0, desktop=DESK)
    rd = _tick({"P": _item(effect=NOTEST)}, t)
    d, why = _decision(rd, "P")
    assert d == "would_gemini" and GL.WORK_DESKTOP in why, (d, why)
    t = _Tick(lean=True, load=99.0, desktop=DESK)
    rd = _tick({"P": _item(effect=NOTEST)}, t, apply=True)
    assert _decision(rd, "P")[0] == "gemini_sent", rd["items"]["P"]
    assert [h for h, _ in t.remote] == [GL.WORK_DESKTOP] and t.codex == [] and t.claude == [], (t.remote, t.codex)
    pk = t.remote[0][1]
    assert pk["provider"] == "gemini" and pk["whole"] is True and pk.get("list_first") is True, pk
    st = json.load(open(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"), encoding="utf-8"))
    rec = st["codex_lane"]["items"]["P"]
    assert rec["state"] == "sent" and rec["host"] == GL.WORK_DESKTOP, rec
    # an easy ticket (a test) under Gemini first goes there too, not only list tickets
    rd = _tick({"E": _item()}, _Tick(load=99.0, desktop=DESK))
    d, why = _decision(rd, "E")
    assert d == "would_gemini" and GL.WORK_DESKTOP in why, (d, why)
    # Archmagi's slots full: the overflow goes to the Work Desktop up to its own slots, and only the rest waits
    t = _Tick(lean=True, desktop=DESK)
    items = {"A": _item(effect=NOTEST), "B": _item(effect=NOTEST), "C": _item(effect=NOTEST)}
    rd = _tick(items, t, apply=True, gemini_max_live=1, gemini_desktop_max_live=1)
    got = sorted(_decision(rd, i)[0] for i in items)
    assert got == ["gemini_sent", "gemini_sent", "gemini_waits"], got
    assert len(t.codex) == 1 and [h for h, _ in t.remote] == [GL.WORK_DESKTOP], (t.codex, t.remote)
    # a Work Desktop job holds a Work Desktop slot, never an Archmagi slot: the next tick sends one more on Archmagi?
    # No: Archmagi's one slot is held by its own job; the Work Desktop's one slot by its own. The third still waits.
    rd = _tick(items, t, keep=True, gemini_max_live=1, gemini_desktop_max_live=1)
    waiting = [i for i in items if _decision(rd, i)[0] == "gemini_waits"]
    assert len(waiting) == 1 and "slots are full" in _decision(rd, waiting[0])[1], rd["items"]
    # with one more Archmagi slot, that ticket goes to Archmagi: the Work Desktop's job does not hold Archmagi's room
    rd = _tick(items, t, keep=True, gemini_max_live=2, gemini_desktop_max_live=1)
    assert _decision(rd, waiting[0])[0] == "would_gemini", rd["items"][waiting[0]]
    assert GL.WORK_DESKTOP not in _decision(rd, waiting[0])[1], rd["items"][waiting[0]]
    # the Work Desktop not ready: the ticket waits, and its row names both machines' reasons
    t = _Tick(lean=True, load=99.0, desktop={"why": "the Work Desktop whole-job reading is stale"})
    rd = _tick({"P": _item(effect=NOTEST)}, t)
    ok, got = _waits(rd, "P")
    assert ok and "Archmagi" in got[2] and "reading is stale" in got[2], got
    # the account's own refusal (its leave line) holds both machines
    t = _Tick(lean=True, gemini=G_LINE, desktop=DESK)
    rd = _tick({"P": _item(effect=NOTEST)}, t, apply=True)
    assert _waits(rd, "P")[0] and t.remote == [] and t.codex == [], (rd["items"]["P"], t.remote)
    import control as C
    with TemporaryDirectory() as tmp:
        desktop_cap = CL.CS.setting("ticket_lane.gemini_desktop_max_live", C.init(os.path.join(tmp, "control.db")))
    assert desktop_cap >= 1, desktop_cap


def t_the_work_desktop_takes_no_mod_or_live_work():
    """The worker on the Work Desktop has no game: it hands back a job that asks for a live game (2026-12-06, twice).
    A mod's files, a game home, a Stage 3 build or work beyond offline never go there."""
    cases = {"names a mod's files": ("N", _item(effect=NOTEST, mod_work={"mod": None, "names": ["src/Mods/X/a.xml"]})),
             "a game home": ("H", _item(effect=NOTEST, home="game:art-review")),
             "a mod reading that could not be made": ("U", _item(effect=NOTEST, mod_work={"unreadable": "x"}))}
    for case, (iid, it) in cases.items():
        t = _Tick(lean=True, load=99.0, desktop=DESK)
        rd = _tick({iid: it}, t, apply=True)
        assert t.remote == [], (case, t.remote, rd["items"].get(iid))
    t = _Tick(load=99.0, desktop=DESK)
    rd = _tick({"N": _item(effect=EASY, mod_work={"mod": None, "names": ["src/Mods/X/a.xml"]})}, t, apply=True)
    assert t.remote == [], (t.remote, rd["items"].get("N"))


def t_an_ordered_gemini_ticket_with_no_check_goes_as_a_whole_job():
    """2026-12-07: 11 tickets ordered to Gemini waited for 'gemini'; the Work Desktop's marked-ticket pass handed back 8
    of them for 'no outcome check' (24 such hand-backs in claims.jsonl), and the lane took no ticket with an order. A
    whole Gemini job takes a ticket with no check: it reads the ticket first and writes its check first."""
    t = _Tick(desktop={"why": "not under this test"})
    rd = _tick({"G": _item(provider="gemini", effect=None, verdict=None)}, t, apply=True)
    assert _decision(rd, "G")[0] == "gemini_sent", rd["items"].get("G")
    assert len(t.packets) == 1 and t.packets[0].get("list_first") is True and t.packets[0]["whole"], t.packets
    # Archmagi over its line: the Work Desktop takes it
    t = _Tick(load=99.0, desktop=DESK)
    rd = _tick({"G": _item(provider="gemini", effect=None, verdict=None)}, t, apply=True)
    assert [h for h, _ in t.remote] == [GL.WORK_DESKTOP], (t.remote, rd["items"].get("G"))
    # with a check the Work Desktop worker's marked-ticket pass takes it itself: the lane leaves it (no double run)
    t = _Tick(load=99.0, desktop=DESK)
    rd = _tick({"G": _item(provider="gemini")}, t, apply=True)
    assert t.remote == [] and t.codex == [], (t.remote, rd["items"].get("G"))
    # a Stage 3 build (RIMMANDRAKE_AUTOBUILD_*) is the Maturation Pipeline's own send; ordered elsewhere: not Gemini's
    for iid, it in (("RIMMANDRAKE_AUTOBUILD_X_ONE_BARS_LEFT", _item(provider="gemini", effect=None, verdict=None)),
                    ("K", _item(provider="claude", effect=None, verdict=None)),
                    ("W", _item(provider="gemini", effect=None, verdict=None, needs="bridge"))):
        t = _Tick(load=99.0, desktop=DESK)
        rd = _tick({iid: it}, t, apply=True)
        assert t.remote == [] and t.codex == [], (iid, t.remote, rd["items"].get(iid))


def t_one_gemini_ticket_runs_on_one_machine():
    """2026-12-07: RIMMANDRAKE_ROUTE_WEEKLY_REMAINDER_REDS_TO_BUILD_COP was sent to Gemini on Archmagi at 00:57 PST and
    taken by the Work Desktop worker's slot-2 at 01:16. The lane sends no ticket that the Work Desktop worker has an
    open take on (claims.jsonl), and tells the worker which tickets it holds on Archmagi (gemini_holds_doc, read through
    `work_desktop_door.sh gemini-holds`)."""
    import codex_lane as CL
    t = _Tick(lean=True, desktop_takes={"P"})
    rd = _tick({"P": _item(effect=NOTEST), "Q": _item(effect=NOTEST)}, t, apply=True)
    assert [p["item"] for p in t.packets] == ["Q"], (t.packets, rd["items"].get("P"))
    d, why = _decision(rd, "P")
    assert d == "gemini_waits" and "Work Desktop worker" in why, (d, why)
    # An easy ticket is already taken even when Gemini's leave line would send it to Codex.
    for advice in (G_OK, G_LINE):
        t = _Tick(gemini=advice, desktop_takes={"E"})
        rd = _tick({"E": _item()}, t, apply=True)
        assert not (t.claude or t.codex or t.remote), (t.claude, t.codex, t.remote)
        d, why = _decision(rd, "E")
        assert d == "gemini_waits" and "Work Desktop worker" in why, (d, why)
    # what the worker reads: the tickets of the lane's Gemini jobs on Archmagi, never a Work Desktop job's
    doc = CL.gemini_holds_doc(lane={"items": {
        "A": {"state": "sent", "kind": "gemini"}, "B": {"state": "sent", "kind": "gemini-review"},
        "C": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP}, "D": {"state": "whole_returned",
                                                                                 "kind": "gemini"},
        "E": {"state": "sent", "kind": "build"}}}, now=NOW, binds=lambda: False)
    assert {k: doc[k] for k in ("schema", "at", "holds", "router_binds")} == {
        "schema": 1, "at": NOW, "holds": ["A", "B"], "router_binds": False}, doc
    # the worker's open takes: a take with no end of its claim; a whole job names its item; a take older than the
    # worker's session hang guard is a dead worker's, not a live session (five such takes on 2026-12-07)
    def take(t, cid, when, end=False):
        return json.dumps(dict(event="end" if end else "take", ticket=t, claim_id=cid, time=when,
                               **({"outcome": "left"} if end else {})))
    claims = os.path.join(_TMP, "claims.jsonl")
    with open(claims, "w", encoding="utf-8") as f:
        f.write("\n".join((take("LIVE", "c1", "2026-11-28T09:00:00Z"), take("DONE", "c2", "2026-11-28T08:00:00Z"),
                           take("DONE", "c2", "2026-11-28T08:30:00Z", end=True),
                           take("whole_job:JOB-0123abcd", "c3", "2026-11-28T09:10:00Z"),
                           take("DEAD", "c4", "2026-11-26T09:00:00Z"))) + "\n")
    from datetime import datetime
    got = CL.desktop_takes(claims, now=datetime.fromisoformat("2026-11-28T10:00:00+00:00").timestamp())
    assert got == {"LIVE", "JOB"}, got
    door = open(os.path.join(REPO, "src", "RimMandrake", "Utils", "work_desktop_door.sh"), encoding="utf-8").read()
    assert "gemini-holds)" in door and "gemini_holds_doc" in door, "the door has no gemini-holds verb"


def t_a_busy_worker_keeps_its_room_fresh_by_its_claims():
    """2026-12-07 2:17 AM PST: the tick read 'the Work Desktop whole-job reading is stale' while the worker claimed
    tickets at 01:59 and 02:14. A free slot advertises the room once and its thread ends, so in a long pass the room
    file ages past NOTICE_FRESH_S. A claim record of the worker within that window is the worker's sign of life."""
    from account_plan import NOTICE_FRESH_S
    from datetime import datetime, timezone

    def iso(t):
        return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    root = os.path.join(_TMP, "busy_room")
    room_p = os.path.join(root, str(GL.WORKER), "whole_job_room.json")
    claims_p = os.path.join(root, "infrastructure", "state", "gemini_worker", "claims.jsonl")
    os.makedirs(os.path.dirname(room_p), exist_ok=True)
    os.makedirs(os.path.dirname(claims_p), exist_ok=True)

    def setup(room_age, claim_age, ready=True):
        with open(room_p, "w", encoding="utf-8") as f:
            json.dump({"at": NOW - room_age, "cores": 16, "load": 9.0, "protocol": 1, "ready": ready,
                       "why": None if ready else "the Work Desktop STOP file is present"}, f)
        with open(claims_p, "w", encoding="utf-8") as f:
            f.write(json.dumps({"event": "take", "ticket": "X", "claim_id": "c", "time": iso(NOW - claim_age)}) + "\n")

    setup(NOTICE_FRESH_S + 900, 300)
    assert GL.desktop_room(root, NOW) == {"load": 9.0, "cores": 16, "why": None}, GL.desktop_room(root, NOW)
    setup(NOTICE_FRESH_S + 900, NOTICE_FRESH_S + 60)        # no sign of life: stale, as before
    assert "stale" in (GL.desktop_room(root, NOW).get("why") or ""), GL.desktop_room(root, NOW)
    setup(NOTICE_FRESH_S + 900, 300, ready=False)            # a worker that said it cannot take a whole job
    assert GL.desktop_room(root, NOW).get("why"), GL.desktop_room(root, NOW)


def t_an_ordered_gemini_ticket_with_a_check_goes_to_archmagi_while_the_work_desktop_cannot_take_it():
    """2026-12-07 9:30 PM PST: five ready tickets ordered to Gemini, each with an outcome check, waited ('ordered to
    gemini: a claude starter never takes it') while Archmagi's Gemini had 64% left and 0 of 4 slots held. Only the Work
    Desktop worker's marked-ticket pass takes a ticket with a check, and that machine's whole-job reading was stale.
    With the Work Desktop unable to take it, Archmagi's own Gemini takes it; with the Work Desktop ready, or an open
    take there, the lane still leaves it (no second worker on one ticket)."""
    ordered = dict(provider="gemini")
    # the Work Desktop's reading is stale (the selftest default): Archmagi has room
    t = _Tick(desktop={"why": "the Work Desktop whole-job reading is stale"})
    rd = _tick({"G": _item(**ordered)}, t, apply=True)
    assert _decision(rd, "G")[0] == "gemini_sent", rd["items"].get("G")
    assert len(t.packets) == 1 and t.packets[0]["whole"] and t.packets[0]["kind"] == "gemini", t.packets
    assert t.packets[0].get("list_first") is not True, "a ticket with a check is not written its check first"
    assert t.remote == [] and t.codex == [t.codex[0]], (t.remote, t.codex)
    # Archmagi's slots all held by Archmagi jobs: it waits, and says so
    t = _Tick(desktop={"why": "the Work Desktop whole-job reading is stale"})
    rd = _tick({"G": _item(**ordered)}, t, apply=True, gemini_max_live=0)
    assert not (t.packets or t.remote), (t.packets, t.remote)
    assert _decision(rd, "G")[0] == "gemini_waits" and "Archmagi" in _decision(rd, "G")[1], rd["items"].get("G")
    # STAYS GREEN: the Work Desktop is ready: its marked-ticket pass takes the ticket, the lane sends none
    t = _Tick(desktop=DESK)
    rd = _tick({"G": _item(**ordered)}, t, apply=True)
    assert not (t.packets or t.remote or t.codex), (t.packets, t.remote, rd["items"].get("G"))
    # STAYS GREEN: the Work Desktop worker has an open take on it: no second worker
    t = _Tick(desktop={"why": "the Work Desktop whole-job reading is stale"}, desktop_takes={"G"})
    rd = _tick({"G": _item(**ordered)}, t, apply=True)
    assert not (t.packets or t.remote or t.codex), (t.packets, t.remote)
    assert _decision(rd, "G")[0] == "gemini_waits" and "Work Desktop worker" in _decision(rd, "G")[1], rd["items"]["G"]
    # STAYS GREEN: a check that already holds, a ticket for a live game, and a Stage 3 build are not sent
    for iid, it in (("H", _item(provider="gemini", verdict="holds")),
                    ("W", _item(provider="gemini", needs="bridge")),
                    ("RIMMANDRAKE_AUTOBUILD_X_ONE_BARS_LEFT", _item(provider="gemini"))):
        t = _Tick(desktop={"why": "the Work Desktop whole-job reading is stale"})
        rd = _tick({iid: it}, t, apply=True)
        assert not (t.packets or t.remote or t.codex), (iid, t.packets, rd["items"].get(iid))


def t_a_landed_or_unreceipted_work_desktop_job_holds_no_archmagi_slot():
    """2026-12-07: eight 'sent' records of the Work Desktop (two landed in claims.jsonl, the rest with no receipt that
    Archmagi can read) filled that machine's slots for hours. A Work Desktop job never holds an Archmagi slot, and a job
    that its worker landed holds none of the Work Desktop's either; a job with no receipt yet still holds one there
    (it may be running)."""
    import codex_lane as CL
    from datetime import datetime, timezone
    recs = {"A1": {"state": "sent", "kind": "gemini", "at": NOW},
            "A2": {"state": "sent", "kind": "gemini-review", "at": NOW},
            "W1": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W1-aa", "at": NOW},
            "W2": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W2-bb", "at": NOW},
            "W3": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W3-cc", "at": NOW},
            "W4": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W4-dd", "at": NOW},
            "X": {"state": "sent", "kind": "build"}, "Y": {"state": "whole_returned", "kind": "gemini"}}
    assert CL.gemini_slots_held(recs, {}) == (2, 4), CL.gemini_slots_held(recs, {})
    claims = os.path.join(_TMP, "landed_claims.jsonl")

    def line(t, cid, when, end=None):
        return json.dumps(dict(event="end" if end else "take", ticket=t, claim_id=cid, time=when,
                               **({"outcome": end} if end else {})))
    iso = lambda dt: datetime.fromtimestamp(NOW + dt, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(claims, "w", encoding="utf-8") as f:
        f.write("\n".join((
            line("whole_job:W1-aa", "c1", iso(60)), line("whole_job:W1-aa", "c1", iso(120), "landed"),   # landed
            line("W2", "c2", iso(60)), line("W2", "c2", iso(120), "landed"),                        # its ticket landed
            line("whole_job:W3-cc", "c3", iso(60)), line("whole_job:W3-cc", "c3", iso(120), "left"),  # left: may retry
            line("W4", "c4", iso(-9000)), line("W4", "c4", iso(-8000), "landed"))) + "\n")         # landed BEFORE the send
    landed = CL.desktop_landed(claims)
    assert CL.gemini_slots_held(recs, landed) == (2, 2), (CL.gemini_slots_held(recs, landed), landed)
    # A landed ticket releases its slot; a whole-job receipt ending "left" keeps it.
    for iid, expected in (("W2", (0, 0)), ("W3", (0, 1))):
        held = CL.gemini_slots_held({iid: recs[iid]}, landed)
        assert held == expected, (iid, held, expected)
    # a later take of the same job opens it again
    with open(claims, "a", encoding="utf-8") as f:
        f.write(line("whole_job:W1-aa", "c9", iso(300)) + "\n")
    assert CL.gemini_slots_held(recs, CL.desktop_landed(claims)) == (2, 3)


def t_gemini_work_goes_to_guardian_up_to_its_own_slots():
    """A sent Gemini job on Guardian holds a slot of Guardian and none of Archmagi's or the Work Desktop's; the plan's
    placement itself is selftest_work_router.py::t_gemini_overflow_goes_to_guardian_up_to_its_own_slots."""
    import codex_lane as CL
    import selftest_work_router as SW
    recs = {"S1": {"state": "sent", "kind": "gemini", "host": "SteveDesktop", "at": NOW},
            "S2": {"state": "sent", "kind": "gemini-review", "host": "SteveDesktop", "at": NOW},
            "S3": {"state": "sent", "kind": "build", "host": "SteveDesktop", "at": NOW},
            "S4": {"state": "whole_returned", "kind": "gemini", "host": "SteveDesktop", "at": NOW},
            "A1": {"state": "sent", "kind": "gemini", "at": NOW}}
    assert CL.gemini_guardian_held(recs) == 2, CL.gemini_guardian_held(recs)
    assert CL.gemini_slots_held(recs, {}) == (1, 0), CL.gemini_slots_held(recs, {})
    SW.t_gemini_overflow_goes_to_guardian_up_to_its_own_slots()


def t_a_work_desktop_job_with_no_receipt_whose_ticket_closed_leaves_the_lane():
    """2026-12-08 06:25Z: four Work Desktop jobs had no receipt and rang unknown_run alarms (incident
    refusals-20261208062743). Two of their tickets had already closed in the ledger: one landed through the worker's
    ticket pass (done) and one was dropped on the owner's word. codex_lane.withdraw refuses an `unknown` record, so
    each record and its alarm stayed open for good. A job that has no receipt on origin/main, whose ticket is closed,
    leaves the lane: a `withdrawn` row, its alarm cleared, its owned files returned. A job whose receipt could not be
    read, or whose ticket is open, or that has a receipt, keeps its record."""
    import subprocess
    import list_dispatch as LD

    # desktop_read says "no receipt" only when origin/main was read and holds no receipt for the attempt.
    with TemporaryDirectory() as tmp:
        origin, clone = os.path.join(tmp, "origin.git"), os.path.join(tmp, "clone")
        git = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
        git("init", "--bare", "-b", "main", origin)
        git("clone", origin, clone)
        Path(clone, "f.txt").write_text("x\n")
        git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "seed", cwd=clone)
        git("push", "-q", "origin", "HEAD:main", cwd=clone)
        old = LD.REPO
        LD.REPO = clone
        try:
            reply = GL.desktop_read(GL.WORK_DESKTOP, "W9-aa")
        finally:
            LD.REPO = old
        assert reply.get("alive") is None and reply.get("no_receipt") is True, reply
        LD.REPO = os.path.join(tmp, "not-a-repo")
        try:
            blind = GL.desktop_read(GL.WORK_DESKTOP, "W9-aa")
        finally:
            LD.REPO = old
        assert blind.get("alive") is None and not blind.get("no_receipt"), blind

    states = {"WDONE": "done", "WDROP": "dropped", "WSUPER": "superseded",
              "WOPEN": "proposed", "WBLIND": "done", "WRUN": "done"}
    recs = {iid: {"state": "unknown", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": iid + "-aa", "direct": True,
                  "request": {"provider": "gemini", "paths": ["p/%s.py" % iid]}, "queued_at": NOW}
            for iid in states}
    replies = {"WBLIND-aa": {"alive": None, "why": "NOT READ: git fetch from origin/main failed"},
               "WRUN-aa": {"alive": True, "started_at": NOW}}
    _fresh()
    state_path = os.path.join(LD.sdir(), "state.json")
    LD._write(state_path, {"codex_lane": {"items": recs}})
    cleared, returned = [], []
    fx = _Tick(desktop_takes=set()).fx({})
    fx.update(
        codex_remote_read=lambda host, attempt: replies.get(
            attempt, {"alive": None, "why": "NOT READ: no receipt", "no_receipt": True}),
        ledger_state=states.get,
        clear_alarm_fn=lambda subject, why, now=None, by=None: cleared.append((subject, why)),
        alarm_fn=lambda *a, **kw: None,
        routed_files=lambda iid, paths, take: returned.append((iid, list(paths), take)),
    )
    LD.tick(_cfg(), True, fx=fx, now=NOW + 60)
    cst = LD._read(state_path, {})["codex_lane"]
    assert set(cst["items"]) == {"WOPEN", "WBLIND", "WRUN"}, sorted(cst["items"])
    assert cst["items"]["WRUN"]["state"] == "sent", cst["items"]["WRUN"]
    assert cst["items"]["WOPEN"]["state"] == "unknown" and cst["items"]["WBLIND"]["state"] == "unknown", cst["items"]
    closed = ("WDONE", "WDROP", "WSUPER")
    cleared_by_subject = dict(cleared)
    assert sorted(cleared_by_subject) == sorted([f"unknown_run:{iid}-aa" for iid in (*closed, "WRUN")]), cleared
    assert all("never picked the job up" in cleared_by_subject[f"unknown_run:{iid}-aa"] for iid in closed), cleared
    assert "sign of life" in cleared_by_subject["unknown_run:WRUN-aa"], cleared
    assert sorted(returned) == [(iid, [f"p/{iid}.py"], False) for iid in closed], returned
    rows = {r["item"]: r for r in cst.get("withdrawn", [])}
    assert set(rows) == set(closed) and all(states[iid] in rows[iid]["why"] for iid in closed), rows


def t_desktop_hand_back_starts_on_archmagi():
    """2026-12-08 4:42 AM PST: the Work Desktop worker handed RIMMANDRAKE_FIX_ROUTER_PLAN_READS_WAIT_WHEN_GEMINI_FULL
    back ('asks for the account plan'); the ticket is ordered to Gemini and has a check, the Work Desktop read room,
    so the lane left it to that machine, and it waited two hours. A ticket that the Work Desktop handed back goes to
    Archmagi's own Gemini when a slot is free."""
    ordered = dict(provider="gemini")
    t = _Tick(desktop=DESK)
    fx_hb = {"G"}
    real = t.fx

    def fx(items):
        f = real(items)
        f["gemini_desktop_handed_back"] = lambda: fx_hb
        return f
    t.fx = fx
    rd = _tick({"G": _item(**ordered)}, t, apply=True)
    assert _decision(rd, "G")[0] == "gemini_sent", rd["items"].get("G")
    assert len(t.packets) == 1 and t.remote == [], (t.packets, t.remote)
    assert "handed it back" in _decision(rd, "G")[1], _decision(rd, "G")
    # STAYS GREEN: a ticket the Work Desktop did not hand back stays with its marked-ticket pass
    fx_hb = set()
    t2 = _Tick(desktop=DESK)
    real2 = t2.fx
    t2.fx = lambda items: dict(real2(items), gemini_desktop_handed_back=lambda: fx_hb)
    rd = _tick({"G": _item(**ordered)}, t2, apply=True)
    assert not (t2.packets or t2.remote or t2.codex), (t2.packets, rd["items"].get("G"))
    # the reading: the last end of each ticket in claims.jsonl; a whole job's key names its item
    import codex_lane as CL
    claims = os.path.join(_TMP, "hb_claims.jsonl")
    with open(claims, "w", encoding="utf-8") as f:
        for rec in ({"event": "take", "ticket": "A", "claim_id": "1"},
                    {"event": "end", "ticket": "A", "claim_id": "1", "outcome": "handed_back"},
                    {"event": "end", "ticket": "B", "claim_id": "2", "outcome": "handed_back"},
                    {"event": "end", "ticket": "B", "claim_id": "3", "outcome": "landed"},
                    {"event": "end", "ticket": "whole_job:C_ITEM-0123abcd", "claim_id": "4",
                     "outcome": "handed_back"}):
            f.write(json.dumps(rec) + "\n")
    assert CL.desktop_handed_back(claims) == {"A", "C_ITEM"}, CL.desktop_handed_back(claims)


def t_fix_placed_before_review_read():
    """2026-12-08: Archmagi's Gemini slots held outside-review reads while a fix waited. One tick with one free slot
    places the fix, and the read waits."""
    read = _item(effect=NOTEST, title="Read outside-review branch outside-review/X at tip 0123: changes a.md")
    fix = _item(effect=NOTEST, title="Fix the tool")
    items = {"RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_AAAA": read, "ZZ_FIX_THE_TOOL": fix}
    t = _Tick(lean=True, desktop={"why": "not under this test"})
    rd = _tick(items, t, apply=True, gemini_max_live=1)
    assert [p["item"] for p in t.packets] == ["ZZ_FIX_THE_TOOL"], [p["item"] for p in t.packets]
    assert _decision(rd, "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_AAAA")[0] == "gemini_waits", rd["items"]


def t_desktop_send_with_no_folder_is_sent_again():
    """2026-12-07: two Work Desktop sends whose job folder never reached origin/main held 2 of its 4 slots for 25 hours
    ('awaiting host receipt'). A send with no folder on origin/main 30 minutes after the send is refused before pickup:
    no try is spent and it is sent again; a younger one is left alone."""
    import codex_lane as CL
    reply = {"alive": None, "no_receipt": True, "no_folder": True, "why": "COULD NOT LOOK: no receipt"}
    for age, refused in ((3600, True), (60, False)):
        cst = {"items": {"W": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W-aa",
                               "at": NOW - age, "whole": True}}}
        CL.sync_host_results(cst, reader=lambda host, attempt: reply, now=NOW)
        rec = cst["items"]["W"]
        if refused:
            assert rec["remote_alive"] is False and rec.get("remote_refused"), rec
            assert CL.gemini_slots_held({"W": dict(rec, state="void")}, {}) == (0, 0)
        else:
            assert rec["remote_alive"] is None and not rec.get("remote_refused"), rec
    # STAYS GREEN: a receipt that is missing while its folder is there (the worker has not picked it up) is left alone
    cst = {"items": {"W": {"state": "sent", "kind": "gemini", "host": GL.WORK_DESKTOP, "attempt": "W-aa",
                           "at": NOW - 3600, "whole": True}}}
    CL.sync_host_results(cst, reader=lambda h, a: dict(reply, no_folder=False), now=NOW)
    assert cst["items"]["W"]["remote_alive"] is None and not cst["items"]["W"].get("remote_refused")


def t_bound_sends_place_fix_before_read():
    """router.binds on (2026-12-08 6:37 AM PST): the ticket lane starts the router's plan rows in list_dispatch.
    router_sends. With one free Gemini slot, a fix takes it before an outside-review read listed first."""
    import codex_lane as CL
    import list_dispatch as LD
    cfg = _cfg(gemini_max_live=1)
    st = {"codex_lane": {"items": {}}}
    read_id, fix_id = "RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_AAAA", "ZZ_FIX_THE_TOOL"
    items = {read_id: _item(effect=NOTEST, title="Read outside-review branch outside-review/X at tip 0123: changes a.md"),
             fix_id: _item(title="Fix the tool")}
    rows = [{"item": read_id, "decision": "router_send", "why": "plan"},
            {"item": fix_id, "decision": "router_send", "why": "plan"}]
    routes = {i: {"provider": "gemini", "model": None, "effort": None, "machine": None, "why": "plan"} for i in items}
    saved = CL.dispatch_queued

    def fake_dispatch(cfg_, cst, iid, hand, now, fx):
        cst["items"][iid].update(state="sent", kind="gemini", why="sent")
    CL.dispatch_queued = fake_dispatch
    try:
        out = LD.router_sends(cfg, st, rows, routes, NOW, {"owned_paths": lambda m, x: [],
                                                          "facts": lambda s: {"items": items},
                                                          "desktop_landed": lambda: {}}, True, items=items)
    finally:
        CL.dispatch_queued = saved
    got = {r["item"]: r["decision"] for r in out}
    assert got == {read_id: "router_waits", fix_id: "router_sent"}, got
    assert [r["item"] for r in out] == [read_id, fix_id], "the rows keep their order"


def t_desktop_refuses_a_ticket_it_handed_back():
    """Under router.binds the plan picks a machine per ticket (work_router, codex_lane.desktop_refuses). A ticket that
    the Work Desktop worker handed back is not sent there again."""
    import codex_lane as CL
    saved = CL.desktop_handed_back
    CL.desktop_handed_back = lambda path=None: {"HB"}
    try:
        assert "handed this ticket back" in (CL.desktop_refuses("HB", _item(effect=NOTEST)) or ""), \
            CL.desktop_refuses("HB", _item(effect=NOTEST))
        assert CL.desktop_refuses("OTHER", _item(effect=NOTEST)) is None
    finally:
        CL.desktop_handed_back = saved


def t_a_work_desktop_job_with_no_receipt_waits_for_a_worker_pass_before_ringing_unknown_run():
    """2026-12-08: RIMMANDRAKE_RECORD_ROUTER_REASON_IN_JOURNAL_NOT_PROGRAM_LAUNCH reached origin/main at 12:13 PM PST
    and REFUSAL_NOTHING_COULD_EVER_PASS (unknown_run) rang at 12:21 PM PST (8 min later) while the worker's last pass
    was 11:59 AM PST (advertise commit 12:00 PM). With a fake origin:
    1) send at t, last worker pass before t, read at t + 8 min -> NO alarm row raised (red before fix, green after);
    2) a worker pass after t (STATUS.md) with no receipt -> alarm row IS raised;
    3) a worker pass after t (advertise commit alone) with no receipt -> alarm row IS raised;
    4) no pass after t for 10x the longest measured pass gap -> alarm row IS raised;
    5) unreadable origin (git fetch fails, not no_receipt) -> alarm row IS raised."""
    from datetime import datetime, timedelta, timezone
    import subprocess
    from unittest.mock import patch
    import codex_lane as CL
    import control as C
    import list_dispatch as LD
    import refusal_contract as RC

    pst = timezone(timedelta(hours=-8))
    t_last_pass = datetime(2026, 12, 8, 11, 59, 0, tzinfo=pst).timestamp()
    t_adv_before = datetime(2026, 12, 8, 12, 0, 56, tzinfo=pst).timestamp()
    t_send = datetime(2026, 12, 8, 12, 13, 0, tzinfo=pst).timestamp()
    t_read_8m = t_send + 8 * 60.0
    t_pass_after = datetime(2026, 12, 8, 12, 29, 0, tzinfo=pst).timestamp()
    t_read_after = t_pass_after + 2 * 60.0

    def git(*args, cwd, commit_ts=None):
        env = dict(os.environ)
        if commit_ts is not None:
            stamp = f"{int(commit_ts)} -0800"
            env["GIT_AUTHOR_DATE"] = stamp
            env["GIT_COMMITTER_DATE"] = stamp
        return subprocess.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
            cwd=cwd, env=env, check=True, capture_output=True, text=True,
        )

    def make_origin(tmp_dir, name, *, status_line, adv_ts, attempt):
        origin = os.path.join(tmp_dir, f"{name}_origin.git")
        writer = os.path.join(tmp_dir, f"{name}_writer")
        watcher = os.path.join(tmp_dir, f"{name}_watcher")
        git("init", "--bare", "-b", "main", origin, cwd=tmp_dir)
        git("clone", origin, writer, cwd=tmp_dir)
        worker_dir = Path(writer) / GL.WORKER
        worker_dir.mkdir(parents=True, exist_ok=True)
        if status_line is not None:
            (worker_dir / "STATUS.md").write_text(
                f"# Work Desktop Gemini Worker Status\n\n- **Last pass:** {status_line}\n",
                encoding="utf-8",
            )
            git("add", str(GL.WORKER / "STATUS.md"), cwd=writer)
            git("commit", "-q", "-m", "gemini-worker: update STATUS.md", cwd=writer, commit_ts=t_last_pass)
        if adv_ts is not None:
            (worker_dir / "whole_job_room.json").write_text(
                json.dumps({"protocol": 1, "ready": True, "at": adv_ts}) + "\n", encoding="utf-8",
            )
            git("add", str(GL.WORKER / "whole_job_room.json"), cwd=writer)
            git("commit", "-q", "-m", "gemini-worker: advertise whole-job room", cwd=writer, commit_ts=adv_ts)
        job_dir = worker_dir / "jobs" / attempt
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "request.json").write_text(json.dumps({"attempt": attempt}) + "\n", encoding="utf-8")
        git("add", str(GL.WORKER / "jobs" / attempt / "request.json"), cwd=writer)
        git("commit", "-q", "-m", f"Route {attempt} to Work Desktop", cwd=writer, commit_ts=t_send)
        git("push", "-q", "origin", "HEAD:main", cwd=writer)
        git("clone", origin, watcher, cwd=tmp_dir)
        return writer, watcher

    def make_cst(iid, attempt, unit):
        return {
            "items": {
                iid: {
                    "state": "sent",
                    "kind": "gemini",
                    "host": GL.WORK_DESKTOP,
                    "attempt": attempt,
                    "unit": unit,
                    "at": t_send,
                    "queued_at": t_send - 5.0,
                    "whole": True,
                    "direct": True,
                    "request": {"provider": "gemini", "model": GL.DEFAULT_MODEL},
                }
            }
        }

    with TemporaryDirectory() as tmp:
        # 1) Send at t, last worker pass before t (STATUS.md 11:59 PST, advertise 12:00 PST), read at t + 8 min: NO alarm.
        # 2) Then a pass after t (STATUS.md 12:29 PST) with no receipt: alarm row IS raised.
        iid = "RIMMANDRAKE_WORK_DESKTOP_PASS_WAIT"
        attempt = f"{iid}-a1"
        unit = "rm-gemini-job-passwait1"
        writer, watcher = make_origin(tmp, "status", status_line="2026-12-08 11:59 PST",
                                      adv_ts=t_adv_before, attempt=attempt)
        db = os.path.join(tmp, "control1.db")
        refusal_dir = os.path.join(tmp, "refusal1")
        env_patch = {"RM_CONTROL_DB": db, "RM_REFUSAL_DIR": refusal_dir,
                     "RM_ROUTE_JOURNAL": os.path.join(tmp, "journal1.jsonl")}
        with patch.dict(os.environ, env_patch), patch.object(LD, "REPO", watcher):
            C.init(db)
            cst = make_cst(iid, attempt, unit)
            CL.sync_host_results(cst, now=t_read_8m)
            CL.reconcile_routed(cst, iid, t_read_8m, {"control_db": db})
            assert RC.open_alarms() == [], (
                f"alarm rang at t+8 min before any worker pass after send: {RC.open_alarms()}"
            )
            assert cst["items"][iid]["state"] == "sent", cst["items"][iid]
            assert CL.claim_refusal(iid, cst), "claim must remain held while waiting for a pass"

            # Now worker runs a pass after t (updates STATUS.md) and leaves no receipt -> alarm row IS raised.
            (Path(writer) / GL.WORKER / "STATUS.md").write_text(
                "# Work Desktop Gemini Worker Status\n\n- **Last pass:** 2026-12-08 12:29 PST\n",
                encoding="utf-8",
            )
            git("add", str(GL.WORKER / "STATUS.md"), cwd=writer)
            git("commit", "-q", "-m", "gemini-worker: update STATUS.md", cwd=writer, commit_ts=t_pass_after)
            git("push", "-q", "origin", "HEAD:main", cwd=writer)

            CL.sync_host_results(cst, now=t_read_after)
            CL.reconcile_routed(cst, iid, t_read_after, {"control_db": db})
            alarms = RC.open_alarms()
            assert len(alarms) == 1 and alarms[0]["subject"] == f"unknown_run:{unit}", alarms
            assert cst["items"][iid]["state"] == "unknown", cst["items"][iid]

        # 3) Pass after t via advertise commit alone (no STATUS.md update) with no receipt -> alarm row IS raised.
        iid2 = "RIMMANDRAKE_WORK_DESKTOP_ADV_AFTER"
        attempt2 = f"{iid2}-a2"
        unit2 = "rm-gemini-job-passwait2"
        writer2, watcher2 = make_origin(tmp, "adv", status_line=None, adv_ts=t_adv_before, attempt=attempt2)
        db2 = os.path.join(tmp, "control2.db")
        refusal_dir2 = os.path.join(tmp, "refusal2")
        with patch.dict(os.environ, {"RM_CONTROL_DB": db2, "RM_REFUSAL_DIR": refusal_dir2,
                                     "RM_ROUTE_JOURNAL": os.path.join(tmp, "journal2.jsonl")}), \
                patch.object(LD, "REPO", watcher2):
            C.init(db2)
            cst2 = make_cst(iid2, attempt2, unit2)
            CL.sync_host_results(cst2, now=t_read_8m)
            CL.reconcile_routed(cst2, iid2, t_read_8m, {"control_db": db2})
            assert RC.open_alarms() == [], RC.open_alarms()

            # The room timestamp still predates the send. Only the advertise commit proves a later pass.
            (Path(writer2) / GL.WORKER / "whole_job_room.json").write_text(
                json.dumps({"protocol": 1, "ready": True, "at": t_adv_before, "load": 3.0}) + "\n", encoding="utf-8",
            )
            git("add", str(GL.WORKER / "whole_job_room.json"), cwd=writer2)
            git("commit", "-q", "-m", "gemini-worker: advertise whole-job room", cwd=writer2, commit_ts=t_pass_after)
            git("push", "-q", "origin", "HEAD:main", cwd=writer2)

            CL.sync_host_results(cst2, now=t_read_after)
            CL.reconcile_routed(cst2, iid2, t_read_after, {"control_db": db2})
            alarms2 = RC.open_alarms()
            assert len(alarms2) == 1 and alarms2[0]["subject"] == f"unknown_run:{unit2}", alarms2

        # 4) No pass after t, elapsed reaches 10x longest measured gap (DESKTOP_NO_PASS_ALARM_S) -> alarm row IS raised.
        iid3 = "RIMMANDRAKE_WORK_DESKTOP_NO_PASS_CAP"
        attempt3 = f"{iid3}-a3"
        unit3 = "rm-gemini-job-passwait3"
        _, watcher3 = make_origin(tmp, "cap", status_line="2026-12-08 11:59 PST",
                                  adv_ts=t_adv_before, attempt=attempt3)
        db3 = os.path.join(tmp, "control3.db")
        refusal_dir3 = os.path.join(tmp, "refusal3")
        with patch.dict(os.environ, {"RM_CONTROL_DB": db3, "RM_REFUSAL_DIR": refusal_dir3,
                                     "RM_ROUTE_JOURNAL": os.path.join(tmp, "journal3.jsonl")}), \
                patch.object(LD, "REPO", watcher3):
            C.init(db3)
            cst3 = make_cst(iid3, attempt3, unit3)
            alarm_deadline = t_send + 88_410  # 10 times the measured 8,841 s gap in the boundary.
            just_before = alarm_deadline - 1.0
            CL.sync_host_results(cst3, now=just_before)
            CL.reconcile_routed(cst3, iid3, just_before, {"control_db": db3})
            assert RC.open_alarms() == [], RC.open_alarms()

            at_cap = alarm_deadline
            CL.sync_host_results(cst3, now=at_cap)
            CL.reconcile_routed(cst3, iid3, at_cap, {"control_db": db3})
            alarms3 = RC.open_alarms()
            assert len(alarms3) == 1 and alarms3[0]["subject"] == f"unknown_run:{unit3}", alarms3

        # 5) Fetch failure (origin unreadable, not no_receipt) still rings unknown_run as before.
        iid4 = "RIMMANDRAKE_WORK_DESKTOP_FETCH_FAIL"
        attempt4 = f"{iid4}-a4"
        unit4 = "rm-gemini-job-passwait4"
        db4 = os.path.join(tmp, "control4.db")
        refusal_dir4 = os.path.join(tmp, "refusal4")
        with patch.dict(os.environ, {"RM_CONTROL_DB": db4, "RM_REFUSAL_DIR": refusal_dir4,
                                     "RM_ROUTE_JOURNAL": os.path.join(tmp, "journal4.jsonl")}), \
                patch.object(LD, "REPO", os.path.join(tmp, "not-a-repo")):
            C.init(db4)
            cst4 = make_cst(iid4, attempt4, unit4)
            CL.sync_host_results(cst4, now=t_read_8m)
            CL.reconcile_routed(cst4, iid4, t_read_8m, {"control_db": db4})
            alarms4 = RC.open_alarms()
            assert len(alarms4) == 1 and alarms4[0]["subject"] == f"unknown_run:{unit4}", alarms4


def main():
    tests = (t_a_gemini_run_requires_a_gemini_model, t_a_gemini_command_that_reads_its_input_ends_at_once,
             t_live_model_list_controls_admission,
             t_a_fresh_read_returns_one_verified_record,
             t_unpublished_head_fails_while_unread_git_spends_no_try,
             t_last_claim_reads_only_the_tail_and_keeps_long_records,
             t_one_run_probes_an_unchanged_model_once,
             t_augur_shares_history_rows_without_changing_readings_or_writes,
             t_run_loads_codex_lane_only_when_publication_needs_it,
             t_a_gemini_session_is_not_cut_by_the_git_limit,
             t_one_gemini_account_has_unmeasured_allowance,
             t_agy_claude_model_is_admitted_and_booked_to_its_own_pool,
             t_an_easy_ticket_goes_to_gemini_first_while_its_line_has_room,
             t_an_easy_ticket_takes_todays_route_when_gemini_has_no_room,
             t_a_hard_ticket_never_goes_to_gemini, t_an_ordered_ticket_keeps_its_order,
             t_the_switch_off_restores_todays_routes, t_fresh_reads_take_gemini_line_and_slots,
             t_two_failed_gemini_tries_hand_the_ticket_to_opus, t_a_machinery_review_goes_to_gemini_first,
             t_failed_gemini_reviews_go_to_codex_not_opus, t_graphics_keep_their_route,
             t_run_finds_agy_outside_the_path, t_the_gemini_cap_is_set_from_the_measurement, t_gemini_pacing_is_the_account_plans_leave_line,
             t_claude_for_mod_builds_sends_a_list_ticket_to_gemini_first_with_the_check_first_brief,
             t_claude_for_mod_builds_holds_a_list_ticket_that_gemini_cannot_take_now,
             t_claude_for_mod_builds_keeps_blocks_alarms_live_graphics_failed_and_ordered_tickets,
             t_claude_for_mod_builds_tells_the_conductor_once_after_a_day_of_waiting,
             t_claude_for_mod_builds_counts_a_gemini_try_that_leaves_the_ticket_open,
             t_claude_for_mod_builds_is_on_by_default_and_off_restores_todays_routes,
             t_gemini_work_goes_to_the_work_desktop_when_archmagi_has_no_room,
             t_the_work_desktop_takes_no_mod_or_live_work, t_gemini_work_goes_to_guardian_up_to_its_own_slots,
             t_an_ordered_gemini_ticket_with_no_check_goes_as_a_whole_job,
             t_one_gemini_ticket_runs_on_one_machine,
             t_a_busy_worker_keeps_its_room_fresh_by_its_claims,
             t_an_ordered_gemini_ticket_with_a_check_goes_to_archmagi_while_the_work_desktop_cannot_take_it,
             t_a_landed_or_unreceipted_work_desktop_job_holds_no_archmagi_slot,
             t_a_work_desktop_job_with_no_receipt_whose_ticket_closed_leaves_the_lane,
             t_desktop_hand_back_starts_on_archmagi, t_fix_placed_before_review_read,
             t_desktop_send_with_no_folder_is_sent_again, t_bound_sends_place_fix_before_read,
             t_desktop_refuses_a_ticket_it_handed_back,
             t_a_work_desktop_job_with_no_receipt_waits_for_a_worker_pass_before_ringing_unknown_run)
    try:
        for test in tests:
            test()
            print("PASS", test.__name__)
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
