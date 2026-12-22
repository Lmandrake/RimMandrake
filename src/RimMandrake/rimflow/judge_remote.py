#!/usr/bin/env python3
"""judge_remote.py: start one judge process on the other machine, with the judge's room carried there.

Boundary page: design/specs/2026-12-07-one-decider/step3_every_start_asks_the_router.md, promise
`a_judge_look_moves_off_a_loaded_machine`. judge_beside.py reads the live evidence, the loaded and deployed build, the room,
the game lock and the seal on its own machine; only the judge process (`claude -p`, Read tools, one prompt on stdin) may start
elsewhere, when the router read its own machine over the load line and the other machine open.

    judge_remote.py --machine <Archmagi|SteveDesktop> --room <dir> --store <dir> [--kind <look kind>] -- claude <args>
        stdin: the judge prompt. stdout: the judge's own JSON answer. exit: the judge's exit code (255: the carry failed).

The room is copied to the same path on the other machine (judge_beside.look_rooms: the same home folder or the same
drive on both), the judge runs there in that room with its own live Claude account, and its transcript is copied back to the folder where a local judge's
transcript lives (detached_helper.project_dir of the room), so the blindness checks read it as they read a local one.
The remote room is removed afterwards, and only when it lies under --store (the rooms folder).
"""
import argparse
import os
import json
from pathlib import Path
import shutil
import tempfile
import threading
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import machine_route as MR  # noqa: E402

CARRY_FAILED = 255
# danger: an ssh that connects and then goes silent holds the look (and the game beside it): ServerAlive probes find a
# dead connection in 30 s x 4. The judge itself is bounded by its caller's timeout, not here.
SSH_OPTS = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % MR.CONNECT_S, "-o", "ServerAliveInterval=30",
            "-o", "ServerAliveCountMax=4")
LOGIN = "export PATH=$HOME/.local/bin:$PATH; "     # claude is on PATH only in a login shell
# danger: a room carried in or a transcript carried out that never ends. The longest measured carry is a room with its
# support tree (DirectSun, 14,555 files, 320 MB packed): 121 s to SteveDesktop on 2026-12-11; 1800 s is over ten times that.
CARRY_S = 1800


def _ssh(machine, cmd):
    return ["ssh", *SSH_OPTS, MR.PROBE_TARGET[machine], LOGIN + cmd]


def _under(path, store):
    path, store = os.path.realpath(path), os.path.realpath(store)
    return path.startswith(store + os.sep)


def _session_id(argv):
    return argv[argv.index("--session-id") + 1] if "--session-id" in argv and argv.index("--session-id") + 1 < len(argv) else None


def _provider(argv):
    return argv[argv.index("--provider")+1] if "--provider" in argv and argv.index("--provider")+1 < len(argv) else "claude"


def _native_sources(folder):
    """Only the exact transport sources, no builder state or work packet."""
    paths = ["rimflow/judge_provider.py", "rimflow/effort.py", "rimflow/harness_transcript.py",
             "rimflow/agy_transport.py", "rimflow/job_title.py", "Utils/dispatch_door.py", "Utils/time_budget.py"]
    base = Path(HERE).parent
    for rel in paths:
        dest = Path(folder, rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base / rel, dest)


def _native_mirror(machine, remote_path, local_path, runner):
    """Refresh the external watchdog's actual streamed metering source."""
    got = runner(_ssh(machine, "cat " + shlex.quote(remote_path)), capture_output=True, timeout=CARRY_S)
    if not got.returncode and got.stdout:
        data = got.stdout.encode() if isinstance(got.stdout,str) else got.stdout
        os.makedirs(os.path.dirname(local_path),exist_ok=True)
        temporary = local_path + ".carry"
        with open(temporary,"wb") as f:
            f.write(data)
        os.replace(temporary,local_path)
        return True
    return False


