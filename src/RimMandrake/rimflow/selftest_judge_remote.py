#!/usr/bin/env python3
"""selftest_judge_remote.py: promise `a_judge_look_moves_off_a_loaded_machine` of
design/specs/2026-12-07-one-decider/step3_every_start_asks_the_router.md (the router half is in selftest_step_three.py).

Offline: a fake ssh and a fake judge, a temporary git repo and look store. No model call, no network, no game.

    python3 src/RimMandrake/rimflow/selftest_judge_remote.py
"""
import json
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import selftest_report_cards as T      # noqa: E402  (sets the selftest control store and gives the fixture repo)
import judge_beside as JB              # noqa: E402
import judge_remote as JR              # noqa: E402
import detached_helper as DH           # noqa: E402
import machine_route as MR             # noqa: E402

ARCH, STEVE = MR.ARCH, MR.STEVE
SID = "11111111-2222-3333-4444-555555555555"
FAILS = []


def check(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


class FakeSsh:
    """Stands for tar and ssh: records each call, answers like the other machine would."""

    def __init__(self, fail=None, transcript=b'{"type":"assistant"}\n'):
        self.calls, self.fail, self.transcript = [], fail, transcript

    def __call__(self, argv, **kw):
        self.calls.append((list(argv), kw))
        text = " ".join(argv)
        if argv[0] == "tar":
            return SimpleNamespace(returncode=0, stdout=b"TARSTREAM", stderr=b"")
        if self.fail and self.fail in text:
            return SimpleNamespace(returncode=255, stdout=b"", stderr=b"ssh: connect to host: Connection timed out")
        if "tar -x" in text:
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        if "claude" in text and "-p" in argv[-1].split():
            return SimpleNamespace(returncode=0, stdout=b'{"result":"x","session_id":"%s"}' % SID.encode(), stderr=b"")
        if ".jsonl" in text:
            return SimpleNamespace(returncode=0, stdout=self.transcript, stderr=b"")
        return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")


def t_the_judge_runs_on_the_other_machine_in_its_carried_room():
    store = tempfile.mkdtemp(prefix="store_")
    room = tempfile.mkdtemp(prefix="look-", dir=store)
    open(os.path.join(room, "judge.md"), "w").write("role")
    projects = tempfile.mkdtemp(prefix="projects_")
    fx = FakeSsh()
    argv = ["claude", "-p", "--model", "opus", "--session-id", SID]
    rc, out, err = JR.run(STEVE, room, store, argv, "Judge packet {}", kind="live_game", runner=fx, projects=projects)
    cmds = [c[0] for c in fx.calls]
    ssh = [c for c in cmds if c[0] == "ssh"]
    check(rc == 0 and json.loads(out)["session_id"] == SID, "the judge's own JSON answer comes back (rc=%s)" % rc)
    check(all(c[4] == "mandrake@stevedesktop-wsl" or "mandrake@stevedesktop-wsl" in c for c in ssh) and len(ssh) == 4,
          "four ssh calls to the named machine: carry in, judge, transcript, clear (%d)" % len(ssh))
    judge = [c for c in ssh if "claude" in c[-1] and "-p" in c[-1]][0]
    check(("cd %s" % room) in judge[-1] and "RM_JUDGE_KIND=live_game" in judge[-1] and "--session-id %s" % SID in judge[-1],
          "the judge starts in the carried room with the look's own variables and session id")
    kw = [k for c, k in fx.calls if c is judge][0]
    check(kw.get("input") == b"Judge packet {}", "the prompt goes in on stdin, not in the command line")
    packed = [c for c in cmds if c[0] == "tar"]
    check(packed == [["tar", "-C", room, "-cf", "-", "."]],
          "tar archives the carried room and its contents (%r)" % packed)
    extracts = [(c, k) for c, k in fx.calls if c[0] == "ssh" and "tar -x" in c[-1]]
    check(len(extracts) == 1 and extracts[0][1].get("input") == b"TARSTREAM",
          "the remote extraction receives the room archive on stdin")
    dest = os.path.join(DH.project_dir(room, projects), SID + ".jsonl")
    check(os.path.isfile(dest) and open(dest, "rb").read() == b'{"type":"assistant"}\n',
          "the transcript is copied to the local project folder of the room")
    check(any("rm -rf" in c[-1] and c[-1].rstrip().endswith(room) for c in ssh), "the remote room is cleared after the look")


def t_a_failed_carry_is_a_stop_that_names_its_step_never_a_judge_answer():
    store = tempfile.mkdtemp(prefix="store_")
    room = tempfile.mkdtemp(prefix="look-", dir=store)
    rc, out, err = JR.run(ARCH, room, store, ["claude", "-p", "--session-id", SID], "p", runner=FakeSsh(fail="tar -x"))
    check(rc == JR.CARRY_FAILED and not out and "could not be carried to Archmagi" in err and "timed out" in err,
          "ssh failure on the carry in: rc 255, no stdout, the reason named (%r)" % err)
    fx = FakeSsh(fail="jsonl")
    rc, out, err = JR.run(ARCH, room, store, ["claude", "-p", "--session-id", SID], "p", runner=fx, projects=tempfile.mkdtemp())
    check(rc == JR.CARRY_FAILED and not out and "no transcript of session" in err,
          "a missing transcript withholds the successful answer because local blindness checks need it")
    check(fx.calls[-1][0][-1].endswith("rm -rf " + room), "the remote room is cleared after transcript retrieval fails")
    rc, _, err = JR.run("Nowhere", room, store, ["claude", "--session-id", SID], "p", runner=FakeSsh())
    check(rc == JR.CARRY_FAILED and "unknown machine" in err, "an unknown machine is refused")
    rc, _, err = JR.run(STEVE, tempfile.mkdtemp(), store, ["claude", "--session-id", SID], "p", runner=FakeSsh())
    check(rc == JR.CARRY_FAILED and "not under the look store" in err, "a room outside the look store is never carried or cleared")
    rc, _, err = JR.run(STEVE, room, store, ["claude", "-p"], "p", runner=FakeSsh())
    check(rc == JR.CARRY_FAILED and "--session-id" in err, "a command with no session id is refused")


def t_the_judge_process_wraps_its_command_for_the_other_machine():
    seen = []

    def runner(argv, **kw):
        seen.append((list(argv), kw))
        return SimpleNamespace(returncode=1, stdout="", stderr="")

    store = tempfile.mkdtemp(prefix="store_")
    room = tempfile.mkdtemp(prefix="look-", dir=store)
    with patch.object(JB, "look_store", return_value=store):
        try:
            JB._judge_process(["claude", "-p", "--model", "opus"], room, {"RM_JUDGE_KIND": "live_game", "PATH": "/x"},
                              "prompt", runner, remote=STEVE)
        except JB.CouldNotLook:
            pass
        argv = seen[0][0]
        check(argv[1].endswith("judge_remote.py") and argv[argv.index("--machine") + 1] == STEVE
              and argv[argv.index("--room") + 1] == room and argv[argv.index("--kind") + 1] == "live_game"
              and argv[argv.index("--") + 1] == "claude" and "--session-id" in argv,
              "remote: the runner is given judge_remote.py with the machine, room, kind and the claude command")
        check(seen[0][1]["input"] == "prompt" and seen[0][1]["cwd"] == room, "the prompt and the local cwd are kept")
        try:
            JB._judge_process(["claude", "-p", "--resume", "abc", "--fork-session"], room, {}, "p", runner, remote=STEVE)
        except JB.CouldNotLook as exc:
            check("cannot start on" in str(exc), "a prepared fork never starts on the other machine")
        else:
            check(False, "a prepared fork started on the other machine")


def _open_snapshot(arch_open):
    def meter(left):
        return {"state": "MEASURED", "left": left, "stale": False, "periods": [], "session": {}}
    host = lambda acct, load: {"live_account": acct, "free_slots": 4, "gate": True, "gate_why": None, "load_open": load,
                               "gemini_account": None, "gemini_why": "off"}
    return {"schema": 1, "at": T.NOW, "accounts": {"steven": dict(meter(75.0), provider="Claude", line=20.0),
                                                   "lukas": dict(meter(70.0), provider="Claude", line=20.0)},
            "machines": {ARCH: host("steven", arch_open), STEVE: host("lukas", True)},
            "lanes": {}, "route_marks": [], "reservations": []}


def _look(snap, local, kind="code_fix", *, seen=None):
    """One real JB.look() on a fixture repo with a fake runner: -> (verdict, argvs the runner saw)."""
    root, sha, tt = T._make_mod_repo()
    store = tempfile.mkdtemp(prefix="store_")
    projects = tempfile.mkdtemp(prefix="projects_")
    if seen is None:
        seen = []
    answer = {"verdict": "PASS"}

    def runner(argv, **kw):
        seen.append(list(argv))
        prompt = kw.get("input") or ""
        prompt = prompt.decode("utf-8") if isinstance(prompt, bytes) else str(prompt)
        if "Judge packet\n" in prompt:     # a PASS names each bar of the packet with its evidence
            packet = json.JSONDecoder().raw_decode(prompt.split("Judge packet\n", 1)[1])[0]
            answer["passed"] = [{"clause": c, "evidence": list(packet["files"])} for c in packet["scope"]]
        out = json.dumps({"result": json.dumps(answer), "session_id": SID, "usage": {"input_tokens": 10, "output_tokens": 5}})
        os.makedirs(os.path.join(projects, "p"), exist_ok=True)
        with open(os.path.join(projects, "p", SID + ".jsonl"), "w") as fh:
            fh.write(json.dumps({"type": "assistant", "message": {"id": "m", "role": "assistant", "content": []}}) + "\n")
        return SimpleNamespace(returncode=0, stdout=out, stderr="")

    fx = dict(binds=True, router_snapshot=snap, holds={}, stops="", game_lock={})
    with patch.object(JB, "_local_machine", return_value=local), patch.object(JB, "look_store", return_value=store), \
            patch.object(DH, "PROJECTS", projects), \
            patch.object(JB, "look_inputs", return_value=(tt, ["B1"], {"B1": "works"})), \
            patch.object(JB, "fork_spend", return_value=15):
        verdict = JB.look(root, T.MOD, kind, sha, "opus", runner, router_fx=fx)
    return root, verdict, seen


def t_a_look_over_its_machines_load_line_starts_on_the_other_machine_and_seals():
    root, verdict, seen = _look(_open_snapshot(arch_open=False), ARCH)
    remote = [a for a in seen if len(a) > 1 and a[1].endswith("judge_remote.py")]
    check(len(remote) >= 1 and remote[0][remote[0].index("--machine") + 1] == STEVE,
          "red before: Archmagi over its line, SteveDesktop open -> the judge process starts on SteveDesktop (%d runs)" % len(remote))
    check(verdict.get("verdict") == "PASS" and verdict.get("sealed", True), "the verdict seals (%s)" % verdict.get("verdict"))
    rows = JB.read_sealed_verdicts(root, T.MOD)
    check(rows and rows[-1].get("look_id") == verdict.get("look_id"),
          "the sealed verdict is where `judge_beside.py show` reads it (%d rows)" % len(rows))


def t_a_look_makes_its_room_in_the_rooms_folder_and_carries_it_from_there():
    rooms = tempfile.mkdtemp(prefix="rooms_")
    with patch.object(JB, "look_rooms", return_value=rooms):
        _root, verdict, seen = _look(_open_snapshot(arch_open=False), ARCH)
    remote = [a for a in seen if len(a) > 1 and a[1].endswith("judge_remote.py")]
    room = remote[0][remote[0].index("--room") + 1] if remote else ""
    check(room.startswith(rooms + os.sep) and remote[0][remote[0].index("--store") + 1] == rooms
          and verdict.get("verdict") == "PASS",
          "red before: the room is made under look_rooms() and that folder is what judge_remote may carry (%s)" % room)


def t_a_look_under_its_machines_line_starts_there_as_now():
    root, verdict, seen = _look(_open_snapshot(arch_open=True), ARCH)
    check(seen and not any(len(a) > 1 and a[1].endswith("judge_remote.py") for a in seen) and verdict.get("verdict") == "PASS",
          "green: Archmagi under its line, the judge process starts there, not through judge_remote.py")


def t_every_machine_over_its_line_the_look_waits_with_the_load_reason():
    snap = _open_snapshot(arch_open=False)
    snap["machines"][STEVE]["load_open"] = False
    snap["machines"][STEVE]["load_why"] = "SteveDesktop: load average 20 on 18 cores is at or over the machine's line"
    seen = []
    try:
        _look(snap, ARCH, seen=seen)
    except JB.RouteWait as exc:
        check(not seen, "no judge process starts while both machines are over their load lines")
        check("load" in str(exc) and "SteveDesktop" in str(exc), "green: both over their line -> RouteWait naming the load (%s)" % str(exc)[:90])
    else:
        check(False, "a look started with every machine over its line")


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]
    for fn in tests:
        try:
            fn()
        except Exception as exc:    # noqa: BLE001 - a test that raises is a failed test with its cause named
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d checks, %d failed" % (len(tests), len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
