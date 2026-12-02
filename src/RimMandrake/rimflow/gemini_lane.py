#!/usr/bin/env python3
"""Gemini transport for the Archmagi Workshop lane."""
import json
from pathlib import Path
import re
import subprocess
import time

DEFAULT_MODEL = "gemini-4-neon-high"
POOL = "agy"
WORK_DESKTOP = "Work Desktop"
WORKER = Path("infrastructure/agents/gemini_worker")


def account():
    return {"account": POOL, "hosts": ["Archmagi", WORK_DESKTOP], "left": None, "reset": None,
            "budget_basis": "one Claude Max account"}


def usable_model(model):
    return bool(isinstance(model, str) and re.fullmatch(r"gemini-[a-z0-9-]+", model)
                and "orchestrator" not in model)


def desktop_room(root, now=None):
    from account_plan import NOTICE_FRESH_S

    now = time.time() if now is None else now
    try:
        room = json.loads((Path(root) / WORKER / "whole_job_room.json").read_text())
    except (OSError, ValueError) as exc:
        return {"why": f"worker has not confirmed whole-job pickup ({exc})"}
    if not isinstance(room, dict):
        return {"why": "the Work Desktop whole-job reading is not an object"}
    at = room.get("at")
    if type(at) not in (int, float) or not 0 <= now - at <= NOTICE_FRESH_S:
        return {"why": "the Work Desktop whole-job reading is stale"}
    if room.get("protocol") != 1 or room.get("ready") is not True:
        return {"why": room.get("why") or "the Work Desktop worker cannot take a whole job"}
    return {"load": room.get("load"), "cores": room.get("cores"), "why": None}


def desktop_job(attempt):
    from codex_host import valid_attempt

    if not valid_attempt(attempt):
        raise ValueError("invalid Work Desktop attempt")
    return WORKER / "jobs" / attempt


def desktop_send(_host, packet):
    import list_dispatch as LD
    from whole_jobs import job_prompt, room_refusal, unit_of

    root = Path(LD.REPO)
    why = room_refusal(LD.load_cfg(), desktop_room(root))
    if why:
        return 75, why, None
    folder = desktop_job(packet["attempt"])
    (root / folder).mkdir(parents=True, exist_ok=True)
    files = {"item.txt": packet["item"] + "\n", "prompt.md": job_prompt(packet, desktop=True),
             "request.json": json.dumps(packet, indent=2) + "\n"}
    for name, content in files.items():
        path = root / folder / name
        with path.open("x", encoding="utf-8") as out:
            out.write(content)
    answer = subprocess.run(["./publish", "-m", f"Route {packet['item']} to Work Desktop",
                             *(str(folder / name) for name in files)], cwd=root, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=LD.LAUNCH_TIMEOUT_S)
    if answer.returncode:
        return answer.returncode, (answer.stderr or answer.stdout).strip(), None
    return 0, "the job folder reached the worker's queue", unit_of(packet)


def desktop_read(_host, attempt):
    from codex_host import SSH_READ_S
    import list_dispatch as LD

    folder = desktop_job(attempt)
    git = lambda *args: subprocess.run(["git", *args], cwd=LD.REPO, stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, timeout=SSH_READ_S)
    try:
        fetched = git("fetch", "--quiet", "origin", "main")
        if fetched.returncode:
            raise OSError(fetched.stderr.strip() or "the worker's repository could not be fetched")
        read = git("show", f"origin/main:{folder}/receipt.json")
        if read.returncode:
            raise OSError(read.stderr.strip() or f"{folder}/receipt.json is not published")
        row = json.loads(read.stdout)
        if not isinstance(row, dict) or row.get("attempt") != attempt or row.get("state") not in (
                "running", "done", "void", "stalled", "error", "killed", "hang guard"):
            raise ValueError("the worker receipt does not identify this attempt and its state")
        if row["state"] == "running":
            return {"alive": True, "started_at": row.get("started_at")}
        return {"alive": False, "result": {"state": "whole_returned" if row["state"] == "done" else "void",
                                           "outcome": row["state"], "why": row.get("why"),
                                           "result_path": str(folder / "DONE.md")},
                "finished_at": row.get("ended_at")}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return {"alive": None, "why": f"COULD NOT LOOK: {WORK_DESKTOP} receipt: {exc}"}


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
