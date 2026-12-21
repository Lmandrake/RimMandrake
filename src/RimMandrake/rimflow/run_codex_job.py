#!/usr/bin/env python3
"""One whole Codex job in a scratch clone of its own, sent by the Conductor directly (his order of 2026-12-01: "For
CODEX, BURN BABY BURN!"). Usage: run_codex_job.py <job folder>. The job folder holds prompt.md (may use {clone}) and
item.txt (the ledger item). It may hold sandbox.txt (codex_lane.SANDBOXES). It receives clone.txt, result.json, events.jsonl, spend.json, done.json and a patch.diff when there are worktree changes.
Uses the Codex lane's clone and transport. In whole mode the agent publishes its own work."""
import os
import re
import sys

import fulltext
from job_clone_return import WHOLE_JOB_HANG_S, finish_job, working_directory

import codex_lane as CL  # noqa: E402

RULES = """

Rules of this run: you are Codex; your working folder is {clone}. Never run
./publish, git commit, git push or any rimflow / cli.py command, and never write infrastructure/state/ledger/. Work only
inside this clone. End with a short plain summary in ten lines or fewer: what you wrote, where, and what you could not
read.
"""

RULES_WHOLE = """

Rules of this run: you are Codex, and this whole work item is yours (the owner's order of 2026-12-01: "Please route
entire work items to Codex whenever possible, including its own harness & orchestration. ... Stop orchestrating and let
CODEX orchestrate itself."). Your working folder is {clone}. Read CLAUDE.md of the repo first; its rules bind you.
- Plan the item, build it test first, run its tests, and LAND each finished unit yourself: ./publish -m "<subject>"
  <explicit paths> in your clone (it prints PUBLISHED <sha>). Never push --force, stash, merge, or rebase. A refusal that
  names a fault of form: repair it and publish again. A real conflict or a red behaviour test: fix the cause.
- You may use rimflow (python3 src/RimMandrake/rimflow/cli.py note|close --sha|file) for THIS item and for a fault you
  find, and new_machinery_review.py / fresh_reader.py file for what you land.
- You may start more Codex runs yourself (codex exec) for parts that run in parallel, and ask Gemini for a blind read
  with: agy --print "<prompt>" --dangerously-skip-permissions. Give a blind reader the files, never your verdict.
  Before each Codex run you start, run ./acct can-use codex in your clone, and start none while it answers NO (Codex is
  at its leave line). The runs you start live in this job's unit; at the line the pipeline freezes the unit with them.
- Never start a Claude run: no claude, no detached_helper.py launch, no rimflow spawn. Never tell the Conductor to do a
  step that you can do.
- The owner's acts, his holds and ./pipe stops bind you. Never put a game in fullscreen or focus.
- After each landed unit, append one line to {job}/progress.md: the local time from `date`, what landed, its sha.
- End with a short plain summary, ten lines or fewer: what landed (shas), what is left and why, what you could not read.
"""


def run(job, *, canary=None):
    job = os.path.abspath(job)
    with open(os.path.join(job, "item.txt"), encoding="utf-8") as f:
        iid = f.read().strip()
    fixed = working_directory(job)
    clone = fixed or CL.make_clone(iid, {}, fetch=True)
    result = {"state": "runner failed"}
    hook_token = None
    try:
        with open(os.path.join(job, "clone.txt"), "w", encoding="utf-8") as f:
            f.write(clone + "\n")
        import stop_hold
        hook_token = stop_hold.ensure_repo_hooks(clone, "codex")
        canary_res = (canary or (lambda c: stop_hold.start_canary("codex", c)))(clone)
        if not canary_res.get("ok"):
            why = str(canary_res.get("why") or "start canary failed")
            result = {"run": "canary failed: " + why, "state": "canary failed: " + why,
                      "ok": False, "canary": canary_res}
        else:
            rules = RULES_WHOLE if os.path.exists(os.path.join(job, "whole.txt")) else RULES
            with open(os.path.join(job, "prompt.md"), encoding="utf-8") as f:
                paths = {"{clone}": clone, "{job}": job}
                prompt = re.sub(r"\{(?:clone|job)\}", lambda match: paths[match[0]], f.read() + rules)
            sb = CL.job_sandbox(job)
            named = {}
            for name in ("model", "effort", "kind"):    # a climb's step names them (whole_jobs.run writes the files)
                if os.path.exists(os.path.join(job, name + ".txt")):
                    with open(os.path.join(job, name + ".txt"), encoding="utf-8") as f:
                        text = f.read().strip()
                    if text:
                        named[name] = text
            r = CL.run_codex(clone, prompt, os.path.join(job, "result.json"), os.path.join(job, "events.jsonl"),
                             os.path.join(job, "spend.json"), sandbox=sb, timeout=WHOLE_JOB_HANG_S, **named)
            result = {"run": repr(r), "ok": not r.get("is_error")}
    finally:
        try:
            if hook_token is not None:
                import stop_hold
                stop_hold.cleanup_repo_hooks(hook_token)
        finally:
            finish_job(job, clone, result, borrowed=fixed is not None)
    print("DONE", clone, fulltext.clip(result["run"], 600, os.path.join(job, "done.json")))
    return result


def main():
    run(sys.argv[1])


if __name__ == "__main__":
    main()
