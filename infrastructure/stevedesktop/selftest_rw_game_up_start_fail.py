#!/usr/bin/env python3
"""rw_game.sh up() checks log_route.py's exit code and preserves its error output instead of falling through to
wait_for_pid and falsely reporting 'no RimWorld.exe process 60 s after Start-Process' (HARNESS_REPAIR_CAUSE_9BF1C312).

2026-12-26 J20261226T040556Z-b74648.a1 on Steve1: log_route.py ran powershell.exe Start-Process RimWorld.exe, which
exited non-zero (transient WSL interop drop), so log_route.py skipped wait_open() and exited 1 (EX_FAIL). rw_game.sh
ran `echo "$route" | tail -1` (discarding all error lines before the trailing `log route:` line), checked only lr=3 and
lr=2 while ignoring lr=1, fell through into wait_for_pid for 60 s, and emitted the false GAME: game_would_not_start line.

Here up() is extracted from rw_game.sh with stubbed helpers; no real game is touched.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SH = os.path.join(ROOT, "infrastructure/stevedesktop/rw_game.sh")
FAILS = []


def extract_fn(name):
    """Extract top-level bash function `name() { ... }` from rw_game.sh, ignoring `}` inside heredocs."""
    lines = open(SH, encoding="utf-8").read().splitlines(True)
    out, inside, heredoc = [], False, None
    for ln in lines:
        if not inside:
            if ln.startswith(f"{name}() {{"):
                inside = True
                out.append(ln)
            continue
        out.append(ln)
        if heredoc is not None:
            if ln.strip() == heredoc:
                heredoc = None
            continue
        if "<<EOF" in ln:
            heredoc = "EOF"
            continue
        if ln == "}\n" or ln == "}":
            break
    return "".join(out)


def run_up(log_route_stub, wait_pid_stub="echo 77777; return 0", with_wait=True):
    """Run rw_game.sh up [--wait] with stubbed log_route.py and wait_for_pid -> (rc, output, wait_called, lr_args)."""
    with tempfile.TemporaryDirectory() as d:
        body = extract_fn("up")
        if "up()" not in body:
            return None, "NO_FUNCTION", False, ""
        log = os.path.join(d, "Player.log")
        open(log, "w", encoding="utf-8").write("bridge\n")
        wait_flag = os.path.join(d, "wait_called")
        lr_args_file = os.path.join(d, "lr_args")
        arg = "--wait" if with_wait else ""
        script = f"""
