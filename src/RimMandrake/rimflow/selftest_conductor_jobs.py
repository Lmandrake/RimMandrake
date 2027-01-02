#!/usr/bin/env python3
"""Exercise both job entry points with fake providers and small, real Git repositories."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import run_codex_job as codex
import run_gemini_job as gemini

CODEX_RESULT = {"rc": 0, "summary": "Codex output. " * 300 + "End of result."}


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, stderr=subprocess.PIPE, text=True).strip()


@contextlib.contextmanager
def job_fixture():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        pool = base / "scratch"
        clone = pool / "BENCH" / f"cx-conductor-test-{base.name}"
        clone.parent.mkdir(parents=True)
        remote = base / "remote.git"
        git(base, "init", "--bare", "-b", "main", str(remote))
        git(base, "clone", str(remote), str(clone))
        git(clone, "config", "user.name", "Job test")
        git(clone, "config", "user.email", "job-test@example.invalid")
        (clone / "tracked").write_text("landed\n")
        git(clone, "add", "tracked")
        git(clone, "commit", "-m", "landed")
        git(clone, "push", "origin", "main")
        job = base / "jobs/example"
        job.mkdir(parents=True)
        (job / "item.txt").write_text("CONDUCTOR_JOB_TEST")
        (job / "prompt.md").write_text("Job {job} in {clone}.")
        (job / "DONE.md").touch()
        bin_dir = base / "bin"
        bin_dir.mkdir()
        systemctl = bin_dir / "systemctl"
        systemctl.write_text('#!/bin/sh\nprintf "%s" "$TEST_JOB_UNITS"\n')
        systemctl.chmod(0o755)
        with patch.dict(os.environ, {"RM_SCRATCH_ROOT": str(pool), "RM_RUNS_ROOT": str(base / "runs"),
                                     "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"], "TEST_JOB_UNITS": "", "SCRATCH_REAP_SCAN": str(base),
                                     "RM_UNDER_SELFTEST": "1", "RM_ACCOUNT_PLAN_DIR": ""}):
            yield job, clone, remote


def run_job(runner, job, clone, *, own_unit=False, exit_code=0):
    expected = f"Job {job} in {clone}."

    def fake_codex(cwd, prompt, *paths, **kwargs):
        assert cwd == str(clone) and prompt == expected + codex.RULES.replace("{clone}", str(clone))
        return CODEX_RESULT

    def fake_agy(argv, cwd, **kwargs):
        assert cwd == str(clone)
        assert argv == [sys.executable, "--print", expected, "--model", gemini.GL.DEFAULT_MODEL,
                        "--dangerously-skip-permissions"]
        assert kwargs.get("timeout"), "the Gemini round needs the lane's hang guard"
        return SimpleNamespace(returncode=0)

    read_text = Path.read_text

    def fake_cgroup(path, *args, **kwargs):
        if path == Path("/proc/self/cgroup"):
            provider = "codex" if runner is codex else "gemini"
            return f"0::/user.slice/rm-{provider}-job-{job.name}.service\n"
        return read_text(path, *args, **kwargs)

    with patch.object(sys, "argv", [runner.__file__, str(job)]), \
            patch.object(runner.CL, "make_clone", return_value=str(clone)) as make_clone, \
            patch.object(codex.CL, "run_codex", fake_codex), patch.object(gemini, "AGY", sys.executable), \
            patch.object(gemini, "subprocess", SimpleNamespace(run=fake_agy, DEVNULL=subprocess.DEVNULL)), \
            (patch.object(Path, "read_text", fake_cgroup) if own_unit else contextlib.nullcontext()), \
            contextlib.redirect_stdout(io.StringIO()):
        try:
            runner.main()
        except SystemExit as exc:
            assert exc.code == exit_code, exc.code
        if (job / "cwd.txt").exists():
            make_clone.assert_not_called()
        elif make_clone.called:
            assert make_clone.call_args.kwargs.get("fetch") is True, "a new whole-job clone needs current origin"
    return json.loads((job / "done.json").read_text())


def t_an_owned_clone_returns_with_its_work_saved():
    for runner in (codex, gemini):
        with job_fixture() as (job, clone, _):
            provider = "codex" if runner is codex else "gemini"
            units = f"rm-{provider}-job-{job.name}.service loaded active running own job\n"
            with patch.dict(os.environ, TEST_JOB_UNITS=units):
                receipt = run_job(runner, job, clone, own_unit=True)
            assert not clone.exists(), receipt
            assert receipt["clone_return"] == {"status": "freed"}, receipt
            if runner is codex:
                assert receipt["run"] == repr(CODEX_RESULT), "done.json lost the end of the Codex result"
        with job_fixture() as (job, clone, remote):
            (clone / "tracked").write_text("committed locally\n")
            git(clone, "commit", "-am", "local")
            commit = git(clone, "rev-parse", "HEAD")
            (clone / "tracked").write_text("staged only\n")
            git(clone, "add", "tracked")
            (clone / "tracked").unlink()
            binary = b"\x00\x01untracked"
            (clone / "new").write_bytes(binary)
            (clone / ".git/info/exclude").write_text("ignored.bin\n")
            ignored = b"\x00work ignored by git"
            (clone / "ignored.bin").write_bytes(ignored)
            assert git(clone, "check-ignore", "ignored.bin") == "ignored.bin"
            returned = run_job(runner, job, clone)["clone_return"]
            assert returned["status"] == "freed" and not clone.exists(), returned
            bundle = Path(returned["bundle"])
            assert "staged only" in (bundle / "index.patch").read_text()
            with tarfile.open(bundle / "ignored.tar") as archive:
                assert archive.extractfile("ignored.bin").read() == ignored
            recovered = remote.parent / "recovered"
            git(remote.parent, "clone", str(remote), str(recovered))
            git(recovered, "fetch", str(bundle / "commits.bundle"), "HEAD")
            assert git(recovered, "rev-parse", "FETCH_HEAD") == commit
            git(recovered, "checkout", "--detach", commit)
            assert Path(returned["patch"]) == job / "patch.diff"
            git(recovered, "apply", returned["patch"])
            assert (recovered / "new").read_bytes() == binary and not (recovered / "tracked").exists()
    with job_fixture() as (job, clone, _):
        (job / "DONE.md").unlink()
        (clone / "tracked").write_text("on a topic branch\n")
        git(clone, "commit", "-am", "topic")
        git(clone, "push", "origin", "HEAD:refs/heads/topic")
        commit = git(clone, "rev-parse", "HEAD")
        receipt = run_job(gemini, job, clone, exit_code=1)
        assert receipt["state"].startswith("stalled:") and not clone.exists(), receipt
        bundle = Path(receipt["clone_return"]["bundle"], "commits.bundle")
        assert commit in git(bundle.parent, "bundle", "list-heads", str(bundle), "HEAD")
    with job_fixture() as (job, clone, _):
        (job / "progress.md").mkdir()
        try:
            run_job(gemini, job, clone)
        except IsADirectoryError:
            receipt = json.loads((job / "done.json").read_text())
            assert receipt["state"] == "runner failed" and not clone.exists(), receipt
        else:
            raise AssertionError("an unreadable progress file was reported as empty")


def t_job_end_return_survives_hook_cleanup_failure():
    import stop_hold
    for runner in (codex, gemini):
        with job_fixture() as (job, clone, _):
            with patch.object(stop_hold, "cleanup_repo_hooks", side_effect=OSError("hook cleanup failed")):
                try:
                    run_job(runner, job, clone)
                except OSError as exc:
                    assert str(exc) == "hook cleanup failed", exc
                else:
                    raise AssertionError("the cleanup error was lost")
            assert not clone.exists(), "fully pushed clone survived job end after hook cleanup failed"
            receipt = json.loads((job / "done.json").read_text())
            assert receipt["clone_return"]["status"] == "freed", receipt
            assert receipt["clone_return"].get("bundle"), "remaining hook files need preservation"


def t_an_object_lender_stays_for_its_borrower():
    import job_clone_return as J
    import scratch_reap
    with job_fixture() as (job, clone, _):
        borrower = job.parent.parent / "replay"
        git(job.parent, "clone", "--shared", str(clone), str(borrower))
        before = git(borrower, "show", "HEAD:tracked")
        returned = run_job(codex, job, clone)["clone_return"]
        assert returned["status"] == "kept" and clone.is_dir(), returned
        assert str(borrower) in returned["reason"], returned
        assert git(borrower, "show", "HEAD:tracked") == before
        # Repointing a borrower to an independent remote releases the lender.
        (borrower / ".git/objects/info/alternates").write_text(str(job.parent.parent / "remote.git/objects") + "\n")
        with patch.object(scratch_reap, "Borrows") as scan:
            scan.return_value.hold = ["borrower map unreadable"]
            scan.return_value.of.return_value = []
            returned = J.return_clone(str(clone), job)
        assert returned["status"] == "kept" and clone.is_dir(), returned
        assert "borrower map unreadable" in returned["reason"], returned
        returned = run_job(codex, job, clone)["clone_return"]
        assert returned["status"] == "freed" and not clone.exists(), returned
        assert git(borrower, "show", "HEAD:tracked") == before


def t_a_clone_stays_when_return_is_unsafe():
    with job_fixture() as (job, clone, remote):
        for marker in ("rebase-merge", "CHERRY_PICK_HEAD", "MERGE_HEAD"):
            operation = clone / ".git" / marker
            operation.touch()
            returned = run_job(codex, job, clone)["clone_return"]
            assert returned["status"] == "kept" and marker in returned["reason"] and clone.is_dir(), returned
            operation.unlink()
        for cwd, args in ((clone, []), (remote.parent, [str(clone)])):
            with subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()", *args],
                                  cwd=cwd, stdin=subprocess.PIPE) as process:
                returned = run_job(codex, job, clone)["clone_return"]
                assert returned["status"] == "kept" and str(process.pid) in returned["reason"] and clone.is_dir(), returned
        other = job.parent / "another_gemini"
        other.mkdir()
        (other / "clone.txt").write_text(str(clone))
        units = f"rm-gemini-job-another.service loaded active running [systemd-run] python3 run_gemini_job.py {other}\n"
        with patch.dict(os.environ, TEST_JOB_UNITS=units):
            returned = run_job(codex, job, clone)["clone_return"]
            assert returned["status"] == "kept" and "rm-gemini-job-another.service" in returned["reason"], returned
        broken = remote.with_name("missing.git")
        git(clone, "remote", "set-url", "origin", str(broken))
        returned = run_job(codex, job, clone)["clone_return"]
        assert returned["status"] == "kept" and "fetch" in returned["reason"] and clone.is_dir(), returned


def t_a_job_that_starts_during_preservation_keeps_the_clone():
    import job_clone_return as J

    with job_fixture() as (job, clone, _):
        (clone / "tracked").write_text("unpublished work\n")
        other = job.parent / "late"
        other.mkdir()
        (other / "cwd.txt").write_text(str(clone))
        unit = "rm-gemini-job-late.service"
        save_patch = J.save_patch

        def save_then_start_job(*args):
            save_patch(*args)
            os.environ["TEST_JOB_UNITS"] = f"{unit} loaded active running late job\n"

        with patch.object(J, "save_patch", side_effect=save_then_start_job):
            returned = run_job(codex, job, clone)["clone_return"]
        assert returned["status"] == "kept" and unit in returned["reason"] and clone.is_dir(), returned
        assert Path(returned["patch"]).is_file(), returned


def t_codex_substitutes_paths_literally():
    with job_fixture() as (job, clone, _):
        literal = clone.with_name("work-{job}")
        clone.rename(literal)
        (job / "cwd.txt").write_text(str(literal))
        run_job(codex, job, literal)


def t_a_borrowed_directory_stays():
    for runner in (codex, gemini):
        with job_fixture() as (job, clone, _):
            (job / "cwd.txt").write_text(str(clone))
            returned = run_job(runner, job, clone)["clone_return"]
            assert returned["status"] == "borrowed" and clone.is_dir(), returned


def t_whole_jobs_get_the_hang_guard():
    longest_observed_job = (5 * 60 + 55) * 60  # Gemini report_cards, Dec 1
    with job_fixture() as (job, clone, _):
        (job / "whole.txt").touch()
        (job / "cwd.txt").write_text(str(clone))
        from agent_runner import run
        with patch.object(sys, "argv", [codex.__file__, str(job)]), \
                patch("agent_runner.run", autospec=True, return_value=CODEX_RESULT) as provider, \
                contextlib.redirect_stdout(io.StringIO()):
            codex.main()
        timeout = provider.call_args.kwargs.get("timeout", run.__kwdefaults__["timeout"])
        assert timeout >= 10 * longest_observed_job, ("Codex got the short lane deadline", timeout)

    with job_fixture() as (job, clone, _):
        (job / "DONE.md").unlink()
        limits = []

        def advance(*args, timeout, **kwargs):
            limits.append(timeout)
            (job / "progress.md").write_text("A finished unit.\n")
            return SimpleNamespace(returncode=0)

        # Time between rounds can use up the remaining job budget.
        clock = iter((0, 0, 60 * 60 * 60))
        with patch.object(gemini.time, "monotonic", side_effect=lambda: next(clock)), \
                patch.object(gemini.subprocess, "run", advance):
            _, state = gemini.run_rounds(str(job), str(clone), gemini.GL.DEFAULT_MODEL)
        assert len(limits) == 1 and limits[0] >= 10 * longest_observed_job, limits
        assert "hang guard" in state, state


def t_whole_job_clones_fetch_current_source():
    with tempfile.TemporaryDirectory() as path:
        with patch.object(codex.CL.subprocess, "run", return_value=SimpleNamespace(
                returncode=0, stdout=path + "\n", stderr="")) as clone:
            assert codex.CL.make_clone("CONDUCTOR_JOB_TEST", {}, fetch=True) == path
            assert "--slim" in clone.call_args.args[0] and "--fetch" in clone.call_args.args[0]


def t_codex_entry_point_passes_the_named_sandbox():
    with job_fixture() as (job, clone, _):
        (job / "cwd.txt").write_text(str(clone))
        (job / "sandbox.txt").write_text("danger-full-access\n")
        with patch.object(codex.CL, "run_codex", return_value=CODEX_RESULT) as provider, \
                patch.object(sys, "argv", [codex.__file__, str(job)]), contextlib.redirect_stdout(io.StringIO()):
            codex.main()
        assert provider.call_args.kwargs["sandbox"] == "danger-full-access", provider.call_args


def t_gemini_continues_after_progress():
    with job_fixture() as (job, clone, _):
        (job / "cwd.txt").write_text(str(clone))
        (job / "DONE.md").unlink()

        def advance(*args, **kwargs):
            if (job / "progress.md").exists():
                (job / "DONE.md").touch()
            else:
                (job / "progress.md").write_text("First unit done.\n")
            return SimpleNamespace(returncode=0)

        with patch.object(gemini, "AGY", sys.executable), patch.object(gemini.subprocess, "run", advance):
            result = gemini.run(str(job))
        assert result["ok"] and result["rounds"] == 2, result
        assert (job / "round_2.answer.md").is_file(), result


def t_a_resumed_gemini_job_preserves_earlier_rounds():
    with job_fixture() as (job, clone, _):
        (job / "clone.txt").write_text(str(clone))
        (job / "round_1.answer.md").write_text("previous answer")
        (job / "round_1.err.log").write_text("previous stderr")
        (job / "rounds.jsonl").write_text('{"round": 1}\n')
        receipt = run_job(gemini, job, clone)
        assert (job / "round_1.answer.md").read_text() == "previous answer"
        assert (job / "round_1.err.log").read_text() == "previous stderr"
        assert (job / "round_2.answer.md").is_file(), receipt
        rounds = [json.loads(line)["round"] for line in (job / "rounds.jsonl").read_text().splitlines()]
        assert rounds == [1, 2], rounds


def t_an_active_job_in_another_root_keeps_its_assigned_clone():
    with job_fixture() as (job, clone, _):
        other = job.parent.parent / "other jobs" / "pending"
        other.mkdir(parents=True)
        (other / "cwd.txt").write_text(str(clone))
        unit = "rm-gemini-job-pending.service"
        units = f'{unit} loaded active running [systemd-run] python3 run_gemini_job.py "{other}"\n'
        with patch.dict(os.environ, TEST_JOB_UNITS=units):
            returned = run_job(codex, job, clone)["clone_return"]
        assert returned["status"] == "kept" and unit in returned["reason"] and clone.is_dir(), returned


def t_gemini_model_txt_admits_listed_claude_and_refuses_unknown():
    with job_fixture() as (job, clone, _):
        (job / "cwd.txt").write_text(str(clone))
        (job / "model.txt").write_text("claude-opus-5-5-high\n")
        seen = []

        def fake_agy(argv, cwd, **kwargs):
            seen.append(argv)
            return SimpleNamespace(returncode=0)

        with patch.object(gemini, "AGY", sys.executable), \
                patch.object(gemini.subprocess, "run", fake_agy), \
                contextlib.redirect_stdout(io.StringIO()):
            result = gemini.run(str(job))
        assert result["ok"] and result["model"] == "claude-opus-5-5-high", result
        assert result["account"] == gemini.GL.CLAUDE_POOL, result
        assert seen and seen[0][seen[0].index("--model") + 1] == "claude-opus-5-5-high"
        rounds = [json.loads(line) for line in (job / "rounds.jsonl").read_text().splitlines()]
        assert rounds[0]["account"] == gemini.GL.CLAUDE_POOL, rounds

        for bad in ("claude-opus", "gemini-pro-orchestrator", "unknown-model"):
            (job / "model.txt").write_text(bad + "\n")
            try:
                gemini.run(str(job))
            except ValueError:
                pass
            else:
                raise AssertionError(f"model.txt admitted {bad!r}")


def t_gemini_jobs_obey_the_account_plan():
    import account_plan as AP
    plan = AP.first_plan()
    plan["accounts"]["agy"] = {"kind": "meter"}
    plan["steps"].append({"name": "agy", "use": "agy", "leave": 90})
    now = 1_798_348_200.0
    below = AP.reading({"source": "MEASURED", "week_pct_left": 74.0, "week_resets_at": AP.iso(now + 6 * 86400)}, now)
    above = AP.reading({"source": "MEASURED", "week_pct_left": 95.0, "week_resets_at": AP.iso(now + 6 * 86400)}, now)
    dropped = AP.reading({"source": "MEASURED", "week_pct_left": 88.0, "week_resets_at": AP.iso(now + 6 * 86400)}, now)
    blind = AP.reading(None, now)

    with job_fixture() as (job, clone, _):
        (job / "DONE.md").unlink()
        seen = []

        def fake_agy(argv, cwd, **kwargs):
            seen.append(argv)
            with (job / "progress.md").open("a", encoding="utf-8") as f:
                f.write(f"round {len(seen)}\n")
            if len(seen) >= 2:
                (job / "DONE.md").write_text("done\n")
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory(prefix="acct-plan-") as pdir, \
                patch.dict(os.environ, {"RM_ACCOUNT_PLAN_DIR": pdir}), \
                patch.object(AP, "load_plan", return_value=(plan, "")), \
                patch.object(AP, "stop_answer", return_value=None), \
                patch.object(AP, "clock", return_value=now), \
                patch.object(gemini, "AGY", sys.executable), \
                patch.object(gemini.subprocess, "run", fake_agy), \
                contextlib.redirect_stdout(io.StringIO()):
            # Case 1: below the 90% hold line before round 1 -> refuses before making a clone or launching agy.
            with patch.object(AP, "agy_reading", return_value=below), \
                    patch.object(gemini.CL, "make_clone") as make_clone:
                res = gemini.run(str(job))
            assert not res["ok"] and res["rounds"] == 0 and not seen and make_clone.call_count == 0, (res, seen, make_clone.call_count)
            assert "refused by account plan" in res["state"] and "74%" in res["state"] and "90%" in res["state"], res
            assert json.loads((job / "done.json").read_text())["ok"] is False

            # Case 2: above line on round 1, drops below line before round 2 -> stops after round 1.
            (job / "cwd.txt").write_text(str(clone))
            with patch.object(AP, "agy_reading", side_effect=[above, dropped]):
                res2 = gemini.run(str(job))
            assert not res2["ok"] and res2["rounds"] == 1 and len(seen) == 1, (res2, len(seen))
            assert "refused by account plan" in res2["state"] and "88%" in res2["state"], res2

            # Case 3: unreadable reading (COULD_NOT_LOOK) and exceptions in meter_answer do not block.
            (job / "DONE.md").write_text("done\n")
            seen.clear()
            with patch.object(AP, "agy_reading", return_value=blind):
                res3 = gemini.run(str(job))
            assert res3["ok"] and len(seen) == 1, (res3, len(seen))
            seen.clear()
            with patch.object(AP, "meter_answer", side_effect=RuntimeError("boom")):
                res4 = gemini.run(str(job))
            assert res4["ok"] and len(seen) == 1, (res4, len(seen))

            # Case 4: claude-* model routes its pool (GL.CLAUDE_POOL), not hardcoded "agy", before cloning and before round 2+.
            (job / "model.txt").write_text("claude-opus-5-5-high\n")
            asked_pools = []

            def spy_meter(pool):
                asked_pools.append(pool)
                return AP.NO, f"NO: {pool} held"

            seen.clear()
            with patch.object(AP, "meter_answer", side_effect=spy_meter):
                res5 = gemini.run(str(job))
            assert not res5["ok"] and not seen and asked_pools == [gemini.GL.CLAUDE_POOL], (res5, seen, asked_pools)

            (job / "DONE.md").unlink()
            asked_pools.clear()
            seen.clear()

            def spy_meter_round2(pool):
                asked_pools.append(pool)
                if len(asked_pools) == 1 or pool != gemini.GL.CLAUDE_POOL:
                    return AP.OK, f"OK: {pool} open"
                return AP.NO, f"NO: {pool} held"

            with patch.object(AP, "meter_answer", side_effect=spy_meter_round2):
                res5b = gemini.run(str(job))
            assert not res5b["ok"] and len(seen) == 1, (res5b, len(seen))
            assert asked_pools == [gemini.GL.CLAUDE_POOL, gemini.GL.CLAUDE_POOL], asked_pools
            assert "refused by account plan" in res5b["state"] and gemini.GL.CLAUDE_POOL in res5b["state"], res5b

        # Case 5: test isolation skips live account plan when RM_ACCOUNT_PLAN_DIR is unset; RM_UNDER_SELFTEST=0 does not.
        (job / "model.txt").unlink()
        (job / "DONE.md").write_text("done\n")
        seen.clear()
        with patch.object(AP, "meter_answer") as meter_spy, \
                patch.object(gemini, "AGY", sys.executable), \
                patch.object(gemini.subprocess, "run", fake_agy), \
                contextlib.redirect_stdout(io.StringIO()):
            res6 = gemini.run(str(job))
        assert res6["ok"] and meter_spy.call_count == 0, (res6, meter_spy.call_count)
        with patch.dict(os.environ, {"RM_UNDER_SELFTEST": "0", "RM_ACCOUNT_PLAN_DIR": ""}), \
                patch.object(AP, "meter_answer", return_value=(AP.NO, "NO: held")) as meter_spy2, \
                patch.object(gemini, "AGY", sys.executable), \
                patch.object(gemini.subprocess, "run", fake_agy), \
                contextlib.redirect_stdout(io.StringIO()):
            res7 = gemini.run(str(job))
        assert not res7["ok"] and meter_spy2.call_count == 1, (res7, meter_spy2.call_count)


def _ended_git(cwd, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                   capture_output=True, stdin=subprocess.DEVNULL)


def main():
    for test in (t_an_owned_clone_returns_with_its_work_saved, t_a_clone_stays_when_return_is_unsafe,
                 t_job_end_return_survives_hook_cleanup_failure, t_an_object_lender_stays_for_its_borrower,
                 t_a_job_that_starts_during_preservation_keeps_the_clone,
                 t_codex_substitutes_paths_literally, t_a_borrowed_directory_stays, t_whole_jobs_get_the_hang_guard,
                 t_whole_job_clones_fetch_current_source, t_codex_entry_point_passes_the_named_sandbox,
                 t_gemini_continues_after_progress, t_a_resumed_gemini_job_preserves_earlier_rounds,
                 t_an_active_job_in_another_root_keeps_its_assigned_clone,
                 t_gemini_model_txt_admits_listed_claude_and_refuses_unknown,
                 t_gemini_jobs_obey_the_account_plan):
        test()
        print("PASS", test.__name__)


if __name__ == "__main__":
    main()