def run(machine, room, store, argv, prompt, *, kind="", runner=subprocess.run, projects=None):
    """-> (returncode, stdout, stderr). argv is the full `claude ...` command (argv[0] is the remote's own claude)."""
    if machine not in MR.PROBE_TARGET:
        return CARRY_FAILED, "", "judge_remote: unknown machine %r" % (machine,)
    if not _under(room, store):
        return CARRY_FAILED, "", "judge_remote: the room %s is not under the look store %s" % (room, store)
    provider = _provider(argv)
    if provider not in ("claude", "codex", "gemini"):
        return CARRY_FAILED, "", "judge_remote: unsupported provider"
    sid = _session_id(argv)
    if not sid or "/" in sid:
        return CARRY_FAILED, "", "judge_remote: the judge command carries no readable --session-id"
    room = os.path.realpath(room)
    q = shlex.quote
    # 1. carry the room over
    try:
        packed = runner(["tar", "-C", room, "-cf", "-", "."], capture_output=True, timeout=CARRY_S)
        if packed.returncode:
            return CARRY_FAILED, "", "judge_remote: the room could not be packed: %s" % (packed.stderr or b"").decode("utf-8", "replace")
        up = runner(_ssh(machine, "rm -rf %s && mkdir -p %s && tar -x -C %s" % (q(room), q(room), q(room))),
                    input=packed.stdout, capture_output=True, timeout=CARRY_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return CARRY_FAILED, "", "judge_remote: the room could not be carried to %s: %s: %s" % (machine, type(exc).__name__, exc)
    if up.returncode:
        return CARRY_FAILED, "", "judge_remote: the room could not be carried to %s: %s" % (machine, (up.stderr or b"").decode("utf-8", "replace"))
    code = None
    mirror = None
    if provider != "claude":
        code = room + ".provider-code"
        if not _under(code,store):
            return CARRY_FAILED, "", "judge_remote: unsafe provider source folder"
        try:
            with tempfile.TemporaryDirectory(prefix="judge-code-") as source:
                _native_sources(source)
                packed_code = runner(["tar", "-C", source, "-cf", "-", "."],capture_output=True,timeout=CARRY_S)
                if packed_code.returncode:
                    raise RuntimeError("provider sources could not be packed")
                carried = runner(_ssh(machine,"rm -rf %s && mkdir -p %s && tar -x -C %s" % (q(code),q(code),q(code))),
                                 input=packed_code.stdout,capture_output=True,timeout=CARRY_S)
                if carried.returncode:
                    raise RuntimeError("provider sources could not be carried")
            argv = ["python3",code+"/rimflow/judge_provider.py",*argv[2:]]
            remote_tx = argv[argv.index("--transcript")+1]
            import detached_helper as DH
            mirror = os.path.join(DH.project_dir(room,projects),sid+".jsonl")
            poll_s = float(argv[argv.index("--poll-s")+1])
        except (OSError,ValueError,RuntimeError) as exc:
            return CARRY_FAILED,"","judge_remote: "+str(exc)
    # 2. the judge, in its room on that machine, with the same few variables a local judge gets
    env = "RM_JUDGE_ROOM=%s RM_JUDGE_KIND=%s CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1" % (q(room), q(kind))
    cmd = "cd %s && %s %s" % (q(room), env, " ".join(q(a) for a in argv))
    try:
        def call():
            return runner(_ssh(machine, cmd), input=prompt.encode("utf-8") if isinstance(prompt, str) else prompt,
                          capture_output=True)
        if mirror:
            # The blocking SSH runs while the existing transcript carry refreshes
            # the local watchdog. Its cap remains outside the judge prompt.
            finished = threading.Event()
            replies = []
            def run_native():
                try:
                    replies.append(call())
                except BaseException as exc:
                    replies.append(exc)
                finally:
                    finished.set()
            thread = threading.Thread(target=run_native,daemon=True)
            thread.start()
            while not finished.wait(poll_s):
                _native_mirror(machine,remote_tx,mirror,runner)
            if isinstance(replies[0],BaseException):
                raise replies[0]
            reply = replies[0]
        else:
            reply = call()
        stdout = reply.stdout.decode("utf-8", "replace") if isinstance(reply.stdout, bytes) else (reply.stdout or "")
        stderr = reply.stderr.decode("utf-8", "replace") if isinstance(reply.stderr, bytes) else (reply.stderr or "")
        rc = reply.returncode
    except (OSError, subprocess.SubprocessError) as exc:
        return CARRY_FAILED, "", "judge_remote: the judge could not start on %s: %s: %s" % (machine, type(exc).__name__, exc)
    # 3. carry the transcript back, then clear the remote room
    transcript_error = None
    try:
        if mirror:
            got = runner(_ssh(machine,"cat "+q(remote_tx)),capture_output=True,timeout=CARRY_S)
        else:
            got = runner(_ssh(machine, 'cat "$(ls -t "$HOME"/.claude/projects/*/%s.jsonl 2>/dev/null | head -1)"' % q(sid)),
                         capture_output=True, timeout=CARRY_S)
        if got.returncode == 0 and got.stdout:
            import detached_helper as DH
            dest = os.path.join(DH.project_dir(room, projects), sid + ".jsonl")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(got.stdout.encode() if isinstance(got.stdout,str) else got.stdout)
            if mirror:
                result = json.loads(stdout)
                expected = remote_tx.removesuffix(".jsonl") + ".provider/native-transcript.jsonl"
                if result.get("native_transcript") != expected or result.get("provider") != provider:
                    raise ValueError("the provider returned another source path or provider")
                original = runner(_ssh(machine,"cat "+q(expected)),capture_output=True,timeout=CARRY_S)
                if original.returncode or not original.stdout:
                    raise ValueError("the native provider transcript could not be carried back")
                local_source = os.path.splitext(dest)[0]+".provider/native-transcript.jsonl"
                os.makedirs(os.path.dirname(local_source),exist_ok=True)
                with open(local_source,"wb") as f:
                    f.write(original.stdout.encode() if isinstance(original.stdout,str) else original.stdout)
                result.update(transcript=dest,native_transcript=local_source)
                stdout=json.dumps(result)
        else:
            transcript_error = "judge_remote: no transcript of session %s on %s" % (sid, machine)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        transcript_error = "judge_remote: the transcript could not be carried back: %s: %s" % (type(exc).__name__, exc)
    try:
        runner(_ssh(machine, "rm -rf %s%s" % (q(room),(" "+q(code)) if code else "")), capture_output=True, timeout=CARRY_S)
    except (OSError, subprocess.SubprocessError):
        pass     # a leftover room under the look store on that machine is scratch, never a stop
    if transcript_error:
        stderr = "\n".join(filter(None, (stderr, transcript_error)))
        if rc == 0:
            return CARRY_FAILED, "", stderr
    return rc, stdout, stderr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--machine", required=True, type=MR.canonical_machine)
    ap.add_argument("--room", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--kind", default="")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    rc, out, err = run(a.machine, a.room, a.store, cmd, sys.stdin.read(), kind=a.kind)
    sys.stdout.write(out)
    if err:
        sys.stderr.write(err)
    return rc


if __name__ == "__main__":
    sys.exit(main())
