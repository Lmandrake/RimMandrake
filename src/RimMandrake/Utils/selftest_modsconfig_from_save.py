#!/usr/bin/env python3
"""selftest_modsconfig_from_save.py - a mod list rebuilt from a savegame carries the version of the game that will read
it, never the save's own when the two differ in major.minor.

RimWorld resets a ModsConfig whose <version> has another major.minor than the running game to Core + DLC ("Mods config
data is from version 1.6.4871 rev590 while we are running 1.7.5028 rev893. Resetting.", Steve1 2026-12-04). Every walk
savegame made before 2026-12-04 records gameVersion 1.6, and the games run 1.7: a list rebuilt from such a save and
stamped 1.6 is thrown away at the next start (RIMMANDRAKE_CENSUS_RESIDUAL_ONE_SIX_IN_EVERY_AREA_HE_ASKED).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "modsconfig_from_save.py")
FAILS = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def run(save, out, steamapps, userdata=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RM_GAME_", "GABP_"))}
    env.update(RM_STEAMAPPS=steamapps, PYTHONDONTWRITEBYTECODE="1")
    if userdata is not None:
        env["RM_GAME_USERDATA"] = userdata
    r = subprocess.run([sys.executable, TOOL, save, "--out", out], env=env, capture_output=True, text=True, timeout=120)
    text = open(out, encoding="utf-8").read() if os.path.exists(out) else ""
    m = re.search(r"<version>([^<]*)</version>", text)
    return r, (m.group(1) if m else None)


def main():
    tmp = tempfile.mkdtemp(prefix="mcfs_")
    steam = os.path.join(tmp, "steamapps")
    game = os.path.join(steam, "common", "RimWorld")
    os.makedirs(game)
    save = os.path.join(tmp, "walk.rws")
    with open(save, "w", encoding="utf-8") as f:
        f.write("<savegame><meta><gameVersion>1.6.4871 rev590</gameVersion><modIds><li>ludeon.rimworld</li>"
                "<li>mandrake.rm.foo</li></modIds></meta></savegame>\n")

    with open(os.path.join(game, "Version.txt"), "w") as f:
        f.write("1.7.5028 rev893\n")
    r, v = run(save, os.path.join(tmp, "a.xml"), steam)
    check(r.returncode == 0 and v == "1.7.5028 rev893",
          "a 1.6 save's list for a 1.7 game carries the game's 1.7 stamp (got %r; %s)" % (v, r.stderr.strip()[-200:]))

    old = os.path.join(tmp, "old.rws")
    with open(old, "w", encoding="utf-8") as f:
        f.write("<savegame><meta><gameVersion>1.7.5028 rev893</gameVersion><modIds><li>ludeon.rimworld</li>"
                "<li>nals.facialanimation</li><li>mlie.advancedbiomes</li></modIds></meta></savegame>\n")
    r, _ = run(old, os.path.join(tmp, "old.xml"), steam)
    text = open(os.path.join(tmp, "old.xml"), encoding="utf-8").read()
    check("nals.facialanimation" not in text and "mlie.advancedbiomes" in text and "left out" in r.stdout,
          "a save with an old face mod gives a list without it, and the tool names it; a biome donor of the save stays")

    with open(os.path.join(game, "Version.txt"), "w") as f:
        f.write("1.6.4871 rev591\n")
    r, v = run(save, os.path.join(tmp, "b.xml"), steam)
    check(r.returncode == 0 and v == "1.6.4871 rev590",
          "the same major.minor keeps the save's own stamp (got %r)" % v)

    os.remove(os.path.join(game, "Version.txt"))
    r, v = run(save, os.path.join(tmp, "c.xml"), steam)
    check(r.returncode == 0 and v == "1.6.4871 rev590" and "could not be read" in r.stdout + r.stderr,
          "no game version readable: the save's own stamp, and the tool says it could not read the game (got %r; %s)" % (
              v, (r.stdout + r.stderr).strip()[-200:]))

    userdata = os.path.join(tmp, "userdata")
    config = os.path.join(userdata, "Config")
    os.makedirs(config)
    live = os.path.join(config, "ModsConfig.xml")
    original = "<ModsConfigData><activeMods><li>owner.mod</li></activeMods></ModsConfigData>"
    with open(live, "w", encoding="utf-8") as f:
        f.write(original)
    r, _ = run(save, live, steam, userdata)
    with open(live, encoding="utf-8") as f:
        unchanged = f.read() == original
    check(r.returncode != 0 and unchanged and "live" in r.stderr.lower(),
          "--out refuses the live ModsConfig and preserves its bytes (exit %d, unchanged %s)" % (
              r.returncode, unchanged))

    print(("PASS" if not FAILS else "FAIL") + " selftest_modsconfig_from_save: %d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