set -uo pipefail
HERE="{os.path.dirname(SH)}"
GI=/stub/game_instance.py
GV=/stub/game_version.py
LR=/stub/log_route.py
NAMED=
PS=/stub/powershell.exe
EXE_NAME=RimWorld.exe
EXE_WIN='D:\\SteamLibrary\\steamapps\\common\\RimWorld\\RimWorld.exe'
DIR_WIN='D:\\SteamLibrary\\steamapps\\common\\RimWorld'
GAME_WSL="{d}"
RM_GAME_USERDATA="{d}"
LOG="{log}"
sleep() {{ :; }}
steam_up() {{ return 0; }}
audio_arm() {{ return 1; }}
audio_report() {{ :; }}
newest_log() {{ echo "{log}"; }}
port_in_log() {{ echo 5174; return 0; }}
pid_of() {{
    if [ -f "{wait_flag}" ]; then
        echo 77777
    fi
    return 0
}}
python3() {{
    case "$1" in
        /stub/game_version.py|/stub/game_instance.py) return 0 ;;
        /stub/log_route.py)
            printf '%s\\n' "$@" > "{lr_args_file}"
            {log_route_stub}
            ;;
        *) return 0 ;;
    esac
}}
wait_for_pid() {{
    touch "{wait_flag}"
    {wait_pid_stub}
}}
{body}
up {arg}
echo "rc=$?"
"""
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                           env={**os.environ, "RW_UP_WAIT_S": "30"})
        out = r.stdout + r.stderr
        rc = None
        for ln in out.splitlines():
            if ln.startswith("rc="):
                rc = int(ln[3:])
        lr_args = open(lr_args_file, encoding="utf-8").read() if os.path.exists(lr_args_file) else ""
        return rc, out, os.path.exists(wait_flag), lr_args


def check(name, ok, detail):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else ": " + detail))
    if not ok:
        FAILS.append(name)


def main():
    # 1. Start command fails (log_route exits 1, e.g. WSL UtilAcceptVsock drop): must fail immediately with full error,
    # never call wait_for_pid, never emit 'no RimWorld.exe process ... after Start-Process'.
    rc, out, waited, lr_args = run_up(
        'echo "<3>WSL (123 - ) ERROR: UtilAcceptVsock:281: accept4 failed 110" >&2; '
        'echo "log route: Logs -> C:/Logs.a; start command exited 1"; return 1',
        wait_pid_stub="return 1",
    )
    check(
        "up: log_route exit 1 fails immediately with full error and never polls wait_for_pid",
        rc == 1 and not waited
        and "FAILED: the start command for RimWorld.exe failed (exit 1)" in out
        and "UtilAcceptVsock:281: accept4 failed 110" in out
        and "after Start-Process" not in out,
        "rc=%s waited=%s out=%r" % (rc, waited, out),
    )

    # 2. PowerShell Start-Process command sets $ErrorActionPreference='Stop' so PS-level errors return non-zero.
    check(
        "up: Start-Process PowerShell command sets ErrorActionPreference=Stop",
        "ErrorActionPreference='Stop'" in lr_args or 'ErrorActionPreference="Stop"' in lr_args,
        "lr_args=%r" % (lr_args,),
    )

    # 3. log_route exit 3 (REFUSED): still exits 3 without polling wait_for_pid.
    rc, out, waited, _ = run_up('echo "REFUSED: another start holds the Player.log route"; return 3')
    check(
        "up: log_route exit 3 exits 3 with REFUSED and skips wait_for_pid",
        rc == 3 and not waited and "REFUSED: the Player.log route:" in out,
        "rc=%s waited=%s out=%r" % (rc, waited, out),
    )

    # 4. log_route exit 2 (COULD NOT LOOK): still exits 2 without polling wait_for_pid.
    rc, out, waited, _ = run_up('echo "COULD NOT LOOK: OSError"; return 2')
    check(
        "up: log_route exit 2 exits 2 with route could not look and skips wait_for_pid",
        rc == 2 and not waited and "FAILED: the Player.log route could not look:" in out,
        "rc=%s waited=%s out=%r" % (rc, waited, out),
    )

    # 5. Stays green: when Start-Process succeeds (log_route exit 0) and no process appears, wait_for_pid still reports
    # the real 'no RimWorld.exe process ... after Start-Process' failure.
    rc, out, waited, _ = run_up(
        'echo "log route: Logs -> C:/Logs.a; no game process within 180 s"; return 0',
        wait_pid_stub="return 1",
    )
    check(
        "up: log_route exit 0 with no process still reports game_would_not_start via wait_for_pid",
        rc == 1 and waited and "FAILED: no RimWorld.exe process 60 s after Start-Process" in out,
        "rc=%s waited=%s out=%r" % (rc, waited, out),
    )

    # 6. Stays green: clean start (log_route exit 0, pid found, bridge up) exits 0.
    rc, out, waited, _ = run_up('echo "log route: Logs -> C:/Logs.a; its log opened after 2 s"; return 0')
    check(
        "up: clean start reaches bridge and exits 0",
        rc == 0 and waited and "log route: Logs -> C:/Logs.a; its log opened after 2 s" in out
        and "started pid 77777" in out and "bridge up on port 5174" in out,
        "rc=%s waited=%s out=%r" % (rc, waited, out),
    )

    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
