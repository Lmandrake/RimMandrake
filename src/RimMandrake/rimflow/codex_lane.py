"""codex_lane.py: the clone, the sandbox and the transport of one whole Codex or Gemini job (run_codex_job.py,
run_gemini_job.py), sent by hand by the Conductor. No step of its own starts work. Page:
design/specs/2026-12-01-conductor-jobs/boundary.md."""
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Hang guard for the scratch clone and the diff (a git call on a 4 GB tree under load).
GIT_TIMEOUT_S = 1800  # budget: class=call


def _one(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def clone_name(iid, job, now=None):
    """-> the `cx-` scratch clone name of one job: the ticket id's first 30 characters, a short hash of the whole id and
    its job, and the second. The hash keeps apart two sends of one tick whose ids share the first 30 characters (the
    outside-review reads of 2026-12-08 shared one name and all but one ended void at each tick)."""
    import hashlib
    tag = hashlib.sha1(("%s|%s" % (iid, job)).encode("utf-8")).hexdigest()[:8]
    return "cx-%s-%s-%d" % (re.sub(r"[^a-z0-9]+", "-", iid.lower())[:30].strip("-"), tag,
                            int(time.time() if now is None else now))


def make_clone(iid, job, *, fetch=False):
    name = clone_name(iid, job)
    argv = [sys.executable, os.path.join(UTILS, "scratch_clone.py"), "clone", "codex lane " + iid,
            "--name", name, "--slim"]
    if fetch:
        argv.append("--fetch")
    r = subprocess.run(argv, capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                       stdin=subprocess.DEVNULL, cwd=REPO, env=dict(os.environ, RM_SEAT=os.environ.get("RM_SEAT") or "BENCH"))
    path = (r.stdout or "").strip().splitlines()[-1:] if r.returncode == 0 else []
    if not path or not os.path.isdir(path[0]):
        raise RuntimeError("scratch_clone.py clone exit %s: %s" % (r.returncode, _one(r.stderr or r.stdout, 300)))
    return path[0]


SANDBOXES = ("read-only", "workspace-write", "danger-full-access")


def job_sandbox(job_dir):
    """-> the sandbox that a job folder names in sandbox.txt, or None when it names none. A Conductor's Codex job that
    must drive the GPU names danger-full-access: workspace-write hides /dev/dxg. An unknown name raises ValueError."""
    p = os.path.join(job_dir, "sandbox.txt")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        name = f.read().strip()
    if name not in SANDBOXES:
        raise ValueError("%s names sandbox %r; it takes one of %s" % (p, name, ", ".join(SANDBOXES)))
    return name


def run_codex(cwd, prompt, result, events, spend, sandbox=None, **options):
    import agent_runner as AR
    effort = options.pop("effort", None) or "high"      # a climb's step names its effort (effort.py)
    # the job's kind rides in $RM_CODEX_KIND (work() sets it): a Codex stop that spares art only reads it in AR.quota_gate
    return AR.run(cwd, prompt, result, events, spend, sandbox=sandbox or "workspace-write", effort=effort, **options)
