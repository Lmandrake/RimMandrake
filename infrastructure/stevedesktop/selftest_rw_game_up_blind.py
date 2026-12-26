#!/usr/bin/env python3
"""rw_game.sh up --wait and init treat a blind pid_of (non-zero exit) as UNMEASURED/REFUSED, never as 'game exited' or
'game stopped' (HARNESS_REPAIR_CAUSE_BC0CA282).

2026-12-26 J20261226T000702Z-3a284e.a1 on Steve1: during `up --wait`, game_instance.py pid exited 2 (BLIND: UtilAcceptVsock
accept4 failed 110) with empty stdout while RimWorld.exe pid 83472 was still loading. `[ -n "$(pid_of)" ]` discarded the
exit code, falsely printed `FAILED: game exited during load` and dumped 15 lines of a normal Waylith INFO stack trace
(Waylith.Windowing.Core.WindowBase.RaiseNow), which worker.py clipped into the result note. `init()` had the same
blind-exit-swallowing `[ -z "$(pid_of)" ]` before overwriting Prefs.xml.

Here up() and init() are cut out of rw_game.sh with pid_of and launch helpers stubbed; no game is touched.
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SH = os.path.join(ROOT, "infrastructure/stevedesktop/rw_game.sh")
FAILS = []

WAYLITH_LOG = """=== Waylith log ===
2026-12-25 16:12:27.965  INFO [TextureResidency] Textures are uploaded to heap index 0 (10.77 GiB).
    at Waylith.Windowing.Core.WindowBase.RaiseNow(EventRecord& e, FollowUp followUp) [0x1B]
    at RimWorldWaylith.Program.Main(String[] args) [0x237]
"""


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


def run_up_wait(pid_stub, port_at=None):
    """Run rw_game.sh up --wait with stubbed launch helpers and a custom pid_of body inside the wait loop."""
    with tempfile.TemporaryDirectory() as d:
        body = extract_fn("up")
        if "up()" not in body:
            return None, "NO_FUNCTION"
        log = os.path.join(d, "Player.log")
        with open(log, "w", encoding="utf-8") as f:
            f.write(WAYLITH_LOG)
        cnt = os.path.join(d, "looks")
        with open(cnt, "w", encoding="utf-8") as f:
            f.write("0\n")
        port_fn = (
            f'port_in_log() {{ [ "$(cat {cnt})" -ge {port_at} ] && {{ echo 5174; return 0; }}; return 1; }}'
            if port_at is not None else "port_in_log() { return 1; }"
        )
        script = f"""
set -uo pipefail
HERE="{os.path.dirname(SH)}"
GI=/stub/game_instance.py
GV=/stub/game_version.py
LR=/stub/log_route.py
NAMED=
PS=/bin/true
EXE_NAME=RimWorld.exe
EXE_WIN='D:\\RimWorld\\RimWorld.exe'
DIR_WIN='D:\\RimWorld'
GAME_WSL="{d}"
RM_GAME_USERDATA="{d}"
LOG="{log}"
STARTED="{d}/started"
inc() {{ local c=$(($(cat {cnt})+1)); echo $c > {cnt}; echo $c; }}
sleep() {{ :; }}
steam_up() {{ return 0; }}
audio_arm() {{ return 1; }}
audio_report() {{ :; }}
newest_log() {{ echo "{log}"; }}
{port_fn}
python3() {{
    case "$1" in
        /stub/game_version.py|/stub/game_instance.py) return 0 ;;
        /stub/log_route.py) echo "log route: ok"; return 0 ;;
        *) return 0 ;;
    esac
}}
wait_for_pid() {{ touch "$STARTED"; echo 83472; return 0; }}
pid_of() {{
    if [ ! -f "$STARTED" ]; then
        return 0
    fi
    local n; n=$(inc)
    {pid_stub}
}}
{body}
up --wait
echo "rc=$?"
"""
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                           env={**os.environ, "RW_UP_WAIT_S": "30"})
        out = r.stdout + r.stderr
        rc = None
        for ln in out.splitlines():
            if ln.startswith("rc="):
                rc = int(ln[3:])
        return rc, out


def run_init(pid_stub, has_run_in_bg=False):
    """Run rw_game.sh init with stubbed pid_of -> (rc, output, prefs_content)."""
    with tempfile.TemporaryDirectory() as d:
        body = extract_fn("init")
        if "init()" not in body:
            return None, "NO_FUNCTION", ""
        cfg = os.path.join(d, "Config")
        os.makedirs(cfg, exist_ok=True)
        prefs = os.path.join(cfg, "Prefs.xml")
        original = "<Prefs><runInBackground>True</runInBackground></Prefs>\n" if has_run_in_bg else "<Prefs><volume>0.5</volume></Prefs>\n"
        with open(prefs, "w", encoding="utf-8") as f:
            f.write(original)
        script = f"""
