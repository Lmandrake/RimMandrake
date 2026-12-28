#!/usr/bin/env python3
"""rw_game.sh `up --wait` waits long enough for a cold load on SteveDesktop
(RIMMANDRAKE_DISABLE_STEVE_SONIC_STUDIO_DRIVER_SOUND_IS_UNUSED). Measured 2026-11-21: 9 DONE cold loads since 10-31 took
473-574 s (the load phase); the brake canary J20261121T205538Z-b4095c timed out at the old 600 s cap with the game still
reading defs and the machine clean. So the default wait must be at least ten times the longest DONE load (5740 s). No game is touched."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SH = os.path.join(ROOT, "infrastructure/stevedesktop/rw_game.sh")
LONGEST_DONE_LOAD_S = 574
fails = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


up = subprocess.run(["sed", "-n", "/^up() {/,/^}/p", SH], capture_output=True, text=True, check=True).stdout
m = re.search(r'-lt "?\$\{RW_UP_WAIT_S:-(\d+)\}"?', up)
check("up --wait reads its cap from RW_UP_WAIT_S", bool(m))
wait = int(m.group(1)) if m else 600
check("default wait %d s >= 10x the longest DONE cold load (%d s)" % (wait, 10 * LONGEST_DONE_LOAD_S), wait >= 10 * LONGEST_DONE_LOAD_S)
check("the TIMEOUT line names the wait it used", "RW_UP_WAIT_S" in up.split("TIMEOUT", 1)[-1].split("\n", 1)[0])
def run_wait(script, *, ready_after, cap):
    # Use the real up function and final command dispatch with an offline launch
    # fixture. Sleep advances a clock file shared by command substitutions.
    with tempfile.TemporaryDirectory() as directory:
        clock = Path(directory) / "clock"
        clock.write_text("0")
        env = dict(os.environ, FIXTURE_CLOCK=str(clock), READY_AFTER=str(ready_after), RW_UP_WAIT_S=str(cap))
        stubs = r"""
set -uo pipefail
NAMED= GV= GI= EXE_WIN= HERE= RM_GAME_USERDATA= GAME_WSL=
LR= PS= DIR_WIN= EXE_NAME=RimWorld LOG=
pid_of() { if [ -f "$FIXTURE_CLOCK.started" ]; then echo 123; fi; }
wait_for_pid() { touch "$FIXTURE_CLOCK.started"; echo 123; }
faulty_driver() { return 1; }
steam_up() { return 0; }
audio_arm() { return 1; }
python3() { return 0; }
date() { cat "$FIXTURE_CLOCK"; }
sleep() { echo "$(( $(cat "$FIXTURE_CLOCK") + $1 ))" > "$FIXTURE_CLOCK"; }
newest_log() { if [ "$(cat "$FIXTURE_CLOCK")" -ge "$READY_AFTER" ]; then echo fake-log; fi; }
port_in_log() { echo 8765; }
"""
        result = subprocess.run(["bash", "-c", stubs + script, "rw_game.sh", "up", "--wait"],
                                env=env, capture_output=True, text=True,
                                # budget: danger=a stuck shell fixture holds the check; evidence=offline run; longest=0.25s (measured run)
                                timeout=5)
        return result, int(clock.read_text())


dispatch = Path(SH).read_text(encoding="utf-8").rsplit('case "${1:-status}" in', 1)[1]
script = up + '\ncase "${1:-status}" in' + dispatch
ready, elapsed = run_wait(script, ready_after=5, cap=6)
check("up --wait polls past the first poll without a bridge",
      ready.returncode == 0 and elapsed == 5 and "bridge up on port 8765 after 5 s" in ready.stdout)
timed_out, elapsed = run_wait(script, ready_after=15, cap=6)
check("up --wait stops at the override before the bridge appears",
      timed_out.returncode == 1 and elapsed == 10 and "after 6 s (RW_UP_WAIT_S)" in timed_out.stdout)

print("\n%d failed" % len(fails))
sys.exit(1 if fails else 0)
