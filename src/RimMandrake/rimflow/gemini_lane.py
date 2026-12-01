#!/usr/bin/env python3
"""Gemini transport for the Archmagi Workshop lane."""
from pathlib import Path
import re
import subprocess

DEFAULT_MODEL = "gemini-4-neon-high"
POOL = "agy"


def account():
    return {"account": POOL, "hosts": ["Archmagi", "Work Desktop"], "left": None, "reset": None,
            "budget_basis": "one Claude Max account"}


def usable_model(model):
    return bool(isinstance(model, str) and re.fullmatch(r"gemini-[a-z0-9-]+", model)
                and "orchestrator" not in model)


def published_check(effect, clone):
    """Read an outcome from a clean clone whose HEAD is on main."""
    import codex_lane
    import time_budget

    for args in (("fetch", "--quiet", "origin", "main"),
                 ("merge-base", "--is-ancestor", "HEAD", "origin/main"),
                 ("status", "--porcelain", "--untracked-files=all")):
        result = subprocess.run(["git", *args], cwd=clone, check=False, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=time_budget.CALL_S)
        if result.returncode:
            return "could_not_look", result.stderr.strip() or "publication could not be verified"
        if args[0] == "status" and result.stdout:
            return "fails", "the reader clone still has uncommitted changes"
    return codex_lane.run_check(effect, clone)


def run(clone, prompt, model, job, effect, *, runner=subprocess.run, check=None):
    """Run one named Gemini model and keep the provider answer separate from the checked outcome."""
    import codex_lane

    record = dict(account=POOL, provider="gemini", model=model)
    if not usable_model(model):
        return dict(record, state="refused", why="name a gemini- model, for example " + DEFAULT_MODEL)
    argv = ["agy", "--print", prompt, "--model", model, "--dangerously-skip-permissions"]
    try:
        result = runner(argv, cwd=clone, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                        timeout=codex_lane.GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return dict(record, state="void", why=str(exc))
    answer = result.stdout or ""
    Path(job, "answer.md").write_text(answer, encoding="utf-8")
    if result.returncode:
        detail = (result.stderr or answer).strip()
        quota = bool(re.search(r"resource.exhausted|quota|rate.limit", detail, re.I))
        return dict(record, state="void", quota_refusal=quota,
                    why=detail or "agy exited %d" % result.returncode)
    if not effect:
        return dict(record, state="whole_returned", why="Gemini returned; this item names no outcome check")
    outcome, why = (check or published_check)(effect, clone)
    return dict(record, state="whole_returned", outcome=outcome, why=why)
