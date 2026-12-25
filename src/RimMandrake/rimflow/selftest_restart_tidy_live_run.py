#!/usr/bin/env python3
"""Offline selftest of the restart tidy's live-run rule: one test per promise on
design/specs/2026-12-03-restart-tidy-live-run/boundary.md, each named after it (boundary_check.py reads that).

    python3 src/RimMandrake/rimflow/selftest_restart_tidy_live_run.py     exit 0 PASS, 1 FAILED
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import scratch_clone as SC  # noqa: E402
import seat_restart as SR  # noqa: E402

DETACHED = "0::/user.slice/user@1000.service/app.slice/rm-detached-bench-some-item-1.service\n"
CODEX_LANE = "0::/user.slice/user@1000.service/app.slice/rm-codex-lane-rimmandrake-some-item-1796620043.service\n"
WINDOW = "0::/user.slice/user@1000.service/app.slice/claude-seat-BENCH-42.scope\n"
FAILS = []


def check(ok, what, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def tidy(clones, procs, sessions=()):
    """clones: {name: risks}; procs: [(clone name, cgroup text)]; sessions: [(cgroup text, transcript rows or None)],
    each a claude process that sits outside every clone. In a row, {base} is the scratch folder.
    -> (restart record, alarms raised)."""
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="selftest_restart_tidy_"))
    keep = SC.scratch_root, SC.clone_unlanded, SR.PROC_ROOT, SR.PROJECTS
    try:
        base, proc = os.path.join(tmp, "scratch"), os.path.join(tmp, "proc")
        for name in clones:
            os.makedirs(os.path.join(base, "BENCH", name, ".git"))
        os.makedirs(proc)
        for pid, (name, cgroup) in enumerate(procs, 100):
            d = os.path.join(proc, str(pid))
            os.makedirs(d)
            os.symlink(os.path.join(base, "BENCH", name, ".git"), os.path.join(d, "cwd"))   # a subfolder counts
            if cgroup is not None:
                Path(d, "cgroup").write_text(cgroup)
        for pid, (cgroup, rows) in enumerate(sessions, 500):
            d, sid = os.path.join(proc, str(pid)), "00000000-0000-4000-8000-%012d" % pid
            os.makedirs(d)
            os.symlink(tmp, os.path.join(d, "cwd"))
            Path(d, "cgroup").write_text(cgroup)
            Path(d, "cmdline").write_bytes(("claude\0-p\0--session-id\0%s\0" % sid).encode())
            if rows is not None:
                t = os.path.join(tmp, "projects", "-its-own-clone", sid + ".jsonl")
                os.makedirs(os.path.dirname(t), exist_ok=True)
                Path(t).write_text("".join(json.dumps(r).replace("{base}", base) + "\n" for r in rows))
        SR.PROJECTS = os.path.join(tmp, "projects")
        SC.scratch_root = lambda: Path(base)
        SC.clone_unlanded = lambda c: (clones[c.name], 0.0)
        SR.PROC_ROOT = proc
        rs, alarms = {}, []
        SR._clone_tidy("BENCH", rs, {"clones": SR.seat_clones}, lambda **a: alarms.append(a))
        return rs, alarms
    finally:
        SC.scratch_root, SC.clone_unlanded, SR.PROC_ROOT, SR.PROJECTS = keep
        shutil.rmtree(tmp, ignore_errors=True)


WORK = ["1 commit(s) on no remote"]


def t_live_detached_run_does_not_ring():
    rs, alarms = tidy({"builder": WORK}, [("builder", DETACHED)])
    check(alarms == [], "a clone that a live detached run holds does not ring", alarms)
    check({os.path.basename(k): v for k, v in rs["clones"].items()} == {"builder": WORK},
          "the restart record still names it for the wake", rs)
    # incident seats-20261207052342: a codex-lane worker (its own rm-codex-lane-*.service, which a window's kill
    # leaves running) held cx-rimmandrake-hunt-tick-kept-ren-1796620043 and the restart rang.
    rs, alarms = tidy({"cx-job": WORK}, [("cx-job", CODEX_LANE)])
    check(alarms == [], "a clone that a live codex-lane worker holds does not ring", alarms)
    check(list(map(os.path.basename, rs["clones"])) == ["cx-job"], "the restart record still names the codex-lane clone",
          rs)
    # incident seats-20261207194315: the Gemini outside reviewer (rm-gemini-outside-reviewer-1796697694.service) held
    # gemini-outside-reviewer-1796697694, and a whole job held cx-rimmandrake-route-whole-bundle-1796696905; both rang
    # while their runs were live and landed minutes later.
    for unit, what in (("rm-gemini-outside-reviewer-1796697694", "the Gemini outside reviewer"),
                       ("rm-gemini-job-c69a824b93c345048020492d13079556", "a Gemini whole job"),
                       ("rm-codex-job-c69a824b93c345048020492d13079556", "a Codex whole job")):
        cg = "0::/user.slice/user@1000.service/app.slice/%s.service\n" % unit
        rs, alarms = tidy({"run": WORK}, [("run", cg)])
        check(alarms == [] and list(map(os.path.basename, rs["clones"])) == ["run"],
              "a clone that %s holds does not ring, and the record names it" % what, (alarms, rs))
    sch = {"seat_restart": {"enabled": True, "seats": {"BENCH": {"kind": "conductor"}}}}
    action = {"pid": 42, "session_id": "old", "argv": []}
    with tempfile.TemporaryDirectory(prefix="selftest_restart_wake_") as root:
        with patch.dict(os.environ, RM_DISPATCHER_STATE=root), \
                patch.object(SR, "_read_schedule", return_value=(sch, None)), \
                patch.object(SR, "_wake_door"), patch.object(SR, "_wake_words", return_value=None), \
                patch.object(SR, "hard_stop_reason", return_value=None), \
                patch.object(SR.doorbell, "claude_ancestor", return_value=None), \
                patch.object(SR, "_compact_owed", return_value=[]), patch.object(SR, "_live_jobs", return_value=[]), \
                patch.object(SR, "_wake_direct", return_value=[]), \
                patch.object(SR, "_wake_said_lines", return_value=["S%04d  OPEN  his long open words " % i + "x" * 90
                                                                   for i in range(120)]):
            # incident publish-20261215005511: 41 open said rows filled the wake cap and hid the clone rows
            SR.write_killed("BENCH", SR._kill_record("BENCH", action, sch, rs, 1, 100))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = SR.main(["wake", "--seat", "BENCH"])
    check(rc == 0 and all("%s: %s" % (path, ", ".join(risks)) in out.getvalue()
                          for path, risks in rs["clones"].items()),
          "the default BENCH wake prints the recorded clone path and risks", out.getvalue())


def used(tool, **inp):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": tool, "input": inp}]}}


def told(text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": text}]}}


def t_live_run_that_works_there_from_its_own_clone_does_not_ring():
    # incident seats-20261224224020: two detached runs, each in its own .det clone, wrote ad_source and willful by
    # `cd ~/rm/scratch/BENCH/<name> && ...` in single Bash calls. No process sat there when the tidy looked; both
    # clones rang and were pushed minutes later.
    for row, what in ((used("Bash", command="cd {base}/BENCH/willful && git status"), "a full path in a Bash call"),
                      (used("Bash", command="cd ~/rm/scratch/BENCH/willful; ls"), "a ~ path in a Bash call"),
                      (used("Edit", file_path="{base}/BENCH/willful/a.md", old_string="a", new_string="b"), "an Edit")):
        rs, alarms = tidy({"willful": WORK}, [], [(DETACHED, [row])])
        check(alarms == [] and list(map(os.path.basename, rs["clones"])) == ["willful"],
              "a clone that a live detached run works in by %s does not ring, and the record names it" % what,
              (alarms, rs))
    call = used("Bash", command="cd {base}/BENCH/willful && git status")
    prose_only = {"type": "assistant", "message": {"content": [
        {"type": "text", "text": "saw {base}/BENCH/willful"},
        {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
    ]}}
    other_seat = used("Bash", command="cd {base}/OTHER/willful && git status")
    for clone, cgroup, rows, what in (
        ("willful", WINDOW, [call], "only a window's own session names"),
        ("willful", DETACHED, [told("{base}/BENCH/willful (1 dirty file(s))")], "a live run only read about"),
        ("willful", DETACHED, [prose_only], "a live run only named in assistant text, not in a tool call"),
        ("willful", DETACHED, [other_seat], "shares its name only with another seat's clone"),
        ("will", DETACHED, [call], "shares only the start of its name with a live run's clone"),
        ("willful", DETACHED, None, "a live run with no transcript cannot vouch for"),
    ):
        _, alarms = tidy({clone: WORK}, [], [(cgroup, rows)])
        check(len(alarms) == 1 and "/%s (" % clone in alarms[0]["why"], "a clone that %s rings" % what, alarms)
    _, alarms = tidy({"willful": ["unreadable: git failed"]}, [], [(DETACHED, [call])])
    check(len(alarms) == 1, "an unreadable clone rings even when a live run works in it", alarms)
    ad_call = used("Bash", command="cd {base}/BENCH/ad_source && git status")
    rs, alarms = tidy({"willful": WORK, "ad_source": WORK, "left": WORK}, [],
                      [(DETACHED, [call]), (DETACHED, [ad_call])])
    why = alarms[0]["why"] if len(alarms) == 1 else ""
    check(len(alarms) == 1 and "/left (" in why and "/willful" not in why and "/ad_source" not in why
          and set(map(os.path.basename, rs["clones"])) == {"willful", "ad_source", "left"},
          "among several clones and live runs, only the unworked clone rings and the record names all", (alarms, rs))


def t_every_other_unlanded_clone_rings():
    for procs, what in (
        ([], "no process"),
        ([("left", None)], "a process whose cgroup cannot be read"),
        ([("left", WINDOW)], "only a window's own process"),
        ([("left", "0::/user.slice/user@1000.service/app.slice/backup.service\n")], "only an unrelated service"),
    ):
        _, alarms = tidy({"left": WORK}, procs)
        check(len(alarms) == 1 and "/left (" in alarms[0]["why"], "unlanded work with %s rings" % what, alarms)
    _, alarms = tidy({"builder": ["unreadable: git failed"]}, [("builder", DETACHED)])
    check(len(alarms) == 1, "an unreadable clone rings even with a live run in it", alarms)
    _, alarms = tidy({"builder": WORK, "left": WORK, "other": WORK, "clean": []}, [("builder", DETACHED)])
    why = alarms[0]["why"] if alarms else ""
    check("/left (" in why and "/other (" in why and "/builder" not in why and "/clean" not in why,
          "the alarm names both unlanded clones and only those that ring", why)


def main():
    if not hasattr(SR, "PROC_ROOT"):
        SR.PROC_ROOT = "/proc"        # on the code before the rule, the test reaches its checks and reads red
    if not hasattr(SR, "PROJECTS"):
        SR.PROJECTS = ""
    t_live_detached_run_does_not_ring()
    t_live_run_that_works_there_from_its_own_clone_does_not_ring()
    t_every_other_unlanded_clone_rings()
    print("FAILED: %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