set -uo pipefail
HERE="{os.path.dirname(SH)}"
NAMED=
RM_GAME_USERDATA="{d}"
DATA_WIN='C:\\Users\\test\\RimWorld'
pid_of() {{ {pid_stub}; }}
{body}
init
echo "rc=$?"
"""
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        out = r.stdout + r.stderr
        rc = None
        for ln in out.splitlines():
            if ln.startswith("rc="):
                rc = int(ln[3:])
        after = open(prefs, encoding="utf-8").read()
        return rc, out, after


def check(name, ok, detail):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else ": " + detail))
    if not ok:
        FAILS.append(name)


def main():
    rc, out = run_up_wait(
        'echo "BLIND: the process list did not answer (exit 1): <3>WSL (399293 - ) ERROR: UtilAcceptVsock:281: accept4 failed 110" >&2; return 2'
    )
    check(
        "up --wait: blind pid_of exits 2 with UNMEASURED, never 'game exited during load' or Player.log stack trace",
        rc == 2 and "UNMEASURED" in out and "the game list could not be read" in out
        and "game exited during load" not in out and "Waylith.Windowing.Core.WindowBase.RaiseNow" not in out,
        "rc=%s out=%r" % (rc, out),
    )

    rc, out = run_up_wait("return 0")
    check(
        "up --wait: confirmed game exit (pid_of rc 0, empty stdout) still exits 1 with 'game exited during load' and Player.log tail",
        rc == 1 and "FAILED: game exited during load" in out and "Waylith.Windowing.Core.WindowBase.RaiseNow" in out,
        "rc=%s out=%r" % (rc, out),
    )

    rc, out = run_up_wait("echo 83472; return 0", port_at=2)
    check(
        "up --wait: running game reaches bridge port -> rc 0",
        rc == 0 and "bridge up on port 5174" in out,
        "rc=%s out=%r" % (rc, out),
    )

    rc, out, after = run_init('echo "BLIND: the process list did not answer" >&2; return 2')
    check(
        "init: blind pid_of exits 2 with REFUSED and leaves Prefs.xml untouched",
        rc == 2 and "REFUSED" in out and "the game list could not be read" in out and "<volume>0.5</volume>" in after,
        "rc=%s out=%r after=%r" % (rc, out, after[:120]),
    )

    rc, out, after = run_init("return 0")
    check(
        "init: confirmed stopped game seeds Prefs.xml with runInBackground True",
        rc == 0 and "seeded from Prefs.template.xml" in out and "<runInBackground>True</runInBackground>" in after,
        "rc=%s out=%r after=%r" % (rc, out, after[:120]),
    )

    rc, out, after = run_init("echo 83472; return 0")
    check(
        "init: confirmed running game refuses to overwrite Prefs.xml",
        rc == 2 and "REFUSED: Prefs.xml lacks runInBackground True and the game is running" in out
        and "<volume>0.5</volume>" in after,
        "rc=%s out=%r after=%r" % (rc, out, after[:120]),
    )

    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
