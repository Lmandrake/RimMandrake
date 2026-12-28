#!/usr/bin/env python3
"""rw_game.sh `up` starts no game on Guardian while the ASUS Sonic Studio kernel audio driver AVoluteSS3Vad is loaded or
re-enabled: with that driver the machine loses the upper halves of its AVX registers and a game computes wrong numbers
(infrastructure/state/facts/steve_fault_diagnosis.md). Windows Update or Armoury Crate can put the driver back unseen.

faulty_driver() is taken from rw_game.sh and run on planted answers of reg.exe and sc.exe; no game is touched.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_rw_game_up_start_fail as F  # noqa: E402  (extract_fn, check)

REG = "\r\nHKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\AVoluteSS3Vad\r\n    Start    REG_DWORD    %s\r\n"
SC = "SERVICE_NAME: AVoluteSS3Vad\r\n        STATE              : %s\r\n"


def ask(reg, reg_rc, sc, sc_rc=0):
    """-> (exit code of faulty_driver, what it printed) on planted reg.exe and sc.exe."""
    with tempfile.TemporaryDirectory() as d:
        for name, text, rc in (("reg.exe", reg, reg_rc), ("sc.exe", sc, sc_rc)):
            p = os.path.join(d, name)
            with open(p + ".out", "w", newline="", encoding="utf-8") as fh:
                fh.write(text)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('#!/bin/bash\ncat "%s.out"\nexit %d\n' % (p, rc))
            os.chmod(p, 0o755)
        r = subprocess.run(["bash", "-c", 'set -uo pipefail\nWIN32="%s"\n%s\nfaulty_driver' % (d, F.extract_fn("faulty_driver"))],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


def main():
    # (name, reg answer, reg exit, sc answer, refused, a word the line must hold)
    cases = [
        ("off: disabled and stopped", REG % "0x4", 0, SC % "1  STOPPED", False, ""),
        ("loaded although disabled", REG % "0x4", 0, SC % "4  RUNNING", True, "reg add"),
        ("re-enabled, not yet loaded", REG % "0x3", 0, SC % "1  STOPPED", True, "reg add"),
        ("no such driver", "ERROR: The system was unable to find the specified registry key", 1, "FAILED 1060", False, ""),
        ("the registry could not be read", "", 1, "", False, "NOT READ"),
    ]
    for name, reg, rrc, sc, refused, word in cases:
        rc, out = ask(reg, rrc, sc)
        F.check("faulty_driver: " + name, rc == (0 if refused else 1) and word in out and bool(out.strip()) == bool(word),
                "rc=%s out=%r" % (rc, out))
    script = """
set -uo pipefail
NAMED=Steve1
GI=/stub/game_instance.py
pid_of() { return 0; }
python3() { [ "$*" = "/stub/game_instance.py session-check Steve1" ]; }
faulty_driver() { echo "driver loaded"; return 0; }
steam_up() { echo "Steam reached"; return 1; }
""" + F.extract_fn("up") + "\nup"
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
    F.check("up refuses a loaded driver before Steam",
            r.returncode == 3 and r.stdout.strip() == "driver loaded",
            "rc=%s stdout=%r stderr=%r" % (r.returncode, r.stdout, r.stderr))
    print("%d failed" % len(F.FAILS))
    return 1 if F.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
