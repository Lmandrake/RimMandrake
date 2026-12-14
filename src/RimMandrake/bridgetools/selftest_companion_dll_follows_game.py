#!/usr/bin/env python3
"""selftest_companion_dll_follows_game.py - the scripts that read the DEPLOYED companion DLL read the named game's copy.

Danger guarded: `prove_new_tools.py --census` (the companion's gate check), `prove_stat_and_room.py` and
`own_preset_check.py --dll` read the DLL at Steam's install path whatever game the shell names. On ArchSmall, Steve2 or
Steve3 (each has its own install with its own BridgeTools) the census then reads "could not read ... no expected tool
set" (UNMEASURED) on a good deploy, or a different game's DLL. Measured 2026-12-14 on Steve2: the census exited 2 after
a verified deploy (RIMMANDRAKE_RUN_THE_BRIDGE_REVIEW_S_LIVE_READINGS_ON_ONE).

The check: with RM_GAME_INSTANCE naming a second game, each script's DLL path is game_paths.COMPANION_DLL, which lies
under that game's GAME_DIR, not under Steam's install. Runs offline under python3; exit 0 on pass, 1 on fail.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")

PROBE = r"""
import json, os, sys
sys.path.insert(0, %(utils)r); sys.path.insert(0, %(here)r)
import game_paths
out = {"game_dir": game_paths.GAME_DIR, "steam_dir": game_paths.A_GAME_DIR,
       "companion": getattr(game_paths, "COMPANION_DLL", None)}
import prove_new_tools
out["prove_new_tools"] = prove_new_tools.GAME_DLL
import own_preset_check
out["own_preset_check"] = own_preset_check.GAME_DLL
import prove_stat_and_room
out["prove_stat_and_room"] = getattr(prove_stat_and_room, "GAME_DLL", None)
print("PROBE" + json.dumps(out))
"""


def main():
    env = dict(os.environ, RM_GAME_INSTANCE="b")
    p = subprocess.run([sys.executable, "-c", PROBE % {"utils": UTILS, "here": HERE}], env=env, cwd=HERE,
                       capture_output=True, text=True, timeout=300)
    line = next((l for l in p.stdout.splitlines() if l.startswith("PROBE")), None)
    if line is None:
        print("FAIL: the probe printed no reading (rc %d): %s" % (p.returncode, (p.stderr or p.stdout)[-800:]))
        return 1
    r = json.loads(line[len("PROBE"):])
    bad = 0
    norm = lambda s: os.path.normcase(os.path.normpath(s or ""))
    if norm(r["game_dir"]) == norm(r["steam_dir"]):
        print("FAIL: RM_GAME_INSTANCE=b gave Steam's install as GAME_DIR; this test cannot tell the two apart")
        return 1
    want = os.path.join(r["game_dir"], "BridgeTools", "JawaBench", "JawaBench.BridgeTools.dll")
    if norm(r["companion"]) != norm(want):
        print("FAIL: game_paths.COMPANION_DLL is %r, want %r" % (r["companion"], want))
        bad += 1
    for k in ("prove_new_tools", "own_preset_check", "prove_stat_and_room"):
        if norm(r[k]) != norm(want):
            print("FAIL: %s reads %r, not the named game's copy %r" % (k, r[k], want))
            bad += 1
        else:
            print("ok   %s reads %s" % (k, r[k]))
    print("SELFTEST %s" % ("FAILED" if bad else "OK"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
