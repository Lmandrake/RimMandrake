#!/usr/bin/env python3
"""selftest_cut_fetch.py - LIVE_RESTORE_DISPATCHER_4D3A102C. Page: design/specs/2026-12-06-cut-fetch-kills-its-group/boundary.md.

The Designer role clone (~/rm/roles/Designer on Archmagi) fell 4 days behind origin. Each beat, role_launch.judge_sync
(timeout 45 s) and level_idle_clone's ./sync (seat_sync, 300 s per git call) fetched it; the fetch never finished, the
timeout killed `git fetch` only, and its index-pack lived on in rm-metronome.service's 1 GB cgroup. The Dispatcher tick
starved (last_ok_tick 00:00:55Z to 00:34Z on 2026-12-06). Each test plants a fetch whose transport starts a
grandchild that never answers, so a kill of the direct child alone leaves a live process behind.

    python3 src/RimMandrake/rimflow/selftest_cut_fetch.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import role_launch as RL  # noqa: E402
import seat_sync as S  # noqa: E402

FAILS = []
JUDGE_SCENE = []   # (asked, repo) of the one staged timed-out judge fetch


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:600],)))
    if not ok:
        FAILS.append(name)


def git(*a, cwd=None):
    subprocess.run(["git"] + list(a), cwd=cwd, check=True, capture_output=True, text=True)


def slow_clone(tmp):
    """-> (clone, pid file): a clone whose `git fetch origin` starts a grandchild (sleep 300) and never answers."""
    repo, far = os.path.join(tmp, "cutclone"), os.path.join(tmp, "cutorigin")
    git("init", "-q", "--bare", far)
    git("init", "-q", repo)
    pidf, slow = os.path.join(tmp, "grandchild.pid"), os.path.join(tmp, "slow_upload_pack.sh")
    with open(slow, "w") as f:
        f.write("#!/bin/sh\nsleep 300 &\necho $! > %s\nwait\n" % pidf)
    os.chmod(slow, 0o755)
    git("remote", "add", "origin", far, cwd=repo)
    git("config", "remote.origin.uploadpack", slow, cwd=repo)
    return repo, pidf


def grandchild_pid(pidf):
    for _ in range(50):
        if os.path.exists(pidf):
            with open(pidf) as f:
                pid = f.read().strip()
            if pid:
                return int(pid)
        time.sleep(0.1)
    return None


def grandchild_alive(pidf):
    """-> (pid | None, alive). A live grandchild is killed here, so no test leaves one behind."""
    gc = grandchild_pid(pidf)
    if gc is None:
        return None, False
    time.sleep(0.5)
    try:
        alive = open("/proc/%d/stat" % gc).read().split(")")[1].split()[0] != "Z"
    except OSError:
        alive = False
    if alive:
        os.kill(gc, 9)
    return gc, alive


def t_a_cut_judge_fetch_kills_its_group(tmp):
    repo, pidf = slow_clone(tmp)
    asked = []
    env = os.environ.pop("RM_JUDGE_SYNC", None)
    try:
        t0 = time.time()
        notes = RL.judge_sync(None, timeout=2, repos=[repo], catch_up=lambda r: asked.append(r) or "fake unit")  # budget: fixture
        took = time.time() - t0
    finally:
        if env is not None:
            os.environ["RM_JUDGE_SYNC"] = env
    gc, alive = grandchild_alive(pidf)
    check("judge fetch: the fetch's grandchild is started (the scene is real)", gc is not None, pidf)
    check("judge fetch: a fetch past its timeout leaves no live process of its tree", gc is not None and not alive, gc)
    check("judge fetch: judge_sync returns near its timeout", took < 30, took)
    check("judge fetch: the cut is said, with the catch-up's line",
          notes and "process group killed" in notes[0] and notes[0].endswith("fake unit"), notes)
    JUDGE_SCENE[:] = [asked, repo]
    return asked, repo


def t_a_cut_judge_fetch_catches_up_outside_the_beat(tmp):
    """Reads the scene that t_a_cut_judge_fetch_kills_its_group staged: a second timed-out fetch decides nothing new."""
    asked, repo = JUDGE_SCENE or t_a_cut_judge_fetch_kills_its_group(tmp)
    check("judge fetch: the catch-up is handed the clone that fell behind", asked == [repo], asked)


def t_a_cut_seat_sync_git_kills_its_group(tmp):
    repo, pidf = slow_clone(tmp)
    with patch.object(S, "GIT_TIMEOUT_S", 2):
        for call in (S.Git(repo).run, S.Git(repo).ok):
            label = "seat_sync Git.%s" % call.__name__
            t0, raised = time.monotonic(), False
            try:
                call("fetch", "-q", "origin")
            except subprocess.TimeoutExpired:
                raised = True
            took = time.monotonic() - t0
            gc, alive = grandchild_alive(pidf)
            check(label + ": the fetch's grandchild is started", gc is not None, pidf)
            check(label + ": a fetch past its timeout leaves no live grandchild", gc is not None and not alive, gc)
            check(label + ": the timeout still raises, near its limit", raised and took < 30, took)
            if gc is not None:
                os.unlink(pidf)
    out = S.Git(repo).run("rev-parse", "--git-dir")
    check("seat_sync git: an ordinary call still returns its output", out.strip() == ".git", out)
    check("seat_sync git: Git.ok still reads an exit code", S.Git(repo).ok("rev-parse", "--git-dir")
          and not S.Git(repo).ok("rev-parse", "--verify", "-q", "nosuchref"), "")


def t_caller_exception_kills_fetch_group(tmp):
    for label in ("judge_sync", "Git.run", "Git.ok"):
        scene = os.path.join(tmp, label)
        os.makedirs(scene)
        repo, pidf = slow_clone(scene)
        interrupted = RuntimeError("caller interrupted the fetch")
        communicate = subprocess.Popen.communicate

        def interrupt(proc, *args, **kwargs):
            if kwargs.get("timeout") is not None:
                if grandchild_pid(pidf) is None:
                    raise AssertionError("fetch did not start its grandchild")
                raise interrupted
            return communicate(proc, *args, **kwargs)

        env = os.environ.copy()
        env.pop("RM_JUDGE_SYNC", None)
        with patch.dict(os.environ, env, clear=True), patch.object(subprocess.Popen, "communicate", interrupt):
            try:
                if label == "judge_sync":
                    RL.judge_sync(None, timeout=2, repos=[repo])  # budget: fixture
                else:
                    getattr(S.Git(repo), label.split(".")[1])("fetch", "-q", "origin")
            except RuntimeError as exc:
                raised = exc
            else:
                raised = None
            finally:
                gc, alive = grandchild_alive(pidf)
        check(label + ": the caller's exception propagates", raised is interrupted, raised)
        check(label + ": the caller's exception leaves no live grandchild", gc is not None and not alive, gc)


def t_a_timed_out_level_sync_catches_up(tmp):
    root = os.path.join(tmp, "roles")
    clone = os.path.join(root, "Designer")
    os.makedirs(clone)
    old_root = RL.role_clones.ROOT
    RL.role_clones.ROOT = root
    try:
        cfg = {"clone": clone, "stage_machine": "designer_stage"}
        caught, acts = [], []
        late = (False, "Traceback ... subprocess.TimeoutExpired: Command '['git', '-C', '%s', 'fetch', '-q', "
                       "'origin']' timed out after 300.0 seconds" % clone)
        ok = RL.level_idle_clone("Designer", {}, cfg, lambda **a: acts.append(a), sync=lambda c: late,
                                 behind=lambda c: {"ModOne": ["late", "fetch"]},
                                 catch_up=lambda c: caught.append(c) or "catch-up fetch started in rm-catchup-fetch-x")
        why = " ".join(str(a.get("why")) for a in acts)
        check("level sync: a ./sync whose fetch timed out starts the catch-up fetch of that clone, and the alarm says so",
              ok is False and caught == [clone] and "catch-up fetch started" in why, (caught, why[-160:]))
        caught.clear()
        RL.level_idle_clone("Designer", {}, cfg, lambda **a: None, sync=lambda c: (False, "seat_sync exit 2: diverged"),
                            behind=lambda c: {"ModOne": ["d", "v"]}, catch_up=lambda c: caught.append(c) or "x")
        check("level sync: a ./sync that failed for another reason starts no catch-up", caught == [], caught)
    finally:
        RL.role_clones.ROOT = old_root


def t_one_catch_up_unit_per_clone(tmp):
    repo = os.path.join(tmp, "some clone")
    os.makedirs(repo)
    alias = os.path.join(tmp, "alias")
    os.symlink(repo, alias)
    runs = []

    def runner(argv, **kw):
        runs.append(argv)
        unit = argv[argv.index("--unit") + 1]
        duplicate = ("Unit %s.service already exists." % unit, "Unit %s.service was already loaded or has a fragment file." % unit)
        if len(runs) == 1:
            return subprocess.CompletedProcess(argv, 0, "", "")
        return subprocess.CompletedProcess(argv, 1, "", "Failed to start transient service unit: " + duplicate[len(runs) - 2])
    one = RL.catch_up_fetch(repo, runner=runner)
    two = RL.catch_up_fetch(alias, runner=runner)
    three = RL.catch_up_fetch(os.path.join(tmp, "other"), runner=runner)
    check("catch_up_fetch: a transient user unit runs `git fetch origin main` on the clone, outside the beat",
          runs and runs[0][:2] == ["systemd-run", "--user"]
          and runs[0][-7:] == ["git", "-C", repo, "fetch", "-q", "origin", "main"], runs[:1])
    check("catch_up_fetch: systemd-run collects the transient unit",
          all("--collect" in argv[:-7] for argv in runs), runs)
    units = [argv[argv.index("--unit") + 1] for argv in runs]
    check("catch_up_fetch: a clone and its symlink name the same unit, another clone another",
          units[0] == units[1] and units[0] != units[2], units)
    check("catch_up_fetch: started, then already running, is said",
          one.startswith("catch-up fetch started in rm-catchup-fetch-")
          and two.startswith("catch-up fetch already running in")
          and three.startswith("catch-up fetch already running in"), (one, two, three))

    def boom(argv, **kw):
        raise FileNotFoundError("systemd-run")
    check("catch_up_fetch: a machine with no systemd-run says so and does not raise",
          RL.catch_up_fetch(repo, runner=boom).startswith("catch-up fetch not started"), "")


def t_catch_up_failure_keeps_command_output(tmp):
    stdout = "systemd-run invocation details"
    stderr = "Failed to start transient service unit\n" + "context " * 40 + "Access denied"
    for error in (stderr, stderr + " (user bus already closed)"):
        def runner(argv, **kw):
            return subprocess.CompletedProcess(argv, 7, stdout=stdout + "\n", stderr=error + "\n")

        note = RL.catch_up_fetch(tmp, runner=runner)
        check("catch-up-failure-keeps-command-output",
              "catch-up fetch not started" in note and "systemd-run exited 7" in note
              and stdout in note and error in note, note)


def main():
    tmp = tempfile.mkdtemp(prefix="cut_fetch_")
    try:
        for i, t in enumerate((t_a_cut_judge_fetch_kills_its_group, t_a_cut_judge_fetch_catches_up_outside_the_beat,
                               t_a_cut_seat_sync_git_kills_its_group, t_caller_exception_kills_fetch_group,
                               t_a_timed_out_level_sync_catches_up,
                               t_one_catch_up_unit_per_clone, t_catch_up_failure_keeps_command_output)):
            d = os.path.join(tmp, str(i))
            os.makedirs(d)
            t(d)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d failed" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
