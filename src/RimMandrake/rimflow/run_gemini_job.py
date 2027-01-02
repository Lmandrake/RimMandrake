#!/usr/bin/env python3
"""One whole Gemini job in a scratch clone of its own, sent by the Conductor directly (the owner's order of 2026-12-01:
work a whole item in Gemini, "as self-reliant as we dare"). Usage: run_gemini_job.py <job folder>.

The job folder holds prompt.md (may use {clone} and {job}) and item.txt (the ledger item). It may hold model.txt (a
gemini- or claude- model name listed by 'agy models'; default: gemini_lane.DEFAULT_MODEL). It receives clone.txt, round_<n>.answer.md, round_<n>.err.log,
rounds.jsonl, done.json and a patch.diff when there are worktree changes. The job itself writes progress.md, state.md and DONE.md.

A round is one fresh agy session (no --continue: a fresh session cannot pick up another conversation of this machine).
Each round reads state.md and progress.md first, so the work goes on from the files, not from a carried context.
The rounds end when DONE.md exists, or when a round added no line to progress.md. That second stop guards one danger:
a session that no longer moves the work would burn the Gemini allowance in a loop with nothing to show.
All rounds share the whole-job hang guard. The job publishes its own work."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from job_clone_return import WHOLE_JOB_HANG_S, finish_job, working_directory
import codex_lane as CL  # noqa: E402
import agy_transport as AT  # noqa: E402
import gemini_lane as GL  # noqa: E402

AGY = os.path.expanduser("~/.local/bin/agy")


def count_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        lines = ()
    return sum(bool(line.strip()) for line in lines)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _in_test():
    val = os.environ.get("RM_UNDER_SELFTEST")
    if val is not None and val.strip().lower() in ("", "0", "false", "no"):
        return False
    import test_process
    return test_process.under_test()


def _plan_answer(pool):
    """-> (account_plan OK | NO | COULD_NOT_LOOK, one line) for `pool`. Under tests without RM_ACCOUNT_PLAN_DIR,
    never reads the live machine's account plan."""
    if _in_test() and not os.environ.get("RM_ACCOUNT_PLAN_DIR"):
        return None, "test process: the live account plan is not read"
    import account_plan as AP
    try:
        return AP.meter_answer(pool)
    except Exception as exc:  # noqa: BLE001 - unreadable plan never blocks with a silent crash
        return AP.COULD_NOT_LOOK, "COULD NOT LOOK: %s: %s" % (type(exc).__name__, exc)


def run(job, *, canary=None, can_use=None):
    import account_plan as AP
    job = os.path.abspath(job)
    iid = read(os.path.join(job, "item.txt")).strip()
    modelf = os.path.join(job, "model.txt")
    model = read(modelf).strip() if os.path.exists(modelf) else GL.DEFAULT_MODEL
    if not GL.usable_model(model):
        raise ValueError("run_gemini_job: model.txt names %r; name a gemini- or claude- model listed by 'agy models', for example %s" % (model, GL.DEFAULT_MODEL))
    pool = GL.pool_of(model)
    if not os.path.exists(AGY):
        raise ValueError("run_gemini_job: no agy at %s" % AGY)
    rc_plan, plan_line = (can_use or _plan_answer)(pool)
    if rc_plan == AP.NO:
        state = "refused by account plan: %s" % plan_line
        result = {"rounds": last_round(job), "state": state, "model": model, "account": pool, "ok": False}
        Path(job, "done.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print("ENDED", state, "-")
        return result
    clonef = os.path.join(job, "clone.txt")
    fixed = working_directory(job)
    clone = fixed or (read(clonef).strip() if os.path.exists(clonef) else "")
    if not clone or not os.path.isdir(clone):
        if fixed:
            raise ValueError("run_gemini_job: cwd.txt names a missing directory")
        clone = CL.make_clone(iid, {}, fetch=True)
    result = {"state": "runner failed", "model": model, "account": pool}
    hook_token = None
    try:
        with open(clonef, "w", encoding="utf-8") as f:
            f.write(clone + "\n")
        import stop_hold
        hook_token = stop_hold.ensure_repo_hooks(clone, "agy")
        canary_res = (canary or (lambda c: stop_hold.start_canary("agy", c)))(clone)
        if not canary_res.get("ok"):
            why = str(canary_res.get("why") or "start canary failed")
            rnd, state = 0, "canary failed: " + why
            result = {"rounds": rnd, "state": state, "model": model, "account": pool,
                      "ok": False, "canary": canary_res}
        else:
            rnd, state = run_rounds(job, clone, model, can_use=can_use, checked_first=True)
            result = {"rounds": rnd, "state": state, "model": model, "account": pool, "ok": state.startswith("done")}
    finally:
        try:
            if hook_token is not None:
                import stop_hold
                stop_hold.cleanup_repo_hooks(hook_token)
        finally:
            finish_job(job, clone, result, borrowed=fixed is not None)
    print("ENDED", state, clone)
    return result


def main():
    try:
        sys.exit(0 if run(sys.argv[1])["ok"] else 1)
    except ValueError as exc:
        sys.exit(str(exc))


def last_round(job):
    numbers = []
    for path in Path(job).iterdir():
        match = re.fullmatch(r"round_(\d+)\.(?:answer\.md|err\.log)", path.name)
        if match:
            numbers.append(int(match[1]))
    log = Path(job, "rounds.jsonl")
    if log.exists():
        with log.open(encoding="utf-8") as f:
            numbers.extend(json.loads(line)["round"] for line in f if line.strip())
    return max(numbers, default=0)


def run_rounds(job, clone, model, *, can_use=None, checked_first=False):
    import account_plan as AP
    prompt = read(os.path.join(job, "prompt.md")).replace("{clone}", clone).replace("{job}", job)
    progress = os.path.join(job, "progress.md")
    done = os.path.join(job, "DONE.md")
    pool = GL.pool_of(model)
    rnd, state = last_round(job), "running"
    deadline = time.monotonic() + WHOLE_JOB_HANG_S
    first = True
    while True:
        if not (first and checked_first):
            rc_plan, plan_line = (can_use or _plan_answer)(pool)
            if rc_plan == AP.NO:
                return rnd, "refused by account plan: %s" % plan_line
        first = False
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return rnd, "timed out: whole-job hang guard"
        rnd += 1
        before = count_lines(progress)
        t0 = time.time()
        with open(os.path.join(job, "round_%d.answer.md" % rnd), "w", encoding="utf-8") as out, \
                open(os.path.join(job, "round_%d.err.log" % rnd), "w", encoding="utf-8") as err:
            try:
                rc = subprocess.run([AGY, "--print", AT.prompt_argument(prompt, job), "--model", model,
                                     "--dangerously-skip-permissions"],
                                    cwd=clone, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    timeout=remaining, env=AT.command_env()).returncode
            except subprocess.TimeoutExpired:
                return rnd, "timed out: whole-job hang guard"
        after = count_lines(progress)
        with open(os.path.join(job, "rounds.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"round": rnd, "rc": rc, "seconds": round(time.time() - t0), "model": model,
                                "account": GL.pool_of(model),
                                "progress_lines_before": before, "progress_lines_after": after,
                                "ended": time.strftime("%Y-%m-%d %H:%M:%S %Z")}) + "\n")
        if os.path.exists(done):
            state = "done: the job wrote DONE.md"
            break
        if after <= before:
            state = "stalled: round %d added no line to progress.md (agy rc %d); read round_%d.answer.md and .err.log" % (
                rnd, rc, rnd)
            break
    return rnd, state


if __name__ == "__main__":
    main()
